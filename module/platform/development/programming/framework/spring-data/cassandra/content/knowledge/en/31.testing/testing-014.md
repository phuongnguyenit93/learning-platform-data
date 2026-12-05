# Data Isolation, Repeatability, and Scoped Cleanup

A **Spring Data Cassandra** test is reliable only when it can run alone, run alongside other tests, and run repeatedly while still producing consistent results. With Apache Cassandra, this requires more than calling `repository.deleteAll()` after each test: data lives in distributed partitions; a single business operation may write to multiple query-driven tables; deletes create tombstones; and background asynchronous tasks may continue writing after a test finishes.

This lesson belongs to the **Testing** section of the Spring Data Cassandra module and focuses on three capabilities:

1. **Data isolation:** each test sees only the data it owns and never alters another test's fixtures.
2. **Repeatability:** re-running on the same environment, reordering tests, or running in parallel never makes results depend on leftover data.
3. **Scoped cleanup:** deleting exactly what the test created, preserving other tests' data, and surfacing cleanup failures.

These techniques apply to tests using `CassandraRepository`, `CassandraTemplate`, and direct CQL. Designs must respect **primary keys/partition keys**, **consistency** levels, paging, and distributed database performance limits.

## 1. Three Types of Bugs Common in Cassandra Tests

Suppose two tests share the `orders_by_tenant` table:

- Test A creates a `PENDING` order for a customer and checks the order count.
- Test B creates a `PAID` order and calls `deleteAll()` in `@AfterEach`.
- When running in parallel, B can delete A's order; A fails intermittently even though product logic is completely right.

Conversely, without cleanup, the next run of A can read the old order as well and fail because the count is no longer one. A subtler case occurs when a test has deleted data yet a background consumer keeps processing a message and **re-creates the row** after cleanup.

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Passes alone, fails in full suite | Shared IDs, tenant, keyspace, or seed data | Give each test an independent data scope |
| Fails on the second run | Old fixtures not removed or hardcoded IDs collide | Generate per-run IDs and run verified cleanup |
| Fails randomly in parallel runs | One test deletes/modifies another test's data | Delete by full primary key; avoid table-wide cleanup |
| Assertion does not see newly written row | Unsuitable consistency, incomplete write, or async flow | Synchronize at the right boundary; pick consistency matching test goal |
| Test finishes yet data reappears | Background job still running or message redelivered | Stop/await workers before cleanup; ensure idempotency |
| Suite gets progressively slower | Excessive tombstones, large partitions, scans, and retries | Choose appropriate data lifecycles, tables/keyspaces, and monitor performance |

An **independent** test does not mean every test must spin up its own cluster. It means data ownership, observed results, and cleanup actions are clearly bounded so tests do not interfere with one another.

## 2. Choosing the Right Isolation Level

Isolation can happen at multiple layers; higher layers make data protection easier at the cost of higher startup overhead.

| Isolation Level | How It Works | Best Suited For | Notes |
| --- | --- | --- | --- |
| No real Cassandra | Mock repository, template, or service | Unit tests of business logic | Does not verify entity mapping, CQL, or real consistency |
| Per-record unique keys | Unique UUIDs per test/fixture; track created keys | Integration tests reading/writing a few rows in a shared table | Cleanup must use exact primary keys |
| Dedicated tenant or data namespace | Generate a unique `tenant_id` if schema partitions by tenant | Multiple tests on the same table running in parallel | Never add fake tenant columns to production schemas just for tests |
| Dedicated keyspace per suite/worker | Each suite/CI worker manages its own keyspace | Schema migration tests or needing full test-data wipe | Keyspace DDL is costly; only drop keyspaces owned by the suite |
| Dedicated Cassandra container/cluster | Testcontainers or ephemeral Cassandra environment | High-isolation integration tests, schema/driver checks | Single-node container does not fully emulate multi-replica clusters |

