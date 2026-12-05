# Testing Migrations and Schema Versioning

A Spring Modulith application can run smoothly on a freshly initialized database, yet fail immediately when deployed against a two-year-old production database. Common causes include a migration adding a `NOT NULL` column without backfilling legacy rows, a new index failing due to duplicate legacy records, or an older application instance still querying a dropped column. Ordinary CRUD tests do not necessarily catch these flaws.

Conversely, merely seeing Flyway or Liquibase report “migration succeeded” is **not sufficient** to conclude the schema matches the module, business data is preserved, or multiple coexisting application versions can share the database safely. You must verify **schema history**, **upgrade paths from realistic legacy data**, **database constraints**, **consumer contracts**, and **deployment ordering**.

The lesson **“Testing Migrations and Schema Versioning”** belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. This module's goal is building proficiency in verifying architectural boundaries with `ApplicationModules`, module dependency rules, `@ApplicationModuleTest`, database/event/integration tests, and CI quality gates. Here we focus on migrations and schema versioning, while clarifying when a module's DDL change can accidentally break another module.

> **Core thesis:** Testing fresh schema creation and testing legacy schema upgrades are **two different experiments**. Both must run on an appropriate database engine, yet neither replaces application compatibility testing or data-preservation verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among **schema version**, **application version**, **migration script version**, **database engine version**, and **event contract version**.
2. Maintain a verifiable migration history with Flyway or Liquibase, understanding states and checksums in the history table.
3. Write **fresh migration** tests from an empty database and **upgrade migration** tests from an older version with committed data.
4. Verify backfills, `NOT NULL`, `UNIQUE`, `CHECK`, foreign keys, indexes, temporal data, and post-migration data-preservation invariants.
5. Distinguish **migration executes**, **application mapping works**, and **domain behavior works properly**.
6. Design **expand → migrate data → contract** migrations when multiple application versions may run concurrently.
7. Avoid migration collisions across application modules sharing a datasource and schema history.
8. Combine `@ApplicationModuleTest`, PostgreSQL/Testcontainers, `ApplicationModules.verify()`, event/integration tests, and CI.

## 2. What Does “Schema Version” Actually Mean?

In a multi-module application, the word “version” can refer to very different things:

| Version kind | Example | What it describes |
| --- | --- | --- |
| **Application release** | `shop-service 2.8.0` | The deployed codebase, dependencies, and configuration |
| **Database engine** | PostgreSQL 16 | Supported SQL features, transaction/isolation behavior, extensions |
| **Migration version** | Flyway `V2` | A managed schema/data change step |
| **Schema state** | Has column `expires_at`, index `idx_active_reservation_expiry` | Actual structural state of the database |
| **Migration history state** | `V1` succeeded, `V2` succeeded; checksums match | History of changes recorded by the migration tool |
| **Domain/event contract version** | `StockReservedV2` | Facts and semantics understood by consumers |

**There is no mandatory rule** that application version `2.8.0` must correspond to migration `V2.8.0`. One release can introduce multiple migrations; one migration can ship ahead of the code that depends on it.

Schema history is helpful yet **never absolute proof that the real schema matches expectations**. If someone edits a table manually outside migrations, the history table may still report the expected version. Therefore, combine **history validation** with **assertions against the actual schema**.

### 2.1. Signs of Schema Drift

**Schema drift** occurs when the actual database diverges from the structure assumed by managed migrations. Examples:

- An index was added manually in production yet is missing in the test database.
- A DBA altered a column type outside Flyway history.
- One environment applied `V3` while another sits at `V2`.
- An already-applied `V1` script was edited afterward, causing a checksum mismatch.
- Tests run `hibernate.hbm2ddl.auto=create` while production relies on migration DDL.

You cannot cure every drift by “adding an extra SQL snippet to a fixture.” Find the root cause and bring changes back into a reviewable, reproducible history.

## 3. Running Example: Inventory Adds Reservation Expiration

An e-commerce application has these application modules:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   └── ReserveStock.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockReservationEntity.java
│           └── StockReservationRepository.java
├── ordering/
│   ├── package-info.java
│   └── internal/PlaceOrderService.java
└── fulfillment/
    ├── package-info.java
    └── internal/StockReservedListener.java
```

`inventory` owns available stock and reservation holds. `ordering` invokes `InventoryReservations`; `fulfillment` handles published events. No other module may edit `stock_reservation` merely because tables sit in the same physical PostgreSQL instance.

**Change requirement:** in schema `V1`, a reservation has only `created_at` and `status`. Starting in `V2`, `ACTIVE` reservations must carry `expires_at` so expiration cleanup jobs can locate them quickly.

A migration plan might specify:

- For existing `ACTIVE` rows, backfill `expires_at = created_at + 15 minutes`.
- For `RELEASED` rows, leave `expires_at = NULL` since they no longer carry an active hold window.
- Add a constraint: **an `ACTIVE` reservation must not lack `expires_at`**.
- Add a partial index to speed up finding due `ACTIVE` reservations.

The `15 minutes` backfill rule is an **illustrative domain decision**—never copy it to production unless product policy permits it. Some systems require reading the configured expiration policy at creation time, inspecting historical records, or running a dedicated conversion process.

### 3.1. Permitted Dependency Flow

```mermaid
flowchart LR
    O["ordering"] -->|"ReserveStock"| A["inventory::reservations"]
    A --> I["Inventory internal services"]
    I --> D[("inventory_stock<br/>stock_reservation")]
    M["Flyway V1 → V2"] --> D
    F["fulfillment"] -->|"import event DTO"| E["inventory::events"]
    I -->|"publish StockReserved"| E
```

In the Java graph, Fulfillment **depends on Inventory's public event type**. At runtime, Inventory **emits events** toward Fulfillment. Migrations belong to Inventory's data responsibilities and never grant Ordering or Fulfillment direct repository access.

## 4. Defining `V1`: Legacy Schema Requiring Upgrade

Assume production uses PostgreSQL and Flyway with an illustrative migration set:

```text
src/main/resources/
└── db/migration/
    ├── V1__create_inventory.sql
    └── V2__add_reservation_expiry.sql
```

These are **two sample filenames for a small application**. In a real application with existing migrations, pick an unused version in the **same Flyway schema history**—never create a new `V1` colliding with an existing version.

Contents of `V1__create_inventory.sql`:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_inventory_available_nonnegative
        CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT fk_stock_reservation_sku
        FOREIGN KEY (sku) REFERENCES inventory_stock(sku),
    CONSTRAINT ck_stock_reservation_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_stock_reservation_status
        CHECK (status IN ('ACTIVE', 'RELEASED'))
);
```

Notes:

1. `inventory_stock` models simple available stock; safe concurrent stock decrement belongs to service/SQL/transaction design and separate tests.
2. `stock_reservation` includes `request_id UNIQUE` to aid duplicate-request detection.
3. `ACTIVE`/`RELEASED` states reflect the **example's** contract without a full state history.
4. `TIMESTAMPTZ` targets PostgreSQL; testing this migration on H2 does not prove it works on PostgreSQL.
5. `created_at` must represent a true instant (UTC/offset semantics), never a local timestamp tied to a CI runner's timezone.

## 5. Defining `V2`: Expand, Backfill, and New Constraint

Contents of `V2__add_reservation_expiry.sql`:

```sql
-- 1) EXPAND: add nullable column so legacy rows remain valid.
ALTER TABLE stock_reservation
    ADD COLUMN expires_at TIMESTAMPTZ;

-- 2) BACKFILL: only ACTIVE reservations need an expiration time.
UPDATE stock_reservation
   SET expires_at = created_at + INTERVAL '15 minutes'
 WHERE status = 'ACTIVE'
   AND expires_at IS NULL;

-- 3) ENFORCE: every ACTIVE reservation must have expires_at.
ALTER TABLE stock_reservation
    ADD CONSTRAINT ck_active_reservation_expiry
    CHECK (status <> 'ACTIVE' OR expires_at IS NOT NULL);

-- 4) SUPPORT QUERY: speed up finding ACTIVE reservations by expiry.
CREATE INDEX idx_active_reservation_expiry
    ON stock_reservation(expires_at)
    WHERE status = 'ACTIVE';
```

