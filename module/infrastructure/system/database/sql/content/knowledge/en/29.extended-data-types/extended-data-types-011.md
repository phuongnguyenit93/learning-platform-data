# Spatial Data and Extension Function Groups in SQL

Relational databases commonly store **numbers, strings, dates/times, and foreign keys**. However, mapping, delivery, branch-management, urban-planning, and fleet-tracking applications also need to answer different questions:

- Which locations lie within a **1,000-meter** radius of a given position?
- Is a point **inside a service zone** or sitting directly on its boundary?
- Do two routes **intersect**?
- Which warehouse is **closest to the customer**?
- How many delivery points belong to each district when service zones **overlap**?
- How can we search spatial objects by coordinates without scanning the entire table?

Plain SQL can store two columns—`latitude` and `longitude`—yet two numeric columns **do not automatically provide spatial operations, coordinate transformations, or geographic indexes**. Many database engines offer specialized spatial types and extension functions: for example **PostGIS for PostgreSQL**, geometry types in **MySQL**, `geometry`/`geography` in **SQL Server**, **Oracle Spatial**, or **SpatiaLite for SQLite**.

> **Key takeaway:** spatial querying is far more than comparing two coordinate numbers. You must understand geometry types, spatial reference systems, measurement units, topological relationships, indexes, and the exact syntax of your active extension.

This lesson belongs to the **Extended Data Types** chapter of the **Database SQL** module, covering **"Spatial Data and Extension Function Groups"**. PostgreSQL + PostGIS serves as the primary environment, followed by comparisons with MySQL, SQL Server, Oracle, and SQLite/SpatiaLite.

Coordinates and zones in this lesson are **practice data near Ho Chi Minh City** and do not represent real administrative boundaries or actual road-network travel distances. Straight-line surface measurements do not replace road-network travel time.

## 1. Why Do We Need Spatial Data Types?

Suppose a locations table has only two plain columns:

```sql
CREATE TABLE places_simple (
    place_id INTEGER PRIMARY KEY,
    place_name TEXT NOT NULL,
    longitude NUMERIC(9, 6) NOT NULL,
    latitude NUMERIC(9, 6) NOT NULL
);
```

You could run a simple range filter:

```sql
SELECT *
FROM places_simple
WHERE longitude BETWEEN 106.69 AND 106.71
  AND latitude BETWEEN 10.77 AND 10.79;
```

That filters an **axis-aligned coordinate rectangle**, not "within a 1 km radius":

- A 1-degree difference in longitude does not represent a constant number of meters across latitudes.
- A rectangle's corners can extend **outside the circular radius** you actually wanted.
- Plain SQL cannot natively model polygons with holes, paths, overlapping zones, or intersections.
- A B-tree index over two numeric columns lacks full geometric indexing semantics.
- If data mixes different coordinate systems, comparing raw numbers directly is meaningless.

Types such as `geometry` and `geography` represent **points, lines, regions, and collections**, while spatial functions compute relationships and measurements over them.

### 1.1. Typical Spatial Tasks

| Task | Geometry | Typical Function Group |
|---|---|---|
| Nearest store | Point | `ST_Distance`, KNN |
| Find stores within radius | Point | `ST_DWithin` |
| Point inside delivery zone | Point + Polygon | `ST_Contains`, `ST_Covers`, `ST_Intersects` |
| Two routes intersecting | LineString | `ST_Intersects`, `ST_Crosses` |
| Area of a region | Polygon | `ST_Area` |
| Length of a route | LineString | `ST_Length` |
| Creating a buffer zone | Point/Line/Polygon | `ST_Buffer` |
| Dissolving merged zones | Polygon | `ST_Union` |
| Reprojecting coordinate systems | Geometry | `ST_Transform` |
| Exporting data for web maps | Geometry | `ST_AsGeoJSON` |
| Fixing invalid polygons | Polygon | `ST_IsValid`, `ST_MakeValid` |
| Optimizing spatial search | Geometry/Geography | GiST, R-tree, engine-specific spatial index |

`ST_*` function names reflect the **Simple Features** standard; however, **exact syntax, data types, return units, and support still vary across DBMSs**.

## 2. Core Geometry Types

A point or region is not merely a "string of numbers." Each has distinct structure and semantics.

| Type | WKT Example | Meaning |
|---|---|---|
| `POINT` | `POINT(106.7 10.77)` | A single location |
| `LINESTRING` | `LINESTRING(0 0, 1 1, 2 0)` | A polyline path |
| `POLYGON` | `POLYGON((0 0, 2 0, 2 2, 0 2, 0 0))` | A closed region |
| `MULTIPOINT` | `MULTIPOINT((0 0),(1 1))` | Multiple points as one geometry |
| `MULTILINESTRING` | `MULTILINESTRING((0 0,1 1),(1 0,2 1))` | Multiple lines |
| `MULTIPOLYGON` | `MULTIPOLYGON(((0 0,1 0,1 1,0 1,0 0)))` | Multiple disjoint or complex regions |
| `GEOMETRYCOLLECTION` | `GEOMETRYCOLLECTION(POINT(0 0),LINESTRING(0 0,1 1))` | A heterogeneous set of geometries |

**WKT** (*Well-Known Text*) represents geometries in human-readable text. It is handy for learning and debugging, though not the most compact internal storage or wire format at scale.

### 2.1. Reading Coordinates

In:

```text
POINT(106.7009 10.7769)
```

following common PostGIS WGS84 convention:

- `X = 106.7009`: *longitude* (East/West).
- `Y = 10.7769`: *latitude* (North/South).

**Do not flip it to `POINT(10.7769 106.7009)`** when intending `x=longitude, y=latitude` in PostGIS.

Keep in mind that EPSG standards define subtler axis-order rules, and some DBMSs or drivers interpret axis order differently for geographic SRIDs. **Never guess function parameter order or WKT coordinate order merely from the words "lat/lon."**

### 2.2. Polygons Must Close Their Rings

A WKT polygon's exterior ring must repeat the starting coordinate at the end:

```text
POLYGON((
    0 0,
    4 0,
    4 3,
    0 3,
    0 0
))
```

A polygon can also contain interior rings representing **holes**. A point lying inside a hole is not inside the polygon's interior, even though it still falls within the polygon's **bounding box**.

### 2.3. 2D, 3D, and M Coordinates

Some engines support extra coordinate dimensions:

- `X, Y`: planar or geographic coordinates.
- `Z`: elevation or third coordinate.
- `M`: linear measure or fourth coordinate in certain conventions.

Do not assume a 2D `ST_Distance` call measures `Z` elevation differences. PostGIS provides specialized functions such as `ST_3DDistance` for 3D geometry, and **axes must use compatible units**.

## 3. SRID, Coordinate Systems, and Units

**SRID** (*Spatial Reference System Identifier*) identifies a spatial reference system. Two geometries with similar-looking X/Y numbers are not directly comparable if their SRIDs differ.

### 3.1. EPSG:4326 — WGS84 Longitude/Latitude

In PostGIS:

```sql
SELECT
    ST_AsText(
        ST_SetSRID(
            ST_MakePoint(106.7009, 10.7769),
            4326
        )
    ) AS wkt,
    ST_SRID(
        ST_SetSRID(
            ST_MakePoint(106.7009, 10.7769),
            4326
        )
    ) AS srid;
```

This creates `POINT(106.7009 10.7769)` tagged with SRID `4326`.

With `geometry(..., 4326)`:

- X/Y are geographic coordinates in **degrees**.
- `ST_Distance` between two such `geometry` values measures distance in the **coordinate system's unit**, meaning degrees here.
- Never read a result like `0.01` and call it "0.01 meters."

### 3.2. EPSG:32648 — A Meter-Based UTM Projection

For coordinates near 106–107° East in southern Vietnam, **WGS84 / UTM zone 48N (EPSG:32648)** is an example projected planar system using **meters**; always evaluate projection suitability for your real geographic extent.

```sql
SELECT
    ST_AsText(
        ST_Transform(
            ST_SetSRID(
                ST_MakePoint(106.7009, 10.7769),
                4326
            ),
            32648
        )
    ) AS projected_point;
```

The output shows projected easting/northing values in meters, completely different from `106.7009`/`10.7769`.

### 3.3. ST_SetSRID Is Not ST_Transform

This is one of the most damaging mistakes newcomers make in GIS:

| Function | What Does It Do? | Recalculates X/Y? |
|---|---|---|
| `ST_SetSRID(geom, 4326)` | Attaches or overwrites the **SRID metadata label** on a geometry | **No** |
| `ST_Transform(geom, 32648)` | Reprojects coordinates to a target SRID using the source SRID definition | **Yes** |

Correct usage:

```sql
WITH p AS (
    SELECT ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    ) AS geom_wgs84
)
SELECT
    ST_SRID(geom_wgs84) AS source_srid,
    ST_SRID(ST_Transform(geom_wgs84, 32648)) AS target_srid,
    ST_AsText(ST_Transform(geom_wgs84, 32648))
        AS projected_wkt
FROM p;
```

Semantically wrong usage:

```sql
-- WRONG when the numbers are currently lon/lat in degrees:
SELECT ST_SetSRID(
    ST_MakePoint(106.7009, 10.7769),
    32648
);
```

This does not convert to UTM: it simply **labels two degree coordinates as SRID 32648**, corrupting every subsequent calculation.

### 3.4. Can Geometries with Different SRIDs Be Compared via ST_Intersects?

PostGIS generally requires inputs to operations like `ST_Intersects` to share the **same SRID**; otherwise it raises a mixed-SRID error or refuses invalid semantics.

The fix is to know the true source SRID and **transform** one side cleanly:

```sql
SELECT ST_Intersects(
    geom_4326,
    ST_Transform(geom_32648, 4326)
);
```

This is a conceptual pattern: `geom_4326` and `geom_32648` represent actual geometry columns or expressions with matching SRIDs.

## 4. geometry vs. geography in PostGIS

PostGIS offers two complementary types that are frequently confused.

| Aspect | `geometry` | `geography` |
|---|---|---|
| Model | Planar geometry in its declared coordinate system | Geographic coordinates on an Earth surface model |
| Distance units | Units of the geometry's SRID | **Meters** in standard measurement functions like `ST_Distance` |
| Under SRID 4326 | `ST_Distance` usually returns **degrees** | `ST_Distance` returns **meters** |
| Measurement math | Planar Cartesian math in the coordinate system | Spherical/spheroidal math depending on function and parameters |
| Function coverage | Very rich | Focused subset; not every `geometry` function exists for `geography` |
| Common indexes | GiST/SP-GiST/BRIN depending on type and version | GiST and supported index strategies |
| Best suited for | Topology, broad operations, local projections | Geographic distance/containment in meters over WGS84 |

### 4.1. Two Similar-Looking Measurements with Different Units

```sql
WITH points AS (
    SELECT
        ST_SetSRID(
            ST_MakePoint(106.7009, 10.7769), 4326
        ) AS a,
        ST_SetSRID(
            ST_MakePoint(106.7020, 10.7770), 4326
        ) AS b
)
SELECT
    ST_Distance(a, b) AS distance_in_degrees,
    ST_Distance(
        a::geography,
        b::geography
    ) AS distance_in_meters
FROM points;
```

