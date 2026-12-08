# Geo Distance, Geo Bounds, and Geo Centroid Aggregations in Elasticsearch

A delivery system often needs to answer three geographic questions: how many stores fall within each distance band from a central warehouse, how far the store distribution spans, and where the center of mass of the store locations sits. Elasticsearch provides three corresponding aggregations:

- **Geo Distance aggregation:** groups documents into buckets based on distance from an origin point.
- **Geo Bounds aggregation:** computes the bounding box enclosing the aggregated geographic points.
- **Geo Centroid aggregation:** computes the representative center point for a set of geographic points.

These three aggregations operate on geospatial fields in documents. They are commonly used alongside geospatial queries/filters, Terms aggregations, and other metric aggregations to build regional reports, analyze branch networks, or support logistics operations.

This lesson belongs to the **Geospatial Data** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analytics, from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search, alongside hands-on shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. The content focuses on configuring and interpreting Geo Distance, Geo Bounds, and Geo Centroid aggregations on `geo_point` fields.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish Geo Distance, Geo Bounds, and Geo Centroid aggregations.
2. Declare a `geo_point` mapping and index coordinates in the right order.
3. Use Geo Distance aggregation to group documents into distance intervals.
4. Choose appropriate measurement units and `distance_type`.
5. Read bounds results consisting of `top_left` and `bottom_right`.
6. Read centroid `location` and `count`, and understand the limitations of a representative center point.
7. Nest geo aggregations inside Terms or Filter aggregations.
8. Distinguish geo aggregations from similarly named geo queries.
9. Handle missing fields, multi-point fields, and invalid coordinate data.
10. Verify results, performance, and business suitability before moving to production.

## 2. Three questions, three aggregations

| Aggregation | Question answered | Result type |
|---|---|---|
| `geo_distance` | How many documents fall within each distance interval from an origin? | Multiple buckets by range |
| `geo_bounds` | What geographic box encloses all the points? | Two corners of a bounding box |
| `geo_centroid` | Where is the representative center of the point set? | One geo point and the count of points computed |

Example with a store network:

- Geo Distance: count stores within 2 km, from 2 to 5 km, and beyond 5 km from a warehouse.
- Geo Bounds: determine the geographic extent covering active stores.
- Geo Centroid: find the center point of the store network to support analytics or visualization.

These aggregations can run in the same request. However, each result has a distinct meaning: a bounding box is not a radius, a centroid is not the address of the nearest store, and the document count in a distance bucket is not each document's individual distance.

## 3. Geospatial data in Elasticsearch

### 3.1. geo_point

`geo_point` represents a position on the Earth's surface using latitude and longitude. This field suits:

- Stores, warehouses, and pickup/drop-off stations.
- GPS devices, vehicles, and event locations.
- Check-in points or user locations permitted to be stored.

Example mapping:

```http
PUT /geo_store_demo
{
  "mappings": {
    "properties": {
      "store_id": { "type": "keyword" },
      "store_name": { "type": "text" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "location": { "type": "geo_point" },
      "updated_at": { "type": "date" }
    }
  }
}
```

The Geo Distance, Geo Bounds, and Geo Centroid aggregations in this lesson use the `location` field of type `geo_point`.

### 3.2. Ways to represent geo_point

Elasticsearch accepts multiple coordinate formats. You must pay attention to latitude/longitude order:

| Format | Example | Order |
|---|---|---|
| Object | `{"lat": 21.0285, "lon": 105.8542}` | Explicit property names |
| String | `"21.0285,105.8542"` | latitude, longitude |
| Array | `[105.8542, 21.0285]` | longitude, latitude |
| GeoJSON point | `{"type":"Point","coordinates":[105.8542,21.0285]}` | longitude, latitude |

To minimize confusion, examples in this lesson prefer objects with `lat` and `lon`.

Two common mistakes:

- Swapping latitude and longitude when sending arrays or GeoJSON.
- Sending longitude outside -180 to 180 or latitude outside -90 to 90.

When coordinates are swapped, a document may still be indexed if the numbers fall within valid bounds, yet the position will be wrong. Check both value ranges and plotted positions on a map.

### 3.3. geo_point and geo_shape

