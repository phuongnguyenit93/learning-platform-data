# Searching by Distance and Bounded Regions

Elasticsearch supports geospatial search through two primary data types: `geo_point` for storing point coordinates and `geo_shape` for representing geometries such as points, lines, or polygons. Combining these data types with Query DSL allows applications to find places near a user, restrict results within a map viewport, find points belonging to a region, and sort by distance.

This lesson belongs to the **Geospatial Data** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing and searching documents, from mapping, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. The content below focuses on distance and bounded-region queries, while connecting them with mapping, sorting, pagination, and application integration.

After this lesson, you will be able to:

1. Choose `geo_point` or `geo_shape` based on business requirements.
2. Normalize WGS84 coordinates and distinguish latitude/longitude order from GeoJSON.
3. Find documents within a radius using `geo_distance`.
4. Filter by a rectangular viewport using `geo_bounding_box`.
5. Find geometries intersecting or contained within a region using `geo_shape` queries.
6. Sort by distance, combine with relevance, and paginate reliably.
7. Validate invalid geospatial data and optimize queries.
8. Integrate geo mappings/queries into Java or Spring Data Elasticsearch.

> REST API examples use Elasticsearch 8.19/9.x syntax. Options may vary by version; consult the documentation for your running cluster.

## 1. Choosing a geospatial data model

| Field type | Data | Typical queries |
|---|---|---|
| `geo_point` | One or more point coordinates | `geo_distance`, `geo_bounding_box`, distance sorting |
| `geo_shape` | Supported Point, LineString, Polygon, MultiPolygon, and geometry collections | `geo_shape` query with spatial relations |

Choose the field type based on the business question:

- "Which stores are less than 5 km from the user's location?" → `geo_point` + `geo_distance`.
- "Which places fall inside the current map frame?" → `geo_point` + `geo_bounding_box`.
- "Which places lie within a polygon-shaped district boundary?" → use a `geo_shape` query with a Polygon; this query can filter both `geo_point` and `geo_shape` fields.
- "Do two regions intersect, or does one region lie completely inside another?" → `geo_shape`.

`geo_point` is usually simpler and suited for distance filtering/sorting. There is no need to duplicate a point into `geo_shape` just to find points inside a Polygon: `geo_shape` queries also support `geo_point` fields. Only store an additional `geo_shape` field when a document genuinely needs to represent a geometry or the application has a dedicated use case for it.

### 1.1. Coordinate system and longitude/latitude order

Elasticsearch uses the WGS84 geographic coordinate system for geo fields. The two components are:

- **Latitude:** from -90 to +90, measuring North/South.
- **Longitude:** from -180 to +180, measuring East/West.

A location can be represented in several ways:

```json
{
  "lat": 10.7769,
  "lon": 106.7009
}
```

```json
[106.7009, 10.7769]
```

```text
"10.7769,106.7009"
```

Easy-to-confuse points:

- Elasticsearch objects use explicit names `lat` and `lon`.
- GeoJSON arrays use **longitude first, latitude second**: `[lon, lat]`.
- `"lat,lon"` strings use latitude before longitude.

For Ho Chi Minh City, a point near the center can be written as `{"lat":10.7769,"lon":106.7009}` or GeoJSON `[106.7009,10.7769]`. If reversed, the location will be far off or rejected due to latitude exceeding the valid range.

### 1.2. Distance on the Earth's surface

Longitude and latitude are angles on the Earth's surface, not planar meter coordinates. Two points differing by 0.1 degrees of longitude do not correspond to the same distance at every latitude.

By default, Elasticsearch computes geographic distance along a great circle on a sphere using distance type `arc`. You can select `plane` in certain APIs for faster calculations over small areas, though inaccuracy increases over long distances or near the poles. For typical location search, prefer the default `arc`.

## 2. Declaring the mapping

Create a lab index containing both field types:

```http
PUT /places_lab
{
  "mappings": {
    "properties": {
      "place_id": {"type": "keyword"},
      "name": {
        "type": "text",
        "fields": {"keyword": {"type": "keyword"}}
      },
      "category": {"type": "keyword"},
      "district": {"type": "keyword"},
      "rating": {"type": "float"},
      "location": {"type": "geo_point"},
      "location_shape": {"type": "geo_shape"}
    }
  }
}
```

