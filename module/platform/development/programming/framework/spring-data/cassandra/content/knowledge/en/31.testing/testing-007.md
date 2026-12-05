# Testing Composite Keys, Static Columns, and Nested Data Types

In **Spring Data Cassandra**, a passing test at the repository layer does not necessarily prove the data model is right. An entity can save and read back, yet queries may still hit the wrong partition; a `static` field may be updated unintentionally across an entire partition; a nested object may lose values when converting between Java and CQL. These bugs often surface only when running against **real Apache Cassandra** with multiple rows, multiple partitions, and complex structured data.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_CASSANDRA** module. The scope covers entity mapping, repositories, `CassandraTemplate`/CQL, and verifying query-driven table design, partition keys, consistency, paging, and performance. The focus is on building a **meaningful integration test suite** for three feature groups: **composite primary keys**, **static columns**, and **nested data types (nested UDTs/collections)**.

> **Principle:** For behaviors that depend on Cassandra's storage model, verify both actual query data at the CQL level and Spring Data mapping results. Mocked repositories fit pure business logic, but cannot replace Cassandra to validate partitions, clustering, static columns, or `frozen` UDTs.

## 1. Testing Objectives

After this lesson, you will be able to:

1. Clearly separate partition keys and clustering keys in a composite key, and verify query boundaries and return ordering.
2. Test Spring Data annotations such as `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@PrimaryKey`, and the ID key used for repositories.
3. Confirm that a `static column` is shared across rows in the **same partition**, without leaking into other partitions.
4. Test mapping and round-trips of UDTs, UDTs nested inside UDTs, `list`, `set`, and `map`; understand the role of `frozen`.
5. Evaluate failure cases: missing key components, duplicate primary key writes, timestamp ordering, null/empty collections, partial UDT updates, row deletions, and schema changes.
6. Structure stable integration tests using a dedicated test Cassandra instance, isolated data, CQL-behavior-driven assertions, and basic performance checks.

## 2. Sample Scenario: Customer Activity Log

Suppose the system must serve the following queries:

- Retrieve the most recent activities of a customer within a tenant.
- View activity details by full key.
- Display the customer's current segment directly within the activity list.
- Store shipping addresses and lists of items with nested structures.

A suitable model is the `activity_by_customer` table. We use a composite partition key `(tenant_id, customer_id)` so two tenants sharing the same customer ID do not cross-read data; and clustering keys `(occurred_at, activity_id)` to sort activities chronologically and disambiguate events occurring within the same millisecond.

### 2.1. CQL Schema for the Entire Lesson

~~~sql
CREATE KEYSPACE IF NOT EXISTS knowledge_test
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TYPE IF NOT EXISTS knowledge_test.geo_point (
    lat double,
    lon double
);

CREATE TYPE IF NOT EXISTS knowledge_test.shipping_address (
    street text,
    city text,
    geo frozen<knowledge_test.geo_point>
);

CREATE TYPE IF NOT EXISTS knowledge_test.item_snapshot (
    sku text,
    quantity int,
    destination frozen<knowledge_test.shipping_address>
);

