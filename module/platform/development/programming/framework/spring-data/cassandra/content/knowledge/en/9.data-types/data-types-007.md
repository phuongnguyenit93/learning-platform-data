# Tuples with `@Tuple` and `@Element`

Apache Cassandra supports the **tuple** data type to store an **ordered group of values that may have different types** in a single column. For example, a delivery point has two coordinates `(latitude, longitude)`, or a time window may hold `(start_time, end_time)`. When using **Spring Data Cassandra**, the **`@Tuple`** and **`@Element`** annotations map a CQL tuple value to a **Java class with meaningful property names**, instead of always manipulating the Java Driver's `TupleValue` manually.

This lesson is part of the **Data Types** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module focuses on accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL queries; query-driven table design, partition keys, consistency, paging, and performance control in a distributed system remain essential considerations even when choosing a small type like a tuple.

After this lesson, you will be able to:

1. Write valid CQL `tuple<...>` syntax and understand its **implicitly frozen** nature.
2. Create a `@Tuple` Java class with `@Element(0)`, `@Element(1)`, etc. in the right order.
3. Map a tuple as a field of a `@Table` entity, and read/write it with a repository or `CassandraTemplate`.
4. Distinguish mapped tuples from the Java Driver's `TupleValue` and from user-defined types (UDTs).
5. Handle `null`, element order, schema changes, and tuple update costs without corrupting data semantics.

## 1. What Is a Tuple in CQL?

A **tuple** is a fixed-position sequence of elements. The type at each position is defined in the CQL schema, not inferred from Java field names.

```sql
-- Column type with two elements, double and double respectively:
pickup_coordinates tuple<double, double>

-- Column type with three elements of different types:
status_snapshot tuple<text, timestamp, int>
```

A concrete value of `tuple<double, double>` might be `(10.8231, 106.6297)`. In this lesson, we adopt the convention:

- Element **0** is **latitude** (`latitude`).
- Element **1** is **longitude** (`longitude`).

Swapping the two elements changes the value's **meaning** even though CQL still accepts both as valid `double` numbers. This is the main risk of tuples: the schema guarantees only **type and position**, storing no business name for each position.

| Property | CQL Tuple |
| --- | --- |
| Declaration syntax | `tuple<T1, T2, ..., Tn>` |
| Literal syntax | `(value1, value2, ..., valueN)` |
| Element types | Can differ at each position |
| Element names in schema | None; meaning is defined strictly by position |
| Ordering | Fixed per type declaration |
| Single-element update | Cannot update individual positions independently; the entire tuple must be rewritten |
| Frozen behavior | Tuples always carry frozen semantics—no `frozen<tuple<...>>` wrapper is needed to treat them as a monolithic value |
| Best suited for | Small, fixed groups with rarely changing structure whose meaning is tightly coupled |

### CQL Table Example

Suppose a system records pickup coordinates:

```sql
CREATE TABLE IF NOT EXISTS delivery_points (
    delivery_id uuid PRIMARY KEY,
    pickup_coordinates tuple<double, double>,
    status text
);
```

Here `delivery_id` is the partition key, and `pickup_coordinates` is **a single column holding a tuple value**. Positions inside the tuple **are not clustering columns**, are not hashed individually for data distribution, and do not affect the token of `delivery_id`.

Inserting a record:

```sql
INSERT INTO delivery_points (
    delivery_id, pickup_coordinates, status
) VALUES (
    8d21c0b9-62e4-4e61-9898-d6a7a0190c12,
    (10.8231, 106.6297),
    'CREATED'
);
```

Reading a partition by key:

```sql
SELECT delivery_id, pickup_coordinates, status
FROM delivery_points
WHERE delivery_id = 8d21c0b9-62e4-4e61-9898-d6a7a0190c12;
```

The returned `pickup_coordinates` is a tuple containing the two numbers in the exact column definition order. Never assume CQL supports querying elements via syntax like `pickup_coordinates.latitude`: tuples **have no field names** to access like UDTs.

