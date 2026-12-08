# GEOSEARCH and GEOSEARCHSTORE in Redis

A ride-hailing, delivery, store-finder, or field-device lookup application often has to answer two questions: **"Which locations are near this position?"** and **"Can the filtered set of locations be saved for further processing?"**. In Redis, the two commands **GEOSEARCH** and **GEOSEARCHSTORE** address geographic querying and storing query results, respectively.

Neither command is a full map management system. Redis stores coordinates as geographic codes (geohashes) in a **Sorted Set**, finds candidates based on geographic cells, and then filters by distance or rectangular bounding box. Understanding how the center is chosen, search region shapes, score precision, element selection with **COUNT ANY**, and the semantics of **STOREDIST** is essential for building accurate, maintainable features.

This lesson belongs to the **Geospatial Data** chapter of the Redis module, using Redis CLI examples, key design, and Java/Spring Data Redis, while connecting with TTL, Sorted Sets, Redis Cluster, location data security, and high-load handling.

## 1. Problem Statement and Data Model

Suppose a delivery service wants to store pickup points. Each point has:

- A stable **ID**, such as **site:A**, **site:B**, or **site:C**.
- **Longitude**, such as 106.7000.
- **Latitude**, such as 10.7800.
- Non-spatial metadata such as name, address, operating status, and store type.

Redis Geo stores members and their coordinates in a key:

~~~text
Key: geo:{city-demo}:sites

Member    Longitude    Latitude
site:A    106.7000     10.7800
site:B    106.7050     10.7820
site:C    106.7300     10.8000
site:D    106.8000     10.9000
~~~

The coordinates above are **for practice only** and do not represent real businesses or places. With a center near site:A, site:B is a few hundred meters away, site:C is several kilometers away, and site:D is many kilometers away.

The query flow can be illustrated as:

~~~mermaid
flowchart LR
    A["Application sends center position / point"] --> B["GEOSEARCH"]
    B --> C["Redis selects candidates via geohash"]
    C --> D["Filter by radius or box"]
    D --> E["Sort / limit results"]
    E --> F["Return list of members"]
    E --> G["GEOSEARCHSTORE: save destination Sorted Set"]
    F --> H["Look up metadata in Hash / database"]
~~~

Redis Geo **does not automatically store store names, opening hours, or full addresses** inside each member. You should use Geo as a **location index**, while metadata lives in a Hash, String, database, or suitable search system.

## 2. Preparing Data with GEOADD

Before calling GEOSEARCH, you need to create locations:

~~~redis
GEOADD key longitude latitude member [longitude latitude member ...]
~~~

Example:

~~~bash
redis-cli DEL 'geo:{city-demo}:sites'

redis-cli GEOADD 'geo:{city-demo}:sites' \
  106.7000 10.7800 site:A \
  106.7050 10.7820 site:B \
  106.7300 10.8000 site:C \
  106.8000 10.9000 site:D
# (integer) 4 if no members existed initially
~~~

**Argument order is longitude then latitude**: longitude first, latitude second. Many geographic APIs in other systems represent coordinates as (latitude, longitude), so you must standardize and validate at the system boundary.

Some helpful inspection commands:

~~~bash
redis-cli GEOPOS 'geo:{city-demo}:sites' site:A site:B
redis-cli GEODIST 'geo:{city-demo}:sites' site:A site:B km
redis-cli GEOHASH 'geo:{city-demo}:sites' site:A
redis-cli TYPE 'geo:{city-demo}:sites'
~~~

**TYPE** returns **zset** because Redis implements geospatial structures using a Sorted Set. GEOADD stores an integer geohash code in the score, not the distance to a fixed center. Therefore:

- **ZSCORE** on a Geo key returns the encoded geohash point code, **not kilometers**.
- **GEOHASH** returns a geohash string in its own representation, different from the number from **ZSCORE**.
- **GEOPOS** returns coordinates encoded and decoded by Redis, which may differ slightly from input coordinates due to quantization.

### 2.1. One Member Has Only One Current Location

~~~bash
redis-cli GEOADD 'geo:{city-demo}:sites' 106.7060 10.7830 site:B
redis-cli GEOPOS 'geo:{city-demo}:sites' site:B
~~~

Calling GEOADD with the same member **updates that member's coordinates** rather than creating two site:B entries in one key. If you need the movement history of a driver or device, a single Geo key for current location is not enough: you need a history store or suitable event mechanism.

### 2.2. Supported Coordinate Range

Redis uses a geohash encoding space bounded according to Web Mercator. Valid longitudes typically fall in **-180 to +180 degrees**; supported latitudes are approximately **-85.05112878 to +85.05112878 degrees**. Coordinates outside this range are rejected.

A Geo index is not suitable for storing exact polar points outside the supported latitude range. Nor is it an arbitrary local coordinate system: if input data is in VN-2000, UTM, or map pixel coordinates, you must convert it to compatible longitude/latitude before GEOADD.

## 3. GEOSEARCH: General Syntax

The **GEOSEARCH** command was introduced in **Redis 6.2** and searches for members inside a geographic region around a center.

