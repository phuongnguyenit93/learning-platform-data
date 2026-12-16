# Testing a Migration Chain with Flyway or Liquibase

> **Chapter:** Schema and Migration  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. The material uses JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build reproducible test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why you must test **the entire migration chain from the initial version to the current one** as well as **the upgrade path from an older schema containing data**, rather than merely checking that the final tables exist.
2. Distinguish **versioned** migrations, **repeatable** migrations, history tables, checksums, execution ordering, and locking mechanisms in Flyway or Liquibase.
3. Design a PostgreSQL `V1 → V2 → V3` chain in which each step has distinct preconditions, schema changes, and verification evidence.
4. Write JUnit + PostgreSQL Testcontainers integration tests for both **fresh installs** and **staged upgrades**, with real data written on the older version and still usable after the upgrade.
5. Verify that migrations execute at the right moment during Spring Boot startup, before APIs/services/repositories handle requests; avoid letting Hibernate auto-create the schema and hide missing migration bugs.
6. Distinguish **valid migration history**, **correct actual schema**, **preserved data**, and **correct business behavior**; each level requires its own assertions.
7. Identify checksum mismatches, missing/out-of-order migrations, constraint failures against legacy data, partial failures, concurrent multi-instance startups, and things that should not be auto-repaired on CI.
8. Propose safe upgrade testing strategies with Liquibase, transactions, rollback/recovery, and expand–migrate–contract changes.

## 1. Why Inspecting Only the Final Schema Is Not Enough

Imagine `Order API` evolves across three changes:

```text
V1: Create customers and orders
V2: Add currency, CHECK(quantity > 0), index
V3: Create outbox_events to emit OrderCreated to Kafka
```

If a developer manually creates the `orders` table to run tests, the application can still run even if `V1` is missing. If Hibernate runs `ddl-auto=update` at startup, it may add `currency` and mask a missing `V2`. If a test only checks that the `outbox_events` table exists, it will fail to catch cases where the table was created by a migration with broken history or where legacy data was lost during the upgrade.

**Testing the migration chain** answers broader questions:

- Starting from an **empty database**, does the tool execute all required changes in the right order?
- Starting from a **database at an older version**, does the upgrade preserve meaningful data?
- Does the history accurately record versions, checksums, and success status, rather than tables just happening to have the right names?
- Do migrations create all constraints/indexes/foreign keys rather than just a subset of columns?
- Does restarting the application or re-running migrate **avoid erroneously reapplying** versioned changes?
- When an upgrade step fails, does the system halt safely and report the exact cause?
- After migrations complete, do APIs/services/repositories genuinely read/write the schema and commit business state properly?

A system can end up with **final schemas that look identical** while having traversed different data histories, losing records or skipping an important backfill step. Therefore, a migration-chain test cannot be replaced by a single `SELECT COUNT(*) FROM information_schema.tables`.

## 2. Distinguishing Foundational Concepts

### 2.1. Versioned Migration

A migration numbered by version, for example in Flyway:

```text
src/main/resources/db/migration/
├── V1__create_customers_and_orders.sql
├── V2__add_currency_and_quantity_check.sql
└── V3__create_outbox_events.sql
```

Versions are sorted by the tool using **version ordering**, rather than relying on the order returned by the filesystem. Once a versioned migration has been successfully deployed to a shared environment, its contents should be treated as **immutable**. When further changes are needed, create a new migration.

### 2.2. Repeatable Migration

Flyway also supports repeatable scripts, typically named like:

```text
R__refresh_order_summary_view.sql
```

A repeatable migration can be reapplied when **its content checksum changes**, making it suitable for certain views/functions or objects that can be safely recreated. It differs from a versioned migration:

| Attribute | Versioned | Repeatable |
| --- | --- | --- |
| Identifier | Explicit version such as `1`, `2`, `3` | Description/name and script contents |
| Normal execution timing | Once per version in history | When not yet applied or when contents change per tool rules |
| Ordering | By version | By repeatable rules, typically after pending versioned migrations |
| Suitable for | Adding columns, migrating data, constraints, indexes, tables | Views/functions that can be replaced; certain controlled reference data |
| Risk | Editing an old script causes a checksum mismatch | Writing non-idempotent scripts can corrupt state on rerun |

An `R__...` script **is not** a solution for one-time business data backfills. If every rerun increments balances or duplicates rows, a repeatable script can corrupt state.

### 2.3. Migration History

With Flyway defaults on PostgreSQL, history typically resides in the `flyway_schema_history` table. Columns such as `installed_rank`, `version`, `description`, `type`, `script`, `checksum`, and `success` allow the tool to detect changes, ordering, and failures.

With Liquibase, the default history table is `DATABASECHANGELOG`, and `DATABASECHANGELOGLOCK` coordinates concurrent updates. Liquibase identifies changeSets by combining attributes such as `id`, `author`, and changelog location; configuration can affect this identification.

Never treat the history table as **the sole proof**: it shows that the tool recorded changes, but it does not replace inspecting the schema, data, and application behavior. The schema could have been altered manually after migrations ran.

### 2.4. Validate, Migrate, Baseline, Repair, Rollback

| Operation | Purpose | Risk When Misused |
| --- | --- | --- |
| `migrate` / Liquibase `update` | Apply missing changes | Can fail or affect real data |
| `validate` | Match history, scripts/checksums, and state per tool | Does not prove all business invariants |
| Baseline | Mark the starting point for a database that already had a schema before coming under migration tool management | Can mask missing history if auto-baselining an empty database or wrong version |
| Flyway `repair` | Fix history metadata in analyzed situations | Can mask checksum mismatches caused by editing released migrations |
| Liquibase rollback | Revert changeSets per rollback capability/config | Not every change or data transformation can be safely reversed |
| Flyway `clean` / schema drop | Drop schema objects managed by the tool | Dangerous with shared/production data; never use as fixture cleanup |

**Principle:** CI must **detect and fail** if history is wrong. Never automatically run `repair`, `clean`, `clearCheckSums`, or baseline to make a build "green" without identifying the root cause.