CREATE TABLE IF NOT EXISTS knowledge_test.activity_by_customer (
    tenant_id uuid,
    customer_id uuid,
    occurred_at timestamp,
    activity_id uuid,

    customer_segment text static,
    default_address frozen<knowledge_test.shipping_address> static,

    kind text,
    shipping_address frozen<knowledge_test.shipping_address>,
    labels set<text>,
    metadata map<text, text>,
    items list<frozen<knowledge_test.item_snapshot>>,

    PRIMARY KEY ((tenant_id, customer_id), occurred_at, activity_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, activity_id ASC);
~~~

**Explanation of components:**

| Component | Role | What to Test |
|---|---|---|
| `tenant_id` + `customer_id` | Composite partition key | Every partition-based operation must supply **both** |
| `occurred_at` | First clustering key, descending | Newer rows appear first |
| `activity_id` | Second clustering key, ascending | Guarantees uniqueness on equal timestamps; tie-breaker ordering |
| `customer_segment` | `text` static column | Shared value within a partition, independent across partitions |
| `default_address` | Frozen UDT static column | Updating one shared address is visible to every row in the same partition |
| `shipping_address` | Regular frozen UDT | Each activity has its own address; replaces entire value on update |
| `labels` | `set<text>` | No duplicate elements and no insertion-order guarantee |
| `metadata` | `map<text,text>` | Key/value pairs; replacing one key does not affect other keys |
| `items` | `list<frozen<item_snapshot>>` | List ordering and nested UDT fields are preserved |

This lesson uses `SimpleStrategy` with one replica **only for simple test environments**. Production must design replication for real topology, typically `NetworkTopologyStrategy`. The keyspace name in the example statements is fixed for readability; parallel tests can assign a separate keyspace per suite.

### 2.2. Invariants That Must Be Proven

~~~mermaid
flowchart TD
    A["(tenant_id, customer_id)"] --> P["One partition"]
    P --> S["customer_segment STATIC"]
    P --> D["default_address STATIC"]
    P --> C1["occurred_at t2 / activity_id B"]
    P --> C2["occurred_at t1 / activity_id A"]
    C1 --> U1["shipping_address, labels, metadata, items"]
    C2 --> U2["shipping_address, labels, metadata, items"]
    Q["Another partition"] --> S2["Independent STATIC"]
~~~

The test suite must prove that:

- Changing `customer_id` **or** `tenant_id` switches to a different partition.
- Changing `occurred_at` or `activity_id` creates a **different row key**, rather than updating the primary key in place.
- Every row in the same partition sees the same current `customer_segment` and `default_address` values.
- UDTs and collections of one activity do not bleed into another activity's data.
- Java-mapped data matches CQL in exact keys, types, and the precision stored by Cassandra.

## 3. Preparing Integration Tests

### 3.1. Tools and Scope

A typical test suite uses JUnit 5, AssertJ, Spring Boot Test/Spring Data Cassandra, DataStax Java Driver, and **Testcontainers Cassandra**. You can use `@DataCassandraTest` for repositories/mapping, or `@SpringBootTest` when full application configuration is needed. Versions of Spring Boot, Spring Data, Java Driver, and Testcontainers must be compatible.

Prerequisites:

1. Cassandra running in a container, or an isolated test cluster matching the production version.
2. Keyspace and schema built **before** initializing repositories that access the tables/UDTs.
3. A `CqlSession` managed by Spring or opened separately for verification CQL statements.
4. A small dataset with **at least two partitions, two rows in one partition, two rows sharing a timestamp**, plus varied UDTs/collections.
5. Post-test cleanup via known keys or dedicated keyspaces/schemas; never delete data in shared environments.

Example skeleton using Testcontainers and the Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class ActivityCqlIntegrationTest {

    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>("cassandra:4.1");

    static CqlSession session;

    @BeforeAll
    static void connectAndCreateSchema() {
        session = CqlSession.builder()
            .addContactPoint(cassandra.getContactPoint())
            .withLocalDatacenter(cassandra.getLocalDatacenter())
            .build();

        // Create keyspace, UDTs, and tables from the schema in Section 2,
        // then seed per-test-case data.
        // Do not run USE keyspace to mutate the context
        // of a shared session.
    }

    @AfterAll
    static void closeSession() {
        if (session != null) {
            session.close();
        }
    }

    @Test
    void canConnectToCassandra() {
        // Actual tests will run assertions in the sections below.
    }
}
~~~

This is a **skeleton**, not a standalone runnable class: you must add schema creation, seeding, and assertions. Testcontainers packages/APIs can differ across major versions; the example above follows common usage in Testcontainers 1.x. For Testcontainers 2.x, check the corresponding artifact and package. Pin the Cassandra image version so tests do not change behavior unexpectedly over time.

When integrating with Spring Boot, configure `spring.cassandra.contact-points`, `spring.cassandra.port`, `spring.cassandra.local-datacenter`, `spring.cassandra.keyspace-name`, and schema initialization for your running Boot version. Testcontainers provides dynamic host/port; never hardcode `localhost:9042`.

### 3.2. Intentional Seed Data

Instead of seeding hundreds of random rows, craft data so each row distinguishes a specific property:

| Record | Partition | Timestamp | Activity ID | Purpose |
|---|---|---|---|---|
| `A1` | `(tenant-A, customer-X)` | 09:00:00.000 | Smaller UUID | Ordering on timestamp collision |
| `A2` | `(tenant-A, customer-X)` | 09:00:00.000 | Larger UUID | Ordering on timestamp collision |
| `A3` | `(tenant-A, customer-X)` | 10:00:00.000 | Different UUID | Verify `DESC` ordering by time |
| `B1` | `(tenant-A, customer-Y)` | 11:00:00.000 | Different UUID | Isolation by customer |
| `C1` | `(tenant-B, customer-X)` | 12:00:00.000 | Different UUID | Isolation by tenant despite same customer |

Use **deterministic UUIDs per test** so comparison order is known; never rely on random UUIDs that may change order between runs.

When creating `Instant` values, pick timestamps rounded to milliseconds. Cassandra's `timestamp` type stores millisecond precision; comparing an `Instant` with arbitrary nanoseconds against a read-back value can fail due to precision truncation.

Example:

~~~java
UUID tenantA = UUID.fromString(
    "11111111-1111-4111-8111-111111111111");
UUID customerX = UUID.fromString(
    "22222222-2222-4222-8222-222222222222");

Instant time9 = Instant.parse("2026-11-25T09:00:00.000Z");
Instant time10 = Instant.parse("2026-11-25T10:00:00.000Z");
~~~

Standardize on the `UTC` timezone when creating test timestamps; avoid depending on the CI runner's local timezone.

### 3.3. Do Not Depend on Execution Order or State Across Tests

Cassandra does not guarantee global result ordering outside the designed access pattern. Ordering tests should only verify order within a single partition when the query applies the right clustering order. Each test should seed and clean up its own data or run in a separate keyspace; avoid relying on JUnit execution order as a prerequisite.

In a single-node test environment, results usually appear immediately consistent after a write succeeds, but do not carry the assumption that "every replica syncs instantaneously" into a multi-node test. For retry/timeout cases, poll up to a bounded deadline instead of using a fixed `Thread.sleep` and hoping the system caught up.

## 4. Testing Composite Primary Key Mapping

### 4.1. Spring Data Mapping Structure

With primary key `((tenant_id, customer_id), occurred_at, activity_id)`, the entity can be mapped as follows:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class ActivityKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "occurred_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "activity_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID activityId;

    // Constructor(s), getters/setters, and equals/hashCode
    // must be fully implemented in production code.
}
~~~

~~~java
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("activity_by_customer")
public class ActivityByCustomer {

    @PrimaryKey
    private ActivityKey id;

    // Other columns see Section 6.
    // Constructor(s), getters/setters per mapping strategy.
}
~~~

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ActivityRepository
        extends CassandraRepository<ActivityByCustomer, ActivityKey> {
}
~~~

Here `ActivityKey` is trimmed to focus on annotations; to run in real code, add constructors and property accessors compatible with Spring Data, plus `equals/hashCode` comparing **all four key components**. If using Java `record` or immutable mapping, verify support in your exact Spring Data version.

