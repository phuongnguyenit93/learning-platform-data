# Testing Derived Queries, `@Query`, and Invalid Conditions in Spring Data Cassandra

## 1. Testing Objectives

**Spring Data Cassandra** enables access to Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL. A repository can generate queries from method names (*derived queries*) or execute CQL declared in `@Query`. However, a syntactically valid Java method **does not guarantee** that the query is valid under Cassandra's distributed model.

Unlike testing repositories solely with mocks, testing Cassandra queries must answer specific questions:

1. Does Spring Data resolve property names correctly—including properties inside composite primary keys—and map them to the right CQL column names?
2. Does the `WHERE` clause supply the partition key and obey clustering key rules?
3. Does a `@Query` bind parameters with the right types and order, without concatenating user values into CQL strings?
4. Are invalid queries actually rejected by Cassandra, and does the application recognize that error accurately?
5. Do valid queries return the expected partition, time boundaries, records, and ordering?
6. Are paging, consistency, and query cost tested within the proper boundaries of the test environment?

The ultimate goal is not simply "green tests." A solid test suite must catch **query-table design mismatches** before they show up under production load.

## 2. Test Fixtures Must Reflect Query-Driven Table Design

Suppose an application offers a feature to "list a customer's orders over time, newest to oldest." We design a table dedicated to this query pattern:

```sql
CREATE KEYSPACE IF NOT EXISTS commerce_test
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS commerce_test.orders_by_customer (
    customer_id text,
    created_at  timestamp,
    order_id    uuid,
    status      text,
    total       decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In this schema:

- `customer_id` is the **partition key**; queries typically scope by customer to read the target partition.
- `created_at` and `order_id` are **clustering columns**. They support conditions on key components in the proper order.
- `status` and `total` are regular columns. There is no secondary index or other lookup mechanism on `status` in this fixture.
- `created_at DESC` is the clustering order stored by the schema. Never assume results are sorted by an arbitrary column simply because the repository returns a `List`.

Choosing `uuid` for `order_id` lets fixtures use fixed UUIDs, avoiding confusion with version rules of the CQL `timeuuid` type. `decimal` maps naturally to `BigDecimal`; `timestamp` maps to `Instant`.

### 2.1. Entity and Composite Key Mapping

Example using Spring Data Cassandra in a Java project, with annotations from `org.springframework.data.cassandra.core.mapping`:

```java
@PrimaryKeyClass
public class OrderKey implements Serializable {
    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private String customerId;

    @PrimaryKeyColumn(
        name = "created_at", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED
    )
    private UUID orderId;

    // No-arg constructor, parameterized constructor, getters/setters,
    // equals and hashCode using all three key components.
}

@Table("orders_by_customer")
public class OrderByCustomer {
    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total")
    private BigDecimal total;