## 2. What Do `@Tuple` and `@Element` Do?

Spring Data Cassandra provides two annotations in `org.springframework.data.cassandra.core.mapping`:

```java
import org.springframework.data.cassandra.core.mapping.Tuple;
import org.springframework.data.cassandra.core.mapping.Element;
```

- **`@Tuple`** marks a Java class as mapped to a CQL tuple.
- **`@Element(index)`** marks a property, accessor, or supported constructor parameter to specify its position in the tuple. Indices are **0-based**, must be **unique**, and must be **contiguous**.

Example:

```java
@Tuple
public class PickupCoordinates {
    @Element(0)
    private Double latitude;

    @Element(1)
    private Double longitude;
}
```

This Java class models `tuple<double, double>` in the order:

| Tuple Index | CQL Type | Java Field | Annotation |
| ---: | --- | --- | --- |
| 0 | `double` | `latitude` | `@Element(0)` |
| 1 | `double` | `longitude` | `@Element(1)` |

**Java property names do not determine order.** If you reorder the two field declarations in the Java file while keeping `@Element(0)` on `latitude` and `@Element(1)` on `longitude`, the mapping semantics stay unchanged. If you swap the **annotation indices**, data is written and read in the swapped order, silently corrupting domain meaning.

### Not `@Element` from Other Libraries

Several other mapping frameworks also define element-related annotations. For Spring Data Cassandra, import specifically:

```java
import org.springframework.data.cassandra.core.mapping.Element;
```

Do not confuse this `@Element` with JPA's `@ElementCollection` or XML-binding annotations. `@Element(0)` does not name a CQL column; it only assigns the tuple element's **ordinal index**.

## 3. Complete Mapping Example from CQL to Java

Assume Spring Boot has configured `CqlSession` pointing to the keyspace containing `delivery_points`. The main entity holds a tuple-typed field.

### 3.1. The Mapped Tuple Class

```java
package example.delivery.data;

import org.springframework.data.cassandra.core.mapping.Element;
import org.springframework.data.cassandra.core.mapping.Tuple;

@Tuple
public class PickupCoordinates {

    @Element(0)
    private Double latitude;

    @Element(1)
    private Double longitude;

    public PickupCoordinates() {
    }

    public PickupCoordinates(Double latitude, Double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public Double getLatitude() {
        return latitude;
    }

    public void setLatitude(Double latitude) {
        this.latitude = latitude;
    }

    public Double getLongitude() {
        return longitude;
    }

    public void setLongitude(Double longitude) {
        this.longitude = longitude;
    }
}
```

**Why use `Double` instead of `double`?** The wrapper type allows representing a missing/`null` element if source data has that state. For real coordinates, the application should validate that **both coordinates are valid** before writing; Java's ability to represent `null` does not mean `null` is valid in the domain. If primitive `double` is used, `null` cannot be represented directly and explicit conversion rules are needed.

This is a **value object**: it has no `@Table`, no `@PrimaryKey`, and no standalone `pickup_coordinates` table exists. It is stored **inside a single column** of another entity.

### 3.2. Entity Class Containing the Tuple

