# Resolving Packages Without Clear Boundaries

A retail Spring Boot application has already moved `ordering` and `inventory` into feature packages, yet `common`, `support`, `workflow`, `service`, and `integration` remain under the root package. `common.CheckoutHelper` computes pricing, checks stock, and updates orders all at once; `workflow.SubmitOrderService` opens a transaction spanning both modules; `integration.EventRelay` reads Ordering's repository to emit events. When running `ApplicationModules.verify()`, the team sees cyclic dependencies or a "common module" used by almost every other module. Simply renaming `common` to `shared` or marking it an open module may make the architecture look cleaner on paper, yet **no true ownership boundaries exist**.

**Resolving packages without clear boundaries** is the process of settling each ambiguous case—identifying **who owns behavior, data, and invariants**—and deciding whether code belongs inside a business module, should become a public contract, belongs in shared infrastructure, or needs extraction into an orchestration flow. This cannot be decided from class names, import counts, or how many callers invoke a helper.

This lesson belongs to the **Refactoring an existing app** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We use concrete Java/SQL examples, the `ApplicationModules` model, dependency rules, and `@ApplicationModuleTest` to verify how ambiguous packages are resolved, supplemented by database/event integration tests and CI quality gates to prevent refactoring regressions. The sections go straight into **decisions and evidence**, without repeating introductory Spring Modulith explanations or basic package diagramming.

> **Acceptance goal:** After each slice, classes no longer sit in a "gray zone" merely because everyone calls them. Code has a clear owner or infrastructure role, new dependencies point in valid directions, data is written only through owner modules, and tests can catch both misplaced responsibilities and behavioral regressions.

## 1. Pinpoint what exactly has "unclear boundaries"

A package does not become a problem simply because it is named `common`. What matters is **mixed authority and responsibilities** inside its classes or call paths.

### 1.1. Four common forms of ambiguity

| Type | Code symptom | Deciding question |
| --- | --- | --- |
| **Ambiguous owner** | `CheckoutHelper` both decrements stock and saves the order | Who must protect invariants and handle failures at each step? |
| **Ambiguous API** | Module A imports `B.internal.*` because no public contract exists | Which specific *command/query* does A actually need from B? |
| **Infrastructure mixed with domain** | `CommonUtils` both formats strings and calls `EntityManager` | Which part is pure utility and which owns data/transactions? |
| **Ambiguous orchestration** | `WorkflowService` calls multiple owners and opens transactions or emits events | Who decides step ordering, commit boundaries, and compensation policy? |

Inspection should not start with "which module do we move `common` into?" First separate **the responsibilities inside**. A single class may need to be **split into three classes across three modules**, rather than moved monolithically into one module.

### 1.2. AS-IS example to resolve

```text
com.example.shop
├── ShopApplication.java
├── ordering/
│   └── internal/PlaceOrderService.java
├── inventory/
│   └── internal/StockJpaRepository.java
├── payments/
│   └── internal/PaymentRepository.java
├── common/
│   ├── MoneyFormatter.java
│   ├── CheckoutHelper.java
│   ├── OrderStatusHelper.java
│   └── CommonJpaRepository.java
├── workflow/
│   └── CheckoutWorkflowService.java
├── integration/
│   ├── PaymentGatewayClient.java
│   └── OrderEventPublisher.java
└── config/
    └── TransactionConfiguration.java
```

Under Spring Modulith's default module detection, direct packages under `com.example.shop` **can all be treated as application modules**: `ordering`, `inventory`, `payments`, **as well as** `common`, `workflow`, `integration`, and `config`. Being detected as a module mechanically does not mean `common` is a valid **bounded context** in business terms.

### 1.3. Evidence sheet before editing

```text
Finding: BOUNDARY-07
Class: common.CheckoutHelper
Callers: ordering.PlaceOrderService, workflow.CheckoutWorkflowService
Reads: inventory_stock, product_price
Writes: inventory_stock, sales_order
Events: CheckoutCompleted (currently published before commit)
Transaction: REQUIRED, same datasource
Reason unclear: single helper owns three invariants
Candidate owners: inventory, pricing, ordering
Unknown: Is Payment synchronous or post-commit?
Required test: rollback when INSERT sales_order fails
```

This sheet is a **learner's inspection artifact**, not an extra file required by this Knowledge lesson workflow. For each finding, record *caller → callee*, tables/events, transactions, and must-keep behaviors; mark unknowns as `UNKNOWN` rather than guessing.

### 1.4. Ask about "authority to change" rather than package names

For example, `MoneyFormatter` may be purely data-formatting with no dedicated business owner. By contrast, `CheckoutHelper.reserveStock()` decides how much stock gets reserved; it is governed by **Inventory's policy** even if multiple features call it.

A useful heuristic:

1. When a business rule changes, **which team/feature** must make the decision and retest?
2. Which owner's **table/aggregate** does the class write to?
3. Does it protect an invariant, or merely convert data formats?
4. When a caller changes, must this class's implementation change?
5. Can a **narrow contract** be exposed instead of letting callers drive repositories?
6. Are there transaction/event side effects that would alter outcomes if moved?

If questions 1–3 yield no consistent answer, **you do not yet have enough basis to lock the boundary**. Write characterization tests for the related flow and keep the finding open in the refactoring plan.

## 2. Decompose ambiguous packages by responsibility and data

For `common`, `workflow`, and `integration`, the goal is not **erasing package names at all costs**, but determining which owner each class belongs to or what kind of intermediary is needed.

### 2.1. Classification matrix before moving code

| Legacy code | Current behavior | Appropriate target | Why |
| --- | --- | --- | --- |
| `common.MoneyFormatter` | Formats display currency, no IO | Pure Java `shared.formatting` or UI adapter | Owns neither order, payment, nor price |
| `common.PricingRules` | Applies prices/discounts, computes totals | `pricing` if Pricing truly owns the policy | Rules evolve with pricing policy |
| `common.CheckoutHelper.reserve()` | Writes `inventory_stock` | `inventory.internal`, expose `InventoryReservations` | Inventory owns quantity invariants |
| `common.CheckoutHelper.createOrder()` | Writes `sales_order` | `ordering.internal` | Ordering owns order lifecycle |
| `common.CommonJpaRepository` | CRUD across multiple owners' entities | Split repositories back to each owner | No system-wide write repository should exist |
| `workflow.CheckoutWorkflowService` | Orchestrates order flow | `ordering.internal` or dedicated orchestration module | Orchestration/transaction authority must be confirmed |
| `integration.PaymentGatewayClient` | Talks to payment provider API | Adapter inside `payments.internal` if only Payments uses it | Encapsulates provider-specific details |
| `integration.OrderEventPublisher` | Publishes Ordering events | `ordering.internal` or clearly configured event infrastructure | Event contract is owned by Ordering |
| `config.TransactionConfiguration` | Creates shared transaction manager | Bootstrap/infrastructure with clear policy | Not Ordering's domain API |