This migration runs on both a fresh database after `V1` **and** a `V1` database containing historical rows. However, **SQL executability** is only the first condition; tests must also verify:

- Legacy `ACTIVE` rows are backfilled per policy.
- Legacy `RELEASED` rows retain `expires_at = NULL`.
- `reservation_id`, `request_id`, `sku`, `quantity`, `status`, and `created_at` are preserved unchanged.
- The new constraint rejects writing `ACTIVE` without an expiry.
- The partial index actually exists with the expected name and definition.
- Inventory's new write path sets `expires_at` for new `ACTIVE` reservations rather than relying on legacy backfill.

### 5.1. Why Not Add `NOT NULL` Directly?

If `V1` already contains legacy rows, the command:

```sql
-- Anti-pattern if no backfill or valid business default exists.
ALTER TABLE stock_reservation
    ADD COLUMN expires_at TIMESTAMPTZ NOT NULL;
```

fails immediately on existing rows or forces an inappropriate default value. Under the rules above, `RELEASED` is valid with an empty `expires_at`, so column-wide `NOT NULL` is also **domain-incorrect**. A conditional constraint fits better.

### 5.2. Why Is an Index Not Enough to Enforce the Rule?

`idx_active_reservation_expiry` accelerates queries, yet **does not** guarantee an Active reservation carries an expiry. That is the constraint's job. Furthermore, an index existing does not prove the query planner will choose it or that production performance meets SLAs; realistic data shapes and statistics are needed for performance tests/benchmarks.

### 5.3. Prerequisites Before Deploying `V2`

1. Finalize policy for historical reservations.
2. Audit dirty data in `V1`: unexpected statuses, null/out-of-range timestamps, duplicates.
3. Determine whether older application instances still `INSERT` `ACTIVE` without `expires_at` while running alongside the new release.
4. During rolling/blue-green deployments, **never apply the new constraint too early** while old code can still write under the old schema.
5. Evaluate bulk `UPDATE` cost, lock duration, and impact on production traffic.

This `V2` example suits **an atomic migration while the app is stopped or no old writers remain**. For zero-downtime deployments, split phases as covered in the expand–contract section.

## 6. How Does Flyway Remember Schema Versions?

Flyway maintains a schema history table, usually `flyway_schema_history` by default. Typical columns include version, description, script, checksum, execution timestamp, and success/failure outcome per engine capabilities.

Conceptual model:

```text
Empty database
   |
   +-- V1__create_inventory.sql
   |      -> tables + constraints
   |      -> record V1 history
   |
   +-- V2__add_reservation_expiry.sql
          -> column + backfill + check + index
          -> record V2 history
```

On restart against an already-migrated database:

- Flyway compares applied migrations against available migrations.
- Successfully applied versions are normally not re-executed.
- Checksums detect **post-hoc edits to already-applied versioned scripts**.
- Pending migrations execute according to version/ordering policy.

### 6.1. Migration Versions Differ from Deployment Versions

`V1` and `V2` are **Flyway versions**, not Java module versions or lesson numbers. A service release might deploy `V2` before enabling code that relies on `expires_at`, and a subsequent release might retire legacy code support.

### 6.2. Checksum Validation Is Essential Yet Insufficient

If a developer modifies a `V1` script already applied to production:

```text
Original V1 → checksum A
V1 in repository today → checksum B
```

Validation reports a mismatch. Standard practice is **never editing deployed history scripts**; add a new intentional migration instead. Never run `repair()` automatically in CI to “make the mismatch vanish”: repair updates history metadata per policy and **never transforms the real schema into the desired state**.

### 6.3. `validate`, `migrate`, `info`, `clean` Serve Different Purposes

| Flyway command/API | Purpose | Notes |
| --- | --- | --- |
| `migrate()` | Applies pending migrations per configuration | Does not prove business invariants still hold |
| `validate()` | Checks consistency between history and resolved migrations | Not a full diff of all tables/indexes |
| `info()` | Reports recognized migration statuses/versions | Reflects only configured locations/history |
| `repair()` | Repairs certain migration metadata/states per Flyway rules | **Never** run automatically to mask checksum mismatches |
| `clean()` | Drops all objects in configured schemas | **Dangerous**; use deliberately only on dedicated test DBs |

On shared, staging, or production databases, **never** use `clean()` as a fixture reset. With Testcontainers, starting a fresh database per scenario is clearer and safer.

## 7. Setting Up a Real PostgreSQL Test Environment

When production uses PostgreSQL and migrations include `TIMESTAMPTZ`, partial indexes, and PostgreSQL SQL syntax, test on real PostgreSQL—such as via Testcontainers.

Typical required dependencies (align versions via the project's BOM):

- Spring Boot starter test, Spring Modulith test starter.
- PostgreSQL JDBC driver and Spring JDBC/JPA when testing services/repositories.
- Flyway Core and the database support module matching your Flyway version.
- Testcontainers JUnit Jupiter + PostgreSQL.
- Spring Boot Testcontainers integration if using `@ServiceConnection` (Spring Boot 3.1+).
- A Docker-compatible container runtime locally and in CI.

Avoid mixing Maven/Gradle versions copied from articles targeting different Spring Boot generations. API imports, Flyway database modules, and test connection wiring must match your actual dependencies.

### 7.1. Illustrative Boot Configuration

```properties
# Test profile; illustrative only, adapt to your project's test resources.
spring.flyway.enabled=true
spring.flyway.locations=classpath:db/migration
spring.jpa.hibernate.ddl-auto=validate
```

Explanation:

- Flyway is the **sole creator/upgrader of schemas**.
- Hibernate `validate` catches certain entity–schema drifts without creating tables that produce false-green tests.
- Hibernate's `validate` **differs** from `Flyway.validate()`: the former checks ORM mappings; the latter checks migration history metadata.
- Never enable `ddl-auto=create-drop` when testing Flyway-created schemas.

### 7.2. A Test Class Booting PostgreSQL

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryFreshSchemaTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // The @Test methods in the next section use Flyway + JdbcTemplate.
}
```

This is a **configuration skeleton**, without assertions yet. `@ServiceConnection` wires the container into Spring Boot's datasource in supported versions; it does not write migrations, seed fixtures, or validate versions. `postgres:16-alpine` is an example pinning major version: match version, extensions, and collation close to production.

If your project does not use `@ServiceConnection`, configure datasource properties via `@DynamicPropertySource`. Do not wire both mechanisms in conflicting ways.

## 8. Test 1 — Building a Fresh Database from All Migrations

A **fresh migration test** answers:

> Given an empty PostgreSQL database and the current migration set, can the application initialize a complete schema supporting the module?

With sample files `V1` and `V2`, Spring Boot/Flyway runs both when creating the context. Add assertions to the class from Section 7:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

// Place the following fields/methods INSIDE InventoryFreshSchemaTests.
@Autowired Flyway flyway;
@Autowired JdbcTemplate jdbc;

@Test
void freshDatabaseReachesExpectedMigration() {
    // Assumes test fixtures contain only the example's V1 and V2.
    flyway.validate();
    assertThat(flyway.info().current().getVersion().getVersion())
        .isEqualTo("2");

    Integer columnCount = jdbc.queryForObject("""
        SELECT count(*) FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'stock_reservation'
          AND column_name = 'expires_at'
        """, Integer.class);

    Integer indexCount = jdbc.queryForObject("""
        SELECT count(*) FROM pg_indexes
        WHERE schemaname = 'public'
          AND indexname = 'idx_active_reservation_expiry'
        """, Integer.class);

    assertThat(columnCount).isEqualTo(1);
    assertThat(indexCount).isEqualTo(1);
}
```

**Limitation of this example:** asserting version `"2"` holds if the test DB resolves only these two migrations; in real multi-module apps, the latest system-wide version differs. Assert the **expected version for the full schema history** or check that a specific migration is applied rather than hardcoding `V2` as final.

`Flyway.validate()` throws if metadata is invalid. Queries against `information_schema` and `pg_indexes` only confirm **column/index existence**, not all of their attributes.

### 8.1. Inspect Properties, Not Just Names

