# Distinguishing Simulated Database Behavior from Target Database Behavior

A Spring Data JPA service can pass every test on H2 yet fail when deployed to PostgreSQL: SQL using `jsonb` breaks, unique constraints behave differently with `NULL`s, queries lacking `ORDER BY` return different orders, or two concurrent transactions updating stock trigger lost updates. Even more dangerous is a **false-green test**: the suite proves a simplified database model works, and teams misinterpret that as "the application is compatible and safe on production".

**Distinguishing simulated database behavior from target database behavior** means identifying precisely what the test harness executes against, how high its fidelity is, and which guarantees must be verified on the real target engine, version, and configuration. Not every test needs real PostgreSQL, yet tests covering SQL, constraints, transactions, locking, migrations, and persistence side effects should not rest solely on simulations when those differences affect outcomes.

This lesson belongs to the **Persistence and ORM** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, focusing on integration test design across APIs, services, databases, messaging, and external dependencies. Examples use JUnit Jupiter, Spring TestContext, Spring Boot, Testcontainers, fixtures, transactions, and data isolation to create suites that are faithful yet stable in CI.

**After this lesson, learners should be able to:**

- Categorize mocked repositories, in-memory databases, compatibility modes, and real target databases.
- Point out risks of substituting H2/SQLite for PostgreSQL in persistence tests.
- Identify what unit tests, JPA slice tests, and API → database integration tests actually prove.
- Write tests against real PostgreSQL with real migrations, drivers, transactions, and constraints.
- Design concurrency, JSONB/UUID, timezone, encoding, and cleanup tests without false positives.
- Choose a CI strategy balancing speed, infrastructure cost, and fidelity.

## 1. "Simulated Database" Can Mean Very Different Things

In practice, the phrase *fake database* is loosely applied to several distinct tiers:

| Level | Example | What Runs for Real | What Remains **Unproven** |
|---|---|---|---|
| **Mock repository** | Mockito returning `Optional.of(order)` | Java service, verification/stubbing | SQL, mappings, driver, constraints, DB transactions |
| **Fake in-memory repository** | Hand-written `Map<UUID, Order>` | Business flow with in-RAM state | ORM, isolation, persistence, crash recovery |
| **Different database engine** | H2, HSQLDB, SQLite | A real SQL engine, just not the target engine | PostgreSQL SQL dialects, locks, types, indexes, collations |
| **Compatibility mode** | H2 `MODE=PostgreSQL` | H2 with adjusted syntax/behavior rules | Does not turn H2 into PostgreSQL or mirror full MVCC, planner, extensions |
| **Target database** | PostgreSQL container matching target version | PostgreSQL engine, driver, schema, SQL/transaction semantics | Production topology, networking, volumes, extensions, load unless modeled |

Never call H2 a mock: H2 is a real database with its own parser, engine, and transactions. Yet **being a real engine does not make it the target engine**. Express fidelity via explicit boundaries rather than a vague "integration test" label.

### 1.1. Test Boundary Map

```mermaid
flowchart LR
    TEST["JUnit test"] --> APP["OrderService"]
    APP --> REPO["OrderRepository interface"]
    REPO --> CHOICE{"Which implementation?"}
    CHOICE --> MOCK["Mockito / fake Map"]
    CHOICE --> H2["H2 / SQLite engine"]
    CHOICE --> PG["PostgreSQL JDBC + engine"]
    PG --> MIG["Migrations, constraints, locks, isolation"]
    PG --> OBS["Committed state / event outbox"]
```

If the goal is solely "reject orders when `quantity <= 0`", a fake repository fits cleanly. If the goal is "two concurrent requests do not write duplicate idempotency keys in PostgreSQL", mocks or H2 offer very weak evidence.

### 1.2. Fidelity Must Match Test Claims

Readable naming conventions:

- `OrderPricingTest`: tests pricing rules with controlled collaborators.
- `OrderRepositoryH2Test`: tests basic logic on H2, making no claim of PostgreSQL parity.
- `OrderRepositoryPostgresIT`: verifies SQL/mappings on real PostgreSQL.
- `OrderApiPostgresIT`: verifies HTTP → service → repository → PostgreSQL and committed state.
- `OrderOutboxBrokerIT`: verifies DB commit/outbox → broker → consumer.

Names alone do not create fidelity; **actual configuration and assertions** do. A test named `Postgres` whose datasource Spring Boot silently swapped to H2 still produces false greens.

## 2. Why In-Memory Databases Run Fast Yet Mask Bugs

An in-memory database or mock can:

- Boot faster than containers with separate processes and sockets.
- Run without Docker or external services.
- Fit high-volume feedback on business input permutations.
- Isolate trivially by spinning a fresh instance per test.
- Clarify business rules without dragging SQL/transactions into unit tests.

Those advantages are real. Trouble arises when results from that tier are used to claim behavior **only the target database defines properly**.

For instance, H2 in compatibility mode handles a subset of PostgreSQL syntax, yet it does not guarantee:

- Identical PostgreSQL `jsonb` operators, indexes, and type semantics.
- Equivalent locking for `FOR UPDATE`, `NOWAIT`, and `SKIP LOCKED`.
- Identical MVCC/isolation levels and transaction contention behavior.
- Identical `ON CONFLICT`, `RETURNING`, or sequence/identity generation in all edge cases.
- Identical collations, case folding, Unicode handling, timezones, and timestamp types.
- Migrations using PostgreSQL extensions, triggers, functions, or partial indexes actually working.
- Identical error codes, SQLSTATEs, and exception timing.

**Practical guideline:** keep fast unit/fake tests at the business-rule layer, while using real PostgreSQL whenever outcomes depend on PostgreSQL behavior.

## 3. Evaluating Fidelity by Aspect, Not Tool Name

Assessment guide when choosing a test database:

| Risk to Verify | Mock/Fake | H2/SQLite | Real PostgreSQL |
|---|---|---|---|
| `quantity >= 1` rule in Java | Ideal | Possible, usually unnecessary | Unnecessary for every permutation |
| Entity/table/column mappings | No | Tests only simulated engine dialect | Verifies real PostgreSQL mapping |
| Application SQL syntax | No | May differ | Yes |
| Native queries with JSONB/CTE/upsert | No | Partial or divergent support | Yes |
| Real UNIQUE/FK/CHECK constraints | No | Separate engine semantics | Yes |
| Commit-time deferred constraints | No | May not match | Yes |
| Transaction isolation and row locks | No | Tests only that engine's model | Yes |
| Query planner, indexes, performance | No | Not comparable | Yes, given realistic data and stats |
| Real JDBC/R2DBC driver | No | Different driver | Yes, with real driver |
| PostgreSQL migrations/extensions/triggers | No | Usually different | Yes, when configured |
| API → service → DB committed state | No | Tests against wrong engine | Yes |
| Multi-service/network deployment interaction | No | Insufficient | Partial; needs stack/deployment tests |

