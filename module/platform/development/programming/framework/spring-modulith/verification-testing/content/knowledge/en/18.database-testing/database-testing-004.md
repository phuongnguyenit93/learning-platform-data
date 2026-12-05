# Module Boundaries When Accessing Repositories

Suppose the `ordering` module creates an order and needs to reserve several items. A quick shortcut is injecting `StockRepository` from the `inventory` module, calling `findBySku(...)`, decrementing `available`, and saving it back. The code may compile and CRUD tests may pass, yet the architectural boundary is broken: **Ordering is deciding how to update data owned by Inventory**. Whenever Inventory changes its schema, locking strategy, or reservation rules, Ordering has to change too; worse, two modules can mutate stock simultaneously without enforcing a single unified invariant.

In **Spring Modulith**, an application module should expose **intentional business behaviors or queries**, while repositories, entity mappings, and transactions over the data it owns stay internal. Simply splitting packages is not enough, however: you must verify Java dependencies, ensure SQL/JDBC paths do not introduce hidden coupling, and run real-database tests proving invariants hold when modules collaborate.

The lesson **“Module Boundaries When Accessing Repositories”** belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will design repository access boundaries, verify them with `ApplicationModules.verify()` and `@ApplicationModuleTest`, add database/event/integration tests, and wire key rules into CI quality gates to catch invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Java access visibility** from **API access at the application-module level**.
2. Identify which module **owns the data, invariants, and repositories**, and which modules are merely consumers.
3. Refactor an `OtherModuleRepository` dependency into **commands/queries over a published contract**.
4. Configure `@NamedInterface` and `@ApplicationModule(allowedDependencies = ...)` and use `ApplicationModules.verify()` to block invalid imports.
5. Recognize hidden dependencies that structural checks can miss: native SQL, JDBC, shared tables, ORM associations, reflection, and infrastructure integration.
6. Use `@ApplicationModuleTest` with fixtures and PostgreSQL/Testcontainers to verify behavior across boundaries.
7. Write transaction, concurrency, event, and contract tests when a target module changes its repository or schema.
8. Design CI quality gates and review checklists for cross-module data access requests.

## 2. Who Does a Repository Belong To?

In Spring Data, `JpaRepository`, `CrudRepository`, or custom repositories handle reads and writes. Yet in a modular monolith, the first question is not “which package holds the repository?”—it is:

> **Which module is authorized to make the business decision served by this read or write?**

Examples:

| Data / rule | Owning module | What other modules may need | What should not be allowed |
| --- | --- | --- | --- |
| Available stock, reservation holds | `inventory` | `ordering` requests holding/releasing stock | `ordering` mutating `StockRepository` directly |
| Order lifecycle | `ordering` | `billing` receives placed/cancelled states | `billing` updating `OrderEntity.status` |
| Charge/refund transactions | `billing` | `ordering` needs business outcome | `ordering` calling `PaymentJpaRepository.save(...)` |
| Active selling prices | `pricing` | `ordering` needs quotes before checkout | `ordering` reading `PromotionRuleEntity` to compute discounts itself |
| Notification templates and history | `notification` | Modules emitting domain events | Event-emitting modules directly editing `notification_outbox` |

**A repository is an implementation detail of its owner**, not the default communication contract between modules. Other modules can consume data via query APIs, snapshots, read models, or events; **reading information** does not grant permission to **mutate the source of truth**.

### 2.1. Separating Read Access and Write Access

Data boundaries are not limited to “total ban” versus “free read/write.”

- **Command API:** a consumer asks the owning module to perform a domain state change, e.g., `reserve(sku, quantity)`.
- **Query API:** a consumer requests a published view, e.g., `getAvailability(sku)`.
- **Events/read models:** a consumer receives facts from the owning module and maintains a projection tailored to its own needs.
- **Direct database access:** some systems authorize reporting or analytics to read tables; if this exists, treat it as an **intentional exception with an explicit data contract**, never as blanket permission for every module to read or write at will.

Exposing the entire `StockRepository` just so a consumer can call `countAvailable(...)` grants the caller **far more capability than needed** and couples it to the persistence model.

### 2.2. Ownership Rules Do Not Require Separate Physical Databases

Spring Modulith typically runs as one Spring Boot application and may use a **shared datasource**. For example:

```text
PostgreSQL / commerce_db
  ├── inventory_stock        -- logically owned by Inventory
  ├── stock_reservation      -- logically owned by Inventory
  ├── sales_order            -- logically owned by Ordering
  └── payment_transaction    -- logically owned by Billing
```

Sharing a single database **does not** make every table a shared resource. Ownership can still be protected via packages/APIs, SQL reviews, transaction boundaries, database schemas/roles, and integration tests. Conversely, splitting into separate physical databases **does not fix poor boundaries** if one module still calls another module's internal HTTP/SDK endpoints without a clear domain contract.

## 3. Three Layers of Enforcement Working Together

When we say “Ordering must not access Inventory's repository,” three distinct layers matter:

| Control layer | Subject | Mechanism | Limitations |
| --- | --- | --- | --- |
| **Java/package** | Ability to reference types/methods | `private`, package-private, `public`; package layout | Java `public` does not mean an allowed module API |
| **Spring Modulith architecture** | Dependencies between application modules | Closed modules, `@NamedInterface`, `allowedDependencies`, `verify()` | Does not automatically inspect every SQL string or DB privilege |
| **Database/integration** | Rows, schemas, transactions, and side effects | Constraints, queries, DB roles, integration tests, event tests | Does not automatically prove Java dependencies are valid |

