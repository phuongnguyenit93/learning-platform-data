# Spatial Queries, Distance, and Coordinate Reference Systems

This lesson belongs to the **Specialized Queries** chapter of the **SPRING_DATA_NEO4J** module. Neo4j stores `POINT` spatial values directly on nodes and relationships. Spring Data Neo4j maps these points to appropriate Java types, while Cypher provides functions to calculate distances and check whether a point falls within a region.

Common spatial queries in applications include finding places near a coordinate, filtering places within a radius, finding nodes within a map region, and sorting results by distance. To get accurate results, the application must standardize the Coordinate Reference System (CRS), longitude/latitude order, dimensionality, and measurement units right from data ingestion.

## 1. POINT Values in Neo4j

Neo4j supports the `POINT` spatial type with two or three coordinates. Every point is always associated with a Coordinate Reference System (CRS), which defines what the coordinates mean and how units are interpreted.

A `POINT` can be stored as a property on a node or relationship. For example, a `Place` node with a `location` property:

~~~cypher
CREATE (:Place {
    name: 'Central Library',
    location: point({longitude: 105.8342, latitude: 21.0278})
})
~~~

Neo4j automatically infers the WGS-84 2D CRS when `point()` receives `longitude` and `latitude` keys. The `location` value is stored as a `POINT`, not a string `"105.8342,21.0278"` or an ordinary list of numbers.

A `POINT` has these main components:

- Coordinates `x`, `y`, and optionally `z`.
- CRS defining the meaning of the coordinates.
- SRID (Spatial Reference Identifier) as the numeric code of the CRS.

Do not store coordinates as two separate numeric properties if the use case requires distance or spatial region queries. Storing as `POINT` enables Cypher to use spatial functions and point indexes.

## 2. The Four Coordinate Reference Systems Supported by Neo4j

Neo4j supports four CRSs, divided into geographic and Cartesian coordinate systems:

| CRS | SRID | Dimensions | Coordinates | Units |
|---|---:|---:|---|---|
| WGS-84 2D | `4326` | 2 | Longitude, latitude | Decimal degrees; distance returned in meters |
| WGS-84 3D | `4979` | 3 | Longitude, latitude, height | Decimal degrees and meters; distance returned in meters |
| Cartesian 2D | `7203` | 2 | `x`, `y` | Unspecified; results use the same unit as coordinates |
| Cartesian 3D | `9157` | 3 | `x`, `y`, `z` | Unspecified; results use the same unit as coordinates |

### WGS-84 for Positions on Earth

For geographic positions, WGS-84 2D is the common choice:

~~~cypher
RETURN point({longitude: 105.8342, latitude: 21.0278}) AS location
~~~

In WGS-84, the `x` axis corresponds to longitude, and the `y` axis corresponds to latitude. When writing a map for `point()`, use the names `longitude` and `latitude` instead of `x` and `y` to avoid swapping coordinates.

WGS-84 3D adds `height`:

~~~cypher
RETURN point({
    longitude: 105.8342,
    latitude: 21.0278,
    height: 18.5
}) AS location3d
~~~

`height` is measured in meters relative to the WGS-84 ellipsoid. Valid latitude ranges from -90 to 90 degrees; longitude ranges from -180 to 180 degrees. Validate input data in the application before saving, rather than relying on database normalization behavior.

### Cartesian for Planar or 3D Models

Cartesian is suitable for planar coordinates, factory floor plans, indoor maps, or three-dimensional spatial models:

~~~cypher
RETURN point({x: 120.5, y: 42.0}) AS floorPosition,
       point({x: 12.0, y: 8.0, z: 3.5}) AS machinePosition
~~~

Neo4j does not assign a physical unit to Cartesian `x`, `y`, `z`. If the application convention defines coordinates in meters, the returned distance is in meters; if coordinates are in centimeters, the result is also in centimeters. Unit conventions must remain consistent across the entire property.

