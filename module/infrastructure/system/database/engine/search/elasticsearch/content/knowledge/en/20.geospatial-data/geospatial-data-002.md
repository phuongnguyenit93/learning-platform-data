# Coordinate Representation, GeoJSON, and Longitude-Latitude Order

## 1. Why does coordinate order matter?

Elasticsearch can index geographic locations to find places near a coordinate, filter documents inside a region, find intersecting objects, or aggregate data by map cells. These operations are only accurate when coordinate data is represented properly.

A common mistake is swapping **longitude** and **latitude**. Both values are decimal numbers, so a document may still get indexed, yet the location may end up somewhere completely different.

For example, the coordinates of central Hanoi are typically represented near:

- Longitude: 105.8342.
- Latitude: 21.0278.

In GeoJSON, the coordinate order is:

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

The first value is longitude, and the second value is latitude. If reversed to [21.0278, 105.8342], the point is no longer in Hanoi and the latitude even exceeds the valid range.

Elasticsearch supports multiple ways to represent a `geo_point`. Some formats use longitude-latitude order, while `lat,lon` strings and objects with `lat`/`lon` keys express order by field name or convention. Therefore, you cannot look at a pair of numbers and guess the order.

This lesson focuses on coordinate rules, GeoJSON, `geo_point`/`geo_shape` mapping, and how to normalize data before indexing.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish longitude and latitude, and understand the valid range of each value.
2. Explain the WGS84 geographic coordinate system and the EPSG:4326 CRS code.
3. State the exact GeoJSON coordinate order according to RFC 7946.
4. Distinguish the order of GeoJSON arrays, `geo_point` strings, and `geo_point` objects.
5. Choose between `geo_point` and `geo_shape`.
6. Read and create GeoJSON Point, LineString, Polygon, and multi-part geometries.
7. Understand ring structure, 3D coordinates, and common mistakes.
8. Index geospatial data using the REST API.
9. Verify data and query by distance or geometry.
10. Normalize coordinates in the Java/Spring layer before sending them to Elasticsearch.

## 2. Longitude and latitude

Earth is described using a geographic coordinate system with two basic components:

- **Longitude:** east/west position relative to the Prime Meridian.
- **Latitude:** north/south position relative to the Equator.

```mermaid
flowchart TB
    E["Geographic coordinates"] --> L["Longitude"]
    E --> A["Latitude"]
    L --> L1["East: positive values"]
    L --> L2["West: negative values"]
    A --> A1["North: positive values"]
    A --> A2["South: negative values"]
```

### 2.1. Longitude

Longitude measures angles east or west:

- The Greenwich Prime Meridian has longitude 0.
- East has positive values, up to 180.
- West has negative values, down to -180.

Longitude range:

\[
-180 \le longitude \le 180
\]

For example, Hanoi has a longitude of about 105.8, Ho Chi Minh City about 106.7, and New York about -74.0.

### 2.2. Latitude

Latitude measures angles relative to the Equator:

- The Equator has latitude 0.
- The Northern Hemisphere has positive values, up to 90.
- The Southern Hemisphere has negative values, down to -90.

Latitude range:

\[
-90 \le latitude \le 90
\]

For example, Hanoi has a latitude of about 21.0, Ho Chi Minh City about 10.8, and Sydney about -33.9.

### 2.3. Range validation

If a system receives data in Vietnam and a value of 105.8 is put into latitude, the data is wrong because latitude cannot exceed 90.

Basic range checks:

```text
-90 <= latitude <= 90
-180 <= longitude <= 180
```

This check alone is not enough to confirm the right place. A pair of numbers may fall within range yet still not be the location the user intended to send. Combine input schema validation, data source checks, and business validation.

## 3. WGS84, EPSG:4326, and source CRS

Geographic coordinates are commonly stored as decimal degrees in the WGS84 reference system.

**WGS84** is a geographic reference system widely used in GPS and many mapping services. **EPSG:4326** is the coordinate reference system identifier for WGS 84.

Elasticsearch geo fields operate on geographic coordinates in longitude and latitude. When ingesting data from GIS systems or map APIs, know the original coordinate system.

### 3.1. Not every X/Y pair is longitude/latitude

Some GIS systems use planar coordinates in meters, such as Web Mercator (EPSG:3857). The two X/Y values in that system are not degrees of longitude and latitude.

Example:

```json
{
  "x": 11800000,
  "y": 2400000
}
```

Do not send these two numbers directly to `geo_point` as longitude and latitude. Transform from the source CRS to WGS84 before indexing.

### 3.2. Coordinate axes in standards and APIs