**Practical strategy:** prefer an ephemeral Cassandra instance for a group of integration tests, while using **unique IDs/partition keys per test** within that group. When multiple CI workers share one cluster, isolate keyspaces per worker or generate sufficiently unique namespaces/keys to prevent collisions.

Never use a production cluster or real user data to run tests containing writes or deletes. If a test environment is shared across teams, establish clear conventions for keyspace ownership, retention windows, and cleanup.

## 3. Isolation Must Follow Queries and Primary Keys

Cassandra optimizes for known queries. Therefore, test data isolation must match the **real schema**, without relying on arbitrary filtering at the end of a test.

Example table serving tenant order lookups:

```sql
CREATE TABLE orders_by_tenant (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id), order_id)
);
```

In this example, `tenant_id` is the **partition key** and `order_id` is the **clustering column**. Two rows sharing a tenant live in the same partition; each row is uniquely identified by `(tenant_id, order_id)`. This is an illustrative test schema for small datasets. In systems with huge tenants, consider bucketing and partition-size bounds matching production queries rather than dumping every order into an unbounded partition.

To keep tests independent, each test can generate `tenant_id = UUID.randomUUID()` and unique `order_id` values, then write/read/delete by full key:

```sql
INSERT INTO orders_by_tenant (
    tenant_id, order_id, customer_id, status, created_at
) VALUES (?, ?, ?, ?, ?);

SELECT order_id, status
FROM orders_by_tenant
WHERE tenant_id = ? AND order_id = ?;

DELETE FROM orders_by_tenant
WHERE tenant_id = ? AND order_id = ?;
```

These operations are strictly scoped. Avoid strategies like "find all rows for this test" using `ALLOW FILTERING` or full-table scans after a test: they are expensive and risk deleting the wrong rows if test identifiers are not part of the query key.

If a production table uses a composite key like `PRIMARY KEY ((tenant_id, month_bucket), order_id)`, fixtures and cleanup must track `tenant_id`, `month_bucket`, and `order_id`. Never omit a key component merely because the test "knows for sure" which tenant owns the data.

### Distinguishing Isolation Keys from Idempotency Keys

- **Cross-test isolation keys:** each independent test run receives its own namespace or IDs, avoiding collisions with other runs.
- **Stable keys within the same test:** if a test intentionally resends one logical request to verify retry/idempotency, every resend must reuse **the same request key and resource ID**, never generating a fresh UUID per attempt.

You can generate a random `run_id` at test startup and derive deterministic business IDs from `run_id + fixture name`. Across re-runs, `run_id` changes; during internal retries within **the same run**, IDs remain constant. This achieves both cross-run isolation and accurate retry semantics.

## 4. Organizing Tests by Layer: Unit, Integration, and End-to-End

Each test layer requires a different isolation approach.

**Unit tests:** verify service branching using mocked/faked `CassandraRepository` or `CassandraTemplate`. Data lives solely in test memory; no Cassandra cleanup is needed. However, mocks miss `@Table`, `@PrimaryKey`, wrong column names, invalid CQL, and consistency behavior.

**Integration tests:** connect to real Cassandra, run migrations/schema setup in a dedicated keyspace, and verify CRUD, mapping, repository queries, `CassandraTemplate`, paging, or LWTs. Testcontainers is helpful because it spins up an ephemeral suite environment. A single-node container verifies most query correctness, yet **does not validate** replica failure behavior, multi-node `QUORUM`, or multi-datacenter topologies.

**End-to-end tests:** exercise HTTP APIs, consumers, event brokers, and Cassandra. Beyond Cassandra rows, isolate request keys, topics/queues, external services, and payment sandboxes. Cleaning only Cassandra tables is insufficient if background jobs can still write afterward.

Example responsibility structure:

```mermaid
flowchart TD
    S[Test suite / CI worker] --> K[Dedicated test keyspace or Cassandra environment]
    K --> T1[Test A - isolated tenant/IDs]
    K --> T2[Test B - isolated tenant/IDs]
    T1 --> R1[A's fixture key registry]
    T2 --> R2[B's fixture key registry]
    R1 --> C1[Clean up only A's keys]
    R2 --> C2[Clean up only B's keys]
```

