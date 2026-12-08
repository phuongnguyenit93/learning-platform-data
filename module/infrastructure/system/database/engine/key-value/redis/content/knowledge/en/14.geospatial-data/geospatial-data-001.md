# GEOADD and the Geospatial Coordinate Model in Redis

Redis supports **geospatial** data to store points on the Earth's surface and find points near a location. Common applications include finding stores near a customer, pickup point locations, service stations, or a list of places within a radius. The starting command for this model is **`GEOADD`**: writing **longitude**, **latitude**, and **the identifier of a point** into a Redis key.

Unlike a full map or a specialized GIS database, Redis Geospatial focuses on **coordinate points** and basic distance/area queries. Redis encodes geographic locations into scores in a **Sorted Set**; therefore, you need to understand longitude–latitude ordering, coordinate limits, precision, and the effect of updating the same member.

This lesson belongs to the **Geospatial Data** chapter of the Redis module, connecting with key design, String/Hash/Set/Sorted Set/Streams, TTL, caching, transactions, replication, clustering, Java clients, and performance observability. The goal is to know how to model location data **with the right semantics** before writing nearest-neighbor queries.

> Scope: The locations and coordinates in the examples are **synthetic data for practice**. Do not use Redis Geospatial results as the sole basis for navigation, legal boundaries, cadastral surveying, safety, or decisions requiring high positional accuracy.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the structure of a geographic point consisting of **longitude**, **latitude**, and **member**.
2. Use `GEOADD` to create, append, or update locations in a Redis Geospatial key.
3. Distinguish how `GEOADD` returns the count of newly added elements versus the case of **updating** an existing member's coordinates.
4. Use the `NX`, `XX`, `CH` options and inspect data with `GEOPOS`, `GEOHASH`, and `GEODIST`.
5. Describe the mechanism of storing geographic points on a Sorted Set, latitude limits, and quantization error in coordinates.
6. Execute queries for places within a radius using `GEOSEARCH` with distances and near-to-far ordering.
7. Design appropriate keys, members, metadata, and TTLs, while recognizing limitations in Redis Cluster and under concurrent client updates.
8. Determine when Redis's point model is appropriate and when a GIS system with geometric data or more accurate measurements is required.

## 2. What Data Makes Up a Geographic Point?

A point can be represented as follows:

```text
Point:
  longitude = 106.7001   # longitude, in degrees
  latitude  = 10.7768    # latitude, in degrees
  member    = "point:a"  # point identifier in Redis
```

The components mean:

| Component | Role | Notes |
| --- | --- | --- |
| **Longitude** | East–West position, measured in degrees | Redis accepts longitude in the range **−180° to +180°** |
| **Latitude** | North–South position, measured in degrees | Redis Geospatial limits range from approximately **−85.05112878° to +85.05112878°** |
| **Member** | Unique ID of a place within the key | Writing the same member again updates its coordinates by default |
| **Geo key** | Set of geographic points within the same business scope | One Redis key holds multiple members, stored using a Sorted Set structure |

**The order is critical: `longitude latitude member`**, meaning **longitude first, latitude second**. This is easy to get wrong because many documents or map UIs present "latitude, longitude".

Example:

```text
Correct: GEOADD geo:places 106.7001 10.7768 point:a
Wrong:   GEOADD geo:places 10.7768 106.7001 point:a
```

In the wrong line, Redis interprets `106.7001` as **latitude** and returns an out-of-range coordinate error, rather than automatically swapping them for you. A subtler bug occurs when both numbers still fall within the valid range: Redis may accept the data, **but the point ends up in a completely wrong location**.

### 2.1. Which Coordinate System Does Redis Geospatial Use?

Redis Geospatial uses geographic **longitude/latitude pairs in WGS 84**, as degree values. For most application systems, this is the familiar coordinate format received from GPS or map APIs once the coordinate system is standardized.

Do not pass **planar coordinates in meters** (such as UTM or Web Mercator projected coordinates) directly into `GEOADD` expecting Redis to convert them automatically. When input data uses another CRS, the application must properly convert it to WGS 84 longitude/latitude before writing.

Redis does not require you to re-declare the reference system per key. Therefore, to avoid ambiguity, the **API contract** should explicitly specify field names and units:

```json
{
  "placeId": "point:a",
  "longitude": 106.7001,
  "latitude": 10.7768,
  "coordinateSystem": "WGS84"
}
```

The `coordinateSystem` field is application-layer metadata for illustration, **not a parameter of the `GEOADD` command**.

### 2.2. Why Is Latitude Limited to About ±85.0511°?

Redis uses an internal Geohash encoding scheme tied to the coordinate domain commonly used in Web Mercator. Consequently, the supported latitude range **does not cover the full ±90°** of the globe.

A point near the poles with a latitude such as `89°` cannot be recorded using Redis Geo. This does not mean WGS 84 latitude on Earth stops at 85°; it is a **limitation of this storage/query tool**.

## 3. Syntax and Semantics of `GEOADD`

Basic syntax:

```text
GEOADD key [NX | XX] [CH] longitude latitude member
       [longitude latitude member ...]
```

Where:

- `key` is the Redis key representing a set of points.
- Each triple consists of `longitude`, `latitude`, and `member`.
- You can write **multiple points in a single command**.
- `NX` only adds members that **do not exist yet**; it does not update existing members.
- `XX` only updates members that **already exist**; it does not create new members.
- `CH` changes the return count to also include members **whose coordinates were updated**, in addition to newly added members.

