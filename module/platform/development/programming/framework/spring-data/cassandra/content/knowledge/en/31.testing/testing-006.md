# Initializing Keyspace, Tables, UDTs, and Indexes for Tests

When testing an application using **Spring Data Cassandra**, inserting a few objects into the database is not enough. The test suite needs a **valid, reproducible schema ready before executing queries**, including the keyspace, user-defined types (UDTs), tables, partition keys, clustering keys, and indexes if required by the test scenario. A missing schema or one created in the wrong order can cause tests to fail as soon as the Spring context initializes; leftover schema from a previous run can cause incorrect test outcomes that are hard to diagnose.

This lesson belongs to the **Testing** chapter of `SPRING_DATA_CASSANDRA`. The goal is to initialize schemas for integration tests against Apache Cassandra using CQL and the Java Driver, then connect Spring Data Cassandra `Repository`/`CassandraTemplate` to that schema. This approach applies to testing entity mapping, partition-key queries, UDTs, indexes, consistency, and paging; performance topics must be verified in a more representative environment than a single container.

## 1. When Should a Real Schema Be Initialized?

Distinguish two testing layers:

| Test Type | Database | What Can Be Verified |
| --- | --- | --- |
| Unit tests for services and business logic | Can mock `Repository` or `CassandraOperations` | Logic branching, application-layer mapping, handling exceptions thrown by mocks. |
| Integration tests with real Cassandra | Cassandra via Testcontainers or a test cluster | Valid CQL, primary keys, codecs, UDTs, CRUD, query methods, indexes, real schema, and connection behavior. |

Mocks cannot prove that a `SELECT` satisfies partition key rules or that `@UserDefinedType` matches the CQL definition. For those requirements, tests must run against real Cassandra. **Do not use H2 or an in-memory relational database to emulate Cassandra**: partition/clustering models, CQL, and indexing differ significantly.

General workflow:

```mermaid
flowchart TD
    A[Start test Cassandra] --> B[Read datacenter and open admin connection]
    B --> C[CREATE KEYSPACE]
    C --> D[CREATE TYPE UDT]
    D --> E[CREATE TABLE]
    E --> F[CREATE INDEX if needed]
    F --> G[Verify schema and sync metadata]
    G --> H[Initialize Spring context / CqlSession for keyspace]
    H --> I[Seed test data]
    I --> J[Run Repository / CassandraTemplate / CQL]
    J --> K[Clean up data and release resources]
```

**Important principle:** create the keyspace first because the application session may be configured to connect directly to that keyspace; UDTs must exist before creating tables with columns using those UDTs; indexes can only be created after their target tables.

## 2. Designing a Sample Schema Around Queries

Suppose an ordering feature needs to:

1. List a customer's orders sorted by most recent creation time.
2. Find an order by `customer_id`, `created_at`, and `order_id`.
3. Read/write a structured shipping address.
4. Test querying by status via an **experimental index**.

We use keyspace `test_orders`, UDT `shipping_address`, and table `orders_by_customer`:

| Component | Role | Testing Purpose |
| --- | --- | --- |
| Keyspace `test_orders` | Namespace and replication config | Verify connection settings and isolate test data. |
| UDT `shipping_address` | Groups `street`, `city`, `postal_code` | Test driver codecs and UDT mapping in entities. |
| Partition key `customer_id` | Places a customer's orders in one logical partition | Matches customer queries; supports testing `WHERE` rules. |
| Clustering keys `created_at`, `order_id` | Orders records in the partition, distinguishes same-timestamp orders | Verify result ordering and composite keys. |
| Secondary index on `status` | Illustrates an index-backed query test path | Verify DDL and index-supported queries, **not assumed optimal in production**. |

The schema below is intended for **integration testing**. In production, table and index design must start from real query patterns, data volume, and partition distribution. Indexes cannot replace query-driven table design.

## 3. Initializing the Keyspace

For **single-node Cassandra** running tests on a personal machine or CI, use replication factor `1`. Example using `NetworkTopologyStrategy` for a datacenter named `datacenter1`:

```sql
CREATE KEYSPACE IF NOT EXISTS test_orders
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 1
}
AND durable_writes = true;
```

