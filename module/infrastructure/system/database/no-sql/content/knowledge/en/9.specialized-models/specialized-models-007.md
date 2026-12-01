# Spatial Data and Location-Based Query Patterns in NoSQL

Many systems need to know not only **what an object is**, but also **where it is**, **what is nearby**, **which zone it falls inside**, and **whether it intersects a route or region**. Delivery apps find drivers near pickup points, IoT platforms check whether devices remain inside managed zones, map apps locate nearby stores, and logistics platforms handle such queries constantly.

**Spatial/geospatial data** represents the position and shape of objects. **Spatial queries** use geometric relationships or distances to find matching objects. In NoSQL, this capability can live inside a document database, a search engine, a key–value store with geo indexes, or a specialized engine.

One point to keep in mind from the start: storing two fields `latitude` and `longitude` is merely **storing coordinates**. To find nearest points or evaluate point-in-polygon efficiently, you also need **geometry types, a coordinate reference system, spatial indexes, and accurate query semantics**.

This lesson uses service stations and operating zones on a map as examples, and demonstrates common queries using MongoDB syntax.

## 1. What Problems Does Spatial Data Solve?

Suppose a car-rental platform manages stations and allowed pickup/drop-off zones. The questions below all involve location, yet they represent different mathematical operations:

| Business question | Query type | Minimum required data |
| --- | --- | --- |
| “Are there any stations within 2 km of me?” | **Radius search** (*within-distance*) | User point, station points, distance unit |
| “Which station is closest to me?” | **Nearest neighbor** (*kNN*) | Query point and candidate point set |
| “Which stations lie inside this district or service zone?” | **Point-in-polygon** | Station points, zone boundary |
| “Does this vehicle route cross a restricted zone?” | **Geometric intersection** (*intersects*) | Route geometry, restricted zone polygon |
| “Did a vehicle just leave the rental zone?” | **Time-aware geofencing** | Stream of location updates, zones, and prior state |
| “How long will a driver take to reach pickup?” | **Road-network routing** | Start/end locations, road graph, speeds, traffic rules |
| “Which points fall into the same map cell?” | **Spatial bucketing** | Points and a grid system like geohash/H3 |

Two stations may sit 500 meters apart **as the crow flies** yet require a 3 km detour by road. Therefore, radius queries on the Earth's surface **do not replace** road-routing or travel-time engines.

## 2. Common Geometry Types

Spatial data can be represented using different **geometries**. In document models, a widely used representation is **GeoJSON**.

| Geometry | What it represents | Application example |
| --- | --- | --- |
| **Point** | A single location | Charging station, device, current vehicle position |
| **MultiPoint** | A set of locations in one object | Survey checkpoints |
| **LineString** | A path connecting ordered points | Route, recorded trajectory |
| **MultiLineString** | Multiple paths | Segments of a transit network |
| **Polygon** | A closed-boundary region, possibly with holes | Delivery zone, restricted area |
| **MultiPolygon** | Multiple disjoint or composite regions | Multiple service areas for one unit |
| **GeometryCollection** | Mixed set of geometries | Map objects sharing metadata |

Example of a station point:

~~~json
{
  "type": "Point",
  "coordinates": [106.7000, 10.7760]
}
~~~

Example of a route passing through three coordinates:

~~~json
{
  "type": "LineString",
  "coordinates": [
    [106.6990, 10.7750],
    [106.7040, 10.7800],
    [106.7100, 10.7850]
  ]
}
~~~

Example of a simple rectangular zone:

~~~json
{
  "type": "Polygon",
  "coordinates": [
    [
      [106.6950, 10.7730],
      [106.7110, 10.7730],
      [106.7110, 10.7880],
      [106.6950, 10.7880],
      [106.6950, 10.7730]
    ]
  ]
}
~~~

In GeoJSON, `Polygon.coordinates` is an **array of rings**. The outer ring defines the region boundary; subsequent rings can define interior holes. **The last coordinate of every ring must repeat the first to close the ring.** Coordinate winding order also follows GeoJSON rules; preserve ring orientation and semantics when converting formats.

### 2.1. Coordinates Are Not Street Names or Addresses

An address like “10 Street A, Ward B” is an administrative/natural-language description; geometric position is coordinates. Two separate processes bridge them:

- **Geocoding:** converts text addresses into coordinates or geometries, usually via an address dataset service.
- **Reverse geocoding:** takes coordinates and finds nearby addresses or landmarks.

Geocoding may not pinpoint exact building entrances, and addresses change with administrative updates. Store **well-defined coordinates** and **display addresses** as separate attributes when both are needed.

## 3. Coordinate Systems: Essential to Avoid Wrong Results

### 3.1. Longitude and Latitude

Map locations commonly use **longitude** and **latitude**.

- Longitude typically spans −180° to +180°.
- Latitude typically spans −90° to +90°.
- In **GeoJSON under WGS 84**, coordinate order is **[longitude, latitude]**.

~~~json
{
  "type": "Point",
  "coordinates": [106.7000, 10.7760]
}
~~~