`NX` and `XX` are mutually exclusive modes; do not combine both in a single command.

**The default return value of `GEOADD` is the number of newly added members**, not the total number of valid coordinate tuples submitted. If a member already exists and you write different coordinates, the update may succeed while the command still returns `0`.

### 3.1. Creating Data for the Practice Environment

The following examples use a local Redis instance on port 6379. Only create keys prefixed with `demo:geo:` in a dedicated lab instance.

```bash
redis-cli GEOADD demo:geo:places 106.7001 10.7768 point:a
redis-cli GEOADD demo:geo:places 106.7050 10.7795 point:b
redis-cli GEOADD demo:geo:places 106.8500 10.9000 point:c
```

If the key does not exist yet, the three commands above each return `1`. You can add multiple points in one command:

```bash
redis-cli GEOADD demo:geo:more \
  106.7001 10.7768 point:a \
  106.7050 10.7795 point:b \
  106.8500 10.9000 point:c
```

The trailing `\` is Bash-style line continuation syntax. On PowerShell or other environments, you can write the command on **a single line**. When `demo:geo:more` does not exist yet, this single command returns `3`.

### 3.2. Updating the Location of the Same Member

```bash
redis-cli GEOADD demo:geo:places 106.7070 10.7800 point:b
redis-cli GEOPOS demo:geo:places point:b
```

If `point:b` already exists, the first `GEOADD` command **returns `0`** by default, yet it has updated `point:b`'s location. `GEOPOS` reflects the new coordinates, which may differ in a few decimal digits due to storage precision.

Do not treat `0` as a write failure. If your workflow needs to distinguish "newly added" from "location changed", use the appropriate counting option and/or check before/after state according to business requirements.

### 3.3. `NX`: Only Write New Points

```bash
redis-cli GEOADD demo:geo:places NX 106.7100 10.7820 point:b
redis-cli GEOADD demo:geo:places NX 106.7110 10.7830 point:d
```

`point:b` already exists, so it is not updated by `NX`; `point:d` does not exist yet, so it is added. For the commands above, the expected results are `0` and `1` respectively, assuming the state follows the exact example sequence.

Applications can use `NX` when an initial location must not be overwritten by a duplicate creation request. However, if you want to **update a moving object's location**, `NX` will block updates to existing members.

### 3.4. `XX`: Only Update Existing Points

```bash
redis-cli GEOADD demo:geo:places XX 106.7200 10.7900 point:a
redis-cli GEOADD demo:geo:places XX 106.7200 10.7900 point:missing
```

The first command updates `point:a` but may return `0` under default counting. The second command does not add `point:missing` because that member does not exist yet.

`XX` is useful when an application clearly separates **registering a place** from **updating coordinates**, preventing accidental creation of mistyped IDs.

### 3.5. `CH`: Count Changed Members as Well

```bash
redis-cli GEOADD demo:geo:places CH 106.7300 10.8000 point:a
redis-cli GEOADD demo:geo:places CH 106.7300 10.8000 point:a
```

Assuming `point:a` currently has different coordinates and no other client modifies it in between:

- The first command is expected to return `1` because the coordinates **changed**.
- The second command is expected to return `0` because the coordinates already match the stored value after Redis quantization.

In Redis, coordinate encoding has finite precision. Two slightly different input coordinates can quantize to the same stored position, causing `CH` not to reflect "input differs from the numeric string" in the way you might expect.

## 4. Redis Actually Stores Geo Data Using a Sorted Set

A Redis Geo point is **not an independent Redis key type** named `geo`. Under the hood, Redis stores location data in a **Sorted Set**:

- The ZSET **member** is the place ID.
- The **score** is a number generated from the internal **52-bit** Geohash encoding of longitude/latitude.
- Geo commands know how to decode the score to retrieve coordinates and compute neighborhoods.

Try:

```bash
redis-cli TYPE demo:geo:places
redis-cli ZCARD demo:geo:places
redis-cli ZSCORE demo:geo:places point:a
```

Result:

- `TYPE` returns `zset`.
- `ZCARD` reports the current number of **geographic members**.
- `ZSCORE` returns the **coordinate-encoded score**, **not** longitude, latitude, meters, or distance.

```mermaid
flowchart LR
    Data["GEOADD key lon lat member"] --> Encode["Encode location into Geohash score"]
    Encode --> ZSet["Redis Sorted Set"]
    ZSet --> ID["Member = point ID"]
    ZSet --> Score["Score = 52-bit location code"]
    ZSet --> Decode["GEOPOS / GEOSEARCH / GEODIST"]
