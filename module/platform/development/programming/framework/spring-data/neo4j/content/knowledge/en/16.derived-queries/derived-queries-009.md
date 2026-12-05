# Location Queries and Verifying Supported Spatial Keywords

Applications using Neo4j often need to find places near a coordinate, such as stores around a customer, transit stops near a pickup point, or branches within a region. Spring Data Neo4j (SDN) supports several **derived finder keywords** specifically for spatial data. Instead of writing Cypher for every distance or bounding-region query, you can name repository methods using the keywords that SDN actually recognizes.

It is important to distinguish SDN's syntax from spatial functions in Cypher. In derived queries, the two keywords listed by current SDN documentation are **Near** and **Within**. They require matching parameter types and spatial property types. When you need logic beyond this scope, use **@Query** with Cypher functions such as **point.distance()** or **point.withinBBox()**.

After this lesson, you will be able to:

- Store coordinates in a POINT property and choose an appropriate coordinate reference system.
- Declare derived finders with **Near** to find places around a point.
- Use **Distance** or **Range<Distance>** to restrict distances.
- Use **Within** with **Circle**, **Box**, or **BoundingBox** to find points inside a region.
- Distinguish the **Point** type required by derived finders from other spatial types that SDN can convert.
- Verify queries and choose **@Query** when requirements exceed supported spatial keywords.

## 1. Representing locations with POINT

Neo4j stores coordinates as spatial **POINT** values. A point has two or three coordinates and is always bound to a Coordinate Reference System (CRS). The reference system defines what the numbers mean and how Neo4j computes distances.

For geographic locations on Earth's surface, applications typically use **WGS 84 2D**, which has SRID **4326**. Its two coordinates are longitude and latitude in decimal degrees:

- **longitude** corresponds to the **x** axis.
- **latitude** corresponds to the **y** axis.
- Distance between two WGS 84 points is calculated along the ellipsoid/geodesic and returned in **meters**.

Some CRS options supported by Neo4j:

| CRS | SRID | Dimensions | Use case |
|---|---:|---:|---|
| WGS 84 | 4326 | 2D | Geographic location via longitude and latitude |
| WGS 84 3D | 4979 | 3D | Geographic location with elevation/height |
| Cartesian | 7203 | 2D | Planar coordinates in application-defined units |
| Cartesian 3D | 9157 | 3D | Three-dimensional Cartesian space |

You cannot compare or calculate distance between two points with different CRSs or dimensions. For example, a WGS 84 2D point is incompatible with a Cartesian 2D point, even though both have two numbers. When working with geographic data, standardize on WGS 84 2D and the order longitude first, latitude second.

SDN supports converting several spatial types such as Spring Data **Point**, **GeographicPoint2d**, **GeographicPoint3d**, **CartesianPoint2d**, and **CartesianPoint3d**. Spring Data **Point** is supported provided points in the database are WGS 84 2D / SRID 4326. However, the derived finder documentation specifically notes: to use **Near** and **Within** in repository method names, the location property must use the native Neo4j Java Driver type **org.neo4j.driver.types.Point**.

## 2. Declaring an entity with coordinates

Suppose an application manages stores. Each store has a name, business code, and location:

~~~java
package com.acme.graph.domain;

import org.neo4j.driver.types.Point;
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Venue")
public class Venue {

    @Id
    @GeneratedValue
    private Long id;

    private String venueCode;
    private String name;
    private String category;

    private Point location;

    // Constructors, getters, and setters omitted.
}
~~~

The **location** property is mapped to **POINT** in Neo4j. With the native Driver type, the application can construct a WGS 84 2D value using **Values.point(srid, x, y)**:

~~~java
import org.neo4j.driver.Values;
import org.neo4j.driver.types.Point;

double longitude = 106.7009;
double latitude = 10.7769;

Point location = Values.point(4326, longitude, latitude);
~~~

In the example, **x** is longitude and **y** is latitude. Do not swap the two values when creating the point. When saving the entity through the repository, SDN and the Neo4j Java Driver convert the **Point** value into a spatial property.

## 3. Verifying supported derived finder keywords

The current official SDN reference documentation lists two spatial keyword groups for derived finders:

| Keyword | Meaning | Supported parameter types |
|---|---|---|
| **Near** | Finds entities whose point is near a reference point | Native Neo4j Driver **Point**; optionally **Distance** or **Range<Distance>** |
| **Within** | Finds entities whose point lies inside a shape or bounding region | **Circle**, **Box**, or **BoundingBox** |

The property portion of the method name must match the spatial property on the entity. For the **location** property, methods start with **findByLocation**.

### 3.1. Near: finding places near a point

The simplest method:

~~~java
List<Venue> findByLocationNear(Point point);
~~~

This method finds **Venue** entities around the passed point and returns them ordered by ascending distance to that point. Closer venues appear first.

You can cap results with a maximum distance:

~~~java
List<Venue> findByLocationNear(Point point, Distance maxDistance);
~~~

Or specify a distance range:

~~~java
List<Venue> findByLocationNear(
    Point point,
    Range<Distance> between
);

List<Venue> findByLocationNear(
    Range<Distance> between,
    Point point
);
~~~

**Distance** represents a distance with a unit of measurement. **Range<Distance>** lets you express a minimum and maximum distance per the Spring Data Commons API. With WGS 84 coordinates, make sure the **Distance** unit converts accurately to the geographic distance your application intends.

### 3.2. Within: finding places inside a region

**Within** takes a geometric shape as its parameter:

~~~java
List<Venue> findByLocationWithin(Circle circle);

List<Venue> findByLocationWithin(Box box);

List<Venue> findByLocationWithin(BoundingBox boundingBox);
~~~

- **Circle** describes a circular area via center and radius.
- **Box** describes a rectangular area.
- **BoundingBox** is an SDN utility class representing a rectangle via lower-left and upper-right corner points.

SDN documentation also allows using a **Polygon** by converting it into a **BoundingBox** via **BoundingBox.of(polygon)**. Understand the limitation of this approach: **BoundingBox** is the enclosing rectangle around the polygon, not an exact point-in-polygon boundary check. If business logic requires exact polygon containment, use an appropriate dedicated spatial solution, such as custom Cypher combined with a spatial library supported by your application.

## 4. Complete repository declaration

Example repository using both keyword groups:

~~~java
package com.acme.graph.repository;

import java.util.List;

import org.neo4j.driver.types.Point;
import org.springframework.data.domain.Range;
import org.springframework.data.geo.Box;
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Distance;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.BoundingBox;

import com.acme.graph.domain.Venue;

public interface VenueRepository
        extends Neo4jRepository<Venue, Long> {

    // Sort by ascending distance to the reference point.
    List<Venue> findByLocationNear(Point point);

    // Retrieve only venues within the maximum distance.
    List<Venue> findByLocationNear(
        Point point,
        Distance maxDistance
    );

    // Filter by a distance range.
    List<Venue> findByLocationNear(
        Point point,
        Range<Distance> between
    );

    // Retrieve venues inside a circular region.
    List<Venue> findByLocationWithin(Circle circle);

    // Retrieve venues inside a rectangular region.
    List<Venue> findByLocationWithin(Box box);

    // Use a prebuilt BoundingBox.
    List<Venue> findByLocationWithin(BoundingBox boundingBox);
}
~~~

The property name in the method must match the entity's property. If the coordinate field is named **position**, methods must use **findByPositionNear(...)** or **findByPositionWithin(...)**, not **findByLocationNear(...)**.

You do not need to write **@Query** for the patterns above. SDN analyzes the method name, parameter types, and entity metadata to generate the corresponding spatial query. If the parser cannot resolve the property name or a parameter type is wrong, the repository may fail during Spring startup or at query execution time.

## 5. Using the repository in a service

Example finding stores near a customer's current location:

~~~java
package com.acme.graph.service;

import java.util.List;

import org.neo4j.driver.Values;
import org.neo4j.driver.types.Point;
import org.springframework.stereotype.Service;

import com.acme.graph.domain.Venue;
import com.acme.graph.repository.VenueRepository;

@Service
public class VenueSearchService {

    private final VenueRepository venueRepository;

    public VenueSearchService(VenueRepository venueRepository) {
        this.venueRepository = venueRepository;
    }

    public List<Venue> findNearby(
            double longitude,
            double latitude) {

        Point origin = Values.point(4326, longitude, latitude);
        return venueRepository.findByLocationNear(origin);
    }
}
~~~

If you only want stores within a 3 km radius, pass an appropriate maximum **Distance** to the **findByLocationNear** overload. For WGS 84 data, Cypher computes geographic distance in meters; make sure the distance parameter's unit is configured properly to avoid mistaking 3 km for 3 m.

When searching inside a region, the service can construct a **Circle**, **Box**, or **BoundingBox** from input coordinates and pass it to the **Within** method. Shape construction belongs in the application layer so coordinates, radii, and corner ordering are validated before querying.

## 6. When should you use @Query and Cypher?

Derived finders handle basic proximity and bounding-region queries. When you need to combine complex conditions, return custom projections, compute distances in the result, or control Cypher in detail, use **@Query**.

### Searching within a radius using point.distance()

~~~java
import java.util.List;