**Decision tip:** ask "which bug must this test catch?" before asking "H2 or Testcontainers?". If the answer involves PostgreSQL SQL, transactions, DDL, or locking, pick the target engine.

## 4. SQL Dialects: The Same Repository API Emits Different SQL

ORMs abstract away part of SQL, yet Hibernate/Spring Data must still generate SQL for a concrete **dialect**. Applications also use native queries, `JdbcTemplate`, or explicit migration SQL.

Example PostgreSQL schema:

```sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_ref TEXT NOT NULL,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    total_amount NUMERIC(14,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_order_tenant_ref
        UNIQUE (tenant_id, external_ref),
    CONSTRAINT ck_order_total_nonnegative
        CHECK (total_amount >= 0)
);

CREATE INDEX idx_order_attributes_gin
    ON purchase_orders USING GIN (attributes);
```

A PostgreSQL query using JSONB:

```sql
SELECT id, attributes ->> 'priority' AS priority
FROM purchase_orders
WHERE attributes @> '{"source":"mobile"}'::jsonb
  AND tenant_id = :tenant_id;
```

Operators `->>` and `@>`, type `JSONB`, GIN indexes, and `::jsonb` casts follow PostgreSQL semantics. Another engine might:

- Reject the syntax altogether.
- Accept the operator name with different type coercion or indexing.
- Store JSON as plain text, losing type distinctions.
- Lack matching indexes or planner behavior.
- Accept a watered-down test schema, leaving production migrations untested.

### 4.1. "Green Tests" May Not Even Run the Same SQL

Suppose a project writes:

```java
@Query(
    value = """
        SELECT * FROM purchase_orders
        WHERE attributes @> CAST(:filter AS jsonb)
        """,
    nativeQuery = true
)
List<OrderEntity> findByJsonFilter(String filter);
```

If H2 tests call a different repository method and skip this native query, they prove nothing about production query correctness. **Coverage only counts when exercising the actual SQL path under guard.**

Never maintain separate production vs. H2-friendly queries just to keep H2 green when PostgreSQL compatibility is the goal—that tests two different implementations.

### 4.2. Dialect Differences to Watch For in Code

| Topic | PostgreSQL Feature Worth Testing | Why Other Engines Miss It |
|---|---|---|
| JSONB | Operators, casts, GIN, containment | Text/JSON implementations differ |
| Upsert | `INSERT ... ON CONFLICT ... DO UPDATE` | Syntax and conflict targets differ |
| Returning | `RETURNING id, created_at` | Generated-value retrieval modes differ |
| UUID | Native `uuid` | May store as binary/char/string |
| Arrays | PostgreSQL arrays and operators | JDBC/SQL mappings differ |
| CTEs | `WITH`, recursive/`MATERIALIZED` behavior | Planner/syntax differences |
| Enums | PostgreSQL native enum or string columns | Mapping and migration differences |
| Partial indexes | `WHERE ...` in index definitions | Unsupported or ignored elsewhere |
| Expression indexes | Indexes on expressions/collations | Planner/type semantics differ |
| Case-insensitive search | `ILIKE`, collations, `citext` extension | Comparison rules differ |
| Row locks | `FOR UPDATE`, `SKIP LOCKED` | Transaction/locking models differ |

Not every app uses every feature. For portability testing, inventory **only the features your project actually uses** rather than turning persistence tests into unrelated benchmarks.

## 5. Data Types and ORM Mappings Are Not Fully Portable

A Java entity can look identical across databases:

```java
@Entity
@Table(name = "purchase_orders")
class PurchaseOrder {

    @Id
    private UUID id;

    @Column(name = "external_ref", nullable = false)
    private String externalRef;

    @Column(name = "total_amount", precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at")
    private OffsetDateTime createdAt;

    // Constructors, getters, other mappings...
}
```

Yet stored values, precision, and read-back behavior depend on the database engine, column type, JDBC driver, Hibernate dialect, and mapping version.

| Data Type | Risk on Simulated DB | What to Check on PostgreSQL |
|---|---|---|
| `UUID` | Stored as text/binary or coerced differently | UUID round-trips, indexes/constraints, generated IDs |
| `NUMERIC(p,s)` / `BigDecimal` | Rounding, overflow, or scale differences | Decimal scale, boundaries, constraints |
| `TIMESTAMPTZ` | Zone/offset conversions differ | Accurate `Instant` round-trip, session timezone |
| `TIMESTAMP` without zone | Can be mistaken for an instant | `LocalDateTime` semantics per contract |
| `JSONB` | Stored as raw text instead of canonicalized JSON | Queries, types, field access, null semantics |
| `TEXT`/`VARCHAR` | Length and collation differences | Truncation/errors, Unicode round-trip |
| `BOOLEAN` | Numeric/string coercion differences | SQL mapping and defaults |
| `ENUM` | Mapping modes differ | Invalid values and enum migrations |
| `BYTEA`/LOB | Blob/streaming behavior differs | Binary round-trips, size limits |
| Generated columns | DB-handled expressions/defaults | Values post-SQL/commit and reload |

### 5.1. Timestamp with Time Zone Does Not Store the Timezone Name

In PostgreSQL, `TIMESTAMPTZ` represents a point in time, without preserving zone names like `Asia/Ho_Chi_Minh`. Display formatting depends on the session timezone. Tests must decide whether the contract preserves an **instant** or the **user's chosen timezone** in a dedicated column.

Example assertion focused on the instant:

```java
OffsetDateTime expected =
    OffsetDateTime.parse("2026-12-12T10:00:00+07:00");

OffsetDateTime actual = repository.loadTimestamp(orderId);

assertThat(actual.toInstant())
    .isEqualTo(expected.toInstant());
```

This assumes the repository method returns the proper type, mapping, and precision. If the database rounds/truncates sub-second digits, align assertions to schema precision rather than asserting unguaranteed nanoseconds.

