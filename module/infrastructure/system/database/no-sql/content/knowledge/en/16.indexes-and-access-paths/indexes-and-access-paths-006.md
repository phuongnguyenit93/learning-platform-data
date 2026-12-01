# Spatial and Vector Indexes and Their Appropriate Scope

## 1. Why Do NoSQL Systems Need Specialized Indexes?

Earlier in the **Indexes and Access Paths** chapter, we saw that an index is useful when it helps a database locate the right set of records without scanning the entire dataset. For standard predicates, a key-based or attribute index supports:

- Finding documents where `productId = "P100"`.
- Fetching orders for `customerId = "U42"`.
- Filtering events within a `createdAt` range.
- Sorting by `price` or `updatedAt`.

However, not every query is an equality, greater-than, or less-than comparison on a single scalar field.

Consider two requirements:

1. **Spatial:** "Find pickup points within a 3 km radius of the user's location, prioritizing the closest ones."
2. **Semantic:** "Find products whose descriptions are semantically close to *comfortable headphones for long wear with good noise isolation* even if they do not contain those exact words."

The first requirement demands understanding **coordinates, distance, and geometry**. The second demands understanding **distance in a high-dimensional vector space**. A standard B-tree or plain text index usually cannot serve either efficiently.

Two specialized index families address these:

- **Spatial/geospatial indexes:** search by points, lines, regions, polygons, and spatial relationships.
- **Vector similarity indexes:** find nearby vectors under a similarity or distance metric, typically via approximate nearest neighbor (ANN) algorithms.

They expand the access patterns NoSQL can serve, yet they also have boundaries. **The right index type does not replace data validation, access control, transaction state checks, or business rules.**

### 1.1. Illustrative Model

A delivery platform stores:

~~~text
(:Store / Store document)
    storeId
    name
    location       -> coordinates
    description    -> store description
    category
    isOpen
    tenantId

                    +------------------+
                    | Source Database  |
                    | Store / Catalog  |
                    +---------+--------+
                              |
               +--------------+--------------+
               |                             |
               v                             v
        Spatial index                  Vector index
         location                      embedding(description)
               |                             |
               v                             v
      "Stores within 3 km"        "Stores selling similar goods"
               |                             |
               +-------------+---------------+
                             |
                   Filter permissions/status
                             |
                       Rank results
~~~

If a user asks "Within 3 km, find stores serving vegan food suitable for young children," the application may need to **combine** spatial, keyword/metadata, and vector indexes. That is a hybrid query, not a problem a single index type always solves well alone.

## 2. How Do Specialized Indexes Differ From Attribute Indexes?

A traditional index on `storeId` answers:

> "Where is the entity with this exact ID?"

An index on `createdAt` answers:

> "Where are the records falling inside this time range?"

A spatial index answers:

> "Which geometries lie inside/intersect this region or are near these coordinates?"

A vector index answers:

> "Which vectors are closest to the query vector under the chosen metric?"

| Aspect | Regular attribute index | Spatial index | Vector index |
|---|---|---|---|
| Primary data | IDs, numbers, dates, strings | Point, LineString, Polygon, GeoJSON, etc. | Fixed-dimension numeric arrays |
| Query operations | Equality, range, prefix, sort | Within, intersects, near, distance | Top-k nearest, similarity threshold |
| Coordinate dimensionality | Typically 1 or a few fields | Typically 2D/3D or geographic geometry | Tens to thousands of dimensions |
| Use cases | Account lookup, status filtering | Finding places, coverage zones, geofences | Semantic search, image similarity |
| Notable costs | Selectivity, read/write | Geometry math and cell coverage | RAM, build time, recall/latency |
| Match guarantees | Can filter exactly | May need exact geometry refinement after candidate retrieval | ANN usually approximates top-k |
| Limitations | Does not understand geometry or semantics | Does not understand text meaning | Does not inherently know business constraints |

One NoSQL system may integrate all three index families. Another may support only a subset or require a separate search service. **Never infer query capabilities solely from the label "NoSQL."**

## 3. Spatial Data: Points, Lines, and Regions

### 3.1. Point

A point represents a location:

