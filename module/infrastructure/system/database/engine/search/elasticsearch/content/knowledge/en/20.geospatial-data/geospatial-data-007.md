# Geo Tile Grid, Geo Hash Grid, and Map Detail Levels

## 1. Goal and context

This lesson belongs to the **Geospatial Data** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. A mapping application often needs to group thousands or millions of locations into grid cells to visualize the density of stores, orders, trips, events, or points of interest. Sending every individual point to the browser at a city-wide zoom level makes the map sluggish, clutters markers, and reduces readability.

Elasticsearch provides grid-based bucket aggregations for `geo_point` fields. Two key types are **`geotile_grid`** and **`geohash_grid`**:

- `geotile_grid` partitions the map according to Web Mercator tiles, directly compatible with XYZ/slippy map ecosystems.
- `geohash_grid` groups points by geohash prefix, a hierarchical string-based spatial encoding.
- Both return buckets with `doc_count` so applications can color cells, generate heatmaps, or render clusters.

After this lesson, you will be able to:

1. Explain how a location is mapped into a tile or geohash cell.
2. Choose `geotile_grid` or `geohash_grid` based on the mapping system and key storage approach.
3. Choose `precision` according to zoom level, geographic area, and data density.
4. Use `bounds`, query filters, `size`, and `shard_size` to limit results.
5. Read bucket keys and convert them into geometries rendered on a map.
6. Understand `doc_count`, multi-valued `geo_point`, `geo_shape`, and bucket count limits.
7. Combine grid aggregations with metric sub-aggregations.
8. Design map APIs supporting time, status, tenant, and viewport filtering.
9. Integrate queries into Java/Spring Boot.
10. Optimize bucket counts, latency, memory, and stability when users zoom and pan.

> **Principle:** Grid aggregation is a way to group documents into spatial cells for display at a given level of detail. Higher precision produces smaller cells and more potential buckets. Choose precision based on zoom and query budget, not the highest level for every request.

## 2. From coordinates to grid cells

A document typically has a `geo_point` field holding latitude/longitude coordinates. When running a grid aggregation, Elasticsearch maps each point to a cell according to the grid rules. Both `geotile_grid` and `geohash_grid` also support `geo_shape` fields; when using shapes, a single shape can intersect multiple cells and is counted in each intersecting cell.

~~~mermaid
flowchart TD
    DOC["Documents with geo_point / geo_shape"] --> FILTER["Query: time, status, viewport"]
    FILTER --> GRID["geotile_grid or geohash_grid"]
    GRID --> BUCKET["Bucket key + doc_count"]
    BUCKET --> API["API converts to cell / center / bounds"]
    API --> MAP["Map: cluster, heatmap, or polygon"]
~~~

A bucket is not a document. It represents a spatial region and holds the count of documents whose positions fall into that region.

For example, if a bucket has `doc_count = 42`, 42 documents were counted by the aggregation in that cell. This does not necessarily mean 42 distinct people or 42 distinct places; the meaning depends on how the application models documents.

### 2.1. Preparing the geo_point field

Grid aggregation requires a geospatial field explicitly mapped as `geo_point` or `geo_shape`. Example mapping for service locations using `geo_point`:

~~~http
PUT /service-locations
{
  "mappings": {
    "properties": {
      "service_id": { "type": "keyword" },
      "service_type": { "type": "keyword" },
      "status": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "location": { "type": "geo_point" },
      "updated_at": { "type": "date" },
      "rating": { "type": "half_float" }
    }
  }
}
~~~

You can index a `geo_point` using a latitude/longitude object:

~~~http
PUT /service-locations/_doc/store-001
{
  "service_id": "store-001",
  "service_type": "store",
  "status": "open",
  "tenant_id": "tenant-a",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "updated_at": "2026-11-29T02:00:00Z",
  "rating": 4.6
}
~~~

Elasticsearch supports several `geo_point` formats, including `lat`/`lon` objects, strings, geohashes, and coordinate arrays. For arrays, the order is `[longitude, latitude]`. GeoJSON also uses longitude before latitude. This is a frequent source of bugs because many other APIs take latitude before longitude.

### 2.2. Coordinates and valid ranges

- Latitude is within -90 to +90 degrees.
- Longitude is within -180 to +180 degrees.
- Web Mercator used by `geotile` cannot represent the poles; the usable latitude range is bounded to approximately ±85.05112878 degrees.
- Do not swap `lat`/`lon` order between backend, GeoJSON, mapping libraries, and Elasticsearch.
- Normalize coordinates in the ingest layer and validate before indexing.