### 5.2. `BigDecimal` and Currency

Never use `double` for money when decimal precision is contracted. Tests with PostgreSQL `NUMERIC(14,2)` should check:

- Zero and boundary amounts.
- Scale/rounding policy when inputs supply more than two decimal places.
- Negative values rejected by constraints.
- Totals not overflowing column precision.
- JSON serialization and `BigDecimal` conversions remaining accurate.

If H2 rounds differently due to a mismatched schema, tests can either fail falsely or miss real bugs. Running the real PostgreSQL migrations eliminates that drift.

## 6. Migrations Are Part of the System Under Test

Tests configured with Hibernate `ddl-auto=create-drop` run against ORM-generated tables. That is easy to run yet **never proves Flyway/Liquibase migrations apply cleanly** on deployment.

Distinguish:

- **ORM metadata:** entities, mappings, converters, associations.
- **Migrations:** deployed schema versions, indexes, constraints, triggers, extensions, seed data.
- **Database runtime:** SQL dialect, permissions, collations, extensions, timezones, isolation.
- **Application config:** datasource, dialect, transaction manager, schema namespace.

Real PostgreSQL integration tests should run against schemas built by the **exact same migration path** used by the real application.

```mermaid
flowchart LR
    A["Testcontainers target PostgreSQL version"] --> B["Flyway/Liquibase migrations"]
    B --> C["Versioned database schema"]
    D["Hibernate mapping"] --> E["Validate against schema"]
    C --> E
    E --> F["Repository / native SQL"]
    F --> G["Test constraints, queries, commits"]
```

### 6.1. Illustrative Configuration

```yaml
# application-it.yml: illustrative Spring Boot properties
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
```

With this strategy, migrations build the schema and the ORM validates metadata alignment appropriately. Still, `ddl-auto: validate` **does not replace** functional tests of indexes, triggers, or constraints, nor does it catch every SQL behavioral difference.

Never maintain an "H2-only DDL" set and claim PostgreSQL migrations were verified. Test real migrations on the target engine before release.

### 6.2. Extensions and Extension Privileges

PostgreSQL may use `pgcrypto`, `citext`, `uuid-ossp`, or other extensions. If migrations require elevated privileges and test containers run as a superuser unlike production roles, tests can pass while production deploys fail on permissions.

Deployment fidelity may require additional role/permission checks or staging verification rather than assuming a default privileged container matches production security.

## 7. Different Constraints Shift When Errors Surface

Data rules requiring protection against concurrency or multi-process writes belong in **database constraints**:

- `PRIMARY KEY` and `UNIQUE`.
- `NOT NULL`.
- `FOREIGN KEY`.
- `CHECK`.
- Conditional or expression unique indexes.
- Supported deferred constraints.

### 7.1. Example: Per-Tenant Uniqueness

```sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_ref TEXT NOT NULL,
    amount NUMERIC(14,2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT uq_tenant_external
        UNIQUE (tenant_id, external_ref)
);
```

Tests must assert **same tenant + same externalRef** is rejected, while **different tenant + same externalRef** succeeds per contract. Mocked repositories checking only `existsByExternalRef()` prior to `save` never reproduce two-request races.

### 7.2. Never Guess `NULL` Behavior in Unique Constraints

In PostgreSQL, standard unique constraints permit multiple `NULL`s in the same column because `NULL` values are considered distinct by default. Newer PostgreSQL versions offer `NULLS NOT DISTINCT` when nulls must collide; availability and behavior depend on version and schema.

If business treats `NULL` as a unique value, write matching DDL. Never extrapolate from H2/SQLite, whose versions and rules differ.

### 7.3. Checked at Flush or at Commit?

```sql
CREATE TABLE reservation_refs (
    id UUID PRIMARY KEY,
    external_ref TEXT NOT NULL,
    CONSTRAINT uq_reservation_external
        UNIQUE (external_ref)
        DEFERRABLE INITIALLY DEFERRED
);
```

With deferred constraints like this, two rows sharing `external_ref` can `INSERT`/flush inside a transaction and fail only at **COMMIT**.

| Observation Point | What It Proves | Limitations |
|---|---|---|
| `save(entity)` | Entity entered persistence workflow | SQL/constraints might not have run yet |
| `flush()` | Pending SQL was emitted | Deferred constraints may not be checked yet |
| Query inside same tx | Row visible within that transaction | Does not prove commit |
| `commit` succeeds | Transaction completed per DB semantics | Async consumers not guaranteed finished |
| Read from new transaction | Committed state is observable | Does not verify external side effects by default |

Because `@DataJpaTest` rolls back after each method, tests that only flush miss commit-time errors. Write dedicated tests for deferred constraints and real service commits.

## 8. Transaction Isolation: Different Databases, Different Conclusions

Under concurrent traffic, correctness depends on transaction isolation. An in-memory database may run a single connection in tests, hiding races that appear on PostgreSQL under a multi-connection pool.

Phenomena to know:

| Phenomenon | Description | Business Impact |
|---|---|---|
| Dirty read | Reading uncommitted data from another transaction | Acting on data that later rolls back |
| Non-repeatable read | Reading a row twice yields different values after another commit | Requires understanding snapshot/isolation |
| Phantom read | Re-running a predicate query returns added/removed rows | Affects counts and range checks |
| Lost update | Two read-modify-write flows overwrite each other | Corrupted stock, balances, counters |
| Write skew | Two transactions pass local checks yet jointly violate an invariant | Multi-row/multi-aggregate rules break |
| Serialization failure | DB aborts transaction due to conflict requiring retry | Needs retry policies at transaction boundaries |

### 8.1. PostgreSQL `READ COMMITTED` and `REPEATABLE READ`

In PostgreSQL:

- `READ COMMITTED` is the common default; each statement reads committed data as of a snapshot taken for that statement, while still seeing its own transaction's uncommitted writes.
- `REPEATABLE READ` uses a transaction-wide snapshot; results differ from `READ COMMITTED`, and certain conflicts cause the DB to abort the transaction.
- `SERIALIZABLE` enforces serializable execution semantics per engine rules, aborting conflicting transactions with serialization errors that callers must retry.
- PostgreSQL treats `READ UNCOMMITTED` virtually identically to `READ COMMITTED`; never use it expecting dirty reads.

