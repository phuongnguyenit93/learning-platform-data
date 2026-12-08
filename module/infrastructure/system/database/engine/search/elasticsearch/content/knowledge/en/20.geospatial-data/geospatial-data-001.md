# Mapping geo_point and geo_shape

Elasticsearch has two important geospatial data types: **`geo_point`** for storing a single coordinate or multiple points, and **`geo_shape`** for storing geometries such as lines, regions, polygons, or geometry collections. Choosing the right mapping type helps query locations, find the nearest points, check whether a point lies inside a service area, or determine whether two regions intersect.

This lesson belongs to the **Geospatial Data** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content progresses from the WGS-84 coordinate system, latitude/longitude order, point representations, GeoJSON, and WKT to mapping, indexing, distance queries, bounding boxes, and spatial relations. The lab builds a places index with store coordinates and service areas, then queries it using the REST API, Java API Client, and Spring Data Elasticsearch.

A very common mistake is reversing coordinate order: applications often represent points as `latitude, longitude`, whereas GeoJSON, WKT, and Elasticsearch coordinate arrays use `longitude, latitude`. Clearly define the format at each data boundary before indexing.

## 1. When to use geo_point vs. geo_shape?

The two mapping types serve different forms of data:

| Criterion | `geo_point` | `geo_shape` |
| --- | --- | --- |
| Data | A single point or an array of points | Point, line, polygon, multipolygon, geometry collection, envelope |
| Examples | Store, device, or driver locations | District boundaries, delivery zones, routes, restricted areas |
| Common queries | Distance, bounding box, distance sorting | Intersect, within, contains, bounding box, distance |
| Input structure | Object, array, string, GeoJSON, WKT, geohash | GeoJSON or WKT |
| Analytics | Distance, geo grid, distance sorting, geo line | Geo grid and spatial relations on geometries |
| Data cost | Generally lighter for single points | Depends on vertex count and geometric complexity |

Examples:

- Finding stores within a 2 km radius of a customer: use `geo_point`.
- Sorting stores from nearest to farthest: use `geo_point`.
- Checking if a delivery point lies inside a service area polygon: use `geo_shape` for the polygon; a `geo_point` field can be queried using a `geo_shape` query.
- Finding delivery zones that intersect with a planning zone: use `geo_shape`.
- Storing a vehicle route or area boundary: use `geo_shape`.

If the data consists only of point coordinates, `geo_point` is usually the natural choice. `geo_shape` can also store a Point, but should only be chosen when a unified geometric model or complex shapes are needed.

### 1.1. Geospatial data model

~~~mermaid
flowchart TD
    A["Source data"] --> B{"Geometry type?"}
    B -->|Point coordinates| C["geo_point"]
    B -->|Line / region / polygon| D["geo_shape"]
    C --> E["geo_distance / geo_bounding_box"]
    C --> F["Distance sort / geo grid"]
    D --> G["geo_shape relation"]
    D --> H["geo_distance / geo grid"]
    E --> I["Search results"]
    F --> I
    G --> I
    H --> I
~~~

## 2. Coordinate system and latitude, longitude order

Elasticsearch uses the **WGS-84** geographic coordinate system for `geo_point` and `geo_shape`. A point is defined by:

- Latitude: range from -90 to 90 degrees.
- Longitude: range from -180 to 180 degrees.

Latitude indicates north/south position; longitude indicates east/west position.

### 2.1. Coordinate order rules

Distinguish between the two conventions:

| Data format | Order |
| --- | --- |
| Keyed object | `lat` and `lon` by key name |
| Convenient `geo_point` string | `"lat,lon"` |
| Coordinate array | `[lon, lat]` |
| GeoJSON | `[longitude, latitude]` |
| WKT | `POINT(longitude latitude)` |
| Geohash | Geohash string encoding both coordinates |

Example of an illustrative point in Ho Chi Minh City:

~~~json
{
  "lat": 10.7769,
  "lon": 106.7009
}
~~~

Equivalent forms:

~~~json
{
  "location_object": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "location_array": [106.7009, 10.7769],
  "location_string": "10.7769,106.7009",
  "location_geojson": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  },
  "location_wkt": "POINT (106.7009 10.7769)"
}
~~~

These are illustrative representations for the same location. In a real document, use a single `location` field with one input format; do not store all five fields as above unless there is a specific reason to store the raw payload.

### 2.2. Why swapping coordinates is dangerous

If `[10.7769, 106.7009]` is sent to Elasticsearch, the system interprets:

- Longitude = 10.7769.
- Latitude = 106.7009.

Because latitude exceeds 90, the data may be rejected by default. However, in some regions, both numbers fall within valid ranges; when coordinates are swapped, the document is still indexed but placed at a completely different location.

Do not rely on Elasticsearch always detecting swapped coordinates. Instead:

1. Standardize a single input convention for the API.
2. Use explicit property names like `latitude` and `longitude` in DTOs.
3. Convert to GeoJSON/array in the correct order in a single mapping layer.
4. Validate coordinate ranges before sending bulk requests.
5. Write tests with a known point to detect swapped axes.