A column named `expires_at` existing does not guarantee:

- It has the required `TIMESTAMPTZ` type.
- Constraint `ck_active_reservation_expiry` was created.
- The partial index has the exact predicate.
- Values were backfilled accurately.

Add assertions against `information_schema`, PostgreSQL catalogs, and **actual constraint rejections on invalid writes**. Those checks often matter more than a plain index-name check.

### 8.2. Testing Migration Tool Idempotency

Once all versions are applied, invoking `migrate()` again with the same config should apply zero additional migrations. You can verify the result or history state after a second run.

**Do not confuse runner idempotency** with re-running raw SQL files manually: a `CREATE TABLE` without `IF NOT EXISTS` fails if run twice manually, yet Flyway **does not** re-run versions already recorded as successful. Never scatter `IF NOT EXISTS` everywhere just to mask drifted history.

## 9. Test 2 — Upgrading from `V1` Already Containing Data

A fresh migration runs `V1` then `V2` on a database with **zero reservations**. It never exercises historical data backfilling. That is why an **upgrade migration test** is necessary.

### 9.1. Exact Input Scenario

Before running `V2`:

```text
inventory_stock:
  SKU-01, available = 8

stock_reservation (V1 schema):
  R-A, status ACTIVE,   created_at = 2026-01-01T10:00:00Z
  R-B, status RELEASED, created_at = 2026-01-01T08:00:00Z
```

After running `V2`:

```text
R-A.expires_at = 2026-01-01T10:15:00Z
R-B.expires_at = NULL
2 reservations still exist with original ID/request/SKU/quantity
Schema history: V1 + V2 applied successfully
```

Tests must ensure **only `V1` is applied prior to seeding**, and only then upgrade to `V2`. If Spring Boot auto-migrates to the latest version before seeding, the test no longer reproduces a production upgrade.

### 9.2. Separating Upgrade Tests from Boot Auto-Migration

A well-controlled approach uses a **standalone JUnit/Testcontainers test** driving Flyway in two explicit stages. The example below uses **the exact production migration resources** against a PostgreSQL container:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class InventoryUpgradeMigrationTests {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void upgradesExistingReservationsFromV1ToV2() {
        var datasource = new DriverManagerDataSource(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword()
        );
        var jdbc = new JdbcTemplate(datasource);

        // STAGE 1: fresh database, but migrate ONLY up to V1 schema.
        Flyway v1 = Flyway.configure()
            .dataSource(datasource)
            .locations("classpath:db/migration")
            .target("1")
            .load();
        v1.migrate();

        // Precondition: data matching the EXACT V1 schema.
        jdbc.update("""
            INSERT INTO inventory_stock(sku, available)
            VALUES ('SKU-01', 8)
            """);
        jdbc.update("""
            INSERT INTO stock_reservation
              (reservation_id, request_id, sku,
               quantity, status, created_at)
            VALUES
              ('00000000-0000-0000-0000-000000000101',
               '00000000-0000-0000-0000-000000000201',
               'SKU-01', 2, 'ACTIVE', '2026-01-01T10:00:00Z'),
              ('00000000-0000-0000-0000-000000000102',
               '00000000-0000-0000-0000-000000000202',
               'SKU-01', 1, 'RELEASED', '2026-01-01T08:00:00Z')
            """);

        // STAGE 2: apply all remaining pending migrations.
        Flyway latest = Flyway.configure()
            .dataSource(datasource)
            .locations("classpath:db/migration")
            .load();
        latest.migrate();
        latest.validate();

        Integer activeDeltaSeconds = jdbc.queryForObject("""
            SELECT EXTRACT(
                EPOCH FROM (expires_at - created_at)
            )::int
            FROM stock_reservation WHERE status = 'ACTIVE'
            """, Integer.class);
        Boolean releasedExpiryIsNull = jdbc.queryForObject("""
            SELECT expires_at IS NULL
              FROM stock_reservation WHERE status = 'RELEASED'
            """, Boolean.class);
        Integer rows = jdbc.queryForObject(
            "SELECT count(*) FROM stock_reservation",
            Integer.class
        );

        assertThat(activeDeltaSeconds).isEqualTo(15 * 60);
        assertThat(releasedExpiryIsNull).isTrue();
        assertThat(rows).isEqualTo(2);
        assertThat(latest.info().current().getVersion().getVersion())
            .isEqualTo("2");
    }
}
```

**Test assumptions:**

- `db/migration` in the test contains only the **sample V1 and V2**; in real apps with more versions, adjust target stages and expected versions.
- No Spring Boot auto-migration runs concurrently because this is a standalone JUnit/Testcontainers class.
- The container starts a fresh database with no leftover state from other tests.
- Flyway and the JDBC driver match the PostgreSQL version.
- `jdbc.update(...)` calls run outside a Spring-managed transaction and commit prior to `latest.migrate()`.
- `V2` is genuinely the production migration under test, not a “simplified” test-only script.

With complex version schemes (`V2026.11.26.1`, etc.), replace `"1"` and `"2"` with the exact target versions. Never run `target("1")` on an existing production database; this example is strictly for ephemeral test databases.

### 9.3. Which Assertions Are Still Missing?

The test above verifies backfilling two basic statuses. For greater thoroughness:

1. Assert `reservation_id`, `request_id`, `sku`, `quantity`, and `created_at` remained untouched.
2. Assert `inventory_stock.available` still equals `8`.
3. Assert the new constraint rejects `ACTIVE` missing `expires_at`.
4. Assert `RELEASED` with `expires_at = NULL` remains valid.
5. Assert queries for expired `ACTIVE` rows return expected results.
6. Inspect the index predicate when query paths and performance matter.
7. Include multiple tenants/warehouses/statuses representing realistic historical data if applicable.

**Key insight:** “Upgrade SQL ran without error” is only a necessary condition; **preserving data semantics** is the sufficient condition at the domain level.

## 10. Testing Constraints After Migration

One way to verify `V2`'s rules is attempting invalid writes on the migrated database.

### 10.1. Inserting `ACTIVE` Without Expiry Must Fail

```java
@Test
void activeReservationWithoutExpiryIsRejected() {
    assertThatThrownBy(() -> jdbc.update("""
        INSERT INTO stock_reservation
          (reservation_id, request_id, sku,
           quantity, status, created_at, expires_at)
        VALUES
          ('00000000-0000-0000-0000-000000000103',
           '00000000-0000-0000-0000-000000000203',
           'SKU-01', 1, 'ACTIVE',
           '2026-01-01T11:00:00Z', NULL)
        """)).isInstanceOf(DataAccessException.class);
}
```

Required imports: `org.springframework.dao.DataAccessException` and `org.assertj.core.api.Assertions.assertThatThrownBy`. This is a **trimmed method**; place it in a test class with `JdbcTemplate jdbc`, `SKU-01` seeded, `V2` applied, and no enclosing test-managed transaction if you plan to query afterward without hitting PostgreSQL's aborted-transaction state.

If PostgreSQL rejects SQL inside an open transaction, that transaction stays aborted until rolled back. Roll back before re-reading postconditions, or let `JdbcTemplate` auto-commit individual statements in that test.

### 10.2. Inserting `RELEASED` Without Expiry Is Allowed

```sql
INSERT INTO stock_reservation
  (reservation_id, request_id, sku,
   quantity, status, created_at, expires_at)
VALUES
  ('00000000-0000-0000-0000-000000000104',
   '00000000-0000-0000-0000-000000000204',
   'SKU-01', 1, 'RELEASED',
   '2026-01-01T11:00:00Z', NULL);