**Note:** These are *conditional* decisions, not rigid formulas. If Pricing is just an internal Ordering rule with no separate owner or lifecycle, keeping `PricingRules` inside Ordering may make more sense than creating a tiny, meaningless `pricing` module.

### 2.2. How to decide if code is a true shared kernel

A shared utility belongs in a shared area when:

- It owns no business state of a specific feature.
- It does not touch repositories/entity managers or call external systems on an owner's behalf.
- It contains no business conditions valid for only one bounded context.
- Its API is stable; changes do not force multiple modules to change together.
- Its dependency direction introduces no cycles with modules using it.

Example:

```java
public final class MoneyFormatting {
    private MoneyFormatting() {}

    public static String formatVnd(long dong) {
        return "%,d ₫".formatted(dong);
    }
}
```

This is a formatting utility; it is not the place for `calculateDiscountForVipCustomer()` or `reserveStock()`. In particular, if monetary values carry business rules for scale, rounding, currency, and tax, consider a domain value object / policy owner instead of defaulting to a generic formatter.

### 2.3. Do not dump every module's aggregates into `shared`

An anti-pattern:

```text
shared/
  BaseEntity.java
  OrderEntity.java
  StockEntity.java
  PaymentEntity.java
  UniversalRepository.java
```

With this layout, any module can directly manipulate entities and repositories belonging to other owners. The architecture may show **no Java dependency cycles** in some cases because every module points to `shared`, yet invariants are scattered across callers. Never use `shared` as a "junk drawer" to silence `verify()`.

### 2.4. Classify "hard" cases using deliberate change scenarios

Test `CheckoutHelper` against three hypothetical changes:

| New requirement | Which part must change? | Finding |
| --- | --- | --- |
| Never reserve more than available stock | `reserveStock` logic/SQL and concurrency tests | Belongs to Inventory |
| Order transitions `PLACED → CANCELLED` on timeout | Order state, cancellation rules | Belongs to Ordering |
| Shipping fee varies by region | Shipping quotation or Pricing policy per ownership | Needs boundary between Pricing and Fulfillment |

If one class has to change for all three requirements, that is proof you need to **split responsibilities**, not just rename packages.

## 3. Choose boundaries by invariants, transactions, and dependency direction

A package may contain classes used by two modules; that fact alone is **not enough** to turn it into a third module. Decide based on **consistency units** and command flows.

### 3.1. Before splitting: code mixing responsibilities

```java
// common/CheckoutHelper.java — simplified anti-pattern.
@Component
public class CheckoutHelper {

    private final JdbcTemplate jdbc;

    public CheckoutHelper(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID checkout(String sku, int quantity) {
        Integer current = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
        if (current == null || current < quantity) {
            throw new IllegalStateException("Not enough stock");
        }
        jdbc.update(
            "UPDATE inventory_stock SET available = ? WHERE sku = ?",
            current - quantity, sku
        );

        UUID id = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO sales_order(order_id, sku, quantity) VALUES (?, ?, ?)",
            id, sku, quantity
        );
        return id;
    }
}
```

This is an **anti-pattern example**, not production-safe code: read–modify–write can oversell, `requestId`/idempotency is missing, and the transaction manager may not even be properly configured.

Yet it highlights a key point: splitting `CheckoutHelper` must keep **stock update authority** in Inventory, **order creation authority** in Ordering, and preserve the flow's **commit point**. Moving the helper as-is into `ordering.internal` simply legitimizes Ordering writing directly to Inventory's table.

### 3.2. Lock the behavioral contract before moving code

Example of a characterization test to protect:

```text
Given:
  SKU-TEST has committed available=5
  requestId R has no existing order/reservation

When:
  submit order SKU-TEST quantity=2

Then:
  one order and one reservation for R are committed
  remaining stock is 3
  if INSERT order fails after the reserve step:
      available remains 5
      no reservation R exists
      no OrderPlaced success event after commit
```

If this test requires **both order and inventory to roll back together**, confirm both services still share **the same datasource/transaction manager** and compatible propagation. Switching straight to `AFTER_COMMIT` events to make boundaries look "cleaner" alters the contract from atomic to eventual consistency, requiring dedicated compensation design.

### 3.3. Minimal TO-BE graph

```mermaid
flowchart LR
    HTTP["Order HTTP adapter"] --> O["ordering"]
    O -->|"reserve(command)"| R["inventory::reservations"]
    R --> I["inventory.internal"]
    O -.->|"OrderPlaced event"| E["ordering::events"]
    F["fulfillment"] -->|"Java type"| E
    I --> DB1[("inventory_stock")]
    O --> DB2[("sales_order")]
```

**Two directions to distinguish:** Ordering depends on the Java contract `inventory::reservations`; Fulfillment depends on the Java event type `ordering::events`. Runtime events flow Ordering → Fulfillment, whereas the consumer's Java dependency points back toward the event owner.

### 3.4. When is a dedicated orchestration module warranted?

Not every `workflow` belongs inside Ordering. If a process has its own lifecycle, KPIs, data/scheduling, and dedicated responsibilities—such as **subscription activation** coordinating Account, Billing, and Provisioning over multiple days—an orchestration module can be justified. Even then, it needs:

1. A clear business name and owner (not just `workflow`).
2. Explicit state machine, correlation ID, and timeout/retry/compensation policies.
3. Contracts with each owner module rather than writing their repositories.
4. Failure/interleaving and recovery tests.
5. Never assuming a distributed transaction when the system actually runs asynchronously.

For the synchronous order-placement use case in our example, **Ordering is the natural orchestration owner**; there is no need to invent a `workflow` module just because multiple calls happen.

## 4. Split ambiguous classes into clearly owned contracts while keeping commit boundaries

The solution is not a `CommonFacade` capable of mutating every table. We split `CheckoutHelper` into an **Inventory command path** and **Ordering orchestration**, letting each module guard its own invariants.

### 4.1. Target packages and public contracts

```text
com.example.shop
├── ShopApplication.java
├── inventory/
│   ├── package-info.java
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── ReserveStock.java
│   │   ├── ReservationReceipt.java
│   │   ├── InventoryReservations.java
│   │   └── InsufficientStock.java
│   └── internal/
│       └── StockReservationService.java
├── ordering/
│   ├── package-info.java
│   ├── placement/
│   │   ├── package-info.java
│   │   ├── PlaceOrder.java
│   │   └── OrderPlacement.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       └── PlaceOrderService.java
└── fulfillment/
    ├── package-info.java
    └── internal/OrderPlacedListener.java
```