A common mistake is assigning the two partition columns ordinals or types that do not match the CQL schema, or forgetting `type = PARTITIONED` on `customer_id`. Unit tests that merely inspect annotations via reflection are not enough; run round-trips and CQL queries to confirm real key/ordering behavior.

### 4.2. Test Case 1 — Query Reading Exactly One Partition

Valid query:

~~~sql
SELECT occurred_at, activity_id, kind
FROM knowledge_test.activity_by_customer
WHERE tenant_id = ? AND customer_id = ?;
~~~

Assertions:

- Returns `A1`, `A2`, `A3`, without mixing in `B1` or `C1`.
- `A3` (10:00) appears before the 09:00 rows.
- At 09:00, `A1` and `A2` appear in ascending `activity_id` order as declared by `ASC` in the schema.
- Results remain unchanged regardless of the order in which rows were inserted.

Illustrative Java assertions using Java Driver and AssertJ:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

List<Row> rows = session.execute(
    SimpleStatement.builder("""
        SELECT activity_id
        FROM knowledge_test.activity_by_customer
        WHERE tenant_id = ? AND customer_id = ?
        """)
        .addPositionalValues(tenantA, customerX)
        .build()
).all();

assertThat(rows)
    .extracting(row -> row.getUuid("activity_id"))
    .containsExactly(idAt10, idAt9Smaller, idAt9Larger);
~~~

This snippet assumes `A1/A2/A3` were seeded with IDs `idAt9Smaller`, `idAt9Larger`, and `idAt10` respectively. The key part is asserting the **actual read order**, not just checking `size() == 3`.

### 4.3. Test Case 2 — Missing One Component of the Partition Key

The query below does not match the access pattern the table was designed to support:

~~~sql
-- Missing tenant_id in the composite partition key:
SELECT *
FROM knowledge_test.activity_by_customer
WHERE customer_id = ?;
~~~

Cassandra normally rejects queries that omit part of the partition key when no supporting access mechanism exists. Tests should ensure this query **is not accidentally used in production**, without adding `ALLOW FILTERING` to force the test green.

If you need to query "every tenant containing customer X," design an additional lookup table/axis or adjust the API contract. Do not patch the design flaw by letting a query scan data cluster-wide.

### 4.4. Test Case 3 — Full Key Distinguishes Rows

Seed two activities sharing `tenant_id`, `customer_id`, and `occurred_at`, but differing in `activity_id`.

Expectations:

- `findById(new ActivityKey(..., idA))` reads A.
- `findById(new ActivityKey(..., idB))` reads B.
- Writing twice with the exact same **four key values** is a CQL upsert of the same logical row, producing no extra row.
- Changing any component of the primary key creates a new row under a different key; to "move" an entry, the application must intentionally delete the old key.

A test checking only the `kind` column can pass by accident if both activities share the same kind. Assert IDs, timestamps, and at least one differing payload field.

### 4.5. Test Case 4 — Key `equals/hashCode` and Caching

Composite keys serve as repository identifiers and are frequently placed in `Map`/`Set` or caches. Test:

~~~java
ActivityKey k1 = new ActivityKey(
    tenantA, customerX, time9, idAt9Smaller);
ActivityKey k2 = new ActivityKey(
    tenantA, customerX, time9, idAt9Smaller);
ActivityKey k3 = new ActivityKey(
    tenantA, customerX, time9, idAt9Larger);

assertThat(k1).isEqualTo(k2);
assertThat(k1.hashCode()).isEqualTo(k2.hashCode());
assertThat(k1).isNotEqualTo(k3);
~~~

This example assumes a four-argument constructor. If a key is mutable and altered after insertion into a `HashMap`, lookup results become unstable; consider immutable keys. This is a valid unit test, though integration tests are still needed to verify CQL mapping.

## 5. Testing Static Columns Within Partition Scope

### 5.1. Property to Understand

In Cassandra, a `static column` holds one logical value at the **partition level**, rather than per clustering row. Thus `customer_segment` reads identically across A1, A2, and A3 since all three belong to `(tenant-A, customer-X)`. Customer Y or tenant B holds a separate static value.

~~~sql
UPDATE knowledge_test.activity_by_customer
SET customer_segment = 'PREMIUM'
WHERE tenant_id = ? AND customer_id = ?;
~~~

This is a **static column update conditioned on the partition key**, requiring neither `occurred_at` nor `activity_id`. Conversely, updating a regular column such as `kind` requires the appropriate clustering keys to identify the target row.

### 5.2. Test Case 5 — One Write, Multiple Rows Read the Same Value

**Arrange:** seed A1/A2/A3 in the same partition, then write `customer_segment = PREMIUM` using the CQL statement above.

**Act:** read the three rows by composite partition key.

**Assert:**

- All of A1/A2/A3 return `PREMIUM`.
- No new activity row is created by an operation that only updates static columns.
- `kind` and `items` of each row remain unchanged.

~~~sql
SELECT activity_id, customer_segment, kind
FROM knowledge_test.activity_by_customer
WHERE tenant_id = ? AND customer_id = ?;
~~~

Next, update the static column to `STANDARD` and read again; all three rows must observe `STANDARD`. The test verifies **shared partition behavior**, rather than writing the static field on every entity individually and expecting the same result.

### 5.3. Test Case 6 — Other Partitions Are Unaffected

Seed three partitions:

- P1 = `(tenant-A, customer-X)`, segment `PREMIUM`.
- P2 = `(tenant-A, customer-Y)`, segment `BASIC`.
- P3 = `(tenant-B, customer-X)`, segment `PARTNER`.

After updating P1 to `STANDARD`, read P2 and P3 and verify they remain `BASIC` and `PARTNER`. This is a high-value test: varying just one tenant or customer catches binding bugs that omit part of the composite partition key.