If the application receives coordinates from devices, check for null, NaN, infinity, and out-of-range values. Do not automatically swap `lat`/`lon` merely because a coordinate pair looks invalid; reject or quarantine it to avoid silently corrupting data.

### 2.3. When to use geo_shape?

If a document represents a service coverage area, district boundary, or delivery zone, the geometry can be stored in a `geo_shape` field:

~~~json
{
  "mappings": {
    "properties": {
      "service_area": { "type": "geo_shape" }
    }
  }
}
~~~

Grid aggregation on `geo_shape` assigns a shape to every cell it intersects. Thus `doc_count` represents the number of shapes intersecting the cell, not the number of geometric centers inside the cell. Aggregating `geo_shape` in the Elastic Stack depends on license; current documentation lists Gold, Platinum, or Enterprise tiers. Verify entitlement for your cluster's version and subscription. If you need to count a representative point, index a separate `geo_point` field and aggregate on that field.

## 3. geotile_grid: Web Mercator tile grid

`geotile_grid` partitions the world into tiles according to the Web Mercator system commonly used in web maps. Tiles have keys structured as:

~~~text
zoom/x/y
~~~

Where:

- `zoom` is the magnification level.
- `x` is the horizontal tile index.
- `y` is the vertical tile index.
- At zoom `z`, the grid has $2^z$ columns and $2^z$ rows globally.

For example, key `12/3412/2047` means the tile at zoom 12, column 3412, row 2047.

### 3.1. Precision and zoom level

The `precision` parameter of `geotile_grid` corresponds directly to the tile zoom level. Supported values range from 0 to 29.

| Precision | Tiles per dimension | Total potential tiles | Approximate horizontal width at Equator |
|---:|---:|---:|---:|
| 0 | 1 | 1 | 40,075 km |
| 5 | 32 | 1,024 | 1,252 km |
| 8 | 256 | 65,536 | 156.5 km |
| 10 | 1,024 | 1,048,576 | 39.1 km |
| 12 | 4,096 | 16,777,216 | 9.8 km |
| 14 | 16,384 | 268 million | 2.45 km |
| 16 | 65,536 | over 4.2 billion | 611 m |
| 18 | 262,144 | over 68 billion | 153 m |
| 20 | 1,048,576 | over 1 trillion | 38 m |

Widths in the table are approximate tile widths near the Equator. In Web Mercator projection, ground size shrinks by $\cos(\text{latitude})$; at the same zoom, a tile at high latitude covers less ground area than a tile at the Equator.

Elasticsearch does not materialize all potential tiles. The aggregation only returns buckets containing data within query limits. Even so, high precision can still produce a very large number of buckets when data is widely distributed. Precision 29 creates tiles smaller than 10 cm per side and consumes substantial RAM and result size; use it only when bounded to a small area and genuinely required.

### 3.2. Basic geotile_grid query

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "open"
    }
  },
  "aggs": {
    "service_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 12,
        "size": 1000
      }
    }
  }
}
~~~

The query fetches tile buckets at zoom 12 for open documents. `size` is the maximum number of buckets returned in the final result, not the number of documents per bucket.

### 3.3. Response and bucket keys

Condensed response:

~~~json
{
  "aggregations": {
    "service_tiles": {
      "buckets": [
        {
          "key": "12/3412/2047",
          "doc_count": 42
        },
        {
          "key": "12/3413/2047",
          "doc_count": 27
        }
      ]
    }
  }
}
~~~

Applications can use the key to compute tile bounds and then draw a polygon or place a marker at the tile center. Do not treat the key as a latitude/longitude coordinate; it is a `zoom/x/y` tile identifier.

### 3.4. Restricting the area with bounds

If the map only displays a viewport, restrict the grid using `bounds`:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "aggs": {
    "visible_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 13,
        "size": 2000,
        "bounds": {
          "top_left": {
            "lat": 11.2,
            "lon": 106.3
          },
          "bottom_right": {
            "lat": 10.3,
            "lon": 107.3
          }
        }
      }
    }
  }
}
~~~

`bounds` limits the geographic area evaluated by the aggregation. It is a bounding rectangle around the viewport, not an arbitrary polygon. If the analysis area has a complex shape, use a `geo_shape` query in the query phase to filter documents before running the grid aggregation.

### 3.5. Bounds in aggregation vs. query filter

The two limiting approaches serve different purposes:

- `bounds` on the grid aggregation limits the region for which buckets are generated.
- `geo_bounding_box` or `geo_shape` in the query limits the input document set for both hits and aggregations.
- If the endpoint only returns aggregations, set `size: 0` and use query filters to narrow the dataset.
- To ensure documents outside access permissions cannot influence results, authorization filters must live in the query/backend; `bounds` is not a security mechanism.

Example filtering both viewport and status simultaneously:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "open" } },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 11.2,
                "lon": 106.3
              },
              "bottom_right": {
                "lat": 10.3,
                "lon": 107.3
              }
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "visible_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 13,
        "size": 2000
      }
    }
  }
}
~~~

When the query already filters the viewport, extra `bounds` inside the aggregation may be unnecessary if the scope is identical. Choose one clear source of scope to prevent two sets of bounds from accidentally diverging.

## 4. Choosing zoom by map detail level

An interactive map needs to adjust `precision` according to zoom. At country scale, large tiles summarize density. As users zoom into a district or neighborhood, smaller tiles are needed to separate nearby clusters.

Reference starting table:

| Map scale | Suggested zoom | Goal |
|---|---:|---|
| Country / wide region | 4–6 | Overall density |
| City / province | 7–9 | Regional clusters |
| District / county | 10–12 | Local distribution |
| Ward / neighborhood | 13–15 | Street-level clusters |
| Small area | 16–18 | High detail; bucket count must be controlled |

This is a starting point, not a rigid mapping. Choose `precision` based on viewport pixel size, point density, target bucket count, and API latency.

### 4.1. Do not scale precision linearly with zoom

Tiles per dimension double when zoom increases by one; total potential tiles quadruple. Increasing zoom from 10 to 15 multiplies potential tiles over the same global area by 1,024.

Consequently, raising `precision` by one or two levels can cause bucket counts to surge. Always bound `size` and `bounds`, then measure actual bucket counts.

### 4.2. Deriving precision from the viewport

A common implementation pattern:

1. Client sends the current bounding box and zoom level.
2. Backend validates bounding box, tenant, and access permissions.
3. Backend maps zoom to an allowed precision.
4. Elasticsearch executes the geo filter and grid aggregation.
5. Backend returns bucket keys, `doc_count`, and metadata needed for the map.
6. Client renders tiles/cells or cluster markers.

Never let clients freely request precision 29. The backend should enforce a maximum precision aligned with SLOs and operational configuration.

## 5. geohash_grid: geohash-based grid

Geohash encodes a location into a string of characters. Leading characters represent broad regions; adding more characters yields smaller cells. Nearby points typically share a longer geohash prefix.

Example of a geohash:

~~~text
w3gvk
~~~

`geohash_grid` groups documents by geohash prefix at the selected `precision`. Unlike `geotile_grid`, keys are geohash strings instead of `zoom/x/y`.

### 5.1. Precision by character length

`geohash_grid` accepts `precision` as a geohash character count from 1 to 12. Current APIs also support specifying approximate precision by distance size such as `1km` or `10m`; verify support in your deployed Elasticsearch version before using distance-based precision.

| Precision | Approx. width × height at Equator | Common purpose |
|---:|---:|---|
| 1 | 5,009 km × 4,993 km | Very broad region |
| 2 | 1,252 km × 624 km | Large region |
| 3 | 156.5 km × 156 km | Province / major metro |
| 4 | 39.1 km × 19.5 km | City / area |
| 5 | 4.9 km × 4.9 km | District or local cluster |
| 6 | 1.2 km × 609 m | Small area |
| 7 | 153 m × 152 m | Neighborhood |
| 8 | 38.2 m × 19 m | Street-level cluster |
| 9 | 4.8 m × 4.8 m | Detailed location |
| 10–12 | ~1.2 m down to a few cm | Ultra-detailed analysis, high cost |

Dimensions vary by latitude; the table shows approximations at the Equator, not fixed global areas. Geohash cells are not strictly square because geohash interleaves longitude and latitude bits. Precision 12 creates cells smaller than a square meter and can consume massive RAM and result size; filter the region before requesting high detail.

### 5.2. geohash_grid query

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "open"
    }
  },
  "aggs": {
    "service_geohashes": {
      "geohash_grid": {
        "field": "location",
        "precision": 6,
        "size": 1000
      }
    }
  }
}
~~~

Illustrative response:

~~~json
{
  "aggregations": {
    "service_geohashes": {
      "buckets": [
        {
          "key": "w3gvkq",
          "doc_count": 42
        },
        {
          "key": "w3gvkr",
          "doc_count": 19
        }
      ]
    }
  }
}
~~~