```

### 4.1. What Not to Do with Geo Scores

Do not write a place's score with `ZADD` as if it were a **leaderboard score**, for example:

```text
ZADD demo:geo:places 100 point:a    # WRONG FOR GEO SEMANTICS
```

`ZADD` is a valid command for the ZSET type, but it can **corrupt the coordinate encoding meaning** that Geo commands expect. Likewise, `ZINCRBY` is not used to "move 100 meters". Just because commands operate on a ZSET does not mean a geographic score shares the same semantics as a ranking score.

Conversely, `ZREM demo:geo:places point:a` can be used to **remove a geographic member**, because it removes the member from the ZSET without writing an invalid score.

### 4.2. Geohash Is Not a Linear Distance Ordering

Points close to each other on a map tend to share certain common prefix properties when spatially encoded. However, `ZRANGE` on a Geo ZSET only returns elements in **encoded score order**; that is **not nearest-to-farthest order from an arbitrary location**.

To find the nearest points, you must use **Geo** commands such as `GEOSEARCH ... ASC` rather than looking up the smallest scores with `ZRANGE`.

## 5. Inspecting Written Data: `GEOPOS`, `GEOHASH`, and `GEODIST`

### 5.1. `GEOPOS`: Reading Back Longitude and Latitude

```bash
redis-cli GEOPOS demo:geo:places point:a
redis-cli GEOPOS demo:geo:places point:a point:b point:missing
```

`GEOPOS key member [member ...]` returns positions as **longitude, latitude** pairs for found members; nonexistent members correspond to nil values. The result may be close to the input numbers, **not necessarily identical to every decimal digit**.

The reason is that Redis encodes coordinates into a finite number of bits. `GEOPOS` decodes the stored position; it does not return the original numeric string entered by the user.

If you need to keep the measured values **exactly as sent by the source** for auditing, or store GPS accuracy metadata, store the raw data in a Hash/String or an appropriate database as well. Do not rely on `GEOPOS` as an exact copy of the measurement.

### 5.2. `GEOHASH`: Location Representation Code

```bash
redis-cli GEOHASH demo:geo:places point:a point:b
```

`GEOHASH` returns a spatial representation string for the queried members. This is a way to observe how a location is encoded, but **you should not treat the Geohash string returned by Redis as lossless original coordinates**.

The encoding has finite precision, and Redis's supported latitude range differs from the ±90° range of some other Geohash implementations. When integrating with external libraries, verify coordinate conventions, precision levels, and decoding rules; do not assume all libraries handle Geohash identically.

### 5.3. `GEODIST`: Distance Between Two Members in the Same Key

```bash
redis-cli GEODIST demo:geo:places point:a point:b m
redis-cli GEODIST demo:geo:places point:a point:b km
redis-cli GEODIST demo:geo:places point:a point:missing km
```

Syntax:

```text
GEODIST key member1 member2 [m | km | ft | mi]
```

- By default, the command returns distance in **meters** if no unit is specified.
- You can choose **km**, **ft**, or **mi**.
- Distance is calculated on a spherical Earth approximation, not road travel length.
- If either member is missing, the command returns nil; do not treat nil as zero distance.

**An example result:** two nearby points in the lab data may be a few hundred meters apart. The exact number depends on the stored coordinates, especially if the `GEOADD XX/CH` commands above modified `point:a` or `point:b`.

### 5.4. Geographic Distance and Travel Distance Are Not the Same

`GEODIST` computes distance along an approximate Earth surface, commonly known as *great-circle distance* on a spherical model. It does not account for:

- One-way streets, bridges, rivers, mountains, or terrain.
- Walking or driving distance or travel time.
- Elevation, building floors, routes, or traffic conditions.
- Zone boundaries, barriers, or legal travel paths.

To calculate delivery time or real directions, the application needs road network data and a dedicated routing service. Redis Geo is suited for **initial candidate filtering**, not as a routing engine.

## 6. Finding Places Near a Coordinate with `GEOSEARCH`

Real-world applications rarely just store points; they typically need to answer **"which points lie within radius R?"**. On Redis 6.2 and later, `GEOSEARCH` is the right command for this kind of query.

General syntax:

```text
GEOSEARCH key
  [FROMMEMBER member | FROMLONLAT longitude latitude]
  [BYRADIUS radius m|km|ft|mi | BYBOX width height m|km|ft|mi]
  [ASC | DESC]
  [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

Where:

- `FROMLONLAT` chooses the **center coordinate** passed into the command.
- `FROMMEMBER` uses the position of an existing member in the same key as the center.
- `BYRADIUS` filters by radius; `BYBOX` filters by a rectangular box of the specified dimensions.
- `ASC` sorts from nearest to farthest; `DESC` from farthest to nearest.
- `COUNT` limits the number of results; `ANY` can return early but **does not guarantee returning the exact k nearest points**.
- `WITHDIST` adds distance, `WITHCOORD` adds coordinates, `WITHHASH` adds the encoded score.

### 6.1. Example Query Near a Synthetic Point

To make results easy to verify, create **a separate key** unaffected by the update commands in the previous section:

```bash
redis-cli GEOADD demo:geo:nearby \
  106.7001 10.7768 point:a \
  106.7050 10.7795 point:b \
  106.8500 10.9000 point:c
```

Find points within a 2 km radius around `point:a`:

```bash
redis-cli GEOSEARCH demo:geo:nearby FROMMEMBER point:a BYRADIUS 2 km ASC WITHDIST WITHCOORD
```

With these synthetic coordinates, `point:a` is right at the center, `point:b` is relatively close, and `point:c` is much farther away. The expected output contains **point:a** and **point:b**, ordered by increasing distance when Redis supports the `ASC` syntax as shown above.

Search around an arbitrary coordinate without needing an existing center member:

```bash
redis-cli GEOSEARCH demo:geo:nearby FROMLONLAT 106.7001 10.7768 BYRADIUS 2 km ASC COUNT 10 WITHDIST
```

The output returns point names and their corresponding distances. The interpretation remains the same: input coordinates are **longitude first**.

### 6.2. `COUNT` and `ANY`: Limiting Results Does Not Mean the Same Thing

If a user wants the **10 nearest places within 5 km**, a common design is:

```bash
redis-cli GEOSEARCH demo:geo:nearby \
  FROMLONLAT 106.7001 10.7768 \
  BYRADIUS 5 km ASC COUNT 10 WITHDIST
```

`ASC` specifies nearest-first ordering, and `COUNT 10` limits the number of returned points.

Depending on the purpose, you can add `ANY`:

```bash
redis-cli GEOSEARCH demo:geo:nearby \
  FROMLONLAT 106.7001 10.7768 \
  BYRADIUS 5 km ASC COUNT 10 ANY WITHDIST
```

However, `ANY` allows the search mechanism to **stop once enough candidates are found**, meaning the returned set of 10 points **is not guaranteed to be the 10 nearest points across the entire range**, even if sorted among those candidates. Use this when the application only needs "some matching points in the area" and prioritizes speed over exact nearest-neighbor optimality.

### 6.3. Redis Geo Searches Points, Not Arbitrary Geometries

`BYRADIUS` is suitable for finding points within a radius. `BYBOX` is suitable for a rectangular bounding box of given dimensions. However, Redis Geo does not natively perform:

- Point-in-polygon checks with complex boundaries.
- Route analysis, intersections, or road-network coverage areas.
- Elevation queries in 3D space.
- Optimal path computation or travel time under real traffic.

If your application needs those geometric data types and queries, consider a dedicated GIS tool, such as an appropriate spatial database, and use Redis as a cache/candidate index when needed.

## 7. Member Lifecycle: Adding, Moving, Deleting, and Metadata

### 7.1. A Member Represents a Stable Identifier

You should use an **immutable ID** of the object as the member, such as:

```text
place:1001
place:1002
place:1003
```

Do not use a store name or username directly as the member if it can change or collide. Using an ID allows the application to change display names without deleting and re-adding a geographic member.

A simple model:

```text
Key Geo:    geo:places:tenant42
Member:     place:1001
Coordinate: longitude=106.7001, latitude=10.7768

Key Hash:   place:tenant42:1001
Fields:     name, status, category, address, updated_at
```

**Redis Geo only holds the location and member**; it does not automatically store full addresses, names, operating hours, or service status inside a "Geo object". Those attributes should be stored in a Hash/String or another data source.

### 7.2. Updating Location Does Not Create a New Member

```bash
redis-cli GEOADD demo:geo:nearby XX 106.7060 10.7790 point:b
redis-cli GEOPOS demo:geo:nearby point:b
redis-cli ZCARD demo:geo:nearby
```

Since `point:b` already exists, `ZCARD` keeps the same member count after moving. Updating the same member is the foundation for applications with moving objects.

However, Redis does not automatically know which coordinates are **newer according to source time**. If an older location update arrives after a newer one, it can still overwrite it. For moving vehicles/stations, you need a timestamp or sequence number in metadata and a policy to prevent stale updates.

### 7.3. Removing a Location

```bash
redis-cli ZREM demo:geo:nearby point:c
redis-cli GEOPOS demo:geo:nearby point:c
redis-cli ZCARD demo:geo:nearby
```

`ZREM` removes the member from the Sorted Set; `GEOPOS` then returns nil for the deleted member. Do not use `ZINCRBY` or `ZADD` with arbitrary scores to "delete" or "move" a point.

When metadata lives in a separate Hash, `ZREM` **does not automatically delete the Hash**. Conversely, deleting the metadata Hash **does not automatically remove the point** from the Geo index. The application must manage the lifecycle and consistency between the two keys.

### 7.4. Separating the Geo Index and the Source of Truth

An update workflow can be organized as follows:

```mermaid
flowchart TD
    Event["Place update command"] --> Validate["Validate ID / WGS84 / longitude / latitude"]
    Validate --> Persist["Save source record and version/timestamp"]
    Persist --> UpdateGeo["GEOADD index by ID"]
    UpdateGeo --> Query["GEOSEARCH to fetch candidate ID list"]
    Query --> Enrich["Read metadata / check current status"]
    Enrich --> Return["Return valid places to application"]
```

If updating the source and the Geo index are **two independent operations**, an inconsistency window can occur. For strict requirements, design a transaction/script mechanism when keys reside on the same node/slot, or an **event-driven projection** with retries, idempotency, and reconciliation when data spans multiple systems.

## 8. TTL and Time-Based Expiration of a Geo Index

Because Geo is a ZSET key, Redis TTL commands operate **at the key level**:

```bash
redis-cli EXPIRE demo:geo:nearby 3600
redis-cli TTL demo:geo:nearby
```

When the key expires, **the entire set of points** in that key ceases to be valid. Redis does not automatically apply per-member TTLs to geographic members via `GEOADD`.

| Requirement | Design Approach |
| --- | --- |
| Long-lived set of fixed places | Maintain a Geo index without TTL; manage deletions/updates via business events |
| Cache nearby search results | Store cache in a separate key and set an appropriate TTL |
| Keep only device locations updated within 5 minutes | Store activity timestamps separately; clean up expired members or use a policy-driven update model |
| All points in the key only live for one hour | Can set TTL on the whole key if it fits the lifecycle |
| Individual points have separate expirations | Need deadline metadata and a cleanup/check job or a different model |

Do not assume that calling `GEOADD` for a member automatically extends the TTL of the entire key. Member update operations in a ZSET normally **preserve the key's TTL** unless a separate command modifies the TTL.

### 8.1. Why Using Geo Scores to Delete by Timestamp Is Wrong

`ZREMRANGEBYSCORE` on a regular Sorted Set removes members based on score. However, **Geo scores encode location**, not time.

Therefore:

```text
ZREMRANGEBYSCORE geo:places 0 1700000000000
```

does not mean "delete points with old timestamps". It can wipe out large swaths of locations depending on their encoded geographic scores and cause unintended data loss.

If you need age-based retention per device, use **a separate timestamp index** (for example, a Sorted Set whose score is last-seen time) alongside a synchronization workflow with the Geo index. When both structures are updated together, consider atomicity and hash slot constraints.

## 9. Coordinates, Precision, and Edge Cases

### 9.1. Out-of-Range Coordinates

Redis does not accept arbitrary longitude/latitude values. For values outside the supported range, `GEOADD` returns an error instead of clamping or silently converting them to valid values.

Example **intentionally invalid, run only in a lab**:

```bash
redis-cli GEOADD demo:geo:invalid 106.7001 89.0000 polar-point
redis-cli GEOADD demo:geo:invalid 200.0000 10.7768 invalid-longitude
```

The first command has a latitude exceeding the limit; the second has a longitude beyond ±180°. Applications should validate coordinates at input to return user-friendly errors rather than waiting for Redis to reject them.

**Another common mistake:** swapping latitude/longitude order. When both numbers remain valid after swapping, Redis **accepts a wrong location**, which is hard to spot if you only check that the command returned `1`.

### 9.2. Decimal Digits Do Not Equal Actual Accuracy

Entering `106.7001000000` does not guarantee Redis stores all 10 decimal digits of longitude exactly. The Geo index uses quantized scores with a finite number of bits; moreover, GPS and measurement devices also have source error.

If an application requires meter, centimeter, or legal-landmark precision, you must consider:

- Accuracy and error of the **GPS source**.
- Error from **location encoding in Redis**.
- Error from distance calculation on a **spherical Earth approximation**.
- Business rules for handling points near a radius/zone boundary.

Redis Geo can serve nearby suggestion queries, but points **very close to a radius boundary** may need re-verification with an appropriate method if the outcome affects money, access rights, or safety.

### 9.3. The 180° Meridian, Polar Regions, and Points Close Across Boundaries

Longitudes `+180°` and `−180°` represent the conventional boundary region of the International Date Line. Locations on opposite sides of that line can be very close on the Earth's surface even though their numeric longitudes appear far apart when subtracted directly.

Therefore, **do not compute geographic distance** using:

```text
distance = abs(longitude1 - longitude2)
         + abs(latitude1 - latitude2)
```

This is not in meters and does not handle Earth geometry properly. Redis Geo already provides geographic distance commands; when higher measurement accuracy is needed, use specialized geodesic tools.

### 9.4. 2D Model, No Elevation

`GEOADD` does not accept altitude/z-values. Two places with the same longitude/latitude pair—one on floor 1 and one on floor 20—will have the same Geo position in the 2D model. If you need elevation-aware distance or indoor routing, you must store floor/altitude separately and use a suitable model.

## 10. GEOSEARCH and the Nearest-Store Selection Problem

Suppose a system has about 50,000 retail stores. A request to find the 10 stores closest to a customer within 5 km might include these steps:

1. Validate input `longitude`, `latitude`, and radius limits.
2. Determine the **Geo key** by a sensible scope, such as tenant or country.
3. Call `GEOSEARCH` to fetch up to a number of candidate points ordered by distance.
4. Read metadata for each ID to filter out stores that are closed, suspended, or lack the requested item.
5. If **10 valid stores** are needed, you may have to expand the candidate count or re-query when some points are filtered out in step 4.
6. Return results with the distance unit; do not imply this is driving distance.

```text
Client location (lon, lat)
       |
       v
GEOSEARCH geo:places ... BYRADIUS 5 km ASC COUNT 20
       |
       v
20 nearest Geo IDs (or fewer)
       |
       v
HGET / source of truth: status, category, opening hours
       |
       v
Business filtering -> return at most 10 valid stores
```

The key point is that **GEOSEARCH does not automatically filter metadata stored in another Hash**. If the user asks only for open stores, you cannot expect `GEOSEARCH` to understand an `isOpen=true` field stored in a different key.

### 10.1. Key Naming: Global, Per-Tenant, or Grouped?

A few options:

```text
geo:places:global
geo:places:tenant42
geo:places:city:hcm
geo:devices:active:tenant42
```

| Design | Pros | Cons |
| --- | --- | --- |
| One global Geo key | Simple queries over a single point set | Easily becomes a **hot key/hot slot**, hard to distribute load |
| One Geo key per tenant | Data isolation, smaller query set | No simple cross-tenant query in a single command |
| By region/city | Narrows scope, easier load distribution | Need to handle boundary points and objects moving between regions |
| By object type | Direct queries per group | May need to aggregate across multiple groups for one request |

No single option fits every application. Consider **actual query patterns**, key hotness, and the ability to update a point across multiple indexes.

## 11. Redis Cluster and Limitations of a Single Geo Key

Redis Cluster partitions keys into **16,384 hash slots**. One Geo key, even with many members, still belongs to **one hash slot** on one primary.

Consequences:

- A `GEOADD geo:key ...` or `GEOSEARCH geo:key ...` command operates on **one Geo key**.
- Members of the same Geo key are not automatically distributed across multiple primaries.
- A key with millions of members or very high query frequency can become a **hot key**; adding primaries does not automatically split that key.
- If using `GEOSEARCHSTORE destination source ...` or Lua/transactions updating a **Geo key and metadata key** in Cluster, participating keys in a multi-key operation must satisfy the **same hash slot** requirement.
- A hash tag such as `geo:{tenant42}:places` can co-locate keys needing atomic operations in the same slot, but putting **all tenants** into the same hash tag causes load skew.

Example of keys needing joint processing:

```text
geo:{tenant42}:places
geo:{tenant42}:metadata:1001
geo:{tenant42}:lastSeen
```

These keys share the `{tenant42}` hash tag, so they map to the same slot. If a large tenant needs significant scaling, you must evaluate regional splitting or logical partitioning, accepting that "nearest across all partitions" queries may need application-side aggregation.

### 11.1. Do Not Confuse `GEOSEARCHSTORE` with an Immutable Distance Table

Redis provides `GEOSEARCHSTORE` to store search results into a destination key. If you choose the `STOREDIST` option, result scores are stored as **distance to the center**, no longer the standard coordinate-encoded score of a Geo index.

Therefore, do not assume every `GEOSEARCHSTORE ... STOREDIST` result can be used as a Geo key for subsequent `GEOPOS` or `GEOSEARCH` calls. Understand the **score semantics of the destination key** before using it.

## 12. Java Lettuce: Basic Coordinate Writes and Reads

The following example uses **Lettuce** as the Java Redis client. The project requires a compatible `lettuce-core` dependency; assume local Redis has no ACL/TLS in the lab. APIs may vary slightly by client version, but the **longitude first, latitude second** rule never changes.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisGeoAddExample {

    public static void main(String[] args) {
        String redisUrl = System.getenv().getOrDefault(
                "REDIS_URL",
                "redis://127.0.0.1:6379"
        );

        RedisClient client = RedisClient.create(redisUrl);

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String geoKey = "demo:geo:java:places";

            // Lettuce accepts longitude, latitude, member.
            redis.geoadd(geoKey, 106.7001, 10.7768, "point:a");
            redis.geoadd(geoKey, 106.7050, 10.7795, "point:b");

            // Default distance returned by GEODIST is in meters.
            Double distanceMeters =
                    redis.geodist(geoKey, "point:a", "point:b");

            System.out.println("Meters = " + distanceMeters);

            // Member count of the Geo index: actual TYPE is Sorted Set.
            System.out.println("Points = " + redis.zcard(geoKey));
        } finally {
            client.shutdown();
        }
    }
}
```

In this example:

- Writing the same `point:a` updates its location rather than creating a second member.
- `geodist` may return `null` if a member does not exist; the application must check before using the number.
- `zcard` counts members; it neither returns all positions nor performs a nearest search.
- For radius searches, use the `GEOSEARCH` API of your chosen Lettuce version, or the corresponding query pattern; verify the API signature during actual integration.
- Connecting to Redis Cluster requires a **cluster-aware client** and an appropriate Geo key/shard strategy, not merely swapping a standalone URL.

### 12.1. Input Validation Before Calling Redis

At the Java layer, you should validate:

```java
public static void validateCoordinates(double longitude, double latitude) {
    double maxLatitude = 85.05112878;

    if (!Double.isFinite(longitude) || !Double.isFinite(latitude)) {
        throw new IllegalArgumentException("Coordinates must be finite");
    }
    if (longitude < -180.0 || longitude > 180.0) {
        throw new IllegalArgumentException("Longitude out of range");
    }
    if (latitude < -maxLatitude || latitude > maxLatitude) {
        throw new IllegalArgumentException("Latitude out of Redis Geo range");
    }
}
```

This validation avoids NaN/infinity and out-of-range coordinate inputs. It **cannot automatically detect** all cases where latitude and longitude are swapped when both numbers still fall within valid bounds. Therefore, JSON/API contracts and sample data testing remain essential.

## 13. Consistency When Multiple Clients Update Locations

For moving objects, updates can arrive **out of source order**:

```text
GPS event A: observed_at = 10:00:01, lon=106.7000
GPS event B: observed_at = 10:00:05, lon=106.7050

