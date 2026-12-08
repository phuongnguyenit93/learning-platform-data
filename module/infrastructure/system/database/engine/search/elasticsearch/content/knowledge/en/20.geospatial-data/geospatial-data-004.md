# Spatial Relations: intersects, within, contains, and disjoint in Elasticsearch

## 1. Problem statement: finding documents by the relation between two geographic regions

A mapping application often stores geographic regions such as district boundaries, delivery zones, restricted zones, service areas, or routes. When a user selects a region on a map, the system needs to answer questions like:

- Which districts intersect with the selected region?
- Which delivery zones lie completely inside a service area?
- Which region fully encloses a drop-off point or a small area?
- Which regions do not touch a planning zone?

These are questions about **spatial relations** between two shapes. Elasticsearch provides the `geo_shape` query with four common relations:

- `intersects`: the two shapes share at least one point.
- `within`: the shape stored in the document lies completely inside the query shape.
- `contains`: the shape stored in the document completely encloses the query shape.
- `disjoint`: the two shapes share no points.

This lesson belongs to the **Geospatial Data** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing and full-text search on documents, mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. In this lesson, the focus is on using spatial data to filter documents by geometric relations while understanding the exact comparison direction between the indexed shape and the query shape.

After this lesson, you will be able to choose the right relation, write Query DSL queries, generate GeoJSON data for testing, and recognize important limitations regarding coordinates, boundaries, geometry types, and performance.

## 2. Two shapes participating in the comparison

Every spatial relation query compares two objects:

- **D — document geometry**: the geometry indexed in a document's `geo_shape` field.
- **Q — query geometry**: the geometry sent in the search request.

Keep this naming fixed when reading relation names. Elasticsearch compares the shape in the document against the query shape; therefore `within` and `contains` have opposite directions.

| Relation | Condition | How to read from the document |
|---|---|---|
| `intersects` | D ∩ Q ≠ ∅ | The shape in the document touches or intersects the query shape. |
| `disjoint` | D ∩ Q = ∅ | The shape in the document shares no points with the query shape. |
| `within` | D ⊆ Q | The entire shape in the document lies inside the query shape. |
| `contains` | D ⊇ Q | The shape in the document completely encloses the query shape. |

For example, documents store district boundaries and a query sends a small rectangular region:

- If the rectangle cuts across a district boundary, `intersects` can return that district.
- If the entire district lies inside a large rectangle, `within` returns that district.
- If a district completely encloses the small rectangle, `contains` returns that district.
- If a district shares no points with the rectangle, `disjoint` returns that district.

You can memorize the two containment relations as follows:

```text
WITHIN:    document geometry D is inside query geometry Q
           Q surrounds D

CONTAINS:  document geometry D surrounds query geometry Q
           Q is inside D
```

Do not infer relation direction solely from the English word. Always ask: "Which shape is stored in the document, and which shape is sent in the query?"

## 3. Choosing the right geospatial field type

Elasticsearch has two common geospatial field types:

| Field type | Data | Use cases |
|---|---|---|
| `geo_point` | A latitude/longitude point or list of points | Store, device, user, or pickup/drop-off station locations. |
| `geo_shape` | Points, lines, polygons, and composite shapes | Administrative boundaries, service areas, restricted zones, routes, or geographic regions. |

If you only need to find stores within a radius of a center point, `geo_point` combined with `geo_distance` is usually the right choice. If you need to check whether two regions intersect or whether one region lies inside another, use `geo_shape`.

The `geo_shape` query can also search on a `geo_point` field for relations applicable to point data. However, the main examples in this lesson use a `geo_shape` field to clarify all four relations between two shapes.

## 4. GeoJSON and coordinate order

Elasticsearch accepts geographic shapes in GeoJSON or Well-Known Text (WKT). In GeoJSON, coordinates in arrays are written in the order:

```text
[longitude, latitude]
```

Example of a point near Ho Chi Minh City:

```json
{
  "type": "point",
  "coordinates": [106.7009, 10.7769]
}
```

Do not reverse this to `[10.7769, 106.7009]`. The wrong order can push coordinates out of valid bounds or place the shape in a completely different location.

### 4.1. Polygons must be closed

A GeoJSON polygon has a coordinate array composed of rings. The outer ring must be closed: the first and last coordinates match. A polygon has at least three distinct vertices, so the outer ring typically has at least four coordinate pairs when including the closing point.

Example rectangle:

```json
{
  "type": "polygon",
  "coordinates": [
    [
      [106.60, 10.70],
      [106.80, 10.70],
      [106.80, 10.90],
      [106.60, 10.90],
      [106.60, 10.70]
    ]
  ]
}
```

The ring above is written in counterclockwise order in the longitude/latitude plane. For real-world data with complex polygons, interior holes, or crossings over the International Date Line, follow orientation rules and validate geometries before indexing.

### 4.2. Common shape types

| GeoJSON type | Meaning | Application example |
|---|---|---|
| `Point` | A single point | Location of a warehouse. |
| `MultiPoint` | Multiple points | Entry/exit gates of an area. |
| `LineString` | A line with multiple vertices | A route or linear boundary. |
| `MultiLineString` | Multiple lines | A route network. |
| `Polygon` | A closed region | Boundary of a district. |
| `MultiPolygon` | Multiple closed regions | A region composed of disconnected parts. |
| `GeometryCollection` | Collection of potentially mixed shapes | Composite geometry set. |
| `Envelope` | Bounding rectangle | Rectangle defined by top-left and bottom-right corners. |

Not every relation supports every shape type. Specifically, the `within` relation does not support line geometries (`LineString` and corresponding line shapes) in `geo_shape` queries. Check shape types in both indexed data and the query geometry before applying this relation.

## 5. Mapping a geo_shape field

To store geographic shapes, declare the field as `geo_shape` in the mapping:

```http
PUT /service-areas
{
  "mappings": {
    "properties": {
      "area_id": {
        "type": "keyword"
      },
      "area_name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "status": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}
```

The `boundary` field stores the geometry. `area_id`, `area_name`, and `status` serve identification, display, and business filtering.

Mappings should be designed before indexing data. Avoid putting an address string at one time, GeoJSON at another, and a different spatial object later in the same field. When you need to search by both point location and region boundary, store two separate fields with appropriate data types.

Verify the mapping after creation:

```http
GET /service-areas/_mapping
```

## 6. Structure of a geo_shape query

A basic query has the form:

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.75],
              [106.75, 10.75],
              [106.75, 10.85],
              [106.65, 10.85],
              [106.65, 10.75]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Components:

- `geo_shape`: query used to compare spatial relations.
- `boundary`: indexed field in the mapping.
- `shape`: geometry sent directly in the request.
- `relation`: the relation operation to apply.

If `relation` is omitted, Elasticsearch uses `intersects` by default. Even so, specify the relation explicitly in production queries so readers understand the intent and avoid relying on defaults.

You can place the query inside `bool.filter` when the spatial relation is a filtering condition:

```http
GET /service-areas/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "geo_shape": {
            "boundary": {
              "shape": {
                "type": "polygon",
                "coordinates": [
                  [
                    [106.65, 10.75],
                    [106.75, 10.75],
                    [106.75, 10.85],
                    [106.65, 10.85],
                    [106.65, 10.75]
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

This returns only active regions satisfying the spatial relation. Conditions in `filter` restrict results rather than ranking documents by text relevance.

## 7. The intersects relation

`intersects` matches when the document shape and the query shape share at least one point:

[
D \cap Q \ne \varnothing
]

The shared point can lie in the interior or on the boundary of a shape. Therefore, two polygons that only touch along an edge or at a single point can still be considered intersecting.

### 7.1. Use cases

- Finding districts intersecting a forecasted flood zone.
- Finding service areas that touch a selected delivery zone.
- Finding land parcels intersecting a planning corridor.
- Finding routes or regions relevant to a map area.

### 7.2. Query DSL example

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.75],
              [106.75, 10.75],
              [106.75, 10.85],
              [106.65, 10.85],
              [106.65, 10.75]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Reading the query: returns documents whose `boundary` touches or intersects the small polygon in the request. A document may lie partially inside the polygon, enclose the polygon, or merely touch the polygon's boundary.

`intersects` is the default relation and is usually the right choice when the business question is "which regions are spatially related to this area?"

## 8. The within relation

`within` matches when the entire shape stored in the document lies inside the query shape:

[
D \subseteq Q
]

The query shape acts as the enclosing region. Elasticsearch returns documents whose shapes do not extend outside that region. Under Elasticsearch's current implementation, shapes lying on the boundary are also included in this containment relation.

### 8.1. Use cases

- Finding districts located completely inside a planning zone.
- Finding delivery zones located completely inside a service area.
- Finding areas entirely inside a management zone.
- Finding indexed polygons lying inside a larger query polygon.

### 8.2. Query DSL example

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.55, 10.55],
              [106.85, 10.55],
              [106.85, 11.05],
              [106.55, 11.05],
              [106.55, 10.55]
            ]
          ]
        },
        "relation": "within"
      }
    }
  }
}
```

Reading the query: returns only documents whose `boundary` lies completely inside the large rectangle. A region that only partially intersects or extends outside the rectangle will not satisfy `within`.

### 8.3. Common mistake when using within

Beginners often send a small polygon in the query with `within` and then wonder why the large region containing that small polygon does not show up. That happens because of the relation direction:

- Small polygon inside large region: small document, large query → `within`.
- Document is the large region enclosing the small polygon: large document, small query → `contains`.

Additionally, the `within` relation does not support line geometries. If the data consists of routes/lines, choose a supported relation like `intersects` or reformulate the problem into a supported check.

## 9. The contains relation

`contains` matches when the shape stored in the document completely encloses the query shape:

[
D \supseteq Q
]

The document geometry is the outer enclosing shape; the query geometry is the shape that must be completely contained.

### 9.1. Use cases

- Finding the district that contains a small delivery zone.
- Finding a campus polygon enclosing a selected point or area.
- Finding a management zone enclosing a sub-polygon.
- Finding service areas capable of covering an entire requested delivery zone.

### 9.2. Query DSL example

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.85],
              [106.75, 10.85],
              [106.75, 10.95],
              [106.65, 10.95],
              [106.65, 10.85]
            ]
          ]
        },
        "relation": "contains"
      }
    }
  }
}
```

Reading the query: finds documents whose `boundary` shape completely encloses the small polygon in the request. A document that only partially intersects the small polygon does not satisfy the condition.

### 9.3. Distinguishing contains and within

Two queries can use the same pair of shapes yet return different documents:

| Shape in document | Query shape | Correct relation |
|---|---|---|
| Small area | Large enclosing region | `within` |
| Large area | Small region to check | `contains` |

If results are empty, before increasing query complexity, check whether you have reversed the direction of the two shapes.

## 10. The disjoint relation

`disjoint` matches when the two shapes share no points:

[
D \cap Q = \varnothing
]

This is the opposite of `intersects` in the geometric model: if two shapes share a point they are not disjoint, and if they share no points they are disjoint.

### 10.1. Use cases

- Finding regions that do not touch a restricted area.
- Finding geographic regions separated from an incident zone.
- Excluding areas that intersect with a planning zone.
- Detecting regions with no spatial overlap with a selected polygon.

### 10.2. Query DSL example

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [107.10, 10.55],
              [107.20, 10.55],
              [107.20, 10.65],
              [107.10, 10.65],
              [107.10, 10.55]
            ]
          ]
        },
        "relation": "disjoint"
      }
    }
  }
}
```