`geo_point` stores points. `geo_shape` is suited for geometries such as polygons, multipolygons, line strings, or complex boundaries. If business logic needs administrative areas, routes, or service coverage zones, choose `geo_shape` for those geometries. The three aggregations in this lesson are designed to aggregate `geo_point` values.

## 4. Indexing sample data

We create the `geo_store_demo` index to analyze stores around a hypothetical origin in Hanoi. The coordinates below are illustrative practice data, not a list of real stores.

Origin point:

```json
{
  "lat": 21.0285,
  "lon": 105.8542
}
```

### 4.1. Index the stores

```http
PUT /geo_store_demo/_doc/s-001
{
  "store_id": "s-001",
  "store_name": "Central Hub",
  "region": "central",
  "status": "active",
  "location": { "lat": 21.0285, "lon": 105.8542 },
  "updated_at": "2026-11-01T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-002
{
  "store_id": "s-002",
  "store_name": "North Point",
  "region": "north",
  "status": "active",
  "location": { "lat": 21.0335, "lon": 105.8580 },
  "updated_at": "2026-11-02T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-003
{
  "store_id": "s-003",
  "store_name": "East Point",
  "region": "east",
  "status": "active",
  "location": { "lat": 21.0400, "lon": 105.8700 },
  "updated_at": "2026-11-03T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-004
{
  "store_id": "s-004",
  "store_name": "South Point",
  "region": "south",
  "status": "active",
  "location": { "lat": 21.0150, "lon": 105.8400 },
  "updated_at": "2026-11-04T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-005
{
  "store_id": "s-005",
  "store_name": "West Point",
  "region": "west",
  "status": "active",
  "location": { "lat": 21.0550, "lon": 105.8800 },
  "updated_at": "2026-11-05T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-006
{
  "store_id": "s-006",
  "store_name": "Outer Point",
  "region": "outer",
  "status": "active",
  "location": { "lat": 21.0800, "lon": 105.9200 },
  "updated_at": "2026-11-06T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-007
{
  "store_id": "s-007",
  "store_name": "Inactive Point",
  "region": "north",
  "status": "inactive",
  "location": { "lat": 21.0600, "lon": 105.9000 },
  "updated_at": "2026-11-07T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-008
{
  "store_id": "s-008",
  "store_name": "No Location Point",
  "region": "unknown",
  "status": "active",
  "updated_at": "2026-11-08T08:00:00Z"
}

POST /geo_store_demo/_refresh
```

Document `s-008` has no `location` to illustrate how aggregations handle documents missing a `geo_point`. `s-007` has a valid location but `status: inactive`; some examples will exclude it via a query filter.

### 4.2. Verify mapping and data

```http
GET /geo_store_demo/_mapping

GET /geo_store_demo/_search
{
  "size": 10,
  "_source": ["store_id", "region", "status", "location"],
  "query": {
    "match_all": {}
  }
}
```

Before running aggregations, verify:

- `location` actually has a `geo_point` mapping.
- Coordinates are indexed in the correct order.
- Documents missing `location` are handled according to business expectations.
- A `status` filter is applied if the report should only count active stores.

## 5. Geo Distance aggregation

Geo Distance aggregation is a bucket aggregation. It groups documents into buckets based on the distance between an `origin` point and the document's `geo_point` value.

