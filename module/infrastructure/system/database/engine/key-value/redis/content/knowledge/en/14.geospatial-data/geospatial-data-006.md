# Limits of Geospatial Queries and When a Dedicated System Is Needed

> **Chapter:** Geospatial Data  
> **Scope:** Redis Open Source Geospatial based on Sorted Sets; evaluating suitability, geometric and query limitations, point-density performance, Redis Cluster, persistence, and Java integration. This lesson focuses on **architectural decisions** when choosing between Redis GEO and specialized geospatial systems.

Redis provides `GEOADD`, `GEOSEARCH`, `GEODIST`, `GEOPOS`, and `GEOHASH` to store coordinates and query **geographic points** near a center or inside a simple shape. They fit scenarios like "find stores near the user", "check whether a delivery point is within a service radius", or building a **high-speed geospatial index** alongside business data.

However, real-world geography involves more than point coordinates and crow-flies distances. Mapping systems also have to answer questions such as: "Does this point actually lie inside an administrative boundary polygon?", "Which road route can a driver take here?", "Which vehicle route intersects a restricted zone?", "What is the nearest result by driving time?", and "How many coordinate systems exist on Earth?". This is where Redis GEO must be distinguished from **spatial databases** and **routing engines**.

**Learning objectives:**

- Explain that Redis GEO stores points as a position-encoded Sorted Set, not a full GIS.
- Use `GEOADD`, `GEOSEARCH`, and `GEODIST` with accurate result semantics, recognizing coordinate limits.
- Explain why radius, bounding box, `COUNT`, `ANY`, and data density affect query quality and latency.
- Recognize scenarios Redis cannot solve: exact polygons, topology, spatial joins, routing, 3D maps, projections, or complex spatial data.
- Decide when to use Redis alone versus combining PostgreSQL/PostGIS, OpenSearch/Elasticsearch, or a routing engine.
- Design partitions/namespaces, position updates, TTL, geo indexes, and consistency with other data sources.
- Identify metrics, benchmark strategies, migration procedures, and controlled Java Jedis examples.

## 1. What Problems Does Redis GEO Solve?

In Redis, basic geospatial data consists of:

```text
GEO index key name: geo:stores:tenant42

member = "store:101"    longitude = 106.7000    latitude = 10.7700
member = "store:102"    longitude = 106.7050    latitude = 10.7760
member = "store:103"    longitude = 106.7160    latitude = 10.7840
```

A **member** represents one point within the same index. Redis encodes coordinates into a Sorted Set score and uses this structure to find regional candidates.

Redis GEO directly answers:

1. Which points lie within a 2 km radius around a coordinate?
2. Which points lie within a 4 km wide, 3 km high box around a center?
3. What is the approximate geographic distance between two stored members?
4. What coordinates are currently stored for a member?
5. Which points are nearest to the center within a simple area, by geographic distance?

Redis GEO **does not natively store** road networks, administrative boundaries, street topology, restricted zones, traffic conditions, or polygon vertices. You cannot treat a Redis radius as proof that a courier can reach every location inside that radius.

### 1.1. Common Operations

| Command | Responsibility | Notes |
| --- | --- | --- |
| `GEOADD` | Write member coordinates | Creates new or updates position; key is a Sorted Set |
| `GEOSEARCH` | Search members in circle or box | From a coordinate or stored member center |
| `GEOSEARCHSTORE` | Write GEO query results to destination key | Result key requires lifecycle/score-type management |
| `GEODIST` | Geographic distance between two members | Not driving distance |
| `GEOPOS` | Retrieve member coordinates | May have slight variance from encoding |
| `GEOHASH` | Return Redis geohash string for member | Do not assume 1:1 compatibility with all external geohashes |
| `ZREM` | Remove member from index | GEO uses Sorted Set, so ZSET commands apply |
| `ZCARD` | Count members in index | Index size is not the count of ready-to-serve points |

Examples below use Redis 6.2+ for `GEOSEARCH`. Legacy commands `GEORADIUS` and `GEORADIUSBYMEMBER` have been superseded by the modern `GEOSEARCH` API for many use cases; check server and client versions when upgrading.

## 2. How Redis Stores GEO Data Shapes Its Limits

Redis GEO is built on a **Sorted Set**. The member is a string identifier; the score holds a quantized/geohash-encoded position. Several properties follow from this design:

- **Each member has one position at a time** in a geo key. Calling `GEOADD` again for the same member updates its coordinates rather than keeping historical copies.
- **One GEO key resides on one Redis node/slot** in Cluster. Members of the same index are not automatically distributed across nodes by geographic region.
- **Search relies on the encoded geospatial index**, with a candidate-gathering phase in the bounding area followed by shape filtering. Latency therefore depends not just on final result count, but also on candidate density.
- **Coordinate precision is bounded** by the encoding; positions from `GEOPOS` may differ slightly from inputs. Do not use it as a store for ultra-high-precision surveying measurements.
- **Data is points only.** Redis does not model polygons/lines/roads, topological relationships, or multiple coordinate reference systems like a dedicated GIS.

### 2.1. Longitude and Latitude Bounds

Per standard Redis GEO coordinate bounds:

| Component | Valid Range |
| --- | --- |
| Longitude | `-180` to `180` degrees |
| Latitude | Approximately `-85.05112878` to `85.05112878` degrees |
| Argument order in `GEOADD` | **longitude then latitude** |
| Argument order with `FROMLONLAT` | **longitude then latitude** |

The latitude range does not cover regions very close to the North/South Poles. This is not a geospatial system supporting every point on Earth in every reference system.

In practice, a common mistake is swapping latitude/longitude order. When both numbers fall inside valid bounds, Redis may **accept** the command and store the point far from its true location—a more insidious bug than a server parameter error.