These phenomena do not automatically manifest in single-transaction tests; proving either a bug or a guarantee requires **two independent transactions/connections** with deliberate synchronization points.

### 8.2. The Single-Transaction Test Fallacy

Consider:

```java
@Test
@Transactional
void reserveStock() {
    var item = stockRepository.findById(sku).orElseThrow();
    item.setAvailable(item.getAvailable() - 1);
    entityManager.flush();

    assertThat(item.getAvailable()).isEqualTo(9);
}
```

This passes on H2 and PostgreSQL, yet **fails to test** two requests both reading `available = 10` and decrementing by one. With only one transaction, no race happens.

Separate test goals:

- Single-threaded: test mappings, validation, constraints, and flushing.
- Multi-transaction: test contention, locks/optimistic versions, and business invariants.
- Multi-process/worker: test queue/cache/DB isolation outside the JVM.

**Never equate switching to PostgreSQL with having tested concurrency.** The real engine is necessary, yet you must also create real contention schedules.

## 9. Locks, Deadlocks, and `SKIP LOCKED`

PostgreSQL provides row-level locking and concurrency primitives—for instance a job dispatcher:

```sql
SELECT id
FROM outbox_events
WHERE published_at IS NULL
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT 20;
```

Two workers claim unlocked jobs, skipping rows locked by the other worker. A fake `Map`-backed repository can test ordering/in-memory state yet proves nothing about locking semantics.

What to test on the real engine:

- Two workers never claim the same outbox row under orchestrated contention.
- Row locks actually hold until transaction end.
- Lock timeouts/deadlocks trigger appropriate retries or error handling.
- Row selection uses explicit `ORDER BY`, never physical storage order.
- `SKIP LOCKED` yields a point-in-time non-blocking view suited to work queues, not every business query.

### 9.1. Designing Coordinated Concurrency Tests

A solid concurrency test should:

1. Seed and commit fixtures before starting workers.
2. Open **two independent connections/transactions**, never sharing one `EntityManager` or test transaction.
3. Use `CountDownLatch`, `CyclicBarrier`, or controlled test hooks to align execution timing.
4. Execute the contending operations on a clear schedule.
5. Wait for completion with finite timeouts.
6. Query **committed final state** in a fresh transaction.
7. Assert invariants: no oversells, no double bookings, no duplicate job processing.
8. Clean up only test-owned records.

```mermaid
sequenceDiagram
    participant T as JUnit Test
    participant A as Transaction A
    participant B as Transaction B
    participant PG as PostgreSQL
    T->>PG: Seed & commit stock = 1
    par Two independent transactions
      A->>PG: Read/lock stock row
      B->>PG: Contend reading/locking row
    end
    A->>PG: Reserve / commit
    B->>PG: Reserve or reject/retry per contract
    T->>PG: SELECT committed final stock + reservations
    PG-->>T: Invariant holds, no oversell
```

Never use `Thread.sleep(100)` to "force concurrency": CI thread scheduling varies wildly. Asserting "Transaction B must still be blocked after 50 ms" is equally flaky; synchronize start gates, use bounded deadlines, and assert final outcomes.

### 9.2. Why Testcontainers Does Not Automatically Solve Races

Testcontainers gives you real PostgreSQL, yet:

- If tests run sequentially, no race occurs.
- If a service shares a single transaction, separate connections never contend.
- If the datasource pool has max size 1, contention silently serializes.
- If tests use disjoint IDs without a shared invariant, no conflict occurs.
- If assertions inspect only in-memory values, wrong committed state goes unseen.

Concurrency tests require both the **right environment** and the **right concurrent schedule**.

## 10. Ordering, Collations, and Case Sensitivity

Queries without `ORDER BY` **make no ordering guarantees**. On H2, small datasets often come back in insertion order, creating a false assumption:

```java
List<OrderEntity> result = repository.findAll();

assertThat(result.get(0).getExternalRef())
    .isEqualTo("first-created"); // Trap when query lacks ORDER BY
```

If the contract specifies "newest first", write it explicitly:

```sql
SELECT *
FROM purchase_orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC;
```

Add `id` as a tie-breaker when `created_at` values collide whenever stable ordering is required. Never depend on physical primary-key order in the database.

### 10.1. Unicode, Collations, and Case-Insensitive Search

Strings like `Nguyễn`, `nguyễn`, `NFC/NFD` forms, or accented characters compare and sort differently depending on collation, extensions, and queries. In-memory H2 does not prove:

- Indexes use matching PostgreSQL collations.
- Unique constraints block business-equivalent strings.
- `ILIKE`/`LOWER`/`citext` queries behave accurately on real data.
- Whether Unicode normalization occurs.
- Paginated sorting stays deterministic across multilingual text.

Define the **business contract** first: case-insensitive emails may need normalization or specialized types/indexes, while user names may need to preserve exact casing/accents. Never assume `lowercase` treats all Unicode equivalently.

## 11. Nulls, Empty Strings, Defaults, and Generated Values

A simple fake repository stores Java objects **verbatim**, whereas a real database enforces:

- `NOT NULL`, `DEFAULT`, and `CHECK`.
- Triggers populating/updating fields.
- Generated/computed column expressions.
- Identity/sequence/UUID generation.
- Distinctions between JSON `null`, SQL `NULL`, and JSONB `null` values.
- Truncation, rounding, or out-of-range errors.

SQL example:

```sql
CREATE TABLE audit_records (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    action TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

An unflushed entity may not reflect DB defaults depending on mappings and generation strategies. When testing generated values, flush/execute SQL and reload appropriately; when verifying committed state, complete the transaction and read from a new transaction.

### 11.1. `save` Does Not Promise Commit

In JPA/Hibernate, the persistence context maintains a first-level cache and dirty checking:

```text
entity.setStatus("PAID")   -> Java object mutated
repository.save(entity)   -> entity managed/merged
entityManager.flush()     -> required SQL emitted
transaction commit        -> transaction completes durably
new transaction SELECT    -> reads committed state
```

`findById` inside the same persistence context can return the managed object without issuing a new database `SELECT`. To test SQL round-trips inside a transaction, use `flush → clear → query`; to test durability and external visibility, commit and read independently.

This boundary is often overlooked when contrasting H2 with PostgreSQL: **a false-green test can stem from how assertions are written, not only from the simulated engine**.

## 12. Spring Boot Configuration Can Silently Replace the Datasource

In Spring Boot, `@DataJpaTest` is a persistence slice loading JPA entities, repositories, and related components. Depending on dependencies, versions, and settings, it can swap the datasource for an **embedded test database** if one is available.

Example:

```java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository orders;

    // Do not assume PostgreSQL is active solely because
    // default application.yml contains a PostgreSQL JDBC URL.
}
```

To **prevent** replacing your configured test datasource:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryPostgresIT {
    // Still requires a real PostgreSQL connection at test runtime.
}
```