~~~redis
GEOSEARCH key
  [FROMMEMBER member | FROMLONLAT longitude latitude]
  [BYRADIUS radius M|KM|FT|MI | BYBOX width height M|KM|FT|MI]
  [ASC | DESC]
  [COUNT count [ANY]]
  [WITHCOORD]
  [WITHDIST]
  [WITHHASH]
~~~

The lines above are wrapped for readability; in the CLI, you can enter them on a single line.

Each query must select **one way to specify the center** and **one search region shape**:

| Group | Option | Meaning |
| --- | --- | --- |
| Center | **FROMMEMBER member** | Uses the current location of a member existing in the Geo key as the center |
| Center | **FROMLONLAT lon lat** | Uses coordinates passed by the application as the center |
| Region | **BYRADIUS r unit** | Searches within a circle of the specified radius |
| Region | **BYBOX width height unit** | Searches within a box of the specified width and height |
| Sorting | **ASC** | Results nearest to center first |
| Sorting | **DESC** | Results farthest from center first |
| Limit | **COUNT n** | Caps the maximum number of returned results |
| Optimization | **COUNT n ANY** | May stop early once enough candidates are found; does not guarantee the n nearest results |
| Extra data | **WITHDIST** | Returns distance from the center |
| Extra data | **WITHCOORD** | Returns coordinates of each member |
| Extra data | **WITHHASH** | Returns the integer geohash value used as the score |

Without **ASC** or **DESC**, you should not rely on a stable result order. To build a "nearest" API, use **ASC** and define a clear policy for handling nearly equal distances.

## 4. Selecting the Center with FROMLONLAT

**FROMLONLAT** is appropriate when the center is the user's current position, a geocoded address, or coordinates from an API request—and the center location **does not need to exist as a member in Redis**.

Example finding sites within a 2 km radius from coordinates 106.7000, 10.7800:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 2 km
~~~

With the sample data, results will include sufficiently close sites such as **site:A** and **site:B**; site:C and site:D are beyond the 2 km range. **Ordering without ASC/DESC is not an API contract.**

Sorting by distance:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 2 km ASC
~~~

With the center near site:A, site:A is expected to appear before site:B. Actual distances are computed by Redis from stored quantized coordinates; do not rely on eyeball estimates for centimeter-level test assertions.

### 4.1. When the Center Comes from User Input

An API request might receive:

~~~json
{
  "longitude": 106.7000,
  "latitude": 10.7800,
  "radiusKm": 2,
  "limit": 10
}
~~~

The application should validate **finite values**, longitude/latitude bounds, positive radius, and a reasonable limit before calling Redis. Do not pass huge radii or unbounded COUNT directly from public requests.

### 4.2. Avoid Mixing Up Longitude and Latitude

Wrong:

~~~text
FROMLONLAT 10.7800 106.7000
~~~

Here, 106.7000 is placed in the latitude position and falls outside the valid range. Some swapped coordinate pairs still lie within valid ranges and are harder to detect, causing the query to return places in the wrong region. Use explicit variable names like **longitude** and **latitude**, not just **x**, **y**, or **coord1**, **coord2**.

## 5. Selecting the Center with FROMMEMBER

When the center point is already stored in the same Geo key, use:

~~~redis
GEOSEARCH key FROMMEMBER member BYRADIUS radius unit
~~~

Example:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMMEMBER site:A BYRADIUS 2 km ASC
~~~

Redis reads the current coordinates of **site:A** as the center, then finds members within the selected range. Since site:A lies within the radius, **site:A may also appear in the results** at distance 0; the application should filter it out if the requirement is "other sites near A".

### 5.1. The Center Member Must Exist

If **site:missing** is not yet in the key:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMMEMBER site:missing BYRADIUS 2 km
~~~

Redis cannot find the center member's location and may return an appropriate error. This **differs** from searching with **FROMLONLAT** on an empty key: the center position is supplied by the client, so the result list is simply empty.

Applications should distinguish:

- **Center member does not exist**: reference location data is not ready; need to update or choose another center.
- **Center exists but no matching sites**: valid search with empty results.
- **Geo key deleted/evicted/TTL expired**: need to rebuild the index or return a degraded service state per policy.
- **Wrong data type** at Geo key: WRONGTYPE error, investigate namespace and write paths.

### 5.2. The Center Can Shift as a Member Moves

If a driver is updated via GEOADD with new coordinates, a subsequent **FROMMEMBER driver:42** query uses the new coordinates. Hence two identical queries can return different results if source data updates concurrently.

If business logic requires a fixed center as of the start of a session, save a snapshot of the coordinates and use **FROMLONLAT** rather than letting the center drift unexpectedly.

## 6. BYRADIUS: Searching Within a Circle

**BYRADIUS** is the natural choice for the question "no more than N kilometers from this location".

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 5 km WITHDIST ASC
~~~

The result area is evaluated by **geographic distance from the center to each point**. Redis operates on a spherical approximation using appropriate distance formulas; do not treat longitude/latitude as flat planar axes and apply the Pythagorean theorem in degrees.

Supported units:

| Symbol | Unit |
| --- | --- |
| **m** | Meters |
| **km** | Kilometers |
| **ft** | Feet |
| **mi** | Miles |

