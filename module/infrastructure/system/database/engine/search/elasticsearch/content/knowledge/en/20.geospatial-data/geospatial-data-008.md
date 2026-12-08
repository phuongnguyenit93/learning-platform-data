# Validating Invalid Data and Spatial Query Cost

## 1. Why must geospatial data be validated?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is used to index and search documents, from full-text search to spatial queries. Geospatial data often arrives from GPS devices, mapping apps, partners, or GeoJSON files. These sources may use different coordinate conventions, send out-of-range values, swap longitude/latitude order, omit dimensions, or supply invalid polygons.

A document can be indexed successfully while still containing coordinates that are wrong from a business standpoint. For instance, `[106.7, 10.8]` is longitude before latitude per GeoJSON, whereas the string `"10.8,106.7"` is latitude before longitude. If the two numbers are swapped while both remain within valid ranges, Elasticsearch cannot tell that the location was misplaced.

Spatial queries also carry very different costs. Filtering points inside a simple bounding box is usually much cheaper to process than evaluating intersections among polygons with tens of thousands of vertices. Choosing the wrong field type, overly complex shapes, or overly broad query ranges can drive up latency and CPU load.

This lesson focuses on two capabilities: **controlling geometry quality before and during indexing**, and **estimating, measuring, and reducing spatial query cost**.

After this lesson, learners will be able to:

1. Validate latitude, longitude, coordinate order, and GeoJSON/WKT structure.
2. Distinguish the behaviors of `ignore_malformed`, `ignore_z_value`, `coerce`, and `validation_method`.
3. Track ignored fields via the `_ignored` metadata field.
4. Choose `geo_point` or `geo_shape` based on data type and query needs.
5. Choose `geo_bounding_box`, `geo_distance`, or `geo_shape` query based on the objective.
6. Explain factors that increase indexing and search cost.
7. Use filter context, the Profile API, and benchmarks to diagnose slow queries.
8. Build a workflow to ingest, quarantine, and remediate invalid geospatial data.

## 2. Validating coordinates before indexing

### 2.1. Latitude and longitude ranges

For WGS-84 geographic coordinates:

| Component | Valid range | Meaning |
| --- | --- | --- |
| Latitude | `-90` to `90` | North positive, South negative |
| Longitude | `-180` to `180` | East positive, West negative |

Validate data in the application layer or ingest pipeline before sending to Elasticsearch:

- Both values must be finite numbers; reject `NaN`, `Infinity`, empty strings, or unparseable values.
- Latitude must fall within `[-90, 90]`.
- Longitude must fall within `[-180, 180]`.
- Confirm units are degrees, not radians.
- Confirm the coordinate system is WGS-84 if the data will be indexed into `geo_point` or `geo_shape`.
- Verify longitude/latitude order matches the input format.
- Check whether coordinates lie inside the expected business region. A mathematically valid pair of numbers can still be in the wrong country, city, or region.

Range checks alone do not catch every error. A pair of numbers can be range-valid yet lie in a completely different area than the producer intended. Therefore, check both schema and source conventions.

### 2.2. Coordinate order depends on format

This is a frequent mistake when exchanging data between mapping APIs, GeoJSON, and Elasticsearch:

| Format | Order | Example |
| --- | --- | --- |
| `geo_point` object | `lat`, `lon` | `{"lat": 10.78, "lon": 106.70}` |
| `geo_point` string | `lat,lon` | `"10.78,106.70"` |
| `geo_point` array | `lon,lat` | `[106.70, 10.78]` |
| GeoJSON | `lon,lat` | `{"type":"Point","coordinates":[106.70,10.78]}` |
| WKT | `lon lat` | `"POINT (106.70 10.78)"` |

The three representations below describe the same point:

```json
{
  "location_object": {
    "lat": 10.78,
    "lon": 106.70
  },
  "location_array": [106.70, 10.78],
  "location_string": "10.78,106.70"
}
```

In a real mapping, each field should have a single published convention for producers. Do not allow producers to arbitrarily mix objects, arrays, or strings based on personal preference.

### 2.3. Points with a third dimension