`replace = NONE` **does not launch a container**. It merely disables test auto-configuration's datasource replacement; you must still provide the PostgreSQL instance, driver, credentials, migrations, and readiness.

### 12.1. Preflight Questions Before Trusting Results

- Which JDBC URL and driver are tests actually using?
- Did the PostgreSQL container actually start?
- Which config files and env vars apply under `@ActiveProfiles("it")`?
- Is embedded H2 sitting on the test classpath triggering silent replacement?
- Did real migrations run on that datasource?
- Does the Hibernate dialect match the target DB engine/version?
- Could another schema/`search_path` or duplicate table exist elsewhere?
- Are test assertions querying the **same database** the service writes to?

Asserting or logging connection metadata makes a great guardrail against "class named Postgres silently running H2".

## 13. Using Testcontainers to Run Target PostgreSQL

Illustrative Gradle Kotlin DSL for a Spring Boot/JUnit project with matching dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    // JDBC driver required in application/test runtime.
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Artifacts illustrating Testcontainers Java 1.x line.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Flyway/Liquibase per project migration config.
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Version note:** Testcontainers artifact/package names may vary across major releases; match modules/APIs to your real version. `PostgreSQLContainer` starts PostgreSQL, yet CI still requires a container runtime, pullable images, networking, and proper permissions.

### 13.1. JPA + PostgreSQL Integration Example

Suppose the app defines `OrderEntity`, `OrderRepository`, and a Flyway migration creating unique constraint `(tenant_id, external_ref)` plus `amount >= 0`. Test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class OrderRepositoryPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", db::getJdbcUrl);
        properties.add("spring.datasource.username", db::getUsername);
        properties.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Test
    void uniqueReferenceIsScopedToTenant() {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();

        orders.saveAndFlush(
            new OrderEntity(UUID.randomUUID(), tenantA, ref,
                new BigDecimal("25.00"))
        );
        orders.saveAndFlush(
            new OrderEntity(UUID.randomUUID(), tenantB, ref,
                new BigDecimal("25.00"))
        );

        // Two distinct tenants sharing the same ref is valid.
        assertThat(
            orders.countByExternalRef(ref)
        ).isEqualTo(2L);
    }

    @Test
    void duplicateReferenceInSameTenantFailsAtSqlBoundary() {
        UUID tenant = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();

        orders.saveAndFlush(
            new OrderEntity(UUID.randomUUID(), tenant, ref,
                new BigDecimal("25.00"))
        );

        assertThatThrownBy(() ->
            orders.saveAndFlush(
                new OrderEntity(UUID.randomUUID(), tenant, ref,
                    new BigDecimal("30.00"))
            )
        ).isInstanceOf(DataIntegrityViolationException.class);
    }
}
```

This is an **illustrative skeleton**, not a standalone program: it requires entity/repository definitions, migrations, drivers, compatible framework versions, and matching imports. `countByExternalRef` is an assumed repository method defined in the project.

### 13.2. What the Test Above Proves and Leaves Unproven

**Proven under proper configuration:**

- SQL was sent by Hibernate/JDBC to real PostgreSQL.
- Tenant-scoped unique constraint triggers at the SQL boundary.
- Identical refs across distinct tenants succeed per migration.
- Exceptions translate through the Spring persistence layer per real config.

**Unproven:**

- Service transactions committed; `@DataJpaTest` normally rolls back test-managed transactions.
- Concurrent requests racing on the same business key behave accurately.
- Outbox events emitted post-commit.
- Production matches exact timezone/collation/roles/topology.
- HTTP APIs bind JSON cleanly into entities.

After a unique/flush error, the transaction may be rollback-only or aborted. **Never keep querying the DB inside the failed transaction.** Use a new test method or fresh transaction to inspect consequences.

### 13.3. When to Use `@ServiceConnection`?

In Spring Boot versions supporting Testcontainers service connections with matching dependencies, annotating recognized containers with `@ServiceConnection` supplies connection details automatically. That offers an alternative to `@DynamicPropertySource` where supported.

Do not assume `@ServiceConnection` exists or behaves identically across every Boot version. Standardize on one datasource wiring mechanism, especially when projects configure both JDBC and R2DBC connections.

## 14. Testing PostgreSQL-Specific SQL with `JdbcTemplate`

To verify a JSONB query contract, `JdbcTemplate` lets you test SQL directly without forcing Hibernate to map every operator—proving syntax and execution on target PostgreSQL.

Assuming Section 4's migration created `purchase_orders`:

```java
@Test
void postgresJsonbQueryReturnsExpectedPriority() {
    UUID id = UUID.randomUUID();
    UUID tenant = UUID.randomUUID();
    String ref = "it-" + UUID.randomUUID();

    jdbc.update("""
        INSERT INTO purchase_orders (
            id, tenant_id, external_ref, attributes, total_amount
        )
        VALUES (?, ?, ?, CAST(? AS jsonb), ?)
        """,
        id, tenant, ref,
        "{\"priority\":\"high\",\"source\":\"mobile\"}",
        new BigDecimal("19.90")
    );

    String priority = jdbc.queryForObject("""
        SELECT attributes ->> 'priority'
        FROM purchase_orders
        WHERE id = ?
        """,
        String.class,
        id
    );

    assertThat(priority).isEqualTo("high");
}
```

This test requires an injected `JdbcTemplate` and matching migration/table. It tests JSONB syntax and values on real PostgreSQL without inventing an H2 dialect workaround.

When production code uses a concrete JSONB query, tests should invoke the real production repository/adapter rather than rewriting a similar SQL query inside the test. The snippet above merely demonstrates structuring SQL assertions.

### 14.1. Verifying `ON CONFLICT` in Idempotency Flows

PostgreSQL example:

```sql
INSERT INTO purchase_orders (
    id, tenant_id, external_ref, attributes, total_amount
)
VALUES (
    :id, :tenant_id, :external_ref,
    CAST(:attributes AS jsonb), :total_amount
)
ON CONFLICT (tenant_id, external_ref)
DO NOTHING;
```

A contract test can replay the same logical request twice and verify only one `(tenant_id, external_ref)` row exists. Yet proving concurrency-safe idempotency requires testing two independent transactions, since sequential runs never simulate races.

Never assume `DO NOTHING` automatically equals "return the previously created response ID"; applications must query the existing ID if contracted. Assertions must verify both database invariants and HTTP/service results.

## 15. Testing Real Commits, Not Just the Persistence Context

A simulated test can "write" to a fake `Map` and read it straight back, calling that persistence integration. Even on real PostgreSQL with JPA, tests can pass falsely when:

- `save` never flushed.
- `findById` returned a managed entity from the first-level cache.
- `@Transactional` tests saw uncommitted rows and rolled back at the end.
- `AFTER_COMMIT` listeners never fired because no commit happened.
- Deferred constraints only trigger at commit.

### 15.1. SQL Round-Trip Test

For mappings/queries:

```java
OrderEntity order = orders.save(newOrder());
entityManager.flush();
UUID id = order.getId();
entityManager.clear();