One source of confusion is that some CRS documentation describes EPSG:4326 axes in latitude-then-longitude order, whereas GeoJSON under RFC 7946 defines positions as longitude-then-latitude.

Do not infer axis order from the EPSG name or the letters X/Y of a library. Read the contract of the API being used and normalize to a clear internal convention.

In this lesson, the internal normalized convention is:

```text
longitude = east-west coordinate
latitude  = north-south coordinate
```

For GeoJSON and Elasticsearch coordinate arrays, use [longitude, latitude].

## 4. Core rule of GeoJSON

GeoJSON is a JSON format for representing geographic features. RFC 7946 specifies coordinates in the WGS84 system and a position order of **longitude first, latitude second**.

A GeoJSON Point:

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

Structure:

- type: geometry type.
- coordinates: coordinates in longitude, latitude order.
- First element: longitude.
- Second element: latitude.
- Third element, if present: altitude/height.

### 4.1. 2D position

A 2D position has the form [longitude, latitude].

Example:

```json
[106.7009, 10.7769]
```

This is a point near central Ho Chi Minh City. The first value is longitude, not latitude.

### 4.2. 3D position

GeoJSON allows positions to include an elevation component:

```json
{
  "type": "Point",
  "coordinates": [106.7009, 10.7769, 12.5]
}
```

The third element represents height in meters above the WGS84 ellipsoid per the GeoJSON convention. Do not confuse it with ocean depth, elevation above sea level, or another business metric if the data source uses a different standard.

Typical geo computations in Elasticsearch primarily use longitude and latitude. If the application needs elevation analysis, store and process that value with separate semantics.

### 4.3. Do not swap arrays during serialization

If internal data has an object:

```json
{
  "latitude": 10.7769,
  "longitude": 106.7009
}
```

then when creating GeoJSON it must be converted to:

```json
{
  "type": "Point",
  "coordinates": [106.7009, 10.7769]
}
```

Do not serialize the object as [latitude, longitude] just because the internal struct stores latitude first.

## 5. Coordinate order across Elasticsearch geo_point formats

This is a table worth memorizing. Elasticsearch supports several ways to input a `geo_point`, and not every format uses the same notation:

| Input format | Example | Order |
| --- | --- | --- |
| Object | {lat: 21.0278, lon: 105.8342} | Explicitly labeled |
| String | "21.0278,105.8342" | latitude, longitude |
| Array | [105.8342, 21.0278] | longitude, latitude |
| GeoJSON Point | coordinates: [105.8342, 21.0278] | longitude, latitude |
| Geohash | Geohash string | Encoded location, not a numeric pair |

Two most commonly confused rules:

- `geo_point` strings in `lat,lon` format use latitude first.
- Arrays and GeoJSON use longitude first.

### 5.1. Object with lat and lon keys

The object format is the easiest to read and hardest to swap:

```json
{
  "location": {
    "lat": 21.0278,
    "lon": 105.8342
  }
}
```

Key names express the meaning of each value. When an application receives coordinates from two separate fields, this is usually a convenient format for constructing Elasticsearch requests.

### 5.2. String in lat,lon order

The string format of `geo_point`:

```json
{
  "location": "21.0278,105.8342"
}
```

The order is latitude then longitude. This is the exception that often trips up developers coming from GeoJSON.

Do not use a generic function that joins longitude + comma + latitude if the Elasticsearch endpoint expects a `lat,lon` string.

### 5.3. Array in lon,lat order

The array format:

```json
{
  "location": [105.8342, 21.0278]
}
```

The first element is longitude, and the second element is latitude. This rule aligns with GeoJSON.

### 5.4. GeoJSON Point

The GeoJSON Point format:

```json
{
  "location": {
    "type": "Point",
    "coordinates": [105.8342, 21.0278]
  }
}
```

GeoJSON Point also uses longitude first. Do not write [21.0278, 105.8342].

### 5.5. Geohash

A `geo_point` can be represented by a geohash string. A geohash encodes a geographic area into a string of characters, useful in certain mapping and indexing systems.

```json
{
  "location": "<geohash-from-library>"
}
```

A geohash is not a decimal coordinate pair. When using geohash, obtain the actual string from a geohash generation library rather than fabricating an illustrative string for indexing.

## 6. Mapping geo_point

Use `geo_point` when each document represents a point location: a store, device, delivery station, user sharing location, or sensor measurement point.

Create the index:

```http
PUT /places-geo-lab
{
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point"
      }
    }
  }
}
```

Once mapped, the `location` field can accept valid `geo_point` formats.

### 6.1. Indexing a point as an object

