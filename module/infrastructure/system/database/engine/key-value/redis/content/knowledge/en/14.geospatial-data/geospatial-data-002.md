# GEOPOS, GEODIST, and GEOHASH in Redis

Redis does not only store Strings, Hashes, Sets, Sorted Sets, and Streams; it also provides a **geospatial** command group to manage geographic locations. Suppose a delivery application stores pickup points, an online learning platform stores training campus locations, or an operations system needs to check how far apart two places are. In that case, three questions commonly arise:

- **What coordinates are currently stored for point A?** Use `GEOPOS`.
- **How far apart are points A and B as the crow flies?** Use `GEODIST`.
- **What is the geohash code representing point A's location?** Use `GEOHASH`.

These three commands **read** existing information; to load or update coordinates, first use `GEOADD`. Redis stores geospatial datasets on top of a **Sorted Set** with location-encoded scores; therefore, key design, consistency, TTL, memory, and Redis Cluster remain important concerns.

This lesson belongs to the **Geospatial Data** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The goal is to practice exact syntax, longitude/latitude ordering, distance units, nonexistent member behavior, precision limits, Java client integration, and choosing when Redis is or is not suitable for a geographic problem.

## 1. The Geospatial Model: Key, Member, and Coordinate Pair

A geospatial dataset has the following logical structure:

```text
Redis key: lab:geo:campus
Type:      zset

Member       Longitude             Latitude
point:a      106.7000              10.8000
point:b      106.7000              10.8100
point:c      106.7100              10.8000
```

These are **synthetic coordinates for practicing commands**, not real addresses or facilities. All three points are intentionally placed close together to make distance comparisons easy.

| Concept | Explanation | Rules to Remember |
| --- | --- | --- |
| `key` | Name of the point set, e.g. `lab:geo:campus` | One key holds many points |
| `member` | Unique identifier of the point in the key, e.g. `point:a` | Adding the same member again **updates its location** without creating duplicates |
| Longitude | East–West coordinate | **First** argument, range -180 to +180 degrees |
| Latitude | North–South coordinate | **Second** argument, Redis limits approximately -85.05112878 to +85.05112878 degrees |
| Internal score | Spatially encoded location value | Not distance in meters |
| TTL | Lifetime of the entire key | No automatic per-member TTL for individual geo members |

Redis uses geographic coordinates in **decimal degrees**. The `GEOADD` syntax is **`longitude latitude`**, unlike many APIs or everyday conventions that list "latitude, longitude". Entering the two values reversed can cause a coordinate error or, worse, store a point that is **numerically valid but in the wrong location**.

In particular, Redis uses a restricted latitude range tied to its geospatial encoding mechanism and does not accept all latitudes near the two poles. Do not treat it as an arbitrary GIS system for every coordinate system, elevation, and map projection.

## 2. Creating Data with GEOADD Before Reading

Run the following commands in `redis-cli` of a **dedicated Redis lab**:

```redis
DEL lab:geo:campus
GEOADD lab:geo:campus 106.7000 10.8000 point:a 106.7000 10.8100 point:b 106.7100 10.8000 point:c
TYPE lab:geo:campus
ZCARD lab:geo:campus
```

Expected results:

- `DEL` may return `0` if the key has not been created yet.
- `GEOADD` returns **3** because three new members are created.
- `TYPE` returns **`zset`**; there is no separate Redis data type named `geo`.
- `ZCARD` returns **3** because there are three members.

`GEOADD` can load multiple **`longitude latitude member`** triples in a single command; if a member already exists, the command updates that member's coordinates:

```redis
GEOADD lab:geo:campus 106.7010 10.8000 point:a
GEOPOS lab:geo:campus point:a
ZCARD lab:geo:campus
```

After updating, `ZCARD` is still **3**. By default, `GEOADD` returns the number of **newly added members**, not the number of changed positions. You can use the `CH` option when you need to count both new members and members whose position score changed; `NX` only adds nonexistent members, and `XX` only updates existing members. Do not use `NX` and `XX` together.

> Subsequent practice sections assume the sample data is in its **original** state. If you ran the command updating `point:a` right above, re-run `DEL` and `GEOADD` from the start of this section before checking distances.