Redis receives B first, A later.
If you just GEOADD in arrival order:
  -> A overwrites B, moving the current position backward in time.
```

**GEOADD does not check timestamps automatically.** To avoid older updates overwriting newer ones, the application can:

1. Store `lastSeen` or a sequence number per member in a separate index.
2. Only accept updates with a valid timestamp/sequence relative to stored state.
3. Under strict requirements, **combine the version check and GEOADD** into an atomic operation (Lua/Redis Function or equivalent strategy) on the same node/slot.
4. Design retry/idempotency mechanisms to handle duplicate events and faulty GPS sources.
5. Run a reconciliation job to verify the index against source data when recovering from failures.

If metadata and coordinates live in two separate keys, in Redis Cluster you must place those keys in the same hash slot if using Lua/transactions to atomically update both keys. When data spans multiple systems, Redis does not provide an atomic transaction across external DBs/APIs.

## 14. Performance and Memory Cost

Redis Geo is built on Sorted Sets, so basic performance characteristics relate to ZSET operations:

| Operation | Cost Characteristics | Usage Guidance |
| --- | --- | --- |
| `GEOADD` add/update one point | Typically involves O(log N) ZSET operations for N members | Suitable for ID-based updates; rate-limit writes on very hot data |
| `GEOPOS` one/a few members | Member lookup in Redis structure | Read known locations without scanning all points |
| `GEODIST` two members | Look up both members' positions and compute distance | Useful when both point IDs are already known |
| `GEOSEARCH` by area | Finds candidates using spatial encoding, then filters by distance/box | Cost scales with point density, radius, and result count |
| `GEOSEARCH ... ASC` | Adds distance-sorting overhead | Avoid abusing with huge radii and massive result sets |
| `ZCARD` | O(1) | Count members across the whole key |
| `ZREM` | O(log N) per member | Remove a location when an object leaves scope |

**Do not treat a small radius as a guarantee of constant-time execution.** Point density within an area can be very high; a "5 km query in a dense downtown" can be far heavier than "50 km in a sparse region". Returning thousands of coordinates and distances also consumes network bandwidth and client memory.

### 14.1. Metrics to Observe

```bash
redis-cli TYPE demo:geo:nearby
redis-cli ZCARD demo:geo:nearby
redis-cli MEMORY USAGE demo:geo:nearby
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