Public contracts must **not** return JPA entities, `JdbcTemplate`, or repositories. Consumers should receive **business semantics** and required results, without controlling how the owner performs updates.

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
        if (sku == null || sku.isBlank() || quantity <= 0
                || requestId == null) {
            throw new IllegalArgumentException("Invalid ReserveStock");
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

public class InsufficientStock extends RuntimeException {
    public InsufficientStock(String sku) {
        super("Insufficient stock for SKU " + sku);
    }
}
```

### 4.2. Inventory enforces stock conditions directly in SQL

Minimal implementation in `inventory.internal`:

```java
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
        int affected = jdbc.update("""
            UPDATE inventory_stock
               SET available = available - ?
             WHERE sku = ? AND available >= ?
            """,
            command.quantity(), command.sku(), command.quantity()
        );
        if (affected != 1) {
            throw new InsufficientStock(command.sku());
        }

        UUID reservationId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO stock_reservation
                (reservation_id, request_id, sku, quantity)
            VALUES (?, ?, ?, ?)
            """,
            reservationId, command.requestId(),
            command.sku(), command.quantity()
        );
        return new ReservationReceipt(reservationId);
    }
}
```

This protects the update and insert **within one transaction**. PostgreSQL conditional updates handle contention on the same row via proper row locking/rechecking; proving zero overselling still requires real concurrency tests, not just reading syntax.

**Production depth not implemented in the snippet:** repeated requests can hit `UNIQUE(request_id)`. You must define an idempotency policy (returning the existing receipt or a meaningful error), handle retries in fresh transactions, and cover cancellation/release paths. None of that belongs to Ordering or `common`.

### 4.3. Ordering orchestrates without knowing Inventory's tables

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
        if (sku == null || sku.isBlank() || quantity <= 0
                || requestId == null) {
            throw new IllegalArgumentException("Invalid PlaceOrder");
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

Service:

```java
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
        var reserved = inventory.reserve(new ReserveStock(
            command.sku(), command.quantity(), command.requestId()
        ));
        UUID orderId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO sales_order
                (order_id, request_id, sku, quantity, reservation_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            orderId, command.requestId(), command.sku(),
            command.quantity(), reserved.reservationId()
        );
        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

Assuming both services are Spring beans using **the same datasource and transaction manager**, `REQUIRED` propagation (the `@Transactional` default), and tests invoke them through Spring proxies: Inventory participates in Ordering's transaction; if inserting `sales_order` fails, the stock update and reservation roll back together. If transaction managers differ or Inventory uses `REQUIRES_NEW`, this is **no longer** a semantics-preserving refactoring and must be redesigned and retested.

### 4.4. Dependency rules expose only what is necessary

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

`ordering` is allowed to use the named interface `inventory::reservations`; it is not allowed to import `inventory.internal.StockReservationService` or `StockRepository`. This restriction catches **invalid Java dependencies** after refactoring, though it does not inspect native SQL strings—that requires reviews and owner-data tests.

If Fulfillment needs to listen to `OrderPlaced`, consumer rule:

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.shop.fulfillment;
```

The runtime event flow goes from Ordering to Fulfillment, while the Java dependency from Fulfillment to the public event DTO goes in the opposite direction.

### 4.5. Distinguish a clear API endpoint from a fake façade

Anti-pattern:

```java
public interface CommonDataAccess {
    Object findEntity(String table, String id);
    void updateStock(String sku, int available);
    void executeAnySql(String statement);
}
```

This is merely multi-owner database write access hidden behind an interface. A good contract makes behavior **harder to misuse**: `reserve()` checks stock sufficiency, handles rollback, returns a meaningful receipt, and keeps SQL internal.

## 5. Keep a transitional package without making it permanent

In large applications, some classes cannot move immediately because of dozens of callers, binary contracts, reflection, or scan configurations. You can use a **transitional phase**, provided ownership boundaries remain visible.

### 5.1. Strangler strategy at the old boundary

Suppose legacy callers still invoke `common.CheckoutHelper`, while the new implementation already lives in Ordering:

```java
// common/CheckoutHelper.java — transitional adapter.
package com.example.shop.common;

import com.example.shop.ordering.placement.OrderPlacement;
import com.example.shop.ordering.placement.PlaceOrder;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Deprecated(forRemoval = true)
@Component
public class CheckoutHelper {

    private final OrderPlacement placement;

    public CheckoutHelper(OrderPlacement placement) {
        this.placement = placement;
    }

    public UUID checkout(String sku, int quantity, UUID requestId) {
        return placement.place(new PlaceOrder(
            sku, quantity, requestId
        ));
    }
}
```

The adapter only forwards to the **public API**. It does **not** update `inventory_stock` or `sales_order` directly, open a separate transaction with different semantics, or emit events a second time. `@Deprecated(forRemoval=true)` signals callers; removal timelines must be tracked via issues/CI metrics rather than relying solely on annotations.

### 5.2. Module graph issues with transitional adapters

If `common` sits directly under the application root, it can be detected as **its own application module**. In that case:

```text
common → ordering::placement
```

may be a valid Java dependency once Ordering exposes the right API, yet new code **must never depend back on `common.CheckoutHelper`**. If Ordering imports the transitional adapter, it creates a `common ↔ ordering` cycle.

Notably, `common.CheckoutHelper` uses `PlaceOrder` from `ordering::placement`; Ordering must expose that named interface accurately, and if `common` declares `allowedDependencies`, it must explicitly list `ordering::placement`. Do not assume Spring Modulith automatically treats an adapter as "outside the graph" just because it is named `legacy` or `common`.

Once `common` **has been narrowed down** to an adapter using only this contract, lock the dependency direction:

```java
// common/package-info.java — apply only after extracting other responsibilities.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::placement"
)
package com.example.shop.common;
```

If `common` still holds other classes with different dependencies, keep classifying them before applying a narrow rule; never broaden policy haphazardly just to turn tests green.

### 5.3. Do not "hide" legacy packages via custom detection to pass tests

A custom module detection strategy can help in projects with many legacy packages and organization-defined module boundaries. However, excluding `common` from the model merely so `verify()` stops warning leaves its runtime dependencies and SQL writes **completely intact**.

If using custom detection, provide extra evidence:

1. Which packages are analyzed and which are excluded?
2. Does excluded code still **write data owned by new modules**?
3. Does `ApplicationModules.of(...).verify()` still cover the architecturally dangerous dependencies?
4. Are there additional tests for exceptions and a retirement plan once old callers vanish?

**Avoid placing legacy packages into "unmanaged" by default** without an owner. That turns the transition path into a **blind spot for quality gates**.

### 5.4. Open modules are a costly exception

An open module permits references to more packages than a closed module, weakening boundary checks. If compatibility forces you to open one temporarily:

| Required information | Example |
| --- | --- |
| Why is opening needed? | Legacy callers use `inventory.internal.StockService` |
| Actual scope | Two legacy integration callers, not the whole system |
| Target API | `inventory::reservations` |
| Migration evidence | Compiler shows zero internal imports; `verify()` blocks them once closed |
| Closing criteria | Both callers migrated and integration tests pass |

Never use open modules to permanently "legalize" boundaries, and never open all allowed dependencies to mask real Java cycles.

### 5.5. When unresolved package-by-layer packages still remain

For example, `com.example.shop.service`, `repository`, and `domain` still exist under the root; Spring Modulith may detect them as technical modules. Do the following:

- Link each class to a **finding** and a target owner.
- Migrate slice by slice while keeping characterization tests.
- Never place new business classes inside old technical packages.
- Track remaining unmigrated classes/callers and dependency directions into feature modules.
- Set a deadline to delete adapters and remaining architectural violations.

During this phase, a failing baseline `ApplicationModules` test serves as **technical debt telemetry**—do not disable it indefinitely. The quality gate evolves from preventing new violations to running full-app `verify()` once ready.

## 6. Separate shared infrastructure from real business dependencies

Not every bean without an obvious home needs to be forced into a feature module. Some belong to **shared infrastructure**, provided you specify where it is configured and what side effects it is allowed.

### 6.1. Frequently confused packages

| Package/class | Should be treated as | Error when misclassified |
| --- | --- | --- |
| `config.ClockConfiguration` | Infrastructure providing Clock | Placing mutable clocks in shared domain, leaking test state |
| `integration.StripeClient` | Payment outbound adapter if Payments owns billing | Ordering calls provider directly, bypassing Payment |
| `integration.EmailSender` | Outbound port/adapter under notification owner | Features call directly and send emails before commit |
| `config.JpaConfiguration` | Persistence infrastructure | Module tests miss scanning or import random modules |
| `support.OrderValidator` | Ordering domain policy | Any module imports Order rules and mutates status |
| `support.CustomerIdParser` | Pure data parser if truly generic | Adding Customer queries turns it into a cross-module dependency |
| `integration.EventPublicationRegistry` config | Event infrastructure | Tests lack migrations/retry in full context |

Truly shared infrastructure serves modules through interfaces/bean configs **without exposing business internals**. For instance, a pure `Clock` for timestamps can be shared, whereas the rule "reservations expire after 15 minutes" belongs in Inventory, not `CommonClockService`.

### 6.2. Move outbound adapters back to the right owner

Anti-pattern:

```java
// ordering/internal/PlaceOrderService.java
stripeClient.charge(customerId, amount);
```

Here Ordering must know payment provider details and retry policies. A safer refactoring direction:

```java
// payments/collection/PaymentCollection.java
public interface PaymentCollection {
    PaymentReceipt collect(CollectPayment command);
}
```

`StripeClient` or its adapter lives in `payments.internal` or Payments-managed infrastructure. If Ordering needs synchronous execution, expose `payments::collection` and define timing, idempotency, and error contracts. If switching to async events, treat it as a **transaction semantics change** requiring end-to-end/reconciliation tests, not just swapping injection types.

### 6.3. When a module test lacks infrastructure beans

An `@ApplicationModuleTest(STANDALONE)` on Inventory may fail to find `JdbcTemplate`, mappers, or custom configuration. Check:

1. Is the bean provided by Spring Boot auto-configuration or a `@Configuration` in a legacy package?
2. Is shared infrastructure configuration properly bootstrapped, or does it actually hold another module's logic?
3. If adding test configuration, does it **faithfully reproduce the required resources/transactions**?
4. Are mocks erasing invariants or commit behavior?

**Do not** switch to `BootstrapMode.ALL_DEPENDENCIES` just to get beans. Loading more modules may turn tests green while defeating the purpose of exposing unclear boundaries. If a use case needs full integration, write an explicitly scoped integration test.

### 6.4. Bean location is not always identical to Java ownership

A Spring `@Configuration` under the root package can supply a shared `DataSource`/`TransactionManager`. That does not mean application modules should *import Java types* from a `config` module. Conversely, if `config` holds a factory creating Inventory's `StockReservationService` while secretly injecting `OrderRepository`, that is boundary-crossing wiring.

Distinguish:

- **Infrastructure resource beans:** intentionally shared (`DataSource`, `Clock`, transaction manager).
- **Business dependencies:** callers importing another module's API/types to fulfill a use case.
- **Runtime data coupling:** SQL, JPA mappings, transactions, or events linking two owners without full visibility in Java imports.

Only after classifying accurately should you move configuration packages, add named interfaces, or relocate code into modules.

## 7. Audit hidden boundaries in SQL, JPA, events, and transactions

Moving `StockReservationService` into `inventory.internal` is not enough if `ordering.internal.PlaceOrderService` still runs a native SQL query updating `inventory_stock` directly. That is **bypassed data ownership that Java dependency graphs cannot see**.

### 7.1. Find cross-writes independent of Java class names

Example:

```java
// ordering/internal/LegacyOrderCalculator.java — ANTI-PATTERN
private final JdbcTemplate jdbc;

void markReserved(String sku, int quantity) {
    jdbc.update("""
        UPDATE inventory_stock
           SET available = available - ?
         WHERE sku = ?
        """, quantity, sku);
}
```

`ApplicationModules.verify()` sees a Java dependency on `JdbcTemplate`, without necessarily knowing the string `"inventory_stock"` belongs to Inventory. If stock is insufficient, this update can drive stock negative, bypassing all policies in `InventoryReservations.reserve(...)`.

Review table:

| Access type | Read/write path | Can owner be bypassed? | Verification |
| --- | --- | --- | --- |
| JDBC/native SQL | `UPDATE inventory_stock` from Ordering | Yes | Review table names, constraints, service-level tests |
| JPQL/HQL bulk update | `UPDATE StockRow ...` | Yes; plus JPA version caveats | Ban internal entity imports; test affected rows |
| JPA association | `SalesOrderRow` holds `@ManyToOne StockRow` | Potentially | `verify()`, transaction/mapping tests |
| Report query | `SELECT JOIN sales_order, inventory_stock` | Depends on read-model policy | Define read ownership, DB permissions/tests |
| Stored procedure | `CALL release_inventory(...)` from another module | Yes | Review SQL/procedure owner and integration |
| Database trigger | Trigger on table A updates table B | Potentially | Migrations, transaction/rollback tests |
| Event consumer | Listener updates order via JDBC | Yes | Public API/message contracts, event tests |

**Do not assume every cross-module SELECT is wrong**: reporting/read models may need intentional joins. However, **cross-writes** into another owner's data must be addressed explicitly, because they bypass invariants enforced by the owner module.

### 7.2. Cut JPA entity links without breaking referential integrity

Anti-pattern after moving entities:

```java
// ordering/internal/SalesOrderRow.java
@ManyToOne(fetch = FetchType.LAZY)
private StockRow inventoryStock; // inventory.internal.persistence.StockRow
```

Ordering now depends directly on Inventory's internal entity. An alternative if contracts permit:

```java
// ordering/internal/SalesOrderRow.java
@Column(name = "sku", nullable = false)
private String sku;
```

Ordering stores SKU as a business reference ID/snapshot; to reserve stock, it calls `InventoryReservations`. **However**, do not casually drop FKs or cascades that uphold real invariants: verify whether orders must reference an existing SKU, whether SKUs can be deleted, which warehouse/tenant stock applies, and whether migrations preserve data.

When replacing a JPA association:

1. Catalog every query relying on the old association (fetch joins, lazy loading, cascades).
2. Write characterization tests for query results and transactions.
3. Choose an FK/ID/read-model design aligned with the new owner.
4. Change mappings and run migrations/validation as needed.
5. Check N+1 queries, constraints/locking, and serialization afterward.

This is a **data-impacting boundary refactoring**, not just swapping an import in an IDE.

### 7.3. Events can replace type dependencies without preserving semantics

Old `common` code contained:

```java
paymentRepository.createPendingFor(orderId);
```

Replacing it with `events.publishEvent(new OrderPlaced(orderId))` and an `AFTER_COMMIT` Fulfillment/Payments listener shifts the system from **synchronous same-transaction execution** to **potentially asynchronous post-processing**. Mandatory questions:

- If inserting the pending payment fails, has the Order already committed?
- Is there an Event Publication Registry or outbox for retries?
- Is the event published before commit, in a commit callback, or outside a transaction?
- Will duplicate consumer execution create two payment requests?
- Does the caller expect the payment request to exist immediately when the API returns?

If the legacy contract requires atomic commits with pending payments, merely emitting `OrderPlaced` and dropping rollback tests is an **uncontrolled behavioral change**. You may need to keep a synchronous Payment API, or intentionally design eventual consistency, compensation, and reconciliation.

### 7.4. Transaction ownership is not ownership of every table

A `PlaceOrderService` in Ordering can serve as the **use-case transaction boundary**, while each module still owns updates to its own tables. With one datasource and `@Transactional(REQUIRED)` services invoked via Spring bean proxies, Ordering's transaction can encompass Inventory's command, preserving atomicity.

```text
Ordering transaction BEGIN
  |
  +-- InventoryReservations.reserve(...)
  |      UPDATE inventory_stock
  |      INSERT stock_reservation
  |
  +-- Ordering saves sales_order
  |
  +-- Publish OrderPlaced inside transaction
  |
Ordering COMMIT
  |
  +-- Fulfillment AFTER_COMMIT (if listener is configured)
```

**Never assume atomicity automatically** if Inventory uses `REQUIRES_NEW`, uses a separate datasource/transaction manager, or callers bypass proxies. This requires integration tests after splitting modules; `ApplicationModules.verify()` does not verify runtime transaction semantics.

### 7.5. Every boundary choice needs matching regression tests

| Refactoring decision | Failure scenario to test |
| --- | --- |
| Move stock updates to Inventory | Two requests competing for the last unit do not oversell |
| Replace JPA entity reference with ID | Queries, order serialization, and FKs stay intact |
| Expose `InventoryReservations` | Ordering cannot import `inventory.internal.*` |
| Move work to `AFTER_COMMIT` listener | Producer rollback produces no consumer success side effects |
| Move payment gateway to Payments | Retries/idempotency never double-charge |
| Keep workflow synchronous | Order failure after reserve rolls back stock/reservation |

Never "close a boundary" without at least one verification check for the **specific risk just transferred**.

## 8. Use `ApplicationModules` to catch bad dependencies, not hide ambiguous packages

After defining owners and `@NamedInterface`, measure the actual model from packages rather than reviewing TO-BE diagrams alone.

### 8.1. Identifier and verification tests

```java
// src/test/java/com/example/shop/ModuleBoundaryTests.java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void knowsBusinessModules() {
        var modules = ApplicationModules.of(ShopApplication.class);
        var ids = new ArrayList<String>();
        modules.forEach(module ->
            ids.add(module.getIdentifier().toString())
        );

        assertThat(ids).contains(
            "ordering", "inventory", "fulfillment"
        );
    }

    @Test
    void onlyPublishedDependenciesAreUsed() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The first test proves feature modules **are recognized**; if `common`, `workflow`, or `service` still exist, they may still appear as candidate modules. **Do not pretend `ids` has only three entries** while valid or tracked transitional modules remain. Track leftover modules via technical debt reports instead of deleting assertions to hide them.

`verify()` validates rules Spring Modulith can infer from the Java/module model: cyclic dependencies and access to unexposed types in closed modules, plus declared `allowedDependencies`. It **does not automatically** trace SQL strings, broker infrastructure, transactions, or domain invariants.

### 8.2. The single most important negative test

On a test branch, intentionally add:

```java
// ordering/internal/PlaceOrderService.java — invalid import to test gate
import com.example.shop.inventory.internal.StockReservationService;
```

Or explicitly reference `inventory.internal.persistence.StockRepository` from Ordering. When Inventory is a closed module and Ordering is only allowed `inventory::reservations`, **the architecture gate must fail**. Then revert the bad code.

If the test still passes:

1. Do module roots/detection recognize Inventory and Ordering correctly?
2. Is the imported type truly inside `internal` or inside the root API / named interface?
3. Was the module accidentally marked `OPEN` or given overly broad allowed dependencies?
4. Does `verify()` **actually execute** in CI?
5. Does a non-standard source/test layout exclude that import from the analyzed Java dependencies?

This negative check verifies **the gate prevents future regressions**, not merely today's snapshot.

### 8.3. While `common` remains a temporary module

Maintain an "allowed dependency direction" table during migration:

| Caller | Target | Status |
| --- | --- | --- |
| Legacy `common.CheckoutHelper` | `ordering::placement` | Temporarily permitted; adapter must be removed |
| `ordering` | `inventory::reservations` | Long-term valid |
| `fulfillment` | `ordering::events` | Long-term valid |
| `ordering` | `common.CheckoutHelper` | **No**, introduces reverse dependency / cycle |
| `ordering` | `inventory.internal.*` | **No**, violates boundary |
| `payments` | `ordering.internal.SalesOrderRepository` | **No**, cross-module business write |

`allowedDependencies` is an **intentional constraint**, not a warning silencer. If `common` still contains SQL cross-writes even after type dependencies move cleanly, keep dedicated tests/reviews so data write authority is not overlooked.

### 8.4. Never equate a passing architecture test with a working module

A green `ApplicationModules.verify()` can happen while:

- Inventory lacks a `JdbcTemplate` bean due to misconfiguration.
- JPA repositories are no longer scanned after moving packages.
- Flyway migrations for module tables have not run on the test datasource.
- Event consumers lie outside bootstrap scope.
- Orchestration changed transaction propagation, causing partial commits.

Therefore, immediately follow `verify()` with `@ApplicationModuleTest` at **explicitly chosen scopes**, and then integration tests for cross-module flows.

## 9. Two module tests and one integration test proving the new boundaries

Use **real PostgreSQL** for our example's JDBC + transaction path. Minimal migration schema:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_available_nonnegative CHECK (available >= 0)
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

This is teaching DDL and should be applied via production-like test migrations rather than letting `ddl-auto=create-drop` mask missing indexes or constraints. Tests use unique request IDs and databases/containers not shared with other jobs.

### 9.1. Inventory `STANDALONE`: API protects its own data

```java
// src/test/java/com/example/shop/inventory/InventoryBoundaryTests.java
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
class InventoryBoundaryTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reservesThroughOwnerContract() {
        String sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, 5)",
            sku
        );

        var receipt = inventory.reserve(
            new ReserveStock(sku, 2, requestId)
        );

        Integer available = jdbc.queryForObject("""
            SELECT available FROM inventory_stock WHERE sku = ?
            """, Integer.class, sku);
        Integer reservations = jdbc.queryForObject("""
            SELECT count(*) FROM stock_reservation
            WHERE reservation_id = ? AND request_id = ?
            """, Integer.class, receipt.reservationId(), requestId);

        assertThat(available).isEqualTo(3);
        assertThat(reservations).isEqualTo(1);

        // Single scenario on the class's dedicated container;
        // container is discarded after the class rather than wiping shared tables.
    }
}
```

Conditions for meaningful results:

- Inventory is detected in the right package, and `InventoryReservations` has an Inventory-owned Spring bean implementation.
- No `@Transactional` on the test; the service commits on its own and JDBC reads committed state.
- Migrations have run, and the transaction manager is wired to the right datasource.
- The test container is **truly dedicated** to the class, without global container reuse or sharing datasources across classes.
- `@DirtiesContext` manages Spring's context cache; it **does not** delete data itself—the container lifecycle discards the DB.
- PostgreSQL image/version matches production dependencies; `@ServiceConnection` requires compatible Spring Boot/Testcontainers integration.

If `STANDALONE` lacks Ordering/Payments beans to run `reserve`, that signals **misclassified dependencies or cross-module infrastructure wiring**, not a reason to immediately broaden the mode.

### 9.2. Ordering `DIRECT_DEPENDENCIES`: uses only Inventory's API

```java
// src/test/java/com/example/shop/ordering/OrderingBoundaryTests.java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.placement.OrderPlacement;
import com.example.shop.ordering.placement.PlaceOrder;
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

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderingBoundaryTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderPlacement ordering;
    @Autowired JdbcTemplate jdbc;

    @Test
    void placingOrderUsesInventoryWithoutDirectRepositoryAccess() {
        String sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO inventory_stock(sku, available)
            VALUES (?, 5)
            """, sku);

        UUID orderId = ordering.place(
            new PlaceOrder(sku, 2, requestId)
        );

        Integer stock = jdbc.queryForObject("""
            SELECT available FROM inventory_stock WHERE sku = ?
            """, Integer.class, sku);
        Integer orders = jdbc.queryForObject("""
            SELECT count(*) FROM sales_order
            WHERE order_id = ? AND request_id = ?
            """, Integer.class, orderId, requestId);
        Integer reservations = jdbc.queryForObject("""
            SELECT count(*) FROM stock_reservation
            WHERE request_id = ?
            """, Integer.class, requestId);

        assertThat(stock).isEqualTo(3);
        assertThat(orders).isEqualTo(1);
        assertThat(reservations).isEqualTo(1);
    }
}
```

`DIRECT_DEPENDENCIES` bootstraps Ordering and its direct Java dependencies per the module model—here, Inventory. It **does not mean** Fulfillment (listening at runtime to Ordering events) is loaded. This test proves **synchronous contracts and database state**; Fulfillment consumers need a properly scoped integration test.

### 9.3. Integration tests preserving transaction rollback and event semantics

What two positive tests alone cannot prove:

**Rollback when order fails after reserve:**

```text
Given: stock.available = 5, requestId R does not exist
When:
  Inventory updates stock and inserts reservation
  INSERT sales_order intentionally fails