### 2.2. Demo Data Entry Example

All coordinates below are **synthetic learning data** and do not represent verified real-world store addresses:

```redis
GEOADD lab:geo:006:stores 106.7000 10.7700 store:101
GEOADD lab:geo:006:stores 106.7050 10.7760 store:102
GEOADD lab:geo:006:stores 106.7160 10.7840 store:103
ZCARD lab:geo:006:stores
GEOPOS lab:geo:006:stores store:101 store:102
```

For a new key, three inserts create three members; `ZCARD` returns `3`. Do not assert `GEOPOS` using exact coordinate string matching: due to quantization, results may vary in the last decimal digits.

```redis
GEOADD lab:geo:006:stores 106.7110 10.7790 store:102
GEOPOS lab:geo:006:stores store:102
ZCARD lab:geo:006:stores
```

After the update, `store:102` holds only **one** position (the new coordinates), and `ZCARD` remains `3`. If movement history is needed, Redis GEO alone does not retain prior records.

## 3. GEOSEARCH: Circles, Boxes, and Search Centers

Main syntax:

```redis
GEOSEARCH key
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius M|KM|FT|MI | BYBOX width height M|KM|FT|MI
  [ASC | DESC] [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

In Redis CLI, enter the command above on **one line**. The two center forms are:

- `FROMMEMBER member`: takes the center from the coordinates of a member stored in the same geo key.
- `FROMLONLAT longitude latitude`: takes the center from a coordinate pair supplied at query time.

The two region forms:

- `BYRADIUS radius unit`: circular area around the center, unit `M`, `KM`, `FT`, or `MI`.
- `BYBOX width height unit`: rectangular bounding box aligned with geographic longitude/latitude axes in Redis search, sized in the chosen unit; **not an arbitrary polygon**.

Example finding members within a 2 km radius around a synthetic center:

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM
```

Example retrieving coordinates and distance:

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM ASC WITHDIST WITHCOORD
```

With `WITHDIST`, distances appear in the search region's unit. `WITHCOORD` appends stored coordinates. When no extra options are requested, output is normally member IDs; the application can use those IDs to fetch details from another system.

### 3.1. How Do ASC and DESC Differ in Meaning?

- `ASC`: sorts by **ascending** distance from the center across matching candidates.
- `DESC`: sorts by **descending** distance.
- No sorting requested: do not rely on returned ordering to identify the "nearest point".

Even with `ASC`, "nearest" still means **nearest by Redis-calculated geographic distance**, not driving time, transit transfers, shipping cost, or actual reachability.

### 3.2. GEOSEARCHSTORE to Materialize Results

Results can be saved into another Sorted Set:

```redis
GEOSEARCHSTORE lab:geo:006:nearby lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM
ZCARD lab:geo:006:nearby
```

The `STOREDIST` option makes member scores in the destination key become **distances** in the query unit instead of encoded coordinate values. If `STOREDIST` is enabled, do not treat the result key as a **full geo index** for running all GEO commands as on the source.

```redis
GEOSEARCHSTORE lab:geo:006:distance-scores lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM STOREDIST
ZRANGE lab:geo:006:distance-scores 0 -1 WITHSCORES
```

Materialized result keys need separate TTL/retention management; generating thousands of temporary results without cleanup can bloat memory.

In Redis Cluster, `GEOSEARCHSTORE` involves both source and destination: you must check multi-key **hash slot** constraints. It cannot run across two arbitrary slots by default.

## 4. Geographic Distance Is Not a Road Route

`GEODIST` returns the geographic distance between two members on Earth's surface, using Redis's approximate distance model:

```redis
GEODIST lab:geo:006:stores store:101 store:102 KM
```

This is **nearest surface crow-flies distance**, not a route along the street network. In reality, two stores 700 meters apart across a river may require a multi-kilometer detour or take a long time during rush hour.

| Business Question | Answered by Redis GEO? | What Is Missing |
| --- | --- | --- |
| How far apart are two points geographically? | Yes, approximately via `GEODIST` | No road path |
| Which points lie within a 3 km radius? | Yes, via `GEOSEARCH BYRADIUS` | Ignores obstacles, entrances, one-way streets |
| Which store has the shortest driving time? | Not directly | Road graph, road speeds, traffic |
| Which warehouse can deliver within 15 minutes? | Not directly | Prep time, route, driver capacity |
| What polygon covers the 10-minute travel zone (isochrone)? | No | Routing engine / isochrone service |
| Does a vehicle route cross a restricted zone? | Not directly | Line/polygon geometry and spatial intersection |

A location search system can use Redis GEO as an **initial candidate filter**, then call a routing service to compute real distances/ETAs for a small set of candidates.

```mermaid
flowchart TD
    A[User coordinates] --> B[GEOSEARCH relatively broad radius]
    B --> C[Geographically nearby candidate list]
    C --> D[Check status and business filters]
    D --> E[Routing engine computes distance or ETA]
    E --> F[Sort by ETA, SLA, delivery rules]
    F --> G[Return results]
```

Never deduce "Redis nearest store = fastest store to reach" when the problem depends on road routing.

## 5. Limits on Geometry and Coordinate Systems

### 5.1. Redis GEO Works Primarily with Points

Redis GEO has no native structure to store a multi-vertex **Polygon**, polygons with interior holes, **MultiPolygons**, **LineStrings**, buffers, 3D geometries, or GIS-standard containment/touch/intersection predicates.

For example, a ward-level delivery zone is not a circle:

```text
        ┌──────────────┐
        │   Served     │
   ┌────┘    area      └──┐
   │                      │
   └─────────┐      ┌─────┘
             └──────┘