```http
PUT /places-geo-lab/_doc/hanoi-01
{
  "place_id": "HN-01",
  "name": "Sample point in Hanoi",
  "category": "landmark",
  "location": {
    "lat": 21.0278,
    "lon": 105.8342
  }
}
```

### 6.2. Indexing a point as an array

```http
PUT /places-geo-lab/_doc/hcm-01
{
  "place_id": "HCM-01",
  "name": "Sample point in Ho Chi Minh City",
  "category": "landmark",
  "location": [106.7009, 10.7769]
}
```

Note that the array is longitude, latitude.

### 6.3. Indexing a point as a string

```http
PUT /places-geo-lab/_doc/hue-01
{
  "place_id": "HUE-01",
  "name": "Sample point in Hue",
  "category": "landmark",
  "location": "16.4637,107.5909"
}
```

The string is latitude, longitude.

### 6.4. Indexing a point as GeoJSON

```http
PUT /places-geo-lab/_doc/danang-01
{
  "place_id": "DN-01",
  "name": "Sample point in Da Nang",
  "category": "landmark",
  "location": {
    "type": "Point",
    "coordinates": [108.2022, 16.0544]
  }
}
```

GeoJSON coordinates are longitude, latitude. The coordinate examples in this lesson are illustrative for hands-on practice.

### 6.5. Checking the mapping

```http
GET /places-geo-lab/_mapping
```

Verify that the `location` field has type `geo_point`. If the field was dynamically mapped as `object` or `float`, create the index/mapping properly before ingesting geospatial data.

## 7. GeoJSON geometry types

GeoJSON defines several geometry types. `geo_point` only represents a single point; `geo_shape` is used for lines, regions, and complex geometries.

| Geometry | Coordinate structure | Meaning |
| --- | --- | --- |
| Point | One position | A store or station |
| MultiPoint | Multiple positions | A set of points |
| LineString | A sequence of positions | A route |
| MultiLineString | Multiple lines | A route network or segments |
| Polygon | Linear rings | A bounded area |
| MultiPolygon | Multiple polygons | An area consisting of disjoint regions |
| GeometryCollection | Set of geometries | An object combining multiple geometry types |

All coordinates in GeoJSON geometries follow longitude, latitude (and optional altitude).

### 7.1. Point

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

A point has only one position.

### 7.2. MultiPoint

```json
{
  "type": "MultiPoint",
  "coordinates": [
    [105.8342, 21.0278],
    [106.7009, 10.7769],
    [108.2022, 16.0544]
  ]
}
```

Use this when a single geometry contains multiple disjoint points. If each point needs its own metadata, status, or lifecycle, it may be better to index each point as a separate document.

### 7.3. LineString

```json
{
  "type": "LineString",
  "coordinates": [
    [105.8342, 21.0278],
    [106.0, 20.5],
    [106.7009, 10.7769]
  ]
}
```

A LineString is a sequence of at least two positions, commonly used for routes, paths, or linear boundaries.

### 7.4. MultiLineString

```json
{
  "type": "MultiLineString",
  "coordinates": [
    [
      [105.8342, 21.0278],
      [106.0, 20.5]
    ],
    [
      [106.7009, 10.7769],
      [108.2022, 16.0544]
    ]
  ]
}
```

Each sub-element is an independent LineString.

### 7.5. Polygon

A Polygon consists of one or more linear rings. The first ring is the outer boundary; subsequent rings represent interior holes.

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [105.80, 21.00],
      [105.90, 21.00],
      [105.90, 21.10],
      [105.80, 21.10],
      [105.80, 21.00]
    ]
  ]
}
```

Each position in a ring is `[longitude, latitude]`. The last point must repeat the first point to close the ring.

### 7.6. Polygon with a hole

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [105.80, 21.00],
      [105.90, 21.00],
      [105.90, 21.10],
      [105.80, 21.10],
      [105.80, 21.00]
    ],
    [
      [105.83, 21.03],
      [105.87, 21.03],
      [105.87, 21.07],
      [105.83, 21.07],
      [105.83, 21.03]
    ]
  ]
}
```

The second ring is a hole. A document lying inside the hole is not considered inside the covered area of the polygon.

### 7.7. MultiPolygon

```json
{
  "type": "MultiPolygon",
  "coordinates": [
    [
      [
        [105.80, 21.00],
        [105.90, 21.00],
        [105.90, 21.10],
        [105.80, 21.10],
        [105.80, 21.00]
      ]
    ],
    [
      [
        [106.00, 21.00],
        [106.10, 21.00],
        [106.10, 21.10],
        [106.00, 21.10],
        [106.00, 21.00]
      ]
    ]
  ]
}
```

