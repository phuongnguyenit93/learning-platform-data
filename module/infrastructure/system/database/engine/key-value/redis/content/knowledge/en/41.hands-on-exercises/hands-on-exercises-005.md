# Finding Nearest Objects with Geospatial Indexes

## Exercise Objective

In the **Hands-On Exercises** chapter, you will build a feature to find pickup points near a user's location using Redis GEO. The lab data consists of dummy points placed around a coordinate in Ho Chi Minh City; they do not represent real stores.

After this exercise, you must be able to:

- Store and update an object's location using a stable ID.
- Find at most k nearest objects within a chosen radius.
- Return distances and coordinates with explicit units.
- Distinguish "nearest" from "finding a fixed number of objects".
- Combine metadata/status without accidentally dropping valid candidates.
- Integrate queries from Java with input bounds and error handling.

Examples use Redis Open Source 7.2 as the baseline. GEOSEARCH and GEOSEARCHSTORE have been available since Redis 6.2. The Java section references Spring Data Redis 3.5 and Java 17, assuming the project already has StringRedisTemplate configured for the lab Redis.

All write commands in the exercise run on a dedicated test instance or namespace. There is no need to store the user's location as a member just to perform a search; FROMLONLAT allows passing the query center directly.

## 1. Defining the Meaning of "Nearest"

Basic problem statement:

```text
Input:
    longitude, latitude of the search center
    radiusKm > 0
    limit from 1 to service cap

Output:
    at most limit objects within radiusKm
    sorted by ascending distance
    each object has ID, distanceKm, longitude, latitude
```

"Nearest within 2 km" does not mean "find three points anywhere in the world". If there are only two points within range, return those two points along with the searched range; do not silently change the criteria without stating so.

GEO distance is geographic distance under Redis's model, not driving distance, delivery time, or whether a bridge can be crossed. A point across a river can be close by coordinates yet far by road.

### 1.1. Layers of Conditions

```mermaid
flowchart LR
    A[Center, radius, and count] --> B[GEOSEARCH: geographic candidates]
    B --> C[Read metadata by ID]
    C --> D[Filter status, type, and freshness]
    D --> E[Select results per contract]
    E --> F[Recheck conditions when executing business action]
```

The basic exercise searches a static index without additional filtering. The extension adds active/freshness to clarify why geographic top-k is not always business-valid top-k.

## 2. Data Model and Coordinates

### 2.1. Keys and Members

```text
lab:nearby:{hcm}:geo
lab:nearby:{hcm}:meta
```

The geo key stores locations; members are stable IDs like point-a. The meta key is a Hash where each field is an ID and the value holds small JSON metadata.

The `{hcm}` tag keeps both keys in the same slot if extending to multi-key operations on Redis Cluster. It also concentrates this region's data into the same slot; it is not an automatic city-wide load-distribution mechanism.

Do not use display names as members if names can change or collide. Changing a member is like creating another ID; the old location may be left behind if not deleted.

### 2.2. Order Is Always Longitude Then Latitude

Redis GEO accepts:

```text
longitude latitude member
```

Supported ranges:

| Value | Valid Range |
|---|---|
| Longitude | From -180 to 180 degrees |
| Latitude | From -85.05112878 to 85.05112878 degrees |
| Coordinate unit | Degrees, not meters/kilometers |

In this example, longitude is around 106.7 and latitude is around 10.77. Swapping the two numbers puts latitude out of the valid range. In some other regions, swapping might still pass range checks yet place points in the wrong location.

