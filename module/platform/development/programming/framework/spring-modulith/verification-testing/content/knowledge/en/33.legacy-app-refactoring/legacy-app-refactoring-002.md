# Creating ApplicationModules for Existing Code

An older Spring Boot application has `OrderService`, `StockRepository`, and `PaymentService` organized in technical-layer packages. The team wants to adopt Spring Modulith to verify business boundaries. They add a test:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

Instead of discovering three modules `ordering`, `inventory`, and `payments` as expected, the test detects `service`, `repository`, and `domain` or reports cyclic dependencies. Someone suggests putting `@ApplicationModule` on arbitrary classes to "create a module." That misses the point: **Spring Modulith builds the application modules model from package structure and module detection rules; `ApplicationModules` does not split code by itself or create new runtime modules**.

This lesson, **"Creating ApplicationModules for Existing Code"**, belongs to the **Refactoring an existing app** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We walk step by step through converting a legacy slice into real modules, declaring APIs and valid dependencies, using `ApplicationModules.of(...).verify()` as verification, followed by `@ApplicationModuleTest`, event tests, and database/integration tests to protect behavior in CI. The focus is on **the mechanics of creating provable boundaries**, without repeating introductory material on why to use a modular monolith.

> **Target outcomes:** `inventory`, `ordering`, and `fulfillment` are detected accurately by Spring Modulith; caller modules only know published contracts; `verify()` catches an internal reference if someone reintroduces it; module tests bootstrap with intentional scope; order placement business logic preserves transactions and data integrity.

## 1. What does "Creating ApplicationModules" actually do?

Two concepts in Spring Modulith are often confused:

- **Application module**: a part of the application identified through package topology and Spring Modulith configuration. It has a name/identifier, packages, and dependencies.
- **`ApplicationModules`**: the model of an application's modules built by the `org.springframework.modulith.core.ApplicationModules` API for analysis, verification, and use in tooling/tests.

The following snippet **reads the model**—it does not move files, generate new modules, create separate databases, or alter the Spring bean lifecycle:

```java
ApplicationModules modules =
    ApplicationModules.of(ShopApplication.class);

modules.verify();
```

With the default detection strategy, **direct sub-packages under the application base package** are candidate application modules. For example, `com.example.shop.inventory` is a module if `ShopApplication` is in `com.example.shop` and no custom detection strategy is configured. Nested packages like `inventory.internal.persistence` belong to Inventory and do not automatically become new modules just because they are nested deeper.

Turning legacy code into meaningful application modules requires four actions:

1. **Identify the real root package** used by Spring Modulith.
2. **Move code sharing the same responsibility into module packages** under that root.
3. **Place published contracts in appropriate packages**, declare `@NamedInterface` when needed, and specify intentional `allowedDependencies`.
4. **Build the model with `ApplicationModules.of(...)`, run `verify()`, and verify behavior** with module/integration tests.

### 1.1. Annotations do not replace package boundaries

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

`@ApplicationModule` is metadata for a **module package**; it is not an annotation placed arbitrarily on `StockService` to turn that class into a runtime module. Under default detection, a valid module package can be detected **without** `@ApplicationModule`; the annotation is typically added when configuring metadata such as `allowedDependencies`, `displayName`, or `type`.

If code still lives under:

```text
com.example.shop.service.OrderService
com.example.shop.repository.StockRepository
```

then merely adding an empty `inventory/package-info.java` file **does not move existing classes into Inventory**. The model reflects actual packages, not desired diagrams.

### 1.2. Four pieces of evidence to cross-check

| Evidence | Check | Allowed conclusion |
| --- | --- | --- |
| Module topology | `ApplicationModules.of(ShopApplication.class)` | Which modules/packages the framework detects |
| Module architecture | `modules.verify()` | Java dependencies comply with verified rules |
| Module behavior | `@ApplicationModuleTest` | Beans/use cases in the bootstrap scope work |
| End-to-end behavior | PostgreSQL/Testcontainers, event/integration tests | Transactions, data constraints, and consumers honor the contract |

Do not use a green `verify()` result to infer that a service commits properly or that event listeners executed. Conversely, a green full-context `@SpringBootTest` does not prove Ordering avoids accessing Inventory's internal repository directly.

## 2. Pick a legacy slice that can move without changing business behavior

Suppose the current package tree is:

```text
com.example.shop
├── ShopApplication.java
├── controller/
│   └── OrderController.java
├── service/
│   ├── PlaceOrderService.java
│   ├── StockReservationService.java
│   └── ShipmentService.java
├── repository/
│   ├── SalesOrderRepository.java
│   ├── StockRepository.java
│   └── PickingTaskRepository.java
├── domain/
│   ├── SalesOrder.java
│   ├── Stock.java
│   └── PickingTask.java
└── events/
    └── OrderPlaced.java
```

The goal is to recognize three modules by responsibility: `inventory`, `ordering`, and `fulfillment`. Before moving anything, establish:

| Existing code | Owner after split | Tasks/traits to preserve |
| --- | --- | --- |
| `StockReservationService` | Inventory | Conditional stock decrement, reservations |
| `StockRepository`, `Stock` | Inventory | Protect `available >= 0` invariant |
| `PlaceOrderService`, `SalesOrderRepository`, `SalesOrder` | Ordering | Create order after reserving stock |
| `OrderController` | Ordering | HTTP adapter for the place-order use case |
| `ShipmentService`, `PickingTaskRepository`, `PickingTask` | Fulfillment | Post-commit event processing |
| `OrderPlaced` | Ordering, **published event API** | Consumers outside Ordering are allowed to receive the event type |