```

Assert after the `INSERT` to prove the database accepts valid states. Never put an intentionally failing `INSERT` inside a shared seed script; it would break every unrelated test during setup.

### 10.3. New Constraints Must Also Match New Code

A `V2`-migrated database rejects inserting `ACTIVE` without `expires_at`. Schema tests can pass while **older JPA service code** unaware of the new column fails when creating reservations. Therefore, maintain `@ApplicationModuleTest` tests calling `InventoryReservations.reserve(...)` with the new implementation against the migrated DB; raw SQL tests alone do not verify the module's Java/JPA contract.

## 11. Verifying Data Preservation and Large-Scale Backfills

A migration can pass on two rows yet fail against production data containing millions of reservations, unusual timestamps, or legacy states.

### 11.1. Data Invariants Before and After Upgrade

| Invariant | Before upgrade | After upgrade |
| --- | --- | --- |
| Reservation count | `N` | Still `N`, unless migration explicitly changes counts per policy |
| `reservation_id` keys | Set `R` | No lost or duplicated IDs |
| `request_id` uniqueness | Enforced | Continues to be enforced |
| Total reserved quantity | `SUM(quantity)` | Never accidentally altered |
| `ACTIVE` reservations | Have `created_at` | Have `expires_at` per policy |
| `RELEASED` reservations | Lack expiry | Remain valid without bogus expiration |
| `inventory_stock.available` | Prior values | Unchanged when migration only adds expiry |

A test can snapshot **IDs and business column values** for a small dataset prior to migration, then compare afterward. Never check `COUNT(*)` alone: a buggy migration could drop one row and duplicate another while leaving total count unchanged.

### 11.2. Risk-Driven Fixture Selection

- `ACTIVE` with ordinary creation timestamps.
- `RELEASED` with older creation timestamps.
- `ACTIVE` with `created_at` near the current test-clock instant.
- Long-lived records requiring special expiration policy consideration.
- Records using differing timezone offsets representing the same instant.
- Previously retried rows with matching request attributes (if permitted under legacy schema).
- Legacy data violating new assumptions that the migration cannot auto-repair.

Never generate uncontrolled random data and call it “realistic.” Fixtures should be **explainable**, have explicit expected outcomes, and run repeatably.

### 11.3. Data Migrations Are Not Just Bulk `UPDATE`s

A real backfill step may need to:

- Normalize legacy enum strings before adding a `CHECK`.
- Deduplicate conflicting rows before creating a unique index.
- Convert local timestamps to UTC using per-tenant timezones.
- Replace string identifiers with UUIDs while preserving legacy mappings.
- Split a large table, establish foreign keys, and populate child keys.
- Migrate sensitive fields into a new storage structure.

These transformations require **thorough edge-case tests and conservation-invariant assertions**, not merely checking that migration “threw no exception.”

## 12. Schema Versions and ORM Models Must Match

Suppose the entity in `inventory.internal.persistence` is updated:

```java
@Entity
@Table(name = "stock_reservation")
class StockReservationEntity {

    @Id
    @Column(name = "reservation_id")
    private UUID id;

    @Column(name = "status")
    private String status;

    @Column(name = "created_at")
    private OffsetDateTime createdAt;

    @Column(name = "expires_at")
    private OffsetDateTime expiresAt;
}
```

This is an **excerpt**, missing fields/constructors/mappings needed to compile. It only illustrates adding the new column at the JPA layer.

### 12.1. What Does Hibernate `validate` Prove?

`spring.jpa.hibernate.ddl-auto=validate` checks certain mismatches between entity mappings and tables/columns/types. Yet it **is not a complete schema diff**:

- It does not guarantee indexes carry the right predicates.
- It does not prove check constraints protect invariants.
- It does not check whether historical rows were backfilled properly.
- It does not prove transaction/concurrency semantics.
- It does not verify SQL written in `JdbcTemplate` or native queries.

The right combination is **Flyway migrate/validate + schema/constraint assertions + module tests through repositories/services**.

### 12.2. Never Replace Migrations with `ddl-auto=create-drop` in Tests

If Hibernate generates `expires_at` from the new entity, tests can pass even though `V2` is missing `ALTER TABLE`. When production uses Flyway, deployment fails. To test migrations, run **official migrations** against fresh and legacy databases and use Hibernate `validate` only as a supplementary check.

### 12.3. Public API Models Are Not JPA Entities

Inventory consumers should rely on published DTOs/records, not `StockReservationEntity`. When the schema changes from `created_at` to `expires_at` or swaps ID types, Ordering and Fulfillment should not need to rewrite Inventory JPA queries. **Module boundaries** keep schema changes properly scoped.

## 13. `@ApplicationModuleTest` After Migration: Testing the Real Contract

A database having the right column does not prove the new service writes valid values. Write a module test exercising the public flow:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.jdbc.Sql;

@ApplicationModuleTest
@Sql(
    scripts = "/fixtures/inventory/stock-three.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryV2ModuleTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsActiveReservationWithExpiry() {
        UUID requestId = UUID.randomUUID();

        var receipt = inventory.reserve(
            new ReserveStock("SKU-01", 2, requestId)
        );

        Integer available = jdbc.queryForObject("""
            SELECT available FROM inventory_stock WHERE sku = ?
            """, Integer.class, "SKU-01");

        Boolean validExpiry = jdbc.queryForObject("""
            SELECT status = 'ACTIVE'
               AND expires_at IS NOT NULL
               AND expires_at > created_at
              FROM stock_reservation WHERE reservation_id = ?
            """, Boolean.class, receipt.reservationId());

        assertThat(available).isEqualTo(1);
        assertThat(validExpiry).isTrue();
    }
}
```

This test class **assumes the Inventory V2 API and implementation** already exist:

```java
// Illustrative records/interfaces in inventory.reservations:
public record ReserveStock(String sku, int quantity, UUID requestId) {}
public record ReservationReceipt(UUID reservationId) {}
public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

Example fixture `src/test/resources/fixtures/inventory/stock-three.sql`:

```sql
-- For isolated test DB/schema, run sequentially.
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;
INSERT INTO inventory_stock(sku, available) VALUES ('SKU-01', 3);
```

This example also needs type/bean imports, Flyway migrations creating the schema, datasource wiring, expiration policy, and test infrastructure. In setups sharing a database across parallel tests, **do not run whole-table cleanups** as shown above; isolate schemas or use per-test keys.

### 13.1. Why Must This Test Run After Migrations?

If the updated service inserts `ACTIVE` while forgetting `expires_at`, the `V2` constraint rejects it. The test catches the defect when calling **the real API via the Spring bean**, rather than just checking column presence. Postconditions verify both business state (`available`) and reservation data.

### 13.2. Do Not Accidentally Wrap Tests in a Rolling-Back Transaction

When verifying service **commits** and post-commit listeners, avoid putting `@Transactional` on the test class. With test-level `@Transactional`, a `REQUIRED` service joins the test transaction and has not committed when assertions run. A default-rollback module test remains useful for logic/fixture isolation, yet never proves production commits.

### 13.3. `@ApplicationModuleTest` Scopes Beans, Not Schemas

Placing tests in Inventory's module package bootstraps Inventory per configuration. Still, datasource/Flyway settings may migrate **the entire application schema**, not just Inventory tables. When testing Ordering with direct dependency Inventory, ensure migrations and fixtures for participating modules align with the test scope.

## 14. Controlled Testing of Migration History and Checksums

Tests should verify the **versioning mechanism**, not only DDL:

```java
// With @Autowired Flyway flyway and a migrated test DB.
@Test
void schemaHistoryIsValid() {
    flyway.validate();
    assertThat(flyway.info().current()).isNotNull();
}
```

This is a **baseline assertion** to adapt to your project's real history. For example, if a migration script was modified after execution, `validate()` flags a checksum mismatch.

### 14.1. Never Edit Already-Deployed Migrations

Recommended workflow:

1. `V1` has already been applied in a shared environment or production.
2. You need to adjust a `V1` constraint or index.
3. **Do not edit `V1`**, because checksums/history will diverge.
4. Add `V2`, `V3`, ... describing subsequent changes.
5. Write fresh tests and upgrade tests from prior versions.
6. Whenever unexpected drift occurs, investigate history rather than running repair just to turn CI green.

### 14.2. Changes That Cannot Replay from Scratch

Suppose `V3` assumes `expires_at` already exists while forgetting a logical dependency on `V2`, or relies on a table created manually. If tested only against a developer's pre-existing database, it might pass. **Fresh migrations on an empty DB** catch missing steps in the chain; **upgrade migrations from supported versions** catch legacy rows and dependency ordering.

### 14.3. Risks of `outOfOrder` Versioning

Flyway has configuration handling late-discovered migrations with lower version numbers than already-applied ones. Never enable `outOfOrder` unconditionally to paper over version conflicts between teams. Align versioning across a shared schema history—or explicitly isolate histories—and test the real upgrade path.

## 15. Expand–Contract: Which Application Version Must the Schema Support?

A migration can execute cleanly and still break older application instances. This matters especially during rolling updates, blue/green deploys, or multi-instance modular monolith deployments sharing one database.

Example with the `expires_at` change:

```text
Application version A (old):
  INSERT stock_reservation(... status='ACTIVE', created_at)
  unaware of expires_at column.