- `distance_in_degrees` measures coordinate degrees in SRID 4326—**never call it meters**.
- `distance_in_meters` measures true surface meters under `geography`.

### 4.2. Geometry Projected to Meters

```sql
WITH points AS (
    SELECT
        ST_SetSRID(ST_MakePoint(106.7009, 10.7769), 4326) AS a,
        ST_SetSRID(ST_MakePoint(106.7020, 10.7770), 4326) AS b
)
SELECT ST_Distance(
    ST_Transform(a, 32648),
    ST_Transform(b, 32648)
) AS approximate_planar_meters
FROM points;
```

This yields planar projected distance in meters. It is close to `geography` spheroidal distance over short local spans, though not **mathematically identical** to geodesic distance on a spheroid.

### 4.3. You Do Not Have to Force One Type Everywhere

Many systems store `geometry(Point,4326)` for rich function and index compatibility, casting to `geography` when measuring meters:

```sql
geom::geography
```

Other systems store `geography(Point,4326)` directly when geographic distances dominate. Base the choice on the functions needed, spatial extent, and expression-indexing plan.

## 5. Installing and Enabling the PostGIS Extension

Core PostgreSQL does not ship with PostGIS functions like `ST_DWithin` or `ST_Transform` enabled out of the box.

When the PostGIS package is installed on the server and your account has sufficient privileges:

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
```

Verify:

```sql
SELECT PostGIS_Version();
```

or:

```sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'postgis';
```

### 5.1. Distinguish Package Installation from CREATE EXTENSION

- **Installing PostGIS packages:** makes the shared libraries/extensions available on the host or PostgreSQL service.
- **`CREATE EXTENSION postgis`:** enables the SQL types and functions inside the **current database**, subject to privileges and system policy.
- **Checking `PostGIS_Version()`:** confirms the active version inside the database.

If a managed PostgreSQL platform restricts extension installation or your role lacks privileges, use a pre-enabled environment or ask a DBA—**never attempt to bypass permission checks**.

### 5.2. Extension Support Varies Across Deployments

Managed PostgreSQL platforms maintain specific allowlists of supported extensions and versions. Advanced modules like `ST_MakeValid`, raster, topology, or routing can depend on exact versions and extra extensions.

**This lesson assumes PostGIS is available.** Do not run `geometry` table creation statements before enabling the extension successfully.

## 6. Creating a PostGIS Practice Dataset: Places and Zones

Let's build a compact dataset so every query reveals concrete behavior.

### 6.1. Places Table

```sql
CREATE TABLE lesson370_places (
    place_id INTEGER PRIMARY KEY,
    place_name TEXT NOT NULL,
    place_type TEXT NOT NULL,
    geom geometry(Point, 4326) NOT NULL
);
```

Column `geom geometry(Point,4326)` enforces that every stored value is a `Point` with SRID `4326`.

### 6.2. Inserting Seven Places

```sql
INSERT INTO lesson370_places (
    place_id,
    place_name,
    place_type,
    geom
)
SELECT
    v.place_id,
    v.place_name,
    v.place_type,
    ST_SetSRID(
        ST_MakePoint(v.longitude, v.latitude),
        4326
    )
FROM (
    VALUES
      (1, 'Riverside Cafe',    'cafe',      106.7020, 10.7770),
      (2, 'East Bookstore',    'bookstore', 106.7130, 10.7800),
      (3, 'West Stop',         'stop',      106.6800, 10.7600),
      (4, 'Far Store',         'store',     106.7350, 10.8000),
      (5, 'Nearby Cafe',       'cafe',      106.6990, 10.7750),
      (6, 'Boundary Marker',   'marker',    106.6950, 10.7760),
      (7, 'Overlap Store',     'store',     106.7080, 10.7770)
) AS v (
    place_id,
    place_name,
    place_type,
    longitude,
    latitude
);
```

This data is strictly illustrative: place names do not represent real establishments.

### 6.3. Table of Two Rectangular Zones

```sql
CREATE TABLE lesson370_zones (
    zone_id INTEGER PRIMARY KEY,
    zone_name TEXT NOT NULL,
    priority INTEGER NOT NULL,
    geom geometry(Polygon, 4326) NOT NULL
);
```

Insert two zones:

```sql
INSERT INTO lesson370_zones (
    zone_id,
    zone_name,
    priority,
    geom
)
VALUES
(
    10,
    'Core Zone',
    1,
    ST_MakeEnvelope(
        106.695, 10.772,
        106.710, 10.782,
        4326
    )
),
(
    20,
    'East Zone',
    2,
    ST_MakeEnvelope(
        106.705, 10.770,
        106.740, 10.810,
        4326
    )
);
```

`ST_MakeEnvelope(xmin,ymin,xmax,ymax,srid)` constructs a rectangle in the specified coordinate system.

The two zones **overlap** between roughly longitude `106.705` and `106.710`. Place 7 sits inside the overlap region; place 6 sits **directly on the left edge of Core Zone**.

### 6.4. A Reference Origin for Search Queries

Across examples, our search center is created via:

```sql
SELECT ST_SetSRID(
    ST_MakePoint(106.7009, 10.7769),
    4326
) AS reference_point;
```

This origin differs from the table rows and does not represent any real user address or device position.

### 6.5. Verifying the Dataset

```sql
SELECT
    place_id,
    place_name,
    ST_AsText(geom) AS point_wkt,
    ST_SRID(geom) AS srid
FROM lesson370_places
ORDER BY place_id;

SELECT
    zone_id,
    zone_name,
    ST_AsText(geom) AS polygon_wkt
FROM lesson370_zones
ORDER BY zone_id;
```

Expect **7 places** and **2 zones**. Point coordinates display in WKT as `POINT(x y)`.

## 7. Geometry Construction and Conversion Functions

First organize functions by responsibility.

| Group | Typical PostGIS Functions | Purpose |
|---|---|---|
| Construction | `ST_MakePoint`, `ST_MakeLine`, `ST_MakePolygon` | Build points, lines, or polygons |
| WKT/WKB Parsing | `ST_GeomFromText`, `ST_GeomFromWKB` | Parse external text/binary inputs into geometry |
| Serialization | `ST_AsText`, `ST_AsBinary`, `ST_AsEWKT`, `ST_AsGeoJSON` | Format for display or API exchange |
| Introspection | `ST_SRID`, `ST_GeometryType`, `ST_X`, `ST_Y`, `ST_NPoints` | Inspect type, coordinates, and structure |
| Coordinate Systems | `ST_SetSRID`, `ST_Transform` | Tag SRID metadata or reproject coordinates |

### 7.1. Creating from WKT

```sql
SELECT ST_AsText(
    ST_GeomFromText(
        'POINT(106.7009 10.7769)',
        4326
    )
) AS wkt;
```

`ST_GeomFromText(text,srid)` parses WKT and attaches the supplied SRID to the resulting geometry.

### 7.2. Creating a Line

```sql
SELECT ST_AsText(
    ST_GeomFromText(
        'LINESTRING(106.700 10.776, 106.705 10.780, 106.710 10.782)',
        4326
    )
) AS route_wkt;
```

This line is simply a polyline connecting coordinates; **never assume an arbitrary polyline is a valid drivable road route**.

### 7.3. Extracting X/Y Coordinates of a Point

```sql
SELECT
    place_id,
    ST_X(geom) AS longitude,
    ST_Y(geom) AS latitude
FROM lesson370_places
WHERE place_id = 1;
```

For place 1, X and Y evaluate to `106.7020` and `10.7770`.

### 7.4. Geometry Type and Vertex Count

```sql
SELECT
    place_id,
    ST_GeometryType(geom) AS geometry_type,
    ST_SRID(geom) AS srid
FROM lesson370_places
ORDER BY place_id;
```

`ST_GeometryType` returns the type name such as `ST_Point`.

For polygons or lines, structural functions like `ST_NPoints` count stored vertices; vertex count is **neither business object count** nor directly area or length.

## 8. Distance Measurement Functions

### 8.1. ST_Distance on geometry 4326

```sql
WITH origin AS (
    SELECT ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    ) AS geom
)
SELECT
    p.place_id,
    p.place_name,
    ST_Distance(p.geom, o.geom) AS distance_in_degrees
FROM lesson370_places AS p
CROSS JOIN origin AS o
ORDER BY distance_in_degrees;
```

This returns **planar coordinate degrees**. Never label it "meters."

### 8.2. ST_Distance on geography: Measuring Meters

```sql
WITH origin AS (
    SELECT ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    )::geography AS geog
)
SELECT
    p.place_id,
    p.place_name,
    ROUND(
        ST_Distance(p.geom::geography, o.geog)::numeric,
        1
    ) AS distance_meters
FROM lesson370_places AS p
CROSS JOIN origin AS o
ORDER BY distance_meters, p.place_id;
```

Here `distance_meters` is genuinely in meters via `geography`. Exact values are computed by PostGIS and can vary slightly with measurement model and library version.

### 8.3. ST_Distance Is Not Travel Time

Two coordinates may be only 300 m apart as the crow flies while the actual travel path is much longer due to:

- Rivers, bridges, and one-way streets.
- Pedestrian-only or restricted roads.
- Disconnected street segments.
- Traffic congestion and traffic rules.

To find the **shortest route over a road network**, you need a graph model and a routing engine such as **pgRouting** backed by road-network data and PostGIS; `ST_Distance` does not replace routing algorithms.

## 9. Radius Filtering Functions: ST_DWithin

Suppose a user asks:

> "Find all places within **1,000 meters** of coordinates `(106.7009, 10.7769)`."

Clear PostGIS query:

```sql
WITH origin AS (
    SELECT ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    )::geography AS geog
)
SELECT
    p.place_id,
    p.place_name,
    ROUND(
        ST_Distance(
            p.geom::geography,
            o.geog
        )::numeric,
        1
    ) AS distance_meters
