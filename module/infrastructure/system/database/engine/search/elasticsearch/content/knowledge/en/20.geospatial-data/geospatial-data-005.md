# Sorting by Geographic Distance

**Chapter:** Geospatial Data  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Storing coordinates with `geo_point` and sorting search hits by distance from an origin; combining `geo_distance` query to bound radius; understanding `distance_type`, `unit`, `mode`, multi-valued coordinates, and nested locations; handling tie-breaking, pagination, and cost; practicing REST API alongside Java/Spring Data Elasticsearch.

## 1. Problem statement: finding the nearest places

A mapping or delivery application may need to answer:

- Which coffee shop is closest to the customer's location?
- Which stores are within a 5 km radius?
- Which branch of each brand is the closest?
- Which charging station is closest to the vehicle and still operational?
- Which medical facility is closest while still providing the requested service type?

Elasticsearch can store geographic coordinates in a `geo_point` field and sort search hits by distance to an origin point. This sort is commonly called geo distance sort.

Distinguish two operations:

- **Geo distance query:** determines whether a document falls within an allowed distance.
- **Geo distance sort:** orders documents already selected by the query from nearest to farthest (or vice versa).

Sorting by distance does not automatically restrict results to a radius. If you only use sort, very distant documents can still appear at the end of the list. For a "places near me within 5 km" feature, both a query filter and sorting are usually needed.

### Learning objectives

After this lesson, learners will be able to:

- Declare a `geo_point` mapping and normalize input coordinates.
- Understand latitude/longitude order across common formats.
- Use `_geo_distance` sort to order nearest first or farthest first.
- Combine `geo_distance` filters with business conditions.
- Choose `arc` or `plane`, distance units, and `mode` for multi-coordinate fields.
- Sort by coordinates inside nested objects.
- Add a stable tie-breaker and paginate using `search_after`.
- Distinguish distance sorting from relevance score and `distance_feature`.
- Optimize payload, hit count, and processing cost.
- Integrate `geo_point` and geo distance sort in Java/Spring Data Elasticsearch.

## 2. Storing coordinates with geo_point

Geo distance sort operates on a field mapped as `geo_point`. Elasticsearch supports multiple ways to represent a point.

### 2.1. Basic mapping

~~~http
PUT /places-geo-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
~~~

The `location` field is a `geo_point`. `place_id`, `category`, and `status` use `keyword` for filtering or tie-breaking; `name` has `text` for searching and a `keyword` subfield if sorting by name is needed.

### 2.2. Common coordinate formats

A geo point can be sent as an object:

~~~json
{
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
~~~

Or a coordinate array:

~~~json
{
  "location": [106.7009, 10.7769]
}
~~~

Or a string:

~~~json
{
  "location": "10.7769,106.7009"
}
~~~

Or WKT:

~~~text
POINT (106.7009 10.7769)
~~~

**Important note on order:**

| Format | Order |
|---|---|
| Object | `lat` and `lon` by property name |
| Array | longitude then latitude: `[lon, lat]` |
| `lat/lon` string | `latitude, longitude` |
| WKT POINT | `longitude latitude` |

Wrong order can place a location in a completely different geographic region. When integrating with GeoJSON, coordinate order is also longitude before latitude. Use an object with explicit `lat`/`lon` keys in internal APIs to reduce confusion.

### 2.3. Valid coordinate ranges

- Latitude lies within -90 to 90 degrees.
- Longitude lies within -180 to 180 degrees.
- Positive latitude is north, negative is south.
- Positive longitude is east, negative is west.

Elasticsearch may validate or normalize data depending on the validation method and ingestion configuration. Applications should validate coordinates at the API boundary rather than relying on automatic correction of invalid values.

### 2.4. Sample data

Load sample places around central Ho Chi Minh City:

~~~http
POST /places-geo-lab/_bulk
{"index":{"_id":"place-101"}}
{"place_id":"place-101","name":"Cafe Riverside","category":"cafe","status":"open","location":{"lat":10.7769,"lon":106.7009},"updated_at":"2026-11-20T08:00:00Z"}
{"index":{"_id":"place-102"}}
{"place_id":"place-102","name":"Cafe Central","category":"cafe","status":"open","location":{"lat":10.7812,"lon":106.6956},"updated_at":"2026-11-21T08:00:00Z"}
{"index":{"_id":"place-103"}}
{"place_id":"place-103","name":"Cafe Garden","category":"cafe","status":"closed","location":{"lat":10.7736,"lon":106.7030},"updated_at":"2026-11-22T08:00:00Z"}
{"index":{"_id":"place-104"}}
{"place_id":"place-104","name":"Charging Point A","category":"charger","status":"open","location":{"lat":10.7698,"lon":106.6980},"updated_at":"2026-11-23T08:00:00Z"}
{"index":{"_id":"place-105"}}
{"place_id":"place-105","name":"Clinic North","category":"clinic","status":"open","location":{"lat":10.7900,"lon":106.6900},"updated_at":"2026-11-24T08:00:00Z"}
{"index":{"_id":"place-106"}}
{"place_id":"place-106","name":"Cafe Far","category":"cafe","status":"open","location":{"lat":10.8500,"lon":106.7500},"updated_at":"2026-11-25T08:00:00Z"}
~~~

Check the Bulk response, then refresh:

~~~http
POST /places-geo-lab/_refresh
GET /places-geo-lab/_count
~~~

Expect six documents if all Bulk items succeed.

## 3. Geo distance sort: sorting by distance

The special sort parameter is `_geo_distance`. It takes a `geo_point` field, an origin point, and sorting options.

### 3.1. Finding the nearest places

~~~http
POST /places-geo-lab/_search
{
  "size": 10,
  "query": {
    "exists": {
      "field": "location"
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
  ],
  "_source": [
    "place_id",
    "name",
    "category",
    "status",
    "location"
  ]
}
~~~

Explanation:

- `location` is the `geo_point` field used to calculate distance.
- `lat`/`lon` is the origin point from which to measure.
- `order` `asc` places the nearest locations first.
- `unit` `km` requests that distances in sort values be expressed in kilometers.
- `distance_type` `arc` uses great-circle arc distance on the Earth's surface.
- `exists` excludes documents missing coordinates from the results.

If you want the farthest places first, change `order` to `desc`. Typically, a nearest-place feature uses `asc`.

### 3.2. Sort value in a hit

A hit may have a condensed structure like this:

~~~json
{
  "_id": "place-102",
  "_source": {
    "place_id": "place-102",
    "name": "Cafe Central",
    "category": "cafe",
    "location": {
      "lat": 10.7812,
      "lon": 106.6956
    }
  },
  "sort": [
    0.72
  ]
}
~~~

The number `0.72` is only an illustrative example of distance in km. Actual values depend on coordinates, algorithm, unit, and data. When displaying distances, you can read the sort value rather than recalculating in the application, provided the application knows the exact sort configuration and unit used.

### 3.3. Sort does not restrict radius

A request with only `_geo_distance` sort orders all documents matching the query by distance. To find places within 5 km, combine with a `geo_distance` query:

~~~http
POST /places-geo-lab/_search
{
  "size": 10,
  "query": {
    "geo_distance": {
      "distance": "5km",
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
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
~~~

The geo distance query filters documents that have at least one `location` value within the radius. The geo distance sort then orders the filtered documents. Both parts share the same origin to ensure consistent distance evaluation.

### 3.4. Combining business conditions

Example finding only open coffee shops within a 5 km radius:

~~~http
POST /places-geo-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "cafe"
          }
        },
        {
          "term": {
            "status": "open"
          }
        },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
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
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    },
    {
      "place_id": {
        "order": "asc"
      }
    }
  ],
  "_source": {
    "includes": [
      "place_id",
      "name",
      "category",
      "location"
    ]
  }
}
~~~

Filters do not compute relevance scores. They narrow the document set by `category`, `status`, and distance. Geo sort determines nearest-first ordering; `place_id` acts as a stable tie-breaker when distances are equal.

If the business requires a different service type, simply change the category filter; no change to distance calculation is needed.

## 4. Distance calculation methods: arc and plane

Geo distance sort supports different distance calculation methods. The two common choices are `arc` and `plane`.

### 4.1. Arc

`arc` calculates arc distance on a spherical model of the Earth. This is the default choice and suits most geospatial queries, especially over large distances or coordinates spanning many latitudes.

Advantages:

- Well suited for geographic distances on the Earth's surface.
- Smaller error compared to planar approximation in long-distance scenarios.
- Safe default for general location searches.

### 4.2. Plane