If `StockRepository` is Java `public` because several classes **inside Inventory** use it, Ordering code can import it in Java, yet Spring Modulith can still flag it as a **closed-module boundary violation**. Conversely, Ordering code might avoid importing the repository and execute raw SQL strings instead; in that case, the Java dependency graph alone cannot catch the violation.

### 3.1. A Common Point of Confusion

```java
// ordering/internal/PlaceOrderService.java
import com.example.shop.inventory.internal.StockRepository;
```

If the target type is `public`, Java compiles the import. Yet if `inventory` is `CLOSED` and the `internal` package is not exposed, architecturally **Ordering has no right to depend on that type**.

Conversely:

```java
// At the Java type level, this only depends on JdbcTemplate.
jdbc.update("UPDATE inventory_stock SET available = available - ? WHERE sku = ?",
            quantity, sku);
```

This snippet imports no Inventory classes, so **`ApplicationModules.verify()` will not necessarily detect** the SQL reference to Inventory's table. Query reviews, appropriate database permissions or supplementary architectural rules, and ownership tests are needed.

## 4. Anti-Pattern: Another Module Injecting a Repository Directly

Suppose an initial layout has:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockRepository.java
│   └── StockEntity.java
└── ordering/
    ├── OrderRepository.java
    └── PlaceOrderService.java
```

And:

```java
// Ownership anti-pattern, do not use in production.
package com.example.shop.ordering;

import com.example.shop.inventory.StockEntity;
import com.example.shop.inventory.StockRepository;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final StockRepository stocks;

    PlaceOrderService(StockRepository stocks) {
        this.stocks = stocks;
    }

    void place(String sku, int qty) {
        StockEntity stock = stocks.findById(sku).orElseThrow();
        if (stock.getAvailable() < qty) {
            throw new IllegalStateException("Insufficient stock");
        }
        stock.setAvailable(stock.getAvailable() - qty);
        stocks.save(stock);
        // ... save order ...
    }
}
```

Design flaws:

1. `ordering` knows `inventory`'s entity, mapping, and repository.
2. The rule “never reserve beyond available stock” leaks to the caller, while other callers may enforce it inconsistently.
3. Two concurrent transactions reading stock `1` can both accept reserving `1`, depending on update/locking strategy.
4. Replacing `StockEntity` with another storage mechanism forces Ordering to change.
5. The caller can invoke `deleteAll()`, `save(...)`, `findAll()` far beyond placing orders.

In this example, both entity and repository sit **in the root package** `inventory`. Under closed-module conventions, the root package is the default API, so Spring Modulith **does not necessarily treat those types as internal**. That is why **proper package and API design** is essential: you cannot rely on `verify()` to fix an over-exposed API.

### 4.1. Why Moving the Repo into an Identical Interface Is Not Enough

Suppose you move `StockRepository` into `inventory.api` and mark it as a named interface. If the interface still extends `JpaRepository<StockEntity, String>`, it still exposes the entity and unnecessary write methods. The package name changed, yet the **granted capabilities** and **persistence coupling** remain too broad.

A good contract expresses **business intent**: `InventoryReservations.reserve(...)`, not “let Ordering use Inventory's SQL/JPA API.”

## 5. Proper Design: Business API First, Repository Behind It

Recommended package tree:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/                              # application module
│   ├── package-info.java
│   ├── reservations/
│   │   ├── package-info.java               # @NamedInterface("reservations")
│   │   ├── ReserveStock.java
│   │   ├── InventoryReservations.java
│   │   └── InsufficientStock.java
│   ├── availability/
│   │   ├── package-info.java               # @NamedInterface("availability")
│   │   ├── StockAvailability.java
│   │   └── AvailabilityView.java
│   └── internal/
│       ├── StockReservationService.java
│       ├── StockAvailabilityService.java
│       └── persistence/
│           ├── StockRow.java
│           └── StockJpaRepository.java
├── ordering/
│   ├── package-info.java
│   └── internal/
│       ├── PlaceOrderService.java
│       ├── Order.java
│       └── OrderRepository.java
└── reporting/
    ├── package-info.java
    └── internal/StockSummaryService.java
```

In this structure, the root packages `inventory`, `ordering`, and `reporting` are application modules under Spring Modulith's standard detection. `inventory.internal` and `inventory.internal.persistence` are **implementation details**. `inventory.reservations` and `inventory.availability` become public interfaces only when **explicitly published**.

### 5.1. Two Consumer Types Get Two Contracts

`ordering` needs a reservation **command**, while `reporting` only needs a quantity **query**; neither should be handed the same full repository.

```mermaid
flowchart LR
    O["ordering"] -->|"reserve(...)"| R["inventory::reservations"]
    P["reporting"] -->|"getAvailability(...)"| A["inventory::availability"]
    R --> I["inventory.internal<br/>service/repository"]
    A --> I
    I --> DB[("inventory_stock")]
```

A named interface is not a REST endpoint or a microservice. It is a **type/package surface** used by Spring Modulith to model valid dependencies within the same application.

## 6. Writing Small Command and Query Contracts

In `inventory/reservations/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

Command:

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

public record ReserveStock(String sku, int quantity) {
    public ReserveStock {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid SKU/quantity");
        }
    }
}
```