The name `datacenter1` is simply a common example in Cassandra test environments. **It must match the actual datacenter** of the container/cluster; verify with:

```sql
SELECT data_center FROM system.local;
```

In multi-node Cassandra, the replication factor must fit the node count and test type. A container with RF = 1 is enough to test basic CQL/mapping, but **does not fully simulate** quorum, failover, replica consistency, or node-loss behavior. Tests covering those properties require a multi-node cluster and corresponding replication settings.

`IF NOT EXISTS` lets the script rerun without failing if the keyspace already exists. It **does not verify** that an existing keyspace has the right replication config; if a test requires specific RF/datacenter settings, inspect schema metadata or start from a fresh environment.

**Do not open a `CqlSession` with `keyspace = test_orders` before the keyspace exists.** Create an admin session connecting to the cluster **without specifying a keyspace**, run `CREATE KEYSPACE`, and only then create the session used by Spring Data Cassandra.

## 4. Creating UDTs Before Creating Tables

UDTs represent a structured group of attributes and are mapped by Spring Data Cassandra via `@UserDefinedType`.

```sql
CREATE TYPE IF NOT EXISTS test_orders.shipping_address (
    street text,
    city text,
    postal_code text
);
```

Create a table using the UDT as `frozen`:

```sql
CREATE TABLE IF NOT EXISTS test_orders.orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    shipping frozen<shipping_address>,
    total decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
)
WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In `CREATE TABLE`, `shipping_address` resolves inside the table's keyspace. If tooling/scripts require a fully qualified name, you can use `frozen<test_orders.shipping_address>` when supported by your Cassandra version's syntax.

### Key Points About Keys and UDTs

- **Partition key** is `customer_id`; orders for the same customer live in the same logical partition. If a customer accumulates too many orders, consider time bucketing in production design.
- **Clustering keys** are `created_at` and `order_id`. Two orders with the same `created_at` remain distinct thanks to `order_id`.
- `CLUSTERING ORDER BY` declares logical storage order within a partition; tests can assert list ordering after inserting multiple orders.
- `frozen<shipping_address>` causes the entire UDT to be treated as a single column-level value; updating an individual field may require rewriting the whole UDT value. Mapping tests should reflect this choice.
- CQL's `timestamp` represents an instant in time; in Java mapping, use an appropriate time type such as `Instant` and check expected precision.

Example of a UDT entity at the Spring Data Cassandra layer:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("shipping_address")
public class ShippingAddress {
    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    // Constructors, getters, and setters matching the mapping strategy in use.
}
```

Tests should read back an entity containing `shipping` to verify bidirectional conversion of UDT fields. Wrong field names in `@Column`, missing types, or mismatched keyspaces will not be caught if you only test with mocks.

## 5. Creating Indexes for Tests

An example **classic secondary index (2i)** to verify index creation and usage:

```sql
CREATE INDEX IF NOT EXISTS orders_by_customer_status_idx
ON test_orders.orders_by_customer (status);
```

After seeding test data, verify that the following CQL executes without `ALLOW FILTERING`:

```sql
SELECT customer_id, created_at, order_id, status
FROM test_orders.orders_by_customer
WHERE status = 'CREATED';
```

This is an **index test query on a small dataset**. In real Cassandra, 2i has limitations regarding distributed query cost, selectivity, and data distribution; it is not automatically suitable for finding every order in a given status cluster-wide. If production features genuinely query by `status` frequently, consider an `orders_by_status` table or indexing features suited to your Cassandra version (such as SAI where supported), paired with performance benchmarks.

`CREATE INDEX IF NOT EXISTS` only checks whether an index name exists; it **does not guarantee** the existing index has the same definition or is immediately ready to serve all queries. For schema tests, verify metadata and wait for readiness before running index-dependent assertions if the environment builds indexes asynchronously.

## 6. Putting DDL in a Fixed Bootstrap

Avoid scattering schema creation across individual test methods. Instead, maintain **a single source of schema truth**: `.cql` scripts executed by a migration tool, or a clearly ordered bootstrap function using `CqlSession`.