### 5.1. Basic syntax

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "stores_by_distance": {
      "geo_distance": {
        "field": "location",
        "origin": {
          "lat": 21.0285,
          "lon": 105.8542
        },
        "unit": "km",
        "distance_type": "arc",
        "ranges": [
          { "key": "within_2km", "to": 2 },
          { "key": "from_2_to_5km", "from": 2, "to": 5 },
          { "key": "beyond_5km", "from": 5 }
        ]
      }
    }
  }
}
```

Components:

- `field`: the `geo_point` field to measure distance from.
- `origin`: coordinates of the origin point.
- `unit`: unit of the range thresholds.
- `distance_type`: distance calculation method.
- `ranges`: list of distance intervals defining the buckets.
- `key`: optional bucket name for a more readable response.

### 5.2. Reading the response

The response looks like:

```json
{
  "aggregations": {
    "stores_by_distance": {
      "buckets": [
        {
          "key": "within_2km",
          "from": 0.0,
          "to": 2.0,
          "doc_count": 2
        },
        {
          "key": "from_2_to_5km",
          "from": 2.0,
          "to": 5.0,
          "doc_count": 3
        },
        {
          "key": "beyond_5km",
          "from": 5.0,
          "doc_count": 1
        }
      ]
    }
  }
}
```

This is an illustrative response structure; actual document counts should be verified on a cluster with the indexed data. Each bucket has `doc_count` representing the number of documents falling within that distance interval.

### 5.3. Range bounds

Ranges follow the convention:

- `from` is an inclusive lower bound.
- `to` is an exclusive upper bound.
- If `from` is omitted, the interval starts at 0.
- If `to` is omitted, the interval has no upper bound.

Thus, two consecutive ranges `to: 2` and `from: 2` do not overlap at 2. A document at exactly 2 km belongs to the second range.

When designing multiple ranges, avoid unintended gaps or overlaps. If ranges overlap, a single document may fall into multiple buckets; this can make the sum of `doc_count` across buckets exceed the number of unique documents.

### 5.4. Distance units

Geo Distance aggregation supports common distance units:

| Unit | Symbol |
|---|---|
| Millimeter | `mm` |
| Centimeter | `cm` |
| Meter | `m` |
| Kilometer | `km` |
| Inch | `in` |
| Feet | `ft` |
| Yard | `yd` |
| Mile | `mi` |
| Nautical mile | `nmi` |

Choose one consistent unit for all ranges in the aggregation. If the application needs to store distances or display multiple units, convert in the API layer and clearly indicate the unit in field names or responses.

### 5.5. distance_type: arc and plane

`distance_type` determines how distance is computed:

| Value | Characteristics | When to consider |
|---|---|---|
| `arc` | Computes arc distance on the Earth's surface; generally more accurate for geographic distances | Default choice for most use cases |
| `plane` | Uses planar math that is faster in some cases, but less accurate over large areas | Use only when scope is small and error has been measured as acceptable |

Do not choose `plane` just because the name sounds simpler or faster. Check the error margin at your system's actual latitude, distances, and geographic scale.

## 6. Nesting Geo Distance aggregation by groups

You can nest a Geo Distance aggregation inside a Terms aggregation to analyze each region:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "distance_from_hub": {
          "geo_distance": {
            "field": "location",
            "origin": {
              "lat": 21.0285,
              "lon": 105.8542
            },
            "unit": "km",
            "ranges": [
              { "to": 2 },
              { "from": 2, "to": 5 },
              { "from": 5 }
            ]
          }
        }
      }
    }
  }
}
```

The result produces region buckets; inside each region, the child aggregation further splits documents by distance from the hub. This nesting is useful when a dashboard needs to see which regions have many stores close to or far from the center.

### 6.1. Adding metrics inside each distance bucket

You can calculate store counts and another metric within each range:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "distance_bands": {
      "geo_distance": {
        "field": "location",
        "origin": {
          "lat": 21.0285,
          "lon": 105.8542
        },
        "unit": "km",
        "ranges": [
          { "key": "near", "to": 2 },
          { "key": "middle", "from": 2, "to": 5 },
          { "key": "far", "from": 5 }
        ]
      },
      "aggs": {
        "stores_by_region": {
          "terms": {
            "field": "region",
            "size": 10
          }
        }
      }
    }
  }
}
```

Within each distance bucket, `stores_by_region` further splits store counts by region. You can substitute appropriate metrics if documents contain numeric fields such as revenue, order count, or delivery duration.

## 7. Geo Bounds aggregation

Geo Bounds aggregation computes the bounding box enclosing the geo points in the selected document set. The result contains two corners:

- `top_left`: top-left corner of the box.
- `bottom_right`: bottom-right corner of the box.

### 7.1. Syntax

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "store_coverage": {
      "geo_bounds": {
        "field": "location"
      }
    }
  }
}
```

Response format:

```json
{
  "aggregations": {
    "store_coverage": {
      "bounds": {
        "top_left": {
          "lat": 21.0800,
          "lon": 105.8400
        },
        "bottom_right": {
          "lat": 21.0150,
          "lon": 105.9200
        }
      }
    }
  }
}
```