FROM lesson370_places AS p
CROSS JOIN origin AS o
WHERE ST_DWithin(
    p.geom::geography,
    o.geog,
    1000
)
ORDER BY distance_meters, p.place_id;
```

The dataset is designed so locations within 1 km are **IDs 1, 5, 6, and 7**. IDs 2, 3, and 4 lie farther than 1 km away.

### 9.1. How ST_DWithin Differs from ST_Distance in Query Intent

- `ST_Distance(a,b)` computes and returns a **distance value**.
- `ST_DWithin(a,b,r)` returns a **boolean** indicating whether the distance is within threshold `r` (inclusive).

Filtering with:

```sql
WHERE ST_Distance(
    p.geom::geography,
    o.geog
) <= 1000
```

may express the right mathematical threshold, yet usually **fails to leverage spatial indexes efficiently** compared to `ST_DWithin`, which PostGIS can accelerate via index bounds.

### 9.2. Avoiding Degree-Based Radius Mistakes

Wrong:

```sql
-- WRONG when 1000 is intended to mean 1000 meters:
WHERE ST_DWithin(
    p.geom,
    origin_geom_4326,
    1000
)
```

Because both operands are `geometry(...,4326)`, threshold `1000` is interpreted as **1000 degrees** in geometry space, not 1,000 m.

Better:

```sql
WHERE ST_DWithin(
    p.geom::geography,
    origin_geom_4326::geography,
    1000
)
```

or transform both geometries into a metric projection **appropriate for the geographic region** before applying a meter threshold.

### 9.3. Indexing geography Expressions

Because column `geom` is stored as `geometry`, create an expression GiST index on the `geography` cast:

```sql
CREATE INDEX lesson370_places_geog_gix
ON lesson370_places
USING GIST ((geom::geography));
```

Then run:

```sql
ANALYZE lesson370_places;
```

When queries evaluate `ST_DWithin` against the matching expression `p.geom::geography`, PostgreSQL/PostGIS can use this **expression GiST index**.

**Do not expect an Index Scan on a 7-row table.** The planner rightly picks a Sequential Scan when scanning seven rows is cheaper than probing an index. Index value emerges on large tables with selective filters.

## 10. "Within 1 km" vs. "N Nearest Places" Are Different Queries

Two requirements are often conflated:

1. **Within a 1 km radius:** can return 0, 4, or 10,000 places.
2. **The 5 nearest places:** returns up to 5 places even if the closest one is very far away unless an additional radius cap is applied.

### 10.1. Radius Filter

```sql
SELECT *
FROM lesson370_places AS p
WHERE ST_DWithin(
    p.geom::geography,
    ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    )::geography,
    1000
);
```

Without `LIMIT`, the distance threshold alone determines how many rows return.

### 10.2. N Nearest Places by Geography Distance

```sql
WITH origin AS (
    SELECT ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    )::geography AS geog
)
SELECT
    p.place_id,
    p.place_name,
    ST_Distance(
        p.geom::geography,
        o.geog
    ) AS distance_meters
FROM lesson370_places AS p
CROSS JOIN origin AS o
ORDER BY distance_meters, p.place_id
LIMIT 5;
```

This sorts accurately by `ST_Distance`, though computing exact distances across huge tables without an index-assisted bound can be costly.

### 10.3. KNN with the <-> Operator

PostGIS provides the distance operator `<->`, which compatible GiST indexes can use for **nearest-neighbor (KNN)** ordering:

```sql
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
ORDER BY
    p.geom::geography <->
    ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    )::geography
LIMIT 5;
```

For `geography`, `<->` uses **spherical distance** in KNN-supported cases, whereas `ST_Distance(geography,geography)` defaults to **spheroid** calculations in PostGIS. Consequently, **`geography` KNN ordering may not match exact spheroid `ST_Distance` ordering in every borderline case**.

When strict ordering under a chosen measurement model is required, compute and sort by that exact function over an appropriate candidate set. Taking a slightly wider KNN shortlist and re-sorting improves performance, though **a tiny shortlist is not guaranteed to contain every true top-N item** in all edge cases.

### 10.4. Limits of KNN on SRID 4326 Geometry

```sql
ORDER BY p.geom <-> origin_geom_4326
```

on `geometry` 4326 sorts by **planar coordinate degrees**, not physical ground distance.

Over a small local area this may suffice for rough filtering, yet when true planar meter distance is desired, **reproject to an appropriate metric projection** and index that expression.

## 11. GiST Indexes for Geometry and the KNN Operator

### 11.1. Geometry Indexes

```sql
CREATE INDEX lesson370_places_geom_gix
ON lesson370_places
USING GIST (geom);

CREATE INDEX lesson370_zones_geom_gix
ON lesson370_zones
USING GIST (geom);

ANALYZE lesson370_places;
ANALYZE lesson370_zones;
```

GiST is one of the primary index structures helping PostGIS locate candidates by bounding box and spatial proximity.

### 11.2. Expression Index on Reprojected Geometry

For our sample area around Ho Chi Minh City, here is an expression index in UTM Zone 48N:

```sql
CREATE INDEX lesson370_places_utm_gix
ON lesson370_places
USING GIST (ST_Transform(geom, 32648));
```

Metric planar KNN query:

```sql
WITH origin AS (
    SELECT ST_Transform(
        ST_SetSRID(
            ST_MakePoint(106.7009, 10.7769),
            4326
        ),
        32648
    ) AS geom_utm
)
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
CROSS JOIN origin AS o
ORDER BY
    ST_Transform(p.geom, 32648) <-> o.geom_utm
LIMIT 5;
```

When the query expression matches and the planner deems it beneficial, this **expression GiST index** can accelerate KNN ordering in the target projection.

For other regions, pick the appropriate local metric projection; EPSG:32648 is **not the standard UTM zone for the entire globe**.

### 11.3. Expression Indexes Require Matching Query Expressions

An index on:

```sql
(geom::geography)
```

is not equivalent to an index on:

```sql
geom
```

and an index on:

```sql
ST_Transform(geom, 32648)
```

is a third distinct index structure.

If a query switches from `geom::geography` to `ST_Transform(geom,32648)`, never assume the earlier index automatically accelerates the new expression.

### 11.4. Reading EXPLAIN for Spatial Queries

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT p.place_id, p.place_name
FROM lesson370_places AS p
WHERE ST_DWithin(
    p.geom::geography,
    ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    )::geography,
    1000
);
```

Inspect:

- `Seq Scan`, `Index Scan`, or `Bitmap Heap Scan`?
- Is there an index condition referencing the spatial predicate?
- Do estimated rows diverge sharply from actual rows?
- Are buffer reads/hits high?
- Under what cache conditions was the query measured?

Because our table has only seven rows, **`Seq Scan` is normal and not an index malfunction**.

## 12. Spatial Bounding Boxes: The && Operator

A spatial index typically narrows candidates first using a **bounding box** (the minimum axis-aligned rectangle enclosing a geometry).

PostGIS provides the `&&` operator:

```sql
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
WHERE p.geom && ST_MakeEnvelope(
    106.695, 10.772,
    106.710, 10.782,
    4326
);
```

`&&` checks whether **bounding boxes overlap**; it is not an exact topological predicate for complex shapes.

### 12.1. What About Points and Rectangles?

For a simple point and rectangle, `&&` closely mirrors coordinate-bound filtering. With:

- An L-shaped region.
- A concave polygon.
- A polygon with holes.
- A curved or diagonal route passing only near a corner of a box.

bounding boxes can intersect even when the **actual geometries do not touch at all**.

### 12.2. Bounding-Box Filter Plus Exact Geometry Check

Safe pattern when exact spatial intersection is needed:

```sql
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Intersects(z.geom, p.geom)
WHERE z.zone_id = 10;
```

In PostGIS, predicates such as `ST_Intersects` automatically incorporate index-backed bounding-box pre-filtering internally when a suitable spatial index exists.

Never replace `ST_Intersects` with bare `&&` when **exact geometric relationships** are required.

## 13. Spatial Relationship Function Group

These functions return booleans describing topological relationships between two geometries.

| Function | Question Answered |
|---|---|
| `ST_Intersects(a,b)` | Do the two geometries share at least one point? |
| `ST_Disjoint(a,b)` | Do the two geometries have zero points in common? |
| `ST_Contains(a,b)` | Does A contain B topologically, requiring interior overlap conditions? |
| `ST_Within(a,b)` | Is A inside B under the inverse relationship? |
| `ST_Covers(a,b)` | Does no point of B lie outside A, including boundaries? |
| `ST_Touches(a,b)` | Do the two geometries touch only at boundaries without interior intersection? |
| `ST_Overlaps(a,b)` | Do two same-dimension geometries partially intersect with each having non-shared parts? |
| `ST_Crosses(a,b)` | Do two geometries cross each other under topological dimension rules? |
| `ST_Equals(a,b)` | Are two geometries topologically equal as point sets? |
| `ST_Relate(a,b,pattern)` | Does the topological relationship match a DE-9IM matrix pattern? |

Never equate `ST_Contains` with "A's bounding box encloses B's bounding box." Topological predicates examine the **true geometry**, applying strict rules for interiors and boundaries.

## 14. ST_Contains, ST_Covers, and Boundary Points

Let's examine this crucial distinction using our sample data.

Core Zone:

```text
Longitude  106.695 ───────── 106.710
Latitude    10.772  ───────── 10.782
```

Points:

- ID 1: longitude `106.702` → **strictly inside** Core Zone.
- ID 5: longitude `106.699` → **strictly inside**.
- ID 7: longitude `106.708` → **strictly inside**.
- ID 6: longitude **`106.695`**, latitude `10.776` → **directly on the left boundary edge** of Core Zone.

### 14.1. Querying with ST_Contains