GeoJSON can contain coordinates `[longitude, latitude, altitude]`. By default, `geo_point` mapping allows 3D values to be retained in `_source`, while indexing only latitude and longitude; the third dimension is ignored in spatial queries.

`ignore_z_value` controls this behavior:

| Setting | Behavior |
| --- | --- |
| `true` (default) | Accepts points with a third dimension; indexes only the first two dimensions, preserving the input value in `_source`. |
| `false` | Rejects points with more than two dimensions. |

If altitude has business meaning—such as distinguishing building floors, flight altitude, or terrain elevation—do not assume `geo_point` indexes that dimension. Store altitude in a separate numeric field and define appropriate 3D query semantics.

## 3. Validating GeoJSON, WKT, and polygons

### 3.1. Geometric structure

`geo_shape` supports geometries including `Point`, `MultiPoint`, `LineString`, `MultiLineString`, `Polygon`, `MultiPolygon`, `GeometryCollection`, and Elasticsearch extensions such as `Envelope` and `Circle`.

Several key validation checks:

- Geometry must have a supported `type` and `coordinates` matching that type's structure.
- Coordinate pairs must follow `[longitude, latitude]` order.
- Each position must have a dimensionality matching the data policy.
- Polygon rings must be closed: first and last coordinates match.
- A polygon linear ring must have at least four positions, including the final closing position.
- Outer and inner rings must follow the chosen orientation rule.
- Check for self-intersecting polygons, holes, nested rings, and empty geometries per business standards.
- For geometries crossing the 180-degree meridian, check representation and orientation around the International Date Line.

