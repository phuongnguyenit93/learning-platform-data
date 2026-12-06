# Using Isolated Environments with Representative Storage

In the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a Java test may pass on a fake database or H2 yet fail on real PostgreSQL. The causes go beyond SQL syntax: **transaction isolation, locking, unique constraints, data type handling, drivers, connection pools, migrations, permissions, WAL, and disconnect behavior** can all differ.

The solution is not abandoning unit tests so every test hits production. The solution is **creating isolated test environments backed by storage representative of the risks to prove**, then running integration and fault-injection tests within that scope. For Java, a common choice is ephemeral containerized PostgreSQL with Testcontainers/JUnit; larger systems may also require dedicated brokers, caches, replicas, or staging environments.

“Isolated” ensures tests never alter user-facing data, resources, or behavior. “Representative” ensures correctness-critical properties are exercised using appropriate technologies and configurations. **Both are required**: a production-like environment that can wipe real data is unsafe; a completely detached environment that mis-simulates SQL/locks gives unreliable evidence.

## 1. Understanding Both Requirements: Isolation and Representativeness

An **isolated environment** enforces strict boundaries on:

- **Data:** contains only fixtures or authorized copies; never accesses or mutates real customer data.
- **Connections:** test apps cannot accidentally inherit production JDBC URLs, DNS, secrets, or accounts.
- **Privileges:** tests use dedicated roles; destructive tests run strictly on test-owned databases.
- **Resources:** tables, schemas, volumes, containers, queues, and caches are scoped to one suite or worker.
- **Side effects:** emails, payments, webhooks, outbox relays, and schedulers never hit live external systems.
- **Lifecycle:** supports provisioning, resetting, teardown, and recreation after failed runs.

A **representative environment** preserves the factors critical to where the system will run:

- Same **DBMS family** and matching major version whenever behavior depends on version.
- Required schemas, constraints, indexes, migrations, extensions, collations, and data types.
- Compatible JDBC driver, persistence stack (JDBC/Spring JDBC/JPA), transaction manager, and pool config.
- Isolation levels, timezones, encodings, roles, RLS, and settings affecting the SQL under test.
- Diverse sample data: logical duplicates, boundary values, Unicode, multi-row relationships.
- For distributed features: ability to simulate retries, duplicate events, lost ACKs, replica lag, and targeted recovery.

Representative **does not mean every test needs production's data volume, replica count, or hardware**. Differences are acceptable provided they **do not invalidate the conclusion** the test is proving.

## 2. Why Are Mock Repositories or In-Memory Databases Insufficient?

Consider an inventory reservation use case: if stock is 5, two concurrent transactions each requesting 4 units may let at most one succeed.

A unit test with a mock can verify Application Service calls `reserveIfAvailable` and handles `true/false` properly. Yet mocks **do not execute** `UPDATE`, have no locks or MVCC, do not trigger deadlocks, and enforce no constraints.

Similarly, an H2 test can exercise basic CRUD, yet fails to prove:

- That PostgreSQL executes `INSERT ... ON CONFLICT ... RETURNING` as intended.
- That `JSONB`, `UUID`, `TIMESTAMPTZ`, and expressions/extensions map properly.
- That `SELECT ... FOR UPDATE SKIP LOCKED` behaves as desired in worker queues.
- That `UNIQUE` conflicts, deadlocks, and serialization failures yield production-equivalent error codes/transaction states.
- That PostgreSQL row-level security or column privileges block a runtime role.
- That Hibernate's generated SQL, flushing, optimistic locks, or native bulk updates match the real dialect.

This does not render unit tests useless. **Unit tests check rules and orchestration fast; integration tests check real DBMS boundaries; end-to-end tests check cooperating services.** Each layer proves something different.

## 3. Choosing Environmental Fidelity Based on the Test Question

| Question to Prove | Minimum Suitable Environment | Why |
| --- | --- | --- |
| Does domain policy reject negative quantity? | Pure Java unit test. | No DB needed to verify pure invariants. |
| Does repository bind parameters and map properly? | PostgreSQL test container. | Real SQL/driver/dialect required. |
| Do migrations create all tables/constraints/indexes? | Fresh PostgreSQL running real migrations. | Must not hand-build a schema differing from migrations. |
| Can two transactions oversell inventory? | PostgreSQL with two independent connections/transactions. | Real locks, isolation, and interleaving required. |
| Is the runtime role blocked from dropping tables? | PostgreSQL with GRANT/RLS and runtime credentials. | Only real DB enforces effective privileges. |
| Stale Redis and duplicate outbox delivery? | PostgreSQL + test-controlled cache/broker or fakes. | Must simulate events/ordering/failures at matching boundaries. |
| Can failover leave commit outcomes unknown? | Designed and controlled test topology/fault injection. | A single DB container does not simulate real failover. |
| p99 with 50M rows and 1,000 clients? | Load/data-representative benchmark/staging environment. | Small containers cannot prove production performance. |

