import pandas as pd
import folium
from folium import plugins
import re
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderUnavailable
import time
import json
import requests
from urllib.parse import quote

def get_coordinates(location, geolocator, cache={}):
    """Get coordinates with caching and retry logic"""
    if location in cache:
        return cache[location]

    try:
        # Clean up location string
        location_clean = re.sub(r'\s*\([^)]*\)', '', location)  # Remove parentheses
        location_clean = location_clean.strip()

        time.sleep(1)  # Rate limiting
        loc = geolocator.geocode(location_clean, timeout=10)
        if loc:
            coords = (loc.latitude, loc.longitude)
            cache[location] = coords
            return coords
    except (GeocoderTimedOut, GeocoderUnavailable):
        pass

    return None

def clean_description(desc):
    """Clean and truncate description for popup"""
    if pd.isna(desc):
        return "No description available"

    # Remove extra whitespace and newlines
    cleaned = re.sub(r'\s+', ' ', str(desc)).strip()

    # Truncate if too long
    if len(cleaned) > 500:
        cleaned = cleaned[:500] + "..."

    return cleaned

def create_popup_content(job):
    """Create HTML popup content for job"""
    description = clean_description(job.get('Description', ''))

    html = f"""
    <div style='width: 300px; font-family: Arial, sans-serif;'>
        <h4 style='color: #2E8B57; margin-bottom: 10px;'>{job['Title']}</h4>
        <p><strong>Company:</strong> {job['Company']}</p>
        <p><strong>Location:</strong> {job['Location']}</p>
        <p><strong>Employment Type:</strong> {job.get('Employment type', 'N/A')}</p>
        <p><strong>Seniority:</strong> {job.get('Seniority level', 'N/A')}</p>
        <div style='max-height: 150px; overflow-y: auto; margin: 10px 0;'>
            <strong>Description:</strong><br>
            <small>{description}</small>
        </div>
        <a href='{job.get("Post Link", "#")}' target='_blank'
           style='background-color: #2E8B57; color: white; padding: 5px 10px;
                  text-decoration: none; border-radius: 3px; font-size: 12px;'>
           View Job
        </a>
    </div>
    """
    return html