Meaning:

- `location` is used for radius search, bounding boxes, and distance.
- `location_shape` illustrates a `geo_shape` field for storing geometries; the Polygon query later will also run directly against the `geo_point` field `location`.
- `category` and `district` are keywords for exact filtering.
- `rating` can be used as a separate sort or scoring criterion.

Mappings should be declared before indexing data. If a field has already been created with another type, it cannot be changed directly to `geo_point` or `geo_shape`; create a new index with the right mapping and reindex.

### 2.1. Checking the mapping

```http
GET /places_lab/_mapping
```

Verify that Elasticsearch returns both fields with the right types:

```json
{
  "properties": {
    "location": {"type": "geo_point"},
    "location_shape": {"type": "geo_shape"}
  }
}
```

This is an illustrative excerpt. The actual mapping also contains the index's other fields.

## 3. Indexing location data

For `geo_point`, you can send an object with `lat`/`lon`. Example using sample places in Ho Chi Minh City:

```http
POST /places_lab/_bulk?refresh=true
{"index":{"_id":"p1"}}
{"place_id":"p1","name":"Bưu điện trung tâm","category":"landmark","district":"District 1","rating":4.7,"location":{"lat":10.7798,"lon":106.6990},"location_shape":{"type":"Point","coordinates":[106.6990,10.7798]}}
{"index":{"_id":"p2"}}
{"place_id":"p2","name":"Chợ Bến Thành","category":"market","district":"District 1","rating":4.5,"location":{"lat":10.7725,"lon":106.6980},"location_shape":{"type":"Point","coordinates":[106.6980,10.7725]}}
{"index":{"_id":"p3"}}
{"place_id":"p3","name":"Nhà thờ Đức Bà","category":"landmark","district":"District 1","rating":4.8,"location":{"lat":10.7798,"lon":106.6997},"location_shape":{"type":"Point","coordinates":[106.6997,10.7798]}}
{"index":{"_id":"p4"}}
{"place_id":"p4","name":"Bảo tàng Chứng tích Chiến tranh","category":"museum","district":"District 3","rating":4.6,"location":{"lat":10.7794,"lon":106.6920},"location_shape":{"type":"Point","coordinates":[106.6920,10.7794]}}
{"index":{"_id":"p5"}}
{"place_id":"p5","name":"Công viên Tao Đàn","category":"park","district":"District 1","rating":4.4,"location":{"lat":10.7731,"lon":106.6920},"location_shape":{"type":"Point","coordinates":[106.6920,10.7731]}}
```

`refresh=true` makes data searchable immediately after the bulk call finishes in the lab. In production, avoid forcing a refresh after every small batch; use a refresh policy suited to your ingestion throughput.

The lab stores the same coordinates in both `location` and `location_shape` to demonstrate both field types. In production, only keep the `geo_shape` copy if the application needs to store/query geometries separately; finding points in a Polygon can still run directly on the `geo_point` field `location`.

Other `geo_point` formats are also supported:

```json
{"location": [106.7009, 10.7769]}
```

```json
{"location": "10.7769,106.7009"}
```

```json
{"location": {"lat": 10.7769, "lon": 106.7009}}
```

Using a named-field object is usually easier to read and reduces confusion in code. GeoJSON Point coordinates must follow `[longitude, latitude]` order.

## 4. Searching by radius with geo_distance

The `geo_distance` query selects documents whose `geo_point` or `geo_shape` values lie within a radius around an origin point. For finding places and sorting by distance, `geo_point` is usually the simplest choice.

Example finding places within a 2 km range around a central location:

```http
GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "2km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  }
}
```

Common parameters:

| Parameter | Meaning |
|---|---|
| `distance` | Radius, e.g., `500m`, `2km`, `3mi` |
| `location` | Origin point used to compute distance |
| `distance_type` | `arc` or `plane`; default is `arc` |
| `validation_method` | How to handle invalid coordinates |
| `ignore_unmapped` | Ignore indices without the queried field when searching across multiple indices |

Distance supports metric/imperial units such as mm, cm, m, km, in, ft, yd, mi, and nmi. Always specify the unit explicitly in the distance string to avoid ambiguity.