Then, after transaction rollback:
  stock.available = 5
  reservation R does not exist
  order R does not exist
  no post-commit consumer success side effect occurs
```

When injecting faults, **place the failure after the Inventory call**; a validation error thrown before `reserve` does not test cross-module atomicity. Test through the Spring proxy and inspect the database in a new transaction after failure; note that intentionally causing a SQL error in PostgreSQL aborts the current transaction until rollback.

**Fulfillment event after commit:**

An illustrative consumer using PostgreSQL and public `OrderPlaced`:

```sql
CREATE TABLE picking_task (
    task_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE REFERENCES sales_order(order_id)
);
```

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
            INSERT INTO picking_task(task_id, order_id)
            VALUES (?, ?)
            ON CONFLICT (order_id) DO NOTHING
            """, UUID.randomUUID(), event.orderId());
    }
}
```

`@ApplicationModuleListener` requires compatible event infrastructure and dependencies; `ON CONFLICT` provides one layer of idempotency by `orderId`, not an exactly-once delivery guarantee.

```java
// Excerpt inside a full-context @SpringBootTest, with no
// @Transactional on the test method.
UUID orderId = ordering.place(
    new PlaceOrder(sku, 2, requestId)
);

await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer tasks = jdbc.queryForObject("""
            SELECT count(*) FROM picking_task WHERE order_id = ?
            """, Integer.class, orderId);
        assertThat(tasks).isEqualTo(1);
    });
```