`plane` uses a planar approximation. It can be faster, but accuracy drops over large distances or in geographic regions where flat-plane approximation ceases to hold.

Can be configured as:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "km",
    "distance_type": "plane"
  }
}
~~~

Only consider `plane` when the search area is small, acceptable error tolerances are well-defined, and benchmarks prove a benefit. Do not assume `plane` is always better than `arc` simply because it appears faster in a small test.

### 4.3. Choosing distance type

| Case | Recommendation |
|---|---|
| Searching places at city/country scale | `arc` |
| Searching large distances or multiple geographic regions | `arc` |
| Small scope with acceptable approximation | May benchmark `plane` |
| Results affecting navigation, delivery, or safety | Use `arc` and verify with a dedicated mapping/routing system if needed |

Straight-line (as-the-crow-flies) distance is not road travel distance. Elasticsearch does not compute routes, driving time, traffic congestion, or terrain barriers. If the product needs travel time, a dedicated routing service is required.

## 5. Distance units

The `unit` parameter determines the unit of the returned distance sort value.

Common units:

| Unit | Meaning |
|---|---|
| `m` | Meters |
| `km` | Kilometers |
| `mi` | Miles |
| `yd` | Yards |
| `ft` | Feet |
| `in` | Inches |
| `nmi` | Nautical miles |

If `unit` is not specified, distance defaults to meters. Always specify `unit` explicitly to avoid mistakes when the UI reads the sort value.

Example sorting in meters:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "m"
  }
}
~~~

Example sorting in miles:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "mi"
  }
}
~~~

Do not convert sort values to another unit without tracking the original unit. If the API response includes a dedicated distance field, include the unit in the field name or return unit metadata.

## 6. One document with multiple geo_points

A single document can contain multiple points, such as a store chain with multiple branches or an asset with multiple available locations.

Example mapping still uses `geo_point`:

~~~json
{
  "properties": {
    "branch_locations": {
      "type": "geo_point"
    }
  }
}
~~~

A document can contain an array of points:

~~~json
{
  "brand": "North",
  "branch_locations": [
    {
      "lat": 10.7769,
      "lon": 106.7009
    },
    {
      "lat": 10.7812,
      "lon": 106.6956
    }
  ]
}
~~~

When sorting by a multi-point field, Elasticsearch must decide which distance represents the document. The `mode` parameter controls how a single distance is chosen from multiple values.

### 6.1. Available modes

| Mode | Meaning |
|---|---|
| `min` | Smallest distance |
| `max` | Largest distance |
| `avg` | Average distance |
| `median` | Median distance |

When searching for a brand's nearest branch, `min` is usually the sensible choice: the document is ranked by its closest branch.

~~~http
POST /brands/_search
{
  "sort": [
    {
      "_geo_distance": {
        "branch_locations": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "mode": "min"
      }
    }
  ]
}
~~~

For `order: asc`, the default mode is typically `min`; for `order: desc`, the default is typically `max`. Nevertheless, declare `mode` explicitly when business behavior depends on how the distance is chosen.

### 6.2. Choosing mode by business intent

- `min`: the brand has at least one branch near the customer.
- `max`: evaluates the farthest distance among the document's points.
- `avg`: evaluates the average distance of the points.
- `median`: reduces the impact of a single extreme outlier relative to the distribution center.

Do not pick `avg` or `median` merely to "smooth" numbers. Clarify whether the document represents a single place, multiple branches, or a spatial distribution.

### 6.3. Nearest point does not automatically identify which branch

A brand's top hit may be ranked by the smallest distance in `branch_locations`. However, the sort value only tells you the selected distance; it does not automatically return the corresponding branch object from the array.

If the UI needs the name/ID of the nearest branch, model branches as `nested` objects or index each branch separately, then query/sort using the appropriate structure.

## 7. Nested geo points: finding the nearest branch

A brand has multiple branches, each with its own ID, name, status, and location. To keep each branch's attributes bound together, use a `nested` mapping.

### 7.1. Nested mapping

~~~http
PUT /brands-nested-geo-lab
{
  "mappings": {
    "properties": {
      "brand_id": {
        "type": "keyword"
      },
      "brand_name": {
        "type": "keyword"
      },
      "branches": {
        "type": "nested",
        "properties": {
          "branch_id": {
            "type": "keyword"
          },
          "branch_name": {
            "type": "keyword"
          },
          "status": {
            "type": "keyword"
          },
          "location": {
            "type": "geo_point"
          }
        }
      }
    }
  }
}
~~~

