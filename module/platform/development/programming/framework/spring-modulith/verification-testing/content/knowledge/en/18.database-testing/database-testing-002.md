# Creating Schemas and Input Data

An `@ApplicationModuleTest` can compile, start Spring, and call a repository successfully, yet still produce untrustworthy results if **the test schema differs from production**, test data depends on the previous run, or the test is “helped” by unrelated records. When verifying a Spring Modulith application, the question is not just *can the database connect?* but also: **from which source was the database created, does the input data represent the intended business state, and does every test run from the same initial conditions?**

In the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the lesson **“Creating Schemas and Input Data”** guides you in establishing the data foundation for module testing. You will coordinate schema migrations, fixtures/seeds, cleanup strategies, and realistic database environments; then connect `ApplicationModules.verify()`, `@ApplicationModuleTest`, transaction, event, and integration testing with CI quality gates to block invalid dependencies and regressions.

> **Principle:** The test schema must reflect the **actual storage contract**; test data must reflect an **intentional business state**; results must be **independent of test execution order and run history**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **schema**, **migration**, **reference data**, **fixture**, **test seed**, and **data produced by the test**.
2. Choose how to create schemas with Flyway/Liquibase, Hibernate DDL, or manual SQL, and understand the risks of mixing multiple approaches.
3. Design minimal, deterministic fixtures with explicit identifiers, timestamps, and boundary values.
4. Load data using `@Sql`, `JdbcTemplate`, repositories, or fixture builders when testing Spring Modulith modules.
5. Use PostgreSQL/Testcontainers to verify real migrations and constraints instead of confusing H2 or mocks with the production database.
6. Clean up and isolate data between tests, especially when transactions, listeners, or parallel test execution are involved.
7. Write tests verifying constraints, rollbacks, post-commit state, and events across module boundaries.
8. Integrate schema and data verification into repeatable CI quality gates.

## 2. Vocabulary of Test Data

Concepts often loosely lumped together as “seeding” actually have distinct responsibilities:

| Concept | Role | Example |
| --- | --- | --- |
| **Schema** | Database structure and constraints | `inventory_stock` table, primary key, foreign key, check, index |
| **Migration** | Versioned schema changes applied in order | `V1__create_inventory_tables.sql`, `V2__add_expiry_index.sql` |
| **Reference data** | Relatively stable foundational application data | Status codes, tax types, country catalogs if genuinely managed in the DB |
| **Fixture** | Known dataset from which a test or group of tests starts | A SKU with stock `3`, an out-of-stock SKU with stock `0` |
| **Seed** | The act of inserting the required initial records | `INSERT` statements in `@Sql` or `JdbcTemplate` |
| **Act data** | Data produced while executing the behavior under test | A stock reservation record created by the `reserve()` API |
| **Cleanup/reset** | Removing side effects of the previous test run | Deleting reservations before stock, proper rollback, or creating a fresh schema |

An important rule: **a fixture is not a test result**. If you want to prove that `InventoryReservations.reserve(...)` creates a reservation, do not pre-insert that exact reservation and merely `assert` that it exists. Fixtures should establish **preconditions**, while the test must trigger **the behavior being verified**.

### 2.1. Three Distinct Kinds of Facts

A good test separates:

1. **Initial condition:** `SKU-AVAILABLE` has `available = 3`.
2. **Action:** call `reserve(SKU-AVAILABLE, 2)`.
3. **Postcondition:** `available = 1` and, if required by the contract, one valid reservation is persisted.

When these three parts are kept separate, database failures can be traced cleanly to schema creation, fixtures, transactions, or business behavior, rather than one tangled test with unexplained data sources.

## 3. Running Example: Inventory and Ordering

The application has two primary application modules:

- `inventory`: owns available stock and reservation records; protects the invariant **never accept reservations exceeding available quantity**.
- `ordering`: requests stock holds when placing orders; uses only Inventory's published API.

Illustrative layout:

```text
src/
├── main/
│   ├── java/com/example/shop/
│   │   ├── ShopApplication.java
│   │   ├── inventory/
│   │   │   ├── reservations/
│   │   │   │   ├── package-info.java
│   │   │   │   ├── InventoryReservations.java
│   │   │   │   ├── ReserveStock.java
│   │   │   │   └── ReservationReceipt.java
│   │   │   └── internal/
│   │   │       ├── StockReservationService.java
│   │   │       └── persistence/
│   │   │           ├── StockEntity.java
│   │   │           └── StockRepository.java
│   │   └── ordering/
│   │       ├── package-info.java
│   │       └── internal/PlaceOrderService.java
│   └── resources/db/migration/
│       ├── V1__create_inventory_tables.sql
│       └── V2__add_inventory_indexes.sql
└── test/
    ├── java/com/example/shop/
    │   ├── ModularityTests.java
    │   └── inventory/InventoryDatabaseModuleTests.java
    └── resources/fixtures/inventory/
        ├── clean-and-seed.sql
        ├── empty-stock.sql
        └── active-reservation.sql
```

The SQL paths in the tree above are **examples for learning and applying in a real project**, not pre-existing files provided in this lesson. When applying them, create them in your project and adapt them to your actual engine, migrations, and domain classes.

```mermaid
flowchart LR
    O["ordering"] -->|"reserve API"| A["inventory::reservations"]
    A --> S["inventory.internal<br/>StockReservationService"]
    S --> P["inventory.internal.persistence"]
    P --> D[("PostgreSQL<br/>inventory_stock<br/>stock_reservation")]
    M["Flyway Migrations"] -->|"creates schema"| D
    F["Fixture / @Sql"] -->|"seeds initial data"| D
    T["Module test"] -->|"calls API, asserts DB"| A
```