~~~json
{
  "storeId": "S100",
  "location": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
~~~

In GeoJSON, coordinate order is:

```text
[longitude, latitude]
```

**Never swap this to [latitude, longitude].** That is a very common bug because mapping UIs or other APIs often pass latitude first.

In standard geographic latitude–longitude systems:

- Longitude ranges from −180° to 180°.
- Latitude ranges from −90° to 90°.
- Values must be validated against data-system rules and real-world locations.

The pair `[106.7009, 10.7769]` illustrates a location in Ho Chi Minh City. These numbers are solely for query examples and do not represent a real store.

### 3.2. LineString

A line represents a route, road segment, trajectory, or boundary:

~~~json
{
  "type": "LineString",
  "coordinates": [
    [106.7009, 10.7769],
    [106.7032, 10.7791],
    [106.7061, 10.7810]
  ]
}
~~~

A query might ask whether a delivery route **intersects a restricted zone**. Distinguish between **straight segments connecting coordinates** and actual travel along a road network. A spatial index does not automatically know about one-way streets, overpasses, weight limits, or travel times.

### 3.3. Polygon and MultiPolygon

A service area can be represented as a polygon:

~~~json
{
  "type": "Polygon",
  "coordinates": [
    [
      [106.6900, 10.7700],
      [106.7100, 10.7700],
      [106.7100, 10.7900],
      [106.6900, 10.7900],
      [106.6900, 10.7700]
    ]
  ]
}
~~~

In GeoJSON, the outer ring is a **closed** coordinate array: the final point equals the first point. Ring winding order, holes, and geometry validity must follow the specification and engine rules.

A `MultiPolygon` fits when a zone comprises multiple disconnected areas—for instance, a provider operating only in several non-adjacent districts.

### 3.4. Different Spatial Relationships

| Relationship | Business question |
|---|---|
| Within/contains | Does the pickup point lie inside the service area? |
| Intersects | Does a delivery route pass through a restricted zone? |
| Near/within distance | Which points are at most 3 km from the user? |
| Nearest neighbor | What are the 10 closest stores to the current location? |
| Bounding box | Which objects fall inside the map viewport? |
| Overlaps | Do two regions partially intersect? |
| Touches | Do two regions share a boundary geometrically? |

Not every database supports all spatial relationships or geometric expressions with equal accuracy. Some systems primarily optimize **points and distances**, whereas complex polygon queries may require more specialized geospatial tooling.

## 4. Coordinate Reference Systems and Units Are Part of Correctness

### 4.1. Geographic Coordinates Differ From Planar Coordinates

Longitude and latitude are angular coordinates on an Earth model. One degree of longitude does not correspond to a fixed number of meters across all latitudes.

If you compute:

\[
d = \sqrt{(\Delta longitude)^2 + (\Delta latitude)^2}
\]

then `d` is in **degrees**, not meters. This formula does not provide accurate geographic distance for a 3 km radius requirement.

Some engines offer a **geography** type computing distances on a spherical/ellipsoidal surface, some use planar **geometry** in a specified coordinate system, and some provide specialized operators for GeoJSON on a sphere.

### 4.2. WGS84 and CRS

Common GPS data uses the WGS84 reference system. Coordinate systems can be identified by a CRS/SRID depending on the product.

When indexing spatial data, confirm:

- Does the field store longitude/latitude or planar coordinates?
- Which CRS does the engine assume by default?
- Is the radius unit meters, kilometers, degrees, or CRS units?
- Is a CRS transformation needed before writing or querying?
- Is altitude present, and does the engine use that dimension?

A point in Vietnam with `longitude=106` and `latitude=10` that gets swapped points to a completely different part of the globe. A spatial index cannot automatically tell that the writer reversed the order.

### 4.3. Distance on the Earth's Surface

For geographic distance on a sphere, the Haversine formula is a common approximation:

\[
a = \sin^2\left(\frac{\Delta\varphi}{2}\right)
+ \cos(\varphi_1)\cos(\varphi_2)
\sin^2\left(\frac{\Delta\lambda}{2}\right)
\]

\[
d = 2R\arcsin(\sqrt{a})
\]

Here `\varphi` is latitude in radians, `\lambda` is longitude in radians, and `R` is the chosen Earth radius. The formula assumes a spherical model; higher-precision ellipsoidal/geodetic calculations may require specialized libraries.

In applications, prefer spatial operators with **the right CRS, the right units, and the engine's native math** rather than converting degrees to meters using an arbitrary constant.

### 4.4. Straight-Line Distance Differs From Travel Time

Spatial indexes typically support geographic or geometric distance, not necessarily **road-network distance**.

For example:

- Two points are 700 m apart as the crow flies.
- Yet a river or restricted road lies between them.
- Driving distance may be 5 km.

For "closest store by delivery time," a pipeline might be:

1. Spatial index finds 50 nearby candidates by straight-line distance.
2. A routing service computes real travel time/distance for those candidates.
3. Rank by travel time and business rules.

Never label coordinate-based `$near` results as "the fastest route."

## 5. How Do Spatial Indexes Organize Space?

A B-tree on `longitude` alone filters a longitude interval, yet a two-dimensional region must also constrain latitude. With complex polygons, predicates become even harder.

Spatial indexes use structures capable of narrowing search regions geometrically.

### 5.1. R-Trees and Variants

An R-tree groups geometries into **minimum bounding rectangles (MBRs)** or bounding boxes to quickly identify regions that might intersect.

~~~text
                  Full space
                      |
         +------------+-------------+
         |                          |
    Bounding box A             Bounding box B
         |                          |
    +----+----+                +----+----+
    |         |                |         |
  Shape 1   Shape 2          Shape 3   Shape 4
~~~

When querying a small region, the engine only descends into branches whose bounding boxes can intersect that region.

**Bounding boxes filter candidates; they do not prove true intersection.** A U-shaped polygon has a bounding box containing many empty-space points; exact geometric checks against the original geometry are still required.

R-trees are an important conceptual family. Not every NoSQL geospatial index uses an R-tree internally.

### 5.2. Quadtrees

A quadtree recursively subdivides 2D space into four quadrants at each level:

~~~text
+---------+---------+
|   NW    |   NE    |
|         |         |
+---------+---------+
|   SW    |   SE    |
|         |         |
+---------+---------+
~~~

Cells holding dense data can be subdivided further. This partitioning suits many spatial problems, while requiring handling for:

- Objects crossing cell boundaries.
- Uneven data density.
- Cells that are too coarse or too fine.
- Queries spanning multiple cells.

### 5.3. Geohash and Cell-Based Indexes

Geohash encodes a location into a code representing a geographic cell at a chosen precision. Nearby points often share a common code prefix.

~~~text
Coordinates (lon, lat)
       |
       v
  cell/geohash
       |
       v
Select cells intersecting the query region
       |
       v
Fetch candidates inside those cells
       |
       v
Verify exact distance/geometry
~~~

Geohash is a useful technique for partitioning and lookup, yet **you must never inspect only the single geohash prefix of the center point and assume it captures all nearby points**. Two points inches apart can sit in different cells across a cell boundary.

A radius query must include all covering/neighboring cells and run exact distance checks when needed.

### 5.4. S2, H3, and Global Cell Systems

Systems that tessellate Earth's surface into cells—such as **S2** or **H3**—can be used to build spatial indexes, aggregate cell statistics, or identify neighboring regions.

Do not equate:

- "The system uses S2/H3 to assign cell IDs";
- "The database has a native spatial index";
- "Point-in-polygon queries have been verified exactly."

Cells usually produce a **candidate set / coarse covering**. When polygon edges or exact boundary distances matter, handle boundary tolerances and run a refinement step per engine/algorithm.

### 5.5. Tree-Based Structures and Modern Engines

Some search engines optimize coordinate indexing using structures such as BKD trees or specialized multi-dimensional organizations. Others use variants of trees, hashing, or cell indexing.

Application designers do not necessarily need to know every internal byte layout, but must know **which operators the index supports**, accuracy guarantees, geometry limits, and how it affects query plans.

## 6. Spatial Queries Typically Filter Candidates Then Refine Exactly

A general strategy:

~~~text
Requirement: points within a 3 km radius
                |
                v
      Index selects relevant regions/cells
                |
                v
        Candidate locations
                |
                v
    Compute distance in exact units/CRS
                |
                v
       distance <= 3,000 m
                |
                v
      Filter tenant, permissions, status
                |
                v
       Sort and return results
~~~

The candidate step can produce **false positives**: points inside a bounding box yet outside the true radius. When exact radius enforcement is required, the exact geometry step filters them out.

A naive cell-based implementation can also produce **false negatives** if it omits adjacent cells. In that case, refinement cannot rescue an object dropped from the candidate set at the start.

### 6.1. Bounding Box First, Distance Second

Suppose the goal is finding points within 3 km of the user. A query can use an approximate bounding box to constrain candidates and then apply exact geographic distance filtering.

This is usually much faster than computing distances to every point in the database, especially at high point counts.

However, if the engine already provides `near` or `geoWithin` operators backed by a good spatial index, do not hand-roll an inaccurate bounding box assuming it will be faster. Inspect the query plan.

### 6.2. Polygons With Holes and Multi-Part Regions

For example, a delivery zone may have an unserviced exclusion area in the middle. A bounding box covers the restricted hole too. If the application only checks the bounding box and ignores the true polygon/holes, the system will accept out-of-bounds orders.

Spatial conditions are **business constraints**, so enforce proper geometric checks rather than relying solely on coarse filters.

## 7. MongoDB: `2dsphere` Indexes and Geographic Queries

MongoDB offers geospatial index types such as **`2dsphere`** and **`2d`**. For geographic coordinates formatted as GeoJSON, `2dsphere` is the standard choice.

### 7.1. Storing GeoJSON Points

```javascript
db.stores.insertMany([
  {
    storeId: "S100",
    tenantId: "T1",
    name: "Pickup Point A",
    status: "ACTIVE",
    location: {
      type: "Point",
      coordinates: [106.7009, 10.7769]
    }
  },
  {
    storeId: "S101",
    tenantId: "T1",
    name: "Pickup Point B",
    status: "ACTIVE",
    location: {
      type: "Point",
      coordinates: [106.7051, 10.7815]
    }
  }
]);
```

The `location` field contains GeoJSON `type` and `coordinates`. The order is **[longitude, latitude]**, not [latitude, longitude].

### 7.2. Creating a `2dsphere` Index

```javascript
db.stores.createIndex(
  { location: "2dsphere" },
  { name: "store_location_2dsphere" }
);
```

This index supports spatial queries per MongoDB capabilities. When combining queries with `tenantId`/`status`, evaluate additional indexing and filtering strategies rather than assuming a standalone spatial index automatically optimizes all predicates.

### 7.3. Finding Closest Points Within a Radius

```javascript
const userLocation = {
  type: "Point",
  coordinates: [106.7000, 10.7770]
};

db.stores.find({
  tenantId: "T1",
  status: "ACTIVE",
  location: {
    $near: {
      $geometry: userLocation,
      $maxDistance: 3000
    }
  }
}).limit(20);
```

In the context of `2dsphere` with GeoJSON points, `$maxDistance` is interpreted in **meters**. `$near` searches by distance and returns results ordered nearest-first, though performance and query plans should be observed on real data.

Note: match the index and data format to the operator. Never assume a number like `3000` means meters across every geospatial query type in every engine.

### 7.4. Finding Points Inside a Polygon

```javascript
const serviceArea = {
  type: "Polygon",
  coordinates: [[
    [106.6900, 10.7700],
    [106.7100, 10.7700],
    [106.7100, 10.7900],
    [106.6900, 10.7900],
    [106.6900, 10.7700]
  ]]
};

db.stores.find({
  tenantId: "T1",
  location: {
    $geoWithin: {
      $geometry: serviceArea
    }
  }
});
```

This query finds store locations inside the specified area. For large geometries, polygons crossing the 180° meridian, or complex multi-ring shapes, understand MongoDB and GeoJSON geometry handling rules before using them in critical workflows.

### 7.5. `$geoNear` and Aggregation

MongoDB also provides the `$geoNear` aggregation stage when you need distance computed and carried into a pipeline. Illustrative example:

```javascript
db.stores.aggregate([
  {
    $geoNear: {
      near: {
        type: "Point",
        coordinates: [106.7000, 10.7770]
      },
      distanceField: "distanceMeters",
      maxDistance: 3000,
      spherical: true,
      query: {
        tenantId: "T1",
        status: "ACTIVE"
      }
    }
  },
  { $limit: 20 },
  { $project: {
      _id: 0,
      storeId: 1,
      name: 1,
      distanceMeters: 1
  }}
]);
```

Using `$geoNear` imposes requirements on pipeline stage position and indexes, which vary by version. Check exact syntax for your target environment; the goal here is illustrating **distance query + metadata filter + projected distance**.

### 7.6. `2d` and `2dsphere` Are Not Interchangeable

`2d` serves planar/legacy coordinate queries per MongoDB capabilities; `2dsphere` processes geographic data with spherical semantics and GeoJSON. Do not pick `2d` merely because coordinates have two numbers when the business problem requires geographic distance on Earth.

### 7.7. Verifying Index Usage

Queries can be inspected with `explain()`:

```javascript
db.stores.find({
  location: {
    $near: {
      $geometry: {
        type: "Point",
        coordinates: [106.7000, 10.7770]
      },
      $maxDistance: 3000
    }
  }
}).explain("executionStats");
```

Signals to inspect: which geospatial index the plan uses, candidates examined, documents returned, execution time, and resource usage. Specific stage names can vary across versions.

## 8. Redis GEO: Finding Nearby Locations via Geospatial Keys

Redis provides geospatial commands built on a sorted set with appropriate location encoding. It fits fast proximity queries on simple point sets, such as pickup points or active vehicles.

### 8.1. Writing Locations

```redis
GEOADD stores:active 106.7009 10.7769 S100
GEOADD stores:active 106.7051 10.7815 S101
GEOADD stores:active 106.7120 10.7750 S102
```

Here Redis takes **longitude then latitude**.

### 8.2. Radius Query

```redis
GEOSEARCH stores:active
  FROMLONLAT 106.7000 10.7770
  BYRADIUS 3 km
  ASC
  COUNT 20
  WITHDIST
```

This is formatted across lines for readability; in Redis CLI, it can be sent as a single command. `GEOSEARCH` finds members near the location using the specified unit and ordering.

Redis GEO works well for fast point queries on managed sets, yet does not natively handle:

- Complex polygon relationships;
- Regions with holes;
- Multi-tenant rules;
- Transactional status;
- Guarantees that location data is still fresh.

The application must manage **key membership**, remove inactive members, and filter additional metadata unless encoded into key organization.

### 8.3. Moving Locations Have Lifecycles

When vehicle coordinates update every few seconds:

- `GEOADD` updates a member's coordinates;
- Stale vehicles that stopped reporting must be handled;
- Separate `lastSeenAt` tracking and TTL/cleanup may be needed;
- A geospatial query alone does not prove a vehicle is currently active;
- When dispatching an order, verify live status and location against the authoritative source.

A nearby coordinate that is 15 minutes stale may be unusable for dispatch.

## 9. Spatial Capabilities in Other Search, Document, and Graph Databases

### 9.1. Elasticsearch/OpenSearch

Documents can include a `geo_point` field for distance queries, bounding boxes, and geo sorting; complex geometries can use `geo_shape` per version capabilities.

Conceptual Elasticsearch mapping example:

```json
{
  "mappings": {
    "properties": {
      "storeId": {"type": "keyword"},
      "tenantId": {"type": "keyword"},
      "status": {"type": "keyword"},
      "location": {"type": "geo_point"}
    }
  }
}
```

With `geo_point`, a `geo_distance` query finds points within a radius:

```json
{
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "T1"}},
        {"term": {"status": "ACTIVE"}},
        {
          "geo_distance": {
            "distance": "3km",
            "location": {
              "lat": 10.7770,
              "lon": 106.7000
            }
          }
        }
      ]
    }
  }
}
```

**Note:** the object in the Elasticsearch example uses explicit `lat` and `lon` keys so array order is unambiguous; in GeoJSON, array order is `[lon, lat]`. Each API defines its own coordinate format.

### 9.2. Neo4j

The Neo4j property graph can store `point` values and use point indexes/distance predicates for applicable queries. Store node example:

```cypher
CREATE (:Store {
  storeId: "S100",
  location: point({
    latitude: 10.7769,
    longitude: 106.7009
  })
});
```

Point index example:

```cypher
CREATE POINT INDEX store_location_idx IF NOT EXISTS
FOR (s:Store)
ON (s.location);
```

A graph database is also helpful when, after locating nodes by proximity, you must traverse **entity relationships** such as which chain owns a store or which warehouse supplies a branch. However, a point index does not make traversing millions of edges cheap automatically; inspect fan-out and query plans.

### 9.3. Azure Cosmos DB for NoSQL

Cosmos DB provides GeoJSON spatial indexing and query functions in supporting configurations. When adopting it, verify the spatial index policy, geometry formatting, distance function units, and RU consumption of queries.

Never assume it behaves identically to MongoDB `2dsphere` or Elasticsearch `geo_point` simply because all accept GeoJSON.

### 9.4. When Should You Use a Dedicated GIS System?

If the system requires:

- Complex topology;
- Overlay operations on very large polygons;
- Raster or road-network analysis;
- Extensive coordinate reference transformations;
- Specialized geodetic precision;
- Geometric operators unsupported by your current NoSQL engine;

then a dedicated GIS/spatial engine or a database with strong GIS extensions may be more appropriate. Having enough spatial support in NoSQL for proximity searches does not make it a full GIS platform.

## 10. What Is a Vector Index?

A vector is an array of numbers:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_d)
\]