```java
package example.delivery.data;

import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("delivery_points")
public class DeliveryPoint {

    @PrimaryKey("delivery_id")
    private UUID deliveryId;

    @Column("pickup_coordinates")
    private PickupCoordinates pickupCoordinates;

    @Column("status")
    private String status;

    public DeliveryPoint() {
    }

    public DeliveryPoint(
            UUID deliveryId,
            PickupCoordinates pickupCoordinates,
            String status) {
        this.deliveryId = deliveryId;
        this.pickupCoordinates = pickupCoordinates;
        this.status = status;
    }

    public UUID getDeliveryId() {
        return deliveryId;
    }

    public void setDeliveryId(UUID deliveryId) {
        this.deliveryId = deliveryId;
    }

    public PickupCoordinates getPickupCoordinates() {
        return pickupCoordinates;
    }

    public void setPickupCoordinates(PickupCoordinates pickupCoordinates) {
        this.pickupCoordinates = pickupCoordinates;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

In this example:

1. `@Table("delivery_points")` maps the **entity** to the CQL table.
2. `@PrimaryKey("delivery_id")` identifies the key property matching `delivery_id`.
3. `@Column("pickup_coordinates")` identifies the CQL column of type `tuple<double, double>`.
4. `@Tuple` and `@Element` inside `PickupCoordinates` map the **elements of that column's value**, not two separate physical columns `latitude` and `longitude`.
5. `@Column("status")` is a regular CQL column, independent of the tuple.

### 3.3. Mapping Diagram

```mermaid
flowchart LR
    A["DeliveryPoint entity"] --> B["@Table: delivery_points"]
    A --> C["deliveryId → delivery_id (uuid PRIMARY KEY)"]
    A --> D["pickupCoordinates → pickup_coordinates"]
    D --> E["PickupCoordinates @Tuple"]
    E --> F["@Element(0): latitude → double"]
    E --> G["@Element(1): longitude → double"]
    A --> H["status → status (text)"]
```

Key distinction: **a tuple value has multiple elements yet remains a single column value**, whereas a composite table primary key is a set of **distinct key columns**. Both structures have "multiple components," yet serve completely different purposes.

## 4. Reading and Writing Mapped Tuples with a Repository

With `DeliveryPoint` mapped, you can declare a repository:

```java
package example.delivery.data;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeliveryPointRepository
        extends CassandraRepository<DeliveryPoint, UUID> {
}
```

Example service using the repository:

```java
import java.util.UUID;

UUID deliveryId =
        UUID.fromString("8d21c0b9-62e4-4e61-9898-d6a7a0190c12");

PickupCoordinates pickup =
        new PickupCoordinates(10.8231, 106.6297);

DeliveryPoint point =
        new DeliveryPoint(deliveryId, pickup, "CREATED");

repository.save(point);

DeliveryPoint loaded = repository.findById(deliveryId)
        .orElseThrow();

System.out.println(loaded.getPickupCoordinates().getLatitude());
System.out.println(loaded.getPickupCoordinates().getLongitude());
```

Here Spring Data Cassandra uses `@Table` and `@Column` metadata to locate the table and columns, then uses converters with `@Tuple`/`@Element` to translate between `PickupCoordinates` and the driver's tuple value.

**Prerequisites:** the session connects to the right keyspace, the table already exists, the entity and repository are Spring-managed, and the CQL column is `tuple<double, double>`. Mapping annotations do not guarantee automatic schema creation/migration unless the application explicitly configures a schema management workflow.

If `pickupCoordinates` is `null`, `save`/`update` may write `null` or skip the column depending on the API and write options; never treat this as updating a single tuple element. When intentionally clearing a tuple, understand the corresponding CQL operation and tombstone impact rather than guessing default null behavior across APIs.

## 5. Using `CassandraTemplate` and Querying by Partition Key

`CassandraTemplate` uses the same mapping metadata when querying by entity class:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

UUID id =
        UUID.fromString("8d21c0b9-62e4-4e61-9898-d6a7a0190c12");

Query byId = Query.query(Criteria.where("delivery_id").is(id));

DeliveryPoint point =
        cassandraTemplate.selectOne(byId, DeliveryPoint.class);

if (point != null && point.getPickupCoordinates() != null) {
    Double latitude = point.getPickupCoordinates().getLatitude();
    Double longitude = point.getPickupCoordinates().getLongitude();
}
```

This example **reads using the complete partition key `delivery_id`**, matching `delivery_points`. If the system must search within a coordinate radius, representing coordinates as a tuple **does not create a geospatial index** or let Cassandra execute partition-less queries efficiently. Radius queries require dedicated data/index/search service design.