### 7.2. Sample data

~~~http
POST /brands-nested-geo-lab/_bulk
{"index":{"_id":"brand-1"}}
{"brand_id":"brand-1","brand_name":"North Coffee","branches":[{"branch_id":"north-1","branch_name":"District One","status":"open","location":{"lat":10.7769,"lon":106.7009}},{"branch_id":"north-2","branch_name":"District Three","status":"open","location":{"lat":10.7900,"lon":106.6900}}]}
{"index":{"_id":"brand-2"}}
{"brand_id":"brand-2","brand_name":"Central Cafe","branches":[{"branch_id":"central-1","branch_name":"Ben Thanh","status":"open","location":{"lat":10.7720,"lon":106.6980}},{"branch_id":"central-2","branch_name":"Closed Branch","status":"closed","location":{"lat":10.7812,"lon":106.6956}}]}
~~~

### 7.3. Filtering brands with an open branch within radius

~~~http
POST /brands-nested-geo-lab/_search
{
  "query": {
    "nested": {
      "path": "branches",
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "branches.status": "open"
              }
            },
            {
              "geo_distance": {
                "distance": "5km",
                "branches.location": {
                  "lat": 10.7769,
                  "lon": 106.7009
                }
              }
            }
          ]
        }
      },
      "inner_hits": {
        "name": "matching_branches",
        "size": 5
      }
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "branches.location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "nested": {
          "path": "branches",
          "filter": {
            "bool": {
              "filter": [
                {
                  "term": {
                    "branches.status": "open"
                  }
                },
                {
                  "geo_distance": {
                    "distance": "5km",
                    "branches.location": {
                      "lat": 10.7769,
                      "lon": 106.7009
                    }
                  }
                }
              ]
            }
          }
        }
      }
    }
  ]
}
~~~

There are two critical parts:

- The `nested` query ensures a brand matches only when a single nested branch satisfies both `open` status and the distance threshold.
- The `nested` sort filter uses the exact same conditions to compute sort distance only across qualifying nested branches.

If you omit the nested sort filter, a brand could match due to an open branch within radius while its sort distance gets computed from a different branch, such as a closer closed branch. That causes the sort order to violate the business condition.

`inner_hits` returns the matching nested branches so the application knows which branch satisfied the criteria. The response structure of nested hits differs from root `_source`; map it properly in the application.

## 8. Combining distance sort with other sort types

Geo distance sort can be combined with other sort fields. The order of sort clauses is critical: the first sort has highest priority; subsequent sorts only apply when preceding values tie.

### 8.1. Nearest first, then by ID

~~~http
POST /places-geo-lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "5km",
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
    },
    {
      "place_id": {
        "order": "asc"
      }
    }
  ]
}
~~~

`place_id` creates a deterministic secondary order when two documents have the exact same distance. The tie-breaker field should be a `keyword` or numeric field with doc values and unique values across the result set.

Do not rely on `_id` as an ordinary sort field. If tie-breaking by document ID is needed, copy the business ID into a separate `keyword` field with doc values.

### 8.2. Distance first or relevance first?

There are two distinct goals:

**Distance as primary priority:**

~~~json
{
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
    },
    {
      "place_id": "asc"
    }
  ]
}
~~~

**Relevance as primary priority, distance as tie-breaker:**

~~~json
{
  "sort": [
    {
      "_score": "desc"
    },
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
~~~

In the second case, a more relevant document can rank ahead even if it is farther away. Distance only breaks ties when scores are equal.

When sorting by a field instead of `_score`, Elasticsearch may skip computing `_score` for each hit. If you need both distance sort and `_score` for display or debugging, you can enable `track_scores`; measure the added cost.

### 8.3. Blending relevance and distance via scoring

If you want distance to influence ranking priority without acting as a strict primary sort, consider `distance_feature` query or `function_score` instead of sorting by distance before `_score`.

`distance_feature` produces a score signal that decays with distance based on a `pivot`. It fits scenarios where closer results should be favored while text relevance remains important.

~~~http
POST /places-geo-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "coffee"
          }
        }
      ],
      "should": [
        {
          "distance_feature": {
            "field": "location",
            "origin": "10.7769,106.7009",
            "pivot": "2km",
            "boost": 1
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "open"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_score": "desc"
    }
  ]
}
~~~