```java
// inventory/reservations/InsufficientStock.java
package com.example.shop.inventory.reservations;

public class InsufficientStock extends RuntimeException {
    public InsufficientStock(String sku) {
        super("Insufficient available stock for " + sku);
    }
}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    void reserve(ReserveStock command);
}
```

To avoid obscuring the repository boundary topic, this minimal example uses `reserve` to mean **decrement available stock on an accepted command**. A complete reservation system typically also needs reservation tickets, `reservationId`, expiration, release flows, and idempotency; do not treat this minimal interface as a complete production model.

In `inventory/availability/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.availability;
```

```java
// inventory/availability/AvailabilityView.java
package com.example.shop.inventory.availability;

public record AvailabilityView(String sku, int available) {}
```

```java
// inventory/availability/StockAvailability.java
package com.example.shop.inventory.availability;

import java.util.Optional;

public interface StockAvailability {
    Optional<AvailabilityView> findBySku(String sku);
}
```

Both interfaces return **DTOs or domain results**, never `JpaRepository`, `EntityManager`, `StockRow`, or Hibernate proxies. `reporting` can consume `AvailabilityView` without ever being able to call `save(...)` on stock.

### 6.1. Public APIs Must Have Clear Semantics

Even a small interface must answer:

- Does `findBySku(...)` return `Optional.empty()` when the SKU does not exist or when data is not yet synced?
- Does `reserve(...)` throw `InsufficientStock` if the SKU does not exist, or a distinct error?
- When two requests compete, how is overselling prevented?
- If the DB times out after a change committed, can the caller retry safely?
- Does the quantity represent per-SKU, per-warehouse, or per-batch? Are there tenant/location constraints?

Whenever such distinctions matter, enrich the contract with explicit types or preconditions. Never publish a repository expecting consumers to infer semantics from table columns.

## 7. Keep Repositories Internal; Services Own Transactions

An entity class can remain inside `inventory.internal.persistence`:

```java
// inventory/internal/persistence/StockRow.java
package com.example.shop.inventory.internal.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "inventory_stock")
public class StockRow {
    @Id
    private String sku;
    private int available;

    protected StockRow() {}

    public StockRow(String sku, int available) {
        this.sku = sku;
        this.available = available;
    }

    public String getSku() { return sku; }
    public int getAvailable() { return available; }
}
```

Example JPA repository:

```java
// inventory/internal/persistence/StockJpaRepository.java
package com.example.shop.inventory.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface StockJpaRepository extends JpaRepository<StockRow, String> {

    @Modifying
    @Query(value = """
        UPDATE inventory_stock
           SET available = available - :qty
         WHERE sku = :sku AND available >= :qty
        """, nativeQuery = true)
    int decrementWhenEnough(
        @Param("sku") String sku,
        @Param("qty") int quantity
    );
}
```

`StockRow` and `StockJpaRepository` are declared Java `public` here to show that **Java `public` still does not authorize another module to access internals**. In a real project, visibility can be narrowed further if co-located classes permit, adding compiler-level protection.

Service using the repository internally within the module:

```java
// inventory/internal/StockReservationService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.internal.persistence.StockJpaRepository;
import com.example.shop.inventory.reservations.InsufficientStock;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockReservationService implements InventoryReservations {

    private final StockJpaRepository stocks;

    StockReservationService(StockJpaRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    @Transactional
    public void reserve(ReserveStock command) {
        int updated = stocks.decrementWhenEnough(
            command.sku(), command.quantity()
        );
        if (updated != 1) {
            throw new InsufficientStock(command.sku());
        }
    }
}
```

In this simple PostgreSQL example, `UPDATE ... WHERE available >= :qty` is **a conditional update**, avoiding read-compute-save patterns prone to lost updates. Still, test against the production database/isolation level to confirm concurrency behavior; in a multi-step reservation workflow, stock updates and reservation inserts must share an appropriate transaction.

### 7.1. What the Caller Sees

```java
// ordering/internal/PlaceOrderService.java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryReservations inventory;

    PlaceOrderService(InventoryReservations inventory) {
        this.inventory = inventory;
    }

    void place(String sku, int quantity) {
        inventory.reserve(new ReserveStock(sku, quantity));
        // Ordering processes/persists the order per designed transaction and contract.
    }
}
```

The caller sees no `StockJpaRepository`, `StockRow`, `JpaTransactionManager`, or stock SQL in its signatures. It knows only **a business request and published outcomes/errors**.

**Integration note:** If stock reservation succeeds but saving the order fails, the system must define either a shared transaction or compensating release; two calls in the same JVM do not automatically guarantee atomicity across all datasource/resource types.

## 8. Restricting Dependencies in Spring Modulith

### 8.1. Configuring the Source Module