In semantic search, vectors are usually produced by an **embedding model** over text, images, audio, or other data.

Illustrative example:

~~~text
"Noise-canceling documentation"  ──embedding model──> [0.12, -0.08, 0.31, ...]
"Sound-isolating headphones"     ──embedding model──> [0.11, -0.05, 0.29, ...]
"Shipping rate sheet"            ──embedding model──> [-0.41, 0.27, 0.03, ...]
~~~

These are fabricated numbers, not real embeddings from a model. In production systems, vectors may have 128, 384, 768, 1,536, or other dimensions depending on the model.

The goal of **vector similarity search** is finding the vectors closest to a query vector under a defined metric.

### 10.1. Which Products Need Vector Search?

- Semantic document search.
- Finding visually similar images.
- Finding similar products from descriptions or photos.
- Content recommendations from user and item embeddings.
- Retrieval for Q&A / RAG systems.
- Clustering or finding similar items.
- Locating records that are "close" in learned ML feature space.

However, vectors do not automatically prove:

- Two people share the same identity;
- A product is in stock;
- A user has permission to view a document;
- An answer is factually true;
- Two documents do not infringe copyright;
- A document contains an exact keyword.

A vector index provides **similarity candidates**, not authentication or business validation.

## 11. From Source Data to Embeddings and Vector Indexes

A typical pipeline:

~~~text
Document / Product / Image
             |
             v
     Select content fields
             |
             v
    Normalize and chunk
             |
             v
       Embedding model
             |
             v
       Vector + metadata
             |
             v
        Vector index
             |
             v
    Top-k similarity search
~~~

### 11.1. Storing IDs and Metadata Alongside Vectors

Conceptual vector record:

```json
{
  "id": "DOC100#chunk02",
  "documentId": "DOC100",
  "tenantId": "T1",
  "visibility": "PUBLIC",
  "sourceVersion": 7,
  "embeddingModelVersion": "model-v3",
  "chunkerVersion": "chunker-v2",
  "chunkIndex": 2,
  "embedding": [0.12, -0.08, 0.31, 0.17]
}
```

The 4-dimensional vector above is shortened for JSON readability. In practice, length must match the exact dimensionality configured in the index.

Reasons to store metadata:

- `documentId` links a vector back to source data.
- `tenantId` and `visibility` scope permitted records.
- `sourceVersion` prevents using stale vectors.
- `embeddingModelVersion` identifies which vector space the embedding belongs to.
- `chunkIndex` and `chunkerVersion` manage multiple vectors per document.

### 11.2. Why Split Into Chunks?

A long document can span multiple topics. Collapsing the whole document into one vector can dilute local details. Chunking enables retrieving the relevant passage.

Yet chunking introduces additional challenges:

- Overly short chunks lose context.
- Overly long chunks blend unrelated topics.
- Chunk overlap increases vector counts and cost.
- Chunk counts change when content is edited.
- Results must be rolled back up to documents without returning redundant chunks.
- Deleting a document requires deleting **all of its vector chunks**.

A vector index typically holds **derived copies**, not the content source of truth.

## 12. Vector Distance and Similarity Metrics

Metric selection must match the embedding model and vector normalization.

### 12.1. Euclidean Distance (L2)

