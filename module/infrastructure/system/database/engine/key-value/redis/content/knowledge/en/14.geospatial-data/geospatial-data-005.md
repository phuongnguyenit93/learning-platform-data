# Finding Nearby Objects and Combining Business Attributes in Redis

## 1. The Problem: "Nearest" Is Not Always "Most Suitable"

Redis provides a group of *geospatial* commands to find objects by coordinates, radius, or rectangular bounding box. This is a useful tool for Java applications such as finding stores, pickup points, drivers, charging stations, or service facilities.

However, the **geographically nearest** object does not always satisfy **business conditions**: a store may be closed, a driver may be busy, a charging station may have no free slots, inventory may be zero, or a location may not be authorized to serve the current user.

Within the `DATABASE_ENGINE_KEY_VALUE_REDIS` module covering Redis Strings, Hashes, Sets, Sorted Sets, Streams, TTL, persistence, replication, clustering, Java clients, and performance, this lesson focuses on **combining a GEO index with business metadata** to find the right objects to serve.

**Running example:** An API must return at most 5 pickup points within a 3 km radius of the customer's location, matching `active=1`, `service=pickup`, and `free_slots>0`, sorted by ascending distance.

```text
User coordinates
       |
       v
GEOSEARCH: IDs + distance (candidate set)
       |
       v
Read Hash / Set / business database
       |
       v
Filter open, right service, available slots, authorized
       |
       v
Eligible results, capped at N, distance + metadata
```

### What You Should Know After This Lesson

1. Store coordinates with `GEOADD`, read with `GEOPOS`, and find nearby objects with `GEOSEARCH`.
2. Use the proper **longitude then latitude** order, distance units, and valid coordinate ranges.
3. Distinguish `FROMLONLAT`, `FROMMEMBER`, `BYRADIUS`, and `BYBOX`.
4. Understand `COUNT`, `ANY`, `ASC`, `WITHDIST`, `WITHCOORD`, and `GEOSEARCHSTORE`.
5. Avoid insufficient results after post-filtering (*under-fill*), and know when to partition GEO indexes.
6. Handle consistency between location and metadata, continuous updates, access control, and Redis Cluster.
7. Design Java/Lettuce adapters, batching, latency bounds, and handling results that drift over time.

## 2. The GEO Data Model and Coordinates

Redis GEO is stored on top of a **Sorted Set (ZSet)**: each member's coordinates are encoded as a geohash in the ZSet score.

```text
Key: geo:pickup:city-a       TYPE = zset
  pickup-001 -> (longitude, latitude)
  pickup-002 -> (longitude, latitude)
  pickup-003 -> (longitude, latitude)

Key: pickup:001:meta         TYPE = hash
  active: "1"
  service: "pickup"
  free_slots: "2"
```

| Component | Meaning |
|---|---|
| GEO key | A geographic index holding multiple members, mapped to **one** Redis hash slot |
| GEO member | Unique object ID within an index, e.g. `pickup-001` |
| GEO score | Encoded location value, **not** km or a quality score |
| Metadata key | Hash containing status, capacity, permissions, or service type |
| Search result | Member ID and optional distance/coordinates, requiring post-filtering afterward |

Never use `ZINCRBY` on a GEO index to boost a reputation score, because it alters the geohash score and corrupts coordinates. If you need a business ranking score, store it in a Hash or a separate ZSet.

### 2.1. Longitude First, Latitude Second

```text
GEOADD key longitude latitude member
```

- **Longitude**: from -180 to 180 degrees.
- **Latitude**: approximately from -85.05112878 to 85.05112878 degrees under Redis GEO encoding.
- Data uses WGS-84 longitude–latitude coordinates; do not pass pixel map X/Y axes without conversion.

Redis restricts latitude to less than ±90°, so certain near-polar coordinates cannot be added. Swapping longitude and latitude can produce wrong results or errors, even when both numbers happen to fall within valid bounds.

### 2.2. Precision and Distance

Coordinates are encoded and quantized; decimal numbers read back via `GEOPOS` may not match every written digit exactly. Redis estimates **geographic distance**, not driving time, street routes, traffic, or shipping fees.

An object 500 m away as the crow flies may require a longer trip. If your application needs ETA/routing, call a routing engine after Redis narrows down the candidate list.

## 3. GEOADD, GEOPOS, GEODIST, and ZREM

Create **synthetic points** for learning; do not treat them as real business addresses:

```bash
redis-cli DEL lab:geo:pickup:all
redis-cli GEOADD lab:geo:pickup:all 106.70098 10.77689 pickup-001
redis-cli GEOADD lab:geo:pickup:all 106.70450 10.77850 pickup-002
redis-cli GEOADD lab:geo:pickup:all 106.71120 10.78000 pickup-003
redis-cli GEOADD lab:geo:pickup:all 106.73000 10.79000 pickup-004

redis-cli TYPE lab:geo:pickup:all
redis-cli ZCARD lab:geo:pickup:all
redis-cli GEOPOS lab:geo:pickup:all pickup-001 pickup-003 unknown
redis-cli GEODIST lab:geo:pickup:all pickup-001 pickup-002 km
```

Logical output:

- `TYPE` returns `zset`; `ZCARD` returns `4`.
- `GEOPOS` returns **longitude/latitude** pairs for present members, null for `unknown`.
- `GEODIST` returns the distance between the two members in `km`, null if either member is missing.

Calling `GEOADD` again with the same member and new coordinates **updates its location** rather than creating a second member:

```redis
GEOADD lab:geo:pickup:all 106.70500 10.77880 pickup-002
GEOPOS lab:geo:pickup:all pickup-002
ZCARD lab:geo:pickup:all
```

`ZCARD` remains 4. The default return value of `GEOADD` is the **number of newly added members**, not moved members. The `CH` option changes the count semantics to include updates; `NX`/`XX` control insert-only vs. update-only behavior when supported by command and version.

Delete an object from the index with:

```redis
ZREM lab:geo:pickup:all pickup-004
```

If metadata `pickup-004` still exists while the GEO member is deleted, the object **will not appear in searches**. After this example, you can re-add it via `GEOADD` as shown initially.

## 4. GEOSEARCH: Searching by Radius or Rectangle

Starting in Redis 6.2, `GEOSEARCH` has the form:

```text
GEOSEARCH key
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius m|km|ft|mi | BYBOX width height m|km|ft|mi
  [ASC|DESC] [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

You must choose **one center specification** and **one region specification**. Each option serves a specific need:

| Option | Purpose |
|---|---|
| `FROMLONLAT lon lat` | Center is a customer coordinate or passed-in point |
| `FROMMEMBER id` | Center is the stored coordinate of a member |
| `BYRADIUS 3 km` | Search inside a circle of radius 3 km |
| `BYBOX 2 3 km` | Search inside a rectangle 2 km wide, 3 km high |
| `ASC` | Sort by ascending distance |
| `DESC` | Sort by descending distance |
| `COUNT n` | Limit the number of geographic results returned |
| `ANY` | May stop early once enough candidates are found; does not guarantee the globally nearest set in range |
| `WITHDIST` | Include distance from center |
| `WITHCOORD` | Include longitude/latitude coordinates |
| `WITHHASH` | Include internal geohash, useful for debugging |

### 4.1. 2 km Radius Around a User

```bash
redis-cli GEOSEARCH lab:geo:pickup:all FROMLONLAT 106.70100 10.77700 BYRADIUS 2 km ASC COUNT 20 WITHDIST WITHCOORD
```

Redis returns members in range, from nearest to farthest, with distances in **km**. Do not hardcode "exact" distance figures in tests without verifying against the server, since geohash quantization introduces small differences.

### 4.2. Searching Around a Member

```redis
GEOSEARCH lab:geo:pickup:all FROMMEMBER pickup-001 BYRADIUS 1 km ASC WITHDIST
```

The center is the current position of `pickup-001`. The center member itself may appear in results at distance 0. If you only want to find **other objects**, drop the center member during post-filtering, and remember that `COUNT` may have one slot "occupied" by the center itself.

If the specified center member does not exist, Redis cannot determine the center and returns an error; this differs from a valid query that simply finds no objects in range.

### 4.3. Searching by Rectangle

```redis
GEOSEARCH lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYBOX 2 3 km ASC WITHDIST
```

This is a rectangle 2 km wide and 3 km high, **not** a circle of radius 2 or 3 km. A rectangle can be useful when a map displays a viewport, but it does not natively understand boundary polygons, roads, or complex service-area borders.

### 4.4. Distance Units

Redis accepts `m` (meters), `km` (kilometers), `ft` (feet), and `mi` (miles). With `WITHDIST`, distances are returned in the **unit of the query command**. Java applications should standardize units in the domain layer—e.g., always storing/returning meters—and convert only at the Redis boundary.

## 5. COUNT, ANY, and the Risk of Returning Too Few Valid Results

Suppose the API wants to return the **5 nearest locations with available slots**. The command:

```redis
GEOSEARCH lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYRADIUS 5 km ASC COUNT 5 WITHDIST
```

knows only the **5 geographically nearest locations**. Redis has not checked `active`, `service`, or `free_slots`.

Consider synthetic data:

| GEO Rank | Point | Synthetic Distance | Attributes |
|---:|---|---|---|
| 1 | P1 | 100 m | Closed |
| 2 | P2 | 200 m | No slots left |
| 3 | P3 | 300 m | Wrong service type |
| 4 | P4 | 400 m | Eligible |
| 5 | P5 | 500 m | Closed |
| 6 | P6 | 600 m | Eligible |
| 7 | P7 | 700 m | Eligible |

*This is an illustrative table, not lab-measured distances.*

If you fetch `COUNT 5` and then filter, only **P4** remains. Yet P6 and P7 also qualify and lie within the radius. This is **under-fill**: fewer results than requested even though eligible objects exist.

### 5.1. Over-Fetching Candidates and Expanding

A practical strategy:

1. `K = 5` is the number of results the user wants.
2. Fetch the first `C = 20` geographic candidates using `ASC COUNT 20 WITHDIST`, **without `ANY`**.
3. Read metadata in batches and filter.
4. If K results are found, return K results in distance order.
5. If fewer than K remain, increase C (e.g., 40, 80, capped at 200), re-run, and skip already examined IDs.
6. When candidates run out or a budget/timeout is hit, return fewer than K with an explicit partial-result policy.

`GEOSEARCH` does not provide convenient offset-style pagination in nearest-first order. Increasing COUNT and re-running can re-fetch substantial data; cap total cost. Never loop indefinitely trying to reach K.

**Correctness limit:** if `ASC COUNT C` returns the top-C nearest per Redis criteria, after post-filtering the retained objects remain ordered from nearest to farthest within the *examined set*. However, when fewer than K are found, you cannot conclude no eligible points exist beyond top-C. If the index or metadata changes between rounds, the combined result is also not an atomic snapshot.

### 5.2. Do Not Use ANY When the Contract Demands "Nearest"

`COUNT n ANY` allows Redis to stop once enough results are found, cutting cost in some workloads, yet it **may fail to pick the n nearest candidates in range**. Adding `ASC` does not turn an early-terminated candidate set into a global top-n.

If the business only needs "quickly find a few points within radius", `ANY` may fit; if it needs "the strictly nearest points", avoid it.

## 6. Combining Hashes and Sets for Attribute Filtering

Separate the index and metadata:

```text
lab:geo:pickup:all        -> ZSet GEO, member ID + coordinates
lab:geo:meta:pickup-001   -> Hash status, service, capacity ...
lab:geo:meta:pickup-002   -> Hash status, service, capacity ...
```

Create sample metadata:

```bash
redis-cli HSET lab:geo:meta:pickup-001 active 1 service pickup free_slots 2
redis-cli HSET lab:geo:meta:pickup-002 active 1 service pickup free_slots 0
redis-cli HSET lab:geo:meta:pickup-003 active 0 service pickup free_slots 3
redis-cli HSET lab:geo:meta:pickup-004 active 1 service delivery free_slots 5
```

Condition:

```text
eligible =
    active == "1"
    AND service == "pickup"
    AND free_slots > 0
