# Keeping Fixtures Synchronized with Schema and Public APIs

> **Chapter:** Test data  
> **Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verify Spring Modulith architectural boundaries with `ApplicationModules` and module dependency rules; practice `@ApplicationModuleTest`, events, databases, integration tests, and CI quality gates to prevent illegal dependencies and regressions.

## 1. When Adding a Field to the Schema, How Must Fixtures and APIs Change?

A retail application has modules `orders` and `billing`. In V1, orders are persisted with `id`, `sku`, `quantity`, `total_minor`, and `placed_at`; the public `OrderPlaced` event also carries the amount without a currency unit. V2 expands to multi-currency, adding `currency VARCHAR(3) NOT NULL` to `shop_orders` while including `currency` in the event so `billing` calculates accurately.

A developer updates the migration and production Java record, yet forgets to update `OrderFixtures` and older JSON event fixtures. The fallout varies by test path:

| Test path | Symptom when fixtures lag behind | Root cause |
| --- | --- | --- |
| Unit test calling the new constructor | Compilation FAILS missing `currency` | Fixture does not match the new public API |
| SQL seed in repository test | Insert FAILS on `currency NOT NULL` | Fixture does not match the new DB schema |
| Test using only a mock repository | Still PASSES even if runtime insert omits `currency` | Mock masks DB incompatibility |
| Event serialization snapshot | Expected JSON lacks `currency` | Event contract changed yet snapshot was not reviewed |
| External module consumer | Deserialization or monetary calculation breaks | Public API changed without compatibility tests |
| CI runs only structural tests | `ApplicationModules.verify()` PASSES yet migration/runtime FAILS | Architectural gate checks neither schemas nor value contracts |

This is **contract drift** across three surfaces: the **database schema**, the **module's public API**, and **test fixtures**. The practical question is not merely "add `currency` to the fixture", but:

1. What does the new field mean, and where is it mandatory?
2. Under what rules does the migration handle legacy data?
3. Does the public API change stay compatible with existing callers/consumers?
4. Is test data built through the published API or snuck into internal repositories?
5. Which test proves both the schema and API work together on the same scenario?

**Upfront conclusion:** a synchronized fixture is not a mirror of every table column or DTO field. It is a dataset **valid under the contracts the test checks**, strong enough to fail when any contract breaks. When a contract changes intentionally, update fixtures alongside compatibility and negative tests — never tweak things merely to get green builds.

## 2. "Synchronized" Means Verifying Three Dimensions, Not Just Compiling

```mermaid
flowchart TD
    S["Real schema / migration"] <--> F["Fixtures & test-data factories"]
    F <--> A["Public command / event / query APIs"]
    A <--> S
    S --> T["DB integration / migration tests"]
    A --> C["Module / consumer contract tests"]
    F --> T
    F --> C
    T --> G["CI required gate"]
    C --> G
```

| Relationship | What must hold | Best verification |
| --- | --- | --- |
| Fixture ↔ Schema | Column names, nullability, types, enums/checks, FKs, uniques, defaults, generated IDs | Migrations + DB integration tests on a real engine |
| Fixture ↔ Public API | Constructors/DTOs, validation, field names/formats, event versions, semantic values | Unit/module tests and serialization contracts |
| Schema ↔ Public API | Data mapping, transactions, returned values, precision, defaults/backfills | Call real service/repository then query/read APIs |
| Module boundaries | Who owns the schema, who may call the API, which packages are published | `ApplicationModules.verify()` |
| CI ↔ Everything | Tests discovered, real migrations executed, failures block merge | Reports + required checks with real exit codes |

### 2.1. Pick the Right Source of Truth per Layer

- **DB migrations** define the deployed schema state; SQL fixtures should never invent an approximate `CREATE TABLE` bypassing real migrations.
- **Public API/event contracts** define what other modules may observe and how data is interpreted; never infer the API solely from an internal JPA entity.
- **Domain rules** define valid values for quantity/money/currency; never let fixtures supply values that pass DB checks yet violate business rules.
- **Fixture factories** must follow those sources with named, justified defaults instead of unexplainable random values.

Never treat test fixtures themselves as the "source of truth" by loosening migrations or production code to accept whatever old fixtures emit. When a test fails because data is invalid, decide explicitly: **stale fixture or broken contract change**.

### 2.2. Classifying Changes Likely to Cause Fixture Drift

| Change | Risk level | What must be updated beyond factories |
| --- | --- | --- |
| Adding a truly optional nullable column | Low to medium | Default/NULL tests and read mappings |
| Adding a `NOT NULL` column | High | Backfills, fixture inserts, producer validation |
| Changing currency units / precision | High | Value semantics, serialization, consumer math |
| Renaming a column | High | Migrations, SQL seeds, mappers, queries |
| Changing enums or check constraints | Medium to high | Positive/negative data, historical rows |
| Changing keys / foreign keys | High | Seed ordering, identities, and cleanup |
| Adding a public event field | Potentially breaking | Consumer contract tests, event versioning/backward compatibility |
| Moving an event into an internal package | High architecturally | Public API, `@NamedInterface`/dependency rules |
| Switching DB-generated vs. app-assigned IDs | High | Fixture identity, persistence assertions |

## 3. Intentional V1 → V2 Example: One Change, Multiple Contracts

### 3.1. Module and Test Layout

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   ├── OrderPlacementService.java
│   └── internal/
│       └── OrderReportingRepository.java
└── billing/
    └── BillingEventConsumer.java

src/main/resources/db/migration/
├── V1__create_shop_orders.sql
└── V2__add_order_currency.sql

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/
    ├── OrderScenario.java
    ├── OrderContractTestClock.java
    ├── OrderModuleContractTest.java
    ├── OrderSchemaConstraintTest.java
    └── OrderMigrationCompatibilityTest.java
```

Under Spring Modulith's default module detection, `orders` and `billing` are direct application modules beneath `com.example.shop`. `orders` owns the `shop_orders` table; `billing` uses only public contracts like `orders.OrderPlaced`. Never import `orders.internal.OrderReportingRepository` from `billing` to fetch data missing from an event.

### 3.2. The Deployed V1 Contract

V1 assumed all orders used **VND**, so legacy rows stored amounts without a currency code. That is a **business assumption requiring verification**, never an excuse to blindly backfill every production record as VND.

```sql
-- V1__create_shop_orders.sql
CREATE TABLE shop_orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    total_minor BIGINT NOT NULL CHECK (total_minor > 0),
    placed_at TIMESTAMPTZ NOT NULL
);
```

Conceptual V1 public event:

```java
// Illustrates a previously deployed contract; DO NOT declare
// alongside V2 OrderPlaced with the same name in the current source set.
public record OrderPlacedV1(
        java.util.UUID orderId,
        String sku,
        int quantity,
        long totalMinor,
        java.time.Instant occurredAt
) {}
```

If V1 was published to brokers and stored in event logs, V1 payloads may still be redelivered after deploying V2. Such historical fixtures may **intentionally omit `currency`** because they verify backward compatibility. Never "upgrade all old fixtures" and erase test coverage for consumers reading older events.

### 3.3. V2 Migration: Adding Non-Null Currency and Value Checks

```sql
-- V2__add_order_currency.sql
ALTER TABLE shop_orders
    ADD COLUMN currency VARCHAR(3);