These choices specify the **unit of the radius parameter and output distance**; they do not change the stored geographic coordinates.

### 6.1. WITHDIST Output

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMMEMBER site:A BYRADIUS 5 km \
  ASC WITHDIST
~~~

When WITHDIST is enabled, each result includes the **member and its distance from the center**. The distance is returned in the **unit declared in BYRADIUS** (here km).

Illustration of output format, not exact measurements of the sample set:

~~~text
site:A -> distance ≈ 0 km
site:B -> distance ≈ 0.6 km
site:C -> distance ≈ 4 km
~~~

The values above are only for illustration; use actual Redis output when writing test assertions.

### 6.2. Checking Business Factors Beyond Distance

In a delivery app, "site within 5 km of the customer" **does not mean** "the site can deliver to the customer within 5 km of road travel". Redis Geo estimates geographic distance between two points, ignoring:

- One-way streets or road closures.
- Bridges, rivers, mountain passes, actual driving distance, and travel time.
- Service territory borders, restricted zones, or store status.
- Order processing capacity, opening hours, and inventory.

The right approach is to use GEOSEARCH for **fast candidate filtering**, then combine it with business rules or a routing service as needed.

## 7. BYBOX: Searching Within a Rectangular Box

**BYBOX width height unit** finds points inside a rectangular area centered at the specified location.

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYBOX 3 3 km
~~~

This command searches within a box of **width 3 km** and **height 3 km** around the center. Do not mistake 3 km for half the width; it is the full dimension of the region.

~~~text
                North
                  ^
       +--------------------+
       |                    |
       |       center       |   Height: 3 km
       |          o         |
       |                    |
       +--------------------+
           Width: 3 km
                  |
                  v
                South
~~~

**BYRADIUS 3 km** and **BYBOX 3 3 km** define two different regions:

- BYRADIUS 3 km: points inside a **circle of radius 3 km**.
- BYBOX 3 3 km: points inside a **rectangle measuring 3 × 3 km**.

With the same unit, a 3 × 3 km box is noticeably smaller than a 3 km radius circle; do not swap between the two configurations assuming they are equivalent.

### 7.1. When Is BYBOX Useful?

- Filtering places within a visible map viewport, when the viewport can be described by center and width/height.
- Pre-filtering candidates before applying complex polygons or spatial conditions.
- Querying an area with an approximately rectangular longitude/latitude extent.

**BYBOX is not an arbitrary polygon query.** Nor does it accurately match every web map viewport across all projections and latitudes; if legal boundaries or multi-vertex polygons must be enforced, verify candidates through a suitable geospatial tool.

## 8. Sorting ASC, DESC, and Equal-Distance Ties

By default, GEOSEARCH result ordering **should not be assumed stable**. When you need "nearest" or "farthest":

~~~redis
GEOSEARCH key FROMLONLAT lon lat BYRADIUS 5 km ASC
GEOSEARCH key FROMLONLAT lon lat BYRADIUS 5 km DESC
~~~

- **ASC**: smaller distances first.
- **DESC**: larger distances first.

This is distance to the **search center**, not the geohash score stored in the ZSET.

### 8.1. Nearly Equal-Distance Points

When two sites are nearly equidistant from the center:

- Distances computed from stored coordinates have quantization error.
- Business logic may prefer an open site, a site with inventory, or a smaller site ID.
- You should not rely on Redis's default ordering when a verifiable tie-breaker rule is required.

If the final order must be **distance ASC → priority DESC → site ID ASC**, fetch an appropriate candidate set and apply a comparator in the application layer. Check the processing cost when the candidate set is large; taking COUNT 10 too early may miss a higher-priority site at a tied distance. Under strict requirements, define the distance threshold considered a tie and how boundary candidates are over-fetched.

### 8.2. BYBOX Can Still Use ASC/DESC

Even though the search region is rectangular, **ASC/DESC still sorts by distance from the center**, not by x/y position inside the box or longitude/latitude. A point near a corner of the box can be farther from the center than a point near an edge.

## 9. COUNT and COUNT ANY: Limiting Results for the Right Purpose

### 9.1. COUNT n

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 10 km ASC COUNT 2
~~~

With **ASC COUNT 2**, Redis finds matching points and returns **at most the two results nearest to the center** per the requested sort, among points inside the range. If fewer than two valid points exist, only those found are returned.

Do not omit COUNT unless you truly want to return all matching sites, which could be huge. A public endpoint should enforce a **maximum limit** (such as 50 or 100) and require clients to paginate or narrow resolution if needed.

### 9.2. COUNT n ANY

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 10 km ASC COUNT 2 ANY
~~~

The **ANY** option lets Redis stop searching early once enough matching candidates are found, reducing work in dense areas. The trade-off is that **the two results are not guaranteed to be the two nearest locations across the entire region**.

Selection table:

| Requirement | Appropriate Configuration | Notes |
| --- | --- | --- |
| Find the **5 nearest sites** within radius | **ASC COUNT 5**, without ANY | Prioritizes top-k accuracy |
| Just need **any 5 qualifying sites** | **COUNT 5 ANY** | Potentially faster, does not guarantee nearest |
| Fetch all sites in region for batching | No COUNT or policy-bounded COUNT | Must bound load and result count |
| Find farthest sites in region | **DESC COUNT n** | Do not confuse with nearest top-k |

