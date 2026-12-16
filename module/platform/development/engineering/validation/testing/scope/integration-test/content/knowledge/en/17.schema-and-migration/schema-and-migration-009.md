# Re-Establishing a Clean Database for Each Scenario Group

## 1. Why Define "Clean" Before Writing Integration Tests?

An integration test may pass when executed alone yet fail across the full suite because data from an earlier test remains behind. For example:

1. Test A creates an order with `requestId = R`, inserting rows into `orders` and `outbox`.
2. Test B wants to verify that re-submitting `R` returns `409 Conflict`.
3. Test C wants to test "a customer's first order" yet reads the leftover row from A.
4. Under parallel execution, a Kafka consumer still processing events from A writes a projection **after** B just cleaned the database.
5. Pipeline reruns on another machine cannot reproduce failures because migration state, sequences, timezones, or DB schemas differ from the first run.

At that point, asking "Should we use `@Transactional` to roll back?" is far too narrow. You must define **the level of cleanliness required**: fresh database instance, fresh schema, fresh data, fresh transaction state, or an integration environment including a fresh broker/consumer.

In the **Schema and Migration** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we study designing integration tests for real interactions across **APIs, services, databases, messaging, and external dependencies**, using **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to get trustworthy CI results.

This lesson focuses on an essential operational skill: **re-establishing a clean database at the right level for each scenario group**, neither booting a brand-new database for every assertion nor letting tests share state uncontrollably.

### Learning Objectives

After this lesson, learners can:

- Distinguish *fresh database*, *fresh schema*, *clean data*, and *test transaction rollback*.
- Group tests by state-dependency risks across schema, transactions, messaging, and concurrency.
- Align Testcontainers lifecycles properly with Spring TestContext caching.
- Apply real migrations via Flyway/Liquibase and verify the resulting schema state.
- Build independent fixtures, clean up data safely, and preserve required domain conditions.
- Write JUnit/Spring Boot integration tests over real HTTP against PostgreSQL Testcontainers.
- Recognize the limits of `@Transactional`, `@Sql`, `TRUNCATE`, and shared containers.
- Protect CI suites from false greens, test-order dependencies, dead containers, data leaks, and asynchronous writers.

## 2. Four Levels of "Clean" Are Not Synonymous

The phrase "clean database" is overloaded across distinct states:

| Level | How Created | What It Guarantees | What It Does Not Guarantee |
|---|---|---|---|
| **Fresh database instance** | New PostgreSQL Testcontainers instance with fresh data directory | Zero schemas/rows from earlier tests on that instance | Whether migrations match production; whether Kafka, caches, or external APIs are clean |
| **Fresh database/schema** | Dedicated database or schema inside a shared PostgreSQL instance | Object and data namespaces can be isolated | Roles/extensions/global objects, wrong `search_path`, broker resources |
| **Reset data** | `TRUNCATE`, `DELETE`, fixture rebuild on existing schema | Target tables return to desired preconditions | DDL, constraints, indexes, migration history, all sequences, caches/consumers |
| **JUnit transaction rollback** | Test-managed `@Transactional` rolls back on test completion | Changes inside **that exact transaction** roll back | HTTP server threads, Kafka consumers, `REQUIRES_NEW`, DB sequences, external side effects |

**Identical schema structure does not imply identical state.** A freshly migrated V8 schema differs from a V7 schema even when both contain zero business rows. Conversely, a database truncated clean of rows while retaining migration history, extensions, and sequences may be entirely sufficient for CRUD tests.

### "Clean" Is an Input Contract

A test can declare its preconditions explicitly:

```text
schemaVersion = V008
customers       = {customerA}
inventory       = {skuA: available=2}
purchase_order  = empty
order_item      = empty
outbox_event    = empty
consumerGroup   = unique for run
cache           = empty for scenario
clock           = fixed or explicitly observed
```

That represents a state **clean enough for the scenario**, not necessarily zero rows in every table. Deleting reference data required for application startup can actually make tests less representative of reality.

## 3. Deciding Based on the Verification Boundary

No single isolation choice is optimal for every test. Ask:

1. **Does the test verify schema/migrations or behavior on a stable schema?**
2. **Do multiple tests share the same database configuration and migrations?**
3. **Are there writes outside JUnit's transaction?** E.g., HTTP `RANDOM_PORT` or Kafka listeners.
4. **Do DDL, sequences, locks, session variables, or advisory locks need isolation?**
5. **Can any background writer keep running after assertions?**
6. **Do tests run in parallel?** If so, do they share namespaces, schemas, topics, or consumer groups?
7. **What final outcomes must be observed?** Committed rows, processed events, constraint failures, connection counts, or transaction ordering?

Decision flowchart:

```mermaid
flowchart TD
    A["Identify Given/When/Then\nand potentially affected state"] --> B{"Testing DDL/migrations,\nupgrades, or destructive SQL?"}
    B -- "Yes" --> C["Dedicated database/container\nseed baseline and migrate"]
    B -- "No" --> D{"Async writers,\nconcurrency, or external state?"}
    D -- "Yes" --> E["Isolated namespace/schema/group\n+ controlled lifecycle/cleanup"]
    D -- "No" --> F{"Purely sync CRUD,\nstable schema?"}
    F -- "Yes" --> G["Shared migrated DB in group\n+ reset data before each test"]
    F -- "No" --> H["Consider dedicated container/schema"]
    C --> I["Verify migrations, fixtures,\ncommits, and outcomes independently"]
    E --> I
    G --> I
    H --> I
```

Principle: **the smallest level of isolation that still proves the contract and eliminates cross-test interference**. Trying to shave container startup time by blindly sharing state usually costs more debugging flaky tests than it saves.

## 4. Grouping Scenarios to Re-Establish the Right Cleanliness