-- Valid ONLY if all V1 rows have been verified to be VND.
UPDATE shop_orders
SET currency = 'VND'
WHERE currency IS NULL;

ALTER TABLE shop_orders
    ALTER COLUMN currency SET NOT NULL;

ALTER TABLE shop_orders
    ADD CONSTRAINT chk_shop_orders_currency
    CHECK (currency IN ('VND', 'USD'));
```

Why not start with `ADD COLUMN currency VARCHAR(3) NOT NULL`? On populated tables, that migration fails because existing rows lack a value for the new column. Adding nullable → verified backfill → tightening to NOT NULL is an **expand-then-contract** path easy to test. Transactionality, locking, and zero-downtime rollout depend on your DB engine, table size, and release strategy.

**Never assign `'VND'` to every old row if V1 ever held USD or another currency.** Whenever the "V1 was VND only" assumption does not hold, map from an authoritative source, run controlled data migrations, or leave unresolved states explicitly handled — never turn a backfill into technically valid yet factually wrong data.

### 3.4. Coordinating Decisions Across Three Surfaces at Once

| V2 surface | Rule |
| --- | --- |
| DB `shop_orders.currency` | `NOT NULL`, currently supporting `VND`/`USD` |
| Public `PlaceOrderCommand.currency` | Required; validation rejects null/empty |
| Public `OrderPlaced.currency` | Required for **new V2 events** |
| Happy-path fixtures | Supply explicit currency, e.g., `VND` |
| Negative fixtures | `null`, `""`, `"XYZ"` to verify each layer |
| Historical fixtures | V1 payloads may omit currency to test adapter compatibility |
| DB integration | Seed via real migrations; assert reading `currency` back |
| Consumer contract | Never interpret amounts without currency unless governed by a version policy |

## 4. New Public APIs Need Consistent Validation and Semantics

The types below live in the **root package of `orders`** and serve as contracts in this example.

### 4.1. Public V2 Command

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId,
        String sku,
        int quantity,
        long totalMinor,
        String currency
) {
    private static final Set<String> SUPPORTED =
            Set.of("VND", "USD");

    public PlaceOrderCommand {
        Objects.requireNonNull(orderId, "orderId");
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (quantity <= 0 || totalMinor <= 0) {
            throw new IllegalArgumentException("positive quantity/amount required");
        }
        if (!SUPPORTED.contains(currency)) {
            throw new IllegalArgumentException("unsupported currency");
        }
    }
}
```

These are simple **illustrative** rules. Real applications may use dedicated `Money`/`Currency` types, currency lookup tables, ISO 4217 precision, more than two currencies, and richer validation. What matters is that **fixtures never rely on vague defaults or domain-invalid currencies**.

### 4.2. Public V2 Event

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String sku,
        int quantity,
        long totalMinor,
        String currency,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        if (sku == null || sku.isBlank()
                || quantity <= 0 || totalMinor <= 0
                || !java.util.Set.of("VND", "USD").contains(currency)) {
            throw new IllegalArgumentException("invalid OrderPlaced");
        }
    }
}
```

The example updates `OrderPlaced` to include `currency` to show the impact on fixtures. **Never assume adding a field to a published event is backward compatible.** If V1 consumers remain active or V1 messages remain in brokers, version/upcast/roll out per your deployment contract (Section 11).

### 4.3. Service Persisting V2 Schema and Publishing Public Event

`src/main/java/com/example/shop/orders/OrderPlacementService.java`:

```java
package com.example.shop.orders;

import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPlacementService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.jdbc = jdbc;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public OrderPlaced place(PlaceOrderCommand command) {
        Instant at = clock.instant();

        jdbc.update(
            "INSERT INTO shop_orders "
                + "(id, sku, quantity, total_minor, currency, placed_at) "
                + "VALUES (?, ?, ?, ?, ?, ?)",
            command.orderId(),
            command.sku(),
            command.quantity(),
            command.totalMinor(),
            command.currency(),
            Timestamp.from(at)
        );

        OrderPlaced event = new OrderPlaced(
                command.orderId(),
                command.sku(),
                command.quantity(),
                command.totalMinor(),
                command.currency(),
                at
        );
        publisher.publishEvent(event);
        return event;
    }
}
```

In this example, the service is Spring-managed and called through its proxy so `@Transactional` applies. It does not yet implement a durable outbox, idempotency, or post-commit event delivery; `publishEvent` inside a transaction can be observed by synchronous listeners before commit. Those guarantees require separate verification when implemented. This lesson focuses on **consistent `currency` mapping across command → table → event**.

### 4.4. Minimal Production Clock Configuration

`src/main/java/com/example/shop/orders/OrdersTimeConfiguration.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrdersTimeConfiguration {

    @Bean
    Clock ordersClock() {
        return Clock.systemUTC();
    }
}
```

Injecting `Clock` lets fixtures assert exact timestamps without mutating the global JVM clock.

## 5. One Factory Building Valid Scenarios for Both API and Persistence

A fixture should supply **one scenario identity**, deriving commands and expected assertions from it. Avoid three separate helpers using three conflicting default currencies across commands, SQL seeds, and expected events.

`src/test/java/com/example/shop/orders/OrderScenario.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

record OrderScenario(
        UUID orderId,
        String sku,
        int quantity,
        long totalMinor,
        String currency,
        Instant placedAt
) {
    static final Instant FIXED_AT =
            Instant.parse("2026-01-01T09:00:00Z");

    static OrderScenario newVnd() {
        return new OrderScenario(
            UUID.randomUUID(), "SKU-001", 2, 150000L, "VND", FIXED_AT);
    }

    static OrderScenario newUsd() {
        // 1599 minor units = 15.99 USD under USD semantics.
        return new OrderScenario(
            UUID.randomUUID(), "SKU-USD-001", 1, 1599L, "USD", FIXED_AT);
    }

    PlaceOrderCommand command() {
        return new PlaceOrderCommand(
            orderId, sku, quantity, totalMinor, currency);
    }

    OrderPlaced expectedEvent() {
        return new OrderPlaced(
            orderId, sku, quantity, totalMinor, currency, placedAt);
    }
}
```

Notable points:

- `newVnd()` and `newUsd()` create **valid, currency-consistent data**, not arbitrary currencies.
- `UUID.randomUUID()` is generated **once per scenario**; the same `orderId` drives insert, query, event check, and cleanup.
- `Instant FIXED_AT` is an immutable constant aligned with test `Clock.fixed`.
- `command()` goes through the **public constructor** of `PlaceOrderCommand`. Whenever the public API gains a required field, the compiler/tests fail in one central spot.
- `expectedEvent()` reduces boilerplate; key assertions should still verify **individual fields/DB rows** so the same mapping bug is not copied into both expected and actual.

### 5.1. Focused Factories, Not a "God Fixture"

Never build a `FullOrderFixture` holding everything — JPA entity, SQL row, REST request, event, HTTP response, broker envelope, billing ledger — sharing all fields. When schemas or APIs evolve, a god fixture forces every layer into lockstep and obscures ownership boundaries.

Instead:

| Fixture | Responsibility | What it must NOT do |
| --- | --- | --- |
| `OrderScenario` | Identity, valid business inputs, expected public outcomes | Open transactions or connect to a DB |
| `DbOrderSeed` for repository tests | Insert rows via real schemas/migrations | Alter production tables |
| `PublicOrderEventFixture` | Published versioned payloads | Import `orders.internal` to build events |
| `LegacyOrderPlacedV1Fixture` | Historical payload for compatibility testing | Silently transform V1 into V2 and lose test coverage |
| `BillingScenario` | Side effects/receipts owned by `billing` | Write straight into `orders`'s internal tables |

Split fixtures by **the contract under test**, rather than forcing one mutable object to serve as shared state for every test.

### 5.2. Never "Fix" Broken Fixtures by Weakening Validation

If V1 fixtures called `new PlaceOrderCommand(id, sku, qty, total)` and V2 adds `currency`, three sensible options exist:

1. **Happy-path V2 fixtures:** update the constructor call and supply the published currency.
2. **Negative fixtures:** intentionally pass invalid currency values to test validation via the constructor or JSON adapter.
3. **Historical V1 fixtures:** keep a dedicated V1 payload for deserialization/compatibility tests instead of calling the V2 constructor with `null`.

Never add an overloaded constructor defaulting to `"VND"` on every public API merely so old tests compile. Such a default lets production callers omit `currency` even when V2 business rules require it.

## 6. Testing One Scenario from Public Command to DB Row and Public Event

This is the central check of the lesson: **the same fixture** enters via the module's public entry point, persists under the migrated schema, and emits a public event matching persisted data.

### 6.1. Test Configuration Providing Deterministic Time

`src/test/java/com/example/shop/orders/OrderContractTestClock.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class OrderContractTestClock {

    @Bean
    @Primary
    Clock fixedContractClock() {
        return Clock.fixed(OrderScenario.FIXED_AT, ZoneOffset.UTC);
    }
}
```

Production defines `ordersClock()`; in tests, `@Primary` prioritizes the fixed clock when injecting by type. If a project has colliding bean names, custom qualifiers, or Spring Boot bean-replacement rules, adjust configuration accordingly; `@Primary` does not solve every bean collision.

### 6.2. `@ApplicationModuleTest` Verifying Both Mapping and Event

`src/test/java/com/example/shop/orders/OrderModuleContractTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderContractTestClock.class)
class OrderModuleContractTest {