**ANY does not mean "ignore geometry"**: returned members must still satisfy the search region condition, though the chosen subset may not be globally optimal by distance.

### 9.3. COUNT Is Not Pagination

GEOSEARCH has no **offset/page** parameter comparable to a full pagination API. **COUNT 10** means at most ten elements, not "page 10". If a UI needs stable distance-based pagination while data continuously moves, you may need a snapshot strategy, a custom cursor, or a dedicated search/geospatial engine.

## 10. WITHDIST, WITHCOORD, and WITHHASH

GEOSEARCH returns **members** by default. Extended options provide extra information to the client:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 5 km ASC COUNT 10 \
  WITHDIST WITHCOORD WITHHASH
~~~

The RESP/CLI output format can contain nested elements; in a Java client, parse according to the **protocol and library in use**, rather than assuming the server always returns a flat String array.

| Option | Additional Information | Usage |
| --- | --- | --- |
| **WITHDIST** | Distance from center, in query units | Display "1.2 km away", sort, or filter further |
| **WITHCOORD** | Stored longitude and latitude | Plot markers on a map or cross-check coordinates |
| **WITHHASH** | Integer geohash stored as Sorted Set score | Diagnostics or internal analysis; not distance |
| No options | Member only | Suitable when the application only needs an ID list |

**WITHHASH is not a GEOHASH string**, nor is it a distance measurement. Do not surface the hash value to the UI as a kilometer figure.

### 10.1. Position Error and Display

Redis Geo encodes locations as finite-resolution geohashes, so GEOPOS/WITHCOORD may return coordinates slightly different from input. Distances are calculated on an approximate geographic model and need not match high-precision GPS measurements or actual road lengths.

For the UI:

- Display distances with appropriate precision, such as one decimal place in km.
- Do not promise centimeter-level accuracy from Redis Geo.
- For very small search regions, account for coordinate error, device GPS noise, and input data quality.
- When strict boundary inclusion/exclusion rules are needed, re-evaluate Redis Geo's capabilities and use an appropriate GIS tool.

## 11. GEOSEARCHSTORE: Saving Results as a New Sorted Set

The **GEOSEARCHSTORE** command stores members matching a query into **destination**:

~~~redis
GEOSEARCHSTORE destination source
  [FROMMEMBER member | FROMLONLAT longitude latitude]
  [BYRADIUS radius M|KM|FT|MI | BYBOX width height M|KM|FT|MI]
  [ASC | DESC]
  [COUNT count [ANY]]
  [STOREDIST]
~~~

Unlike GEOSEARCH, this command **writes data to Redis** and returns the **number of stored members**. It does not directly return the member list with WITHDIST/WITHCOORD/WITHHASH.

Example:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:near-2km' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km ASC

redis-cli TYPE 'geo:{city-demo}:near-2km'
# zset

redis-cli ZRANGE 'geo:{city-demo}:near-2km' 0 -1 WITHSCORES
~~~

### 11.1. Without STOREDIST: Scores Remain Encoded Positions

By default, members are copied to destination with their **geohash scores**. Thus destination remains a **geo index backed by a Sorted Set** and can serve compatible GEO commands:

~~~bash
redis-cli GEOPOS 'geo:{city-demo}:near-2km' site:A site:B

redis-cli GEOSEARCH 'geo:{city-demo}:near-2km' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km
~~~

Important: **ZRANGE ... WITHSCORES** on the default destination returns geohash codes, **not kilometer distances**, and score order is not nearest-from-center order.

### 11.2. STOREDIST: Replacing Scores with Distance to Center

Add **STOREDIST** when you want to store results as a **Sorted Set ranked by distance**:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:distance-2km' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 2 km ASC STOREDIST

redis-cli ZRANGE 'geo:{city-demo}:distance-2km' 0 -1 WITHSCORES
~~~

With **STOREDIST**, scores in destination become the **distance from the center**, in the query unit (here **km**), instead of location geohash codes.

This lets you use **ZRANGE** or **ZRANK** on destination as a list ordered by distance at query time. However, **you must no longer treat that Sorted Set as a valid Geo index**: its scores have been replaced with distance numbers, no longer coordinate geohashes for GEOSEARCH/GEOPOS to interpret.

| GEOSEARCHSTORE | Score in Destination | What Can It Be Used For? |
| --- | --- | --- |
| Without STOREDIST | Location geohash | Sub-Geo index, read coordinates, continue location queries |
| With STOREDIST | Distance from center | Rank by distance, use standard ZSET commands |
| Both cases | Matching point members | ID list; metadata still requires another source |

### 11.3. A Scenario to Avoid

If you run:

~~~redis
GEOSEARCHSTORE geo:{city-demo}:sites geo:{city-demo}:sites
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km STOREDIST
~~~

then **destination equals source**, and the command can immediately overwrite the original location key with distance scores. This destroys the Geo index semantics of the source data.

**Always use a destination name distinct from the source Geo key**, especially with **STOREDIST**. For a cached result, choose a name reflecting its nature such as **geo:{city-demo}:nearby-hash** or **geo:{city-demo}:distance-cache**.