### Why Is This a Sorted Set, Yet You Shouldn't Arbitrarily Use ZADD?

Redis stores coordinates in an encoded score so geo commands can decode longitude and latitude. If you run `ZADD lab:geo:campus 100 point:a`, the score `100` does not mean "point at 100 meters"; it overwrites `point:a`'s encoded data in a way incompatible with geographic semantics. When you need to update coordinates, use **`GEOADD`**; when you need to remove a point, you can use **`ZREM`**.

```redis
ZCARD lab:geo:campus
ZSCORE lab:geo:campus point:a
```

`ZSCORE` shows the member's score in the Sorted Set; it **does not** return longitude, latitude, or distance. To read coordinates, use `GEOPOS`.

## 3. GEOPOS — Reading Coordinates of One or More Members

Syntax:

```text
GEOPOS key member [member ...]
```

Example:

```redis
GEOPOS lab:geo:campus point:a
GEOPOS lab:geo:campus point:a point:b point:missing point:c
```

Each input member corresponds to **one position in the result array**, in the exact order passed in:

```text
GEOPOS ... point:a point:b point:missing point:c
           │       │       │             │
           ▼       ▼       ▼             ▼
          [lon,lat] [lon,lat] nil        [lon,lat]
```

For `point:a`, the coordinates are close to **(106.7000, 10.8000)**. The two numbers always mean **[longitude, latitude]**. `point:missing` does not exist, so its corresponding result slot is **nil/null**, not the coordinate `(0, 0)`.

### Why Might GEOPOS Return Coordinates Slightly Different from the Input Values?

Redis encodes coordinates with **finite resolution** in the Sorted Set score. When decoded, the retrieved longitude/latitude is an **approximate coordinate**, usually very close but not guaranteed to have the exact decimal string `106.7000`, `10.8000` as entered.

In tests, you should:

1. Compare two numbers within an **acceptable tolerance**, rather than exact decimal string matching.
2. Preserve the **longitude then latitude** order when constructing DTOs or passing to mapping libraries.
3. Handle `nil` results individually per member, avoiding `(0,0)` as a fake sentinel.
4. Do not infer a member was found just because the key exists; check **that specific member**.

A single `GEOPOS` call can fetch multiple locations and reduce network round trips compared to sequential calls. However, returning hundreds of thousands of coordinates in one response still incurs client bandwidth and memory costs.

### Absent Keys and Wrong Types

```redis
GEOPOS lab:geo:not-created point:a point:b
SET lab:geo:not-a-zset "hello"
GEOPOS lab:geo:not-a-zset point:a
```

For a key that does not exist yet, the corresponding result elements are **nil**. For an existing key that holds a String rather than a Sorted Set, Redis returns a **`WRONGTYPE`** error. Do not try to fix the error by running `DEL` on a key belonging to another application; check the key name, tenant scope, and data type first.

## 4. GEODIST — Computing Distance Between Two Members

Syntax:

```text
GEODIST key member1 member2 [m | km | ft | mi]
```

`GEODIST` reads **two members in the same geospatial key** and computes the approximate geographic distance between the two coordinates. The default unit is **meters**:

| Unit | Symbol | Meaning |
| --- | --- | --- |
| Meters | `m` | Default when no unit is specified |
| Kilometers | `km` | 1 km = 1,000 m |
| Miles | `mi` | Approximately 1,609.344 m |
| Feet | `ft` | 1 foot = 0.3048 m |

Practice with the original point set:

```redis
GEODIST lab:geo:campus point:a point:b
GEODIST lab:geo:campus point:a point:b km
GEODIST lab:geo:campus point:a point:c m
GEODIST lab:geo:campus point:a point:a m
GEODIST lab:geo:campus point:a point:missing km
```

Expected results at a conceptual level:

- `point:a` to `point:b` is about **1.1 km** apart due to roughly 0.01 degrees of latitude difference.
- `point:a` to `point:c` is also about **1.1 km** apart, but that is longitude difference near 10.8° latitude, not necessarily identical to the A–B result.
- A member compared to **itself** returns distance **0** if the member exists.
- If **either member does not exist**, Redis returns **nil/null**, not the number 0.