A common mistake is citing **“integration test” as proof everything was tested**. Always state **which factors the environment simulated and which it did not**.

## 4. Safety Guardrails Before Running Any Test

For tests running `DROP TABLE`, `TRUNCATE`, `DELETE`, migrations, or intentional network faults, isolation boundaries must be verified **before** executing destructive commands.

Guardrails should include:

1. Test JDBC configs come from an isolated test profile; never arbitrarily inherit production URLs.
2. Permit only hosts/containers/networks inside the test zone; reject production-tagged hostnames.
3. Use test-provisioned databases and users, never production runtime credentials.
4. Name test databases/schemas distinctly, e.g. `persistence_it` or run-ID-suffixed names.
5. For parallel CI, each worker gets its own isolation so it cannot wipe another worker's fixtures.
6. Block test containers from calling production payment gateways, webhooks, email, or brokers.
7. Forbid destructive SQL on any environment failing safety checks.
8. Cleanup touches only test-created resources; tag with run IDs and scope strictly.

**Never rely solely on an environment variable named “TEST_MODE”.** Flags can be toggled by mistake while the URL still points to production. Verifying database identity, endpoints, and privileges prior to side-effecting tests is an essential practice.

## 5. Foundational Example: Testcontainers PostgreSQL with JUnit 5

Testcontainers lets a Java app launch an ephemeral PostgreSQL instance on a compatible container runtime. Tests connect using the JDBC URL exposed once the container starts.

Example with Spring Boot/JUnit 5, assuming compatible project dependencies:

```text
Test dependencies (conceptual):
  JUnit Jupiter
  Testcontainers JUnit Jupiter integration
  Testcontainers PostgreSQL module
  PostgreSQL JDBC driver
  Spring Boot test + Spring JDBC/JPA if used

Test host runtime:
  Docker or Testcontainers-supported container runtime
```

A Spring Boot test skeleton:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest
class PostgreSqlSmokeIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:17");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void canReadServerVersion() {
        String version = jdbc.queryForObject(
                "SELECT current_setting('server_version')",
                String.class
        );
        org.junit.jupiter.api.Assertions.assertNotNull(version);
    }
}
```

**Version note:** examples use common Testcontainers/Spring Boot/JUnit APIs without locking dependency versions. Depending on Spring Boot, Testcontainers, and PostgreSQL module versions, dependency declarations or integration syntax may vary. Pin image tags/digests to match CI, app versions, drivers, and production DBMS; `postgres:17` is illustrative only. Never enable unverified auto-upgrades to newer images.

This container proves **the app opens connections to real PostgreSQL in the test environment**. It does not yet prove the schema has all tables or roles have right permissions: those require migrations and dedicated tests.

## 6. Initializing Schemas with Real Migrations, Not a “Test-Only” Variant

If production uses Flyway/Liquibase, integration tests should execute **the same controlled migration set** on a fresh database. Using `hibernate.hbm2ddl.auto=create-drop` in tests while production runs separate migrations can hide bugs:

- Migrations omitting indexes or constraints.
- Column names, defaults, or types differing from entities.
- Migration order failing to execute from an empty database.
- Scripts creating functions/extensions incompatible with the PostgreSQL version.
- Missing or excessive grants for the runtime role.

A test workflow:

```text
Start fresh PostgreSQL test container
    |
    v
Create owner/migrator/runtime roles (if model requires)
    |
    v
Run production migration chain
    |
    v
Validate DB schema, constraints, indexes, extensions
    |
    v
Connect using runtime principal
    |
    v
Run repository/service integration tests
```

Example Spring Boot config with Flyway and JPA:

```yaml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
```

`ddl-auto: validate` applies only if the project uses Hibernate/JPA with matching configuration. It checks supported mappings, **and does not replace** privilege, constraint, full-index, or migration execution tests. Omit that config if not using JPA.

Do not invent fake SQL migrations in lesson snippets and assume they match real schemas. This topic requires **testing against project-defined schemas**, not an improvised test-only schema.

## 7. Fixtures Must Be Meaningful and Repeatable

A test depending on leftover data in a staging DB might pass today and fail tomorrow. Every test should know **the initial state it owns**.

Order fixture example:

```sql
CREATE TABLE inventory (
    sku       TEXT PRIMARY KEY,
    active    BOOLEAN NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version   BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    request_id UUID PRIMARY KEY,
    sku        TEXT NOT NULL REFERENCES inventory(sku),
    quantity   INTEGER NOT NULL CHECK (quantity > 0)
);