### 2.3. Coordinate systems other than WGS-84

GIS data may come from UTM, VN-2000, or another projected coordinate system. You cannot send those coordinate pairs directly into `geo_point` or `geo_shape` and expect Elasticsearch to reproject them automatically.

Convert data to WGS-84 longitude/latitude in the ETL or application layer before indexing. Store metadata about the source CRS if auditing or re-conversion is needed. Do not simply rename two X/Y fields to lon/lat; you must perform a coordinate transformation appropriate for the datum and zone.

## 3. Mapping geo_point

To search by location, the field must be explicitly declared as `geo_point`:

~~~http
PUT /places-geo-point-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "keyword" },
      "city": { "type": "keyword" },
      "location": { "type": "geo_point" }
    }
  }
}
~~~

Once the mapping exists, Elasticsearch can index coordinates and support spatial queries, distance sorting, geo aggregations, and scripts. Avoid letting coordinate fields be dynamically mapped as regular objects if the application needs geo queries.

### 3.1. Six geo_point input formats

Elasticsearch supports the following representations:

**Object with lat/lon**

~~~json
{
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
~~~

**Array [lon, lat]**

~~~json
{
  "location": [106.7009, 10.7769]
}
~~~

**String "lat,lon"**

~~~json
{
  "location": "10.7769,106.7009"
}
~~~

**GeoJSON Point**

~~~json
{
  "location": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
~~~

**WKT POINT**

~~~json
{
  "location": "POINT (106.7009 10.7769)"
}
~~~

**Geohash**

~~~json
{
  "location": "w3gv7"
}
~~~

A Geohash is a Base32 string encoding interleaved latitude/longitude bits. The longer the string, the smaller the geographic cell and the higher the precision. Elasticsearch only uses up to the first 12 characters for indexing; adding characters beyond that limit does not increase precision.

In public APIs, choose one standard format—usually a `{lat, lon}` object or GeoJSON—to reduce the risk of mixing up order. Other convenience formats are useful when importing legacy data or integrating external sources.

### 3.2. A document with multiple points

A `geo_point` field can accept multiple points:

~~~json
{
  "name": "Order with multiple pickup/drop-off points",
  "locations": [
    { "lat": 10.7769, "lon": 106.7009 },
    { "lat": 10.7810, "lon": 106.6950 }
  ]
}
~~~

Mapping declaration:

~~~json
{
  "properties": {
    "locations": {
      "type": "geo_point"
    }
  }
}
~~~

When querying by distance, a document is considered a match if at least one of its points satisfies the condition. For distance sorting on a multi-point field, specify an appropriate `mode` (for example, `min` to pick the nearest point).

### 3.3. Mapping parameters of geo_point

| Parameter | Default | Meaning |
| --- | --- | --- |
| `ignore_malformed` | `false` | Rejects documents with invalid coordinates; if enabled, syntactically valid coordinates outside the valid range may be normalized into the valid range |
| `ignore_z_value` | `true` | Accepts 3D points in source but only indexes lat/lon; if `false`, data with more than two dimensions is rejected |
| `index` | `true` | Enables index structures for fast querying; if `false`, the field can still be queried via doc values, though slower |
| `null_value` | None | Replaces explicit `null` values with a configured coordinate; by default `null` is treated as a missing field |

Example:

~~~json
{
  "properties": {
    "location": {
      "type": "geo_point",
      "ignore_malformed": false,
      "ignore_z_value": false,
      "index": true
    }
  }
}
~~~

`ignore_malformed: true` has special behavior for out-of-range coordinates: Elasticsearch may normalize the values for indexing. The source may still retain the original values while the indexed values are normalized. This can easily cause confusion between source and query results.

In business systems, validate coordinates before indexing and leave invalid data rejected by default. Only enable `ignore_malformed` when there is a clear handling policy and you can monitor the number of ignored or normalized documents.

## 4. Mapping geo_shape

`geo_shape` is used for complex geographic geometries. The field must be explicitly declared:

~~~http
PUT /service-zones-geo-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "zone_id": { "type": "keyword" },
      "name": { "type": "keyword" },
      "geometry": { "type": "geo_shape" }
    }
  }
}
~~~

`geo_shape` accepts data in **GeoJSON** or **Well-Known Text (WKT)**. Elasticsearch uses the WGS-84 coordinate system and longitude, latitude order for coordinate arrays.

### 4.1. Supported geometries

| GeoJSON | WKT | Purpose |
| --- | --- | --- |
| `Point` | `POINT` | A single location |
| `LineString` | `LINESTRING` | A path consisting of at least two points |
| `Polygon` | `POLYGON` | A region with a closed boundary, optionally with holes |
| `MultiPoint` | `MULTIPOINT` | A set of discrete points |
| `MultiLineString` | `MULTILINESTRING` | Multiple independent lines |
| `MultiPolygon` | `MULTIPOLYGON` | Multiple polygon regions |
| `GeometryCollection` | `GEOMETRYCOLLECTION` | A collection of multiple geometry types |
| `envelope` | `BBOX` | A rectangle defined by two opposite corners |