def main():
    print("* Loading solar job data...")

    # Load the CSV file
    csv_file = r"C:\Users\klacy\Downloads\extract-job-listings-information-from-linkedin_jobs_captured-list_2025-09-24_19-21-57_01997e3c-98b4-73f3-a565-25ed34b4c2fe.csv"

    try:
        df = pd.read_csv(csv_file, encoding='utf-8')
    except:
        df = pd.read_csv(csv_file, encoding='latin-1')

    print(f"* Loaded {len(df)} total job records")

    # Filter for Illinois jobs (more comprehensive search)
    illinois_patterns = [
        r'\bIL\b',  # IL as standalone word
        r'\bIllinois\b',  # Illinois
        r'\bChicago\b',
        r'\bSpringfield\b',
        r'\bRockford\b',
        r'\bPeoria\b',
        r'\bElgin\b',
        r'\bWaukegan\b',
        r'\bCicero\b',
        r'\bChampaign\b',
        r'\bBloomington\b',
        r'\bArlington Heights\b',
        r'\bEvanston\b',
        r'\bSchaumburg\b',
        r'\bBolingbrook\b',
        r'\bPalatine\b',
        r'\bSkokie\b',
        r'\bDes Plaines\b',
        r'\bOrland Park\b',
        r'\bTinley Park\b',
        r'\bOak Lawn\b',
        r'\bBerwyn\b',
        r'\bMount Prospect\b',
        r'\bNormal\b',
        r'\bWheeling\b',
        r'\bHoffman Estates\b',
        r'\bOak Park\b',
        r'\bDowners Grove\b',
        r'\bElmhurst\b',
        r'\bDeKalb\b',
        r'\bLombard\b',
        r'\bMolina\b',
        r'\bRock Island\b',
        r'\bDanville\b',
        r'\bMoline\b'
    ]

    pattern = '|'.join(illinois_patterns)
    il_jobs = df[df['Location'].str.contains(pattern, case=False, na=False)]

    print(f"* Found {len(il_jobs)} Illinois-based solar jobs")

    # Initialize geolocator
    geolocator = Nominatim(user_agent="solar_jobs_mapper", timeout=10)

    # Create map centered on Illinois
    illinois_center = [40.6331, -89.3985]  # Geographic center of Illinois
    m = folium.Map(
        location=illinois_center,
        zoom_start=7,
        tiles='OpenStreetMap',
        attr='OpenStreetMap'
    )

    # Add alternative tile layers
    folium.TileLayer('cartodbpositron', name='CartoDB Positron').add_to(m)
    folium.TileLayer('cartodbdark_matter', name='CartoDB Dark').add_to(m)

    # Track coordinates for bounds
    coordinates = []
    geocode_cache = {}

    print("* Geocoding locations...")

    # Process each job
    for idx, job in il_jobs.iterrows():
        location = job['Location']
        coords = get_coordinates(location, geolocator, geocode_cache)

        if coords:
            coordinates.append(coords)

            # Create marker
            popup_html = create_popup_content(job)

            # Color code by job function or seniority
            employment_type = job.get('Employment type', 'Unknown')
            if 'Full-time' in str(employment_type):
                color = 'green'
                icon = 'briefcase'
            elif 'Part-time' in str(employment_type):
                color = 'orange'
                icon = 'clock'
            elif 'Contract' in str(employment_type):
                color = 'blue'
                icon = 'file-contract'
            else:
                color = 'red'
                icon = 'question'

            folium.Marker(
                location=coords,
                popup=folium.Popup(popup_html, max_width=350),
                tooltip=f"{job['Title']} at {job['Company']}",
                icon=folium.Icon(
                    color=color,
                    icon=icon,
                    prefix='fa'
                )
            ).add_to(m)

            print(f"+ Added: {job['Title']} at {location}")
        else:
            print(f"- Could not geocode: {location}")

    # Fit map to show all markers
    if coordinates:
        m.fit_bounds(coordinates)

    # Add a marker cluster option
    marker_cluster = plugins.MarkerCluster().add_to(m)

    # Re-add all markers to cluster
    for idx, job in il_jobs.iterrows():
        location = job['Location']
        coords = geocode_cache.get(location)

        if coords:
            employment_type = job.get('Employment type', 'Unknown')
            if 'Full-time' in str(employment_type):
                color = 'green'
                icon = 'briefcase'
            elif 'Part-time' in str(employment_type):
                color = 'orange'
                icon = 'clock'
            elif 'Contract' in str(employment_type):
                color = 'blue'
                icon = 'file-contract'
            else:
                color = 'red'
                icon = 'question'

            popup_html = create_popup_content(job)

            folium.Marker(
                location=coords,
                popup=folium.Popup(popup_html, max_width=350),
                tooltip=f"{job['Title']} at {job['Company']}",
                icon=folium.Icon(
                    color=color,
                    icon=icon,
                    prefix='fa'
                )
            ).add_to(marker_cluster)

    # Add legend
    legend_html = '''
    <div style="position: fixed;
                bottom: 50px; left: 50px; width: 200px; height: 120px;
                background-color: white; border:2px solid grey; z-index:9999;
                font-size:14px; padding: 10px">
    <h4 style="margin-bottom: 10px;">Job Types</h4>
    <p><i class="fa fa-briefcase" style="color:green"></i> Full-time</p>
    <p><i class="fa fa-clock" style="color:orange"></i> Part-time</p>
    <p><i class="fa fa-file-contract" style="color:blue"></i> Contract</p>
    <p><i class="fa fa-question" style="color:red"></i> Other</p>
    </div>
    '''
    m.get_root().html.add_child(folium.Element(legend_html))

    # Add layer control
    folium.LayerControl().add_to(m)

    # Add fullscreen plugin
    plugins.Fullscreen().add_to(m)

    # Save map
    output_file = r"C:\Users\klacy\illinois_solar_jobs_map.html"
    m.save(output_file)

    print(f"* Map saved to: {output_file}")
    print(f"* Successfully mapped {len(coordinates)} out of {len(il_jobs)} Illinois solar jobs")

    # Create summary statistics
    print("\n* Job Summary:")
    print(f"Total Illinois Solar Jobs: {len(il_jobs)}")
    print(f"Successfully Geocoded: {len(coordinates)}")
    print(f"Top Companies: {il_jobs['Company'].value_counts().head()}")
    print(f"Top Locations: {il_jobs['Location'].value_counts().head()}")

    return output_file

if __name__ == "__main__":
    main()