This snippet requires the real Fulfillment listener, `picking_task` table migration, Awaitility in test scope, and `import static org.awaitility.Awaitility.await`. Because `@ApplicationModuleListener` can execute asynchronously in a separate transaction, **never** treat a `PublishedEvents` assertion alone as proof the consumer completed.

If the Event Publication Registry is enabled, also test incomplete publications, retries/resubmission, and idempotency by `orderId`. Seeing a side effect appear does not guarantee all publication/retry state is quiescent; cleanup on shared databases must obey the real completion contract or use disposable containers.

## 10. Lock boundaries PR by PR, with failure detection

For a `common` package carrying mixed responsibilities, never submit a single PR renaming 200 classes and only verify compilation. A sound plan ensures **every step has a rollback point and concrete evidence**.

### 10.1. Execution roadmap

| PR/step | Code change | Evidence before merging |
| --- | --- | --- |
| **0 — Lock behavior** | Do not move packages yet; add Checkout characterization tests | Place order/out-of-stock/rollback match legacy contract |
| **1 — Split responsibilities** | Extract pure formatting from `CheckoutHelper`; classify Pricing/Inventory/Ordering | Unit tests for policies/formatters and ownership ledger |
| **2 — Inventory contract** | Expose `inventory::reservations`, move reserve SQL to Inventory | Owner module test; concurrency/invariant checks prevent oversell |
| **3 — Ordering orchestration** | `PlaceOrderService` calls Inventory API only, writes its own order | `DIRECT_DEPENDENCIES` + rollback test preserves atomicity |
| **4 — Legacy adapter** | Turn `common.CheckoutHelper` into a delegate to Ordering API | Old callers get identical output; zero new cross-writes |
| **5 — Migrate callers** | Move clients one by one to `ordering::placement`; eliminate reverse dependencies | Graph has no `ordering → common`; architecture tests pass |
| **6 — Event/adapter owners** | Move `OrderEventPublisher`/Payment adapters to rightful owners | Event phase/consumer retry/idempotency tests |
| **7 — Close transition zone** | Delete `common` classes with zero callers, review module detection config | `ApplicationModules.verify()` runs in CI; internal import mutation fails |