Only the suite owning a test keyspace is allowed to create or drop that keyspace. Individual tests must never drop a keyspace shared by other tests.

## 5. JUnit 5 Example: Isolated Fixtures and Exact-Key Cleanup

The example below assumes the integration test environment already created the `orders_by_tenant` table via migrations or init scripts, and Spring's `CqlSession` is configured to point to **test Cassandra**. We use CQL directly so keys are explicit; the same principles apply when testing with repositories or templates.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderIsolationIT {
    @Autowired
    CqlSession session;

    private UUID tenantId;
    private final List<UUID> orderIdsToDelete = new ArrayList<>();

    @BeforeEach
    void setUp() {
        tenantId = UUID.randomUUID(); // Each test gets its own partition.
        orderIdsToDelete.clear();
    }

    @Test
    void createOrder_canReadItWithinTheSameTest() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        // Register the key BEFORE writing: if the write succeeds yet the response fails,
        // cleanup still knows the exact key to delete.
        orderIdsToDelete.add(orderId);

        session.execute(SimpleStatement.builder("""
                INSERT INTO orders_by_tenant (
                    tenant_id, order_id, customer_id, status, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """)
            .addPositionalValues(
                tenantId, orderId, customerId, "PENDING", Instant.now())
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build());

        Row row = session.execute(SimpleStatement.builder("""
                SELECT status FROM orders_by_tenant
                WHERE tenant_id = ? AND order_id = ?
                """)
            .addPositionalValues(tenantId, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build()).one();

        assertNotNull(row);
        assertEquals("PENDING", row.getString("status"));
    }

    @AfterEach
    void cleanOnlyThisTestData() {
        RuntimeException firstFailure = null;

        for (UUID orderId : orderIdsToDelete) {
            try {
                session.execute(SimpleStatement.builder("""
                        DELETE FROM orders_by_tenant
                        WHERE tenant_id = ? AND order_id = ?
                        """)
                    .addPositionalValues(tenantId, orderId)
                    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                    .build());
            } catch (RuntimeException ex) {
                // Attempt to clean up remaining keys, without swallowing errors.
                if (firstFailure == null) {
                    firstFailure = ex;
                } else {
                    firstFailure.addSuppressed(ex);
                }
            }
        }
        if (firstFailure != null) {
            throw firstFailure; // Test must not pass if cleanup fails.
        }
    }
}
```

**Key points of the example:**

- `@BeforeEach` creates a fresh tenant; parallel tests never share a partition in this setup.
- `orderIdsToDelete` records only the keys this test intends to write. Adding the key to the registry **before** sending CQL handles cases where Cassandra succeeds while the driver reports a timeout.
- `@AfterEach` runs even when assertions throw exceptions during normal test flow; it is not guaranteed to run if the process is killed or the CI runner crashes.
- Cleanup uses both `tenant_id` and `order_id`, avoiding `deleteAll()` or `TRUNCATE`.
- Both writes and reads use `LOCAL_QUORUM` within the same datacenter for read-after-write verification; in a single-node environment, this **does not test** multi-replica quorum.
- Cleanup failures are rethrown while still attempting to clean up remaining keys. They signal test infrastructure issues that must be addressed, never ignored.

With `CassandraRepository`, you can use entity keys for `save`/`findById`/`deleteById`. If `@PrimaryKeyClass` holds both partition and clustering keys, the registry should store that key object itself. With `CassandraTemplate`, you can delete by entity/ID, provided the mapping supplies the **complete key**, and never rely on unowned "conditional cleanup" queries.

## 6. Fixture Registries When One Operation Writes to Multiple Tables

Cassandra systems commonly **denormalize data** around query needs. Creating an order may write to multiple tables:

```text
orders_by_tenant
orders_by_customer
order_status_history
idempotency_requests
```

Deleting rows from `orders_by_tenant` does not delete data from the other three tables. Cassandra has no RDBMS-style foreign-key cascade deletes. Tests must track keys created across **every affected projection/table**.

A simple registry can track:

| Table / Target | Key to Track for Cleanup | Cleanup Action |
| --- | --- | --- |
| `orders_by_tenant` | `(tenant_id, order_id)` | `DELETE` by full primary key |
| `orders_by_customer` | `(customer_id, order_id)` or table's actual key | `DELETE` from exact projection |
| `order_status_history` | `(order_id, event_id)` per schema | Delete individual events, or partition only if test owns the whole partition |
| `idempotency_requests` | `(tenant_id, operation, request_key)` | Delete the test request's marker, keeping other tests' markers |
| Event queue, cache, or blob | Test ID/namespace | Clean up in the respective system, not only Cassandra |

When a business flow writes non-atomically across multiple tables, the registry should record **intended keys prior to executing writes**. Upon timeout, it is uncertain which writes landed; cleaning up all registered keys remains safe and valid. Never rely on a cross-table `SELECT` scan to discover what a test might have written.

When dependencies and async flows exist, **stop producers and await worker completion**, then delete projections/events before deleting root records in an explicit order. Cassandra does not enforce foreign keys; this ordering prevents application threads from reading half-cleaned state.

## 7. Scoped Cleanup: Commands Requiring Extra Caution

| Operation | When Reasonable? | Risk |
| --- | --- | --- |
| `DELETE ... WHERE` full primary key | Removing specific fixtures in a shared table | Minimal impact outside the targeted scope |
| `DELETE ... WHERE partition_key = ?` | When **the entire partition** is owned by the test and schema permits partition deletes | Deletes every clustering row in the partition; creates a partition tombstone |
| `TRUNCATE table` | Only when the suite owns **the whole table** in an isolated test environment and no other tests are running | Wipes all table data; easily breaks parallel tests |
| `DROP KEYSPACE` | Only when a worker/suite created and owns a dedicated ephemeral keyspace | Drops all schema and data in that keyspace |
| `repository.deleteAll()` | Only under guaranteed exclusive scope; check implementation semantics | Can affect all records; unsafe for isolation in shared tables |
| Short TTL on fixtures | Aids reclaiming orphaned data per retention policy | No instant deletion guarantee, leaves tombstones, may expire mid-test |

**Never put table-wide cleanup inside `@AfterEach` when other tests may be using that table.** If you need to test `TRUNCATE` or destructive schema migrations, use a test-owned keyspace/container or explicitly disable sharing.

### Successful Cleanup Does Not Mean Data Vanished Physically

In Cassandra, deletes create **tombstones**. Records stop appearing in normal queries once deletes apply, yet tombstones remain until compaction and safety thresholds reclaim them. Repeatedly inserting and deleting millions of tiny fixtures in a long-lived keyspace degrades read and compaction costs.

Therefore:

- For small test suites on shared tables, exact-key deletion is easy to control.
- For heavy load tests or tests generating massive row counts, use an ephemeral keyspace/cluster and **destroy the entire isolated resource** after the suite finishes.
- Never recklessly shrink `gc_grace_seconds` or tweak production Cassandra compaction rules just to "clean tests faster."
- TTL helps limit orphaned data, but never replaces explicit key registries or verified cleanup.

## 8. Repeatability: Designing Fixtures Independent of Stale State

To make re-runs safe, separate **data needed for assertions** from **data pre-existing in the environment**:

1. Each test creates the exact fixtures it needs. Never assume a previous test already seeded rows.
2. Each independent run allocates fresh namespaces or IDs so it never collides with data left by a crashed run.
3. Within **the same run**, when retrying per business rules, keep IDs and request keys identical to test idempotency.
4. Never depend on test execution order; suites should pass in randomized or parallel order without altering results.
5. Avoid assertions like "the table currently has exactly one row" on shared tables. Instead assert "there is exactly one row for this test's tenant/ID."
6. Isolate time, clocks, event queues, and caches if they affect outcomes. For time-based logic, inject a `Clock` rather than relying on `Thread.sleep` against wall-clock time.

Example of a single test verifying duplicate handling:

```java
UUID testTenant = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String idempotencyKey = "create-order-" + orderId;