Do not write rigid assertions against a specific decimal distance string without controlling the version, data, or rounding. For the examples above, a test can check that the A–B distance falls within a **reasonable range**, such as 1.0 to 1.2 km.

### "As the Crow Flies" Distance, Not Travel Distance

`GEODIST` is based on geographic coordinates and an approximate spherical Earth model. The result **does not** reflect:

- Road route length or driving time.
- Bridges, rivers, one-way streets, vehicle types, or traffic conditions.
- Elevation, building floors, and indoor walking distance.
- Complex area geometry, administrative borders, or restricted zones.

If your application needs **routing** or ETA, you must use map/road algorithms or a dedicated routing service. `GEODIST` is only an approximate geographic distance measurement between **two stored points**.

## 5. GEOHASH — Getting the Geohash Code of a Point

Syntax:

```text
GEOHASH key member [member ...]
```

Example:

```redis
GEOHASH lab:geo:campus point:a
GEOHASH lab:geo:campus point:a point:b point:c point:missing
```

Redis returns an array containing a **geohash code** for each valid member and **nil** for nonexistent members. The code typically takes the form of an **11-character string** in Redis's geohash representation. It is a finite-resolution location representation, **not a permanent unique ID of the place**.

### How Is a Geohash Interpreted?

A geohash represents a coordinate region by interleaving longitude and latitude information and converting those bits into characters. Under the same encoding convention, **longer prefixes** generally correspond to smaller geographic grid cells.

```text
Coordinates (lon, lat)
      │
      ▼
   spatial encoding
      │
      ▼
   geohash string
      │
      ├─ Short prefix: larger grid cell
      └─ Long prefix: smaller grid cell
```

However, its limitations must be properly understood:

1. **Not a distance metric.** Two codes with matching prefixes may share a grid cell; two points very close together on opposite sides of a grid boundary may diverge early in their prefixes. To get meters between two stored members, use `GEODIST`.
2. **Do not assume absolute compatibility across all libraries.** Verify coordinate ranges, encoding conventions, lengths, and representations when exchanging geohashes between Redis and another SDK.
3. **Not an entity identifier key.** Two distinct places can share the same geohash at a given resolution; business IDs should be stored separately as stable members.
4. **Does not guarantee infinite precision.** Redis quantizes coordinates on storage; do not take a geohash and assume you can recover the original coordinates with all decimal digits.

For an application finding "points within a 2 km radius", **do not filter solely by matching geohash prefixes**. Redis provides `GEOSEARCH` to query by radius or bounding box more appropriately; a geohash is a **representation code**, not a replacement for distance filtering.

## 6. Quick Comparison of the Three Commands

| Question | Command | Result | Behavior When Member Is Missing |
| --- | --- | --- | --- |
| Currently stored coordinates of point A? | `GEOPOS key A` | An array containing a longitude/latitude pair | Corresponding element is `nil` |
| Coordinates of A, B, and C at once? | `GEOPOS key A B C` | Three elements, each a pair or nil | Preserves nil position matching input |
| How far apart are A and B? | `GEODIST key A B km` | Numeric distance in requested unit | `nil` if either is missing |
| Geohash code of A? | `GEOHASH key A` | One code string in result array | Corresponding element is `nil` |
| Geohash codes of A and B? | `GEOHASH key A B` | Two strings/nil in order | Preserves nil position matching input |

These commands **do not write data**, so they do not refresh the key's TTL. `GEOPOS` and `GEOHASH` handle multiple members in a single call; `GEODIST` specifically takes **exactly two members** and measures the distance between them. If you need to find a set of points within a radius rather than already knowing two IDs, `GEOSEARCH` is a separate group of operations.

## 7. A Geo Index Is Just One Key: Adding, Updating, Deleting, and TTL

Because a geo set is a Sorted Set, each member represents the current position written by the application. Redis does not automatically store **movement history** whenever `GEOADD` updates an old member's coordinates; if you want history, you must design a Stream or another data store.

```redis
GEOADD lab:geo:campus 106.7000 10.8000 point:a
GEOPOS lab:geo:campus point:a
ZREM lab:geo:campus point:c
GEOPOS lab:geo:campus point:c
ZCARD lab:geo:campus
```