In production, `ordering` must not access `StockRepository` or run SQL updating stock tables on Inventory's behalf. In Inventory's **test infrastructure**, `JdbcTemplate` or SQL fixtures can prepare and inspect state to verify the module. Distinguish **test code setting up data** from **a production module violating another module's data ownership**.

## 4. Creating Schemas from the Source of Truth

In an application with managed migrations, **production migrations** should be the source of truth for the test schema. If production uses Flyway, do not write a separate `schema-test.sql` and let it silently drift from production DDL over a few months.

### 4.1. Flyway: Versioned Migrations

Example contents of `src/main/resources/db/migration/V1__create_inventory_tables.sql` for **PostgreSQL**:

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
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reservation_stock
        FOREIGN KEY (sku) REFERENCES inventory_stock(sku),
    CONSTRAINT ck_reservation_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_reservation_status
        CHECK (status IN ('ACTIVE', 'RELEASED', 'EXPIRED'))
);
```

Explanation of the constraints:

- `PRIMARY KEY (sku)` ensures there cannot be two stock rows for the same SKU.
- `CHECK (available >= 0)` prevents storing negative values at the database level; it does not replace a proper reservation algorithm when multiple transactions contend.
- `request_id UNIQUE` partially supports idempotency; the service still has to compare payloads and decide what result to return on retries.
- `FOREIGN KEY (sku)` prevents a reservation from referencing a nonexistent SKU.
- `CHECK (quantity > 0)` rejects nonsensical reservation quantities.
- `status` constrains valid values, though it **does not** automatically enforce valid state transitions across the workflow.
- `TIMESTAMPTZ` models timestamps with real point-in-time semantics; code must still agree on timezone handling, conversions, and expiration cutoffs.

An additional migration `V2__add_inventory_indexes.sql` could be:

```sql
CREATE INDEX idx_reservation_active_expiry
    ON stock_reservation(expires_at)
    WHERE status = 'ACTIVE';

CREATE INDEX idx_reservation_sku
    ON stock_reservation(sku);
```

The partial index uses PostgreSQL syntax. **If H2 does not support the same syntax**, do not alter the production migration just to run on H2; tests verifying this migration should use real PostgreSQL. Indexes can aid query speed or expiration sweeps, though ordinary tests do not prove execution plans or production performance.

### 4.2. Do Not Accidentally Turn `ddl-auto=create-drop` into the Source of Truth

With Spring Data JPA/Hibernate, the setting:

```properties
spring.jpa.hibernate.ddl-auto=create-drop
```

can generate the schema from entities on context startup and drop it on shutdown. It is convenient in small experiments, but **it does not prove production migrations are valid**. Indexes, partial indexes, triggers, check constraints, or database permissions may not match the real environment.

When using Flyway and wanting to validate entities against migrations, test configuration should typically be:

```properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
```

`validate` helps catch certain mismatches between mappings and schema; it is not a full verifier of every index, constraint, trigger, or dialect behavior. Migrations must actually run on the target engine, and critical data rules need dedicated tests.

### 4.3. Comparing Schema Creation Strategies

| Approach | Benefits | Limitations / recommendations |
| --- | --- | --- |
| Flyway/Liquibase from the same source as production | Catches migration bugs, protects DDL history | Requires matching DB, version management, and startup time |
| Hibernate `validate` after migrations | Catches certain entity/schema mismatches | Does not verify all constraints or performance |
| Hibernate `create-drop` | Fast for small experiments | Can produce a schema differing from production; does not test migrations |
| Dedicated test `schema.sql` | Simple, full control over data | Prone to drift; use only as a deliberate, verified choice |
| Long-lived manually initialized schema | Seems to save startup time | Non-repeatable, data leaks, hard to reproduce in CI |

**Avoid two sources creating tables** without understanding execution order: e.g., Flyway creates tables and another init script recreates them, or Hibernate `create` drops the schema just migrated. Pick **one DDL owner** per test category and state that choice explicitly.

## 5. When Using Liquibase or Multiple Modules Sharing a Datasource

Flyway is not the only tool. With Liquibase, the idea is equivalent: use the **managed changelog** and let tests apply the required changeSets to an empty database instead of manually copying schemas into the test suite.

In Spring Modulith, there are two independent boundary axes:

1. **Java boundary:** `@ApplicationModuleTest` decides which modules/beans are bootstrapped according to the mode.
2. **Schema boundary:** the datasource and migration tool decide which tables exist in the database.

A single shared physical database may contain tables for `inventory`, `ordering`, and `billing`. Running `@ApplicationModuleTest` on `inventory` **does not guarantee that only Inventory's migrations execute**. If Flyway scans all of `db/migration`, migrations for every module may apply to that datasource; this can make sense when the application deploys together and needs shared schema verification.

### 5.1. Organizing Migrations by Module When Needed

In a larger application, migrations can be organized by owning area:

```text
db/migration/
├── inventory/
│   ├── V1__create_stock.sql
│   └── V2__create_reservation.sql
├── ordering/
│   └── V1__create_orders.sql
└── billing/
    └── V1__create_payments.sql