A suite plan can partition tests by risk:

| Scenario Group | Objective | Recommended Cleanliness | Notes |
|---|---|---|---|
| **Repository/JPA queries** | Mappings, constraints, joins, real queries | Migrated schema, per-test data reset; transaction rollback where valid | With `@DataJpaTest`, verify it truly points to PostgreSQL |
| **Service + transactions** | Commit/rollback, multi-repository atomicity | Migrated DB, committed fixtures; query post-transaction | Never substitute test rollback for service rollback |
| **HTTP → DB** | Controller/service/repository/commit over socket | Dedicated container per group/class, controlled data reset | HTTP server runs transactions on another thread |
| **Idempotency/dedup** | Resending requests/events, unique key handling | Clean DB + unique IDs per scenario, keeping state **within** the scenario chain | Do not reset between two steps of the same scenario |
| **Kafka/outbox/projections** | Async publish/consume and eventually consistent DB state | Isolated DB + topic/group/consumer scope | Resetting DB before consumers stop is not clean |
| **Concurrency/isolation** | Locks, races, lost updates, transaction visibility | Dedicated DB/schema per group, independent connections/transactions | Never wrap the whole test in `@Transactional` |
| **Migration from empty** | V1…Vn build the new schema properly | Unmigrated PostgreSQL database, real migrations | Never use `ddl-auto=create` masking missing migrations |
| **Upgrade migration** | Vn-1 data preserved/transformed to Vn | Dedicated database at prior version with legacy fixtures | Cannot be replaced by "migrating an empty DB" |
| **Destructive DDL/cleanup** | `DROP`, `ALTER`, cleanup strategies, permissions | Dedicated instance/database, never a shared schema | Avoid wiping other tests' data |
| **Multi-tenant** | Tenant isolation, `search_path`, schema-per-tenant | Dedicated schema/namespace per tenant + connection config verification | DB-level roles/extensions may still be shared |

This is **strategic grouping**, not a mandate to spawn one container per table row. Two groups sharing identical schemas and migrations without leaking state can safely share a DB with resets. For tests altering DDL, separate boundaries make everything much simpler.

### A Group Can Contain Multiple Test Methods

A class `OrderHttpPersistenceIT` can boot **one fresh PostgreSQL container for the class**, then reset rows before each `@Test`. This is the *fresh database per group + fresh data per case* strategy.

Distinguish clearly:

- **One fresh database per group**: schemas and data are never inherited from other groups.
- **Resetting data before each method**: deletes controlled rows while retaining schema, migrations, and global state.
- **One fresh database per method**: stronger, yet incurs higher startup/migration cost and is usually unnecessary for simple CRUD.

## 5. Migrations Are Part of Given, Not Decoration

When integration tests run on real PostgreSQL, schemas must come from **the exact migration mechanism used in production** when verifying real compatibility: e.g., Flyway or Liquibase.

Fresh DB setup flow:

```mermaid
sequenceDiagram
    participant J as JUnit
    participant T as Testcontainers
    participant P as PostgreSQL
    participant F as Flyway/Liquibase
    participant A as Spring Boot
    J->>T: Start fresh PostgreSQL
    T->>P: Start empty database
    P-->>T: Ready for connections
    J->>A: Start ApplicationContext
    A->>F: Run migrations
    F->>P: Apply V1...Vn
    F-->>A: Migration successful
    A-->>J: Context ready
    J->>P: Verify schema/version
    J->>P: Seed committed fixture
    J->>A: Run scenario
    J->>P: Assert outcome/cleanup
```

### 5.1. "PostgreSQL Ready" Is Not Enough

Testcontainers ensures container/process readiness per wait strategy, yet **does not automatically** ensure Flyway migrations succeeded or fixtures are seeded. A test requires:

- Right DB engine and credentials.
- Migrations finished during Spring startup or explicit setup.
- Target DDL, constraints, indexes, and defaults present.
- Scenario fixtures committed before servers/consumers read them.
- External dependencies like Kafka listeners ready when in scope.

### 5.2. Use Real Migrations, Not Alternate Simulated DDL

Suppose a project has:

```text
db/migration/
    V001__create_inventory.sql
    V002__create_purchase_order.sql
    V003__create_outbox.sql
    V004__add_unique_request_id.sql
```

This list is an **illustrative structure**, not implying those files were created or read in the workspace. If `V004` adds a unique constraint yet tests use `spring.jpa.hibernate.ddl-auto=create`, test schemas can diverge from production; idempotency tests then deliver weak evidence.

Reference configuration with Spring Boot/Flyway:

```yaml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
```

This YAML snippet is a **documentation configuration example**, not metadata fields to add to lesson YAML files. Hibernate `validate` verifies part of schema mappings and **does not replace** Flyway migration/validation. When schemas contain triggers/functions/partial indexes, verify those objects with DB assertions if part of the contract.

### 5.3. Flyway History Is Supporting Evidence

Flyway normally stores metadata in `flyway_schema_history`. Post-startup, verify required versions applied with no failed migrations. However, matching version rows **do not prove** triggers, permissions, or constraints work. Tests must verify the SQL invariants the business actually relies upon.

`Flyway.validate()` checks consistency of applied migrations against current migration files; `migrate()` executes unapplied migrations. Never mistake `validate()` for building the schema on an empty database.

## 6. Two Data Reset Styles and Their Limitations

### 6.1. Owner-Scoped `DELETE`

For tests creating rows by `requestId`:

```sql
DELETE FROM outbox_event
WHERE request_id = :requestId;

DELETE FROM purchase_order
WHERE request_id = :requestId;
```

This SQL is illustrative; `:requestId` bind syntax depends on query APIs like `NamedParameterJdbcTemplate`. Plain `JdbcTemplate` uses positional `?` placeholders.