Geohash keys can be decoded into bounding boxes using a geohash library. Do not treat the key string as a place name or an exact point coordinate.

### 5.3. Restricting the area

You can supply `bounds` to `geohash_grid`:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "aggs": {
    "service_geohashes": {
      "geohash_grid": {
        "field": "location",
        "precision": 6,
        "size": 1000,
        "bounds": {
          "top_left": {
            "lat": 11.2,
            "lon": 106.3
          },
          "bottom_right": {
            "lat": 10.3,
            "lon": 107.3
          }
        }
      }
    }
  }
}
~~~

Combine `bounds` with query filters when restricting the input document set. As with `geotile_grid`, `bounds` is a geographic rectangle.

## 6. Comparing geotile_grid and geohash_grid

| Criterion | `geotile_grid` | `geohash_grid` |
|---|---|---|
| Cell partitioning | Web Mercator XYZ tiles | Geohash prefix |
| Bucket key | `zoom/x/y` | Geohash string |
| Precision | Zoom 0–29 | Number of geohash characters |
| Best suited for | Web maps using slippy tiles | Systems using geohashes or string cell keys |
| Cell shape/size | Square tiles in Web Mercator plane; ground size varies by latitude | Rectangular cells; size varies by precision and location |
| Converting to bounds | Computed directly from `z/x/y` | Decoded via a geohash library |
| Client integration | Easy to align with XYZ tile schemes | Requires geohash decoding or library support |

Choose `geotile_grid` when the frontend already uses Web Mercator tile maps and needs buckets tied to `zoom/x/y` tiles. Choose `geohash_grid` when the system already stores or exchanges geohashes, or needs a hierarchical string cell key.

Both aggregations group geospatial data; they do not replace `geo_distance` or `geo_shape` queries. Grids answer "which cells contain how many points?", whereas geo queries answer "which documents lie within this region or near this location?".

## 7. Computing tile bounds and center for geotile keys

To render tiles, the client/backend must convert a `z/x/y` key into bounds using Web Mercator formulas.

For zoom `z`:

\[
n = 2^z
\]

Longitude of the left edge of tile `x`:

\[
lon_{left} = \frac{x}{n}\times 360 - 180
\]

Longitude of the right edge:

\[
lon_{right} = \frac{x+1}{n}\times 360 - 180
\]

Latitude of the top edge at row `y`:

\[
lat_{top} =
\arctan\left(\sinh\left(\pi\left(1-\frac{2y}{n}\right)\right)\right)
\times \frac{180}{\pi}
\]

Latitude of the bottom edge at row `y+1` is calculated similarly:

\[
lat_{bottom} =
\arctan\left(\sinh\left(\pi\left(1-\frac{2(y+1)}{n}\right)\right)\right)
\times \frac{180}{\pi}
\]

The tile center is computed at `x+0.5` and `y+0.5`. If using a mapping library supporting XYZ tiles, prefer its built-in tile/bounds conversion functions to avoid precision bugs and axis-order mistakes.

### 7.1. Frontend JavaScript example

This is a pure function illustrating how to convert a tile key to bounds; a mapping library can be used instead in a real application:

~~~javascript
function tileBounds(z, x, y) {
  const n = 2 ** z;

  const lon = (tileX) => (tileX / n) * 360 - 180;
  const lat = (tileY) => {
    const radians = Math.atan(
      Math.sinh(Math.PI * (1 - (2 * tileY) / n))
    );
    return (radians * 180) / Math.PI;
  };

  return {
    west: lon(x),
    east: lon(x + 1),
    north: lat(y),
    south: lat(y + 1)
  };
}
~~~

The function returns `west`/`east`/`north`/`south`. When creating a GeoJSON polygon, coordinates must use `[longitude, latitude]` and the polygon ring must be closed by repeating the first point at the end.

## 8. Grid aggregation and document counts

### 8.1. What does doc_count mean?

`doc_count` is the number of documents counted by the aggregation in that bucket. If each document represents one store with one `location`, the count corresponds to the number of stores in the cell. If documents represent events, the count is the number of events.

If a document has multiple `geo_point` values in the same field, a single document can contribute to multiple different cells. Consequently, the sum of `doc_count` across all buckets does not necessarily equal the number of unique documents matched by the query. Clarify the document model before labeling the count as "number of places".

If the field is `geo_shape`, a document is counted in every cell its geometry intersects. A polygon spanning multiple tiles can appear in multiple buckets; `doc_count` then represents the number of shapes intersecting the cell, not the number of polygon centers inside the cell. Thus, the sum of counts across cells can also exceed the number of unique documents.