The response coordinates above only illustrate the structure. Actual values are computed from all valid points in the documents matching the query.

### 7.2. Meaning of the bounding box

A bounding box is a rectangle in geographic coordinates enclosing the points:

- Larger latitude lies further north.
- Smaller latitude lies further south.
- Smaller longitude lies further west.
- Larger longitude lies further east, except when the box crosses the 180-degree meridian.

A bounding box is suited for:

- Determining the map viewport range to display.
- Estimating the geographic coverage of a branch network.
- Creating a preliminary spatial bound for a subsequent processing step.

A bounding box is not an actual boundary polygon. It can include large areas with no points at all, especially when points are distributed in an L-shape, along a coastline, or scattered over a wide area.

### 7.3. wrap_longitude

Geo Bounds supports `wrap_longitude` to control how the bounding box behaves when points lie on both sides of the 180-degree meridian (antimeridian). Example:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "aggs": {
    "coverage": {
      "geo_bounds": {
        "field": "location",
        "wrap_longitude": true
      }
    }
  }
}
```

The default allows wrapping longitude. For global data near the date line, verify `top_left` and `bottom_right` on your application's map; do not assume the minimum and maximum longitudes always produce the geographically shortest box.

### 7.4. Geo Bounds per group

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "region_bounds": {
          "geo_bounds": {
            "field": "location"
          }
        }
      }
    }
  }
}
```

Each region bucket gets its own bounding box. If a region has no documents with valid `location` values, handle missing `bounds` in the application layer.

## 8. Geo Centroid aggregation

Geo Centroid aggregation computes the representative center point of a set of geo points. The result includes the centroid coordinates and the count of points used in the calculation.

### 8.1. Syntax

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "store_center": {
      "geo_centroid": {
        "field": "location"
      }
    }
  }
}
```

Response format:

```json
{
  "aggregations": {
    "store_center": {
      "location": {
        "lat": 21.04,
        "lon": 105.87
      },
      "count": 6
    }
  }
}
```

The coordinates and `count` in the example only illustrate the response structure. `count` reflects the number of geo points computed; documents missing `location` do not contribute a point.

### 8.2. Centroid is not the nearest store

A centroid is a representative point calculated from a set of coordinates. This point:

- Can fall between stores even if no store exists at that exact coordinate.
- Does not necessarily lie on a road or in a zone where a warehouse can be built.
- Is not necessarily the location with the highest population, revenue, or demand.
- Is not necessarily the optimal location for a delivery problem.

If you need to select an actual store near the center, obtain the centroid first, then run a search query or compute distances to stores to find the nearest one. That is a separate step after the aggregation.

### 8.3. Count is the number of points, not always the number of documents

With a single-valued `geo_point` per document, `count` typically corresponds to the number of documents with a location. If the field is an array of multiple `geo_point` values, a single document can contribute multiple points. Therefore, do not always interpret `count` as the number of unique documents when data allows multiple locations per document.

### 8.4. Centroid per group

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "region_center": {
          "geo_centroid": {
            "field": "location"
          }
        }
      }
    }
  }
}
```

The result provides the distribution center of points per region. You can use this centroid as an overview marker on a map, while clearly noting it is a calculated center rather than an official representative address of the region.

## 9. Combining Geo Distance, Geo Bounds, and Geo Centroid

A store network dashboard may need all three pieces of information in the same request:

1. Store count by distance from the hub.
2. Geographic extent covering the stores.
3. Distribution center of the stores.

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "distance_bands": {
      "geo_distance": {
        "field": "location",
        "origin": {
          "lat": 21.0285,
          "lon": 105.8542
        },
        "unit": "km",
        "distance_type": "arc",
        "ranges": [
          { "key": "near", "to": 2 },
          { "key": "middle", "from": 2, "to": 5 },
          { "key": "far", "from": 5 }
        ]
      }
    },
    "coverage_bounds": {
      "geo_bounds": {
        "field": "location"
      }
    },
    "network_centroid": {
      "geo_centroid": {
        "field": "location"
      }
    }
  }
}
```

All aggregations operate on the same document set selected by `status=active`. They return three different perspectives:

- `distance_bands.buckets`: distribution of document counts by distance.
- `coverage_bounds.bounds`: two corners of the enclosing box.
- `network_centroid.location`: representative center point; `count` indicates how many points participated.

This is a suitable combined request for a dashboard when calculations share the same query context. If each metric requires a different document set, use Filter aggregations or separate requests with clear conditions.

## 10. Distinguishing aggregations from geo queries

Elasticsearch has queries and aggregations with very similar names. They solve different problems:

| Component | Type | Purpose |
|---|---|---|
| `geo_distance` query | Query | Selects documents within a distance from an origin |
| `geo_distance` aggregation | Bucket aggregation | Divides documents into distance buckets |
| `geo_bounding_box` query | Query | Selects documents whose points fall inside a coordinate box |
| `geo_bounds` aggregation | Metric aggregation | Computes the box enclosing points in the document set |
| `geo_centroid` aggregation | Metric aggregation | Computes the center point of geo points |

### 10.1. Filtering first with a geo_distance query

Example retrieving only stores within a 5 km radius, then computing centroid and bounds on that subset:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 21.0285,
              "lon": 105.8542
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "nearby_bounds": {
      "geo_bounds": {
        "field": "location"
      }
    },
    "nearby_center": {
      "geo_centroid": {
        "field": "location"
      }
    }
  }
}
```

Here, the query excludes documents outside the 5 km radius before aggregations run. Bounds and centroid are computed only over active stores within that region.

### 10.2. Both filtering and bucketing

You can use a `geo_distance` query to bound a broad area, then use Geo Distance aggregation to split finer buckets inside that filtered scope. Make sure aggregation ranges fit inside the query scope; if the query already excluded points beyond 5 km, a `from: 5` bucket will have zero documents.

## 11. Missing fields, multiple points, and invalid data

### 11.1. Documents without a geo_point

Documents without a valid value for the `geo_point` field do not contribute locations to geo aggregations. In the lab, `s-008` is missing `location`:

- It has no distance to place it in a Geo Distance bucket.
- It cannot expand Geo Bounds.
- It does not contribute to Geo Centroid `count` or coordinates.

If you need to track the number of documents missing a location, create a separate query/filter based on `exists` or use appropriate buckets to count missing data.

### 11.2. One document with multiple geo_points

A `geo_point` field can hold multiple locations. In that case, distinguish:

- Document count.
- Geographic point count.
- Closest distance vs. distance of each individual point.

Geo aggregations handle multi-valued points according to each aggregation's semantics. If a document represents multiple stores or pickup/drop-off points, verify behavior with test data on your Elasticsearch version and design the schema so counting units are unambiguous. If each location is an independent entity needing grouping, it is usually better to index each entity as its own document.

### 11.3. Invalid coordinates

Invalid coordinates can be rejected at index time or handled according to mapping settings. Never silently accept invalid data and expect aggregations to repair it.

The ingestion pipeline should:

- Verify latitude is within -90 to 90.
- Verify longitude is within -180 to 180.
- Normalize coordinate order from GPS/GeoJSON sources.
- Validate against nulls, empty strings, and incorrect data types.
- Log errors or route invalid documents into a separate handling flow.

## 12. Performance and aggregation design

Geo aggregations must read the geospatial values of the selected document set. Cost depends on document count, shard count, bucket count, query complexity, and the number of sub-aggregations.

### 12.1. Narrow the document set before aggregating

If you only need active stores in one country or one tenant, put those conditions into the query/filter before computing geo aggregations. This reduces the number of documents entering the aggregation phase.

### 12.2. Do not create arbitrarily tiny ranges

Geo Distance aggregation can produce many buckets if the application generates dozens or hundreds of ranges. Choose a number of distance intervals tailored to the business question, avoiding hundreds of adjacent buckets that the dashboard never uses.

### 12.3. Choose the appropriate distance_type

Use `arc` when geographic accuracy is the priority. Only consider `plane` for small scopes where error has been tested and there is a clear performance justification.

### 12.4. Nest aggregations with restraint

