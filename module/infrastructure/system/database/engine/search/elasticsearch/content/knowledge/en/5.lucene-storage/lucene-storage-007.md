# BKD Trees for Numeric Fields and Spatial Data in Elasticsearch

When searching for products priced between 10 and 20 million VND or delivery points within a 3 km radius, Elasticsearch needs to quickly rule out the vast majority of non-matching documents. Scanning every document and comparing each value one by one would be slow. At the storage layer beneath Elasticsearch, **Apache Lucene** uses the **BKD tree (Block K-D Tree)** structure to index many numeric and spatial data types, supporting efficient range and region queries.

This lesson belongs to the **Lucene and Storage** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. The focus of this lesson is the **BKD tree for numeric fields and spatial data**: what it contains, how queries traverse it, and how it differs from inverted indices, `doc_values`, and shards in a cluster.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the space-partitioning idea of a k-d tree and how Lucene uses **leaf blocks** in a BKD tree.
2. Describe how numeric, date, `geo_point`, and `geo_shape` fields can be indexed for range/region filtering.
3. Interpret how queries use **cell min/max bounds** to prune or accept branches before inspecting individual values.
4. Distinguish **point index/BKD**, **inverted index**, **doc values**, and **`_source`**.
5. Execute `range`, `geo_bounding_box`, `geo_distance`, and `geo_shape` queries using Query DSL.
6. Recognize limitations around selectivity, dimensionality, multi-valued fields, coordinate precision, and segment merges.

## 2. What Problem Does a BKD Tree Solve?

Suppose there are millions of product documents with a `price_vnd` field:

```json
{
  "name": "Máy ảnh du lịch",
  "price_vnd": 12500000,
  "created_at": "2026-11-29T08:00:00Z",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
```

An application needs to answer two questions:

- **One-dimensional query:** `10000000 <= price_vnd < 15000000`.
- **Spatial query:** does `location` lie inside a coordinate bounding box or within a radius around a search point?

A **B-tree** in a relational database is typically associated with range queries over ordered keys. Lucene uses a different structure for *indexed points*: the **BKD tree**, suited for points in one or multiple dimensions—for instance, an integer is a one-dimensional point, and a latitude/longitude pair is a two-dimensional point. The tree partitions the value space so queries can skip large regions that do not intersect the condition.

BKD is a way of organizing **indexed values**, not a separate Elasticsearch index type that users create manually with a command. When mapping eligible field types, Lucene builds this structure under the hood.

## 3. From k-d Tree to Block K-D Tree

### 3.1. The Idea Behind a k-d Tree

A **k-d tree** (*k-dimensional tree*) is a structure that partitions space across multiple dimensions. Each level picks one dimension and a split boundary to separate points into smaller regions. For two-dimensional points, you can split by longitude at one level, by latitude at the next level, and continue subdividing space at deeper levels.

Illustrative two-axis geographic partitioning:

```text
                 Latitude (lat)
                      ^
         10.90        |       Region B
                      |  •       •
         10.82  ------+--------------  split line along lat
                      |  •       |
         10.75        |  •       |   •
                      +----------+------------> Longitude (lon)
                         106.70  106.80
                            split line along lon
```

This illustration shows **spatial partitioning**, not the exact internal byte layout of a Lucene file. For each region, min/max bounds along the dimensions can be tracked; those bounds allow pruning irrelevant branches.

### 3.2. The “Block” in BKD

BKD (*Block K-D Tree*) organizes data into a partitioning tree and **leaf blocks** holding multiple point values together with their corresponding document IDs, rather than placing a single point at every node. Leaf blocks are structured for efficient disk reads and compression; Lucene can apply techniques such as shared byte-prefix compression on encoded values.

At a conceptual level:

```text
                     Root: full value domain
                              |
                    split along one dimension
                         /        \
                  Left cell        Right cell
                   / \                / \
                ...   ...          ...   ...
                 |      |            |     |
                [leaf] [leaf]       [leaf][leaf]
                 |      |            |     |
              point   point        point  point
              values  values       values values
              + docIDs
```