Example in Java Driver 4.x running each DDL statement explicitly, avoiding splitting CQL scripts with `String.split(";")` since complex syntax may contain delimiters inside literals or definitions:

```java
import com.datastax.oss.driver.api.core.CqlSession;

public final class TestSchema {
    private TestSchema() {}

    public static void initialize(CqlSession admin) {
        admin.execute("""
            CREATE KEYSPACE IF NOT EXISTS test_orders
            WITH replication = {'class': 'NetworkTopologyStrategy',
                                'datacenter1': 1}
            AND durable_writes = true
            """);

        admin.execute("""
            CREATE TYPE IF NOT EXISTS test_orders.shipping_address (
                street text, city text, postal_code text
            )
            """);

        admin.execute("""
            CREATE TABLE IF NOT EXISTS test_orders.orders_by_customer (
                customer_id uuid,
                created_at timestamp,
                order_id uuid,
                status text,
                shipping frozen<shipping_address>,
                total decimal,
                PRIMARY KEY ((customer_id), created_at, order_id)
            ) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC)
            """);

        admin.execute("""
            CREATE INDEX IF NOT EXISTS orders_by_customer_status_idx
            ON test_orders.orders_by_customer (status)
            """);
    }
}
```

The example uses **Java 17+** (text blocks), Spring Boot 3.x, and Java Driver 4.x. In real systems, managing DDL via versioned migrations or `.cql` resources is often more convenient as schemas grow; most importantly, avoid having multiple mechanisms simultaneously auto-create or alter schemas from conflicting definitions.

Some Spring Data Cassandra versions support schema actions via framework configuration. You can use them for simple entity tests, provided you verify they create the exact UDTs, indexes, tables, keys, and CQL properties under test. When a reliable, consistent schema is required for integration tests, **controlled DDL/migrations** are easiest to verify.

## 7. Integrating with Testcontainers and Spring Boot

Testcontainers spins up an ephemeral Cassandra instance for integration tests. A common pitfall is **timing**: JUnit's `@BeforeAll` is not guaranteed to run before Spring Boot initializes the application context. If Spring's session config already specifies `test_orders` before the keyspace exists, context initialization can fail before reaching `@BeforeAll`.

The example below proactively starts the container and creates the schema in a static initializer before providing connection properties to Spring. This pattern illustrates **a single integration test class**; large projects should encapsulate container/bootstrap lifecycles in shared test infrastructure.

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.CassandraContainer;

@SpringBootTest
class CassandraSchemaIntegrationTest {
    private static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>("cassandra:4.1");

    static {
        CASSANDRA.start();

        // Admin session not yet bound to keyspace test_orders.
        try (CqlSession admin = CqlSession.builder()
                .addContactPoint(new InetSocketAddress(
                    CASSANDRA.getHost(), CASSANDRA.getMappedPort(9042)))
                .withLocalDatacenter("datacenter1")
                .build()) {
            TestSchema.initialize(admin);
        }
    }

    @DynamicPropertySource
    static void cassandraProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points", CASSANDRA::getHost);
        registry.add("spring.cassandra.port", () -> CASSANDRA.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter", () -> "datacenter1");
        registry.add("spring.cassandra.keyspace-name", () -> "test_orders");
    }

    @Autowired
    CqlSession session;

    @Test
    void keyspaceAndTableAreAvailable() {
        assertNotNull(session.execute("""
            SELECT table_name
            FROM system_schema.tables
            WHERE keyspace_name = 'test_orders'
              AND table_name = 'orders_by_customer'
            """).one());
    }
}
```

**Project-specific adjustments:**

- Add the Testcontainers Cassandra dependency and JUnit integration matching your project version to test scope; module packages can change across Testcontainers major versions.
- The example assumes the container uses datacenter `datacenter1`. If your actual image/config differs, update keyspace replication, `.withLocalDatacenter(...)`, and `spring.cassandra.local-datacenter` **consistently**.
- The `spring.cassandra.*` properties apply to Spring Boot 3.x; projects on other Spring Boot generations must check the corresponding property prefixes and configuration format.
- If the Spring application configures schema actions to auto-create tables at startup, align them with the bootstrap so two competing DDL sources do not clash.
- Testcontainers typically requires Docker or a compatible container runtime. In CI, verify container startup capability and RAM allocation before running the suite.

Test classes can `@Autowired` `CassandraRepository`, `CassandraTemplate`, or `ReactiveCassandraTemplate` instead of just `CqlSession`; the example above first verifies the baseline condition that real Cassandra has the table. When multiple test classes share a container, manage **container lifecycle and Spring TestContext caching** uniformly to avoid stale contexts pointing to a stopped container.

## 8. Verifying All Four Components After Bootstrap

Successful DDL execution alone is not enough: tests should confirm that the keyspace, UDT, table, and index match expectations. Cassandra exposes metadata tables in `system_schema`:

```sql
-- Does the keyspace exist?
SELECT keyspace_name, replication
FROM system_schema.keyspaces
WHERE keyspace_name = 'test_orders';