### 5.4. Test Case 7 — Static Fields in Spring Data

At the entity layer, static fields must be mapped consistently with the schema, for example:

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.StaticColumn;

@Table("activity_by_customer")
public class ActivityByCustomer {

    @PrimaryKey
    private ActivityKey id;

    @StaticColumn("customer_segment")
    private String customerSegment;

    @StaticColumn("default_address")
    private ShippingAddress defaultAddress;

    @Column("kind")
    private String kind;

    // Other payload fields and accessors/constructors.
}
~~~

When using `repository.save(entity)` or `CassandraTemplate.insert/update`, test the real write path. Never assume that saving a row whose static property is `null` is always harmless: how the mapper generates CQL and handles null/unset values depends on the API/version and can overwrite the static value for the entire partition. In integration tests, exercise the write path with a payload lacking static values and check the resulting state by reading back via CQL.

**Recommended test case:**

1. Seed static `customer_segment = PREMIUM`.
2. Write a new activity via the repository with the static field omitted (`null`).
3. Read back all activities in the partition.
4. Assert the static column remains `PREMIUM` if that is the desired application contract.
5. If the mapper emits an unintended delete or null write, adjust the write strategy to mutate only intended columns (such as explicit CQL or controlled insert/update options).

Do not treat `save(entity)` returning without error as proof that static columns were preserved; **read Cassandra back**.

### 5.5. Test Case 8 — Deleting a Row vs. Deleting a Static Column

~~~sql
DELETE FROM knowledge_test.activity_by_customer
WHERE tenant_id = ?
  AND customer_id = ?
  AND occurred_at = ?
  AND activity_id = ?;
~~~

This deletes **one clustering row**. As long as other activities remain in the same partition, `customer_segment` remains readable on them. Deleting multiple clustering rows is also not equivalent to deleting the whole partition.

To delete only the static column:

~~~sql
DELETE customer_segment
FROM knowledge_test.activity_by_customer
WHERE tenant_id = ? AND customer_id = ?;
~~~

Upon reading the activities back, `customer_segment` no longer has a value (typically `null` in Java if permitted by schema/mapping). `kind` and `items` on each activity must remain intact.

A **partition can exist containing only static values without any clustering rows**. `SELECT` result behavior and how the mapper materializes a "static-only row" should be tested on your exact Cassandra/Spring Data version; never assume it represents a valid activity with an ID. If the application needs an independent customer profile object, consider a dedicated table keyed by the partition key rather than relying on pseudo-rows in the activity table.

### 5.6. Static Columns and Concurrent Write Contention

Two clients writing `customer_segment` for the same partition race under CQL timestamp last-write-wins semantics. Cassandra does not automatically ensure the segment updates according to the business-level "later request" when two requests run concurrently.

Tests can send differing updates from two clients and inspect real write/read behavior, but **never rely on Java thread scheduling** to guarantee the final outcome without explicit synchronization conditions. If the segment requires version control, design appropriate conditional checks or authoritative sources. Race-condition tests must establish clear expected invariants before asserting.

## 6. Testing Nested UDTs and Collections

### 6.1. From Java Objects to CQL

UDTs represent named structures such as addresses or coordinates. In the example:

~~~text
shipping_address
  street: text
  city: text
  geo: geo_point
    lat: double
    lon: double

item_snapshot
  sku: text
  quantity: int
  destination: shipping_address
    geo: geo_point
~~~

`shipping_address` holds `frozen<geo_point>`; `item_snapshot` holds `frozen<shipping_address>`; column `items` is `list<frozen<item_snapshot>>`. This nesting depth is deep enough to catch omitted fields or codecs unaware of inner types.

Spring Data Cassandra can map UDTs with `@UserDefinedType` and matching fields:

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("geo_point")
public class GeoPoint {

    @Column("lat")
    private Double lat;

    @Column("lon")
    private Double lon;

    // Constructor(s) and accessors.
}

@UserDefinedType("shipping_address")
public class ShippingAddress {

    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("geo")
    private GeoPoint geo;

    // Constructor(s) and accessors.
}

@UserDefinedType("item_snapshot")
public class ItemSnapshot {

    @Column("sku")
    private String sku;

    @Column("quantity")
    private Integer quantity;

    @Column("destination")
    private ShippingAddress destination;

    // Constructor(s) and accessors.
}
~~~

And the entity:

~~~java
@Table("activity_by_customer")
public class ActivityByCustomer {

    @PrimaryKey
    private ActivityKey id;

    @StaticColumn("customer_segment")
    private String customerSegment;

    @StaticColumn("default_address")
    private ShippingAddress defaultAddress;

    @Column("kind")
    private String kind;

    @Column("shipping_address")
    private ShippingAddress shippingAddress;

    @Column("labels")
    private Set<String> labels;

    @Column("metadata")
    private Map<String, String> metadata;

    @Column("items")
    private List<ItemSnapshot> items;

    // Constructor(s) and accessors.
}
~~~

The classes above show the **mapping shape**, omitting getters/setters to focus on data layout. In a real project, ensure entities/UDTs provide constructors and property access compatible with your Spring Data version. Depending on converter configuration, nested UDTs or UDT collections may need `@CassandraType` or custom converters; tests must prove the mapping actually runs, not merely compiles.

### 6.2. Test Case 9 — Nested UDT Round-Trip

Create an activity with address:

~~~text
shipping_address:
  street: "21 Nguyen Hue"
  city: "Ho Chi Minh City"
  geo:
    lat: 10.776
    lon: 106.701
~~~

Write through the repository, then **read directly with CQL** and read back through the repository. Expectations:

- `street` and `city` are accurate.
- `geo.lat` and `geo.lon` are neither altered nor lost.
- `double` values are compared within an appropriate epsilon if floating-point transformations occur; for untransformed primitive double round-trips, exact normalized values can be asserted.
- Repository reads return accurate nested objects isolated from other activities' objects.

To inspect at the driver layer rather than relying solely on the mapper:

~~~java
import com.datastax.oss.driver.api.core.data.UdtValue;

Row row = session.execute(
    SimpleStatement.builder("""
        SELECT shipping_address
        FROM knowledge_test.activity_by_customer
        WHERE tenant_id = ? AND customer_id = ?
          AND occurred_at = ? AND activity_id = ?
        """)
        .addPositionalValues(tenantA, customerX, time9, idAt9Smaller)
        .build()
).one();

assertThat(row).isNotNull();

UdtValue address = row.getUdtValue("shipping_address");
assertThat(address).isNotNull();
assertThat(address.getString("street"))
    .isEqualTo("21 Nguyen Hue");

UdtValue geo = address.getUdtValue("geo");
assertThat(geo.getDouble("lat")).isEqualTo(10.776);
assertThat(geo.getDouble("lon")).isEqualTo(106.701);
~~~

When an inner value may be null, check `isNull` before calling primitive getters like `getDouble`; primitive getters do not replace null-handling tests.

### 6.3. Test Case 10 — List of UDTs Preserves Order

An activity with two items:

~~~text
items:
  - sku: "SKU-002"
    quantity: 2
    destination:
      street: "A"
      city: "Da Nang"
      geo: {lat: 16.05, lon: 108.20}
  - sku: "SKU-001"
    quantity: 1
    destination:
      street: "B"
      city: "Ha Noi"
      geo: {lat: 21.03, lon: 105.85}
~~~

After round-trip:

- `items.size() == 2`.
- The **first element is still SKU-002**, and the second is SKU-001.
- `quantity` and `destination.geo` of each item are accurate.
- Items from another activity are not mixed into the returned list.

Tests must not sort the two items before comparing, as that would mask list-ordering bugs.

### 6.4. Test Case 11 — Sets Have No Insertion-Order Guarantee

For `labels set<text>`, writing a Java list `["paid", "priority", "paid"]` normalized into a `Set` leaves only two elements. The right assertion checks **element membership**:

~~~java
assertThat(actualLabels)
    .containsExactlyInAnyOrder("paid", "priority");
~~~

Do not use `containsExactly("paid", "priority")` just because insertion order happens to appear stable in a test. A Cassandra `set` does not define insertion order like a `list`. If order carries business meaning, choose a different data type.

### 6.5. Test Case 12 — Maps: Checking Key/Value Pairs and Partial Updates

For `metadata map<text,text>`:

~~~text
"source"   -> "mobile"
"locale"   -> "vi-VN"
"campaign" -> "black-friday"
~~~

Check all key/value pairs, while distinguishing missing keys from keys holding different values. To update a single map entry, CQL supports syntax for non-frozen maps:

~~~sql
UPDATE knowledge_test.activity_by_customer
SET metadata['locale'] = 'en-US'
WHERE tenant_id = ?
  AND customer_id = ?
  AND occurred_at = ?
  AND activity_id = ?;
~~~

Reading back confirms `locale` changed while `source` and `campaign` stayed intact. This is an important test to distinguish **partial updates on a non-frozen map** from **full replacement of a frozen UDT**.

### 6.6. Test Case 13 — Frozen UDTs Are Replaced as a Single Value

`shipping_address frozen<shipping_address>` is stored as a single value. To change `city`, the application must construct a new UDT value containing **all content to keep** and overwrite the entire column:

~~~sql
UPDATE knowledge_test.activity_by_customer
SET shipping_address = ?
WHERE tenant_id = ?
  AND customer_id = ?
  AND occurred_at = ?
  AND activity_id = ?;
~~~

Do not write tests assuming you can safely partial-update a subfield of a `frozen` UDT. The contract of frozen data is **full-value replacement**. Creating a new address with only `city` populated can turn omitted fields into null.

The test case should:

1. Seed a complete address with `street`, `city`, and `geo`.
2. Write a new address with a different `city` while preserving the remaining fields.
3. Read back the full address and assert neither `street` nor `geo` was lost.
4. Verify the mapping returns the updated object identically to CQL.

In systems with concurrent writes, two operations replacing an address with frozen UDTs can overwrite each other; testing lost updates requires separate conditional mechanisms if business rules disallow losing data.

### 6.7. Test Case 14 — Static UDTs and Per-Row UDTs Are Never Confused

The schema has two columns sharing the same UDT type with different scopes:

- `default_address` is `STATIC` and shared across the partition.
- `shipping_address` is a regular column differing per activity.

Seed A1 with shipping address HCM and A2 with shipping address Ha Noi; the partition's default address is Da Nang. After changing default address to Hue:

- Both A1 and A2 see `default_address = Hue`.
- A1's `shipping_address` remains HCM.
- A2's `shipping_address` remains Ha Noi.
- Other partitions keep their own default addresses unchanged.

This test catches both wrong mapping annotations and wrong CQL update keys.

### 6.8. Test Case 15 — Nulls, Empty Collections, and Optional UDT Fields

At minimum, test the following scenarios:

| Input Data | Purpose | Appropriate Assertion |
|---|---|---|
| `geo = null` in address | Optional subfield | Reading back does not fail converter; property is null if that is the contract |
| `shipping_address = null` | Entire UDT absent | Do not fabricate an "empty" object unless mapper is configured to do so |
| `items = []` | No items | Reads zero items without synthesizing dummy items |
| `labels = empty set` | No labels | No reliance on order or special sentinel values for empty |
| `metadata` missing `locale` key | Absent key | `containsKey("locale")` is false |
| `items` containing a UDT with a null field | Incomplete nested value | Preserves valid fields and defined null handling |