```

A `BYRADIUS` enclosing the area can include many points **outside** the true boundary. Neither is `BYBOX` equivalent to a "point-in-polygon" query.

For business-critical polygons, store geometries in a system supporting **point-in-polygon** and spatial indexes—such as PostGIS `ST_Contains`/`ST_Covers` with exact boundary semantics. Use Redis GEO only as a coarse pre-filter if helpful, and verify accurately downstream.

### 5.2. Polygon Boundaries Have Specific Semantics

In PostGIS, predicates differ semantically along boundaries. For example, `ST_Contains` and `ST_Covers` should not be interchanged blindly: if a point lies right on the edge, results can differ. Redis GEO offers no way to select topological relationships.

For areas governing authorization or boundary-based fees, **one meter of error** can cause business bugs. Choose coordinate systems, positional precision, boundary tests, and error-handling policies at a dedicated GIS layer.

### 5.3. Coordinate Systems, Projections, and Elevation

Redis GEO processes longitude/latitude within its supported range and lacks a general mechanism for declaring/transforming multiple coordinate systems such as EPSG:4326, local planar coordinates, geodetic datums, altitude, or 3D coordinates.

Specialized GIS systems support:

- Geometry/geography with SRIDs and coordinate transformations.
- Distance/area in the appropriate system, accounting for units and projection distortion.
- Point, MultiPoint, LineString, Polygon, MultiPolygon, and geometry collections.
- Spatial indexes for multi-dimensional data and spatial relationship operators.
- Overlays, clipping, intersection, buffering, polygon subdivision, and spatial joins.

**Never** feed meter coordinates from a local projection into `GEOADD` as if they were longitude/latitude. Transform them beforehand using a proper library/procedure.

### 5.4. Polar Regions, Date Line, and Global Boundaries

Redis limits latitude to roughly ±85.05112878°, making it unsuitable for representing locations close to the poles. For regions crossing the ±180° meridian (International Date Line), wide-area queries may require specialized boundary interpretation; do not assume a simple box returns all points cleanly on both sides.

If a global geospatial application demands high accuracy near the poles, across the Date Line, or over long distances, verify with spatial test suites and evaluate a dedicated GIS.

## 6. Performance Limits: Point Density Matters More Than Result Count

A common misconception is "asking for only `COUNT 10` means Redis only reads 10 points". That is not always true.

Redis uses a bounding area of the search shape to collect candidates, then checks distances/conditions. A dense city center can contain vast numbers of candidate points even when returning only 10 final results.

### 6.1. Thinking in Terms of the Candidate Set

```text
Points in GEO index:                1,000,000
Candidates in query bounding area:    150,000
Points actually inside the circle:    100,000
API results needed for display:            10
```

These numbers are illustrative. Actual cost depends on how Redis traverses its structures, region size, point density, query options, and sorting. Few returned results do not guarantee low query cost if the engine must scan many candidates to identify the nearest ones.

The `GEOSEARCH` documentation describes complexity in terms of elements within the bounding area and matching members; therefore, do not advertise all GEO queries as `O(log N)` independent of area and density.

### 6.2. COUNT and ANY: Trading Selection Guarantees for Performance

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 5 KM ASC COUNT 10
```

`COUNT 10` caps the requested result count. Combined with `ASC`, the goal is the nearest points by geographic distance in the search area. However, the server may still inspect many candidates before deciding the ordered output.

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 5 KM ASC COUNT 10 ANY
```

`ANY` lets Redis **stop searching earlier once enough matches are collected**, at the cost of no longer guaranteeing the **10 globally nearest points** in the region. If the goal is simply "a few reasonably close stores" and strict optimality is unnecessary, this can reduce cost. If minimum distance must be strictly respected, **do not use `ANY` as a promise of exact k-nearest results**.

Also test cases where fewer than `COUNT` results return because few points match, data changes concurrently, or application limits apply.

### 6.3. ASC/DESC and Huge Regions

Sorting the entire matching candidate set adds work. A query with a radius of thousands of kilometers covering nearly an entire urban index is no longer a meaningful "nearby search".

Performance practices:

1. Choose a business-appropriate maximum radius, e.g., 2–20 km for urban services, rather than leaving it unbounded.
2. Cap `COUNT`; evaluate `ANY` when any few choices suffice.
3. Measure sparse regions, dense regions, peak hours, and boundary points separately.
4. Consider splitting indexes by city, tenant, or business domain.
5. Measure server and client p95/p99 latencies, not just averages.
6. Avoid calling `GEOSEARCH` unnecessarily on every GPS update when only saving the latest location is needed.

**Do not hardcode one radius cap for every system**: urban courier services differ from intercity freight or maritime safety systems. Example numbers are only starting points for benchmarks.

## 7. Search Match Does Not Mean Business Eligibility

Redis GEO only knows **coordinates and members**. Crucial information lives outside the geospatial index:

- Whether the store is currently open.
- Stock availability, open slots, or order capacity.
- Whether it serves a specific delivery address.
- Driver state: online, busy, near shift end.
- Tenant permissions, commercial zones, SLA tiers.
- Pricing, ratings, accessibility, weather conditions.

A production system normally uses two layers:

```mermaid
flowchart LR
    A[Nearby lookup API] --> B[GEOSEARCH gets candidate IDs]
    B --> C[Read status from Redis Hash/source DB]
    C --> D[Filter permissions, stock, status]
    D --> E[Evaluate distance/ETA if needed]
    E --> F[Return top-N per business rules]
