# Initializing the Database with Migrations Instead of Assuming an Existing Schema

> **Chapter:** Schema and Migration  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. The practical lessons cover Spring TestContext, JUnit, Testcontainers, fixtures, transactions, and data isolation to build a reliable test suite on CI.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **the schema is part of the integration contract** between the application and the database, not an implicit precondition of a developer's local machine.
2. Distinguish **migrations that create structure** from **fixtures that create test data**, as well as migrations from ORM auto-DDL table generation mechanisms.
3. Use Flyway or Liquibase to run migrations on a **freshly started PostgreSQL instance via Testcontainers** before testing APIs/repositories.
4. Verify that migrations have been applied, the actual schema/constraints are correct, and transactions behave as expected.
5. Identify schema drift, missing migrations, out-of-order migrations, checksum mismatches, incompatible legacy data, and CI failures caused by shared environments.
6. Design a reproducible integration test: **clean database → migration → fixture → API action → assertion → cleanup**.

## 1. The Problem: "My Machine Already Has the Tables"

Suppose `Order API` executes the following chain:

```text
POST /orders
    -> OrderController
    -> OrderService
    -> OrderRepository
    -> PostgreSQL: orders, outbox_events
```

The application runs fine on machine A because the developer previously created the `orders` table manually. However, on CI with a fresh PostgreSQL container, the test may fail:

```text
org.postgresql.util.PSQLException:
ERROR: relation "orders" does not exist
```

Or conversely, the test **still passes on machine A** thanks to a column/constraint added manually that is missing from the migration; when deployed to another environment, the application fails even from the exact same source code commit.

This is **schema drift**: the actual database structure does not match the structure defined by the repositories and migrations in the source code. It occurs when:

- A database is reused across multiple test runs without verifying its initial state.
- A developer runs manual SQL to alter tables without capturing the change in a migration.
- Hibernate automatically creates/updates tables on the local machine, masking a missing migration bug.
- CI provides a database that already contains the schema from a previous build.
- Two application and database versions drift out of sync during a rollout.
- A migration succeeds on an empty database but fails when upgrading from legacy data.

**Core principle:** In integration tests, the database must be brought to the defined structural state using **version-controlled migrations**. Tests should never require the runner to prepare the schema manually.

## 2. Distinguishing Three Layers of Responsibility

| Component | Function | Examples | Who Should Own It? |
| --- | --- | --- | --- |
| **Migration** | Create/alter schema and required reference data by version | `CREATE TABLE`, `ALTER TABLE`, `CREATE INDEX`, data backfill | Application's versioned migrations |
| **Test fixture/seed** | Create input data for a specific scenario | SKU with stock of 3, test customer, existing order | JUnit setup, test `@Sql`, factory/fixture helper |
| **Assertion/cleanup** | Verify results and clean up test-owned data | Count orders, check unique constraint, delete by `requestId` | Integration test |

Do not use fixtures to silently create all tables if the goal is to test **application migrations**. If test setup runs `CREATE TABLE orders (...)` directly, the test can pass even when the real migration is missing or broken.

Conversely, migrations should not contain arbitrary test-specific values such as `test-order-123` or the Kafka consumer state of a single test case. Those belong in fixtures and must be isolated.

### DDL, DML, and Change History