`distance_feature` increases scores for documents closer to the origin, decaying by `pivot`. This is scoring, not geo distance sort, and it does not enforce a radius boundary. If there is a mandatory maximum distance, a `geo_distance` filter is still required.

## 9. Pagination with geo distance sort

When there are many results, the application may paginate. Offset pagination with `from`/`size` works for the first page and shallow pages; for deep pagination, consider `search_after`.

### 9.1. Using a unique tie-breaker

A suitable sort for `search_after`:

~~~http
POST /places-geo-lab/_search
{
  "size": 20,
  "query": {
    "geo_distance": {
      "distance": "20km",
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
    },
    {
      "place_id": "asc"
    }
  ]
}
~~~

Each hit includes an array of `sort` values. Condensed example:

~~~json
{
  "_id": "place-102",
  "sort": [
    0.72,
    "place-102"
  ]
}
~~~

To fetch the next page, send the exact `sort` values from the last hit of the previous page in `search_after`:

~~~http
POST /places-geo-lab/_search
{
  "size": 20,
  "query": {
    "geo_distance": {
      "distance": "20km",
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
    },
    {
      "place_id": "asc"
    }
  ],
  "search_after": [
    0.72,
    "place-102"
  ]
}
~~~

The values above are illustrative only. Applications must use the actual `sort` array from the last hit of the page, never recalculating or rounding the distance before passing it to `search_after`.

### 9.2. Using Point in Time for stable pagination

If the index changes between pages, newly added documents or updated coordinates can alter the ordering. When pagination requires a consistent snapshot, consider Point in Time (PIT) combined with `search_after`.

General flow:

1. Open a PIT for the target index.
2. Send the search request with the PIT, along with the query and sort.
3. Extract the `sort` array from the last hit.
4. Send the next page using `search_after` and the latest PIT ID if the response updates it.
5. Close the PIT when finished.

PIT does not make geo sorting cheaper; it ensures pages read from the same data state while the PIT is kept open. Limit `keep_alive` and the number of open pagination sessions.

## 10. Fields without coordinates and heterogeneous indices

### 10.1. Documents missing location

A document without a `geo_point` value cannot produce a meaningful geographic distance. If the feature only displays places that have coordinates, add an `exists` filter:

~~~json
{
  "exists": {
    "field": "location"
  }
}
~~~

Do not rely on implicit sort placement of documents missing coordinates. Decide explicitly whether they are allowed to appear or not.

### 10.2. Aliases containing indices without the geo_point field

An alias can point to multiple indices with different mappings. If one index lacks the `location` field, geo distance sort may error because the field is unmapped in that index.

You can use `ignore_unmapped` in geo sort when you want to ignore indices lacking the corresponding field:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "km",
    "ignore_unmapped": true
  }
}
~~~

This is not a substitute for standardizing mappings. For long-term systems, unify the `geo_point` mapping across all indices queried through the alias. Documents missing values and indices missing mappings are two distinct cases.

## 11. Related choices: geo_distance query and geo_bounding_box

### 11.1. Geo distance query

The `geo_distance` query selects documents with points within a radius:

~~~json
{
  "geo_distance": {
    "distance": "3km",
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    }
  }
}
~~~

It answers "is the document close enough?". It does not automatically put closer documents first.

### 11.2. Geo bounding box query

`geo_bounding_box` selects documents inside a geographic rectangle defined by two corners:

~~~json
{
  "geo_bounding_box": {
    "location": {
      "top_left": {
        "lat": 10.80,
        "lon": 106.68
      },
      "bottom_right": {
        "lat": 10.75,
        "lon": 106.73
      }
    }
  }
}
~~~

Bounding box fits when the UI has a map viewport and wants points within the visible area. It is not equivalent to a radius around a center; the four corners of a rectangle can be farther from the center than the edges.

### 11.3. Choosing the right tool for the need

| Need | Tool |
|---|---|
| Within a 5 km radius | `geo_distance` query |
| Sort nearest first | `_geo_distance` sort |
| Both 5 km limit and nearest first | `geo_distance` query + `_geo_distance` sort |
| Inside the visible map area | `geo_bounding_box` query |
| Boost score for closer documents | `distance_feature` or `function_score` |
| Find routes / travel time | Dedicated routing service |