Reading the query: returns documents whose `boundary` shape shares absolutely no points with the polygon to the east. If a document's region touches the query polygon, even at a single boundary point, the document does not satisfy `disjoint`.

### 10.3. Beware of large result sets

A small query geometry may not intersect the majority of documents in an index. In that case, `disjoint` can return a very large number of results. Combine additional filters by tenant, status, area type, or business scope to bound the candidate data.

If the goal is "regions not intersecting region A that still belong to city B and are active", express all three conditions in `bool.filter`. Do not expect the spatial relation to apply other business rules automatically.

## 11. Practice: creating an index and sample data

Run the examples in Kibana Dev Tools Console or via the Elasticsearch REST API. Use a dedicated index `lab-geo-relations-004` to avoid impacting application data.

### 11.1. Create the index

```http
PUT /lab-geo-relations-004
{
  "mappings": {
    "properties": {
      "area_id": {
        "type": "keyword"
      },
      "area_name": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}
```

If the index already exists, inspect its mapping and data before proceeding. Do not delete an index containing data you need to keep.

### 11.2. Index two adjacent polygons

Document `north` is the northern polygon. Document `south` is the southern polygon. The two polygons share an edge at latitude 10.80.

```http
PUT /lab-geo-relations-004/_doc/north?refresh=wait_for
{
  "area_id": "north",
  "area_name": "Northern zone",
  "boundary": {
    "type": "polygon",
    "coordinates": [
      [
        [106.60, 10.80],
        [106.80, 10.80],
        [106.80, 11.00],
        [106.60, 11.00],
        [106.60, 10.80]
      ]
    ]
  }
}

PUT /lab-geo-relations-004/_doc/south?refresh=wait_for
{
  "area_id": "south",
  "area_name": "Southern zone",
  "boundary": {
    "type": "polygon",
    "coordinates": [
      [
        [106.60, 10.60],
        [106.80, 10.60],
        [106.80, 10.80],
        [106.60, 10.80],
        [106.60, 10.60]
      ]
    ]
  }
}
```

In the lab, coordinates are solely for illustrating spatial operations. These are not official administrative boundaries and should not be used as real map data.

### 11.3. Verify indexed documents

```http
GET /lab-geo-relations-004/_search
{
  "query": {
    "match_all": {}
  }
}
```

Confirm there are two documents and the `boundary` field appears in `_source`. If search does not yet show the new documents, check the refresh status and indexing command responses.

## 12. Running all four relations on the same dataset

### 12.1. Intersects: query crossing the shared boundary

The query polygon spans from latitude 10.75 to 10.85, thus cutting across both the southern and northern regions:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.75],
              [106.75, 10.75],
              [106.75, 10.85],
              [106.65, 10.85],
              [106.65, 10.75]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Expected results: `north` and `south`. The query polygon intersects the interior of both documents.

### 12.2. Within: large query enclosing the documents

The query polygon surrounds both regions:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.55, 10.55],
              [106.85, 10.55],
              [106.85, 11.05],
              [106.55, 11.05],
              [106.55, 10.55]
            ]
          ]
        },
        "relation": "within"
      }
    }
  }
}
```

Expected results: `north` and `south`, because each document's entire shape lies inside the query shape.

### 12.3. Contains: northern document enclosing a small query

The query polygon lies completely inside document `north`:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.85],
              [106.75, 10.85],
              [106.75, 10.95],
              [106.65, 10.95],
              [106.65, 10.85]
            ]
          ]
        },
        "relation": "contains"
      }
    }
  }
}
```

Expected result: `north`. Document `south` does not enclose the query polygon.

### 12.4. Disjoint: query outside both documents