In this example, **106.7000 is longitude** and **10.7760 is latitude**. Many UIs display positions as “latitude, longitude,” whereas GeoJSON uses “longitude, latitude.” Swapping the two puts points on the wrong continent or produces invalid coordinates.

Some positions or 3D geometries carry a third element such as elevation, yet **never assume** spatial indexes or distance operators use elevation. Most geospatial queries operate on a 2D plane or 2D sphere.

### 3.2. CRS, WGS 84, and Planar Coordinates

A **Coordinate Reference System (CRS)** defines how coordinate numbers map onto locations on Earth or a plane.

- **WGS 84 / EPSG:4326:** widely used to express longitude–latitude coordinates.
- **Projected coordinate systems** such as Web Mercator (EPSG:3857): map positions onto a flat plane; units may be planar meters, yet map distance **does not equal** true ground distance at every latitude.
- **Local coordinate systems:** suitable for engineering measurements over small regions when the right projection is chosen.

**Never compute meters by taking differences of longitude/latitude and applying Euclidean distance directly.** The physical length of one degree of longitude shrinks with latitude, and latitude–longitude units are **angular degrees**, not meters.

For point data across a city or multiple countries, check how the database computes distances on Earth and which unit each operator returns. When high geodetic accuracy is needed, ellipsoidal models, appropriate projections, and specialized GIS software may be required.

### 3.3. Straight-Line (Great-Circle) Distance

A common approximation for distance on a sphere is the **Haversine** formula:

\[
a = \sin^2\left(\frac{\Delta\varphi}{2}\right)
  + \cos(\varphi_1)\cos(\varphi_2)
    \sin^2\left(\frac{\Delta\lambda}{2}\right)
\]

\[
d = 2R\arcsin(\sqrt{a})
\]

Where \(\varphi\) is latitude, \(\lambda\) is longitude **converted to radians**, and \(R\) is the assumed sphere radius. This gives **great-circle spherical distance**, not driving distance, and remains an approximation relative to the true ellipsoid.

In MongoDB applications using GeoJSON and a `2dsphere` index, prefer the database's native geospatial operators rather than fetching every point and running Haversine in application code.

## 4. Storing Spatial Data in NoSQL

A service station document can hold both business metadata and geometry:

~~~json
{
  "_id": "station-A",
  "name": "Station A",
  "category": "charging",
  "active": true,
  "capacity": 8,
  "location": {
    "type": "Point",
    "coordinates": [106.7000, 10.7760]
  }
}
~~~

The `location` field is a **nested object** formatted as a GeoJSON Point. `capacity` serves business logic without directly affecting location. Thanks to the document model, a single record combines spatial and non-spatial attributes.

Spatial data does not have to be GeoJSON:

- Some engines store geometries in internal structs or specialized binary formats.
- Key–value stores may offer **geospatial commands** and point indexes.
- Search engines can manage **geo_point** or **geo_shape** fields.
- Some systems use **geohashes or spatial cell IDs** as partition keys before geometric filtering.

Across all of them, distinguish **semantically exact geometry** from **strings/codes used for lookup or partitioning**. A geohash cell alone does not exactly represent an arbitrary business polygon.

## 5. Spatial Indexes: Why Are They Necessary?

With 10 million stations, asking “which stations lie within 2 km of me?” must not force the application to download 10 million coordinates and check them one by one. A **spatial index** narrows the candidate set before exact spatial checks run.

Unlike 1D B-trees for ordered scalars, geographic data has two or more dimensions. Common indexing structures include:

| Mechanism | Idea | Boundaries to understand |
| --- | --- | --- |
| **R-tree / R*-tree** | Groups geometries into minimum bounding boxes | Supports range and intersection filtering; candidates may need exact geometry checks |
| **Quad-tree** | Recursively subdivides space into smaller quadrants | Fits certain hierarchical spatial lookups |
| **Geohash** | Encodes regions into precision-graded strings | Handy for prefixes, sharding, or nearby candidates; has cell-edge boundary effects |
| **S2** | Subdivides a sphere into hierarchical cells | Supports spherical geometry and cell-based indexing |
| **H3** | Partitions space into mostly hexagonal cells by resolution | Useful for aggregation, bucketing, and candidate lookup; cells do not match exact borders |
| **MongoDB 2dsphere** | Spherical geographic index supporting GeoJSON | Used with MongoDB's geospatial query operators |

Different databases use different algorithms. Spatial indexes usually retrieve a **candidate set**, after which the engine verifies exact geometric predicates, metadata filters, or access permissions.

### 5.1. Edge Effects with Spatial Grid Cells

Suppose a 500 m radius straddles the boundary between two geohash cells. Querying only the cell containing the center point can **miss nearby points in the adjacent cell**.

A sound strategy usually includes:

1. Find **all cells** that could intersect the query region.
2. Fetch candidates from those cells.
3. **Re-filter using exact geometry or true distance.**
4. Apply remaining business filters and sorting.

Expanding too few neighbor cells causes **false negatives** (missed points). Fetching many cells without exact re-filtering causes **false positives** (points outside the region). Grid resolution must balance cost against correctness.

## 6. Location Query Types: From Nearby Points to Complex Regions

### 6.1. Radius Query: All Points Within a Distance