This is a **suggested sequence**, not a mandate that every app open seven PRs. For under-tested systems, step 0 is crucial; with strict release pipelines, steps can be sliced even smaller.

### 10.2. Measure the right progress, not just package counts

Track:

| Metric/evidence | Before refactoring | Criteria after slice |
| --- | --- | --- |
| `inventory_stock` write paths outside Inventory | Multiple SQL callers | Zero ownership-violating cross-writes |
| Callers of `common.CheckoutHelper` | Dependent legacy modules | Decreasing per plan, eventually 0 |
| Ordering dependencies on `inventory.internal` | Present | None |
| Ordering dependencies on `inventory::reservations` | None yet | Present and valid |
| Cycle `common ↔ ordering` | Present or latent | Never created |
| Invariants tested at owner | Few | Required success/failure/concurrency tests |
| Order placement transaction behavior | Recorded by baseline tests | Unchanged except approved changes |
| Module detection results | Ambiguous technical packages | Clean feature modules plus tracked leftover adapters |

**Counting moved classes** looks nice on status reports, yet fails to prove nobody still calls `CommonDataAccess.executeAnySql(...)`.

### 10.3. Triage initial errors after moving code

| Observed failure | First diagnostic check | Do not do |
| --- | --- | --- |
| Inventory standalone missing repository/bean | Entity/repository scan or config still in old package | Immediately enable `ALL_DEPENDENCIES` |
| `verify()` reports `common → ordering → common` | Legacy adapter reverse-imported by new module | Open both modules |
| Module test passes yet integration rollback fails | Transaction manager/propagation changed | Delete the rollback test |
| Native SQL cross-write goes undetected | Dependency exists only inside SQL string | Assume `verify()` protects tables |
| Event consumer does not run | Listener outside bootstrap scope or producer uncommitted | Add arbitrary `Thread.sleep` |
| Same code produces different JPA queries | Association/fetch/schema mapping changed | Assert only inside persistence context |
| Payment retry creates duplicate records | Idempotency contract broken | Retry indefinitely until test passes |
| Parallel CI tests flake | Shared fixtures/DB or active background event workers | Add `@TestMethodOrder` to mask state |