INSERT INTO inventory(sku, active, available, version)
VALUES ('BOOK-TEST', TRUE, 5, 0);
```

This is an **illustrative exercise schema**, not a replacement for production migrations. In real projects, migrations create tables; fixtures populate test data into existing tables.

Good fixtures need:

- Boundary values: stock = 0, exact, insufficient; timestamps across timezones; Unicode strings; `NULL`/non-null.
- 1-to-N relationships, logical duplicates, and valid/invalid states required by tests.
- Zero dependency on outcomes from previously run tests.
- Distinct namespaced fixed IDs or generated IDs tracked in test context; avoid colliding with other suites.
- Avoid wall-clock current time unless needed; when needed, use controlled clocks/fixtures.
- Enough data to exercise the index paths, pagination, mappings, and constraints under test.

**Real data should not be copied straight into CI** when it contains PII/secrets. When representative performance profiles are needed, generate synthetic data with matching distributions or use sanitized copies approved by policy.

## 8. Data Reset: Transaction Rollback Does Not Solve Every Test

Some Spring integration tests place `@Transactional` on test methods to roll back changes afterward. This is convenient, yet must not be assumed to isolate **all** operations:

| Scenario | Is Test-Wrapper Rollback Enough? | Why |
| --- | --- | --- |
| Synchronous repository calls sharing test tx | May suffice within that scope. | Same thread/transaction manager and matching connection. |
| Service using `REQUIRES_NEW` | Not guaranteed. | New transaction commits independently. |
| HTTP requests handled on another server thread | Not by default. | Test thread's transaction does not wrap server threads. |
| Async consumers, schedulers, or background jobs | No. | They run in separate transactions/timings. |
| Redis/broker/outbox outside the database | No. | External resources do not roll back with the DB. |
| Sequences advancing while transaction rolls back | Does not restore sequence state like row data. | Many DBMSs do not roll back sequence allocations. |
| Specific DDL/migrations | Engine/tool dependent. | Not all DDL or side effects follow test transactions. |

Isolation strategies can include:

1. **Fresh database/schema per suite** with an isolated container.
2. **Per-test fixtures** deleting only rows owned by that test.
3. **Rollback per test** when exact transaction boundaries are understood.
4. **Controlled truncate/reset in test DB** after verifying environment; watch out for FKs/sequences and parallel workers.
5. **Fresh container for destructive tests**, especially migration or recovery tests.

Never let two concurrent tests `TRUNCATE` the same table in a shared database. That creates flaky tests unrelated to production behavior.

## 9. Repository Tests: Checking SQL and Mapping with a Real Database

Consider reserving stock only when sufficient inventory exists:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND active = TRUE
  AND available >= :quantity;
```

A meaningful test must verify:

1. Statement succeeds when the item exists and has enough stock.
2. Does not deduct when out of stock, SKU missing, or item inactive.
3. Affected row count is 1 on success, 0 when the condition fails.
4. `available` and `version` post-commit match expected values.
5. `CHECK (available >= 0)` and `UNIQUE(request_id)` are enforced by the DBMS.
6. If inserting the reservation record fails, the transaction rolls back the inventory update.

Illustrative JDBC repository:

```java
import org.springframework.jdbc.core.JdbcTemplate;

public final class StockWriter {
    private final JdbcTemplate jdbc;

    public StockWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return jdbc.update("""
            UPDATE inventory
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND active = TRUE
              AND available >= ?
            """, quantity, sku, quantity);
    }
}
```

This is **one write**, not a complete order-placement transaction. A use case with `INSERT reservations` needs a shared transaction and idempotency mechanism. Unit testing `StockWriter` with a mocked `JdbcTemplate` does not prove real PostgreSQL executes the SQL or constraints properly; that is what a representative environment is for.

## 10. Concurrency Testing Requires Multiple Real Transactions

Running `reserve("BOOK-TEST", 4)` twice sequentially shows one success and one failure. Yet that **does not prove** protocol safety when two requests race between read and write.

A proper integration test runs two connections concurrently, then checks final state:

```text
Given: available = 5, active = true
Worker A: request quantity = 4
Worker B: request quantity = 4

Start both workers concurrently
Wait for both to finish (with timeout)

Assert:
  successful_updates = 1
  failed_condition_updates = 1
  final available = 1
  final version = initial_version + 1
  no negative inventory
```

JUnit/JDBC example using two independent connections, **without `@Transactional` on the test method**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Future;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ConcurrentStockTest {
    private DataSource dataSource; // Inject real test datasource.

    private int reserveFour() throws Exception {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement("""
                 UPDATE inventory
                 SET available = available - 4,
                     version = version + 1
                 WHERE sku = 'BOOK-TEST'
                   AND active = TRUE
                   AND available >= 4
                 """)) {
            return ps.executeUpdate();
        }
    }

    @Test
    void cannotOversell() throws Exception {
        // Fixture available=5 was committed prior to test.
        var pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        try {
            Future<Integer> a = pool.submit(() -> {
                start.await();
                return reserveFour();
            });
            Future<Integer> b = pool.submit(() -> {
                start.await();
                return reserveFour();
            });
            start.countDown();
            int totalUpdated =
                    a.get(10, TimeUnit.SECONDS) +
                    b.get(10, TimeUnit.SECONDS);
            assertEquals(1, totalUpdated);
            // Real tests should also query final available=1 and version.
        } finally {
            pool.shutdownNow();
        }
    }
}
```

This snippet is an **illustrative skeleton**, needing injected datasource, fixtures, and final DB checks. Under typical default auto-commit mode, each `UPDATE` in the example is its own local transaction. If the test datasource returns connections configured differently or managed by a transaction manager, tests must explicitly establish and verify commit boundaries.

To accurately reproduce *lost updates* or *write skew*, **barriers between reads and writes**, longer transactions, and controlled waits are usually required; simply firing two threads concurrently does not guarantee all interleavings. Good tests document the target contention schedule, timeouts, isolation level, and acceptable outcomes.

## 11. Using Target DBMS Isolation Levels to Test Anomalies

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` share familiar names, yet exact behavior across PostgreSQL, MySQL/InnoDB, and other engines **is not identical**.

