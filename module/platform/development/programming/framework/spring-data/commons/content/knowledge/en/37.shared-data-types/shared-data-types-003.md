# Point, Box, Circle, and Polygon in spatial modeling

## 1. Shared types describe shapes, not a replacement for a GIS system

In the **Shared Data Types** chapter of the **SPRING_DATA_COMMONS** module, the org.springframework.data.geo package provides value types such as Point, Box, Circle, and Polygon to express spatial data or query regions.

They make Java signatures express intent more clearly than an unsemantic double array. However, creating an object does not prove that:

- The coordinates belong to the right coordinate reference system.
- Distance units are interpreted correctly.
- The geometry is valid according to business requirements.
- The store can directly persist or query that type.
- A derived query has the same meaning across every module.

Flow to distinguish:

~~~mermaid
flowchart LR
    A["Coordinates and business requirements"] --> B["Validate coordinate system, units, and geometry"]
    B --> C["Point / Box / Circle / Polygon"]
    C --> D["Data module mapping and queries"]
    D --> E["Backend operators, indexes, and data"]
~~~

This article illustrates the Spring Data Commons 3.5.1 API. Planar examples are separated from longitude/latitude examples to avoid mixing semantics.

## 2. Choosing a type based on the question to express

| Type | Core components | Example intent |
| --- | --- | --- |
| Point | Two coordinates x, y | A store location or a point on a warehouse map |
| Box | Two points defining opposite corners | An axis-aligned rectangular viewport |
| Circle | Center and radius as Distance | An area around a location |
| Polygon | Ordered list of points | A boundary region that is not necessarily rectangular |

Box, Circle, and Polygon implement Shape. Point is a coordinate value and is not the same Shape type in this API.

Do not assume Shape comes with every geometric operation built in. The classes in this article primarily carry data; point-in-shape checks, intersections, area calculations, or coordinate system transformations require another suitable mechanism.

## 3. Locking down the coordinate system before creating a Point

### 3.1. x and y do not convey units on their own

~~~java
import org.springframework.data.geo.Point;

Point position = new Point(106.7, 10.8);

double x = position.getX();
double y = position.getY();
~~~

Point only holds x and y; it has no CRS/SRID or unit property to self-identify whether those two numbers represent longitude/latitude, meters, or grid cells on a map.