Cassandra/Driver may **not preserve the distinction between null and empty collections the way an application expects** across every combination of schema, version, and write operation. Do not assert that `null` and `[]` are always preserved distinctly without verifying actual behavior. If business logic must distinguish those two states, consider an explicit status column.

### 6.9. Test Case 16 — Differences Between Java Types and CQL Types

Error-prone type pairs:

| CQL | Common Java Type | What to Verify |
|---|---|---|
| `uuid` | `UUID` | Do not turn into String and lose type safety in keys |
| `timestamp` | `Instant` | Millisecond precision, UTC timezone |
| `double` | `Double` | Null handling and floating-point precision |
| `int` | `Integer` | Avoid null-unboxing to primitive |
| `list<frozen<UDT>>` | `List<ItemSnapshot>` | Nested converters, ordering, and null elements |
| `set<text>` | `Set<String>` | Uniqueness, no ordering assumptions |
| `map<text,text>` | `Map<String,String>` | Key/value pairs and partial map mutations |

If the environment uses custom converters, test both `WritingConverter` and `ReadingConverter`. For UDTs containing decimals or dates, add scale/precision and timezone tests accordingly. "Save and read back" tests using the same converter might miss symmetric bugs in both directions, so add **CQL readback** or independent fixtures.

## 7. Testing at Two Layers: Repository and CQL

A reliable test pattern uses two distinct verification phases.

### 7.1. Phase A — Write via Spring Data, Read via CQL

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant R as Repository / CassandraTemplate
    participant C as Apache Cassandra
    participant D as CqlSession
    T->>R: save(entity with composite key + UDT)
    R->>C: CQL write
    T->>D: SELECT by known key
    D->>C: CQL read
    C-->>D: Row + UDT + static
    D-->>T: CQL values
    Note over T: Assert keys, static, nested fields
~~~

Purpose: verify Spring Data generates proper CQL and serializes fields accurately. Reading with the driver prevents symmetric serialize/deserialize bugs from allowing repository round-trip tests to pass falsely.

### 7.2. Phase B — Write via CQL, Read via Spring Data

Seed a row containing UDTs and collections directly using a prepared statement/`UdtValue`, then call:

~~~java
Optional<ActivityByCustomer> actual =
    repository.findById(new ActivityKey(
        tenantA, customerX, time9, idAt9Smaller));

assertThat(actual).isPresent();
assertThat(actual.orElseThrow().getId().getTenantId())
    .isEqualTo(tenantA);
~~~

Add assertions for `getCustomerSegment()`, `getShippingAddress()`, `getItems()`, and `getMetadata()`. This verifies **actual deserialization**, independent of how Spring Data writes data.

The Java Driver lets you construct nested UDTs from metadata:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.type.UserDefinedType;

UserDefinedType geoType = session.getMetadata()
    .getKeyspace(CqlIdentifier.fromCql("knowledge_test"))
    .orElseThrow()
    .getUserDefinedType(CqlIdentifier.fromCql("geo_point"))
    .orElseThrow();

UdtValue geoValue = geoType.newValue()
    .setDouble("lat", 10.776)
    .setDouble("lon", 106.701);

// Build shipping_address.newValue() and setUdtValue("geo", geoValue),
// then bind into a prepared statement for the frozen UDT column.
~~~

Do not string-interpolate UDT representations into SQL when values contain special characters; use prepared statements and proper codecs to avoid quoting errors.

### 7.3. Testing `CassandraTemplate`

`CassandraTemplate` provides a different access path from repositories. Tests should cover operations the application actually uses, such as:

- `insert` of an entity with a new composite key.
- `selectOne` or `select` using a query containing the complete partition key.
- `update` of a single non-static column at a full key.
- Updating static columns via explicit CQL and verifying the entity read back.
- UDT conversion when using custom converters or `MappingCassandraConverter`.

You do not need to duplicate the entire test matrix across both repository and template if both paths share the same mapping. Focus on behaviors with differing risk: generated update CQL, null/unset handling, key binding, and conversions.

## 8. Avoiding False Tests Caused by Data/Transactions/Environment

### 8.1. A Single Container Does Not Prove Distributed Consistency

A single-node Cassandra Testcontainers instance is great for verifying:

- Schema, primary keys, and clustering order.
- Static column semantics.
- UDT codecs, converters, and query validity.
- Basic insert, update, delete, and paging operations.

However, it **does not prove** the application handles replica lag, network partitions, consistency levels across multiple DCs, or timeouts when replicas fail. Those requirements need dedicated integration/chaos tests on the appropriate topology. In single-replica tests, do not assume `LOCAL_QUORUM` exhibits the same operational traits as a multi-replica cluster.

### 8.2. Tests Must Not Assume Transaction Rollbacks

Spring Boot tests on relational databases rely on `@Transactional` and end-of-test rollback. Never assume that mechanism restores Cassandra to its initial state.

Instead:

- Use a dedicated keyspace or test keys with fixed/unique UUIDs.
- Delete data by exact partition/full primary key after tests when needed.
- If using `TRUNCATE`, use it only on tables **dedicated** to the suite and avoid concurrent suites sharing them.
- Never let parallel tests contend on the same `static column` inside the same partition.

A test passing because of leftover data from a previous test is a false positive. A test failing because another test altered static columns in the same partition is a fixture isolation bug, not necessarily a mapping bug.

### 8.3. DDL and Schema Metadata