`ZREM` deletes a member and its position from the key. Starting from the three initial points, deleting `point:c` brings `ZCARD` down to **2**. If you remove the very last member, Redis does not keep an empty Sorted Set; the key ceases to exist as well.

### TTL Applies to the Entire Set, Not a Single Point

```redis
EXPIRE lab:geo:campus 300
TTL lab:geo:campus
GEOPOS lab:geo:campus point:a
GEODIST lab:geo:campus point:a point:b km
GEOHASH lab:geo:campus point:a
TTL lab:geo:campus
```

`EXPIRE` attaches a **300-second lifetime to the entire `lab:geo:campus` key**. Subsequent read commands do not extend it automatically; once the whole key expires, all points in the group vanish. `GEOADD` on an existing key **normally preserves the existing TTL** rather than extending it; when the key is gone and `GEOADD` recreates a new key, there is no old TTL to inherit.

If each device has an independent validity period (e.g., "do not show location if no GPS ping has arrived for 30 seconds"), **you cannot just call `EXPIRE` for one geo member**. You need to store `last_seen` or per-member expiration info and filter/clean stale members by policy, or choose another storage pattern such as separate keys with TTLs. In Redis Cluster, two index structures may live in different slots, so synchronization and multi-key transactions require dedicated design.

## 8. Precision: Coordinates, Distances, and Error

### 8.1. Coordinates Are Floating-Point, Stored with Finite Resolution

Redis uses integer-based geospatial encoding in the Sorted Set score. `GEOPOS` results when read back are **close to the input coordinates**, not guaranteed to match identically. Distance accuracy is also bounded by coordinate quantization and the approximate geographic model.

Example of two close locations:

```redis
DEL lab:geo:precision
GEOADD lab:geo:precision 106.700000 10.800000 first 106.700001 10.800001 second
GEOPOS lab:geo:precision first second
GEODIST lab:geo:precision first second m
GEOHASH lab:geo:precision first second
```

Do not assert that the distance result must be non-zero simply because the two source pairs differ in their last few digits: after quantization, very close locations can be encoded into the same resolution cell. If centimeter precision or specialized surveying accuracy is needed, evaluate an appropriate tool instead of assuming Redis satisfies it.

### 8.2. Units and Consistency

Applications must standardize:

- **Format:** use floating-point longitude and latitude in **degrees**; do not pass radians or meter distances into `GEOADD`.
- **Order:** `longitude latitude`; reversing the order can produce wrong yet valid results.
- **Distance units:** `m`, `km`, `ft`, `mi`; API response formatting must never confuse kilometers and meters.
- **Acceptable error margin:** approximate dispatch problems have different requirements from cadastral maps or indoor positioning.
- **Coordinate source:** GPS can be noisy and supplied positions may be stale; Redis does not validate sensor accuracy.

Do not use a `GEODIST` result as legal proof or a high-precision safety constraint without knowing the source coordinate quality and algorithmic limits.

## 9. Key Design and Query Patterns for Real Applications

A key can group points sharing the same scope:

```text
edu:v1:tenant:acme:geo:campuses
edu:v1:tenant:acme:geo:delivery-hubs
edu:v1:tenant:acme:geo:vehicles:region-1
```

Keys should include **tenant**, object type, scope, or schema version as needed. Members should be stable IDs, such as `campus:42` or `vehicle:7`, rather than mutable display names.

| Access Pattern | Redis Usage | When to Reconsider |
| --- | --- | --- |
| View locations of multiple campuses by ID | `GEOPOS key id1 id2 ...` | Cap ID count to avoid oversized responses |
| Measure distance between two known campuses | `GEODIST key id1 id2 km` | Must be in same key; not road travel distance |
| Display geohash code for data inspection | `GEOHASH key id` | Do not treat code as an address or permanent ID |
| Find points within a radius | `GEOSEARCH` by member or lon/lat | Need result limits, freshness, and ordering design |
| Get last known location of a vehicle | `GEOADD` updates member | Must store coordinate timestamp to prevent old updates overwriting new |
| Store route history | Do not use only one current geo key | Streams, time-series database, or suitable history store |
| Authoritative lookup needing regions/polygons/joins | Redis geo has limits | Consider PostGIS/GIS or dedicated search engine |