    @Autowired
    OrderPlacementService service;

    @Autowired
    JdbcTemplate jdbc;

    private record StoredRow(
            String sku,
            int quantity,
            long totalMinor,
            String currency,
            Instant placedAt) {}

    @Test
    void fixtureMatchesPublicCommandDbSchemaAndEvent(
            PublishedEvents published) {
        OrderScenario scenario = OrderScenario.newVnd();

        try {
            OrderPlaced returned = service.place(scenario.command());

            // Public event result.
            assertThat(returned.orderId()).isEqualTo(scenario.orderId());
            assertThat(returned.currency()).isEqualTo("VND");
            assertThat(returned.totalMinor()).isEqualTo(150000L);
            assertThat(returned.occurredAt())
                    .isEqualTo(OrderScenario.FIXED_AT);

            // DB row after the service transaction completes.
            StoredRow row = jdbc.queryForObject(
                "SELECT sku, quantity, total_minor, currency, placed_at "
                    + "FROM shop_orders WHERE id = ?",
                (rs, index) -> new StoredRow(
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    rs.getLong("total_minor"),
                    rs.getString("currency"),
                    rs.getTimestamp("placed_at").toInstant()
                ),
                scenario.orderId()
            );

            assertThat(row).isNotNull();
            assertThat(row.sku()).isEqualTo("SKU-001");
            assertThat(row.quantity()).isEqualTo(2);
            assertThat(row.totalMinor()).isEqualTo(150000L);
            assertThat(row.currency()).isEqualTo("VND");
            assertThat(row.placedAt()).isEqualTo(OrderScenario.FIXED_AT);

            // Event collected by Spring from the real service.
            assertThat(published.ofType(OrderPlaced.class))
                    .anySatisfy(event -> {
                        assertThat(event.orderId())
                                .isEqualTo(scenario.orderId());
                        assertThat(event.currency()).isEqualTo("VND");
                        assertThat(event.totalMinor()).isEqualTo(150000L);
                    });
        } finally {
            jdbc.update("DELETE FROM shop_orders WHERE id = ?",
                    scenario.orderId());
        }
    }
}
```

**Preconditions before running:**

- The `@ApplicationModuleTest` Spring Boot context must provide `DataSource`, `JdbcTemplate`, transaction manager, and matching migrations; Testcontainers PostgreSQL can pair cleanly with module tests.
- The test must not be wrapped in an outer `@Transactional` that alters commit visibility; here the method carries no such annotation.
- V1/V2 migrations must run against the test DB **before** the service inserts.
- `OrderScenario.newVnd()` generates a unique ID, and cleanup deletes only this scenario's row.
- If asynchronous event listeners cause downstream side effects, give them separate lifecycle isolation; `PublishedEvents` does not prove consumers committed.

**Why three assertion groups?** Code can compile while the SQL insert omits `currency`; SQL can save `currency` while event mapping drops it; or the event can pass while a DB converter writes `USD` instead of `VND`. Verifying all three tiers against the same ID catches drift immediately.

### 6.3. Avoid "Expected = Same Production Logic" Tests

An anti-pattern:

```java
// Weak: if the shared mapper has a bug,
// expected and actual can both be identically wrong.
assertEquals(productionMapper.toEvent(command),
             service.place(command));
```

The stronger test above asserts **meaningful literal expected values** (`VND`, `150000L`) and reads rows back from the DB. `OrderScenario.expectedEvent()` can trim boilerplate in helper tests, yet keep at least one **independent contract test** for critical fields.

### 6.4. Test a Second Currency Too

Never stop after `newVnd()` and assume multi-currency works. Add a `USD` test confirming:

```text
Given:
  fresh orderId, currency=USD, totalMinor=1599
When:
  place(USD scenario command)
Then:
  shop_orders.currency = USD
  shop_orders.total_minor = 1599
  OrderPlaced.currency = USD
  OrderPlaced.totalMinor = 1599
```

In this USD order, `1599` minor units represent `15.99 USD`. For VND, sub-unit conventions differ from USD; never write fixtures assuming "every currency has 2 decimal places". When handling real money, prefer exact monetary types/rounding and test conversions at the right layer.

## 7. Testing Database Constraints with **Intentionally Invalid Data**

`OrderModuleContractTest` proves only the **happy path**. To verify V2 schema constraints really enforce rules, write negative tests sending bad data **directly at the persistence layer**, because the public command constructor already blocks invalid values before SQL ever runs.

### 7.1. Testing `NOT NULL` and `CHECK` in PostgreSQL

`src/test/java/com/example/shop/orders/OrderSchemaConstraintTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertThrows;