Every GeoJSON geometry has a `type`. Coordinate-based geometries use `coordinates`; `GeometryCollection` specifically uses a `geometries` array containing component geometries, rather than `coordinates` like a polygon.

### 4.2. Point

~~~json
{
  "geometry": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
~~~

Equivalent WKT:

~~~json
{
  "geometry": "POINT (106.7009 10.7769)"
}
~~~

### 4.3. LineString

A LineString requires at least two coordinates:

~~~json
{
  "geometry": {
    "type": "LineString",
    "coordinates": [
      [106.7009, 10.7769],
      [106.7050, 10.7800],
      [106.7100, 10.7830]
    ]
  }
}
~~~

WKT:

~~~json
{
  "geometry": "LINESTRING (106.7009 10.7769, 106.7050 10.7800, 106.7100 10.7830)"
}
~~~

Two points form a line segment; multiple points form a polyline. Elasticsearch stores the geometry for spatial relation queries; it does not infer valid traffic routes or travel times.

### 4.4. Polygon and closed rings

A GeoJSON Polygon has an array of rings:

- The first ring is the outer ring.
- Subsequent rings are inner rings (holes inside the polygon).
- The first and last points of each ring must match.
- A Polygon has at least four coordinates in a simple ring: three vertices plus the repeated closing point.

Example:

~~~json
{
  "geometry": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6900, 10.7700],
        [106.7200, 10.7700],
        [106.7200, 10.7900],
        [106.6900, 10.7900],
        [106.6900, 10.7700]
      ]
    ]
  }
}
~~~

Polygon with a hole:

~~~json
{
  "geometry": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6800, 10.7600],
        [106.7400, 10.7600],
        [106.7400, 10.8100],
        [106.6800, 10.8100],
        [106.6800, 10.7600]
      ],
      [
        [106.7000, 10.7800],
        [106.7100, 10.7800],
        [106.7100, 10.7900],
        [106.7000, 10.7900],
        [106.7000, 10.7800]
      ]
    ]
  }
}
~~~

The second ring is a hole inside the polygon. Verify ring order and topology with a GIS tool before indexing large datasets.

### 4.5. MultiPolygon, MultiLineString, and GeometryCollection

MultiPolygon is used when a single entity consists of multiple disjoint regions:

~~~json
{
  "geometry": {
    "type": "MultiPolygon",
    "coordinates": [
      [
        [
          [106.68, 10.76],
          [106.70, 10.76],
          [106.70, 10.78],
          [106.68, 10.78],
          [106.68, 10.76]
        ]
      ],
      [
        [
          [106.72, 10.78],
          [106.74, 10.78],
          [106.74, 10.80],
          [106.72, 10.80],
          [106.72, 10.78]
        ]
      ]
    ]
  }
}
~~~

MultiLineString stores multiple lines:

~~~json
{
  "geometry": {
    "type": "MultiLineString",
    "coordinates": [
      [[106.69, 10.77], [106.70, 10.78]],
      [[106.72, 10.79], [106.73, 10.80]]
    ]
  }
}
~~~

GeometryCollection allows mixing multiple geometry types:

~~~json
{
  "geometry": {
    "type": "GeometryCollection",
    "geometries": [
      {
        "type": "Point",
        "coordinates": [106.7009, 10.7769]
      },
      {
        "type": "LineString",
        "coordinates": [
          [106.7009, 10.7769],
          [106.7050, 10.7800]
        ]
      }
    ]
  }
}
~~~

Only use a collection when the business domain genuinely requires a single field containing multiple geometry types. If different queries, permissions, or data lifecycles are needed, separate geometries are usually easier to manage.

### 4.6. Envelope

Envelope represents a rectangle using two corners:

~~~json
{
  "geometry": {
    "type": "envelope",
    "coordinates": [
      [106.7400, 10.8100],
      [106.6800, 10.7600]
    ]
  }
}
~~~

The two points are the top-left corner and bottom-right corner respectively, following GeoJSON longitude/latitude order.

### 4.7. WKT

WKT is suitable when the data source already provides geometry strings:

~~~json
{
  "geometry": "POLYGON ((106.69 10.77, 106.72 10.77, 106.72 10.79, 106.69 10.79, 106.69 10.77))"
}
~~~

Elasticsearch's WKT uses X/Y order corresponding to longitude/latitude. Do not pass latitude before longitude out of habit when reading coordinates.

## 5. Polygon orientation and mapping parameters of geo_shape

Polygons have a vertex orientation. Elasticsearch uses orientation to determine how to interpret a polygon, especially when the polygon crosses the International Date Line.

### 5.1. orientation

Two basic orientations:

| Value | Direction | Equivalent names |
| --- | --- | --- |
| `RIGHT` | Counterclockwise | `right`, `counterclockwise`, `ccw` |
| `LEFT` | Clockwise | `left`, `clockwise`, `cw` |

