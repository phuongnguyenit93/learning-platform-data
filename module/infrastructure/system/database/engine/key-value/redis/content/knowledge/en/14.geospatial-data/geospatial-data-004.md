# Distance Units, Coordinate Bounds, and Result Ordering

Redis supports storing geographic locations as **longitude–latitude** pairs and finding places located within a region around a query center. This forms the foundation for features such as finding the nearest stores, filtering pickup points within a radius, recommending service centers, and displaying matching places on a map. However, results are only trustworthy when the application properly understands **distance units**, **coordinate bounds**, and **return ordering**.

This lesson belongs to the **Geospatial Data** chapter of the Redis module. The focus is on the `GEOADD`, `GEODIST`, and `GEOSEARCH` commands along with the `BYRADIUS`, `BYBOX`, `ASC`, `DESC`, `COUNT`, and `ANY` options. Alongside Redis CLI operations, this article explains the distance measurement model, input validation in Java, common mistakes, and limitations when applied to production systems.

## 1. Learning Objectives

After studying this lesson, you can:

- Correctly call `GEOADD key longitude latitude member` and distinguish longitude from latitude.
- State the exact longitude and latitude bounds that Redis can index.
- Distinguish `m`, `km`, `ft`, and `mi`; know which command defaults to meters and which require specifying a unit.
- Use `GEODIST` and `GEOSEARCH` to measure and search distances with consistent units.
- Explain the effects of `ASC`, `DESC`, `COUNT n`, and `COUNT n ANY`.
- Understand why Redis geographic distance is not driving distance and why returned coordinates may differ slightly from inputs.
- Design tests, validate coordinates, and select the nearest-search approach that matches business requirements.

## 2. How Does Redis Represent Geographic Locations?

Redis stores a geospatial index as a **Sorted Set**. When you call `GEOADD`, Redis encodes the coordinate pair into a 52-bit integer geohash value used as the member's score. Geospatial commands use this structure to narrow down the search area, then verify the actual distances of candidates.

```text
Redis key: demo:geo:places      Redis type: zset

Member          Longitude       Latitude
center          106.700         10.800
east-near       106.705         10.800
north-near      106.700         10.810
far-away        106.900         10.900

Each member has a position (longitude, latitude).
Internal score: encoded geohash, NOT km or meters.
```

You must distinguish:

- **Redis key**: identifier of the place collection, e.g., `demo:geo:places`.
- **Member**: unique name or ID of the place, e.g., `store:101`.
- **Coordinates**: longitude and latitude corresponding to the member.
- **Sorted Set score**: geohash code for indexing; not the distance to the user.

If a member is updated via `GEOADD` with new coordinates, that member's geographic position changes. `ZRANGE` ordering by geohash score does not naturally correspond to near-to-far order from an arbitrary center.

### 2.1. Do Not Mistake GEO for Travel Distance

Redis uses an approximate spherical Earth model and a surface distance formula, commonly called *great-circle distance* or a Haversine-based calculation. This is **direct surface geographic distance**, not:

- Motorbike or car route length along roads.
- Estimated travel time factoring in current traffic.
- Walking distance accounting for bridges, rivers, alleys, or one-way streets.
- 3D spatial distance accounting for elevation.

For instance, two places on opposite sides of a river may be very close according to `GEODIST`, yet driving requires a long detour. Redis is well suited for fast initial candidate filtering by location; routing or travel-time estimation requires a dedicated map/routing service.

## 3. Coordinate Order: Longitude First, Latitude Second

Command to store a location:

```redis
GEOADD key longitude latitude member [longitude latitude member ...]
```

Redis requires **longitude first, latitude second**. In some UIs, APIs, or GPS feeds, coordinate pairs are displayed as `(latitude, longitude)`. Passing that order directly into Redis can place a location in the wrong region or cause the command to be rejected for exceeding bounds.

| Quantity | Common Names / Shorthand | Position in GEOADD | Meaning |
| --- | --- | --- | --- |
| Longitude | Longitude, lon, x | First parameter | East/west relative to the Prime Meridian |
| Latitude | Latitude, lat, y | Second parameter | North/south relative to the Equator |

Example synthetic locations in the Vietnam region:

```redis
GEOADD demo:geo:places 106.700 10.800 "center"
GEOADD demo:geo:places 106.705 10.800 "east-near"
GEOADD demo:geo:places 106.700 10.810 "north-near"
GEOADD demo:geo:places 106.900 10.900 "far-away"
```

The coordinates and IDs in this example are solely for practicing algorithms, **not verified business addresses**.

You can inspect the coordinates stored by Redis:

```redis
GEOPOS demo:geo:places center east-near
```

`GEOPOS` returns longitude and latitude pairs in that order. Results may differ from input in a few decimal digits due to finite-precision location encoding; do not use exact decimal string comparison in tests.

## 4. Coordinate Bounds Accepted by Redis

Not every meaningful longitude–latitude pair on Earth can be indexed by Redis GEO.