### 8.2. One document, multiple points

Example document containing multiple locations:

~~~json
{
  "route_id": "R001",
  "checkpoints": [
    { "lat": 10.77, "lon": 106.70 },
    { "lat": 10.78, "lon": 106.71 },
    { "lat": 10.79, "lon": 106.72 }
  ]
}
~~~

If the field is mapped as a multi-valued `geo_point`, one document can touch multiple cells. If business logic needs to count checkpoints, it is better to model each checkpoint as a separate document or use a `nested` model with an appropriate counting design.

### 8.3. Do not sum counts from different zoom levels

One tile at zoom 10 contains multiple tiles at zoom 11. The parent tile's count and the sum of its child tiles' counts describe data in overlapping regions. Do not sum results across multiple precisions, as that double-counts documents.

When the client zooms, update `precision` and re-run the aggregation for the new viewport. Never merge buckets from two zoom levels into one statistical set.

## 9. Combining metric sub-aggregations

Grid buckets can contain metric aggregations to provide insights beyond document counts.

Example computing average rating and service value count in each tile:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "open"
    }
  },
  "aggs": {
    "service_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 12,
        "size": 1000
      },
      "aggs": {
        "average_rating": {
          "avg": {
            "field": "rating"
          }
        },
        "service_count": {
          "value_count": {
            "field": "service_id"
          }
        }
      }
    }
  }
}
~~~

You can add `sum`, `avg`, `min`, `max`, or `value_count` depending on your data model. Remember:

- `doc_count` counts documents in the bucket.
- `value_count` counts values present in the field, not distinct count.
- `cardinality` estimates the number of unique values.
- `avg` only evaluates documents containing a valid field value.

Metrics enable building maps colored by quality, revenue, or activity level rather than density alone.

## 10. Filtering viewport, time, and service type

A map endpoint often accepts multiple filters: viewport, time, status, service type, and tenant.

Example:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "open" } },
        { "terms": { "service_type": ["store", "pickup_point"] } },
        {
          "range": {
            "updated_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 11.2,
                "lon": 106.3
              },
              "bottom_right": {
                "lat": 10.3,
                "lon": 107.3
              }
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "visible_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 13,
        "size": 1500
      }
    }
  }
}
~~~

Place filters inside `bool.filter` to skip relevance score computation. `tenant` must be derived from the server-side security context; clients must never be allowed to swap `tenant_id` arbitrarily to read another tenant's data density.

If a viewport crosses the International Date Line and longitude bounds cross the ±180 meridian, test how bounding boxes are represented according to the API and Elasticsearch version. Do not blindly reorder `west`/`east` without handling date line crossing.

## 11. size, shard_size, and data distribution

### 11.1. size caps the final bucket count

`size` is the maximum number of buckets returned. If there are tens of thousands of cells while `size` is only 1,000, the response contains only the buckets selected by the aggregation's ranking mechanism. Omitted cells do not mean zero documents exist there.

For `geotile_grid` and `geohash_grid`, results usually prioritize buckets with higher `doc_count`. If the map only draws top populated cells, a small `size` may be acceptable. If full viewport coverage is needed, `size` must be large enough or the viewport must be partitioned into controlled sub-queries.

### 11.2. shard_size

`shard_size` controls how many candidate buckets are collected from each shard before the coordinator merges them. Increasing `shard_size` improves retention of sparse buckets but increases intermediate network and memory usage.

Tune in order:

1. Start with a `size` suited to the UI.
2. Measure actual bucket counts and viewport coverage ratio.
3. Increase `shard_size` if data is dispersed and needed buckets are dropped.
4. Measure coordinator heap, response time, and network traffic.
5. Maintain upper caps for `precision`, `size`, and `shard_size`.

Do not blindly raise `shard_size` sky-high to compensate for overly high `precision`.

### 11.3. Interpreting missing buckets

If a cell does not appear in the response, it may be because:

- There are no documents in the cell.
- The cell lies outside `bounds` or query filters.
- The bucket was truncated by `size`/`shard_size`.
- Documents lack valid `geo_point` values.
- A shard errored or the request timed out.

Check `timed_out` and `_shards.failed` before rendering results as complete data. If the response is incomplete, the UI should show a warning state or retry rather than coloring missing areas as zero density.

## 12. Designing a map API by zoom and viewport

A well-designed API controls query size and returns sufficient metadata for the frontend.

### 12.1. Suggested request contract