The mapping `orientation` sets the default for WKT polygons. GeoJSON uses `RIGHT` orientation by default per the GeoJSON specification, regardless of the mapping `orientation`; orientation can be overridden per document when needed.

For ordinary polygons that do not cross the date line, orientation usually does not affect results. For polygons spanning 180 degrees or more in longitude, orientation can affect whether Elasticsearch interprets the polygon as crossing the date line. Use data normalized by a GIS library rather than guessing orientation.

### 5.2. Parameters of geo_shape

| Parameter | Default | Meaning |
| --- | --- | --- |
| `orientation` | `RIGHT` | Default orientation for WKT polygons |
| `ignore_malformed` | `false` | Ignores malformed shapes when enabled; rejects the document by default |
| `ignore_z_value` | `true` | Accepts 3D coordinates but only indexes the first two dimensions as lat/lon |
| `coerce` | `false` | If enabled, automatically closes unclosed polygon rings |
| `index` | `true` | Enables index structures for fast querying |
| `doc_values` | `true` | Stores columnar data to support aggregations/scripts |

Example:

~~~json
{
  "properties": {
    "service_area": {
      "type": "geo_shape",
      "orientation": "right",
      "ignore_malformed": false,
      "ignore_z_value": false,
      "coerce": false,
      "index": true,
      "doc_values": true
    }
  }
}
~~~

`coerce: true` can automatically close an unclosed linear ring, but it does not replace polygon topology validation. It does not fix every geometric error such as self-intersections, improperly nested rings, or incorrect CRS data.

### 5.3. How Elasticsearch indexes geo_shape

Elasticsearch decomposes geometries into a triangular mesh and indexes the geometric elements in a BKD structure. Processing cost for polygons/multipolygons depends heavily on the number of vertices. A polygon with hundreds of thousands of vertices can take much longer to index and query than simple polygons.

Therefore:

- Simplify geometries to a resolution appropriate for the business domain before indexing.
- Do not store centimeter-level detail if the application only needs district-level regions.
- Avoid duplicate vertices and invalid rings.
- Split very large geometries into manageable parts if necessary.
- Benchmark queries with realistically sized geometries.

## 6. Comparing geo_point and geo_shape in practice

| Use case | Suitable type | Reason |
| --- | --- | --- |
| Store with a single coordinate | `geo_point` | Simple proximity search and distance sorting |
| Driver sending multiple GPS pings | `geo_point` array or separate track model | Multiple locations over time |
| Delivery zone | `geo_shape` Polygon/MultiPolygon | Check whether a point lies inside a region |
| Bus route | `geo_shape` LineString | Query route intersections |
| District/county | `geo_shape` Polygon | Region queries and intersections |
| Single sensor location | `geo_point` | Single-point data |
| An entity only has a point but needs shape relation queries | `geo_point` can still be used with `geo_shape` query | Query geometry can be compared against a `geo_point` field |

A single document can contain both:

~~~json
{
  "name": "Transit Warehouse",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.69, 10.77],
        [106.72, 10.77],
        [106.72, 10.79],
        [106.69, 10.79],
        [106.69, 10.77]
      ]
    ]
  }
}
~~~

`location` is the representative position of the warehouse; `service_area` is the region the warehouse can serve. The two fields have different meanings and should not be merged into a single geometry if the application needs to search by both.

## 7. Basic geospatial queries

Geo queries are usually placed inside `bool.filter` when the goal is to restrict the document set by location rather than contributing to the relevance score.

### 7.1. geo_distance

Find documents with points within a radius:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "2km",
            "distance_type": "arc",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
~~~

`distance` can use units such as `m`, `km`, `mi`, `yd`. `distance_type`:

- `arc` (default): calculates along an arc on the Earth's surface, suitable for general geographic distances.
- `plane`: faster in some cases but less accurate over long distances and near the poles.

The query can be used with both `geo_point` and `geo_shape`. For documents with multiple points, the document matches if at least one point lies within the radius.

### 7.2. geo_bounding_box

Find documents whose geometry intersects a rectangle:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 10.7900,
          "lon": 106.6900
        },
        "bottom_right": {
          "lat": 10.7700,
          "lon": 106.7200
        }
      }
    }
  }
}
~~~

Bounding box can also be used with `geo_shape`. It is suitable when the UI has a map viewport and the backend needs to retrieve documents within the current view.

### 7.3. geo_shape query

The `geo_shape` query compares indexed geometries against a query geometry. Example of finding service areas intersecting a polygon:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.6950, 10.7720],
              [106.7100, 10.7720],
              [106.7100, 10.7850],
              [106.6950, 10.7850],
              [106.6950, 10.7720]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
~~~

The query shape can be sent inline as in the example, or reference a shape already indexed in another index using `indexed_shape` with `index`, `id`, `path`, and `routing` if needed.

### 7.4. Spatial relation

Relations compare the **geometry in the document** with the **query geometry**:

| Relation | Condition |
| --- | --- |
| `INTERSECTS` | The two geometries share at least one point; this is the default |
| `DISJOINT` | The two geometries share no points |
| `WITHIN` | The indexed geometry lies completely inside the query geometry |
| `CONTAINS` | The indexed geometry contains the entire query geometry |

~~~mermaid
flowchart TD
    A["Indexed geometry"] --> B{"Compared to query geometry"}
    B --> C["INTERSECTS: shares a part"]
    B --> D["DISJOINT: shares no part"]
    B --> E["WITHIN: indexed inside query"]
    B --> F["CONTAINS: indexed encloses query"]
~~~

Example using `within` to find service areas lying completely inside a planning zone:

~~~json
{
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "envelope",
          "coordinates": [
            [106.7500, 10.8200],
            [106.6700, 10.7400]
          ]
        },
        "relation": "within"
      }
    }
  }
}
~~~

Notes:

- `WITHIN` does not support line geometries.
- `WITHIN` and `CONTAINS` are evaluated on 2D longitude/latitude geometry.
- These relations are not great-circle distance measurements on an ellipsoid.
- If true surface distance on the Earth is needed, use `geo_distance`.
- If strict OGC semantics are required, test geometries and relations on the deployed version.

### 7.5. geo_polygon and choices for new code

Elasticsearch has a `geo_polygon` query to find points or shapes intersecting a polygon. However, the Geo Polygon query in the Java API Client was marked deprecated since 7.12 and `geo_shape` query is recommended instead. For new code, `geo_shape` describes polygons more clearly and supports more flexible relations.

## 8. Sorting by distance

A "nearest stores" page often requires sorting:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc",
        "mode": "min"
      }
    }
  ]
}
~~~

Options:

- `order: asc`: nearest first, farthest last.
- `unit`: distance unit in the sort value.
- `distance_type`: distance calculation method.
- `mode`: how to select distance when a document has multiple points; `min` is commonly used to pick the closest point.

Filters by category, active status, or access permissions can be combined in `bool.filter`, then sorted by distance.

## 9. Geo aggregation

With proper mapping, Elasticsearch can aggregate data by location:

- `geo_distance`: groups points into distance rings from a center.
- `geohash_grid`: divides space by geohash.
- `geotile_grid`: divides by Web Mercator map tiles, useful for map visualization.
- `geohex_grid`: divides by H3/hexagonal grid cells.
- `geo_bounds`: computes the bounding box covering the points.
- `geo_centroid`: computes the geographic centroid.
- `geo_line`: builds a path from points in sort order.

Example geotile grid:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "places_by_tile": {
      "geotile_grid": {
        "field": "location",
        "precision": 8
      }
    }
  }
}
~~~

The higher the `precision`, the smaller the tile and the more buckets produced. Limit precision, filter by viewport or time range, and cap bucket counts to avoid overly large aggregations.

## 10. Mapping and indexing: combined point and region example

Create an index with both store coordinates and service area polygons:

~~~http
PUT /places-geo-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "keyword" },
      "city": { "type": "keyword" },
      "category": { "type": "keyword" },
      "active": { "type": "boolean" },
      "location": { "type": "geo_point" },
      "service_area": {
        "type": "geo_shape",
        "orientation": "right"
      }
    }
  }
}
~~~

Index a store:

~~~http
PUT /places-geo-lab/_doc/store-1?refresh=true
Content-Type: application/json

{
  "name": "Store A",
  "city": "Ho Chi Minh City",
  "category": "grocery",
  "active": true,
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6900, 10.7700],
        [106.7200, 10.7700],
        [106.7200, 10.7900],
        [106.6900, 10.7900],
        [106.6900, 10.7700]
      ]
    ]
  }
}
~~~

Index a second store using an `[lon, lat]` array:

~~~http
PUT /places-geo-lab/_doc/store-2?refresh=true
Content-Type: application/json

{
  "name": "Store B",
  "city": "Ho Chi Minh City",
  "category": "pharmacy",
  "active": true,
  "location": [106.7250, 10.7850],
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.7200, 10.7800],
        [106.7400, 10.7800],
        [106.7400, 10.8000],
        [106.7200, 10.8000],
        [106.7200, 10.7800]
      ]
    ]
  }
}
~~~

Index a third store using a `lat,lon` string:

~~~http
PUT /places-geo-lab/_doc/store-3?refresh=true
Content-Type: application/json

{
  "name": "Store C",
  "city": "Ho Chi Minh City",
  "category": "grocery",
  "active": true,
  "location": "10.7650,106.6850",
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6800, 10.7600],
        [106.7000, 10.7600],
        [106.7000, 10.7800],
        [106.6800, 10.7800],
        [106.6800, 10.7600]
      ]
    ]
  }
}
~~~

These stores and service areas are illustrative lab data. When running the exercises, keep the coordinate convention consistent and use the same coordinate reference system.

## 11. Lab: querying geo_point and geo_shape

### Step 1. Verify mapping