- `MEMORY USAGE` reports the estimated memory Redis uses for the key.
- `INFO commandstats` helps monitor call counts and execution time by command group.
- `SLOWLOG` focuses on server command execution time, excluding full network time or metadata enrichment.
- Measure **p95/p99** query latency in the application, number of candidates returned, rate of points filtered out due to invalid status, and number of requests requiring radius expansion.
- Track **location update lag** to detect whether the index falls behind the GPS/DB source.

### 14.2. Avoid Using the Geo Index as the Sole Source of Truth

If source metadata is critical or positions require crash recovery, consider:

- AOF/RDB, persistence settings, and data sync timing.
- Replication and the risk of replica lag after updates.
- Backup/restore and the ability to **rebuild the Geo index from source data**.
- TTL, accidental whole-key deletion, and migration operations.
- Auditability of raw GPS data; Geo scores do not preserve every input decimal digit.

Redis Geo is usually best suited as a **fast query index** or location cache layer, while the primary data source and location quality rules should be managed separately.

## 15. Common Pitfalls and Troubleshooting

| Symptom or Error | Possible Cause | Resolution |
| --- | --- | --- |
| `GEOADD` reports invalid coordinates | Longitude exceeds ±180 or latitude exceeds ±85.05112878 | Validate coordinate bounds before sending |
| Point appears in an unexpected place | Passed latitude before longitude | Standardize on `longitude latitude member` and test with sample data |
| `GEOADD` returns `0`, mistaken for write failure | Member already existed and was updated | Understand the default return value; read back with `GEOPOS` or consider `CH` |
| `NX` does not move location | `NX` only adds nonexistent members | Use default update/`XX` per business logic |
| `XX` does not create new place | `XX` only updates existing members | Use `GEOADD` or `NX` for new registrations |
| `GEOPOS` does not match input coordinates identically | Redis encodes coordinates with finite precision | Store raw coordinates separately if required |
| `ZSCORE` returns a large confusing number | Score is an encoded location, not coordinates or distance | Use `GEOPOS` / `GEODIST` |
| Using `ZADD` breaks `GEOSEARCH` results | Wrote a score not following Geo encoding | Only use `GEOADD` to create/update locations |
| `GEODIST` returns nil | One of the two members is missing | Check `GEOPOS`, member lifecycle, and key |
| `GEOSEARCH` misses open places | Redis only filters spatially; metadata lives elsewhere | Over-fetch candidates and filter metadata in the application |
| `COUNT ... ANY` does not return the globally nearest points | `ANY` allows early termination | Omit `ANY` when exact nearest points within the search range are required |
| Geo key disappears after `EXPIRE` | TTL applies to the whole Geo key | Use separate TTL for caches; manage per-member lifecycle |
| Trying to delete old points by timestamp score | Score encodes location, not time | Maintain a separate `lastSeen` index |
| Multi-key script reports `CROSSSLOT` | Geo key and metadata sit in different hash slots | Design hash tags sharing the operation scope |
| Huge Geo key overloads a primary | All members of one Geo key live in one slot | Split keys by tenant/region; manage cross-region queries and aggregation |
| Location reverts backward in time | Older event arrived after newer event | Atomically compare version/timestamp before `GEOADD` |
| Fewer places displayed than `COUNT` | Some candidates failed metadata checks or too few points exist in area | Choose appropriate candidate fetching/limit strategy |
| Treating Redis distance as travel time | Geo lacks road network and traffic | Use a routing service when real travel distance is needed |