### 4.1. Combining radius with business conditions

Geo filters can be placed alongside other filters in a `bool` query:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "3km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        },
        {"term": {"category": "landmark"}},
        {"range": {"rating": {"gte": 4.5}}}
      ]
    }
  }
}
```

Results must simultaneously lie within a 3 km radius, have category `landmark`, and have a rating of 4.5 or higher. Place geospatial conditions inside `bool.filter` when you only need to filter results. Filter context does not contribute to relevance scoring, allowing the score of text queries or other scoring clauses to determine ordering.

### 4.2. Multiple coordinates on a single document

`geo_point` can contain multiple locations. With `geo_distance`, a document matches if any one of its points falls within the radius. A store chain might store a list of locations, but if each branch has its own ID, operating hours, or attributes, modeling each branch as a separate document is usually easier to query and update.

## 5. Searching within a rectangular area with geo_bounding_box

`geo_bounding_box` finds documents whose `geo_point` or `geo_shape` intersects a rectangle defined by two opposite corners:

- `top_left`: top-left corner.
- `bottom_right`: bottom-right corner.

Example restricting an area on a map:

```http
GET /places_lab/_search
{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {"lat": 10.7900, "lon": 106.6850},
        "bottom_right": {"lat": 10.7650, "lon": 106.7150}
      }
    }
  }
}
```

This is a natural fit for map viewports: the frontend sends the top-left and bottom-right corners of the visible area, and the backend returns points inside that region.

### 5.1. Using bounding box with filters

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "geo_bounding_box": {
            "location": {
              "top_left": [106.7150, 10.7900],
              "bottom_right": [106.6850, 10.7650]
            }
          }
        },
        {"term": {"district": "District 1"}}
      ]
    }
  }
}
```

In array form, the order is `[longitude, latitude]`. Be careful when using coordinates from mapping libraries because many APIs return GeoJSON order, whereas Elasticsearch objects use `lat`/`lon` keys.

### 5.2. Bounding box and the International Date Line

A bounding box can cross the 180-degree meridian. In that case, the longitudes of the left/right corners may cause the box to span across the International Date Line. For global maps, do not assume the left longitude is always numerically smaller than the right longitude; test viewports crossing the antimeridian and verify results with your Elasticsearch version.

A bounding box is a rectangle in geographic coordinates, not an arbitrary polygon. If the boundary is a coastline, administrative border, or complex restricted zone, use `geo_shape`.

## 6. Searching within a polygon region with geo_shape

A complex geographic region can be represented as a GeoJSON Polygon. The `geo_shape` query supports both `geo_shape` and `geo_point` fields, so you can search places indexed with a `geo_point` `location` field directly:

```http
GET /places_lab/_search
{
  "query": {
    "geo_shape": {
      "location": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.6850, 10.7900],
              [106.7150, 10.7900],
              [106.7150, 10.7650],
              [106.6850, 10.7650],
              [106.6850, 10.7900]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

The Polygon has one outer ring. Each coordinate follows `[longitude, latitude]` order. The first and last points of the linear ring must match to close the polygon.

Because each place's `location` is a `geo_point`, the `intersects` relation matches points intersecting the polygon region. For point data, this is a practical way to find places located inside or on the boundary of the query region.

### 6.1. Spatial relations

The `geo_shape` query supports spatial relations depending on geometry type and version:

| Relation | General meaning |
|---|---|
| `intersects` | The indexed geometry intersects the query geometry |
| `within` | The indexed geometry lies completely inside the query geometry |
| `contains` | The indexed geometry contains the query geometry |
| `disjoint` | The two geometries do not intersect |

The default is usually `intersects`. Choose the relation based on how the data is indexed and the business meaning. Between two Polygons, `within` and `contains` have opposite directions; do not swap them.

Spatial relations are evaluated on a 2D representation of longitude/latitude, not great-circle distance measurements on an ellipsoid. For very large regions or high latitudes, verify actual results; use `geo_distance` when the requirement is geographic distance on the Earth's surface. The `within` relation also does not support line geometries.

### 6.2. Polygons with holes and MultiPolygons

A Polygon can have an outer ring and inner rings representing holes:

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [106.68, 10.79],
      [106.72, 10.79],
      [106.72, 10.76],
      [106.68, 10.76],
      [106.68, 10.79]
    ],
    [
      [106.695, 10.785],
      [106.705, 10.785],
      [106.705, 10.775],
      [106.695, 10.775],
      [106.695, 10.785]
    ]
  ]
}
```