- **DDL** (*Data Definition Language*): `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, `CREATE INDEX`.
- **DML** (*Data Manipulation Language*): `INSERT`, `UPDATE`, `DELETE`. Migrations may contain DML to transform valid production data, whereas fixture DML for testing is a separate responsibility.
- **Migration history**: version info, execution status, checksum, or metadata that identifies which scripts have been applied.

Schemas must be version-controlled so the same code commit can produce **the same logical structure** across independent databases; technical platform differences must still be accounted for.

## 3. Why Is a Real Database Engine Needed?

A SQL-related integration test does not merely check whether a repository calls `save`. It also verifies:

- The actual table/column names queried by the ORM/JDBC.
- Data types such as PostgreSQL `uuid`, `jsonb`, `timestamptz`.
- Unique constraints, foreign keys, check constraints, and indexes.
- Transaction commit/rollback, isolation, locking, and concurrent conflicts.
- Whether migration SQL is accepted by the target engine.

Therefore, if production uses PostgreSQL, **PostgreSQL Testcontainers** usually provides much stronger evidence than substituting an in-memory database with a different dialect. In-memory databases remain useful for other tests, but they may accept data types or statements that PostgreSQL rejects, and vice versa.

Testcontainers **starts a fresh database**, whereas Flyway/Liquibase **creates the schema**. These are two complementary responsibilities, not mutually exclusive alternatives.

```mermaid
flowchart TD
    JUnit["JUnit Jupiter test"] --> TC["Testcontainers starts<br/>clean PostgreSQL"]
    TC --> CONN["Spring TestContext receives<br/>JDBC URL / credentials"]
    CONN --> MIG["Flyway/Liquibase applies<br/>versioned migrations"]
    MIG --> APP["ApplicationContext ready<br/>DataSource / JPA / service"]
    APP --> FIX["Test creates its own fixture<br/>and commits"]
    FIX --> HTTP["Call real HTTP/service"]
    HTTP --> ASSERT["Read real PostgreSQL<br/>to verify state"]
    ASSERT --> CLEAN["Clean up fixture<br/>within test scope"]
```

**Important condition:** migrations must complete successfully **before the test treats the context and schema as ready**. If the application does not configure Flyway/Liquibase or defers migration, the flow above does not happen automatically just because a container exists.

## 4. Two Common Tools: Flyway and Liquibase

| Criterion | Flyway | Liquibase |
| --- | --- | --- |
| Common model | Versioned scripts, usually SQL | XML/YAML/JSON/SQL changelog, changeSet |
| History tracking | `flyway_schema_history` per default schema/config | `DATABASECHANGELOG` and locking via `DATABASECHANGELOGLOCK` |
| Detecting edits to applied changes | Validate checksums and history state | Check checksums/changeSets and metadata |
| Best suited when | Team prefers explicit, versioned SQL | Team needs changeSets and multiple formats |
| Running with Spring Boot | Spring Boot auto-configuration when dependencies/config match | Spring Boot auto-configuration when dependencies/config match |

There is no need to apply both tools to the same schema. If a project has both for historical reasons, ownership and update ordering must be clearly separated to prevent two migration sets from modifying the same table.

**This lesson uses Flyway with PostgreSQL for illustration.** The principles — single source of changes, versioning, validation, clean database, and verification through the application — also apply to Liquibase.

## 5. Designing Versioned Migrations for the Order API

Suppose the service must persist simultaneously:

1. An order in the `orders` table.
2. An `OrderCreated` record in the `outbox_events` table, within the same database transaction.

With Flyway and default configuration, versioned scripts typically live at:

```text
src/main/resources/db/migration/
  V1__create_orders_and_outbox.sql
  V2__enforce_positive_quantity.sql