A MultiPolygon contains multiple polygons, such as an administrative region composed of non-contiguous areas.

### 7.8. GeometryCollection

```json
{
  "type": "GeometryCollection",
  "geometries": [
    {
      "type": "Point",
      "coordinates": [105.8342, 21.0278]
    },
    {
      "type": "LineString",
      "coordinates": [
        [105.80, 21.00],
        [105.90, 21.10]
      ]
    }
  ]
}
```

GeometryCollection groups multiple geometries into one structure. Before indexing, verify the geometry type and support in the Elasticsearch version being used.

## 8. Linear ring rules and orientation

A valid Polygon must follow the ring structure:

1. A ring has at least four positions.
2. The first and last positions are identical to close the ring.
3. All positions are in longitude, latitude order.
4. The outer ring describes the polygon boundary.
5. Inner rings describe areas excluded from the polygon.

### 8.1. Closing the ring

Unclosed ring:

```json
[
  [105.80, 21.00],
  [105.90, 21.00],
  [105.90, 21.10],
  [105.80, 21.10]
]
```

Closed ring:

```json
[
  [105.80, 21.00],
  [105.90, 21.00],
  [105.90, 21.10],
  [105.80, 21.10],
  [105.80, 21.00]
]
```

Do not omit the final point just because it duplicates the first point. It is part of the linear ring structure.

### 8.2. GeoJSON right-hand rule

RFC 7946 specifies ring orientation according to the right-hand rule:

- The outer ring of a polygon goes counterclockwise.
- Hole rings go clockwise.

Some older GIS software may produce rings in the opposite direction. Normalize geometries at the source or configure a compatible orientation when using Elasticsearch. Do not skip pipeline validation by relying on a tool to auto-fix rings.

### 8.3. Self-intersection and invalid polygons

A self-intersecting ring or invalid geometry can be rejected or produce unexpected results. Check topology before indexing, especially for polygons drawn by users on a map.

Common errors:

- Unclosed ring.
- Ring with too few points.
- Two edges intersecting each other.
- Hole located outside the outer ring.
- Ring oriented differently than expected.
- Swapped longitude/latitude order.
- Coordinates containing NaN, Infinity, or null.

## 9. GeoJSON Geometry, Feature, and FeatureCollection

GeoJSON has outer wrapper structures:

- **Geometry:** describes the shape.
- **Feature:** contains a geometry and a `properties` object.
- **FeatureCollection:** contains a list of Features.

Example Feature:

```json
{
  "type": "Feature",
  "id": "place-001",
  "properties": {
    "name": "Sample place",
    "category": "landmark"
  },
  "geometry": {
    "type": "Point",
    "coordinates": [105.8342, 21.0278]
  }
}
```

When storing in Elasticsearch, the information is usually separated:

- `geometry` goes into a `geo_point` or `geo_shape` field.
- `properties` go into regular fields such as `name`, `category`, `place_id`.
- `id` can be used as the document ID or a keyword field.

Do not assume every geo field API accepts a full Feature or FeatureCollection wrapper. For a mapped geo field, pass only the appropriate geometry object to that field.