OrderEntity reloaded = orders.findById(id).orElseThrow();

assertThat(reloaded.getExternalRef())
    .isEqualTo(expectedRef);
```

This forces a DB round-trip inside the test transaction, yet **does not prove committed state**.

### 15.2. Service Transaction Commit Test

For committed behavior:

1. Test method opens **no** outer transaction if the service must commit itself.
2. Invoke the public `@Transactional` service method through a Spring-managed bean/proxy.
3. Wait for synchronous completion.
4. Read data back in a fresh transaction/connection.
5. Assert database invariants, then clean up by ownership.

Hypothetical example:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderCommitIT {

    @Autowired
    OrderService service;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void orderIsVisibleAfterServiceTransactionCompletes() {
        UUID tenant = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();

        UUID id = service.createOrder(tenant, ref);

        try {
            Long count = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM purchase_orders
                WHERE id = ? AND tenant_id = ? AND external_ref = ?
                """,
                Long.class, id, tenant, ref
            );

            assertThat(count).isEqualTo(1L);
        } finally {
            // Appropriate only when no child/FK tables must be
            // deleted first; tailor cleanup to your real schema.
            jdbc.update(
                "DELETE FROM purchase_orders WHERE id = ? AND tenant_id = ?",
                id, tenant
            );
        }
    }
}
```

This is a skeleton for a project with `OrderService.createOrder` and a configured real PostgreSQL datasource. Watch out for special transaction propagations, async paths, or Spring proxy self-invocation rather than guessing from annotations.

### 15.3. Why Both `@DataJpaTest` and `@SpringBootTest` Have Roles

- `@DataJpaTest`: checks mappings/repositories/SQL with relatively fast feedback, well suited to rolling-back transactions when verifying SQL boundaries.
- `@SpringBootTest`: checks service wiring and multi-layer transaction/application behavior; can incorporate MockMvc/API and PostgreSQL.
- Never replace every repository test with a full application context, and never use a rolling-back JPA slice to claim post-commit events fired.

## 16. Simulated Databases Often Mask Privilege and Connection Differences

Local H2 tests often open a single connection with no auth or networking. Production PostgreSQL involves:

- Separate roles/privileges for migrations vs. application runtime.
- Schema/`search_path` and table/sequence permissions.
- SSL/TLS and network policies.
- Connection pools with timeouts, max pool sizes, and session settings.
- Transaction isolation and read-only session modes.
- Connection state resets when returned to pools.
- Statement timeouts and lock timeouts.
- Extension and collation availability.

Even a default PostgreSQL container **does not replicate full production topology**, yet it verifies JDBC drivers, SQL dialects, and engine semantics far better than H2.

When verifying permissions or network setups, test against an environment modeling matching roles/TLS/topology or run deployment smoke checks. Never infer from "passes in a PostgreSQL container" that replication, failover, or proxies were tested.

## 17. From Database to Outbox and Messaging

Applications often write an order and an outbox row in the **same transaction** for a publisher to emit events later. Here the gap between fakes and real databases grows wide:

```mermaid
sequenceDiagram
    participant T as Integration Test
    participant S as OrderService
    participant DB as PostgreSQL
    participant P as Outbox Publisher
    participant MQ as Broker
    participant C as Consumer
    T->>S: createOrder(request)
    S->>DB: BEGIN
    S->>DB: INSERT order
    S->>DB: INSERT outbox
    S->>DB: COMMIT
    DB-->>S: Commit OK
    S-->>T: orderId
    P->>DB: Read committed outbox
    P->>MQ: Publish event
    MQ->>C: Deliver
    C->>C: Process side effect
```

A fake repository can test instantiating two objects, yet it cannot prove **atomicity** across order + outbox writes. Nor will a rolling-back JPA test fire `AFTER_COMMIT` listeners.

Verification matrix:

| Goal | Test Needed |
|---|---|
| Were order/outbox objects built before persist? | Unit test may suffice |
| Do order and outbox rows commit atomically? | Real PostgreSQL, real transactions |
| Does rollback happen if outbox insert fails? | Real PostgreSQL, verify zero committed rows |
| Does publisher read unpublished outbox rows? | Real DB and matching worker/publisher |
| Did broker receive the event? | Real broker or matching contract test client |
| Is consumer idempotent on duplicate events? | Broker + downstream state + distinct IDs |

When testing brokers, generate unique event/correlation IDs per invocation, await final state with bounded timeouts (e.g. Awaitility), and never use fixed sleeps. Do not boot Kafka for every JPA mapping test; keep each test tier focused on its boundary.

## 18. Fixtures Must Reflect Real Constraints and Avoid Collisions

A fake repository tends to hold an idealized dataset. Production faces multiple tenants, Unicode, nulls, historical data, duplicate logical requests, concurrent updates, and diverse timezones.

### 18.1. Minimal Fixture Contract

Example:

```text
testRunId         = CI run identifier
workerId          = shard/worker if applicable
testInvocationId  = fresh UUID per test invocation
tenantId          = dedicated UUID when tenant isolation applies
externalRef       = it-<testInvocationId>
idempotencyKey    = idem-<testInvocationId>
eventId           = unique UUID per logical event
```

Rules:

- Reuse the same idempotency key when intentionally testing **request retries**, and generate distinct keys across distinct logical requests.
- Reuse the same event ID when intentionally testing **duplicate delivery**, and isolate IDs across tests/workers.
- Seed rows via SQL/fixture helpers with clear ownership; never rely on pre-existing records.
- Never assert row ordering when queries omit `ORDER BY`.
- When testing concurrency, create deliberate contention on the shared key rather than isolated IDs.
- Scope cleanup by tenant/ref/ID or isolate databases/containers.
- Never `TRUNCATE` whole tables on datasources shared across workers.

### 18.2. Test Transactions and Cleanup

Automatic rollback is convenient for repository tests, yet it never covers:

- Independent committed service transactions.
- HTTP requests handled on separate server threads.
- Outbox/broker/Redis side effects.
- `REQUIRES_NEW` or async tasks.
- Database/schema changes outside the test transaction.

When tests commit rows, use `try/finally` or lifecycle cleanup hooks and fail/warn clearly if cleanup breaks. Because hard CI cancellations skip in-test cleanup, pair tests with job/container-level teardown or TTLs for long-lived resources.

### 18.3. Order-Independent Test Execution

High-quality tests must pass:

- Standalone.
- Inside the full suite.
- After another test touched the database.
- Repeatedly.
- In parallel across workers.
- In CI without any developer's local data.

If a test "only passes when run first", fix the fixture, cleanup, context cache, or container lifecycle rather than turning off parallelism.

## 19. CI with PostgreSQL Testcontainers: Fidelity and Limits

An integration test pipeline should ensure:

| Requirement | Why It Matters |
|---|---|
| Deliberately pinned PostgreSQL image/version | Prevents sudden DDL/behavior shifts |
| Available Docker/container runtime | Lets Testcontainers launch real servers |
| Compatible JDBC driver and ORM versions | Ensures accurate SQL, type mapping, and exception translation |
| Source migrations applied | Aligns test schema to deployed schema |
| Matching DB locale/timezone/extensions where relevant | Avoids collation/time discrepancies |
| Dynamic networking / mapped ports | Prevents port clashes across workers |
| Adequate CPU/RAM/disk | Prevents startup timeouts and OOMs |
| Per-test / per-worker isolation | Prevents cross-test reads or deletes |
| Logs, test reports, and container diagnostics | Enables root-cause triage on CI failures |
| Aligned container and Spring context cache lifecycles | Prevents cached datasources targeting stopped containers |

### 19.1. Container Lifecycle vs. Spring TestContext Cache Bug

A `static @Container` managed by Testcontainers' JUnit extension lives for **one test class**, whereas Spring TestContext caches application contexts across multiple compatible classes. When the cached context holds a datasource pointing at a stopped container, later classes fail in suites even though they pass standalone.

Pick one strategy:

- Match container and context lifecycles per class.
- Manage suite-wide containers explicitly so context caching remains safe.
- Refresh contexts when datasources genuinely change, without abusing `@DirtiesContext` due to startup cost.
- Reset/isolate fixtures when multiple tests share one database container.

`@DirtiesContext` evicts the context from cache—it **does not** delete committed DB rows or broker messages.

### 19.2. Not Every Test Needs to Boot PostgreSQL

Layered strategy:

| CI Tier | Database | Target |
|---|---|---|
| Fast unit | Mock/fake repository | Domain rules, boundary values |
| ORM slice | PostgreSQL Testcontainers for critical mappings/queries | SQL, constraints, schemas |
| API integration | Spring Boot + PostgreSQL | Controller → service → DB/commit |
| Concurrency suite | Multi-transaction PostgreSQL | Locks, isolation, idempotency |
| Outbox/messaging | PostgreSQL + broker | Atomicity, publish/consume |
| Deployment smoke | Deployed environment | Credentials, networking, migrations/permissions |

Aim for **risk-calibrated fidelity**, rather than making every test equally heavy.

## 20. Anti-Patterns Causing False Positives

| Anti-Pattern | Why It Is Wrong | Improvement |
|---|---|---|
| "Runs on H2 so PostgreSQL is safe" | Engines and dialects differ | Add real PostgreSQL tests |
| Treating H2 `MODE=PostgreSQL` as PostgreSQL | Limited compatibility layer only | Test schemas/queries/constraints on target engine |
| Mocking `repository.save` and claiming persistence works | Zero SQL or transactions | Use real repository and DB |
| Using `ddl-auto=create-drop` instead of migrations | Test schema diverges from deploy | Run real Flyway/Liquibase |
| `@DataJpaTest` silently picks embedded DB | Tests wrong engine | Set `replace = NONE` and dynamic datasource |
| Asserting entity getters after `save` | Checks only managed RAM object | Flush + clear/query; commit where needed |
| Running everything inside one rolling-back tx | Misses commit and `AFTER_COMMIT` | Separate service transactions and committed-state checks |
| Single-threaded test claiming concurrency safety | No race occurs | Two real transactions/connections with synchronization |
| Using `Thread.sleep` to induce contention | Timing depends on CI load | Barriers/latches and final invariant assertions |
| Query without `ORDER BY` asserting order | DB guarantees no order | Explicit sort and tie-breaker |
| Assuming identical collation/Unicode across DBs | Locales/engines differ | Test against target configuration |
| Sharing one `test-order` key across workers | Unique conflicts and colliding cleanup | Per-invocation UUIDs/namespaces |
| `TRUNCATE` on a shared database | Wipes other workers' rows | Owner-scoped cleanup or isolated DBs |
| Checking exceptions at `save` for commit-time rules | Wrong boundary | Flush/commit at matching phase |
| Storing JSON text in H2 to "fake" PostgreSQL JSONB | Misses operators/indexes/semantics | Real PostgreSQL JSONB tests |
| Booting Testcontainers while service hits another DB | False sense of fidelity | Assert connection metadata/URL/profile |
| Pinning image yet skipping extensions/permissions/tz | Container diverges from production | Add targeted tests for relevant settings |
| Skipping Postgres tests due to missing Docker in CI | Drops real risk coverage | Provision proper runners and fail loudly on missing infra |

## 21. Hands-On Exercise: Catching Bugs Where H2 Is Green and PostgreSQL Is Red

**Context:** Checkout service runs PostgreSQL in production. Existing repository tests run on H2; CI stays green, yet deployment fails writing orders with JSONB metadata, two workers process identical idempotency keys, and deferred constraints trigger at commit.