import java.sql.Timestamp;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class OrderSchemaConstraintTest {

    @Autowired
    JdbcTemplate jdbc;

    private void rawInsert(UUID id, String currency) {
        jdbc.update(
            "INSERT INTO shop_orders "
                + "(id, sku, quantity, total_minor, currency, placed_at) "
                + "VALUES (?, ?, ?, ?, ?, ?)",
            id, "SKU-001", 1, 1000L, currency,
            Timestamp.from(OrderScenario.FIXED_AT)
        );
    }

    @Test
    void schemaRejectsNullCurrency() {
        UUID id = UUID.randomUUID();
        try {
            assertThrows(DataIntegrityViolationException.class,
                    () -> rawInsert(id, null));
        } finally {
            jdbc.update("DELETE FROM shop_orders WHERE id = ?", id);
        }
    }

    @Test
    void schemaRejectsUnknownCurrency() {
        UUID id = UUID.randomUUID();
        try {
            assertThrows(DataIntegrityViolationException.class,
                    () -> rawInsert(id, "XYZ"));
        } finally {
            jdbc.update("DELETE FROM shop_orders WHERE id = ?", id);
        }
    }
}
```

**Do not put `@Transactional` on these test methods** if a JDBC exception aborts the PostgreSQL transaction and you expect `finally` cleanup to run afterward. Without an outer test transaction, statements run in auto-commit transactions managed by `JdbcTemplate`/`DataSource`, allowing ID-based cleanup after failure.

### 7.2. Negative Tests Must Pinpoint **the Exact Constraint**

`DataIntegrityViolationException` is a broad exception family. To avoid false passes from unrelated failures (FK, wrong column name, missing table):

1. Ensure every field except `currency` is valid.
2. Run a positive control insert with `VND` and confirm the row reads back cleanly.
3. Where the DB driver/constraint naming allows, verify the failure matches `NOT NULL` or `chk_shop_orders_currency` (via SQLState or constraint name per engine).
4. Assert no row remains after the failed insert, not just the exception.
5. Ensure the test runs against the schema created by V2 migrations rather than a test-invented approximate `CREATE TABLE`.

Testing only `assertThrows(IllegalArgumentException, () -> new PlaceOrderCommand(..., null))` verifies **API validation**; it cannot prove the DB table enforces `NOT NULL`. Conversely, DB constraint tests do not prove the public API returns the expected validation error. Both layers complement each other.

### 7.3. Never "Rescue" Broken Seeds with Arbitrary SQL Defaults

V1-style SQL seed:

```sql
-- Broken against V2 schema when currency is NOT NULL:
INSERT INTO shop_orders
    (id, sku, quantity, total_minor, placed_at)
VALUES
    ('11111111-1111-1111-1111-111111111111',
     'SKU-001', 2, 150000, '2026-01-01T09:00:00Z');
```

Never slap `DEFAULT 'VND'` onto the DB column **just to keep old fixtures passing**. If V2 requires callers to supply currency, a DB default hides production bugs that forget currency. Use a DB default only when it is an intentional, compatibility-tested domain/rollout rule.

V2 SQL seeds must declare the field explicitly:

```sql
INSERT INTO shop_orders
    (id, sku, quantity, total_minor, currency, placed_at)
VALUES
    ('11111111-1111-1111-1111-111111111111',
     'SKU-001', 2, 150000, 'VND', '2026-01-01T09:00:00Z');
```

Fixed IDs above work for **one scoped fixture with explicit cleanup**. When tests run in parallel against a shared DB, allocate per-scenario IDs or isolate schemas/transactions to avoid primary-key collisions.

## 8. Migration Tests Must Seed **V1 Data Before Migrating**

Running tests on a database **already at V2** verifies only the end schema, never whether an existing database can upgrade to V2 while preserving data accurately.

A sound migration compatibility scenario:

```text
Given:
  A clean PostgreSQL test database.
  Apply V1__create_shop_orders.sql (no currency column yet).
  Insert V1 row: O_OLD, total_minor=150000, known historical VND.

When:
  Execute V2__add_order_currency.sql through the real migration tool.

Then:
  The V1 row survives with identical ID/SKU/quantity/amount.
  O_OLD's currency = VND, non-null.
  Inserting a V2 row with currency=USD succeeds.
  Inserting a V2 row with currency=NULL or XYZ is rejected by constraints.
  No data was misconverted under policy.
```

### 8.1. A Migration Test Must Not Pre-Build the V2 Schema

Suggested workflow with Flyway + Testcontainers (outline):

1. Create an **isolated** database/schema dedicated to the migration test.
2. Configure Flyway to run **only up to V1**, then insert the V1 seed.
3. Continue `migrate()` to V2 using the **exact production migration files**.
4. Query legacy rows, constraint metadata, and negative/positive inserts.
5. Tear down the test database/schema without affecting running module tests.

Configure Flyway/Testcontainers `target`/`baseline` APIs and lifecycles according to your versions. A plain `@SpringBootTest` that auto-migrates straight to V2 before `@BeforeEach` **fails** to simulate V1 data right before migration.

### 8.2. Historical Data Cannot Be Inferred from Current V2 Fixtures

To test backfills properly, preserve a V1 dataset:

```sql
-- Execute ONLY while the database is still at schema V1.
INSERT INTO shop_orders (id, sku, quantity, total_minor, placed_at)
VALUES (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    'SKU-OLD-001',
    2,
    150000,
    '2025-01-01T09:00:00Z'
);
```

After migration:

```sql
SELECT id, sku, quantity, total_minor, currency, placed_at
FROM shop_orders
WHERE id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
-- Expected: currency = VND; all other fields unchanged.
```

Never delete V1 fixtures just because they "omit currency and look outdated": they represent **valid historical data at V1**. Keep them in migration/compatibility tests with explicit version names, never using them as V2 happy-path seeds.

### 8.3. Negative Backfill When Historical Assumptions Break

Suppose V1 actually permitted USD orders without storing currency. A migration setting every row to VND **succeeds technically yet corrupts business data**. Run historical-data audits/tests verifying that source records let you determine currency unambiguously, or design a migration handling ambiguous cases — never convert everything blindly.

A migration review should answer:

- Which APIs/regions produced V1 data?
- Is there an invariant proving every V1 order used VND?
- If that invariant fails, should the migration halt, use another mapping, or route to manual reconciliation?
- What is the rollback plan if V2 already wrote USD rows?
- Does old code still run against the DB post-migration, and how long is the compatibility window?

Never write a test asserting only `currency IS NOT NULL`: a broken backfill writing VND across all rows still PASSES that check.

## 9. Repository Fixtures and Public API Fixtures Are Not Identical

A database query test may **need direct row inserts** to set up variants hard to construct via public commands (such as historical rows, near-constraint boundaries, or multiple statuses). Still, behavioral module integration tests should favor the **public application service** to exercise real entry points.

### 9.1. Choosing Seed Paths by the Risk You Want to Catch

| Goal | Where to seed? | What is verified? |
| --- | --- | --- |
| `OrderPlacementService` writes event and DB | Public `place(command)` | API validation → persistence → event |
| Repository filtering/queries | Test-scoped SQL or repository seeds | Contrast data, constraints, mappers |
| Migrating from V1 | V1 SQL seed then migrations | Backfill and schema evolution |
| Public event serialization | Public `OrderPlaced` / versioned JSON fixtures | JSON shape, compatibility |
| `billing` consumer | Public event DTO, consumer-owned receipts | Zero imports from `orders.internal` |
| Generated-ID behavior | Real repository/service with matching DB | IDs generated and read back properly |
| After-commit events | Real transactions/outbox/listeners | Beyond mere event publication |

Never craft fixtures by mutating private fields or using reflection on aggregates to inject invariant-breaking states merely because the public API forbids them. When testing legacy/corrupt data handling, label it explicitly as a **corrupt/historical data scenario** using an appropriate harness.

### 9.2. Preventing Mirror Fixtures from Ruining Tests

A dangerous shortcut is calling the same production `toRow()` helper to generate both the **expected** DB row and the actual row. If `toRow()` mis-maps `currency`, both sides match identically in error. Maintain:

- Meaningful literal expected values in at least one contract test.
- Assertions queried back from the real DB after service calls.
- Negative cases for `NOT NULL`, enums/checks, and rounding.
- A second non-VND case proving mapping is not hardcoded.

Test-data factories trim repetition; they must **never eliminate independent test oracles**.

## 10. Public APIs Are Not Only Java Constructors: JSON and Semantics Matter Too

A consumer may receive `OrderPlaced` over an event bus, outbox serializer, or HTTP adapter. Adding `String currency` to the Java record triggers compile errors on old constructor calls, yet **V1 payloads already sitting on a broker** do not recompile. When V2 reads an older message lacking `currency`, decoders can throw or yield `null` depending on serializer configuration.

### 10.1. V1 JSON Is a Historical Contract Test, Not a Broken Fixture

```json
{
  "eventType": "OrderPlaced",
  "version": 1,
  "orderId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  "sku": "SKU-OLD-001",
  "quantity": 2,
  "totalMinor": 150000,
  "occurredAt": "2025-01-01T09:00:00Z"
}
```

V1 JSON **intentionally** omits `currency`. It is synthetic data with zero PII. While V1 events remain in message storage or V1 consumers remain live, keep this fixture as a **historical contract input** with an explicit reading strategy.

New V2 JSON:

```json
{
  "eventType": "OrderPlaced",
  "version": 2,
  "orderId": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "sku": "SKU-USD-001",
  "quantity": 1,
  "totalMinor": 1599,
  "currency": "USD",
  "occurredAt": "2026-01-01T09:00:00Z"
}
```

The `version` and `eventType` fields above are **assumed envelope metadata**. The Java `OrderPlaced` record in Section 4 lacks those two fields; your serializer/adapter defines where envelopes live. Never assume Spring Modulith automatically injects those exact JSON fields.

### 10.2. Compatibility Decisions Must Be Explicit

| Strategy | When appropriate | What fixtures must prove |
| --- | --- | --- |
| Add optional field | Consumers handle absence/default validly | V1 missing field stays semantically right; V2 field is read |
| Versioned event types `OrderPlacedV1/V2` | Breaking schema change | Both V1 and V2 decode/upcast accurately |
| Upcaster from old payloads | Long-lived historical events | Backfill semantics justified, not guessed |
| Dual-read during rollout | Mixed producer/consumer versions live | Consumer handles both message versions |
| Temporary dual-publish | Complex infrastructure transitions | Consumer never records **two business effects** |
| Big-bang cutover dropping V1 | Only when all queues/callers are controlled | Evidence no V1 callers/messages remain |

For example, "deserialize V1 into the V2 record and default `currency = VND`" works only once every V1 event is verified to be VND. If V1 ever held USD, defaulting produces **seemingly valid yet wrong currency data** — far worse than a loud test failure.

### 10.3. An Illustrative Compatibility Adapter

In tests or an explicitly versioned adapter, represent the V1 event:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

record LegacyOrderPlacedV1(
        UUID orderId, String sku, int quantity,
        long totalMinor, Instant occurredAt
) {}

final class OrderEventUpcaster {

    private OrderEventUpcaster() {}

    static OrderPlaced fromVerifiedVndV1(LegacyOrderPlacedV1 old) {
        // Use ONLY when V1 history is verified to be 100% VND.
        return new OrderPlaced(
            old.orderId(), old.sku(), old.quantity(),
            old.totalMinor(), "VND", old.occurredAt());
    }
}
```