Example rectangular polygon with a closed outer ring:

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [106.68, 10.76],
      [106.72, 10.76],
      [106.72, 10.79],
      [106.68, 10.79],
      [106.68, 10.76]
    ]
  ]
}
```

For GeoJSON, the right-hand rule requires the outer ring to run counterclockwise and inner rings to run clockwise. GeoJSON uses `RIGHT` orientation by default; orientation can be specified at the document level when handling special cases. For WKT, the mapping `orientation` defines the default for polygons because WKT does not mandate a single default direction.

### 3.2. Do not confuse valid syntax with business-valid geometry

A polygon may parse cleanly yet still be semantically wrong:

- Coordinates are in range but `lon`/`lat` are swapped.
- Syntactically valid polygon covers the wrong continent.
- Self-intersecting rings or misplaced holes.
- Boundary crossing the International Date Line interpreted in the unintended direction.
- Geometry has hundreds of thousands of vertices even though business precision only needs a few meters.

Elasticsearch does not replace a full GIS validation pipeline. For cadastral data, legal boundaries, restricted zones, or safety zones, validate using business rules and dedicated GIS tools before indexing.

## 4. Options for handling invalid data

### 4.1. ignore_malformed on geo_point

For `geo_point`, `ignore_malformed` defaults to `false`. If the point format is invalid or coordinates are out of range, Elasticsearch rejects the document.

When `ignore_malformed: true` is set, malformed fields can be ignored while other fields of the document are still indexed. However, there is an important exception: if the point format is valid but latitude/longitude exceed valid bounds, Elasticsearch will **normalize the coordinates into valid bounds and index the point**. This is specific to `geo_point`; it does not simply skip the field, and `_ignored` is not populated for this normalization case.

Example strict mapping:

```http
PUT /places_strict
{
  "mappings": {
    "properties": {
      "name": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point",
        "ignore_malformed": false,
        "ignore_z_value": false
      }
    }
  }
}
```

Example tolerant mapping:

```http
PUT /places_tolerant
{
  "mappings": {
    "properties": {
      "name": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point",
        "ignore_malformed": true,
        "ignore_z_value": false
      }
    }
  }
}
```

Do not enable `ignore_malformed` merely to reduce ingest errors. With `geo_point`, normalizing out-of-range coordinates can turn bad data into an entirely different location that the producer never intended to send.

### 4.2. ignore_malformed on geo_shape

For `geo_shape`, `ignore_malformed` defaults to `false`. Malformed GeoJSON or WKT causes the document to be rejected. If set to `true`, the malformed shape may be ignored while remaining document fields are still indexed.

Unlike `geo_point`'s normalization exception, do not expect a malformed polygon to be auto-repaired just because `ignore_malformed: true`. An ignored field will not participate in spatial queries.

```http
PUT /areas_strict
{
  "mappings": {
    "properties": {
      "area_name": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape",
        "ignore_malformed": false,
        "ignore_z_value": false,
        "coerce": false,
        "orientation": "right"
      }
    }
  }
}
```

### 4.3. coerce on geo_shape

For `geo_shape`, `coerce: true` automatically closes a polygon's linear ring if the producer forgot to repeat the initial coordinate at the end. The default is `false`.

```http
PUT /areas_coerced
{
  "mappings": {
    "properties": {
      "boundary": {
        "type": "geo_shape",
        "coerce": true
      }
    }
  }
}
```

`coerce` only handles unclosed rings. It is not a cure-all for geometric errors: it does not fix swapped coordinates, self-intersecting polygons, malformed ring structures, or invalid business regions.

Do not confuse `coerce` in the mapping with `validation_method: COERCE` in geo queries. One acts when indexing a shape; the other acts on geometry passed into a query.

### 4.4. ignore_z_value

`ignore_z_value` defaults to `true` for `geo_point` and `geo_shape`. When enabled, 3D points are accepted, but only the two horizontal dimensions are indexed. When set to `false`, data with more than two dimensions is rejected.

For applications requiring altitude, you should:

1. Define clearly whether producers may send 3D coordinates.
2. If unsupported, set `ignore_z_value: false` to catch errors early.
3. If altitude is supported, store elevation in a separate numeric field and define query semantics.

### 4.5. validation_method in geo queries

Some geo queries such as `geo_distance` and `geo_bounding_box` have a `validation_method` parameter to control the coordinates of the **query point/shape**:

| Value | Meaning |
| --- | --- |
| `STRICT` (default) | Rejects query coordinates outside valid bounds. |
| `IGNORE_MALFORMED` | Accepts malformed coordinates per query rules. |
| `COERCE` | Attempts to infer/adjust query coordinates to valid bounds. |

This parameter does not fix already-indexed data. Never use it to replace ingestion-time validation.

Example:

```json
{
  "query": {
    "geo_distance": {
      "distance": "5km",
      "validation_method": "STRICT",
      "location": {
        "lat": 10.78,
        "lon": 106.70
      }
    }
  }
}
```

In production, keep `STRICT` for user input unless there is an explicit normalization rule. If a producer sends out-of-range coordinates, return an actionable error instead of silently relocating the point.

## 5. Tracking documents with ignored fields

When the mapping allows `ignore_malformed`, ignored fields may be recorded in the `_ignored` metadata field. You can query this field to find documents whose geospatial data was not indexed:

```http
GET /places_tolerant/_search
{
  "query": {
    "term": {
      "_ignored": "location"
    }
  }
}
```

You can combine this with `exists` to inspect field status:

```http
GET /places_tolerant/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "exists": {
            "field": "name"
          }
        }
      ],
      "must_not": [
        {
          "exists": {
            "field": "location"
          }
        }
      ]
    }
  }
}
```

Note: `_ignored` does not record cases where an out-of-range `geo_point` was successfully normalized. To audit those cases, validate at the application/ingest layer and record a separate flag or error entry. `_source` may retain the original coordinates while the indexed value is normalized.

A safe ingestion pipeline should:

- Record source ID, timestamp, original coordinates, and validation failure reason.
- Quarantine invalid records for correction or replay.
- Track error rates by producer, app version, and geometry type.
- Never hide pipeline errors simply by turning on `ignore_malformed`.
- Reconcile indexed document counts against source record counts.

## 6. Choosing geo_point or geo_shape

| Criterion | geo_point | geo_shape |
| --- | --- | --- |
| Primary data | One or more points | Points, lines, polygons, multipolygons, and complex geometries |
| Examples | Store, device, driver locations | District boundaries, delivery zones, routes |
| Common queries | Bounding box, distance, geo sort, grid aggregation | Shape relations, bounding box, distance, grid aggregation |
| Indexing cost | Generally lighter than complex shapes | Tessellation depends on vertex count and geometry complexity |
| Key validation | Range, `lat`/`lon` order, third dimension | GeoJSON/WKT, rings, orientation, topology, and vertex count |

If you only need to find places near a user, use `geo_point`. If you need to check whether a store or route intersects a zone, use `geo_shape`.

### 6.1. index and doc_values

Geo fields support `index` and `doc_values` options:

- `index: true` (default) enables fast spatial queries.
- `index: false` can reduce indexing cost, but queries relying solely on doc values will be noticeably slower.
- `doc_values` supports operations such as aggregations or scripting.

Do not disable `index` on fields frequently used in geo queries when latency is a primary requirement. Base decisions on actual workload, not storage footprint alone.

## 7. Cost of different spatial query types

There is no fixed cost ranking across all datasets. Actual cost depends on shard count, candidate documents, cardinality, points per document, geometric complexity, and query scope. Use the characteristics below for initial query selection.

### 7.1. Geo bounding box

`geo_bounding_box` finds points or shapes intersecting a rectangle. It is typically the simplest choice for viewport-based maps or rectangular area queries:

```http
GET /places/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 10.82,
                "lon": 106.65
              },
              "bottom_right": {
                "lat": 10.72,
                "lon": 106.78
              }
            }
          }
        }
      ]
    }
  }
}
```

Corner objects use `lat` and `lon` pairs. If passing arrays or GeoJSON, the order is `[lon, lat]`.

Cost depends on bounding box area and point density. An overly wide viewport can match most documents. For maps, bound the area to the actual viewport and combine with suitable business filters.

### 7.2. Geo distance

`geo_distance` finds points or shapes within a radius around a center:

```http
GET /places/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "geo_distance": {
            "distance": "3km",
            "distance_type": "arc",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  }
}
```

`distance_type` has two options:

| Value | Characteristics |
| --- | --- |
| `arc` (default) | Computes distance along an arc, more accurate for geographic distances. |
| `plane` | Faster, but less accurate over long distances and near the poles. |

Only consider `plane` when the range is small, error is acceptable, and it has been benchmarked. Do not use it as a default optimization for global queries.

For documents with multiple locations, the query matches if at least one point meets the distance condition. Account for this when designing data models and interpreting matched document counts.

### 7.3. Geo shape relation

The `geo_shape` query compares an indexed geometry against a query geometry. Key relations:

| Relation | Meaning |
| --- | --- |
| `INTERSECTS` | The two geometries share at least one point; default. |
| `WITHIN` | The indexed shape lies completely inside the query shape. |
| `CONTAINS` | The indexed shape completely encloses the query shape. |
| `DISJOINT` | The two geometries share no points. |

Example finding stores whose `service_area` intersects a regional polygon:

```http
GET /places/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_shape": {
            "service_area": {
              "shape": {
                "type": "Polygon",
                "coordinates": [
                  [
                    [106.68, 10.76],
                    [106.72, 10.76],
                    [106.72, 10.79],
                    [106.68, 10.79],
                    [106.68, 10.76]
                  ]
                ]
              },
              "relation": "intersects"
            }
          }
        }
      ]
    }
  }
}
```

The `WITHIN` and `CONTAINS` relations must be read in query direction: `WITHIN` requires the indexed geometry to lie inside the query geometry; `CONTAINS` requires the indexed geometry to enclose the query geometry. Line geometries are not supported for the `WITHIN` relation.

Geo shape relations are evaluated in Lucene's 2D longitude/latitude geographic space; they are not great-circle distance calculations on an ellipsoid. For surface distances on Earth, use `geo_distance`. If business logic demands exact OGC/DE-9IM semantics, test and verify behavior in your GIS system.

### 7.4. Complexity of geo_shape

Elasticsearch indexes geo shapes by decomposing geometries into a triangular mesh and indexing those triangles in a BKD tree. Tessellation cost depends primarily on the vertex count of polygons/multipolygons.

This leads to several practices:

- Do not index polygons with hundreds of thousands of vertices if business logic only requires approximate boundaries at the zoom level in use.
- Use data simplified within a business-approved tolerance.
- Avoid sending extremely complex query shapes on every user request.
- Split huge geometries into logical parts if semantics and data management permit.
- Store frequently reused shapes in a separate index and reference them via `indexed_shape` when appropriate.
- Benchmark both indexing and query cost after simplification; reducing vertex count can improve both ingest and search.

`indexed_shape` reuses stored shapes instead of resending full GeoJSON in every request. It reduces repeated client payload; it does not make the underlying spatial comparison free.

## 8. Reducing query cost

### 8.1. Narrow candidates with filters

Place spatial conditions in `bool.filter` alongside business conditions:

```json
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-01"
          }
        },
        {
          "term": {
            "status": "active"
          }
        },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  }
}
```

Filter context skips relevance score computation for those clauses. It suits mandatory conditions such as location, status, tenant, or time. Query planner and caching behavior also depend on version, data, and request; do not assume every filter is cached or executed in strict JSON order.

### 8.2. Choose just enough geometry

- Use bounding box when only rectangular viewport bounds are needed.
- Use distance when the requirement is a radius around a center.
- Use shape relation when polygon/line/shape relationships are needed.
- Reduce query polygon and indexed polygon complexity within business tolerance.
- Do not query globally if users only need a small area.
- For multi-tenant or multi-type datasets, add appropriate filters to avoid scanning unrelated data.

### 8.3. Control shard count and points per document

A search request usually hits the shards hosting the index. Too many tiny shards add coordination overhead; too few huge shards force one shard to process too much data. Configure shard count according to index size, distribution capacity, and query load.

If each document holds thousands of points, `geo_distance` can match the document just because one point in the array lies within radius. Evaluate whether locations should be split into separate documents based on query needs and business entity boundaries.

### 8.4. Reduce payload and unnecessary work

- Return only needed fields via `_source` filtering.
- Choose a `size` tailored to the UI page.
- If exact total hits aren't needed, consider `track_total_hits: false`.
- Avoid running many concurrent complex polygon queries over wide areas.
- Configure timeouts and load limits in the application layer; timeouts don't make queries cheaper, yet protect system stability.

These choices reduce auxiliary work and payload. They do not replace choosing the right geometric query or reducing shape complexity.

## 9. Measuring cost with Profile API and benchmarks

### 9.1. Using Profile API to diagnose

Add `profile: true` to a search request to inspect query component timings on each shard:

```http
GET /places/_search
{
  "profile": true,
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  }
}
```

The Profile response provides timing and breakdown of search components. It is a debugging tool, not a production benchmark: the Profile API adds significant overhead, produces verbose responses, and does not measure network latency, request queue wait time, or coordinating node shard-merge time.

### 9.2. Distinguishing timing metrics

| Metric | Shows | Limitations |
| --- | --- | --- |
| `took` | Time Elasticsearch spent processing the search request | Excludes full network/client time. |
| Profile timing | Component query time per shard | Adds overhead; does not reflect end-to-end latency. |
| Client latency | Time from application send to response receipt | Includes network, queueing, serialization, and client processing. |
| p50/p95/p99 | Latency distribution across runs | Requires representative workload and dataset. |

Do not conclude a query is faster from a single run. Caches, refreshes, merges, concurrent load, and shard placement can alter numbers.

### 9.3. Benchmark procedure

1. Select a representative query set: bounding box, distance, and shape relations.
2. Use the same data snapshot, mapping, shard count, and cluster configuration.
3. Record document count, points per document, shape vertex count, and query scope.
4. Run warm-up queries before sampling.
5. Measure multiple runs under low load and near-production concurrent load.
6. Record p50, p95, p99, throughput, CPU, heap, shard-level timing, and response size.
7. Vary one factor at a time, such as radius, vertex count, page size, or filters.
8. Compare ingest cost as well if changing mappings, geometries, or index settings.

A useful benchmark table:

| Case | Query | Scope | Shape complexity | p50 | p95 | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| A | `geo_bounding_box` | Small viewport | Point | Measure live | Measure live | Baseline |
| B | `geo_distance` | 3 km radius | Point | Measure live | Measure live | `arc` |
| C | `geo_shape intersects` | Regional polygon | 50 vertices | Measure live | Measure live | Simple shape |
| D | `geo_shape intersects` | Large polygon | 10,000 vertices | Measure live | Measure live | Compare cost |

Latency cells must be measured on an actual cluster; no universal latency number applies to every index.

## 10. Workflow for handling invalid data

A geospatial data ingestion pipeline can follow these steps:

```mermaid
flowchart TD
    A["Receive record from producer"] --> B["Validate schema and format"]
    B --> C{"Valid point/shape?"}
    C -->|"No"| D["Log error and quarantine record"]
    C -->|"Yes"| E["Validate business rules"]
    E --> F{"Inside valid region?"}
    F -->|"No"| D
    F -->|"Yes"| G["Index into Elasticsearch"]
    G --> H["Monitor _ignored and error rate"]
    D --> I["Fix data or request producer resend"]