~~~json
{
  "viewport": {
    "topLeft": {
      "lat": 11.2,
      "lon": 106.3
    },
    "bottomRight": {
      "lat": 10.3,
      "lon": 107.3
    }
  },
  "zoom": 12,
  "serviceTypes": ["store", "pickup_point"],
  "status": "open",
  "from": "2026-11-01T00:00:00Z",
  "to": "2026-12-01T00:00:00Z"
}
~~~

Backend validates:

- Latitude/longitude fall within valid ranges.
- `topLeft` is genuinely above and to the left under standard viewport conventions.
- `from` is earlier than `to` and the time span does not exceed limits.
- `serviceTypes` belong to the allowed list.
- `zoom` is within the backend-supported range.
- Tenant/authorization comes from the security context.

### 12.2. Mapping zoom to precision

Example backend policy:

~~~java
int precisionForZoom(int zoom) {
    if (zoom <= 5) return 5;
    if (zoom <= 8) return 8;
    if (zoom <= 11) return 10;
    if (zoom <= 14) return 12;
    if (zoom <= 16) return 14;
    return 16;
}
~~~

These thresholds are only starting points for benchmarking. Never use client zoom directly as `precision` without bounds. Applications can select geohash precision instead of geotile zoom if the API returns geohash cells.

### 12.3. Client-side debouncing and caching

When users pan the map continuously, clients can fire bursts of requests. Use debounce/throttle to call only after the viewport settles briefly. Cancel stale in-flight requests if the HTTP library supports cancellation.

Cache responses keyed by:

- Index/alias or data version.
- Tenant and access permissions.
- Normalized bounding box.
- Precision.
- Time, service type, and status filters.
- Query/schema version.

Never use a cache key missing tenant or security filters. Never cache private data in a layer shared across users.

## 13. GeoHash Grid and GeoTile Grid in multi-level maps

### 13.1. Zoom out: clustering

At low zoom, many points sit close together. Grid aggregation groups them into large cells. The frontend can render:

- Circles sized by `doc_count`.
- Colors scaled by density.
- Count labels.
- Heatmaps weighted by bucket counts.

### 13.2. Zoom in: increasing detail

When zooming in, the backend selects higher precision. A parent bucket splits into multiple child buckets. There is no need to send all raw markers the moment zoom increases; return only the granularity needed for the current viewport.

### 13.3. Hysteresis to prevent flicker

If precision switches at a single hard zoom threshold, zooming slightly up and down around the boundary can cause the UI to flicker modes repeatedly. Use slight hysteresis or debouncing to stabilize precision transitions—for example, only stepping up precision when zoom exceeds an upper threshold and stepping down only when zoom drops slightly below a lower threshold.

This is an application-side UX decision; Elasticsearch simply runs the aggregation at whichever precision is requested.

## 14. Java and Spring Boot

### 14.1. Sending geotile_grid with Java HttpClient and Jackson

Use Maps to construct JSON DSL instead of string concatenation. Java 17 example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public class MapTileAggregationClient {
    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final ObjectMapper mapper = new ObjectMapper();
    private final String elasticsearchUrl;
    private final String apiKey;

    public MapTileAggregationClient(
            String elasticsearchUrl,
            String apiKey
    ) {
        this.elasticsearchUrl = elasticsearchUrl;
        this.apiKey = apiKey;
    }

    public String loadTiles(
            double topLat,
            double leftLon,
            double bottomLat,
            double rightLon,
            int precision
    ) throws Exception {
        Map<String, Object> body = Map.of(
            "size", 0,
            "query", Map.of(
                "term", Map.of("status", "open")
            ),
            "aggs", Map.of(
                "visible_tiles", Map.of(
                    "geotile_grid", Map.of(
                        "field", "location",
                        "precision", precision,
                        "size", 1500,
                        "bounds", Map.of(
                            "top_left", Map.of(
                                "lat", topLat,
                                "lon", leftLon
                            ),
                            "bottom_right", Map.of(
                                "lat", bottomLat,
                                "lon", rightLon
                            )
                        )
                    )
                )
            )
        );

        String json = mapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                elasticsearchUrl + "/service-locations/_search"
            ))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Grid aggregation failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

This example illustrates request construction. Production requires TLS, timeouts, connection pooling, credentials from a secret manager, and access control checks. Parameters `topLat`/`leftLon`/`bottomLat`/`rightLon` must be validated before placing them in the query.

### 14.2. Parsing geotile buckets

~~~java
JsonNode root = mapper.readTree(responseBody);
JsonNode buckets = root
    .path("aggregations")
    .path("visible_tiles")
    .path("buckets");