```

`GEOSEARCH` **does not natively support** clauses like `WHERE active = 1 AND free_slots > 0` across external Hashes. The application reads GEO results, then reads metadata and filters by rules.

### 6.1. Two-Stage Query Pipeline

```mermaid
flowchart TD
    A["Receive lon, lat, radius, limit"] --> B["Validate coordinates and limits"]
    B --> C["GEOSEARCH: member IDs + WITHDIST"]
    C --> D["Batch/pipeline HMGET metadata"]
    D --> E{"Meets business criteria?"}
    E -- No --> F["Discard candidate"]
    E -- Yes --> G["Keep ID, distance, metadata"]
    F --> H{"Reached limit or budget exhausted?"}
    G --> H
    H -- Not yet --> I["Increase candidate count to fetch"]
    I --> D
    H -- Yes --> J["Return results"]
```

Reading one Hash:

```redis
HMGET lab:geo:meta:pickup-001 active service free_slots
```

`HMGET` reads **multiple fields of a single Hash key**, not multiple Hash keys at once. For hundreds of members, pipeline multiple `HMGET` calls to cut round-trips; a pipeline **does not** become a transaction or a point-in-time snapshot.

### 6.2. Missing Metadata and Invalid States

If a GEO index contains a member whose metadata key is missing, that indicates a sync bug, eviction, TTL expiry, or migration issue. Never assume a missing `active` field means "currently active". For permissions or service eligibility, **fail closed for that candidate**, emit metrics, and run reconciliation.

If `free_slots` holds a non-numeric string, log a schema error rather than silently parsing it as 0 and masking the bug. If business rules allow a fallback, that policy must be explicitly defined and tested.

### 6.3. Sets as Auxiliary Indexes

You can maintain:

```redis
SADD lab:geo:active pickup-001 pickup-002 pickup-004
SADD lab:geo:service:pickup pickup-001 pickup-002 pickup-003
```

After GEOSEARCH returns candidates, use `SISMEMBER` or appropriate batch checks on these Sets. However, Redis GEOSEARCH does not automatically execute `SINTER` with a GEO index into a conditional spatial filter. Sets serve as an **auxiliary filter/candidate step**, not a substitute for understanding distance ordering.

## 7. Pre-Filtering with Multiple GEO Indexes vs. Post-Filtering

| Design | When Appropriate | Trade-off |
|---|---|---|
| **One shared GEO index + post-filtering** | Flexible conditions, modest data, high pass rate | May inspect many ineligible candidates |
| **GEO index by service type** | Relatively stable categories like pickup/delivery | Changing category requires updating/removing old index |
| **GEO index holding only active items** | Low active ratio requiring pre-filtering | Every active state change must sync GEO |
| **GEO + Hash + auxiliary Sets** | Many flags and mutable metadata | No native atomic JOIN query |
| **Dedicated multi-attribute search engine** | Complex predicates, low pass rate, multi-dimensional search | Higher operational and sync complexity |

### 7.1. Static Partitioning

Example:

```text
geo:city-a:pickup
geo:city-a:delivery
geo:city-a:charging
```

When pickup is needed, query `geo:city-a:pickup`. This cuts service post-filtering, though a store changing types or offering multiple services must be updated consistently across indexes.

### 7.2. Dynamic State Should Usually Be Post-Filtered

`free_slots` and `available` change constantly. Moving members between an "available" GEO index and a "full" GEO index on every slot change increases write traffic and stale-index risk. Usually it is better for GEO to hold **positions and relatively stable groups**, metadata to hold dynamic state, and queries to post-filter.

If only 1% of candidates qualify, post-filtering can be very expensive—requiring inspection of hundreds or thousands of candidates to find a few matches. In that case, evaluate a dedicated eligible index or a multi-attribute query engine based on benchmarks rather than fixed rules of thumb.

## 8. GEOSEARCHSTORE: Storing Intermediate Candidates

`GEOSEARCHSTORE` writes geographic query results into a destination Sorted Set:

```text
GEOSEARCHSTORE destination source
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius unit | BYBOX width height unit
  [ASC|DESC] [COUNT count [ANY]] [STOREDIST]