**Which behavior must stay unchanged?** Given `sku=SKU-X`, stock `5`, request for `2`: Order succeeds, remaining stock is `3`, one reservation is linked to the order, and the event matches the contract. If saving the order fails inside the same physical transaction, Inventory changes must roll back according to the confirmed policy; you must not accidentally turn it into eventual consistency simply because the team wants events at every boundary.

### 2.1. Concrete package targets, not just module names

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── package-info.java
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   ├── ReservationReceipt.java
│   │   └── InsufficientStock.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockRow.java
│           └── StockRepository.java
├── ordering/
│   ├── package-info.java
│   ├── placement/
│   │   ├── package-info.java
│   │   ├── OrderPlacement.java
│   │   └── PlaceOrder.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── PlaceOrderService.java
│       ├── SalesOrderRow.java
│       └── SalesOrderRepository.java
└── fulfillment/
    ├── package-info.java
    └── internal/
        ├── OrderPlacedListener.java
        └── PickingTaskRepository.java
```

Two pivotal decisions:

- Inventory's entities/repositories **belong together inside Inventory**; do not place repositories in `shared` to avoid updating imports.
- The `OrderPlaced` event DTO belongs to **Ordering's public contract**; Fulfillment does not need `ordering.internal.SalesOrderRow`.

### 2.2. Move "with the owner," do not change contracts wholesale

For a safe refactoring:

1. Keep **database table names, column names, and migration history** stable in the initial package-move commit, if possible.
2. Move entities along with their owner's repositories and services; update imports/component scanning as needed.
3. Keep external HTTP endpoints and payloads stable when not intentionally versioning APIs.
4. Write a narrow enough public contract; migrate callers one by one rather than refactoring all callers at once.
5. Run characterization tests after each step; do not wait until the end to discover transaction behavior changed.

**A module does not require its own separate database.** Spring Modulith lets modules in a monolith share a datasource; separating data ownership is a design decision, while splitting physical schemas/databases is a separate task.

### 2.3. Check legacy scanning configurations

When moving packages, review these configurations in the actual application:

- `@SpringBootApplication` and base packages.
- `@ComponentScan` or include/exclude filters.
- `@EntityScan` and `@EnableJpaRepositories` if customized by the project.
- Manual `@Configuration` bean factories and AOP transaction proxies.
- Event listener registrations, schedulers, adapters, and package names in tests.

An application that compiles yet fails to instantiate a repository due to misconfigured scanning does **not** have a working module yet. Still, never recklessly set `scanBasePackages = "com.example"` just to load all beans into a module test and bypass controlled dependencies.

## 3. Create the module API before migrating callers

Suppose Ordering directly injects `StockRepository`. To eliminate that dependency edge, Inventory needs a contract that expresses the **business intent of reserving stock** rather than exposing CRUD.

### 3.1. Inventory's named interface

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReserveStock(String sku, int quantity, UUID requestId) {
    public ReserveStock {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || requestId == null) {
            throw new IllegalArgumentException("Invalid stock reservation command");
        }
    }
}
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

```java
// inventory/reservations/InsufficientStock.java
package com.example.shop.inventory.reservations;

public final class InsufficientStock extends RuntimeException {
    public InsufficientStock(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}
```

Place contract types inside `inventory.reservations` so consumers only need to import **`inventory::reservations`**. `@NamedInterface` exposes a **sub-package** as a named interface; it does not automatically make internal repositories public. Nor does Java `public` visibility imply permission to cross a closed module boundary in Spring Modulith.

### 3.2. The implementation stays internal

A simplified JDBC implementation (keeping focus on boundaries without extra JPA mapping dependencies):

```java
// inventory/internal/StockReservationService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.reservations.InsufficientStock;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReservationReceipt;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockReservationService implements InventoryReservations {

    private final JdbcTemplate jdbc;

    StockReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional
    public ReservationReceipt reserve(ReserveStock command) {
        int changed = jdbc.update("""
            UPDATE inventory_stock
               SET available = available - ?
             WHERE sku = ? AND available >= ?
            """,
            command.quantity(), command.sku(), command.quantity()
        );
        if (changed != 1) {
            throw new InsufficientStock(command.sku());
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO stock_reservation
              (reservation_id, request_id, sku, quantity)
            VALUES (?, ?, ?, ?)
            """,
            id, command.requestId(),
            command.sku(), command.quantity()
        );
        return new ReservationReceipt(id);
    }
}
```

Here `@Transactional` protects **decrementing stock + inserting the reservation within the same datasource/transaction**. The conditional update avoids read–modify–write overselling; the database still needs `CHECK available >= 0`, `UNIQUE request_id`, foreign keys, and concurrency tests. A production system also needs duplicate-request/idempotency handling (e.g., timeout retries), reservation release, and an appropriate versioning/locking policy.

Crucially, the implementation does **not** become public API merely because the class declares `implements InventoryReservations`. Ordering injects only the public interface; `inventory.internal` remains an implementation detail that other modules cannot depend on.

### 3.3. Do not create an "API" that merely renames the repository

Anti-pattern:

```java
public interface InventoryFacade {
    StockRow findEntity(String sku);
    void saveEntity(StockRow entity);
    void executeSql(String sql);
}
```

This interface still exposes the persistence model to callers and lets them violate Inventory's invariants. Architecture tests may stop reporting a direct repository import error, yet **ownership remains broken in practice**. A good contract expresses `reserve(ReserveStock)`, provides clear business outcomes/errors, and keeps JPA/JDBC inside the owner.

## 4. Declare `@ApplicationModule` and dependency rules

Once root packages and APIs are in place, define cross-module access permissions with `package-info.java`.

### 4.1. In the Inventory module package

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

This metadata can be omitted when using defaults without custom configuration; **the package location itself determines the module root** under default detection.

### 4.2. Ordering may only use Inventory reservations

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

This expresses **intentional dependency permission**: Ordering can reference types in the named interface `inventory::reservations`, but cannot import `inventory.internal.StockRepository` or `inventory.internal.persistence.StockRow`. When specifying `allowedDependencies`, list **all genuinely valid dependencies** that Ordering needs without omitting other legitimate module contracts in use.

### 4.3. Ordering publishes an event for Fulfillment

```java
// ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
```

```java
// ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.shop.fulfillment;
```

Fulfillment is permitted to import `ordering.events.OrderPlaced`, but not read `ordering.internal.SalesOrderRepository`. The **Java dependency direction** is Fulfillment → Ordering event type, while the **runtime event flow direction** is Ordering → Fulfillment. Keeping these two directions distinct is critical when reading module graphs.

### 4.4. Closed modules should remain the default

During legacy migration, you may hear proposals to temporarily mark modules as **open modules** to allow referencing any sub-package. That diminishes the value of boundary verification. Consider an open exception only with clear scope, justification, and removal timeline; prefer publishing small APIs and migrating callers one by one.

Do not add:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "fulfillment", "ordering" }
)
package com.example.shop.ordering;
```

just to make `verify()` stop failing. A broad allowlist does not eliminate real cycles, cross-write SQL, or transaction coupling.

## 5. Build the `ApplicationModules` model and prove the new boundaries

After restructuring packages and updating callers, **do not rely solely on inspecting the directory tree**. Use the Spring Modulith API to read the exact module model inferred by the framework.

### 5.1. Verify module identifiers

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void recognizesBusinessModulesInsteadOfTechnicalLayers() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        var identifiers = new ArrayList<String>();
        modules.forEach(module ->
            identifiers.add(module.getIdentifier().toString())
        );

        assertThat(identifiers).contains(
            "inventory", "ordering", "fulfillment"
        );
        assertThat(identifiers).doesNotContain(
            "service", "repository", "domain", "controller"
        );
    }

    @Test
    void moduleDependenciesRespectPublishedInterfaces() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test assumes **default detection** and the target packages in section 2; if the application has additional technical modules or a custom detection strategy, adjust expectations to match the agreed model. Avoid `containsExactly(...)` when other valid modules exist in the project. Printing `getIdentifier()` reveals actual module names instead of guessing from filenames.

The first check catches **module topology** errors (misplaced packages), while the second catches **architectural dependency** violations. These are two distinct failure modes and should be reported separately in CI.

### 5.2. A small change that must turn the test red

Suppose someone modifies Ordering:

```java
// ordering/internal/PlaceOrderService.java
import com.example.shop.inventory.internal.persistence.StockRepository;
```

When `inventory` is a closed module and `StockRepository` lies outside published APIs/named interfaces, `modules.verify()` must detect this boundary-violating Java dependency. That makes a valuable **negative architecture check** during review: if adding a bad import intentionally still leaves the test green, re-examine detection, module type, or overly permissive rules.

Do not leave bad imports in mainline code just to "test" CI. Try it on a temporary mutation branch or test PR, observe the quality gate fail, and revert.

### 5.3. Distinguish `verify()` results from SQL ownership checks

Code in Ordering such as:

```java
jdbc.update("""
    UPDATE inventory_stock
       SET available = available - 1
     WHERE sku = ?
    """, sku);
```

only exhibits a Java type dependency on `JdbcTemplate`, not on `StockRepository`. Hence `verify()` cannot guarantee catching this cross-write path on its own. Supplemental measures:

- Code review/search for native SQL and `@Query` statements touching another module's tables.
- Unit/integration tests for Inventory's reservation API.
- PostgreSQL constraints/atomic update, idempotency, and transaction rollback tests.
- Where appropriate, DB permissions or dedicated persistence-ownership architecture rules.

A **correct boundary** means both Java dependencies **and** data write paths go through the designated owner.

### 5.4. If `verify()` fails immediately after moving packages

Read errors by category:

| Signal | Likely cause | Where to fix |
| --- | --- | --- |
| `service` is still a module | Some classes remain in the old root-level package | Continue migrating / maintain replacement plan for technical packages |
| Ordering accesses Inventory internal | Caller not yet switched to contract, or public DTO exposes internal entity | Update caller/API |
| Cycle `ordering ↔ fulfillment` | Listener calls Ordering repository while Ordering depends on Fulfillment | Break dependency along valid contract/event direction |
| Named interface not recognized | `package-info.java` in wrong package or wrong annotation/import | Check actual package name and metadata |
| Dependency outside `allowedDependencies` | Missing permitted contract or caller using unapproved API | Review and deliberately update rule or caller |
| Model misses Inventory | Wrong `ShopApplication` root / custom detection or code outside root | Check base package and detection strategy |

Do not use broad `allowedDependencies` or long-lived open modules to mask a topology mistake. Understand **which packages the model detects** before deciding whether to fix code or policy.

## 6. Create the Ordering module without altering transaction behavior

Inventory now exposes `reserve(...)`; Ordering must call that contract instead of mutating `inventory_stock` directly.

### 6.1. Ordering's public API

```java
// ordering/placement/package-info.java
@org.springframework.modulith.NamedInterface("placement")
package com.example.shop.ordering.placement;
```

```java
// ordering/placement/PlaceOrder.java
package com.example.shop.ordering.placement;

import java.util.UUID;

public record PlaceOrder(
    String sku, int quantity, UUID requestId
) {
    public PlaceOrder {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || requestId == null) {
            throw new IllegalArgumentException("Invalid order command");
        }
    }
}
```

```java
// ordering/placement/OrderPlacement.java
package com.example.shop.ordering.placement;

import java.util.UUID;

public interface OrderPlacement {
    UUID place(PlaceOrder command);
}
```

### 6.2. Ordering service knows only Inventory's API

```java
// ordering/internal/PlaceOrderService.java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import com.example.shop.ordering.events.OrderPlaced;
import com.example.shop.ordering.placement.OrderPlacement;
import com.example.shop.ordering.placement.PlaceOrder;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService implements OrderPlacement {

    private final InventoryReservations inventory;
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    PlaceOrderService(
        InventoryReservations inventory,
        JdbcTemplate jdbc,
        ApplicationEventPublisher events
    ) {
        this.inventory = inventory;
        this.jdbc = jdbc;
        this.events = events;
    }

    @Override
    @Transactional
    public UUID place(PlaceOrder command) {
        var receipt = inventory.reserve(new ReserveStock(
            command.sku(), command.quantity(), command.requestId()
        ));

        UUID orderId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO sales_order
              (order_id, request_id, sku, quantity, reservation_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            orderId,
            command.requestId(),
            command.sku(),
            command.quantity(),
            receipt.reservationId()
        );

        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

**Critical assumption:** Within the modular monolith, Ordering and Inventory share **the same datasource and single transaction manager**, calls go through Spring-managed beans (not manual `new`), and both services use default `REQUIRED` propagation. When `PlaceOrderService.place()` opens a transaction, `StockReservationService.reserve()` **participates in that transaction**. If inserting `sales_order` fails, the stock update and reservation **roll back together**; the event is published within the transaction, and `AFTER_COMMIT` consumers do not observe success on rollback.

If the two modules use different transaction managers or Inventory intentionally uses `REQUIRES_NEW`, the contract is no longer atomic under this model. That is not merely a package move—it requires redefining compensation/outbox/reconciliation and appropriate tests before accepting.

### 6.3. Minimal DDL for PostgreSQL tests

Real projects use production migrations (Flyway/Liquibase). An illustrative DDL set:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL
        CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL
        REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE TABLE sales_order (
    order_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    reservation_id UUID NOT NULL UNIQUE
        REFERENCES stock_reservation(reservation_id)
);
```

This schema lets tests observe **at most one order and reservation** per request. It is not a full production schema: order status, customer, payment, cancellation, and idempotent retries need dedicated modeling.

Do not rename tables/columns in the same commit as moving packages just to mirror new module names, unless you have a clear migration and compatibility plan. Before/after verification becomes hard to attribute when package layout, schema, and transaction semantics change simultaneously.

### 6.4. Verify rollback across the new boundary

A use-case test should deliberately inject a failure **after Inventory has decremented stock but before the order commits**, for instance via a constraint or controlled fault point. After `OrderPlacement.place(...)` throws an exception and the transaction ends:

```text
Given:
  SKU-X.available = 5 (committed)
  requestId R does not exist

When:
  Inventory decrements stock by 2 and creates reservation
  INSERT sales_order intentionally fails
  Ordering transaction rolls back

Then:
  SKU-X.available = 5
  no reservation R exists
  no sales_order R exists
  no Fulfillment success side effect from OrderPlaced(R)
```

This rollback scenario is a **test contract to implement**; do not trigger a failure before Inventory runs and claim you tested atomicity. You need a controlled fault point at the repository/SQL layer or constraint-violating data created after the reserve step—never modify production code with an `if (isTest)` flag.

## 7. First module test: Inventory `STANDALONE` on PostgreSQL

A module existing in `ApplicationModules` is not guaranteed to **bootstrap and work on its own**. `@ApplicationModuleTest` tests module bean boundaries and API behavior.

### 7.1. Place the test in the module package

Place the test under:

```text
src/test/java/com/example/shop/inventory/
    InventoryModuleTests.java
```

Do not place it under `com.example.shop.service`, because the test's package location determines which module gets bootstrapped.

### 7.2. Test executing the real service and reading committed DB state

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
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class InventoryModuleTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reserveThroughPublicApiMaintainsInventoryInvariant() {
        String sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO inventory_stock(sku, available)
            VALUES (?, 5)
            """, sku);

        try {
            var receipt = inventory.reserve(new ReserveStock(
                sku, 2, requestId
            ));

            Integer available = jdbc.queryForObject("""
                SELECT available FROM inventory_stock WHERE sku = ?
                """, Integer.class, sku);

            Integer rows = jdbc.queryForObject("""
                SELECT count(*) FROM stock_reservation
                WHERE reservation_id = ? AND request_id = ?
                """, Integer.class, receipt.reservationId(), requestId);

            assertThat(available).isEqualTo(3);
            assertThat(rows).isEqualTo(1);
        } finally {
            jdbc.update(
                "DELETE FROM stock_reservation WHERE sku = ?", sku
            );
            jdbc.update(
                "DELETE FROM inventory_stock WHERE sku = ?", sku
            );
        }
    }
}
```

### 7.3. Why is this test realistic enough?

- `STANDALONE` intentionally bootstraps Inventory without secretly loading Ordering to obtain `OrderService`.
- Calls `InventoryReservations` rather than hitting internal repositories directly and bypassing business rules.
- Fixture uses unique SKU/request IDs; DB assertions use scoped queries.
- The test has **no** method-level `@Transactional`, so the service transaction has genuinely committed when the proxy returns, assuming the proper shared transaction manager.
- `@ServiceConnection` requires compatible Spring Boot Testcontainers integration (e.g., Spring Boot 3.1+); requires PostgreSQL driver, JDBC starter, Spring Modulith test, Testcontainers modules, Flyway/Liquibase migrations, and a container runtime.
- `@DirtiesContext` prevents reusing a Spring context whose datasource points to a stopped per-class container. **It does not delete data**; the dedicated per-class container is reclaimed after the class lifecycle, depending on reuse settings and environment.

If the application uses JPA, move the owner's `StockRow`/repository and verify entity scanning/repository scanning works inside the module test; using JDBC in the example simply keeps focus on **application boundaries and transactions**.

### 7.4. Anti-pattern to avoid

```java
@ApplicationModuleTest(mode = BootstrapMode.ALL_DEPENDENCIES)
class InventoryModuleTests { ... }
```

Switching to `ALL_DEPENDENCIES` just because an Ordering bean is missing can hide a dependency violation the test was meant to expose. Before changing modes, ask:

1. Which module owns the missing bean?
2. Should Inventory actually depend on that module?
3. Is the bean configuration in the wrong package, or does it need dedicated test support?
4. If consumers in other modules are needed, should that be an integration test instead of a narrowly scoped module test?

**A successful module test is one with the right scope**, not one that loads as many beans as possible.

## 8. Verify dependencies and events after creating the Ordering module

After Inventory, we need two separate pieces of evidence:

1. Ordering can call **Inventory's valid API** within the required transaction.
2. The `OrderPlaced` event is published according to contract, and if there is an asynchronous Fulfillment listener, the consumer is verified **in a dedicated integration test**.

### 8.1. `DIRECT_DEPENDENCIES`: test Ordering with its direct dependencies

Place the test in the Ordering package using a dedicated PostgreSQL container/schema:

```java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderPlaced;
import com.example.shop.ordering.placement.OrderPlacement;
import com.example.shop.ordering.placement.PlaceOrder;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderingModuleTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderPlacement orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void placesOrderViaInventoryContract(PublishedEvents events) {
        String sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO inventory_stock(sku, available)
            VALUES (?, 5)
            """, sku);

        try {
            UUID orderId = orders.place(new PlaceOrder(
                sku, 2, requestId
            ));

            Integer stock = jdbc.queryForObject("""
                SELECT available FROM inventory_stock WHERE sku = ?
                """, Integer.class, sku);
            Integer ordersCount = jdbc.queryForObject("""
                SELECT count(*) FROM sales_order
                WHERE order_id = ? AND request_id = ?
                """, Integer.class, orderId, requestId);
            Integer reservations = jdbc.queryForObject("""
                SELECT count(*) FROM stock_reservation
                WHERE request_id = ?
                """, Integer.class, requestId);

            assertThat(stock).isEqualTo(3);
            assertThat(ordersCount).isEqualTo(1);
            assertThat(reservations).isEqualTo(1);

            assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> e.orderId().equals(orderId)))
                .hasSize(1);
        } finally {
            jdbc.update(
                "DELETE FROM sales_order WHERE request_id = ?", requestId
            );
            jdbc.update(
                "DELETE FROM stock_reservation WHERE request_id = ?",
                requestId
            );
            jdbc.update(
                "DELETE FROM inventory_stock WHERE sku = ?", sku
            );
        }
    }
}
```

Conditions for this test:

- `ordering` declares `allowedDependencies = "inventory::reservations"` and Inventory's implementation class is detected by Spring.
- `DIRECT_DEPENDENCIES` bootstraps Ordering and its detected direct dependencies—not every listener across the system.
- The test has no outer `@Transactional`; `OrderPlacement.place()` and Inventory execute on the same datasource/transaction manager.
- JDBC queries run **after the service proxy call** and assert committed data.
- `PublishedEvents` is the event recording mechanism inside module tests; it proves **publication/payload**, not that asynchronous consumers have completed.
- Fixtures use dedicated request IDs and SKUs, cleaned up in FK order on the test database. If other listeners/registries run in the same context, cleanup must await related workers or use a disposable container.

The `PublishedEvents` API and class annotations may vary across dependency versions; verify against the Spring Modulith test dependency in use rather than assuming an older build has identical overloads.

### 8.2. Fulfillment listener and event boundary

In Fulfillment:

```java
// fulfillment/internal/OrderPlacedListener.java
package com.example.shop.fulfillment.internal;

import com.example.shop.ordering.events.OrderPlaced;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final JdbcTemplate jdbc;

    OrderPlacedListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        jdbc.update("""
            INSERT INTO picking_task (task_id, order_id)
            VALUES (?, ?)
            ON CONFLICT (order_id) DO NOTHING
            """, UUID.randomUUID(), event.orderId());
    }
}
```

Test migrations need the table:

```sql
CREATE TABLE picking_task (
    task_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE
        REFERENCES sales_order(order_id)
);
```

This illustrates an event-driven consumer using PostgreSQL. Depending on version and configuration, `@ApplicationModuleListener` uses transactional event semantics, asynchronous dispatch, and a separate transaction; the consumer's commit **does not occur synchronously** when the producer method returns. `ON CONFLICT` protects idempotency per `orderId`; it cannot guarantee exactly-once delivery or fix invalid payloads on its own.

### 8.3. Full integration test verifying the after-commit consumer

When the goal is proving Ordering → Fulfillment works end-to-end, use a full application test or a bootstrap scope containing the relevant listener:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.example.shop.ordering.placement.OrderPlacement;
import com.example.shop.ordering.placement.PlaceOrder;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderingToFulfillmentIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderPlacement orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void committedOrderEventuallyCreatesOnePickingTask() {
        String sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO inventory_stock(sku, available)
            VALUES (?, 5)
            """, sku);

        UUID orderId = orders.place(new PlaceOrder(
            sku, 2, requestId
        ));

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                Integer tasks = jdbc.queryForObject("""
                    SELECT count(*) FROM picking_task
                    WHERE order_id = ?
                    """, Integer.class, orderId);
                assertThat(tasks).isEqualTo(1);
            });
        // Single scenario on dedicated container; entire DB is discarded after class.
    }
}
```

How this differs from the module test in section 8.1:

- `@SpringBootTest` bootstraps the Fulfillment listener and event infrastructure.
- The producer genuinely commits because the test has no outer transaction wrapper.
- Awaitility waits for **the consumer's committed outcome** by `orderId`, avoiding `Thread.sleep`.
- If the Event Publication Registry is enabled, also test retries/republication and ensure the persistence schema matches. Seeing a picking task alone does not prove zero pending publications remain.
- The example uses **a single scenario and a non-reused dedicated container**; if multiple tests share a DB, add key-scoped teardown and wait for workers to finish before cleanup.

When you only want to verify the `OrderPlaced` event DTO is right, a full context is unnecessary. When you want to verify real Fulfillment side effects, **do not** infer them from `PublishedEvents` in Ordering `STANDALONE`.

## 9. When legacy code cannot become a closed module immediately

Not all code can move in one commit. Obstacles should be treated as **time-boxed architectural decisions**, not excuses to abandon boundaries.

### 9.1. Classes outside the application base package

If `ShopApplication` is in `com.example.shop.bootstrap` while `inventory` is in `com.example.shop.inventory`, the module root/detection strategy and Spring component scanning may misalign. Place the application root at a common ancestor or configure module detection **deliberately**. Do not just tweak `@ComponentScan` until startup is green and assume `ApplicationModules` will automatically reshape module detection.

When using a custom detection strategy for a specific Spring Modulith version, verify actual module identifiers via the API test in section 5; **do not** assume adding an annotation to an arbitrary package makes the default strategy ignore root layout.

### 9.2. Existing `service`, `repository`, and `domain` at root level

Two options exist:

- **Migrate incrementally while tracking architectural errors:** Lock down new feature packages, protect behavior with characterization tests, track remaining technical packages, and retire them on schedule.
- **Configure controlled custom detection:** Useful when immediate moves would break compatibility, provided it does not artificially hide legacy dependencies from reports.

Do not simply mark `service` as "shared" and let every feature import it. If business logic still lives in `service`, assign an owner or define public contracts.

### 9.3. Open modules are a temporary transition with a cost

An **open** application module allows dependencies on more sub-packages than a closed module under framework semantics. If used temporarily for legacy code, document:

- Who approved the exception and why callers cannot move yet?
- Which internal packages are currently accessed?
- When will a named interface or replacement API exist?
- Which tests must turn red when switching back to a closed module?

Do not extend open status indefinitely and mistake a green `verify()` for healthy architecture.

### 9.4. All modules sharing one JPA schema

Splitting Java modules **does not** split the database automatically. When moving entities/packages, JPA `@EntityScan`/repository scanning and mappings may need adjustment, while official Flyway/Liquibase migrations must stay intact. Specifically:

- An entity association from Ordering to `inventory.internal.StockRow` remains a cross-module dependency even if the mapping produces a valid FK.
- Native SQL in Ordering writing directly to `inventory_stock` is not detected by `verify()` via table name alone.
- `@ApplicationModuleTest` can share **the same datasource/schema** with other modules.
- Foreign keys and single-database transactions may be active invariants relied upon by the app; physical database separation is a separate problem.

To replace a JPA relationship with an ID/API reference, write characterization tests protecting query, transaction, and rollback behavior—not just changing field types.

### 9.5. Shared configuration or stateful events

A common `config` package may hold `Clock`, datasources, transaction managers, caches, and event registries. Classify them:

| Configuration code | Where to consider placing it | Verification |
| --- | --- | --- |
| Pure app-wide framework config | Infrastructure/bootstrap with explicit scope | Context/module tests load cleanly without cycles |
| Repo/mapper config solely for Inventory | Near Inventory or controlled imported config | Inventory standalone starts up |
| Event Publication Registry / async executor | Shared infrastructure with clear owner/lifecycle | Producer commit + listener retry integration test |
| Ordering domain policies/validations | Inside Ordering | Never export to `shared` to dodge dependencies |
| Mutable singletons / test fakes | Isolate test state, avoid careless sharing | Shuffled and parallel test runs do not interfere |

If a module test fails because a bean configuration lives in an old technical package, trace **which module actually owns that bean**, rather than moving all of `config` into another module's API package to silence bootstrap errors.

## 10. Migrate slice by slice and enforce milestone quality gates

Migrating from package-by-layer to application modules can touch hundreds of imports. The reliable approach is **a sequence of small changes**, each backed by measurable evidence; never wait until the entire repo is moved before running tests.

### 10.1. Suggested sequence of changes

| Step | Scoped change | Gate required before advancing |
| --- | --- | --- |
| **A — Baseline** | Lock current place-order/reserve-stock behavior and transactions | Characterization tests on real DB; stable HTTP/API contracts |
| **B — Inventory package** | Move entities, repositories, stock service into `inventory.internal` | Spring context starts; `ApplicationModules` detects `inventory`; owner DB tests pass |
| **C — Inventory API** | Expose `inventory::reservations`, migrate the first caller | API tests, out-of-stock/rollback/constraint checks; internal imports decrease |
| **D — Ordering package** | Move Ordering classes and expose `ordering::placement`/`events` | `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` and order characterization pass |
| **E — Event consumer** | Move Fulfillment to its own module, declare `ordering::events` dependency | Full integration test commit → event → picking task; idempotency passes |
| **F — Architecture gate** | Tighten `allowedDependencies`, remove internal imports | `ApplicationModules.verify()` passes; internal import mutation turns gate red |
| **G — Expand coverage** | Add transaction, retry, migration, and concurrency scenarios | CI DB/integration quality gates pass regardless of test order |

Not every project must follow this exact order; for example, if Payment holds a mandatory transaction, prioritize Payment's characterization and ownership before migrating event consumers. Still, **every PR must state which module was created, which dependency was removed, and which tests prove behavior did not change**.

### 10.2. When `verify()` is red because legacy code has not finished migrating

Early on, legacy packages may still form technical modules or cycles. Avoid disabling all checks indefinitely. A transition management strategy:

1. Maintain a list of violations with caller, target, reason, and owner.
2. Separate **pre-existing violations** from **newly introduced violations**.
3. Fix slice by slice and shrink invalid edges; do not widen dependency permissions just to turn tests green.
4. Once a slice's packages/contracts stabilize, enforce `verify()` for the verifiable scope and eventually for the whole application.
5. If an exception must stay temporarily, record conditions and an expiration deadline; do not make open modules permanent.

For large legacy apps, branches can be organized along steps A–F; the ultimate goal remains an architecture check that **genuinely executes in CI**, not a test sitting unused on disk.

### 10.3. CI: do not substitute green compile/unit tests for architecture tests

```text
Pull request / branch
  |
  +-- Compile + unit/domain tests
  |      -> Business calculations and public APIs unchanged
  |
  +-- Module topology / architecture gate
  |      -> ApplicationModules.of(ShopApplication.class)
  |      -> inventory, ordering, fulfillment recognized
  |      -> verify() catches internal imports, cycles, wrong allowedDependencies
  |
  +-- Owner module tests
  |      -> Inventory STANDALONE
  |      -> DB constraints/transactions, reserve API contract
  |
  +-- Dependency module tests
  |      -> Ordering DIRECT_DEPENDENCIES
  |      -> Place order + stock reservation + OrderPlaced publication
  |
  +-- Full integration / event gate
  |      -> PostgreSQL Testcontainers
  |      -> Commit, rollback, AFTER_COMMIT consumer, retry/idempotency
  |
  +-- Repeatability
         -> Tests in different orders and real CI parallelism
         -> DB/schema/fixtures do not collide