```mermaid
flowchart TD
    A["API needs geographic info"] --> B{"Are members already known?"}
    B -->|"Known, fetch coordinates"| C["GEOPOS"]
    B -->|"Two members known, measure distance"| D["GEODIST"]
    B -->|"Known, get location code"| E["GEOHASH"]
    B -->|"Unknown, need search around a location"| F["GEOSEARCH"]
    C --> G["Check freshness, precision, access permissions"]
    D --> G
    E --> G
    F --> G
```

To measure the distance between **two members belonging to two different keys**, `GEODIST` does not accept two key names. You can build a shared key if this measurement is frequent and valid for tenant/permission boundaries, or fetch coordinates via `GEOPOS` and calculate distance in the application with a consistent algorithm. Never merge data across tenants solely for query convenience if doing so violates access isolation.

## 10. Redis Cluster, Replication, and Concurrent Updates

### One Command on One Key

`GEOPOS`, `GEODIST`, and `GEOHASH` all operate on **one Redis key**, so in Redis Cluster the client can route the command to the primary owning that key's slot. This differs from multi-key commands that must watch out for `CROSSSLOT`.

However, a large geo key updated heavily by devices can become a **hot key** on one primary/shard. Members within one key are not automatically sharded across multiple shards. You can split by region/object group/day depending on query patterns, though cross-group measurements then require out-of-key calculation or a specially designed composite index.

### Concurrency and Stale Coordinates

`GEOADD` updates a member atomically at the Redis command level. However, two GPS sources may deliver data to the server in an order **different** from measurement time:

```text
GPS A measured at 10:00:05 -> sent slowly
GPS B measured at 10:00:08 -> sent fast

GEOADD newer position from B
GEOADD older position from A (arrives late)
=> final position in Redis may be stale data
```

Redis does not automatically know the business timestamp of a location. You must store measurement time and enforce a **update only if newer** rule—for example, conditional comparison at an authoritative store or an appropriate script/transaction. If the timestamp lives in a separate key and the position in a geo key, writing two keys must account for synchronization, retries, and same-slot rules in Redis Cluster.

### Reading from Replicas and Persistence

Replication can cause a replica to read a position **behind the primary** for a period of time. Redis persistence (RDB/AOF) helps recover state according to configuration, but does not guarantee complete GPS history or replace a primary data store. For time-sensitive or high-reliability decisions, explicitly design expectations around latency, failover, and authoritative data sources.

## 11. Performance and Operational Observability

| Issue | Consequence | Approach |
| --- | --- | --- |
| Calling `GEOPOS` for tens of thousands of members | Huge response, lots of data sent to Java | Batch moderately; fetch only members needed for display |
| Calling `GEODIST` repeatedly per pair | Many network round trips | Choose a suitable query pattern; controlled pipelining if needed |
| Single geo key holding too many rapidly changing locations | Hot key and high RAM usage on one shard | Partition by actual needs; benchmark |
| Results differ by a few decimal places from expectations | Quantized coordinates, approximate distance | Compare with reasonable tolerance, include units |
| A point disappears | `ZREM`, whole-key TTL, eviction, or deletion | Inspect `TYPE`, `ZCARD`, `TTL`, and write paths |
| Vehicle position appears stale | Delayed GPS, unversioned updates, or replica lag | Track timestamp and data age in the application |
| Slow queries computing pairwise distances in Java | Too many pairs, N × M queries | Consider `GEOSEARCH` and cap candidate count |

Inspection commands:

```redis
TYPE lab:geo:campus
ZCARD lab:geo:campus
MEMORY USAGE lab:geo:campus
TTL lab:geo:campus
INFO memory
INFO stats
```

`MEMORY USAGE` estimates the key's RAM; it depends not just on member count, but also Sorted Set encoding, member names, and metadata. `TTL` returns `-1` when the key exists without expiration, `-2` when the key does not exist, and a non-negative number of seconds when a TTL is set. `INFO stats` provides server-wide counters and does not automatically expose business-level metrics like "stale GPS location". You should also measure p95/p99 latency, cache hit/miss ratio, member counts, failed update counts, and data age in the Java application.

Avoid scanning all keys with `KEYS *` on a large Redis instance. If you only need key names, use incremental `SCAN`; if you need to read all members of a very large Sorted Set, do not unconditionally run `ZRANGE key 0 -1` in an API because the response can be enormous.