Place in `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

And in `reporting/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::availability"
)
package com.example.shop.reporting;
```

The `inventory::reservations` syntax combines **module identifier `inventory` + named interface `reservations`**. It is not a full Java package path. `allowedDependencies` only states **which target APIs the source module may reference**; it does not create beans, network endpoints, or SQL permissions.

### 8.2. Two Conditions Required Simultaneously

For a reference to be valid in a restricted design:

1. The target module **exposes** the referenced type (root package or an intentional named interface).
2. The source module **is permitted** to depend on that interface under `allowedDependencies`, when constrained.

Therefore:

| Dependency edge | Desired architectural verdict | Reason |
| --- | --- | --- |
| `ordering → inventory.reservations.InventoryReservations` | Valid | Exposed and permitted |
| `reporting → inventory.availability.StockAvailability` | Valid | Read-only named interface |
| `ordering → inventory.internal.persistence.StockJpaRepository` | Violation | Internal reference, outside `inventory::reservations` |
| `ordering → inventory.availability.StockAvailability` | Violation under this list | Caller is only allowed `inventory::reservations` |
| `reporting → inventory.internal.persistence.StockRow` | Violation | Consumer depends on internal persistence |
| `reporting → ordering.internal.OrderRepository` | Violation if unexposed | Intrudes into another module's internals |

Scoping permissions via named interfaces prevents a module from **automatically gaining access to every API of another module** just because it needs one call.

### 8.3. Do Not Make a Module `OPEN` Just to Import Repositories

An `OPEN` module relaxes access checks on internal packages. While occasionally useful during migrations, it should never be used to legitimize cross-module repository calls. Any temporary exception should document its rationale, owner, affected consumers, and exit criteria back to closed structure.

## 9. What Can `ApplicationModules.verify()` Check?

Write a database-independent architecture test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void onlyPublishedModuleDependenciesAreUsed() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In an application with properly detected modules and encapsulation rules as shown, `verify()` catches typical architectural violations:

1. Dependency cycles between application modules.
2. References to types in unexposed packages of another closed module.
3. Dependencies exceeding `allowedDependencies` declared on the source module.

### 9.1. Creating a Reproducible Violation

```java
// ordering/internal/WrongDependency.java -- deliberately invalid example.
package com.example.shop.ordering.internal;

import com.example.shop.inventory.internal.persistence.StockJpaRepository;

class WrongDependency {
    private final StockJpaRepository stocks;

    WrongDependency(StockJpaRepository stocks) {
        this.stocks = stocks;
    }
}
```

Because `StockJpaRepository` is Java `public`, this compiles cleanly under a normal build. Yet Ordering now references `inventory.internal.persistence`, outside any published API; **the architecture test must fail**. A real field/constructor establishes a concrete type dependency in bytecode; an unused import alone may leave no bytecode reference.

Fix it by injecting `InventoryReservations` and keeping stock mutation inside Inventory. **Never** add `inventory.internal` to a named interface or open all of Inventory just to make the test pass.

### 9.2. A Case Where `verify()` Passes Yet Architecture Is Still Poor

```java
// Inventory places repository in root package and exposes it as default API.
package com.example.shop.inventory;

public interface StockRepository
        extends org.springframework.data.jpa.repository.JpaRepository<
            StockEntity, String> {}
```

If a source module is allowed to depend on Inventory's **root API**, the type reference may pass structural rules while still exposing persistence and overly broad write access. This requires **API surface review**: `verify()` enforces the declared module rules, not whether a repository ought to be a business API.

### 9.3. Important Limitations of `verify()`

`verify()` does not automatically prove:

- SQL strings/`JdbcTemplate` in Ordering do not touch Inventory tables.
- Two modules do not share coupling via database views, stored procedures, or schema migrations.
- Hibernate does not issue queries exposing another module's state along a dynamic path.
- Code using reflection, bean names/strings, or external SDKs respects semantic boundaries.
- `StockJpaRepository.decrementWhenEnough()` actually prevents overselling.
- Listeners do not trigger duplicate side effects on retry.

Hence you need **architecture tests + database/transaction tests + contract/event/integration tests**. Never use one defense layer to replace all others.

## 10. Hidden Dependencies via SQL and Shared Databases

### 10.1. Cross-Module SQL Without Imports

Anti-pattern:

```java
// ordering/internal/PlaceOrderService.java -- ANTI-PATTERN.
class PlaceOrderService {
    private final JdbcTemplate jdbc;