Do not mix WGS-84 with Cartesian or 2D with 3D in the same calculation. Two points with different CRSs or different dimensions cannot be spatially compared directly; `point.distance()` and `point.withinBBox()` return `null` when points are incompatible. Neo4j does not automatically transform coordinate reference systems for the application.

## 3. Choosing a Java Type to Map Points

Spring Data Neo4j supports the following types:

| Java Type | Mapped CRS | Notes |
|---|---|---|
| `org.springframework.data.geo.Point` | WGS-84 2D / SRID 4326 | Spring Data common type; used for 2D geographic points |
| `org.neo4j.driver.types.Point` | Native Neo4j point | Preserves SRID and dimensionality; suitable for `Near` derived finders |
| `GeographicPoint2d` | WGS-84 2D / SRID 4326 | Explicit SDN type for 2D geographic points |
| `GeographicPoint3d` | WGS-84 3D / SRID 4979 | Explicit SDN type for 3D geographic points |
| `CartesianPoint2d` | Cartesian 2D / SRID 7203 | Explicit SDN type for 2D planar coordinates |
| `CartesianPoint3d` | Cartesian 3D / SRID 9157 | Explicit SDN type for 3D planar coordinates |

The `GeographicPoint2d`, `GeographicPoint3d`, `CartesianPoint2d`, and `CartesianPoint3d` types reside in the `org.springframework.data.neo4j.types` package. If using `Neo4jPoint` as a general property type, do not mix points with different CRSs or dimensions on the same property of the same label. Prefer concrete types to clearly express the data model.

Note the parameter order when creating points:

~~~java
import org.neo4j.driver.Values;
import org.neo4j.driver.types.Point;
import org.springframework.data.neo4j.types.GeographicPoint2d;

Point driverPoint = Values.point(4326, 105.8342, 21.0278).asPoint();

GeographicPoint2d sdnPoint = new GeographicPoint2d(21.0278, 105.8342);
~~~

`Values.point(srid, x, y)` takes `x` first and then `y`, so for WGS-84 you must pass longitude before latitude. Conversely, the `GeographicPoint2d` constructor takes latitude before longitude. This is a common source of bugs where coordinates still look valid but the position ends up somewhere else entirely.

## 4. Declaring an Entity with a Location Property

Example using the native `org.neo4j.driver.types.Point` type to leverage `Near` derived finders:

~~~java
package com.example.graph.domain;

import org.neo4j.driver.types.Point;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Place")
public class Place {

    @Id
    private String id;

    private String name;

    private Point location;

    public Place() {
    }

    public Place(String id, String name, Point location) {
        this.id = id;
        this.name = name;
        this.location = location;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Point getLocation() {
        return location;
    }

    public void setLocation(Point location) {
        this.location = location;
    }
}
~~~

Spring Data Neo4j converts `Point` to a Neo4j spatial property when saving the entity and converts it back when reading. If the application does not need derived finders, you can choose SDN's `GeographicPoint2d` or `CartesianPoint2d` to make the CRS explicit directly in the domain model.

## 5. Creating WGS-84 Points in Java

With the Neo4j Java Driver, use `Values.point()` to create a point value with an explicit SRID:

~~~java
import org.neo4j.driver.Values;
import org.neo4j.driver.types.Point;

public final class GeoPoints {

    private GeoPoints() {
    }

    public static Point wgs84(double longitude, double latitude) {
        if (longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("longitude out of range");
        }
        if (latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException("latitude out of range");
        }

        return Values.point(4326, longitude, latitude).asPoint();
    }
}
~~~

Do not create a WGS-84 `Point` with the Cartesian SRID `7203`. The SRID is not merely decorative metadata; it determines how Neo4j interprets coordinates and calculates distances.

## 6. Derived Queries for Finding Places Near a Point

Spring Data Neo4j supports the `Near` keyword in derived finders when the entity property has the type `org.neo4j.driver.types.Point`:

~~~java
package com.example.graph.repository;

import java.util.List;

import com.example.graph.domain.Place;
import org.neo4j.driver.types.Point;
import org.springframework.data.domain.Range;
import org.springframework.data.geo.Box;
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Distance;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.BoundingBox;

public interface PlaceRepository extends Neo4jRepository<Place, String> {