Application version B (new):
  INSERT (... status='ACTIVE', created_at, expires_at)
  uses expires_at to process expirations.
```

Applying the `V2` constraint from Section 5 **before all A instances stop writing** causes requests handled by A to fail even though the migration SQL succeeded. That is a **runtime compatibility failure**, not a DDL syntax bug.

### 15.1. Splitting Migrations into Three Phases

For zero-downtime deployments, break changes into separately versioned steps:

```text
EXPAND PHASE:
  V2a: ADD COLUMN expires_at NULLABLE
       omit mandatory constraint for ACTIVE yet
       keep legacy columns/behavior working.

TRANSITION PHASE:
  Deploy code B reading expires_at when present; keep valid fallback for old rows.
  Writer B begins populating expires_at.
  Writer A may still write NULL during coexistence.
  Controlled backfill runs/resumes until no rows need conversion.

CONTRACT PHASE:
  Verify zero A writers remain.
  Verify all ACTIVE rows have expires_at.
  New migration adds CHECK/NOT NULL and optimizes indexes.
  Later release may remove fallback code once unneeded.
```

This is **a rollout plan**, not a suggestion to put all three SQL blocks in one migration and call it zero downtime. Between phases, verify data readiness and instance versions explicitly.

### 15.2. Code/Schema Compatibility Matrix

| Application code | V1 schema | Expand schema | Final contract schema |
| --- | --- | --- | --- |
| **A – old** | Compatible | Usually compatible if only adding nullable columns | Fails on inserting `ACTIVE` |
| **B – new** | Fails if querying new column | Compatible when coded for transition | Compatible |
| **C – V2-only** | Incompatible | Fails if data is not yet backfilled | Compatible |

These cells represent **design expectations to prove**, not guarantees for all SQL/JPA mappings. If app A uses `SELECT *`, native result mappings, column-less `INSERT`s, or complex triggers, even adding a nullable column demands compatibility testing.

### 15.3. Test Compatibility for Real, Not Just on Paper

An integration test matrix can:

1. Initialize the schema in the expand state.
2. Execute code A's write path (or preserved legacy contract/adapter in tests).
3. Execute code B's new write path.
4. Read both A and B rows using code B.
5. Run backfill and assert zero `ACTIVE` rows lack expiry.
6. Apply contract constraints and confirm code B continues working.
7. Confirm code A is retired before applying incompatible steps.

Running **two genuinely distinct application binaries** usually requires a dedicated integration environment/pipeline; a module test compiled against current code alone cannot prove an older binary still runs safely.

## 16. Online Backfills: Large Datasets and Locks Need Testing Too

On a tiny database, `UPDATE stock_reservation ...` finishes instantly. On production with millions of rows, the same statement can:

- Create a massive transaction, generating WAL/bloat and exhausting resources.
- Hold locks long enough to stall live reservation/release requests.
- Spike replication lag or recovery time.
- Collide with rows actively updated by workers.
- Need safe resumption if the job aborts mid-run.

Separate short **schema migrations** from **data backfills** that may require dedicated batched operational jobs.

### 16.1. Principles for Multi-Batch Backfills

- Pick a stable key such as `reservation_id` for pagination/batching.
- Update only rows still missing values: `WHERE expires_at IS NULL AND status='ACTIVE'`.
- Make operations **safe to re-run** without overwriting expirations written by new code.
- Bound batch row counts, transaction sizes, and contention.
- Track metrics: remaining `ACTIVE` rows lacking expiry, rows/minute, per-batch errors.
- Check whether **legacy writers** are still inserting `NULL` rows during backfill.
- Afterward, query remaining gaps to verify readiness before tightening constraints.

Progress query:

```sql
SELECT count(*) AS missing_active_expiry
FROM stock_reservation
WHERE status = 'ACTIVE' AND expires_at IS NULL;
```

For small tables with acceptable maintenance windows, a single migration `UPDATE` may suffice. For online batches, plan tests for **resuming after failure**, **re-running without corrupting new data**, and **concurrency with live writers**—never assume running one giant Flyway script is automatically safe.

### 16.2. Testing Backfill Idempotency

Suppose an initial backfill ran:

```sql
UPDATE stock_reservation
SET expires_at = created_at + INTERVAL '15 minutes'
WHERE status = 'ACTIVE' AND expires_at IS NULL;
```

Re-running it must never overwrite newer reservations carrying policy-specific expirations. Tests should:

1. Seed a legacy `ACTIVE` row with `expires_at=NULL`.
2. Seed a new `ACTIVE` row with `expires_at` differing from `created_at + 15 minutes`.
3. Run the backfill batch.
4. Assert the legacy row is backfilled and the new row **retains its expiry**.
5. Run the batch again and assert state remains unchanged.

That is **business idempotency of data conversion**, distinct from Flyway executing a versioned migration only once.

### 16.3. Why Should Constraints Wait Until Readiness Checks Pass?

If legacy code still inserts `ACTIVE` rows without expiry, adding a conditional `CHECK` rejects those new inserts. PostgreSQL features such as `ADD CONSTRAINT ... NOT VALID` defer validating **existing rows**, yet still enforce the constraint on **new writes**; `NOT VALID` is not a way to keep legacy writers alive indefinitely.

During zero-downtime rollouts, address **both historical data and active writers** before enforcing strict constraints. A single point-in-time `COUNT(*) = 0` is insufficient if an old instance can insert another `NULL` row seconds later.

## 17. DDL Transactions and Migration Failures Differ Across Engines

A key migration risk is **failing mid-way**. How cleanly DDL rolls back depends on the database engine and statement type.

### 17.1. PostgreSQL Transactional DDL Often Helps

Many PostgreSQL DDL statements execute inside transactions. If a transactional migration has multiple valid statements and the final one fails, earlier statements roll back cleanly. Still:

- Not **every** PostgreSQL command is allowed inside a transaction.
- Statements like `CREATE INDEX CONCURRENTLY` carry specific transaction restrictions.
- Flyway's transactional execution policy depends on migration type and database engine.
- Non-transactional migration failures can leave partial objects requiring deliberate recovery.

**Never assume** every failed SQL migration rolls back cleanly on PostgreSQL—and even less so on MySQL, Oracle, or other databases.

### 17.2. Testing Failed Migration Recovery

A dedicated suite can:

1. Initialize a test database at schema `V1`.
2. Execute a **deliberately failing** migration against the ephemeral DB to observe resulting state.
3. Assert protected data is unharmed and inspect leftover objects.
4. Inspect Flyway/Liquibase history after failure.
5. Exercise the organization-approved recovery path (a fix script/new version or controlled manual intervention).

**Never create or alter a broken migration inside production folders for testing**. Use test-only locations/databases or dedicated migration test fixtures; this lesson only describes the technique without creating files outside Markdown.

### 17.3. Migration Rollback Is Not Business Transaction Rollback

When Flyway runs DDL, that is a **schema deployment** lifecycle step. When `InventoryReservations.reserve(...)` holds stock, that is a **business** lifecycle step. An ordinary `@Transactional` test rolls back only data inside its test-managed transaction; it **does not** reset schema version back to `V1` to re-run upgrade tests.

To test upgrading from `V1`, build a test database/schema at `V1` via the migration tool as in Section 9, rather than expecting `@Rollback` to make `expires_at` disappear.

## 18. Multiple Modules, One Datasource: Who Owns Migration History?

In Spring Modulith, application modules are **code/domain boundaries**, not separate database schemas by default. One application may share a single datasource and a single Flyway schema history.

### 18.1. The Trap of Every Module Having Its Own `V1`

Example resource layout:

```text
db/migration/
├── inventory/V1__create_stock.sql
├── ordering/V1__create_orders.sql
└── billing/V1__create_payments.sql
```

If **a single Flyway instance/history** scans all three locations, three `V1` scripts cause a **version collision**, not three independent migration streams.

Two main strategies exist:

| Strategy | How it works | What to test |
| --- | --- | --- |
| **Single app-wide migration history** | One unique version sequence across changes from all modules | No duplicate versions, DDL dependency order, fresh/upgrade across full schema |
| **Separate histories** | Explicitly configured Flyway instances/history tables and potentially separate schemas/datasources | Each history migrates properly, privileges/locks/configs, cross-module data compatibility |

There is no rule saying “one Spring Modulith module automatically gets its own Flyway history.” Even when separating instances on one DB, evaluate object name collisions, history tables, migration ordering, and data dependencies.

### 18.2. Example App-Wide Sequence

```text
V001__inventory_stock.sql
V002__ordering_tables.sql
V003__billing_tables.sql
V004__inventory_reservation_expiry.sql
V005__ordering_add_confirmation.sql
```

Each table's domain owner remains clear while **version assignment and rollout ordering** are coordinated app-wide. This is straightforward to govern when using one datasource, one boot process, and one schema history.

### 18.3. When One Module's Schema Depends on Another's

For example, an Ordering migration adds a foreign key to Inventory, or a Reporting materialized view joins Billing and Ordering. Even if deployable, this creates database-level coupling:

- DDL ordering must ensure target tables exist first.
- Column changes in Inventory can break another module's views/reports.
- Splitting databases later requires replacing integrity/query mechanisms.
- `ApplicationModules.verify()` may **not see** pure SQL dependencies inside migrations.

Therefore, enforce **schema ownership reviews**, consumer integration/contract tests, and full-schema fresh/upgrade tests. Putting a file in a folder does not replace analyzing who owns each schema change.

## 19. Verifying Java Boundaries with Spring Modulith

Passing migration tests do not guarantee Ordering calls Inventory through the right API. Architecture test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void dependenciesRemainLegal() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Inventory's public interface declaration:

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

And Ordering's allowance:

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

If Fulfillment listens to events:

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.fulfillment;
```