for (JsonNode bucket : buckets) {
    String tileKey = bucket.path("key").asText();
    long count = bucket.path("doc_count").asLong();

    // Parse tileKey in zoom/x/y structure.
    // Build DTO containing key, count, and bounds to return to frontend.
}
~~~

Keep `tileKey` as an opaque string in the API layer if the frontend already has an XYZ decoding library. If the backend computes bounds itself, test the formula across multiple zoom levels and latitudes.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch provides `GeoPoint` to map coordinates in documents:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;

@Document(indexName = "service-locations")
public class ServiceLocation {
    @Id
    private String serviceId;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.GeoPoint)
    private GeoPoint location;

    public ServiceLocation() {
    }

    public ServiceLocation(
            String serviceId,
            String status,
            GeoPoint location
    ) {
        this.serviceId = serviceId;
        this.status = status;
        this.location = location;
    }
}
~~~

You can instantiate `GeoPoint` with latitude and longitude using the constructor of your Spring Data version. When `geotile_grid`/`geohash_grid` is needed, use `NativeQuery`/`ElasticsearchOperations` or the Java API Client to send the aggregation DSL. Builder names and aggregation response parsing vary by version; verify against your project's dependencies before copying code to production.

### 14.4. Separating map DTOs from stored documents

Do not return the entire `_source` of service locations just to render a grid. Response DTOs should contain only necessary fields such as:

- bucket key.
- `doc_count`.
- bounds or center if needed by the frontend.
- aggregated metrics permitted for display.
- precision and timestamp/data version if needed.

This reduces payload size and avoids accidentally leaking detailed location information when users only need cell density.

## 15. Performance and operations

### 15.1. Precision is the cardinality knob

Increasing `precision` shrinks cells and rapidly increases potential bucket counts. Cap:

- Maximum `precision`.
- Maximum `size`.
- Maximum `shard_size`.
- Viewport area.
- Query time window.
- Concurrent map requests.

If the viewport is wide and precision is high, prompt the client to zoom in or automatically lower precision.

### 15.2. Filter before aggregating

Use `bool.filter` to restrict tenant, status, service type, and time. If only grids are needed, set `size: 0` to omit hits. `geo_bounding_box` queries narrow input documents to the viewport.

Early filtering reduces the number of documents the aggregation must process, though it does not eliminate bucket creation overhead. Benchmark against realistic data densities.

### 15.3. Shard topology and data distribution

Grid aggregation is a distributed operation. Each shard produces candidate buckets which the coordinator merges. Too many shards increase coordination overhead; skewed data distribution can overload specific shards.

Measure on near-production topology. Do not increase primary shards solely to speed up geospatial aggregations without benchmarking and evaluating indexing/search trade-offs.

### 15.4. Monitoring

Monitor:

- Search latency P50/P95/P99.
- CPU, heap, and GC on data nodes and coordinators.
- Search thread pool queue/rejections.
- Returned bucket counts and precision.
- Response size.
- Shard failures, timeouts, and input document counts.
- Rate of requests capped on precision/size.

Use the Profile API selectively when investigating specific queries. Profiling adds overhead and does not replace benchmarking under representative load.

## 16. Security and location privacy

Location data can be sensitive. Grid aggregation reduces display precision, yet does not automatically anonymize data.

- Derive tenant from an authenticated security context.
- Apply authorization filters in the query before aggregation.
- Do not let clients arbitrarily choose index, tenant, or field.
- Avoid returning overly detailed buckets when cell document counts are tiny.
- Consider minimum display thresholds (e.g., only display cells when `doc_count` meets a business threshold).
- Restrict high precision for sensitive data such as device locations or home addresses.
- Do not log exact coordinates, API keys, or requests containing PII unnecessarily.
- Gate raw data export permissions separately from viewing density maps.

A UI `doc_count` threshold reduces leakage risk, but is not a strict privacy guarantee. If data requires strict anonymization, design privacy-preserving statistical methods at the data layer and access policy level.

## 17. Common errors and troubleshooting