A failing test after refactoring is **diagnostic data**, not an automatic signal to load more modules. Ask "which owner owns this bean?", "who opens the transaction?", and "whose table does this SQL touch?" before changing test setup.

### 10.4. Risk-based CI quality gates

```text
Pull request
  |
  +-- Compile + characterization unit/API
  |      -> No unintended user-contract changes
  |
  +-- Package/model verification
  |      -> ApplicationModules.of(ShopApplication.class)
  |      -> package roots and named interfaces valid
  |      -> verify() blocks cycles/internal access
  |
  +-- Inventory owner module test
  |      -> STANDALONE; constraints and reserve command
  |
  +-- Ordering dependency module test
  |      -> DIRECT_DEPENDENCIES; order + stock consistency
  |
  +-- PostgreSQL integration
  |      -> Rollback after reserve, races, migrations
  |      -> AFTER_COMMIT events, consumer idempotency/retries
  |
  +-- Parallel/repeatability gate
         -> Per-scenario fixtures, clear DB/container lifecycles
         -> Independent of prior test execution
```

**Gates must actually execute.** Classes ending in `IT` may require Maven Failsafe or a dedicated Gradle integration-test task. If a PostgreSQL container runtime is unavailable for DB-test jobs, fail loudly rather than skipping or swapping in H2 and pretending locking and SQL dialect behave identically.

### 10.5. Two strongest checks for a newly locked boundary

**Negative architecture mutation:** Temporarily reference `inventory.internal.StockReservationService` from Ordering on a throwaway branch; `verify()` must turn red. If it stays green, check policy, detection, or module visibility.

**Negative behavior mutation:** Temporarily change SQL `WHERE available >= ?` to an unconditional update locally in test; contention/insufficient-stock tests must catch the violated invariant. Then revert—never commit this to production.

These two checks answer distinct questions: **"can code bypass the boundary?"** and **"if the implementation breaks, will tests catch it?"**.

## 11. Practice exercise and checklist for resolving ambiguous packages

### 11.1. Ticketing scenario with `helpers`, `common`, and `integration`

A ticketing application has this layout:

```text
com.example.tickets
├── TicketsApplication.java
├── booking/
│   └── internal/BookingService.java
├── seating/
│   └── internal/SeatRepository.java
├── payments/
│   └── internal/PaymentRepository.java
├── helpers/
│   ├── SeatBookingHelper.java
│   ├── MoneyFormatHelper.java
│   └── BookingStatusHelper.java
├── common/
│   ├── CommonRepository.java
│   └── ReservationEvents.java
├── integration/
│   ├── PaymentProviderClient.java
│   └── BookingEventRelay.java
└── workflow/
    └── CompleteBookingFlow.java
```

Characteristics of legacy code:

```text
SeatBookingHelper:
  SELECT seat
  UPDATE seat HOLD
  INSERT booking
  publish BookingPlaced

BookingStatusHelper:
  UPDATE booking.status
  SELECT payment.status

MoneyFormatHelper:
  formatVnd(long amount), no IO

CommonRepository:
  executeSql(String), findOrder(UUID), savePayment(...)

CompleteBookingFlow:
  @Transactional, calls SeatBookingHelper + PaymentProviderClient

BookingEventRelay:
  reads BookingRepository, dispatches event to Payment listener
```