| Component | Minimum Valid Value | Maximum Valid Value | Unit |
| --- | ---: | ---: | --- |
| Longitude | `-180` | `180` | Degrees |
| Latitude | `-85.05112878` | `85.05112878` | Degrees |

These bounds stem from the coordinate domain supported by Mercator-style indexing. In standard geography, latitude ranges from `-90°` to `90°`, but Redis GEO **cannot index areas very close to either pole** outside roughly ±85.05112878°.

### 4.1. Valid and Invalid Values

```redis
GEOADD demo:geo:limits 0 0 equator
GEOADD demo:geo:limits -180 0 west-edge
GEOADD demo:geo:limits 180 0 east-edge
```

These coordinate pairs lie within the valid domain.

Conversely:

```redis
GEOADD demo:geo:limits 181 10 invalid-longitude
GEOADD demo:geo:limits 10 90 north-pole
GEOADD demo:geo:limits 10 -86 beyond-south-limit
```

These `GEOADD` commands have out-of-range coordinates and will return an error. Redis **does not silently clamp** longitude `181` to `180` or latitude `90` to `85.05112878`.

A production system should validate coordinates **before sending them to Redis** to return clear business errors, while still handling Redis-side errors because client validation does not replace server checks.

### 4.2. Negative Longitude and Negative Latitude Are Valid

Negative coordinates are not errors:

- Negative longitude indicates west of the Prime Meridian.
- Negative latitude indicates south of the Equator.
- A value of `0` for longitude or latitude is also valid.

Example:

```redis
GEOADD demo:geo:world -73.9857 40.7484 "point-west"
GEOADD demo:geo:world 151.2093 -33.8688 "point-south"
```

Never write validation requiring "longitude/latitude must be greater than 0", as that rejects half the world's valid locations.

### 4.3. Controlling NaN, Infinity, and Missing Coordinates

Input can come from JSON, CSV, GPS, or external APIs. Reject:

- `null` / missing values;
- Strings that cannot be parsed as numbers;
- `NaN` or `Infinity`;
- Out-of-bounds values;
- Swapped coordinate pairs;
- Values in radians mistakenly passed as **degrees**.

Specifically, `106.7` and `10.8` only fit one way cleanly: if swapped to `10.8 106.7`, latitude exceeds bounds and Redis rejects it; however, for smaller pairs of numbers, swapping the order can **still be numerically in bounds while pointing to the wrong place**. Thus min/max range checks alone are insufficient: verify the coordinate source's data contract.

### 4.4. Map Boundaries and Near-Polar Regions

When querying near the 180° meridian or areas close to the latitude limits, Earth geometry behaves differently from a flat plane. Do not write your own check like:

```text
abs(lonA - lonB) < threshold
abs(latA - latB) < threshold
```

as a substitute for geographic distance: the physical distance per degree of longitude varies with latitude, and meridians wrap around ±180°. Use proper GEO search commands or geospatial algorithms designed for high-accuracy requirements.

## 5. Four Supported Distance Units

Redis GEO commands use four unit symbols:

| Redis Unit | Meaning | Exact / Approximate Conversion |
| --- | --- | --- |
| `m` | Meter | 1 m |
| `km` | Kilometer | 1 km = 1,000 m |
| `ft` | Foot | 1 ft = 0.3048 m |
| `mi` | Mile (Imperial/US) | 1 mi = 1,609.344 m |

For data in Vietnam, `m` or `km` is normally used. Use `ft`/`mi` when compatibility with UIs and datasets using imperial units is needed.

**There are no `cm`, `nm`, or `degree` units** among those choices. To query a 500 cm radius, convert it to `5 m` first. Redis GEO does not accept comma-formatted decimals like "0,5 km" used in some locales; use a decimal point in commands, such as `0.5 km`.

### 5.1. Which Commands Require Specifying a Unit?

| Command | Is Unit Required? | Default When Omitted |
| --- | --- | --- |
| `GEODIST key member1 member2 [unit]` | Optional | `m` |
| `GEOSEARCH ... BYRADIUS radius unit` | **Required** | None |
| `GEOSEARCH ... BYBOX width height unit` | **Required** | None |
| `GEOSEARCHSTORE ... BYRADIUS/BYBOX ... unit` | **Required** | None |
| `GEOADD key longitude latitude member` | No distance unit parameter | Coordinates are always in **degrees** |

Lowercase units like `m`, `km`, `ft`, `mi` work across common Redis versions. Support for **uppercase unit names** was added in Redis 7.0; for Redis 6.2 compatibility, use lowercase.

### 5.2. Unit Conversion Mistakes

Suppose the product requirement is "3 km radius":

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 3 km ASC
```

Equivalent in units to a 3,000 m radius:

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 3000 m ASC
```