```

**Note:** This is a file organization scheme and is **not automatically accepted by Flyway during a shared scan**, because `V1` versions collide in the same schema history. If using one shared Flyway instance/schema history, versions must be unique across scanned locations; otherwise separate explicitly configured Flyway instances/histories/schemas are needed. Keep versioning aligned with your actual deployment strategy.

Never create a test-only migration to patch around a flaw in production migrations. If test seeding is needed, place it in **test resources** rather than altering schema logic just to make a fixture easier to insert.

### 5.2. Database Ownership and Migration Ownership

`inventory` owns the logical stock schema; `ordering` must not update `inventory_stock` directly in production code. Yet a team may choose to manage physical migrations centrally for safe deployment. **Business ownership** does not have to mirror migration folder layout, provided there is a review process involving the responsible owners for every DDL change.

## 6. Creating Small, Clear, Reproducible Fixtures

A good fixture for reservation tests must represent **the exact state before execution**. Example in `src/test/resources/fixtures/inventory/clean-and-seed.sql`:

```sql
-- Delete child table before parent table to satisfy foreign key.
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;

INSERT INTO inventory_stock(sku, available)
VALUES
    ('SKU-AVAILABLE', 3),
    ('SKU-EMPTY', 0),
    ('SKU-LARGE', 100);
```

Meaning of each row:

| Fixture | Initial value | Test using it |
| --- | --- | --- |
| `SKU-AVAILABLE` | `available = 3` | Reserving `2` succeeds, leaving `1` |
| `SKU-EMPTY` | `available = 0` | Reserving `1` must be rejected |
| `SKU-LARGE` | `available = 100` | Testing large quantities/boundary values when needed |
| Nonexistent SKU | No row | Testing distinction between “not found” and “out of stock” if the contract distinguishes them |

Do not generate 500 random products for a test that only needs one SKU. Large fixtures obscure data relationships and make it hard for readers to see which rows a test depends on.

### 6.1. Using Stable Keys When Tests Need Cross-References

When a test must reference the same request across multiple tables, fixed UUIDs can be used, for example:

```sql
-- Example used only for a test checking an existing reservation.
INSERT INTO stock_reservation (
    reservation_id, request_id, sku,
    quantity, status, expires_at
) VALUES (
    '00000000-0000-0000-0000-000000000111',
    '00000000-0000-0000-0000-000000000222',
    'SKU-EMPTY',
    1, 'ACTIVE', '2030-01-01T00:00:00Z'
);
```

In this example, `available = 0` represents **unreserved remaining quantity**; reservation `1` is recorded separately. The date `2030-01-01` is only illustrative and not a permanently valid fixture: when testing “active” holds, use a controllable `Clock` or a timestamp computed from the test clock rather than assuming a hardcoded date is always in the future.

**Do not pre-insert a reservation in a test meant to prove that `reserve` creates a new reservation.** Keep the “no reservation yet” fixture and the “already held” fixture separate for their distinct purposes.

### 6.2. Distinguishing Valid Data and Boundary Data

A trustworthy fixture set should intentionally cover key edge cases:

- `available = 0`: insufficient stock.
- `available = 1`: boundary between two competing requests.
- `available = 3`, reserve `3`: exact match.
- Reserve `4` when `3` available: exceeds stock.
- Nonexistent SKU: what error does the contract return?
- Duplicate request ID: same payload or modified payload?
- Expired record: right at expiration time, `>` vs. `>=` comparison?

Boundary values should be **placed in the specific test** or a dedicated fixture, rather than stuffing every state into one global baseline script and exposing every test to excessive noise.

## 7. Loading Fixtures with `@Sql`

Spring Test supports `@Sql` to execute scripts before or after tests, which is convenient when you want readers to see the exact input data without running an entire upstream workflow to create it.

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
    scripts = "/fixtures/inventory/clean-and-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryDatabaseModuleTests {

    @Autowired InventoryReservations reservations;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reservesFromKnownStartingBalance() {
        var request = new ReserveStock(
            "SKU-AVAILABLE", 2,
            UUID.fromString("00000000-0000-0000-0000-000000000333")
        );

        var receipt = reservations.reserve(request);

        Integer available = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, "SKU-AVAILABLE"
        );
        assertThat(receipt.reservationId()).isNotNull();
        assertThat(available).isEqualTo(1);
    }
}
```

The test above assumes a sample public contract:

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReserveStock(String sku, int quantity, UUID requestId) {}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

These records/interfaces are API examples and require validation, implementation, transactions, and domain errors in a real project. `@Sql` resolves scripts from the **test classpath**; if the file does not exist at the specified location, the test fails. There is no need to duplicate seeding logic in the test method if the script already guarantees the preconditions.

### 7.1. `@Sql` Before and After Tests

You can write:

```java
@Sql(
    scripts = "/fixtures/inventory/clean-and-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Sql(
    statements = {
        "DELETE FROM stock_reservation",
        "DELETE FROM inventory_stock"
    },
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
class InventoryDatabaseModuleTests {
    // ...
}
```

This strategy makes sense when tests **do not** run in parallel on the same tables/schema. If another test operates on the same tables concurrently, a blanket `DELETE` can wipe its data. For parallel tests, use separate schemas/databases or partitioned keys and controlled cleanup.

When combining `@Sql` with `@Transactional` on a test class, SQL statements can join the **test-managed transaction** depending on transaction manager configuration. If you need fixtures committed before another thread reads them, configure `@Sql`'s transaction mode explicitly and verify cleanup behavior. Do not assume every script commits independently.

### 7.2. Why SQL Fixtures Should Not Replace Migrations

`@Sql` is well suited for **seeding/resetting data**. Flyway/Liquibase is suited for **creating and upgrading schemas**. Mixing `CREATE TABLE` into per-test fixture scripts invites “table already exists” errors, creates DDL diverging from production, and slows down the suite.

A common execution order:

```text
Fresh database container
  ↓
Spring Boot + Flyway/Liquibase applies migrations
  ↓
Spring context boots the module under test
  ↓
@Sql or fixture builder seeds initial state
  ↓
Invoke the module API
  ↓
Assert behavior + database state
  ↓
Cleanup/reset per chosen strategy
```

## 8. Loading Fixtures with `JdbcTemplate` or Repositories

`@Sql` is very transparent for tables and constraints you want visible. However, when fixtures depend on parameters or vary across many cases, domain-named helpers can be easier to maintain.

### 8.1. `JdbcTemplate` in Test Setup

```java
@BeforeEach
void seedKnownStock() {
    jdbc.update("DELETE FROM stock_reservation");
    jdbc.update("DELETE FROM inventory_stock");
    jdbc.update(
        "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
        "SKU-AVAILABLE", 3
    );
}
```

This setup belongs in a test class with `JdbcTemplate` injected and `org.junit.jupiter.api.BeforeEach` imported, and **should not be combined** with `@Sql` performing the exact same seed operations. Choose one primary seeding mechanism per test group so data provenance stays clear.

The advantage of SQL/`JdbcTemplate` is verifying the **real schema and constraints** rather than going through production setup methods. The tradeoff is coupling fixtures to table/column names, which must be updated when migrations intentionally change them.

### 8.2. Using Repositories to Build Valid Aggregates

If a test targets a use case on valid domain data and does not need to verify detailed SQL/constraints, an internal repository can be used via a setup helper **inside the owning module's tests**. That reduces coupling to DDL, though with a caveat: if that same repository mapping has a bug, the fixture itself may fail or mask the bug before the method under test runs.

A selection guideline:

| Test objective | Preferred setup | Why |
| --- | --- | --- |
| Testing repository native queries/constraints | SQL/`JdbcTemplate` or `@Sql` | Does not rely on the very method being verified |
| Testing use cases with valid aggregates | Factory/builder + repository | Expresses domain intent with fewer table details |
| Testing JPA mappings | Entity factory + repository, `flush`/`clear` | Tests mappings and database write timing |
| Testing migrations from an empty DB | No self-created schema fixtures | Migrations must construct the schema themselves |
| Testing boundary data disallowed by domain layer | Deliberate SQL if DB allows it | Test may need to prove the final DB constraint rejects invalid data |

### 8.3. Fixture Builders Are Test Tools, Not New Domain APIs

Instead of repeating `insertCustomer(...)`, `insertOrder(...)`, `insertReservation(...)` in every test, you can create a test helper:

```java
// Illustrative fixture helper code, not an application module API.
final class StockFixture {
    private final JdbcTemplate jdbc;

    StockFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void available(String sku, int amount) {
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            sku, amount
        );
    }
}
```

Do not build a giant “`test-common` module” containing every domain factory and forcing all tests to know every module's schema. Helpers should live in the appropriate test scope with clear responsibilities.

## 9. Real Databases for Trustworthy Schemas: Testcontainers

If production uses PostgreSQL and migrations include `TIMESTAMPTZ`, `UUID`, partial indexes, or specific constraints, verify them against **real PostgreSQL** in an ephemeral environment. Testcontainers spins up such an engine, though it does not generate migrations or fixtures on its own.

### 9.1. Combining `@ApplicationModuleTest` with `PostgreSQLContainer`