```

Example:

```redis
GEOSEARCHSTORE lab:geo:nearby:temp lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYRADIUS 3 km ASC COUNT 20
ZCARD lab:geo:nearby:temp
```

In default mode, the destination key contains the selected members with **GEO position-encoded** scores. You can run compatible geospatial commands on this result set. However, `GEOSEARCHSTORE` **does not** query `active` or `free_slots` from external Hashes.

### 8.1. STOREDIST Turns Scores into Distances

```redis
GEOSEARCHSTORE lab:geo:distance:temp lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYRADIUS 3 km ASC COUNT 20 STOREDIST
ZRANGE lab:geo:distance:temp 0 -1 WITHSCORES
```

With `STOREDIST`, scores in the destination key become the **distance from the center** in the query unit (km in this example), **not coordinate geohashes**. The destination key is now a ZSet sorted by distance score and should not be used as a GEO index with valid coordinates.

| Storage Mode | Destination Score | Suitable Use Case |
|---|---|---|
| Without `STOREDIST` | Encoded coordinates | Geographic subset available for further location queries |
| With `STOREDIST` | Distance from center | Rank or select by distance values |

**Operational notes:**

- Destination is a newly written/replaced key; never use a shared name across concurrent requests that could overwrite each other's results.
- Temporary keys consume RAM and **have no automatic TTL** just because you intend them to be "temporary"; the application must set expiry/cleanup, accounting for crashes between GEOSEARCHSTORE and EXPIRE.
- On Redis Cluster, source and destination of a multi-key command must satisfy the **same hash slot** constraint.
- Redis does not automatically keep a temporary result key reflecting the latest positions/metadata after the source updates.
- `COUNT` is still applied before business filtering; `GEOSEARCHSTORE` does not solve under-fill.

If you only need to return top-N in a single Java request, **direct GEOSEARCH followed by post-filtering** is usually cleaner than creating a temporary Sorted Set on every search. GEOSEARCHSTORE makes more sense when an intermediate candidate set must genuinely be reused and has a clear TTL policy.

## 9. Java/Lettuce: Separating GEO Search and Metadata Filtering

Different Lettuce/Jedis versions provide different geospatial APIs and command builders. To keep the focus on business logic, the example below models an application-implemented **GeoIndexPort** backed by GEOSEARCH (not a built-in Lettuce class). Reading Hashes uses Lettuce's `RedisCommands<String,String>`.

### 9.1. Data Contracts

```java
record GeoCandidate(String id, double distanceKm) {}

record PickupResult(
        String id,
        double distanceKm,
        int freeSlots
) {}

interface GeoIndexPort {
    // Adapter calls:
    // GEOSEARCH key FROMLONLAT lon lat BYRADIUS radiusKm km
    // ASC COUNT count WITHDIST
    // Do not use ANY when nearest is required.
    java.util.List<GeoCandidate> findNearest(
            double longitude, double latitude,
            double radiusKm, int count);
}
```

Adapter conventions:

- ID must be the exact returned member, not renamed from `GEOPOS` results.
- Distance is a finite number in km; never use it as a road ETA.
- Returned list is ordered by **ascending distance**, with deterministic tie-breaking if needed.
- Redis timeouts, ACL errors, and schema errors must throw exceptions, **not** collapse into an empty list.
- `count` must be bounded at the data access layer to prevent oversized responses.

### 9.2. Filtering and Over-Fetching Service Example

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class NearbyPickupService {
    private final GeoIndexPort geo;
    private final RedisCommands<String, String> redis;

    public NearbyPickupService(GeoIndexPort geo,
                               RedisCommands<String, String> redis) {
        this.geo = geo;
        this.redis = redis;
    }

    public List<PickupResult> search(
            double lon, double lat, double radiusKm, int limit) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180 || lon > 180
                || lat < -85.05112878 || lat > 85.05112878) {
            throw new IllegalArgumentException("invalid coordinates");
        }
        if (!Double.isFinite(radiusKm)
                || radiusKm <= 0 || radiusKm > 20) {
            throw new IllegalArgumentException("invalid radius");
        }
        if (limit < 1 || limit > 20) {
            throw new IllegalArgumentException("limit must be 1..20");
        }

        int candidateCount = Math.min(20, limit * 4);
        final int maxCandidates = 200;
        List<PickupResult> matches = new ArrayList<>();
        Set<String> examined = new HashSet<>();

        while (true) {
            List<GeoCandidate> candidates =
                    geo.findNearest(lon, lat, radiusKm, candidateCount);

            for (GeoCandidate candidate : candidates) {
                if (!examined.add(candidate.id())) {
                    continue;
                }
                String key = "lab:geo:meta:" + candidate.id();
                String active = redis.hget(key, "active");
                String service = redis.hget(key, "service");
                String freeSlotsText = redis.hget(key, "free_slots");

                if (!"1".equals(active) || !"pickup".equals(service)
                        || freeSlotsText == null) {
                    continue;
                }
                final int freeSlots;
                try {
                    freeSlots = Integer.parseInt(freeSlotsText);
                } catch (NumberFormatException ex) {
                    // Emit data quality metric/log in real implementation.
                    continue;
                }
                if (freeSlots > 0) {
                    matches.add(new PickupResult(
                            candidate.id(), candidate.distanceKm(), freeSlots));
                    if (matches.size() == limit) {
                        return matches;
                    }
                }
            }

            if (candidates.size() < candidateCount
                    || candidateCount >= maxCandidates) {
                return matches;
            }
            candidateCount = Math.min(candidateCount * 2, maxCandidates);
        }
    }
}
```