    void place(String sku, int quantity) {
        jdbc.update("""
            UPDATE inventory_stock
            SET available = available - ?
            WHERE sku = ?
            """, quantity, sku);
    }
}
```

Java sees only `JdbcTemplate`; the domain dependency hides in the table name `inventory_stock`. This bypasses inter-module type checks and also omits the `available >= quantity` guard. Move the logic into `InventoryReservations.reserve(...)`.

**Note:** `JdbcTemplate` itself is not bad. Using `JdbcTemplate` **inside Inventory** to implement persistence or **inside tests** to seed/assert data is valid when respecting ownership. The issue is **who decides which data gets updated**.

### 10.2. Complementary Safeguards

- **SQL/query review:** which tables does a module read/write? Are any owned by another module?
- **Database privileges:** when infrastructure permits, use schemas/roles with write permissions scoped by ownership; in a single-pool/single-role app this can be harder to enforce completely.
- **Schema contracts:** if reporting must read across modules, design governed views/read models or query APIs.
- **Integration tests:** run a use case through official APIs and verify target module tables update properly with no unexpected cross-writes.
- **Additional architecture checks:** team conventions, code reviews, or custom ArchUnit rules if reliable enough to flag suspicious access patterns; do not treat table-name regexes as absolute proof.

A single shared database role with full permissions **cannot** enforce ownership at the SQL layer. In that setup, architectural discipline and reviews must be strict, or else consider appropriate schema/role separation.

## 11. Cross-Module JPA Entity Associations: Subtle Coupling

Another anti-pattern is an Ordering entity holding a direct reference to an Inventory entity:

```java
// ordering/internal/OrderLine.java -- anti-pattern.
@Entity
class OrderLine {
    @ManyToOne(fetch = FetchType.LAZY)
    private StockRow stock;
}
```

Assuming `StockRow` lives in `inventory.internal.persistence`, Ordering now depends on Inventory's internal JPA type without injecting its repository. Consequences can include:

- Coupling to Inventory's mapping, table names, and entity lifecycle.
- Lazy loading triggering hidden SQL, `LazyInitializationException`, or N+1 queries.
- Schema changes, key changes, or splitting datastores breaking Ordering.
- Order data and stock data forced into an unnatural shared aggregate graph.

### 11.1. Prefer References by Value / Contract

```java
// ordering/internal/OrderLine.java -- illustrative isolated model.
@Entity
class OrderLine {
    @Id
    private UUID id;
    private String sku;
    private int quantity;
    // May store locked-in price or reservationId per Ordering semantics.
}
```

`OrderLine` holds a **SKU or reservation ID** as a business reference instead of directly managing `StockRow`. When fresh stock status is needed, Ordering calls the appropriate query API; when reserving stock, it calls the command API.

Separating entity graphs does not mean all data duplication is wrong. **Snapshots of item prices/names in an order** are legitimately owned by Ordering for the order lifecycle and should not mutate silently when Catalog later updates current catalog prices.

### 11.2. Are Cross-Module Foreign Keys Forbidden?

There is no absolute rule. A cross-table/module foreign key can support referential integrity in a shared database, yet also introduces **lifecycle/migration/transaction coupling** between areas of responsibility. Evaluate:

1. Must the database enforce this relationship immediately on commit?
2. Could the target table be dropped or migrated independently?
3. How are schema updates across the two modules coordinated?
4. If databases are split later, what will enforce the contract/invariant?

Do not add cross-module FKs merely because ORM makes it convenient—nor drop vital integrity constraints without designing an alternative mechanism.

## 12. `@ApplicationModuleTest`: Testing Through the API Without Bypassing Repositories

Place the test in package `com.example.shop.inventory` to test Inventory module behavior:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.inventory.reservations.InsufficientStock;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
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
class InventoryModuleDatabaseTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reserveChangesOwnedStock() {
        inventory.reserve(new ReserveStock("SKU-A", 2));
        assertThat(available("SKU-A")).isEqualTo(1);
    }

    @Test
    void insufficientStockDoesNotChangeOwnedStock() {
        assertThatThrownBy(
            () -> inventory.reserve(new ReserveStock("SKU-A", 4))
        ).isInstanceOf(InsufficientStock.class);

        assertThat(available("SKU-A")).isEqualTo(3);
    }

    private int available(String sku) {
        return jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
    }
}
```

Example fixture file `src/test/resources/fixtures/inventory/stock-three.sql`:

```sql
-- Only use inside a controlled test database/schema.
DELETE FROM inventory_stock;
INSERT INTO inventory_stock(sku, available) VALUES ('SKU-A', 3);
```

This is an **illustrative test** requiring complete production classes and DB schemas. `@Sql` must point to an existing test resource, the datasource must be configured, migrations must have created the table, and tests sharing the table must be isolated. If child tables have foreign keys to `inventory_stock`, cleanup scripts must delete in dependency order; avoid blanket `DELETE` statements when running in parallel against the same schema.

### 12.1. Why Assert via JDBC in Tests While Production Must Use the API?

Inside tests of the **owning module**, `JdbcTemplate` can seed fixtures and inspect state to verify behavior. This is **test infrastructure**, not an invitation for Ordering to access Inventory tables directly in production.

Keep the distinction clear:

- The test prepares precondition `available = 3`.
- The test calls the **public API** `InventoryReservations.reserve(...)`.
- The test queries the DB to verify postcondition `available = 1`.

Do not replace the API call with `StockJpaRepository.decrementWhenEnough(...)` in a test intended to prove **the module contract**. To test a specific query in isolation, write a focused repository slice test inside Inventory.

### 12.2. `STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`

| Bootstrap mode | Scope | When appropriate |
| --- | --- | --- |
| `STANDALONE` (common default) | Module under test | Inventory exercising its own repository |
| `DIRECT_DEPENDENCIES` | Module and its direct dependencies | Ordering + real Inventory via `InventoryReservations` |
| `ALL_DEPENDENCIES` | Includes transitive dependencies | Intentional multi-layer tests |

`@ApplicationModuleTest` **does not** spin up a separate physical database per module and **does not** automatically prevent improper transactions. It controls module/bean scope in the Spring test context, while schemas, fixtures, and transactions remain controlled by test configuration.

## 13. Using PostgreSQL/Testcontainers to Verify Boundaries Against a Real Database

A mock test can prove Ordering calls `InventoryReservations`, but cannot prove Inventory persists data properly when PostgreSQL executes the `UPDATE`.

Connecting a PostgreSQL container in tests (e.g., Spring Boot 3.1+ with `spring-boot-testcontainers` and matching Testcontainers):

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Add @Test, fixtures, InventoryReservations, and assertions as in Section 12.
}
```

This is a **configuration skeleton**, not a test with assertions yet; add the PostgreSQL JDBC driver, Testcontainers modules, JUnit Jupiter, container runtime, schema migrations, and production beans. Choose a DB image matching production versions/extensions rather than assuming `postgres:16` fits every system.

When not using `@ServiceConnection`, supply datasource URL, username, and password via `@DynamicPropertySource`. **Testcontainers only runs the database engine**; it does not create tables or seed fixtures automatically. Run the application's managed Flyway/Liquibase migrations.

### 13.1. A Minimal Schema for the Example

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_inventory_nonnegative CHECK (available >= 0)
);
```