Illustrative example, assuming Spring Boot supports `@ServiceConnection` (Spring Boot 3.1+) and the project includes compatible Testcontainers, PostgreSQL driver, Spring Modulith test starter, and Flyway dependencies:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.jdbc.Sql;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
@Sql(
    scripts = "/fixtures/inventory/clean-and-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryPostgresModuleTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryReservations reservations;
    @Autowired JdbcTemplate jdbc;

    @Test
    void schemaAndFixtureSupportReservation() {
        var result = reservations.reserve(
            new ReserveStock(
                "SKU-AVAILABLE", 2,
                UUID.fromString("00000000-0000-0000-0000-000000000333")
            )
        );

        Integer available = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, "SKU-AVAILABLE"
        );
        Integer reservationsCount = jdbc.queryForObject(
            "SELECT count(*) FROM stock_reservation WHERE reservation_id = ?",
            Integer.class, result.reservationId()
        );

        assertThat(available).isEqualTo(1);
        assertThat(reservationsCount).isEqualTo(1);
    }
}
```

This is a **test wiring pattern**, not a standalone program: it requires implementations of `InventoryReservations`, entities/repositories, migrations, and datasource configuration. `postgres:16-alpine` is an illustrative major version; choose a version matching production. Project config can use `spring.jpa.hibernate.ddl-auto=validate` and `spring.flyway.enabled=true` to ensure migrations create tables before JPA runs.

The test confirms both updated stock data and the newly created reservation record. If you only checked a mock invocation or `available` in memory, you would not know whether migrations created the proper tables and constraints.

### 9.2. Testcontainers Does Not Manage Schema Versions Automatically

The container only provides the **database engine**. A test can run against PostgreSQL and still have the wrong schema if:

- Flyway is disabled by an active profile.
- The project runs `ddl-auto=create` instead of migrations.
- A test script creates different tables from production.
- Tests use migrations missing a module or out of order.
- A container database is reused with uncontrolled leftover schema/data.

Therefore, verify that migrations actually run and control the initial state. The simplest, safest way for **a fresh-migration test** is to create a clean database/schema.

### 9.3. Alternative Connection Wiring: `@DynamicPropertySource`

When not using `@ServiceConnection`, you can supply datasource properties from the container:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

These annotations/types belong to `org.springframework.test.context.DynamicPropertySource` and `DynamicPropertyRegistry`. The method must sit inside a test class owning `postgres` managed by Testcontainers' lifecycle. Generally pick **one** datasource wiring approach to avoid unnecessary overlapping configurations.

## 10. Can H2 Be Used for Schemas and Fixtures?

H2 is a **real database engine**, not a mock repository. It can help test simple CRUD and mappings, but it does not prove PostgreSQL-specific migrations work.

Illustrative test configuration example:

```properties
spring.datasource.url=jdbc:h2:mem:inventorytest;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
```

To run this, the project needs the H2 dependency, the active profile, and **H2-compatible migrations**. The PostgreSQL migration using a partial index in Section 4 may not be supported with the same syntax by H2. If a project uses both engines, maintain an explicit migration/test matrix policy; never quietly strip difficult constraints from the test schema just to turn tests green.

| Need | H2 | PostgreSQL in Testcontainers |
| --- | --- | --- |
| Simple CRUD testing | Usually suitable | Suitable, though heavier |
| Basic `@Entity` and repository checks | Useful | Closer to production |
| Partial indexes, `TIMESTAMPTZ`, PostgreSQL native SQL | Not guaranteed | **Recommended** |
| Testing PostgreSQL migrations | Insufficient substitute | **Recommended** |
| Testing locks/isolation under concurrency | Has different semantics | **Recommended** production-type engine |
| Startup speed | Typically fast | Incurs container/runtime cost |

H2 in PostgreSQL compatibility mode only helps with certain syntax; **it does not become PostgreSQL**. If you use H2 for fast feedback, keep a PostgreSQL test layer for critical invariants and migrations.

## 11. Designing Isolation So Tests Do Not Interfere with One Another

A module test needs clear answers to: **Who cleans up data? When is it cleaned? Which tests can run in parallel?**

### 11.1. Data Reset Options

| Strategy | Suitable when | Things to control |
| --- | --- | --- |
| `@Sql` cleanup + seed before each test | Sequential tests, small schema | Foreign key deletion order, transactions |
| `@Sql` cleanup after each test | Keeping DB clean after each case | Cleanup must run even when tests fail; parallel runs easily conflict |
| Transaction rollback around test | Testing within a single transaction only | Can mask post-commit failures; worker threads have separate transactions |
| Fresh schema/database per class/suite | Testing migrations or strong isolation | Startup cost, resources, versioning |
| Test-partitioned IDs/SKUs | Tests share a database | Avoid blanket deletes; prevent collisions and clean up per namespace |
| Managed reusable container | Large suites optimizing startup | Explicit schema/data reset; never assume an always-clean environment |

PostgreSQL example:

```sql
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;
```

The order is correct because `stock_reservation.sku` has a foreign key to `inventory_stock.sku`. Using `TRUNCATE ... CASCADE` can wipe **unexpectedly many tables**; use it only when the schema/test database is fully controlled by the suite. Never run broad cleanup commands on a database shared with real data.

### 11.2. Why a Test Transaction Sometimes Undermines the Lesson

Spring Test can open a transaction around a `@Transactional` test method and roll it back on completion. That helps isolation, yet when the goal is testing **real commits**, `AFTER_COMMIT` events, lock releases, or multi-threaded interactions, an enclosing test transaction can:

- Cause the service to join the test transaction instead of committing on its own.
- Prevent post-commit listeners from firing as they do in production.
- Make fixtures invisible to other threads/connections prior to commit.
- Mask issues that only arise at commit time.

When testing a module's commits and rollbacks, **do not place `@Transactional` on the test class by default**. If needed, separate transactional rollback tests from integration tests with real commits, and ensure input data is committed before launching concurrent threads.

### 11.3. Module Isolation and Data Isolation Are Two Different Things

`@ApplicationModuleTest` provides `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` bootstrap modes; these constrain **Spring beans/modules**. They **do not automatically create a separate schema for Inventory**, do not block SQL strings from querying Ordering tables, and do not clean up the database after tests.

Database boundaries must be enforced through table ownership, migrations, test data policies, and—when required—database permissions or separate schemas.

## 12. Fixtures Must Reflect Time, Money, and Boundary Data

Subtle bugs rarely hide in a plain happy-path record; they hide in the **semantics of input values**.

### 12.1. Time

Avoid tests like:

```java
// Easily flaky: depends on when the test runs.
Instant expiresAt = Instant.now().plusSeconds(1);
```

If CI slows down, the deadline can expire before assertions execute. For services accepting an injected `Clock`, use a fixed clock in tests:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-04-10T09:00:00Z"), ZoneOffset.UTC
);
```

Then construct `expiresAt` fixtures before/after that fixed instant to test the exact `expiresAt <= now` boundary. Expiration tests should pick exact business conditions and **avoid sleeping for real wall-clock time** when the clock can be controlled.

When using SQL fixtures with fixed timestamps, verify that the service actually uses the injected clock rather than calling `Instant.now()` internally. Fixing a clock in a test achieves nothing if production code ignores it.

### 12.2. Money and Decimals

If the `ordering` module has an order totals table, fixtures should use appropriate `DECIMAL/NUMERIC` types and `BigDecimal`, never `double` for monetary comparisons. Tests should verify rounding, scale, currency, and boundary values per contract.

Across database engines, precision/scale and type mappings can differ. A passing H2 test does not confirm PostgreSQL preserves decimal values identically if schemas are not equivalent.

### 12.3. Null, Unique, and Foreign Key Constraints

Fixtures also need invalid cases **when testing constraints**:

```sql
-- In a dedicated test, the database must reject negative quantities.
UPDATE inventory_stock
SET available = -1
WHERE sku = 'SKU-AVAILABLE';
```