This example uses a lab namespace and straightforward `HGET` calls for clarity. **Do not treat this as production-ready code**:

- Each candidate makes three sequential `HGET` calls; production code should use `HMGET` per key and **pipeline/batch** across keys to reduce round-trips.
- When GEO/metadata mutates between rounds, the list is not an atomic snapshot.
- You need an overall deadline, cancellation, metrics for COUNT expansions and candidates examined, and a partial-result policy.
- IDs must be normalized and validated before appending to a key prefix. Never let untrusted member IDs access keys outside the allowed namespace.
- `free_slots` is only an **observed value**, not a reservation. When the user places a booking, check and update capacity atomically in the authoritative source.

### 9.3. Why Does the Code Have an Examined Set?

When `COUNT` increases from 20 to 40, the application re-runs the same GEO query and can receive the first 20 IDs again. The `examined` set deduplicates them; assuming the index did not change and ANY is not used, increasing-distance order is preserved while expanding.

However, if a candidate's metadata flips from ineligible to eligible during expansion, the code above **does not re-check already examined IDs**. This is a trade-off of querying live mutable data. Do not claim the output is an exact point-in-time global top-K without a consistent snapshot.

### 9.4. Batching Metadata Reads

```redis
HMGET lab:geo:meta:pickup-001 active service free_slots
```

`HMGET` returns field values in order for **one Hash key**. To read multiple Hash keys, issue multiple commands via pipelining/async or choose another metadata layout. On Cluster, the client routes each command to the primary owning that key's slot. **Pipelining reduces network overhead, not atomicity.**

## 10. Synchronizing the GEO Index and Business Attributes

An application might update two places:

```text
GEOADD geo:pickup:city-a lon lat pickup-001
HSET pickup:001:meta active 1 service pickup free_slots 2
```

If these two commands are separate, a failure in between can create a **GEO orphan** (index has member, metadata missing) or a **metadata orphan** (Hash exists, GEO missing). Concurrent clients querying between steps can observe a partial state.

### 10.1. Same Redis and Same Slot: Atomic Script

If both keys share a hash slot in Redis Cluster, a Lua script or Redis Function can update both GEO and metadata together:

```text
geo:{city-a}:pickup
meta:{city-a}:pickup-001
```

Illustrative script; both keys in `KEYS` must map to the same slot when running on Cluster:

```lua
-- KEYS[1] = GEO index
-- KEYS[2] = Hash metadata
-- ARGV[1] = member ID
-- ARGV[2] = lon
-- ARGV[3] = lat
-- ARGV[4] = active: "0" or "1"
-- ARGV[5] = update timestamp
local id = ARGV[1]
local lon = tonumber(ARGV[2])
local lat = tonumber(ARGV[3])
if not id or id == '' or not lon or not lat
   or lon < -180 or lon > 180
   or lat < -85.05112878 or lat > 85.05112878 then
    return redis.error_reply('invalid geo input')
end
if ARGV[4] ~= '0' and ARGV[4] ~= '1' then
    return redis.error_reply('invalid active flag')
end

redis.call('GEOADD', KEYS[1], lon, lat, id)
redis.call('HSET', KEYS[2],
    'active', ARGV[4], 'updated_at', ARGV[5])
return 1
```

A script executes sequentially without interference from other clients' commands, though Redis Lua **does not automatically roll back** prior writes on a runtime error. Production scripts should check key types, validate inputs, enforce version/timestamp ordering, and verify write permissions; the example above is **insufficient** to protect against a stale location message arriving late after a newer one.

Co-locating many keys under one hash tag also concentrates load on one slot. Atomicity must therefore be balanced against sharding needs.

### 10.2. Metadata in an Authoritative Database

When status, service eligibility, and inventory live primarily in a database, Redis GEO is usually a **rebuildable index**:

1. The database updates coordinates/status and writes an event to an outbox within the same transaction.
2. A consumer reads committed events and updates Redis GEO/Hash.
3. Use event ID/version for idempotent retries and to prevent older events from overwriting newer state.
4. A reconciliation job compares the primary source against Redis and fixes missing/stale/orphan entries.
5. The application finds candidates fast in Redis, then verifies critical conditions against the authoritative source when confirming an order.

Redis does not automatically form a distributed transaction with a database. A successful GEO update does not prove an order transaction or inventory update committed.

## 11. Moving Locations and Expiring Data

Driver or vehicle apps care deeply about coordinate **freshness**. A driver may stop sending coordinates upon losing connectivity while still remaining a member in the GEO index.

### 11.1. Key-Level GEO TTL Is Not Per-Member TTL

```redis
EXPIRE geo:drivers:city-a 60
```

This sets expiration for the **entire GEO ZSet**, not per driver. Upon expiration, the whole index can vanish, including drivers who just sent a heartbeat.

Instead, track `last_seen` separately:

```text
geo:drivers:city-a       -> GEO/ZSet locations
driver:42:state          -> Hash available, vehicle, last_seen
drivers:lastseen:city-a  -> ZSet score timestamp ms, member driverId
```

A scheduler finds IDs with timestamps past cutoff:

```redis
ZRANGEBYSCORE drivers:lastseen:city-a -inf 1730000000000
```

This uses a fixed timestamp threshold to illustrate syntax; real systems compute the cutoff from current time and timeout SLA.

**Important:** before removing a driver from the GEO index via `ZREM`, re-check `last_seen`/version. If the scheduler reads an expired list right before the driver sends a fresh heartbeat, an unchecked delete would remove an online driver. Use a conditional script across same-slot keys or a controlled reconciliation workflow.

### 11.2. Do Not Confuse "Nearby" with "Assignable"

Two customers can simultaneously see the same nearest available driver. `GEOSEARCH` only reads candidates; it **does not claim the driver**. A safer flow:

```text
GEOSEARCH -> candidates by distance
  -> check available, vehicle, last_seen
  -> try claiming candidate 1 atomically
       -> success: assign driver
       -> failure: try next candidate
```

Lease/assignment must handle retries, timeouts, and idempotency. "Available at search time" does not mean "available at confirmation time".

## 12. Partitioning the GEO Index and Redis Cluster

One GEO index is **one Redis key**, mapped to one slot and one primary in Redis Cluster. Adding more nodes does not automatically split members of the same index across primaries.

| Partitioning Scheme | Example | Benefit | Risk |
|---|---|---|---|
| Nationwide | `geo:stores:all` | Simple queries | Big key/hot key; single primary |
| By city | `geo:stores:city-a` | Shrinks search set | Users near borders may miss points |
| By tile/cell | `geo:drivers:tile-0123` | Fine-grained load distribution | Query multiple cells, update on cell crossing |
| By service | `geo:pickup:city-a` | Cuts post-filtering | Service change requires updating index |
| By region + type | `geo:pickup:city-a:delivery` | Fewer irrelevant candidates | More indexes and complex syncing |

### 12.1. The Boundary Problem

A user standing near the border between city-a and city-b may be closer to a point in city-b than any point in city-a. Querying only one GEO key **misses** that object even though it lies within the radius.

When partitioning by tile/cell:

1. Identify all cells **intersecting the search area**, not just the center cell.
2. Run GEOSEARCH on each relevant index using the **exact same center and unit**.
3. Merge candidates, deduplicate IDs, post-filter metadata, and re-sort by distance.
4. Handle members transitioning between cells during a query (temporarily in both or neither).

`COUNT K ANY` per shard does not guarantee a global top-K; shards may stop early. When business filtering is heavy, each shard may also need over-fetching.

### 12.2. Hash Tags and Hot Shards

`geo:{city-a}:pickup` and `meta:{city-a}:pickup-001` share a slot, making multi-key scripts convenient. Yet if all city data uses `{city-a}`, all that data **concentrates on one primary**.

Only share hash tags across the scope that genuinely requires same-slot atomic operations. When atomicity between GEO and metadata is not mandatory, let keys distribute independently and rely on event sync/reconciliation.

## 13. Multi-Criteria Ranking and Result Consistency

If the API asks for **eligible nearest objects**, filtering `active`, `service`, and `free_slots` is an exclusion step; surviving items retain ascending distance order.

If the API asks for the **best match** combining distance, service fee, and quality, you need a transparent ranking rule. For example:

\[
\operatorname{businessScore}(p)
=w_d\,\operatorname{normalizedDistance}(p)
+w_f\,\operatorname{normalizedFee}(p)
-w_q\,\operatorname{normalizedQuality}(p)
\]

This is an **application-layer score**, not the geohash score inside the GEO index. Do not write this score into the GEO ZSet.

### 13.1. Limits of Top-N Candidates

If you pull the 20 nearest items and compute `businessScore`, a store ranked 21st by distance (very cheap, very high rating) might outscore all top-20 yet never be evaluated. Therefore, if claiming "best top-K across multiple criteria", ensure candidate scope/budget fits the API contract or explicitly describe it as **ranking over a geographic shortlist**.