Key takeaways:

- **The structure can be multi-dimensional**, yet that does not mean Lucene stores a single cluster-wide geographic tree.
- **Values in leaves are encoded** into byte sequences suited for per-dimension comparison and ordering.
- **BKD is built inside a Lucene segment**. Each shard copy has its own segments, so there is no global BKD tree spanning all primaries and replicas.
- Node splitting, block sizes, compression, and file formats are Lucene-version implementation details and may change; do not rely on assuming “each node contains exactly one point”.

### 3.3. One, Two, and Multiple Dimensions

| Field | Indexed Point (Conceptual Model) | Purpose |
|---|---|---|
| `price_vnd: long` | `[12500000]` — one-dimensional | Equality, greater/less-than, ranges |
| `created_at: date` | Numeric timestamp value — one-dimensional | Filtering by time ranges |
| `location: geo_point` | `[latitude, longitude]` — two-dimensional | Bounding boxes, distances, location filtering |
| `service_area: geo_shape` | Geometry decomposed into spatial components for indexing | Spatial relations with points, lines, polygons |

For `geo_shape` in modern Elasticsearch, geometries can be decomposed into a triangle mesh (*tessellation*) and encoded for BKD-based spatial indexing. Internal dimensionality and encoding details belong to the specific Lucene/Elasticsearch version; applications work at the `geo_shape` and geometric-relation level without supplying triangles manually.

## 4. Search Mechanism: Pruning Regions Before Checking Points

Suppose `price_vnd` is indexed with values from 100,000 to 50,000,000. A query asks for `[10,000,000, 15,000,000)`. Each cell in the tree has min/max bounds. A tree traversal (*visitor*) compares each cell's bounds against the query range:

| Case | Example Cell Bounds | Logical Behavior |
|---|---|---|
| **Outside** query | `[100000, 9000000]` | Skip entire branch without reading individual points |
| **Completely inside** query | `[11000000, 13000000]` | Can accept the cell's doc IDs per query execution rules |
| **Partially overlapping** query | `[13000000, 17000000]` | Recurse further; inspect individual values at the leaf block |

Conceptual **mental-model** pseudocode (not a fixed internal API):

```text
visit(cell, query):
    if cell does not intersect query:
        return                  # prune entire branch

    if cell is completely within query:
        collectMatchingDocIds(cell)
        return

    if cell is leaf:
        for each (packedPoint, docId) in cell:
            if pointWithinQuery(packedPoint, query):
                collect(docId)
        return

    visit(cell.left, query)
    visit(cell.right, query)
```

For two-dimensional data, intersection is checked across **all dimensions**. For example, a bounding-box query requires matching both the longitude range and the latitude range. If a cell's bounds fall completely outside the box along **even one dimension**, the entire cell can be skipped.

**Why is it fast?** When a query selects a narrow region and data distribution is favorable, many branches are pruned without decoding individual values. However, there is no guarantee that every range/geo query runs in `O(log N)`. Queries covering most of the dataset, skewed distributions, many duplicate values, or huge result sets to collect can still consume substantial resources.

### 4.1. What If One Document Has Multiple Point Values?

A numeric field can take an array, for example:

```json
{
  "discount_prices": [9900000, 11500000, 17000000]
}
```

The values are indexed as multiple points linked to **the same document ID**. A range query needs to match at least **one** qualifying value; the returned result is the document itself, not one row per point. This matters when interpreting filters on numeric arrays or coordinate lists. When attributes belong to separate objects and per-object correlation must be preserved, learn the `nested` type instead of assuming parallel arrays match element-wise.

## 5. Where Does BKD Sit in Lucene's Storage Layout?

Elasticsearch separates distribution and storage layers:

```text
Elasticsearch index
     |
     +-- Primary shard 0 ----- Lucene index (multiple segments)
     |                            |
     |                            +-- Segment A
     |                            |    +-- BKD point index: price_vnd, location...
     |                            |    +-- Inverted index: name, description...
     |                            |    +-- Doc values: price_vnd, category...
     |                            |    +-- Stored fields / _source
     |                            |
     |                            +-- Segment B (corresponding structures)
     |
     +-- Primary shard 1 ----- Lucene index (its own segments)
     |
     +-- Replica copies ----- Corresponding storage and index structures
```