In production, if an adapter/versioned type must be shared with multiple consumers, place it in the **proper contract/serialization layer** rather than forcing `billing` to import `orders.internal`. `LegacyOrderPlacedV1` above is illustrative inside `orders`; real projects may expose a published versioned DTO or place conversion inside the broker consumer adapter.

### 10.4. Test Reading Historical Payloads Without Pre-Cleaning Before Decoding

Assuming the project includes Jackson and `jackson-datatype-jsr310`, a contract test can decode V1 JSON into the legacy DTO:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;

class LegacyEventCompatibilityTest {

    private final ObjectMapper json =
            new ObjectMapper().registerModule(new JavaTimeModule());

    @Test
    void v1EventCanBeNormalizedUnderVerifiedVndRule()
            throws Exception {
        String payload = """
            {
              "orderId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
              "sku": "SKU-OLD-001",
              "quantity": 2,
              "totalMinor": 150000,
              "occurredAt": "2025-01-01T09:00:00Z"
            }
            """;

        LegacyOrderPlacedV1 legacy =
                json.readValue(payload, LegacyOrderPlacedV1.class);
        OrderPlaced normalized =
                OrderEventUpcaster.fromVerifiedVndV1(legacy);

        assertEquals("VND", normalized.currency());
        assertEquals(150000L, normalized.totalMinor());
        assertEquals(legacy.orderId(), normalized.orderId());
        assertEquals(legacy.occurredAt(), normalized.occurredAt());
    }
}
```

This test only illustrates **upcasting synthetic V1 data under a verified rule**. It does not verify whether a real broker adapter reads `version`/`eventType` envelope metadata; add a dedicated integration test exercising your real envelope serializer/consumer if used.

### 10.5. Positive V2 Serialization Contracts Must Verify **Field Names**

In JSON, Java's `totalMinor` does not automatically guarantee `total_minor` vs. `totalMinor` in payloads. `@JsonProperty`, naming strategies, and schema registries alter shapes. Verify using the real serializer:

```java
// Inside a contract test with an ObjectMapper configured like production.
OrderPlaced event = OrderScenario.newUsd().expectedEvent();
var tree = objectMapper.valueToTree(event);

Set<String> fields = new HashSet<>();
tree.fieldNames().forEachRemaining(fields::add);

assertThat(fields).containsExactlyInAnyOrder(
        "orderId", "sku", "quantity",
        "totalMinor", "currency", "occurredAt");
assertThat(tree.get("currency").asText()).isEqualTo("USD");
assertThat(tree.get("totalMinor").asLong()).isEqualTo(1599L);
```

This is an **extension fragment**: `objectMapper`, `Set`, `HashSet`, and AssertJ imports must be present in the real test. Never instantiate a bare `new ObjectMapper()` and assume production uses identical settings if your app configures custom naming or serialization modules. To verify outbox/broker shapes, test the actual serializer/persistence adapter used in production.

## 11. Never Synchronize Fixtures by Crossing Module Public APIs

A common organizational mistake: when `OrderPlaced` changes, `billing` tests still want old/missing fields, so the test author calls `orders.internal.OrderJpaRepository` directly to "grab currency". That couples tests to another module's internals and gradually tempts production code to abuse internal APIs too.

### 11.1. Right Path vs. Wrong Path

```text
Right:
  orders (public OrderPlaced contract)
        |
        v
  billing consumer test
    Given: OrderPlaced fixture matching public schema
    Then: billing side effect has right currency/amount

Wrong:
  billing test
     |
     v
  orders.internal.OrderJpaRepository
    -> reads internal entity/row to build events for billing