```

These are **example paths in a project**, not files created while writing this documentation.

### 5.1. Migration `V1`: Creating the Initial Structure

```sql
-- V1__create_orders_and_outbox.sql
CREATE TABLE orders (
    id          BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    sku         VARCHAR(80) NOT NULL,
    quantity    INTEGER NOT NULL,
    status      VARCHAR(40) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id    UUID PRIMARY KEY,
    order_id    BIGINT NOT NULL,
    event_type  VARCHAR(120) NOT NULL,
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_outbox_orders
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

**What this structure guarantees at the database level:**

- `request_id` has type `UUID` and a `UNIQUE` constraint, preventing two rows with the same request ID if the service encounters retries/races.
- `outbox_events.order_id` must reference an existing order, preventing orphaned outbox rows via the foreign key relationship.
- `payload` uses PostgreSQL's native `JSONB` type rather than a generic text type.
- Timestamps have database-provided default values.

However, a foreign key **does not by itself prove** that a successful order always has an outbox event: the service must write both in one transaction, and an integration test must verify that relationship.

### 5.2. Migration `V2`: Adding a Business Invariant

```sql
-- V2__enforce_positive_quantity.sql
ALTER TABLE orders
    ADD CONSTRAINT ck_orders_quantity_positive
    CHECK (quantity > 0);

CREATE INDEX ix_outbox_events_order_id
    ON outbox_events(order_id);
```

A clean database executes `V1` followed by `V2`. As a result, the test suite runs against a structure consistent with the source code.

**Note when upgrading environments with existing data:** if the `orders` table already contains rows with `quantity <= 0`, `ALTER TABLE ... ADD CONSTRAINT` may fail. New migrations must consider existing data, handling/backfill strategies, and execution timing. "Runs cleanly on an empty database" does not mean "upgrading every real database will succeed."

### 5.3. Never Edit Released History

Once `V1` has been applied in a shared environment or production:

- **Do not** silently edit `V1`'s content to add a new column or constraint. The migration tool may report a checksum mismatch or produce different schemas between old and new databases.
- **Do** add `V3__...sql` for new changes.
- If a migration was broken or partially deployed, establish a concrete remediation and recovery plan; do not use `repair` as a default way to mask checksum errors.

Immutability of migration history is part of reproducibility and auditability.

## 6. Configuring Spring Boot So Migrations Are the Source of Truth

With Spring Boot, Flyway can be auto-configured when suitable dependencies and a datasource are present. Test configuration should prevent Hibernate from auto-creating or modifying the schema in place of migrations.

Example `src/test/resources/application-integration.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: integration
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
  sql:
    init:
      mode: never
```

**Explanation:**

- `spring.flyway.enabled=true`: instructs Spring Boot to run Flyway when the feature has suitable dependencies.
- `locations`: specifies the migration path. With Flyway's default layout, this property can be omitted.
- `spring.jpa.hibernate.ddl-auto=validate`: if the application uses Hibernate/JPA, the ORM checks that entity mappings are compatible with the actual schema instead of creating tables for tests. This is an auxiliary check, **not a replacement for migrations**, and it does not validate every index or constraint.
- `spring.sql.init.mode=never`: prevents Spring Boot's basic `schema.sql`/`data.sql` mechanism from accidentally altering the schema in the example; if a project intentionally uses initialization scripts, a single clear source of ownership must be decided.

If the application uses only `JdbcTemplate` without JPA, the `ddl-auto` property has no operational meaning. The sample configuration can be simpler.

### 6.1. Key Dependencies

In a Spring Boot project with compatible dependency management, Gradle Kotlin DSL can be used:

```kotlin
dependencies {
    implementation("org.flywaydb:flyway-core")
    // Newer Flyway versions may require a separate DB module:
    implementation("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

This is an **illustrative dependency list**; it does not include the application's web/JDBC/JPA starters and does not replace BOM/version management. Verify actual Spring Boot, Flyway, and Testcontainers versions before applying; how Flyway splits database modules depends on the version.

### 6.2. Why Not Use `ddl-auto=create` in Migration Integration Tests?

If Hibernate creates `orders` automatically, tests may pass even when:

- `V1` was forgotten or written incorrectly.
- Unique/check/index constraints in the migration do not match entity mappings.
- Flyway is not enabled.
- SQL only works on a manually patched database.

`ddl-auto=create` or `create-drop` can be useful in other intentional tests, but it **hides the evidence** that a migration integration test is meant to verify. `ddl-auto=update` also risks modifying the schema outside migration history and creating hard-to-reproduce differences.

## 7. Connecting Flyway with PostgreSQL Testcontainers

In Spring Boot **3.1+**, `@ServiceConnection` is usually a concise way to obtain connection details from PostgreSQL Testcontainers:

```java
@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderMigrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Spring Boot supplies datasource connection details.
    // Flyway runs migrations when ApplicationContext initializes.
}
```

With Flyway dependencies, datasource, and appropriate auto-configuration in place, Flyway runs migrations during application startup; repositories/services then query the created schema.

If not using `@ServiceConnection` or when using Spring TestContext outside the newer Spring Boot mechanism, you can register properties via:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

The two examples are **alternative options** for supplying datasource configuration to the same test; there is no need to apply both unless specifically required. Both only provide the endpoint/credentials. Whether migrations actually execute and target the right schema depends on application configuration.

### Verification Sequence

```mermaid
sequenceDiagram
    participant J as JUnit
    participant T as PostgreSQL Testcontainers
    participant S as Spring TestContext
    participant F as Flyway
    participant A as Order API
    J->>T: Start PostgreSQL (fresh database)
    T-->>S: JDBC URL, username, password
    S->>F: Create Flyway and call migrate()
    F->>T: V1__...sql, V2__...sql
    T-->>F: Commit DDL and migration history
    F-->>S: Migration succeeded
    S-->>J: ApplicationContext ready
    J->>A: POST /orders (real HTTP)
    A->>T: Transaction: orders + outbox_events
    A-->>J: 201 Created
    J->>T: Query tables and business rows
    T-->>J: Committed state