The team wants closed modules `booking`, `seatallocation`, and `payments`. **Mandatory requirements:** no two ACTIVE holds on the same seat/showtime; if creating a Booking fails in the current transaction, the hold rolls back; duplicate payment callbacks never create two charges.

### 11.2. Verifiable practice tasks

1. **Classify every class** in `helpers/common/integration/workflow` by owner or shared/infrastructure role; split `SeatBookingHelper` into at least two responsibilities.
2. Explain why `MoneyFormatHelper` can be a utility, while `BookingStatusHelper` cannot simply be treated as a shared kernel when it mutates Booking status.
3. Define package `seatallocation.holds` and an interface `SeatHolds.hold(PlaceHold)` exposing only the business command; entities/repositories must stay in `seatallocation.internal`.
4. Define `booking.placement.Bookings` or an equivalent contract; Booking orchestrates and writes its own data via SeatAllocation's API.
5. Assign `PaymentProviderClient` to Payments, keeping `CompleteBookingFlow` from calling provider SDKs directly when Payments owns payment policy.
6. Decide whether `CompleteBookingFlow` belongs in Booking or a stateful process module; justify **by transaction/owner**, not class name.
7. Write a `@Deprecated` bridge for legacy callers of `SeatBookingHelper` that delegates solely to public APIs and has a deletion plan.
8. Declare `@NamedInterface("holds")` and proper-direction `allowedDependencies` for Booking; expose `booking::events` if Payments/Fulfillment needs events.
9. Use `ApplicationModules.of(TicketsApplication.class).verify()` to recognize modules and detect invalid dependencies.
10. Write an `@ApplicationModuleTest(STANDALONE)` for SeatAllocation covering one valid seat hold and one duplicate hold rejection.
11. Write an `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` for Booking; verify hold rollback when saving Booking fails after the hold step.
12. Create an integration test for payment events/callbacks with PostgreSQL, commits, and retries by correlation ID; avoid whole-table row counts.
13. Test adding an import of `seatallocation.internal.SeatRepository` from Booking on a temporary branch: the architecture quality gate must fail.
14. Test dropping the `UNIQUE` index / locking condition **strictly on a throwaway test DB**: concurrency tests must fail if two holds are created.

### 11.3. Reference guidance

| Legacy code | Reasonable owner/target | Contract or test to add |
| --- | --- | --- |
| `SeatBookingHelper` seat write | `seatallocation.internal` | `seatallocation::holds`, unique/locking tests |
| `SeatBookingHelper` booking write | `booking.internal` | Booking transaction/rollback tests |
| `BookingStatusHelper` | `booking.internal` or narrow status API | Booking status transition tests |
| `MoneyFormatHelper` | Pure utility, if truly non-domain-specific | DB-free unit tests |
| `CommonRepository` | Split per-owner repositories, delete arbitrary SQL API | Review cross-write SQL |
| `PaymentProviderClient` | `payments.internal` | Payment idempotency/timeout tests |
| `CompleteBookingFlow` | Booking orchestration or dedicated-owner process module | Document transaction semantics & characterization |
| `BookingEventRelay` | Owner-aligned event production/adapter | `AFTER_COMMIT`, retry, and consumer tests |

There is no need to turn every utility into its own named module. The best outcome is **fewer ambiguous permissions**, not maximizing module count.

### 11.4. Acceptance matrix

| ID | Check | Passing criteria |
| --- | --- | --- |
| B1 | Package ownership | Every class in `helpers/common` has an owner or explicit shared policy |
| B2 | API boundary | Booking uses only `seatallocation::holds`, zero internal imports |
| B3 | Data owner | Zero `UPDATE seat_hold` queries from Booking outside test infrastructure |
| B4 | Transaction | Post-hold failure rolls back Booking and SeatAllocation per contract |
| B5 | Seat invariant | Two concurrent requests for one seat never create two ACTIVE holds |
| B6 | Payment | Duplicate callback produces no duplicate payment side effects |
| B7 | Event | Rollback is never observed as a successful `BookingPlaced` |
| B8 | Detection | `ApplicationModules` recognizes the new business modules |
| B9 | Architecture | `verify()` blocks internal imports and disallowed cycles |
| B10 | Migration | Old adapters lose callers and carry removal deadlines |
| B11 | CI | Module tests and integration tests actually run, never skipped |

### 11.5. Checklist before declaring a package no longer ambiguous

- [ ] Know **which class owns each invariant**, not just which class is imported.
- [ ] Know the owner of every table/aggregate the package reads or writes.
- [ ] Know which module publishes each event type and which module hosts each listener.
- [ ] Know the transaction manager, propagation, and commit boundary of each use case.
- [ ] `common/shared` packages contain no cross-owner SQL writes, repositories, or domain orchestration.
- [ ] Pure utilities have minimal dependencies, make no IO calls, and hold no hidden business state.
- [ ] Multi-responsibility classes are split by **authority to change and data**, not moved monolithically.
- [ ] Helpers with legacy callers are bridged via narrow APIs without exposing `internal` or CRUD entities.
- [ ] Transitional adapters create no reverse dependencies from new modules back into `common`.
- [ ] Old adapters have an owner and removal deadline rather than becoming permanent exceptions.
- [ ] Named interfaces and `allowedDependencies` align properly with **Java type dependency** directions.
- [ ] Open modules or custom detection are not used merely to hide existing violations.
- [ ] `ApplicationModules.of(...).verify()` executes and module identifiers match the topology.
- [ ] Negative architecture tests/mutations expose policy-violating internal imports.
- [ ] Cross-module SQL strings, stored procedures, and JPA mappings are reviewed separately.
- [ ] `@ApplicationModuleTest(STANDALONE)` tests the owner without needing boundary-violating beans.
- [ ] `DIRECT_DEPENDENCIES` loads only intentional dependencies required by the use case.
- [ ] Characterization tests protect existing behavior and transactions before moving code.
- [ ] PostgreSQL integration tests verify rollback/concurrency/commit/events against persisted data.
- [ ] Event consumers are tested against completion contracts rather than inferred from publication alone.
- [ ] CI tests do not rely on execution order, shared fixtures, or stopped containers.
- [ ] Each slice is evaluated by eliminated dependencies and preserved invariants, not just renamed packages.

**Conclusion:** For **packages without clear boundaries**, the trustworthy approach is not renaming `common` to `shared` or opening every dependency to turn `verify()` green. Assign responsibilities by **invariants, data, and reasons to change**, separate command paths to owner modules, keep time-boxed transitional adapters, and use `ApplicationModules` to verify allowed Java dependencies. Combining `@ApplicationModuleTest`, characterization tests, PostgreSQL/event integration tests, and CI quality gates proves the new boundaries **both block unauthorized access and preserve critical business behavior** while refactoring existing code.