But **not equivalent** to:

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 3 m ASC
```

The last command searches within only 3 meters, 1,000 times smaller than 3 km. Name variables with explicit units such as `radiusMeters` or `radiusKm`, avoiding generic names like `distance` when multiple application layers use different units.

## 6. GEODIST: Measuring Distance Between Two Members

`GEODIST` returns the geographic distance between two existing members in the same GEO index:

```redis
GEODIST key member1 member2 [m|km|ft|mi]
```

Example from the public dataset in the Redis documentation:

```redis
GEOADD demo:geo:sicily 13.361389 38.115556 Palermo 15.087269 37.502669 Catania
GEODIST demo:geo:sicily Palermo Catania
GEODIST demo:geo:sicily Palermo Catania km
GEODIST demo:geo:sicily Palermo Catania mi
```

Corresponding illustrative output:

```text
GEODIST ...                     -> "166274.1516" (m)
GEODIST ... km                  -> "166.2742"    (km)
GEODIST ... mi                  -> "103.3182"    (mi)
```

Numbers may be rounded for display and depend on the encoded positions stored in Redis. Distance is computed on an approximate spherical Earth model, not along roads; geographic error of the model can be significant in scenarios demanding specialized precision.

### 6.1. What If One of the Two Members Is Missing?

```redis
GEODIST demo:geo:sicily Palermo missing-city km
```

The result is `nil` (null at the corresponding protocol level), **not 0 km**. Zero is a valid distance between two coincident locations or locations indistinguishable at data resolution; confusing null with 0 can make the application treat "no data" as "right next door".

### 6.2. GEODIST Does Not Accept Arbitrary Coordinates

`GEODIST` requires **two members** already present in the same GEO key. If the query center is a user's GPS coordinate not stored as a member, use `GEOSEARCH ... FROMLONLAT ...` to find places in range; when an independent distance calculation is needed, apply a geographic formula in the application or design an appropriate data management approach. There is no need to create a temporary member for every query if `GEOSEARCH` already meets the requirement.

## 7. GEOSEARCH: Choosing a Circle or a Rectangle

`GEOSEARCH` is supported from Redis 6.2 onward and is the modern replacement for `GEORADIUS`/`GEORADIUSBYMEMBER`, which have been deprecated in Redis.

Main syntax:

```redis
GEOSEARCH key
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius unit | BYBOX width height unit
  [ASC | DESC]
  [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

Multiple lines above are only for showing syntax; when running in `redis-cli`, enter the entire command on one line or use valid shell line continuation.

You must select:

- **One center source:** `FROMMEMBER` or `FROMLONLAT`.
- **One shape:** `BYRADIUS` or `BYBOX`.

### 7.1. Searching Within a Circle Using BYRADIUS

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 5 km
```

This command finds members within a 5 km radius around longitude 106.700, latitude 10.800. Because **neither `ASC` nor `DESC` is specified**, do not assume the returned order is near-first or far-first.

To get distances and prioritize nearest first:

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 5 km ASC WITHDIST
```

Distances in `WITHDIST` are returned in **km**, matching the unit used in `BYRADIUS`.

### 7.2. Searching Around an Existing Member

```redis
GEOSEARCH demo:geo:places FROMMEMBER center BYRADIUS 5 km ASC WITHDIST
```

This is convenient when the center is a store, warehouse, or service point already stored in the same Redis GEO key. There is no need to query `GEOPOS` and pass coordinates into another command.

### 7.3. Searching by Bounding Box Using BYBOX

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYBOX 5 3 km ASC WITHDIST
```

The command above searches within a **rectangular area 5 km wide and 3 km high** around the center. Do not mistake this for a 5 km radius: `BYBOX` has different coverage from `BYRADIUS`.

`BYBOX` is useful for selecting regions around a map viewport or constraining space in two dimensions; `BYRADIUS` fits requirements like "within at most N km of current location".

### 7.4. Relationship Between Shape and Returned Distance

With `BYRADIUS`, resulting points lie inside a circle by direct distance to the center. With `BYBOX`, a point at a corner of the rectangle can be **farther from the center than half the width or half the height**. `WITHDIST` still returns the **distance from the center to each point**, in the query unit.

Therefore, do not deduce that `BYBOX 5 3 km` always returns points within a 2.5 km radius. The two filters have different boundaries.

## 8. Sorting ASC and DESC: Nearest First or Farthest First?

Redis provides these options:

- `ASC`: sorts results by distance **ascending**, with places closer to the center appearing first.
- `DESC`: sorts results by distance **descending**, with farther places appearing first.
- **Unspecified:** no guarantee on distance order; do not infer proximity from element position in the response.

### 8.1. Controlled Sorting Example

Prepare a dataset with points along the same latitude near the Equator:

```redis
DEL demo:geo:ranking
GEOADD demo:geo:ranking 0 0 center 0.01 0 east-1 0.03 0 east-3 0.20 0 far
```

These coordinates are chosen purely for illustration: `east-1` is about 1.1 km from the center, `east-3` is about 3.3 km, and `far` is about 22 km.

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
```

Expected order:

```text
1. center   — near 0 km
2. east-1   — approx. 1.1 km
3. east-3   — approx. 3.3 km

far is outside the 5 km radius.
```

Switching to `DESC`:

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km DESC WITHDIST
```

Expected order reverses: `east-3`, `east-1`, `center`.

### 8.2. Do Not Confuse GEOSEARCH ASC/DESC with ZSet Score

Redis stores GEO in a Sorted Set, but the **internal score contains a geohash**, not the distance to the current center. Thus:

```redis
ZRANGE demo:geo:ranking 0 -1 WITHSCORES
```

is not equivalent to:

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
```

`ZRANGE` sorts by geohash score; `GEOSEARCH ... ASC` sorts by distance to the chosen center. If the goal is ranking nearest places, use `GEOSEARCH`'s sorting option.

### 8.3. Two Locations with Equal Distance

In practice, places can have equal or nearly equal distances after coordinate rounding. Do not expect a fixed **secondary sort order** between two equal-distance members if Redis does not guarantee a business-appropriate tie-breaking rule.

If the UI needs deterministic ordering on equal distances, the application can apply a secondary criterion such as `storeId` or `name` after receiving results, using an explicit tie-break policy. However, if results were already truncated by `COUNT`, client-side sorting **will not bring back members that were dropped earlier**.

## 9. COUNT and ANY: Limiting Results Differs from Picking Exact N Nearest

This is the most commonly misunderstood part of location search systems.

### 9.1. COUNT Without ANY

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 30 km ASC COUNT 2 WITHDIST
```

Meaning: find places within a 30 km radius, **sort nearest first**, and return at most 2 results. On the dataset above, `center` and `east-1` are expected.

The `ASC COUNT 2` option suits the question "two nearest places in the area" when the application needs all matching candidates considered for distance ranking. However, Redis may still inspect many candidates in a large region; `COUNT 2` **does not guarantee the query is cheap just because few results are returned**.

Without `ASC`, `COUNT` only caps result count without guaranteeing distance order. To get "nearest", explicitly specify `ASC`.

### 9.2. COUNT n ANY

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 30 km ASC COUNT 2 ANY WITHDIST
```

`ANY` lets Redis **stop early once enough results are found**, reducing search work in many cases. Important trade-off: the chosen results **are not necessarily the two nearest places across the whole area**. Redis documentation also notes that results may not guarantee expected ordering in some combinations with `ANY`.

Therefore:

- **Prioritizing exact nearest per Redis measurement:** use `ASC COUNT n`, **without `ANY`**.
- **Prioritizing speed, accepting any qualifying places:** consider `COUNT n ANY`.
- **Needing the farthest:** use `DESC COUNT n` without `ANY` if you truly want the farthest by distance in the area.

Do not use `ANY` for workflows where missing a closer place has major impact, such as selecting the strictly nearest emergency responder.

### 9.3. Decision Comparison

| Query | Distance Criteria Guarantee | Trade-off |
| --- | --- | --- |
| `BYRADIUS 5 km` | Filters by area, **no order guaranteed** | Returns all matching members |
| `BYRADIUS 5 km ASC` | Near → far | Sorting cost |
| `BYRADIUS 5 km DESC` | Far → near | Sorting cost |
| `BYRADIUS 5 km ASC COUNT 10` | Up to 10 nearest members among matches | May still inspect many candidates |
| `BYRADIUS 5 km COUNT 10 ANY` | Up to 10 arbitrary matching members, not guaranteed nearest | Can reduce work |
| `BYRADIUS 5 km ASC COUNT 10 ANY` | Has `ASC` but **do not rely on it for global top-10 nearest** | Prioritizes early stopping |

`COUNT` is not like `OFFSET` pagination. `GEOSEARCH` has no "page 2" parameter by geographic order. Re-issuing a query with a larger `COUNT` and slicing client-side can work for small UIs, but does not produce stable snapshot pagination when positions and members change continuously.

## 10. WITHDIST, WITHCOORD, and WITHHASH: Parsing Responses Properly

`GEOSEARCH` can return additional details:

| Option | Extra Content | When Useful |
| --- | --- | --- |
| `WITHDIST` | Distance to center, in query units | Display "1.2 km away", verify sorting |
| `WITHCOORD` | Longitude and latitude of member | Plot markers or cross-check coordinates |
| `WITHHASH` | 52-bit integer geohash of member | Location structure diagnostics, rarely needed in UI |

Example:

```redis
GEOSEARCH demo:geo:sicily FROMLONLAT 15 37 BYRADIUS 200 km ASC WITHDIST WITHCOORD
```

The response contains records with member, distance, and coordinate pair. Using the `Palermo` and `Catania` data from earlier, `Catania` is closer to the center and comes first under `ASC`. Returned distances are approximately 56 km and 190 km respectively in the Redis documentation example.

**You must decode the response based on the exact options requested.** With no `WITH*` options, results contain only member names. Adding `WITHDIST`, `WITHCOORD`, or `WITHHASH` includes additional fields per item in a nested structure. Do not write a parser assuming every query returns a fixed layout.

### 10.1. Units of WITHDIST

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5000 m ASC WITHDIST
```

Both queries describe the same radius, yet distances in the first response are in **km** and in the second are in **m**. That is not a rounding error: the requests specified different units. With `BYBOX`, distances likewise follow the unit specified for the shape.

### 10.2. WITHHASH Is Not Distance

The `WITHHASH` value is an internal geohash code. Never divide this number by 1,000 to get km, nor subtract two geohash codes to infer distance. For distance:

- `GEODIST` between two existing members;
- `GEOSEARCH ... WITHDIST` between the center and matching places;
- Other geospatial tools when requirements exceed Redis GEO's scope.

## 11. GEOSEARCHSTORE and the Score Pitfall When Saving Results

`GEOSEARCHSTORE` lets you save the query result list into another Sorted Set:

```redis
GEOSEARCHSTORE demo:geo:nearest demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3
```

By default, scores stored in the destination remain **location geohashes**, so the destination continues to hold valid geospatial data.

If you add `STOREDIST`:

```redis
GEOSEARCHSTORE demo:geo:distance-ranking demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3 STOREDIST
ZRANGE demo:geo:distance-ranking 0 -1 WITHSCORES
```

Then the destination score becomes the **distance from the center in km**, convenient for `ZRANGE` ranking by stored distance. However, the score **is no longer a geohash location code**; do not treat the `demo:geo:distance-ranking` key as a valid GEO index for further geospatial searches.

The two storage modes serve different purposes:

| Storage Mode | Score in Destination | Use Case |
| --- | --- | --- |
| Default `GEOSEARCHSTORE` | Member geohash | Sub-location index |
| `GEOSEARCHSTORE ... STOREDIST` | Distance to query center | Distance leaderboard at store time |

The stored result set is a **snapshot at command execution time** and does not auto-update when source members move. For ongoing use, manage refreshes, TTLs, and destination cleanup. In Redis Cluster, multi-key commands like `GEOSEARCHSTORE` must respect the **same hash slot** constraint for source and destination keys.

## 12. Error, Precision, and Boundary Cases

### 12.1. Coordinates Are Quantized

Redis encodes positions into a finite-bit geohash. Consequently:

```redis
GEOADD demo:geo:precision 106.70012345 10.80012345 test-point
GEOPOS demo:geo:precision test-point
```

The numbers from `GEOPOS` may **not match every digit** of the input. This is a consequence of storage resolution, not automatically corrupted data. Tests should use reasonable positional tolerance and avoid exact float string equality.

### 12.2. Geographic Measurements Are Approximate

Redis assumes a spherical Earth. Earth's true shape is closer to an ellipsoid and road routes often differ vastly from direct geographic distance; for surveying, aviation, cadastral, or legal applications requiring very high precision, Redis GEO **cannot replace a dedicated GIS system**.

If a location lies a few meters from a search boundary according to another data source, whether it tests "inside" or "outside" can be affected by input measurement error, encoding, and the distance model. Define appropriate tolerance margins or verify with a tool of matching precision.

### 12.3. Query Center and Mutating Data

A single `GEOSEARCH` is processed by Redis as one command. However, in a multi-step system:

```text
1. GEOSEARCH finds 10 nearest stores.
2. Read store detail Hashes.
3. Check opening hours and inventory.
4. Return results to customer.
```

Store locations or statuses may change between steps. `GEOSEARCH` does not automatically provide a transaction spanning Hashes, databases, opening hours, and external APIs. When business accuracy matters, define consistency requirements and re-verify before acting on decisions.

## 13. Java Example with Spring Data Redis

In Java applications, manage **longitude and latitude in separate, clearly named variables**, avoiding order swaps when converting from DTOs or map APIs to Redis.

The example below uses `StringRedisTemplate`, `GeoOperations`, and `GeoReference` from Spring Data Redis (`search` APIs on Redis 6.2+). Assume the application has configured a suitable Redis connection factory and Redis client.

```java
import java.util.Objects;
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;
import org.springframework.data.redis.connection.RedisGeoCommands;
import org.springframework.data.redis.core.GeoOperations;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.domain.geo.GeoReference;

public final class NearbyStoreService {
    private final GeoOperations<String, String> geo;
    private final String key = "demo:geo:stores";

    public NearbyStoreService(StringRedisTemplate template) {
        this.geo = Objects.requireNonNull(template).opsForGeo();
    }

    public void save(String storeId, double lon, double lat) {
        validate(lon, lat);
        if (storeId == null || storeId.isBlank()) {
            throw new IllegalArgumentException("storeId required");
        }
        geo.add(key, new Point(lon, lat), storeId);
    }

    public void printNearest(double centerLon, double centerLat) {
        validate(centerLon, centerLat);

        RedisGeoCommands.GeoSearchCommandArgs options =
            RedisGeoCommands.GeoSearchCommandArgs
                .newGeoSearchArgs()
                .sortAscending()
                .limit(10)
                .includeDistance();

        GeoResults<RedisGeoCommands.GeoLocation<String>> results =
            geo.search(
                key,
                GeoReference.fromCoordinate(centerLon, centerLat),
                new Distance(5, Metrics.KILOMETERS),
                options
            );

        if (results == null) {
            return;
        }
        for (GeoResult<RedisGeoCommands.GeoLocation<String>> item
                : results) {
            System.out.println(item.getContent().getName()
                + " -> " + item.getDistance());
        }
    }

    private static void validate(double lon, double lat) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180.0 || lon > 180.0
                || lat < -85.05112878 || lat > 85.05112878) {
            throw new IllegalArgumentException("Invalid Redis GEO coordinates");
        }
    }
}
```

In this example:

1. `new Point(lon, lat)` uses **longitude first, latitude second**.
2. `GeoReference.fromCoordinate(centerLon, centerLat)` represents the query center.
3. `new Distance(5, Metrics.KILOMETERS)` specifies a 5 km radius.
4. `sortAscending()` requests near-to-far ordering.
5. `limit(10)` caps results **without enabling `ANY`**, suitable when nearest places by Redis distance are desired.
6. `includeDistance()` lets the application display distances calculated by Redis.

Check your actual Spring Data Redis version because package imports, return types, and GEO support can differ; if using Lettuce/Jedis directly, the same unit, coordinate-order, and sorting rules apply. In production code, manage Redis timeouts, retries, connection pools, connection security, and empty-result cases.

### 13.1. Do Not Convert Units Twice

If a REST API receives `radiusMeters = 5000`, there are two valid choices:

```java
new Distance(5000, Metrics.METERS);
// or:
new Distance(5, Metrics.KILOMETERS);
```

Never write `new Distance(5000, Metrics.KILOMETERS)` when the real requirement is 5 km. Write tests confirming a 5,000-meter request and a 5-kilometer request represent the same radius.

### 13.2. Separating Input Errors from Redis Errors

When coordinate validation fails, return a clear application error, such as HTTP 400 identifying the `longitude` or `latitude` field. When Redis times out or disconnects, **do not** return "no stores nearby" as a valid search result: that is an infrastructure failure or indeterminate result requiring an appropriate retry/fallback policy.

If a `GEOADD` command times out, Redis may still have received and written the location. Retrying the same member with the same coordinates usually reaches the same final state, whereas a late-arriving update could overwrite a newer position if the device subsequently sent new coordinates. Continuous location data requires version/timestamp tracking and rules to discard older updates.

## 14. Testing Distance and Ordering

### 14.1. Small Dataset with Clear Distances

Use a dataset along the Equator to test ordering:

```redis
DEL test:geo:order
GEOADD test:geo:order 0 0 center 0.01 0 near 0.03 0 middle 0.20 0 far
```

**Case 1 — 5 km radius:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
```