The first ring is the exterior ring; subsequent rings are interior rings (holes). GeoJSON recommends the right-hand rule: outer ring counterclockwise, inner rings clockwise. Check orientation and mapping configuration when importing data from GIS sources with different conventions.

`MultiPolygon` is used when a region consists of multiple disjoint polygons, such as a district with islands or a reserve with multiple parcels. If the region comes from a GIS source, verify CRS, coordinate order, ring closure, and orientation before indexing.

### 6.3. Region data and point data

There are two common patterns:

1. **Index places as Points, query with a Polygon:** suitable when finding points inside a user-drawn area or a bounded viewport.
2. **Index regions as Polygons, query with a Point/Polygon:** suitable when determining which administrative region contains a location or finding intersecting regions.

The `geo_shape` query can run on both `geo_shape` and `geo_point` fields. Use `geo_point` for point data; use `geo_shape` when documents need to store complex geometries like lines or polygons. For point-in-polygon, querying a Polygon against a `geo_point` field is sufficient—no duplicate Point field is needed.

## 7. Sorting results by distance

Filtering by radius only decides which documents are kept. To bring the nearest places to the top, use `_geo_distance` in the `sort` section:

```http
GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "5km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
```

Common parameters:

- `order`: `asc` for nearest first, `desc` for farthest first.
- `unit`: distance unit in the sort response, such as `km` or `m`.
- `distance_type`: `arc` or `plane`.
- `mode`: chooses how to combine multiple points on one document; supports `min`, `max`, `avg`, `median`.
- `ignore_unmapped`: handles indices without the geo field in multi-index queries.

When a document has multiple geo points, choose `mode` according to business logic. By default, ascending sort uses the smallest distance (`min`) and descending sort uses the largest distance (`max`). For finding the nearest branch, `min` is usually appropriate. Do not assume distance sort automatically knows which point is the main branch.

### 7.1. Distance sort is not relevance score

`_geo_distance` is a sort key. It does not automatically turn distance into `_score`. When sorting solely by distance, results are ordered by distance; the query's relevance score is not the primary ranking factor. Use a `geo_point` field for distance sorting; `geo_shape` fields do not support sorting by geometry.