## 3. Evidence Levels of a Migration-Chain Test

```mermaid
flowchart TD
    A["Fresh PostgreSQL from Testcontainers"] --> B["Run V1"]
    B --> C["Verify V1 tables and history"]
    C --> D["Seed valid data matching V1 schema"]
    D --> E["Run pending V2 + V3"]
    E --> F{"Upgrade succeeded?"}
    F -->|"No"| G["FAIL: check legacy data,<br/>scripts, transactions, checksums"]
    F -->|"Yes"| H["Verify history, constraints,<br/>indexes, foreign keys, preserved data"]
    H --> I["Run migrate again"]
    I --> J["Confirm versioned scripts<br/>are not reapplied"]
    J --> K["Start application<br/>with new schema"]
    K --> L["API/service/DB integration assertions"]
```

There are **two complementary test types**:

- **Fresh install:** create a new database, run **all** migrations of the current commit, then run services/APIs.
- **Upgrade:** build **an older historical version**, populate representative data, run the new migrations, and verify results.

A fresh-install test will not catch every legacy-data defect. Conversely, an upgrade test going only from V2 to V3 does not prove a fresh environment can execute the full chain starting from V1.

## 4. Designing the `V1 → V2 → V3` Migration Chain

### 4.1. Sample Business Contract

Suppose Order API manages:

- Customers with `id` and unique `email`.
- Orders with unique `request_id` for idempotency, `quantity`, and `total_minor`.
- V2 adds `currency` under a current product policy that **only sells in USD**, adds a `quantity > 0` check, and adds a query index.
- V3 adds `outbox_events` for the intent to emit `OrderCreated` to Kafka.

**Model limitations:** This is a simplified example and does not model catalogs, promotions, taxes, inventory, multi-currency, order items, or real reservation mechanisms. When used in a real project, migrations must reflect the actual business/schema.

### 4.2. V1 — Creating Core Data Structures

File `db/migration/V1__create_customers_and_orders.sql`:

```sql
CREATE TABLE customers (
    id    UUID PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE orders (
    id          UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    customer_id UUID NOT NULL REFERENCES customers(id),
    quantity    INTEGER NOT NULL,
    total_minor BIGINT NOT NULL,
    status      VARCHAR(30) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

After V1:

- `customers` and `orders` must exist.
- The `orders.customer_id` foreign key must reference an existing customer.
- `orders.request_id` must be unique.
- `orders.currency`, the `quantity > 0` constraint, and `outbox_events` must not exist yet.

That last condition is useful for confirming that **V2/V3 steps actually introduce the changes**, rather than the schema already existing prior to migration.

### 4.3. V2 — Expanding the Schema and Constraints

File `db/migration/V2__add_currency_and_quantity_check.sql`:

```sql
ALTER TABLE orders
    ADD COLUMN currency CHAR(3) NOT NULL DEFAULT 'USD';

ALTER TABLE orders
    ADD CONSTRAINT ck_orders_quantity_positive
    CHECK (quantity > 0);

CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at);
```

Tests must verify:

1. Rows existing from V1 receive `currency='USD'` per the **assumed** policy.
2. `quantity=0`/`quantity<0` is rejected by PostgreSQL.
3. Index `ix_orders_customer_created` exists in the catalog.
4. No existing customer or order is lost or has its request ID altered.

**Important:** Defaulting to USD is safe only because the example assumes all legacy orders were in USD. If legacy data had multiple currencies, adding such a default can **corrupt business meaning** even when the migration succeeds. In that case, backfill from an authoritative data source or use a different conversion workflow.

V2 can also **fail against legacy data** if a V1 order has `quantity=0`. That is why upgrade paths must be tested with representative fixtures, not just against an empty database.

### 4.4. V3 — Writing Outbox Along with Orders

File `db/migration/V3__create_outbox_events.sql`:

```sql
CREATE TABLE outbox_events (
    event_id    UUID PRIMARY KEY,
    order_id    UUID NOT NULL REFERENCES orders(id),
    event_type  VARCHAR(120) NOT NULL,
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_outbox_order
    ON outbox_events(order_id);
```

V3 creates storage for **event-publishing intent**. The service must then write `orders` and `outbox_events` within the same transaction when the contract requires atomicity. Having an outbox table **does not mean** the Kafka broker received the event or a consumer processed it.

### 4.5. Choosing Purpose-Built Upgrade Fixtures

To test V1 → V3, the test should seed when **only V1 has been applied**:

```text
customer.id = a dedicated UUID
customer.email = it-{UUID}@example.test
order.id = a dedicated UUID
order.request_id = a dedicated UUID
order.quantity = 2
order.total_minor = 3000
order.status = CREATED
```

This data is valid under V1 **and** valid under V2 constraints. Therefore, if the upgrade fails, you can focus on migration code/tooling/configuration rather than a fixture that intentionally violates new rules.

Alongside the happy path, there should be a **separate negative upgrade test** seeding `quantity=0` at V1 to verify the migration detects incompatible legacy data and the application does not silently ignore the error. These two cases should not share the same database because after a DDL error, transaction/history state may require separate handling.

## 5. Flyway: Testing the Chain in Stages with Testcontainers

### 5.1. Why Does This Test Not Use Spring Boot Auto-Migrate?

To observe the state **after V1 but before V2**, you need direct control over when Flyway runs. With default `@SpringBootTest` and Flyway auto-configuration, Spring Boot typically executes **all pending migrations before the test method begins**. That leaves no convenient point to seed data against the V1 structure.

Therefore, the **staged upgrade** test below uses JUnit + Testcontainers + the Flyway API **without starting a Spring Boot application context**. A separate `@SpringBootTest` later in the lesson proves the application actually auto-migrates and serves APIs.

### 5.2. Assumed Dependencies and Configuration

A Spring Boot/Gradle project can use:

```kotlin
dependencies {
    implementation("org.flywaydb:flyway-core")
    // With many modern Flyway versions, PostgreSQL requires this module.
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

Dependency versions must be aligned using the project's BOM/dependency management. The `flyway-database-postgresql` module and APIs may vary by Flyway version; check the versions supported by your project. This lesson does not run builds or create these SQL files on the system; these are **example contents to apply in a project**.

### 5.3. Practical Test Class

Here is the structure of an end-to-end test for a **database migration chain**, including:

- Creating an empty PostgreSQL instance.
- Running only V1.
- Inserting legacy data and verifying it.
- Running pending migrations up to the latest version.
- Verifying data preservation, new constraint enforcement, and complete history.
- Running migrate again and confirming versioned changes are not reapplied.

```java
import java.util.List;
import java.util.UUID;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
class OrderMigrationChainIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void upgradesFromV1ToLatestWithoutLosingOldOrders() {
        var dataSource = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
        var jdbc = new JdbcTemplate(dataSource);

        // STEP 1: apply only migration version 1.
        Flyway v1 = Flyway.configure()
                .dataSource(dataSource)
                .locations("classpath:db/migration")
                .target("1")
                .load();

        v1.migrate();

        List<String> firstVersions = jdbc.queryForList("""
                SELECT version
                FROM flyway_schema_history
                WHERE success = TRUE AND version IS NOT NULL
                ORDER BY installed_rank
                """, String.class);
        assertThat(firstVersions).containsExactly("1");

        Integer oldTables = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name IN ('customers', 'orders')
                """, Integer.class);
        assertThat(oldTables).isEqualTo(2);

        // STEP 2: seed data matching V1 schema. JdbcTemplate here
        // is not inside a test transaction, so INSERTs are committed.
        UUID customerId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        String email = "it-" + customerId + "@example.test";

        jdbc.update("""
                INSERT INTO customers(id, email) VALUES (?, ?)
                """, customerId, email);
        jdbc.update("""
                INSERT INTO orders(
                    id, request_id, customer_id,
                    quantity, total_minor, status)
                VALUES (?, ?, ?, 2, 3000, 'CREATED')
                """, orderId, requestId, customerId);

        Integer beforeUpgrade = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM orders WHERE id = ? AND request_id = ?
                """, Integer.class, orderId, requestId);
        assertThat(beforeUpgrade).isEqualTo(1);

        // STEP 3: upgrade using the ACTUAL remaining migrations.
        Flyway latest = Flyway.configure()
                .dataSource(dataSource)
                .locations("classpath:db/migration")
                .load();

        latest.migrate();
        latest.validate();

        // STEP 4: history is complete and in the right order.
        List<String> versions = jdbc.queryForList("""
                SELECT version
                FROM flyway_schema_history
                WHERE success = TRUE AND version IS NOT NULL
                ORDER BY installed_rank
                """, String.class);
        assertThat(versions).containsExactly("1", "2", "3");

        // STEP 5: V1 data remains intact, currency is backfilled
        // per the example's explicit contract (legacy orders are USD).
        var stored = jdbc.queryForMap("""
                SELECT request_id, customer_id, quantity,
                       total_minor, currency, status
                FROM orders WHERE id = ?
                """, orderId);

        assertThat(stored.get("request_id")).isEqualTo(requestId);
        assertThat(stored.get("customer_id")).isEqualTo(customerId);
        assertThat(((Number) stored.get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(((Number) stored.get("total_minor")).longValue())
                .isEqualTo(3000L);
        assertThat(stored.get("currency").toString().trim())
                .isEqualTo("USD");
        assertThat(stored.get("status")).isEqualTo("CREATED");

        // STEP 6: verify new constraint using PostgreSQL operations.
        assertThatThrownBy(() -> jdbc.update("""
                INSERT INTO orders(
                    id, request_id, customer_id,
                    quantity, total_minor, status)
                VALUES (?, ?, ?, 0, 100, 'CREATED')
                """, UUID.randomUUID(), UUID.randomUUID(), customerId))
            .isInstanceOf(DataIntegrityViolationException.class);

        // STEP 7: V3 genuinely creates outbox_events.
        Integer outboxTable = jdbc.queryForObject("""
                SELECT COUNT(*) FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'outbox_events'
                """, Integer.class);
        assertThat(outboxTable).isEqualTo(1);

        // STEP 8: calling migrate again must not reinstall
        // versioned scripts or lose data.
        latest.migrate();

        List<String> versionsAfterSecondRun = jdbc.queryForList("""
                SELECT version
                FROM flyway_schema_history
                WHERE success = TRUE AND version IS NOT NULL
                ORDER BY installed_rank
                """, String.class);
        assertThat(versionsAfterSecondRun)
                .containsExactly("1", "2", "3");

        Integer preserved = jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders
                WHERE id = ? AND request_id = ?
                """, Integer.class, orderId, requestId);
        assertThat(preserved).isEqualTo(1);
    }
}
```

### 5.4. Why Does the Test Have Multiple Assertions?

- `firstVersions` ensures execution **genuinely stopped at V1** before seeding, rather than accidentally running V2/V3 early.
- `beforeUpgrade` proves the legacy fixture existed **before** the upgrade.
- `latest.migrate()` applies the missing scripts from **the same classpath** used by the application; it does not build new tables manually.
- `latest.validate()` checks compatibility between history and migration resources per tool rules.
- `versions` checks versions in order; if new versions are added to source, expected versions should be intentionally updated.
- Querying the row after upgrade proves V1 data **did not disappear**, while V2 backfilled currency per policy.
- The negative constraint test proves PostgreSQL **enforces** the new rule rather than merely recording a migration name in history.
- `outboxTable` verifies V3 structure.
- The second `latest.migrate()` call must not recreate versioned changes or delete old rows.

**What is not yet proven:** that the API/controller runs properly, that the service writes outbox with the order in a single transaction, that Kafka receives the event, or that upgrades succeed against **every** legacy record that ever existed. Those belong to complementary tests.

### 5.5. Conditions Required for the Example to Run

- The test classpath contains the exact `V1`, `V2`, and `V3` scripts listed in the lesson. If other versioned migrations exist, adjust expected versions accordingly.
- The V1 script creates tables in `public` and has no out-of-scope database objects. If another schema is configured, check `current_schema()`/Flyway `schemas` rather than hardcoding `public`.
- The example **does not include repeatable migrations** in the three-script set under test. If a project has `R__...`, repeatable scripts may run on their own schedule during Flyway migrate; account for them in setup/validation and do not assert that total history rows equal exactly three.
- The test has its own PostgreSQL container and does not put `@Transactional` on the JUnit method. Never perform migration/truncate operations on a database shared with other tests.
- Status codes, column names, USD policy, and data types belong to the **example schema**, and do not automatically match a real application.

## 6. Testing Fresh Installs via Spring Boot: Migrations Must Run Before the API

The staged test above verifies SQL chains and upgrade data. To confirm that **the real application** uses those exact migrations, a separate test is needed that starts Spring Boot against a fresh database.

### 6.1. Integration Profile

Example `application-integration.yml`:

```yaml
spring:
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

Here:

- Flyway is **the source of schema creation/changes**.
- If the application uses Hibernate/JPA, `ddl-auto=validate` checks part of the mappings without adding tables/columns automatically. If the application uses only JDBC, the JPA property has no meaning and can be removed.
- Do not use `schema.sql` or Hibernate `create/update` to mask missing migrations.
- If migrations run through a separate datasource with a different user, ensure they target **the same schema/connection target**; the API repository must not point to a different database.

### 6.2. JUnit Test HTTP → DB After Migration

Suppose the application exposes `POST /orders` taking `customerId`, `requestId`, and `quantity`. When successful:

- The service calculates `total_minor` per the illustrative pricing policy and saves an order.
- The service saves an `OrderCreated` outbox event in the same transaction.
- The API returns HTTP `201 Created` after the DB transaction commits.
- The schema was created by the three sample Flyway scripts.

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
class OrderApiAfterMigrationIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired Flyway flyway;
    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    @Test
    void servesOrdersAgainstMigratedFreshDatabase() {
        // Ensure the application context used Flyway.
        flyway.validate();
        Integer successful = jdbc.queryForObject("""
                SELECT COUNT(*) FROM flyway_schema_history
                WHERE version IN ('1','2','3') AND success = TRUE
                """, Integer.class);
        assertThat(successful).isEqualTo(3);

        UUID customerId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        jdbc.update("""
                INSERT INTO customers(id, email)
                VALUES (?, ?)
                """, customerId, "it-" + customerId + "@example.test");

        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("customerId", customerId.toString(),
                           "requestId", requestId.toString(),
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);

            Integer orderRows = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM orders
                    WHERE customer_id = ? AND request_id = ?
                      AND quantity = 2 AND currency = 'USD'
                    """, Integer.class, customerId, requestId);
            assertThat(orderRows).isEqualTo(1);

            Integer eventRows = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM outbox_events e
                    JOIN orders o ON o.id = e.order_id
                    WHERE o.request_id = ?
                      AND e.event_type = 'OrderCreated'
                    """, Integer.class, requestId);
            assertThat(eventRows).isEqualTo(1);
        } finally {
            // Delete only test-owned data in FK order.
            jdbc.update("""
                    DELETE FROM outbox_events WHERE order_id IN
                    (SELECT id FROM orders WHERE request_id = ?)
                    """, requestId);
            jdbc.update("DELETE FROM orders WHERE request_id = ?",
                    requestId);
            jdbc.update("DELETE FROM customers WHERE id = ?",
                    customerId);
        }
    }
}
```

**Template requires matching application code:** Controller, service, transaction, migration, security, pricing calculation, and outbox writer are not provided by JUnit; they must be implemented by the project. If the service returns before committing or processes asynchronously, expected timing must be redesigned, e.g., 202 + polling.

### 6.3. Specific Evidence Provided by the API Test

1. Spring Boot connected to a fresh PostgreSQL Testcontainers instance.
2. Flyway applied the exact versions **before the context/API was used**.
3. The real HTTP API and business service operate on the schema created by migrations.
4. Order and outbox rows were successfully persisted and can be read via JDBC **after the response**.
5. Cleanup preserves ownership by customer/request ID.

However, an outbox row only proves **event-publishing intent committed**; it does not prove the Kafka broker or consumer received it. If integration scope includes messaging, a separate Kafka Testcontainers/relay/consumer test with deadline-based downstream assertions is required.

### 6.4. JUnit's Transaction Is Not the HTTP Server's Transaction

With `RANDOM_PORT`, HTTP requests are handled by the server on a separate thread and transaction. `@Transactional` on a JUnit test **does not roll back** operations committed by the server.

Therefore, the example omits `@Transactional` on the JUnit method, seeds the customer via committed JDBC before the HTTP request, and cleans up in `finally`. If a fixture is seeded inside an uncommitted transaction before sending HTTP, the server may not see the customer under default isolation.

## 7. Liquibase: Testing the Same Idea with changeSets and Changelogs

Both Flyway and Liquibase can manage schema change order, though they differ in how changes are identified and history is stored. Do not let both tools co-own **the same set of tables** without a clear ownership architecture.

### 7.1. Liquibase Changelog Example

Instead of `V1__...` filenames, Liquibase can use a master changelog including split changeSet files:

```yaml
databaseChangeLog:
  - include:
      file: db/changelog/001-create-customers-and-orders.yaml
  - include:
      file: db/changelog/002-add-currency-and-constraints.yaml
  - include:
      file: db/changelog/003-create-outbox.yaml
```

An illustrative changeSet for V2:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-currency"
      author: "platform-team"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: currency
                  type: char(3)
                  defaultValue: USD
                  constraints:
                    nullable: false
        - addCheckConstraint:
            tableName: orders
            constraintName: ck_orders_quantity_positive
            checkConstraint: "quantity > 0"
```

**Compatibility note:** Specific change types supported by Liquibase can depend on edition, version, and database; `addCheckConstraint` is not uniformly available across all Liquibase versions. When using a version without it, you can create the check constraint using a PostgreSQL-appropriate SQL change type. This YAML sample **illustrates structure**, not a guarantee to run on every Liquibase edition.

An alternative using SQL inside the changeSet:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-check"
      author: "platform-team"
      changes:
        - sql:
            sql: |
              ALTER TABLE orders
              ADD CONSTRAINT ck_orders_quantity_positive
              CHECK (quantity > 0);
```

The two V2 examples above are **alternatives**; do not apply both to the same schema or you will create duplicate constraint names.

### 7.2. History and Identification

Liquibase records executed changeSet metadata in `DATABASECHANGELOG`, with fields such as `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `ORDEREXECUTED`, `MD5SUM`, and `EXECTYPE` depending on version/DB. `DATABASECHANGELOGLOCK` provides locking to prevent multiple processes from modifying the schema concurrently.

A test can:

- Run the changelog on a fresh PostgreSQL instance and verify applied changeSets by ID/author/file.
- Seed data on an older version, then run the new changelog and verify data remains intact.
- Validate/reconcile changeSets/checksums.
- Inspect the actual schema via `information_schema` or PostgreSQL catalogs.
- Boot Spring Boot + Liquibase and test the API after migration.

Do not simply assert a hardcoded row count in `DATABASECHANGELOG` if the project uses contexts/labels, `runOnChange` changeSets, or callbacks. What matters is that **the required changeSets executed properly without error**.

### 7.3. `runOnChange` and `runAlways` Are Not Equivalent to Versioned Migrations

Liquibase offers options like `runOnChange` or `runAlways`. They are useful in specific situations, but can cause changeSets to re-execute. Never use them for a non-idempotent backfill and assume it behaves like a single-execution versioned migration.

**Decisions matter more than tools:** every schema object or data change needs a transparent history, a strategy for testing from older versions, and clear ownership.

## 8. Fresh Installs and Upgrades Require Different Datasets

### 8.1. Fresh Install Test

```text
Clean PostgreSQL
  -> migrations V1, V2, V3
  -> current schema
  -> Spring Boot context + HTTP API
  -> verify response, DB, and outbox
```

Well-suited for every pull request because it catches missing migrations, SQL syntax errors, undeclared dependencies, or broken Flyway/Liquibase configurations on the real engine.

### 8.2. Upgrade Test

```text
Clean PostgreSQL
  -> migrate to old version (V1)
  -> create representative data per old schema
  -> apply pending V2/V3
  -> verify legacy data, constraints, indexes, and new API
```

Well-suited when schema changes affect existing rows, defaults, backfills, nullability, uniqueness, foreign keys, enums, or data types.

### 8.3. Don't Test Only the Immediately Preceding Version

If production runs multiple deployed versions, a matrix may be needed:

| Starting Point | Target | Goal |
| --- | --- | --- |
| Empty database | V3 | Fresh install |
| V1 with valid data | V3 | Traverse V2+V3, preserve data |
| V2 with realistic data | V3 | Upgrade from latest prior release |
| V1 with data violating V2 rules | V3 | Fail diagnostically or execute planned backfill |
| V2 with large data volume | V3 | Verify locking, duration, and backfill performance |
| V2 during rolling deployment | V3 with old/new app | Compatibility between code and schema during rollout |

You do not need to run every path on every commit if too expensive. Run **fresh install** on PRs and high-risk **upgrade matrix** jobs in a dedicated pipeline; never ignore paths that exist in production.

### 8.4. Expand–Migrate–Contract

In rolling deployments, migrations must remain temporarily compatible with multiple application versions:

```text
EXPAND:
  Add nullable columns/tables or new structures without breaking old code.

MIGRATE:
  Backfill/shift reads and writes, verify data and application.

CONTRACT:
  Remove old paths once no dependent instances/consumers remain.
```

For example, do not rename the `status` column and drop the old column in one step while old-version pods are still running. Testing the new schema solely with the new application does not prove old pods keep working during rollout. If rolling rollout is a deployment requirement, separate compatibility tests against exact app/schema version pairs are required.

## 9. Checking Legacy Data Before Adding Constraints

### 9.1. When `CHECK(quantity > 0)` Encounters Old Rows

In V1, `quantity INTEGER NOT NULL` still allowed `quantity=0`. If production contains such rows, V2:

```sql
ALTER TABLE orders
    ADD CONSTRAINT ck_orders_quantity_positive
    CHECK (quantity > 0);
```

may fail due to legacy rows violating the constraint. PostgreSQL **will not automatically rewrite business data** to satisfy a CHECK constraint.

Three business-driven approaches must be decided:

1. **Block deployment and clean data first:** report violating rows and execute an approved runbook/backfill.
2. **Principled backfill:** e.g., mark invalid orders/cancel per policy rather than arbitrarily setting `quantity=1`.
3. **Phased migration:** add the constraint using PostgreSQL mechanisms like `NOT VALID` when suitable, fix legacy rows, then run `VALIDATE CONSTRAINT`; understand enforcement scope for new vs. existing rows.

Do not add `NOT VALID` and claim all historical data is protected. A validation step or equivalent check is required when that is the goal.

### 9.2. Negative Test for Legacy Data

Isolate a test with a **separate** PostgreSQL container/schema:

1. Run V1.
2. Insert an order with `quantity=0` (allowed by V1).
3. Attempt to upgrade to V2.
4. Expect the migration to **fail** or execute the designed data-handling step.
5. Inspect the error/diagnostics without altering history to force a pass.
6. Do not reuse this database for success tests if the failed migration left a broken state.

This tests an **intentional failure mode**, not an everyday fresh install.

### 9.3. Backfills Need an Independent Oracle

If `currency` is added with default USD, that relies on the business rule "all legacy orders used USD." Otherwise, the migration may run smoothly while producing **semantically wrong data**. An upgrade test should include pre-V2 fixtures covering realistic cases (region, legacy type, status) and expected currencies per business rule tables.

**"Migration SQL succeeded" is different from "data migration is correct."**

## 10. Ordering, Checksums, and History: Errors CI Must Catch

| Situation | Symptom | Correct Handling |
| --- | --- | --- |
| V2 missing from artifact | V1, V3 may fail requirements; history/version gap | Fail chain test, fix packaging/source |
| V2 added after environment is already at V3 | Out-of-order or mismatch per policy | Analyze strategy; do not blindly enable `outOfOrder` |
| Already-applied V1 content edited | Checksum mismatch / validation fail | Create a new migration or follow an approved history-remediation workflow |
| Two scripts share the same version | Conflict when scanning migrations | Fix naming/versioning before deploy |
| Database has schema but no history | Tool treats it as a non-empty unmanaged schema | Controlled baseline; do not auto-baseline every database |
| Wrong `locations` | Migrations not found or wrong directory read | Check classpath/packaging/profile |
| Using only H2 in tests | PostgreSQL migration SQL may be invalid on H2 | Use PostgreSQL Testcontainers |
| Hibernate `ddl-auto=update` enabled | Schema modified outside migration history | Keep migrations as source of truth, validate ORM |
| Migration runs with an under-privileged user | DDL fails while application user can still SELECT old tables | Separate migration permissions and diagnose errors |
| Database uses a different schema/`search_path` | History in schema A, tables in schema B | Verify connection/`current_schema` and Flyway/Liquibase targets |
| CI runs in parallel against one shared schema | Contention over DDL/history/fixtures | Separate DB/schema, or clear locking/ownership |
| Repeatable script is not idempotent | Reruns corrupt data | Design safe repeatable scripts or use versioned migrations |
| Checksum differs due to build resource filtering | Passes locally, fails in CI | Deterministic packaging, do not alter deployed scripts |
| Migration fails but test auto-repairs/cleans | Masks real failure signal, risks data loss | Fail with diagnostics and fix root cause |

### 10.1. Do Not Infer Ordering from History Row Count

In Flyway, `installed_rank` indicates installation order and `version` indicates versioned migration version; repeatable scripts may have `version = NULL`. Liquibase has its own storage/identification. Therefore tests should:

- Assert that **required versions/changeSets** succeeded.
- Check ordering when the goal is upgrade sequencing.
- Never assume "history row count = SQL file count" as a universal rule.
- Never reuse a Flyway history query for Liquibase without adapting the model.

### 10.2. Do Not Automatically Enable Out-of-Order to Fix Errors

An organization may intentionally permit inserting a migration at a lower version than already released, but this requires policy and dedicated testing. If V2 is added when the database already has V3, enabling `outOfOrder=true` without analyzing impact can make histories diverge across environments.

**Usual safe practice:** released versioned migrations are not arbitrarily inserted or altered; add a new migration with a higher version and evaluate data compatibility.

## 11. Transactions, Partial Failures, and Recovery

### 11.1. Transactional DDL Does Not Behave the Same Everywhere

PostgreSQL supports transactions for many common DDL operations, though not every operation or tool can run inside the same transaction. For instance, certain special index creation modes have different transaction constraints; mixed SQL scripts may hit limits.

Therefore, distinguish:

- **Migration transaction:** are DDL/DML within a step rolled back atomically on error?
- **Business transaction:** does the service commit both `orders` and `outbox_events` together?
- **Test transaction:** what operations does JUnit rollback cover, and could it mask deployment errors?

Never assume "PostgreSQL supports transactional DDL" means **an entire multi-file chain** commits or rolls back as a single transaction. Grouping multiple migrations into one transaction depends on database capabilities, SQL statements, and tool configuration.

### 11.2. How to Test Failure Recovery in a Controlled Way

In a dedicated test database, you can:

1. Run valid V1.
2. Create an intentionally failing V2 migration inside a **test-only migration fixture set**.
3. Call migrate and assert the tool reports an error.
4. Verify schema/history state matches the engine/tool's rollback behavior.
5. Fix the root cause in a **separate test path** and demonstrate recovery per runbook.

Never put an intentionally broken migration onto **the production migration classpath** or alter a released V2 to experiment, as that breaks all fresh-install tests. In this lesson we do not create test fixture migrations outside the assigned Markdown files; the steps above guide test authoring in a project.

### 11.3. Multiple Application Instances Starting Concurrently

When multiple application instances connect to the database and run migrations simultaneously, Flyway/Liquibase apply database/tool-specific locking/coordination. Still, timeouts, killed processes, or incorrect DB permissions can cause failures. A migration concurrency integration test should have:

- A dedicated test database/schema.
- Two runners with compatible migration versions.
- An explicit wait timeout.
- Final assertions that only one valid history chain exists and the schema is correct.
- Never test against shared staging/production without explicit authorization and a recovery plan.

In many production architectures, teams run a dedicated migration job prior to application rollout to reduce DDL contention at startup. That should also be reflected in CI.

### 11.4. Rollback Does Not Mean Recovering Lost Data

Liquibase rollback scripts or tool undo/recovery mechanisms have limits. If a migration ran `DROP COLUMN` containing data, recreating an empty column **does not restore old values**. Recovery procedures may require backups/snapshots, point-in-time recovery, and a deployment plan.

Tests should prioritize **data preservation and forward recovery** first; never treat rollback commands as default insurance for destructive changes.

## 12. CI: Organizing the Test Suite by Risk and Cost

### 12.1. Recommended Verification Tiers

| CI Tier | Environment | Checks | Suggested Cadence |
| --- | --- | --- | --- |
| Migration scan/validate | Migration resources and relevant metadata | Naming, versions/checksums, valid scripts per tool capabilities | Every PR |
| Fresh-install DB integration | Fresh PostgreSQL Testcontainers | Full chain + schema/constraints/history | Every significant PR |
| API integration | Spring Boot + real PostgreSQL | Migrations complete before HTTP; persistence/transactions correct | Every PR per suite |
| Staged upgrade | V1/V2 fixture with data → latest | Data preservation, backfill, new rules | When schema/data changes |
| Negative/recovery | Isolated test DB | Legacy data constraints, migration failure and diagnostics | Risk-based, nightly, or release |
| Rolling compatibility | Old/new app and phased schema | Does not break older instances/consumers | For non-simultaneous rollouts |
| Performance/lock | Database with substantial data | DDL locks, migration duration, resources | Before heavy changes |
| Messaging integration | DB + outbox + Kafka Testcontainers | Events published/consumed with right semantics | When messaging boundary changes |

This is an **organizational suggestion**, not a mandatory checklist requiring every team to run the full suite on every commit. The goal is balancing **CI speed** against real risk boundaries.

### 12.2. Declaring Integration Test Tasks

If a project suffixes integration test classes with `IT`, Gradle must actually discover them. An illustrative command:

```powershell
./gradlew test --tests "*OrderMigrationChainIT"
```

This command only works when the class belongs to the configured source set and test task without exclusions. Many repositories use a separate `integrationTest` task; in that case run the task defined by the project build. Never conclude tests ran merely because test compilation succeeded.

### 12.3. Shared Container vs. Fresh Container?

- A fresh PostgreSQL container per **test class** tests the chain from a clean state and reduces cross-test interference.
- Sharing a container reduces startup cost, but requires a **separate database/schema** per test group or a reset strategy with clear ownership.
- A `static @Container` in JUnit typically lives per class; Spring TestContext may cache the context longer. If a datasource in a cached context points to a stopped container, subsequent classes may fail with `Connection refused`. Use `@DirtiesContext(AFTER_CLASS)` for per-class containers, or manage shared lifecycle consistently.
- Never use `Flyway.clean()` or `TRUNCATE ... CASCADE` on a shared DB just for fixture cleanup; if a reset is needed, destroy only the suite-owned container/schema.

### 12.4. Readiness and Timeouts

PostgreSQL opening its port does not mean migrations have finished. The API should only be considered ready when the schema can serve the expected version. Tests should wait via lifecycle/tool readiness rather than fixed `Thread.sleep` delays.

If the scenario also involves a Kafka relay or consumer, an outbox row does not prove the projection has converged. A separate messaging test with deadlines and isolated topics/groups/correlation IDs is required.

### 12.5. Reporting Failures

A useful migration-chain failure report should record:

```text
Starting schema version: V1
Target version: V3
Migration tool: Flyway (or Liquibase)
Database engine: PostgreSQL test container
Failed migration: V2__add_currency_and_quantity_check.sql
Category: checksum / syntax / data constraint / connection / lock
Fixture key: requestId=<safe test UUID>
Schema target: public
Evidence: migration history + constrained SQL result
Sensitive data: redacted
```

Do not log passwords, access tokens, or payloads containing personal data. When investigating root cause, separate **script/schema errors** from **DB permissions/container/CI runner errors** and post-migration business errors.

## 13. Common Misconceptions

### 13.1. "The Table Exists, So the Migration Passed"

A table having the right name does not prove constraints, indexes, history, checksums, or backfilled data are right. You need at least **history + schema + data + application behavior** within scope.

### 13.2. "Hibernate Validate Is Enough"

`ddl-auto=validate` can catch certain entity mapping mismatches, but does not generate migrations and does not necessarily inspect every index, foreign key, view, trigger, or data transformation. It complements Flyway/Liquibase rather than replacing them.

### 13.3. "Fresh Database Passes, So Production Upgrade Will Pass"

An empty database has no legacy rows. A new constraint can fail on old data, or defaults/backfills can introduce semantic bugs. Staged upgrade tests with representative data are required.

### 13.4. "If Migration Fails, Just Run Repair/Clean"

`repair`/`clean`/`clearCheckSums` can hide error signals or destroy data. CI should fail and report the root cause; modifying history requires a dedicated workflow, not an automatic fallback branch.

### 13.5. "V1 Can Be Edited to Keep Things Tidy"

Once V1 has run on a shared database, editing it can cause old and new environments to have different checksums/schemas. Normally, a new version must be created for additional changes.

### 13.6. "Repeatable Migrations Are Like JUnit Seed Fixtures"

Repeatable scripts serve database objects or logic that can update by checksum. JUnit fixtures must be tied to test cases with explicit ownership and cleanup. Never put random test orders/customers in the application's repeatable migrations.

### 13.7. "Migration Done Means Outbox Sent to Kafka"

V3 only creates the table; the service must still write events in a transaction, the relay must publish via the broker, and the consumer must process them. Those are three distinct boundaries.

### 13.8. "Using Flyway and Liquibase Together Is Safer"

Two tools modifying the same schema can duplicate changes and create competing histories. Only use them simultaneously with explicit ownership separation or a verified tool-migration plan.

### 13.9. "Running Migrations in Every Test's `@BeforeEach` Provides Great Isolation"

Do not repeatedly reapply the full versioned migration chain on the same existing schema. Use a fresh container/schema for fresh installs or separate fixtures on an already-migrated schema. Migrations and fixtures have different lifecycles.

## 14. Exercise: Testing a Migration Chain for the Enrollment Service

**Context:** A learning platform has `POST /enrollments`, Spring Boot, PostgreSQL, and a transactional outbox.

Design three steps:

```text
V1: courses(id, capacity), enrollments(id, learner_id, course_id)
V2: add enrollment.state; UNIQUE(learner_id, course_id);
    add seats_reserved, CHECK(seats_reserved >= 0)
V3: create outbox_events for EnrollmentCreated
```

### 14.1. Tasks

1. Create V1, V2, and V3 migrations in Flyway **or** equivalent changeSets in Liquibase.
2. Write a fresh-install test running the full chain on fresh PostgreSQL, verifying tables, unique constraint, CHECK, and history.
3. Write a staged upgrade: run V1, create a valid course and enrollment, then upgrade to V3. Verify the legacy enrollment remains and receives the right state/default per contract.
4. Add a negative upgrade test where V1 contains two enrollments with a duplicate `(learner_id, course_id)` pair. How should V2 handle them?
5. Start Spring Boot against the migrated database and send a real `POST /enrollments` request; assert enrollment + outbox transaction rows.
6. Propose a deployment approach if an older app version still writes enrollments without `state`.
7. Explain why the existence of `outbox_events` does not mean a Kafka consumer has processed the event.
8. Design cleanup scoped by `courseId`/`requestId` instead of truncating a shared database.

### 14.2. Expected Evidence Matrix

| Scenario | Action | Expected Result |
| --- | --- | --- |
| Fresh install | Empty DB → V1, V2, V3 | Complete history, valid tables and constraints |
| Valid upgrade | V1 → seed enrollment → V2, V3 | Legacy enrollment preserved; state/backfill correct |
| Upgrade with duplicates | V1 contains duplicate → V2 | Diagnostic failure or verified deduplication plan |
| Repeat migration | Invoke migrate/update again | Versioned effects are not duplicated |
| Successful API call | POST through real server post-migration | Correct HTTP status; enrollment + outbox committed |
| Rejected API call (full) | POST to full course | No new enrollment/outbox; seat count unchanged |
| Event published | Run real relay + Kafka | Kafka record matches schema and correlation ID |
| Consumer updates projection | Publish/consume completes | Read model converges accurately via polling |

### 14.3. One Approach for Upgrade Data

When adding `UNIQUE(learner_id, course_id)` while legacy data contains duplicates, **never arbitrarily delete one of the rows**. Business rules are needed to decide which record is authoritative, transition states, or merge related data. The migration plan can:

1. Detect duplicate groups and produce a report.
2. Execute an approved remediation step with clear row-retention criteria.
3. Add the unique constraint once data complies.
4. Re-verify enrollment state and referencing tables/events.

A SQL query to detect duplicates during analysis:

```sql
SELECT learner_id, course_id, COUNT(*) AS duplicate_count
FROM enrollments
GROUP BY learner_id, course_id
HAVING COUNT(*) > 1;
```

This query only **detects** conflicts; it should not be treated as complete deduplication logic.

### Self-Assessment Questions

1. **Why is the migration-history table insufficient to prove the schema is right?** Because the database could have been altered manually, or the migration might not reflect business invariants properly.
2. **Why must tests seed data before running V2?** To test the real upgrade path and verify legacy data preservation/transformation.
3. **What happens if a deployed V1 is edited?** Checksum mismatches can occur, along with schema divergence between old and new environments.
4. **How do repeatable migrations differ from versioned ones?** They can re-execute based on checksum/tool semantics, so their contents must be safe to rerun.
5. **Why should Flyway `repair` not be an automated CI step?** Because it can mask history discrepancies instead of fixing the root cause.
6. **Why do integration tests need real PostgreSQL instead of H2?** Because dialects, DDL, constraints, locks, and data types may differ.
7. **Does JUnit's `@Transactional` roll back an HTTP server transaction?** No, when the HTTP request runs in a separate server thread/transaction.
8. **Why does V3 creating an outbox table not prove Kafka?** Because table creation, event writing, and broker/consumer processing are separate steps.
9. **Why are staged tests with invalid data needed?** To verify safe failure or planned backfill behavior prior to deployment.
10. **Why shouldn't multiple migration runners share one test database?** It risks schema/history races and deleting each other's data.

## 15. Pre-CI Checklist for Migration-Chain Tests

- [ ] I use **the exact target database engine/dialect** (e.g., PostgreSQL Testcontainers).
- [ ] Versioned migrations/changelogs are source-controlled with consistent ordering.
- [ ] Fresh-install tests start from a genuinely clean database, without relying on pre-existing tables.
- [ ] Staged-upgrade tests create a **real** older schema state and seed data before applying newer versions.
- [ ] I verify legacy data is preserved or backfilled according to authoritative rules.
- [ ] Migration history and checksums/changeSets are verified, but **do not** replace schema checks.
- [ ] Critical constraints, indexes, foreign keys, and defaults are verified against the real database.
- [ ] I include negative tests for legacy data violating new constraints on risky changes.
- [ ] Released scripts are never edited to bypass checksums; new changes get new versions/changeSets.
- [ ] Repeatable/`runOnChange` is used only when contents can be re-executed safely.
- [ ] No Hibernate `ddl-auto=create/update` or `schema.sql` hides real migrations in these tests.
- [ ] Spring Boot actually runs Flyway/Liquibase **before** services/repositories/APIs handle requests.
- [ ] Migration DataSource and application DataSource target the same expected schema/database, or permissions are separated intentionally.
- [ ] API tests verify HTTP behavior + committed data after migration, not just `contextLoads()`.
- [ ] Transaction/outbox tests do not infer Kafka receipt from outbox rows.
- [ ] I do not run `repair`, `clean`, baseline, or history deletion automatically to make CI pass.
- [ ] Spring context cache and Testcontainers lifecycles never leave pointers to stopped dependencies.
- [ ] Parallel tests have clear database/schema/fixture ownership; shared resources are never wiped.
- [ ] For rolling deployments, compatibility between legacy apps and the new schema is evaluated where needed.
- [ ] CI enforces timeouts, readiness checks, and failure reports distinguishing migration errors, legacy data errors, and infrastructure failures.
- [ ] Logs never expose passwords, tokens, PII, or production data.
- [ ] Test results clearly document the **fresh install**, **upgrade path**, **migration tool**, and **version range** verified.

## Key Takeaway

Migration testing does not stop at "the table exists." A reliable integration test suite must prove **the change chain from a clean database**, **upgrade paths from older versions containing data**, **valid history/checksums**, **valid post-migration constraints and data**, and **the real application working on that schema**. With Flyway or Liquibase, JUnit, and PostgreSQL Testcontainers, separate **staged-upgrade** tests from **Spring Boot fresh-start/API** tests, keep versioned migrations immutable, verify backfills using business oracles, and never edit history to hide errors. This forms the foundation for schemas, transactions, APIs, and messaging to coordinate safely across deployments and in CI.