### 5.1. Updating an Entire Tuple via CQL

When changing the pickup location:

```sql
UPDATE delivery_points
SET pickup_coordinates = (10.8250, 106.6301)
WHERE delivery_id = 8d21c0b9-62e4-4e61-9898-d6a7a0190c12;
```

Similarly in Java, construct a new `PickupCoordinates` with both positions populated and save/update using the project's chosen API and semantics. An example intentionally updating **only the tuple column** via `CassandraTemplate` can build an `Update` by column name:

```java
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Update;

Query byId = Query.query(Criteria.where("delivery_id").is(deliveryId));
Update change = Update.update(
        "pickup_coordinates", new PickupCoordinates(10.8250, 106.6301));

cassandraTemplate.update(byId, change, DeliveryPoint.class);
```

This snippet relies on Spring Data Cassandra's converter to map the tuple object when constructing the update. For a concrete application, verify the exact API and custom conversions in your Spring Data version, as well as null/TTL/write-timestamp behavior. Updating the entire tuple column is required by CQL; there is no general CQL operation like `SET pickup_coordinates[0] = ...` to modify only latitude.

## 6. Tuples Always Have Frozen Semantics

To Cassandra, a tuple is an **immutable composite value per write**: to modify one component, you rewrite the **entire tuple value**. Unlike certain collections or UDTs that can support partial field updates depending on declaration, tuples always carry frozen semantics.

For example, suppose the current value is:

```text
pickup_coordinates = (10.8231, 106.6297)
```

To change latitude to `10.8250` while keeping longitude unchanged, you must write:

```sql
UPDATE delivery_points
SET pickup_coordinates = (10.8250, 106.6297)
WHERE delivery_id = 8d21c0b9-62e4-4e61-9898-d6a7a0190c12;
```

**Do not** assume Cassandra supports:

```sql
-- Wrong assumption: tuples do not allow updating individual elements by index.
-- UPDATE delivery_points
-- SET pickup_coordinates[0] = 10.8250
-- WHERE delivery_id = ...;
```

### Impact When Two Writers Edit Concurrently

Suppose the tuple currently holds `(10.8231, 106.6297)`:

1. Request A reads the tuple intending to change latitude.
2. Request B reads the stale tuple intending to change longitude.
3. A writes the entire new tuple `(10.8250, 106.6297)`.
4. B writes the entire tuple `(10.8231, 106.6400)` based on stale data.

Under Cassandra's write-timestamp conflict resolution, whichever write wins under timestamp rules can overwrite the other request's change. Tuples **have no per-field merge**. If lost updates must be prevented, implement appropriate business concurrency control (such as lightweight transactions with `IF` conditions where suitable, or serializing updates at the application layer) and evaluate the cost of those options.

Tuples work best for data that is **created, read, and replaced as a single unit**. If two attributes are frequently modified independently, consider separate regular columns or a different model from the start.

## 7. Nulls, Element Count, and Order Must Stay Consistent

### 7.1. Fixed Number of Positions

The CQL type `tuple<double, double>` has **two positions**. When writing a tuple literal, you must supply the matching number of values, even if one element is `null`:

```sql
-- Syntactically valid for the type: two positions.
UPDATE delivery_points
SET pickup_coordinates = (null, 106.6297)
WHERE delivery_id = 8d21c0b9-62e4-4e61-9898-d6a7a0190c12;
```

The syntax above demonstrates that tuples can hold null elements, **not a coordinate value to allow in production**. Validate both latitude and longitude before writing if the domain requires a complete coordinate pair.

### 7.2. Unique, Contiguous `@Element` Indices

Correct:

```java
@Tuple
public class GeoPoint {
    @Element(0) private Double latitude;
    @Element(1) private Double longitude;
}
```

Incorrect:

```java
@Tuple
public class BrokenGeoPoint {
    @Element(0) private Double latitude;
    @Element(2) private Double longitude; // Skips index 1.
}
```