```

Treat gates as passed only if tests **are discovered by the runner and actually executed**. For example, `IT`-suffixed integration tests may require Maven Failsafe or a dedicated Gradle task; a test that exists yet gets skipped is not evidence.

### 10.4. Record before/after deltas in a concise table

| Criterion | Before creating modules | After refactoring one slice |
| --- | --- | --- |
| Root packages | `service`, `repository`, `domain` as layered modules | `inventory`, `ordering`, `fulfillment` by owner |
| Reservation path | Ordering calls `StockRepository` | Ordering calls `InventoryReservations` |
| Public API | Entities/repositories importable everywhere | Named interface `inventory::reservations` |
| Event type | `OrderPlaced` in vague shared `events` | Owned `ordering::events` |
| Module discovery | Expectations mismatch real model | `ApplicationModules` recognizes expected identifiers |
| Architecture test | Failing or not run | `verify()` is a mandatory gate |
| Module tests | Full context or over-broad mocks | Inventory `STANDALONE`, Ordering direct deps |
| Database/commit | Transactions untested separately | Producer commit/rollback and async consumer tested |

Do not declare "we have application modules" just because package names look cleaner. Measure **dependency health and behavior**, ensuring a test re-adding an internal import gets rejected by the architecture gate.

### 10.5. Criteria to roll back a refactoring change

Stop or revert the active slice if:

- Package changes prevent an entrypoint from being scanned/wired by Spring.
- `ApplicationModules` detects unexpected modules without a clear explanation.
- Inventory requires a Fulfillment bean in `STANDALONE` despite ownership rules disallowing it.
- Order placement transactions no longer roll back Inventory on failure, violating the locked contract.
- `OrderPlaced` is observed by consumers as successful despite producer rollback.
- Making `verify()` pass requires exposing internal entities/repositories or permitting cyclic dependencies.
- Incompatible schema/migration changes occur, or the test DB gets swapped to H2 without valid justification.

None of these signals may be "resolved" by deleting assertions, mocking more repositories, or enabling `ALL_DEPENDENCIES`.

## 11. Exercise on creating application modules and acceptance checklist

### 11.1. Scenario: from layered legacy to three modules

An application contains:

```text
com.example.ticketing
├── TicketingApplication.java
├── controller/BookingController.java
├── service/
│   ├── BookingService.java
│   ├── SeatService.java
│   └── PaymentService.java
├── repository/
│   ├── BookingRepository.java
│   ├── SeatRepository.java
│   └── PaymentRepository.java
└── domain/
    ├── Booking.java
    ├── SeatHold.java
    └── Payment.java