## 12. Optimizing performance and data quality

### 12.1. Filter the document set before sorting

Use filters for category, status, tenant, and radius if business logic permits. This reduces the number of documents that need ranking/collection and guarantees results satisfy business rules.

### 12.2. Limit size

Do not return thousands of places if the UI only renders 20. Use an appropriate `size` and `search_after` when deep scrolling is needed.

### 12.3. Return only required fields

Use `_source` filtering:

~~~json
{
  "_source": {
    "includes": [
      "place_id",
      "name",
      "category",
      "location"
    ]
  }
}
~~~

If the UI needs the distance, read the geo distance sort value and attach unit metadata to the response DTO. Avoid returning entire documents unnecessarily.

### 12.4. Normalize data at ingest

- Validate latitude/longitude within valid bounds.
- Convert coordinates from external sources into one consistent format.
- Do not swap `lon`/`lat` order.
- Check for null values, `0,0`, or meaningless default coordinates.
- Record source and coordinate update timestamp if auditing is needed.
- Clarify whether one document represents one point or multiple points.

### 12.5. Do not recompute distance in the application if Elasticsearch already returned the sort value

If you only need distance from the origin to the `geo_point` used for sorting, use the sort value returned by Elasticsearch to avoid double computation and differences in units or algorithms. If driving directions or road-network distances are needed, that is a separate problem requiring a routing service.

### 12.6. Measure performance with near-production data

Evaluate:
- Number of documents matching the filter.
- Shard count and geographic distribution of data.
- Number of `geo_point` values per document.
- Page size.
- p50/p95/p99 latency.
- Response payload size.
- Cost of nested queries/sorts and `inner_hits` if used.

Do not conclude distance sort is fast or slow from a lab index with a handful of documents.

## 13. Java and Spring Data Elasticsearch integration

### 13.1. Entity with GeoPoint

Spring Data Elasticsearch can map `geo_point` using `GeoPoint` and the `@GeoPointField` annotation.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.GeoPointField;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;

@Document(indexName = "places")
public class PlaceDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String placeId;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @GeoPointField
    private GeoPoint location;

    // constructors/getters/setters omitted
}
~~~

Package names and mapping behavior can change across Spring Data Elasticsearch versions. Verify project dependencies and the actual index mapping using the Get Mapping API.

### 13.2. DTO for origin point

Do not pass two unlabeled `double` numbers across multiple layers:

~~~java
public record GeoOrigin(double latitude, double longitude) {
    public GeoOrigin {
        if (latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException("latitude out of range");
        }
        if (longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("longitude out of range");
        }
    }
}
~~~

A DTO helps prevent swapping coordinate order and validates value ranges right at the application boundary.

### 13.3. REST DSL as a clear contract

The generated request should correspond to:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "open"
          }
        },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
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
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    },
    {
      "place_id": "asc"
    }
  ]
}
~~~

With the Elasticsearch Java API Client, builders for `GeoDistanceSort` and `GeoDistanceQuery` can express the same DSL. Exact generated type/overload names depend on the client version; verify the serialized JSON before deploying.

### 13.4. Java API Client pseudocode

~~~java
// PSEUDOCODE: builder names and overloads depend on the Elasticsearch Java API Client version.
GeoLocation origin = GeoLocation.of(g -> g.latlon(p -> p
    .lat(10.7769)
    .lon(106.7009)
));

Query radiusFilter = Query.of(q -> q.geoDistance(g -> g
    .field("location")
    .distance("5km")
    .location(origin)
));

SortOptions distanceSort = SortOptions.of(s -> s.geoDistance(g -> g
    .field("location")
    .location(origin)
    .order(SortOrder.Asc)
    .unit(DistanceUnit.Kilometers)
    .distanceType(GeoDistanceType.Arc)
));

SearchRequest request = SearchRequest.of(s -> s
    .index("places")
    .size(20)
    .query(radiusFilter)
    .sort(distanceSort)
);
~~~

This is structural pseudocode and is not guaranteed to compile verbatim on every version. Names such as `GeoLocation`, `GeoDistanceSort`, `DistanceUnit`, `GeoDistanceType`, and query construction methods may differ by generated client version. Use your IDE/compiler against your project's dependencies and inspect the final JSON request.

### 13.5. Spring Data Elasticsearch