```sql
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Contains(z.geom, p.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

On this dataset, the query returns IDs **1, 5, and 7**. Place 6 sits on the boundary, which does not satisfy the **interior** requirement of `ST_Contains(Polygon,Point)`.

### 14.2. Querying with ST_Covers

```sql
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Covers(z.geom, p.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

The result includes IDs **1, 5, 6, and 7**. `ST_Covers` includes points sitting on the boundary.

### 14.3. Querying with ST_Intersects

```sql
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Intersects(z.geom, p.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

For a **Point and Polygon** like this example, `ST_Intersects` also returns **1, 5, 6, and 7**, because a boundary point still intersects the polygon.

### 14.4. ST_Within Reverses Argument Order

```sql
SELECT p.place_id
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Within(p.geom, z.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

For point-in-polygon here, `ST_Within(p,z)` mirrors `ST_Contains(z,p)`: interior points **1, 5, and 7**.

### 14.5. ST_Touches for Boundary Points

```sql
SELECT p.place_id
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Touches(z.geom, p.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

This returns **ID 6** in the sample dataset.

**Business rules determine which predicate to use:**

- "Point **strictly inside** zone, excluding boundary" → consider `ST_Contains`.
- "Point inside **or on boundary** of zone" → consider `ST_Covers`.
- "Any intersection at all" → `ST_Intersects`.
- "Boundary contact only" → `ST_Touches` for appropriate geometry types.

## 15. Spatial JOIN: Joining Tables by Location Instead of Key Equality

Standard relational join:

```sql
SELECT *
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id;
```

Spatial join using geographic containment:

```sql
SELECT
    z.zone_id,
    z.zone_name,
    p.place_id,
    p.place_name
FROM lesson370_zones AS z
JOIN lesson370_places AS p
  ON ST_Covers(z.geom, p.geom)
ORDER BY z.zone_id, p.place_id;
```

No `zone_id` foreign key exists on the places table; zone membership is **computed from geometry**.

On our dataset:

- Zone 10 covers IDs **1, 5, 6, 7**.
- Zone 20 covers IDs **2, 4, 7**.

Place **7** falls inside both zones, so it appears **twice** in the joined output.

### 15.1. Counting Places per Zone

```sql
SELECT
    z.zone_id,
    z.zone_name,
    COUNT(p.place_id) AS place_count
FROM lesson370_zones AS z
LEFT JOIN lesson370_places AS p
  ON ST_Covers(z.geom, p.geom)
GROUP BY z.zone_id, z.zone_name
ORDER BY z.zone_id;
```

Expected output:

| zone_id | zone_name | place_count |
|---:|---|---:|
| 10 | Core Zone | 4 |
| 20 | East Zone | 3 |

### 15.2. Why 4 + 3 Does Not Necessarily Equal Unique Places

Because place 7 belongs to both zones:

\[
4 + 3 = 7
\]

counts **total place-zone memberships**, not distinct places.

The set of places covered by at least one zone is `{1,2,4,5,6,7}`, which is **6 unique places**. ID 3 lies outside both zones.

When a report requires distinct entities, define the **grain** explicitly and deduplicate deliberately.

### 15.3. Counting Unique Places Inside Any Zone

```sql
SELECT COUNT(*) AS unique_places_in_any_zone
FROM lesson370_places AS p
WHERE EXISTS (
    SELECT 1
    FROM lesson370_zones AS z
    WHERE ST_Covers(z.geom, p.geom)
);
```

The result is **6**.

`EXISTS` prevents row multiplication when a point matches multiple polygons and you only need to know whether it belongs to at least one.

### 15.4. Assigning Each Place to Exactly One Zone by Priority

If business rules dictate **each place belongs to a single assigned zone**, never casually apply `GROUP BY` after a join and pick an arbitrary zone.

Define a clear tie-breaking rule—say **lower `priority` wins**—and select one zone:

```sql
SELECT
    p.place_id,
    p.place_name,
    assigned.zone_id,
    assigned.zone_name
FROM lesson370_places AS p
LEFT JOIN LATERAL (
    SELECT
        z.zone_id,
        z.zone_name
    FROM lesson370_zones AS z
    WHERE ST_Covers(z.geom, p.geom)
    ORDER BY z.priority, z.zone_id
    LIMIT 1
) AS assigned ON TRUE
ORDER BY p.place_id;
```

Since zone 10 has `priority=1` and zone 20 has `priority=2`, place 7 is assigned to zone 10. Place 3 falls outside all zones, so `zone_id` is `NULL`.

**Assignment rules must come from business requirements**, never accidental DBMS row order.

## 16. Pre-Filtering Before JOIN and Index Usage

Finding cafes inside zone 10:

```sql
SELECT
    p.place_id,
    p.place_name
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Covers(z.geom, p.geom)
WHERE z.zone_id = 10
  AND p.place_type = 'cafe'
ORDER BY p.place_id;
```

The result returns IDs **1** and **5**.

### 16.1. Why Can Spatial JOINs Be Expensive?

With:

- 1 million points,
- 50,000 polygons,

testing exact geometry on every point-polygon pair would be prohibitive without candidate pruning.

PostGIS combines spatial indexes and bounding-box checks to discard most non-overlapping pairs before exact topological evaluation. Performance still hinges on:

- Zone selectivity.
- Polygon complexity / vertex count.
- Overlap density among zones.
- PostgreSQL table statistics.
- Join structure and selective attribute filters.
- Appropriate spatial indexes on the probed geometry.

### 16.2. Do Not Substitute Bounding Boxes When Exact Rules Matter

Wrong for accuracy:

```sql
-- Bounding-box match only; prone to false positives.
SELECT p.place_id
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON p.geom && z.geom;
```

Correct for "zone covers interior and boundary points":

```sql
SELECT p.place_id
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Covers(z.geom, p.geom);
```

When indexed properly, exact predicates invoke internal bounding-box index filtering before running exact topology checks.

## 17. Area and Length Measurement Functions

### 17.1. ST_Area on geometry 4326

```sql
SELECT
    zone_id,
    ST_Area(geom) AS area_in_square_degrees
FROM lesson370_zones;
```

This reports area in **square degrees** in geometry 4326 coordinate space, **not m²**.

### 17.2. ST_Area on geography Returns Square Meters

```sql
SELECT
    zone_id,
    zone_name,
    ROUND(
        (ST_Area(geom::geography) / 1000000.0)::numeric,
        3
    ) AS area_km2
FROM lesson370_zones
ORDER BY zone_id;
```

`ST_Area(geography)` returns m² using geographic surface measurement; dividing by `1,000,000` converts to km².

### 17.3. Area Under a Metric Projection

```sql
SELECT
    zone_id,
    ST_Area(ST_Transform(geom, 32648))
        AS projected_area_m2
FROM lesson370_zones
ORDER BY zone_id;
```

This computes planar area in UTM 48N. Do not expect it to match `ST_Area(geography)` identically because planar projection vs. spheroidal calculation differ slightly.

### 17.4. Route Length

```sql
WITH route AS (
    SELECT ST_GeomFromText(
        'LINESTRING(106.700 10.776, 106.705 10.780, 106.710 10.782)',
        4326
    ) AS geom
)
SELECT
    ST_Length(geom) AS length_degrees,
    ST_Length(geom::geography) AS length_meters
FROM route;
```

For `geometry` 4326, `ST_Length` on a `LineString` returns coordinate units (degrees); for `geography`, it returns meters per function semantics.

A polyline in WKT represents geometric segments only, not a road itinerary obeying speed limits or turn restrictions.

## 18. ST_Buffer: Creating a Region Around a Geometry

Suppose you need a buffer zone of roughly 500 m around a location.

### 18.1. A Dangerous Mistake

```sql
-- WRONG if 500 is meant to represent 500 meters:
SELECT ST_Buffer(geom, 500)
FROM lesson370_places
WHERE place_id = 1;
```

Because `geom` is `geometry(Point,4326)`, the buffer radius is interpreted in **degrees**, not meters. A radius of 500 degrees is completely wrong here.

### 18.2. Using geography for Meter Buffers

```sql
SELECT
    place_id,
    ST_AsText(
        ST_Buffer(geom::geography, 500)::geometry
    ) AS buffer_wkt
FROM lesson370_places
WHERE place_id = 1;
```

PostGIS implements `ST_Buffer(geography, meters)` by transforming internally to an appropriate local planar projection, buffering, and transforming back; the result is a **polygonal geometric approximation**, not a zero-error mathematical circle.

### 18.3. Using an Explicit Metric Projection

```sql
SELECT
    place_id,
    ST_AsText(
        ST_Buffer(
            ST_Transform(geom, 32648),
            500
        )
    ) AS buffer_utm_wkt
FROM lesson370_places
WHERE place_id = 1;
```

The output buffer is in SRID `32648` (meters); transform back via `ST_Transform(...,4326)` if combining with 4326 geometries.

### 18.4. Do Not Use ST_Buffer Instead of ST_DWithin Just to Filter

When you only need to test whether points fall within a radius, prefer:

```sql
ST_DWithin(point_a::geography, point_b::geography, 500)
```

over generating a buffer polygon for every row and checking intersection. `ST_DWithin` is simpler and better suited to index acceleration.

## 19. Spatial Aggregation and Set Operations

PostGIS offers aggregation and overlay functions whose meanings must not be confused.

| Function | Primary Meaning |
|---|---|
| `ST_Collect` | Groups geometries into a multi/collection object without topological dissolving |
| `ST_Union` | Topologically unions geometries, dissolving shared boundaries |
| `ST_Envelope` | Minimum bounding rectangle of a geometry |
| `ST_Extent` | Aggregate bounding box across a set of geometries |
| `ST_Centroid` | Geometric center of mass; can fall outside concave polygons |
| `ST_PointOnSurface` | Picks an interior point guaranteed to lie on the geometry surface |
| `ST_Intersection` | Geometric intersection shared by A and B |
| `ST_Difference` | Part of A outside B |
| `ST_SymDifference` | Parts belonging to either A or B but not both |

### 19.1. ST_Collect Is Not ST_Union

Combining our two zones:

```sql
SELECT ST_AsText(
    ST_Collect(geom)
) AS combined_geometry
FROM lesson370_zones;
```

This produces a `MultiPolygon`/`GeometryCollection` holding both polygons intact, overlap included.

By contrast:

```sql
SELECT ST_AsText(
    ST_Union(geom)
) AS dissolved_geometry
FROM lesson370_zones;
```

performs a **topological union**, dissolving overlapping interior edges to form one merged coverage polygon.

To compute total unique area covered by intersecting zones:

```sql
SELECT
    ST_Area(
        ST_Union(geom)::geography
    ) / 1000000.0 AS union_area_km2
FROM lesson370_zones;
```

Never sum individual zone areas directly and call that the total coverage area, as overlapping regions would be **double-counted**.

### 19.2. Centroids vs. Label Placement Points

```sql
SELECT
    zone_id,
    ST_AsText(ST_Centroid(geom)) AS centroid_wkt,
    ST_AsText(ST_PointOnSurface(geom)) AS interior_label_wkt
FROM lesson370_zones
ORDER BY zone_id;
```

For rectangles, both lie inside. Yet for U-shaped polygons or polygons with holes, `ST_Centroid` can land **outside the polygon interior**.

When choosing a guaranteed **inside-surface label anchor**, `ST_PointOnSurface` is safer.

### 19.3. ST_Extent

```sql
SELECT ST_Extent(geom) AS all_places_bbox
FROM lesson370_places;
```

`ST_Extent` computes an aggregate bounding box across all places. A bounding box **does not replace exact coverage geometry** when data comprises disjoint regions.

## 20. Geometry Validation and Repair Functions

Syntactically valid WKT does not guarantee topologically valid polygons.

### 20.1. Self-Intersecting Polygons

For example, a "bow-tie" polygon whose edges cross:

```sql
SELECT
    ST_IsValid(
        ST_GeomFromText(
            'POLYGON((0 0, 2 2, 0 2, 2 0, 0 0))',
            4326
        )
    ) AS is_valid,
    ST_IsValidReason(
        ST_GeomFromText(
            'POLYGON((0 0, 2 2, 0 2, 2 0, 0 0))',
            4326
        )
    ) AS reason;
```

A self-intersecting polygon causes `ST_IsValid` to return `FALSE`, while `ST_IsValidReason` pinpoints the reason and coordinates.

### 20.2. ST_MakeValid

```sql
WITH broken AS (
    SELECT ST_GeomFromText(
        'POLYGON((0 0, 2 2, 0 2, 2 0, 0 0))',
        4326
    ) AS geom
)
SELECT
    ST_AsText(ST_MakeValid(geom)) AS repaired_wkt,
    ST_GeometryType(ST_MakeValid(geom))
        AS repaired_type
FROM broken;
```

**`ST_MakeValid` can change the geometry type:** a broken `Polygon` may repair into a `MultiPolygon` or `GeometryCollection` depending on geometry and PostGIS version.

Never insert its output straight into a typed `geometry(Polygon,4326)` column without checking the output type and domain invariants.

### 20.3. ST_Simplify and Topology

When polygons have excessive vertices, rendering workflows sometimes use `ST_Simplify` or `ST_SimplifyPreserveTopology` to reduce detail.

Keep in mind:

- Simplification alters boundary coordinates.
- It can flip point-in-polygon outcomes near borders.
- Tolerance uses **geometry coordinate units**, so `0.001` in SRID 4326 means **degrees**, not 0.001 m.
- Never overwrite authoritative legal or survey boundaries without verifying precision tolerances.

If simplifying solely for display speed, separate **exact analysis geometry** from **simplified display geometry**.

### 20.4. ST_Subdivide for Huge Polygons

Very large complex polygons can be split into smaller tiles via `ST_Subdivide` so each piece has a tight bounding box for index pruning.

This speeds up large spatial joins, provided you retain the original polygon's primary key and deduplicate entities afterward so **splitting one polygon into many pieces never multiplies entity counts**.

## 21. GeoJSON, WKT, WKB, and Data Exchange

### 21.1. Plain WKT Does Not Carry SRID Metadata

```sql
SELECT
    ST_AsText(geom) AS wkt,
    ST_AsEWKT(geom) AS ewkt
FROM lesson370_places
WHERE place_id = 1;
```

`ST_AsText` outputs standard WKT; `ST_AsEWKT` outputs PostGIS Extended WKT including `SRID=...`.

Never expect a bare `POINT(...)` string to reveal whether coordinates are EPSG:4326 or EPSG:32648.

### 21.2. WKB Is a Binary Representation

`ST_AsBinary(geom)` produces WKB for binary protocols and libraries. EWKB is PostGIS's extended binary format adding fields such as SRID.

When exchanging binary geometries across engines, verify **format conformance, endianness, SRID handling, and Z/M support** rather than shipping raw bytes blindly.

### 21.3. Exporting GeoJSON

```sql
SELECT
    place_id,
    place_name,
    ST_AsGeoJSON(geom)::jsonb AS geometry_json
FROM lesson370_places
ORDER BY place_id;
```

A Point GeoJSON object looks like:

```json
{
  "type": "Point",
  "coordinates": [106.702, 10.777]
}
```

**In this coordinate convention**, the first element is longitude and the second is latitude. Never flip them to `[lat, lon]` out of UI habit.

### 21.4. Reading GeoJSON Geometries

```sql
SELECT
    ST_AsText(
        ST_GeomFromGeoJSON(
            '{"type":"Point","coordinates":[106.702,10.777]}'
        )
    ) AS parsed_wkt;
```

In modern PostGIS versions, `ST_GeomFromGeoJSON` assigns the appropriate default GeoJSON SRID. Always **check `ST_SRID`** after parsing and verify the actual source reference system rather than assuming.

This function parses **GeoJSON geometry fragments**; do not expect to feed an entire `FeatureCollection` with properties directly without application-layer structural handling.

### 21.5. Reprojecting Back to WGS84 for Web Map Export

If geometry is stored in a projected SRID like `32648`, transform it cleanly before exporting GeoJSON under geographic coordinate conventions:

```sql
SELECT ST_AsGeoJSON(
    ST_Transform(geom_utm, 4326)
);
```

Here `geom_utm` stands for an existing geometry expression with a valid source SRID; do not execute this snippet verbatim without a table/column context.

### 21.6. Precision and Location Privacy

Coordinates with 6 decimal places pinpoint locations down to sub-meter scale. Never expose private coordinates in logs, reports, or public APIs unnecessarily.

Truncating GeoJSON decimal precision to save bandwidth can also affect polygon topology. For precise polygons, use topology-aware simplification or rounding and re-validate.

## 22. Route Intersections and Line-Polygon Relationships

Spatial operations apply not only to points, but also to lines and polygons.

### 22.1. Lines Crossing Zones

```sql
WITH route AS (
    SELECT ST_GeomFromText(
        'LINESTRING(106.690 10.776, 106.720 10.776)',
        4326
    ) AS geom
)
SELECT
    z.zone_id,
    z.zone_name
FROM lesson370_zones AS z
CROSS JOIN route AS r
WHERE ST_Intersects(z.geom, r.geom)
ORDER BY z.zone_id;
```

This sample line runs from longitude `106.690` to `106.720` along latitude `10.776`, crossing both Core Zone and East Zone.

### 22.2. Clipping the Segment Inside Each Zone

```sql
WITH route AS (
    SELECT ST_GeomFromText(
        'LINESTRING(106.690 10.776, 106.720 10.776)',
        4326
    ) AS geom
)
SELECT
    z.zone_id,
    ST_AsText(
        ST_Intersection(z.geom, r.geom)
    ) AS clipped_route_wkt
FROM lesson370_zones AS z
CROSS JOIN route AS r
WHERE ST_Intersects(z.geom, r.geom)
ORDER BY z.zone_id;
```

`ST_Intersection` can yield a `Point`, `LineString`, `MultiLineString`, or `GeometryCollection` depending on how shapes intersect. Never assume the clipped output is always a single `LineString`.

### 22.3. ST_Crosses, ST_Touches, and ST_Intersects

- `ST_Intersects` simply checks for any shared point.
- `ST_Touches` requires boundary contact with no interior overlap.
- `ST_Crosses` captures crossing between compatible dimensions where interiors overlap without full containment.
- If a line lies completely inside a polygon, `ST_Intersects` is `TRUE` while `ST_Crosses` is `FALSE`.

Everyday English words like "crosses" or "cuts" do not always match `ST_Crosses` strictly—verify the exact topological definition you need.

## 23. Advanced Spatial Extension Families

Spatial databases extend beyond points and polygons.

### 23.1. PostGIS geometry/geography

Best suited for:

- Nearest-point queries.
- Service coverage zones.
- Intersections and containment.
- Distance, area, and length measurements.
- Spatial indexing and SRID transformation.
- Vector data manipulation and export.

This is the primary extension focus of this lesson.

### 23.2. PostGIS Raster

**Raster** models gridded data—elevation, temperature, rainfall, or imagery layers.

Some PostGIS distributions package raster support separately as `postgis_raster`, offering functions such as `ST_Value` and `ST_SummaryStats`.

Do not apply vector Point/Polygon logic directly to rasters; rasters introduce pixel resolution, georeferencing, bands, `NODATA` values, and resampling rules.

### 23.3. PostGIS Topology

Topological modeling tracks shared nodes, edges, faces, and shared-boundary constraints for cadastral maps and utility networks.

The `postgis_topology` extension serves a fundamentally different purpose than pairwise `ST_Intersects` checks.

### 23.4. pgRouting

**pgRouting** adds graph algorithms for network routing—such as shortest paths across weighted vertices and edges.

It does not magically turn arbitrary `LineString` shapes into drivable routes. You must supply true network topology:

- Properly noded vertices and connected edges.
- One-way vs. two-way traversal rules.
- Length, travel-time, or cost weights.
- Snapped origin/destination endpoints on the graph.

### 23.5. Spatial Grids and Hierarchical Indexes

Ecosystems often integrate H3, geohash, or spatial grid codes for binning and partitioning, though keep in mind:

- Grid cells do not replace exact geometries in every scenario.
- Cell boundaries introduce quantization error.
- Resolution level trade-offs must be understood.
- Exact spatial predicates are often still needed after cell-level candidate filtering.

Never confuse **vector embeddings** (used for semantic similarity search) with geographic vector geometries: both use the word "vector," yet their math and semantics are unrelated.

## 24. MySQL Spatial: Shared Concepts, Different SRID and Function Details

MySQL 8.x supports spatial types such as `POINT`, `LINESTRING`, `POLYGON`, and `ST_*` functions. Never assume identical behavior to PostGIS.

### 24.1. Creating a Point Table with an SRID

MySQL 8.x example:

```sql
CREATE TABLE lesson370_mysql_places (
    place_id INT PRIMARY KEY,
    place_name VARCHAR(100) NOT NULL,
    location POINT NOT NULL SRID 4326,
    SPATIAL INDEX location_spidx (location)
) ENGINE = InnoDB;
```

Spatial index support and SRID constraints depend on engine version and column declarations. In MySQL 8.0+, declaring the SRID explicitly on spatial columns is critical for optimizer index usage on geographic coordinate systems.

### 24.2. Axis Order When Parsing WKT

MySQL enforces **SRS-defined axis order** rules. To supply longitude-before-latitude explicitly:

```sql
INSERT INTO lesson370_mysql_places (
    place_id,
    place_name,
    location
)
VALUES (
    1,
    'Point A',
    ST_GeomFromText(
        'POINT(106.7009 10.7769)',
        4326,
        'axis-order=long-lat'
    )
);
```

MySQL's third option `'axis-order=long-lat'` avoids axis-order surprises under EPSG:4326 (whose formal axis order is lat/lon). **Never pass this third option to PostgreSQL `ST_GeomFromText`.**

### 24.3. Spherical Distance

MySQL provides functions such as `ST_Distance_Sphere` for spherical surface distance:

```sql
SELECT
    place_id,
    ST_Distance_Sphere(
        location,
        ST_GeomFromText(
            'POINT(106.7020 10.7770)',
            4326,
            'axis-order=long-lat'
        )
    ) AS distance_meters
FROM lesson370_mysql_places;
```

Always check **geometry types, SRIDs, Earth model, and version behavior**. Never expect MySQL `ST_Distance_Sphere` and PostGIS `ST_Distance(geography)` to match to the sub-meter: spherical vs. spheroidal models differ.

### 24.4. Topology Predicates and Spatial Indexes

MySQL provides predicates like `ST_Intersects` and `ST_Contains` alongside `MBR*` bounding-box functions.

**MBR** (*Minimum Bounding Rectangle*) tests bounding rectangles only. Never substitute `MBRContains` for `ST_Contains` when exact containment on irregular polygons is required.

### 24.5. Do Not Assume PostGIS Syntax Exists in MySQL

PostGIS's:

```sql
geom::geography
```

cast is PostgreSQL syntax, **not valid MySQL**. Nor does MySQL offer a direct drop-in `ST_DWithin` with identical signature, units, and index rewrite rules.

Porting spatial queries requires verifying capabilities, Earth models, and index optimization in MySQL rather than swapping table names.

## 25. SQL Server: Built-In geometry and geography Types

SQL Server includes two native spatial types:

- `geometry`: planar spatial coordinates.
- `geography`: round-earth geographic coordinates.

These are native SQL Server types, **not a PostGIS extension**.

### 25.1. Creating geography Points Using Latitude, Longitude

In T-SQL:

```sql
DECLARE @origin geography =
    geography::Point(10.7769, 106.7009, 4326);

DECLARE @place geography =
    geography::Point(10.7770, 106.7020, 4326);

SELECT @origin.STDistance(@place) AS distance_meters;
```

**Critical trap:** `geography::Point(latitude, longitude, SRID)` takes **latitude first, longitude second**—the **reverse of PostGIS `ST_MakePoint(longitude, latitude)`**.

### 25.2. STDistance and STIntersects

SQL Server uses object method syntax:

```sql
SELECT
    @origin.STDistance(@place) AS distance_meters,
    @origin.STIntersects(@place) AS intersects_flag;
```

Two distinct points evaluate `STIntersects` to `0` (false). Point-in-polygon tests invoke `STIntersects` (or `STContains`) on matching `geography`/`geometry` instances.

Distance units depend on the SRID and SQL Server type semantics; never attempt PostgreSQL's `geom::geography` cast.

### 25.3. SRIDs Must Match

Many SQL Server spatial methods return `NULL` when given two objects with mismatched SRIDs instead of transforming automatically.

Never misinterpret `NULL` as "zero distance" or "disjoint." Always verify matching SRIDs on both sides.

### 25.4. Spatial Indexes

SQL Server uses `CREATE SPATIAL INDEX` with specific table, primary-key, and tessellation requirements distinct from PostgreSQL:

```sql
-- Conceptual syntax; run only after satisfying SQL Server's
-- primary key, column, and spatial index prerequisites.
CREATE SPATIAL INDEX place_geo_index
ON dbo.places(geo_location);
```

Consult your SQL Server version's documentation regarding primary-key constraints, object prerequisites, and bounding-box/grid tessellation parameters.

## 26. Oracle Spatial: SDO_GEOMETRY and the SDO_* Family

Oracle Spatial relies primarily on `SDO_GEOMETRY` and the `SDO_*` operator/function family.

### 26.1. An SDO_GEOMETRY Point

Oracle SQL example:

```sql
SELECT SDO_GEOMETRY(
    2001,
    4326,
    SDO_POINT_TYPE(106.7009, 10.7769, NULL),
    NULL,
    NULL
) AS point_geom
FROM dual;
```

Here `2001` specifies a 2D Point gtype, `4326` is the SRID, and `SDO_POINT_TYPE` holds coordinates.

### 26.2. Distance Filtering

Oracle provides operators such as `SDO_WITHIN_DISTANCE`:

```sql
SELECT p.place_id
FROM lesson370_oracle_places AS p
WHERE SDO_WITHIN_DISTANCE(
    p.geom,
    SDO_GEOMETRY(
        2001, 4326,
        SDO_POINT_TYPE(106.7009, 10.7769, NULL),
        NULL, NULL
    ),
    'distance=1000 unit=M'
) = 'TRUE';
```

This is a structural example assuming `lesson370_oracle_places` has an `SDO_GEOMETRY` `geom` column properly registered with Oracle Spatial metadata and index—**not the PostGIS table from earlier sections**.

### 26.3. Spatial Relationships

Oracle also includes:

- `SDO_RELATE` with topological masks.
- `SDO_FILTER` for primary bounding-box filtering.
- `SDO_NN` for nearest-neighbor queries under Oracle semantics.
- `SDO_DISTANCE` for computing distances.
- `SDO_AREA`, `SDO_LENGTH`, and related utilities.

Conceptual filter:

```sql
WHERE SDO_RELATE(
    p.geom,
    :zone_geom,
    'mask=ANYINTERACT'
) = 'TRUE'
```

Oracle Spatial requires its own `USER_SDO_GEOM_METADATA` registration, spatial indexes, and unit strings. Never swap `ST_Intersects` for `SDO_RELATE` without verifying exact mask semantics.

## 27. SQLite and SpatiaLite

Core SQLite **lacks full GIS geometry types and SRID transformations** like PostGIS. When spatial queries are needed, deployments typically load **SpatiaLite** or another supported extension.

### 27.1. Loading Extensions Requires Authorization

Depending on environment, SQLite tools may run:

```sql
SELECT load_extension('mod_spatialite');
```

Dynamic extension loading is **not enabled everywhere by default** and carries shared-library path and security restrictions. Never enable arbitrary extension loading in untrusted contexts.

### 27.2. Geometry Columns and Metadata

In a SpatiaLite-enabled database, you create a regular table and invoke extension functions to add geometry columns and register spatial metadata.

Illustrative flow:

```sql
CREATE TABLE lesson370_sqlite_places (
    place_id INTEGER PRIMARY KEY,
    place_name TEXT NOT NULL
);

SELECT AddGeometryColumn(
    'lesson370_sqlite_places',
    'geom',
    4326,
    'POINT',
    'XY'
);
```

Initializing spatial metadata (`InitSpatialMetaData`) and `AddGeometryColumn` behavior depend on SpatiaLite version and setup. This illustrates the **deployment pattern**, not a standalone script for vanilla SQLite.

### 27.3. Querying and Indexing

SpatiaLite exposes familiar function names like `ST_Intersects`, `ST_Distance`, and `Transform`, alongside R-tree/MBR spatial index tables.

Keep in mind:

- Index setup does not resemble PostgreSQL `USING GIST`.
- Units depend on SRID and function semantics—do not blindly assume meters.
- Verify the extension is actually loaded.
- Vanilla SQLite with two plain lat/lon columns **does not have PostGIS `ST_DWithin`**.

### 27.4. Core R*Tree vs. Full GIS Are Distinct Layers

Core SQLite includes an R*Tree module for indexing multi-dimensional bounding boxes. An R*Tree accelerates **bounding-box candidate lookups**, yet provides no geodesic math, polygon-with-hole topology, or SRID reprojection on its own.

**A spatial index never replaces spatial semantics.**

## 28. Cross-DBMS Spatial SQL Comparison

| Aspect | PostgreSQL + PostGIS | MySQL Spatial | SQL Server | Oracle Spatial | SQLite + SpatiaLite |
|---|---|---|---|---|---|
| Core types | `geometry`, `geography` | `POINT`/`GEOMETRY` + SRID | `geometry`, `geography` | `SDO_GEOMETRY` | Extension-managed geometries |
| Creating WGS84 point | `ST_SetSRID(ST_MakePoint(lon,lat),4326)` | `ST_GeomFromText`, check axis order | `geography::Point(lat,lon,4326)` | `SDO_GEOMETRY(... SDO_POINT_TYPE(lon,lat,...))` | SpatiaLite geometry constructor |
| Distance | `ST_Distance` | `ST_Distance`/`ST_Distance_Sphere` per SRID | `.STDistance()` | `SDO_DISTANCE` | `ST_Distance` (if extension supports) |
| Radius filtering | `ST_DWithin` | Version-appropriate distance/MBR check | `STDistance() <= r` with engine index support | `SDO_WITHIN_DISTANCE` | Extension function & spatial index |
| Intersection check | `ST_Intersects` | `ST_Intersects` | `.STIntersects()` | `SDO_RELATE` | `ST_Intersects` |
| Spatial index | GiST and variants | `SPATIAL INDEX` | `CREATE SPATIAL INDEX` | Oracle spatial index | Extension R-tree / spatial index |
| SRID transformation | `ST_Transform` | Version/SRS-dependent functions | No direct `ST_Transform` clone | Oracle coordinate transforms | `Transform` (if extension supports) |
| Extension needed? | PostGIS | Built into MySQL | Native | Native / Oracle Spatial option | Requires SpatiaLite or equivalent |

**No complex spatial SQL query runs verbatim across every DBMS.** When migrating engines, verify **syntax, measurement units, Earth models, axis order, boundary semantics, and index behavior**.

## 29. Spatial Data vs. Full Mapping Platforms

Storing points and polygons in a database does not automatically provide:

- Map tile imagery.
- Normalized street names and postal addresses.
- Fastest driving routes.
- Real-time traffic speeds.
- Legally authoritative historical administrative boundaries.
- Elevation models, hydrology, roads, or building footprints.

Those require **external datasets or specialized models**, such as road networks, raster tiles, or geocoding services.

### 29.1. Geocoding and Reverse Geocoding

- **Geocoding:** converting an address like `"street, district, city"` into coordinates.
- **Reverse geocoding:** resolving coordinates back to an address or place name.

`ST_Contains` and `ST_Distance` **do not perform geocoding**. You need curated address reference tables or a dedicated geocoding service.

### 29.2. Versioned Administrative or Service Boundaries

If delivery zones or administrative districts change over time, a spatial join against **current** polygons will not answer `"Which zone covered this address last month?"`

You may need:

- `effective_from`, `effective_to` columns.
- Versioned polygon rows.
- Version keys and combined temporal + spatial predicates.
- Policies for historical boundary changes.

### 29.3. Location Data Can Be Sensitive

Home coordinates, workplace locations, movement histories, and device trails are sensitive personal data.

Responsible design evaluates:

- Role-based access controls.
- Minimum coordinate precision actually needed.
- Data retention limits.
- Strict purpose limitation.
- Obfuscation or aggregation in public reports.

Never expose raw coordinates as GeoJSON to every caller by default.

## 30. Performance and Large Spatial Datasets

### 30.1. Spatial Indexes Do Not Guarantee Fast Queries

Even with a GiST index, the planner may choose `Seq Scan` when:

- The table is tiny.
- The predicate matches a large fraction of rows.
- The query form prevents index use.
- Expressions apply casts or `ST_Transform` not matching the index expression.
- Table statistics are stale.
- Polygons are huge or have enormous bounding boxes covering almost all points.

Always inspect `EXPLAIN (ANALYZE, BUFFERS)` on realistic workloads.

### 30.2. Oversized Polygon Bounding Boxes Degrade Selectivity

A large C-shaped polygon or polygon with a giant hole can have a bounding box enclosing many points **outside the actual shape**. The index retrieves huge candidate sets only to discard most of them during exact topology checks.

Splitting massive geometries with `ST_Subdivide`, refining data design, or adjusting query structure helps—just preserve original entity keys to avoid double-counting.

### 30.3. Geometry Validity Affects Operations

Invalid polygons can cause `ST_Intersection`, `ST_Union`, or topological predicates to error out or behave unexpectedly. Validate geometries at ingestion and define clear repair/quarantine rules.

### 30.4. Per-Row ST_Transform Costs CPU

```sql
WHERE ST_DWithin(
    ST_Transform(p.geom, 32648),
    reference_utm,
    1000
)
```

evaluated across millions of rows **without a matching expression index** burns significant CPU.

Options include:

- Storing geometry in the primary query SRID.
- Creating an expression index on `ST_Transform(geom,target_srid)`.
- Persisting a secondary projected geometry column if workload justifies keeping both in sync.
- Using `geography` with an appropriate index for distance queries.

Never duplicate spatial columns just because it "feels faster" without benchmarking read gains against update overhead.

### 30.5. Keep Spatial JOIN Grain Explicit

One zone covers many points, and overlapping zones mean one point can belong to many zones—creating an **M:N** relationship. Summing order revenue by zone can count the same point multiple times.

If reporting **per-zone membership exposure**, counting overlaps may be intentional. If reporting **system-wide total revenue**, assign each entity to one zone or deduplicate explicitly.

### 30.6. Huge GeoJSON Payloads Are Separate from SQL Indexing

A query returning thousands of polygons totaling millions of vertices bottlenecks on:

- JSON serialization CPU.
- Network bandwidth.
- Client memory.
- Map rendering frame rates.

Solve that with viewport clipping, zoom-dependent simplification, pagination, or vector tiles per architecture.

## 31. Common Pitfalls

### Pitfall 1. Swapping Longitude and Latitude

PostGIS `ST_MakePoint(x,y)` normally expects `lon,lat` for WGS84. SQL Server `geography::Point(lat,lon,srid)` expects **lat,lon**. No single parameter order applies universally.

### Pitfall 2. Treating ST_Distance on geometry 4326 as Meters

False. Measurements on `geometry(...,4326)` are in **degrees**. Use `geography` or an appropriate metric projection.

### Pitfall 3. Using ST_SetSRID to Reproject Coordinates

False. `ST_SetSRID` only updates the metadata tag. `ST_Transform` recalculates coordinates.

### Pitfall 4. Comparing Different SRIDs Directly

Unsafe. Identify the true source CRS and transform properly—never overwrite SRID metadata just to "silence the error."

### Pitfall 5. Treating Bounding-Box Overlap as Point-in-Polygon

Bounding boxes include space outside concave polygons or inside holes. Use exact topological predicates when business rules require accuracy.

### Pitfall 6. Assuming ST_Contains Includes Boundary Points

For a Point on a Polygon boundary, `ST_Contains(Polygon,Point)` returns `FALSE` by standard definition. Use `ST_Covers` when boundary points count as inside.

### Pitfall 7. Assuming ST_Intersects Means Interior Overlap

False. Geometries that only touch along an edge still intersect.

### Pitfall 8. Assuming SUM/COUNT After Spatial JOIN Counts Unique Entities

False. Overlapping zones create multiple memberships per point. Define the grain and deduplicate explicitly.

### Pitfall 9. Reading Radius 1000 on geometry 4326 ST_DWithin as 1 km

False. On `geometry` 4326, `1000` means 1,000 **degrees**.

### Pitfall 10. Assuming ST_Buffer(geom,500) Always Means 500 m

Only when `geom` uses a meter-based projection. On `geometry` 4326, `500` means 500 degrees.

### Pitfall 11. Assuming ST_Distance in WHERE Matches ST_DWithin Optimization

False. `ST_DWithin` integrates spatial index bounding checks, whereas `ST_Distance <= r` often forces brute-force distance evaluation.

### Pitfall 12. Assuming a geometry Index Serves geography Casts

False. An expression index on `(geom::geography)` and a plain index on `(geom)` are distinct structures.

### Pitfall 13. Thinking Seq Scan on a 7-Row Table Means Broken GiST

False. Sequential scan is cheaper on tiny tables. Interpret `EXPLAIN` in light of data scale.

### Pitfall 14. Assuming geography KNN Always Matches Spheroid ST_Distance

Not strictly. `<->` uses spherical distance in supported PostGIS KNN plans, whereas `ST_Distance(geography)` defaults to spheroidal math.

### Pitfall 15. Confusing Straight-Line Proximity with Fastest Delivery

False. Road topology, turn restrictions, and speeds determine travel routes; use proper routing.

### Pitfall 16. Assuming Syntactically Valid WKT Means Topologically Valid Polygon

False. A self-intersecting bow-tie polygon parses fine yet fails `ST_IsValid`.

### Pitfall 17. Expecting ST_MakeValid to Always Return Polygon

Not guaranteed. It may output `MultiPolygon` or `GeometryCollection`; inspect types before storing into constrained columns.

### Pitfall 18. Expecting ST_Centroid to Always Lie Inside a Polygon

False. Concave shapes or polygons with holes can place the centroid outside; consider `ST_PointOnSurface`.

### Pitfall 19. Treating ST_Collect as ST_Union

False. `ST_Collect` merely groups geometries; `ST_Union` performs topological union and dissolves overlaps.

### Pitfall 20. Expecting MySQL WKT Axis Order to Match PostGIS Always

Do not assume. Verify geographic SRS axis order and MySQL `axis-order` options.

### Pitfall 21. Using PostgreSQL ::geography Cast in SQL Server

False. SQL Server uses `geography::Point` and `.STDistance()` methods; syntax is not directly portable.

### Pitfall 22. Assuming Core SQLite Ships Full PostGIS Functions

False. You need SpatiaLite or an equivalent enabled GIS extension.

### Pitfall 23. Expecting Bare R-Tree Indexes to Compute Polygon Topology

R-trees accelerate bounding-box candidate lookups; they do not perform geodesic math or exact topology tests.

### Pitfall 24. Assuming Every Pipeline's GeoJSON Has Identical SRID and Axis Order

Verify format, source CRS, and coordinate conventions; incoming geometries may require `ST_Transform`.

### Pitfall 25. Assuming ST_Distance Includes Z Elevation on 3D Points

Not by default. Standard `ST_Distance` is 2D; use 3D-aware functions with consistent units across X/Y/Z.

### Pitfall 26. Assuming Spatial JOIN with Zones Is Always 1:N

False. Overlapping zones turn point-zone membership into an M:N relationship that multiplies rows and totals.

### Pitfall 27. Re-Tagging SRIDs Without Auditing Source Coordinates

Relabeling SRIDs blindly after an ETL CRS mix-up silently corrupts the entire spatial dataset.

### Pitfall 28. Ignoring Location Privacy

Precise coordinates reveal sensitive personal movements and home/work sites. Enforce permissions and truncate/obfuscate precision when sharing.

## 32. Practice Exercises with Solutions

Exercises use `lesson370_places` and `lesson370_zones` in PostgreSQL + PostGIS unless another DBMS is named. Row counts reflect the practice dataset; timings, costs, and plans depend on your environment.

### Exercise 1. Constructing a WGS84 Point

**Task:** create a Point at longitude `106.7009`, latitude `10.7769`, SRID `4326`.

**Solution:**

```sql
SELECT ST_SetSRID(
    ST_MakePoint(106.7009, 10.7769),
    4326
);
```

`ST_MakePoint` takes **X=lon, Y=lat** in this PostGIS convention.

### Exercise 2. Inspecting the SRID of a Column

**Solution:**

```sql
SELECT
    place_id,
    ST_SRID(geom) AS srid
FROM lesson370_places
ORDER BY place_id;
```

All rows have SRID `4326` as constrained by the column definition.

### Exercise 3. Does ST_SetSRID Convert to Meters?

**Question:** Does `ST_SetSRID(geom_4326,32648)` convert lon/lat degrees to meters?

**Solution:** **No.** It only changes the SRID tag. Use `ST_Transform(geom_4326,32648)` when reprojecting from true `4326` coordinates.

### Exercise 4. Measuring Distance in Meters

```sql
SELECT
    ST_Distance(
        a.geom::geography,
        b.geom::geography
    ) AS distance_meters
FROM lesson370_places AS a
JOIN lesson370_places AS b
  ON a.place_id = 1
 AND b.place_id = 5;
```

**Solution:** the result is in geographic **meters**, not degrees; PostGIS calculates the exact spheroidal value.

### Exercise 5. Finding Places Within 1 km

**Solution:**

```sql
SELECT place_id
FROM lesson370_places
WHERE ST_DWithin(
    geom::geography,
    ST_SetSRID(
        ST_MakePoint(106.7009, 10.7769),
        4326
    )::geography,
    1000
)
ORDER BY place_id;
```

Result: **1, 5, 6, 7**.

### Exercise 6. Why Prefer ST_DWithin Over ST_Distance <= 1000?

**Solution:** `ST_DWithin` directly expresses radius filtering and leverages spatial indexes via bounding checks, whereas `ST_Distance <= 1000` can force evaluating distance across all rows.

### Exercise 7. Indexing the geography Cast

**Solution:**

```sql
CREATE INDEX lesson370_places_geog_gix
ON lesson370_places
USING GIST ((geom::geography));
```

Skip re-creating if this index name was already created earlier. Tiny tables may still use `Seq Scan`.

### Exercise 8. Breakdown by Place Type

```sql
SELECT
    place_type,
    COUNT(*) AS n
FROM lesson370_places
GROUP BY place_type
ORDER BY place_type;
```

**Solution:** `cafe=2`, `store=2`, `bookstore=1`, `stop=1`, `marker=1`.

### Exercise 9. Which Points Are Strictly Inside Zone 10's Interior?

```sql
SELECT p.place_id
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Contains(z.geom, p.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

**Solution:** **1, 5, 7**. Point 6 on the boundary is excluded.

### Exercise 10. Including Boundary Points

**Solution:**

```sql
SELECT p.place_id
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Covers(z.geom, p.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

Result: **1, 5, 6, 7**.

### Exercise 11. Finding Only Boundary-Touching Points

```sql
SELECT p.place_id
FROM lesson370_places AS p
JOIN lesson370_zones AS z
  ON ST_Touches(z.geom, p.geom)
WHERE z.zone_id = 10
ORDER BY p.place_id;
```

**Solution:** **6**.

### Exercise 12. Counting Memberships per Zone

```sql
SELECT
    z.zone_id,
    COUNT(p.place_id) AS total
FROM lesson370_zones AS z
LEFT JOIN lesson370_places AS p
  ON ST_Covers(z.geom, p.geom)
GROUP BY z.zone_id
ORDER BY z.zone_id;
```

**Solution:** zone 10 has **4**, zone 20 has **3** memberships.

### Exercise 13. Why Do Zone Counts Sum to 7 While Only 6 Unique Places Lie in Zones?

**Solution:** place 7 lies inside **both zones**. Per-zone counts measure point-zone memberships rather than distinct entities.

### Exercise 14. Counting Places Inside At Least One Zone

```sql
SELECT COUNT(*) AS unique_places
FROM lesson370_places AS p
WHERE EXISTS (
    SELECT 1
    FROM lesson370_zones AS z
    WHERE ST_Covers(z.geom, p.geom)
);
```

**Solution:** **6**, because ID 3 is outside and ID 7 is counted only once.

### Exercise 15. Assigning One Zone by Priority

**Solution:** use `LEFT JOIN LATERAL` with `ORDER BY z.priority, z.zone_id LIMIT 1` as in section 15.4. For place 7, the selected zone is **10**.

### Exercise 16. What Unit Does ST_Area on geometry 4326 Return?

**Solution:** planar coordinate units—here **square degrees**, not m².

### Exercise 17. Computing Zone Area in km²

```sql
SELECT
    zone_id,
    ST_Area(geom::geography) / 1000000.0
        AS area_km2
FROM lesson370_zones
ORDER BY zone_id;
```

**Solution:** `ST_Area(geography)` returns m², and dividing by `1,000,000` yields km².

### Exercise 18. 500 m Buffer

**Solution:**

```sql
SELECT ST_Buffer(
    geom::geography,
    500
)
FROM lesson370_places
WHERE place_id = 1;
```

Do not call `ST_Buffer(geom,500)` directly on `geometry` 4326 when `500` means meters.

### Exercise 19. How Do ST_Collect and ST_Union Differ?

**Solution:** `ST_Collect` bundles geometries together preserving overlaps; `ST_Union` performs topological union, dissolving overlaps into a unified region.

### Exercise 20. Finding Centroids vs. Interior Surface Points

```sql
SELECT
    zone_id,
    ST_AsText(ST_Centroid(geom)),
    ST_AsText(ST_PointOnSurface(geom))
FROM lesson370_zones;
```

**Solution:** for rectangles both typically lie inside; for complex concave/holed polygons, centroids can fall outside, whereas `ST_PointOnSurface` guarantees a point on the polygon's surface.

### Exercise 21. Is a Self-Intersecting Polygon Valid?

```sql
SELECT ST_IsValid(
    ST_GeomFromText(
        'POLYGON((0 0, 2 2, 0 2, 2 0, 0 0))',
        4326
    )
);
```

**Solution:** **FALSE** for the self-intersecting bow-tie. Use `ST_IsValidReason` to inspect why.

### Exercise 22. Does ST_MakeValid Always Return a Polygon?

**Solution:** **No.** It can return a `MultiPolygon` or `GeometryCollection`. Check `ST_GeometryType` before inserting back into a type-constrained column.

### Exercise 23. geography KNN vs. Spheroid Distance

**Question:** Does `ORDER BY geom::geography <-> ref_geog` always match `ORDER BY ST_Distance(geom::geography,ref_geog)`?

**Solution:** Not strictly guaranteed: `geography` KNN uses spherical distance in supported plans, whereas `ST_Distance(geography)` defaults to spheroidal calculation.

### Exercise 24. SQL Server Creating a geography Point

**Solution:**

```sql
SELECT geography::Point(
    10.7769,
    106.7009,
    4326
).STAsText() AS wkt;
```

The constructor takes **latitude first, longitude second**.

### Exercise 25. Does MySQL Support ::geography Casts Like PostgreSQL?

**Solution:** no. `::geography` is PostgreSQL/PostGIS syntax and invalid in MySQL. Use MySQL-appropriate spatial functions while verifying axis order and SRIDs.

### Exercise 26. Does Core SQLite Support PostGIS ST_DWithin Out of the Box?

**Solution:** no. Core SQLite lacks this GIS function; you need an installed and enabled extension like SpatiaLite.

### Exercise 27. Can Bounding Boxes Replace ST_Intersects?

**Solution:** not when exact topology is needed. Bounding boxes produce **false positives**, especially on concave or holed polygons.

### Exercise 28. Which Query Needs pgRouting?

**Question:** Can `"5 nearest stores straight-line"` and `"fastest driving route from warehouse to customer"` both rely solely on `ST_Distance`?

**Solution:** no. Road routing requires a street-network graph and routing algorithms such as pgRouting or a dedicated routing service.

### Exercise 29. Why Might an Expression Index Be Ignored?

**Solution:** the query expression may not match the indexed expression, the table may be too small, the predicate may lack selectivity, or planner stats favor a `Seq Scan`. Inspect `EXPLAIN` and statistics.

### Exercise 30. Matching Requirements to Functions

| Requirement | Suggestion |
|---|---|
| Parse WKT | `ST_GeomFromText` |
| Attach known SRID without moving points | `ST_SetSRID` |
| Reproject to another CRS | `ST_Transform` |
| Measure geographic meters | `ST_Distance(geography,geography)` |
| Radius filtering | `ST_DWithin` |
| Test intersection | `ST_Intersects` |
| Include boundary points | `ST_Covers` |
| Require strict polygon interior | `ST_Contains(Polygon,Point)` |
| Geographic area | `ST_Area(geography)` |
| Validate polygon topology | `ST_IsValid`/`ST_IsValidReason` |
| Export for web map | `ST_AsGeoJSON` |
| Dissolve multiple zones | `ST_Union` |

**Solution:** matches the suggestion column; always verify **units, SRIDs, and DBMS signatures** before production use.

## 33. Workflow for Solving a Real-World Spatial Requirement

Suppose a team must build an API:

> "Given a customer coordinate and a maximum 2 km radius, return eligible service locations within authorized zones, sorted by distance without duplicate entries."

A structured design workflow:

1. **Clarify radius semantics:** straight-line meters or road travel time?
2. **Confirm source CRS:** does the client send WGS84 lon/lat or another system?
3. **Store explicitly typed SRID columns:** e.g. PostGIS `geometry(Point,4326)`.
4. **Enforce coordinate order:** `ST_MakePoint(longitude,latitude)`.
5. **Select distance predicate:** `ST_DWithin(geom::geography,ref::geography,2000)` for geographic meter radius.
6. **Index matching expression:** GiST on `(geom::geography)` where workload benefits.
7. **Apply zone filter:** `ST_Covers(zone.geom,place.geom)` if boundaries qualify.
8. **Handle overlapping zones:** use `EXISTS` to avoid row multiplication, or apply deterministic priority assignment.
9. **Choose sort order:** `ST_Distance` for exact spheroidal sorting; weigh KNN indexes and spherical approximation carefully.
10. **Cap results safely:** pagination/limits that preserve filter semantics.
11. **Measure plans:** run `EXPLAIN (ANALYZE,BUFFERS)` on representative data volume.
12. **Test boundary cases:** wrong SRID, swapped lon/lat, boundary hits, empty matches, invalid polygons, overlapping zones.
13. **Protect location privacy:** API permissions, log sanitization, and minimum exposed precision.
14. **Handle boundary versioning:** when zones evolve, historical results may no longer match current polygons.

### 33.1. Sample Query Combining Radius and Zone Membership

Finding places within **1 km** of the origin that lie inside **at least one zone**, without duplicate rows:

```sql
WITH origin AS (
    SELECT
        ST_SetSRID(
            ST_MakePoint(106.7009, 10.7769),
            4326
        )::geography AS geog
)
SELECT
    p.place_id,
    p.place_name,
    ROUND(
        ST_Distance(
            p.geom::geography,
            o.geog
        )::numeric,
        1
    ) AS distance_meters
FROM lesson370_places AS p
CROSS JOIN origin AS o
WHERE ST_DWithin(
    p.geom::geography,
    o.geog,
    1000
)
  AND EXISTS (
      SELECT 1
      FROM lesson370_zones AS z
      WHERE ST_Covers(z.geom, p.geom)
  )
ORDER BY distance_meters, p.place_id;
```

In our sample data, places **1, 5, 6, and 7** are within 1 km and covered by at least one zone; each appears **once** because `EXISTS` prevents row multiplication.

### 33.2. What If We Replace EXISTS with a Direct JOIN?

A direct join against all matching zones duplicates place 7 into **two rows** because it falls inside two polygons. That is correct if you want one row **per place-zone membership**, but wrong if the API contract promises **one unique row per place**.

## 34. Summary Reference Sheet

| Topic | Key Takeaway |
|---|---|
| Spatial types | `Point`, `LineString`, `Polygon`, plus `Multi*` / `GeometryCollection` |
| WKT | Text representation of geometry; standard WKT omits SRID |
| GeoJSON | Web map interchange format; verify CRS and `[lon, lat]` order |
| EPSG:4326 | Lon/lat in degrees under typical PostGIS convention |
| EPSG:32648 | Meter-based UTM Zone 48N projection for applicable region |
| `ST_SetSRID` | Attaches SRID label; **does not** reproject coordinates |
| `ST_Transform` | Reprojects coordinates to target SRID |
| `geometry` | Operations in declared CRS coordinates |
| `geography` | Round-earth measurements typically in meters |
| `ST_Distance` | Returns distance; **units depend on type/SRID** |
| `ST_DWithin` | Radius filter capable of utilizing spatial indexes |
| `ST_Contains` | Point must lie in interior for `Polygon-Point` |
| `ST_Covers` | Includes points on boundaries |
| `ST_Intersects` | Any shared point, including boundary touch |
| `ST_Touches` | Boundary-only topological contact |
| `ST_Buffer` | Generates buffer polygon using geometry/geography units |
| `ST_Area` | Area; always verify units (deg² vs. m²) |
| `ST_Collect` | Groups geometries without topological dissolve |
| `ST_Union` | Topologically dissolves overlapping shapes |
| `ST_IsValid` | Checks topological validity |
| `ST_MakeValid` | Repairs invalid geometries; may alter geometry type |
| `ST_Centroid` | Geometric center; can fall outside concave polygons |
| `ST_PointOnSurface` | Point guaranteed to lie on geometry surface |
| GiST index | Primary spatial index in PostgreSQL/PostGIS |
| Bounding box `&&` | Candidate overlap check; not topologically exact |
| KNN `<->` | Nearest-neighbor index operator; verify distance model |
| Spatial JOIN | Joins on location predicates; overlapping zones multiply rows |
| MySQL | Spatial types, MBR, verify `axis-order` |
| SQL Server | `geography::Point(lat,lon,srid)` |
| Oracle | `SDO_GEOMETRY` and `SDO_*` operators |
| SQLite | SpatiaLite required for advanced spatial SQL |
| pgRouting | Street-network routing, not plain `ST_Distance` |
| Privacy | Exact coordinates can be sensitive personal data |

## 35. Conclusion

Spatial data expands SQL from **filtering attribute columns** to answering questions about **distances, containment, territories, and networks**. Those capabilities come from specialized database types and GIS extensions.

To write accurate spatial queries, keep four layers clear:

1. **Geometry:** points, lines, polygons, topological validity, and boundary semantics.
2. **Coordinate Systems:** SRIDs and coordinate order; `ST_SetSRID` is never `ST_Transform`.
3. **Operations:** meters vs. degrees, interior-only vs. boundary-inclusive predicates, bounding boxes vs. exact geometry.
4. **Performance & Application Concerns:** spatial indexes, KNN behavior, join multiplicity, exchange formats, and location privacy.

**PostGIS** illustrates SQL spatial extensions cleanly via `ST_*` functions and GiST indexes. Yet whenever moving to **MySQL Spatial, SQL Server `geography`, Oracle Spatial, or SQLite/SpatiaLite**, verify **syntax, units, axis order, SRID handling, and index support** rather than assuming identical behavior across engines.

A "find stores within 1 km" query is only truly correct when you can answer: **what CRS do the coordinates use, which Earth model measures 1 km, how are boundary points treated, is the query properly indexed, and are overlapping zones avoiding duplicate counts?**

## References

- [PostGIS — Introduction / Reference](https://postgis.net/docs/): `geometry`/`geography` types and spatial functions.
- [PostGIS — ST_SetSRID](https://postgis.net/docs/ST_SetSRID.html): tagging SRID metadata without reprojecting coordinates.
- [PostGIS — ST_Transform](https://postgis.net/docs/ST_Transform.html): transforming coordinate reference systems.
- [PostGIS — ST_Distance](https://postgis.net/docs/ST_Distance.html): measuring distance on `geometry`/`geography`.
- [PostGIS — ST_DWithin](https://postgis.net/docs/ST_DWithin.html): radius filtering and index acceleration.
- [PostGIS — ST_Contains](https://postgis.net/docs/ST_Contains.html): containment predicate.
- [PostGIS — ST_Covers](https://postgis.net/docs/ST_Covers.html): boundary-inclusive covering predicate.
- [PostGIS — ST_Intersects](https://postgis.net/docs/ST_Intersects.html): intersection predicate.
- [PostGIS — ST_Buffer](https://postgis.net/docs/ST_Buffer.html): buffering and units.
- [PostGIS — ST_AsGeoJSON](https://postgis.net/docs/ST_AsGeoJSON.html): exporting GeoJSON.
- [PostGIS — Spatial Indexes](https://postgis.net/docs/using_postgis_dbmanagement.html#build-indexes): building and using spatial indexes.
- [PostgreSQL — GiST Indexes](https://www.postgresql.org/docs/current/gist.html): GiST index architecture.
- [MySQL — Spatial Data Types](https://dev.mysql.com/doc/refman/8.4/en/spatial-types.html): geometry types and SRIDs.
- [MySQL — Spatial Function Reference](https://dev.mysql.com/doc/refman/8.4/en/spatial-function-reference.html): spatial function reference.
- [Microsoft Learn — Spatial Data (SQL Server)](https://learn.microsoft.com/en-us/sql/relational-databases/spatial/spatial-data-sql-server): `geometry`, `geography`, methods, and indexes.
- [Oracle Database — Spatial and Graph](https://docs.oracle.com/en/database/oracle/oracle-database/19/spatl/): `SDO_GEOMETRY` types and spatial queries.
- [SpatiaLite](https://www.gaia-gis.it/fossil/libspatialite/index): GIS extension for SQLite.
- [SQLite — R*Tree Module](https://www.sqlite.org/rtree.html): bounding-box indexing.
- [pgRouting](https://pgrouting.org/): road-network routing over spatial databases.