```

This is the expected sequence with the illustrative configuration. If migration fails during context initialization, the test should not try to send requests and ignore the error; a startup error is an **environment/schema integration failure**.

## 8. JUnit Example: Verifying Migrations and API Behavior on a Fresh Database

### 8.1. Contract of the Example

Suppose the application provides:

- `POST /orders` accepting JSON `requestId` (UUID), `sku`, and `quantity`.
- For a valid quantity, the application writes one row to `orders` in `CREATED` status and one row to `outbox_events` of type `OrderCreated` in **the same transaction**, then returns `201 Created`.
- Migrations `V1` and `V2` match section 5; the PostgreSQL container starts from a database with no application tables.
- A Kafka broker is not required in this lesson because the goal is to verify that **the outbox record is written**, not yet that the relay has published it.

The following template illustrates a test structure with Spring Boot 3.1+, JUnit Jupiter, Flyway, Testcontainers, and `JdbcTemplate`. The endpoint, DTO, schema, and transaction logic are **assumptions that must be implemented in the application**.

```java
import java.util.Map;
import java.util.UUID;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderMigrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    Flyway flyway;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    TestRestTemplate http;

    @Test
    void migrationsBuildSchemaBeforeHandlingOrders() {
        // Verify migrations ran and checksums have not drifted.
        flyway.validate();
        Integer appliedVersions = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM flyway_schema_history
                WHERE version IN ('1', '2') AND success = TRUE
                """, Integer.class);
        assertThat(appliedVersions).isEqualTo(2);

        // Do not rely solely on migration history: check the actual schema.
        Integer orderTableCount = jdbc.queryForObject("""
                SELECT COUNT(*) FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'orders'
                """, Integer.class);
        assertThat(orderTableCount).isEqualTo(1);

        UUID requestId = UUID.randomUUID();
        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("requestId", requestId.toString(),
                           "sku", "BOOK-1",
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);

            Integer orderCount = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM orders
                    WHERE request_id = ?
                      AND sku = 'BOOK-1'
                      AND quantity = 2
                      AND status = 'CREATED'
                    """, Integer.class, requestId);
            assertThat(orderCount).isEqualTo(1);

            Integer outboxCount = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM outbox_events e
                    JOIN orders o ON o.id = e.order_id
                    WHERE o.request_id = ?
                      AND e.event_type = 'OrderCreated'
                    """, Integer.class, requestId);
            assertThat(outboxCount).isEqualTo(1);
        } finally {
            // Clean up only the fixture; FK requires deleting outbox before order.
            jdbc.update("""
                    DELETE FROM outbox_events
                    WHERE order_id IN (
                        SELECT id FROM orders WHERE request_id = ?
                    )
                    """, requestId);
            jdbc.update(
                    "DELETE FROM orders WHERE request_id = ?", requestId);
        }
    }
}
```

### 8.2. Interpreting Results Correctly

A passing test provides the following evidence:

1. Spring Boot started against a fresh PostgreSQL instance, and Flyway applied versions `V1`/`V2` in the active schema.
2. The table and foreign key creation scripts were accepted by PostgreSQL; migration history recorded the versions as applied successfully.
3. An HTTP request through the Spring Boot server triggered business logic, and `orders`/`outbox_events` data was actually persisted.
4. Relational state across tables can be queried after the request completes.

**It does not yet prove:** that the outbox relay sent the event to Kafka, that a consumer processed it, that an external provider was genuinely called, or that all upgrade paths on databases with legacy data will succeed.

**About `Flyway.validate()`:** it checks the status of applied migrations against available configuration/scripts (e.g., checksum/version). It does not replace verifying the full schema/constraints or the rollback behavior of business transactions.

**About schema name:** the query above assumes `public` as an **example assumption**. If the application runs in another schema via `currentSchema`, `search_path`, or Flyway schemas configuration, the test must inspect the datasource's actual schema rather than hardcoding `public`.

### 8.3. Tests Must Observe Constraints Created by Migrations

If the direct goal is to verify `V2`, a small SQL test can check the constraint:

```java
import org.springframework.dao.DataIntegrityViolationException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void databaseRejectsNonPositiveQuantity() {
    UUID requestId = UUID.randomUUID();

    assertThatThrownBy(() -> jdbc.update("""
            INSERT INTO orders (request_id, sku, quantity, status)
            VALUES (?, 'BOOK-1', 0, 'CREATED')
            """, requestId))
        .isInstanceOf(DataIntegrityViolationException.class);

    Integer rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_id = ?",
            Integer.class, requestId);
    assertThat(rows).isZero();
}
```

This snippet is an **additional method inside a class that already has `jdbc`**, not a standalone test class. It proves that **real** PostgreSQL enforces the check constraint, even if HTTP-layer validation might reject invalid input before reaching the DB.

To verify the **specific constraint** rather than just any `DataIntegrityViolationException`, you can inspect the constraint name via appropriate exception metadata or query `pg_constraint` before inserting negative data. Other constraint errors can also throw exceptions from the same hierarchy; avoid treating every such exception as proof of `ck_orders_quantity_positive`.

## 9. Why Are Transactions and Migrations Related?

Migrations establish **data rules**, while transactions determine which group of business changes commits together.

In the example:

```text
BEGIN;
  INSERT INTO orders (...);
  INSERT INTO outbox_events (...);
COMMIT;
```

If inserting into outbox fails due to a foreign key, constraint, or runtime error, the application must handle the transaction according to contract to avoid a `CREATED` order without an event. Migrations can create foreign keys and unique/check constraints, but **they do not automatically combine two separate repository calls into one transaction**.

### 9.1. Distinguishing Migration Transactions from Business Transactions

- **Migration transaction:** some databases/DDLs support running a migration inside a transaction and rolling back on error; support level depends on the engine and the type of DDL operation.
- **Business transaction:** the application wraps `orders` and `outbox_events` in a single JDBC/JPA transaction when atomicity is required.
- **Test method transaction:** when `@SpringBootTest(RANDOM_PORT)` sends HTTP through the server, the test thread **does not own** the transaction committed by the server.

Do not infer that "Flyway runs in a transaction" means any service operation is automatically atomic.

### 9.2. Fixtures Must Be Committed Before HTTP Requests

Suppose a test needs an existing `customer` or `inventory`. If the fixture is created inside an **uncommitted** JUnit transaction and then an HTTP server on another thread is called, the server may not see the data under default isolation. Create and explicitly commit fixtures before the request; after the response, re-read the data and clean up by dedicated keys.

With in-process tests using synchronous MockMvc, `@Transactional` may span statements on the same thread within the same test transaction, producing behavior that differs from live HTTP. When the goal is post-commit events or transaction boundaries, choose an appropriate execution style and explicitly document its limitations.

## 10. Testing Migrations on a Clean Database vs. a Database with Existing Data

These two tests complement each other:

| Scenario | Initial State | What Needs to Be Proven |
| --- | --- | --- |
| **Fresh install** | Fresh PostgreSQL, no app schema | All migrations from the first version create a valid schema and the application starts |
| **Upgrade** | Schema at an older version with representative data | Applying new migrations reaches the current version without losing or corrupting data |
| **Compatibility rollout** | Some application instances still on an older version | The new schema does not break old queries during the planned rollout window |
| **Failure recovery** | Migration failed or only partially completed | The system detects the bad state, halts safely, and has a recovery procedure |

### 10.1. Fresh Install Should Be the Default PR Path

With a fresh database container, the test verifies:

1. The dependency is freshly provisioned, not relying on pre-existing volumes/schemas.
2. Flyway/Liquibase executes the current commit's migrations.
3. The application is only considered ready if schema initialization succeeds.
4. The test creates data via fixtures, sends requests, and asserts state.

If migration `V2` fails, the build must **fail fast**, rather than bypassing the schema and running other assertions.

### 10.2. Upgrades Must Use Controlled "Legacy" Fixtures

A clean database will not expose errors when transforming existing data. For example, migration `V2` adds `CHECK(quantity > 0)`; in an older environment containing rows with quantity 0, the upgrade may fail.

An upgrade test can:

1. Create a dedicated database with **the exact old schema/version** using a controlled old migration process.
2. Insert data representative of real state at that version.
3. Run the new version's migrations with a compatible runner.
4. Verify data is preserved/transformed according to contract, new constraints are active, and the new application version starts.
5. Clean up the dedicated test database; never test destructive migrations on a shared database outside the allocated scope.

This step can be executed by a dedicated upgrade pipeline; every JUnit method does not need to build an old-version database on its own.

### 10.3. Expand–Migrate–Contract

In rolling deployment environments, schema changes may need to be phased:

```text
EXPAND:   Add new columns/tables compatible with the old app.
MIGRATE:  Backfill and gradually shift read/write paths.
CONTRACT: Drop old columns/types after confirming no consumers remain.
```

This is a **deployment strategy**, not three default SQL statements. Integration/upgrade tests should verify transitional states required by the rollout. Do not rename or drop a column still used by the app in a single step if deployment involves multiple versions running concurrently.

## 11. Isolation, Cleanup, and CI When Running Migrations

### 11.1. When Do Migrations Run?

If each JUnit class creates its own PostgreSQL container, that class's context runs migrations against the fresh datasource. If multiple classes share one container/database and Spring context, migrations typically ran once according to history state; subsequent migrate calls check/apply unapplied scripts rather than recreating tables from scratch.

**Do not use `Flyway.clean()` as per-test cleanup on a shared database.** `clean()` can drop schemas/tables outside the fixture scope, and in many modern configurations it is disabled by default due to data-loss risk. If a full reset is needed, provision a dedicated test database/schema and destroy **only** the resources owned by the test.

### 11.2. Choosing Isolation Boundaries

| Approach | Advantages | Considerations |
| --- | --- | --- |
| Fresh PostgreSQL container per class | Clean schema; clear startup/migration | Startup overhead; Spring context cache must match container lifecycle |
| Shared container per suite, separate database/schema per group | Reduces startup cost while still partitioning | Migration history/schema name must be configured properly; manage cleanup |
| One shared database, unique fixture keys | Fast but less isolated | Does not test "initializing from empty"; prone to test order-dependency |
| Pre-existing staging database | Tests more realistic workflows/permissions | Requires dedicated test account/schema and clear migration policy |

A cached Spring context may retain a `DataSource` pointing to a container that stopped when the previous test class finished. If using a per-class `static @Container`, you can add `@DirtiesContext(AFTER_CLASS)` as shown in the example; or manage a suite-lived container with explicit ownership. Never assume a `static` container lives across all test classes.

### 11.3. Reporting Environment Failures vs. Business Failures

| Symptom | First Suspect | How to Diagnose |
| --- | --- | --- |
| `relation "orders" does not exist` | Migration did not run, wrong schema/search path | Check Flyway history, datasource, and `current_schema()` |
| Flyway reports checksum mismatch | An already-applied script was modified | Inspect version history; add a new migration instead of blindly running `repair` |
| Migration `V2` fails on staging but passes on fresh DB | Legacy data violates constraint or older version differs | Build a representative upgrade fixture, clean/backfill data |
| Hibernate creates tables, test passes despite missing migration | `ddl-auto=create/update` or another init script | Make migrations the source of truth, use `validate` where appropriate |
| Unique constraint does not work | Missing index/constraint, migration unapplied, wrong schema | Check `pg_constraint` and attempt a controlled duplicate insert |
| First test passes, next test gets `Connection refused` | Cached context reuses a stopped container | Align context and container lifecycles |
| Tests fail when run in parallel | Overlapping fixtures/cleanup or shared DB/schema | Unique business keys, separate DB/schema, avoid shared truncates |
| Kafka consumer receives no event despite outbox row | Relay has not published, wrong broker/topic | Isolate messaging tests, wait for downstream outcome with a deadline |

**Do not fix issues by blindly increasing timeouts.** If an error is caused by a missing migration or checksum mismatch, increasing timeouts will not solve the root cause. If the application waits for Kafka readiness, check readiness properly rather than sleeping for a fixed duration.

## 12. Common Mistakes to Avoid

### 12.1. "Tests Pass Because `schema.sql` Exists"

If the test environment's `schema.sql` manually creates tables different from production migrations, tests prove a **second** schema, not the real migrations. Only use this when intentionally testing a special schema and state the limitation clearly; for migration integration tests, run the migrations from source.

### 12.2. "Hibernate `create-drop` Means Flyway Isn't Needed"

Hibernate may generate entity-matching tables while omitting indexes, check constraints, triggers, views, stored procedures, extensions, or custom SQL that the application depends on. Migration tests require the real engine and real scripts.

### 12.3. "Checking That the Table Exists Is Enough"

An `orders` table may exist yet lack `UNIQUE(request_id)`, have different column types, or miss a FK. Verify **migration history + actual schema + application behavior + critical constraints**, depending on scope.

### 12.4. "Edit V1 Because Nobody Has Used the Test DB Yet"

This is only reasonable if the migration has not been applied in **any shared or released environment** per project workflow. Once deployed, the safe and auditable path is creating a new migration version; do not let old and new databases diverge.

### 12.5. "Share a Test Database and Clean Up Everything"

`TRUNCATE orders CASCADE` can wipe rows belonging to another runner, destroying evidence and causing flakiness. Provision a dedicated database/schema or delete by `requestId`/namespace with clear ownership.

### 12.6. "Migration Succeeded, So HTTP/API Must Be Correct"

Migrations only provide structure. The service can still mis-map columns, commit without outbox records, emit duplicate messages, or return HTTP 201 when data was not saved. Therefore, integration tests must exercise APIs/services and assert post-commit state, not just `contextLoads()`.

### 12.7. "An Outbox Row Proves Kafka Received the Message"

These are two different boundaries. Schema migrations create the outbox table and transactions write to outbox; a separate **relay** publishes messages to Kafka, and a consumer updates downstream state. To prove downstream steps, use a real broker/consumer or dedicated tests with appropriate evidence.

## 13. Practical Exercise: Migrations for the Enrollment Service

**Context:** `Enrollment API` persists enrollments and outbox records in PostgreSQL. System rules:

- A learner cannot enroll twice in the same course.
- A course's `seats_reserved` must be non-negative.
- On successful enrollment, an enrollment and an `EnrollmentCreated` outbox record must be committed together.
- Migrations run on a fresh CI Testcontainers database.

### Requirements

1. Sketch at least two migrations, e.g., creating `courses`, `enrollments`, and `outbox_events`, and adding a unique constraint `(learner_id, course_id)`.
2. Disable ORM schema auto-creation; use Flyway or Liquibase as the structural source.
3. Write an integration test that creates a course fixture, sends a real `POST /enrollments` request, and asserts enrollment/outbox post-commit.
4. Write a test verifying the unique constraint at the PostgreSQL level.
5. Outline an additional upgrade test for an old database that already contains duplicate learner/course enrollments.

### Sample Solution Guide

The first migration creates tables and FKs per application needs. A subsequent migration can add:

```sql
-- Example new migration, after handling old duplicates if any:
ALTER TABLE enrollments
    ADD CONSTRAINT uk_enrollments_learner_course
    UNIQUE (learner_id, course_id);

ALTER TABLE courses
    ADD CONSTRAINT ck_courses_reserved_nonnegative
    CHECK (seats_reserved >= 0);
```

Invariants to verify:

| Case | Action | What Must Hold After Commit |
| --- | --- | --- |
| Valid enrollment | POST once | One enrollment row, one outbox row, seat count updated properly |
| Resend same request | POST again per idempotency contract | No duplicate enrollment/outbox created |
| Learner enrolls in same course twice | Send new request with duplicate learner/course pair | DB prevents duplicate; API maps error per contract |
| DB failure writing outbox | Inject failure at outbox write step | Transaction rolls back enrollment as designed |
| Upgrade from old schema with duplicates | Run migration adding unique | Migration handles valid legacy data or fails safely rather than "passing on empty DB" |

**Self-assessment questions:**

1. **Why might H2 tests be insufficient when production uses PostgreSQL?** Because SQL dialects, `UUID/JSONB` types, constraint/transaction semantics, and migration SQL may differ.
2. **Why is a row in `flyway_schema_history` not enough to prove a migration is correct?** Because you also need to verify the actual schema/constraints and API execution paths.
3. **Why does `ddl-auto=validate` not replace migrations?** Because it partially checks Hibernate mappings against the existing schema; it does not create or manage full DDL history.
4. **Why can a fresh install pass while an upgrade fails?** An existing database has data, constraints, and change history that an empty database lacks.
5. **Why can't an HTTP test rely on JUnit's `@Transactional` to roll back server-created fixtures?** Because the server processes requests in a different transaction/thread.
6. **Why must `Flyway.clean()` never be run on a shared integration database?** Because it can wipe schemas/data belonging to other tests or services.

## 14. Pre-CI Checklist for Migration Integration Tests

- [ ] Tests use a database engine/dialect matching production in meaningful aspects, such as real PostgreSQL via Testcontainers.
- [ ] Test database has a clear initial state; fresh-install tests do not rely on manually pre-created tables.
- [ ] Versioned migrations live in source control with clear order, naming, and checksums/history.
- [ ] Spring Boot actually runs Flyway/Liquibase before tests begin using repositories.
- [ ] No `ddl-auto=create/update/create-drop` or `schema.sql` masks migration defects in this context.
- [ ] Migration history, actual schema, critical constraints, and at least one business action through API/service are verified.
- [ ] Fixtures are created per test and committed before server threads read data over HTTP.
- [ ] Post-commit assertions verify both primary data and outbox/foreign-key relationships when in scope.
- [ ] Cleanup affects only business keys/schemas/containers owned by the test; shared databases are never truncated.
- [ ] Spring context and PostgreSQL container lifecycles are compatible with context caching.
- [ ] An upgrade test plan exists when migrations alter data or constraints on existing databases.
- [ ] Released migrations are not edited, and `repair`/`clean` are not used by default to hide failures.
- [ ] Messaging tests verify Kafka/consumers separately rather than inferring from outbox rows.
- [ ] CI distinguishes initialization/migration errors from business assertion failures and produces logs without leaking credentials.

## Key Takeaway

A reliable integration test must prove that the application works against **the schema created by the current commit's migrations**, rather than a manually prepared database or one auto-patched by an ORM based on a developer's local history. Combine PostgreSQL Testcontainers, Flyway/Liquibase, Spring TestContext, and JUnit to execute **clean database → migration → fixture → request/service → post-commit data verification → cleanup**. Adding checks for constraints, version history, and upgrade paths with legacy data ensures the test suite verifies not only the API, but also the contract across code, schema, and CI deployment workflows.