### 9.1. FeatureCollection

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "place_id": "HN-01",
        "name": "Sample point in Hanoi"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [105.8342, 21.0278]
      }
    },
    {
      "type": "Feature",
      "properties": {
        "place_id": "HCM-01",
        "name": "Sample point in Ho Chi Minh City"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [106.7009, 10.7769]
      }
    }
  ]
}
```

FeatureCollection is a useful container for exchanging data. During ingestion, split each Feature into a separate document according to the designed index model. With the Bulk API, each document needs a corresponding action/source pair.

## 10. GeoJSON and WKT

Elasticsearch supports GeoJSON and Well-Known Text (WKT) for geo shape operations. Both require understanding coordinate order.

GeoJSON Point:

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

WKT Point:

```text
POINT (105.8342 21.0278)
```

In WKT, the coordinate order is `X Y`, which for geographic data normally corresponds to `longitude latitude`.

### 10.1. WKT is not the same as geo_point string

Do not confuse the two formats:

- Geo point string: `"21.0278,105.8342"` (`lat,lon`).
- WKT: `POINT (105.8342 21.0278)` (`lon lat`).

The delimiter and structure differ. Do not use the parser of one format to generate strings for the other.

### 10.2. When to use WKT?

WKT is suitable when the source data or GIS tool already exports geometries in Well-Known Text format. It is also useful in systems that need to represent shapes as strings.

When using WKT, check the X/Y order, coordinate system, and geometry support in your Elasticsearch version. Do not feed a metric projected CRS into WKT expecting Elasticsearch to convert it to WGS84 automatically.

## 11. Choosing geo_point or geo_shape?

The two mapping types serve different needs:

| Criterion | geo_point | geo_shape |
| --- | --- | --- |
| Representation | A point location | Line, region, or complex geometry |
| Examples | Store, vehicle, sensor | District boundary, route, delivery zone |
| Input data | Lat/lon, array, GeoJSON Point, geohash | GeoJSON geometry, WKT, and supported formats |
| Queries | Distance, bounding box, polygon filter | Relations between shapes and geometries |
| Data size | Usually smaller | Can be significantly larger |
| Use when | Entity has a single coordinate | Entity has a geometry or coverage area |

### 11.1. geo_point for a single location

```http
PUT /places-geo-lab/_mapping
{
  "properties": {
    "location": {
      "type": "geo_point"
    }
  }
}
```

`geo_point` is suitable for searching near a point or sorting by distance.

### 11.2. geo_shape for regions or routes

Create a zones index:

```http
PUT /delivery-zones-geo-lab
{
  "mappings": {
    "properties": {
      "zone_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}
```

Index a polygon:

```http
PUT /delivery-zones-geo-lab/_doc/zone-hn-01
{
  "zone_id": "HN-01",
  "name": "Sample delivery zone",
  "boundary": {
    "type": "Polygon",
    "coordinates": [
      [
        [105.80, 21.00],
        [105.90, 21.00],
        [105.90, 21.10],
        [105.80, 21.10],
        [105.80, 21.00]
      ]
    ]
  }
}
```

All polygon coordinates follow longitude, latitude.

### 11.3. Do not use geo_shape just because data comes from GeoJSON

If the GeoJSON only contains Points, `geo_point` is usually simpler and more efficient. Choose the mapping based on the semantics of the data, not merely the input file format.

## 12. Mapping parameters and data control

Geo fields have several mapping options that help control how coordinates are handled. Exact option names and behaviors should be checked against your deployed Elasticsearch version.

Common options:

- `ignore_malformed`: controls how invalid geo values are handled.
- `ignore_z_value`: controls accepting or ignoring the third component.
- `orientation`: specifies polygon ring orientation for `geo_shape` in supported cases.

### 12.1. ignore_malformed

By default, malformed or out-of-range coordinates may cause a document to be rejected. If `ignore_malformed` is enabled, some invalid values may be ignored or processed according to the field's semantics.

Do not enable this option just to silence pipeline errors. If location is required data, reject invalid records and log errors to fix the source.

### 12.2. ignore_z_value

If a source sends 3D positions while business logic only needs 2D, decide clearly how to handle the third component. Do not let altitude be mistaken for longitude or latitude due to a buggy serializer.

### 12.3. orientation

GeoJSON has ring orientation rules. The `geo_shape` mapping can configure an orientation matching the geometry data. Normalize rings upstream and use a consistent configuration across the entire index.

### 12.4. Do not use mapping options instead of business validation

Mapping only handles index structure. It does not know whether a coordinate matches the address the user entered, whether a point lies inside a business region, or whether the data source is trustworthy.

Validation must happen in the API/ingest layer before sending documents.

## 13. Coordinate normalization flow in the application layer

A safe ingestion pipeline can consist of:

1. Receive coordinates and source metadata.
2. Identify the data's CRS.
3. Transform to WGS84 if necessary.
4. Normalize into an object with named `latitude` and `longitude` fields.
5. Validate numeric type, finite values, and ranges.
6. Convert to Elasticsearch/GeoJSON format in the proper order.
7. Index documents and check per-item errors.
8. Store source and update timestamp for auditing.

### 13.1. Use an internal object with clear names

Example application-layer structure:

```json
{
  "latitude": 21.0278,
  "longitude": 105.8342
}
```

This object is readable and reduces confusion. When producing GeoJSON, the serializer must emit `[longitude, latitude]`.

### 13.2. Separate adapters for each format

Do not use a single two-element array for every API. Create clearly named adapters:

```text
toElasticsearchGeoPointObject(latitude, longitude)
toElasticsearchGeoPointString(latitude, longitude)
toGeoJsonCoordinates(longitude, latitude)
toWktPoint(longitude, latitude)
```

Function names that state parameter order explicitly help code reviews catch axis-reversal bugs.

### 13.3. Validate numeric values

Reject:

- Strings that cannot be parsed as numbers.
- Null when location is required.
- NaN or Infinity.
- Latitude outside [-90, 90].
- Longitude outside [-180, 180].
- Unknown CRS.
- Unconverted projected data.

Do not silently clamp invalid values to the boundaries 90 or 180; clamping can turn bad data into fake valid locations.

### 13.4. Do not round prematurely

Rounding longitude/latitude can reduce location precision. Only round when business rules require it, such as obscuring exact user locations or reducing detail for display.

If raw coordinates are needed for auditing, store the original source value separately from the transformed version.

## 14. Common errors when importing GeoJSON

| Error | Example | Consequence | Fix |
| --- | --- | --- | --- |
| Swapped longitude/latitude | [21.0278, 105.8342] | Wrong point or out-of-range latitude | Normalize to [lon, lat] |
| Treating lat,lon string like GeoJSON | "21.0278,105.8342" converted into array in same order | Swapped point | Parse per schema then serialize in proper format |
| Using EPSG:3857 directly | X/Y in meters | Incorrect coordinates | Transform to WGS84 |
| Confusing X/Y from GIS library | X is not lon | Wrong point location | Check CRS and axis order |
| Unclosed polygon ring | Last point differs from first | Invalid or rejected geometry | Repeat the first point |
| Ring with too few points | Two or three positions | Invalid polygon | Ensure ring has at least four positions |
| Confusing Feature with Geometry | Passing whole wrapper into geo field | Mapping parse error | Extract the geometry part |
| Confusing altitude with second coordinate | [lon, altitude] | Wrong latitude | Use [lon, lat, altitude] |
| MultiPolygon nested at wrong level | Missing an enclosing array | Parser fails to recognize structure | Verify nesting per GeoJSON spec |
| Field name mismatch with mapping | `coordinates` instead of `location` | Geo field not indexed as expected | Check mapping and document shape |

## 15. Verifying data after indexing

After indexing a document, inspect `_source`:

```http
GET /places-geo-lab/_doc/hanoi-01
```

`_source` shows the stored JSON. However, `_source` only reflects stored data; it does not prove the point was interpreted correctly geographically.

### 15.1. Check mapping

```http
GET /places-geo-lab/_mapping
```

Confirm the field is `geo_point` or `geo_shape` as intended.

### 15.2. Verify with geo_distance

Search for points within a radius around a reference location:

```http
POST /places-geo-lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {
        "lat": 21.0278,
        "lon": 105.8342
      }
    }
  }
}
```

If the Hanoi document was indexed properly, the point near the reference coordinate will be returned. This is a more useful behavioral check than just looking at `_source`.

### 15.3. Verify with bounding box

```http
POST /places-geo-lab/_search
{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 21.10,
          "lon": 105.80
        },
        "bottom_right": {
          "lat": 20.95,
          "lon": 105.95
        }
      }
    }
  }
}
```

In a bounding box, values are placed in `lat` and `lon` objects, so there is no array order to guess.

### 15.4. Sort by distance

```http
POST /places-geo-lab/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 21.0278,
          "lon": 105.8342
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
```

Nearest results appear first. In production applications, combine business filters, size limits, and source filtering to avoid returning unnecessary data.

## 16. Basic geo_shape query

With `geo_shape`, you can check the relation between a query geometry and an indexed shape.

Example finding zones intersecting a query polygon:

```http
POST /delivery-zones-geo-lab/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [105.82, 21.02],
              [105.88, 21.02],
              [105.88, 21.08],
              [105.82, 21.08],
              [105.82, 21.02]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