## 16. Comprehensive Lab Exercise

**Scenario:** An application displays synthetic pickup points near a customer. Each place has a stable ID; Redis stores coordinates in a Geo key, while business metadata resides elsewhere.

### Step 1. Create the Geo Index

```bash
redis-cli GEOADD demo:geo:exercise \
  106.7001 10.7768 pickup:a \
  106.7050 10.7795 pickup:b \
  106.8500 10.9000 pickup:c

redis-cli TYPE demo:geo:exercise
redis-cli ZCARD demo:geo:exercise
```

**Expected result:** The key type is `zset` and the member count is 3, assuming no prior data existed.

### Step 2. Find Nearest Points Within 2 km

```bash
redis-cli GEOSEARCH demo:geo:exercise \
  FROMLONLAT 106.7001 10.7768 \
  BYRADIUS 2 km ASC WITHDIST WITHCOORD
```

**Expected result:** `pickup:a` and `pickup:b` lie inside the area, while `pickup:c` is far away and excluded. Ordered by increasing distance; exact decimals depend on Redis decoded coordinates.

### Step 3. Move a Point and Measure Distance

```bash
redis-cli GEOADD demo:geo:exercise XX CH 106.7100 10.7810 pickup:b
redis-cli GEOPOS demo:geo:exercise pickup:b
redis-cli GEODIST demo:geo:exercise pickup:a pickup:b km
```