| Error | Consequence | Fix |
|---|---|---|
| Swapped latitude and longitude | Points appear in the wrong country or off the map | Standardize order; `geo_point` arrays and GeoJSON are `[lon, lat]` |
| Running grid aggregation on a non-`geo_point` field | Query fails or yields incorrect results | Check mapping |
| Precision too high | Many buckets, rising latency and memory | Map zoom to bounded precision |
| `size` too small | Low-density cells are dropped | Increase `size` or partition the viewport |
| `shard_size` too small | Candidate buckets dropped at shards | Benchmark and increase cautiously |
| Confusing bucket key with coordinates | Markers placed in wrong locations | Decode `z/x/y` or geohash into bounds |
| Using aggregation `bounds` as authorization | Risk of leaking cross-tenant data | Filter tenant in query/backend |
| Using `bounds` without viewport query | Hits and aggregations differ unexpectedly | Define query scope and aggregation scope clearly |
| Treating `doc_count` as unique places | Miscounts with multi-valued documents | Review document model and field semantics |
| Summing buckets across multiple precisions | Double-counts parent/child cells | Sum only within the same grid/precision and scope |
| Ignoring timeouts/shard failures | Map renders missing cells as zero count | Check response health before publishing |
| Firing API on every pan/zoom frame | High load and stale responses overwrite newer ones | Debounce, cancel, and attach request sequence numbers |
| Cache missing tenant/filters | Cross-user data leakage | Include full scope and permissions in cache keys |
| Rendering cells with very low counts | Enables inferring individual locations | Apply minimum thresholds and privacy policies |

## 18. Practice exercises

### Exercise 1 — Create a geo_point index

Create the `service-locations` index with a `location` field of type `geo_point`. Index at least 1,000 points across multiple service types. Verify mapping and confirm coordinates on a map.

### Exercise 2 — geotile_grid at multiple zoom levels

Run `geotile_grid` with precisions 8, 10, 12, and 14 on the same viewport. Record bucket count, total `doc_count`, latency, and response size. Explain how these change as zoom increases.

### Exercise 3 — geohash_grid

Run `geohash_grid` with precisions 4, 5, 6, and 7. Use a geohash library to decode cells into bounding boxes and plot them on a map. Compare cells with `geotile_grid` over a comparable area.

### Exercise 4 — Bounds and query filters

Run an aggregation with only `bounds`, then add `geo_bounding_box` to the query. Compare document sets, hits, and buckets. Explain why aggregation `bounds` does not replace query filters.

### Exercise 5 — Metrics inside cells

Nest `avg(rating)`, `value_count(service_id)`, and another suitable metric inside grid buckets. Create a heatmap by count and another color layer by average rating.

### Exercise 6 — Multi-valued geo_point

Index a document containing multiple checkpoints in different cells. Observe how one document can contribute to multiple buckets and explain why total `doc_count` can exceed unique documents.

### Exercise 7 — Viewport-driven API

Build an endpoint accepting viewport, zoom, service types, and time range. Backend validates coordinates, caps precision, injects tenant filters from security context, and returns bucket DTOs.

### Exercise 8 — Debounce and cache

Simulate continuous map panning. Add debounce/cancellation, ensuring stale responses cannot overwrite newer ones. Verify cache keys include tenant, filters, bounds, and precision.

### Exercise 9 — Privacy thresholds

Generate synthetic location data. Experiment with hiding cells with `doc_count` under 3, 5, and 10. Assess the impact on map utility and inference risks from neighboring cells.

## 19. Key takeaways

- `geotile_grid` partitions `geo_point` data into Web Mercator tiles with `zoom/x/y` keys; precision is zoom level from 0 to 29.
- `geohash_grid` partitions `geo_point` data by geohash prefix; precision is character count from 1 to 12; current APIs also support approximate precision by distance size.
- Both grid aggregations also support `geo_shape`; a shape is counted in every cell it intersects. Check licensing if aggregating `geo_shape` in the Elastic Stack.
- `geotile` fits XYZ/slippy maps; `geohash` fits systems using geohash cells or hierarchical string keys.
- Higher precision shrinks cells and rapidly increases potential buckets; map precision to zoom and viewport.
- `bounds` restricts the aggregation region; `geo_bounding_box`/`geo_shape` queries restrict input documents.
- `size` caps final buckets; `shard_size` governs candidate counts per shard.
- Bucket keys are not coordinates; decode them into bounds or centers before rendering.
- `doc_count` counts documents in the bucket; multi-valued documents can contribute to multiple buckets.
- Never sum buckets across different precisions because parent/child cells overlap.
- Combine grids with metric sub-aggregations to create heatmaps by rating, revenue, or volume.
- Validate coordinates and `[longitude, latitude]` order at system boundaries.
- Protect tenants and sensitive locations via query authorization, precision caps, and display thresholds.
- Monitor latency, bucket counts, memory, shard failures, and timeouts under realistic load.

Grid aggregations enable Elasticsearch to turn massive location datasets into mappable, analyzable cells. User experience quality hinges on picking the right grid, precision, viewport, bucket limits, and location privacy controls.