Do not pass NaN, Infinity, or locale-formatted number strings using a decimal comma. Do not use latitude 90 merely because it lies within familiar geographic bounds. See [GEOADD](https://redis.io/docs/latest/commands/geoadd/).

### 2.3. GEO Actually Lives in a Sorted Set

The TYPE of a GEO key is zset. Scores are used by Redis to encode positions, not distances to the user.

Therefore:

- ZRANGE by score is not a query for nearest points.
- Do not use ZADD/ZINCRBY with business scores on the same GEO key.
- Do not treat WITHHASH as a distance or an application-computed region ID.
- To remove a member, use ZREM; no separate GEO delete command is needed.

This is a location index. Metadata, service status, and movement history require additional modeling.

## 3. Preparing a Reproducible Dataset

Dummy query center:

```text
longitude = 106.7009
latitude = 10.7769
```

Points share the same longitude so distance ordering is easy to verify:

| ID | Longitude | Latitude | Approximate Distance to Center |
|---|---:|---:|---:|
| point-a | 106.7009 | 10.7779 | 0.11 km |
| point-b | 106.7009 | 10.7809 | 0.44 km |
| point-c | 106.7009 | 10.7869 | 1.11 km |
| point-d | 106.7009 | 10.8069 | 3.34 km |
| point-e | 106.7009 | 10.8369 | 6.67 km |

The distances above are only for verifying scale/ordering; they are not exact byte outputs to assert.

Before seeding, verify the lab namespace contains no external data outside fixtures. If resetting is needed, delete only the exact lab keys verified to belong to the exercise; do not use FLUSHDB/FLUSHALL.

### 3.1. Loading Locations

In redis-cli:

```text
GEOADD lab:nearby:{hcm}:geo 106.7009 10.7779 point-a 106.7009 10.7809 point-b 106.7009 10.7869 point-c 106.7009 10.8069 point-d 106.7009 10.8369 point-e
TYPE lab:nearby:{hcm}:geo
ZCARD lab:nearby:{hcm}:geo
```

On an empty key, GEOADD adds five members; TYPE returns zset and ZCARD returns 5.

GEOADD with an existing member updates its location rather than creating a duplicate ID entry. The default return value counts newly added members; an update can return 0 and still have succeeded. The CH option changes counting to modified elements. NX/XX apply create/update conditions respectively.

### 3.2. Loading Small Metadata

```text
HSET lab:nearby:{hcm}:meta point-a '{"name":"Point A","active":true,"category":"pickup"}' point-b '{"name":"Point B","active":true,"category":"pickup"}' point-c '{"name":"Point C","active":true,"category":"pickup"}' point-d '{"name":"Point D","active":true,"category":"pickup"}' point-e '{"name":"Point E","active":true,"category":"pickup"}'
```

JSON is the Hash field value contract in the lab; Redis does not automatically parse active/category to filter inside GEOSEARCH.

The two seed steps above suit static fixtures when no concurrent readers/writers exist. In a live system, updating location and metadata needs a consistency protocol; do not treat two independent commands as a transaction.

## 4. Checking Baseline Positions and Distances

### 4.1. GEOPOS

```text
GEOPOS lab:nearby:{hcm}:geo point-a point-b missing-point
```

Expect coordinates for the first two IDs and nil for the missing ID. Redis encodes positions with finite precision, so read-back coordinates may differ slightly in decimal places from the input.

Do not assert that coordinate strings match the input verbatim. Use a tolerance appropriate to the exercise's purpose and check that longitude/latitude are not swapped. See [GEOPOS](https://redis.io/docs/latest/commands/geopos/).

### 4.2. GEODIST

```text
GEODIST lab:nearby:{hcm}:geo point-a point-b km
GEODIST lab:nearby:{hcm}:geo point-a point-b m
GEODIST lab:nearby:{hcm}:geo point-a missing-point km
```

The distance a-b is about 0.33 km or about 330 m; this is not the distance from a to the query center.

If either member is missing, GEODIST returns nil, not 0. Always state the unit explicitly in application responses.

Redis calculates on a spherical Earth model; the documentation notes error can reach about 0.5% in edge cases. Do not treat results as exact physical surveying measurements. See [GEODIST](https://redis.io/docs/latest/commands/geodist/).

## 5. Querying Nearest Points Within a Radius

### 5.1. Three Nearest Points Within 2 km

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 2 km ASC COUNT 3 WITHDIST WITHCOORD
```

Expected in order:

```text
point-a: about 0.11 km
point-b: about 0.44 km
point-c: about 1.11 km
```

Each item includes member, distance, and coordinate per the requested options. Distance uses the same unit as the radius. Do not parse the array as a flat ID list after adding WITHDIST/WITHCOORD.

The conditions for the "nearest" promise here are:

1. Correct center and index.
2. Search area is a 2 km circle.
3. ASC is specified to sort by ascending distance.
4. COUNT 3 is specified to cap results.
5. ANY is not used to stop early after arbitrary candidates.

Reference syntax and semantics at [GEOSEARCH](https://redis.io/docs/latest/commands/geosearch/).

### 5.2. Fewer Than Requested Count Is Not a Redis Error

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 0.2 km ASC COUNT 3 WITHDIST
```

Only point-a lies within 200 m in the fixture. Returning one point is correct; COUNT does not tell Redis to find three by expanding the radius.

If the product wants to widen the range when short, an explicit policy is required: initial radius, expansion step, maximum radius, timeout, and reporting the final range. Do not return results from 10 km while still labeling them "within 2 km".

### 5.3. What Does COUNT ANY Change?

Compare in the lab:

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 10 km ASC COUNT 3 ANY WITHDIST
```

ANY allows stopping once the count is met, so the result set must not be used to promise the three nearest points in the entire region. Including ASC does not turn an early-selected candidate set into the complete top-3 of the whole area.

A small fixture might still return the same result as the exact query. That does not prove the two semantics are equivalent. Tests must verify the contract rather than relying on luck in a single run.

A small COUNT also does not guarantee an exact query is cheap: without ANY, the server may still have to inspect many points in the area before picking the top-k.

### 5.4. Equal Distances and Ties

Two IDs can have the same coordinate or equal distance. Do not rely on ID ordering in ties unless the API defines it.

If the product requires tie-breaking by ID, the application can sort over a candidate set with sufficient coverage. Merely re-sorting three elements after COUNT 3 does not ensure boundary ties that were dropped were considered. You must publish a tie policy or collect enough relevant candidates.

## 6. Using an Existing Member as Center and Rectangular Areas

### 6.1. FROMMEMBER

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMMEMBER point-b BYRADIUS 1 km ASC COUNT 3 WITHDIST
```

Uses point-b's location as the center instead of the user coordinate from earlier. Results may include point-b itself with distance 0.

If finding "three other objects near point-b", you must exclude self and ensure enough candidates are collected. Fetching COUNT 3 and dropping self may leave only two. With appropriate data and contract, fetch extra candidates and filter; other conditions still apply if present.

A missing center member must be handled as an invalid input/reference per the command outcome, not silently turned into coordinate 0,0.

### 6.2. BYBOX

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYBOX 2 2 km ASC WITHDIST
```

BYBOX takes width and height of the box in the specified unit; it does not take min/max longitude/latitude pairs. A 2 km x 2 km box is not the same as a 2 km radius circle.

With the shared-longitude fixture, point-c is about 1.11 km north of the center, so it can fall outside a 2 km tall box even though it is inside a 2 km circle.

Choose the search shape based on requirements. Do not substitute a box for a circle and assume the result set is always the same.

## 7. Fetching Metadata and Finding the Nearest Valid Object

### 7.1. Reading by Returned ID List

With results a, b, c:

```text
HMGET lab:nearby:{hcm}:meta point-a point-b point-c
```

Match metadata in the requested ID order. If a field is missing or JSON is invalid, classify it as index data inconsistency; do not return an empty object as a valid point.

A GEO query followed by HMGET is not a shared atomic snapshot. Metadata can change between the two commands. For static pickup points, the application may accept that consistency level; for driver dispatch/booking, conditions must be rechecked during the business execution step.

### 7.2. The Post-COUNT Filtering Trap

Mark a as inactive:

```text
HSET lab:nearby:{hcm}:meta point-a '{"name":"Point A","active":false,"category":"pickup"}'
```

New requirement: "three nearest active points within 5 km".

If GEOSEARCH ASC COUNT 3 returns a, b, c and the application drops a, only b and c remain. Yet d at about 3.34 km is still a valid active candidate within 5 km.

A reference query easy to verify on the small fixture:

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 5 km ASC WITHDIST
HMGET lab:nearby:{hcm}:meta point-a point-b point-c point-d
```

Filtering active and taking the first three yields b, c, d. Do not fetch an entire huge region this way in production without resource bounds.

### 7.3. Handling Larger Datasets

You can choose one of these designs:

| Design | Trade-off |
|---|---|
| Dedicated GEO for eligible set | Simple queries; must sync membership when status changes |
| Bounded progressive candidate fetching | Minimal model change; must handle shortages/truncation and multiple read round trips |
| Controlled query/read/filter in script | Server-side consistency; must bound candidate count and execution time |
| Spatial query engine supporting combined attributes | Suits complex filters; adds another system/index to operate |

With progressive candidate fetching, start with a COUNT larger than k, filter, and increase if short; do not use ANY if still promising nearest. Have a maximum budget and flags distinguishing "exhausted region" vs "stopped due to budget".

Having just enough candidates does not prove all metadata was consistent at the exact same instant. Publish read semantics and recheck before contending actions.

Do not silently change the requirement to "at most three arbitrary points" while still labeling it "three nearest active points".

## 8. Updating and Deleting Objects

### 8.1. Moving a Member

On the lab fixture:

```text
GEOADD lab:nearby:{hcm}:geo CH 106.7009 10.77695 point-d
ZCARD lab:nearby:{hcm}:geo
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 2 km ASC COUNT 3 WITHDIST
```

Point-d moves very close to the center, so ordering changes. ZCARD remains 5 if no other operations occurred.

If continuing exercises based on the original positions, restore d to 10.8069 with GEOADD first. Document the fixture before each test case so changed lab data is not mistaken for query bugs.

### 8.2. Deleting with ZREM

```text
ZREM lab:nearby:{hcm}:geo point-e
HDEL lab:nearby:{hcm}:meta point-e
GEOPOS lab:nearby:{hcm}:geo point-e
```

GEOPOS then returns nil for e. ZREM removes the member from the index; HDEL handles metadata separately. See [ZREM](https://redis.io/docs/latest/commands/zrem/).

Two separate delete commands can leave skewed state if interrupted. In a real system, you need an update/delete protocol across related keys, error handling, and reconciliation.

### 8.3. Consistency Protocol for Writers

A writer may need to update GEO, metadata, and last_seen. Pipelining only reduces network round trips; it does not make a group of commands atomic.

MULTI/EXEC or a script can guard against interleaving when designed properly. Even so, runtime errors have no general rollback for operations already executed. Validate inputs, types, and error-prone conditions before writing, and include error handling/repair.

In Cluster, keys in an atomic operation must satisfy slot constraints, and scripts must declare accessed keys. Do not construct arbitrary keys from found IDs inside a script and pretend declaring only one GEO key is enough.

## 9. Moving Objects: Close Location but Stale

The basic section uses static points. When moving to drivers or devices, coordinates must be paired with freshness.

Additional example:

```text
lab:nearby:{hcm}:last-seen
```

This is a separate Sorted Set: member is the ID, score is the accepted receipt timestamp per policy. It does not share scores with the GEO key.

### 9.1. Do Not EXPIRE the Whole Index to Expire One Person

At the Redis 7.2 baseline, a GEO key's TTL applies to the entire Sorted Set. `EXPIRE key 30` on the geo key will expire the entire index, not just the newly updated member.

An individual object's metadata key expiring also does not automatically remove the member from GEO. Freshness filtering and cleanup must be designed separately. See [EXPIRE](https://redis.io/docs/latest/commands/expire/).

### 9.2. Filtering and Cleanup Must Account for Concurrency

Suppose policy accepts only locations updated within 30 seconds. A geographically very close candidate whose last_seen is too old must be excluded.

The COUNT trap still appears: the geographic top-3 could all be stale, hiding fresh objects farther away yet still within radius. An eligible index or candidate-fetching mechanism must account for that.

Cleanup reads "stale", yet before ZREM a fresh update could arrive. Therefore, delete operations must recheck the appropriate timestamp/version before removing from GEO/metadata/freshness. Do not blindly delete from a stale list collected long ago.

### 9.3. Location Message Ordering

Old telemetry arriving late can overwrite a newer location. Simply using "last request wins" is not necessarily right.

You need a sequence/generation or trusted source timestamp under contract and atomic update checks. Device clocks, device reboots, and duplicate requests must all be considered. Nearest locations only make sense if the index reflects state fresh enough per policy.

## 10. Java Integration for the Basic Query

The following class queries geographic top-k on a single index without applying metadata filters. Limits of 20 km radius and 50 limit are sample lab service policies.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;
import org.springframework.data.redis.connection.RedisGeoCommands;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.domain.geo.GeoReference;

public final class NearbyPointService {
    private static final String GEO_KEY = "lab:nearby:{hcm}:geo";
    private final StringRedisTemplate redis;

    public NearbyPointService(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public List<NearbyPoint> find(
            double longitude, double latitude,
            double radiusKm, int limit) {
        requireCoordinate(longitude, latitude);
        if (!Double.isFinite(radiusKm) || radiusKm <= 0
                || radiusKm > 20 || limit < 1 || limit > 50) {
            throw new IllegalArgumentException("Invalid nearby query");
        }

        RedisGeoCommands.GeoSearchCommandArgs args =
            RedisGeoCommands.GeoSearchCommandArgs.newGeoSearchArgs()
                .includeDistance()
                .includeCoordinates()
                .sortAscending()
                .limit(limit, false);

        GeoResults<RedisGeoCommands.GeoLocation<String>> result =
            redis.opsForGeo().search(
                GEO_KEY,
                GeoReference.<String>fromCoordinate(longitude, latitude),
                new Distance(radiusKm, Metrics.KILOMETERS),
                args);

        if (result == null) {
            throw new IllegalStateException("Missing geo query result");
        }

        List<NearbyPoint> points = new ArrayList<>();
        for (GeoResult<RedisGeoCommands.GeoLocation<String>> hit : result) {
            RedisGeoCommands.GeoLocation<String> location = hit.getContent();
            Point point = location.getPoint();
            if (point == null || hit.getDistance() == null) {
                throw new IllegalStateException("Incomplete geo result");
            }
            points.add(new NearbyPoint(
                location.getName(),
                hit.getDistance().getValue(),
                point.getX(),
                point.getY()));
        }
        return List.copyOf(points);
    }

    private static void requireCoordinate(double lon, double lat) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180 || lon > 180
                || lat < -85.05112878 || lat > 85.05112878) {
            throw new IllegalArgumentException("Invalid coordinate");
        }
    }

    public record NearbyPoint(
        String id,
        double distanceKm,
        double longitude,
        double latitude
    ) {}
}
```

`Point.x` is longitude and `Point.y` is latitude under this example's contract. Distance uses KILOMETERS; WITHDIST results come in that same unit.

`limit(limit, false)` keeps ANY disabled. Do not switch it to true merely to reduce latency without changing the result promise.

These APIs are documented at [GeoOperations 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/GeoOperations.html), [GeoReference 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/domain/geo/GeoReference.html), and [GeoSearchCommandArgs 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/RedisGeoCommands.GeoSearchCommandArgs.html).

The example uses normal synchronous execution. Null placeholders inside a pipeline/transaction must not be interpreted as "no nearby points". A valid empty result differs from an exception or missing result per the API contract.

### 10.1. Responsibilities Not Yet in This Java Class

- Selecting the index for an authorized scope/tenant.
- Reading and validating metadata.
- Filtering active, category, or freshness.
- Indicating truncated/exhausted if using a candidate budget.
- Handling connection errors, WRONGTYPE, and timeouts.
- Rechecking conditions before booking/dispatch.
- Controlling location log retention per product requirements.

Do not catch all exceptions and return `List.of()`; doing so makes outages or bad data look like an area with no objects.

### 10.2. Suggested Application Response

```json
{
  "radiusKm": 2.0,
  "distanceUnit": "km",
  "ordering": "distance_ascending",
  "items": [
    {
      "id": "point-a",
      "distanceKm": 0.11,
      "longitude": 106.7009,
      "latitude": 10.7779
    }
  ]
}
```

This is an illustrative shape, not the full response of the three-point fixture. Display values can be rounded; ordering/candidate selection should use internal pre-rounding values.

If the algorithm stops due to budget, a field describing that is needed. Do not use the same response to imply "no more points exist" when the entire range was not actually inspected.

## 11. Storing Query Results When Needed

GEOSEARCHSTORE can save a result set into a destination key. Lab example:

```text
GEOSEARCHSTORE lab:nearby:{hcm}:query:q-001 lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 5 km ASC COUNT 3 STOREDIST
ZRANGE lab:nearby:{hcm}:query:q-001 0 -1 WITHSCORES
EXPIRE lab:nearby:{hcm}:query:q-001 30
```

With STOREDIST, the destination key's score is the distance in the query unit. It is a Sorted Set ranked by distance, no longer a GEO index with coordinate-encoded scores.

Without STOREDIST, the command stores geographic position information of the results. Do not mix the two key types and run GEOSEARCH on a Sorted Set whose scores are distances. See [GEOSEARCHSTORE](https://redis.io/docs/latest/commands/geosearchstore/).

### 11.1. Result Keys Have Their Own Lifecycle

The key q-001 must be unique to the appropriate request/session; do not use a fixed name for all users. Stored sets do not automatically update when sources move.

Writing results and then calling EXPIRE are two separate steps in the lab example. If the application is interrupted between them, the temporary key may never be cleaned up. Real implementations need a creation protocol with an appropriate TTL and retention/key-count bounds.

Source and destination keys must satisfy the topology's multi-key constraints. Hash tags in the example illustrate same-slot placement, but do not replace partitioning design.

Do not store every query result if you only need to return a small response; that adds writes, memory usage, and cleanup responsibility.

## 12. Performance and Scaling Range

### 12.1. COUNT Is Not an Absolute Work Limit

Querying a large radius in a dense region can still cost significantly even if COUNT is only 3. The server must find/sort candidates according to the chosen semantics.

Set product caps on radius and count, measure latency on realistic data distributions, and observe candidate counts. Do not benchmark five lab points and extrapolate cost to millions of objects.

Metadata fetching is also part of the cost. Use batched reads for the needed IDs instead of N sequential network round trips; pipelining/batching reduces overhead but does not create a shared snapshot.

### 12.2. Searching When Fewer Than k Are Found

A radius-expansion strategy needs:

```text
r0: initial radius
rMax: maximum radius
rule for increasing r
request deadline
candidate and query-round budget
policy when results are still insufficient
```

Use the same center, unit, and filters when expanding. Moving data can change between rounds; do not describe multiple queries as a single snapshot.

If k valid candidates have already been found within a fully examined range, points outside that radius are geometrically farther. However, this only holds for the index/filters and point in time being examined; it does not cover forgotten partitions.

### 12.3. Splitting Across Multiple Indexes

A GEO key belongs to a single shard. When partitioning by city/region/tenant, you must query every partition that can intersect the search area.

Searching only the partition containing the center while skipping adjacent boundary partitions can miss the nearest object lying just across the border. You need a coverage strategy, ID deduplication if any, and re-sorting by distance using the same center/unit.

Moving an object across partitions can create gaps or duplicates. There must be a transfer and reconciliation protocol. Do not use geohash scores across indexes as a metric to merge top-k.

### 12.4. When Are Other Spatial Tools Needed?

Redis GEO fits point queries within circles/boxes and fast location updates under this model.

If the problem needs complex polygons, other coordinate reference systems, road routing, traffic, or rich spatial-attribute queries, you must evaluate a system built for that model. Do not compensate by pulling the entire dataset and computing everything in a long Redis script.

## 13. Errors You Must Actively Reproduce

| Error | Symptom to Recognize |
|---|---|
| Swapped latitude/longitude | Rejected or points land in the wrong region |
| Confused m and km | Too few results or excessively wide range |
| Missing ASC | No nearest-first ordering contract |
| Using ANY for exact top-k | Result set can omit closer points |
| ZRANGE on GEO to find nearest | Score order is not distance |
| Display name as ID | Rename creates new member, old point remains |
| GEOADD returning 0 treated as failure | Updating existing member falsely reported as error |
| Missing metadata key | Index returns IDs that cannot build valid objects |
| Filter active after COUNT k | Valid objects farther out are missing |
| EXPIRE GEO key for one member | Entire index can expire |
| Stale cleanup without recheck | Deletes an object that just reported a new location |
| GEOSEARCHSTORE STOREDIST reused as GEO | Scores no longer encode coordinates |
| Catching Redis error as empty result | Outage looks like no objects nearby |
| Searching only one boundary partition | Misses close points in neighboring region |

Each case must record input, command/API, fixture state, result, and explanation. Do not just write "test failed" without reproduction conditions.

## 14. Acceptance Criteria and Deliverables

### 14.1. Basic Functional Checks

On the initial fixture:

1. GEO index has five IDs, metadata has all corresponding IDs.
2. GEOPOS preserves coordinate scale/order within tolerance.
3. Query 2 km, ASC COUNT 3 without ANY returns a, b, c by distance.
4. Query 0.2 km returns only a.
5. GEODIST and WITHDIST are explained accurately by center and unit.
6. Updating d changes ordering without increasing cardinality.
7. ZREM removes the right member without deleting the whole index.
8. Java query returns the same ID set as CLI on the same fixture.

Do not assert exact decimal string equality on output. Use meaningful tolerance, pick points far enough from boundaries, and verify clear ordering. For ties, check the defined set/policy rather than incidental ordering.

### 14.2. Extended Condition Checks

- With a inactive within 5 km, requesting three active points must yield b, c, d.
- A stale candidate must be excluded per the chosen cutoff.
- Missing/malformed metadata is classified rather than becoming a valid object.
- Exhausted budget must be reported differently from a region truly having no more candidates.
- Invalid coordinates, NaN/Infinity, or out-of-policy radius/limit are rejected.
- Querying a key of the wrong Redis type does not turn into an empty response.
- Contending data is rechecked at the booking/dispatch step.

You do not need to implement all extension options at once. Pick one filter/freshness algorithm, state its guarantees and limits clearly, and test those exact properties.

### 14.3. Required Explanations

Learners submit:

- Key schema and member/metadata/unit contract.
- CLI transcript with top-k results.
- Java query and input validation approach.
- An ANY case and explanation of why it cannot promise complete top-k.
- A post-COUNT filtering case causing missing results and its fix.
- Update/delete/freshness design and concurrency handling.
- Plan for bounding radius, candidate budget, and partitioning.
- Cleanup rule covering only the created lab keys.

Self-check questions:

1. Why is GEO a zset yet ZRANGE cannot be used to find the nearest points?
2. Is ASC COUNT 3 ANY enough to promise the three nearest points?
3. Why must active metadata participate before finalizing valid top-k?
4. If there are no points within 2 km, what still cannot be concluded?
5. Why is a GEO key's TTL not a per-object TTL?
6. What must be done when an object is simultaneously stale and receiving a fresh update?
7. How does geographic distance differ from delivery time?
8. When partitioning indexes by region, what must boundary queries cover?

A satisfactory submission must connect coordinates, range, ordering, eligibility, and freshness into a single clear result contract. A command returning a few IDs is only the first step.