~~~http
GET /places-geo-lab/_mapping
~~~

Check:

- `location.type` is `geo_point`.
- `service_area.type` is `geo_shape`.
- No geospatial field was dynamically mapped as a regular object.

### Step 2. Find stores within a radius

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } },
        {
          "geo_distance": {
            "distance": "1km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
~~~

Observe which stores are found within a 1 km radius from the center point. Change the radius to `2km` and `5km` and compare the hit counts.

### Step 3. Search within a bounding box

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 10.7900,
          "lon": 106.6900
        },
        "bottom_right": {
          "lat": 10.7700,
          "lon": 106.7200
        }
      }
    }
  }
}
~~~

Compare the bounding box with the radius. A bounding box is a rectangle; `geo_distance` is a circular area by distance. The two queries do not necessarily return the same set of documents.

### Step 4. Sort nearest stores

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "active": true
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
~~~

Inspect the hit order and the `sort` field in each hit. Distance sorting can be combined with other sort keys; the declared sort order determines priority.

### Step 5. Find service areas intersecting a query polygon

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.6950, 10.7720],
              [106.7100, 10.7720],
              [106.7100, 10.7850],
              [106.6950, 10.7850],
              [106.6950, 10.7720]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
~~~

Try replacing `relation` with `within`, `contains`, and `disjoint`. Read the relation in the direction of the indexed geometry relative to the query shape; do not infer solely from the relation name.

### Step 6. Check if a point lies inside a region