For PostgreSQL, create multiple independent connections/transactions to test:

- **Non-repeatable reads** at `READ COMMITTED` when later statements get new snapshots.
- **Snapshot behavior** at `REPEATABLE READ`.
- **Write skew** on multi-row invariants; snapshot isolation implementations do not automatically prevent every anomaly.
- **Serialization failures (SQLSTATE `40001`)** under `SERIALIZABLE` with conflicting schedules.
- **Deadlocks (SQLSTATE `40P01`)** with opposing lock orders.
- **Lock/statement timeouts** per test config, preventing CI from hanging indefinitely.

Concurrency tests should record:

| Field | Example |
| --- | --- |
| DBMS/version | Pinned PostgreSQL major version. |
| Isolation | `READ COMMITTED` or `SERIALIZABLE`. |
| Transaction count | A and B, each with its own connection. |
| Schedule | A reads; B reads; A writes; B writes; intentional commit order. |
| Invariant | Non-negative stock or at least one doctor on call. |
| Valid outcomes | One transaction rolls back/conflicts or final state satisfies invariant. |
| Timeout | Bounded waits at every step, cleanup in `finally`. |

**Never use H2 to conclude PostgreSQL SERIALIZABLE emits identical errors**, as concurrency mechanisms and SQLSTATEs differ. Also never assume two threads automatically trigger deadlocks: lock acquisition must be ordered into a wait cycle.

## 12. Testing Transaction Rollback, Commit, and Write-Boundary Failures

A Java service may update two tables before committing:

```text
BEGIN
  UPDATE inventory ... WHERE available >= quantity
  INSERT reservations(request_id, sku, quantity)
COMMIT
```

To prove atomicity, intentionally induce an error on the second statement—such as duplicate `request_id`—and verify:

1. SQL error is classified properly.
2. Transaction rolled back; inventory was not decremented.
3. No new reservation exists beyond the pre-existing one.
4. Connection returns to a healthy state per pool/transaction manager contract.
5. Reusing the same idempotency key reconciles instead of minting a new ID and double-deducting.

**Pre-`COMMIT` errors** differ from **lost ACK after `COMMIT`**. For unknown commit states, tests must simulate losing the return path at the right phase and inspect data from **a fresh connection**; merely mocking an `SQLException` from the repository does not prove whether the database committed or not.

Example scenario:

```text
T1: INSERT reservation + UPDATE inventory
T2: Database COMMIT succeeds
T3: Network drops before client receives commit ACK
T4: Java logs exception / unknown outcome
T5: Reconnect, SELECT by request_id on primary
T6: Confirms prior outcome exists; does not re-apply business effect
```

For network-boundary fault injection, a single PostgreSQL container supports only **a subset** of failure modes. Failover/replication tests need topologies capable of generating those faults or dedicated lab environments. Never claim you tested lost commit ACKs merely by throwing an exception before `commit()` runs.

## 13. Testing Data Constraints and Real Schemas

Constraints should be tested with real SQL/drivers:

| Mechanism | Scenario |
| --- | --- |
| `PRIMARY KEY` | Insert two rows with identical key. |
| `UNIQUE` | Two transactions racing with the same business idempotency key. |
| `CHECK` | Insert `available = -1`, verify rejection. |
| `FOREIGN KEY` | Insert reservation pointing to missing SKU. |
| `NOT NULL` | Send `NULL` to mandatory column. |
| Transactions | Failure on second command rolls back first command. |
| `@Version`/optimistic locking | Two entities read same version, only valid update succeeds. |
| Triggers/functions | Verify expected side effects, permissions, and failures. |
| Collation/unique indexes | Verify Unicode/case-sensitivity collision rules matching real data. |

Verify failures **at the right time**. Some PostgreSQL constraints can be declared deferred, surfacing at `COMMIT` instead of `INSERT`. With JPA, SQL may only flush at `flush()` or transaction commit, so tests must not assume errors fire right at `entityManager.persist(...)`.

A test that auto-rolls back at the end can **miss errors that only occur at commit**, unless it explicitly flushes/commits per scenario. Write dedicated tests verifying transaction completion timing.

## 14. Testing Data Types, Temporal Values, and Encodings

An environment with the wrong dialect often hides subtle mapping bugs:

- `TIMESTAMP WITH TIME ZONE`/`TIMESTAMPTZ` and `Instant`/`OffsetDateTime` conversions across JVM/DB timezones.
- `UUID`, `JSONB`, `NUMERIC`, and `BigDecimal` precision/scale.
- Unicode strings with Vietnamese diacritics, emoji, and collation/case folding.
- `NULL` in boolean/numeric columns, default values, and Java primitive mapping.
- Arrays, enums, custom types, extensions, or binary/LOBs.
- Pagination order when multiple rows share `created_at` without a stable `ORDER BY` tie-breaker.

PostgreSQL example:

```sql
CREATE TABLE measurement (
    id         UUID PRIMARY KEY,
    amount     NUMERIC(18, 4) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    metadata   JSONB NOT NULL
);

INSERT INTO measurement(id, amount, event_time, metadata)
VALUES (
    '7dbec00b-8705-4a6e-903e-af7685d190f8',
    12345.6789,
    '2026-11-22T09:30:00+07:00',
    '{"message":"Kiểm thử lưu trữ tiếng Việt"}'::jsonb
);
```

A Java/JDBC test should read back `BigDecimal` and timestamps using appropriate types rather than comparing raw timezone strings when business logic compares instants. Especially avoid `float/double` for money merely because earlier in-memory tests missed rounding drift.

## 15. Testing Privileges with the Real Runtime Role

If migrations create schemas under an owner role while the service runs under a less-privileged role, tests running solely as owner will **miss `GRANT` bugs**.

A representative environment should include:

1. Owner/migrator role to create and alter schemas.
2. Runtime role holding only required table/column grants.
3. Tenant/RLS policies if production uses them.
4. Connection pool configured with the runtime role for app integration tests.
5. Negative tests: `DELETE`, `ALTER`, or querying sensitive tables must be denied.

Identity verification example:

```sql
SELECT current_user, session_user, current_database();

SELECT has_column_privilege(
    'shop_api', 'shop.orders', 'status', 'UPDATE'
) AS can_change_status;

SELECT has_table_privilege(
    'shop_api', 'shop.orders', 'DELETE'
) AS can_delete_orders;
```

This is PostgreSQL diagnostic SQL, **not something that grants privileges** missing from migrations. Final tests must still **execute operations as the runtime role** and confirm unauthorized actions are blocked.

Especially with RLS keyed on `app.tenant_id` in session/transaction variables, test multiple requests reusing pooled connections to detect tenant context leakage. Reading Tenant A once on a fresh connection does not prove Tenant B is safe.

## 16. Testing Connection Pools, Timeouts, and Resources

Container environments typically have fewer connections and less hardware than production. That helps expose leaks yet cannot predict real throughput.

Checks to include:

- Connections return to the pool even when SQL throws exceptions.
- Connections return to clean transaction/auto-commit state after rollback.
- Connection acquisition and statement timeouts prevent infinite service hangs.
- Long-lock-waiting queries classify as lock timeouts/serialization failures per driver.
- Tests verify transactions do not stay open across slow HTTP calls while holding connections.
- No leaked statements/result sets after streaming large datasets.
- Pool recovers after a DB container restart per driver/pool contract.

For instance, a resource-limit test might configure `maximumPoolSize=2` in an isolated environment, have two requests hold connections, and verify the third waits/fails by timeout. Yet **never extrapolate optimal production pool size directly from a test with pool size=2**.

In PostgreSQL, inspect connection counts, lock waits, WAL/checkpoints, and host limits. Performance tests suffering CPU contention on noisy CI runners produce skewed numbers; never treat them as production SLAs.

## 17. Testing Infrastructure Failures in Disposable Environments

A major benefit of isolated environments is permission to induce failures without impacting users:

| Fault Induced in Lab | What to Verify |
| --- | --- |
| Stop PostgreSQL container mid-query | Client handles error cleanly, pool evicts broken connection, no false success. |
| Stop after local acknowledged commit | Data recovers per configured durability. |
| Cut network right before commit response | Do not assume rollback; reconcile by request ID. |
| Trigger controlled deadlock | Rejected transaction retries as a whole when safe. |
| Lock row to force request timeout | Proper timeout error, no infinite lock/connection hold. |
| Broker redelivers event | Consumer uses inbox/idempotency. |
| Worker crashes post-commit pre-publish | Outbox survives and relay publishes on recovery. |
| Redis cleared/unavailable | Fallback preserves invariants without DB stampede. |
| Missing WAL/backup in test set | Recovery procedure flags error rather than claiming DR ready. |

Fault injection can use network proxies, container runtime actions, or specialized tools, **strictly within authorized infrastructure**. Destructive tests like killing DBs, altering firewalls, or severing storage need explicit cleanup and resource caps.

Never equate `connection.close()` in Java with “lost ACK after DB commit”: closing a connection at an arbitrary point does not guarantee reproducing the exact failure schedule under test.