```

### 7.1. Post-Filtered Results May Fall Short of N

For example, `GEOSEARCH COUNT 10` finds 10 nearest points, yet after checking **currently open stores**, only 2 remain. That does not mean only 2 qualifying stores exist in the area; stores ranked 11th–20th might be open, simply unretrieved in the first pass.

Possible solutions:

- Over-fetch a controlled number of candidates, then filter; define when to widen batch/radius.
- Maintain separate GEO indexes per status group if update frequency and sync cost allow; mind consistency.
- Offload part of the predicate to a search/spatial engine capable of applying filters jointly with location.
- Bound search iterations/cost; never expand radius infinitely.

For the problem *"return the exact 10 nearest points **in stock**"*, fetching only the 10 nearest points **regardless of status** and filtering is an incomplete algorithm.

### 7.2. Never Trust Unauthenticated Member IDs or Tenants

If an API accepts `tenantId` from a query parameter and directly queries `geo:tenant:<tenantId>`, a user can tamper with the tenant and probe the existence of another tenant's locations. Derive tenant scope from an authenticated context and verify authorization before querying, especially when location data is sensitive.

## 8. Pagination and Continuously Updating State

`GEOSEARCH` supports `COUNT` yet **is not a general cursor/snapshot pagination API** for geographic results. Patterns like:

```text
Find N nearest → render page 1
Change radius or client-filter → render page 2
```

do not guarantee no duplicates, no gaps, or stable ordering when member locations mutate between queries.

### 8.1. Why Page 2 Results Shift

- Drivers move and update members via `GEOADD`.
- Stores pause operations and get removed via `ZREM`.
- Expanding radius changes the candidate set.
- Nearly equidistant points or quantized positions make order sensitive to processing details.
- After status filtering, the list can shrink below `COUNT` and vary over time.

If **consistent pagination** by distance and multiple filters is required, create a TTL-bounded versioned snapshot/candidate ID list or move to a system supporting snapshot/cursor queries. Snapshots must have memory limits, expiration, access control, and defined consistency targets.

### 8.2. Do Not Build "page=1000" by Scanning Nearly the Entire Region

If a client requests deep pages, re-running queries with a huge `COUNT` and slicing the tail in Java spikes bandwidth, heap, and CPU. Cap page depth or use an index/search engine strategy for deep-pagination use cases.

## 9. Real-Time Location Updates: Fast, Without History

Redis GEO fits **latest known location**:

```redis
GEOADD geo:drivers:active 106.7000 10.7700 driver:17
GEOADD geo:drivers:active 106.7010 10.7710 driver:17
```

Member `driver:17`'s coordinates are updated. Redis GEO does not store "which route the driver took", does not know the timestamp of the submitted location, and does not know which update is newer in business time.

### 9.1. Out-of-Order Packets

A device sends:

```text
Position A at 10:00:05
Position B at 10:00:10
```

If the request carrying B reaches Redis first and A arrives later due to network retries, plain `GEOADD` **writes back the stale position A**, even though the app wants the latest position by event timestamp.

Design requires:

1. Every update carries a trusted source timestamp/sequence.
2. Verify the incoming update is newer before writing, per agreed criteria.
3. Combine comparison and write atomically if possible in a script/Function, or store positions where conditional updates exist.
4. Handle duplicates, skewed device clocks, network drops, and failovers.
5. Monitor location freshness, not just membership in the GEO index.

If timestamp metadata resides in a Hash alongside the GEO key, two separate commands **are not automatically atomic**. Redis Cluster also requires same-slot placement for multi-key scripts.

### 9.2. Removing Inactive Locations

For example, when a driver goes offline or GPS events expire:

```redis
ZREM geo:drivers:active driver:17
```

`ZREM` removes the member from the GEO Sorted Set. However, Redis does not automatically expire individual members over time: normal TTL applies to the **entire key**. Using one geo key for all drivers and calling `EXPIRE geo:drivers:active 60` will **wipe the entire index after 60 seconds**, not expire idle drivers individually.

A common pattern is tracking per-driver timestamps/leases in an auxiliary Hash/Sorted Set with a cleanup worker that checks the **latest update time** before deleting. Under strict SLAs, do not assume every member in the GEO index is online; verify status and freshness before selection.

## 10. TTL, Eviction, and Recoverability

A Redis geo index is data in a Sorted Set and follows standard key lifecycle rules:

- `EXPIRE key seconds` applies TTL to the **whole geo key**, not individual members.
- Updating an existing key's member via `GEOADD` normally **does not refresh the TTL** of the whole key.
- If the geo key expires, all members disappear together.
- `ZREM` deletes a member; removing the last element can cause the key to vanish.
- Data can be dropped when Redis hits `maxmemory` under an eviction policy.
- Replication, AOF/RDB, and failover affect position durability just like other Redis data types.

**Do not rely on eviction as a geospatial data lifecycle mechanism.** If a point is evicted from the geo index, the service may omit an active location.

### 10.1. Authoritative Source of Truth

For relatively static stores, warehouses, and charging stations:

- Store authoritative coordinates and metadata in a database with transactions and backups.
- Treat Redis GEO as a **rebuildable read index/cache**.
- When coordinates change, update the authoritative source first, then emit events or run jobs to update Redis.
- Have reconciliation/rebuild mechanisms for disconnects, failovers, or version drift.

For moving locations, Redis can serve as the hot short-term location layer for requests, while still keeping an event/history store if audit trails are needed.

## 11. Redis Cluster: A GEO Key Still Lives on One Hash Slot

In Redis Cluster, each key maps to one **hash slot**. Because every member of `geo:stores:cityA` lives in **one Sorted Set key**, they all reside on one node at a time. Adding cluster nodes **does not automatically split** members of a hot geo key.

```text
geo:tenant42:cityA   -> one Redis key / one slot
geo:tenant42:cityB   -> one Redis key / one slot
geo:tenant43:cityA   -> one Redis key / one slot
```

Splitting by tenant, city, or region distributes load and caps cardinality per index. However, queries near the boundary between two cities/regions must inspect **both indexes**. Querying only cityA may miss a closer store belonging to cityB.

### 11.1. Partition Design Rules

One approach:

```text
geo:stores:{tenant42:regionA}
geo:stores:{tenant42:regionB}
geo:stores:{tenant42:regionC}
```

Placing distinct keys under distinct hash tags spreads them across slots; however, defining regions and handling **cross-boundary queries** must be orchestrated by the application.

To query a radius around a center near a border, the system must:

1. Determine all partitions that may intersect the search region.
2. Query all relevant partitions with appropriate concurrency/rate limits.
3. Aggregate member IDs and deduplicate.
4. Compute/normalize distances from the same center; re-sort if global top-N is needed.
5. Filter business criteria and handle partial failures/missing data.
6. Ensure updates moving from partition A to B do not cause permanent gaps or duplicates.

A cluster-aware client does not automatically turn separate geo keys into a **cluster-wide atomic-snapshot GEOSEARCH**.

### 11.2. Single-Key GEOSEARCH vs. Multi-Key GEOSEARCHSTORE

`GEOSEARCH` queries a single geo key and can be routed directly to that key's node. `GEOSEARCHSTORE` takes source and destination keys, obeying multi-key rules; it may require same-slot placement, and reading results afterward must distinguish geohash scores from `STOREDIST`.

**Never** place every geo index system-wide under one `{global}` hash tag just to store results easily; the hot slot/hot node risk is severe.

## 12. When Is Redis GEO Alone Reasonable?

A suitable use case usually exhibits most of these traits:

- Core data consists of **points** with an ID and one longitude/latitude pair.
- Queries mainly search within a radius/box, returning a few points near a center.
- Surface distance is adequate for **pre-filtering**; no road routes or exact polygons are needed.
- Index size and candidate density have been benchmarked under worst-case conditions.
- Bounds exist on radius, result count, and concurrent query rate.
- Persistence/TTL and index rebuild policies are defined.
- No spatial joins, projections, or deep pagination are required.
- A primary data source can supply metadata and validate integrity.

**Typical example:** a website displaying 5 demo stores near the user within 5 km, then fetching opening hours from the primary database. Here, Redis GEO serves as a simple index layer with very low latency when size and density fit.

### 12.1. Signs That "Redis GEO Is Not Enough"

| Sign | Hidden Problem | What to Evaluate |
| --- | --- | --- |
| Queries by complex ward/district boundaries | Requires point-in-polygon | PostGIS or spatial engine |
| Delivery routes must follow road networks | Requires road graph and routing | OSRM, Valhalla, GraphHopper, routing service |
| Selecting nearest point by **ETA** | Geographic distance is not travel time | Routing/traffic engine |
| Multiple polygons/lines needing intersects/clips/contains | Requires topology and spatial index | PostGIS |
| Text search + attribute filters + geo ranking | Requires full-text/multi-dimensional index | OpenSearch/Elasticsearch or suitable search engine |
| Multi-layer geographic aggregation, GIS analytics | Requires spatial join, projection, raster/vector | PostGIS / specialized GIS |
| Huge dense region with strict top-N | Candidate scan and sort can be costly | Partitioning, benchmarking, alternative engine |
| Deep/consistent pagination over mutating data | GEOSEARCH is not a general snapshot/cursor | Search/database with snapshots or pagination |
| Tracking routes and time-ordered events | One member holds only current position | Time-series/event store + spatial |
| Legal/cadastral location storage | Requires precision, SRID, and auditing | Specialized GIS/database with verification |

There is no universal threshold like "above 1 million points you must drop Redis" that fits every system. The deciding factors are **what the queries require, point density, SLAs, required accuracy, and data mutation rate**.

## 13. Choosing a Dedicated System by the Questions to Answer

### 13.1. PostgreSQL + PostGIS

Well suited when:

- You have points/lines/polygons/multipolygons and exact geometric relationships.
- Business data updates must happen transactionally with geometry.
- You run `ST_DWithin`, `ST_Intersects`, `ST_Contains`/`ST_Covers`, or spatial joins.
- You need GiST/SP-GiST indexes, SRIDs, and coordinate transformations.
- You want SQL filtering combining geography with inventory/tenant and other tables.

Illustrative SQL example with PostGIS:

```sql
-- Illustrative table: stores(id, tenant_id, active, location)
-- location has type geography(Point, 4326), with an appropriate spatial index.
SELECT id
FROM stores
WHERE tenant_id = 42
  AND active = TRUE
  AND ST_DWithin(
        location,
        ST_SetSRID(ST_MakePoint(106.7000, 10.7700), 4326)::geography,
        2000
      )