```

For `billing`, fixtures should rely strictly on the **public `OrderPlaced` contract**. When a test truly needs deep `orders` state setup, pick one of:

- Running a module/integration scenario through public `OrderPlacementService.place(...)`.
- Using module-owned test harnesses/fixtures within a clearly scoped integration test task.
- When real cross-module querying is needed, introducing a **reviewed official API** rather than exposing internal repositories solely for test convenience.

### 11.2. Root Package APIs and `@NamedInterface`

In our illustrative layout, `orders.OrderPlaced` sits in the root package of `orders`, making it public under the default model. If a team prefers grouping events under `orders.events`, configure **named interfaces**:

```java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

And when restricting `billing` to depend solely on the `events` interface:

```java
// File: com/example/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events")
package com.example.shop.billing;
```

This is an **alternative layout** if moving events into `orders.events`, not something added alongside the current example. When using named interfaces:

- Move/import `OrderPlaced` inside the published named package.
- Update `billing` test fixtures to use the newly published type, never `orders.internal`.
- Keep `allowedDependencies` accurate for all module APIs `billing` legitimately uses; avoid accidentally blocking valid dependencies.
- Being Java `public` does not automatically publish a subpackage of a Spring Modulith module under the architectural model.

Never relax `allowedDependencies = {}` or expose `internal` inside a named interface just because tests fell out of sync with the API. Fix fixtures and contracts in alignment with module ownership.

### 11.3. Structural Tests Guard Boundaries, Not Nullability

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches policy-violating dependencies like `billing → orders.internal`, or module cycles. Yet it **does not** know whether `shop_orders.currency` was migrated, whether outbox JSON includes `currency`, or whether V1 consumers handle V2 payloads. That is why schema/API fixture tests are needed alongside `verify()`, never instead of it.

### 11.4. Shared Test Fixtures Must Still Respect Boundaries

Across multiple build modules, publishing `java-test-fixtures` or a test-scoped artifact lets teams reuse synthetic factories. Still, shared helpers should depend on **public contracts** rather than forcing consumer tests to import internal packages. If a fixture reaches for an internal JPA entity just to build an event, split them into:

- **Producer-owned repository fixtures** (internal, `orders` module tests).
- **Public event fixtures** (usable by `billing`).
- **Cross-module integration test setups** through explicit, scoped APIs/harnesses.

Never turn a test-fixture artifact into a backdoor bypassing architectural verification.

## 12. When the Schema Has More Constraints Than the Public API

Not every schema column belongs on an event. `shop_orders` might include `created_by` (audit), `version` (optimistic locking), a generated primary key, or an FK to an internal table. Public `OrderPlaced` need not expose them.

| Schema field/rule | Repository test fixture | Public API test fixture |
| --- | --- | --- |
| `currency NOT NULL` | Must seed valid/intentional negative values | Command/event includes currency per domain |
| `created_by NOT NULL` | Supplies valid audit identity | Often infrastructure-populated; omitted from events |
| `version` for optimistic locking | Sets up/verifies revisions in concurrency tests | May omit revision if consumers do not need it |
| Generated surrogate ID | Do not force IDs when DB owns generation | Use stable business IDs / API-returned IDs |
| FK to internal table | Seed parent with proper ownership/transaction | Never put JPA references into public events |
| Internal JSONB metadata | Seed per storage contract | Never blindly publish all internal metadata |

### 12.1. Missing Fields Can Belong to Infrastructure

If the DB populates `created_at DEFAULT now()` and the application does not take that timestamp from callers, fixtures need not supply `createdAt`. Instead, tests verify:

1. Migrations define the designed default/trigger.
2. Persisted rows hold valid values after save.
3. Public APIs do not force callers to supply infrastructure-owned details.

Synchronization does not mean **copying every DB column into every DTO**; it means every field has a **clear owner and provisioning path**.

### 12.2. Changing Enums or Status Codes

When `status` evolves from `PLACED` to `CONFIRMED`, avoid global search-and-replace across every fixture without accounting for historical events/rows. Separate:

- Current states accepted by the domain.
- Legacy states remaining in DBs/brokers and how they migrate.
- Public event version semantics and consumer expectations.
- Negative cases testing unsupported statuses.

A test where every row already holds the new status misses bugs when reading unmigrated legacy rows.

### 12.3. Numeric Precision and Time Zones Are Contracts

If a DB column changes from `DECIMAL(12,2)` to `BIGINT total_minor`, fixtures change more than `BigDecimal` to `long`. Verify:

- Units (`minor units` vs. major currency units).
- Rounding and overflow behavior.
- Differences across VND, USD, or other currencies.
- Serialized representation (`1599` vs. `15.99`).
- Accurate conversion of historical values.

Similarly, changing `TIMESTAMP` to `TIMESTAMPTZ` is more than editing an SQL seed. Use `Instant`/`Clock.fixed`, explicit zones, and offset conversion tests — never rely on the CI runner's default time zone.

## 13. Change Matrix: Who Updates Fixtures, Who Verifies Compatibility?

Before merging a schema/public-contract change, map the impact:

| Change location | Responsible owner/module | Fixtures to update or preserve | Required tests |
| --- | --- | --- | --- |
| `orders` migration adds `currency` | `orders` schema owner | Update V2 DB seeds; **keep** V1 historical seed | V1→V2 migration, `NOT NULL`/`CHECK` |
| `PlaceOrderCommand` adds field | `orders` public API owner | V2 command factory | Validation/unit/module |
| `OrderPlaced` adds `currency` | `orders` event contract owner | V2 event fixtures; keep V1 fixture per policy | Serialization & consumer compatibility |
| `billing` handles multi-currency | `billing` logic owner | Event fixtures with VND and USD | Consumer behavior & money semantics |
| `orders` moves event package | API/module boundary owner | Imports in client fixtures via named/root API | `ApplicationModules.verify()` |
| `OrderPlacementService` changes mapping | `orders` runtime owner | Scenario expected literal fields | API→DB→event integration |
| CI changes tasks/naming patterns | Build/quality owners | Data unchanged unless needed | Test discovery/reports/required checks |

### 13.1. A Minimal "Contract Drift Tripwire" Suite

For the `currency` change, include at minimum:

1. **Compile contract:** `OrderScenario.command()` builds the public record with the new currency.
2. **Happy-path mapping:** VND service call → persisted row and event both hold `VND`.
3. **Variant mapping:** USD service call → row and event both hold `USD` (catches hardcoded `VND`).
4. **DB constraints:** `currency = NULL` and `XYZ` FAIL at the database.
5. **Migration history:** valid V1 rows remain intact after V2 migration.
6. **Event compatibility:** V1 payloads are handled per policy or explicitly rejected; V2 JSON matches the new schema.
7. **Module boundary:** `billing` never reads `currency` by importing `orders.internal`.
8. **CI discovery:** all tests above run inside required checks.

A compiling constructor test PASSING **does not** replace migration, compatibility, and module-boundary tests.

### 13.2. Mutation/Negative Probes Confirming Gates Actually Catch Drift

Run on a test branch only, then revert:

| Intentional breakage | Gate that must react | If still green, investigate |
| --- | --- | --- |
| Service insert omits `currency` on V2 schema | DB module/integration FAILS | Test uses only fake repo or unmigrated DB |
| Service always publishes `currency="VND"` | USD event contract FAILS | Only VND tested or expected uses same mapper |
| V2 migration skips backfilling old rows | Migration compatibility FAILS | Test starts straight on V2 without V1 seed |
| Serializer renames `totalMinor` to `total_minor` | JSON contract FAILS if camelCase required | Snapshot lacks field assertions or uses wrong serializer |
| Consumer fails to read supported V1 event | Legacy compatibility FAILS | V1 fixture deleted or real decoder untested |
| `billing` imports `orders.internal` | Architectural `verify()` FAILS | Wrong module discovery/allowed deps or skipped test |
| CI drops integration test task | Report/required gate FAILS | Build checks exit code only, not test presence |