Geo aggregations can be placed inside Terms/Filter aggregations and vice versa. However, multiplying many bucket dimensions can produce a huge aggregation tree. You should:

- Limit `terms.size`.
- Limit the number of distance ranges.
- Add bounds/centroid only when the client actually needs them.
- Use query filters to restrict documents.
- Monitor latency, heap, circuit breakers, and response size.

### 12.5. Do not use centroid as a location optimization algorithm

A centroid is a descriptive statistic. It does not optimize for travel time, road networks, cost, population, or demand. If you need to choose a new warehouse site, combine demand data, geographic constraints, and an appropriate optimization algorithm.

## 13. Common mistakes

**Mistake 1 — Swapping latitude and longitude.** Objects use named keys `lat`/`lon`; arrays and GeoJSON use longitude before latitude.

**Mistake 2 — Using a non-`geo_point` field.** The geo aggregations in this lesson require a compatible geospatial field, typically `geo_point`.

**Mistake 3 — Confusing Geo Distance aggregation with `geo_distance` query.** The query filters documents within a radius; the aggregation groups documents into range buckets.

**Mistake 4 — Thinking Geo Bounds returns an actual boundary polygon.** It only returns a bounding box, which can contain empty areas without any points.

**Mistake 5 — Thinking centroid is the location of the nearest store.** A centroid may not coincide with any document at all.

**Mistake 6 — Thinking centroid `count` is always the document count.** For multi-valued `geo_point` fields, `count` can reflect the number of points evaluated.

**Mistake 7 — Summing `doc_count` across distance buckets when ranges overlap.** Overlapping ranges can cause a document to be counted in multiple buckets.

**Mistake 8 — Forgetting units.** A threshold of 5 could mean 5 meters or 5 km depending on `unit`; always declare it explicitly.

**Mistake 9 — Choosing `plane` for global distances.** Error can increase significantly over large geographic scopes.

**Mistake 10 — Ignoring documents missing `location`.** Geo aggregations cannot infer missing locations on their own.

**Mistake 11 — Using a bounding box instead of an exact coverage area.** If you need polygons or administrative borders, use `geo_shape` and an appropriate data model.

**Mistake 12 — Over-nesting buckets.** Many regions × distance ranges × categories can make aggregation responses huge and resource-intensive.

## 14. Java API Client and Spring Data Elasticsearch integration

The Elasticsearch Java API Client supports geo aggregations through their corresponding builders. Type and builder names may vary slightly by client version; the REST requests in this lesson serve as the baseline to verify semantics on the cluster.

When building a search service, you can structure the logic as follows:

1. Construct the query filter by tenant, status, and permitted data scope.
2. Add the Geo Distance aggregation with origin, unit, and ranges.
3. Add Geo Bounds and Geo Centroid if the screen requires coverage bounds and center.
4. Read aggregation results by the names defined in the request.
5. Map results into a dedicated DTO rather than attaching them directly to document entities.

A report DTO might include:

| Property | Type/meaning |
|---|---|
| `distanceBuckets` | List of ranges, keys, and document counts |
| `boundsTopLeft` | Top-left corner coordinate |
| `boundsBottomRight` | Bottom-right corner coordinate |
| `centroid` | Center point `lat`/`lon` |
| `centroidCount` | Number of points participating in the centroid calculation |

With Spring Data Elasticsearch, you can use `NativeQuery` or your version's search API to pass aggregations. Write integration tests against a real Elasticsearch instance or compatible test environment, because simple mocks cannot verify spatial semantics, coordinate order, or distance calculations.

## 15. Result verification workflow

When geo aggregation results do not match expectations, check in order:

1. Inspect the mapping of the `location` field.
2. Fetch a few documents and verify raw coordinates.
3. Verify `lat`/`lon` order and value ranges.
4. Run Geo Distance aggregation with a single simple range.
5. Cross-check distances against an independent geospatial tool for a few points.
6. Add ranges and verify lower/upper bounds.
7. Run Geo Bounds and verify the four coordinate extremes.
8. Run Geo Centroid and inspect `count`.
9. Add query filters and confirm which documents are excluded before aggregation.
10. Test data near the 180-degree meridian if the system operates globally.