    List<Place> findByLocationNear(Point point);

    List<Place> findByLocationNear(Point point, Distance maxDistance);

    List<Place> findByLocationNear(Point point, Range<Distance> distanceRange);

    List<Place> findByLocationWithin(Circle circle);

    List<Place> findByLocationWithin(Box box);

    List<Place> findByLocationWithin(BoundingBox boundingBox);
}
~~~

Meaning of the variants:

- `findByLocationNear(point)`: finds places and sorts them by ascending distance to the input point.
- `findByLocationNear(point, maxDistance)`: retrieves only points within the maximum distance.
- `findByLocationNear(point, distanceRange)`: limits results to a distance range from min to max.

Example calling the repository with a 5 km radius:

~~~java
import java.util.List;

import com.example.graph.domain.Place;
import com.example.graph.repository.PlaceRepository;
import org.neo4j.driver.types.Point;
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;

Point origin = GeoPoints.wgs84(105.8342, 21.0278);
Distance radius = new Distance(5, Metrics.KILOMETERS);

List<Place> nearby = placeRepository.findByLocationNear(origin, radius);
~~~

`Distance` and `Metrics` allow expressing limits in kilometers or miles. For WGS-84, Neo4j computes distances in meters; SDN handles the `Distance` metric when generating the query. Do not pass a bare number `5` if the business logic intends 5 km, as that number does not specify the unit.

## 7. Derived Queries for Finding Points Within a Region

SDN supports the `Within` keyword for `Circle`, `Box`, and `BoundingBox` spatial shapes:

~~~java
import java.util.List;

import com.example.graph.domain.Place;
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;

Point center = new Point(105.8342, 21.0278); // x = longitude, y = latitude
Circle area = new Circle(center, new Distance(3, Metrics.KILOMETERS));

List<Place> places = placeRepository.findByLocationWithin(area);
~~~

Corresponding repository method:

~~~java
List<Place> findByLocationWithin(Circle circle);
~~~

Here `Circle` is a Spring Data Commons geometry type; the center is `org.springframework.data.geo.Point`. With this type, `x` is longitude and `y` is latitude when mapped by SDN to WGS-84 2D.

For a rectangular region, you can use `Box` or SDN's `BoundingBox`. If you have a `Polygon`, SDN provides `BoundingBox.of(polygon)` to create a bounding rectangle. A bounding box is only the enclosing rectangle around the polygon, not an exact point-in-polygon boundary check. If the business logic requires checking complex shapes, use Cypher or appropriate specialized geometry processing.

## 8. Calculating Distance with point.distance()

Cypher has the `point.distance(from, to)` function to calculate the distance between two points of the same CRS and dimensionality:

~~~cypher
WITH
    point({longitude: 105.8342, latitude: 21.0278}) AS origin,
    point({longitude: 105.8542, latitude: 21.0278}) AS destination
RETURN point.distance(origin, destination) AS distanceMeters
~~~

For WGS-84, the function returns the geographic distance in meters. The 2D calculation uses the haversine formula on a spherical Earth model. For WGS-84 3D, Neo4j combines surface distance with height difference using the Pythagorean theorem; this works well for points near Earth's surface but is not an accurate measurement for distances between satellites at very high altitudes.

For Cartesian, the function returns Euclidean distance in the units of the coordinates:

~~~cypher
WITH
    point({x: 2.0, y: 3.0}) AS a,
    point({x: 5.0, y: 7.0}) AS b
RETURN point.distance(a, b) AS distance
~~~

The result is 5.0 Cartesian units. If `x` and `y` are meters, the result is meters; if they are pixels or centimeters, the result keeps that unit.

Do not use direct comparison operators like `p.location < otherPoint` to find closer points. Use `point.distance()` or supported bounding box predicates.

## 9. Radius Queries with @Query

When explicit Cypher control is needed, add a `@Query` method to `PlaceRepository` and pass the point and radius as parameters:

~~~java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Place)
    WHERE point.distance(p.location, $origin) <= $radiusMeters
    RETURN p
    ORDER BY point.distance(p.location, $origin)
    """)
List<Place> findWithinRadius(
    @Param("origin") Point origin,
    @Param("radiusMeters") double radiusMeters
);
~~~

Call example:

~~~java
Point origin = GeoPoints.wgs84(105.8342, 21.0278);
List<Place> places = placeRepository.findWithinRadius(origin, 5000.0);
~~~

In this example, `radiusMeters` is specified in meters because the input point uses WGS-84. If you want the API to accept kilometers, convert units explicitly in the service before calling the repository, or use a derived finder with `Distance` and `Metrics.KILOMETERS`.

Parameter binding keeps coordinate data separate from the Cypher query. Never concatenate longitude, latitude, or radius into a query string via string concatenation.

## 10. Bounding Box Queries with point.withinBBox()

`point.withinBBox(point, lowerLeft, upperRight)` checks whether a point lies inside a bounding box. Both corners must have the same CRS and dimensionality as the point being checked.

~~~cypher
WITH
    point({longitude: 105.80, latitude: 20.98}) AS lowerLeft,
    point({longitude: 105.90, latitude: 21.08}) AS upperRight
MATCH (p:Place)
WHERE point.withinBBox(p.location, lowerLeft, upperRight)
RETURN p
~~~

This function can be used in a custom repository query:

~~~java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Place)
    WHERE point.withinBBox(p.location, $lowerLeft, $upperRight)
    RETURN p
    """)