`verify()` prevents dependency cycles, references to closed-module internals, and disallowed `allowedDependencies`. However, it **does not**:

- Execute Flyway/Liquibase.
- Check migration checksums.
- Read `flyway_schema_history`.
- Verify `expires_at` backfills.
- Catch every SQL string writing across module tables.
- Guarantee `StockReserved` is processed properly by post-commit listeners.

Both independent test layers must run **together** in CI.

### 19.1. Migrations Do Not Grant Repository Access

Sharing PostgreSQL between `ordering` and `inventory` does not give Ordering permission to inject `inventory.internal.StockReservationRepository`. Business access must flow exclusively through `InventoryReservations`, `InventoryAvailability`, or intentional events/read models.

If Ordering later needs `expires_at` after migration, clarify whether it truly needs:

- A **Query API** on Inventory returning hold expiration.
- An updated `ReservationReceipt` DTO exposing expiration.
- A new/updated `StockReserved` event carrying expiration.
- Or an Ordering-owned read model per contract.

Never expose the JPA `StockReservationEntity` on the public API just so callers can read a new column.

## 20. Schema Changes and the Event Publication Registry

Spring Modulith can use an **Event Publication Registry** backed by persistence to record event publications for transactional listeners and track completion. This adds **infrastructure schema tables** alongside business tables.

When upgrading Spring Modulith versions, changing publication persistence modules (JDBC/JPA, etc.), or changing event storage structure, verify:

1. Does the database have the publication registry tables/indexes/schemas matching the active dependencies/configuration?
2. Did infrastructure migrations run **before** listeners/registry operations needed them?
3. Can incomplete publications from older releases still be read and resumed?
4. Can new consumers still deserialize and understand legacy event payloads?
5. Do retries/republications avoid duplicate side effects?
6. When a producer rolls back, which publications count as valid under configured transaction semantics?

### 20.1. Event Tests Do Not Replace Schema Tests

`PublishedEvents` inside `@ApplicationModuleTest` confirms application events were published within test scope, **without proving**:

- Publications were durably persisted to the registry.
- Registry DDL migrated cleanly.
- Async consumers finished.
- Incomplete publications recover cleanly after restarts.

Verify those behaviors in integration tests with real persistence/retry infrastructure. Never assume `@ApplicationModuleListener` alone yields **exactly-once processing**.

### 20.2. `AFTER_COMMIT` and Schema Versions

Suppose Inventory emits `StockReserved` after saving a hold and Fulfillment updates a read model. When adding `expires_at`, verify:

- The producer API commits valid expiration data.
- Whether event payloads carry expiry is governed by versioned contracts or compatibility rules.
- Listeners receiving older events after a consumer upgrade still handle them cleanly.
- Post-commit DB-writing listeners use appropriate separate transactions and migrated consumer schemas.
- Retries after listener failure do not insert duplicate rows for the same `reservationId`.

**Database schema version** and **event schema version** are separate contracts even when changed in the same release.

## 21. Contract Compatibility When Consumers Do Not Share the Schema

An **internal** schema change must not force other modules to change when public contracts stay intact. For example:

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.time.Instant;
import java.util.UUID;

public record ReservationReceipt(
    UUID reservationId,
    Instant expiresAt
) {}
```

If `ReservationReceipt` previously had only one field, adding `expiresAt` can be a **constructor/source/binary/API breaking change**, even if the database migration succeeded. Check consumer compilation and contract behavior; some cases require a new API, backward-compatible constructors, or a staged rollout.

### 21.1. Internal Migrations Do Not Guarantee Backward-Compatible Semantics

Some changes alter API semantics without changing signatures:

- Previously holds never expired; now they expire after 15 minutes.
- Previously `reserve` returned immediate confirmation; now it returns a pending state.
- Previously `StockReserved` referenced a single SKU; now it carries warehouse-specific allocation.

These are **domain behavior** changes requiring consumer contract tests and event/integration tests. `ApplicationModules.verify()` checks dependency structure, not outcome semantics.

### 21.2. Testing Ordering via Module APIs

With Ordering depending directly on Inventory:

```java
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderingInventoryCompatibilityTests {
    // Seed valid data matching the new schema.
    // Invoke PlaceOrder/Ordering API.
    // Assert reservation outcome, order state, and error handling.
}
```

Imports: `org.springframework.modulith.test.ApplicationModuleTest` and `org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode`. This is a **design skeleton**, not an assertion-backed test yet. If Ordering also depends on Pricing/Catalog, this bootstrap mode may load those modules too; prepare required fixtures/schemas and choose scope deliberately.

## 22. Liquibase: Another History Management Mechanism

Some systems use **Liquibase** instead of Flyway. Testing goals remain identical: fresh creation, historical data upgrades, constraints, code compatibility, and schema ownership.

Key correspondences:

| Flyway | Liquibase | Meaning |
| --- | --- | --- |
| Versioned migration `V1`, `V2` | `changeSet` in changelog | Managed change step |
| `flyway_schema_history` | `DATABASECHANGELOG` | History of applied steps |
| Migration checksum | changeSet checksum | Detects unintended edits to history |
| Migration lock/history policy | `DATABASECHANGELOGLOCK` and changelog policy | Coordinates execution |
| `migrate`, `validate` | `update`, `validate` and equivalents | Applies/checks tool metadata |

In Liquibase, changeSet identity typically binds to `id`, `author`, and file/logicalFilePath; renaming files/changelogs affects history recognition. Contexts, labels, and preconditions can also make a changeSet run in one environment and skip in another. **Tests must run the exact same changelog and conditions** as the target environment.

### 22.1. Liquibase Upgrade Testing

Strategy:

1. Initialize a clean test database using the changelog up to the prior release.
2. Seed legacy data in the legacy structure.
3. Run `update` with the current changelog.
4. Verify `DATABASECHANGELOG`, tables/columns/constraints, and data preservation.
5. Boot current module code and run real use cases.

Do not enable both Flyway and Liquibase against **the same DDL set** without a strict separation plan; two runners building overlapping tables invite collisions and drift.

### 22.2. Liquibase Rollback Scripts Do Not Promise Zero Data Loss

Liquibase supports rollback definitions for certain changeSets, yet a migration dropping a column or transforming business values **cannot necessarily recover lost data** via rollback commands alone. Classify changes as reversible vs. non-reversible and maintain backup, restore, or forward-fix plans.

In many systems, carefully reviewed **forward-only migrations** paired with expand–contract steps are far more practical than assuming every change has a lossless rollback.

## 23. Managing Versions Across Parallel Development Branches

Two parallel branches may both add:

```text
branch A: V004__inventory_expiry.sql
branch B: V004__payment_audit.sql
```

Upon merging, a shared schema history now contains two `V004` migrations. That is a **version collision**, not something that resolves itself on first run.

### 23.1. Helpful CI Rules

- Enforce a single versioning convention for a shared Flyway history.
- Check version uniqueness across all scanned locations.
- Run fresh migrations on a clean DB on every PR.
- For risky schema changes, run upgrade tests from one or more supported release versions.
- Never turn on `outOfOrder` to patch conflicts without analyzing actual execution order.
- Never edit deployed migration files to change logic; add a new version.
- Fail the pipeline immediately and investigate on any checksum mismatch.

### 23.2. Do Timestamp Versions Always Prevent Conflicts?

Timestamp-based versions reduce the chance of two branches picking the same number, yet do not solve:

- Clock or formatting differences.
- Migration A depending on a table created by B while A's version sorts earlier.
- Migrations violating compatibility during rolling deployments.
- Two teams modifying constraints on the same table in conflicting ways.

**Version numbers never replace data-dependency reviews.** Cross-module migrations require explicit owners, contracts, and ordering tests.

## 24. CI Quality Gates: What Each Layer Protects

A strong quality gate runs distinct checks by risk rather than running `mvn test` and hoping migrations are covered.

```text
Pull request
  |
  +-- Compile / domain unit tests
  |       → Business logic, validation, mappings
  |
  +-- ModularityTests
  |       → ApplicationModules.verify()
  |       → Block bad dependencies and module cycles
  |
  +-- Fresh schema test (PostgreSQL/Testcontainers)
  |       → Apply full migrations from empty DB
  |       → Flyway/Liquibase history and schema constraints
  |
  +-- Upgrade schema tests
  |       → Old release DB + historical data
  |       → Apply new migrations, assert data preservation
  |
  +-- @ApplicationModuleTest on migrated DB
  |       → Module APIs + repositories/entities/transactions
  |
  +-- Compatibility / event / integration tests
  |       → Rolling deploys, event registry, consumers, retries
  |
  +-- Required gates pass → eligible for merge/release