Do not put this SQL in a shared seed script: it would break every test during setup. Constraint tests should **deliberately attempt to write invalid data**, assert the expected exception, and verify existing state remains intact.

For example, another test might insert two reservations with the same `request_id` to test `UNIQUE`; ensure each test has clean state and that the failure surfaces at the expected flush/commit point.

## 13. Testing Schemas with Assertions, Not Just Hoping Startup Succeeds

Successful migration startup is a necessary condition, not proof that every constraint protects your data.

### 13.1. Testing a Check Constraint

```java
@Test
void databaseRejectsNegativeAvailability() {
    assertThatThrownBy(() -> jdbc.update(
        "UPDATE inventory_stock SET available = ? WHERE sku = ?",
        -1, "SKU-AVAILABLE"
    )).isInstanceOf(DataAccessException.class);

    Integer available = jdbc.queryForObject(
        "SELECT available FROM inventory_stock WHERE sku = ?",
        Integer.class, "SKU-AVAILABLE"
    );
    assertThat(available).isEqualTo(3);
}
```

This example requires importing `org.springframework.dao.DataAccessException` and static `assertThatThrownBy`. It assumes `SKU-AVAILABLE = 3` is seeded, the test is not wrapped inside an enclosing transaction that becomes unusable on error, and the failing statement executes in its own appropriate transaction. In PostgreSQL, **a failed SQL statement inside an active transaction marks that transaction as aborted** until rollback; subsequent reads in that same transaction will keep failing. Therefore, constraint tests should manage transactions explicitly (e.g., separate auto-commit `JdbcTemplate` operations outside a test transaction) or read state after the failed transaction rolls back.

### 13.2. Testing Foreign Keys and Uniqueness

Valuable test cases include:

- Inserting a reservation pointing to a nonexistent SKU → database rejects it.
- Inserting two reservations with the same `reservation_id` → database rejects it.
- Inserting two reservations with the same `request_id` → database rejects it via unique constraint.
- Inserting `quantity = 0` → check constraint rejects it.
- Inserting `status = 'UNKNOWN'` → check constraint rejects it.

Tests should verify the **postcondition that no invalid row was committed**, rather than just calling `assertThrows` and stopping. The goal is confirming the database enforces the constraint and leaves no inconsistent state behind.

### 13.3. Testing Upgrade Migrations

There are two distinct questions:

1. **Fresh install:** can all migrations apply cleanly to an empty database?
2. **Upgrade:** when a database is already at a previous version containing realistic valid data, do new migrations run without corrupting data semantics?

Testing a fresh DB from `V1` to `Vn` answers the first question. To answer the second, simulate a **prior-version snapshot/schema**, seed realistic rows, run the new migration, and assert data integrity. Do not treat “empty DB migrated cleanly” as sufficient for every production upgrade.

Migrations should also be designed for backward compatibility and deployment timing if old and new application instances coexist briefly. That is a schema operations concern, not merely a fixture-writing concern.

## 14. Events and Input Data Must Share the Same Semantics

Suppose Inventory publishes `StockReserved` after a reservation is accepted. The fixture has three SKUs and zero reservations before the test. The test executes a hold command and expects:

1. The stock row changed as expected.
2. The reservation record was durably persisted.
3. The event describes **the exact newly created reservation**, not pre-seeded data.
4. If the transaction rolls back, consumers must not treat the reservation as committed.

If listeners are asynchronous, verify event redelivery, retries, and idempotency according to configuration. `@ApplicationModuleTest` helps test events within module scope; tests involving consumers in other modules require appropriate bootstrapping or integration tests.

### 14.1. Fixtures Can Mask Event Bugs

Anti-pattern:

```text
Fixture inserts reservation R-1
↓
Service handles a different request
↓
Test queries and finds R-1, concluding the service published the event / wrote data
```

This is a **false positive** because the expected row existed before the action. To test events and side effects properly, use fresh traceable IDs, compare row counts before and after, and verify payloads belong to the action under test.

### 14.2. Testing After Commit

A test with `@Transactional` rolling back at the end can prevent `AFTER_COMMIT` listeners from firing. When testing post-commit events, configure fixtures and transactions so the service genuinely commits, then await/assert listener outcomes. Do not just call `Thread.sleep(...)` for a fixed duration; poll a completion condition with an explicit timeout.

## 15. Protecting Module Boundaries While Creating Test Data

A fixture in Inventory's tests may touch Inventory tables to set up scenarios. Yet production code in Ordering must not run `UPDATE inventory_stock` simply because both modules share a datasource.

In `inventory/reservations/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

And in `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