Indices start at 0 and must be contiguous; never duplicate an index across different fields. Spring Data uses these indices to map to CQL positions. If the mapping diverges from the schema, reads/writes can fail or return semantically corrupted data.

### 7.3. Primitives vs. Wrappers

| Java | CQL | When Appropriate? |
| --- | --- | --- |
| `Double` | `double` | Element can be null; validate before use |
| `double` | `double` | Guaranteed non-null in real data; be cautious when reading legacy rows |
| `Integer` | `int` | Similarly, nullable |
| `String` | `text` | Text labels or codes |
| `Instant` | `timestamp` | Absolute point-in-time values |

Never default an unknown element to **0** if `0` is a valid domain value. For coordinates, validate bounds: latitude from **-90 to 90**, longitude from **-180 to 180**, rejecting `NaN` or infinity in the data pipeline before writing.

## 8. `@CassandraType` When Explicit CQL Typing Is Needed

Spring Data Cassandra usually infers CQL types from Java declarations. When explicit typing is required, combine `@CassandraType` with `@Element`. Spring Data documentation includes mapped-tuple examples placing `@CassandraType` on fields:

```java
import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.Element;
import org.springframework.data.cassandra.core.mapping.Tuple;

@Tuple
public class StatusSnapshot {
    @Element(0)
    @CassandraType(type = CassandraType.Name.VARCHAR)
    private String status;

    @Element(1)
    private Instant observedAt;

    @Element(2)
    private Integer revision;

    // Constructor, getters/setters, or appropriate object instantiation mechanism.
}
```

The corresponding CQL column type for this example can be:

```sql
status_snapshot tuple<text, timestamp, int>
```

In CQL, `text` and `varchar` are compatible string type names; `@CassandraType` is also helpful for types requiring explicit specification or custom conversions. When multiple converters are registered, do not guess types from Java names—verify schema metadata, element order, and serialization/deserialization behavior on your Spring Data/driver version.

## 9. How Mapped Tuples Differ from the Java Driver's `TupleValue`

The Java Driver provides `TupleValue`, the driver-level representation of a tuple value. It accesses elements by **index** without requiring a domain class. Spring Data Cassandra provides mapped tuples so business code works with **named Java properties**.

| Criterion | `@Tuple` + `@Element` | `TupleValue` |
| --- | --- | --- |
| Abstraction level | Domain/value object | Driver data type |
| Reading elements | `coordinates.getLatitude()` | `tupleValue.getDouble(0)` |
| Best suited for | Spring Data entities/repositories/templates | Direct CQL, diagnostic queries, custom mappings |
| Risks | Wrong annotation ordinals; incompatible constructor/converter | Wrong index or CQL type when accessing directly |
| Conversion needed | Spring Data converts between object and driver value | Code reads/writes manually via driver API |

Direct query example:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.data.TupleValue;

Row row = session.execute(
        "SELECT pickup_coordinates FROM delivery_points " +
        "WHERE delivery_id = 8d21c0b9-62e4-4e61-9898-d6a7a0190c12"
).one();

if (row != null) {
    TupleValue value = row.getTupleValue("pickup_coordinates");
    if (value != null) {
        double latitude = value.getDouble(0);
        double longitude = value.getDouble(1);
    }
}
```

This snippet focuses solely on reading the value. In production, use prepared statements and bind `delivery_id` instead of building CQL strings from input data.

If an element can be null, call the null check API (e.g., `value.isNull(0)`) before calling primitive getters. Otherwise, reads can fail or misinterpret missing values. Mapped tuples likewise require validation at the domain layer.

## 10. Distinguishing Tuples, UDTs, Collections, and Separate Columns

Tuples are not a catch-all way to pack related fields into one column. Compare:

| Option | Example | Advantages | Limitations |
| --- | --- | --- | --- |
| **Tuple** | `tuple<double, double>` | Compact; represents a small fixed-order group | No field names in CQL; hard to evolve schema; rewrites whole value |
| **UDT** | `address_type` with `street`, `city` | Has **named fields**; more self-describing | Requires `CREATE TYPE`/schema management; update behavior depends on frozen |
| **Collection** | `list<text>`, `set<uuid>`, `map<text, int>` | Multiple homogeneous elements or key/value pairs | Does not replace fixed-position multi-type tuples; has size and mutation costs |
| **Separate columns** | `latitude double, longitude double` | Readable and updatable per column; fits certain query strategies | Not packaged as a single physical value object |
| **Query-driven table** | `deliveries_by_region` | Supports alternative access paths/partition keys | Requires data synchronization and managing another table |

### UDT Example Showing the Difference

```sql
CREATE TYPE address_type (
    street text,
    city text
);