`intersects` is the commonly used default relation. Supported relations depend on the geometry type and Elasticsearch version; check the corresponding documentation before choosing `within`, `contains`, or `disjoint`.

### 16.1. Distinguishing point queries and shape queries

- `geo_distance` on `geo_point` returns points within a distance.
- `geo_bounding_box` on `geo_point` filters points inside a coordinate box.
- `geo_shape` query compares a query geometry with an indexed shape.
- `geo_distance` does not replace checking whether a route or polygon intersects a region.

Choose the query based on the geometry of the data.

## 17. GeoJSON and the antimeridian

The 180-degree meridian is also called the International Date Line. A shape crossing this region can be interpreted along the long way around if the geometry is not represented appropriately.

For example, a short path from longitude 179 to -179 actually crosses the antimeridian rather than wrapping almost completely around the globe in the opposite direction.

When data may cross the antimeridian:

- Check the geometry splitting rules of the source.
- Split the geometry into appropriate parts if needed.
- Do not interpolate a straight line in longitude without understanding the geographic semantics.
- Verify results with a map or an independent GIS library.
- Test shape queries on the cluster with representative geometries.

For global geospatial data, this is an important edge case. An example confined within Vietnam is not enough to test behavior at the 180-degree meridian.

## 18. GeoJSON in ingest pipelines and the Bulk API