\[
d_{L2}(\mathbf{x},\mathbf{y})=
\sqrt{\sum_{i=1}^{d}(x_i-y_i)^2}
\]

Smaller distance means closer vectors under L2.

### 12.2. Dot Product

\[
\mathbf{x}\cdot\mathbf{y}=
\sum_{i=1}^{d}x_i y_i
\]

Dot product depends on both **direction and magnitude** of vectors. If an embedding model was trained for dot product, the engine should use the matching metric.

### 12.3. Cosine Similarity

\[
\cos(\mathbf{x},\mathbf{y})=
\frac{\mathbf{x}\cdot\mathbf{y}}
{\|\mathbf{x}\|\|\mathbf{y}\|}
\]

For nonzero vectors, cosine reflects similarity in **direction**. Larger cosine (closer to 1) means more similar vectors under this metric.

For unit-normalized vectors (norm 1), cosine, dot product, and L2 share a monotonic relationship:

\[
\|\mathbf{x}-\mathbf{y}\|^2=2-2(\mathbf{x}\cdot\mathbf{y})
\]

Never assume metrics can be swapped arbitrarily when vectors are unnormalized or when a model was trained for a different metric.

### 12.4. Similarity Scores Are Not Probabilities of Correctness

If a search engine returns a score of `0.82`, never interpret it as "82% probability this document answers the question." Scores are measurements or transformations specific to the metric, index, and engine, sometimes rescaled in engine-specific ways.

To choose acceptance thresholds, evaluate on domain queries and judged ground-truth labels.

### 12.5. Validation Cases to Guard Against

- Missing vectors or mismatched dimensionality.
- `NaN`/`Infinity` components.
- Zero vectors when using cosine similarity.
- Vectors computed by a different model.
- Vectors with abnormal norms.
- Missing metadata filter fields.
- Vector store configured with a different metric than the embedding pipeline.

A vector index will not automatically fix these bugs; the system may reject writes or silently return poor results.

## 13. Exact kNN vs Approximate Nearest Neighbor (ANN)

### 13.1. Exact kNN

An exact search computes distances from the query vector to every candidate vector and selects the top `k`.

```text
Query vector
    |
    v
Compute distance to all N vectors
    |
    v
Sort/select top-k
    |
    v
Exact results under the metric and dataset considered
```

With large `N`, high dimensionality `d`, and high concurrency, this can be expensive in CPU, GPU, and memory bandwidth. Still, if post-filtering leaves only a few hundred vectors, **exact search can be completely practical**.

### 13.2. ANN

ANN uses an index structure to locate **very close vectors** without comparing against every vector:

~~~text
Query vector
    |
    v
Traverse ANN structure
    |
    v
Gather nearby candidate set
    |
    v
Compute/approximate similarity
    |
    v
Approximate top-k
~~~

Advantages:

- Typically much lower latency on large datasets.
- Scales to millions of vectors or more depending on infrastructure.
- Fits interactive similarity queries.

Trade-offs:

- May miss a few of the true nearest neighbors.
- Index construction and maintenance consume substantial resources.
- Requires tuning and recall measurement.
- Inserts/updates/deletes can degrade quality or raise cost.
- Metadata filters can complicate ANN optimization.

ANN does not mean corrupt data; it means the system trades **a bounded amount of recall for performance** under an approximate-search contract.

## 14. HNSW: Proximity Graph Indexing for Vectors

**HNSW (Hierarchical Navigable Small World)** is a widely used ANN algorithm. It builds a **proximity graph** connecting vectors across multiple hierarchical layers so searches navigate from coarse long-range hops down to dense neighborhoods near the query.

```text
Upper layer:    A -------- B
                 \        /
                  \      /
Middle layer:   C --- D --- E
                 \   / \   /
                  \ /   \ /
Base layer:      F-G-H-I-J-K-L
                       ^
                  Query lands near H/I
```

This is a conceptual sketch; actual edges follow distance heuristics and construction rules, not a domain entity graph like `User-Follows-User`.

### 14.1. HNSW Is Not a Domain Graph Database

Although HNSW uses a graph internally, its edges represent **proximity in vector space**, not business relationships such as:

```text
(User)-[:BOUGHT]->(Product)
```

An HNSW index cannot replace graph traversals requiring relational semantics, edge constraints, or path algorithms on an entity graph.

### 14.2. Common Tuning Parameters

Names and ranges vary by engine, yet many HNSW implementations expose:

- **M:** target neighbor links or degree cap per node in the graph.
- **efConstruction:** search beam width during index build, trading build cost for graph quality.
- **efSearch:** search beam width at query time, trading latency for recall.

Trade-off tendencies:

| Adjustment | Common tendency |
|---|---|
| Increase `M` | Uses more memory/index size; can improve search quality |
| Increase `efConstruction` | Slower builds; can improve graph quality |
| Increase `efSearch` | More graph hops; generally raises recall at higher latency |

These are tendencies, not linear guarantees. Products differ in defaults, caps, and auto-tuning behavior.

### 14.3. Deletes and Updates in HNSW

Some implementations mark deletions logically and clean up later; others support dynamic updates, partial rebuilds, or immutable segments. Overwriting a vector under the same ID does not have the same cost profile as updating a scalar attribute in a document database.

If content mutates frequently, evaluate **index update throughput and recovery behavior** rather than benchmarking only static-dataset reads.

## 15. IVF, PQ, and Other ANN Approaches

### 15.1. IVF (Inverted File Index)

IVF partitions the vector space into clusters around centroids. At query time, the engine selects a few clusters near the query and searches vectors within those clusters.

```text
Large vector dataset
       |
       v
Partition into clusters around centroids
       |
  +----+----+----+
  | C1 | C2 | C3 |
  +----+----+----+
          ^
      Query near C2
          |
    Search selected clusters
```

A common parameter is the number of clusters probed (`nprobe` or equivalent). Probing more clusters increases recall at the cost of extra work.

### 15.2. Product Quantization (PQ)

PQ and related vector compression methods split vectors into sub-vectors and encode them via short codebook IDs, cutting memory footprint and bandwidth.

Trade-offs:

- Saves RAM/disk.
- Allows scaling larger datasets on fixed hardware.
- Distances computed from compressed vectors introduce quantization error.
- May require reranking candidates with full-precision vectors.

### 15.3. Exact Flat and ANN Can Coexist

A system can store full vectors alongside an ANN index. Query pipeline:

1. ANN retrieves 100–200 candidates;
2. Fetch exact vectors for those candidates;
3. Rerank with exact metric;
4. Return top 10.

This improves ordering **within the retrieved candidate set**, yet cannot recover a true nearest neighbor missed by ANN during candidate retrieval.

### 15.4. When Is ANN Unnecessary?

- Total vector count is very small.
- Tenant/metadata filters narrow candidates down to a few hundred items.
- Batch jobs can tolerate higher latency.
- Absolute exact top-k is required on a tractable set.
- ANN build overhead exceeds benefits for the current workload.

Do not pick HNSW merely because it is famous; measure an exact baseline first.

## 16. Recall, Precision, Latency, and Cost

### 16.1. Recall@k

When evaluating ANN, exact kNN on the same metric and dataset serves as ground truth.

Example:

```text
Exact top-5: [A, B, C, D, E]
ANN top-5:   [A, C, E, F, G]
```

3 of the 5 true neighbors appear:

\[
Recall@5 = \frac{3}{5}=0.6
\]

This is a single-query example. In practice, measure recall@k across a **representative query suite**, multiple tenants/segments, and realistic filter predicates.

### 16.2. Precision and Business Relevance

Recall@k compares ANN against exact ranking under the metric; it **does not directly measure semantic quality**.

If the embedding model wrongly places unrelated documents close together, an ANN search achieving 1.0 recall@k against the model still returns poor results.

Evaluate at two layers:

1. **Index quality:** does ANN retrieve nearly the same neighbors as exact search under the metric?
2. **Retrieval relevance:** do those results actually satisfy user intent?

Layer two uses human judgments, carefully de-biased click feedback, MRR, nDCG, precision@k, or domain success metrics.

### 16.3. Latency and Throughput

Monitor:

- p50/p95/p99 query latency;
- QPS/throughput;
- Distance computations or graph hops if exposed by the engine;
- RAM and index size;
- Build time;
- Insert/update/delete latency;
- CPU/GPU utilization;
- Recall@k under target load;
- Latency and recall with metadata filters active.

ANN tuning is a **multi-objective optimization**, not simply minimizing latency by shrinking candidate counts.