`CHECK (available >= 0)` is a data guardrail. Still, tests must verify the **service** performs a conditional update: if code uses an unsafe read-modify-write, the CHECK constraint alone may fail to catch two concurrent requests both reporting success during a race.

### 13.2. Concurrency Testing

With stock `1`, two independent requests both call `reserve("SKU-A", 1)`:

1. Seed stock `1` and **commit the fixture before threads start**.
2. Each worker thread calls `InventoryReservations` through the Spring bean/proxy using its own transaction/connection.
3. Use a latch/barrier to start near-simultaneously.
4. Assert **exactly one request succeeds** under fail-fast semantics, while the other receives `InsufficientStock`.
5. Query the DB after both transactions finish; final stock is `0`, never negative.

A concurrency test with `@Transactional` on the JUnit thread where the fixture has not committed can leave worker threads **unable to see input rows**. When verifying real transactions, avoid wrapping the test in a test-managed transaction out of habit.

**A single two-thread run is not a formal proof over all interleavings.** Combine constraints, atomic SQL updates/locking, controlled repeated runs, and a production-type engine.

## 14. Testing When Replacing Repository Implementations

A major benefit of module boundaries is **swapping implementations while keeping the contract**. Suppose Inventory moves from Spring Data JPA to `JdbcTemplate`, jOOQ, or another persistence mechanism; Ordering still calls:

```java
inventory.reserve(new ReserveStock("SKU-A", 2));
```

If the API surface and semantics remain unchanged, Ordering does not need to know whether Inventory uses `JpaRepository` or raw SQL:

```mermaid
flowchart TD
    O["ordering → InventoryReservations"] --> A["Stable API"]
    A --> J["JPA implementation (before)"]
    A --> K["JDBC implementation (after)"]
    J --> D[("inventory_stock")]
    K --> D
```

The diagram shows **two alternative implementation options**, not a requirement to run both implementations simultaneously as beans of the same type. During a migration:

- Ensure only the intended implementation bean is wired.
- Preserve published domain errors (`InsufficientStock`) and outcome semantics.
- Re-run module tests against a production-type database.
- Re-run consumer contract tests from Ordering and integration tests if transaction behavior changed.
- Run `ApplicationModules.verify()` to prevent imports of old internal implementation classes from other modules.

### 14.1. Contracts Can Break Even When Signatures Stay Identical

If the new implementation returns success before data is durably committed, or drops idempotency, callers still compile yet the business guarantee has changed. Therefore, tests **checking only signatures or passing `verify()`** are insufficient.

### 14.2. Schema Migrations Must Be Tested

Changing repositories may rename columns, keys, indexes, or serialization formats. Run migrations on an empty database and—for risky changes—test **upgrading from data in the old schema**. A test using only Hibernate `ddl-auto=create-drop` does not prove production Flyway/Liquibase migrations can upgrade real data.

## 15. Cross-Module Transactions and Consistency

A module that owns a repository should also own the **consistency boundary of that operation**. For a stock reservation command:

```text
Inventory.reserve()
  ├── check requestId if applicable
  ├── update available stock
  ├── insert reservation (in a full system)
  └── commit or roll back all atomic changes together
```

When Ordering calls the API, distinguish two coordination styles:

| Style | Consistency capability | Aspects to design and test |
| --- | --- | --- |
| Same transaction manager/datasource, synchronous call in same transaction | Can share a single physical transaction | Propagation, rollback, deadlocks, operation ordering |
| Two datasources or broker/HTTP | No automatic atomicity from `@Transactional` | Intermediate states, compensation, outbox, retries, and idempotency |

### 15.1. `@Transactional` Does Not Fix Ownership

A transaction opened in Ordering that directly updates Inventory tables is still **broken ownership design**, even if the database rolls back cleanly on failure. The rules of “who may write data” and “which changes are atomic” are related, not identical.

### 15.2. Testing Rollback and Post-Commit Behavior

To test real service transactions:

- Call the managed bean via its proxy, induce a failure between two persistence steps, then read state **after the service transaction ends**.
- Do not wrap the test in `@Transactional` when verifying the service's own commit/rollback and `AFTER_COMMIT` listeners.
- With JPA, distinguish `flush()` from `commit()`; do not inspect only entities sitting in the first-level persistence context.
- If a test uses transaction rollback to clean fixtures, remember that changes from `REQUIRES_NEW`, other threads, brokers, or non-DB resources may **not** roll back with the test.

### 15.3. Post-Commit Events

When Inventory emits `StockReserved`, consumers can update read models or initiate downstream work. A public event is a **data contract**, not a serialized `StockRow`.

```java
// inventory/events/StockReserved.java -- requires @NamedInterface("events") if exposed.
package com.example.shop.inventory.events;

import java.util.UUID;

public record StockReserved(UUID reservationId, String sku, int quantity) {}
```

Event/integration tests must verify:

1. Valid events appear only after the operation is accepted.
2. If the transaction rolls back, post-commit consumers do not treat the hold as succeeded.
3. Listeners handle duplicate event deliveries safely.
4. Repository schema/implementation changes do not accidentally leak internal JPA entities into payloads.

A named interface only exposes types; it **does not** guarantee exactly-once delivery or distributed transactions across brokers. Configure and test publication registries/retries according to the application's environment.

## 16. Exception: Reporting and Queries Across Multiple Modules