## 12. Destination Overwrite, TTL, and Empty Results

**GEOSEARCHSTORE is a write command that creates/replaces destination**, not a per-member append like GEOADD.

Consequences:

1. If destination already exists, the old results are replaced by the new member set. Do not treat it as a union with the previous list.
2. If the query returns no results, a pre-existing destination may be removed; do not assume the old cache is preserved.
3. A new destination normally does not inherit the source's TTL or the previous destination's TTL. If temporary caching is needed, set a TTL according to application rules.
4. If source data changes after storing, destination **does not auto-update**. The stored result is a snapshot of a single search.
5. Source TTL applies to the whole Geo key, not to individual members.

Example:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:cache:near' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 5 km ASC COUNT 20

redis-cli EXPIRE 'geo:{city-demo}:cache:near' 60
redis-cli TTL 'geo:{city-demo}:cache:near'
~~~

**Atomicity note:** GEOSEARCHSTORE and EXPIRE are **two separate commands**. If the Java client fails after STORE but before EXPIRE, destination may remain without an expiration. If creating the result set with a TTL atomically without intermediate state is mandatory, wrap the logic in an appropriate transaction or script while respecting Redis Cluster constraints.

### 12.1. Cache Keys per Search Center Must Be Distinct Enough

Do not use a shared destination like **geo:nearby:result** for all requests. Two requests with different centers or radii will overwrite each other's data.

A cache key might include:

~~~text
geo:{city-demo}:cache:r2km:tile-123:v1
~~~

Where **tile-123** is a location cell rounded according to application rules. However, snapping multiple centers onto one tile can yield slightly different results. Weigh the error margin and define cache keys with sufficient dimensions: location/tile, radius/box, unit, index version, and business filters.

## 13. COUNT ANY When Storing Results

GEOSEARCHSTORE supports **COUNT n** and **COUNT n ANY** just like GEOSEARCH:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:sample' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 10 km COUNT 2 ANY
~~~

Here destination is only a **sample** of matching sites and should not be labeled "the two nearest sites". Even with ASC, **ANY** permits early termination and does not guarantee scanning the full region to select the exact top-k.

If a ride-hailing service needs the **nearest** drivers before applying other criteria, choose **ASC COUNT n** without ANY (and consider over-fetching beyond n to apply business filters). If you only need a few sites for test notifications or health checks, COUNT ANY can save CPU.

## 14. GEOSEARCHSTORE in Redis Cluster

Redis Cluster distributes keys across **hash slots**. GEOSEARCH reads a single Geo key, routed by the Cluster client to the appropriate primary or replica per the client's read policy. However, **GEOSEARCHSTORE** operates on **source and destination** in a single write command, so both keys must reside in the **same hash slot** on Redis Cluster.

Example **not guaranteed** to share a slot:

~~~text
geo:city-demo:sites
geo:city-demo:nearby
~~~

Design using hash tags:

~~~text
geo:{city-demo}:sites
geo:{city-demo}:nearby
geo:{city-demo}:distance-2km
~~~

The **{city-demo}** part is used to compute the hash slot, so these keys fall into the same slot.

~~~mermaid
flowchart TD
    A["geo:{city-demo}:sites"] --> S["Hash slot city-demo"]
    B["geo:{city-demo}:nearby"] --> S
    C["geo:{city-demo}:distance-2km"] --> S
    D["geo:{another-city}:sites"] --> T["Hash slot another-city"]
~~~

**Do not use the same hash tag for all cities or tenants.** One huge regional Geo key, or too many caches in the same slot, can concentrate load and RAM onto a single shard. When a city grows very large, plan geographic or tenant-based partitioning upfront, accepting application-level query/merge logic across regions.

### 14.1. CROSSSLOT and Moving Data Between Nodes

If source and destination map to different slots, Redis Cluster can return **CROSSSLOT**. GEOSEARCHSTORE is not a tool for copying data from one shard to another.

When you need to merge candidates across multiple shards/regions, you can issue separate GEOSEARCH calls per key and merge/deduplicate/sort by distance in the application. However, that pattern requires defining spatial boundaries, latency budgets, and whether snapshot consistency is needed. Do not expect a single GEOSEARCH command to search across every Geo key in a Cluster.

## 15. Performance and Data Scale

Redis Geo organizes searches using geohashes and Sorted Sets rather than naively scanning every member linearly for every query. Still, performance depends on:

- **Number of points in the candidate region** after decoding geographic cells.
- **Point density** around the center.
- **Size of radius or box**; larger areas can yield many candidates.
- Whether **ASC/DESC sorting** and exact top-k filtering are needed.
- Whether **COUNT ANY** allows early termination.
- Returned fields such as WITHDIST/WITHCOORD/WITHHASH and payload size.
- Load on the Redis node/shard, network, and concurrent query volume.

Do not claim GEOSEARCH is always O(log N) simply because Geo is stored in a ZSet. The query must examine points in the candidate area; very large radii or extremely dense areas can still consume substantial resources.

### 15.1. Two-Stage Architecture

A "stores near you" API should typically work as follows:

~~~mermaid
flowchart TD
    A["Request: lon, lat, radius, limit"] --> B["Validate input and permissions"]
    B --> C["GEOSEARCH: fetch site IDs + distance"]
    C --> D["Batch fetch metadata"]
    D --> E["Filter out closed / out-of-stock sites"]
    E --> F["Sort by distance + business rules"]
    F --> G["Return up to N sites"]
~~~

If ineligible sites are filtered out **after** GEOSEARCH **ASC COUNT N**, too few or zero matching sites may remain even when active sites exist slightly farther away. Consider fetching **N × k candidates** within a sensible budget or maintaining secondary indexes by operating status. Do not expand the radius indefinitely to compensate for stale data.

### 15.2. Workflow for Updating Moving Points

A vehicle tracking service can continuously update positions with GEOADD:

~~~redis
GEOADD geo:{city-demo}:drivers 106.7050 10.7820 driver:42
~~~

A member is updated to its new position; subsequent GEOSEARCH queries read the new state. However, the Geo index does not automatically store history, event order, or update age. If stale drivers must be excluded, store **lastUpdatedAt** in another structure and filter accordingly, alongside a stale-member cleanup process.

Do not rely on key TTL to expire individual members, because TTL applies to the **entire Geo key**, not per driver.

## 16. Java Pattern with Spring Data Redis

A Java application can use **StringRedisTemplate** for Redis Geo commands. Spring Data Redis APIs vary by version, so check your integrated version, especially for newer GEOSEARCH/GEOSEARCHSTORE options.

### 16.1. Adding Points and Reading Distance

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class GeoIndexService {
    private final StringRedisTemplate redis;

    public GeoIndexService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long addSite(String key, String siteId,
                        double longitude, double latitude) {
        if (!Double.isFinite(longitude) || !Double.isFinite(latitude)
                || longitude < -180 || longitude > 180
                || latitude < -85.05112878 || latitude > 85.05112878) {
            throw new IllegalArgumentException("Invalid geo coordinate");
        }

        Long added = redis.opsForGeo().add(
            key, new Point(longitude, latitude), siteId
        );
        if (added == null) {
            throw new IllegalStateException("Redis did not return a result");
        }
        return added;
    }

    public Distance distanceKm(String key, String a, String b) {
        return redis.opsForGeo().distance(key, a, b, Metrics.KILOMETERS);
    }
}
~~~

Here **Point(x, y)** is passed as **x = longitude, y = latitude**. The add method returns the count of newly added members following GEOADD semantics; updating an existing member's coordinates can return 0 even though its location changed. The distance value may be null if one of the members is missing.

### 16.2. Calling GEOSEARCH via Low-Level Command

To clearly illustrate **FROMLONLAT / BYRADIUS / ASC / COUNT / WITHDIST** syntax, you can invoke the Redis command via a low-level connection:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class NearbyLookup {
    private final StringRedisTemplate redis;

    public NearbyLookup(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object nearby(String geoKey, double lon, double lat,
                         double radiusKm, int count) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180 || lon > 180
                || lat < -85.05112878 || lat > 85.05112878
                || !Double.isFinite(radiusKm) || radiusKm <= 0
                || count <= 0 || count > 100) {
            throw new IllegalArgumentException("Invalid search parameters");
        }

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "GEOSEARCH",
                utf8(geoKey),
                utf8("FROMLONLAT"),
                utf8(Double.toString(lon)),
                utf8(Double.toString(lat)),
                utf8("BYRADIUS"),
                utf8(Double.toString(radiusKm)),
                utf8("km"),
                utf8("ASC"),
                utf8("COUNT"),
                utf8(Integer.toString(count)),
                utf8("WITHDIST")
            )
        );
    }
}
~~~

This snippet uses **RedisConnection.execute** to demonstrate sending a command directly to Redis when the driver supports it. The returned **Object** depends on the driver and RESP protocol and may contain nested lists and byte arrays; in production, parse it into explicit DTOs (siteId, distanceKm) matching your Spring Data Redis/Lettuce/Jedis version. If your Spring Data version provides a suitable **GeoOperations.search** API, prefer the typed API over manually building raw commands.

In the code above, count is capped at 100 to prevent returning excessive data. The value 100 is merely an **illustrative application rule**, not a mandatory Redis limit.

### 16.3. Storing Results with GEOSEARCHSTORE

At the application layer, the corresponding command looks like:

~~~redis
GEOSEARCHSTORE geo:{city-demo}:cache:near geo:{city-demo}:sites
  FROMLONLAT 106.7000 10.7800
  BYRADIUS 2 km ASC COUNT 20
~~~

You can send it via the library's geo search-and-store API if supported by your version, or low-level **RedisConnection.execute("GEOSEARCHSTORE", ...)** with byte-array arguments and handling the returned member count. Never accept a client-supplied destination without validating its namespace; an invalid request could overwrite a critical Geo key.

In real deployments, attach an appropriate TTL and guard against **identical source/destination names** before storing. In Cluster, ensure both keys map to the same slot, and do not use STOREDIST if further geographic queries will run on the destination.

## 17. TTL, Eviction, Replication, and Reliability