## 18. Multiple Services and Stores: Isolating All Side Effects

An order-placement flow may touch PostgreSQL, Redis, a broker, and a Payment Service. If PostgreSQL uses a dedicated test container yet the event consumer connects to a shared staging broker, the test is **not isolated**.

```text
Integration test suite
    |
    +-- PostgreSQL container (orders, outbox, inbox)
    |
    +-- Redis container (cache/TTL/invalidation)
    |
    +-- Broker container (events)
    |
    +-- Approved payment fake / sandbox
    |
    +-- Java service under test
              |
              +-- Egress to production: DENIED
```

For external APIs like real payment gateways, a test-environment fake can simulate outcomes/failures; pair with contract tests against an official sandbox if available. **Never use live cards, accounts, or production endpoints** to intentionally trigger errors.

Items requiring isolation and cleanup:

- Topics/queues, consumer groups, event retention, and DLQs.
- Redis key prefixes, TTLs, and cache regions.
- Outbox relays/schedulers and job wait times.
- External webhooks, SMTP, storage buckets, and API credentials.
- Temporary files, volumes, networks, and leftover test processes.

Multi-service happy-path tests are helpful, yet never replace tests for duplicates, out-of-order events, partial commits, and unknown outcomes at each boundary.

## 19. Isolated Environments for Replicas, Failover, and PITR Have Specific Limits

**A single PostgreSQLContainer does not represent replication/failover.** Proving read-after-write on replicas, lag behavior, or failover loss of unsynced commits requires a topology built for that purpose:

- Primary and one or more standbys with explicit replication config.
- Failover/proxy/routing mechanics matching or mirroring operations.
- Network partitioning, WAL lag, and freshness checks.
- Defined checkpoints for measuring RPO/RTO and primary/replica readability.
- Compatible credentials, roles, extensions, and recovery configs.

For backup/PITR, tests need a real base backup, WAL archive, and **actual restore into a separate cluster**. You cannot declare backups safe because repository unit tests passed on a PostgreSQL container.

Expensive failover tests belong outside fast PR loops, running in dedicated scheduled pipelines. **Tiering test cadence** never means skipping tests; assign risks and owners to less-frequent checks.

## 20. Optimizing Test Speed Without Sacrificing Independence

Testcontainers or real DBs carry startup overhead. Optimize deliberately:

| Strategy | Benefit | Risk to Manage |
| --- | --- | --- |
| One container per suite | Cuts startup cost. | Shared state across tests, tricky cleanup, parallel interference. |
| Separate container per test | Strong isolation. | High time and resource usage. |
| Separate database/schema per test on shared DB server | Balances cost and isolation. | Shared server still shares locks/system state; manage migrations/roles. |
| Transaction rollback per test | Fast for synchronous paths. | Misses async, `REQUIRES_NEW`, sequences, external side effects. |
| Reusable containers in local dev | Cuts startup across repeated runs. | Stale data and non-repeatability; never enable by default in CI. |
| Run only unit tests on small edits | Fast feedback. | Dropping integration CI lets dialect/migration bugs slip through. |

Prioritize **determinism** over shaving a few seconds: a flaky suite caused by shared databases erodes CI trust and wastes debugging hours.

When tests must run in parallel:

1. Assign unique run IDs and separate databases/schemas/containers.
2. Never share mutable fixtures unless strictly read-only.
3. Enforce clear timeouts and CPU/RAM/connection limits.
4. Never let test A's cleanup wipe test B's data.
5. Explicitly mark which tests can run in parallel and which must run sequentially.

## 21. Securing Test Environments and Restored Data

A production copy used for testing can contain **personal data, tokens, credentials, and financial details**. “Non-production” does not strip data of sensitivity.

Safeguards:

- Prefer synthetic data; if real data is required, enforce approval, masking, and retention policies.
- Separate IAM/secrets; never place production passwords in test containers or logs.
- Block egress to live systems—especially mail, payments, webhooks, and object storage.
- Never expose test databases to the public internet or leave ports unrestricted.
- Purge temp data, volumes, and test keys per policy; store redacted debug artifacts.
- Ensure SQL logs omit sensitive bind values; trace IDs and use-case names usually suffice.
- Verify runtime privileges and negative tests to catch over-granted permissions.

When running restore tests, **disable schedulers/outbox relays before starting the application** to prevent replaying stored snapshot events to external systems. Network isolation must be verified, not merely documented.

## 22. Separating Correctness Tests from Performance Benchmarks

A PostgreSQL test running in Docker on a laptop proves SQL and concurrency under designed conditions; it **does not prove** production cluster p99 latency or throughput.

Representative benchmarks must define:

- Data volume, distribution, and skew; read/write ratios, hot/cold working sets.
- Indexes, statistics, query planner, cache warmup, and schemas.
- CPU/RAM/storage/WAL specs, network latency, connection counts, and replicas.
- Concurrent client counts, transaction lengths, and burst patterns.
- Background operations like vacuum, checkpoints, backups, and migrations.
- Metrics: p50/p95/p99, throughput, error rates, IOPS, lock waits, CPU, and pending pool counts.