```

### 24.1. Never Silently Fall Back to H2 When Containers Fail

If production runs PostgreSQL and migrations use partial indexes/`TIMESTAMPTZ`/PostgreSQL-specific DDL, a green H2 test never replaces PostgreSQL Testcontainers. CI runners must provide a supported container runtime, pinned images/dependencies, and sufficient resources.

When container infrastructure is unavailable, the job must **fail explicitly** or report unverifiable status—never treat another database engine as equivalent to pass the gate.

### 24.2. Never Let Tests Go Undiscovered

Confirm your test runner (JUnit Jupiter, Maven Surefire/Failsafe, or Gradle tasks) actually executes:

- `ModularityTests`.
- `InventoryFreshSchemaTests`.
- `InventoryUpgradeMigrationTests`.
- Module tests with real repositories.
- Consumer and transaction integration tests.

A test class sitting in the repository while skipped by tags, profiles, or non-blocking stages provides zero real gate protection.

### 24.3. Change-Based Selection Matrix

| Change | Fresh migration | Upgrade | Module DB | Contract/event |
| --- | :---: | :---: | :---: | :---: |
| Adding an unused nullable column | Yes | Recommended | Yes | If contracts affected |
| Adding `NOT NULL`/`CHECK` over legacy rows | **Yes** | **Required for supported legacy releases** | **Yes** | If semantics change |
| Creating a unique index on existing rows | Yes | **Required** with representative duplicates | Yes | Idempotency if relevant |
| Renaming/dropping a column | Yes | **Required** | Yes | **Required** if legacy consumers need it |
| Complex data backfill | Yes | **Required** with edge cases | Yes | If exposed externally |
| Changing migration engine/locations | **Yes** | **Yes** | **Yes** | When infrastructure affected |
| Changing publication registry schema | Yes | Yes for legacy publications | Yes | **Yes**, retries/restarts |
| Changing `StockReserved` payload | Not necessarily | Not necessarily | Yes | **Required** |
| Moving tables between modules | Yes | **Yes** | **Yes** | **Yes**, plus architecture review |

“Required” in this table denotes a quality recommendation for releases/data matching that scenario, not a legal mandate or automatic Spring Modulith feature.

## 25. When to Test Migration Performance or Locking

Functional tests over a handful of rows cannot measure index-creation time on huge tables. When deployments face strict SLAs or large production datasets:

1. Generate test data with **representative shape and volume** in an isolated staging environment.
2. Measure migration duration and lock/blocking behavior.
3. Monitor timeouts, connection pools, replication lag, and DB resources.
4. Inspect query plans/queries after adding indexes.
5. Finalize rollout strategy, batch sizes, and rollback/forward-fix plans.
6. Never run massive load tests against a live production database without safe controls.

### 25.1. Functional Gates Differ from Performance Gates

| Functional schema test | Performance/operational migration rehearsal |
| --- | --- |
| Small DB, fast, runs on every PR | Large dataset, typically runs pre-release |
| Catches syntax/history/constraint/backfill bugs | Catches locks, runtime duration, and operational limits |
| Usually uses Testcontainers in CI | Often requires staging hardware close to production |
| Does not prove SLA under production load | Does not replace functional correctness tests |

Every PR need not migrate millions of rows, yet high-risk changes to large or lock-sensitive tables should never rely solely on a 2-row test for deployment sign-off.

## 26. Common Pitfalls and How to Find Root Causes

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| Fresh DB migrates cleanly, prod deploy fails | Never tested upgrades with legacy rows | Boot Vn-1 + seed legacy data, then run Vn |
| `V2` fails adding constraint | Incomplete backfill or mismatched policy | Query offending rows; split migration phases |
| Checksum mismatch | Applied script was edited afterward | Compare Git/DB history, add new migration if needed; never auto-repair |
| Duplicate version | Multiple modules/branches picked `V4` | Coordinate one version sequence or isolate histories |
| Flyway history green yet index missing | Schema modified out-of-band or wrong locations/config | Inspect DB catalogs/schemas and real history |
| H2 passes, PostgreSQL migration fails | Dialect/type/index mismatch | Test on production-type engine |
| JPA tests pass yet deploy lacks columns | Hibernate auto-created test schema | Use migrations only for schema creation, `ddl-auto=validate` |
| Legacy app fails after migration | Contract constraint/drop applied too early | Expand–contract, test code/schema compatibility matrix |
| `NULL` rows reappear after backfill | Legacy writers still inserting unconverted data | Retire/upgrade writers, re-run backfill, re-verify readiness |
| Migration stalls, requests time out | Heavy locks/transactions/index builds | Operational testing, batching, evaluate concurrent indexing |
| Module test fails with missing beans | Bootstrap mode excludes dependency | Check `STANDALONE`/`DIRECT_DEPENDENCIES`; avoid relaxing blindly |
| `verify()` passes yet cross-table SQL exists | Dependency hidden in SQL strings | Review ownership/DB privileges/contract tests |
| Event registry fails after deploy | Infrastructure schema unmigrated or incompatible version | Inspect persistence module, registry history, legacy publications |
| Upgrade test stops testing `V1` | Boot auto-migrated to latest before seeding | Use standalone programmatic staged Flyway test |
| Re-reading after SQL error fails too | PostgreSQL transaction marked aborted | Roll back first, query in a fresh transaction |
| Re-running test fails on duplicate request ID | Unisolated fixtures/cleanup | Unique IDs, separate schema/container, FK-ordered cleanup |

### 26.1. Ordered Debugging Sequence

1. **Which database are we connected to?** URL, engine, version, schema, user, and active profiles?
2. **Who created the schema?** Flyway, Liquibase, Hibernate DDL, or init scripts?
3. **Which migration locations are scanned?** Are updated resources picked up?
4. **What versions are in history?** `current`, pending, failed, checksum mismatches?
5. **What does legacy data look like?** Any `NULL`s, duplicates, out-of-range values, or legacy statuses?
6. **Which statement failed?** DDL, data conversion, index, constraint, or lock?
7. **Which code versions are running?** Are older instances still writing the old contract?
8. **How does the actual schema differ?** Tables, columns, types, constraints, indexes, triggers, and permissions?
9. **Can the transaction roll back?** Transactional vs. non-transactional DDL?
10. **Do other modules depend on this SQL?** Review ownership and compatibility.
11. **Did test setup truly stop at `Vn-1` before seeding?** Or did auto-migration run everything?
12. **What did the test actually prove?** Fresh install, upgrade, mapping, business logic, or compatibility?

Avoid tweaking tests to turn green before proving the database is actually at the version the test claims.

## 27. Hands-On Exercise: Upgrading the Seating Module from V1 to V3

A ticketing system has:

- `seating`: owns seats, holds, and the invariant **no two active holds for the same seat/show**.
- `booking`: calls `SeatHolds.hold(...)` via a named interface.
- `payment`: listens to `BookingPlaced` published by Booking to create idempotent payment requests.

**V1 schema:** `seat_hold(hold_id, request_id, show_id, seat_id, status, created_at)`; statuses `ACTIVE` and `RELEASED`, with no expiration yet.

**V2 requirement:** add `expires_at`, backfill `ACTIVE` rows per policy, and add query/index support for expirations.

**V3 requirement:** enforce appropriate constraints and prepare to drop legacy read paths once older app instances retire.

### 27.1. Tasks

1. Design `V1` with PK/FK and unique `request_id`; specify which data belongs to Seating.
2. Design expand migration `V2` adding nullable `expires_at`.
3. Design legacy data backfill; state policies for `ACTIVE` and `RELEASED`.
4. Write a **fresh migration** test running `V1→V2→V3` on `PostgreSQLContainer`.
5. Write an **upgrade** test: run only `V1`, seed two holds, run `V2→V3`, and assert existing data is preserved.
6. Write a constraint test rejecting `ACTIVE` without `expires_at` after `V3`.
7. Under rolling deployment, build an old/new app matrix across expand/contract schemas and identify when applying the constraint is safe.
8. Write an `@ApplicationModuleTest` calling `SeatHolds.hold(...)` on the migrated DB and asserting expiry is persisted properly.
9. Design an integration test for a `SeatHeld` event retried after upgrading the event publication registry.
10. Write `ApplicationModules.verify()` blocking Booking from importing `seating.internal.SeatHoldRepository`.
11. Design PR/release quality gates covering migration checksums and historical data.

### 27.2. Safe Rollout Direction

```text
Release R1:
  DB V1; old app reads/writes without expires_at