Spring Data Elasticsearch provides `ElasticsearchOperations` and `NativeQuery` for building native queries. For geo distance sort, sort construction depends on the Spring Data and Elasticsearch Java API Client versions.

A clean service architecture:

1. The API receives origin, radius, category, and page size.
2. Validator checks latitude/longitude, maximum radius, and category allowlist.
3. Service builds the `geo_distance` filter.
4. Query builder constructs `_geo_distance` sort and the tie-break field.
5. Response mapper reads hit source and sort values.
6. DTO returns distance along with an explicit unit.

Do not accept arbitrary index names, sort fields, or radii from clients without allowlisting and bounding them.

## 14. Hands-on lab: finding the nearest places

**Environment:** Elasticsearch development/staging with permissions to create indices and search. Use Kibana Dev Tools or a REST client. Only use lab indices.

### Step 1 — Create mapping and load data

Run the mapping and bulk data commands from Section 2. Verify `_count` returns six documents.

### Step 2 — Sort all places by distance

Run the request from Section 3.1 with origin `10.7769, 106.7009`. Observe the hits and sort values. Places closer to the origin have smaller distances and rank first.

### Step 3 — Limit within 5 km

Run the request from Section 3.3. Compare the hit count with Step 2. Distant documents may appear in Step 2's results but are excluded in Step 3.

### Step 4 — Filter only open coffee shops

Run the request from Section 3.4. Check:
- `category` must be `cafe`.
- `status` must be `open`.
- `location` must be within the radius.
- Sort values increase monotonically by distance.

### Step 5 — Change units

Re-run the sort with `unit: m` and compare with `km`. Distance numbers change units, while the nearest/farthest ordering stays identical.

### Step 6 — Test multi-valued geo_point

Create a `brands` index with `branch_locations` as a multi-valued `geo_point`. Load a few brands with multiple branches and try modes `min`, `max`, and `avg`. Observe that a single document can have multiple distances, yet only one representative value is used for sorting.

### Step 7 — Test nested branches

Run the mapping, bulk data, and nested query/sort from Section 7. Observe `inner_hits` returning the matching branch. Try removing the nested sort filter in the lab environment to see why sorting can pick the wrong nested branch.

### Step 8 — Test search_after

Run the request from Section 9.1 with a small `size`. Copy the `sort` array from the last hit of the page into `search_after`. Keep the exact same origin, unit, `distance_type`, and sort fields across both requests.

### Step 9 — Clean up lab indices

~~~http
DELETE /places-geo-lab
DELETE /brands-nested-geo-lab
~~~

Only delete test indices you created in a development environment after confirming no needed data remains.

## 15. Security and location privacy

User coordinates can be sensitive data. The system should:

- Collect location only with a clear purpose and proper consent.
- Avoid writing exact coordinates into application logs unless necessary.
- Restrict access permissions on indices containing locations.
- Avoid putting origin or personal locations in URLs/logs if a request body is more suitable.
- Define retention periods and deletion procedures for location data.
- Cap search radius and result counts to prevent overly broad queries.
- Never allow clients to bypass tenant/status/ACL filters.
- Consider rounding or reducing precision when features do not require exact coordinates.

If users only need to search by area, consider using a zone center coordinate or bounding box instead of storing their exact GPS location.

## 16. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Places appear in another country | Swapped latitude and longitude | Use `lat`/`lon` objects or check `[lon, lat]` order |
| Results appear very far away | Used geo sort only without a radius filter | Add a `geo_distance` query |
| Nearest place is not first | `order: desc` or another sort has higher priority | Check sort order and the sequence of sort clauses |
| Cannot sort on `location` field | Mapping is not `geo_point` | Check mapping and reindex if necessary |
| Documents missing `location` cause confusing results | Policy for missing coordinates undefined | Use an `exists` filter or handle at ingest |
| Alias reports unmapped geo field | Indices in the alias are inconsistent | Standardize mappings or use `ignore_unmapped` intentionally |
| Sorting by brand branch returns wrong business distance | Multi-valued field uses inappropriate `mode` | Explicitly pick `min`/`max`/`avg`/`median` |
| Do not know which branch was selected | Used regular `geo_point` array instead of `nested` | Use `nested` objects and `inner_hits` |
| Brand matches open branch but sorts by closed branch | Nested sort missing matching filter | Use the same nested sort filter as the nested query |
| Nearly tied results flip order | Equal distances without tie-breaker | Add a unique keyword/numeric field |
| `search_after` skips/duplicates hits | Sort config changed or actual sort array wasn't used | Keep sort identical and copy the last hit's values |
| Distance displayed in wrong unit | `unit` unspecified or UI misinterprets sort value | Declare `unit` and include response metadata |
| Result is close linearly but far by road | Straight-line distance differs from routing distance | Use a routing/directions service |
| Search score missing despite matching query | Sorting by field without `track_scores` | Enable `track_scores` if truly needed and measure cost |