In practice, a report may aggregate `sales_order`, `inventory_stock`, and `payment_transaction`. Three options to weigh:

1. **Query APIs:** reporting calls each module to fetch published DTOs and aggregates them. Good for moderate volume and strict ownership.
2. **Read model / projection:** modules emit events or expose contract feeds, and reporting owns query-optimized tables/materialized views. Good for complex queries with acceptable controlled update lag.
3. **Intentional cross-module read-only SQL:** within a modular monolith, a report may run one optimized query across shared tables. If chosen, explicitly acknowledge it as **coupling to multiple modules' schemas**, assign owners, enforce read-only privileges, maintain migration compatibility, and write contract tests.

Do not erase module boundaries just because a dashboard joins several tables. Equally, do not force every heavy report through dozens of synchronous APIs when performance and consistency needs disagree; design a query path with explicit ownership and understood tradeoffs.

### 16.1. When Should Modules Be Merged?

If `ordering` and `inventory` **always** have to mutate the exact same entities to enforce an indivisible invariant, revisit the boundary: are these truly two independent capabilities, or merely two technical packages of a single aggregate? Merge decisions should rest on **responsibilities and consistency boundaries**, not merely silencing an `allowedDependencies` error.

When two modules have distinct responsibilities, prefer business contracts over allowing cross-module repository imports.

## 17. Properly Directed Consumer–Provider Integration Tests

Testing Ordering with real Inventory can use bootstrap mode:

```java
// src/test/java/com/example/shop/ordering/OrderingInventoryTests.java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingInventoryTests {

    @Test
    void placingOrderUsesPublishedInventoryContract() {
        // Arrange: seed stock and Ordering prerequisites.
        // Act: call Ordering API to place an order.
        // Assert: order and stock reflect valid states,
        //         out-of-stock errors do not create confirmed orders.
    }
}
```

This is a **configuration skeleton**, not a complete test until fixtures, API calls, and assertions are added. If Ordering also depends on Pricing/Catalog, `DIRECT_DEPENDENCIES` may boot those modules per the declared graph; supply appropriate test infrastructure for them. Do not default every test to `ALL_DEPENDENCIES` just to avoid designing test doubles.

### 17.1. Essential Test Matrix

| Test type | Behavior / boundary verified | Data / infrastructure |
| --- | --- | --- |
| Architecture | Ordering does not import `StockJpaRepository`, no cycles, valid `allowedDependencies` | No database needed |
| Inventory module | `reserve(...)` decrements stock properly and rejects shortages | DB fixtures, migrations |
| Repository slice | Inventory's native SQL/JPQL/queries and mappings | Appropriate engine |
| Concurrency | Two requests contending for the last unit cannot both succeed | PostgreSQL/Testcontainers, separate transactions |
| Ordering consumer | Properly handles `InventoryReservations` outcomes and errors | Fakes/mocks for unit tests, or real Inventory for integration |
| Transaction | Failure between update/insert leaves no partial state | Real DB and commits/rollbacks |
| Event | Public payloads, `AFTER_COMMIT`, retries/idempotency | Appropriate event infrastructure |
| Cross-module reporting | Read models or query contracts avoid unintended schema coupling | Integration/contract tests |

The **test goal** determines whether to use mocks, H2, or PostgreSQL. Mocks keep business tests fast without proving SQL; H2 runs real SQL without full parity with PostgreSQL; Testcontainers provides a real engine while still needing migrations, fixtures, and proper isolation.

## 18. CI Quality Gates for Repository Access

A pipeline can be structured as:

```text
Pull request
   |
   +-- Compile + unit tests
   |     -> Business decisions, caller error handling
   |
   +-- ModularityTests
   |     -> ApplicationModules.verify()
   |     -> No internal imports, no cycles, no disallowed dependencies
   |
   +-- API review / ownership check
   |     -> No unintended exposure of JpaRepository, entities, or transaction helpers
   |     -> Check SQL/JDBC against table ownership violations
   |
   +-- @ApplicationModuleTest + PostgreSQL/Testcontainers
   |     -> Migrations, queries, constraints, transactions, concurrency
   |
   +-- Contract / event / integration tests
   |     -> Consumers interpret results/errors properly; listeners and read models accurate
   |
   +-- Required gates pass → eligible for merge review
```

### 18.1. Merge-Blocking Criteria Examples

- `ApplicationModules.verify()` reports a reference from Ordering into `inventory.internal`.
- A module newly exposes its `JpaRepository` as an API without justification and review.
- Production SQL in one module writes to tables owned by another module.
- PostgreSQL migrations fail on a clean database or fail to upgrade legacy data in defined scenarios.
- Concurrency tests allow two reservation requests to both succeed when only one unit remains.
- API semantic changes break consumer error or state handling.
- Duplicate event deliveries cause duplicate side effects, or payloads expose internal entities.

With Maven, `./mvnw -B test` can run JUnit suites including architecture tests when configured; container tests can live in a dedicated stage. Gradle uses corresponding tasks. Confirm the test runner **genuinely discovers and runs tests**, failures fail the job, and CI provides a container runtime for PostgreSQL tests.

### 18.2. Do Not Build “Paper-Only Gates”

A `ModularityTests` skipped by a profile/tag or an integration job marked optional does not actually protect architecture. Likewise, naming a mocked test `RealDatabaseIntegrationTest` does not turn it into real-data verification.

Effective gates have **clear scope, deterministic inputs, reproducible failures, and direct impact on merge decisions**.