List<Place> findWithinBounds(
    @Param("lowerLeft") Point lowerLeft,
    @Param("upperRight") Point upperRight
);
~~~

For geographic coordinates, `lowerLeft` is the southwest corner and `upperRight` is the northeast corner. Neo4j handles cases where a bounding box crosses the 180th meridian; if the lower-left latitude is north of the upper-right latitude, the result region is empty.

If any of the points is `null` or the CRSs are incompatible, the function can return `null`. In a `WHERE` clause, `null` is not treated as `true`, so the record will not be selected. Validate coordinates and CRSs before running the query.

## 11. Combining Spatial Queries with Graph Conditions

A major strength of Neo4j is combining location filters with graph relationships. For example, finding places within a 2 km radius of category `Restaurant` that are connected to an area:

~~~cypher
MATCH (p:Place)-[:LOCATED_IN]->(area:Area)
WHERE p.category = $category
  AND point.distance(p.location, $origin) <= $radiusMeters
RETURN p, area
ORDER BY point.distance(p.location, $origin)
~~~

The spatial condition restricts the location, while traversal filters by graph structure. You can further extend conditions such as operational status, service type, rating, or user relationships.

If the query returns entities with relationships, make sure the `RETURN` clause includes all necessary nodes and relationships so SDN can properly hydrate domain objects. When you only need a list of places with their distances, consider returning a DTO/projection instead of loading the entire graph.

## 12. Point Indexes and Query Optimization

For large datasets, create a point index on properties frequently used in spatial predicates:

~~~cypher
CREATE POINT INDEX place_location_index IF NOT EXISTS
FOR (p:Place)
ON (p.location)
~~~

Point indexes support spatial predicates such as:

- Point equality comparisons.
- Checking whether a point is inside a bounding box with `point.withinBBox()`.
- Distance lookups with `point.distance(property, center) <= distance`.

Neo4j can also create point indexes on relationship properties. An index is only used when the query matches a supported predicate form and the optimizer selects that index.

After creating the index, check its state:

~~~cypher
SHOW INDEXES
~~~

An index in the `POPULATING` state cannot serve queries yet. Only when the state is `ONLINE` is the index ready for use.

To verify whether a query uses a point index:

~~~cypher
EXPLAIN
MATCH (p:Place)
WHERE point.distance(p.location, point({longitude: 105.8342, latitude: 21.0278})) <= 5000
RETURN p
~~~