**Shard routing** decides which shard group receives a document. **BKD trees** organize values *inside each Lucene segment* to accelerate queries. They solve two different problems; BKD does not replace shard routing or replication.

### 5.1. Comparing Structures

| Structure | Optimized For | Examples |
|---|---|---|
| **BKD / indexed points** | Filtering by numeric ranges, coordinate regions, supported geometric relations | `price_vnd >= 10000000`, `geo_bounding_box` |
| **Inverted index** | Looking up terms to find matching documents | `match` on `description`, `term` on `category` |
| **Doc values** | Column-oriented per-document value reads; sorting, aggregations, scripts on supported types | Sort `price_vnd`, `avg`, `terms` aggregation |
| **Stored fields / `_source`** | Returning document content or stored fields | Displaying name, price, location to applications |
| **Translog** | Logging operations for crash recovery | Recovering recent changes before commit |

The same numeric field can have **BKD for filtering**, **doc values for sorting/aggregations**, and its value inside **`_source` for retrieval**. These are not three separate Elasticsearch documents, but multiple representations serving different operations.

### 5.2. Segments, Refresh, and Merge

Lucene segments are largely **immutable** once written. New documents and changes land in new segments through the indexing/refresh lifecycle; updates mark old documents deleted under Lucene mechanics and place new versions into new data. Later, **segment merge** combines segments and rebuilds the corresponding point index structures for the merged segment.

Consequences:

- BKD is not one global tree mutated node-by-node in place on every write.
- A search on a shard may consult point indices across **multiple segments** and combine matching documents.
- Indexing rate, refresh frequency, and merges impact CPU, I/O, disk usage, and latency, without changing the core semantics of range queries.
- Replicas maintain their own Lucene structures for search; segment layouts across shard copies do not need to match byte-for-byte at all times for logical results to agree.

## 6. Numeric Data: Range Queries and Indexed Points

When mapping fields such as `integer`, `long`, `float`, or `double` with indexing enabled, Elasticsearch can use Lucene's point index for value/range queries. Date types like `date` can also be normalized into numeric timestamps for range comparisons.

