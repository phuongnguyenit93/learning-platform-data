# Limitations of Mocks When Testing CQL and Partition Models

In **Spring Data Cassandra**, unit tests using mocks are very useful for testing services, repository fragments, parameter validation logic, and how Java code invokes `CassandraOperations`, `CassandraTemplate`, or `CqlSession`. However, **mocks do not execute queries on Apache Cassandra**. A passing test that mocks a repository can still conceal an invalid CQL statement, a table with a wrong partition key design, a query reading across multiple partitions, or high latency in production.

This lesson belongs to the **Testing** section of the **SPRING_DATA_CASSANDRA** module, focusing on how to build reliable test evidence for a distributed system: distinguishing what mocks can prove from what must be verified against real Cassandra, from entity mapping and repositories to partition keys, clustering order, paging, consistency, and performance.

## 1. Why Mock Tests Often Create a False Sense of Security

For example, a service calls:

```java
List<EventView> events = eventReader.findRecent(
        tenantId, 20261125, since, 20);
```

A unit test can configure `eventReader` to return two arbitrary objects and verify that the service passed the right `tenantId` and `limit`. That test proves **the service's behavior under assumptions about its collaborator**, but it does not prove that:

- The repository produces valid CQL for the current schema.
- The `WHERE` clause includes the complete partition key.
- Range conditions on clustering columns are supported by Cassandra.
- Results are sorted in the required clustering order.
- The mapping properly converts Cassandra types such as `uuid`, `timestamp`, `decimal`, or collections.
- The query does not require `ALLOW FILTERING` or scan a huge partition.
- The query handles paging state, consistency, timeouts, and connection errors properly in a distributed environment.

If the mock is placed directly on `CqlSession`, the test can verify that Java called `execute(...)` and bound certain values; yet **the Cassandra server still does not parse or execute the CQL**. Simply mocking `Row`/`ResultSet` does not create real data with corresponding partition and clustering keys.

### Three Test Layers to Distinguish

```text
HTTP / Service / business logic
        |
        |  Unit test: mock repository/fragment
        v
Spring Data Repository / CassandraTemplate / CqlSession
        |
        |  Integration test: real Cassandra
        v
CQL + schema + partition/clustering + real data
        |
        |  Load testing & distributed environment
        v
Latency + hotspot + tombstone + consistency + paging
```

| Test Question | Is a Mock Enough? | Appropriate Evidence |
| --- | --- | --- |
| Does the service reject `limit < 1` or `limit > 100`? | **Yes**, if validation belongs to the service. | Unit test with Mockito/JUnit. |
| Does the service pass the right tenant and filter criteria? | **Yes**, at the service boundary. | `verify(...)` or `ArgumentCaptor`. |
| Does the fragment construct the right `Query`/`BoundStatement` object? | **Partially**: can check calls and some properties. | Unit test paired with CQL verification on real Cassandra. |
| Does Spring Data map the composite key and DTO correctly? | **Insufficient**. | Repository integration test with real data. |
| Is the CQL valid for the partition/clustering key? | **No**. | `prepare`/`execute` on real Cassandra. |
| Does the query accidentally use `ALLOW FILTERING`? | **Insufficient**. | Inspect emitted CQL and execute the real query. |
| Does paging state allow reading the next page? | **No**. | Integration test via driver/repository with multiple rows. |
| Is the query fast at scale or does it create hotspots? | **No**. | Benchmarks/load tests and Cassandra metrics. |
| Does `LOCAL_QUORUM` actually work when a replica fails? | **No**. | Multi-node cluster testing with appropriate replication. |

**Principle:** place tests at the lowest layer that can prove what you want to verify. For CQL validity and partition modeling, that layer includes a real Cassandra server.

## 2. Case Study: A Read Table by Tenant and Day

Suppose an application collects events and needs to query:

> For a given tenant and a specific day, retrieve at most 20 events from timestamp `since`, ordered newest first.