Structural verification:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void boundariesRemainEnforced() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` catches typical violations: cycles between application modules, references to internals of closed modules, and dependencies exceeding `allowedDependencies`. It **does not inspect raw SQL strings** to see if one module writes to another module's tables, nor does it validate migrations or fixtures.

That is why two parallel test groups are necessary:

- **Architecture test:** Is `ordering` allowed to know about `inventory.internal.StockRepository`? (No.)
- **Database/module test:** Given an accurate schema and initial data, does `InventoryReservations.reserve(...)` preserve invariants and persist state properly?

### 15.1. Choosing Bootstrap Mode for Module Tests

| Mode | Module scope | Data to prepare |
| --- | --- | --- |
| `STANDALONE` | Module under test | Fixtures for that module; test doubles for external collaborators if needed |
| `DIRECT_DEPENDENCIES` | Module plus its direct dependencies | May require fixtures for target modules; physical DB may still be shared |
| `ALL_DEPENDENCIES` | Includes transitive dependencies | May require broader migrations, seeds, and test infrastructure |

Example testing `ordering` calling real Inventory:

```java
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingWithInventoryModuleTests {
    // Controlled Inventory + Ordering fixture setup.
    // Call Ordering API and assert state across related modules.
}
```

`BootstrapMode` must be imported from `org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode`; this snippet is a **structural template** without assertions yet. Bootstrap scoping **does not automatically** create new databases or seed direct dependencies: the test author remains responsible for setup.

## 16. Common Mistakes When Creating Schemas and Input Data

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| H2 passes, PostgreSQL fails during migration | SQL dialect/index/type mismatch | Test production migrations on PostgreSQL |
| Table missing when `@ApplicationModuleTest` starts | Flyway/Liquibase did not run or wrong location | Check datasource, migrations, and active profiles |
| `relation already exists` | DDL ran twice via Flyway, Hibernate, or init scripts | Designate a single DDL owner |
| Test passes alone, fails in suite | Duplicate fixture IDs, leftover rows from earlier test | Deterministic reset/cleanup; isolate parallel tests |
| Test occasionally expires before assert | Real wall-clock timeout too short | Inject `Clock`, use controlled test timestamps |
| Fixture `INSERT` fails with FK error | Wrong parent/child insertion order | Seed parent tables before child tables; clean up in reverse order |
| Event test sees no listener output | Transaction never committed, listener out of scope | Test real commit, bootstrap consumer properly |
| Constraint test cannot re-read DB | PostgreSQL transaction aborted after failed SQL | Roll back first, then read in a separate transaction |
| Test data diverges from production | Schema generated via `ddl-auto` differs from migrations | Use real migrations and a production-type DB |
| Data disappears during parallel tests | `DELETE`/`TRUNCATE` on shared tables | Separate databases/schemas or test-scoped namespaces |
| Stock-update test passes without running service | Fixture already pre-seeded postcondition | Separate input fixtures from action-generated outputs |
| Fresh DB migration passes, production upgrade fails | Tested only fresh migrations, not existing data | Add upgrade migration tests with pre-existing rows |

### 16.1. Ordered Debugging Workflow

1. **Identify the engine:** Which H2, PostgreSQL container, or datasource is the test actually using?
2. **Identify the DDL source:** Flyway, Liquibase, Hibernate, or init script? Are multiple running?
3. **Identify the migration version:** Have tables and constraints reached the expected version?
4. **Identify the fixture:** Which script/builder seeded data, into which database/schema, before the test or inside which transaction?
5. **Identify isolation:** Could another test or thread interfere with rows?
6. **Identify the action:** Did the test invoke the real Spring bean API, or just a mock/pre-seeded fixture?
7. **Identify the commit:** Is the asserted state durably persisted in the DB or only in the persistence context?
8. **Identify the contract:** Do expected business states match the true owner and contract semantics?

Avoid tweaking `assert` statements to make a test green before knowing the **actual initial state** of the database.

## 17. CI Quality Gate for Schemas and Fixtures

A lean yet meaningful pipeline:

```text
Pull request
   |
   +-- Compile + unit tests
   |      -> Fast verification of logic with mocks/fakes
   |
   +-- ModularityTests / ApplicationModules.verify()
   |      -> No cycles, no internal imports, valid allowedDependencies
   |
   +-- Testcontainers: fresh PostgreSQL database
   |      -> Apply production migrations
   |      -> Load versioned/deterministic fixtures
   |      -> @ApplicationModuleTest with real persistence
   |      -> Verify constraints, transactions, and invariants
   |
   +-- Event / contract / integration tests
   |      -> Payload, commit, retry, idempotency, consumers
   |
   +-- All required gates pass -> eligible for merge review
```

### 17.1. Operational Conditions

- CI must provide a container runtime or supported Testcontainers environment if tests require PostgreSQL containers.
- Database images should be pinned to compatible versions and pulled from approved registries per organizational policy.
- Never run fixtures or resets against production databases or with production credentials.
- Every job must have deterministic database state; parallel tests must not wipe each other's rows.
- Migrations must execute against an appropriate database, and migration failures must fail CI.
- `ModularityTests` and module database tests must actually be discovered by the test runner.
- Tests relying on native SQL/constraints must not silently fall back to H2 when containers fail to start.
- Report clear failure causes: migration, datasource startup, fixture, assertion, or timeout.

For example, a Maven project may use `./mvnw -B test` alongside a separate integration test stage if Surefire/Failsafe are configured that way; Gradle uses the test tasks defined in the build. **Never assume one command automatically runs every test**: verify test naming, tags, profiles, and test discovery configuration.

### 17.2. When Schemas Change, Which Tests Must Run?

| Change type | Key gates |
| --- | --- |
| Adding a `NOT NULL` column | Fresh and upgrade DB migrations; review fixtures missing values |
| Changing `VARCHAR` to enum/check | Schema tests, boundary data seeds, consumer mappings |
| Adding a unique index | Tests for duplicate legacy data, concurrency, and idempotency |
| Changing how `expires_at` is stored | Timezone tests, boundary timestamps, queries, and indexes |
| Changing foreign keys between tables | Seed/cleanup order tests, data ownership checks |
| Changing cross-module repositories/APIs | `ApplicationModules.verify()`, module tests, and consumer contracts |
| Changing post-commit event emission | Transaction/event/integration tests |

## 18. Hands-On Exercise: Building Schemas and Seeds for the Seating Module

A ticketing system has a `seating` module with API `SeatHolds.hold(showId, seatId, requestId)` and a seat-hold table. Invariant: **within a single show, a seat cannot have two active holds simultaneously**.

### 18.1. Requirements

1. Design `seat` and `seat_hold` tables with primary keys, foreign keys, status, expiration, and an idempotency key.
2. Choose Flyway/Liquibase migrations for PostgreSQL and describe how to run them on a fresh DB in Testcontainers.
3. Write fixtures for one show with seat `A-01` available, seat `A-02` already held, and a nonexistent request.
4. Attach fixtures to `@ApplicationModuleTest` via `@Sql` or an intentional builder.
5. Write tests for successful seat hold, already-held seat, duplicate request ID, and two competing requests with different IDs.
6. Test expiration rules at a timestamp controlled via `Clock` rather than sleeping.
7. Explain how data is cleaned up for repeated suite runs and parallel execution.
8. Write `ApplicationModules.verify()` to prevent Booking from importing Seating's internal repository.
9. Choose mandatory CI gates for schemas, transactions, events, and integration.

### 18.2. An Illustrative Schema Option

```sql
CREATE TABLE seat (
    show_id UUID NOT NULL,
    seat_id VARCHAR(40) NOT NULL,
    PRIMARY KEY (show_id, seat_id)
);