-- A UDT column is a different type from tuple<text, text>.
-- Depending on the design, the column may be declared as frozen<address_type>.
```

A UDT names its fields `street` and `city`, whereas `tuple<text, text>` only knows positions 0 and 1. If the schema is likely to evolve or carry multiple self-describing domain fields, a UDT is usually preferable to a tuple.

### When Is a Tuple a Good Choice?

A tuple fits when **all elements always belong together** and the structure rarely changes: a coordinate pair, a two-endpoint time range, or a fixed unit/value pair. Avoid using tuples to cram many fields into one column while expecting flexible per-field queries.

## 11. Tuple Schema Evolution Requires a Migration Plan

Suppose initially:

```sql
pickup_coordinates tuple<double, double>
```

Later the application wants to add **altitude** as element index 2:

```sql
pickup_coordinates tuple<double, double, double>
```

This is a **different tuple type** from the original. You cannot assume that simply adding `@Element(2)` to the Java class makes Cassandra alter the CQL schema or populate the extra element on existing rows.

A transition plan typically requires:

1. Defining a compatible new schema, such as adding a `pickup_coordinates_v2 tuple<double, double, double>` column or a new table per your migration plan.
2. Updating the `@Tuple` class with all three contiguous ordinals `0`, `1`, `2`.
3. Defining defaults or derivation rules for the new element from legacy rows.
4. Rate-limited backfilling and dual-read/dual-write during the transition window when needed.
5. Testing application reads across both old and new data, checking TTLs, write timestamps, tombstones, and consistency before retiring the legacy column.

Cassandra schema changes must be planned in the system's migration pipeline. Editing a Java class **does not rewrite tuple bytes already stored in SSTables**. Nor should you rely on `ALTER TABLE` arbitrarily changing the type of a populated column.

## 12. Query-Driven Table Design: Tuples Do Not Replace Partition Keys

In `delivery_points`:

```sql
PRIMARY KEY (delivery_id)
```

Cassandra uses `delivery_id` to locate the partition and replicas. `pickup_coordinates` is data **inside the partition**; it does not help Cassandra find all deliveries near a coordinate. Requirements like:

- "Fetch delivery details by ID" fit `delivery_points`.
- "Fetch the 30 latest deliveries in a region" may require a **separate region/time-bucket table** with a query-driven partition key.
- "Find deliveries within a 3 km radius" requires an appropriate geospatial indexing/query strategy rather than running `ALLOW FILTERING` simply because coordinates are in a tuple.

When using repositories or `CassandraTemplate`, verify that every generated CQL query supplies the **full partition key**. Correct `@Tuple` mapping ensures column values convert properly; it does not make queries fast if the data model is misaligned.

### Consistency and Paging

Tuples do not change how **consistency levels** work. For a given replication factor and topology, levels such as `LOCAL_QUORUM` follow the same replica rules as any other column. When paginating a list of rows, paging state belongs to the **row query**, not to elements inside a tuple. Do not confuse reading a two-element tuple with paginating two rows.

### Performance and Size

A large tuple rewritten frequently increases write amplification, disk I/O, and old cell versions awaiting compaction. **Small, stable** tuples are far more suitable than tuples holding dozens or hundreds of independently changing elements.

If only one attribute changes at a time, consider separate columns, a well-designed UDT, or adjusting the data model. Monitor partition sizes, update/delete rates, compaction backlog, p95/p99 latency, and replica load—never judge performance purely by Java object size.

## 13. Common Errors When Using `@Tuple` and `@Element`

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Latitude and longitude swapped | `@Element(0)` and `@Element(1)` placed on the wrong fields | Cross-check order against the CQL tuple type and sample data |
| Converter reports mapping error | Java field mismatches CQL type/ordinal, or constructor/properties cannot bind | Inspect schema, annotation packages, and conversion config |
| Two fields both annotated `@Element(0)` | Duplicate ordinal | Use unique, contiguous indices starting from 0 |
| Has `@Element(0)` and `@Element(2)` | Skips index 1 | Align indices contiguously with the schema |
| Writing a new tuple drops another writer's change | Tuple rewrites the entire value | Coordinate concurrent writes, consider CAS/LWT or separate columns |
| Direct read fails on null element | Calling primitive `TupleValue` getter when value is missing | Check `isNull(index)` and validate in domain logic |
| Entity fails to map tuple | Wrong annotation imported or mismatched entity field type/mapping | Verify `@Tuple`, `@Column`, and conversion setup |
| Java class updated to 3 fields but legacy data fails | CQL schema is still a 2-element tuple | Plan a migration/versioned column and test legacy rows |
| Queries by latitude/longitude are slow | Tuple does not create a partition or geospatial index | Design tables/indexes around query shapes; avoid broad scans |
| Data saves cleanly yet business values are wrong | Both elements share a type so Cassandra cannot detect swapped semantics | Write bidirectional round-trip tests and domain validation |

### Step-by-Step Diagnosis

1. Verify the CQL schema has `tuple<T1, ..., Tn>` with the expected arity and type order.
2. Verify `@Tuple` and `@Element` imports come from Spring Data Cassandra.
3. Verify contiguous `0..n-1` indices, Java types, and any custom converters.
4. Read a raw row with CQL and compare against repository/template output.
5. If only the Spring path fails, inspect constructors, getters/setters, naming strategy, and library versions.
6. If errors appear only under peak load, review full-tuple updates, concurrency, partition sizes, and replica load.

## 14. Hands-On Lab: Writing, Reading, and Updating Coordinates

**Step 1 — Create the table** (in your chosen practice keyspace):

```sql
CREATE TABLE IF NOT EXISTS delivery_points (
    delivery_id uuid PRIMARY KEY,
    pickup_coordinates tuple<double, double>,
    status text
);
```

**Step 2 — Write a tuple via CQL:**

```sql
INSERT INTO delivery_points (
    delivery_id, pickup_coordinates, status
) VALUES (
    8d21c0b9-62e4-4e61-9898-d6a7a0190c12,
    (10.8231, 106.6297),
    'CREATED'
);
```

**Step 3 — Read back and confirm element order:**

```sql
SELECT pickup_coordinates
FROM delivery_points
WHERE delivery_id = 8d21c0b9-62e4-4e61-9898-d6a7a0190c12;
```

The expected result is `(10.8231, 106.6297)`, where element 0 is latitude and element 1 is longitude.

**Step 4 — Use the mapped tuple with a repository:**

```java
UUID id = UUID.fromString("8d21c0b9-62e4-4e61-9898-d6a7a0190c12");
PickupCoordinates coordinates =
        new PickupCoordinates(10.8231, 106.6297);