## 12. Java Example with Jedis

The example below assumes a Redis lab is running at `127.0.0.1:6379` and the Java project includes a Jedis version compatible with `JedisPooled`. The code only illustrates read/write operations on a **test key**; it does not provision Redis or install dependencies:

```java
import redis.clients.jedis.JedisPooled;

public class RedisGeoDemo {
    public static void main(String[] args) {
        String key = "lab:geo:java:campus";

        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);

            // Parameter order: longitude, latitude, member.
            redis.geoadd(key, 106.7000, 10.8000, "point:a");
            redis.geoadd(key, 106.7000, 10.8100, "point:b");

            System.out.println(redis.geopos(key, "point:a", "point:missing"));
            System.out.println(redis.geodist(key, "point:a", "point:b")); // meters
            System.out.println(redis.geohash(key, "point:a", "point:b"));

            redis.del(key);
        }
    }
}
```

Jedis versions may differ in APIs taking units, coordinate return types, and connection configuration; consult your project's exact dependency version. When the client receives `nil` from Redis, the corresponding Java type may be `null` in the result list or another response type depending on the library. **Do not map a missing location to coordinate 0,0** and keep computing distances as if it were real data.

In a production service, design the Redis access layer to:

1. Normalize and validate longitude/latitude, member ID, tenant, and distance units before calling Redis.
2. Pass and interpret results in the exact order of input members.
3. Handle missing keys/members, `WRONGTYPE` errors, timeouts, failover, and ACLs.
4. Record measurement time alongside version if positions change continuously.
5. Avoid logging precise human locations or secret tokens without proper justification and authorization.

## 13. Comprehensive Lab: Verifying the Three Commands

Only run this on a Redis instance **dedicated to practice**. You can use Docker:

```bash
docker pull redis:7.4
docker run --name redis-geo-lab --rm -d redis:7.4
docker exec redis-geo-lab redis-cli PING
docker exec -it redis-geo-lab redis-cli
```

The example container **does not publish the Redis port to the host**, and is accessed only via `docker exec`. After the last command, enter the `redis` blocks below in the interactive `redis-cli` session. If the container name already exists, verify whether it is yours; do not delete or stop another environment merely because of a name collision.

### Exercise A — Load Three Points and Read Coordinates

```redis
DEL lab:geo:exercise:campus
GEOADD lab:geo:exercise:campus 106.7000 10.8000 point:a 106.7000 10.8100 point:b 106.7100 10.8000 point:c
TYPE lab:geo:exercise:campus
ZCARD lab:geo:exercise:campus
GEOPOS lab:geo:exercise:campus point:c point:missing point:a
```

**Expected:** `GEOADD` returns 3, `TYPE` is `zset`, `ZCARD` is 3. `GEOPOS` returns three elements in the exact order **c, missing, a**, with the middle element being `nil`. Coordinates of c are near (106.7100, 10.8000), and of a near (106.7000, 10.8000).

### Exercise B — Distances and Units

```redis
GEODIST lab:geo:exercise:campus point:a point:b
GEODIST lab:geo:exercise:campus point:a point:b km
GEODIST lab:geo:exercise:campus point:a point:c mi
GEODIST lab:geo:exercise:campus point:a point:a m
GEODIST lab:geo:exercise:campus point:a point:missing m
```

**Expected:** pair A–B is near 1,100 m (~1.1 km), A–C is under 1 mi; A–A equals 0; A–missing is nil. Calculate the approximate ratio between the meter and kilometer results for the same pair of points to verify unit understanding.

### Exercise C — Geohash Code and Stability with Coordinates

```redis
GEOHASH lab:geo:exercise:campus point:a point:b point:missing
GEOADD lab:geo:exercise:campus 106.7020 10.8000 point:a
GEOPOS lab:geo:exercise:campus point:a
GEOHASH lab:geo:exercise:campus point:a
ZCARD lab:geo:exercise:campus
```

**Expected:** codes for a and b are strings, and the missing member receives nil; after updating a's position, `ZCARD` remains 3, while a's coordinates and geohash may change. Explain why a geohash is not a fixed place identifier ID.