Under a geographic convention chosen by the application, x can be set to longitude and y to latitude. When data flows through GeoJSON per RFC 7946, the coordinate order is longitude then latitude, using WGS 84 and decimal degrees. [Point API](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/geo/Point.html), [RFC 7946](https://www.rfc-editor.org/rfc/rfc7946.html)

Do not apply this convention to every Point. An internal warehouse floor plan might use x and y in meters from a local origin.

| Context | x | y | How distance is interpreted |
| --- | --- | --- | --- |
| Local floor plan in meters | Horizontal coordinate | Vertical coordinate | Planar geometry within that system |
| Geographic longitude/latitude | Longitude | Latitude | Requires an appropriate geographic distance model |
| Coordinates from an unknown source | Undefined | Undefined | Insufficient information for reliable querying |

### 3.2. Do not change coordinate systems by changing labels

If one source returns coordinates in meters and another returns degrees, calling new Point(x, y) for both does not make them compatible.

The application must determine:

- The source and coordinate system of the data.
- Axis order.
- Units.
- Whether transformation is needed and where it happens.
- The coordinate system expected by the backend/query.

If an application works with multiple coordinate spaces, use DTOs or wrappers whose names convey semantics instead of passing two undifferentiated doubles to every method.

Commons' Point is two-dimensional only. Do not hide altitude in one of the two values and still call it longitude/latitude.

## 4. Point: position and comparison

You can create a copy from another Point:

~~~java
Point original = new Point(2.0, 3.0);
Point copy = new Point(original);
~~~

However, copying does not transform the coordinate system, round values, or recompute the position.

In version 3.5.1, the constructor taking two doubles assigns the values directly. It does not validate longitude/latitude bounds or enforce finite numbers. Validation at application boundaries is required when the contract demands it. [Point 3.5.1 source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/geo/Point.java)

### 4.1. Equality is not a "close enough" measurement

Point.equals in the illustrated version compares the double representation of the coordinates; it does not apply a business distance tolerance.

Therefore:

- Use equals when you need exact value comparison according to the type's contract.
- Use assertions with an appropriate tolerance when verifying floating-point computation results.
- Do not use an arbitrary epsilon on longitude/latitude as a substitute for a distance measured in meters.
- Do not treat two points in the same rounding grid cell as the same location if the business requires higher precision.

Tolerance thresholds must be tied to the data and operation. They must not be chosen just to make tests pass.

## 5. Box: axis-aligned rectangular bounding frame

Example on a local plane:

~~~java
import org.springframework.data.geo.Box;
import org.springframework.data.geo.Point;

Box viewport = new Box(
        new Point(0.0, 0.0),
        new Point(6.0, 4.0));

Point first = viewport.getFirst();
Point second = viewport.getSecond();
~~~

One reading according to the application's min/max policy:

~~~text
y
^
4   +------------------+
    |                  |
    |                  |
0   +------------------+
    0                  6  → x
~~~

Box is suitable for viewports or rectangular regions parallel to the axes in the space under consideration. It does not directly describe an arbitrarily rotated rectangle.

There is a constructor taking two double arrays of two elements each. The Point-based constructor is usually more readable because it avoids mixing up element positions.

### 5.1. The constructor does not normalize the two corners

In Box 3.5.1, the constructor taking Points checks for null and preserves first and second as passed. It does not swap them into a min/max pair. [Box 3.5.1 source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/geo/Box.java)

For example:

~~~java
Box direct = new Box(
        new Point(0.0, 0.0),
        new Point(6.0, 4.0));

Box reversed = new Box(
        new Point(6.0, 4.0),
        new Point(0.0, 0.0));
~~~

Do not rely on an assumption that the two objects will be equal or interpreted identically by every adapter.

If the contract only uses a standard plane, the application can normalize them:

~~~text
minX = min(x1, x2)
minY = min(y1, y2)
maxX = max(x1, x2)
maxY = max(y1, y2)
~~~

Whether to allow a Box with zero width or height is a separate decision. A search-area API may reject that case even though the type allows constructing it.

### 5.2. Do not blindly normalize regions crossing the antimeridian

With longitude, a small region crossing the antimeridian (date line) cannot necessarily be represented by taking arithmetic min/max like a non-crossing frame.

If the contract includes this case, you need a region-splitting rule or a geographic representation supported by the backend. Swapping west/east so the smaller number comes first can accidentally turn a small region into a huge one.

The planar normalization helper later in this article does not solve that geographic case.

## 6. Circle: center, radius, and metric

### 6.1. Circle on a local plane

~~~java
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Point;

Circle localArea = new Circle(new Point(3.0, 2.0), 2.0);
~~~

In this example, the application defines coordinates and radius to share the same unit on the local plane.

The constructor taking a double radius uses Distance with a neutral metric. The number 2.0 does not inherently mean 2 km or 2 m.

### 6.2. Circle with an explicit radius metric

~~~java
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;

Point center = new Point(106.7, 10.8);

Circle requestedArea = new Circle(
        center,
        new Distance(5.0, Metrics.KILOMETERS));
~~~

This object expresses a center and a radius carrying the kilometer metric. It does not run a query, compute distances between two locations, or guarantee that an adapter will use the required spherical calculations.

Circle.getRadius returns Distance. When reading the value, preserve the metric as well:

~~~java
Distance radius = requestedArea.getRadius();

double value = radius.getValue();
String unit = radius.getUnit();
~~~

Do not just take getValue and pass it to another API expecting a different unit. [Circle API](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/geo/Circle.html), [Distance API](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/geo/Distance.html)

### 6.3. Do not assume Metrics.METERS exists

Metrics in version 3.5.1 includes KILOMETERS, MILES, and NEUTRAL. If the API input is in meters, an explicit conversion to kilometers is:

~~~java
double radiusMeters = 1500.0;

Distance radius = new Distance(
        radiusMeters / 1000.0,
        Metrics.KILOMETERS);
~~~

This converts the radius unit, not the center coordinates. [Metrics 3.5.1](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/geo/Metrics.java)

### 6.4. Limits of constructor validation

Circle checks that center and radius are non-null and that the radius value is non-negative. A radius of 0 is permitted by the type, though a business API may choose to require greater than 0.

The application still needs to check for finite values and maximum bounds when appropriate. Do not treat "the constructor threw no error" as complete query-region validation. [Circle 3.5.1 source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/geo/Circle.java)

Do not compute Euclidean distance on two longitude/latitude values and call the result kilometers. Keep the spatial model consistent from stored data through backend operators.

## 7. Polygon: vertices must be ordered

Example of a trapezoidal region in a local coordinate system:

~~~java
import java.util.List;

import org.springframework.data.geo.Point;
import org.springframework.data.geo.Polygon;

Point a = new Point(0.0, 0.0);
Point b = new Point(6.0, 0.0);
Point c = new Point(5.0, 4.0);
Point d = new Point(1.0, 4.0);

Polygon serviceArea = new Polygon(List.of(a, b, c, d));
~~~

The order A → B → C → D describes the perimeter path. Connecting the same set of points in a different order can produce a different shape or self-intersect.

You can use the constructor taking the first three Points plus varargs for subsequent points:

~~~java
Polygon sameSequence = new Polygon(a, b, c, d);
~~~

getPoints and iterator allow reading the point sequence. Do not use Collections.sort on vertices to "normalize" a polygon: sorting by x or y can alter the edges.

### 7.1. Creating an object does not mean the polygon is valid

The Polygon(List) constructor in version 3.5.1 checks that the list and each element are non-null and retains an unmodifiable copy of the list. It does not automatically check for at least three vertices, area, self-intersection, or full topology rules.

The varargs constructor requires the caller to supply the first three points by signature, yet that still does not prove the three points are distinct or non-collinear. [Polygon 3.5.1 source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/geo/Polygon.java)

A business region policy typically needs to check:

- Enough distinct vertices.
- Every coordinate is valid in the active coordinate system.
- No degenerate edges or area outside the contract.
- No self-intersection if only simple polygons are supported.
- Ring-closure and winding-order rules required by the format/backend.
- Limits on vertex count and complexity.

Do not write a few comparisons and call it a complete geometry validator for all coordinate systems. For complex topology, use a suitable geometry library and test against the actual backend.

### 7.2. Ring closure is not a universal automatic behavior

In the List.of(a, b, c, d) example, Commons Polygon's list contains the four passed points; it does not automatically append a at the end.

The target representation may require otherwise. The adapter must transform explicitly rather than assuming every Polygon type shares the same rule.

Polygon equality in the illustrated version is based on the point list. Two sequences with a rotated starting vertex or reversed orientation can describe the same geometric region yet not be considered equal Java values under that comparison.

If you need cache keys or geometric equivalence comparison, establish an appropriate normalization policy.

## 8. Distinguishing shapes, operations, and boundary conditions

A region can be used for different questions:

| Intent | Question |
| --- | --- |
| Contains a point | Is the point inside the region? |
| Completely within region | Does the entire candidate shape lie inside the region? |
| Intersects | Do the two shapes share an intersection? |
| Near a point | Is the distance within threshold, and is sorting by proximity needed? |

Do not confuse these intents just by changing parameter types. Within, intersects, and near are distinct query semantics, whereas Commons classes primarily describe input values.

For the trapezoidal polygon in the previous section, its bounding Box might span from (0, 0) to (6, 4). The point (0.5, 3.8) lies inside that Box yet outside the trapezoid under the chosen planar model.

Therefore, using a bounding box for coarse pre-filtering is not equivalent to performing an exact polygon check. If the backend or query design uses two stages, retain the final geometric check when the business requires it.

### 8.1. Points on boundaries need an explicit contract

Boundary cases should be specified:

- A point directly on a Box edge.
- A point coinciding with a Polygon vertex.
- A point lying on a Polygon edge.
- A point at distance equal to the Circle radius from the center.
- Two regions touching only at a point or along an edge.

Do not assume operators with the same name across different backends share identical boundary-inclusion rules. Conclusions must be tied to the stored data type, operator, and actual geometric model.

If a business boundary has a tolerance, that tolerance must be defined in terms of the data's units and purpose, not an arbitrary epsilon applied to every comparison.

## 9. Input validation helper for a specific policy

The following example chooses three policies:

1. Geographic points accept longitude/latitude within defined value ranges.
2. Local Boxes are normalized to min/max and must have positive area.
3. Geographic search areas have a radius greater than 0 and at most 50 km.

The 50 km cap is a decision of the example API, not a limitation of Circle.

~~~java
package com.example.geo;

import java.util.Objects;

import org.springframework.data.geo.Box;
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;

public final class GeoInputs {

    private GeoInputs() {
    }

    public static Point wgs84(
            double longitude, double latitude) {

        requireFinite(longitude, latitude);

        if (longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException(
                    "Longitude out of allowed range");
        }

        if (latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException(
                    "Latitude out of allowed range");
        }

        return new Point(longitude, latitude);
    }

    public static Box localBox(Point first, Point second) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");

        requireFinite(
                first.getX(), first.getY(),
                second.getX(), second.getY());

        double minX = Math.min(first.getX(), second.getX());
        double minY = Math.min(first.getY(), second.getY());
        double maxX = Math.max(first.getX(), second.getX());
        double maxY = Math.max(first.getY(), second.getY());

        if (minX == maxX || minY == maxY) {
            throw new IllegalArgumentException(
                    "Box must have positive width and height");
        }

        return new Box(
                new Point(minX, minY),
                new Point(maxX, maxY));
    }

    public static Circle geographicCircle(
            double longitude, double latitude, double radiusKm) {

        requireFinite(radiusKm);

        if (radiusKm <= 0 || radiusKm > 50) {
            throw new IllegalArgumentException(
                    "Radius must be in range (0, 50] km");
        }

        return new Circle(
                wgs84(longitude, latitude),
                new Distance(radiusKm, Metrics.KILOMETERS));
    }

    private static void requireFinite(double... values) {
        for (double value : values) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(
                        "Coordinates and radius must be finite numbers");
            }
        }
    }
}
~~~