A benchmark using a representative data snapshot **must be isolated and data-protected**. When CI experiences noisy CPU throttling, tracking query count/N+1 regressions is far more reliable than absolute millisecond thresholds.

State clearly in reports: “correctness tests PASS on PostgreSQL container” does not equal “production SLOs proven”.

## 23. CI Pipeline: Layered Evidence, Readable Reporting

A practical pipeline can be structured as:

```text
Commit / Pull Request
       |
       +--> Unit tests (domain, validation)
       |
       +--> Integration PostgreSQL
       |      - production migrations
       |      - JDBC/JPA mapping
       |      - constraints, permissions
       |      - transactions/concurrency
       |
       +--> Multi-service contract tests
       |      - outbox/inbox/idempotency
       |      - cache/broker
       |
       v
Merge gate / evidence
       |
       +--> Scheduled fault-injection / failover
       +--> Recovery drill / PITR
       +--> Load & performance benchmark
```

Each tier should document **what was tested, in which environment, pass criteria, and what lies out of scope**. For example:

| Result | Proven Scope | Not Yet Proven |
| --- | --- | --- |
| Unit tests PASS | Domain policy and pure logic branches. | Real SQL/DB locks and transactions. |
| Repository IT PASS | Dialect/schema/constraints/mappings for fixture. | Failover and RPO/RTO. |
| Concurrency IT PASS | Constructed contention schedules on test DBMS. | All possible schedules or production load. |
| Multi-service IT PASS | Workflows and side effects in test topology. | Production providers behave identically at all times. |
| Restore drill PASS | Backup set restored to target and smoke-tested. | That every future backup automatically restores too. |

If CI lacks a container runtime, never silently swap PostgreSQL for H2 and still call it “PostgreSQL integration tests”. Fix CI infrastructure or clearly report reduced test scope while preserving a real-DBMS gate prior to release.

## 24. Debugging Flaky Tests: Separating Infra Issues from Real Concurrency Bugs

Integration tests can flip between green and red when:

- Tests rely on `Thread.sleep(...)` instead of conditional synchronization.
- Fixture rows or databases are shared across parallel tests.
- Async events have not finished before assertions run.
- Clocks/timezones or unstable query ordering affect results.
- Connection pools are undersized for worker counts.
- Containers are not fully ready or migrations have not finished.
- Network proxies/fault injectors were not reset after a test.
- Caches remained warm from earlier tests, masking N+1 or stale reads.

Investigation steps:

1. Attach run IDs and safe logs for transactions, SQLSTATEs, connections, test cases, and image versions.
2. Use latches/barriers/condition polling with deadlines instead of arbitrary sleeps.
3. Print final DB state via post-commit queries, not only transient test variables.
4. Capture lock wait times, pending pool counts, and migration logs.
5. Re-run across controlled schedules/seeds; if failures appear only under parallel runs, inspect shared state.
6. Never bump timeouts endlessly to “turn green” if the test is genuinely deadlocking.

A good test can explain **why it PASSES**. A test that only gets lucky hitting a contention schedule occasionally needs redesigning rather than relying on repeated passes.

## 25. Test Design Exercise for a Java Order Service

Suppose a system has three operations:

1. `reserve(orderId, sku, quantity)` deducts inventory and writes a reservation.
2. `confirm(orderId)` transitions order status once payment is confirmed.
3. Consumer handles `PaymentConfirmed(eventId, paymentOperationId, orderId)`, which may arrive duplicated.

**Requirements:** every write decision is database-protected; never oversell inventory; one request ID must never apply twice; duplicate events must not emit duplicate confirmations/outbox rows; unknown commit outcomes must reconcile.

Environment design:

```text
PostgreSQL 17 test container (pinned to production)
    - project schema/migrations
    - order_api and order_worker roles
    - inventory, orders, reservations, inbox, outbox
    - unique request_id / event_id / payment_operation_id

Java:
    - real Spring JDBC/JPA adapters
    - real application service
    - controlled clocks/IDs/fixtures
    - 2 or more independent connections for concurrency tests

Broker:
    - test broker or fake able to send duplicates/out-of-order

Safety:
    - no access to production payment providers
    - dedicated CI test secrets, cleanup by run ID
```

Test matrix:

| Test | Setup | Expectation |
| --- | --- | --- |
| Valid reserve | Stock 5, request 3. | Reduced to 2, reservation committed in same transaction. |
| Competing reserve | Two requests each taking 4, stock 5. | At most one succeeds, stock non-negative. |
| Duplicate request | Send same request ID twice. | Stock not deducted twice; differing payload rejected. |
| Reservation insert error | Force unique conflict after stock update. | Whole local transaction rolls back. |
| Negative DB permissions | API role tries `DELETE orders`. | Permission error, data untouched. |
| Event redelivery | Send same event ID twice. | Inbox prevents duplicate processing post-commit. |
| Two events, same operation | Two distinct event IDs, same payment operation. | Business idempotency prevents duplicate effect. |
| Outbox crash | Commit DB then stop relay pre-publish. | Relay recovers and publishes durable event. |
| Unknown commit | Lose ACK after commit and reconnect. | Reconcile same ID on primary, no new mutation. |
| Tenant isolation | Role A tries reading Tenant B's order. | No B data leaked. |