import org.neo4j.driver.types.Point;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (v:Venue)
    WHERE point.distance(v.location, $origin) <= $maxDistanceMeters
    RETURN v
    ORDER BY point.distance(v.location, $origin)
    """)
List<Venue> findNearbyWithCypher(
    @Param("origin") Point origin,
    @Param("maxDistanceMeters") double maxDistanceMeters
);
~~~

**point.distance(a, b)** calculates the distance between two points sharing the same CRS. For WGS 84, the result is in meters; for Cartesian, the result uses the same units as the coordinates. Two points with different CRSs or dimensions do not produce a valid distance. In the query above, **origin** must share the same CRS as **v.location**.

### Searching inside a rectangle using point.withinBBox()

~~~java
@Query("""
    MATCH (v:Venue)
    WHERE point.withinBBox(
        v.location,
        $lowerLeft,
        $upperRight
    )
    RETURN v
    """)
List<Venue> findInsideBoundingBox(
    @Param("lowerLeft") Point lowerLeft,
    @Param("upperRight") Point upperRight
);
~~~

**point.withinBBox(point, lowerLeft, upperRight)** returns **true** when the point falls within the bounding box. For geographic coordinates, **lowerLeft** is typically the southwest corner and **upperRight** is the northeast corner. All three points must share the same CRS. If any value is **null** or CRSs are incompatible, the function can return **null**, causing the **WHERE** clause to filter out the record.

Both examples use **RETURN v** so SDN maps **Venue** nodes back to entities. If returning computed values such as distance, use a projection or result type matching the aliases in **RETURN**.

## 7. Creating a point index and checking performance

Neo4j supports point indexes to optimize queries on spatial properties. For the **Venue** entity and **location** property, you can create an index:

~~~cypher
CREATE POINT INDEX venue_location_point IF NOT EXISTS
FOR (v:Venue)
ON (v.location)
~~~

Point indexes are optimized for distance conditions and bounding box queries. However, having an index does not automatically guarantee every query will use it. Inspect the execution plan with **EXPLAIN** and runtime metrics with **PROFILE** on data close to production scale:

~~~cypher
PROFILE
MATCH (v:Venue)
WHERE point.distance(
    v.location,
    point({longitude: $longitude, latitude: $latitude})
) <= $maxDistanceMeters
RETURN v
~~~

When reading the plan, inspect the index access operator, rows read, and rows remaining after filtering. If the query starts with another highly selective condition, the query planner may pick a different access path. Measure on realistic data instead of assuming a point index is always the fastest choice.

## 8. Limitations and common mistakes

**Using the wrong Point class.** SDN supports converting Spring Data **Point**, but derived spatial finder documentation requires the property to use the native **org.neo4j.driver.types.Point**. Check imports, especially when the IDE suggests two classes with the same name.

**Swapping coordinate order.** For WGS 84 2D, **Values.point(4326, x, y)** takes **x** as longitude and **y** as latitude. Passing latitude before longitude places points in the wrong location even though the syntax remains valid.

**Mixing CRSs or dimensions.** Stored points in the database and query points must share the same CRS and dimensions. Do not compare WGS 84 2D directly against Cartesian 2D or WGS 84 3D.

**Confusing distance units.** **point.distance()** with WGS 84 returns meters. If the UI accepts kilometers, convert kilometers to meters before passing into Cypher or use **Distance** with the proper unit.

**Misinterpreting Polygon as an exact polygon check.** **BoundingBox.of(polygon)** only converts the polygon into an enclosing rectangle. Points inside the rectangle but outside the polygon's boundary can still be returned.

**Using keyword names not documented by SDN.** For derived spatial finders, verify **Near** and **Within** along with their parameter types. Names like **findWithinDistance(...)** from legacy spatial APIs are not current **Neo4jRepository** derived finder keywords.

**Ignoring empty or invalid coordinate data.** **null** points, missing CRSs, or invalid coordinates can prevent queries from returning expected results. Validate inputs before calling the repository.

## 9. Self-check

1. What are the two spatial derived finder keywords supported by current SDN?
2. Why do derived finders require **org.neo4j.driver.types.Point** for the location property?
3. How does **findByLocationNear(Point point)** differ from **findByLocationNear(Point point, Distance maxDistance)**?
4. What parameter types does **Within** accept?
5. Why is **BoundingBox.of(polygon)** not equivalent to checking whether a point lies strictly inside a polygon?
6. What unit does **point.distance()** return when both points use WGS 84?
7. Which types of queries benefit from a point index, and how should you verify index usage?

**Hands-on exercise:** Create **Venue** with a **location** property of native Neo4j Driver **Point** type and **VenueRepository** extending **Neo4jRepository<Venue, Long>**. Write two derived finder methods: one finding venues near a reference point and one finding venues inside a **Circle**. Construct a WGS 84 point using **Values.point(4326, longitude, latitude)**, invoke the repository, and compare results with and without a maximum **Distance**. Then write a **@Query** method using **point.distance()** to filter by radius and inspect the plan with **PROFILE**.

## References

- [Spring Data Neo4j — Spatial types and derived finder keywords](https://docs.spring.io/spring-data/neo4j/reference/appendix/spatial-types.html)
- [Spring Data Neo4j API — BoundingBox](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/query/BoundingBox.html)
- [Neo4j Cypher Manual — Spatial values](https://neo4j.com/docs/cypher-manual/current/values-and-types/spatial/)
- [Neo4j Cypher Manual — Spatial functions](https://neo4j.com/docs/cypher-manual/current/functions/spatial/)
- [Neo4j Cypher Manual — Point indexes and query performance](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/using-indexes/)
- [Neo4j Java Driver Manual — Spatial types](https://neo4j.com/docs/java-manual/current/data-types/)