Expected members are `center`, `near`, `middle` in that order; `far` is out of range. Approximate distances are 0 km, 1.1 km, and 3.3 km respectively.

**Case 2 — DESC:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5 km DESC WITHDIST
```

Expected: `middle`, `near`, `center`.

**Case 3 — ASC COUNT 2:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 30 km ASC COUNT 2 WITHDIST
```

Expected: `center` and `near`.

**Case 4 — ANY:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 30 km COUNT 2 ANY
```

Verify only that at most 2 members are returned and each lies within 30 km—**do not require** them to be the two nearest members.

### 14.2. Unit Tests

Compare queries:

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5 km ASC
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5000 m ASC
```

With unchanged data, both results should have identical members and ordering. Do not compare `WITHDIST` distances directly without converting to a common unit.

### 14.3. Coordinate Bounds Tests

Cases to cover:

| Input | Expected |
| --- | --- |
| `lon=0, lat=0` | Valid |
| `lon=-180, lat=0` | Valid |
| `lon=180, lat=0` | Valid |
| `lon=181, lat=10` | Rejected |
| `lon=10, lat=90` | Rejected |
| `lon=10, lat=-86` | Rejected |
| `lon=NaN` or `lat=Infinity` | Rejected at validation |
| `lon=106.7, lat=10.8` | Valid |