-- Does the UDT exist with the right field names?
SELECT type_name, field_names, field_types
FROM system_schema.types
WHERE keyspace_name = 'test_orders'
  AND type_name = 'shipping_address';

-- Does the table exist?
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'test_orders'
  AND table_name = 'orders_by_customer';

-- Does the index exist?
SELECT index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'test_orders'
  AND table_name = 'orders_by_customer';
```

In addition to checking names, inspect `system_schema.columns` or driver metadata for `kind`, `position`, `clustering_order`, and column types. This catches cases where a table already exists with the wrong primary key yet `CREATE TABLE IF NOT EXISTS` silently succeeds.

For UDTs, test writing and reading real values with the Java Driver:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.data.UdtValue;
import java.time.Instant;
import java.util.UUID;

var keyspace = session.getMetadata()
    .getKeyspace(CqlIdentifier.fromCql("test_orders"))
    .orElseThrow();

var addressType = keyspace
    .getUserDefinedType(CqlIdentifier.fromCql("shipping_address"))
    .orElseThrow();

UdtValue shipping = addressType.newValue()
    .setString("street", "1 Test Street")
    .setString("city", "Ha Noi")
    .setString("postal_code", "100000");

UUID customerId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
Instant createdAt = Instant.now();

session.execute(SimpleStatement.builder("""
        INSERT INTO test_orders.orders_by_customer
            (customer_id, created_at, order_id, status, shipping, total)
        VALUES (?, ?, ?, ?, ?, ?)
        """)
    .addPositionalValues(customerId, createdAt, orderId,
                         "CREATED", shipping, new java.math.BigDecimal("125.50"))
    .build());

Row row = session.execute(SimpleStatement.builder("""
        SELECT shipping, status
        FROM test_orders.orders_by_customer
        WHERE customer_id = ? AND created_at = ? AND order_id = ?
        """)
    .addPositionalValues(customerId, createdAt, orderId)
    .build()).one();

if (row == null) {
    throw new AssertionError("Could not read back the test order");
}
UdtValue actual = row.getUdtValue("shipping");
if (actual == null || !"Ha Noi".equals(actual.getString("city"))) {
    throw new AssertionError("UDT mapping is incorrect");
}
```

The snippet above illustrates the body of a test or helper method receiving `CqlSession session`; place it inside a test class with the appropriate imports and lifecycle. It directly verifies that both the UDT codec and CQL work together. With Spring Data Cassandra, additionally verify that `Repository.save(...)` and `Repository.find...(...)` preserve the address, composite key, and fields upon read-back.

### Why Is `IF NOT EXISTS` Alone Not Enough?

Suppose yesterday the table used `PRIMARY KEY (customer_id, order_id)`; today the entity changed to `PRIMARY KEY ((customer_id), created_at, order_id)`. `CREATE TABLE IF NOT EXISTS` **does not alter** the old table. Tests can continue running against a schema that diverges from source code or fail with cryptic errors. For schema migration tests, run the migration on the prior version's state and verify the new schema; for independent tests, prefer creating a fresh environment/keyspace and validating the resulting structure.

## 9. Safe Test Data Creation and Cleanup

Schemas should only be created **once per appropriate lifecycle**; fixture data generally needs isolation **per test**. Common approaches:

| Isolation Approach | Suitable When | Notes |
| --- | --- | --- |
| Use `UUID.randomUUID()` as partition key per test | Many independent tests share the same table | No dependency on data from other tests; monitor accumulated data over long runs. |
| `DELETE` by full primary key after test | Test creates few rows and knows exact keys | Avoid accidentally deleting data owned by parallel tests. |
| `TRUNCATE` table | Sequential suite on a dedicated test database | Wipes the **entire** table; never use when parallel tests share the table. |
| Dedicated keyspace/container per suite | Schema tests, migration tests, or strong isolation needs | Slower startup; avoids name and configuration collisions. |

Example deleting a single row by exact primary key:

```sql
DELETE FROM test_orders.orders_by_customer
WHERE customer_id = 2b06b38a-3d2c-4aad-93c2-95bd8bac960b
  AND created_at = '2026-11-20T08:30:00Z'
  AND order_id = 0b9f0fb9-195f-47d3-9485-480b3cf9d395;
```

In test code, pass UUID/timestamp values via bound parameters instead of string concatenation. If a suite uses `TRUNCATE`, only run it on a **dedicated test keyspace** and ensure no parallel tests rely on that table's data.

Note: Cassandra is a distributed database, so timing, propagation, and consistency behavior can affect results when testing across multiple sessions or nodes. Tests solely verifying CRUD/mapping should make data, queries, and consistency levels explicit; never use `Thread.sleep(...)` as a default synchronization mechanism. For index tests, confirm schema agreement and index build status according to your Cassandra version; for multi-node tests, use bounded-timeout condition waits with clear error reporting.

## 10. Common Errors

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `Keyspace ... does not exist` on Spring startup | Spring created a keyspace-bound session before bootstrap | Create the keyspace via an admin session before building the Spring context. |
| Cannot connect due to `local datacenter` | Driver datacenter differs from actual Cassandra | Check `system.local.data_center`; align driver and replication settings. |
| `Unknown type shipping_address` | `CREATE TABLE` ran before `CREATE TYPE`, or UDT is in another keyspace | Create UDTs first; use matching keyspace and type names. |
| `InvalidQueryException` due to missing partition key | Query does not match Cassandra primary key | Design tables around queries; inspect the `WHERE` clause. |
| Spring mapping fails on a UDT field | Field name/type/codec or Java structure mismatches schema | Cross-check `system_schema.types`, `@UserDefinedType`, `@Column`, and run a round-trip test. |
| `CREATE ... IF NOT EXISTS` succeeds but test fails | Old schema with a different definition exists | Use a clean environment or assert exact metadata. |
| Index query does not reflect production performance | Small dataset, single node, or 2i unsuitable for workload | Use only for functional tests; benchmark on representative cluster and data. |
| Tests pass individually but fail in parallel | Shared keyspace/table, `TRUNCATE`, or shared fixture data | Isolate partitions/tests or keyspaces; manage suite lifecycles. |

## 11. Checklist Before Running the Integration Test Suite

- [ ] Test Cassandra has started, is accepting connections, and the datacenter is confirmed.
- [ ] The admin session is **not bound to a nonexistent keyspace**.
- [ ] The keyspace is created with replication appropriate for the test environment type.
- [ ] UDTs are created **before** tables referencing them.
- [ ] Partition/clustering keys, sort order, data types, and column names match entities/repositories.
- [ ] Indexes are created only when required by tests; never use indexes as a shortcut around query-driven table design.
- [ ] Spring Data Cassandra initializes after schema bootstrap, using the right keyspace and configuration version.
- [ ] Tests check schema metadata, perform a real data write/read, and verify UDT round-trips.
- [ ] Fixture data is isolated; cleanup logic does not wipe other tests' data.
- [ ] CI controls container lifecycles, timeouts, resources, and schema/index readiness waits.

**Key takeaway:** a reliable Cassandra integration test requires a **reproducible schema**, **correct dependency ordering**, and **data isolation**. Create keyspace → UDT → table → index, and only then initialize the Spring session and run `Repository`/`CassandraTemplate`. Always inspect actual schema structure, because `IF NOT EXISTS` only avoids duplicate-creation errors without guaranteeing that an existing schema matches the test.