You can combine score and distance:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "must": [{"match": {"name": "bảo tàng"}}],
      "filter": [
        {
          "geo_distance": {
            "distance": "10km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        }
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
```

Here, relevance score takes priority; distance acts as a tie-breaker among results with equal scores. If you want to balance relevance and proximity into a combined score, design the scoring intentionally.

### 7.2. Boosting relevance by distance with distance_feature

If you want places near the user's location to be boosted while retaining other relevance signals, you can use `distance_feature` on a `geo_point` field:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "must": [{"match": {"name": "bảo tàng"}}],
      "should": [
        {
          "distance_feature": {
            "field": "location",
            "origin": {"lat": 10.7769, "lon": 106.7009},
            "pivot": "2km",
            "boost": 1.5
          }
        }
      ],
      "filter": [
        {
          "geo_distance": {
            "distance": "20km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        }
      ]
    }
  }
}
```

`pivot` is the distance at which the boost contribution decays according to the distance feature formula. The filter condition bounds the maximum range, while the distance feature affects the score. Evaluate ranking on a realistic query set; nearby but irrelevant places should not automatically outrank better matches if business logic prioritizes relevance.
## 8. Paginating geospatial results

You can use `from` and `size` for the first page and shallow pages:

```http
GET /places_lab/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    },
    {"place_id": "asc"}
  ]
}
```

For deep results, `from`/`size` forces Elasticsearch to retain many intermediate results and is capped by `index.max_result_window` (typically 10,000 by default). Use `search_after` for deep pagination.

### 8.1. search_after with geo sort

Keep the same sort fields and pass the `sort` array from the last hit of the previous page into `search_after`:

```http
GET /places_lab/_search
{
  "size": 10,
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    },
    {"place_id": "asc"}
  ],
  "search_after": [1.274, "p3", 4294967298]
}
```

The `search_after` values above are illustrative only. In the application, take the exact `sort` array from the last hit of the previous page; do not recalculate distance yourself. A tie-breaker field like `place_id` should have unique, stable, sortable values to avoid two documents at the exact same distance causing duplicate or skipped pages.

### 8.2. Keeping a snapshot with Point in Time

If data can change while the user paginates, distance ordering and result sets can shift. Use Point in Time (PIT) together with `search_after` when consistent traversal over a snapshot is required:

```http
POST /places_lab/_pit?keep_alive=1m
```

Then pass `pit.id` in the search body, keep the same sort, and use the last hit's sort values:

```http
GET /_search
{
  "size": 10,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    },
    {"place_id": "asc"}
  ],
  "search_after": [1.274, "p3"]
}
```

`PIT_ID_FROM_RESPONSE` and the sort values are illustrative placeholders; replace them with the values returned by Elasticsearch. When using PIT, Elasticsearch automatically appends `_shard_doc` as the final tie-breaker, so `search_after` must include all sort values of the last hit, including this `_shard_doc` value. Renew `keep_alive` appropriately on each query and close the PIT when done:

```http
DELETE /_pit
{
  "id": "PIT_ID_FROM_RESPONSE"
}
```

PIT consumes resources and should be closed when no longer needed. Do not open a new PIT for every page if the goal is to preserve the same snapshot.

## 9. Combining geo queries with text search and aggregations

Real-world search often combines location with category, status, keywords, and rating:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {"match": {"name": "bảo tàng lịch sử"}}
      ],
      "filter": [
        {
          "geo_distance": {
            "distance": "8km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        },
        {"terms": {"category": ["museum", "landmark"]}},
        {"range": {"rating": {"gte": 4.0}}}
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
```

`must` contributes text relevance score. Geospatial, category, and rating conditions in `filter` only restrict the result set without altering the score. Sorting prioritizes relevance and uses distance as the next criterion.

### 9.1. Distance aggregation

The `geo_distance` aggregation groups points into buckets by distance from an origin. Example counting places within distance bands:

```http
GET /places_lab/_search
{
  "size": 0,
  "aggs": {
    "distance_bands": {
      "geo_distance": {
        "field": "location",
        "origin": {"lat": 10.7769, "lon": 106.7009},
        "unit": "km",
        "ranges": [
          {"to": 1},
          {"from": 1, "to": 3},
          {"from": 3, "to": 5},
          {"from": 5}
        ]
      }
    }
  }
}
```

This aggregation is useful for dashboards showing "how many places within 1 km, 1–3 km, 3–5 km". Bucket ranges are distance intervals from the origin, not administrative regions. If you need counts by geographic boundary, use geo shape or terms by district or a normalized zone model.

## 10. Validating and handling invalid coordinates

Common errors:

- Latitude outside [-90, 90].
- Longitude outside [-180, 180].
- Swapped longitude/latitude order.
- Unclosed GeoJSON polygon ring.
- Polygon with unexpected ring orientation.
- GIS data using a CRS other than WGS84 interpreted as longitude/latitude.
- Null values, empty strings, or coordinates missing a component.

By default, Elasticsearch validates geo data. Validation can be configured at the mapping/query level, but invalid data should not be unconditionally ignored.

### 10.1. Validation method

Some geo queries support the `validation_method` parameter:

| Value | General behavior |
|---|---|
| `STRICT` | Rejects invalid coordinates |
| `COERCE` | Adjusts certain coordinate values into valid ranges per Elasticsearch rules |
| `IGNORE_MALFORMED` | Accepts geo points with out-of-range latitude/longitude; does not auto-fix coordinates |

Example:

```http
GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "2km",
      "validation_method": "STRICT",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  }
}
```

`STRICT` is suited for catching errors early. `COERCE` cannot replace source data cleansing; if coordinates are swapped, forcing them into valid bounds can produce wrong locations that are hard to notice.

### 10.2. Cleaning data before indexing

At the ingestion layer, you should:

1. Confirm the source CRS is WGS84 or transform it to WGS84.
2. Validate latitude/longitude against valid ranges.
3. Standardize on a single coordinate schema.
4. Convert GeoJSON to `[lon, lat]`.
5. Check Polygon ring closure, orientation, and self-intersection.
6. Route invalid documents to a dead-letter flow for remediation instead of silently dropping critical coordinates.
7. Retain the raw source or source data so it can be reprocessed if a wrong CRS is discovered.

## 11. Performance and geospatial index design

### 11.1. Choosing the right field type

- Use `geo_point` for store, device, user, vehicle, and place points.
- Use `geo_shape` for coverage zones, administrative boundaries, delivery areas, restricted zones, and paths.
- If you only need to filter within a rectangular viewport, `geo_bounding_box` is usually simpler than a polygon query.
- If you only need a radius, use `geo_distance` instead of approximating a circle with a polygon around the center.
- Only store both `geo_point` and `geo_shape` Point simultaneously when two separate use cases genuinely require it.

### 11.2. Simplifying geometries

A polygon with hundreds of thousands of vertices increases indexing, storage, and query costs. For map data, consider simplifying geometries according to zoom level and business precision. Do not simplify so aggressively that legal boundaries shift or a place ends up on the wrong side of a boundary.

### 11.3. Avoiding overly broad queries

Geo queries over millions of documents still require evaluating shard scope and query cost. You should:

- Add category/status/tenant filters if business rules allow.
- Limit page size and return only needed source fields.
- Use the viewport bounding box before loading details.
- Use a reasonable radius instead of querying globally when only nearby places are needed.
- Limit polygon/vertex counts and validate input geometries.
- Measure query latency, CPU, heap, shard fan-out, and response size.

### 11.4. Profiling to find bottlenecks

```http
GET /places_lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "5km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        },
        {"term": {"category": "landmark"}}
      ]
    }
  }
}
```

Profile provides a per-shard query breakdown and carries noticeable overhead. Enable it only during controlled investigation or benchmarking, not by default on every production request.

## 12. Java and Spring Data Elasticsearch integration

### 12.1. Java model

A place document can use a DTO/record:

```java
public record PlaceDocument(
    String placeId,
    String name,
    String category,
    String district,
    double rating,
    GeoPoint location
) {}
```

Spring Data Elasticsearch's `GeoPoint` represents latitude/longitude. When a serializer writes out an array or GeoJSON, verify the actual JSON follows GeoJSON's longitude/latitude order.

### 12.2. Spring Data Elasticsearch mapping

Example entity with annotations:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;

@Document(indexName = "places_lab")
public class PlaceEntity {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String placeId;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.GeoPoint)
    private GeoPoint location;
}
```