When testing `GEOPOS` after `GEOADD`, use a **tolerance** instead of exact floating-point equality.

### 14.4. Circle vs. Box Region Tests

Pick a point near a **corner** of the box yet outside the corresponding radius circle to verify the two shapes do not return identical sets by coincidence. Do not test only with points right at the center: any shape sharing the center includes those points and fails to catch `BYRADIUS` vs. `BYBOX` bugs.

### 14.5. Tests Under Mutating Data

Suppose `store:101` moves closer between two `GEOSEARCH` calls. Rankings can change even though both queries are correct. If **stable multi-page results** are required, design snapshot/versioning or fix the candidate set; `GEOSEARCH ASC COUNT n` does not create consistent pagination on its own.

## 15. Performance, Redis Cluster, and Operations

### 15.1. Limiting Result Count Does Not Limit Search Cost

Redis uses a bounding region around the search shape to collect candidates, then filters by the query geometry. With a huge radius on a dense dataset, candidate count can be high. `GEOSEARCH` complexity depends on the number of elements in the candidate region and matching area, not `O(1)`.

| Decision | Benefit | Risk / Trade-off |
| --- | --- | --- |
| Cap maximum radius in API | Prevents unexpected city/country-wide scans | Must fit product needs |
| `ASC COUNT n` | Returns nearest results per Redis | May inspect/sort many candidates |
| `COUNT n ANY` | Can stop early and reduce load | Does not guarantee top-n nearest |
| Partition places by tenant/region | Reduces data per key | Cross-region queries are complex |
| Cache popular queries | Cuts repeated computation | Moving positions stale caches |