    // No-arg constructor, constructor taking (key, status, total),
    // getters/setters matching the mapping mechanism in use.
}
```

This shows the core declarations; imports and boilerplate are omitted. In real code, the key type requires consistent `equals`/`hashCode`, appropriate constructors/accessors, and an application connected to `commerce_test`. Never assume that changing `@PrimaryKeyColumn` annotations alone alters the primary key structure of an already existing table.

### 2.2. Repository Containing Both Valid Queries and Queries for Error Verification

```java
public interface OrderRepository
        extends CassandraRepository<OrderByCustomer, OrderKey> {

    // Condition on partition key via property path key.customerId.
    List<OrderByCustomer> findByKeyCustomerId(String customerId);

    // Valid condition: partition key + range on the first clustering key.
    List<OrderByCustomer>
        findByKeyCustomerIdAndKeyCreatedAtGreaterThanEqual(
            String customerId, Instant from);

    // Explicit CQL; ?0, ?1 are parameters bound by the framework.
    @Query("""
           SELECT * FROM orders_by_customer
           WHERE customer_id = ?0 AND created_at >= ?1
           """)
    List<OrderByCustomer> findRecentByQuery(
        String customerId, Instant from);

    // Intentionally invalid for the fixture schema: status is a non-key column,
    // with no index and without ALLOW FILTERING enabled.
    List<OrderByCustomer> findByStatus(String status);

    // Intentionally invalid: has partition key yet filters directly
    // on an unindexed regular column.
    @Query("""
           SELECT * FROM orders_by_customer
           WHERE customer_id = ?0 AND status = ?1
           """)
    List<OrderByCustomer> findStatusByQuery(
        String customerId, String status);
}
```

`@Query` here is `org.springframework.data.cassandra.repository.Query`, not the annotation of the same name from Spring Data JPA. The query strings above use Java text blocks (Java 15+); on older Java versions, use regular string literals.

The name `findByKeyCustomerId` follows the property path `key.customerId`. Spring Data Commons has rules for resolving nested property paths; if the model contains ambiguous names, consider underscores to mark property-path boundaries and **verify via integration tests**. The CQL emitted by Spring Data is the actual proof that the mapping is right.

The "intentionally invalid" methods are solely for negative tests. In production code, isolate them in a dedicated test repository or remove them once failure behavior has been verified.

## 3. Designing a Test Matrix Before Writing Assertions

The following table separates **expected data** from **expected Cassandra query rejections**:

| Query Under Test | Sample Condition | Expectation | What Is Verified |
| --- | --- | --- | --- |
| Derived: `findByKeyCustomerId` | `customer_id = 'KH-01'` | Succeeds, returns only KH-01 rows | Property path mapping to partition key |
| Derived: `...CreatedAtGreaterThanEqual` | Partition key + `created_at >= t2` | Succeeds, excludes rows older than `t2` | `GreaterThanEqual` operator and boundary value |
| Valid `@Query` | `customer_id = ?0 AND created_at >= ?1` | Succeeds, matches expected dataset | CQL, parameter binding, and conversion |
| Invalid derived query | `status = 'PAID'` | Rejected by Cassandra without index/filtering | Cannot arbitrarily filter on regular columns |
| Invalid `@Query` | Partition key + `status = ?1` | Rejected by Cassandra for current fixture | Supplying partition key is not enough for arbitrary `WHERE` |
| Missing partition key | Only `created_at >= t2` | Rejected in this schema | Partition/clustering selection rules |
| `@Query` with wrong column | `missing_column = ?0` | Rejected because column does not exist | CQL names must match schema |
| Bound value with quotes | Customer string containing `'` | Treated as data, does not alter CQL structure | Safe parameter binding |
| Nonexistent partition key | `customer_id = 'KH-X'` | Returns empty set, no CQL error | Distinguishing "no data" from "invalid query" |

**Matrix preconditions:** the fixture table has no index on `status`, does not use `ALLOW FILTERING`, and shares the same keyspace and schema version. If you add an index or change the table design, update expected outcomes accordingly. Do not hardcode an assumption that "querying by status is always invalid" across every Cassandra model.

## 4. Setting Up Integration Tests with Real Cassandra

A unit test writing only:

```java
when(orderRepository.findByKeyCustomerId("KH-01"))
    .thenReturn(List.of(order));
```

tests only mock behavior. It **does not execute CQL**, nor test Cassandra's parser, primary key metadata, driver codecs, or `WHERE` restrictions. Therefore, this testing layer should run against real Cassandra in an isolated environment, such as **Testcontainers**.

### 4.1. Preparing Schema When the Container Starts

Place the CQL statements from Section 2 into a test resource, such as `src/test/resources/cassandra/schema-test.cql`, so the container initializes the keyspace and table. Do not rely on schemas on a developer's machine or a shared keyspace.

Example configuration with Spring Boot 3.x, JUnit 5, and Testcontainers (adjust properties if using another Spring Boot version):

```java
@DataCassandraTest
@Testcontainers
class OrderRepositoryIT {

    @Container
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>("cassandra:5.0")
            .withInitScript("cassandra/schema-test.cql");

    @DynamicPropertySource
    static void cassandraProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points",
                     CASSANDRA::getHost);
        registry.add("spring.cassandra.port",
                     CASSANDRA::getFirstMappedPort);
        registry.add("spring.cassandra.local-datacenter",
                     () -> "datacenter1");
        registry.add("spring.cassandra.keyspace-name",
                     () -> "commerce_test");
        registry.add("spring.cassandra.schema-action",
                     () -> "NONE");
    }

    @Autowired OrderRepository repository;
    @Autowired CqlSession session;

    // Test methods in the following sections.
}
```

Key imports:

- `org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest`;
- `org.testcontainers.junit.jupiter.Testcontainers` and `Container`;
- `org.testcontainers.containers.CassandraContainer`;
- `org.springframework.test.context.DynamicPropertySource`, `DynamicPropertyRegistry`;
- `com.datastax.oss.driver.api.core.CqlSession`.

The project needs compatible dependencies for Spring Data Cassandra, the driver, Spring Boot Test, JUnit 5, AssertJ, and Testcontainers Cassandra. Depending on Spring Boot version, connection creation, keyspace declaration, and container auto-registration may vary; the example above illustrates the **isolation principle** rather than replacing project-specific configuration.