Advantages:

- Cleans only test-owned data.
- Fits partially shared databases when keys are partitioned and no cross-group side effects exist.
- Does not reset sequences unexpectedly.

Disadvantages:

- Must know FK relationships and delete in exact order.
- Data outside business keys (audits/logs/projections) can linger.
- Consumers might recreate rows **after** cleanup.

### 6.2. `TRUNCATE` on a Strictly Dedicated Test Database

PostgreSQL example:

```sql
TRUNCATE TABLE
    outbox_event,
    purchase_order,
    inventory
RESTART IDENTITY CASCADE;
```

Advantages:

- Typically fast across large row counts.
- Clears target tables and resets identity sequences owned by those tables.
- Suits test groups with **their own database/schema**, sharing no data across independent tests.

Important warnings:

- `CASCADE` can truncate **FK-dependent tables** outside the explicit list; use only when certain the database is dedicated to the test.
- `TRUNCATE` does not fire row-level `ON DELETE` triggers like `DELETE`; tests checking deletion hooks must not treat TRUNCATE as business behavior.
- `RESTART IDENTITY` resets only table-owned sequences; custom sequences, caches, and external state remain untouched.
- PostgreSQL `TRUNCATE` has specific transaction/locking semantics; do not place it inside a rolled-back JUnit transaction before other tests expect a reset.
- In parallel runs on a shared DB, TRUNCATE can wipe other tests' rows and cause lock contention; **separate-schema/container isolation** is far better.

**Never run `DROP SCHEMA public CASCADE` or `Flyway.clean()` on a datasource not verified as a disposable test database.** Destructive schema operations need strict guardrails and limited permissions—never run them in CI targeting shared/production DBs.

### 6.3. Resetting Rows Does Not Fix a Broken Schema

If a migration missed `UNIQUE(request_id)`, running TRUNCATE will not make the constraint appear. If a test executed `ALTER TABLE` without restoring it, empty data still leaves a modified schema. For DDL mutations or migration tests, **spin up a fresh schema/database and rerun migrations**.

## 7. Matching Testcontainers Lifecycles to Spring TestContext

### 7.1. Fresh Container per Class/Group

Common Testcontainers JUnit extension pattern:

```java
@Testcontainers
class OrdersIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");
}
```

A static `@Container` typically has a **per-test-class** lifecycle. This works well for a class representing a test group, provided the Spring context starts after the container starts and closes/is not reused with a datasource pointing to a stopped container.

**Major trap:** Spring TestContext can cache `ApplicationContext` across classes sharing equivalent configuration. If the cache retains a datasource pointing to a stopped container, a subsequent class hits connection refused even though it passes standalone.

Two intentional strategies:

- **Explicit class scope**: use per-class containers and force context closure when the class finishes if needed (`@DirtiesContext(classMode = AFTER_CLASS)`), accepting startup cost.
- **Explicit suite scope**: keep one container alive across a group sharing one context and reset data/schemas independently; engineer container lifecycle carefully to avoid cross-class leaks.

Never mix both blindly without understanding the actual lifecycle.

### 7.2. `@DynamicPropertySource` Wires the Right Database