### 17.1. Key-Level TTL on a Geo Key

~~~bash
redis-cli EXPIRE 'geo:{city-demo}:sites' 3600
redis-cli TTL 'geo:{city-demo}:sites'
~~~

TTL applies to the **entire Geo key**, not individual members. If you want a driver to expire after 30 seconds without updates, you need an auxiliary time index or cleanup system:

- GEOADD updates the location.
- Record **lastSeen** per driver ID or in a separate timestamp ZSet.
- A worker identifies overdue drivers and runs **ZREM** on the corresponding Geo key.
- Synchronize both steps according to clear rules and reconciliation, especially under concurrent updates.

**Do not merely EXPIRE a Geo key** if each driver requires an independent lifetime.

### 17.2. Eviction

If the instance uses **allkeys-lru/allkeys-lfu**, Redis can evict **the entire Geo key** under memory pressure, even before TTL expires. When the index vanishes, GEOSEARCH returning empty does not mean no real-world locations exist.

Distinguish between a **rebuildable** location cache and location data treated by the application as the source of truth. For critical data, consider `noeviction`, a backing database, and backup/reconciliation mechanisms; `noeviction` can cause write commands to return OOM errors when memory is full.

### 17.3. Replication/Failover

GEOADD and GEOSEARCHSTORE updates are write operations subject to Redis persistence/replication semantics. A primary may acknowledge an update before the data reaches or is persisted on every replica. After a failover, a Geo key may temporarily fail to reflect the latest update seen by a client.

If location queries require high freshness, explicitly define **read-after-write** guarantees, replica read policies, update sources, and how the application handles stale data; do not treat GEOSEARCH as a system-wide distributed geographic transaction.

## 18. Protecting Location Data and Access Control

User or device coordinates can be **sensitive data**. Even though Redis enables fast queries, storing locations tied to fixed IDs can allow movement patterns to be inferred if accessed without authorization.

Essential safeguards:

1. Only collect location data when there is a valid business purpose and appropriate permission/consent.
2. Restrict Redis ACLs, protect connections with TLS where needed, and isolate keys by tenant.
3. Never return full lists of user IDs/coordinates from GEOSEARCH on public APIs without authorization checks.
4. Avoid writing precise coordinates, sensitive identifiers, and tokens into query logs.
5. Enforce retention policies, purge old data, and minimize precision if high granularity is unnecessary.
6. Never serve one tenant's geo key or cached results to another tenant.

Hash tags like **{tenant42}** exist for slot placement in Redis Cluster, **not for tenant security isolation**. Data access control must still be enforced in application logic and infrastructure configuration.

## 19. Troubleshooting Common Issues

Basic inspection commands:

~~~bash
redis-cli TYPE 'geo:{city-demo}:sites'
redis-cli ZCARD 'geo:{city-demo}:sites'
redis-cli GEOPOS 'geo:{city-demo}:sites' site:A
redis-cli GEOHASH 'geo:{city-demo}:sites' site:A
redis-cli GEODIST 'geo:{city-demo}:sites' site:A site:B km
redis-cli ZSCORE 'geo:{city-demo}:sites' site:A
redis-cli TTL 'geo:{city-demo}:sites'
redis-cli INFO memory
redis-cli INFO stats
redis-cli SLOWLOG GET 10
~~~

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| GEOADD returns coordinate error | Swapped lon/lat or out of supported range | Verify order, bounds, and source data |
| FROMMEMBER center returns error | Member missing or already deleted | Check source with GEOPOS/ZSCORE, handle missing case |
| Query misses nearby sites | Wrong unit, too small radius, site not updated, or wrong key | Check GEOPOS, GEODIST, parameters, and namespace |
| COUNT ANY does not return nearest sites | ANY allows early stopping | Omit ANY when nearest-k is required |
| Result order shifts | Not using ASC/DESC or coordinates updating | Require ASC and define snapshot semantics |
| BYBOX differs from expected BYRADIUS | Rectangle differs from circle | Verify width/height, radius, and unit |
| ZSCORE is not in km | Original score is a geohash | Use WITHDIST or GEODIST |
| GEOSEARCH on STOREDIST destination gives wrong positions | Score became distance, no longer geohash | Only use ZRANGE for distance-sorted sets |
| Cached destination vanishes after STORE | Empty query result or TTL/eviction | Check returned member count, TTL, and eviction policy |
| Source Geo key lost after GEOSEARCHSTORE | Destination matched source or was overwritten | Separate namespaces and protect source keys |
| CROSSSLOT | Source and destination in different slots | Design deliberate hash tags |
| Latency spikes on huge search areas | Many candidates, sorting, and large payloads | Narrow range, apply COUNT, measure resource usage |
| Stale driver locations keep appearing | Missing per-member lastSeen/cleanup | Add a time index and reconciliation |

**SLOWLOG** primarily reflects Redis server command execution time, excluding full network time and client-side queuing. Absence from SLOWLOG does not prove end-to-end requests are fast.

## 20. Comprehensive Lab Exercise

Practice on a dedicated local/staging Redis instance using the prefix **geo:{lab}:**. Do not modify maxmemory or delete production Geo keys.

### Exercise 1 — Create the Geo Index