**Never merge these mutations.** Negative probes prove each gate detects real drift rather than adding permanently flaky tests.

## 14. CI Quality Gate for Schema, API, and Module Architecture

```mermaid
flowchart TD
    P["Pull request changing schema/API"] --> COM["Compile main + test"]
    COM --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"FAIL"| RED["CI FAIL"]
    ARCH --> MIG["V1 -> V2 migration + schema constraints"]
    MIG --> MOD["@ApplicationModuleTest: public API -> DB + event"]
    MOD --> JSON["Event serialization & legacy compatibility"]
    JSON --> INT["Consumer / integration scenarios"]
    INT --> CHECK["Reports: tests discovered, no skips"]
    CHECK --> GREEN["Required checks PASS"]
    MIG -->|"FAIL"| RED
    MOD -->|"FAIL"| RED
    JSON -->|"FAIL"| RED
    INT -->|"FAIL"| RED
    CHECK -->|"FAIL"| RED
```

### 14.1. Maven: Remember Failsafe When Using `*IT`

```bash
# Structural test discovered by JUnit.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run project's configured verification lifecycle.
./mvnw -B verify
```

`verify` does not automatically execute `*IT` integration tests. Configure Maven Failsafe plugin/phases whenever classes like `OrderPrivacyDbIT` or `OrderMigrationCompatibilityIT` follow that naming convention. Classes ending in `*Test` are typically picked up by Surefire under matching versions/configs; still verify reports.