The query polygon is placed to the east, separated from both sample regions:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [107.10, 10.55],
              [107.20, 10.55],
              [107.20, 10.65],
              [107.10, 10.65],
              [107.10, 10.55]
            ]
          ]
        },
        "relation": "disjoint"
      }
    }
  }
}
```

Expected results: `north` and `south`, because neither polygon shares any point with the query polygon.

### 12.5. Summary of lab results

| Query geometry | Relation | Expected documents |
|---|---|---|
| Polygon crossing shared boundary | `intersects` | north, south |
| Large polygon surrounding both | `within` | north, south |
| Small polygon inside north | `contains` | north |
| Separate polygon to the east | `disjoint` | north, south |

The results above are based on the exact two indexed sample polygons. If you change coordinates yourself, plot or inspect the geometries first before concluding the hit list.

## 13. Using a shape indexed in another index

When a query shape is reused many times, you can store the shape in a separate index and reference it using `indexed_shape`. This avoids resending a large GeoJSON payload in every request.

Example index containing query shapes:

```http
PUT /saved-geometries
{
  "mappings": {
    "properties": {
      "geometry": {
        "type": "geo_shape"
      }
    }
  }
}

PUT /saved-geometries/_doc/target-zone?refresh=wait_for
{
  "geometry": {
    "type": "polygon",
    "coordinates": [
      [
        [106.65, 10.75],
        [106.75, 10.75],
        [106.75, 10.85],
        [106.65, 10.85],
        [106.65, 10.75]
      ]
    ]
  }
}
```

Query referencing the saved shape:

```http
GET /lab-geo-relations-004/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "indexed_shape": {
          "index": "saved-geometries",
          "id": "target-zone",
          "path": "geometry"
        },
        "relation": "intersects"
      }
    }
  }
}
```

In this example, the `boundary` field of target documents is compared against the shape at `saved-geometries/target-zone`, read from path `geometry`. The executing account needs read permission on the index containing the referenced shape.

Use inline `shape` when the shape is small and only used a few times. Use `indexed_shape` when the shape is large or reused, while managing the lifecycle and access permissions of the shapes index.

## 14. Combining spatial relations with business conditions

Real-world queries often include multiple conditions: zone status, tenant, service type, effective time, and spatial relation. Use `bool.filter` to express mandatory conditions:

```http
GET /service-areas/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-42"
          }
        },
        {
          "term": {
            "status": "active"
          }
        },
        {
          "geo_shape": {
            "boundary": {
              "shape": {
                "type": "polygon",
                "coordinates": [
                  [
                    [106.65, 10.75],
                    [106.75, 10.75],
                    [106.75, 10.85],
                    [106.65, 10.85],
                    [106.65, 10.75]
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

All conditions in `filter` must be satisfied. This query only evaluates active zones of tenant `tenant-42` that intersect the submitted polygon.

If you need text search and want to prioritize results by relevance, combine `must` or `should` for text queries with `filter` for geospatial conditions. Spatial relations are typically binary match/no-match conditions; do not expect them to automatically rank results by distance or proximity to a region's center.

## 15. Differences from other geospatial queries

The four relations in this lesson do not replace all geospatial queries:

| Requirement | Commonly suited query |
|---|---|
| Does a shape intersect another shape? | `geo_shape` with `intersects`. |
| Does the document shape lie completely inside the query shape? | `geo_shape` with `within`. |
| Does the document shape completely enclose the query shape? | `geo_shape` with `contains`. |
| Does the document shape have no overlap with the query shape? | `geo_shape` with `disjoint`. |
| How many meters is a point from a coordinate? | `geo_distance`. |
| Does a point or shape intersect a rectangle? | `geo_bounding_box` or `geo_shape`, depending on data type and goal. |
| Aggregating documents by map cells | Appropriate geo-grid aggregation such as `geotile` or `geohash`. |

For example, "find stores within a 5 km radius of the user" is an Earth-surface distance question. Do not replace it with `intersects` on an approximate rectangle if the business requires an exact radius.

## 16. Geometric limitations and accuracy

Spatial relations must be understood alongside how Elasticsearch stores and processes shapes.

### 16.1. Two-dimensional coordinate model

`geo_shape` data uses WGS-84 coordinates in longitude/latitude order. However, `geo_shape` relation predicates are executed using Lucene's 2D geometric model on those coordinates; they are not geodesic measurements on Earth's ellipsoid.

For very large regions or high latitudes, 2D geometric results may differ from intuition based on great-circle arcs or globe distances. If business logic requires surface distance calculations on Earth, use an appropriate distance query and verify with dedicated geospatial data.

### 16.2. Boundaries and comparison

`intersects` is true when two shapes share at least one point, including points on the boundary. Thus, two polygons that only touch along an edge can still return an intersecting result.

For `within`, Elasticsearch includes the case where the document shape lies on the boundary of the query geometry under the current implementation. If the application requires strict legal or GIS rules regarding interior vs. boundary, test specific boundary cases rather than assuming all GIS libraries share the exact same definition.

### 16.3. Resolution and indexed representation

Elasticsearch decomposes shapes into triangular parts and indexes that representation in a BKD structure. The query shape is also quantized to match the precision of the indexed data. Therefore, a GeoJSON query looking identical to `_source` does not equate to a string comparison or exact JSON object equality check.

Do not use `geo_shape` to check whether two JSON objects are byte-for-byte identical. If you need to identify a boundary or geometry version, store an additional identifier, version, or hash in a keyword field.

### 16.4. Complex polygons and the International Date Line

Vertex count affects tessellation work and spatial data size. Polygons with many vertices, holes, or disjoint parts should be checked and appropriately simplified before indexing.

For polygons crossing the International Date Line, orientation can affect how Elasticsearch interprets and splits the polygon. Read the `geo_shape` mapping documentation, use consistent orientation, and test samples crossing the 180-degree meridian in a test environment.

### 16.5. Arrays of geometries in a single field

When a `geo_shape` field in a document contains an array of shapes, Elasticsearch treats those shapes as a single composite shape for querying purposes. If you need to manage each region independently, query, update, or enforce separate permissions on each, consider storing each region as its own document or using `MultiPolygon` when they truly form one logical entity.

## 17. Performance and data design

Geometric query cost depends on the data and the query shape. Practical principles:

- **Reduce unnecessary vertices**: the more complex a polygon, the heavier tessellation becomes during indexing.
- **Choose the right field type**: only store `geo_shape` when geometry is needed; plain point locations can use `geo_point`.
- **Filter business attributes first in the same bool query**: restrict tenant, status, entity type, or time range to narrow the candidate documents.
- **Keep query geometries reasonable**: avoid sending overly detailed polygons or covering needlessly broad areas.
- **Measure with representative data**: benchmark common queries, wide queries, and high-vertex queries.
- **Watch out for disjoint**: a "non-intersecting" condition can return most of the index; add appropriate scope-limiting conditions.
- **Manage shared shapes**: if many queries reference the same shape, consider `indexed_shape` and track permissions and shape versions.

There is no fixed number of vertices or query latency suitable for every cluster. Measure latency, CPU, index size, and accuracy on real data.

## 18. Troubleshooting and verifying results

When a query does not return expected results, check in order:

1. Is the queried field mapped as `geo_shape`?
2. Does the field name in Query DSL match the mapping?
3. Are coordinates in longitude, latitude order?
4. Is the polygon closed and does it have a valid ring structure?
5. Is the query shape placed in the region you intended to select?
6. Is the relation in the right comparison direction (D vs. Q)?
7. Are you using `within` on a line geometry?
8. Has the document been refreshed and does the field contain data?
9. Is another business filter excluding the document before spatial evaluation?
10. Are there differences due to precision, orientation, or the International Date Line?

Common issues:

| Symptom | Possible cause | Fix |
|---|---|---|
| No hits even though two regions appear to intersect | Swapped longitude/latitude, unclosed shape, or misplaced query coordinates. | Inspect GeoJSON and re-plot both shapes. |
| `within` does not return a large region containing the query polygon | Reversed relation direction. | If the document is the larger shape enclosing the query, try `contains`. |
| `contains` does not return a small region inside a large query | Reversed relation direction. | If the small document lies inside a large query, use `within`. |
| `intersects` returns regions only touching at the edge | Boundary contact still counts as intersection. | Decide whether business rules count edge contact as intersecting. |
| `within` errors on lines | Relation does not support line geometries. | Choose a supported relation or reformulate the problem. |
| `disjoint` query returns too many documents | Most shapes do not intersect the query. | Add filters by tenant, status, or scope. |
| Query referencing an indexed shape fails | Wrong index/id/path or missing read permission on source index. | Check the shape document and access permissions. |
| Approximate results differ from external GIS | Differences in 2D model, precision, or semantics. | Build a cross-check test suite based on business rules. |

If a query runs across multiple indices with different mappings, consider `ignore_unmapped: true` in the `geo_shape` query. Unmapped fields are then skipped and produce no hits for that query; the default `false` raises an error if a field is unmapped. Only enable this option when ignoring indices missing the field is desired behavior.

## 19. Practice exercises

Use the `lab-geo-relations-004` index with the two documents `north` and `south` created earlier.

**Exercise 1 — Choose relation.** A document stores a district polygon. The query sends a large polygon completely surrounding the district. Which relation finds that district?

*Answer:* `within`, because the document shape lies inside the query geometry.

**Exercise 2 — Reverse direction.** A document stores a large district polygon, and the query sends a small polygon completely inside the district. Which relation should you choose?

*Answer:* `contains`, because the document shape completely encloses the query geometry.

**Exercise 3 — Boundary contact.** Two polygons share only a single edge without overlapping interiors. Can they satisfy `intersects`?

*Answer:* Yes. The two shapes share points along the common edge, so their intersection is non-empty.

**Exercise 4 — Disjoint.** A query polygon is placed far away from both sample zones. Which relation returns both documents?

*Answer:* `disjoint`.

**Exercise 5 — Coordinates.** How must a GeoJSON point at longitude 106.7 and latitude 10.8 be written?

*Answer:* `[106.7, 10.8]`, i.e., longitude before latitude.

**Exercise 6 — Lines.** A field stores a LineString and the query uses relation `within`. What issue needs checking?

*Answer:* The `within` relation does not support line geometries in `geo_shape` queries. Choose an appropriate relation or change the modeling approach.

**Exercise 7 — Business filters.** Write a query finding only regions with `status=active`, belonging to `tenant_id=tenant-42`, and intersecting a given polygon.

*Answer:* Place the two `term` queries and the `geo_shape` query inside the same `bool.filter` array.

**Exercise 8 — Performance evaluation.** Why can a polygon with tens of thousands of vertices make indexing and querying expensive?

*Answer:* Elasticsearch must decompose the shape into a triangular representation for spatial indexing; a large vertex count increases tessellation work, indexed data size, and processing cost.

**Exercise 9 — GIS cross-check.** An external GIS system gives different results from Elasticsearch near the poles or for very large polygons. What should be checked?

*Answer:* Coordinate interpretation, 2D vs. geodesic models, orientation, precision, and predicate semantics in each system.

## 20. References

- [Elastic — Geoshape query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query): `geo_shape` query structure, inline shape, indexed shape, the four relations, and `ignore_unmapped`.
- [Elastic — Geoshape field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape): `geo_shape` mapping, GeoJSON, WKT, coordinate order, geometry types, and how shapes are indexed.
- [Elastic — Geo queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/geo-queries): overview of geospatial queries and distinguishing queries by need.
- [Elastic — Shape query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-shape-query): reference on spatial relations for Cartesian coordinate systems, distinct from geographic data.

**Remember:** `intersects` checks for shared points; `disjoint` checks for no shared points; `within` requires the document shape to lie inside the query shape; `contains` requires the document shape to enclose the query shape. Clearly identify D and Q before choosing a relation, use proper longitude/latitude order, validate GeoJSON structure, and evaluate the 2D limitations of spatial calculations in Elasticsearch.