### Exercise D — Key-Level TTL

```redis
EXPIRE lab:geo:exercise:campus 90
TTL lab:geo:exercise:campus
GEOPOS lab:geo:exercise:campus point:a
GEODIST lab:geo:exercise:campus point:a point:b km
GEOHASH lab:geo:exercise:campus point:c
TTL lab:geo:exercise:campus
```

The TTL keeps counting down and does not reset back to 90 after read commands. When the key expires, all members disappear together.

### Cleaning Up Keys Within Lesson Scope

```redis
UNLINK lab:geo:campus lab:geo:not-created lab:geo:not-a-zset lab:geo:precision lab:geo:java:campus lab:geo:exercise:campus
```

`UNLINK` removes only the listed keys; the return value may be less than the number of keys listed if any never existed or already expired. Never run `FLUSHDB` or `FLUSHALL` on a shared Redis instance. Type `exit` to leave the CLI, then run `docker stop redis-geo-lab` in the host terminal if you created the lab container.

## 14. Common Errors and Self-Check Questions

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Point stored far from expected location | Reversed latitude/longitude order | Remember `GEOADD key longitude latitude member`; compare with source coordinates |
| `GEOADD` reports invalid coordinates | Values outside Redis allowed range | Check longitude/latitude ranges and source data |
| `GEOPOS` digits differ from input values | Coordinate quantization in Redis | Compare within tolerance; do not enforce string equality |
| `GEODIST` returns nil | One or both members do not exist | Use `GEOPOS`/`ZCARD`; check key and member conventions |
| Distance does not match Google Maps route | Redis measures straight-line distance, ignoring traffic/roads | Use a routing engine if road distance/ETA is needed |
| Meter/kilometer values differ from expectations | Unit mix-up | Explicitly specify `m`, `km`, `ft`, or `mi` in commands and APIs |
| Geohash differs from another library | Different encoding convention or resolution | Check decoding rules, coordinate range, and standards across systems |
| Location updates but member count stays the same | `GEOADD` updated an existing member | Confirm with `ZCARD` and `GEOPOS` |
| Key has TTL, yet members do not expire individually | TTL applies to the entire Sorted Set | Store measurement timestamps and per-member filtering/cleanup |
| Stale data read after failover | Replica lag or unsynced update source | Monitor replication and primary-read policies |
| `WRONGTYPE` | Key is not a Sorted Set | Check `TYPE key` and key naming conventions |
| Vehicle position jumps back to an old point | Older coordinate arrived late at Redis | Use timestamp/version to prevent overwriting newer state |

Self-check:

1. In `GEOADD` and `GEOPOS`, which coordinate comes first: longitude or latitude? Why can reversing them be hard to detect?
2. How many elements does `GEOPOS key a missing b` return? How is the missing member's position represented?
3. Why might `GEOPOS` return decimal numbers slightly different from the original values sent from Java?
4. How does `GEODIST key a b km` differ from `GEODIST key a b`? When does Redis return nil instead of 0?
5. Does a 1 km straight-line distance mean the car driving route is 1 km long?
6. Should `GEOHASH` be used instead of a member ID, or should prefixes be compared to definitively decide if two points are close? Why?
7. Why does `TYPE` of a geo key return `zset`? What can happen if you update a location using `ZADD` with an arbitrary score?
8. A geo key stores the locations of thousands of vehicles. You need to detect vehicles whose GPS is older than 30 seconds. Why is key-level TTL insufficient?
9. If two location updates reach Redis out of measurement-time order, how can the final state become wrong?
10. If an application needs to find places within a 2 km radius without knowing the members beforehand, which Redis command should you consider instead of `GEODIST`?

**Remember:** `GEOPOS` returns **longitude–latitude coordinates** per member; `GEODIST` computes **approximate straight-line distance** between two members in the same key, supporting `m`, `km`, `ft`, `mi`; `GEOHASH` returns a **geohash code** representing a location, not an ID or distance. Read commands do not update coordinates or extend TTLs. Geo data lives in a **Sorted Set**—use `GEOADD` to write/update and `ZREM` to delete members. Reliable design requires checking coordinate ordering, precision error, missing data, location age, tenant boundaries, and Redis's limits compared to GIS/routing systems.