Release R2 (expand):
  V2: add NULLABLE column
  New app begins writing expires_at
  Old app may still write during overlap window

Backfill / readiness:
  Populate missing expires_at on ACTIVE rows per policy
  Verify zero old writers remain
  Verify NULL count = 0

Release R3 (contract):
  V3: add strict constraint
  New app uses new read path
  Drop legacy fallback only after compatibility is confirmed
```

This is a **gated sequence**, not merely waiting a day before bumping versions. Check old replicas, queued delayed jobs, scheduled tasks, and clients still writing under the legacy schema.

### 27.3. Minimum Acceptance Matrix

| Test case | Expectation |
| --- | --- |
| Fresh `V1→V3` | Schema has column, checks/indexes; history valid |
| Upgrade `V1` with data | Preserves IDs and statuses; `ACTIVE` backfilled properly; `RELEASED` valid |
| `V3` constraint | `ACTIVE` without expiry rejected; `RELEASED` without expiry allowed if contract permits |
| Service after `V3` | `SeatHolds.hold()` creates expiring holds via public API |
| Concurrent hold | Never two valid holds for the same seat/show |
| Event retry | Consumer never creates two side effects for the same event/booking ID |
| Architecture | Booking uses zero internal Seating repositories/entities |
| Rolling compatibility | Coexisting apps during expand phase read/write safely |

**Review question:** If `V3` includes the `CHECK` constraint yet an old instance still creates `ACTIVE` without expiry, is the system safe? **No**: the constraint protects data quality by rejecting writes, yet legacy app users experience runtime failures. Deployment planning must protect both schema invariants and live application availability throughout transition.

## 28. Checklist Before Approving a Migration

- [ ] Know which tool (Flyway/Liquibase) and which locations/history manage the schema version.
- [ ] Distinguish migration version, application release, engine version, and event contract version.
- [ ] Already-deployed scripts are **never edited**; subsequent changes use new migration versions.
- [ ] No version collisions across modules/branches sharing one schema history.
- [ ] Fresh schema creation from official migrations succeeds on a production-type engine.
- [ ] Upgrade tests cover **every supported legacy release path** or a justified representative set.
- [ ] Upgrade fixtures contain legacy data **committed** before applying new migrations.
- [ ] Tests prove preservation of IDs, relationships, row counts, and critical business fields.
- [ ] Backfills have explicit policies covering legacy states, `NULL`s, duplicates, timezones, and boundary values.
- [ ] Data conversions can re-run/resume cleanly at scale without overwriting newer rows.
- [ ] Constraints, indexes, and foreign keys are verified on a real database, not just via history tables.
- [ ] `Flyway.validate()` or Liquibase validation runs in the appropriate workflow.
- [ ] Hibernate/JPA mappings are validated against migration-built schemas, never `ddl-auto=create-drop`.
- [ ] `@ApplicationModuleTest` invokes **real module APIs** post-migration to verify read/write paths.
- [ ] `ApplicationModules.verify()` runs in CI to block internal imports, cycles, and disallowed dependencies.
- [ ] SQL/migrations touching another module's tables are reviewed for ownership and compatibility contracts.
- [ ] Rolling deployments have an expand–contract plan and a code/schema compatibility matrix.
- [ ] Contract constraints are never enforced while older writers can still produce invalid rows.
- [ ] Large migrations assess locking, timeouts, batched backfills, and operational costs.
- [ ] Never use `repair()`, `clean()`, or `outOfOrder` automatically in CI/production to hide history errors.
- [ ] Event publication registry and consumer contracts are tested when upgrades affect them.
- [ ] After-commit and retry/idempotency tests are not masked by default-rollback test transactions.
- [ ] CI provides Testcontainers runtime, genuinely discovers migration/version tests, and enforces them as required gates.
- [ ] Recovery plans exist if a migration fails mid-way or cannot roll back data loss automatically.

## 29. Summary and Decision Flowchart

```mermaid
flowchart TD
    A["Schema or module data change?"] --> B{"Managed migration<br/>exists?"}
    B -->|No| C["Define migration + owner + version"]
    B -->|Yes| D["Fresh migration on empty DB"]
    C --> D
    D --> E{"Legacy data or<br/>supported releases exist?"}
    E -->|Yes| F["Upgrade test from prior version + historical fixtures"]
    E -->|No| G["Schema constraints and module tests"]
    F --> G
    G --> H{"Rolling deploy or<br/>dependent consumers?"}
    H -->|Yes| I["Expand–contract + compatibility/event tests"]
    H -->|No| J["Architecture + CI quality gates"]
    I --> J
```

**Takeaway:** A trustworthy migration must clear at least **three layers of proof**: (1) **the schema builds and version history is valid**; (2) **legacy databases upgrade without corrupting data**; (3) **modules and consumers work with the new schema under real deployment timing**. `@ApplicationModuleTest` verifies module behavior on the migrated schema; `ApplicationModules.verify()` verifies Java/named-interface boundaries; and Testcontainers, event/integration tests, and CI connect that evidence to real databases and workflows. Only when all defense layers pass together is a schema version bump a controlled change rather than a gamble in production.