Never pass massive radii or unbounded `COUNT` directly from user input without guardrails. Enforce caps, monitor latency, and rate-limit CPU-heavy queries.

### 15.2. Redis Cluster Stores an Entire GEO Set Under One Key

Redis GEO uses a Sorted Set, so **an entire single-key GEO index** belongs to one hash slot/node in Redis Cluster. Redis does not automatically spread one key's members across shards. Under high query or location-update volume, a large key can become a hotspot.

Mitigations include splitting by region/tenant and merging results in the application; however, when **global** top-K is needed, taking only top-K from one region while ignoring neighboring ones causes inaccuracies. Design proper merge algorithms and handle partition boundaries.

### 15.3. TTL and Member Lifecycle

`EXPIRE geo:key 3600` sets a TTL on the **entire GEO index**, not per place. Once the key expires, `GEOSEARCH` has no data left in that key. If each delivery vehicle or GPS device has an individual update freshness window, Redis GEO does not know which member went "offline"; store status timestamps in another Hash/Sorted Set or implement a dedicated expiry mechanism.

`ZREM geo:key member` removes a place from the GEO Sorted Set. Updating a position via `GEOADD` on an existing key typically preserves key-level TTL; do not assume updating coordinates automatically extends the whole index's lifetime.

### 15.4. Observability and Diagnostics