## 17. Production readiness checklist

- [ ] `location` field is mapped as `geo_point`.
- [ ] Coordinates are validated and use consistent order.
- [ ] API uses `lat`/`lon` objects or clearly named DTOs.
- [ ] Clarified whether sort only orders or also needs a radius limit.
- [ ] If radius is needed, a `geo_distance` filter is included.
- [ ] Appropriate `distance_type` selected.
- [ ] `unit` and `mode` explicitly declared.
- [ ] For multi-valued fields, `mode` reflects business intent.
- [ ] For nested objects, query and nested sort filter match.
- [ ] Unique tie-break field present for pagination.
- [ ] `search_after` uses the exact `sort` array from the last hit.
- [ ] Evaluated PIT if consistent pagination is required.
- [ ] Status, tenant, and access permissions filtered server-side.
- [ ] Payload contains only needed fields.
- [ ] Latency and response size measured on near-production data.
- [ ] Location privacy policy established.

## 18. Self-check questions

1. How does `geo_point` differ from `geo_shape`?
2. In a `geo_point` object, which properties store latitude and longitude?
3. In a `geo_point` array, is the order `[lat, lon]` or `[lon, lat]`?
4. Does `_geo_distance` sort automatically enforce a radius limit?
5. How do `geo_distance` query and `geo_distance` sort differ?
6. When should you choose `arc` instead of `plane`?
7. How does `unit` affect the returned sort value?
8. What do `min` and `max` modes mean for a document with multiple `geo_point` values?
9. Why is a `geo_point` array usually insufficient if the UI needs the ID of the nearest branch?
10. What role does the nested sort filter play when a nested query already filters branches?
11. Why should a tie-break field be added?
12. Which values from the previous hit must `search_after` use?
13. How does PIT help when the index changes during pagination?
14. When is `ignore_unmapped` needed?
15. When should you use `distance_feature` instead of sorting by distance?
16. Why can't straight-line distance replace driving time?
17. Why should logging exact coordinates be restricted?

### Case study exercise

A delivery platform has 50,000 stores, and each brand has multiple branches. Users want to find open stores within an 8 km radius, prioritizing the nearest stores; if distances tie, sort by store code. The brand detail screen needs to show the nearest branch. The application supports pagination and stores search logs.

Design:

1. `geo_point` mapping for independent stores and `nested` branches for brands.
2. Query filtering status/tenant and `geo_distance` radius.
3. `_geo_distance` sort with `arc`, `km`, and a tie-break field.
4. Nested query/sort filter to consider only open branches.
5. `inner_hits` to return specific branch details.
6. `search_after` and PIT for pagination.
7. Java DTO preserving latitude/longitude order and distance unit.
8. Radius limits, page size limits, and logging rules to protect privacy.
9. Tests for coordinate order, missing locations, tied distances, and nested branches.

Explain why sorting by distance alone does not meet the "within an 8 km radius" requirement and why straight-line distance is not delivery ETA.

## 19. References

- [Geo-point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point) — `geo_point` mapping and coordinate formats.
- [Sort search results — Geo distance sorting](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results#geo-sorting) — `_geo_distance` sort, unit, mode, distance type, and nested sort.
- [Geo distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query) — filtering documents within a radius.
- [Geo bounding box query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query) — filtering by map area.
- [Distance feature query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-distance-feature-query) — using distance as a relevance signal.
- [Collapse search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results) — reference for deduplicating results by field.

**Completion criteria:** The learner can store and validate `geo_point` values; build nearest/farthest geo distance sorts; combine radius filters with business filters; choose the proper `arc`/`plane`, `unit`, and `mode`; handle multi-valued and nested locations; paginate stably with tie-breakers/`search_after`; distinguish distance from relevance score and routing distance; and integrate requests/responses into Java/Spring Data Elasticsearch with location privacy controls.