The wgs84 helper validates input against the contract; it does not transform another coordinate system into WGS 84. The caller must still know which system the data source actually uses.

localBox should not be used to handle longitude regions crossing the antimeridian. Because Point carries no context, the helper cannot detect when a local Point has been swapped for a geographic Point. In applications with multiple coordinate spaces, add types or context strong enough to prevent accidental misuse.

The code above does not include a topology validator for Polygon. That part must be designed around the region types the application permits, rather than creating the impression that a vertex-count check is enough.

## 10. Commons types and GeoJSON are two distinct layers

A GeoJSON Point can look like:

~~~json
{
  "type": "Point",
  "coordinates": [106.7, 10.8]
}
~~~

This is not a promise that serializing a Commons Point with any mapper will automatically produce JSON like the above.

A GeoJSON Polygon contains rings; a ring requires at least four positions with the last position matching the first. Circle and Box are not standalone GeoJSON geometry types. A Commons Box is also not identical to GeoJSON's bbox field. [GeoJSON geometry rules](https://www.rfc-editor.org/rfc/rfc7946.html)

The application must distinguish:

| Value in Java | Target representation that may be needed |
| --- | --- |
| Commons Point | An x/y pair per mapping, or GeoJSON Point when adapter supports it |
| Commons Box | Rectangular query region, not implicitly a GeoJSON geometry |
| Commons Circle | Center/radius query or a custom-designed region representation |
| Commons Polygon | Vertex list; adapter may need to close the ring and format for target |