### 14.2. Gradle: `check` Must Depend on Custom Tasks

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew --no-daemon check
```

`test` requires `useJUnitPlatform()`; if a project defines a separate `integrationTest` task (Testcontainers/Flyway/DB), wire it into `check` or the required CI workflow per build config. In multi-project builds, target the subprojects containing the tests. Never infer from `BUILD SUCCESS` alone that `OrderMigrationCompatibilityTest` actually ran.

### 14.3. Which Reports Prove Synchronization?

| Gate | What must appear in reports/logs |
| --- | --- |
| Architectural | `ModuleArchitectureTest` has executed tests, none skipped |
| Migration | Real V1 dataset migrated to V2; assertions passed |
| Schema constraints | Null/unknown currency rejected by DB |
| Public API | VND/USD commands processed per validation |
| DB mapping | Post-call row has exact amount/currency |
| Published event | `PublishedEvents` sees event with exact fields |
| Serialization | V2 field names/types match published contract |
| Legacy compatibility | V1 payload supported per policy or explicit rejection tested |
| Consumer | Billing processes currencies accurately without touching internal repositories |

Maven reports typically live in `target/surefire-reports`/`target/failsafe-reports`; Gradle reports live in `build/test-results/<task>` and `build/reports/tests/<task>` per module. Check **executed counts**, skipped counts, and test names — not just the final summary line.

### 14.4. Avoid Fake-Green Quality Gates

Never use `-DskipTests`, Gradle `-x test`, `ignoreFailures`, CI `continue-on-error: true`, or shell `|| true` to bypass a test failing because fixtures lagged behind schema changes. If a migration intentionally changes contracts, update code/fixtures/tests and document the evidence in review.

Migration tests can take longer than unit tests. Optimize by reusing Testcontainers infrastructure where safe, yet never demote V1→V2 tests to manual post-release checks if migration risk is critical.

## 15. Diagnosing Specific Failures When Fixtures and Contracts Diverge

| Symptom | Clue | Proper fix |
| --- | --- | --- |
| `constructor ... cannot be applied` | Public Java record gained a required field | Update V2 factory; keep legacy DTO separate if needed |
| `null value in column currency violates not-null constraint` | SQL seed/service omits currency | Check migration/schema, V2 seeds, and service mapping |
| `check constraint chk_shop_orders_currency` | Fixture supplies unsupported currency | Classify as negative test or domain-value bug |
| `column currency does not exist` | DB test missed V2 migration | Run real migrations against the right `DataSource` |
| `duplicate key shop_orders_pkey` | Fixed fixture order ID collides across scenarios | Unique IDs or schema/transaction isolation |
| VND test PASSES while USD FAILS | Mapping hardcoded/defaulted to VND | Add variant fixture; fix mapping |
| V2 DB PASSES while legacy consumer FAILS | V1 event lacks currency/version adapter | Keep V1 fixture and compatibility adapter |
| JSON snapshot diff on `totalMinor` | Serializer naming/schema changed | Review contract; never auto-approve |
| Timestamps shifted by hours | Fixture used local datetime/system timezone | Use `Instant`, explicit zones, `Clock.fixed` |
| Structural `verify()` FAILS | Test or production code accessed internal package | Move to valid public/named interface |
| Structural PASSES yet DB insert FAILS | `verify()` does not check schemas | Add migration + DB integration gate |
| CI green while integration tests did not run | Missing task/Failsafe/JUnit discovery | Check reports; wire required checks |
| Passes alone, fails in suite | Shared IDs/DB rows/mutable fixtures | Isolate per scenario and scope cleanup |
| `@ApplicationModuleTest` fails to boot | Missing `DataSource`, `Clock`, migration, or test bean | Configure module-scoped test infrastructure |

### 15.1. Evidence-Based Triage Instead of Blind Guessing

1. **Inspect the first failure:** compiler, migration, DB constraint, serialization, consumer, architectural verify, or CI task discovery?
2. **Identify the root contract change:** new field, new nullability, new event version, new currency/unit?
3. **Identify the fixture's era:** historical V1 or happy-path V2? Never rewrite a V1 fixture into V2 just to hide compatibility breaks.
4. **Check ownership:** is data seeded by the owning module, or is another module's test touching `internal`?
5. **Inspect actual state:** query the DB after the service call, inspect production-serialized events/JSON, compare literal expected values.
6. **Check real migrations:** right version, right database, V1 data seeded before upgrade, right constraints.
7. **Inspect test reports:** did the failing test run, or did CI skip it entirely?
8. **Fix the right layer:** API, migration, fixture, or consumer compatibility — then re-run all related gates.

### 15.2. When to Change Fixtures vs. When to Change Schema/API?

| Question | If Yes | Action |
| --- | --- | --- |
| Is the fixture creating values invalid under a reviewed new contract? | Yes | Update V2 fixtures/seeds |
| Has previously valid historical data become unreadable? | Yes | Implement migration/compatibility policy; **keep** historical fixtures |
| Does the public API prevent expressing a valid business case? | Yes | Review API/domain rules; do not force fake tests |
| Does a DB constraint contradict domain intent? | Yes | Review migration and tests; do not tweak fixtures to legitimize a bug |
| Must a consumer import a module's `internal` package to work? | Yes | Design a public contract/data-sharing API; never bypass architecture |
| Does the test fail only from shared resources/ID collisions? | Yes | Isolate scenarios; never weaken DB constraints |

**Never click "accept all changes" on an expected JSON snapshot** before inspecting the diff. That snapshot may be your only alarm that a public field was renamed or an unwanted PII field crept in.

## 16. Hands-On Exercise: Upgrading Schema and Public Events Without Fixture Drift

**Requirements:** Use a Spring Boot app with `orders` and `billing`, integrating Spring Modulith test support, JDBC/DB migrations, and your build tool. All sample data must be synthetic — never use production database dumps.

### Part A — Map V1/V2 Contracts

1. Review the published V1 schema: `id`, `sku`, `quantity`, `total_minor`, `placed_at`.
2. Define V2 with mandatory `currency`, currently allowing `VND`/`USD`.
3. Document the V1 currency backfill decision grounded in **evidence that V1 used VND only**, or adjust the rule if false.
4. Specify which public command/event gains `currency` and which consumers read it.
5. Choose the strategy for surviving V1 events: versioned adapter or evidenced rollout.

**Submission evidence:** Schema ↔ public API ↔ fixture ↔ test matrix for every changed field.

### Part B — Write Migrations and V2 Fixtures

1. Write `V1__create_shop_orders.sql` and `V2__add_order_currency.sql` per reviewed rules.
2. Implement `OrderScenario.newVnd()` and `newUsd()`, each with a fresh order ID.
3. Update public `PlaceOrderCommand` and `OrderPlaced` to carry currency.
4. Keep JPA entities/`orders.internal` out of `BillingEventFixture`.
5. Build negative data `currency=NULL`/`XYZ` for schema tests without exposing them in happy-path factories.

**Submission evidence:** Migration files, fixture factory, public Java API records.

### Part C — End-to-End Verification Inside the Module

1. Use `@ApplicationModuleTest` with `Clock.fixed` and the migrated database.
2. Call `OrderPlacementService.place(scenario.command())`.
3. Query the `shop_orders` row and assert `currency`, `total_minor`, and `placed_at`.
4. Use `PublishedEvents` to verify `OrderPlaced` carries matching currency/amount.
5. Repeat with the USD scenario to prove VND is not hardcoded.
6. Clean up by the scenario's order ID without truncating the table.

**Submission evidence:** VND and USD JUnit tests; real DB/event assertions.

### Part D — Migration and Compatibility

1. Initialize a DB at V1 and insert a historical row without currency.
2. Run real migrations to V2; assert the row survives with backfilled currency.
3. Assert the DB rejects null/unknown currency on new inserts.
4. Keep a historical JSON V1 fixture; run the decoder/upcaster per policy.
5. Verify V2 JSON field names and `totalMinor` semantics.
6. If consumers still support V1, add a consumer integration test decoding V1 payloads via the real adapter.

**Submission evidence:** Migration compatibility report + versioned schema/API contract tests.

### Part E — Architecture and CI

1. `billing` consumes public `OrderPlaced`, with zero imports from `orders.internal`.
2. Run `ApplicationModules.of(ShopApplication.class).verify()`.
3. On a test branch, omit `currency` from the SQL insert or hardcode `VND` in the producer; confirm the right tests FAIL.
4. Restore clean code and run Maven `verify` or Gradle `check` with integration tasks wired in.
5. Verify reports contain architectural, migration, schema-constraint, module-event, and compatibility tests.

**Submission evidence:** Passing CI required checks and proof that negative probes FAIL in the right places; never merge probe breakages.

## 17. Pre-Merge Review Checklist for Schema/Public API Changes

### Schema and Migrations

- [ ] New migration sits in the right location under the project's naming/versioning conventions.
- [ ] A **V1 data → migrate to V2** test exists, not just fresh V2 DB tests.
- [ ] Backfills are business-justified rather than stuffing defaults just to satisfy `NOT NULL`.
- [ ] Negative tests verify relevant `NOT NULL`/`CHECK`/`FK`/unique constraints.
- [ ] Tests run on a production-compatible DB engine when verifying SQL types/locking/precision.
- [ ] Scenarios cover legacy rows, valid nulls, and exact contract constraints.
- [ ] SQL fixtures/cleanup are scenario-scoped without disrupting parallel tests.

### Public API and Fixtures

- [ ] Published command/event DTOs define fields and validation matching the new version.
- [ ] Test factories produce meaningful VND/USD data rather than hardcoding one value everywhere.
- [ ] Fixtures build inputs via **public APIs**, not reflection hacks or internal imports.
- [ ] Historical fixtures remain isolated by version to test compatibility.
- [ ] Serializer tests use real production config and check JSON field names/types/units.
- [ ] Independent expected literals exist rather than mirroring production mappers alone.
- [ ] Consumers never infer missing fields by reading another module's repository.
- [ ] Public events never leak new internal/PII fields solely because columns were added to a table.

### Spring Modulith and CI

- [ ] `@ApplicationModuleTest` invokes the real application service rather than asserting self-built fixtures.
- [ ] `PublishedEvents` verifies really published events and critical fields.
- [ ] DB integration tests read rows **after** service calls across proper transaction boundaries.
- [ ] `ApplicationModules.verify()` still PASSES with published packages/interfaces.
- [ ] Migration/schema/event/consumer tests are wired into the right Surefire/Failsafe/Gradle tasks.
- [ ] Test reports confirm required tests **executed**, never `skipped`/`NO-SOURCE`.
- [ ] Required checks block merges when any gate FAILS; no skip/ignore-error flags.
- [ ] At least one negative probe for mapping/schema/API drift was verified on a test branch.
- [ ] PR review explains compatibility windows and impact on consumers/old payloads.

## 18. Self-Check Questions

1. Why does updating `OrderScenario.command()` until compilation PASSES fail to prove the V2 schema is right?
2. Which tests distinguish an SQL insert missing `currency` from an event mapper dropping `currency`?
3. Why must a V1 fixture lacking `currency` be **kept** in migration and legacy compatibility tests?
4. When is backfilling `currency='VND'` on historical rows valid, and when does it corrupt data?
5. If you add `DEFAULT 'VND'` so V1 SQL seeds keep running, what V2 production bug can it hide?
6. Why must you test USD even if the primary happy path is VND?
7. Can an `@ApplicationModuleTest` using `PublishedEvents` prove a V1→V2 database migration succeeded?
8. Why can adding a field to a public record break consumers reading V1 events even when the project compiles cleanly?
9. How does testing JSON field names differ from testing Java record getters?
10. When a `billing` test needs `currency` that is missing from the public event, why is accessing `orders.internal.OrderJpaRepository` the wrong solution?
11. What problem does `@NamedInterface("events")` solve, and does it automatically fix event serialization?
12. Why does `ApplicationModules.verify()` PASSING not prove `shop_orders.currency NOT NULL` was deployed?
13. When a fixture test uses the same production mapper for both expected and actual, which bugs go undetected?
14. What risks remain when a CI build is green yet never runs migration/compatibility tests?
15. What negative probe would you use to prove both DB mapping and public event currency are protected?

**Key Takeaway:** Synchronizing fixtures with schemas and public APIs means ensuring **one scenario travels through the right public entry point, persists under real migrations, and emits events matching the published contract**, while preserving historical fixtures needed for migrations and compatibility. Never turn fixtures into copies of internal entities or rewrite legacy data just to force green builds. Combine V1→V2 migration tests, DB constraints, VND/USD module tests, serialization contracts, `ApplicationModules.verify()`, and CI required checks so changes at any single layer are verified across every connected layer.