ORDER BY ST_Distance(
        location,
        ST_SetSRID(ST_MakePoint(106.7000, 10.7700), 4326)::geography
      )
LIMIT 10;
```

With `geography` in this example, the distance parameter is in **meters**. In PostGIS, `geometry` and `geography` differ in units, calculations, and indexing; do not blindly apply this syntax to a planar geometry column without handling SRIDs.

Appropriate indexes must be built and benchmarked against real queries. PostGIS does not natively solve **street routing** without road network data and suitable tools/extensions.

### 13.2. OpenSearch or Elasticsearch

Well suited when combining **full-text search, attribute filtering, and geographic criteria**:

- Searching by name, category, language, rating combined with `geo_distance`.
- Faceting, filtering, and custom ranking.
- Using `geo_point` or `geo_shape` types (capabilities depend on engine/version).
- Scaling search horizontally with distributed indexes.

Search engines have different indexing/refresh behavior, consistency guarantees, and operational models than transactional databases. **Never** assume a newly written document appears instantaneously in every search, nor treat a search index as the sole source of truth for payments or access control.

### 13.3. Dedicated Routing Engines

When the question is **travel path or arrival time**, you need a road network graph:

- **OSRM**, **Valhalla**, **GraphHopper**, or an appropriate routing service.
- Road geometry, turn/direction rules, vehicle restrictions, edge weights, and traffic updates.
- Route, distance/duration matrix, isochrone, and map-matching operations per engine capabilities.

A routing engine may require periodic map preprocessing and has its own limits. A common pattern is **combining Redis GEO and routing**: Redis finds a few dozen candidates, and the routing engine computes ETAs for that bounded set.

### 13.4. H3/S2 Spatial Cell Indexes

H3/S2 are spatial grid indexing tools for partitioning regions, grouping points, or sharding to locate candidates. They can assist shard design or neighborhood selection, but **cell codes themselves do not replace** exact point-in-polygon tests, road routing, or transactional databases.

Cell size selection must balance boundary misses, fan-out factor, and exact post-filtering cost. Never inspect only the center cell assuming it covers every point within a radius.

## 14. Architectural Comparison by Criteria

| Criterion | Redis GEO | PostGIS | OpenSearch/Elasticsearch | Routing Engine |
| --- | --- | --- | --- | --- |
| Primary data | Geo points in a Sorted Set key | Rich geometries and relational data | Search documents, geo_point/geo_shape | Road graphs and transit networks |
| Radius around a point | Yes | Yes | Yes | Usually not primary function |
| Complex polygons, spatial joins | Not directly | Strong | geo_shape/filter capabilities depending on engine | Not the focus |
| Complex metadata filtering with geo | Usually combined with other queries | SQL joins/filters | Query DSL, full-text, ranking | Not the focus |
| Route/ETA optimization | No | No built-in road routing | No built-in road routing | Yes |
| SRID / coordinate projection support | Limited | Full per PostGIS | Per engine mapping/features | Per map/engine data |
| Low-latency in-memory reads/writes | Strong when queries fit and data is in RAM | Depends on index/DB/cache | Depends on index/refresh | Depends on route graph and computation |
| Primary transactional data | Usually index/cache | Can be source of truth | Usually search index | Graph data for routing |
| Operations and cost | RAM, hot keys, persistence, sharding | DB tuning, spatial indexes, backups | Cluster/search index, shards/refresh | OSM/graph updates, routing infrastructure |

Do not decide from a generic "technology X is faster than Y" table. Test with real **data, density, query paths, and SLAs**.

## 15. Hybrid Architecture: Source Database + Redis GEO

A common design for nearby store lookup:

```mermaid
flowchart TD
    W[Admin updates store] --> DB[(Source Database)]
    DB --> E[Outbox or update event]
    E --> I[Geo index updater]
    I --> R[(Redis GEO)]
    API[Nearby API] --> R
    R --> IDs[Candidate IDs]
    IDs --> DB
    DB --> F[Filter tenant, active status, live data]
    F --> O[Return results]