// These two calls must represent ONE business intent.
// Do not change orderId/idempotencyKey between the two sends.
sendCreateOrder(testTenant, orderId, idempotencyKey);
sendCreateOrder(testTenant, orderId, idempotencyKey);

// Assertions must query the exact key and verify only one business outcome.
```

The snippet illustrates test input setup; `sendCreateOrder` is an application function under test. You cannot conclude the application is idempotent merely because both calls return success; query final state and confirm no duplicate side effects occurred.

### Leftover State When a Process Is Killed

`@AfterEach` or `try/finally` cannot run if the JVM or CI runner dies abruptly. Add a second line of defense:

- With Testcontainers: tear down the suite/worker's Cassandra environment at CI lifecycle completion. CI platform resource reclamation is critical when processes die unexpectedly.
- With shared clusters: store a **manifest of run-owned fixture keys/namespaces** in a safely queryable location, and run a janitor job to purge expired runs from that manifest.
- If using per-run keyspaces, apply clear name prefixes and attach ownership/retention metadata in orchestration tooling. Drop only keyspaces confirmed to belong to finished runs; never "scan and drop" by vague prefixes.
- Never rely on full-table `SELECT ... ALLOW FILTERING` scans to locate old test records for deletion: it is costly and may fail to scope safely.

## 9. Synchronization, Consistency, and Asynchronous Testing

Cassandra is a distributed database, so tests must also specify **when writes have completed** and **what visibility level must be guaranteed**.

### Read-After-Write

If an assertion needs to observe data right after a successful `INSERT`, use read/write consistency matching the design and test topology. Within one datacenter, combining `LOCAL_QUORUM` for reads and writes usually suits read-after-write checks when replication and replica availability requirements are met. Never extrapolate single-node cluster results into guarantees for multi-replica or multi-datacenter environments.

If a test intentionally targets `ONE`, eventual consistency, or node outages, define separate acceptance criteria. Never insert `Thread.sleep(2000)` arbitrarily to mask a consistency or synchronization bug.

### Asynchronous Consumers / Events

In async flows, an API call returns before a consumer writes the projection. In such cases, wait on a **business condition** rather than a fixed delay:

```java
// Pseudocode example using Awaitility;
// the predicate must query the test's exact key.
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertEquals(
            "PAID",
            findOrderStatus(tenantId, orderId)
        );
    });