A single-node container with replication factor 1 is sufficient to catch mapping, CQL, and binding bugs. It **does not fully simulate** quorum, network partitions, or inter-replica latency in a multi-node cluster. Consistency and distributed performance properties require dedicated test environments.

### 4.2. Fixing Input Data for Each Test Run

You need at least two partitions and multiple timestamps within the same partition so tests cannot "pass by coincidence" when a query reads the wrong slice:

| Customer | UTC Time | Status | Purpose |
| --- | --- | --- | --- |
| KH-01 | 2026-01-01 09:00 | NEW | Row before timestamp cutoff |
| KH-01 | 2026-01-01 10:00 | PAID | Row right at timestamp cutoff |
| KH-01 | 2026-01-01 11:00 | PAID | Row after timestamp cutoff |
| KH-02 | 2026-01-01 10:30 | PAID | Detects partition bleed |

This can live directly in `OrderRepositoryIT`:

```java
private static final Instant FROM =
    Instant.parse("2026-01-01T10:00:00Z");

@BeforeEach
void seed() {
    // Only use TRUNCATE on the test's isolated keyspace/table.
    session.execute("TRUNCATE commerce_test.orders_by_customer");

    save("KH-01", "2026-01-01T09:00:00Z",
         "00000000-0000-4000-8000-000000000001", "NEW");
    save("KH-01", "2026-01-01T10:00:00Z",
         "00000000-0000-4000-8000-000000000002", "PAID");
    save("KH-01", "2026-01-01T11:00:00Z",
         "00000000-0000-4000-8000-000000000003", "PAID");
    save("KH-02", "2026-01-01T10:30:00Z",
         "00000000-0000-4000-8000-000000000004", "PAID");
}

private void save(String customerId, String timestamp,
                  String orderId, String status) {
    OrderKey key = new OrderKey(
        customerId,
        Instant.parse(timestamp),
        UUID.fromString(orderId)
    );
    repository.save(
        new OrderByCustomer(key, status, new BigDecimal("20.00"))
    );
}
```

The fixture snippet uses the constructors noted in the entity section. Each test must start from deterministic data. If the test suite runs in parallel, tests sharing the same table and executing `TRUNCATE` will interfere with one another: disable parallel execution for this group or use separate keyspaces/tables. Fixing UTC and UUIDs avoids flakiness from timezones or data generation order.

## 5. Testing Valid Derived Queries

### 5.1. Proper Partitioning and Excluding Other Customers' Data

```java
@Test
void derivedQueryReadsOnlyOnePartition() {
    List<OrderByCustomer> rows =
        repository.findByKeyCustomerId("KH-01");

    assertThat(rows).hasSize(3);
    assertThat(rows)
        .extracting(row -> row.getKey().getCustomerId())
        .containsOnly("KH-01");

    assertThat(repository.findByKeyCustomerId("KH-X"))
        .isEmpty();
}
```

The three-row result checks count; `containsOnly("KH-01")` checks for partition bleed. The `KH-X` case distinguishes a valid empty return from an invalid-query exception.

### 5.2. Testing `GreaterThanEqual` at Boundary Values

```java
@Test
void derivedQueryIncludesLowerBoundAndExcludesOlderRows() {
    List<OrderByCustomer> rows =
        repository
            .findByKeyCustomerIdAndKeyCreatedAtGreaterThanEqual(
                "KH-01", FROM);

    assertThat(rows)
        .extracting(row -> row.getKey().getCreatedAt())
        .containsExactlyInAnyOrder(
            Instant.parse("2026-01-01T10:00:00Z"),
            Instant.parse("2026-01-01T11:00:00Z")
        );
}
```

Using `containsExactlyInAnyOrder` here reflects that the test verifies **result set and filter boundary**. If you need to verify sort order, write a separate test grounded in the declared `CLUSTERING ORDER BY` and single-partition selection. Avoid accidentally forcing a filter-only method to satisfy an ordering not promised by its contract.

An additional test should cover `GreaterThan` (without `Equal`) if the application defines that method: at 10:00, the row at exactly 10:00 must be excluded. That catches accidental comparison operator swaps.

### 5.3. Cross-Checking Results with Independent CQL

For bugs where it is hard to tell query derivation apart from entity mapping, run a reference query with `CqlSession`:

```java
PreparedStatement prepared = session.prepare("""
    SELECT customer_id, created_at, order_id, status, total
    FROM commerce_test.orders_by_customer
    WHERE customer_id = ?
    """);

ResultSet result = session.execute(prepared.bind("KH-01"));
List<Row> rawRows = result.all();

assertThat(rawRows).hasSize(3);
```

This test has diagnostic value because it bypasses the repository query-building layer. If independent CQL succeeds while the derived query fails, check method names, property paths, and mapping metadata. If independent CQL also fails, check schema, keyspace, bound types, or fixture data first.

## 6. Testing `@Query` and Parameter Binding

### 6.1. Verifying Equivalent Result Sets

```java
@Test
void annotatedQueryFiltersByPartitionAndTime() {
    List<OrderByCustomer> rows =
        repository.findRecentByQuery("KH-01", FROM);

    assertThat(rows)
        .extracting(row -> row.getKey().getCreatedAt())
        .containsExactlyInAnyOrder(
            Instant.parse("2026-01-01T10:00:00Z"),
            Instant.parse("2026-01-01T11:00:00Z")
        );
}
```

In `@Query`:

- `?0` corresponds to the first parameter `customerId`, `?1` corresponds to `from`.
- Names in CQL are **physical column/table names**, not Java property names.
- Parameters should be bound by the framework; never concatenate user data strings into CQL statements.
- `Instant` must match `timestamp`; type incompatibilities must be caught via tests against real schema.

You can cross-check two valid queries:

```java
@Test
void derivedAndAnnotatedQueriesReturnSameKeys() {
    List<OrderByCustomer> derived =
        repository
            .findByKeyCustomerIdAndKeyCreatedAtGreaterThanEqual(
                "KH-01", FROM);

    List<OrderByCustomer> annotated =
        repository.findRecentByQuery("KH-01", FROM);

    assertThat(annotated)
        .extracting(OrderByCustomer::getKey)
        .containsExactlyInAnyOrderElementsOf(
            derived.stream()
                   .map(OrderByCustomer::getKey)
                   .toList()
        );
}
```

This cross-check is useful, though you still need explicit expected-result checks like in Section 5.2: if both methods share the same mapping bug and return identical wrong results, comparing "both sides equal" is not enough.

### 6.2. Ensuring Bound Values Are Treated as Data

A string containing quotes must not alter the query structure:

```java
@Test
void queryParameterIsNotConcatenatedIntoCql() {
    String untrustedCustomerId = "KH-01' OR customer_id = 'KH-02";

    assertThat(
        repository.findRecentByQuery(untrustedCustomerId, FROM)
    ).isEmpty();
}
```

This test verifies behavior with inputs containing special characters; injection prevention also depends on the entire query-construction path. Do not take one green test as license to build `@Query` or dynamic CQL elsewhere by concatenating user input. For dynamic column/table names, maintain a strict allowlist because bind markers only substitute **values**, never CQL identifiers.

### 6.3. Testing Projections and Return Types

If `@Query` selects only a subset of columns, the projection type and actually used properties must be verified. For example:

```java
@Query("""
       SELECT customer_id, created_at, order_id, status
       FROM orders_by_customer
       WHERE customer_id = ?0
       """)
List<OrderByCustomer> findPartial(String customerId);
```

The query above does not return `total`. Mapping it into the full entity may leave `total` as `null` depending on mapping rules; that is unsafe if services assume amounts are always loaded. A better approach when partial data is needed is using a projection/DTO supported by your Spring Data version and explicitly testing the present fields rather than relying on implicit defaults.

## 7. Testing Invalid `WHERE` Conditions

### 7.1. Why Do Queries That "Work in SQL" Get Rejected by Cassandra?

Cassandra locates data by partition. Querying on an unindexed regular column may require reading across many partitions or scanning many rows within a partition. By default, Cassandra restricts such queries unless backed by an appropriate mechanism and, in certain cases, `ALLOW FILTERING`.

For the defined schema:

| Condensed CQL | Valid? | Reason |
| --- | --- | --- |
| `WHERE customer_id = ?` | Yes | Specifies the partition key |
| `WHERE customer_id = ? AND created_at >= ?` | Yes | Scopes partition and first clustering key |
| `WHERE status = ?` | No, for this fixture | Non-key column with no index |
| `WHERE customer_id = ? AND status = ?` | No, for this fixture | Regular column filter unsupported |
| `WHERE created_at >= ?` | No, for this fixture | Missing partition key |
| `WHERE customer_id = ? AND order_id = ?` | Usually invalid | Skips clustering key preceding `order_id` |
| `WHERE customer_id = ? ORDER BY status` | No | `status` is not a clustering column for such sorting |
| `WHERE missing_column = ?` | No | Column does not exist in schema |