repository.save(new DeliveryPoint(id, coordinates, "CREATED"));

DeliveryPoint result = repository.findById(id).orElseThrow();
System.out.println(result.getPickupCoordinates().getLatitude());
```

**Step 5 — Replace the full tuple and read back:**

```sql
UPDATE delivery_points
SET pickup_coordinates = (10.8250, 106.6301)
WHERE delivery_id = 8d21c0b9-62e4-4e61-9898-d6a7a0190c12;
```

Observe that the read API returns both new values; there is no step that updates element 0 alone by indexing in CQL.

**Step 6 — Controlled failure test:** in an isolated test class, intentionally swap the two `@Element` ordinals and inspect round-trip output. Because both elements are `double`, the program may not throw a type error, yet **coordinates are semantically inverted**. Revert the mapping and add assertions verifying expected values.

## 15. Self-Check

**Question 1.** With `tuple<double, double>`, a `@Tuple` class has `@Element(0) latitude` and `@Element(1) longitude`. Does reordering the field declarations in Java source while keeping the annotations change the mapping?

<details>
<summary>Suggested Answer</summary>

No. Mapping depends on the **ordinal in `@Element`**, not the declaration order of fields in the Java file. Only swapping the annotation indices changes the positional mapping.
</details>

**Question 2.** Can you run `UPDATE ... SET pickup_coordinates[0] = 11.0` to change only latitude?

<details>
<summary>Suggested Answer</summary>

No. Tuples have frozen semantics, so you must update the **entire** tuple column with a complete new value, such as `(11.0, 106.6297)`.
</details>

**Question 3.** Two requests read the same old tuple; request A modifies the first element, and B modifies the second element. What risk arises?

<details>
<summary>Suggested Answer</summary>

Because each request rewrites the entire tuple, one update can overwrite the other request's change under timestamp conflict resolution. Concurrent updates must be coordinated or modeled differently.
</details>

**Question 4.** Why does a `@Tuple` class not need `@Table`?

<details>
<summary>Suggested Answer</summary>

Because `@Tuple` maps a **tuple column's value**, whereas `@Table` maps an entity/row to a CQL table. A tuple class is not a standalone table.
</details>

**Question 5.** If you want to add an `altitude` element to a tuple already storing two values, is adding `@Element(2)` in Java enough?

<details>
<summary>Suggested Answer</summary>

No. The CQL type must match, and stored legacy data does not automatically change format. You need a schema migration/new column version, backfill, and read/write compatibility plan.
</details>

**Question 6.** A repository maps coordinate tuples accurately, yet "find all points within a 2 km radius" is very slow. Which annotation should be added?

<details>
<summary>Suggested Answer</summary>

No tuple annotation automatically creates a geospatial access path. You must design partitions, indexes, or a dedicated query service for that requirement rather than relying on `@Tuple` or cluster-wide `ALLOW FILTERING` scans.
</details>

## 16. Key Takeaways for Spring Data Cassandra

- A **CQL tuple** is a **typed, fixed-order** sequence, e.g., `tuple<double, double>`; elements have no names in the schema.
- **`@Tuple`** marks the Java value object; **`@Element(index)`** maps each field to a **unique, contiguous 0-based ordinal**.
- **`@Table` and `@Column`** specify the entity's table and columns; **`@Tuple` does not create a separate table** and does not alter the partition key.
- Tuples always carry **frozen semantics**: updating one component requires rewriting the **entire tuple**, so account for concurrency.
- Validate **nulls, types, and ordering**; two positions of the same type can be swapped without raising a serialization error.
- **Mapped tuples** provide named Java properties; **`TupleValue`** suits direct Java Driver access.
- When schema evolution or per-element queries are needed, consider **UDTs, separate columns, or query-driven tables** instead of stretching a tuple meant to stay small and stable.
- Whether using repositories, `CassandraTemplate`, or raw CQL, always design **partition keys, consistency, paging, and performance** for Cassandra's distributed model.

### References

- [Spring Data Cassandra – Object Mapping: Mapped Tuple](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data Cassandra – `@Tuple` API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/Tuple.html)
- [Spring Data Cassandra – `@Element` API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/Element.html)
- [Spring Data Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Apache Cassandra – CQL Data Types: Tuples](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html)