### 16.4. Raw Memory Estimation

One `d`-dimensional vector stored in float32 takes roughly:

\[
4d\text{ bytes}
\]

For 1 million 768-dimensional vectors:

\[
1{,}000{,}000 \times 768 \times 4
\approx 3.072\text{ GB}
\]

This is purely the **raw numeric arrays** in decimal GB, excluding HNSW graph links, metadata, index overhead, replicas, compression, caches, or other storage structures.

Choosing model dimensionality therefore heavily impacts cost. Some systems use float16, int8, PQ, or other compression techniques with trade-offs in quality and engine support.

## 17. Metadata Filtering Combined With ANN: Harder Than Plain Top-k

Suppose a store holds 10 million documents across 1,000 tenants, while each request may search only **one tenant**. If ANN retrieves the top 100 across all 10 million and filters `tenantId = T42` afterward, fewer than 10 results may survive.

### 17.1. Post-Filtering

~~~text
ANN top-100 across entire store
       |
       v
Filter tenant=T42
       |
       v
Only 0..3 results remain
~~~

Post-filtering is easy to implement yet risks:

- Returning fewer than `k` results.
- Poor in-tenant recall.
- Wasting compute on candidates the user is forbidden to see.
- Security risks if sensitive content leaks before filtering.

To obtain true per-tenant top-k, never assume **global top-k followed by post-filter** equals **filtered top-k**.

### 17.2. Pre-Filtering / Filtered ANN

Some vector engines integrate filters into ANN traversal. Conceptually:

~~~text
Query embedding + tenant=T42
          |
          v
Filtered ANN / engine planning
          |
          v
Approximate top-k within allowed scope
~~~

Performance and recall depend on how the engine applies filters. For highly selective filters, it can be cheaper to **filter exactly by metadata first** and compute exact distances over the small surviving set.

### 17.3. Per-Tenant Namespaces/Partitions

Another option is partitioning indexes by tenant or tenant tier:

- Search scope and security isolation are cleaner.
- Queries over small subsets can be optimized easily.
- Yet 1,000 tiny tenants create many indexes/namespaces, raising management overhead.
- Very large tenants still need sharding.
- Moving documents between tenants or updating ACLs requires coordinated sync.

No layout is optimal at every scale. Weigh tenant count, size distribution, and query frequency.

### 17.4. Access Control Is Not Optional Metadata

A `visibility=PRIVATE` document must never be returned to an unauthorized user, even if it is the closest vector match.

The backend must:

1. Authenticate the user.
2. Compute permitted tenant/ACL scope.
3. Apply filters via appropriate engine mechanisms.
4. Re-verify permissions at content retrieval time when strict security is required.
5. Handle revoked permissions while the vector index lags.

**Vector indexes can lag behind updates**, so sensitive permissions need an authoritative source or matching consistency mechanism—never trust stale metadata blindly.

## 18. MongoDB Atlas Vector Search: Querying With Embeddings

Some document database services integrate vector search. With MongoDB Atlas Vector Search, queries can use the `$vectorSearch` aggregation stage once a vector index is configured with matching dimensions, similarity metric, and filter fields.

### 18.1. Illustrative Document

```javascript
db.productEmbeddings.insertOne({
  productId: "P100",
  tenantId: "T1",
  status: "ACTIVE",
  sourceVersion: 7,
  embeddingModelVersion: "model-v3",
  embedding: [/* real 384-dimensional vector provided on write */]
});
```

The array expression above is a schema placeholder. To execute, supply a valid numeric array matching the configured index dimensions; comments do not substitute for data.

### 18.2. Vector Similarity Query

Illustrative JavaScript example:

```javascript
// queryEmbedding: 384-number array from the same embedding model.
const queryEmbedding = getEmbeddingForUserQuery();

db.productEmbeddings.aggregate([
  {
    $vectorSearch: {
      index: "product_vector_idx",
      path: "embedding",
      queryVector: queryEmbedding,
      numCandidates: 200,
      limit: 10,
      filter: {
        tenantId: "T1",
        status: "ACTIVE"
      }
    }
  },
  {
    $project: {
      _id: 0,
      productId: 1,
      sourceVersion: 1,
      score: { $meta: "vectorSearchScore" }
    }
  }
]);
```

`getEmbeddingForUserQuery()` must be implemented by the application; it is not a built-in MongoDB function.

In supporting Atlas versions, `numCandidates` controls ANN candidate breadth, `limit` caps returned results, and `filter` requires fields properly indexed for vector pre-filtering.

### 18.3. Things to Verify Before Adoption

- Are you running MongoDB Atlas Search/Vector Search or a self-managed MongoDB deployment with different capabilities?
- What is the exact vector index syntax and filter support in your version?
- Which similarity metric and dimensionality are declared?
- Does the aggregation stage have placement constraints in the pipeline?
- What `numCandidates` behavior is supported for ANN?
- Are `tenantId`/`status` indexed for proper pre-filtering?
- What are the vector update/delete lifecycle and visibility lag?

Never assume a collection holding numeric arrays automatically has a vector index.

## 19. Elasticsearch/OpenSearch: Vector Fields and kNN

Search engines can serve both keyword and vector search. Modern Elasticsearch, for instance, supports the `dense_vector` field type with kNN indexing in appropriate configurations.

### 19.1. Illustrative Mapping