Cassandra offers additional capabilities such as indexes, `IN`, filtering, and key-combination queries depending on version; these change which statements are allowed, while also changing performance traits. The table above applies **within the scope of this specific fixture schema**, not as an absolute prohibition for every cluster.

Never add `ALLOW FILTERING` just to "fix" a failing test: the test exists to catch queries that mismatch the table design. If querying by `status` frequently is genuinely needed, consider a query-specific table or an appropriate index after evaluating cardinality, data volume, Cassandra version, and expected load.

### 7.2. Assertions for Rejected Queries

A negative test should assert that the error comes from **Cassandra rejecting the CQL**, rather than just `assertThrows(Exception.class)`, which would also "pass" if the app failed due to a connection error or unrelated converter bug.

With Cassandra Java Driver 4, when the server rejects an invalid query, `com.datastax.oss.driver.api.core.servererrors.InvalidQueryException` is typically present. Spring Data may wrap or translate exceptions depending on version; you can inspect the `cause` chain:

```java
private static boolean hasInvalidQueryCause(Throwable error) {
    for (Throwable current = error;
         current != null;
         current = current.getCause()) {
        if (current instanceof InvalidQueryException) {
            return true;
        }
    }
    return false;
}

@Test
void derivedFilterOnUnindexedColumnIsRejected() {
    assertThatThrownBy(() -> repository.findByStatus("PAID"))
        .satisfies(error ->
            assertThat(hasInvalidQueryCause(error)).isTrue()
        );
}

@Test
void annotatedFilterOnUnindexedColumnIsRejected() {
    assertThatThrownBy(
        () -> repository.findStatusByQuery("KH-01", "PAID")
    ).satisfies(error ->
        assertThat(hasInvalidQueryCause(error)).isTrue()
    );
}
```

Preconditions for these two tests to be deterministic: schema has the right columns, no index exists on `status`, no `ALLOW FILTERING` is present, and the session connects to the right keyspace. If queries are validated **at repository startup** in the framework version you use, isolate negative query tests in a separate context and assert that startup failure rather than breaking all positive tests.

Do not couple assertions to the exact full server error message text: messages can change across Cassandra versions. When using another driver version or if Spring translates exceptions differently, adjust the cause-chain check and verify it truly corresponds to the expected CQL error.

### 7.3. Negative Tests for Invalid Columns and Missing Partition Keys

Additional checks distinguish metadata errors from `WHERE`-clause rule errors:

```java
// Intentionally invalid CQL example, run in a separate integration test:
session.execute(
    "SELECT * FROM commerce_test.orders_by_customer " +
    "WHERE missing_column = 'X'"
);

// Another example: clustering key without partition key:
session.execute(
    "SELECT * FROM commerce_test.orders_by_customer " +
    "WHERE created_at >= '2026-01-01T10:00:00Z'"
);
```

These two statements are **examples of operations that get rejected**, not code to invoke unguarded. In real tests, wrap each in `assertThatThrownBy(...)` and verify the exception type from Cassandra. Use the first to verify nonexistent-column detection; use the second to demonstrate querying a clustering key without specifying a partition.

Another negative test is invoking a repository method with `null` for a partition key component. However, rejection may occur at validation, the mapping layer, the driver, or the server. Identify which layer you intend to test; do not assume every `null` yields the exact same exception type.

### 7.4. Distinguishing Expected Failures from Environment Errors

When a test turns red, diagnose in order:

1. **Container/connection:** Did Cassandra start? Can the driver reach the cluster with the right local datacenter?
2. **Keyspace/schema:** Does the table have the same partition key, clustering keys, columns, and indexes as the fixture?
3. **Query string:** Are CQL table/column names, `?0`/`?1` parameter positions, and operators right?
4. **Conversion:** Do Java values bind cleanly to CQL types (`Instant`/`timestamp`, `BigDecimal`/`decimal`)?
5. **Cassandra rules:** Does `WHERE` select a partition and valid clustering key prefix?
6. **Results:** If the query succeeds, does returned data match boundaries, partition, and order?

Never rewrite a test as `catch (Exception ignored)` or assert "any exception" to mask failures. In negative testing, an exception is an expected pass **only when** the root cause matches the rule under test.

## 8. Using `CassandraTemplate` to Separate Query Bugs from Repository Bugs

`CassandraTemplate` uses the same mapping subsystem while expressing queries more explicitly:

```java
Query query = Query.query(
    Criteria.where("customer_id").is("KH-01")
);

List<OrderByCustomer> rows =
    cassandraTemplate.select(query, OrderByCustomer.class);

assertThat(rows).hasSize(3);
```

The example above uses `org.springframework.data.cassandra.core.query.Query`, `Criteria`, and `org.springframework.data.cassandra.core.CassandraTemplate`.

When `CqlSession` with prepared CQL works while a derived repository fails, inspect query derivation method names and property-path mappings. If `CassandraTemplate` also fails, revisit entity metadata, conversions, and schema. If all three paths fail, check connection, keyspace, schema, and bound values first. This is a **fault-isolation technique**, not a reason to skip testing the real repository.

## 9. Testing Paging, Ordering, and Distributed Characteristics

In Cassandra, CQL `LIMIT` is not equivalent to stable pagination. The driver provides fetch size and paging state; applications should not assume SQL-style offset-based pagination. When testing repository or `CassandraTemplate` pagination APIs:

- Insert more rows in the same partition than the page size (e.g., 7 rows with page size 3) and iterate through all pages to verify all 7 rows are returned without duplicates or gaps.
- Verify the paging state/token continues the query validly within the same query context and parameters; never fake offsets by skipping rows manually.
- If the contract requires ordering, assert order based on clustering order and valid `ORDER BY`. Never use insertion order as an oracle.
- Never assume a `Page` method is always cheap: counting total rows across a table/partition can be costly or unsupported like SQL. Consider `Slice` or driver paging state depending on the API.
- Do not assert only row counts: verify unique keys and page boundaries; if data mutates concurrently, document clearly the possibility of duplicates/gaps per query semantics.

Single-node Testcontainers verifies basic mapping/paging logic, but does not replace load testing. To evaluate performance, measure latency and access counts under realistically sized partitions, inspect query execution using appropriate tools, monitor metrics, and test consistency-level impact. These checks depend on infrastructure and cluster configuration; a unit test or a handful of rows cannot prove a query is fast enough in production.

## 10. Common Pitfalls When Writing Cassandra Repository Tests

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Using only mocked repositories | Fails to catch invalid CQL or missing partition keys | Run integration tests with real Cassandra |
| Sharing a keyspace with other environments | Tests depend on stale data or accidentally delete real data | Use isolated Testcontainers/keyspaces |
| Not pinning schema/indexes | Negative tests pass/fail inconsistently | Build schema from versioned test resources |
| Seeding only one partition | Misses queries bleeding across customers | Seed at least two partitions |
| Omitting exact boundary values | Fails to distinguish `>` from `>=` | Seed before, on, and after the cutoff timestamp |
| Asserting exact server error text | Brittle when upgrading Cassandra versions | Assert exception type and cause chain |
| Adding `ALLOW FILTERING` blindly | Hides inappropriate query-table design | Re-evaluate table design around the query |
| String-concatenating `@Query` | Syntax errors, injection risk | Use bind parameters |
| Asserting `List` order without a contract | Flaky tests from wrong sort assumptions | Assert sets, and test ordering separately |
| Ignoring paging and partition size | Small tests pass while API slows on large data | Test multi-page reads and realistic load |

## 11. Completion Checklist

- [ ] CQL fixtures create the right keyspace, tables, partition key, and clustering columns.
- [ ] Tests execute the same migration/schema version the application expects to run.
- [ ] Derived queries read the right partition and test comparison-operator boundary values.
- [ ] `@Query` binds parameters with proper types and queries do not leak across partitions.
- [ ] Negative tests intentionally construct invalid `WHERE` conditions and verify Cassandra rejects them.
- [ ] No unexpected indexes or `ALLOW FILTERING` silently alter the meaning of negative tests.
- [ ] Fixtures include empty data, two partitions, multiple timestamps, and at least one special-character case.
- [ ] Assertions do not depend on data from other tests, undeclared ordering, or brittle exception message text.
- [ ] Paging and page boundaries are tested if the API returns multi-page results.
- [ ] If consistency/performance guarantees are required, a plan exists to verify them on a multi-node environment with realistic data volume.

Testing queries in **Spring Data Cassandra** must respect query-driven table design. Repositories and `@Query` are two ways to construct CQL commands, yet **the real cluster and schema** decide whether a query is valid, efficient, and returns accurate results. Integration tests with explicit fixtures, intentional negative cases, and assertions for partitions, time boundaries, and paging help catch mismatches before the system faces distributed load.
