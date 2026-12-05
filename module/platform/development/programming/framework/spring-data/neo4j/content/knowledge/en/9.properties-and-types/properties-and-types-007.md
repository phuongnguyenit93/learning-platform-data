# Point, Coordinate Systems, and Spatial Data

Neo4j supports the `POINT` data type to store locations and coordinates directly on nodes or relationships. This data type allows applications to represent places, devices, warehouses, delivery routes, or objects positioned in space. Cypher provides functions to create points, compute distances, and check whether a point falls within a bounding area.

When using Spring Data Neo4j (SDN), an application can write and query spatial data using Cypher in repositories or `Neo4jClient`. For accurate results, you must choose the right coordinate system, understand longitude/latitude order, and ensure points being compared belong to the same coordinate system.

## 1. Point as a Spatial Data Type

A point holds coordinates within a Coordinate Reference System (CRS). Neo4j supports Cartesian and WGS-84 coordinate systems, in two-dimensional or three-dimensional form.

- **Cartesian:** represents planar coordinates such as `x`, `y`, and optionally `z`. Commonly used for floor plans, indoor maps, coordinate grids, or local spatial models.
- **WGS-84:** represents geographic positions using `longitude` and `latitude`; the three-dimensional form adds `height`. Commonly used for GPS, maps, and location services on Earth.

Example creating a place node with geographic coordinates:

```cypher
CREATE (p:Place {
    placeId: 'PL-001',
    name: 'Central Station',
    location: point({longitude: 105.8412, latitude: 21.0245})
})
RETURN p;
```

The `location` property is a point value. It is not a map containing two separate properties; Cypher and the Neo4j Driver recognize it as spatial data, enabling spatial functions and point indexes.

A point can also be stored on a relationship if the location belongs to the link itself, such as the location of a device reading along a route. Place the point on a node or relationship according to the data's meaning in the business domain.

## 2. Cartesian and WGS-84

Neo4j identifies points through CRS and SRID (Spatial Reference Identifier). Common coordinate systems:

| Coordinate System | Dimensions | SRID | Components |
|---|---:|---:|---|
| Cartesian 2D | 2 | `7203` | `x`, `y` |
| Cartesian 3D | 3 | `9157` | `x`, `y`, `z` |
| WGS-84 2D | 2 | `4326` | `longitude`, `latitude` |
| WGS-84 3D | 3 | `4979` | `longitude`, `latitude`, `height` |

For WGS-84 geographic coordinates, remember the field order: **longitude first, latitude second**. Longitude typically ranges from -180 to 180 degrees; latitude ranges from -90 to 90 degrees.

```cypher
// WGS-84 2D
RETURN point({longitude: 105.8412, latitude: 21.0245}) AS location;

// Cartesian 2D
RETURN point({x: 12.5, y: 8.25}) AS position;

// Cartesian 3D
RETURN point({x: 12.5, y: 8.25, z: 3.0}) AS position3d;

// WGS-84 3D, height in meters
RETURN point({longitude: 105.8412, latitude: 21.0245, height: 12.0}) AS gps;
```

Neo4j can infer the CRS from the supplied fields. You can pass `crs` or `srid` explicitly when coordinate system control is needed. Do not mix `x/y` with `longitude/latitude` in the same point.

Cartesian uses application-defined units, such as meters on a warehouse floor plan. WGS-84 uses angular coordinates; geographic distance is calculated in meters. For GPS data, do not treat longitude and latitude as two Cartesian axes and compute Euclidean distance in degrees.

## 3. Reading Information from a Point

Cypher provides the `point()` function to create points and allows accessing coordinate components from a stored point:

```cypher
MATCH (p:Place {placeId: 'PL-001'})
RETURN p.location AS location,
       p.location.longitude AS longitude,
       p.location.latitude AS latitude,
       point.srid(p.location) AS srid;
```

`point.srid()` returns the SRID of the point. Checking the SRID is useful when data arrives from multiple sources or when an application stores both geographic locations and floor-plan coordinates.

You can check whether a point exists before accessing coordinate components:

```cypher
MATCH (p:Place)
WHERE p.location IS NOT NULL
RETURN p.placeId, p.location.latitude, p.location.longitude;
```

If a node lacks the `location` property, the `IS NOT NULL` condition excludes that node from results. When receiving data from devices or external APIs, validate coordinate values and CRS before writing to the graph.

## 4. Calculating Distance Between Two Points

The `point.distance(point1, point2)` function computes the distance between two points compatible in CRS and dimensions.