### 21.1. Exercise Requirements

Design three test groups, each answering a distinct question.

**Group A — Fast Business Rules**

- Use fake repositories or database-free service tests.
- Check `quantity > 0`, non-negative amounts, valid state transitions.
- Do not claim Group A verifies SQL, migrations, or locking.

**Group B — Persistence Contract on PostgreSQL**

- Start PostgreSQL Testcontainers matching target version.
- Execute real migrations.
- Verify UUID/`NUMERIC`/`TIMESTAMPTZ`/JSONB round-trips.
- Verify unique key `(tenant_id, external_ref)` and `CHECK(amount >= 0)`.
- Verify native JSONB queries and `ORDER BY` with tie-breakers.
- Verify invalid writes fail at flush or commit per schema rules.

**Group C — Multi-Transaction and API Integration**

- Invoke services/APIs through Spring context with real transactions.
- Race two independent transactions on the same idempotency key.
- Wait for both to finish and query committed final state.
- Verify only one valid order exists per contract and errors/responses align.
- If outbox is involved, verify order/outbox atomicity first, then broker/consumer in a separate test.
- Clean up by test invocation ID without touching other groups' rows.

### 21.2. Acceptance Matrix

| Code | Scenario | Required Evidence |
|---|---|---|
| P01 | `UUID` mapping | UUID round-trip on PostgreSQL |
| P02 | `NUMERIC(14,2)` | Accurate precision/scale and boundaries |
| P03 | `TIMESTAMPTZ` | Instant preserved across read/write |
| P04 | JSONB containment | Real native query returns matching rows |
| P05 | Per-tenant uniqueness | Same-tenant duplicate fails; cross-tenant succeeds |
| P06 | Check amount | Negative amount rejected by DB |
| P07 | Deferred constraint | Fails at commit even if flush succeeds |
| P08 | Migrations | Schema/version/extensions align |
| P09 | Sorted pagination | Stable `ORDER BY` and tie-breaker |
| P10 | Two transactions | Invariants hold under contention |
| P11 | API → DB | HTTP response and committed row agree |
| P12 | Rollback | No leftover order/outbox rows from failed tx |
| P13 | Retry same key | No duplicate logical order created |
| P14 | Concurrent CI workers | Non-colliding fixtures, owner-scoped cleanup |
| P15 | Error mapping | Constraint conflict returns contracted business error code |
| P16 | DB engine guard | Test verifies connection is actually target PostgreSQL |

### 21.3. Self-Assessment

1. Why does H2 `MODE=PostgreSQL` not count as PostgreSQL?
2. If JPA entity tests pass on H2, which migration/SQL aspects remain unproven?
3. Why must unique keys be backed by database constraints instead of `existsBy...()` before `save`?
4. Does `@AutoConfigureTestDatabase(replace = NONE)` launch a container by itself?
5. If `saveAndFlush` succeeds while a deferred constraint fails at commit, how must test assertion boundaries change?
6. Why can `@Transactional` on a test method hide service commit bugs?
7. To test `SKIP LOCKED`, what transactions/connections must two workers use?
8. Why can `ORDER BY created_at DESC` be unstable when timestamps collide?
9. Does PostgreSQL `TIMESTAMPTZ` retain the user's original timezone name?
10. Why can changing physical naming strategies break migrations even when JSON DTOs stay identical?
11. Does PostgreSQL Testcontainers automatically verify deployment networking, TLS, and permissions?
12. Under parallel suite runs, how do you guarantee cleanup never impacts another worker?
13. When is a mocked repository test still worth keeping, and how should it be named?
14. Does a passing API → DB test that never publishes events prove messaging works?

## 22. Checklist Before Trusting a Persistence Integration Test

- [ ] Target database and engine-dependent behaviors are explicitly identified.
- [ ] Tests distinguish mocks/fakes, in-memory DBs, compatibility modes, and the target engine.
- [ ] Never uses an H2 test to claim PostgreSQL dialect parity.
- [ ] Critical queries and constraints are tested on the target PostgreSQL version.
- [ ] JDBC/R2DBC drivers, ORM dialects, and Spring profiles actually point to the target datasource.
- [ ] `@DataJpaTest` does not silently fall back to an embedded database.
- [ ] Real migrations run; schemas are not generated solely by test ORM settings.
- [ ] Indexes, triggers, extensions, and permissions are verified where business risks require.
- [ ] `UUID`, `NUMERIC`, timestamps, Unicode, and JSONB round-trip accurately.
- [ ] Constraints are checked at the right flush or commit boundary.
- [ ] Assertions do not merely read managed objects inside the persistence context.
- [ ] Tests proving committed state read from an independent transaction/connection.
- [ ] Concurrency tests use at least two real transactions with synchronized contention.
- [ ] Queries define `ORDER BY` and tie-breakers whenever ordering is contracted.
- [ ] Collations, case sensitivity, and normalization follow data policies.
- [ ] Fixtures use per-invocation IDs and per-tenant/worker isolation where needed.
- [ ] Cleanup touches only test-owned rows; never truncates shared DB tables.
- [ ] Spring context cache and Testcontainers lifecycles stay compatible.
- [ ] Outbox/broker tests distinguish commit, publish ack, and consumer side effects.
- [ ] CI runners have suitable container runtimes, images, and compute resources.
- [ ] Failure logs capture SQLState, transaction boundaries, migrations, JDBC URL, and correlation IDs without secrets.
- [ ] Fast unit tests and DB integration tests are tiered for optimal feedback speed.
- [ ] Test names and coverage claims accurately describe what actually executed.

## Conclusion

**Simulated databases are valuable when the goal is fast feedback or verifying engine-independent rules**, yet they cannot replace evidence of target SQL dialects, data types, migrations, constraints, transaction isolation, locking, and committed state. In particular, a green H2 test—even with compatibility mode enabled—never suffices to conclude a service works properly on PostgreSQL.

A reliable strategy combines tiers: mocks/fakes for business rules, JPA/JDBC tests with **PostgreSQL Testcontainers and real migrations** for persistence contracts, and service/API plus concurrent-transaction tests where risk demands. Guarding the right boundaries with post-SQL/post-commit assertions, owned fixtures, safe cleanup, and compatible CI infrastructure lets teams catch real integration bugs instead of gaining false comfort from false-green tests.