Given center P and radius r, find points Q satisfying:

\[
distance(P,Q) \le r
\]

Use case: find charging stations within 2 km. Results may be empty or contain thousands of points. Add `limit`, pagination, or `active = true` filters if the UI cannot display everything.

**Radius is not result count.** “Within 2 km” can return many points; “5 nearest points” may include points farther than 2 km unless paired with a distance cap.

### 6.2. Nearest-Neighbor Query: k Closest Points

A **kNN** query returns the k points with smallest distance from a query point under a chosen criterion—for example, “the 10 nearest active stations.”

A good index and algorithm support distance-ordered retrieval. However, if results must also pass low-selectivity attribute filters, inspect the execution plan: many close candidates may be discarded as inactive or lacking the requested service type.

In many production systems, spatial distance is only the **initial candidate filter**, followed by ranking on capacity, price, opening hours, or travel time.

### 6.3. Point-in-Polygon: Points Inside a Region

Given polygon G, find points P inside G according to the engine's boundary semantics.

Delivery zones, for example, are rarely circles: they follow administrative borders or custom polygons drawn on a map.

~~~text
        SERVICE ZONE
      ┌────────────────┐
      │  A ●       ● B │
      │                │
      │       ● C      │
      └────────────────┘
                            ● D (outside zone)
~~~

For polygons with holes, a point inside the outer ring yet inside an **exclusion hole** must follow polygon semantics (typically excluded from the selected area).

### 6.4. Within, Contains, Intersects, Touches

Common geometric relationships:

| Relationship | Question | Example |
| --- | --- | --- |
| **Within** | Is geometry A inside geometry B? | Stations inside a managed zone |
| **Contains** | Does geometry A contain geometry B? | Which service zone encloses a point |
| **Intersects** | Do two geometries share any portion? | Does a route cross a restricted area? |
| **Disjoint** | Do two geometries not intersect? | Non-overlapping regions |
| **Touches** | Do they touch only at boundaries topologically? | Two adjacent districts |
| **Overlaps** | Do they share area without one containing the other? | Two partially overlapping delivery zones |

Not every NoSQL engine supports all topological predicates. Check how the engine handles **points directly on a boundary**, floating-point precision, and invalid geometries. Some engines evaluate geometry on a sphere; others use a flat plane.

### 6.5. Bounding Box: Rectangular Area Filtering

A **bounding box** is defined by min/max coordinate bounds along each axis. It is typically fast and simple for selecting candidates inside a map viewport.

~~~text
minLon, minLat ┌──────────────────────┐ maxLon, maxLat
               │         ●            │
               │  ●                   │
               │               ●      │
               └──────────────────────┘
~~~

A bounding box is an **enclosing rectangle**; if the true zone is a concave polygon, a bounding-box check can pick up points outside the polygon. Follow up with exact geometry filtering whenever true boundaries matter.

Additionally, longitude/latitude bounding boxes must handle regions crossing the **180° meridian**, where longitude intervals wrap across −180°/+180°.

### 6.6. Route Intersection and Path Queries

Given a **LineString** representing a trajectory or planned route, ask “does this path intersect a restricted zone?” The query must evaluate the full path geometry, not just its start and end points.

Even when both endpoints lie outside the zone, **the middle segment can cut right through it**. Checking only endpoints misses this case.

Also distinguish straight geometric segments connecting coordinates from **actual paths over a road network**. Drivable distances, turn restrictions, and peak traffic require road-network data and routing algorithms.

## 7. MongoDB Practice: Creating Point Data with a 2dsphere Index

Use `mongosh` and a dedicated database `nosql_geo_lab`. The locations below are **hypothetical test points for practicing queries**, with illustrative coordinates in Ho Chi Minh City; they do not represent real businesses or stations.

These commands reset the `stations` collection in the lab database. Do not run them on a collection holding real data.

~~~javascript
const geoLab = db.getSiblingDB("nosql_geo_lab");

geoLab.stations.drop();

geoLab.stations.insertMany([
  {
    _id: "station-A",
    name: "Station A",
    category: "charging",
    active: true,
    capacity: 8,
    location: {
      type: "Point",
      coordinates: [106.7000, 10.7760]
    }
  },
  {
    _id: "station-B",
    name: "Station B",
    category: "charging",
    active: true,
    capacity: 4,
    location: {
      type: "Point",
      coordinates: [106.7065, 10.7801]
    }
  },
  {
    _id: "station-C",
    name: "Station C",
    category: "parking",
    active: true,
    capacity: 20,
    location: {
      type: "Point",
      coordinates: [106.7190, 10.7920]
    }
  },
  {
    _id: "station-D",
    name: "Station D",
    category: "charging",
    active: false,
    capacity: 2,
    location: {
      type: "Point",
      coordinates: [106.6970, 10.7850]
    }
  }
]);

// Geospatial index supporting spherical GeoJSON queries.
geoLab.stations.createIndex({ location: "2dsphere" });
~~~

Creating an index is essential when querying large datasets. In MongoDB, a `2dsphere` index supports spherical geometry queries; index requirements and behavior vary by operator and geometry type. This example stores a valid `location` field in all four documents.