Commons' Polygon in this article only provides a list of points; it does not provide a full model for multiple rings, holes, or multi-polygons.

If you approximate a Circle with a Polygon to transfer across a format, the vertex count and approximation error become part of the design. Do not call it an exact geometry-preserving conversion.

Module-specific types, such as GeoJsonPoint or GeoJsonPolygon in Spring Data MongoDB, have different contracts from shared types. Verify the exact type, package, and representation accepted by the backend.

## 11. Example in a supporting module: MongoDB

Spring Data MongoDB supports spatial queries with Near and Within. The module documentation illustrates Within with Box, Circle, and Polygon. This is a capability of the MongoDB module, not a guarantee from CrudRepository across all stores. [Spring Data MongoDB Query methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html)

Suppose Store is a mapped document with a location property using an appropriate representation:

~~~java
import java.util.List;

import org.springframework.data.geo.Box;
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Polygon;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface StoreRepository
        extends MongoRepository<Store, String> {

    List<Store> findByLocationWithin(Box area);

    List<Store> findByLocationWithin(Circle area);

    List<Store> findByLocationWithin(Polygon area);
}
~~~

The snippet shows signatures according to the module's features. For proper execution, verify:

- Which type the location property is actually stored as.
- Whether the query uses an appropriate planar or geographic model.
- That radius/metric is converted to the unit expected by the operator.
- That the required spatial index has been properly created.
- That fixtures follow the same coordinate conventions as the query region.