When receiving a FeatureCollection from a GIS system, you usually need to split each feature into a document.

Example source Feature:

```json
{
  "type": "Feature",
  "id": "shop-001",
  "properties": {
    "name": "Sample Store",
    "category": "retail"
  },
  "geometry": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
```

Normalized Elasticsearch document:

```json
{
  "place_id": "shop-001",
  "name": "Sample Store",
  "category": "retail",
  "location": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
```

Bulk NDJSON:

```http
POST /places-geo-lab/_bulk?refresh=wait_for
{"index":{"_id":"shop-001"}}
{"place_id":"shop-001","name":"Sample Store","category":"retail","location":{"type":"Point","coordinates":[106.7009,10.7769]}}
```

The Bulk API returns per-item results. A successful HTTP request does not mean every document was indexed successfully. Always check the `errors` flag and per-item errors.

### 18.1. Do not send an entire FeatureCollection into a single geo field

A FeatureCollection is a list of multiple Features, not a single geometry. Split each feature into a document or transform it into an appropriate geometry model before indexing.

### 18.2. Keep properties separate from geometry

Fields such as `name`, `category`, `opening_hours`, `tenant_id`, or `source_id` should be regular fields according to your business mapping. Do not cram metadata into the `coordinates` array.

### 18.3. Store source CRS and transform metadata

If data is transformed from a projected CRS to WGS84, store metadata about the source and transform pipeline in an administrative/audit layer when needed. This helps trace inaccuracies or changes in the data source.

## 19. Java and Spring Data Elasticsearch integration

In Java, use clearly named data types for latitude and longitude, then convert in the Elasticsearch adapter.

Pseudocode:

```java
record GeographicCoordinate(double latitude, double longitude) {
    GeographicCoordinate {
        if (!Double.isFinite(latitude) || latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException("Invalid latitude");
        }
        if (!Double.isFinite(longitude) || longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("Invalid longitude");
        }
    }
}

Map<String, Object> toGeoPointObject(GeographicCoordinate point) {
    return Map.of(
        "lat", point.latitude(),
        "lon", point.longitude()
    );
}

List<Double> toGeoJsonCoordinates(GeographicCoordinate point) {
    return List.of(
        point.longitude(),
        point.latitude()
    );
}
```

This is pseudocode illustrating conversion rules. In an actual Java project, use a class or record suited to your JDK version.

### 19.1. Using Spring Data GeoPoint

Spring Data Elasticsearch has a `GeoPoint` type in its geo package. Instantiation and mapping can vary by library version; check the constructors and getters of the dependency you are using.

An important principle is never passing two unlabeled numbers in an arbitrary order. If the API takes `lat, lon`, call it in that order; if the serializer creates GeoJSON, the output must be `[lon, lat]`.

### 19.2. Defining an entity

General example of an entity structure:

```java
@Document(indexName = "places")
class PlaceDocument {
    @Id
    private String placeId;

    private String name;

    private GeoPoint location;
}
```

This is a conceptual example; package imports, annotations, and `GeoPoint` mapping depend on your Spring Data Elasticsearch version.

### 19.3. Testing serialization

Write unit tests for the adapter:

- Input latitude 21.0278, longitude 105.8342.
- Expected GeoJSON array `[105.8342, 21.0278]`.
- Expected geo point object `lat=21.0278, lon=105.8342`.
- Reject latitude 105.8342.
- Reject longitude 200.
- Reject NaN and Infinity.

Serialization tests are important because swapped-coordinate bugs might not cause the Elasticsearch request to fail.

## 20. Hands-on lab

The lab creates a places index, indexes points in multiple formats, creates a delivery zone polygon, and tests geospatial queries.

### Exercise A — Create geo_point mapping

```http
PUT /places-coordinate-lab
{
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "location": {
        "type": "geo_point"
      }
    }
  }
}
```

### Exercise B — Index the same location in multiple formats

Create separate documents with the same coordinates:

```http
PUT /places-coordinate-lab/_doc/object-format
{
  "place_id": "object-format",
  "name": "Object format",
  "location": {
    "lat": 21.0278,
    "lon": 105.8342
  }
}

PUT /places-coordinate-lab/_doc/string-format
{
  "place_id": "string-format",
  "name": "String format",
  "location": "21.0278,105.8342"
}

PUT /places-coordinate-lab/_doc/array-format
{
  "place_id": "array-format",
  "name": "Array format",
  "location": [105.8342, 21.0278]
}

PUT /places-coordinate-lab/_doc/geojson-format
{
  "place_id": "geojson-format",
  "name": "GeoJSON format",
  "location": {
    "type": "Point",
    "coordinates": [105.8342, 21.0278]
  }
}
```