```

### 10.1. Schema validation

Check:

- Required fields are present.
- Data types are numeric or valid geometries.
- Coordinate order matches schema specification.
- Latitude/longitude fall within valid ranges.
- No `NaN` or `Infinity`.
- GeoJSON type and dimensionality match schema.
- Polygon rings are closed, have enough points, and have the right orientation.

### 10.2. Business validation

Beyond schema, check:

- Location must lie within the country or service area.
- Store must lie inside the tenant's managed territory.
- GPS timestamp is not stale or unreasonably in the future.
- Device location does not jump an impossible physical distance between consecutive pings.
- Polygon boundaries do not extend outside licensed territory.

These checks are application logic. Elasticsearch cannot determine whether coordinates are business-valid from latitude/longitude alone.

### 10.3. Observability and feedback

Monitor:

- Count of documents rejected at index time.
- Count of fields appearing in `_ignored`.
- Rate of normalized points (if tracked by the application).
- Count of polygons quarantined due to topology.
- Rate of geo query timeouts and p95/p99 latency.
- Average and high-percentile geometry vertex counts.

Alert when malformed rates spike by producer or app version. Looking only at successfully indexed document counts can miss silently ignored geospatial fields.

## 11. REST API lab: validating and querying geospatial data

The lab uses a dedicated index `lab_geo_validation_008`. Run the `HEAD` request first; only create the index if the name does not yet exist. If the name is already taken, pick another name and replace it consistently across all requests. Coordinates in this lab are illustrative only.

### Step 1 — Create a strict mapping

```http
HEAD /lab_geo_validation_008
```

If the index does not exist:

```http
PUT /lab_geo_validation_008
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "name": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "location": {
        "type": "geo_point",
        "ignore_malformed": false,
        "ignore_z_value": false
      },
      "service_area": {
        "type": "geo_shape",
        "ignore_malformed": false,
        "ignore_z_value": false,
        "coerce": false,
        "orientation": "right"
      }
    }
  }
}
```

Strict mapping catches out-of-range coordinates, malformed geometries, and out-of-schema fields early. In production, shard and replica counts must reflect data scale and availability requirements.

### Step 2 — Index several valid documents

```http
PUT /lab_geo_validation_008/_doc/place-001?refresh=wait_for
{
  "name": "Cafe North",
  "active": true,
  "location": {
    "lat": 10.7800,
    "lon": 106.7000
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.68, 10.76],
        [106.72, 10.76],
        [106.72, 10.79],
        [106.68, 10.79],
        [106.68, 10.76]
      ]
    ]
  }
}