In Cassandra, the table should derive from this **access pattern**:

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id   uuid,
    day_bucket  int,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    PRIMARY KEY ((tenant_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

| Key | Purpose |
| --- | --- |
| `tenant_id` + `day_bucket` | **Composite partition key**; data for the same tenant within a day bucket belongs to the same logical partition. |
| `occurred_at` | Clustering column; supports range queries and descending time order within the partition. |
| `event_id` | Additional clustering column; disambiguates two events with the same timestamp. |
| `event_type` | Regular value column; not automatically usable as an efficient filter key. |

Matching CQL:

```sql
SELECT event_id, occurred_at, event_type
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND day_bucket = ?
  AND occurred_at >= ?
LIMIT ?;
```

The query has equality conditions for **both components of the partition key** and a range bound on the first clustering column. The returned order follows the table's clustering order: `occurred_at DESC`, then `event_id ASC` when timestamps are equal. A small `LIMIT` bounds the number of returned rows, but **does not guarantee a small partition or that the query is always cheap**.

### Three Bugs That Can Slip Past Mocks

**Bug 1 — Missing part of the partition key:**

```sql
-- Does not satisfy the composite key access pattern
SELECT event_id, occurred_at
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND occurred_at >= ?;
```

A mocked `CqlSession` can return a fake `ResultSet` however you like. Real Cassandra must enforce query key restrictions; with this schema, the query above cannot execute as a standard partition query. Trying to add `ALLOW FILTERING` can lead to expensive scanning/filtering work and does not solve the underlying table design problem.

**Bug 2 — Filtering by a non-key column:**

```sql
-- event_type is not a partition/clustering key of the table
SELECT event_id
FROM events_by_tenant_day
WHERE event_type = 'PAYMENT_FAILED';
```

A mock unit test cannot measure the cost of filtering across multiple partitions. If looking up by `event_type` is truly important, consider a **dedicated read table by event type** (with an appropriate partition key) or indexing features suited to your Cassandra version and real workload. Choose an approach based on access patterns, cardinality, and operational cost, not merely whether the statement is accepted.

**Bug 3 — Expecting relational SQL-style sorting or paging:**

```sql
-- Not a common deep-paging approach in CQL
SELECT event_id
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND day_bucket = ?
ORDER BY event_type DESC
LIMIT 20 OFFSET 1000;
```

CQL has its own restrictions on `ORDER BY` and does not provide arbitrary `OFFSET` in the relational paging model. APIs should use **paging state/cursor** with a stable query and parameters. If the product requires arbitrary sorting across multiple columns, revisit the data model or offload processing to a suitable system.

## 3. What Do Mock Unit Tests Actually Prove?

Keep a small contract for the repository fragment:

```java
public interface EventReader {
    List<EventView> findRecent(
            UUID tenantId,
            int dayBucket,
            Instant since,
            int limit
    );
}

public record EventView(
        UUID eventId,
        Instant occurredAt,
        String eventType
) {}
```

The service validates inputs before calling the fragment:

```java
public final class EventQueryService {

    private final EventReader reader;

    public EventQueryService(EventReader reader) {
        this.reader = reader;
    }

    public List<EventView> recent(
            UUID tenantId, int dayBucket, Instant since, int limit) {

        if (tenantId == null || since == null) {
            throw new IllegalArgumentException("tenantId/since required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be from 1 to 100");
        }

        return reader.findRecent(tenantId, dayBucket, since, limit);
    }
}
```

Illustrative unit test using JUnit 5 and Mockito:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class EventQueryServiceTest {

    @Test
    void chuyenDungDieuKienTruyVan() {
        EventReader reader = mock(EventReader.class);
        EventQueryService service = new EventQueryService(reader);

        UUID tenant = UUID.randomUUID();
        Instant since = Instant.parse("2026-11-25T08:00:00Z");
        List<EventView> expected = List.of(
                new EventView(UUID.randomUUID(), since, "CREATED"));

        when(reader.findRecent(tenant, 20261125, since, 20))
                .thenReturn(expected);

        List<EventView> actual =
                service.recent(tenant, 20261125, since, 20);

        assertEquals(expected, actual);
        verify(reader).findRecent(tenant, 20261125, since, 20);
    }

    @Test
    void tuChoiLimitKhongHopLe() {
        EventReader reader = mock(EventReader.class);
        EventQueryService service = new EventQueryService(reader);

        assertThrows(IllegalArgumentException.class,
                () -> service.recent(
                        UUID.randomUUID(), 20261125, Instant.now(), 0));

        verifyNoInteractions(reader);
    }
}
```

These two tests are very valuable: they lock down the service's behavior without needing Cassandra running. However, they **do not touch the `events_by_tenant_day` table, nor do they translate the method into CQL**. A fragment implementation with a wrong partition key can still coexist with these two green tests.

If a unit test at the implementation layer calls `CassandraOperations.select(query, Entity.class)`, Mockito can verify that `select` was called and even capture `Query` with `ArgumentCaptor`. With `CqlSession`, it can check prepared statement selection and parameter binding if the design allows it. Those tests still only check Java code and mock configuration; **the server never validates the schema, CQL, or read strategy**.

### Do Not Mock the Very Thing You Need to Prove

For example, a `@SpringBootTest` with `@MockBean` (or the corresponding bean-mocking mechanism in the Spring Boot version in use) for the repository that invokes an API successfully only proves the flow from the controller to the fake bean. If the goal is "the repository query runs properly on Cassandra," replace the fake bean with the real repository and connect to a real Cassandra instance.

An annotation named "integration test" or booting the Spring context does not automatically prove a query was processed by Cassandra; you must **execute the real data access path** in the test.

## 4. Integration Testing with Real Cassandra via Testcontainers

A practical approach in development environments is using **Testcontainers** to run Cassandra in Docker. Tests can create keyspaces, tables, insert representative rows, and execute CQL through the Java Driver. This catches errors that mocks miss, such as missing partition keys, wrong column names, or mismatched data types.

The following example uses **Java 17+, JUnit 5, Testcontainers Cassandra, and Java Driver 4**. Compatible versions of these libraries must be configured in the project. The test uses `CqlSession` directly to focus on **CQL + schema + data** evidence; the next section follows up with a real Spring Data repository.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.servererrors.InvalidQueryException;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.net.InetSocketAddress;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class EventCqlIntegrationTest {

    @Container
    static final CassandraContainer<?> CASSANDRA =
            new CassandraContainer<>(
                    DockerImageName.parse("cassandra:4.1"));

    @Test
    void truyVanDungPartitionVaClusteringKey() {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress(
                        CASSANDRA.getHost(),
                        CASSANDRA.getMappedPort(9042)))
                .withLocalDatacenter("datacenter1")
                .build()) {

            session.execute("""
                    CREATE KEYSPACE IF NOT EXISTS learning_test
                    WITH replication = {
                        'class': 'SimpleStrategy',
                        'replication_factor': 1
                    }
                    """);

            session.execute("""
                    CREATE TABLE IF NOT EXISTS
                    learning_test.events_by_tenant_day (
                        tenant_id uuid,
                        day_bucket int,
                        occurred_at timestamp,
                        event_id uuid,
                        event_type text,
                        PRIMARY KEY (
                            (tenant_id, day_bucket),
                            occurred_at,
                            event_id
                        )
                    ) WITH CLUSTERING ORDER BY (
                        occurred_at DESC,
                        event_id ASC
                    )
                    """);

            UUID tenantA = UUID.randomUUID();
            UUID tenantB = UUID.randomUUID();
            UUID newest = UUID.randomUUID();
            UUID older = UUID.randomUUID();

            PreparedStatement insert = session.prepare("""
                    INSERT INTO learning_test.events_by_tenant_day
                        (tenant_id, day_bucket, occurred_at,
                         event_id, event_type)
                    VALUES (?, ?, ?, ?, ?)
                    """);

            session.execute(insert.bind(
                    tenantA, 20261125,
                    Instant.parse("2026-11-25T10:00:00Z"),
                    newest, "CREATED"));

            session.execute(insert.bind(
                    tenantA, 20261125,
                    Instant.parse("2026-11-25T09:00:00Z"),
                    older, "PAID"));

            // Same tenant, different partition by day
            session.execute(insert.bind(
                    tenantA, 20261124,
                    Instant.parse("2026-11-24T23:00:00Z"),
                    UUID.randomUUID(), "CREATED"));

            // Different tenant, same bucket
            session.execute(insert.bind(
                    tenantB, 20261125,
                    Instant.parse("2026-11-25T11:00:00Z"),
                    UUID.randomUUID(), "CREATED"));

            PreparedStatement find = session.prepare("""
                    SELECT event_id, occurred_at, event_type
                    FROM learning_test.events_by_tenant_day
                    WHERE tenant_id = ?
                      AND day_bucket = ?
                      AND occurred_at >= ?
                    LIMIT ?
                    """);

            List<Row> rows = session.execute(find.bind(
                    tenantA,
                    20261125,
                    Instant.parse("2026-11-25T08:00:00Z"),
                    20)).all();

            assertEquals(2, rows.size());
            assertEquals(newest, rows.get(0).getUuid("event_id"));
            assertEquals(older, rows.get(1).getUuid("event_id"));

            // A query missing day_bucket must be rejected by Cassandra.
            assertThrows(InvalidQueryException.class,
                    () -> session.prepare("""
                            SELECT event_id
                            FROM learning_test.events_by_tenant_day
                            WHERE tenant_id = ?
                              AND occurred_at >= ?
                            """));
        }
    }
}
```

**Value of the real test:** `CREATE TABLE`, `INSERT`, and `SELECT` execute against the same real Cassandra instance; the results confirm partition isolation and return ordering under the prepared scenario. The negative test sends CQL missing `day_bucket` to the server and asserts that the server rejects it.

**Limitations of the example:** the keyspace uses `SimpleStrategy` with replication factor 1, suitable for local single-node testing. This test does not prove the application operates correctly in a multi-replica, multi-datacenter cluster, during node failures, or under large data volumes. The datacenter name `datacenter1` matches the default Cassandra image used in the example; if customizing the container, adjust it to match the actual configuration. Create dedicated keyspaces/tables per test group or manage cleanup so parallel tests do not interfere with one another.

### When to Integrate a Spring Data Repository as Well?

If production code uses `CassandraRepository`, entity mapping, and query derivation or `@Query`, add integration tests calling the **real repository** or **real fragment** against Testcontainers Cassandra:

1. Initialize the appropriate Spring context (`@DataCassandraTest` or `@SpringBootTest` depending on scope).
2. Configure the container's Cassandra contact point, port, local datacenter, and keyspace via the test configuration mechanism appropriate for your Spring Boot version, such as `@DynamicPropertySource`.
3. Create the schema and seed data cleanly, independent of test execution order.
4. Invoke the real repository method, assert content/ordering/limits, and run negative query cases if needed.
5. Ensure the repository, `CassandraOperations`, or `CqlSession` beans used in the path under test are not replaced by mocks.

Tests calling the driver directly prove that the target CQL works with the sample table. Tests going through Spring Data additionally prove **Spring mapping, repository query generation, and wiring**. These two goals are related but constitute two distinct pieces of evidence.

## 5. Test Matrix for Partition Keys and Clustering Keys

The table below can serve as an initial test suite for `events_by_tenant_day`:

| Case | Data / Condition | Expected Observation on Real Cassandra |
| --- | --- | --- |
| Exact partition | `tenantA`, `day_bucket=20261125` | Only data belonging to that partition appears. |
| Tenant isolation | Same day, add rows for `tenantB` | Events from another tenant do not leak in. |
| Bucket isolation | Same tenant, add data from previous day | Querying one bucket does not return data from another bucket. |
| Time boundary | Seed before, on, and after `since` | `occurred_at >= since` includes the exact boundary. |
| Clustering order | Seed in random insertion order | Results follow `occurred_at DESC`, independent of insertion order. |
| Duplicate timestamps | Two events with different `event_id` | Not overwritten; secondary order follows `event_id`. |
| Row limit | Seed more than 20 rows, `LIMIT 20` | Returns at most 20 rows. |
| Missing partition key | Omit `day_bucket` | CQL is rejected or fails the designed query contract. |
| Wrong data type | Bind `text` instead of `uuid` | Test catches codec/mapping error instead of accepting fake data. |
| Entity mapping | Read/write via Spring Data repository | Composite key and fields are mapped properly. |
| Paging | Seed more than one page size | Subsequent pages can be read with a valid cursor. |
| Time-to-live / tombstone | Use TTL data or deletes | Verify functionality and measure impact when relevant. |

For **invalid** conditions, assert the error type/meaning according to the Cassandra version used in the project, avoiding coupling tests to full error message strings that may change. For **valid** conditions, do not just assert "no exception thrown": assert the result set and ordering.

### Commonly Missed Edge Cases

**Composite partition key:** `PRIMARY KEY ((tenant_id, day_bucket), ...)` differs from `PRIMARY KEY (tenant_id, day_bucket, ...)`. In the second syntax, only `tenant_id` is the partition key, while `day_bucket` becomes a clustering column. If a mock just returns a list, both designs can pass the same test despite vastly different access costs and data distribution.

**Timestamps and timezones:** CQL's `timestamp` type stores an instant in time, so test with `Instant` and explicit UTC values. Do not assume that a UTC day bucket matches every tenant's local day bucket. The rule for computing `day_bucket` must be defined by business requirements.

**Reading across multiple buckets:** the example's CQL reads only a single bucket. To query the last 7 days, the service must determine the relevant buckets, execute bounded queries for each, merge/sort according to explicit rules, and cap the number of reads. A mock returning "7 days' worth of data" does not prove the real query logic traversed the required buckets.

**Filtering by status/event type:** adding a condition on a regular column to a query does not automatically create an efficient access path. A test checking for the right records can still pass after adding `ALLOW FILTERING`, while performance on a large table degrades. Verify schema/CQL together with load evidence.

## 6. Paging: Testing That Data Is Returned Is Not Enough

Cassandra paginates using the driver's/Spring Data's **paging state**, not arbitrary offsets. Two concepts are often confused:

- **CQL `LIMIT`** caps the total maximum number of rows returned by the query.
- **Driver page size / fetch size** caps the target number of rows fetched per network round trip; synchronously iterating a `ResultSet` may automatically fetch additional pages when needed.

For an API with "Load more," mock tests often just fabricate two lists for "page 1" and "page 2." They cannot test real paging behavior, such as:

1. Creating more rows than the page size within a single partition.
2. Running the same query with a small page size to force multiple fetch round trips.
3. Extracting the paging state from the driver after the first page and continuing with the exact same statement and bound parameters.
4. Asserting no skipped or duplicated rows in a **stable** dataset.
5. Testing an exhausted cursor and an invalid/mismatched cursor for the query.

At the API layer, design cursors as opaque tokens bound to the tenant, query, filters, and version when needed; never blindly accept a paging state from a different request. With concurrent writes/deletes, **do not assume** paging provides an immutable snapshot; API documentation must specify what level of ordering/result stability callers are guaranteed.

If the framework provides `Slice` or `CassandraPageRequest` in your version, test that specific paging mechanism with a real repository instead of simulating SQL `Page` semantics. Counting total rows in Cassandra can be expensive and should not be done merely to display "total pages" when unnecessary.

## 7. Consistency and Distributed Failures: Where to Simulate, Where to Verify?

Mockito can simulate the branches the application must handle when the driver reports an error:

```text
Query request
   |
   +-- success              -> map results to DTO
   +-- timeout              -> retry/respond per policy
   +-- unavailable          -> fail fast or appropriate fallback
   +-- invalid query        -> log/flag programming error
   +-- connection disrupted -> controlled error response
```

Mocked exceptions prove error-translation logic, retry policies, invocation counts, and that sensitive details are not leaked through the API. However, **mocked exceptions do not verify that a real Cassandra cluster will behave that way under the configured consistency level**.

Distinguish three scopes:

| Test Type | Verifies Well | Should Not Extrapolate |
| --- | --- | --- |
| Unit test mocking driver errors | How the application handles exceptions and stops/retries. | Real error rates, when quorum cannot be reached. |
| Single-node integration test | CQL, schema, mapping, basic read/write. | Replication, failover, multi-node quorum behavior. |
| Multi-node cluster testing | Behavior during node failures, read/write consistency, certain recovery scenarios. | Production performance if data scale and network differ. |

For example, `LOCAL_QUORUM` requires a quorum of replicas in the local datacenter for the operation. Testing its operational meaning requires **representative replication factor and node count**; an RF=1 container cannot prove replica-loss scenarios on a real cluster.

Applications must also distinguish read retries from write retries. A timed-out write may already have been applied by some replicas; retrying is not always safe if the operation is not idempotent. Configure idempotence and retries deliberately; mock tests are suitable for checking application policy, whereas fault-injection tests verify real driver/cluster interactions.

## 8. Performance Testing: Mocks Cannot See Hotspots and Tombstones

Suppose an integration test on a few dozen rows finishes in a few milliseconds. That shows the query is valid; it is not enough to conclude it remains healthy when a tenant has tens of millions of events.

Aspects to measure under representative load:

- **Partition size**: byte size and number of rows/tombstones in a partition; is a daily bucket appropriate for large tenants?
- **Hot partitions**: does a particularly high-traffic tenant force one replica group to handle disproportionately more reads/writes?
- **Tombstone scans**: do frequent deletes/TTLs increase the amount of data scanned to return a few live rows?
- **Read latency p95/p99** and timeout rates: how do they change as data volume, concurrency, and consistency increase?
- **Paging overhead**: duration of a single request and a full chain of pages; number of fetch round trips.
- **Compaction, GC, disk I/O, network**: system pressure under long queries or uneven partitioning.

An integration test can catch logic errors very early. To evaluate capacity and performance, add **load tests, tracing/metrics, and realistically distributed data**. You can use Testcontainers for small, repeatable checks, then measure on a Cassandra environment whose node count, configuration, and data closely match production.

Do not use Mockito execution times or `verify(execute)` to conclude a CQL query is fast. Nor treat `LIMIT 20` as proof a query is always cheap: if the table/partition distribution is suboptimal, read work can still be heavy.

## 9. How to Organize the Test Suite Effectively

A practical strategy for a Spring Data Cassandra project:

| Layer | When to Run | Typical Test Cases |
| --- | --- | --- |
| Unit mock | On every code change; very fast | Validation, service branching, DTO transformation, exception handling, application-managed retry policies. |
| Cassandra integration | In CI for repository, schema, fragment, converter changes | Real DDL, valid CQL, partition key, clustering key, returned data, CRUD, mapping, paging. |
| Contract/API integration | When changing APIs or data flows | Tenant authorization, parameters, status codes, cursors, serialization. |
| Load/fault testing | At release milestones or major data model changes | Hot partitions, tombstones, latency, timeouts, failover, consistency. |

To ensure the test suite accurately reflects the system, apply the following practices:

1. **Use schema matching the runtime environment.** If the application deploys schema changes via migrations, tests must use the corresponding migrations instead of defining a simplified table that differs from production.
2. **Do not mix unit mocks with conclusions about the database.** Name tests after the exact behavior proven: `serviceRejectsInvalidLimit` differs from `cqlRejectsMissingPartitionKey`.
3. **Seed deliberate control data.** Always include data outside the tenant, outside the bucket, and outside the time range to catch filtering bugs.
4. **Keep tests independent.** Use dedicated test-managed keyspaces/tables and data; never rely on previous test results or execution order.
5. **Include at least one negative CQL test.** Verify the test layer truly reaches Cassandra, because a test that only asserts an empty list easily gives a false green.
6. **Inspect emitted queries.** With repository query derivation, `@Query`, or `CassandraTemplate`, actual queries should be cross-checked against the schema. Logging/tracing must avoid exposing sensitive data.
7. **Do not force every unit test to start Docker.** Keep unit tests fast; route database questions to integration tests.
8. **Document the environment scope.** A single-node Cassandra with RF=1 serves basic functional testing; claims about consistency, failure handling, and performance require separate evidence.

## 10. Common Misconceptions

| Misleading Claim | Accurate Understanding |
| --- | --- |
| "Mockito confirms `session.execute` ran, so the CQL is valid." | Mockito can verify *Java invocations*; Cassandra must receive the statement to validate CQL and schema. |
| "The mocked repository returns the right entity, so `@PrimaryKeyClass` is accurate." | Fake entities do not prove Spring Data mapping is correct; you must invoke the real repository against written data. |
| "The query returns right results on 10 rows, so there is no partition issue." | Functional correctness does not reveal partition size or hotspots as data grows. |
| "Having `LIMIT` means very little data is read." | `LIMIT` caps returned rows; read cost still depends on schema, partitions, tombstones, and the query. |
| "CQL with `ALLOW FILTERING` runs, so the design is fine." | Execution capability differs from having a good access path at production scale. |
| "Single-node Testcontainers proves quorum/failover." | Representative cluster size, replication, and failure scenarios are required to verify distributed behavior. |
| "Paging works like `OFFSET` in SQL." | Cassandra uses paging state; cursors depend on the query and data state. |
| "`@SpringBootTest` by default means full database testing." | You must ensure real methods execute against real Cassandra with an appropriate schema and seeded data. |

## 11. Practice Exercises

**Exercise 1 — Mock test passes while CQL fails:** create `EventQueryService` and unit tests mocking `EventReader` as in Section 3. Then intentionally modify the fragment to drop the `day_bucket` condition. Explain why the unit test remains green and add an integration test expecting Cassandra to reject the CQL statement.

**Exercise 2 — Composite keys:** create two tables with the same column names, using `PRIMARY KEY ((tenant_id, day_bucket), occurred_at)` and `PRIMARY KEY (tenant_id, day_bucket, occurred_at)` respectively. Compare partition key components, clustering order, supported queries, and impact on data distribution. Do not assume both tables share the same semantics just because a sample query returns the same output.

**Exercise 3 — Multi-page reads:** seed at least 30 rows in the same partition and paginate with a page size of 7. Assert that all data is read in order without duplicate rows on a stable dataset. Distinguish page size from `LIMIT`.

**Exercise 4 — Measuring hotspots:** create many small tenants and one large tenant in a load test environment. Measure partition size distribution, p95/p99 latency, and throughput. Try replacing `day_bucket` with a smaller bucket, then analyze the benefits and multi-bucket query costs.

**Exercise 5 — Consistency:** design a single-node test and a multi-node cluster test for a read path. State clearly what each test proves, what replication factor is needed, and which node failure scenarios can be tested for `LOCAL_QUORUM`.

## 12. Checklist Before Trusting Test Results

- [ ] Mock unit tests verify validation, business mapping, error responses, and collaborator calls.
- [ ] At least one integration test executes **real CQL** on Cassandra with the right schema.
- [ ] Queries provide complete conditions for the corresponding partition key and clustering key.
- [ ] Control data outside the tenant/bucket/time range is tested to catch bad filtering.
- [ ] Ordering, `LIMIT`, paging, and mapping are verified on real cases.
- [ ] `ALLOW FILTERING` is not quietly added to bypass table design flaws.
- [ ] Claims about consistency and fault tolerance have evidence from an appropriate cluster.
- [ ] Claims about performance have measurements from representative data/load.

**Key takeaway:** mocks are tools for verifying Java logic, business flows, and collaboration contracts between layers. CQL validity, how Cassandra applies partition/clustering keys, paging results, and entity mapping must be verified via real data access paths. Resilience to load, hotspots, and replica failures requires representative data, metrics, and a distributed environment. Combining test layers for their intended purposes gives a **Spring Data Cassandra** application both fast development feedback loops and solid proof of data model correctness and performance.