```java
@DynamicPropertySource
static void datasource(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Spring receives fresh URL/credentials from the container in the test context. Never hardcode Docker host port `5432` for JDBC clients running on the host; Testcontainers maps ports dynamically.

When using Spring Boot versions supporting `@ServiceConnection` with matching dependencies, service connection metadata can replace manual properties in many cases. Pick **one consistent mechanism** and verify active configuration rather than assuming every service or Spring Boot version auto-wires identically.

### 7.3. Avoid Careless Reusable Containers in CI

Testcontainers reusable containers are an **opt-in** optimization with environmental constraints, not a reliable default for isolation. If containers persist across builds, databases can retain historical schemas/rows, breaking the meaning of "fresh database."

When CI needs fresh DBs, use fresh containers/scopes or an explicit disposable database/schema provisioning strategy. Always ensure clear ownership for stopping/destroying resources at job end.

## 8. Sample Schema for an Integration Test Group

Suppose the application accepts `POST /api/orders`, checks inventory, writes `purchase_order` and one `outbox_event` row in the same DB transaction. This is an **illustrative** schema explaining test fixtures and resets, not pre-existing DDL in the module.

```sql
CREATE TABLE inventory (
    sku VARCHAR(64) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE purchase_order (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(64) NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    request_id UUID NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload TEXT NOT NULL
);

CREATE INDEX ix_outbox_request ON outbox_event(request_id);
```

Assumed business contract:

- Sufficient SKU stock → HTTP 201, one order and one outbox row committed.
- Insufficient SKU stock → HTTP 409, zero orders/outbox rows created.
- Duplicate `requestId` handled per app idempotency policy (e.g., 409 or returning prior order).
- Kafka relay is **intentionally disabled** in the group **testing only HTTP + DB/outbox**, or coordinated via dedicated test fixtures. Disabling the relay must never be taken as proof Kafka works.

This group needs **a migrated schema** and data rebuilt before each method; it does not necessarily need a fresh container per method.

## 9. Complete Example: Fresh PostgreSQL per Class, Data Reset per Method

The snippet below illustrates Spring Boot 3.x, JUnit Jupiter, Testcontainers PostgreSQL, Spring JDBC, and `TestRestTemplate`. It assumes the application exposes `POST /api/orders`, migrations create section 8's tables, and profile `it-db` tests HTTP/DB without a background outbox relay silently consuming rows. Actual DTOs/endpoints must match the project.

```java
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("it-db")
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    @BeforeEach
    void resetDedicatedDatabase() {
        // ONLY on a disposable DB dedicated to this class.
        // Migrations/schema already ran during Spring context startup.
        jdbc.execute("""
            TRUNCATE TABLE
                outbox_event,
                purchase_order,
                inventory
            RESTART IDENTITY CASCADE
            """);
    }

    @Test
    void sufficientStock_createsOrderAndOutbox() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-" + requestId;

        // GIVEN: fixture committed before server receives HTTP.
        jdbc.update(
            "INSERT INTO inventory(sku, available_qty) VALUES (?, ?)",
            sku, 5
        );

        // WHEN: over real HTTP server.
        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders",
                new CreateOrderRequest(requestId, sku, 2),
                OrderResponse.class
            );

        // THEN: response and committed persistence.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().requestId())
            .isEqualTo(requestId);

        assertThat(countOrders(requestId)).isEqualTo(1L);
        assertThat(countOutbox(requestId)).isEqualTo(1L);
    }

    @Test
    void insufficientStock_doesNotLeavePartialRows() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-" + requestId;

        jdbc.update(
            "INSERT INTO inventory(sku, available_qty) VALUES (?, ?)",
            sku, 1
        );

        ResponseEntity<String> response =
            http.postForEntity(
                "/api/orders",
                new CreateOrderRequest(requestId, sku, 3),
                String.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CONFLICT);
        assertThat(countOrders(requestId)).isZero();
        assertThat(countOutbox(requestId)).isZero();
    }

    private Long countOrders(UUID requestId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_order WHERE request_id = ?",
            Long.class, requestId
        );
    }

    private Long countOutbox(UUID requestId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_event WHERE request_id = ?",
            Long.class, requestId
        );
    }

    record CreateOrderRequest(
        UUID requestId, String sku, int quantity
    ) {}

    record OrderResponse(Long id, UUID requestId) {}
}
```

### 9.1. Explaining Proof Scope Accurately

- A static `PostgreSQLContainer` starts for the class: **fresh database per group/class**, not per method.
- `@DynamicPropertySource` binds Spring's datasource to that container.
- Migrations run at startup per app config, without Hibernate auto-generating schemas in place of real migrations.
- `@BeforeEach` resets **data** and owned sequences on the dedicated database; the schema remains intact.
- JUnit tests carry no `@Transactional`: `jdbc.update` fixtures are already committed when the HTTP server reads on another thread.
- The positive case checks **HTTP response, order, and outbox row**.
- The negative case verifies **zero partial commits** after business rejection.
- `@DirtiesContext(AFTER_CLASS)` prevents reusing a cached Spring context bound to the class's stopped container after the class completes.

**Do not conclude** the test emitted a Kafka event: the sample profile intentionally decoupled the relay from this group. The messaging group requires a Kafka broker, consumer, and dedicated assertions.

### 9.2. Imports and Applicability Constraints

The Java code above is a test structure template; `@Profile` would only be imported if a separate profile config example existed and can be omitted here since it isn't used directly. Profile `it-db` must genuinely exist in the project to control startup/relays; `@ActiveProfiles` **does not automatically disable Kafka** unless conditional app configuration is wired.

If a project runs test methods within the same class **in parallel**, `@BeforeEach` `TRUNCATE` can wipe another concurrently running method's data. Configure non-parallel execution within the group or give each method its own schema/container; resetting shared data before each method is safe only when executions never overlap.

### 9.3. Why Not Also Add `@AfterEach` TRUNCATE?

Resetting before each method establishes clean preconditions even if the prior method failed. The dedicated container is destroyed when the class ends. If immediate post-test cleanup is wanted to protect sensitive data or prevent interference from external threads, clean up in `@AfterEach` after **capturing evidence**. Still, if a live consumer or async job can re-insert rows post-cleanup, stop/await the writer rather than adding more TRUNCATE calls.

## 10. `@Sql` for Declaring Fixtures/Resets in Spring TestContext

In many projects, SQL fixtures live in test scripts (managed by the project team, not files generated in this lesson). `@Sql` declares SQL before/after methods explicitly.

```java
@SpringBootTest
@Sql(
    scripts = "/it/reset.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
class RepositoryScenarioIT {
    // @Test ...
}
```

Script paths, imports, and beans in this example must actually exist when implemented. `ISOLATED` requires Spring to have a suitable transaction manager and runs the SQL script in its own committed transaction per supported semantics. Useful when setup must commit before an HTTP server reads it while avoiding JUnit test rollback.

### 10.1. `@Sql` Does Not Replace Isolation Design

- A reset script still breaks other tests if two classes share a database in parallel.
- It does not reset Kafka offsets, in-memory caches, background jobs, or external provider state.
- With multiple datasources/transaction managers, explicitly specify the target datasource and transaction manager for scripts.
- `@Sql` executes only when Spring TestContext participates in test lifecycle; if discovery skips a test, scripts do not run.

### 10.2. Caution Combining `@Transactional` with `@Sql`

With a test-managed transaction, default-mode SQL scripts can run inside the test's transaction. While fixtures remain uncommitted, an HTTP server cannot see those rows. Choose `ISOLATED` setup or drop the test-managed transaction depending on actual goals. Never assume an annotation forces JDBC commits in every setup.

### 10.3. Fixtures Can Use Builders Instead of SQL

For complex scenarios, use a fixture builder:

```java
class OrderFixture {

    static UUID newRequestId() {
        return UUID.randomUUID();
    }

    static void stock(
        JdbcTemplate jdbc, String sku, int available
    ) {
        jdbc.update(
            "INSERT INTO inventory(sku, available_qty) VALUES (?, ?)",
            sku, available
        );
    }
}
```

Builders must establish **deterministic, readable** initial state without calling production code to compute expected outcomes and repeat the same bugs. When using random seeds/Faker, log the seed and generated values to reproduce CI failures.

## 11. JUnit Rollback Is Not Universal Isolation

### 11.1. When Rollback Works

With `@DataJpaTest` or Spring TestContext tests carrying `@Transactional`, DB writes participating in **the test-managed transaction on the same thread and transaction manager** can roll back after the method:

```java
@DataJpaTest
class OrderRepositoryIT {

    @Autowired OrderRepository repository;

    @Test
    void saveAndFindInsideOneTestTransaction() {
        // @DataJpaTest usually provides a test-managed transaction.
        // Suitable for testing JPA mappings/queries.
    }
}
```

This works well when the scope is solely repository behavior within that transaction.

### 11.2. When JUnit Rollback Is Insufficient

- `@SpringBootTest(RANDOM_PORT)`: the server processes HTTP on **a different thread**, and server transactions never roll back with JUnit.
- Kafka/RabbitMQ listeners: have separate threads/transactions.
- `@Transactional(propagation = REQUIRES_NEW)`: independent transactions can commit before outer rollback.
- PostgreSQL sequences: `nextval` does not roll back like table rows.
- External HTTP calls: DB rollback cannot undo side effects already persisted by external services.
- Async `@Async`, schedulers, or outbox relays: may keep writing **after** the test ends.
- Spring caches/second-level ORM caches: may still hold stale objects after DB rows vanish.

**Rule:** when a test must prove **post-commit** state, let the use case's transaction genuinely commit and then query the DB. Never use test rollback as proof that the product rolls back cleanly.

## 12. Re-Establishing a Clean Database for Idempotency Groups

Idempotency tests have a defining trait: state must persist **between two actions within the same scenario**.

Example:

```text
Given:
  database has no order with requestId=R
  inventory[SKU] available=5

When:
  POST /orders {requestId:R, quantity:2}
  POST /orders {requestId:R, quantity:2}  (retry)

Then:
  only one business order committed
  inventory state matches contract (not decremented twice)
  business outbox/event not emitted twice outside policy
  retry response obeys idempotency contract
```

Resetting the database **between** the two POST calls destroys the retry/idempotency test. Sequence:

- Reset before `@Test`.
- Seed Given.
- Execute the entire Act sequence within the same method/scenario.
- Assert after-state.
- Reset before the next test or destroy container.

To test race conditions with two concurrent requests sharing `requestId`, use concurrent clients, independent transactions, and deterministic synchronization barriers rather than `Thread.sleep` hoping a race occurs. For concurrency tests, prefer dedicated databases/schemas so random IDs and concurrent workers do not interfere.

## 13. Messaging and Consumers: An Empty Database Does Not Mean a Clean Scenario

When a group involves Kafka:

```mermaid
sequenceDiagram
    participant J as JUnit
    participant D as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    J->>D: TRUNCATE projection/outbox
    Note over K,C: Consumer is still active with old events
    K->>C: Deliver old OrderCreated
    C->>D: INSERT projection from previous test
    J->>D: Assert DB is empty
    D-->>J: Row unexpectedly exists
```

This is not "TRUNCATE flaking intermittently." It is **an asynchronous writer recreating state post-reset**.

### Strategy for Messaging Groups

1. Provision unique topic/group IDs per test run or isolate the Kafka broker container.
2. Configure explicit offset policies rather than relying on stale consumer groups.
3. Wait for listener readiness and partition assignment as needed; an open broker port does not prove listeners are ready.
4. Seed **committed** DB fixtures before producers/consumers need to read them.
5. Publish events carrying unique `eventId`/`requestId`.
6. Use Awaitility/StepVerifier to await the exact projection matching the event ID.
7. At cleanup, stop or drain writers, handle remaining backlog, then reset DB/broker state per policy.

### Do Not Use DB Rollback to Prove Kafka Rollback

A local DB transaction cannot delete messages already accepted by a broker. With a transactional outbox architecture, a proper rollback makes both **business rows and outbox rows** vanish from the DB; separate tests prove post-commit relay publishing and consumer idempotency.

A persistence-only group may intentionally disable the relay in its test profile. An end-to-end messaging group must **enable and test the real relay**. Never conflate conclusions across those two groups.

## 14. Fresh-Install Migration Tests and Upgrade Tests Need Separate Databases

### 14.1. Fresh-Install Migration Test

Goals:

- Boot an empty database **with zero migration history**.
- Execute all product V1…Vn scripts.
- Verify schemas, constraints, indexes, and required functions/triggers.
- Verify several business inserts/updates work against the new schema.

Use a fresh container/database for this group. Never use Hibernate-generated schemas when evaluating migration quality.

### 14.2. Upgrade Migration Test

This is a fundamentally different scenario:

1. Create a dedicated database.
2. Bring the schema cleanly up to **the prior version**.
3. Seed representative historical data, including nullable fields, old-version-valid duplicates, and legacy enum values where relevant.
4. Run new migrations up to target version.
5. Assert existing data remains intact or transformed properly.
6. Assert constraints/backfills/indexes and verify the new app version reads the data.
7. Destroy the test database.

You cannot use a completely empty database running V1…Vn to prove a backfill from Vn-1 works. A migration can pass on an empty DB yet fail when adding `NOT NULL` to a column holding historical nulls.

### 14.3. Negative Migration Tests Also Need Strict Isolation

For example, a migration adding `UNIQUE(email)` when legacy data contains duplicates. To verify the migration **fails for the right reason** or test a repair strategy, use a dedicated database because mid-migration partial state or failures can pollute subsequent runs.

Never edit checksums of migrations applied in other environments just to pass tests. Flyway baseline/repair strategies belong solely to intentional release operations.

## 15. Multi-Tenant and Schema-per-Test: Strengths and Limits

To reduce PostgreSQL container count, one instance can host separate schemas per group/test:

```sql
CREATE SCHEMA it_orders_42;
-- Apply migrations to that schema.
-- Use connections configured with matching currentSchema/search_path.
```

However, schema-per-test demands more than just naming a new schema:

- Flyway `schemas`/default schema and history metadata must point to the right namespace.
- JDBC URL `currentSchema` or `search_path` must be right across the entire connection pool.
- Hibernate `default_schema` or unqualified SQL names must stay aligned.
- R2DBC, background jobs, and direct JDBC test probes must target the exact same tenant/schema.
- Extensions, roles, databases, and certain global objects are not isolated by schemas alone.
- Connection pools reuse session state; safely reset `search_path`/session variables.
- Cleanup `DROP SCHEMA ... CASCADE` may run only on disposable test-owned schemas.

### Example Pitfall

The app writes into `tenant_a.purchase_order`, while a default JDBC probe reads `public.purchase_order`. The test observes 0 rows and concludes "rollback succeeded," while the row actually sits in the other schema.

Before critical assertions, verify **connection target, database/schema, and `search_path`** for both application and probe. Use unique business keys and explicit schema targeting in multi-tenant tests.

### When to Choose a Dedicated Container?

When tests inspect roles/permissions, database-level settings, extension installs, destructive DDL, or migrations with global effects, a fresh schema is insufficient. A dedicated container/database is safer and easier to reason about.

## 16. Parallel Execution: When Does Reset Turn into a Race Condition?

Suppose two test methods share one PostgreSQL database with `@BeforeEach TRUNCATE`:

```text
Test A: TRUNCATE -> seed A -> call HTTP A
Test B:          TRUNCATE -> seed B -> call HTTP B
Test A: HTTP A reads missing fixture -> 404
```

This is a test isolation bug, not a product bug returning 404.

### Three Clear Options

**A. Run sequentially within a database/group.** Suitable when truncating before each method. Configure JUnit same-thread execution per class/group or run non-parallel CI tasks.

**B. Give each test its own schema/database.** Suitable when parallelism plus clean data/DDL isolation is required. Configure per-test datasources/migrations accurately.

**C. Use distinct key/tenant namespaces without DB-wide TRUNCATE.** Suitable when tests touch independent rows with zero global state; clean up by key. Still guard uniqueness, sequences, background consumers, and cross-test queries.

JUnit resource locks serialize tests sharing resources inside a single JUnit process, yet **cannot** block external CI jobs or out-of-process producers. Across multiple processes/runners, real database/schema/namespace isolation is required.

### Never Use `Thread.sleep` to Clean Up Races

Sleeping provides zero synchronization guarantees. To await async writer shutdown, use lifecycle APIs and observe real state; to test concurrency, use barriers/latches/transaction coordination within bounded timeouts.

## 17. "Clean" Tests Should Also Assert State Before Act

One way to catch incomplete resets is asserting preconditions before sending requests:

```java
@BeforeEach
void resetAndVerify() {
    jdbc.execute("""
        TRUNCATE TABLE
            outbox_event, purchase_order, inventory
        RESTART IDENTITY CASCADE
        """);

    Long orders = jdbc.queryForObject(
        "SELECT COUNT(*) FROM purchase_order", Long.class
    );
    Long events = jdbc.queryForObject(
        "SELECT COUNT(*) FROM outbox_event", Long.class
    );

    assertThat(orders).isZero();
    assertThat(events).isZero();
}
```

This assumes a dedicated database with zero background writers; if a consumer can insert right after the check, "empty at verification time" **does not** guarantee empty at Act time. Precondition assertions must be paired with **zero uncontrolled writers**.

### Distinguishing Two Failure Types

- **Setup/fixture failure:** migration failed, reset skipped, seed uncommitted, or connection pointed to the wrong DB.
- **Product integration failure:** preconditions were ready, yet the request/service violated the contract.

Identifying the failing stage keeps teams from rewriting business logic when the true cause was dirty test state.

## 18. Checklist for a Reproduction Bundle When CI Fails

On failure, capture enough detail to reproduce (with sensitive data scrubbed):

| Category | Details to Capture |
|---|---|
| Test identity | Class/method, build ID, commit SHA, test profile |
| Isolation plan | Fresh container/schema vs. row reset, scenario group |
| DB environment | PostgreSQL image/tag (and digest if available), logical DB name, migration version |
| Migration state | Target version, applied migrations, relevant schema constraints |
| Pre-Act fixture | Key rows/keys/relations, counts, relevant seeds/clock |
| Trigger/action | HTTP request or Kafka event, order, retries/concurrency |
| Transaction boundary | Fixture committed? Which server/service/listener transaction ran? |
| Expected/actual | HTTP status, row counts/state, outbox/projection/event outcome |
| Async state | Broker topic/group/offset policy, listener readiness, pending work |
| Failure stage | Startup/migration/fixture/Act/assertion/cleanup |
| Cleanup outcome | Safely cleaned or resources requiring destruction |

Never log JDBC passwords, bearer tokens, PII, or uncontrolled database dumps. A short reproduction recipe listing schema version and exact fixtures beats a massive log dump missing preconditions.

## 19. Strategies to Optimize CI Runtime Without Sacrificing Isolation

Measure costs individually:

- PostgreSQL container startup time.
- Spring context load time.
- Migration execution time.
- Fixture seed/reset time.
- HTTP/service/DB assertion runtime.
- Async/consumer outcome wait time.

Optimize in order:

1. **Measure** step costs instead of guessing why CI is slow.
2. Group tests sharing schemas/migrations/beans into one context/container when resets are safe.
3. Use concise fixture builders or focused SQL seeds rather than inserting thousands of irrelevant rows.
4. Use repository slices for pure query/mapping checks, reserving full contexts for API/transaction/broker boundaries.
5. Parallelize independent groups only when **each group has its own DB/schema/topic**.
6. Keep dedicated containers for upgrade migrations and destructive DDL even though slower.
7. Monitor JUnit XML test counts/required cases to confirm IT suites actually ran.

A suite that is "fast" because Gradle/Maven skipped all `*IT` classes is worthless. Separate integration test tasks explicitly and fail builds when required suites execute zero tests.

## 20. Common Mistakes and Fixes

### Mistake 1 — "Having `@Transactional` Makes the DB Clean"

False for HTTP server threads, Kafka consumers, `REQUIRES_NEW`, sequences, and external state. **Fix:** manage real transaction boundaries, committed fixtures, and boundary-accurate cleanup.

### Mistake 2 — "`TRUNCATE` Before Tests Means a Fresh Schema"

TRUNCATE resets rows and owned identities in listed tables only; it does not rerun migrations. **Fix:** use fresh schemas/containers for DDL/migration tests.

### Mistake 3 — "Container Started Means Migrations Are Ready"

An open port does not mean Flyway finished or seeds committed. **Fix:** wait for application context/migration completion, verify schema and fixtures.

### Mistake 4 — "Every Method Can Run in Parallel Because It Uses Unique UUIDs"

UUIDs prevent business-key collisions yet do not prevent TRUNCATE races, global locks, shared sequence/consumer contention, or background jobs. **Fix:** serialize execution or isolate DBs/schemas.

### Mistake 5 — "Running Migrations from Empty Proves Upgrade Safety"

Misses legacy data violating new constraints on existing rows. **Fix:** maintain upgrade tests building old schemas + legacy rows prior to migrating.

### Mistake 6 — "`@Sql` Automatically Commits Every Fixture"

Default mode joins test-managed transactions; HTTP servers cannot see uncommitted rows. **Fix:** choose proper setup transaction modes and verify the target datasource.

### Mistake 7 — "Deleting Only `purchase_order` Is Enough"

Outbox, projections, audits, caches, and message queues can retain state; FKs or delayed consumers cause interference. **Fix:** inventory all stateful dependencies and clean up by ownership.

### Mistake 8 — "Switching to H2 for Speed Still Tests PostgreSQL Migrations"

SQL dialects, constraints, indexes, triggers, and transaction semantics diverge. **Fix:** use PostgreSQL Testcontainers for tests verifying PostgreSQL behavior.

### Mistake 9 — "Creating Per-Tenant Schemas Is Absolute Isolation"

Connection pools, global objects, and `search_path` can still leak. **Fix:** verify app/probes use exact schemas and switch to dedicated DBs/containers when needed.

### Mistake 10 — "Failing Cleanup Should Auto-Wipe Production Databases"

Extremely dangerous if a datasource is misconfigured. **Fix:** restrict test runners to test-only credentials/databases, verify URLs, limit permissions, and never run destructive SQL out of scope.

### Mistake 11 — "Passing Alone Proves Tests Are Deterministic"

Flakiness often surfaces only under reordered or parallel runs. **Fix:** run suites in varied orders on disposable DBs, watching pending async work, transactions, and context caches.

### Mistake 12 — "Resets Can Forget Identity Sequences"

Tests asserting generated IDs start at 1 or increment consecutively fail when rollbacks/concurrency consume sequence values. **Fix:** avoid asserting absolute generated IDs unless required by contract; key assertions on `requestId` and uniqueness.

## 21. Practical Exercise: Partitioning a Suite Across Three Isolation Levels

**Context:** a Spring Boot service manages orders, PostgreSQL, outbox, and Kafka consumers. Scenarios:

- A: repository finds orders by customer with pagination.
- B: HTTP creates an order and persists to DB.
- C: HTTP rejects an order exceeding stock without persisting rows.
- D: two requests with the same idempotency key never create two orders.
- E: Kafka consumer updates projections from `OrderCreated`.
- F: migration adds `NOT NULL` to `status` when DB contains legacy nulls.
- G: two concurrent transactions update the same inventory row.

### Task 1 — Choose Cleanliness Levels

| Group | Suggested Choice | Why |
|---|---|---|
| A | Repository slice + migrated PostgreSQL, controlled data reset/rollback | Primarily checks queries/mappings, no web server needed |
| B, C | One container per class/group + pre-method data reset | Shared schema/beans; real HTTP server transactions |
| D | Clean DB before scenario, **no reset between requests** | Retry/idempotency state must span the entire sequence |
| E | Dedicated DB + Kafka topic/group or container pair | Async consumer can recreate rows after reset |
| F | Dedicated DB seeded with old migration version + legacy rows | Fresh-install migrations do not test backfills |
| G | Dedicated DB/schema, independent connections and controlled synchronization | Needs real races/isolation without outside writers |

### Task 2 — Write Precondition/Postcondition Assertions

For groups B/C:

```text
BEFORE EACH:
  SELECT COUNT(*) purchase_order = 0
  SELECT COUNT(*) outbox_event   = 0
  INSERT inventory(SKU, available_qty=1 or 5)
  fixture COMMITTED

SCENARIO C:
  POST quantity=3 when available=1
  EXPECT HTTP 409
  EXPECT purchase_order COUNT(requestId)=0
  EXPECT outbox_event COUNT(requestId)=0
```

Explain why a single JUnit `@Transactional` cannot both seed and auto-roll back when HTTP requests run on a separate server thread.

### Task 3 — Diagnose a Migration Test

A test migrating from empty DB to V8 passes. Deploying V8 onto a database holding V7 data fails adding `NOT NULL status` because `status IS NULL` rows still exist.

Design a migration-upgrade test group using V7 fixtures with nulls, following backfill → constraint → verify ordering, plus permitted rollback/repair policies. Never manually edit migration history on a database holding real data.

### Task 4 — Diagnose a Flaky Kafka Test

After `TRUNCATE projection`, a listener processes an old message and re-inserts a row. The test creates a fresh `requestId` yet the projection query sees the old row.

Propose how to isolate topics/groups, await listener readiness, filter assertions by event ID, and stop/coordinate async work prior to resets. Distinguish fixture bugs from consumer idempotency bugs.

### Completion Criteria

- Each group states explicitly which **database instance/schema/data reset** applies.
- Migrations come from product sources and run appropriately for fresh vs. upgrade cases.
- Fixtures and HTTP/Kafka states respect real transaction boundaries.
- Zero cleanup/destructive SQL targets shared/production DBs.
- Assertions check real resources without cross-test state leaks.
- Tests run cleanly standalone, by group, and on CI with clear execution reports.

## 22. Pre-Merge Review Checklist

- [ ] Is "clean" clearly defined as fresh container, fresh DB/schema, data reset, or transaction rollback?
- [ ] Are scenario groups partitioned by schema, HTTP, transaction, messaging, concurrency, and migration risks?
- [ ] Do tests requiring PostgreSQL behavior use PostgreSQL Testcontainers rather than falling back silently to H2?
- [ ] Do real migrations run before fixtures, with schemas/critical constraints verified?
- [ ] Are fresh-install and legacy-upgrade tests separated where needed?
- [ ] Is Hibernate schema auto-creation disabled so untested migrations aren't masked?
- [ ] When using TRUNCATE/CASCADE/RESTART IDENTITY, is the datasource strictly a scoped disposable DB?
- [ ] Are DB-wide resets avoided mid-way through multi-step idempotency/retry scenarios?
- [ ] Do parallel tests avoid uncontrolled shared TRUNCATEs or shared global schemas?
- [ ] Do `@DynamicPropertySource`/`@ServiceConnection` target the right container and datasource?
- [ ] Is Spring TestContext caching prevented from reusing connection URLs of stopped containers?
- [ ] Are JUnit test-managed `@Transactional` annotations prevented from hiding fixtures from HTTP/servers/consumers?
- [ ] Do `@Sql` setups use the right transaction mode and datasource?
- [ ] Are background consumers/relays/schedulers stopped, awaited, or isolated before resets?
- [ ] Are Kafka topics, groups, keys, and offset policies treated as part of state?
- [ ] Do fixtures carry unique IDs, pre-Act commits, and reproducibility?
- [ ] Are rows/outbox/projections asserted by business key or event ID rather than test order?
- [ ] Does cleanup delete the right tables/relations without destroying failure evidence?
- [ ] Are required integration tests discovered and executed by the build tool rather than skipped?
- [ ] Do CI reports distinguish migration/setup failures from product integration assertion failures?
- [ ] Are all destructive actions guarded to run exclusively on authorized test resources?

## 23. Self-Check Questions

**1. Are a fresh PostgreSQL container and a fresh schema inside a shared container identical?** No. A fresh schema still shares instance-level objects, roles, extensions, and certain settings with other schemas.

**2. Does `TRUNCATE` revert a schema to its initial version?** No. It clears rows in specified tables without undoing applied DDL or rerunning migrations.

**3. Does `@Transactional` on JUnit guarantee rows committed by an HTTP server roll back?** No. The server normally handles requests on a different thread and transaction.

**4. Why reset before each scenario rather than between steps of an idempotency scenario?** Retries must observe state left by the first request; resetting mid-scenario destroys the idempotency test precondition.

**5. Is `TRUNCATE ... CASCADE` safe on a shared database?** Not by default. It can wipe dependent tables beyond intended scope and collide with other tests.

**6. Why are fresh-install migration tests insufficient to protect upgrade migrations?** Legacy data can violate new constraints/backfills that empty databases never expose.

**7. Does `@Sql` automatically guarantee fixtures commit before HTTP requests?** No. Behavior depends on transaction mode, test transactions, and datasource; explicitly configure committed setup.

**8. Does a ready container mean the app finished migrating?** No. Container readiness and application schema readiness are two separate steps.

**9. If a consumer can insert a projection after cleanup, is the DB clean?** Not yet. Control writer/event/offset state rather than merely deleting current rows.

**10. Why might class A pass alone yet fail after class B?** Shared state, cached context holding a stopped container URL, leaked fixtures, stale Kafka events, or execution-order dependencies.

**11. Is using a unique `requestId` UUID enough isolation for parallel tests?** Not if both tests TRUNCATE tables, share session/global state, or share async consumers.

**12. Why shouldn't tests assert generated IDs start at 1 after every test?** Sequence values can be consumed by rollbacks or concurrent transactions; contracts normally only require uniqueness and accurate rows.

**13. When is `@DirtiesContext(AFTER_CLASS)` useful?** When preventing a cached Spring context from reusing a stopped per-class container's datasource, while accepting context rebuild cost.

**14. When does a group need its own dedicated database/container?** When altering schemas, testing upgrade/destructive DDL migrations, testing concurrency with global state, or handling async dependencies unsuited for row cleanup.

**15. What is the ultimate goal of re-establishing a clean database?** Ensuring each run begins from **declared preconditions**, independent of other tests, so assertions reflect true system integration behavior.

**Conclusion:** Re-establishing a clean database per scenario group is a decision about **state boundaries and evidence trustworthiness**. For CRUD/repositories on a stable schema, use migrated PostgreSQL with controlled data resets. For HTTP, transactions, concurrency, and messaging, account for threads, transactions, and consumers outside JUnit. For upgrade migrations or destructive DDL, use dedicated disposable databases with realistic historical data. Combining Testcontainers, Spring TestContext, real migrations, owned fixtures, and CI verification ensures your integration suite catches real product defects rather than chasing leftover state from prior runs.