After creating UDTs and then tables referencing those UDTs, ensure schema propagation completes enough for the driver to see the metadata. In multi-node clusters, schema agreement can take time. If a test runs `ALTER TYPE` and immediately reads stale metadata, errors can stem from unsynchronized schema state.

Do not alter shared UDTs across parallel tests. For schema evolution scenarios, run a dedicated suite:

1. Create UDT with initial fields.
2. Write legacy fixture data.
3. `ALTER TYPE` to add optional fields.
4. Verify the new client/mapping reads both legacy and new data per contract.
5. Refresh container/metadata as needed.

Do not treat `ALTER TYPE` succeeding as automatic proof of backward compatibility.

## 9. Paging and Composite Key Stability Tests

Composite clustering keys directly govern **paging**. When querying an activity list by partition, tests should ensure all pages return in order without missing or duplicate rows on an **unchanging dataset**.

~~~java
SimpleStatement statement = SimpleStatement.builder("""
    SELECT occurred_at, activity_id, kind
    FROM knowledge_test.activity_by_customer
    WHERE tenant_id = ? AND customer_id = ?
    """)
    .addPositionalValues(tenantA, customerX)
    .setPageSize(2)
    .build();

ResultSet result = session.execute(statement);

// With Java Driver paging, the iterator may automatically fetch more pages.
// Use getAvailableWithoutFetching() / paging state when needed
// to control page boundaries for pagination API testing.
List<Row> allRows = result.all();

assertThat(allRows).hasSize(5);
~~~

This example checks only row count; a complete test must assert every `(occurred_at, activity_id)` in expected order. To test the **actual paging path**, use the appropriate paging state API of your driver, request each page explicitly, and verify no missing or duplicate keys. Never confuse `setPageSize(2)` with a total limit of two rows: the Java Driver automatically fetches subsequent pages.

Under concurrent inserts/deletes, Cassandra does not provide snapshot isolation across a sequence of paged queries. Never assert that all pages form an immutable snapshot while writes occur concurrently. Deterministic paging tests require static data; concurrent write cases need a different contract.

## 10. Testing Failure Cases and Bad Schemas

Several negative cases are worth testing because they catch configuration bugs early:

| Negative Case | Trigger | What to Verify |
|---|---|---|
| Query missing part of partition key | `WHERE customer_id = ?` | Rejected or disallowed at the application layer |
| Mapped key points to wrong column | Wrong name/ordinal/type | Fails against real schema or caught by schema metadata assertions |
| Incomplete key components | Null/partial entity ID | Does not write a valid row; fails explicitly rather than silently binding wrong values |
| Writing a regular column with only partition key | `UPDATE kind = ?` missing clustering keys | Must not fabricate an ambiguous "activity" |
| Subfield update on frozen UDT | Attempting to mutate `shipping_address.city` directly | Must not be treated as a valid partial update for a frozen value |
| Missing converter for nested UDT | `List<ItemSnapshot>` fails serialization | Test fails at mapper layer instead of only asserting Java objects |
| Unintended static overwrite | `save` new row with null static field | Caught via CQL readback of the full partition |
| Masking wrong keys with `ALLOW FILTERING` | Multi-partition scan | Query contract tests reject off-design queries |
| Timestamps with nanos | `Instant` finer than milliseconds | Normalize or test round-trip against CQL precision |
| Tests sharing a partition | Two tests both modifying `customer_segment` | Isolate fixtures and remove execution-order dependencies |

If the application needs automated schema validation, read driver metadata and assert partition key structure, clustering columns, clustering order, static columns, and CQL types. This is a useful extra check when multiple schema versions exist across deployment pipelines.

## 11. Testing Performance Boundaries Tied to Table Design

The main goal of this lesson is **correct behavior**, yet certain tests help catch queries accessing improper scopes:

1. **Query contract:** every list query includes both `tenant_id` and `customer_id`. Any sorting relies solely on supported clustering order.
2. **Page size:** confirm controllers/services do not load an entire partition by default; the driver can fetch more pages if an iterator drains everything.
3. **Partition size:** data grows with a customer's activity count; if partitions get too large, design time buckets and rewrite key tests accordingly.
4. **Nested UDT payload size:** lists containing too many items bloat rows, affecting reads/writes and compaction. Enforce contract payload limits and test boundary sizes.
5. **Static write contention:** frequent segment updates for the same customer contend on one partition; monitor latency and concurrent update rules.
6. **Tombstones on delete/UDT replacement:** frequent updates to frozen fields or collection deletions increase tombstones; measure performance in environments with representative data and compaction.

Performance tests should document hardware, node count, replication factor, data volume, consistency level, warmup, p95/p99 latency, and concurrency level. Avoid brittle assertions like "query must take under 5 ms" on CI containers, which fail due to runner noise and do not reflect production bottlenecks. Use isolated benchmarks to validate operational targets.

## 12. Minimum Project Test Matrix

| ID | Group | Test | Completion Evidence |
|---|---|---|---|
| K1 | Composite key | Both partition keys provided, reads exact set | No cross-tenant/cross-customer leakage |
| K2 | Composite key | `occurred_at DESC`, `activity_id ASC` | Exact order even on timestamp ties |
| K3 | Composite key | Two activities with same timestamp, different IDs | Both rows exist and look up independently |
| K4 | Composite key | Duplicate write on full key | Upserts same row without creating extra rows |
| K5 | Composite key | Query missing partition key | Fails per rules, no `ALLOW FILTERING` |
| S1 | Static column | Update one partition | All rows in partition read the same static value |
| S2 | Static column | Another partition | Completely unaffected |
| S3 | Static column | Delete clustering row | Static value and remaining rows stay intact |
| S4 | Static column | Delete static column explicitly | Static column cleared, regular columns stay intact |
| S5 | Static column | Spring Data `save` with missing static | Does not accidentally wipe or miswrite per contract |
| U1 | Nested UDT | Write via Spring, read via CQL | All fields and nested geo intact |
| U2 | Nested UDT | Write via CQL, read via Spring | Converters accurate in both directions |
| U3 | Collection | List of two UDT items | Preserves order and nested fields |
| U4 | Collection | Set and map | Uniqueness and key/value accuracy |
| U5 | Frozen UDT | Full address replacement | No loss of preserved subfields |
| U6 | Null/empty | Optional fields and empty collections | Clear read contract |
| P1 | Paging | Multi-page read in one partition | No missing/duplicate rows on stable fixture |
| E1 | Environment | Each test isolates data | No execution-order dependency |
| E2 | Schema | Column/key/type metadata | Real schema matches mapping model |