Basic query:

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lt": 15000000
      }
    }
  }
}
```

Here `gte` means greater than or equal to, and `lt` means strictly less than. Conditions are evaluated according to **values parsed per the mapping**, not lexicographical string comparison like `"100" < "20"`.

### 6.1. Data Types and Precision

- For **integer VND amounts**, `long` is a straightforward choice when decimals are unneeded. If fixed decimals are needed, consider `scaled_float` with an explicit scaling factor, or store the smallest currency unit as an integer.
- For **float/double**, be mindful of floating-point representation; exact equality checks and range boundaries should reflect measurement and rounding rules.
- For **date**, check timezone parsing and formatting. For example, `2026-11-29T08:00:00Z` has a `Z` suffix denoting UTC; querying by “local day” requires adjusting boundaries to the desired timezone.
- For multi-valued fields, a range query matches if **at least one** value satisfies the condition. Two separate range clauses can be satisfied by two different elements unless the data model is designed carefully.

### 6.2. What Happens When `index: false`?

If `index` is disabled, the field lacks a standard point index. Some numeric/date types can still support queries via **doc values** when `doc_values` is enabled, though such queries can be substantially slower than using a BKD structure. This depends on mapping type and version; never assume an `index: false` field queries as fast as one backed by BKD.

Conversely, `doc_values: false` disables standard sorting/aggregations without necessarily disabling range filtering when `index: true`. This is why mappings must be designed around **how each field will be used**.

## 7. Spatial Data: `geo_point` and `geo_shape`

A coordinate has more dimensions than a price. Elasticsearch provides spatial field types so applications can express geographic relationships in Query DSL without managing BKD structures directly.

### 7.1. `geo_point`: One or More Locations

`geo_point` represents a geographic location using **latitude** and **longitude**. Several input formats exist:

```json
{
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
```

or the GeoJSON-like array form:

```json
{
  "location": [106.7009, 10.7769]
}
```

**Watch the order:** objects use explicit `lat`/`lon` keys, whereas array syntax in Elasticsearch expects **[lon, lat]**. Swapping the two produces wrong locations or out-of-bounds errors.

In spatial filtering, Lucene uses two-dimensional encoded data stored in point/BKD structures to rule out irrelevant regions. However, **distance on Earth is not simply Euclidean distance between two lat/lon numbers**. Elasticsearch accounts for geographic measurement and edge cases like the 180° meridian, high latitudes, and region boundaries.

### 7.2. `geo_shape`: Lines, Regions, and Polygons

`geo_shape` represents diverse geometries such as `point`, `linestring`, `polygon`, and `multipolygon`. For complex shapes, modern Elasticsearch can decompose shapes into triangles to index via BKD; at query time, it evaluates **geometric relationships** between indexed shapes and the query shape.

Common relations:

| Relation | Question |
|---|---|
| `intersects` | Does the indexed shape intersect the query shape? |
| `within` | Is the indexed shape contained inside the query shape? |
| `contains` | Does the indexed shape contain the query shape? |
| `disjoint` | Are the two shapes non-intersecting? |

Many people mistakenly assume `geo_shape` is handled solely by a bounding box. **A bounding box is a helpful mental model for the fast pruning step**, yet geometric queries also require exact rules for edges, point-in-polygon tests, intersections, and requested relations. Depending on the query and implementation, it can cost more than filtering a numeric range.

## 8. Creating a Practice Dataset

The examples use simulated stores with item prices, store coordinates, and delivery zones. Coordinates are strictly for technical illustration and do not represent real stores. You can run these in **Kibana Dev Tools** on a test Elasticsearch cluster. To start fresh, use the dedicated index `bkd_demo`; if an index with that name already exists, check first rather than overwriting unintended data.

### 8.1. Create the Index and Mapping

```http
PUT /bkd_demo
{
  "mappings": {
    "properties": {
      "shop_name": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "rating": { "type": "double" },
      "created_at": { "type": "date" },
      "location": { "type": "geo_point" },
      "delivery_area": { "type": "geo_shape" }
    }
  }
}
```

**Explanation:** `price_vnd` serves price range queries, `created_at` serves time ranges, `location` serves nearby or bounding-box searches, and `delivery_area` serves geometric relations between a delivery zone and a queried shape. `shop_name` is `keyword` for identification/display without needing full-text search in this lesson.

### 8.2. Add Sample Documents

```http
PUT /bkd_demo/_doc/shop-1
{
  "shop_name": "Cua-hang-A",
  "price_vnd": 12500000,
  "rating": 4.6,
  "created_at": "2026-11-20T08:00:00Z",
  "location": { "lat": 10.7769, "lon": 106.7009 },
  "delivery_area": {
    "type": "polygon",
    "coordinates": [[
      [106.65, 10.73],
      [106.75, 10.73],
      [106.75, 10.83],
      [106.65, 10.83],
      [106.65, 10.73]
    ]]
  }
}

PUT /bkd_demo/_doc/shop-2
{
  "shop_name": "Cua-hang-B",
  "price_vnd": 19500000,
  "rating": 4.8,
  "created_at": "2026-11-25T08:00:00Z",
  "location": { "lat": 10.7840, "lon": 106.7130 }
}

POST /bkd_demo/_refresh
```

Calling `_refresh` makes the new documents immediately searchable for the examples; production applications must weigh refresh's impact on throughput. Assuming both PUTs succeed and refresh completes, we have two documents to observe queries against.

## 9. Practicing Queries on Numeric Data

### 9.1. Filtering by Price Range

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lt": 15000000
      }
    }
  }
}
```

Expected result from the sample data: only `shop-1` at 12,500,000 VND falls in `[10,000,000, 15,000,000)`. `shop-2` at 19,500,000 does not match. Internally, the range query can use point/BKD structures to prune out-of-range cells and return matching documents.

### 9.2. Filtering by Date

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-11-24T00:00:00Z",
        "lt": "2026-12-01T00:00:00Z"
      }
    }
  }
}
```

Expected result: `shop-2` dated Nov 25, 2026. The upper bound uses `lt` at the start of Dec 1 to avoid manually computing “the last second of the month”; when switching to local dates, adjust the timezone/range accordingly.

### 9.3. Filtering by Both Price and Date

```http
GET /bkd_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "range": { "price_vnd": { "lte": 20000000 } } },
        { "range": { "created_at": { "gte": "2026-11-21T00:00:00Z" } } }
      ]
    }
  }
}
```

`bool.filter` fits boolean conditions that do not need relevance scoring. The engine can use the appropriate point structures for each clause and intersect matching document sets according to its query execution strategy. Do not assert Elasticsearch always scans one field's BKD before the other, as the optimizer can change execution plans based on data volume and version.

## 10. Practicing Spatial Queries

### 10.1. `geo_bounding_box`: Finding Points Inside a Coordinate Rectangle

```http
GET /bkd_demo/_search
{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 10.81,
          "lon": 106.68
        },
        "bottom_right": {
          "lat": 10.75,
          "lon": 106.72
        }
      }
    }
  }
}
```

With the two sample points, both `shop-1` and `shop-2` fall inside the bounding box. BKD can immediately prune cells whose lat/lon ranges do not overlap the box, then inspect partially overlapping cells.

Bounding boxes are great for map viewports, but are not equivalent to physical radius searches or exact arbitrary polygons.

### 10.2. `geo_distance`: Finding Locations Within a Radius

```http
GET /bkd_demo/_search
{
  "query": {
    "geo_distance": {
      "distance": "3km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  }
}
```

This query finds locations within 3 km of the reference point. BKD helps prune irrelevant regions; the **geographic distance condition** is still evaluated according to `geo_distance` semantics. Do not take raw differences of lat/lon and compare against 3, because those axes are in angular degrees, not kilometers.

Do not confuse **filtering by radius** with **sorting by nearest**. The `geo_distance` query selects matching documents; to sort nearest-first, add a `_geo_distance` sort. Computing distance sorting normally uses per-document stored values (doc values), meaning “BKD does not automatically emit results ordered by nearest distance”.

### 10.3. `geo_shape`: Checking Whether a Delivery Zone Contains a Point

```http
GET /bkd_demo/_search
{
  "query": {
    "geo_shape": {
      "delivery_area": {
        "shape": {
          "type": "point",
          "coordinates": [106.7009, 10.7769]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Meaning: find documents whose `delivery_area` **intersects the queried point**. With `shop-1`'s polygon, the reference point lies inside the polygon, so `shop-1` matches. `shop-2` lacks a `delivery_area` field, so it does not match.

In GeoJSON, coordinates are **[longitude, latitude]**, and polygons have **closed** rings (first point equals last point). Polygon boundaries, holes, and complex geometric relations follow `geo_shape` rules. For large polygons or shapes with many vertices, indexing and query costs can be higher than with `geo_point`.

## 11. How Does BKD Differ from Sorting and Aggregations?

A product search pipeline might combine:

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lte": 20000000
      }
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ],
  "aggs": {
    "average_price": {
      "avg": {
        "field": "price_vnd"
      }
    }
  }
}
```

Conceptually:

1. **Range filter:** can use the BKD/point index to identify documents matching the price range.
2. **Sort by price:** typically uses doc values and related optimization strategies to read per-document values and order them.
3. **Average aggregation:** reads values of matching documents using the appropriate mechanism (usually doc values) and computes the metric.
4. **Return `_source`:** reads JSON content or stored fields to display results.

Internal steps are optimized and executed via Elasticsearch's collectors and query planner, so this is a conceptual model explaining each structure's role, **not a guarantee of internal call order**.

Crucial point: **BKD is not a universal silver bullet** replacing the inverted index, doc values, or vector indices. Full-text search relies heavily on the inverted index and BM25; nearest-neighbor vector search can use specialized structures such as HNSW. Multiple query types can combine within a single request while using distinct underlying engines.

## 12. Performance, Limitations, and Cases Requiring Attention

| Scenario | Typical Impact or Misconception | Recommended Handling |
|---|---|---|
| Range matches nearly all documents | BKD cannot prune many branches; collecting hits remains costly | Measure selectivity, combine useful filters, review actual query needs |
| Many nearly identical values | Tree still works, but pruning efficiency depends on distribution | Benchmark on real data; avoid promising fixed complexity |
| An array field has multiple points | One document may appear multiple times at the point level yet be collected as one hit | Understand **any matching value** semantics; consider `nested` for correlated objects |
| Mixing up `geo_point` and `geo_shape` | Points and geometries query differently; complex shapes cost more | Choose the right mapping for the problem |
| `geo_distance` over a huge radius | Large radius increases candidate count and distance checks | Narrow conditions, limit result size, review sorting and caching |
| Many small segments | Search may have to traverse many separate point indices | Tune indexing/refresh strategy properly; watch merges |
| `index: false` on numeric field | Some queries may still run via doc values, but slowly | Keep indexing enabled when filtering frequently |
| Sorting by price or distance across huge hit sets | Sort cost differs from matching alone | Bound page size, avoid deep pagination, inspect profiler |
| Complex polygons with many vertices | High tessellation, storage, and query overhead | Simplify geometries validly where business allows and measure empirically |
| Swapped `lat/lon` or out-of-range coordinates | Wrong results or mapping/query errors | Validate coordinate order, format, and domain at ingestion |
| Upgrading Lucene/Elasticsearch | BKD internals and optimizer can change | Re-evaluate mappings and queries against your running version |

### 12.1. Using `profile` to Observe Query Execution

Elasticsearch provides a profiling API showing how a query executes and time spent per component, useful when studying filtering strategies:

```http
GET /bkd_demo/_search
{
  "profile": true,
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lte": 15000000
      }
    }
  }
}
```

In the profile output, you may see query/wrapper classes such as point range or index-or-doc-values depending on version and execution plan. Displayed class names **are not stable APIs** to hardcode into applications. Profiling adds overhead, so timings do not exactly match production latency. For accurate analysis, benchmark on representative data and examine shard/segment counts, filter selectivity, result sizes, and machine resources.

### 12.2. Inspecting the Mapping Before Optimizing

```http
GET /bkd_demo/_mapping

GET /bkd_demo/_field_caps?fields=price_vnd,created_at,location,delivery_area
```

`_mapping` shows field types and `index`/`doc_values` parameters. `_field_caps` reports search/aggregation capabilities supported at the API level; it does not directly dump BKD node diagrams. Different mappings and datasets can lead to very different query plans.

## 13. Common Misconceptions

**Misconception 1 — “A BKD tree stores all documents across the cluster.”** BKD is a point-index structure at the Lucene segment layer, whereas shards and replicas belong to Elasticsearch's distributed architecture.

**Misconception 2 — “BKD contains the raw JSON document.”** BKD stores encoded point values and document ID info needed for lookup; content returned to clients comes from storage structures such as `_source`.

**Misconception 3 — “BKD can replace every inverted index.”** BKD handles dimensional point data; searching words/phrases in `text` still relies mainly on analyzers and the inverted index.

**Misconception 4 — “Having BKD alone makes sorting and aggregations fast.”** Sorting and aggregations rely heavily on doc values. Speed also depends on matching document count and collector execution.

**Misconception 5 — “Every geo query is just comparing two numeric intervals.”** Bounding boxes resemble two-dimensional ranges; radius searches and polygon relations require geographic/geometric semantics.

**Misconception 6 — “More dimensions always means faster.”** As dimensionality grows, region pruning can degrade; many matching values and complex shapes still demand significant work. Pick the right data types and queries instead of maximizing dimensions.

**Misconception 7 — “All values in a numeric array must fall inside the range to match.”** With standard multi-valued indexing, usually only one value needs to satisfy the range. Expressing “all values satisfy” requires different logic or data modeling.

**Misconception 8 — “Refresh mutates one large BKD tree in place.”** Lucene primarily writes new segments and merges segments; BKD is organized per segment, so avoid assuming node-by-node in-place updates across an entire shard.

## 14. Practice Exercises

### Exercise 1 — Trace Branch Pruning

Suppose three leaf cells have price intervals `[1, 8]`, `[9, 15]`, and `[16, 25]` (in millions). A query asks for `[10, 20]`. Determine which cell is completely pruned and which cells partially overlap and require inspecting actual values.

**Expected Result:** the first cell is pruned; the second and third partially overlap. Explain how “filtering at the cell level” differs from “checking every document”.

### Exercise 2 — Compare Numeric vs. Keyword Fields

Create a sample index and run `range` on a `long` `price_vnd` field. Try an equivalent pattern using a `keyword` field (in a separate test index you create yourself) and explain why string comparison should not be used for monetary values. Focus on field-type semantics and suitable index structures.

**Expected Result:** recognize that `long` handles numeric comparison, whereas `keyword` is designed for string terms whose lexicographical order differs from numeric order.

### Exercise 3 — Range Filtering and Analytics

Run `range` on `price_vnd`, then add `sort` and an `avg` aggregation. Identify which data structures support lookup, sorting, and aggregation.

**Expected Result:** distinguish BKD from doc values and `_source`.

### Exercise 4 — Compare Bounding Box and Distance

Using `shop-1` and `shop-2`, run `geo_bounding_box` and `geo_distance`. Vary the box dimensions and radius and observe hit counts. Explain why a coordinate box is not an exact circular radius.

**Expected Result:** understand multi-dimensional filtering and the difference between geometric containment and geographic distance.

### Exercise 5 — Check Delivery Zones

Use `geo_shape` with a point inside `shop-1`'s `delivery_area`, then choose a point outside the polygon. Compare using `relation: intersects`. Explain why a polygon must be indexed differently from a single point.

**Expected Result:** grasp geometric relation concepts and the cost of complex shapes.

### Exercise 6 — Read Profile Output

Run the same range query with `profile: true` on the small dataset, then on a larger test dataset if available. Observe query structure, shard execution, and timing; avoid inferring production performance from two sample documents.

**Expected Result:** learn how to gather optimization evidence and distinguish the BKD model from actual runtime latency.

## 15. Self-Check Questions

1. How does a BKD tree relate to a k-d tree, and why does it use leaf blocks?
2. How does a 1D point in a `long` field differ from a 2D point in `geo_point`?
3. When can a branch of a BKD tree be skipped completely?
4. Is BKD organized cluster-wide, per shard, or per Lucene segment?
5. Why can a numeric field need both a point index and doc values?
6. Can `geo_bounding_box` alone accurately replace `geo_distance`?
7. How does the problem `geo_shape` solves differ from `geo_point`?
8. Why can an array of numbers make a document match a range even when the remaining elements fall outside?
9. When a numeric field sets `index: false` while keeping `doc_values`, what can happen to queries?
10. Why can a search on a shard with many segments traverse multiple BKD indices?
11. Why can a range query covering nearly the entire index still be expensive?
12. When optimizing, in what order would you inspect the mapping, profile output, and data distribution?

## 16. Connections to Upcoming Topics

BKD is a core part of **Lucene storage** for points and geometry. From here you can explore the **inverted index** for full-text search, **doc values** for sorting/aggregations, **segment merge** and **refresh** for data lifecycle, **shards/replicas** for distribution, and **vector search** for similarity search. Each structure has its own job when executing a composite Query DSL request.

When developing Java or Spring Data Elasticsearch applications, your code typically just emits `range`, `geo_distance`, or `geo_shape` clauses. Understanding BKD helps you choose proper mappings, evaluate why selective filters perform well, and recognize when to inspect doc values, geometric complexity, segment counts, or query design instead of assuming “Elasticsearch has an index, so every query is fast”.