These documents represent the exact same location. Use `geo_distance` around this point to verify they are all found within a suitably small radius.

### Exercise C — Test a swapped array

Index a test document with the array `[21.0278, 105.8342]`. Elasticsearch may reject it because latitude is out of range, or the data may be misinterpreted if both values fall within valid bounds.

Do not use invalid data in production indices. Record the error and explain why arrays require `[lon, lat]`.

### Exercise D — Create a geo_shape polygon

```http
PUT /zones-coordinate-lab
{
  "mappings": {
    "properties": {
      "zone_id": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}

PUT /zones-coordinate-lab/_doc/zone-01
{
  "zone_id": "ZONE-01",
  "boundary": {
    "type": "Polygon",
    "coordinates": [
      [
        [105.80, 21.00],
        [105.90, 21.00],
        [105.90, 21.10],
        [105.80, 21.10],
        [105.80, 21.00]
      ]
    ]
  }
}
```

Verify that the ring is closed and all positions are in longitude-latitude order.

### Exercise E — Run a geo_distance query

Find points within a 5 km radius around the sample point. Compare results across array, string, and object coordinates.

### Exercise F — Run a geo_shape query

Use a small query polygon to test the `intersects` relation against the indexed zone. Record whether the document matches.

### Exercise G — Inspect a GeoJSON FeatureCollection

Split two Features into two documents. Keep properties in regular fields and pass only the geometry to the geo field.

### Exercise H — Test the Java adapter

Write tests for objects and GeoJSON arrays. Include boundary values latitude -90, latitude 90, longitude -180, longitude 180, along with invalid values.

### Exercise I — Record results

| Case | Input | Indexing result | Expected location/query |
| --- | --- | --- | --- |
| Object lat/lon | … | … | … |
| String lat,lon | … | … | … |
| Array lon,lat | … | … | … |
| GeoJSON Point | … | … | … |
| Polygon ring | … | … | … |
| Swapped array | … | … | … |

Record actual responses from the cluster rather than guessing results.

## 21. Production checklist for geospatial data

- [ ] Identify the CRS of the data source.
- [ ] Transform projected data to WGS84 when needed.
- [ ] Use an internal convention with explicit `latitude` and `longitude` names.
- [ ] Validate latitude is within [-90, 90].
- [ ] Validate longitude is within [-180, 180].
- [ ] Validate finite numbers and null values.
- [ ] Use `[longitude, latitude]` for GeoJSON and `geo_point` arrays.
- [ ] Use `lat,lon` for `geo_point` strings.
- [ ] Use `lat`/`lon` objects when clarity is preferred.
- [ ] Choose `geo_point` for points and `geo_shape` for lines/regions.
- [ ] Close polygon rings and verify topology.
- [ ] Normalize orientation according to GeoJSON rules.
- [ ] Separate Feature properties from geometry.
- [ ] Check every item in Bulk API responses.
- [ ] Test serializers with representative coordinates and boundary values.
- [ ] Verify with `geo_distance` or `geo_shape` queries.
- [ ] Check antimeridian handling if data is global.
- [ ] Record source and transformation pipeline details when auditing is needed.

## 22. Self-check questions

1. How do longitude and latitude differ?
2. What is the valid range for longitude?
3. What is the valid range for latitude?
4. How are WGS84 and EPSG:4326 related?
5. How does GeoJSON define coordinate order?
6. Why do some EPSG documents confuse users about axis order?
7. What order does a `geo_point` string use?
8. What order does a `geo_point` array use?
9. What order does a GeoJSON Point use?
10. Why is a `lat`/`lon` object easier to read than an array?
11. When do you use `geo_point` and when do you use `geo_shape`?
12. What closure condition does a Polygon ring require?
13. What roles do the outer ring and inner ring play?
14. How does the right-hand rule define ring orientation?
15. How does a Feature differ from a Geometry?
16. Why shouldn't an entire FeatureCollection be put into a single geo field?
17. What coordinate order does WKT Point use?
18. Why can't EPSG:3857 be sent directly as longitude/latitude?
19. Does `ignore_malformed` replace business validation?
20. What needs to be checked before indexing a geometry?

**Remember:** Always determine the CRS and axis convention before ingesting. GeoJSON and `geo_point` arrays use `[longitude, latitude]`; `geo_point` strings use `latitude,longitude`; `geo_point` objects use `lat`/`lon` keys. Choose `geo_point` for single locations and `geo_shape` for lines/regions. Validate ranges, rings, orientation, and serialization at the application layer to prevent invalid coordinates from being indexed successfully yet pointing to the wrong location.