Not every test case must run at every test layer. For instance, K1–K5 and S1–S4 fit real CQL tests, U1–U6 fit bidirectional Spring/Driver checks, and S5 exercises the actual repository/template path in use. Every assertion should be written to fail if a specific bug occurs.

## 13. Step-by-Step Workflow

### Step 1 — Identify Business Queries

For example, "retrieve the 20 latest activities for a customer in a tenant." Write the CQL query accessing by `tenant_id + customer_id`, identifying sort fields and projected fields.

### Step 2 — Lock Schema and Mapping

Specify clearly:

- Partition key pair, clustering order, and tie-breaker column.
- Which columns are static.
- Which columns are UDTs or collections, and where `frozen` applies.
- Type conversions between Java and Cassandra.

Build the schema using migrations or controlled test scripts rather than letting entities auto-create a table differing from production while tests stay green.

### Step 3 — Build Minimal Fixtures That Expose Bugs

Two partitions are not enough to catch tenant/customer cross-bleed; use three partitions as shown in Section 3.2. Include multiple rows per partition to catch static column bugs, matching timestamps to catch tie-breaker bugs, and at least two UDT items to catch ordering bugs.

### Step 4 — Write CQL Assertions First

Verify partition boundaries, clustering order, static scope, and UDT values in raw data. Once those invariants pass, add Spring Data path tests to catch mapping/converter errors.

### Step 5 — Add Negative and Null-Handling Tests

Test missing keys, null fields, empty collections, frozen replacements, mapper writes missing static columns, and contract-violating CQL. Where behavior depends on library version, record the observed behavior and required application contract.

### Step 6 — Separate Concurrency and Performance Tests

Static-update contention, write timeouts, multi-page reads, and large partitions belong in dedicated suites; mixing them into basic mapping tests makes suites slow, hard to diagnose, and flaky.

## 14. Practice Exercise

Given key:

~~~text
PRIMARY KEY ((tenant_id, customer_id), occurred_at, activity_id)
CLUSTERING ORDER BY (occurred_at DESC, activity_id ASC)
~~~

In partition `(T1, C1)` there are three activities: E1 at 08:00, E2 at 09:00, and E3 at 09:00; `activity_id(E2)` is smaller than `activity_id(E3)`. All three currently observe `customer_segment = BASIC`. E1 has two nested UDT items; E2 has label set `{"vip", "mobile"}`.

**Questions:**

1. Write the return order of activities when querying this partition.
2. If you update only `customer_segment = VIP` with `WHERE tenant_id = T1 AND customer_id = C1`, which activities must see `VIP`?
3. If you create activity E4 under `(T2, C1)`, does E4 automatically inherit `VIP`?
4. If you delete E2 by full primary key, do E1 and E3 still see `VIP`?
5. To edit `geo.lon` inside E1's `shipping_address frozen<shipping_address>`, what portion of the data must be rewritten?
6. For `labels set<text>`, should you assert that `"vip"` appears before `"mobile"`?
7. Which test setup catches a bug where a converter mis-serializes `items[1].destination.geo` and the repository mis-deserializes it symmetrically?

**Verification hints:** The order must be E2, E3, E1 (09:00 before 08:00, and E2 has a smaller UUID than E3). All of E1/E2/E3 in partition T1/C1 see `VIP`; E4 in another partition does not. Deleting E2 does not delete the static value; E1/E3 still see `VIP`. A frozen UDT must be rewritten as a complete value containing all fields to preserve. Sets have no insertion order. To catch symmetrically broken bidirectional converters, test **Spring write → CQL read** or **CQL write → Spring read** using independent fixtures.

## 15. Key Takeaways

**Composite primary keys determine query paths.** Test all partition components, clustering order, tie-breaker keys for equal timestamps, and upsert behavior on full keys.

**Static columns belong to the partition.** A single change can affect values read across multiple rows. Tests need multiple rows in one partition and at least one other partition to catch scope errors.

**Nested UDTs must be verified at the Java–CQL boundary.** Round-trips using the same converter can mask bugs. Combine repository/`CassandraTemplate` with `CqlSession`, testing nested values, `frozen`, `list`, `set`, `map`, null/empty, and precision.

**Test environments must reflect Cassandra semantics.** Cassandra containers are great for verifying schemas and mappings; distributed cluster guarantees for replicas, consistency, and contention must be tested separately when part of the application contract. Reliable test results come from isolated fixtures, invariant-based assertions, and clearly reproducible failures.

---

**Reference areas during implementation:** Apache Cassandra CQL documentation on composite primary keys, static columns, user-defined types, collection types, frozen values, query ordering, and paging; Spring Data Cassandra documentation on mapping annotations, repositories, `CassandraTemplate`, and conversions; Java Driver documentation on `CqlSession`, `UdtValue`, prepared statements, and paging; Testcontainers documentation on the Cassandra module. Verify exact APIs and packages against the pinned versions in your project.