For every test, document **how failure/schedule is induced, observed evidence, and resources requiring cleanup**. Never claim unknown commit was tested if you only threw an exception **before writing**.

## 26. Persistence Test Environment Review Checklist

1. **Representative DBMS:** matching engine/major version, dialect, and critical driver?
2. **Real schema:** do production migrations run from an empty database with version verification?
3. **Configuration:** do isolation, timezone, collation, extensions, RLS, or pools differ in ways affecting tests?
4. **Data:** independent fixtures with boundaries, Unicode, relationships, and appropriate volume?
5. **Safety:** guaranteed JDBC URLs/secrets can never target production?
6. **Roles:** tested with runtime credentials including negative privilege checks?
7. **Transactions:** clear commit/rollback points; does test thread avoid wrapping async/`REQUIRES_NEW` wrongly?
8. **Concurrency:** two separate connections, barriers, and post-commit assertions?
9. **Error handling:** tested unique conflicts, deadlocks, timeouts, and unknown commit states?
10. **External services:** broker/cache/payment/mail isolated with zero real side effects?
11. **Cleanup:** parallel tests never delete each other's data or containers?
12. **Observability:** SQLSTATE, transaction state, query counts, and logs collected without exposing secrets?
13. **Reproducibility:** pinned images/versions, deterministic clocks/seeds, info to reproduce failures?
14. **Scope:** documented what is not simulated, such as multi-node failover or production load?

## 27. Self-Check Questions

**Question 1.** Why does unit testing a `PurchasePolicy` not require PostgreSQL, whereas testing `UPDATE ... WHERE available >= ?` should run on PostgreSQL?

Because pure policies check Java rules, while SQL must execute on the DBMS with real dialect, locks, transactions, and constraints to prove write-time invariants.

**Question 2.** Tests using H2 pass on JPQL queries. Can we conclude PostgreSQL migrations will run and RLS is right?

**No.** H2 differs in SQL dialect, privileges, isolation, and features. Test against real PostgreSQL with matching migrations and roles/RLS.

**Question 3.** Why does `@Transactional` on a test method fail to guarantee async consumers roll back too?

Because consumers typically run on separate threads, connections, and transactions; the test's local rollback does not coordinate effects committed there.

**Question 4.** Two threads concurrently call `reserve`, and final stock is non-negative. Have we proved all concurrent schedules are safe?

**Not yet.** That proves only the schedule that happened in that run. Correct conditional updates/constraints, controlled interleaving tests, and concurrency protocol reviews are needed.

**Question 5.** Why use real migrations instead of `ddl-auto: create-drop` in integration tests?

Because auto-generated schemas can diverge from deployed schemas: missing indexes/constraints/permissions, wrong column types, or untested migration order.

**Question 6.** Does one PostgreSQL container test prove RPO/RTO during production cluster failover?

**No.** Dedicated replication/backup/recovery topologies, fault injection, and recovery measurements are needed; a single container does not model that.

**Question 7.** Why can resetting a database with `TRUNCATE` cause flakiness under parallel test runs?

Because one test can wipe another test's fixtures; isolate databases/schemas or coordinate execution appropriately.

**Question 8.** When a runtime PostgreSQL role hits permission denied in a test, should we switch the test to superuser so it passes?

**No.** Fix the necessary GRANTs/migrations; running tests as superuser masks production permission bugs.

**Question 9.** Does a test intentionally disconnecting the database before `COMMIT` prove lost ACK after commit?

**No.** You must establish the right failure point: database committed yet response lost, then reconcile over a fresh connection. Both scenarios yield different conclusions.

**Question 10.** Why can an environment “with real PostgreSQL” still be insufficiently representative?

Because schemas, isolation settings, roles, extensions, replica topologies, drivers, data, or external resources may still differ from what the use case relies on.

## Conclusion

**Using isolated environments with representative storage** turns persistence tests into real evidence of SQL, transactions, isolation, locks, schemas, permissions, and write-boundary failures — rather than evidence merely of mock behavior. In Java, PostgreSQL/Testcontainers, real migrations, independent fixtures, JUnit/Spring integration tests, and multi-transaction tests expose defects unit tests cannot reliably model.

Design environments around **what must be proven**, keep them strictly isolated from production and live external systems, measure post-commit outcomes, explicitly state unmodeled limits, and supplement with fault-injection, failover, recovery drills, and benchmarks where risk warrants. A trustworthy test suite is not the one with the most containers, but the one that is **reproducible, safe, accurately representative, and clearly answers whether business invariants are protected**.