In particular, a Circle carrying a kilometer Distance does not prove every Within path will have the exact geographic distance semantics you need. You must inspect the generated query and backend results.

In MongoDB, legacy coordinate pairs, GeoJSON, and spatial operators differ in representation, distance behavior, and indexing. Do not merely change Java types and assume stored data is compatible.

### 11.1. When using other stores

| Platform | What to verify before use |
| --- | --- |
| Spring Data MongoDB | Representation, Within/Near operators, metrics, and proper indexes |
| JPA/SQL with spatial extensions | Provider/database geometry types and supported query paths |
| JDBC/R2DBC | Column mapping, converters, or custom queries for the backend |
| A store with dedicated GEO commands | The shapes and operations actually provided by the module |
| Application memory | Geometric algorithm/engine and units used |

Do not declare findByLocationWithin on an arbitrary repository and treat the presence of that method in source code as proof that the backend supports it.

If the module lacks a direct abstraction for the required query style, a custom repository fragment or query adapter may be needed. Keep clear what is shared and what is store-dependent.

## 12. Testing the application's coordinate and unit policies

JUnit 5 example for GeoInputs:

~~~java
package com.example.geo;

import org.junit.jupiter.api.Test;
import org.springframework.data.geo.Box;
import org.springframework.data.geo.Circle;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GeoInputsTest {

    @Test
    void keepsLongitudeInXAndLatitudeInY() {
        // Both numbers lie within latitude bounds;
        // a range check alone cannot detect swapped axes.
        Point point = GeoInputs.wgs84(20.1, 40.2);

        assertEquals(20.1, point.getX(), 1e-12);
        assertEquals(40.2, point.getY(), 1e-12);
    }

    @Test
    void normalizesLocalBoxCorners() {
        Box box = GeoInputs.localBox(
                new Point(6, 4),
                new Point(0, 0));

        assertEquals(new Point(0, 0), box.getFirst());
        assertEquals(new Point(6, 4), box.getSecond());
    }

    @Test
    void keepsKilometerMetricOnCoverage() {
        Circle circle = GeoInputs.geographicCircle(
                106.7, 10.8, 5.0);

        assertEquals(5.0,
                circle.getRadius().getValue(), 1e-12);
        assertEquals(Metrics.KILOMETERS,
                circle.getRadius().getMetric());
    }

    @Test
    void rejectsInvalidOrNonFiniteInput() {
        assertThrows(IllegalArgumentException.class,
                () -> GeoInputs.wgs84(106.7, 100.0));

        assertThrows(IllegalArgumentException.class,
                () -> GeoInputs.wgs84(Double.NaN, 10.8));

        assertThrows(IllegalArgumentException.class,
                () -> GeoInputs.geographicCircle(
                        106.7, 10.8, Double.POSITIVE_INFINITY));

        assertThrows(IllegalArgumentException.class,
                () -> GeoInputs.geographicCircle(
                        106.7, 10.8, 50.1));

        assertThrows(IllegalArgumentException.class,
                () -> GeoInputs.localBox(
                        new Point(0, 0), new Point(0, 4)));
    }
}
~~~

These tests protect the application's choices regarding axes, min/max normalization, and radius limits. They do not prove that a Circle is queried geographically accurately by the backend.

Code snippets in this article are design and testing illustrations, not confirmation of having run successfully in a specific environment.

### 12.1. Integration tests must include discriminating points

A useful fixture set:

| Fixture | Goal |
| --- | --- |
| Point clearly inside region | Proves the query path finds valid data |
| Point clearly outside region | Detects wrong radius or overly broad region |
| Point inside bounding Box but outside Polygon | Detects bounding-box-only filtering |
| Point on edge and at vertex | Verifies boundary rules |
| Coordinates valid under both axis orders | Detects swapped longitude/latitude mapping |
| Two significantly different radii | Detects wrong units |
| Degenerate or self-intersecting region | Verifies rejection/normalization policy |
| Region near antimeridian when API supports it | Verifies special geographic semantics |
| Data belonging to another tenant | Ensures spatial query still enforces authorization scope |

Verify the persisted representation, actual query, and returned ID set. A mock repository returning a canned list does not test converters or spatial operators.