```

`BookingService` currently calls `SeatRepository` directly to hold a seat, creates a `Booking`, then calls `PaymentRepository.createPending(...)` within the same transaction. `PaymentService` calls `BookingRepository.markPaid(...)` on webhook success. The task is to move existing code into `booking`, `seatallocation`, and `payments` without **accidentally altering transactions or idempotency**.

### 11.2. Steps for learners to execute

1. Confirm `TicketingApplication` sits in the common root package `com.example.ticketing` with no custom detection strategy.
2. Propose a target tree with `booking`, `seatallocation`, and `payments`; identify each owner's entities/repositories/internals.
3. Create `@NamedInterface("holds")` at `seatallocation.holds`, exposing `SeatHolds.hold(PlaceHold)`; do not expose `SeatRepository`.
4. Create `@NamedInterface("placement")` and contract `Bookings.place(...)` for Booking; if Payment needs an event, expose `booking::events`.
5. Put `@ApplicationModule(allowedDependencies = "seatallocation::holds")` on `booking/package-info.java` after updating callers.
6. Replace `BookingService → SeatRepository` with `BookingService → SeatHolds`, preserving the transaction semantics protected by characterization tests.
7. Before converting Payment to async events, document which invariants the old callback upholds; if creating `PaymentPending` after commit replaces the same-transaction write, treat that as a **behavioral change** requiring dedicated design.
8. Write an `ApplicationModules.of(TicketingApplication.class)` test asserting candidate identifiers; run `verify()` and classify any dependency violations.
9. Write `@ApplicationModuleTest(STANDALONE)` for SeatAllocation: one seat is held, a second hold is rejected, and the DB contains exactly one valid hold.
10. Write `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` for Booking: calls SeatAllocation API, creates Booking properly, and rolls back the entire transaction upon failure after the hold step.
11. Write integration tests for Payment callbacks/events and duplicate request handling via DB constraints/consumer idempotency.
12. Temporarily add an import of `seatallocation.internal.SeatRepository` in Booking on a test branch, confirm the architecture gate turns **red**, then revert.

### 11.3. Mandatory outcome matrix

| Case | Input/action | Passing evidence |
| --- | --- | --- |
| M1 — Topology | `ApplicationModules.of(TicketingApplication.class)` | Contains `booking`, `seatallocation`, `payments` |
| M2 — Dependency rules | `modules.verify()` | No cycles / disallowed internal access |
| M3 — Owner API | Booking calls `SeatHolds` | Does not import `SeatRepository` |
| M4 — Seat invariant | Two requests hold the same seat | Never two valid holds |
| M5 — Transaction | Error after seat hold, before Booking commit | No orphaned booking/hold committed |
| M6 — Event | Booking commits then publishes event | Valid payload; consumer runs after commit when configured |
| M7 — Retry | Payment callback with same ID twice | Payment not recorded twice |
| M8 — Negative boundary | Temporarily add internal dependency | `verify()` fails as expected |
| M9 — CI | Run module tests + integration tests on matching DB | Tests discovered, with clean fixtures and teardown |

### 11.4. Checklist before concluding "ApplicationModules created"

- [ ] Base package / application root verified, not guessed from folder names alone.
- [ ] Modules recognized from **actual packages**, not just class names or comments.
- [ ] `service/repository/domain` are no longer treated as the target feature modules.
- [ ] Aggregates, entities, repositories, and transaction logic have clear owners.
- [ ] Callers outside a module do not inject internal repositories or aggregates.
- [ ] Public contracts reside in the module root API or properly declared named-interface packages.
- [ ] `@NamedInterface` exposes only required types rather than opening every package.
- [ ] `allowedDependencies` represents valid dependencies, not a means to legitimize cycles.
- [ ] `ApplicationModules.of(...)` returns the model with expected module identifiers.
- [ ] `ApplicationModules.verify()` actually runs and catches an intentional internal import.
- [ ] Cross-module native SQL and JPA associations were reviewed separately since `verify()` does not know all table ownership.
- [ ] Legacy characterization tests protect HTTP/API, transactions, and data before moving packages.
- [ ] Module tests are placed **under the package of the module** being tested.
- [ ] `STANDALONE` runs the owner module without requiring beans violating dependencies.
- [ ] `DIRECT_DEPENDENCIES` loads only direct dependencies genuinely needed for the use case.
- [ ] `ALL_DEPENDENCIES` is not used to mask faulty module structure or bean wiring.
- [ ] Spring bean/component/repository/entity scanning still works after moving code.
- [ ] Production database migrations are used in tests rather than relying on `ddl-auto=create-drop` to hide errors.
- [ ] Transaction rollbacks and `AFTER_COMMIT` events are tested at proper boundaries without substituting `PublishedEvents` for consumer completion.
- [ ] Testcontainers/DB schemas have clear ownership and lifecycle when CI runs multiple test classes.
- [ ] Event consumers are bootstrapped in appropriate integration tests and are idempotent on retry.
- [ ] CI runs topology, architecture, owner module, dependency module, and integration tests.
- [ ] Each refactoring slice has before/after evidence; legacy exceptions have owners and removal plans.

**Conclusion:** To **create `ApplicationModules` for existing code**, make your actual packages reflect business ownership, expose small contracts at boundaries, and let Spring Modulith **infer the model from the reorganized code itself**. `ApplicationModules.of(...).verify()` verifies structure; `@ApplicationModuleTest` verifies a module works with its valid dependencies; PostgreSQL and event integration tests protect the transactions and side effects that a Java dependency graph cannot prove. The value of refactoring lies not in adding annotations, but in ensuring **invalid dependencies can be blocked while critical legacy behavior remains verified after every migration step**.