## 19. Hands-On Exercise: Who May Use Whose Repository?

An event-ticketing application has:

```text
booking/
    internal/BookingService.java
    internal/BookingJpaRepository.java
seating/
    api/SeatHolds.java
    internal/SeatHoldJpaRepository.java
payment/
    internal/PaymentJpaRepository.java
reporting/
    internal/RevenueReportService.java
```

Business policy:

- `seating` owns seats, availability, and the invariant **no two valid holds for the same seat/show**.
- `booking` owns ticket booking/cancellation state, and must request holds through Seating.
- `payment` owns charge/refund transactions and idempotency.
- `reporting` aggregates ticket counts and revenue without directly mutating transaction tables.

### 19.1. Proposals to Evaluate

1. Booking injects `SeatHoldJpaRepository`, checks seat availability, and inserts rows itself.
2. Booking calls `SeatHolds.hold(...)` and receives `SeatHoldReceipt`.
3. Payment imports `booking.internal.BookingJpaRepository` to flip ticket status after payment.
4. Reporting calls published `BookingQueries` and `PaymentSummaries`.
5. Reporting runs a SQL `SELECT` joining Booking and Payment tables because dashboard queries are heavy.
6. Booking holds Seating's `SeatHoldRow` entity via `@ManyToOne`.
7. Payment listens to public `BookingPlaced` events and persists payment requests owned by Payment.

### 19.2. Reference Evaluation

| Proposal | Assessment | Recommended action |
| --- | --- | --- |
| (1) Inject Seating repository | **Reject** | Route through command API; Seating guards races and transactions |
| (2) Use `SeatHolds` | **Appropriate** | Named interface with error/idempotency contracts and tests |
| (3) Payment updates Booking repository | **Reject** | Design public APIs/events to report status while preserving ownership |
| (4) Reporting uses query APIs | **Appropriate** | Expose only minimal data needed for reports |
| (5) Read-only SQL join | **Needs deliberate decision** | Evaluate read models, performance, DB privileges, and schema contracts; never cross-write |
| (6) JPA association to SeatHoldRow | **Reject under this design** | Store `holdId` or snapshot instead of coupling to internal entity |
| (7) Payment listens to events | **Appropriate if semantics fit** | Public named interface, test transactions/retries/idempotency |

### 19.3. Coding and Testing Tasks

1. Create `seating.api` with `@NamedInterface("api")` and the `SeatHolds` contract.
2. Restrict Booking to depend only on `"seating::api"`.
3. Write `ApplicationModules.of(TicketsApplication.class).verify()`.
4. Intentionally add a field of type `seating.internal.SeatHoldJpaRepository` in Booking and observe the architecture test fail; fix it with `SeatHolds`.
5. Write an `@ApplicationModuleTest` for Seating with PostgreSQL and fixtures for available/held seats.
6. Test two competing transactions on the same seat, ensuring no two valid holds exist.
7. Test Booking handling a busy-seat error without creating a confirmed booking.
8. Test Payment receiving an event twice without creating two charges.
9. Propose an SQL/reporting review gate if the project must still allow one direct read-only query.

**Self-check:** If a `public` repository is importable yet `verify()` fails, fix the **dependency and API exposure** rather than disabling the rule. If `verify()` passes because the repository sits in the target module's root package, ask whether **the API surface is too wide**. If cross-module SQL slips past `verify()`, add data controls rather than assuming the tool checked everything.

## 20. Checklist Before Allowing a Module to Access Another Module's Data

- [ ] Identify the **owning module** for tables, entities, repositories, and invariants.
- [ ] Describe the use case requiring that data or behavior.
- [ ] Does the caller need a **command**, **query**, **event**, or **read model**?
- [ ] Never let callers inject another module's repository merely for “convenience” in checking and updating state.
- [ ] Public APIs return DTOs/value objects/domain results rather than leaking JPA entities/`JpaRepository`.
- [ ] Repositories and persistence mappings reside inside the owning module's internal packages.
- [ ] Use `@NamedInterface` on exposed packages and ensure `allowedDependencies` matches caller/target intent.
- [ ] Avoid dependency cycles; distinguish compile-time event type imports from runtime event direction.
- [ ] Avoid cross-module JPA associations to internal entities when referencing by ID/snapshot suffices.
- [ ] Review all production SQL/JDBC statements for table ownership, even without cross-module Java imports.
- [ ] Decide cross-module foreign keys or reporting joins intentionally with migration plans.
- [ ] Run `ApplicationModules.verify()` in CI and fail builds on internal imports or cycles.
- [ ] `@ApplicationModuleTest` calls through module APIs instead of bypassing repositories when verifying contracts.
- [ ] Critical queries/migrations/transactions are tested on a production-type database.
- [ ] Concurrency tests enforce invariants without wrapping tests in transactions that skew results.
- [ ] Consumer contract tests protect errors and outcomes when the target module swaps persistence implementations.
- [ ] Event/integration tests verify payloads, commits, retries, and idempotency.
- [ ] Mandatory quality gates actually execute in the test runner and govern merge decisions.

**Takeaway:** **Repository ownership defines the boundary of business decisions, not merely the location of a Java interface.** Consuming modules should request behaviors or data through published contracts; owning modules retain write authority and protect invariants. Use Spring Modulith to catch invalid type dependencies, combine real-database tests with reviews of hidden SQL/JPA paths, and enforce them in CI so schema or implementation changes never silently erode module boundaries.