CREATE TABLE seat_hold (
    hold_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    show_id UUID NOT NULL,
    seat_id VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (show_id, seat_id) REFERENCES seat(show_id, seat_id),
    CONSTRAINT ck_seat_hold_status
        CHECK (status IN ('ACTIVE', 'RELEASED', 'EXPIRED'))
);
```

**This schema alone is not yet sufficient to prevent duplicate holds over time.** Adding `UNIQUE(show_id, seat_id)` across all of `seat_hold` would cause an old `EXPIRED` record to block new holds. If using a partial unique index:

```sql
CREATE UNIQUE INDEX uq_active_seat_hold
    ON seat_hold(show_id, seat_id)
    WHERE status = 'ACTIVE';
```

you also need to design **how expired rows transition from `ACTIVE` to `EXPIRED` before issuing a new hold**, under appropriate transactions and locking. The passage of `expires_at` **does not automatically flip a partial index predicate**; you cannot simply put `now()` in an index predicate to express a time-varying “only non-expired holds” rule. The point of this exercise is showing that **DDL, hold-issuing algorithms, and expiration fixtures/tests must share the same semantics**.

### 18.3. Sensible Initial Data

Fixtures derived from a fixed test clock include:

- Seat `A-01` exists with no `ACTIVE` hold.
- Seat `A-02` has an `ACTIVE` hold with `expiresAt` later than the test instant.
- `requestId` is a fixed UUID so idempotency can be tested.
- A nonexistent `showId` to test foreign key or corresponding domain errors.

When testing `hold(A-01)`, **do not pre-seed a hold for A-01**. When testing `hold(A-02)`, fixtures must intentionally seed the occupied state. When testing expiration, advance/control the clock and run the contract's release/state-transition process before asserting the seat can be held again.

### 18.4. Inter-Module Dependency Rules

In `seating/holds/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("holds")
package com.example.tickets.seating.holds;
```

In `booking/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "seating::holds"
)
package com.example.tickets.booking;
```

And verification:

```java
@Test
void boundariesHold() {
    ApplicationModules.of(TicketsApplication.class).verify();
}
```

The architecture test blocks references like `booking → seating.internal.SeatHoldRepository`, **without automatically proving** the double-booking constraint. The PostgreSQL test with fixtures and two competing transactions protects the data invariant. You need both, plus event tests if Seating publishes `SeatHeld`.

## 19. Final Checklist

- [ ] Clearly distinguish schemas, migrations, reference data, fixtures, and data produced by the test action.
- [ ] Pick **one DDL source of truth** per test type; do not accidentally mix Flyway, Hibernate `create`, and init scripts.
- [ ] Production migrations run on an appropriate database; tests do not rely solely on a simplified H2 schema.
- [ ] Critical constraints (PK, FK, unique, check) are documented and covered by protective tests.
- [ ] Fixtures contain only necessary input data and never pre-seed the output the test intends to prove.
- [ ] All IDs, stock counts, statuses, timestamps, and boundary values are chosen deliberately.
- [ ] Tests use `@Sql`, `JdbcTemplate`, or builders consistently without duplicated seeding across multiple places.
- [ ] Insertion and cleanup order respects foreign keys; tests do not delete another test's data.
- [ ] Tests run repeatably regardless of execution order, wall-clock time, or leftover state from prior runs.
- [ ] Commit/rollback tests are not masked by test-managed transactions.
- [ ] Concurrency tests use committed seed data, separate transactions, and verify invariants on a real engine.
- [ ] `@ApplicationModuleTest` uses the right bootstrap mode; module scoping is not confused with schema isolation.
- [ ] Public APIs and internal repositories are separated; `ApplicationModules.verify()` runs in CI.
- [ ] Event and consumer tests verify payload, commit timing, retries, and idempotency.
- [ ] CI genuinely runs migrations, fixtures, and module tests; schema/data errors block merges.
- [ ] Upgrade migrations include tests with legacy data and upgrade paths, not just empty-database creation.

**Takeaway:** **The schema is the storage contract; the fixture is the precondition of the experiment.** If schema and input data are flawed, a green test can create a false sense of security. Use migrations as the source of truth, match the database to the risk, seed small deterministic datasets, isolate every run, and combine `@ApplicationModuleTest` with `ApplicationModules.verify()`, transaction, event, and integration testing. That way both data quality and Spring Modulith boundaries stay protected across every change.