### 7.1. Radius Query with $near

Goal: find **active** stations near [106.7010, 10.7770], within at most 2,000 meters:

~~~javascript
const currentPosition = {
  type: "Point",
  coordinates: [106.7010, 10.7770]
};

geoLab.stations.find(
  {
    active: true,
    location: {
      $near: {
        $geometry: currentPosition,
        $maxDistance: 2000
      }
    }
  },
  {
    name: 1,
    category: 1,
    capacity: 1,
    location: 1
  }
).limit(10).toArray();
~~~

With GeoJSON Point and `2dsphere`, `$maxDistance` in this example is interpreted in **meters**. `$near` sorts matching documents from nearest to farthest. `limit(10)` caps the number of returned documents; it does not mean the database found 10 stations.

The predicate `active: true` excludes station D even though D may be close to the query point. Because `station-C` sits farther than the first two stations, it may fall outside the 2 km radius; observe MongoDB's actual output rather than guessing distances visually.

If you only need “within radius” without distance sorting, other spatial query operators tailored to circles/regions may apply; choose based on engine capabilities and performance.

### 7.2. Finding the k Nearest Stations with Distances

One approach uses the `$geoNear` aggregation stage:

~~~javascript
geoLab.stations.aggregate([
  {
    $geoNear: {
      near: {
        type: "Point",
        coordinates: [106.7010, 10.7770]
      },
      key: "location",
      distanceField: "distanceMeters",
      spherical: true,
      maxDistance: 2000,
      query: {
        active: true
      }
    }
  },
  {
    $project: {
      name: 1,
      category: 1,
      capacity: 1,
      distanceMeters: { $round: ["$distanceMeters", 0] }
    }
  },
  { $limit: 3 }
]).toArray();
~~~

`$geoNear` outputs a computed distance field and sorts results nearest-first. `distanceField` is a user-chosen field name. In many MongoDB versions, `$geoNear` must be the **first stage in the pipeline** and requires a suitable spatial index; the example places it first.

This is a **radius-bounded kNN** query: return at most 3 matching stations within 2 km. Removing `maxDistance` allows farther points as long as they satisfy the filters. With diverse point populations, indexes and selectivity also affect latency.

### 7.3. Finding Stations Inside a Polygon

Create a hypothetical service zone:

~~~javascript
const serviceZone = {
  type: "Polygon",
  coordinates: [[
    [106.6950, 10.7730],
    [106.7110, 10.7730],
    [106.7110, 10.7880],
    [106.6950, 10.7880],
    [106.6950, 10.7730]
  ]]
};

geoLab.stations.find(
  {
    location: {
      $geoWithin: {
        $geometry: serviceZone
      }
    }
  },
  {
    name: 1,
    active: 1,
    location: 1
  }
).toArray();
~~~

On the sample data, **A, B, and D** have coordinates inside the declared rectangle; **C** lies outside. Because this query **does not filter `active`**, D can still appear even though it is inactive.

To return only active stations inside the zone, add `active: true` alongside `location`. The containment predicate and the status predicate are **two independent conditions** combined by the query's implicit AND.

### 7.4. Combining Spatial and Business Predicates

For example, find **active** charging stations with at least 5 ports inside the zone:

~~~javascript
geoLab.stations.find({
  category: "charging",
  active: true,
  capacity: { $gte: 5 },
  location: {
    $geoWithin: {
      $geometry: serviceZone
    }
  }
}).toArray();
~~~

In the sample dataset, Station A satisfies every predicate. B has `capacity = 4` so it fails the threshold; D has `active = false`; C has a different category and sits outside the zone.

Real applications may add attributes like **currently available** ports, charger type, update timestamp, and validity window. Fast-changing attributes need an update strategy that avoids stale caches.

## 8. Line Geometry and Region Intersection Queries

Create a collection storing routes as `LineString`s:

~~~javascript
geoLab.routes.drop();

geoLab.routes.insertMany([
  {
    _id: "route-1",
    name: "Route 1",
    path: {
      type: "LineString",
      coordinates: [
        [106.6900, 10.7800],
        [106.7000, 10.7800],
        [106.7150, 10.7800]
      ]
    }
  },
  {
    _id: "route-2",
    name: "Route 2",
    path: {
      type: "LineString",
      coordinates: [
        [106.7200, 10.7900],
        [106.7250, 10.7950]
      ]
    }
  }
]);

geoLab.routes.createIndex({ path: "2dsphere" });

geoLab.routes.find({
  path: {
    $geoIntersects: {
      $geometry: serviceZone
    }
  }
}).toArray();
~~~

**route-1** crosses the polygon so it intersects the zone; **route-2** lies outside the sample zone. `$geoIntersects` evaluates **geometric intersection**. It does not decide whether the route is permitted to enter that zone; travel permission is a **business rule** combining restricted-zone metadata, vehicle class, and time schedules.

If a real road curves or follows dense GPS breadcrumbs, include enough vertices to capture the intended geometry. Just two endpoints **cannot** accurately represent a real route with turns.

### 8.1. Reverse Lookup: Finding Zones Containing a Point

A system may manage many zones and need to know which zone contains a device's position. Store polygons in a `zones` collection:

~~~javascript
geoLab.zones.drop();

geoLab.zones.insertOne({
  _id: "zone-1",
  name: "Test Service Zone",
  geometry: serviceZone
});

geoLab.zones.createIndex({ geometry: "2dsphere" });

const devicePoint = {
  type: "Point",
  coordinates: [106.7000, 10.7760]
};

geoLab.zones.find({
  geometry: {
    $geoIntersects: {
      $geometry: devicePoint
    }
  }
}).toArray();
~~~

This is a **point-against-polygon-collection query**, the inverse of storing station points and passing a polygon into `$geoWithin`. Both answer geometric containment questions, yet **which entity is stored and indexed** differs.

In practice, one point can lie inside **multiple zones simultaneously** (e.g., district, city, delivery zone, pricing tier). The system must define tie-breaking rules for overlaps: pick the smallest zone, highest priority, or return all matches.

## 9. Geometric Edge Cases That Commonly Break Logic

### 9.1. Points Near Boundaries

GPS has several meters of error, and reported positions can sit right on a zone border. At such positions, “inside/outside” results can oscillate rapidly.

Do not solve this by arbitrarily inflating every polygon or measuring distances in coordinate degrees. Define **boundary semantics**, error tolerance, and policies for uncertain states.

For example, apply **buffer zones / hysteresis** to geofences: require a vehicle to travel a set distance inside before confirming “entered,” and a set distance past the outer edge before confirming “exited.” Choose thresholds matched to GPS accuracy and application goals.

### 9.2. Invalid Polygons

A polygon can suffer from:

- Unclosed rings.
- Self-intersections forming a “bow-tie.”
- Inner hole rings extending outside the outer ring.
- Wrong ring winding order or degenerate edges.
- Swapped longitude/latitude coordinates.

A JSON file that is **syntactically valid** is not necessarily **topologically valid** geometry. Before inserting critical zone data, validate geometries with a GIS library or geometry validator. Database engines may reject certain invalid shapes or handle them with engine-specific rules.

### 9.3. Zones Crossing the 180° Meridian and Near the Poles

The −180°/+180° meridian is the same line on the globe yet sits at opposite ends of the numeric axis. A rectangle from longitude 179° to −179° may denote a small patch crossing the antimeridian—or be misinterpreted as spanning almost the entire globe if mishandled.

For global datasets, handle the **antimeridian**, poles, and the engine's spherical geometry rules properly. Never apply naive planar bounding-box math universally across the globe.

### 9.4. Centroids vs. Distance to a Zone

“Near a zone” does not always mean distance to the **zone centroid**. An elongated or huge zone can have its centroid far from the query point while part of its border sits right next to the user.

If the business asks “how far to the zone boundary?”, compute distance to the zone polygon/border. If it asks “how far to the headquarters at the center?”, using the centroid is a **different business decision**.

## 10. Geofencing: Location Queries Combined with Time

A **geofence** is a spatial region used to detect when a device or vehicle **enters**, **exits**, or **dwells** inside a zone. Compared to a stateless point-in-polygon check, geofencing requires **state over time**.

Example vehicle position stream:

~~~text
08:00:00 -> outside zone
08:00:15 -> outside zone
08:00:30 -> inside zone     => may emit ENTER
08:01:00 -> inside zone
08:01:30 -> outside zone    => may emit EXIT
~~~

Processing flow:

~~~mermaid
flowchart TD
    A[Receive new location] --> B[Validate timestamp, deviceId, confidence]
    B --> C[Query zones containing point]
    C --> D[Compare with previous state]
    D --> E{Valid state transition?}
    E -->|Yes| F[Record ENTER or EXIT event]
    E -->|No| G[Update state if needed]
    F --> H[Emit idempotent event]
~~~

### 10.1. Why Not Check Each Point Independently?

Devices can resend packets on retry, deliver delayed batches, or drop GPS signals. If every sample inside a zone emitted an “ENTER” event, the app would fire dozens of duplicate alerts.

Typically you need:

1. **Device identifier** and location timestamp.
2. **Previous state** per device–zone pair.
3. **Transition rules** for outside → inside and inside → outside.
4. **Event idempotency key** so retries do not create duplicates.
5. **Noise filtering** along borders and handling for out-of-order arrivals.

One way to represent an event:

~~~json
{
  "eventId": "veh-15|zone-1|ENTER|2026-11-14T08:00:30Z",
  "deviceId": "veh-15",
  "zoneId": "zone-1",
  "eventType": "ENTER",
  "observedAt": "2026-11-14T08:00:30Z"
}
~~~

`eventId` here illustrates an idempotency key; production systems must ensure uniqueness accommodates **re-entering the same zone multiple times** at different timestamps. Timestamp alone is insufficient if events share identical timestamps or arrive out of order.

### 10.2. Storing Latest Position vs. Location History

Two distinct datasets exist:

- **Latest position:** one document per device, updated continuously and used for live maps or nearby-device lookups.
- **Location history:** many timestamped samples used to draw trajectories, analyze movement, or audit incidents.

For latest position, you might store:

~~~json
{
  "_id": "veh-15",
  "location": {
    "type": "Point",
    "coordinates": [106.7010, 10.7770]
  },
  "observedAt": "2026-11-14T08:00:30Z",
  "status": "AVAILABLE"
}
~~~

In MongoDB, store `observedAt` as an actual Date type. Late-arriving updates must not overwrite a newer position; use monotonically increasing versions/sequences or conditional updates keyed on timestamp with proper guarantees.

For huge histories, never append **unbounded GPS points** into an array inside the device's current-state document. Use time-series collections or a dedicated event store with appropriate retention policies and indexes. “Current location” queries and multi-month trajectory analytics have very different requirements.

## 11. Location Data Combined with Time Queries

Many problems are **spatiotemporal**: combining spatial and temporal predicates.

Example: “Find trips that passed through zone A **between 08:00 and 09:00** yesterday.”

Storing only one aggregate LineString for the whole day tells you the route crossed the zone, yet **not when**. Attach timestamps to individual positions or path segments, or store timestamped point events to filter the target interval.

A location record:

~~~json
{
  "_id": "veh-15|2026-11-14T08:00:30Z",
  "vehicleId": "veh-15",
  "observedAt": "2026-11-14T08:00:30Z",
  "location": {
    "type": "Point",
    "coordinates": [106.7010, 10.7770]
  }
}
~~~

Design questions to ask:

| Question | Design impact |
| --- | --- |
| Need current position or full history? | Single mutable doc vs. many timestamped points |
| Need only containment or entry/exit times too? | Spatial predicate vs. stateful event transitions |
| How late can data arrive and still be accepted? | Watermarks, versions, event recomputation policy |
| Read primarily by device or by zone? | Different index/partition layouts |
| Should history expire after a period? | TTL, time partitioning, retention policy |
| Need continuous trajectory reconstruction? | GPS sampling density, interpolation, error bounds |

A spatial index alone does not solve every time query. Evaluate **combined queries**, time filters, data partitioning, compound indexes, and read costs on your chosen platform.

## 12. Comparing NoSQL Approaches Supporting Spatial Data

“Supports GeoJSON” and “supports full geospatial queries” are two different capability levels. Before choosing a technology, verify which operators and geometry types the system actually supports.

| Technology group | Examples | Typical capabilities | What to verify |
| --- | --- | --- | --- |
| **Document database** | MongoDB | GeoJSON, `2dsphere` index, near, within, geometric intersections | Geometry rules, indexes, and operator limits |
| **Search engine** | Elasticsearch/OpenSearch | Point and shape fields, geo filters, distance scoring, combined text search | `geo_shape` semantics, freshness, and index lag |
| **Geo-enabled key–value** | Redis GEO | Stores point coordinates by key and runs radius/box queries via GEO commands | Does not natively support full polygon topology |
| **Analytical stores** | Systems using H3/S2/geohash or GIS functions | Cell-based aggregation, density analysis, batch spatial analytics | Must re-filter accurately after bucketing; geometry support varies by engine |
| **Graph DB / routing engine** | Road-network graphs | Route finding over weighted edges and turn costs | Whether a point index is needed to snap start/end vertices |

For instance, Redis provides commands such as `GEOADD` and `GEOSEARCH` to store and query **points** by radius or bounding box. That is very useful, yet you must not assume Redis GEO solves arbitrary complex polygon-intersection problems.

A platform can combine **complementary engines**: MongoDB for station locations and metadata; a search engine for name-plus-distance queries; a graph/routing engine for travel time; and a streaming pipeline for geofence events. Split responsibilities based on workload, sync cost, and consistency requirements—not a generic “NoSQL” label.

## 13. Scaling Out: Spatial Partitioning, Hot Spots, and Two-Stage Search

### 13.1. Geographic Partitioning

When distributing data across nodes, you can route using **region keys**, spatial grid cells, or composite tenant/time keys. Example:

~~~text
deviceId -> latest location
geocell  -> nearby candidate list
day      -> time partitioning for location history
~~~

These keys serve **different access paths**. If a geohash cell serves as the primary shard key, a busy city center becomes a **hot partition** while quiet rural cells sit nearly idle.

Moving devices continuously cross cell boundaries, changing partition keys or triggering frequent index moves. Balance cell resolution, padding, mobility, and read/write rates.

### 13.2. Candidates First, Ranking Second

Finding drivers near a customer rarely stops at a raw proximity query:

~~~text
Customer location
    |
    v
[1] Spatial index: drivers within initial radius
    |
    v
[2] Filter: available, matching vehicle type, eligible for trip
    |
    v
[3] Routing: estimate real road arrival time
    |
    v
[4] Rank: ETA, reliability, workload balance
    |
    v
Recommended list
~~~

Step 1 shrinks the candidate pool before expensive routing runs. The “nearest driver by straight-line distance” often differs from “earliest arriving driver.” Clearly define the **objective function** when evaluating algorithm quality and performance.

### 13.3. Global Correctness

When finding “the 10 nearest points” globally, never query only the current grid cell and return its first 10 points without proving no closer point exists in neighboring cells. Grid-based search must expand to neighboring cells until distance bounds prove optimality.