For distance cases, choose data and thresholds meaningful under the backend model. Do not place all fixtures right near the boundary and then use a large tolerance to make results pass.

## 13. Persistence and data exchange must preserve full semantics

Spatial data may need information beyond the Commons object itself:

| Content | Example |
| --- | --- |
| Coordinate space | Internal warehouse plane or longitude/latitude |
| Axis order | x/y or longitude/latitude per contract |
| Units | Local meters, degrees, or kilometers for radius |
| Representation | Coordinate pair, GeoJSON, or database geometry type |
| Precision and tolerance | According to location or measurement needs |
| Source/timestamp | Where and when location was recorded if business requires |

Two equal coordinates originating from two different coordinate spaces are not automatically the same location.

For a center-and-radius search API, a DTO can choose an explicit shape:

~~~json
{
  "center": {
    "longitude": 106.7,
    "latitude": 10.8
  },
  "radius": {
    "value": 5,
    "unit": "km"
  }
}
~~~

This is an application-designed payload, not a GeoJSON Circle.

Do not use toString of Point, Circle, or Polygon as a persistence format or long-term HTTP contract. Default getters or serializers also do not substitute for explicitly deciding the data contract.

If using Spring Data Jackson modules, enable the proper integration and test the mapper/converter actually in use. Round-trip serialization of the object alone is not enough to prove the store understands the coordinate system or operators.

## 14. Query cost, result limits, and access control

Shapes are only input values; a geometrically valid region can still produce an overly broad query.

A search API should define:

- Business limits on radius or region extent.
- Limits on Polygon vertex count and complexity.
- Result limits, pagination, or module-supported continuation mechanisms.
- Whether total result count is needed or only the next slice.
- Whether sorting by distance or another business sort is required.
- Tenant/permission scope accompanying the spatial predicate.

Within does not automatically mean "return nearest first". If proximity or distance in results is needed, choose the query path and result type appropriate to the module.

Do not load all stores and filter in Java just because you have Point and Polygon, unless the data scale and cost of that design have been explicitly chosen.

Query by Example does not automatically turn a Point inside a probe into a proximity or containment query. Use the store's actual query capabilities rather than inferring from type names.

A projection returning only ID and name can reduce data exposed by the API, but it will not fix a wrong spatial predicate or a query missing authorization bounds.

## 15. Common mistakes

| Symptom | Possible cause |
| --- | --- |
| Locations appear far from intended spot | Swapped longitude/latitude or wrong coordinate system |
| Small radius returns results across a wide area | Wrong unit or metric misunderstood by adapter |
| Reversed-corner Box produces unexpected results | Relied on normalization the constructor does not do |
| Polygon constructs fine but backend rejects it | Insufficient valid vertices, self-intersection, or wrong representation |
| Point inside Box not returned by Polygon query | Bounding box is larger than Polygon region |
| Two Polygons covering same area return equals false | Different vertex sequence, winding, or starting point |
| Circle accepted but no suitable query | Module does not support the declared query path |
| JSON has x/y while backend expects coordinates | Confused Java representation with target format |
| Within results not ordered by proximity | Confused region predicate with nearest query |
| Fails only on real data | Tests bypassed store mapping, indexes, and engine |

When diagnosing, explicitly verify the coordinate system, units, representation type, and operators used. Do not look only at double values and conclude that the Commons class "calculated wrong".

## 16. Self-check

1. What information does Point hold and what metadata does it lack to identify a coordinate system on its own?
2. When using longitude/latitude per the contract in this article, which values correspond to x and y?
3. Why does Circle(point, 5) not automatically mean a 5 km radius?
4. Does Box automatically swap two corners into min/max? When is min/max normalization geographically wrong?
5. Is the Polygon(List) constructor sufficient to confirm a valid business polygon?
6. Why shouldn't Polygon vertices be sorted by x to normalize them?
7. How can GeoJSON Polygon and Commons Polygon differ in ring-closure rules?
8. Why does a test constructing the object not prove the backend queries accurately?
9. Does a Within query automatically return results ordered by distance?
10. What conditions must be preserved when combining a spatial region with tenant scope and pagination?

Point, Box, Circle, and Polygon provide a shared value vocabulary for expressing locations and regions. They work effectively when coordinate systems, units, validation, and query semantics are defined end-to-end from input through each module's mapping and backend.