When multiple results have nearly equal distances, apply a deterministic tie-breaker such as member ID; avoid letting order depend on how a Java `Map` iterates elements.

### 13.2. Geographic Caching Differs from Availability Caching

Caching the list of points in a tile can reduce GEOSEARCH load, yet `free_slots` or `active` changes quickly. You can cache the spatial shortlist with a short TTL and **re-filter current metadata**, or use invalidation/versioned caches when coordinates change. Never treat a few-seconds-old cache as proof that a slot is still open at booking time.

## 14. Performance and Diagnostics

| Symptom | Likely Cause | Mitigation |
|---|---|---|
| GEO queries too slow | Huge radius, large/hot GEO key, huge COUNT | Bound inputs, partition, measure throughput |
| Too few results after filtering | COUNT truncated before filter | Over-fetch, expand, specialized index |
| Java request slow from hundreds of HGETs | Many network round-trips | HMGET per key, pipelining/batching, appropriate caching |
| Closed stores returned | Stale metadata/index, long cache TTL | Post-filter, event sync, re-verify before confirm |
| Points near boundary missing | Queried only one region | Query all intersecting regions, merge |
| Temporary keys grow RAM | GEOSEARCHSTORE not cleaned up | TTL and cleanup, rate-limit requests |
| Cannot run GEOSEARCH on destination | Used `STOREDIST` so score is distance | Omit STOREDIST if retaining positions |
| Distance differs from driving route | GEO returns geographic distance | Routing/ETA after shortlisting |
| Hot primary in Cluster | Many GEO keys sharing slot or one huge index | Adjust hash tags, partition, cut QPS |
| Online object deleted by cleanup | Race with heartbeat | Atomic timestamp/version check |

### 14.1. Inspection Commands

```bash
redis-cli TYPE lab:geo:pickup:all
redis-cli ZCARD lab:geo:pickup:all
redis-cli MEMORY USAGE lab:geo:pickup:all
redis-cli GEOPOS lab:geo:pickup:all pickup-001 pickup-002
redis-cli GEODIST lab:geo:pickup:all pickup-001 pickup-002 km
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli SLOWLOG GET 10
```

`SLOWLOG` measures command execution time inside Redis, excluding network latency and Java post-filtering. A GEO key receiving huge volumes of very fast commands can still be a **hot key** without showing up in slowlog. Track GEO latency, metadata fetch count, `candidate_count`, `eligible_count`, `expansion_rounds`, orphan/stale rates, and under-fill counts.

### 14.2. Accounting for Filter Pass Rate

If the filter pass rate is around 10%, obtaining 10 eligible results **may require examining around 100 candidates on average**. This is only an estimate: attribute distributions can depend heavily on geography. If only 1% qualify, over-fetching becomes expensive, warranting an active/eligible index or a multi-attribute search engine.

## 15. Access Control and Location Privacy

User or driver location data can be sensitive. Ensure you:

1. Collect and store coordinates only at the granularity needed for authorized purposes.
2. Avoid logging precise lon/lat or personal member IDs unnecessarily; mask or coarsen precision in analytics.
3. Enforce authorization by business domain; GEO membership **does not prove** an object is authorized for display.
4. Use ACLs, TLS, and secret management for Redis; never expose Redis directly to the Internet.
5. Cap radius, COUNT, and request rates to prevent broad area scraping or abusive queries.
6. Define retention periods for locations, heartbeats, and last-seen data.
7. Validate location update sources, stale timestamps, and anomalous jumps before trusting data.

`GEOADD` accepting valid coordinates **does not guarantee** coordinates are verified or match physical reality. If an endpoint self-reports locations, validate write permissions and sanity-check data according to product risk.

## 16. Practice Exercises

### Exercise 1 — Create an Index and Search Nearby

```bash
redis-cli DEL lab:geo:practice
redis-cli GEOADD lab:geo:practice 106.70098 10.77689 p1 106.70450 10.77850 p2 106.71120 10.78000 p3
redis-cli TYPE lab:geo:practice
redis-cli ZCARD lab:geo:practice
redis-cli GEOSEARCH lab:geo:practice FROMLONLAT 106.70100 10.77700 BYRADIUS 3 km ASC WITHDIST WITHCOORD
```

**Guided answer:** `TYPE=zset`, `ZCARD=3`; GEOSEARCH returns members in range ordered by ascending distance in km, along with longitude/latitude. Compare GEOPOS with written coordinates to observe quantization error.

### Exercise 2 — COUNT and Attribute Filtering

Suppose out of the 10 nearest points, 7 are closed, 1 is full, and 2 are eligible. The API needs up to 5 points. Explain why `GEOSEARCH ... ASC COUNT 5` can return fewer than 5 after filtering, and propose a bounded COUNT-expansion strategy capped at 200. If `ANY` is used, what happens to the "nearest" guarantee?

**Guided answer:** COUNT is applied in GEO before filtering. Over-fetch, filter in batches, expand within a cap; omit ANY when nearest is required.

### Exercise 3 — Combining GEO and Hashes

```redis
HSET lab:geo:meta:p1 active 1 service pickup free_slots 0
HSET lab:geo:meta:p2 active 1 service pickup free_slots 3
HSET lab:geo:meta:p3 active 0 service pickup free_slots 5
```