Fast candidate filtering does not guarantee **global nearest-neighbor correctness** unless pruning logic is designed rigorously.

## 14. Query Performance and Observability in MongoDB

You cannot conclude spatial queries are fast simply because a `2dsphere` index exists. Inspect execution plans and realistic workloads.

### 14.1. Inspecting a Containment Query

~~~javascript
geoLab.stations.find({
  location: {
    $geoWithin: {
      $geometry: serviceZone
    }
  }
}).explain("executionStats");
~~~

Depending on the MongoDB version, `winningPlan` displays stages involving the spatial index. Metrics to inspect:

- **`nReturned`:** final number of returned documents.
- **`totalKeysExamined`:** number of index keys scanned.
- **`totalDocsExamined`:** number of documents inspected.
- **`executionTimeMillis`:** execution time reported for explain.
- **`winningPlan`:** actual access path chosen by the optimizer.

On a four-station collection, queries are far too tiny to prove scalability. To test at scale, benchmark with realistic point distributions, varied query polygons (dense downtown vs. sparse suburbs), concurrent users, and live location update rates.

### 14.2. Measurements to Track Separately

| Workload | Metrics to measure |
| --- | --- |
| Search within 500 m / 2 km / 10 km | p50/p95/p99 latency, candidate count, docs/keys examined |
| Find 10 nearest active stations | Combined latency with status filter, actual result count |
| Point in large/complex polygon | Polygon vertex/ring count, selectivity, CPU |
| Route-zone intersection | LineString size, zone count, geometries evaluated |
| Vehicle updates at 1/sec | Write throughput, index maintenance cost, late data |
| Geofencing | Event emission lag, duplicate rate, border oscillation |
| Driver search by ETA | Geospatial filter cost vs. routing cost separately |

Also verify **result quality**: missed boundary points, false positives outside polygons, swapped coordinates, and out-of-order timestamps. Returning wrong answers quickly still fails requirements.

### 14.3. Spatial Indexes Have Write Cost

Whenever a vehicle moves, its spatial index entries may need updating. With hundreds of thousands of vehicles streaming locations continuously, write amplification, replication, and index maintenance costs grow substantially.

Strategies to consider based on requirements:

- Avoid storing unbounded GPS history inside current-state vehicle documents.
- Reduce update frequency if the business permits, without missing critical transitions.
- Separate real-time position streams from historical storage.
- Use batching and apply backpressure when emitters outpace ingestion.
- Index only fields actually queried.

Validate these strategies on representative workloads, because lowering update frequency can leave **displayed locations stale** or miss brief geofence crossings.

## 15. Designing a Location Query API

A nearby-station search API might look like:

~~~http
GET /stations/nearby?lat=10.7770&lon=106.7010&radiusMeters=2000&limit=10
~~~

Even when URL parameters use `lat` then `lon`, convert them when constructing GeoJSON:

~~~json
{
  "type": "Point",
  "coordinates": [106.7010, 10.7770]
}
~~~

The application must validate:

1. **Value bounds:** latitude in [−90, 90], longitude in [−180, 180]; all values must be finite numbers.
2. **Units:** `radiusMeters` is genuinely interpreted in meters with a sensible upper cap.
3. **Result count:** `limit` has a maximum cap so a single request cannot pull excessive points.
4. **Business filters:** station type, active status, access permissions, tenant, and eligibility rules.
5. **Freshness:** when the location was recorded; should stale positions be excluded?
6. **Result semantics:** straight-line distance, road distance, or ETA; explicit sort order.
7. **Privacy:** device coordinates can be sensitive; enforce authorization, coarsen precision if appropriate, and limit retention.

Example API response:

~~~json
{
  "origin": {
    "latitude": 10.7770,
    "longitude": 106.7010
  },
  "distanceUnit": "meter",
  "distanceType": "geodesicApproximation",
  "stations": [
    {
      "id": "station-A",
      "name": "Station A",
      "distanceMeters": 150,
      "active": true
    }
  ]
}
~~~

**`distanceMeters: 150` in this example response only illustrates the payload format**, not a live MongoDB measurement. Production APIs must return values computed by the chosen engine or algorithm, documenting distance type and rounding policy.

## 16. Common Mistakes When Handling Location Data

| Mistake | Consequence | How to prevent it |
| --- | --- | --- |
| Swapping longitude/latitude | Points land in the wrong place or fail validation | Standardize `[lon, lat]` for GeoJSON; validate bounds and examples |
| Treating coordinate degrees as meters | Radius error varies by latitude | Use unit-aware operators or proper geodetic math |
| Storing lat/lon without a spatial index | Scans massive datasets on nearby queries | Create an index matching geometry and operators |
| Querying only the current geohash cell | Misses nearby points in adjacent cells | Expand candidate cells and re-filter by exact distance |
| Substituting bbox for polygon without re-filtering | Returns points outside irregular regions | Verify exact geometry afterward |
| Checking only LineString endpoints | Misses routes cutting across a zone | Use full-geometry intersection operators |
| Treating straight-line meters as driving time | Ranks drivers inaccurately | Use routing/ETA for travel-time criteria |
| Ignoring borders and GPS noise | Geofences spam ENTER/EXIT transitions | Define boundary policies, hysteresis, confidence, and state |
| Late GPS data overwriting newer positions | Displays stale coordinates as “latest” | Enforce reliable version/sequence/timestamp checks |
| Limiting result count without capping radius | Queries scan huge areas expensively | Cap radius, region, timeouts, and throughput |
| Confusing Polygon and MultiPolygon | Drops disjoint zones or holes | Validate geometries and ring structures |
| Leaving location access unrestricted | Leaks movement history | Enforce authorization, auditing, retention, and precision limits |