`EXPLAIN` shows the plan without executing the query. `PROFILE` executes the query and provides actual metrics. Check the operators in the execution plan, the number of rows read, and the volume of data expanded during traversal. Do not assume that merely having an index means every spatial query will automatically use it.

Several performance principles:

1. Store coordinates as `POINT` rather than calculating distances with manual formulas over two numeric properties.
2. Create a point index on labels/properties used in frequent queries.
3. Apply radius or bounding box filters directly in the database to reduce node counts before entity hydration.
4. Return only the nodes, relationships, or projections the use case needs.
5. Combine selective property predicates with sensible traversals.
6. Use `EXPLAIN`/`PROFILE` on production-scale data.
7. Monitor index state after migrations or new schema deployments.

## 13. Polygons and Bounding Boxes

Spring Data Commons provides the `Polygon` type, and SDN provides `BoundingBox.of(polygon)` to convert a polygon into an enclosing rectangle. This is a convenient way to run a preliminary region filter:

Assuming `polygon` has been constructed from vertices in the proper order and `placeRepository` is the repository from earlier:

~~~java
import java.util.List;

import com.example.graph.domain.Place;
import com.example.graph.repository.PlaceRepository;
import org.springframework.data.geo.Polygon;
import org.springframework.data.neo4j.repository.query.BoundingBox;

BoundingBox box = BoundingBox.of(polygon);
List<Place> candidates = placeRepository.findByLocationWithin(box);
~~~

`BoundingBox` returns the lower-left and upper-right corners. It does not represent the entire polygon boundary. If you need to exclude points that lie inside the rectangle but outside the polygon, add an exact geometric check step using a spatial library or appropriate custom logic.

For geographic regions crossing the 180th meridian, verify how the polygon and bounding box are constructed. `point.withinBBox()` has specific antimeridian handling rules; do not assume a longitude rectangle always runs from a numerically smaller value to a larger one.

## 14. Distinguishing Geographic Distance from Network Distance

`point.distance()` calculates straight-line ("as the crow flies") distance between two points. It does not calculate road distance, driving time, walking routes, or paths through nodes in the graph.

For example, two restaurants 500 meters apart in WGS-84 does not mean a user only needs to walk 500 meters. Rivers, bridges, one-way streets, restricted roads, or the traffic network can make the actual route much longer.

Choose the calculation method according to need:

| Need | Approach |
|---|---|
| Find places closest to a coordinate | `point.distance()` or `Near` finder |
| Filter points within a radius | `point.distance() <= radius` or `Near` with `Distance` |
| Filter points within a rectangle | `point.withinBBox()` or `Within` finder |
| Find inside an exact polygon | Spatial library or custom geometry logic after preliminary filtering |
| Find paths across routes/relationships | Cypher traversal or graph path algorithms |
| Find optimal weighted routes | Neo4j Graph Data Science or a dedicated routing service |

Do not use Euclidean distance over longitude/latitude degrees as a substitute for geographic distance. One degree of longitude does not have the same length at all latitudes, and one degree of latitude does not correspond to a fixed number of meters.

## 15. Common CRS and Coordinate Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Places appear in the wrong location | Swapped longitude and latitude | For WGS-84, pass longitude before latitude; also check Java constructors |
| Unusually large distances | Treating degrees as meters or using Cartesian instead of WGS-84 | Choose the right CRS and confirm coordinate units |
| `point.distance()` returns `null` | Points have different CRSs or different dimensions | Standardize CRS and 2D/3D before querying |
| Query finds no points inside region | Lower-left/upper-right out of order or mismatched CRS | Check southwest/northeast corners and SRID |
| `Near` derived finder does not work as expected | Property does not use native Neo4j Driver `Point` | Use `org.neo4j.driver.types.Point` for derived `Near` or write `@Query` |
| 3D points do not match 2D queries | WGS-84 3D and WGS-84 2D are distinct CRSs | Use the same dimensionality or convert explicitly outside the database |
| Index is not used | Index is not yet `ONLINE` or predicate is unsupported | Check `SHOW INDEXES`, use predicates supported by point index, and inspect `PROFILE` |
| Incorrect route distance | Confusing straight-line distance with network path distance | Use graph traversal or a routing algorithm |
| Data on the same property has mixed CRSs | No unified convention during ingestion | Choose one CRS/dimension per property and validate input data |