PUT /lab_geo_validation_008/_doc/place-002?refresh=wait_for
{
  "name": "Cafe West",
  "active": true,
  "location": [106.6900, 10.7750]
}

PUT /lab_geo_validation_008/_doc/place-003?refresh=wait_for
{
  "name": "Cafe East",
  "active": false,
  "location": "10.7820,106.7150"
}
```

All three `geo_point` representations in this example are valid: `lat/lon` object, `[lon,lat]` array, and `lat,lon` string.

### Step 3 — Try indexing an out-of-range point

The following request uses an array in `[lon,lat]` order, with latitude equal to 95:

```http
PUT /lab_geo_validation_008/_doc/place-invalid
{
  "name": "Invalid Point",
  "active": true,
  "location": [106.70, 95.0]
}
```

With `ignore_malformed: false`, Elasticsearch rejects the document. Inspect the error response and log the source ID for handling. You can then test on a separate lab index with `ignore_malformed: true` to observe `geo_point` normalization behavior; do not use this behavior as a production data-cleansing policy without explicit business rules.

### Step 4 — Try an unclosed polygon

The polygon below omits the final point repeating the first point:

```http
PUT /lab_geo_validation_008/_doc/area-invalid
{
  "name": "Invalid Area",
  "active": true,
  "location": {
    "lat": 10.77,
    "lon": 106.70
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.68, 10.76],
        [106.72, 10.76],
        [106.72, 10.79],
        [106.68, 10.79]
      ]
    ]
  }
}
```

With `coerce: false`, an unclosed ring is malformed and the document is rejected. Create another lab index with `coerce: true` and resend the geometry to observe Elasticsearch auto-closing the ring. Note that this operation does not repair self-intersecting polygons or polygons in the wrong region.

### Step 5 — Run a bounding box query

```http
GET /lab_geo_validation_008/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 10.82,
                "lon": 106.65
              },
              "bottom_right": {
                "lat": 10.72,
                "lon": 106.78
              }
            }
          }
        }
      ]
    }
  }
}
```

This query returns active documents with points inside the viewport. `place-003` is excluded because `active` is `false`.

### Step 6 — Run a distance query

```http
GET /lab_geo_validation_008/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "3km",
            "distance_type": "arc",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.78,
          "lon": 106.70
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
```

The query finds points within a 3 km radius and sorts by ascending distance. If a document contains multiple points, understand how Elasticsearch picks the distance for sorting and how the document counts as a match.

### Step 7 — Run a shape relation query

```http
GET /lab_geo_validation_008/_search
{
  "size": 10,
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.68, 10.76],
              [106.72, 10.76],
              [106.72, 10.79],
              [106.68, 10.79],
              [106.68, 10.76]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