Do not rely on a single coordinate example to conclude an aggregation is correct. Test points at the origin, points near range boundaries, distant points, missing fields, and multi-location data.

## 16. Practice exercises

### Exercise 1 — Create geo_point mapping

Create an index with a `location` field of type `geo_point`. Index one point as an object, one as a string, and one as an array. Read back the documents to verify their representations.

**Expected result:** understand coordinate formats and `lat`/`lon` order.

### Exercise 2 — Group by distance

Run Geo Distance aggregation with the given origin and three ranges: under 2 km, 2–5 km, and 5 km or more.

**Expected result:** read bucket `key`, `from`, `to`, and `doc_count`.

### Exercise 3 — Test measurement units

Run the same aggregation using `km` and `m`, converting ranges accordingly. Compare bucket results.

**Expected result:** understand how `unit` changes how distance thresholds are interpreted.

### Exercise 4 — Compare arc and plane

Run the same coordinate set with `distance_type` `arc` and `plane`. Test both nearby and distant points.

**Expected result:** understand why `arc` is better suited for general geographic distances.

### Exercise 5 — Compute Geo Bounds

Run Geo Bounds across all active stores and read `top_left`/`bottom_right`. Plot the bounding box on a map.

**Expected result:** distinguish a bounding box from an actual coverage polygon.

### Exercise 6 — Compute Geo Centroid

Run Geo Centroid across all active points, then per region.

**Expected result:** read `location`/`count` and understand that a centroid is not necessarily an actual store.

### Exercise 7 — Combine all three aggregations

Build a single search request containing distance bands, bounds, and centroid within the same query context.

**Expected result:** construct an aggregated response for a map dashboard.

### Exercise 8 — Query and aggregation

Use a `geo_distance` query to filter within a 5 km radius, then run Geo Bounds and Geo Centroid. Compare with aggregating across all active stores.

**Expected result:** distinguish filtering documents before aggregation from bucketing by distance.

### Exercise 9 — Test missing fields and multiple points

Index a document missing `location` and a document with multiple `geo_point` values. Observe `count` and buckets; define the counting unit appropriate for your business logic.

**Expected result:** avoid assuming point count always equals document count.

### Exercise 10 — Java integration

Write a service returning distance buckets, bounding box, and centroid for a set of stores. Map to a DTO and verify with an integration test.

**Expected result:** integrate geo aggregations into an application API with strongly typed data.

## 17. Self-check questions

1. What type of result does Geo Distance aggregation return?
2. Which coordinates does Geo Bounds aggregation return?
3. Which fields does Geo Centroid aggregation return?
4. What field data type do these three aggregations require?
5. What coordinate order do arrays and GeoJSON points use?
6. Why do `lat`/`lon` objects help reduce confusion?
7. What are the semantics of `from` and `to` in a Geo Distance range?
8. When do overlapping ranges cause a document to appear in multiple buckets?
9. What role does `unit` play?
10. How do `arc` and `plane` differ?
11. Is Geo Bounds an exact coverage polygon?
12. Which scenario does `wrap_longitude` address?
13. Must a centroid coincide with an indexed geo point?
14. Is Geo Centroid's `count` always the number of documents?
15. How do documents missing `location` affect the three aggregations?
16. How does a Geo Distance query differ from a Geo Distance aggregation?
17. When should `geo_shape` be used instead of `geo_point`?
18. Why should documents be filtered before running geo aggregations?
19. Which data cases should be included in an integration test suite?
20. Why shouldn't centroid be used as an optimal warehouse placement algorithm?

## 18. Key takeaways

**Geo Distance** groups documents into buckets by distance from an origin; explicitly declare the `geo_point` field, `unit`, `distance_type`, and `ranges`. **Geo Bounds** returns the coordinate box enclosing points using `top_left` and `bottom_right`; it does not describe an exact boundary polygon. **Geo Centroid** returns a representative center point and `count`; the center may not match any real location.

Validate mapping and coordinate order before analyzing data. Use query filters to limit input documents, use geo aggregations to summarize results, and test range boundaries, missing fields, multi-point data, and antimeridian cases where applicable. When integrating into Java/Spring Data Elasticsearch, map responses to explicit DTOs and interpret each geographic metric accurately.