```

### 15.1. Why Is a Synchronization Mechanism Needed?

Suppose the system writes `store:101` at position A to the database, then the Redis update event is lost. Redis keeps returning old position B. This is the **stale index** problem.

Options:

- Outbox/CDC with redelivery; the updater must be **idempotent**.
- Attach version/sequence numbers to updates so out-of-order events cannot overwrite newer coordinates.
- Periodic reconciliation comparing counts, checksums, or coordinate samples between Redis and DB.
- Repeatable, rate-limited index rebuild procedures without recklessly wiping the cluster.
- Index lag metrics from DB commit until Redis queries observe the new data.

### 15.2. Zero-Downtime GEO Index Migration

When changing schema or partitioning, you can:

1. Create a new versioned index, e.g., `geo:stores:v2:regionA`.
2. Backfill from the authoritative source, verify cardinality, and sample coordinates.
3. Dual-write new changes to both v1 and v2, or replay deltas from source by sequence.
4. Shadow-test queries: compare coverage, distances, and IDs.
5. Gradually shift read traffic to v2.
6. Once v1 has no writers/readers, clean up v1 safely (using `UNLINK` for large keys).
7. Keep a rollback window or rebuild capability if defects appear.

This procedure avoids deleting an actively queried geo key and losing all results during rebuild.

## 16. Java Jedis: Writing Locations and Inspecting GEO Data

Java example using Jedis against a **standalone test Redis**, with a configured `JedisPool` and no hardcoded passwords:

```java
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class GeoIndexService {
    private static final String KEY = "geo:stores:tenant42";
    private final JedisPool pool;

    public GeoIndexService(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public long putPoint(String member, double longitude, double latitude) {
        if (member == null || member.isBlank()) {
            throw new IllegalArgumentException("member required");
        }
        if (!Double.isFinite(longitude) || !Double.isFinite(latitude)
                || longitude < -180 || longitude > 180
                || latitude < -85.05112878 || latitude > 85.05112878) {
            throw new IllegalArgumentException("Unsupported geo coordinates");
        }

        try (Jedis jedis = pool.getResource()) {
            // GEOADD order is LONGITUDE, LATITUDE, MEMBER.
            // Return value normally counts newly added members (excluding updates).
            return jedis.geoadd(KEY, longitude, latitude, member);
        }
    }

    public double approximateDistanceKm(String memberA, String memberB) {
        try (Jedis jedis = pool.getResource()) {
            Double distanceKm = jedis.geodist(KEY, memberA, memberB,
                    redis.clients.jedis.args.GeoUnit.KM);
            if (distanceKm == null) {
                throw new IllegalArgumentException("One or both members missing");
            }
            return distanceKm;
        }
    }

    public long removePoint(String member) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.zrem(KEY, member);
        }
    }
}
```

Note that `geodist` overloads and enum/response types vary across Jedis versions; check your dependency and client docs during integration. The example aims to clarify coordinate rules, members, and connection lifecycle—not provide a complete routing or data-sync template.

### 16.1. Querying GEOSEARCH from Java

In Jedis versions supporting `GEOSEARCH`, the client typically offers parameter builders (e.g., `GeoSearchParam`) for center, area, sort, and count. Exact signatures change across versions, so below is **Java pseudocode** illustrating service flow:

```java
// Pseudocode - not verbatim compilable Java.
List<GeoResult> nearby = geoClient.search(
        key = "geo:stores:tenant42",
        center = LonLat(106.7000, 10.7700),
        radiusKm = 2.0,
        order = ASC,
        count = 50
);