**Question:** Why is `ZCARD` still 3?

**Answer:** `pickup:b` is an existing member; `XX` allows updating it and `CH` counts changes, **without creating a fourth member**.

### Step 4. Query a Nonexistent Member

```bash
redis-cli GEOPOS demo:geo:exercise pickup:missing
redis-cli GEODIST demo:geo:exercise pickup:a pickup:missing km
```

**Answer:** The corresponding results are nil because the member does not exist; do not treat nil as zero coordinates or zero distance.

### Step 5. Clean Up Lab Data

```bash
redis-cli UNLINK demo:geo:exercise
```

Delete only the lab's `demo:geo:exercise` key. Never run `FLUSHDB` or `FLUSHALL` on a shared Redis instance.

## 17. Applied Questions with Answers

**Question 1.** Why does `GEOADD` syntax taking longitude before latitude easily cause application bugs?

**Answer:** Many other APIs present latitude before longitude. If the order is swapped, the command may be rejected for exceeding latitude bounds, or worse, accepted while storing a wrong location. Clear data contracts and validation are required.

**Question 2.** A `GEOADD` on an existing member returns `0`. Does that definitely mean the operation failed?

**Answer:** No. By default, the result counts **newly added members**. Writing an existing member again can update its coordinates successfully. Use `GEOPOS` to inspect or `CH` when you need the count of changed members.