In this lab only `place-001` has `service_area`; documents lacking this field do not match. Try `intersects`, `within`, and `contains` sequentially with different query polygons to understand relation directions.

### Step 8 — Check ignored fields

On a lab index mapped with `ignore_malformed: true`, try indexing a malformed `geo_shape` field alongside other valid fields in the document. Then search for documents with ignored fields:

```http
GET /lab_geo_tolerant_008/_search
{
  "query": {
    "term": {
      "_ignored": "service_area"
    }
  }
}
```

Do not use `_ignored` queries to detect normalized `geo_point` values because that case does not populate `_ignored`.

### Step 9 — Profile a query

```http
GET /lab_geo_validation_008/_search
{
  "profile": true,
  "size": 0,
  "query": {
    "geo_distance": {
      "distance": "3km",
      "location": {
        "lat": 10.78,
        "lon": 106.70
      }
    }
  }
}
```

Read the Profile response to inspect per-shard query cost. Disable `profile` when benchmarking actual latency because profiling itself adds overhead.

### Step 10 — Verify and clean up the lab

```http
GET /lab_geo_validation_008/_count
GET /lab_geo_validation_008/_mapping
```

Only delete the index after confirming it contains just lab data and is no longer needed for comparison:

```http
DELETE /lab_geo_validation_008
```