For WGS-84, the resulting distance is in meters. For Cartesian, the result is in the coordinate unit used by the application.

```cypher
WITH point({longitude: 105.8412, latitude: 21.0245}) AS station,
     point({longitude: 105.8542, latitude: 21.0285}) AS warehouse
RETURN point.distance(station, warehouse) AS distanceMeters;
```

When working with GPS, ensure both points are created in WGS-84. If one point is Cartesian and the other is WGS-84, the measurement cannot be interpreted as a valid geographic distance. Normalize data to the same CRS before comparing.

### Finding Places Near a Coordinate

A common use case is finding places within a certain radius around a user's location:

```cypher
WITH point({longitude: $longitude, latitude: $latitude}) AS origin
MATCH (p:Place)
WHERE p.location IS NOT NULL
WITH p, point.distance(p.location, origin) AS distanceMeters
WHERE distanceMeters <= $radiusMeters
RETURN p.placeId AS placeId,
       p.name AS name,
       distanceMeters
ORDER BY distanceMeters;
```

The query receives longitude, latitude, and radius via parameters. The condition `distanceMeters <= $radiusMeters` retains places within the radius, while `ORDER BY` sorts the closest places first.

Do not concatenate input data directly into Cypher strings. Using parameters makes queries safer, reusable, and lets the driver send proper data types.

## 5. Finding Points Within a Bounding Area

If the use case requires finding points inside a bounding rectangle, you can use `point.withinBBox(point, lowerLeft, upperRight)`. The two boundary points define the lower-left and upper-right corners of the bounding box; all points must share the same CRS.

Example with WGS-84:

```cypher
WITH point({longitude: 105.80, latitude: 20.99}) AS lowerLeft,
     point({longitude: 105.90, latitude: 21.08}) AS upperRight
MATCH (p:Place)
WHERE p.location IS NOT NULL
  AND point.withinBBox(p.location, lowerLeft, upperRight)
RETURN p.placeId, p.name, p.location;
```

A bounding box is useful for preliminary filtering of places within a map viewport. It represents a rectangular region in the CRS; it is not equivalent to a circular radius. If business logic requires a radius around a center, use `point.distance()`.

For geographic regions crossing the 180-degree meridian, handle defining the two bounding-box corners separately so you do not accidentally create an inverted huge area. For Cartesian data, the bounding box follows the `x/y` axes of that coordinate system.

## 6. Saving and Updating Points with Spring Data Neo4j

SDN supports executing custom Cypher via `@Query`. When writing coordinates, you can pass coordinate components as parameters and construct the point in Cypher:

```java
public interface NearbyPlaceView {
    String getPlaceId();
    String getName();
    Double getDistanceMeters();
}
```

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PlaceRepository extends Neo4jRepository<Place, String> {

    @Query("""
        MATCH (p:Place {placeId: $placeId})
        SET p.location = point({
            longitude: $longitude,
            latitude: $latitude
        })
        RETURN p.placeId
        """)
    String updateLocation(
            @Param("placeId") String placeId,
            @Param("longitude") double longitude,
            @Param("latitude") double latitude);

    @Query("""
        WITH point({longitude: $longitude, latitude: $latitude}) AS origin
        MATCH (p:Place)
        WHERE p.location IS NOT NULL
        WITH p, point.distance(p.location, origin) AS distanceMeters
        WHERE distanceMeters <= $radiusMeters
        RETURN p.placeId AS placeId,
               p.name AS name,
               distanceMeters AS distanceMeters
        ORDER BY distanceMeters
        """)
    List<NearbyPlaceView> findNearby(
            @Param("longitude") double longitude,
            @Param("latitude") double latitude,
            @Param("radiusMeters") double radiusMeters);
}
```

This example shows how to write a WGS-84 point without manually concatenating coordinate strings, while returning a `NearbyPlaceView` projection for the radius search query. In real applications, validate longitude and latitude at the input layer, handle the case where `placeId` does not exist, and choose repository return types suitable for your SDN version.

When you need to read native points directly, you can use the Neo4j Java Driver through `Neo4jClient`. The Driver provides `org.neo4j.driver.types.Point`; `Value.asPoint()` extracts the point value from a record:

```java
import java.util.Optional;