## 17. Concept and Practice Exercises

### Exercise 1: Identify Query Types

Match each requirement to its spatial operation:

1. “Find the 5 stations closest to me.”
2. “Find stations inside a polygonal service zone.”
3. “Check whether a route crosses a restricted area.”
4. “Detect when a vehicle just left a lot.”
5. “Compute the fastest path through one-way streets.”

**Hint:** (1) nearest neighbor; (2) point-in-polygon / within; (3) intersects; (4) point-in-polygon combined with stateful time tracking (geofencing); (5) routing on a road graph, usually after snapping start/end locations.

### Exercise 2: Coordinate Ordering

Given a location with latitude 10.78 and longitude 106.70, write its GeoJSON Point.

**Answer:**

~~~json
{
  "type": "Point",
  "coordinates": [106.70, 10.78]
}
~~~

Writing `[10.78, 106.70]` puts 106.70 in the latitude slot, exceeding valid latitude bounds—a classic coordinate-swap bug.

### Exercise 3: Radius Bounds vs. kNN Count

An API is called with `limit = 5` and `maxDistance = 500`. Only two valid points exist within the radius. How many points should the API return?

**Hint:** Return **two points**; never pad to five by pulling points outside the radius. `limit` is an upper bound on returned results, not a minimum guarantee.

### Exercise 4: Zones and Operational State

In the MongoDB practice dataset, stations A, B, and D fall inside `serviceZone`. Adding `active: true` excludes which station?

**Hint:** **D** is excluded because `active = false`. Geometry stays the same, while business predicates alter the result.

### Exercise 5: Path Crossing a Polygon

A route's start and end points both lie outside a polygon, yet its middle segment passes straight through the zone. Is checking the two endpoints enough to decide `intersects`?

**Hint:** No. You must evaluate **the entire path geometry**; two outside endpoints do not rule out an interior intersection.

### Exercise 6: Duplicate Geofence Events

A device sends the same in-zone point three times on retry, causing the system to push three “entered zone” alerts. Where is the bug?

**Hint:** Missing prior-state tracking and event idempotency. Only emit ENTER on a confirmed outside-to-inside transition under your design policy.

### Exercise 7: Grid Cell Search

Two points stand 50 m apart on opposite sides of a geohash cell border. Why can querying only the center point's cell miss the neighbor?

**Hint:** Grid boundaries are fixed by the tiling scheme and do not align with query circles. Expand to all potentially intersecting cells and re-filter by exact distance.

### Exercise 8: Technology Selection

A system has two requirements: query stations within a 2 km radius and compute the fastest driving route from the user to each station. Does a `2dsphere` index solve both?

**Hint:** No. `2dsphere` locates candidates by geographic position/distance. Optimizing **road travel routes** requires a road graph and routing engine/service accounting for traffic rules and travel times as needed.

### Exercise 9: Polygon Query in MongoDB

Using the collection and `serviceZone` variable from the practice section, find **active charging stations** inside the zone, returning only `_id` and `name`.

**One solution:**

~~~javascript
geoLab.stations.find(
  {
    category: "charging",
    active: true,
    location: {
      $geoWithin: {
        $geometry: serviceZone
      }
    }
  },
  {
    _id: 1,
    name: 1
  }
).toArray();
~~~

### Exercise 10: Performance Inspection

Run `explain("executionStats")` on the `$geoWithin` query over the lab data, then explain why timings measured on **4 documents** do not represent querying **10 million documents**.

**Hint:** Data size, point distribution, indexes, caching, zone density, polygon complexity, and concurrency differ dramatically. Use explain to verify the **access plan**, and benchmark performance on workloads with realistic data distributions.

## 18. From Coordinates to Business-Meaningful Queries

When building location features in NoSQL, determine step by step:

1. **Geometric objects:** points, lines, polygons, or time-ordered location series?
2. **Coordinate system and units:** GeoJSON longitude–latitude, distances in meters or another defined rule?
3. **Query relationship:** nearest, within radius, inside zone, intersection, or entry/exit transitions?
4. **Indexes and access paths:** does the database provide suitable operators/geometry indexes, and must queries re-filter accurately after candidate lookup?
5. **Business constraints:** station status, eligibility, freshness, tenant isolation, result caps?
6. **Limits and correctness:** GPS error, boundary hysteresis, timestamps, radius caps, timeouts, and concurrent load?

A document with a GeoJSON Point is **the starting point for representing location**. Real spatial value emerges when the system pairs accurate geometry, suitable indexes, and clear business questions—answering not only “where is this object?” but also “which objects fall in scope, interact with a region, or are reachable under required criteria?”