## 16. Testing Spatial Queries

An integration test should verify mapping, CRS, and query results. For example, preparing several places with WGS-84 coordinates:

~~~java
import java.util.List;

import com.example.graph.domain.Place;
import com.example.graph.repository.PlaceRepository;
import org.neo4j.driver.types.Point;
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;

Point origin = GeoPoints.wgs84(105.8342, 21.0278);
Point nearby = GeoPoints.wgs84(105.8350, 21.0280);
Point farAway = GeoPoints.wgs84(106.7000, 10.8000);

placeRepository.saveAll(List.of(
    new Place("p-1", "Near place", nearby),
    new Place("p-2", "Far place", farAway)
));

List<Place> result = placeRepository.findByLocationNear(
    origin,
    new Distance(2, Metrics.KILOMETERS)
);
~~~

Tests should verify:

- `location` is saved and read back as a `POINT` with SRID 4326.
- Returned coordinates preserve the exact longitude and latitude.
- The `Near` finder returns results sorted by ascending distance.
- Points outside the radius are excluded.
- Queries with mismatched CRSs are not silently treated as valid calculations.
- The point index is `ONLINE` before evaluating performance.

In addition to repository tests, write unit tests for your Java point factory helper to catch axis-swap mistakes. A small test asserting that `Point.x()` is longitude and `Point.y()` is latitude can prevent hard-to-spot location bugs in production.

## 17. Key Principles to Remember

- Store coordinates as Neo4j `POINT` values whenever spatial queries are needed.
- WGS-84 2D uses SRID 4326; WGS-84 3D uses 4979; Cartesian 2D/3D use 7203/9157.
- WGS-84 takes longitude before latitude in `point()` and `Values.point()`; `GeographicPoint2d` takes latitude before longitude.
- WGS-84 distances return meters; Cartesian distances use the coordinate unit.
- Two points must share the same CRS and dimensionality to compute distance or check region containment.
- Spring Data Neo4j supports `Near` and `Within`; derived `Near` is documented for properties using native Driver `Point`.
- Use `point.distance()` for radius and nearest ordering; use `point.withinBBox()` for rectangular bounds.
- Create a point index on heavily queried properties and verify the index is `ONLINE`.
- `point.distance()` computes straight-line distance, not route distance.
- Test coordinate order, CRS, units, and execution plans before deploying large datasets.

When building spatial queries in Spring Data Neo4j, choose the CRS that matches your source data, maintain a single coordinate convention, and use the right finder or Cypher function for the requirement. Combining `POINT` mapping, `Near`/`Within` queries, point indexes, and CRS testing will help your application perform accurate and efficient location searches.

## References

- [Spring Data Neo4j 8.2 – Spatial types](https://docs.spring.io/spring-data/neo4j/reference/appendix/spatial-types.html)
- [Spring Data Neo4j 8.1.2 – Neo4jPoint API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/types/Neo4jPoint.html)
- [Spring Data Neo4j 8.2 – BoundingBox API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/query/BoundingBox.html)
- [Neo4j Cypher Manual – Spatial values and coordinate reference systems](https://neo4j.com/docs/cypher-manual/current/values-and-types/spatial/)
- [Neo4j Cypher Manual – Spatial functions](https://neo4j.com/docs/cypher-manual/current/functions/spatial/)
- [Neo4j Cypher Manual – Create indexes and point indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/)
- [Neo4j Java Driver – Data types and mapping to Cypher types](https://neo4j.com/docs/java-manual/current/data-types/)
- [Spring Data Commons – Distance API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/geo/Distance.html)