Packages/types and `GeoPoint` instantiation depend on the Spring Data Elasticsearch release train. Verify the generated mapping with `GET /places_lab/_mapping`; Java annotations do not replace verifying the server mapping.

### 12.3. Query DSL in the application

Corresponding REST query to find places within 3 km:

```json
{
  "query": {
    "geo_distance": {
      "distance": "3km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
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
        "unit": "km"
      }
    }
  ]
}
```

In Spring Data Elasticsearch, you can use `NativeQuery` with the Java API Client builder for your release train or send Query DSL via the corresponding REST client. Builder signatures for `geo_distance`/`geo_shape` vary across library versions; inspect the final JSON request and run integration tests against the exact server version. Do not inspect only Java DTOs: the actual mapping on the cluster dictates how Elasticsearch interprets the field.

## 13. Common mistakes

| Symptom | Cause | Solution |
|---|---|---|
| No results near a location despite valid coordinates | Swapped `lat`/`lon` or wrong unit | Check source, mapping, and distance unit |
| Latitude/longitude rejected | Coordinates out of range | Validate WGS84 and source CRS |
| GeoJSON point in wrong location | Coordinates used `[lat, lon]` | Change to `[lon, lat]` |
| `geo_shape` query does not match places | Unmapped field, wrong coordinate order, or invalid query geometry | Check mapping and GeoJSON; `geo_shape` query supports both `geo_point` and `geo_shape` |
| Polygon cannot be indexed | Unclosed ring, invalid geometry, or wrong CRS | Check ring closure, orientation, validity, and CRS |
| Bounding box results differ from viewport | Swapped `top_left`/`bottom_right` or wrong array order | Use `lat`/`lon` objects or verified `[lon, lat]` arrays |
| Unstable distance sort during pagination | Multiple hits with same distance or changing data | Add a unique tie-breaker, use PIT with `search_after` |
| Nearby place ranked low | Query sorted by score or distance not included in scoring | Choose primary sort or use `distance_feature` |
| Slow queries with large polygons | Geometry has too many vertices or query region is too broad | Simplify to required precision, limit region, and profile |
| Multiple branches on one document give confusing distances | `geo_point` is multi-valued | Choose `min`/`max` mode or split each branch into a document |
| GIS data is shifted | Source CRS is not WGS84 | Transform CRS before indexing |