Metrics to track:

- Out-of-bounds coordinate errors and swapped longitude/latitude rate in source data.
- `GEOSEARCH` latency by radius, `COUNT`, `ANY`, and key size.
- Empty-result query rate, separated from Redis timeouts/connection errors.
- Discrepancy between Redis distance and road distance (if the product shows both).
- Member count per GEO key, location update rate, and Cluster hotspots.
- Rate of reading stale or recently moved places.

Do not log personal GPS coordinates or sensitive movement histories uncontrollably. When emitting metrics, avoid using coordinates or individual device IDs as high-cardinality metric labels.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Calling `GEOADD key latitude longitude member` | Swapped coordinates; wrong position or out-of-bounds error | Always `longitude latitude` |
| Allowing ±90° latitude | Redis rejects near-polar regions | Enforce ±85.05112878° bounds |
| Assuming negative longitude/latitude is invalid | Excludes half the globe | Validate signed bounds properly |
| Calling `GEODIST` without unit assuming km | Off by factor of 1,000 | Default is meters |
| Using `BYRADIUS 5000 km` when 5 km was intended | Massively oversized query area | Normalize units before sending |
| Using `WITHDIST` while forgetting query unit | Misleading distance display | Keep unit alongside result data |
| Assuming `GEOSEARCH` returns nearest first by default | Wrong display order | Specify `ASC` |
| Using `ASC COUNT 10 ANY` to guarantee top-10 nearest | Skips closer locations | Omit `ANY` when exact nearest is required |
| Sorting by `ZRANGE` geohash score to find nearest | Results not ordered by distance to center | Use `GEOSEARCH ... ASC` |
| Calling `GEOSEARCH` on a `GEOSEARCHSTORE ... STOREDIST` destination | Scores are no longer encoded coordinates | Only use STOREDIST destinations for distance ranking |
| Asserting exact equality between `GEOPOS` and input | Tests fail due to quantization | Compare within tolerance |
| Interpreting crow-flies km as driving km | Bad route estimates | Use a routing service |
| Assuming `COUNT` provides stable pagination | Duplicates/gaps under mutating data | Use snapshots/versions or separate pagination |
| Setting TTL on a GEO key thinking members expire individually | Offline devices linger or whole set vanishes | Manage per-member freshness |

## 17. Practice Exercises

### Exercise 1 — Coordinate Order

An app receives `latitude=10.800` and `longitude=106.700`. Write the command to add member `store:1`.

**Answer:**

```redis
GEOADD exam:geo 106.700 10.800 store:1
```

### Exercise 2 — Latitude Bounds

Is `longitude=30, latitude=89` valid in Redis GEO?

**Answer:** No, because `89°` exceeds the `85.05112878°` latitude bound. That region exists on Earth, but lies outside the GEO index domain supported by Redis.

### Exercise 3 — Unit Conversion