If you also created `lab_geo_tolerant_008` or a coerce test index, verify the exact names and delete each lab index individually. Do not use wildcards and do not delete application indices or data directories/Docker volumes.

## 12. Common errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Point appears in a completely different region | Swapped `lat/lon` or `lon/lat` | Standardize schema per producer and inspect sample data. |
| Document rejected on index | Out-of-range coordinates or malformed geometry | Read the error, quarantine the record, and fix the source; enable `ignore_malformed` only with a clear policy. |
| Document indexed successfully but lacks location | Field ignored by `ignore_malformed` | Check `_ignored` and reconcile record counts. |
| Out-of-range point still gets indexed | `geo_point.ignore_malformed` normalizes valid-syntax coordinates into range | Audit at the ingest layer; `_ignored` does not flag this normalization case. |
| Altitude lost in queries | `ignore_z_value: true` indexes only two dimensions | Store altitude in a separate field or set `ignore_z_value: false`. |
| Polygon fails to index | Unclosed ring or malformed GeoJSON structure | Validate geometry; consider `coerce` solely for unclosed rings. |
| Polygon covers an unusually huge area | Wrong coordinate order or orientation around dateline | Check `lon/lat`, orientation, and geometry on a map. |
| Distance queries are slow | Large radius, many candidates, or many points per document | Narrow scope, add filters, and benchmark `arc`/`plane` if appropriate. |
| Shape queries are slow | Polygon/multipolygon has too many vertices | Simplify within business tolerance and re-measure. |
| `WITHIN` returns results differing from GIS | Relation uses Lucene's 2D geo model | Test semantics; use GIS tools if strict standards are needed. |
| Profile reports higher times than normal requests | Profile API adds overhead | Use profile for diagnostics, measure latency separately without profile. |
| Multi-index query reports unmapped field | Some indices lack geo mapping | Standardize mappings or use `ignore_unmapped` where business rules allow. |