List<String> ids = nearby.stream().map(GeoResult::member).toList();
List<Store> stores = sourceDatabase.loadAuthorizedActiveStores(ids);

// Do not assume post-filtered top-10 is top-10 of the entire dataset.
return rankAndLimit(stores, 10);
```

Specific example via Redis CLI:

```redis
GEOSEARCH geo:stores:tenant42 FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM ASC COUNT 50 WITHDIST
```

In production, specify how to **over-fetch and expand when post-filtering yields too few results** and handle partial errors if Redis or the source DB times out. Never turn raw Redis results directly into delivery commitments without verifying metadata and authorization.

## 17. Choosing Representative Test Data and Benchmarks

A benchmark of "10,000 uniformly distributed points, 1 km radius" does not prove the system handles "500,000 points packed downtown, 3 km radius". Create datasets representing all key cases:

| Case | What to Measure |
| --- | --- |
| Low density, small radius | Baseline latency and response speed |
| High density, small radius | Large candidate count despite narrow area |
| Very large radius | Worst-case CPU and candidate count |
| Center near partition border | Ability to avoid missing results in adjacent partitions |
| Points near radius/box edge | Positional error and boundary rules |
| Frequent updates to same member | Write throughput, lock/CPU/hot key, stale updates |
| `ASC COUNT n` queries | Nearest quality and sorting cost |
| `COUNT n ANY` queries | Latency difference and result optimality |
| High business filter rejection rate | Over-fetch volume and source DB reads |
| Redis failover or missing index | Fallback and rebuild paths |
| Cross-region / cross-tenant data | Partitioning, security, and fan-out risks |

Operational metrics:

- p50/p95/p99 **Redis GEOSEARCH** latency, overall API latency, and timeout rate.
- Member count per geo key (`ZCARD`), memory size (`MEMORY USAGE`), total RAM (`INFO memory`).
- Commands/sec, CPU, network I/O, Jedis pool wait, and Redis blocked/connected clients.
- Result quality: recall@N of post-filtered top-N, divergence from reference GIS/routing systems.
- Location freshness, sync lag, missing/duplicate points, out-of-order events.
- Fallback cost, routing engine call count, and under-fill rate.

Inspection commands:

```redis
ZCARD lab:geo:006:stores
MEMORY USAGE lab:geo:006:stores
INFO memory
INFO commandstats
SLOWLOG GET 10
```

`SLOWLOG` measures server-side command execution time, excluding network I/O and Java processing; always collect end-to-end application metrics too. Never run a massive GEO query in production just to "see if Redis survives".

## 18. Practice Lab: Seeing Redis GEO Limits Clearly

**Prerequisites:** Standalone Redis 6.2+ in a learning environment or authorized test database. All points and coordinates below are solely for the demo and do not confirm real business locations.

### 18.1. Adding Points and Measuring Distance

```redis
GEOADD lab:geo:006:lab 106.7000 10.7700 store:A
GEOADD lab:geo:006:lab 106.7030 10.7740 store:B
GEOADD lab:geo:006:lab 106.7150 10.7820 store:C
GEOPOS lab:geo:006:lab store:A store:B store:C
GEODIST lab:geo:006:lab store:A store:B KM
ZCARD lab:geo:006:lab
```

Expect `ZCARD = 3`, `GEOPOS` coordinates close to input, and `GEODIST` returning distance in km; do not demand exact equality to every decimal digit.

### 18.2. Searching by Radius and Sorting

```redis
GEOSEARCH lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM ASC WITHDIST WITHCOORD
GEOSEARCH lab:geo:006:lab FROMMEMBER store:A BYRADIUS 3 KM ASC COUNT 2 WITHDIST
```

Observe the distance ordering. `COUNT 2` caps returned members; it is not `OFFSET/LIMIT` for stably paginating through mutating data.

### 18.3. Trying BYBOX and COUNT ANY

```redis
GEOSEARCH lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYBOX 3 3 KM WITHDIST
GEOSEARCH lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM ASC COUNT 1 ANY
```

Compare member sets from both shapes. Do not assume two shapes return the same results because circle and box dimensions/boundaries differ. `ANY` is an optimization that can trade off global optimality; with only three lab points, the performance difference may be negligible.

### 18.4. Updating a Member's Location

```redis
GEOADD lab:geo:006:lab 106.7060 10.7760 store:A
GEOPOS lab:geo:006:lab store:A
ZCARD lab:geo:006:lab
```

Expected member count remains 3. There is no way to know the **position prior to the update** solely from one current geo key without storing history/events separately.

### 18.5. Storing Results and the STOREDIST Difference

```redis
GEOSEARCHSTORE lab:geo:006:output lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM
ZCARD lab:geo:006:output