```json
{
  "mappings": {
    "properties": {
      "productId": {"type": "keyword"},
      "tenantId": {"type": "keyword"},
      "status": {"type": "keyword"},
      "embedding": {
        "type": "dense_vector",
        "dims": 384,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Index settings, default quantization, and options vary by Elasticsearch version. OpenSearch has its own kNN API and vector configuration; **never assume the two systems share identical syntax**.

### 19.2. kNN Query

Illustrative Elasticsearch request structure (where `query_vector` must contain 384 numbers):

```json
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.12, -0.08, 0.31],
    "k": 10,
    "num_candidates": 100,
    "filter": {
      "bool": {
        "filter": [
          {"term": {"tenantId": "T1"}},
          {"term": {"status": "ACTIVE"}}
        ]
      }
    }
  }
}
```

The 3-element array above **only illustrates request shape** and will not run against a `dims = 384` mapping. In practice, supply a full 384-dimensional vector and verify syntax for your deployed version.

### 19.3. Combining With Spatial Filters

If documents hold both `location: geo_point` and `embedding: dense_vector`, a requirement might be:

> "10 stores with descriptions closest to the query, strictly within a 3 km radius and belonging to tenant T1."

Depending on the engine, you can apply a spatial filter inside the kNN query or use multi-step retrieval. Verify:

- Does the spatial filter execute **before or after ANN**?
- Do at least 10 valid results survive?
- Does raising `num_candidates` improve recall?
- If the radius is tiny, is exact distance over geo candidates better?
- Must results undergo live permission/status verification?

Never drop both indexes into a schema and assume the query planner combines them optimally in every case.

## 20. Does a Vector Index Need a Separate Data Source?

Many architectures use a **source database + derived vector store**:

~~~text
Product Database (source of truth)
          |
          v
Change event / CDC / outbox
          |
          v
Embedding pipeline
          |
          v
Vector index / store
          |
          v
Retrieval API
          |
          v
Verify permissions, price, stock from source
~~~

### 20.1. Vector Versioning

A vector depends on:

- Source content;
- Embedding model;
- Chunking logic;
- Text/image normalization;
- Associated metadata.

When a product description changes from v7 to v8, the v7 vector no longer represents current content.

Metadata can track:

```json
{
  "productId": "P100",
  "sourceVersion": 8,
  "embeddingModelVersion": "model-v3",
  "chunkerVersion": "split-v2"
}
```

Consumers must prevent a late-finishing older embedding job from overwriting a newer vector. One pattern writes versioned vectors and switches an **active version** atomically once all chunks are ready.

### 20.2. Switching Embedding Models

Never assume vectors from model A can be searched alongside vectors from model B, even if both share the same dimensionality. Two models generally learn incompatible vector spaces.

A migration plan:

1. Create a new index/namespace.
2. Snapshot the source with a change checkpoint.
3. Recompute embeddings across required data.
4. Catch up with concurrent change events.
5. Measure recall/relevance, latency, and cost.
6. Switch both query embeddings and vector index reads to the new model together.
7. Clean up the old index once safe.

### 20.3. Deletes and Orphaned Vectors

A long document produces 12 chunks. When the source deletes that document, deleting a single vector ID is not enough.

You must delete:

- All chunks belonging to the document;
- Old embedding versions;
- Related metadata/caches;
- Copies in other systems per policy.

With at-least-once event pipelines, prevent stale upsert events from resurrecting deleted vectors using version markers/tombstones or ordered replay.

## 21. Hybrid Search: Spatial, Vector, and Keywords

A realistic scenario:

> "Find active motorbike repair shops near the user's current location that service electric scooters and match the problem description *hard to start after rain*."

Requirements combine:

- **Spatial:** within 5 km radius.
- **Text/semantic:** repair specialty matching the problem.
- **Metadata:** supports electric scooters.
- **Status:** currently active.
- **Authorization/tenant:** only authorized partners displayed.

### 21.1. Filter-First

~~~text
Spatial + metadata filter
        |
        v
200 eligible shops
        |
        v
Exact/vector similarity across 200 shops
        |
        v
Top 10
~~~

Works well when the spatial filter is highly selective and the engine can score similarity over the small surviving set cheaply.

### 21.2. Vector-First

~~~text
ANN top-500 semantically closest shops
        |
        v
Spatial + metadata + ACL filter
        |
        v
Very few shops may survive
~~~

Limitation: the global top 500 might exclude shops inside the 5 km radius. Post-filter output may run short even when plenty of valid local shops exist.

Vector-first works better when filters are broad or when the engine supports true **filtered ANN** with measured recall.

### 21.3. Parallel Retrieval + Fusion

~~~text
                  User query
                      |
          +-----------+------------+
          |                        |
          v                        v
   Keyword/spatial query      Vector query
          |                        |
          v                        v
   Candidate set A           Candidate set B
          |                        |
          +-----------+------------+
                      |
           Merge + dedup + rerank
                      |
            Apply strict constraints
                      |
                   Top 10
~~~

A popular fusion method is **Reciprocal Rank Fusion (RRF)**, which combines ranks across retrievers rather than summing uncalibrated raw scores from different scales.

Conceptual formula:

\[
RRF(d)=\sum_{r\in R}\frac{1}{k+\operatorname{rank}_r(d)}
\]

Where `R` is the set of ranked lists and `k` is a smoothing constant chosen by the system. Do not confuse RRF's `k` with the top-k result count.

### 21.4. Hard Constraints Must Be Enforced Strictly

A semantically close document that is:

- Outside the service area;
- Owned by another tenant;
- Suspended;
- Past visibility expiration;
- Out of stock;

must never be returned merely because its vector score is high.

Distinguish:

- **Hard filters:** mandatory constraints that must never be violated.
- **Soft relevance:** ranking preferences that can trade off.
- **Post-validation:** re-checking live state before executing critical actions.

If strict filtering leaves fewer than `k` results, broaden candidate retrieval or fall back cleanly—never drop a hard filter just to pad result counts.

## 22. When Is a Spatial Index Appropriate?

### 22.1. Appropriate

- Finding places within a radius.
- Locating nearby restaurants, stores, or pickup points.
- Checking whether a point falls inside a service polygon.
- Basic geofencing.
- Fetching events/devices inside a map bounding box.
- Aggregating statistics by spatial cell or region.
- Selecting candidates for routing or dispatch optimization.

### 22.2. Consider Other Solutions

- Road-network routing and live traffic ETAs.
- Deep urban planning or cadastral surveying.
- Large-scale complex polygon overlays.
- Raster data and satellite imagery.
- Geometric math needing specialized CRS conversions.
- Spatio-temporal workloads requiring joint time-indexing and retention policies.

A spatial index supports **geometry-based object lookup**; it does not solve route optimization, fleet dispatch, or regional regulatory compliance on its own.

### 22.3. When a Spatial Index Is Unnecessary

If an application has only 20 fixed locations, computing distances directly over all 20 can be simpler than maintaining a geospatial index. Indexes pay off when datasets/query rates grow large or multiple geometric predicates are needed.

Similarly, "places in the same district" can be solved with a plain `districtId` field if that matches business intent. Point-in-polygon is not always necessary.

## 23. When Is a Vector Index Appropriate?

### 23.1. Appropriate

- Semantic search where wording differs while meaning aligns.
- Similar image/audio retrieval.
- Document retrieval for Q&A.
- Exploring similar products.
- Recommendations powered by learned embeddings.
- Finding items close in ML feature representations.

### 23.2. Unsuitable as Final Decision Authority

- Exact ID lookups;
- Uniqueness checks;
- Exact price comparisons;
- Authorization;
- Inventory verification;
- Legal/transactional record confirmation;
- Exact counts and sums;
- Documents strictly required to contain a specific identifier code.

For "document with invoice code `INV-2026-001`," an **exact term/keyword index** is far more appropriate than vectors. Vectors can rank lookalike codes differing by one digit highly—unacceptable for identifier lookups.

### 23.3. When a Vector Index Is Unnecessary

With a few hundred products, or when users search explicit keywords, full-text/keyword search may suffice. Embeddings and ANN introduce:

- Vector generation pipelines;
- Embedding compute costs;
- Index/RAM costs;
- Versioning complexity;
- Relevance evaluation;
- Staleness and deletion sync risks.

Do not adopt vector search just because it is trendy when simpler tools solve the query more cheaply and accurately.

## 24. Spatial and Vector Both Have "Nearest Neighbor," With Completely Different Meanings

Two similar-sounding questions:

1. "Which place is **closest to me**?"
2. "Which document is **closest to my question**?"

Yet "close" means two completely different things.

| Property | Spatial nearest | Vector nearest |
|---|---|---|
| Space | Geographic/geometric coordinates | High-dimensional feature space |
| Units | Meters/km or CRS units | Vector metric, typically unitless |
| Input | Coordinates or geometry | Query embedding |
| Quality factors | Coordinate precision, CRS, distance math | Model relevance, metric, ANN recall |
| Common pitfalls | Swapped lat/lon, wrong CRS, bbox false positives | Model drift, wrong dimensions, ANN misses |
| Follow-up checks | Exact distance/geometry, live status | ACLs, keywords/metadata, source of truth |
| Example | 10 nearest ATMs | 10 similar questions |

Never interpret a cosine similarity of `0.9` as "0.9 km away." They are completely unrelated measurement systems.

## 25. Data Modeling and Partition/Shard Keys

### 25.1. Spatial Indexes Do Not Replace Partition Keys

Suppose 30 million delivery points belong to 2,000 tenants. Each query searches only tenant T1 within 3 km.

If partitioned by tenant, the database narrows scope before spatial evaluation. Yet if one tenant has millions of points clustered in one city, hot partitions or load skew can occur.

Design around:

- Query rate per tenant;
- Coordinate distribution;
- Regional locality requirements;
- Uneven point density;
- How the engine combines shard keys with spatial indexes;
- Regional data residency rules;
- Write cost of continuously moving coordinates.

### 25.2. Geohash/Cells as Partition Keys

An application might organize records by cell code:

```text
PK = REGION#cellId
SK = locationId
```

Advantage: fast lookup of points within a cell. Challenges:

- Radius queries cross multiple cells;
- Points near cell edges have neighbors in other partitions;
- Dense city-center cells can run hot;
- Moving across cell boundaries requires deleting the old key and inserting the new one;
- Different zoom levels require different cell sizes.

This is a pattern-specific design, not a universal substitute for native engine spatial indexes.

### 25.3. Vector Sharding

When a vector store holds hundreds of millions of vectors, consider:

- Partitioning by tenant or model;
- Skewed embedding distributions;
- Query fan-out and top-k merge cost;
- Replicas for high QPS;
- Rebuilds or model migrations;
- Cross-shard geo/ACL filtering requirements;
- Recall impact when running independent per-shard ANN searches and merging.

Taking top-k per shard and merging can work under some setups, yet cost and recall depend on candidate counts and algorithms. Never assume `k=10` per shard suffices for arbitrary post-filters or reranking.

## 26. Updates, Deletes, TTL, and Index Consistency

### 26.1. Derived Read Models Can Lag

A product updates its description:

~~~text
Source product v8
       |
       v
Outbox / CDC
       |
       v
Embedding job
       |
       v
Vector index v8
~~~

Between source commit and vector visibility, queries may still see vector v7. An internal spatial index updated in the same source transaction has a different visibility profile from an external search index.

State explicit **freshness SLOs** for each read model rather than promising instant consistency across all indexes.

### 26.2. Metadata Updates Without Changing Embeddings

If `price` or `status` changes while embedded text remains unchanged, you may only need to update metadata or look up live values from the source. Re-embedding on every price change wastes compute without improving semantics.

Conversely, if `description` changes, the old vector is stale. Store a content hash/`sourceVersion` to trigger recomputation accurately.

### 26.3. High-Frequency Spatial Updates

A vehicle location may update several times per second. Updating a spatial index on every tick can inflate write amplification or introduce lag.

Options:

- Update only when movement exceeds a distance threshold.
- Micro-batch updates over short intervals.
- Keep latest coordinates in a fast source store while the index serves coarse candidates.
- Re-read live position when committing dispatch.
- Use TTL/`lastSeen` to expire inactive vehicles.

Update thresholds depend on domain accuracy needs. Never throttle updates arbitrarily in safety-critical or real-time control systems.

### 26.4. Deletion and Resurrection Prevention

If a document is deleted and an older upsert event arrives afterward, vector or spatial read models can recreate the deleted object. Use stable IDs, version guards/tombstones, or ordered replay.

Source-DB TTL expirations do not automatically purge search/vector copies unless the pipeline propagates delete events or reconciliation handles them.

## 27. Evaluating a Spatial Index Design

Suppose the requirement is:

> "Show up to 30 open pickup points for tenant T1 within a 5 km radius, nearest first."

Write the contract:

- Inputs: `tenantId`, user coordinates, `radiusMeters`.
- Hard filters: tenant, allowed status, radius.
- Sort: ascending distance, with `storeId` tie-breaker if stable ordering is needed.
- Output: `storeId`, name, coordinates, distance.
- Freshness: how fast do open/closed transitions propagate?
- Index: how are location + metadata filters supported together?
- Pagination: what geo-near cursor does the engine support? Can data shift between pages?
- Limit: max 30.
- Boundary: how are points sitting exactly on the radius treated?

### 27.1. Missing Index Case

With 10 million stores, computing distance to every store is costly. A spatial index narrows candidates dramatically.

### 27.2. Indexed Location With Unselective Filter Case

If 99% of stores are closed, finding 30 open stores may examine many candidates. Verify whether the engine filters `status` efficiently alongside the spatial index, or whether active stores should be indexed separately.

### 27.3. Valid Location With Stale State Case

If a store closed but the index has not received the event yet, queries may still surface it. Verify live state in the authoritative source before placing an order.

### 27.4. Antimeridian (±180° Longitude) Case

Regions crossing ±180° longitude cannot always be expressed as a simple `minLongitude <= lon <= maxLongitude` box. When crossing the dateline, use proper geometry/cell covering queries rather than naive bounding boxes.

## 28. Evaluating a Vector Index Design

Suppose the requirement is:

> "Find 10 troubleshooting guides similar to the user's question, strictly from documents they are authorized to view."

Contract:

- Data: document content chunks, ACL metadata.
- Query: embedding generated by the same model.
- Metric: cosine/dot/L2 matching the model.
- Filters: user/tenant/role/document visibility.
- Top-k: 10.
- SLO: p95 latency, freshness after source updates.
- Quality: recall@10 vs exact baseline, plus real-query relevance.
- Index: HNSW/IVF/flat per product support.
- Sync: CDC/outbox; re-embed when content or model changes.
- Security: re-check authorization when returning content.
- Failure mode: vector index unavailable or returning fewer than `k` candidates.

### 28.1. Highly Selective Metadata Filter

If a user can access only 200 chunks, filtering down to those 200 vectors and running exact search is fast and yields 100% recall under the metric. Running global ANN and post-filtering can perform worse.

### 28.2. Unselective Metadata Filter

If 90% of documents are accessible, corpus-wide ANN with proper pre-filtering works well. Still measure recall rather than extrapolating from averages.

### 28.3. Weak Embeddings

If the embedding model misunderstands domain terminology, cranking `efSearch` sky-high only finds closer neighbors in an **unhelpful embedding space**. Improve data quality, model choice, or chunking, or combine with lexical search.

### 28.4. Citation Requirements

A vector index returns the closest chunks; the API must fetch source text, link, version, metadata, and verify permissions to present accurately. Never treat a vector or similarity score as proof of factual accuracy.

## 29. Monitoring Query Plans and Operational Metrics

### 29.1. For Spatial Indexes

Monitor:

- Whether the spatial index is used or a full scan occurs.
- Candidates returned by bounding boxes/cells.
- Candidates rejected by exact geometry refinement.
- Distance computations performed.
- Partitions/shards touched.
- Cost of sorting by distance.
- Query mix across 100 m, 1 km, 10 km, and 100 km radii.
- Geographic density skew: dense urban vs sparse rural areas.
- p95/p99 latency.
- Location update cost.

A 100 km radius may cover most of the dataset, making the index far less selective than a 1 km radius. An index helps only when it meaningfully narrows scope.

### 29.2. For Vector Indexes

Monitor:

- Recall@k against a validation query suite.
- p50/p95/p99 latency across `k` and filter selectivity levels.
- Candidate counts, `efSearch`/`nprobe`, or equivalent settings.
- Memory footprint, index size, cache hit ratio.
- Build/rebuild duration.
- Insertion/deletion overhead.
- Vector counts per `embeddingModelVersion`.
- Share of source records with stale or missing vectors.
- Orphaned chunk counts.
- End-to-end lag from source edit to index visibility.
- Rate of searches returning fewer than `k` results after hard filters.

### 29.3. Avoid Benchmarking Only One Easy Query

A solid benchmark covers:

- Sparse regions and hyper-dense regions.
- Small and large radii.
- Simple and complex polygons.
- Tiny and huge tenants.
- High- and low-selectivity metadata filters.
- Fresh data and aging data.
- Popular and rare query topics.
- Concurrent deletes and updates.
- High client concurrency.

Optimizing only for the "cleanest" query can leave production p99 latency terrible.

## 30. Common Design Mistakes

### 30.1. Spatial

**Swapping longitude and latitude.** GeoJSON uses `[lon, lat]`; other APIs often take explicit `lat/lon` parameters.

**Treating degrees as meters.** Distance queries must match CRS and units precisely.

**Checking only a bounding box and assuming polygon containment.** Bounding boxes produce false positives.

**Inspecting only one geohash cell.** Boundary-adjacent points sit in neighboring cells and get missed.

**Equating straight-line distance with driving time.** Use a routing service when real road travel matters.

**Indexing location while ignoring tenant/status.** Candidates explode or unauthorized data leaks.

**Treating stale coordinates as live positions.** Manage `lastSeen` and update freshness.

**Assuming a NoSQL spatial index replaces a full GIS.** Complex topology, raster, and CRS transformations need specialized GIS tools.

### 30.2. Vector

**Assuming nearby vectors guarantee a true answer.** Similarity is not fact verification.

**Treating similarity scores as probabilities.** Scores depend on metric, model, and engine.

**Using ANN for exact ID lookups.** Order numbers and IDs need exact indexes.

**Running global top-k then filtering ACLs.** Drops valid results and degrades in-scope recall.

**Measuring latency without measuring recall.** ANN looks super fast when it skips true neighbors.

**Ignoring source versions in vector indexes.** Content and embeddings drift apart.

**Changing chunking without cleaning old chunks.** Serves outdated text.

**Treating HNSW as a business graph database.** HNSW edges capture vector similarity, not domain relationships.

### 30.3. Shared Across Both

**Indexes do not replace the source of truth.** Location, price, inventory, and permissions require authoritative validation as needed.

**Assuming every index supports every operator.** Capabilities vary by engine, version, and configuration.

**Thinking creating an index finishes optimization.** Evaluate query plans, filters, shards, data skew, and write load.

**Skipping reconciliation because CDC exists.** Pipelines can drop, duplicate, or reorder events; measure freshness and reconcile.

## 31. Process for Choosing the Right Index

### Step 1: Write the Query as a Business Question

Example:

> "The user wants the 10 nearest open motorbike repair shops within 3 km."

Break out coordinates, radius, hard filters, sort, result limit, and freshness.

Or:

> "The user wants the 10 documents most similar to their question, limited to documents they are authorized to read."

Break out embedding, metric, ACLs, top-k, model version, and relevance criteria.

### Step 2: Classify Predicates

| Predicate | Typical matching access path |
|---|---|
| `id = X` | Exact/key index |
| `createdAt BETWEEN A AND B` | Time-ordered range/index |
| Contains exact keyword/phrase | Full-text/keyword index |
| Coordinates within radius | Spatial index |
| Geometry intersects polygon | Spatial geometry index |
| Semantically close to description | Vector index |
| Multi-hop entity relationships | Graph traversal / anchor index |
| Monthly total revenue | OLAP/aggregation |

One query often spans multiple groups. Choose a **combined execution strategy** based on selectivity rather than forcing everything into vectors.

### Step 3: Measure Hard-Filter Selectivity

If a spatial radius narrows 10 million stores down to 200, spatial-first works great. If a radius covers 9 million stores while a semantic query focuses on a narrow topic, vector-first / filtered ANN may be worth testing.

Always preserve **the exact required result set**: post-filtering an undersized ANN set risks dropping valid matches.

### Step 4: Define Required Accuracy

- Is **exact** region containment mandatory?
- Is an ANN recall@10 of 0.95 acceptable?
- Is a snapshot view of results needed?
- Is 5-second location staleness tolerable?
- Must zero unauthorized documents leak past ACLs?

Geographic accuracy, ANN recall, and authorization correctness are distinct requirements.

### Step 5: Select Products Based on Real Capabilities

Verify:

- Data types and CRS support.
- Point/geometry operators.
- Geo sorting and radius units.
- ANN metrics and dimensions.
- Pre-filtering / metadata filtering.
- Combining spatial + vector + keyword predicates.
- Partitioning/sharding support.
- Update/delete mechanics.
- Query consistency and freshness.
- Rebuild/reindex support.
- Index size, memory, throughput, and cost limits.

### Step 6: Benchmark on Representative Data

Test plans and benchmarks across easy, hard, and dense scenarios. Measure:

- Latency;
- Recall/relevance for vector queries;
- Exact geometry correctness for spatial queries;
- Memory, disk, RU, and DB operations;
- Update overhead;
- Drift under source mutations.

### Step 7: Design Operations and Recovery

Implement CDC/events, idempotent upserts, versioning, delete/tombstone handling, lag monitoring, reconciliation, and rebuild runbooks. An index that benchmarks well on static data yet cannot stay safely synchronized with live mutations is hard to operate in production.

## 32. Practice Exercises

### Exercise 1: Coordinate Order

An application writes GeoJSON:

```json
{
  "type": "Point",
  "coordinates": [10.7769, 106.7009]
}
```

**Question:** What is wrong?

**Hint:** GeoJSON uses `[longitude, latitude]`. A latitude of 106.7009° is invalid in geographic coordinates. It should be `[106.7009, 10.7769]`.

### Exercise 2: Radius vs Bounding Box

A store lies inside the bounding box enclosing a 3 km radius circle, sitting near a corner 3.8 km from the center.

**Question:** Should the store be considered inside the radius?

**Hint:** No. A bounding box is only a coarse filter; run exact distance verification using the right CRS and units.

### Exercise 3: Points at a Geohash Boundary

Two stores are 30 m apart yet fall into different geohash cells. A query checks only the cell containing the center point.

**Question:** What is the risk?

**Hint:** False negative — a nearby store can be missed. Cover neighboring cells and refine with exact distance/geometry.

### Exercise 4: Proximity vs Travel Time

Store A is 900 m away in a straight line yet requires a 6 km drive across a bridge. Store B is 1.5 km away with a 2 km road route.

**Question:** Will coordinate-based spatial nearest pick the fastest delivery point?

**Hint:** Not necessarily. Use a spatial index to gather candidates, then compute road routing time.

### Exercise 5: Cosine vs Dot Product

Two unnormalized vectors point in the exact same direction but have very different magnitudes.

**Question:** Do dot product and cosine rank candidates identically?

**Hint:** No. Dot product depends on vector norm, whereas cosine measures direction; their rankings align monotonically only under appropriate normalization.

### Exercise 6: Recall@5

Exact top-5 is `[A, B, C, D, E]`. ANN returns `[A, C, E, F, G]`.

**Question:** What is Recall@5?

**Hint:** 3 true neighbors appear in top-5: 3/5 = 0.6.

### Exercise 7: Post-Filtering Tenant After ANN

A store has 10 million vectors, with only 1,000 belonging to tenant T1. Global ANN retrieves top 50, filters T1, and leaves 0 results.

**Question:** Can you conclude T1 has no similar documents?

**Hint:** No. Global top 50 is not T1's top-k. Use filtered ANN, per-tenant namespaces, or exact search over T1's subset if small enough.

### Exercise 8: Using Vectors for ID Lookups

An application wants the exact invoice `INV-2026-1001`.

**Question:** Should vector similarity be the primary lookup method?

**Hint:** No. Use an exact key/term index for IDs. Vectors may surface lookalike invoice codes that are wrong.

### Exercise 9: HNSW Tuning

A system raises `efSearch` and observes recall@10 rise from 0.92 to 0.98, while p95 latency rises from 40 ms to 85 ms.

**Question:** How should the team decide?

**Hint:** Weigh against latency SLOs, recall requirements, and real workloads. No parameter value is universally best independent of product goals.

### Exercise 10: Embedding Versions

Half the documents use embedding model A and half use model B, both 768-dimensional.

**Question:** Can both sit in one index and be queried using model A?

**Hint:** Not safely by default. Matching dimensionality does not mean compatible vector spaces; separate/migrate models and validate quality.

### Exercise 11: Chunk Cleanup

A document previously had 8 vector chunks; after an edit, it has only 5 chunks.

**Question:** Is upserting the 5 new vectors enough?

**Hint:** No. Clean up the 3 obsolete chunks or use active version manifests so old chunks are never returned.

### Exercise 12: Store Closed

A spatial index returns a store 200 m away, but its open status in the index is 10 minutes stale; the source database shows it closed.

**Question:** What should checkout rely on?

**Hint:** Query spatial indexes for candidates, but verify transactional availability against the authoritative source.

### Exercise 13: Spatial + Semantic

Find 10 shops within 1 km whose descriptions match "film camera repair," when the 1 km radius contains only 120 shops out of 5 million total.

**Question:** Which retrieval strategy is worth benchmarking?

**Hint:** Spatial/metadata-first followed by exact vector similarity over the 120 candidates fits well. Compare against filtered ANN on latency and relevance.

### Exercise 14: Index vs Graph

An application finds stores near a user, then finds suppliers linked to each store via `SUPPLIED_BY` edges.

**Question:** Does a spatial index automatically resolve supplier relationships?

**Hint:** No. The spatial index finds stores by location; graph traversal or relational lookups resolve linked suppliers.

### Exercise 15: Designing an Evaluation

A team reports "vector search returns top 10 in just 12 ms."

**Question:** Which metrics are still missing before concluding the system is good?

**Hint:** Recall@10, relevance, filter selectivity, p95/p99, RAM/index size, throughput, update/delete cost, model version, representative test data, and ACL verification.

### Exercise 16: Dropped Results From Post-Filtering

Global ANN top 100 filtered by `isOpen=true` and `distance<=2km` leaves only 2 records, even though 50 open stores exist in that area.

**Question:** Should you remove filters to reach 10 results?

**Hint:** No. Filters are mandatory requirements. Fix retrieval/filtering scope via geo-first, filtered ANN, or verified higher candidate counts—never return invalid business results.

## 33. Summary

**Spatial indexes** fit coordinate- and geometry-driven queries: proximity, containment, polygon intersections, bounding boxes, and geofences. Using them properly requires tracking **CRS, longitude/latitude order, distance units, geometry rules, and exact refinement**. Bounding boxes and cell coverings narrow candidates; they do not prove exact spatial relationships alone.

**Vector indexes** fit proximity queries in embedding spaces, especially semantic search and multimedia retrieval. ANN structures like HNSW, IVF, and PQ improve latency and scalability while trading off **recall, resource usage, and update overhead**. Match the metric to the embedding model, version embeddings, measure recall@k, and protect metadata filters/ACLs.

In NoSQL, both index families only deliver reliable value inside a **complete access path**: tenant scoping, status checks, authorization, partitioning, sorting, pagination, source synchronization, and deletion handling. For queries combining location and semantics, benchmark **spatial-first, filtered vector search, and hybrid retrieval** rather than assuming one index optimizes everything.

The most important principle is: **choose indexes based on query operations and required accuracy, not technology hype**. Enforcing geographic, authorization, and transactional correctness always matters more than getting an approximate candidate set quickly.