**Question 3.** Why is `TYPE geo:places` equal to `zset`?

**Answer:** Redis stores geographic members in a Sorted Set, using a location-encoded score (internal Geohash). Geo is a group of commands and a score convention, not a separate key type.

**Question 4.** Is the score returned by `ZSCORE geo:places point:a` the distance from point a to point b?

**Answer:** No. The score is the encoded location value of **one member**. To compute the distance between two points in the same Geo key, use `GEODIST`.

**Question 5.** An application wants to find the five nearest places within 5 km. Should `ANY` be added to `COUNT 5`?

**Answer:** No, if the requirement strictly demands the **five nearest points** in range. `ANY` can select enough candidates early without guaranteeing the global nearest within the area; to prioritize nearest, use `ASC COUNT 5` without `ANY`.

**Question 6.** An application uses `GEOSEARCH` to select delivery points; can it take driving distance from `WITHDIST`?

**Answer:** No. That is an approximate geographic distance between coordinates without considering the road network. A routing service is required for actual travel distance/time.

**Question 7.** A Geo key has 100,000 members, and each member needs its own 5-minute TTL since its last GPS ping. Does `EXPIRE geo:key 300` satisfy this?

**Answer:** No. `EXPIRE` applies to the entire key. You need to store per-member last-seen/expiry and have a policy to evict expired members, or design an appropriate data partitioning scheme.

**Question 8.** Why shouldn't `ZREMRANGEBYSCORE` with timestamps be used on a Geo key?

**Answer:** Because the score of a Geo key **is not a timestamp**. The command compares encoded location values against timestamp numbers, causing incorrect or meaningless deletions. If time-based cleanup is needed, design a separate timestamp index.

**Question 9.** When a place's metadata has `status=closed`, does `GEOSEARCH` automatically exclude that place?

**Answer:** No. Redis Geo only knows positions and members; to filter by status, the application must cross-check metadata or maintain an index designed for that query.

**Question 10.** On Redis Cluster, does a very large Geo key automatically shard its members across shards?

**Answer:** No. **The entire key resides in one slot.** To distribute load, you must split into multiple Geo keys by an appropriate scope while handling cross-region queries and boundary points.

## 18. Key Takeaways

- **`GEOADD key longitude latitude member`**: always pass **longitude first, latitude second**, in **degrees** per WGS 84 conventions.
- Redis Geo supports longitudes **−180° to +180°**, but only accepts latitudes roughly **−85.05112878° to +85.05112878°**.
- **One member is one unique point in a Geo key.** Writing the same member updates its location; a default `GEOADD` return of `0` does not mean the operation failed.
- **`NX`** only adds new points, **`XX`** only updates existing points, and **`CH`** changes the count to also include changed coordinates.
- **Redis stores Geo using a Sorted Set.** The score is a 52-bit location code, not longitude, distance, or timestamp.
- Use **`GEOPOS`** to read approximate coordinates, **`GEODIST`** to measure geographic distance, and **`GEOSEARCH`** to find points by area; do not treat Redis distance as road travel distance.
- **TTL applies to the entire key**, not individual points. Metadata, GPS source accuracy, and update timestamps require separate modeling when business rules demand them.
- **One Geo key belongs to one hash slot** in Redis Cluster. Design partitioning by tenant/region and account for cross-slot rules on multi-key operations.
- Geo results are suitable for **location-based candidate filtering**, not as a replacement for GIS systems, routing engines, or decision workflows requiring high-precision geometric measurements.

Once you understand how Redis represents longitude, latitude, and members, you can use `GEOADD` to build a compact Geo index, verify it with `GEOPOS`/`GEODIST`, and expand into nearest-neighbor queries. Always pair the Geo index with a reliable source of truth, ordered update mechanisms, and location quality monitoring.