GEOSEARCHSTORE lab:geo:006:distances lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM STOREDIST
ZRANGE lab:geo:006:distances 0 -1 WITHSCORES
```

With `STOREDIST`, scores carry distance semantics. Do not reuse those scores as geohashes/coordinates in subsequent GEO operations.

### 18.6. Limits to Note After Practice

Answer for yourself:

1. Can driving time be inferred from `GEODIST`?
2. Does updating a member three times in one GEO key keep three historical positions?
3. Is searching inside `BYBOX` equivalent to "lying inside an arbitrary administrative polygon"?
4. If 100 points lie in range yet only 5 are open, is `COUNT 5` before filtering sufficient to find the 5 nearest **open** points?
5. If 500,000 points cluster within a 2 km radius, does `COUNT 10` force Redis to inspect only 10 candidates?
6. In Cluster, can one geo key automatically spread its members across multiple nodes?
7. When filtering points by exact polygons is needed, which family of PostGIS functions should be used?
8. When road travel time is needed, what component must be added?

### 18.7. Cleaning Up Only Study Data

```redis
UNLINK lab:geo:006:stores lab:geo:006:nearby
UNLINK lab:geo:006:distance-scores lab:geo:006:lab
UNLINK lab:geo:006:output lab:geo:006:distances
```

Delete only keys created by this lesson in the test Redis instance. Never run `FLUSHALL` or `FLUSHDB` in shared environments, and never delete geo keys belonging to other tenants.

## 19. Scenario Questions and Suggested Answers

**Question 1.** A food delivery service wants "10 restaurants that can deliver to the customer within 20 minutes". Is Redis GEOSEARCH `ASC COUNT 10` sufficient?

**Question 2.** Redis holds two stores 400 m apart on opposite sides of a river, with the nearest bridge 5 km away. Does `GEODIST` identify which store delivers faster?

**Question 3.** An authorized delivery zone is a MultiPolygon with holes and legal boundaries. Does `BYBOX` give accurate enough results? What solution should be used?

**Question 4.** A city GEO index holds 2 million points, mostly concentrated downtown. Why is `COUNT 5` not guaranteed to make the query O(5)?

**Question 5.** A Redis Cluster has 12 nodes, yet only one `geo:drivers:all` key. Does adding nodes automatically distribute members within that key?

**Question 6.** A driver reports a new position at 10:02, then an older 10:01 record arrives late. How does `GEOADD` behave without sequence checks?

**Question 7.** A `GEOSEARCH COUNT 10` query returns 10 stores, only 3 of which are open. Can you conclude only 3 stores are open within the search radius?

**Question 8.** When should PostGIS replace Redis GEO? When should a routing engine be used? Give an example for each.

**Question 9.** What do the scores mean in a key produced by `GEOSEARCHSTORE ... STOREDIST`? Can it be used like a normal geo index?

**Question 10.** A geo key has a 10-minute TTL. Does calling `GEOADD` to update a member at minute 9 automatically extend the entire key's TTL?

**Suggested answers:** (1) Not yet; restaurant status, capacity, routing/ETA, and SLA are needed. (2) No; surface distance differs from road route. (3) No; use PostGIS with polygons and appropriate predicates, handling boundary semantics. (4) Redis may inspect many candidates and sort/filter by distance. (5) No; one key belongs to one slot/node at a time. (6) Overwrites the newer position with the old one if the late event arrives later; requires version/timestamp and conditional updates. (7) No; other eligible points may lie beyond the first 10 candidates. (8) PostGIS for polygons/spatial joins; routing for road paths/ETAs. (9) Score is distance in query units, not geohash; do not use as a standard GEO index. (10) No; in-place updates do not reset the whole key's TTL by default.

## References

- [Redis Geospatial indexes — geospatial data overview](https://redis.io/docs/latest/develop/data-types/geospatial/)
- [Redis GEOADD — valid coordinates, storing/overwriting positions](https://redis.io/docs/latest/commands/geoadd/)
- [Redis GEOSEARCH — circles, boxes, COUNT/ANY, and complexity](https://redis.io/docs/latest/commands/geosearch/)
- [Redis GEOSEARCHSTORE — saving results and STOREDIST](https://redis.io/docs/latest/commands/geosearchstore/)
- [Redis GEODIST — distance between members](https://redis.io/docs/latest/commands/geodist/)
- [Redis GEOPOS — member coordinates](https://redis.io/docs/latest/commands/geopos/)
- [Redis GEOHASH — geohash representation](https://redis.io/docs/latest/commands/geohash/)
- [Redis ZREM — removing members from Sorted Set/GEO index](https://redis.io/docs/latest/commands/zrem/)
- [Redis EXPIRE — key-level TTL](https://redis.io/docs/latest/commands/expire/)
- [Redis Cluster specification — hash slots and multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [PostGIS documentation — spatial types and predicates](https://postgis.net/documentation/)
- [OpenSearch geospatial search documentation](https://docs.opensearch.org/latest/query-dsl/geo-and-xy/)
- [OSRM — routing engine](https://project-osrm.org/)
- [Valhalla — routing engine](https://valhalla.github.io/valhalla/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)

**Key Takeaways:** Redis GEO excels when you need to **store and query points by radius/box in memory**, with a manageable index and geographic distance requirements. When you need **exact polygons/topology, spatial joins, multiple coordinate systems, routes/ETAs, multi-dimensional filtering, and complex distributed queries**, choose PostGIS, a search engine, or an appropriate routing engine—or pair them with Redis GEO as a fast candidate-retrieval layer.