import org.neo4j.driver.types.Point;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PlaceLocationReader {

    private final Neo4jClient neo4jClient;

    public PlaceLocationReader(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<Point> findLocation(String placeId) {
        return neo4jClient.query("""
                MATCH (p:Place {placeId: $placeId})
                RETURN p.location AS location
                """)
                .bind(placeId).to("placeId")
                .fetchAs(Point.class)
                .mappedBy((typeSystem, record) -> record.get("location").asPoint())
                .one();
    }
}
```

This snippet illustrates reading a native point from the Driver. If `location` may not exist yet, handle null before calling `asPoint()` or use a projection returning nullable coordinates. For direct entity mapping, check the point types supported by your project's SDN and Neo4j Java Driver versions; converters can be used when the domain model needs a custom coordinate type.

## 7. Creating Point Indexes and Optimizing Queries

When the number of places is large, a point index can accelerate supported spatial queries. For example, creating a point index on the `location` property of `Place` nodes:

```cypher
CREATE POINT INDEX place_location IF NOT EXISTS
FOR (p:Place) ON (p.location);
```

Point indexes are designed for point data and spatial predicates supported by Neo4j, such as distance or bounding box queries. Creating an index does not guarantee every query with `point.distance()` uses it; the planner also depends on predicate form, Neo4j version, statistics, and data selectivity.

Check the plan with `EXPLAIN` before running and `PROFILE` when actual metrics are needed:

```cypher
EXPLAIN
WITH point({longitude: 105.8412, latitude: 21.0245}) AS origin
MATCH (p:Place)
WHERE point.distance(p.location, origin) <= 2000
RETURN p.placeId, p.name;
```

When reading the plan, inspect the operators used to find nodes and filter points. If the query still scans many nodes, check whether the index is online, whether the property has the correct point type, whether the predicate is compatible with the point index, and whether the query has sufficiently selective conditions.

Some optimization principles:

1. Use a point index for point properties frequently queried spatially.
2. Keep the same CRS and dimensions for points within the same use case.
3. Restrict labels and necessary business conditions in the pattern.
4. Return only needed properties; avoid transferring whole nodes or large paths unnecessarily.
5. Measure with `PROFILE` using data distributions and node counts close to production.

## 8. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Swapping longitude and latitude | Location is placed incorrectly, sometimes still inside valid bounds and hard to notice | Use longitude first, latitude second for WGS-84 |
| Using Cartesian points for GPS distances | Result does not represent geographic distance | Use WGS-84 for geographic coordinates |
| Comparing points with different CRS or dimensions | Cannot produce a meaningful distance measurement | Standardize CRS and dimensions before computing |
| Treating longitude/latitude as meters | Search radius is off by scale | Use `point.distance()` for WGS-84, which returns meters |
| Using bounding box when business rules require radius | May include extra points in rectangle corners | Combine with `point.distance()` to filter by radius |
| Not validating input coordinates | Stores wrong locations or invalid data | Validate longitude/latitude ranges and CRS source |
| Assuming a point index automatically optimizes every query | Queries may still scan many nodes | Use `EXPLAIN`/`PROFILE` to verify the planner |

## 9. Hands-On Exercise

Create several places with WGS-84 points:

```cypher
CREATE
  (:Place {placeId: 'PL-001', name: 'Station A',
           location: point({longitude: 105.8412, latitude: 21.0245})}),
  (:Place {placeId: 'PL-002', name: 'Warehouse B',
           location: point({longitude: 105.8542, latitude: 21.0285})}),
  (:Place {placeId: 'PL-003', name: 'Office C',
           location: point({longitude: 105.8000, latitude: 21.0100})});
```

Complete the following tasks:

1. Query `longitude`, `latitude`, and SRID of each place.
2. Calculate distances from `Station A` to the other places using `point.distance()`.
3. Find places within a 2,000-meter radius around `Station A` and sort by distance.
4. Find places within a bounding box around the surveyed area using `point.withinBBox()`.
5. Create a point index on `Place.location`, run `EXPLAIN`, and compare the query plan before and after creating the index.
6. Write an SDN repository method taking longitude, latitude, and radius as parameters, returning a projection with place ID, name, and distance.

Upon completion, you should be able to explain why WGS-84 points use longitude/latitude, why geographic distance is returned in meters, and why a point index must be verified with execution plans rather than relying solely on the fact that the index was created.

## Conclusion

Neo4j `POINT` stores coordinates with an explicit CRS and supports spatial queries directly in Cypher. WGS-84 fits geographic data, while Cartesian fits application-defined planar coordinate systems. `point.distance()` serves radius searches, `point.withinBBox()` filters by rectangular regions, and point indexes accelerate compatible spatial predicates. In Spring Data Neo4j, points can be written via `@Query`, read natively via `Neo4jClient`, or mapped using appropriate converters. Always validate coordinates, keep CRS consistent, and measure performance with `EXPLAIN`/`PROFILE`.