### 13.1. Verification command set

```http
GET /places_lab/_mapping

GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "2km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
```

If the query does not match expected data, inspect the actual mapping, raw source, coordinates, index/alias, remaining filters, and ensure distance is measured from the correct origin.

## 14. Self-check questions

**Question 1.** When should you use `geo_point`?  
*Answer:* When storing point locations and needing radius searches, bounding boxes, or distance sorting.

**Question 2.** When should you use `geo_shape`?  
*Answer:* When storing and querying geometries such as Point, LineString, Polygon, or MultiPolygon with spatial relations.

**Question 3.** What coordinate order does GeoJSON Point use?  
*Answer:* `[longitude, latitude]`.

**Question 4.** Which keys does a `geo_point` object use?  
*Answer:* `lat` and `lon`.

**Question 5.** Which query finds points within a radius?  
*Answer:* `geo_distance`.

**Question 6.** Which query filters points inside a rectangle?  
*Answer:* `geo_bounding_box`.

**Question 7.** Which query finds places within an arbitrary polygon boundary?  
*Answer:* Use a `geo_shape` field and `geo_shape` query; for point documents, query the polygon using an appropriate relation like `intersects`.

**Question 8.** Does `_geo_distance` automatically change the relevance score?  
*Answer:* No. It is a sort key; use `distance_feature` or a scoring query if you want to boost by proximity.

**Question 9.** Why should you add a tie-breaker when using `search_after`?  
*Answer:* To ensure stable ordering when multiple results have the same distance.

**Question 10.** How does PIT help during pagination?  
*Answer:* It maintains a consistent snapshot while index data is changing.

**Question 11.** How do `plane` and `arc` differ?  
*Answer:* `arc` computes along a great circle on a sphere and is suitable as the default; `plane` is a faster approximation for small areas.

**Question 12.** Can a `geo_shape` query be used with a `geo_point` field?  
*Answer:* Yes. The query supports both `geo_point` and `geo_shape`; a Polygon query can be used to find points in a region without duplicating the field.

**Question 13.** Why must the CRS be verified before indexing?  
*Answer:* Elasticsearch interprets geo coordinates in geographic coordinates; a CRS other than WGS84 can shift locations.

**Question 14.** How is a document with multiple geo points handled in a distance query?  
*Answer:* The document matches if any one point satisfies the condition; distance sorting needs a `mode` to aggregate multiple distances.

## 15. Official references

1. [Geo-point field type — storing and querying points](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point).
2. [Geo-shape field type — Point, Polygon, and geometry](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape).
3. [Geo-distance query — searching within a radius](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query).
4. [Geo-bounding-box query — filtering by rectangular viewport](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query).
5. [Geo-shape query — spatial relations](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query).
6. [Sort search results — geo distance sorting](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results).
7. [Distance feature query — boosting by distance](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-distance-feature-query).
8. [Geo-distance aggregation — bucketing by distance](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-geodistance-aggregation).
9. [Paginate search results — search_after and PIT](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results).
10. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Consult the documentation for the exact Elasticsearch and Spring Data Elasticsearch versions in use, especially regarding geometry options, validation, and builder APIs.

## 16. Cleaning up lab data

Only run the delete command after completing practice on the dedicated lab index and no longer needing the data:

```http
DELETE /places_lab
```

This command deletes the index and all documents inside it. Do not run on production or shared indices.