You can use a `geo_shape` query on a `geo_point` field `location`:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_shape": {
      "location": {
        "shape": {
          "type": "envelope",
          "coordinates": [
            [106.7200, 10.7900],
            [106.6900, 10.7700]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
~~~

This is how you check whether a point field intersects a query geometry. If the business requirement is to check the service area, select the polygon field instead of using the store's representative point coordinate.

### Step 7. Test invalid geometry

Create a document with an unclosed polygon when `coerce=false`, or an invalid coordinate. Observe the indexing error. Then enable `coerce` or `ignore_malformed` in a test index and compare the behavior.

Do not enable ignoring errors by default in production. Monitor `_ignored`, ingest logs, and error metrics to avoid silently losing geospatial data.

## 12. Java API Client integration

The Java API Client provides the `GeoLocation` type to represent a location in queries. Example of `geo_distance` with lat/lon coordinates:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.GeoLocation;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;

GeoLocation center = GeoLocation.of(g -> g
    .latlon(p -> p
        .lat(10.7769)
        .lon(106.7009)
    )
);

Query nearby = Query.of(q -> q
    .geoDistance(g -> g
        .field("location")
        .distance("2km")
        .location(center)
    )
);

SearchResponse<PlaceDocument> response = client.search(s -> s
        .index("places-geo-lab")
        .query(nearby)
        .size(20),
    PlaceDocument.class
);
~~~

`GeoLocation.latlon` uses explicit field names, reducing the risk of swapping order. If using `GeoLocation.coords`, the coordinate list must be in `[lon, lat]` order.

### 12.1. Java domain model

~~~java
public record PlaceDocument(
    String name,
    String city,
    String category,
    Boolean active,
    GeoLocation location
) {}
~~~

For storing documents, the application can use a `{lat, lon}` object or GeoJSON according to the agreed mapping. The Java API Client's `GeoLocation` type is designed for geo queries/requests; if used in a domain model, verify the actual serializer and JSON schema with the installed client version.

### 12.2. geo_shape query

For complex geometries, REST JSON is often the clearest way to express GeoJSON. The Java API Client also provides `GeoShapeQuery` and `GeoShapeFieldQuery` builders; exact overload names depend on the generated client version.

Workflow:

1. Create a `GeoShapeQuery` for the `service_area` field.
2. Create an inline shape or reference an indexed shape.
3. Choose a `ShapeRelation` such as `Intersects`, `Within`, `Contains`, or `Disjoint`.
4. Place the query in a filter context if only filtering is needed.

Check the generated API of the exact dependency version rather than copying builders from the legacy Java Transport Client; the Java Transport Client is deprecated.

## 13. Spring Data Elasticsearch

Spring Data Elasticsearch supports geospatial types in object mapping:

- `GeoPoint` maps to `geo_point`.
- `Point`/`GeoPoint` converts to a lat/lon pair.
- GeoJSON types such as `GeoJsonPoint`, `GeoJsonLineString`, `GeoJsonPolygon`, `GeoJsonMultiPolygon`, and `GeoJsonGeometryCollection` map as GeoJSON; their corresponding fields are mapped as `geo_shape`.

Example domain model:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;
import org.springframework.data.elasticsearch.core.geo.GeoJsonPolygon;

@Document(indexName = "places-geo-lab")
public class Place {
    @Id
    private String id;

    private String name;

    private String city;

    private GeoPoint location;

    private GeoJsonPolygon serviceArea;
}
~~~

Java field names may be mapped according to the application's naming strategy. If the REST mapping uses `service_area`, configure `@Field(name = "service_area")` or an appropriate naming strategy to avoid accidentally creating a `serviceArea` field.

### 13.1. Creating GeoPoint

Spring Data `GeoPoint` represents a geographic location with latitude and longitude. When instantiating, pass arguments in the constructor order defined by your library version's API; when serialized, Spring Data converts it to a `lat`/`lon` object.

~~~java
GeoPoint point = new GeoPoint(10.7769, 106.7009);
~~~

Do not manually convert this object into a `[lat, lon]` array. If constructing a GeoJSON array manually, the order must be `[lon, lat]`.

### 13.2. GeoJSON geometry

Spring Data has GeoJSON classes to represent points, lines, polygons, and multi-geometries. Example:

~~~java
import org.springframework.data.elasticsearch.core.geo.GeoJsonPoint;

GeoJsonPoint point = GeoJsonPoint.of(106.7009, 10.7769);
~~~

With GeoJSON, constructors/factories generally accept coordinates in X/Y order, meaning longitude then latitude. Check the JavaDoc of the specific class before instantiating polygons or complex geometries.

### 13.3. Querying with Spring Data

Spring Data Elasticsearch supports geo queries via `Criteria`, `CriteriaQuery`, `NativeQuery`, and `ElasticsearchOperations` depending on the query type and version. For simple distance or bounding box queries, you can use the Criteria API supported in your version.

For complex `geo_shape` relations, inline GeoJSON, or indexed shapes, `NativeQuery`/Java API Client is usually better suited because it preserves the Query DSL structure.

Example call skeleton:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.geoDistance(g -> g
        .field("location")
        .distance("2km")
        .location(l -> l.latlon(p -> p
            .lat(10.7769)
            .lon(106.7009)
        ))
    ))
    .withMaxResults(20)
    .build();

SearchHits<Place> hits =
    operations.search(query, Place.class);
~~~

This example follows the modern native query API; imports, builders, and `ElasticsearchOperations` configuration depend on the Spring Data Elasticsearch version. Verify with your project's compiler and generated client API.

## 14. Changing mapping and reindexing

Field type is part of the mapping. If a `location` field was already created as `object` or `keyword`, you cannot simply change it directly to `geo_point` on an index containing data as an ordinary mapping update.

Migration process:

1. Create a new index with the proper `geo_point` or `geo_shape` mapping.
2. Transform source data to WGS-84 and standardize coordinate order.
3. Reindex or re-ingest data into the new index.
4. Verify document counts, error counts, mapping, and a sample set of coordinates.
5. Run geo queries against expected results.
6. Switch read/write aliases to the new index according to the deployment procedure.
7. Only delete the old index after confirming the application operates stably and proper backups exist.

If changing polygons, check ring closure, orientation, holes, self-intersection, and CRS before reindexing everything.

## 15. Performance and accuracy

### 15.1. Reducing geometry complexity

`geo_shape` indexes geometries through tessellation. The higher the vertex count, the higher the indexing time and index size can become. High-resolution map data often needs simplification based on display scale or business requirements.

### 15.2. Using filter context

If the geospatial condition is only for restricting the result set, place it in `bool.filter`. Combine with term/range filters to narrow down the candidate set:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } },
        { "term": { "category": "grocery" } },
        {
          "geo_distance": {
            "distance": "3km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
~~~

### 15.3. Bounding box and radius are two different regions

A bounding box is a rectangle; a radius is a circular region on the Earth's surface. A bounding box is often useful for filtering the map viewport first, followed by `geo_distance` for more precise filtering by distance.

A possible strategy:

1. Filter by the bounding box of the currently visible map.
2. Filter by the business radius if needed.
3. Sort by distance.
4. Limit the number of hits and return only the fields the UI needs.

Do not use a bounding box as an exact substitute for a radius.

### 15.4. Understanding errors and spatial limits

- WGS-84 data must be transformed properly before indexing.
- `geo_shape` spatial relations use a 2D model on longitude/latitude; not every relation is geodesic.
- For long distances or polar regions, choose an appropriate measurement and test it.
- Polygons crossing the date line require orientation checks.
- `ignore_malformed` can hide invalid data or normalize coordinates; monitor it.
- Fields with multiple `geo_point` values match if any point satisfies the query; sorting must select an appropriate mode.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending `[lat, lon]` array | Point has swapped axes or is rejected | Use `[lon, lat]` for arrays/GeoJSON/WKT |
| Using `lon,lat` string for `geo_point` | Elasticsearch misinterprets the order | The convenience string format is `"lat,lon"` |
| Not declaring geo mapping | Field may become a regular object | Declare `geo_point`/`geo_shape` before indexing |
| Sending UTM/VN-2000 as WGS-84 | Wrong location even though JSON is valid | Reproject CRS before indexing |
| Using `geo_point` to store polygon boundaries | Cannot model regions | Use `geo_shape` |
| Unclosed polygon ring | Indexing fails unless coerced | Repeat the first coordinate at the end |
| Forgetting lon/lat order in GeoJSON | Polygon ends up in the wrong location | Use X=longitude, Y=latitude |
| Using `ignore_malformed` to fix data | Source errors are hidden or coordinates are unexpectedly normalized | Validate at ingest and monitor `_ignored` |
| Using `plane` for long distances | Less accurate results | Use default `arc` unless benchmarked |
| Confusing `WITHIN` and `CONTAINS` | Returns the wrong set of geometries | Identify indexed shape vs. query shape |
| Treating `geo_shape` relations as geodesic measurements | Results differ from geodesic GIS | Use `geo_distance` for surface distances |
| Polygon with too many vertices | Resource-heavy indexing/querying | Simplify geometry according to resolution |
| Changing field type on an existing index | Mapping conflict | Create a new index and reindex |
| Sorting a multi-point field without choosing a mode | Sort distance does not match intent | Choose `min`, `max`, or an appropriate mode |

## 17. Checklist for deploying geospatial data

Before pushing the mapping to production:

- [ ] Determined whether the use case needs points or complex geometries.
- [ ] Selected `geo_point` or `geo_shape` appropriately for each field.
- [ ] Data has been converted to WGS-84.
- [ ] API explicitly defines coordinate order for objects, arrays, strings, and GeoJSON.
- [ ] Latitude is within [-90, 90], longitude is within [-180, 180].
- [ ] Polygons are closed, and orientation and holes are verified.
- [ ] `ignore_malformed`, `ignore_z_value`, and `coerce` are chosen intentionally.
- [ ] Geometries are simplified appropriately for the required resolution.
- [ ] Geo queries are tested with points inside, outside, and on the boundary.
- [ ] Distinguished `geo_distance` from `geo_shape` relations.
- [ ] Distance sorting has appropriate `unit`, `distance_type`, and `mode`.
- [ ] Grid aggregations have precision and bucket limits.
- [ ] Reindex procedure is in place when changing field types or CRS.
- [ ] Metrics and logs exist for coordinate errors, geometry errors, and indexing failures.

## 18. Self-check exercises

1. When should you use `geo_point`, and when should you use `geo_shape`?
2. Why does a GeoJSON array use `[longitude, latitude]`, while a `geo_point` string uses `"latitude,longitude"`?
3. A point has latitude 10.7769 and longitude 106.7009. Write its equivalent object, array, GeoJSON, and WKT representations.
4. Why can't UTM coordinates be indexed directly into `geo_point`?
5. What conditions must a Polygon satisfy to be a valid linear ring?
6. Distinguish `orientation: RIGHT` and `LEFT`. When does orientation affect the International Date Line?
7. How do `ignore_malformed`, `ignore_z_value`, and `coerce` differ?
8. Distinguish `geo_distance`, `geo_bounding_box`, and `geo_shape` queries.
9. In a `geo_shape` query, in which direction do `WITHIN` and `CONTAINS` compare the indexed geometry with the query geometry?
10. Why shouldn't 2D spatial relations be used instead of surface distance measurements on Earth?
11. A document has three `geo_point` values. When is the document considered to match a `geo_distance` query?
12. How do you sort stores by the nearest point if each store has multiple coordinates?
13. Why do polygons with too many vertices increase indexing cost?
14. If a field is already mapped as an object but needs to be `geo_point`, describe the migration process using a new index and reindexing.
15. Design an API that receives latitude/longitude from a mobile app, validates the coordinates, and converts them to GeoJSON in the correct order.

## 19. Summary

`geo_point` is the choice for point coordinates, radius searches, bounding boxes, and distance sorting. `geo_shape` is meant for complex geometries like LineString, Polygon, MultiPolygon, GeometryCollection, and Envelope; it enables querying intersection, containment, and inclusion relations.

The most important aspect of implementation is **standardizing the coordinate system and axis order**. Elasticsearch uses WGS-84; arrays, GeoJSON, and WKT use longitude before latitude, whereas the convenience `geo_point` string uses latitude before longitude. Polygons must be closed, orientation must be properly understood, and large geometries should be simplified before indexing.

Declare geospatial mappings explicitly, validate data at the ingest layer, use `geo_distance` for Earth surface distances, and use `geo_shape` for geometric relations. When changing a field type or CRS, create a new index and reindex with verification. Following these principles, Elasticsearch can support proximity search, service zoning, boundary queries, and geospatial analytics at scale.

### References

- [Elasticsearch – geo_point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point)
- [Elasticsearch – geo_shape field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape)
- [Elasticsearch – Geo queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/geo-queries)
- [Elasticsearch – geo_distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query)
- [Elasticsearch – geo_shape query and spatial relations](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query)
- [Elasticsearch – geo_bounding_box query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query)
- [Elasticsearch – Geotile grid aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-geotilegrid-aggregation)
- [Spring Data Elasticsearch – Object mapping and geospatial types](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Elasticsearch Java API Client – GeoLocation API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/8.17.3/co/elastic/clients/elasticsearch/_types/GeoLocation.html)