```

This snippet requires Awaitility and a corresponding `findOrderStatus` helper; it demonstrates deadline-bounded polling. On timeout, the test must fail with diagnostic details instead of looping forever.

**Before cleanup**, stop or await producers/consumers still processing test data. If workers might retry messages after a test ends, use run-specific namespaces, lifecycle hooks, or idempotency guards so rows are not resurrected.

### LWT and Paging

- For LWT (`IF NOT EXISTS`, `IF state = ...`), check both `[applied]` and final state. `[applied] = false` means the condition was not satisfied, not a driver failure.
- For paging, never count just the first page's rows and treat it as the entire result. When a test creates N rows, query the target partition, traverse all required pages, and assert the exact key set. Never let another test's data fill pages.
- When testing timeouts/retries, keep IDs constant across attempts. On write timeouts, reconcile by full key; never assume a write failed merely because the reply was not received.

## 10. Parallel Tests and Resource Ownership Control

For stable parallel test execution:

- Each test uses a unique `tenant_id` or distinct primary key set; if a table lacks a tenant column, generate unique IDs for all records and track them in a registry.
- Each CI worker gets its own keyspace when running DDL migrations; two workers must never concurrently `CREATE/DROP/ALTER` the same shared test schema without coordination.
- Shared fixtures should be **immutable** and managed outside individual tests. Tests must never update or delete shared fixtures.
- External dependencies outside Cassandra (caches, Redis, queues, HTTP mocks, object storage) must be namespaced similarly; isolating Cassandra alone is not enough for end-to-end tests.
- When tests use multi-node clusters to inject faults, cap concurrency and separate topology-breaking tests from normal CRUD suites.

A simple decision table:

| Question | If the Answer Is "Yes" |
| --- | --- |
| Could the test delete data it did not create? | Redesign cleanup around exact keys/namespaces |
| Could the test alter schema or run `TRUNCATE`? | Use a dedicated keyspace/cluster with clear ownership |
| Does the test emit messages or background jobs? | Attach a run ID and stop/await workers before cleanup |
| Could CI run this test concurrently with another run? | Guarantee unique fixture keys across runs and workers |
| Does the test verify real replica failure/consistency? | Use an appropriate multi-node topology instead of a single container |

## 11. Scenarios to Validate Isolation and Cleanup Strategies

| Scenario | Expected Outcome |
| --- | --- |
| Run test once, then re-run on the same cluster | Both runs pass; the second run never sees fixtures from the first |
| Run two write/delete tests in parallel | Test A's cleanup never deletes Test B's data |
| Assertion fails midway through test | `@AfterEach` still deletes registered keys while the JVM stays up |
| Write succeeds yet driver reports timeout | Registry already holds the key; cleanup/reconciliation still handles it |
| Write across multiple query-driven tables | Every projection is cleaned by exact key; no business trace of the run remains |
| Consumer lags behind HTTP response | Test waits on a deadline-bounded condition; no cleanup while worker still writes |
| JVM/CI killed before `@AfterEach` | Next run has no ID collisions; environment/manifest reclamation cleans leftovers |
| Paging test with more rows than page size | Assertions count only rows belonging to the run and traverse all pages |
| Cleanup of one key hits a Cassandra error | Test surfaces cleanup error while still attempting to delete remaining keys |
| Test runs `TRUNCATE` in an isolated keyspace | Zero impact on other suites or workers |

A strong test for independence is **randomizing test order and repeating runs multiple times** while another suite shares the same test infrastructure. Evaluate results by per-run primary keys/namespaces, never global table row counts.

## 12. Checklist Before Adding Cassandra Tests to CI

- [ ] Clearly classify unit, integration, or end-to-end tests; each layer has an appropriate environment and ownership scope.
- [ ] Every test uses unique IDs/partition keys, independent of execution order or data left by other tests.
- [ ] A dedicated keyspace/container plan exists whenever tests alter schemas or run table-wide operations.
- [ ] Fixtures are registered before writes so cleanup works even when responses time out.
- [ ] Cleanup uses complete primary keys and covers all denormalized tables, idempotency markers, and external side effects.
- [ ] Never call `deleteAll()`, `TRUNCATE`, or `DROP KEYSPACE` on resources potentially used by other tests.
- [ ] Asynchronous waits have deadlines, workers stop before cleanup, and arbitrary sleeps never mask bugs.
- [ ] Read/write consistency and replica counts in the test environment match what needs verification.
- [ ] Idempotency tests keep resource IDs/request keys identical across retries of one logical request.
- [ ] Cleanup failures fail the test/CI; reclamation mechanisms exist for leftover data if the JVM crashes abruptly.
- [ ] Monitor tombstones, large partitions, and DDL overhead if suites create/delete large numbers of fixtures.

**Conclusion:** repeatable Spring Data Cassandra tests depend on **clear data ownership**, **keys aligned with query models**, **independent fixtures**, and **strictly scoped cleanup**. When testing against real Cassandra, also control consistency, asynchronous flows, denormalized projections, and keyspace/cluster lifecycles. A trustworthy test must remain repeatable without wiping another test's data or relying on leftover state from prior runs.