## 13. Pre-deployment checklist

### Data quality

1. Do producers follow a unified schema for `geo_point` and GeoJSON?
2. Has coordinate order been verified with real examples?
3. Are latitude/longitude validated for range and finite numeric values?
4. Are polygon rings closed with sufficient positions?
5. Have orientation, holes, self-intersection, and dateline behavior been checked?
6. Is there an explicit policy for altitude/third dimension?
7. Are quarantine and auditing in place for malformed documents?
8. Are `_ignored` and normalization rates monitored in the application layer?

### Query cost

1. Is the selected field mapped properly as `geo_point` or `geo_shape`?
2. Does the query use the simplest geometry that satisfies business requirements?
3. Is scope narrowed with appropriate tenant/status/time/filters?
4. Is the radius or bounding box larger than necessary?
5. Do geometries have excessive vertices or too many points per document?
6. Is `arc` or `plane` chosen based on verified accuracy requirements?
7. Have p50/p95/p99 and concurrent load been measured on near-production data?
8. Is the Profile API disabled in benchmarks and production?
9. Is ingest throughput monitored after changing mappings or geometries?

## 14. Reinforcement exercises

1. **Coordinate order:** create three documents using object, array, and string `geo_point` formats. Prove they represent the same location and explain the order of each format.
2. **Range validation:** test latitude `91`, longitude `181`, `NaN`, and a non-coordinate string. Record which cases are rejected or normalized.
3. **Ignore malformed:** create a mapping with `ignore_malformed: true`, index a malformed field, and find the document via `_ignored`. Contrast this with an out-of-range `geo_point` getting normalized.
4. **Third dimension:** index `[lon,lat,altitude]` with `ignore_z_value` enabled and disabled. Explain which data is preserved in `_source` and which dimensions are used by geo queries.
5. **Polygon coercion:** test an unclosed polygon with `coerce: false` and `true`. State the limitations of auto-closing rings.
6. **Query cost:** benchmark `geo_bounding_box`, `geo_distance`, and `geo_shape` on the same dataset and matching scope.
7. **Shape complexity:** create two polygons covering the same area with different vertex counts. Measure indexing and query time.
8. **Distance type:** compare `arc` and `plane` over small scopes and long distances. Evaluate error and timing.
9. **Spatial relation:** create intersecting, contained, and enclosing polygons; test `intersects`, `within`, and `contains`.
10. **Monitoring:** propose a dashboard tracking reject rate, `_ignored`, query p95, timeouts, and average vertex count.

**Completion criteria:** the learner detects coordinate order/range/GeoJSON errors, accurately explains malformed-handling options, selects the right geo query for the requirement, analyzes cost factors, and builds a repeatable data validation and benchmarking workflow.

## 15. Official references

- [Elastic — Geo point field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point)
- [Elastic — Geo shape field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape)
- [Elastic — Ignore malformed](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/ignore-malformed)
- [Elastic — Geo queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/geo-queries)
- [Elastic — Geo distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query)
- [Elastic — Geo bounding box query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query)
- [Elastic — Geo shape query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query)
- [Elastic — Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)

Mapping and query options can vary across Elasticsearch versions. Consult the documentation for your running version, test sample data before enabling tolerant modes, and benchmark with near-production geometry distributions.