~~~bash
redis-cli DEL 'geo:{lab}:sites'
redis-cli GEOADD 'geo:{lab}:sites' \
  106.7000 10.7800 site:A \
  106.7050 10.7820 site:B \
  106.7300 10.8000 site:C \
  106.8000 10.9000 site:D
redis-cli TYPE 'geo:{lab}:sites'
redis-cli GEOPOS 'geo:{lab}:sites' site:A site:B
~~~

Explain why TYPE returns zset and why GEOPOS may not display the exact input digits.

### Exercise 2 — FROMMEMBER and FROMLONLAT

~~~bash
redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMMEMBER site:A BYRADIUS 2 km ASC WITHDIST

redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km ASC WITHDIST
~~~

Compare the results. Why are they almost identical, yet can still have tiny differences due to site:A's encoded/quantized coordinates?

### Exercise 3 — BYBOX and BYRADIUS

~~~bash
redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYBOX 3 3 km

redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 3 km
~~~

Sketch the corresponding shapes. Explain why their areas and returned member sets are not necessarily equal.

### Exercise 4 — COUNT vs. COUNT ANY

~~~bash
redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 20 km \
  ASC COUNT 2

redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 20 km \
  ASC COUNT 2 ANY
~~~

State the difference regarding **nearest guarantee**. On a small dataset, both commands might happen to return the same result; do not take that as proof that ANY guarantees top-k.

### Exercise 5 — Store a Geo Subset

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{lab}:nearby-hash' 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 5 km ASC

redis-cli TYPE 'geo:{lab}:nearby-hash'
redis-cli GEOPOS 'geo:{lab}:nearby-hash' site:A
redis-cli ZRANGE 'geo:{lab}:nearby-hash' 0 -1 WITHSCORES
~~~

Explain why the score is a geohash rather than km. Then try GEOSEARCH on the Geo subset to observe that it still preserves coordinates.

### Exercise 6 — Store Distances with STOREDIST

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{lab}:nearby-distance' 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 5 km \
  ASC STOREDIST

redis-cli ZRANGE 'geo:{lab}:nearby-distance' 0 -1 WITHSCORES
~~~

Explain why this destination **should not be used as a Geo index**, and why ascending ZRANGE matches the distance order from the center at STORE time.

### Exercise 7 — TTL of Stored Results

~~~bash
redis-cli EXPIRE 'geo:{lab}:nearby-hash' 60
redis-cli TTL 'geo:{lab}:nearby-hash'
~~~

Run GEOSEARCHSTORE again into the same destination, then check TTL again. Discuss why a cached result should be created with an explicit TTL and why client crashes between STORE and EXPIRE must be avoided.

### Exercise 8 — Designing a Geospatial API for Multiple Java Pods

Suppose a delivery service has:

- 100,000 pickup locations spread across multiple regions.
- User locations changing as they move.
- A requirement to return up to 10 nearest active locations.
- Closed locations must be excluded from results.
- Redis Cluster has multiple shards and the API must keep working during a node failover.

Propose Geo key/partition names, metadata storage, suitable GEOSEARCH queries, initial COUNT, handling fewer than 10 valid places, TTL/eviction policy, and latency monitoring.

### Self-Assessment Questions

1. How does GEOSEARCH differ from GEOSEARCHSTORE in its effect on the Redis keyspace?
2. When should you use FROMMEMBER instead of FROMLONLAT?
3. Why do GEOADD and FROMLONLAT take **longitude before latitude**?
4. Is BYRADIUS 3 km the same as BYBOX 3 3 km?
5. Does ASC/DESC in GEOSEARCH sort by geohash or by distance?
6. Does COUNT 10 ANY guarantee the 10 nearest sites?
7. What extra information do WITHDIST, WITHCOORD, and WITHHASH return?
8. Why is ZSCORE of a Geo key not a distance in kilometers?
9. When GEOSEARCHSTORE runs without STOREDIST, can destination still be used to look up coordinates?
10. When using STOREDIST, why must destination not be read as a Geo key?
11. When a query finds no matching points, is the previous destination always preserved?
12. Why must source and destination share a hash slot in Redis Cluster?
13. Can a Geo key's TTL expire individual members independently?
14. When filtering for "currently open sites", why must the Geo index be combined with metadata and business rules?
15. Does Redis Geo return real driving distance on the road network?
16. When multiple requests with different centers write to the same destination, what data errors can occur?
17. Why does caching Geo queries require both distinct keys and an appropriate TTL?
18. How should user location data be protected when stored in Redis?

**Key Takeaways:** **GEOSEARCH** queries Geo index members by **center + region shape + sort order**, while **GEOSEARCHSTORE** writes the matching set into a **destination Sorted Set**. The options **FROMMEMBER/FROMLONLAT**, **BYRADIUS/BYBOX**, **ASC/DESC**, **COUNT/ANY**, and **WITHDIST/WITHCOORD/WITHHASH** govern the geometry and returned fields. **STOREDIST** replaces location scores with **distances**, thereby changing how the destination can be used. In production deployments, manage coordinate error, hash slots, TTL/eviction, access control, and business rules rather than treating Redis Geo as a complete mapping service.