Find geographic candidates from `lab:geo:practice` and read their metadata; keep objects with `active=1`, `service=pickup`, and `free_slots>0`. On this dataset, **p2** qualifies per the assigned fields. Explain why p1, though closer, is filtered out.

### Exercise 4 — STOREDIST and Temporary Result TTL

```redis
GEOSEARCHSTORE lab:geo:practice:distance lab:geo:practice FROMLONLAT 106.701 10.777 BYRADIUS 3 km ASC STOREDIST
ZRANGE lab:geo:practice:distance 0 -1 WITHSCORES
```

Is the destination score a geohash or a distance? If you need to keep running GEOSEARCH on the destination, which option must change? Why are TTL/cleanup of temporary keys and same-slot placement in Cluster necessary?

### Exercise 5 — Driver Location and Race Conditions

Driver D just appeared in GEO with status available. Two customers find D simultaneously. Design an **atomic claim** step, how to respond to the losing customer, and how to handle D updating location mid-claim. Why is GEOSEARCH alone insufficient to guarantee assigning D to only one customer?

### Exercise 6 — Partitioning by City

A user stands near the city-a/city-b border, and the query radius intersects both regions. Write an algorithm to GEOSEARCH each region, merge candidates by ID, compare distances using the same center and unit, filter metadata, and re-sort. If a driver crosses the border mid-query, what transient states must be handled?

### Exercise 7 — Syncing Index and Database

A worker succeeded on `GEOADD` but failed before updating metadata. Design an outbox/reconciliation mechanism to repair orphans using versions to prevent older events from overwriting newer ones. If combining GEOADD and HSET via script, which keys must share a slot?

## 17. Self-Check Questions

1. What Redis data type does a GEO index have? Are its scores distances?
2. In GEOADD, does longitude or latitude come first?
3. How does GEOSEARCH FROMLONLAT differ from FROMMEMBER?
4. How does BYRADIUS differ from BYBOX in search region geometry?
5. Does WITHDIST return km or m when the query uses `BYRADIUS 2 km`?
6. Is `COUNT 5 ANY` guaranteed to be the five nearest points?
7. Why might COUNT 10 leave only 2 points after filtering `active` and `free_slots`?
8. Does Redis GEOSEARCH automatically read `active=1` from a Hash?
9. How many Hash keys does HMGET accept fields from?
10. How does GEOSEARCHSTORE STOREDIST alter destination scores?
11. Why does GEOSEARCHSTORE require managing temporary key names and TTLs?
12. Does a GEO key's TTL remove offline members individually?
13. Should timestamps be written into GEO index scores to track online drivers?
14. Why does filtering metadata across multiple commands not create an atomic snapshot?
15. When should you maintain separate GEO indexes by category or active status?
16. What bug can a user near a partition border encounter?
17. Does Redis Cluster automatically split one GEO index across multiple primaries?
18. Is GEO distance equivalent to road ETA?
19. Why does finding an available driver not mean the driver has been claimed?
20. When should GEO + Hash post-filtering be replaced by a multi-attribute search engine?

## 18. Summary

| Step | Tool | Key Point |
|---|---|---|
| Store/update coordinates | `GEOADD` | lon before lat; stable member ID |
| Inspect location/distance | `GEOPOS`, `GEODIST` | Geographic distance, not road route |
| Find candidates | `GEOSEARCH` | Center/shape, ASC, COUNT, WITHDIST |
| True nearest required | `ASC COUNT` without `ANY` | Avoid early termination |
| Business filtering | Hash/Set/database | active, service, capacity, ACL |
| Prevent under-fill | Over-fetch/expand | COUNT before filter, cap budget |
| Optimize metadata reads | HMGET/pipeline | Does not create a snapshot |
| Store result set | `GEOSEARCHSTORE` | STOREDIST alters scores; TTL/Cluster |
| Handle dynamic data | Timestamp, version, claim | Redis GEO only finds candidates |
| Scale out | Shard by region/tile/type | Merge border regions, avoid hot shards |

**Core principle:** "geographically near" is the output of the GEO index, while "eligible to serve" is a decision based on business data. Keep this boundary clear, apply appropriate post-filtering or secondary indexes, control COUNT/ANY, and re-verify state before committing real transactions.

### Official Redis Documentation

- [GEOADD](https://redis.io/docs/latest/commands/geoadd/) — adding and updating coordinates.
- [GEOSEARCH](https://redis.io/docs/latest/commands/geosearch/) — searching within radius/box, ASC/DESC, COUNT/ANY.
- [GEOSEARCHSTORE](https://redis.io/docs/latest/commands/geosearchstore/) — storing result sets, STOREDIST.
- [GEOPOS](https://redis.io/docs/latest/commands/geopos/), [GEODIST](https://redis.io/docs/latest/commands/geodist/), [GEOHASH](https://redis.io/docs/latest/commands/geohash/) — positions, distances, and geohash codes.
- [Redis Geospatial](https://redis.io/docs/latest/develop/data-types/geospatial/) — geospatial model and queries.
- [Redis Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/) — underlying structure of the GEO index.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — transaction limits and principles.