A user wants to find all points within 2.5 km. If using meters, what radius do you pass?

**Answer:** `2500 m`.

```redis
GEOSEARCH exam:geo FROMLONLAT 106.7 10.8 BYRADIUS 2500 m ASC
```

### Exercise 4 — Default of GEODIST

`GEODIST key A B` returns `"1800.0000"`. Is the distance 1,800 km or 1.8 km?

**Answer:** 1,800 meters = 1.8 km because `GEODIST` defaults to `m`.

### Exercise 5 — Choosing Exact Top-K Nearest

An application must return at most the three nearest points **within a 5 km radius**. Which of these two commands is more appropriate?

```redis
GEOSEARCH key FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3
GEOSEARCH key FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3 ANY
```

**Answer:** The first command is more appropriate because `ANY` is not enabled, so selecting the nearest points is not traded off for early termination.

### Exercise 6 — COUNT and Ordering

A query `GEOSEARCH ... BYRADIUS 10 km COUNT 10` returns 10 members. Can you assert these are the 10 nearest places?

**Answer:** No, because the command lacks `ASC` to request distance sorting.

### Exercise 7 — Comparing BYBOX and BYRADIUS

Is the rectangular query `BYBOX 4 4 km` equivalent to the circle `BYRADIUS 2 km`?

**Answer:** No. A 4 km wide/high square has corners farther than 2 km from the center, whereas a circle of radius 2 km only includes points within 2 km of the center under the corresponding metric.

### Exercise 8 — Redis GEO and Real Routes

Redis returns two stores at 1.5 km and 2.0 km from the user respectively. Can you conclude the first store has a shorter driving time?

**Answer:** No. GEO distance ignores roads, bridges, traffic congestion, and one-way streets.

### Exercise 9 — Storing Distance Results

Why shouldn't `GEOSEARCH dest ...` be used as a location index after `GEOSEARCHSTORE dest src ... STOREDIST`?

**Answer:** `STOREDIST` replaces geohash scores with distances to the center; data in `dest` no longer retains the coordinate score format required for GEO searches.

### Exercise 10 — Continuous Location Updates

A device sends position t1, then experiences network delay and sends t2; request t1 reaches Redis after t2. Does calling `GEOADD` alone guarantee keeping the latest coordinates?

**Answer:** No. `GEOADD` updates the member in command arrival order and does not distinguish t1/t2 as GPS timestamps. You need timestamps/versions and logic accepting only newer updates, plus atomic check-and-write semantics.

## 18. Pre-Production Checklist for Redis GEO

- [ ] Standardized the `(longitude, latitude)` data contract in **degrees**.
- [ ] Validated `-180 ≤ longitude ≤ 180` and `-85.05112878 ≤ latitude ≤ 85.05112878`.
- [ ] Rejected NaN/Infinity values and checked for swapped coordinate pairs.
- [ ] Named units explicitly in DTOs/APIs without confusing m with km or ft with mi.
- [ ] Remembered `GEODIST` defaults to meters, while `GEOSEARCH` requires a unit for the search area.
- [ ] Used `ASC COUNT n` when nearest results are needed, explicitly deciding whether `ANY` is acceptable.
- [ ] Avoided expecting meaningful ordering without `ASC`/`DESC`.
- [ ] Accounted for `WITHDIST` using the query unit and `WITHHASH` being a location code, not distance.
- [ ] Tested equidistant members and boundary points.
- [ ] Accepted geographic/quantization error and avoided using Redis GEO as a routing replacement.
- [ ] Implemented strategies for moving data, stale GPS, member TTLs, failover, and retries.
- [ ] Measured latency, capped radius/COUNT, and managed hot keys in Redis Cluster.
- [ ] Handled Redis connection errors separately from valid empty search results.

**Conclusion:** Redis GEO enables fast coordinate-based location lookups, but correctness hinges on three pillars: **using the right units**, **respecting longitude/latitude bounds**, and **choosing sorting/result limits aligned with your goal**. `GEODIST` defaults to meters; `GEOSEARCH` requires a unit and sorts near-to-far only when requested. `ASC COUNT n` fits when nearest results by Redis measurement are needed; `COUNT n ANY` fits when prioritizing speed over exact top-K. Validate these choices against mutating data, positional error, and operational requirements.

## References

- [Redis — GEOADD: coordinate order and valid bounds](https://redis.io/docs/latest/commands/geoadd/)
- [Redis — GEODIST: units and distance formula](https://redis.io/docs/latest/commands/geodist/)
- [Redis — GEOSEARCH: BYRADIUS/BYBOX, ASC/DESC, and COUNT ANY](https://redis.io/docs/latest/commands/geosearch/)
- [Redis — GEOSEARCHSTORE: meaning of STOREDIST](https://redis.io/docs/latest/commands/geosearchstore/)
- [Spring Data Redis — GeoOperations](https://docs.spring.io/spring-data/redis/reference/api/java/org/springframework/data/redis/core/GeoOperations.html)
