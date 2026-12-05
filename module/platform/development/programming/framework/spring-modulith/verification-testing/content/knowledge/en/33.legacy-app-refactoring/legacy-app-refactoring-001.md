# Inspecting Packages and Dependencies Before Adding Module Tests

A Spring Boot project that has existed for several years may be running stably with `controller`, `service`, `repository`, and `domain` packages. When adding `@ApplicationModuleTest` to `OrderServiceTests`, developers expect only the Ordering business logic to start up, yet Spring Modulith detects `service`, `repository`, and `domain` as modules at a package level that differs from what was intended. In another project, `ordering` looks like an independent module, yet `PlaceOrderService` still injects `inventory.internal.StockRepository`, uses native SQL to update a Billing table, and reads a shared static cache.

**You need to inspect packages and dependencies before adding module tests** because tests are bootstrapped according to the **module boundaries that Spring Modulith actually detects**, not according to the desired diagram in documentation. If the boundaries are wrong, tests may fail to find beans; if there are hidden dependencies, tests may pass when over-mocked yet fail in integration. Moving packages immediately without a behavior map also increases regression risk.

This lesson belongs to the **Refactoring an existing app** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** learning path: verifying application boundaries with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. The focus here is **how to inspect and gather enough evidence to decide which module tests are worth writing first**, without repeating the introductory coverage of annotations.

> **Outputs of a good inspection:** (1) a package and application root map; (2) a dependency graph classifying direct/hidden edges; (3) a list of boundary violations and dependency cycles; (4) an ownership map of tables, events, and transactions; (5) a plan for characterization tests and module tests by readiness level, along with verification criteria.

## 1. Lock the inspection scope and baseline before touching code

Do not start with bulk package renaming. Record the **verifiable current state** before using the IDE's refactoring tools.

| Item to lock | Inspection question | Evidence to keep |
| --- | --- | --- |
| **Application root** | Which package contains the `@SpringBootApplication` class? Are there multiple application contexts? | Application FQCN, base package, scan configuration |
| **Package topology** | Do packages directly under root represent features or technical layers? | Current directory/package tree |
| **Business entry points** | Which HTTP endpoints, scheduled jobs, or message listeners trigger use cases? | Entrypoint class/method and functionality |
| **Java dependencies** | Which modules import/inject/instantiate types from other modules? | Caller → callee table with file locations |
| **Runtime dependencies** | Which native SQL queries, JPA mappings, events, transactions, or topics/queues create coupling outside Java imports? | Table/topic/event map and owners |
| **Baseline behavior** | Which flows must not change during refactoring? | Existing tests, input/output, data, side effects |
| **Risk points** | Cycles, leaked repositories, shared mutable state, timing-sensitive listeners? | Prioritized risk list |

### 1.1. Pick a single business "slice" to inspect

Suppose an e-commerce product has three flows:

1. **Place order:** receive an order, check stock, reserve inventory, create the order.
2. **Capture payment:** handle the payment outcome, transition order status.
3. **Prepare shipment:** react to order/stock events and create warehouse tasks.

You do not need to map all 500 packages before writing any test. Pick one meaningful flow, trace **from the entry point through all direct dependencies**, and note out-of-scope dependencies to handle later. The goal is **sufficient evidence to isolate one module**, not changing the entire architecture in one pull request.

### 1.2. Distinguish actual data from architectural intent

In the inspection table, keep two separate columns:

- **AS-IS:** `ordering.application.PlaceOrderService` injects `inventory.internal.StockRepository`.
- **TO-BE:** Ordering calls `InventoryReservations` in the API package exposed by Inventory.

Do not delete the AS-IS row just because everyone agreed to fix it. An honest baseline helps identify **which changes eliminated dangerous dependencies** and which ones merely renamed packages.

### 1.3. A short but actionable inspection report

```text
Flow: Place order
Entrypoint: web.OrderController.place(...)
Candidate owner: ordering
Call path:
  OrderController
    -> PlaceOrderService
    -> InventoryStockRepository (cross-module)
    -> PaymentGatewayClient (cross-module)
Writes:
  sales_order, inventory_stock
Events:
  OrderPlaced
Risks:
  direct repository access; cross-module transaction;
  unknown ownership of PaymentGatewayClient
Next evidence:
  DB-integration characterization test + dependency check
```

This output still describes **a single use case**, but it pinpoints the questions that need answers **before** expecting `@ApplicationModuleTest(STANDALONE)` to run.

## 2. Inspect the package tree using the actual module detection rules

Spring Modulith typically detects **packages directly underneath the root application package** as application modules under the default detection strategy. Therefore, the following two layouts have very different meanings.

### 2.1. AS-IS: package-by-layer of a legacy system

```text
com.example.shop
├── ShopApplication.java        // @SpringBootApplication
├── web/
│   ├── OrderController.java
│   └── PaymentCallbackController.java
├── service/
│   ├── PlaceOrderService.java
│   ├── InventoryService.java
│   └── PaymentService.java
├── repository/
│   ├── SalesOrderRepository.java
│   ├── StockRepository.java
│   └── PaymentRepository.java
├── domain/
│   ├── SalesOrder.java
│   ├── StockReservation.java
│   └── Payment.java
└── config/
    └── JpaConfiguration.java
```

Without custom module detection, direct sub-packages like `web`, `service`, `repository`, `domain`, and `config` can be treated as module candidates. However, those are **technical boundaries**, not the "Ordering–Inventory–Payment" responsibility boundaries we want to test.

**Consequence for tests:** Placing `@ApplicationModuleTest` under `com.example.shop.service` can cause the test to bootstrap `PlaceOrderService`, `InventoryService`, and `PaymentService` together as a single technical module, while repositories and domain entities live in other modules. That bootstrap setup does not reflect business ownership.

### 2.2. TO-BE: packages organized by business capability

```text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── placement/
│   │   ├── package-info.java
│   │   └── OrderPlacement.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── PlaceOrderService.java
│       ├── SalesOrder.java
│       └── SalesOrderRepository.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   └── InventoryReservations.java
│   └── internal/
│       ├── StockReservationService.java
│       ├── StockReservation.java
│       └── StockRepository.java
├── payments/
│   ├── collection/
│   │   ├── package-info.java
│   │   └── PaymentCollection.java
│   └── internal/
│       └── PaymentService.java
└── fulfillment/
    └── internal/
        └── OrderPlacedListener.java
```

In this layout, the module candidates are `ordering`, `inventory`, `payments`, and `fulfillment`. The public API packages hold contracts that consumers are allowed to know about; entities and repositories belong in `internal`.

This is only a **target proposal**, not advice to move every file immediately. You must first inspect which state `PlaceOrderService` truly owns, which contracts can be exposed, and which dependencies should become events or APIs before applying changes.

### 2.3. Do not overlook the root and scan configurations

Cases to document explicitly:

- `@SpringBootApplication` is not located in a common parent package of the features.
- `@ComponentScan`/`@EntityScan`/`@EnableJpaRepositories` specify custom packages.
- There are multiple Spring Boot applications in the same repository or multiple application contexts.
- A custom module detection strategy or non-default package detection configuration is used.
- A `shared`, `common`, `config`, or `infrastructure` package at the root contains beans exposed to the whole system.

Do not assume every `shared` package is **automatically exempt** from module checks. If that package sits where Spring Modulith detects modules, it can become a module and attract dependencies from many other modules. Clarify whether code there is a shared kernel, configuration, or pure Java utilities; **never** place shared business logic in `shared` just to evade dependency violations.

### 2.4. An unbreakable rule for placing tests

When using `@ApplicationModuleTest`, **the package of the test class** determines which module is being tested. After refactoring, Ordering tests should live under `com.example.shop.ordering`:

```text
src/test/java/com/example/shop/ordering/
    OrderingModuleTests.java
```

Do not place `OrderingModuleTests` under `com.example.shop.test` or `com.example.shop.service` and assume the class name alone selects the Ordering module. If a test is not placed in the package matching the module, bootstrapping may not resolve the expected module.

## 3. Build a direct dependency ledger: who uses whom and why?

On the first pass, record **dependencies visible in source code**: imports, field/constructor types, method parameters, `new` expressions, injections, repositories, event types, and interfaces. Trace from **entrypoints** so you do not get lost in massive import lists.

### 3.1. A legacy snippet to analyze

```java
package com.example.shop.service;

import com.example.shop.domain.SalesOrder;
import com.example.shop.repository.SalesOrderRepository;
import com.example.shop.repository.StockRepository;
import com.example.shop.repository.PaymentRepository;

@Service
public class PlaceOrderService {

    private final SalesOrderRepository orders;
    private final StockRepository stock;
    private final PaymentRepository payments;

    public PlaceOrderService(
        SalesOrderRepository orders,
        StockRepository stock,
        PaymentRepository payments
    ) {
        this.orders = orders;
        this.stock = stock;
        this.payments = payments;
    }

    @Transactional
    public UUID place(String sku, int quantity, UUID customerId) {
        // Simplified: incomplete validation/locking/idempotency.
        stock.decrement(sku, quantity);
        var order = orders.save(new SalesOrder(
            UUID.randomUUID(), customerId, sku, quantity
        ));
        payments.createPendingFor(order.getId());
        return order.getId();
    }
}
```

This is **inspection-oriented Java pseudocode**, not a complete production implementation. What matters is not the repository syntax, but the fact that `PlaceOrderService` holds **direct write control over three aggregates belonging to three candidate owners**.

### 3.2. Dependency ledger with a mandatory purpose column

| Caller | Callee/target | Purpose | Dependency type | Initial assessment |
| --- | --- | --- | --- | --- |
| `PlaceOrderService` | `SalesOrderRepository` | Save order | Internal to Ordering | Keep in owner module |
| `PlaceOrderService` | `StockRepository` | Decrement stock | Cross-module Inventory repository | **Expected violation**, needs reservation API |
| `PlaceOrderService` | `PaymentRepository` | Create pending payment | Cross-module Payments repository | **Expected violation**, needs contract/event |
| `OrderController` | `PlaceOrderService` | Translate HTTP request to use case | Adapter → application service | Usually belongs in Ordering |
| `PaymentCallbackController` | `PaymentService` | Receive payment gateway callback | Adapter → payment owner | Verify same module |
| `FulfillmentListener` | `OrderPlaced` | Listen to event | Event contract | Valid only if event is exposed |

**Why add a "purpose" column?** Two dependencies pointing to Inventory do not necessarily have the same fix. One consumer may need to **query stock availability**; another caller may need to **execute a reservation command**. They may call for two distinct contracts rather than one giant façade mirroring every repository method.

### 3.3. Search tools assist, never replace interpretation

In your project repository (these are example commands for learners, **not steps to run to author this lesson**), you can start with:

```bash
# Find injections, type dependencies, and events/listeners.
rg -n '(@Autowired|private final|@EventListener|@ApplicationModuleListener)' src/main/java

# Find cross-feature persistence access paths.
rg -n '(Repository|EntityManager|JdbcTemplate|@Query|@ManyToOne)' src/main/java

# Find transaction boundaries and integrations.
rg -n '(@Transactional|@Async|KafkaListener|RabbitListener|RestClient|WebClient)' src/main/java
```

Grep results only point out **places worth reading**; they cannot infer module ownership by themselves. A static import of `java.time.Clock` or a plain DTO does not carry the same risk as injecting another module's repository.

### 3.4. Record dependency edges with accurate direction

If `ordering.PlaceOrderService` imports `inventory.reservations.InventoryReservations`, the Java dependency direction is:

```text
ordering ──(Java type dependency)──> inventory::reservations
```

If Inventory publishes `StockReserved` and Fulfillment listens using that type, the type dependency direction can be:

```text
fulfillment ──(Java type dependency)──> inventory::events
```

The **runtime event** flow is Inventory → Fulfillment, whereas the listener's **Java dependency** direction on the event type is Fulfillment → Inventory. Drawing both accurately prevents misunderstanding `allowedDependencies` and choosing the wrong module test bootstrap mode.

## 4. Read the dependency graph to find cycles and areas to split

After building the ledger, group edges by candidate owner and draw a graph. Consider a legacy system example:

```mermaid
flowchart LR
    O["ordering"] -->|"StockRepository"| I["inventory"]
    O -->|"PaymentRepository"| P["payments"]
    P -->|"SalesOrderRepository"| O
    F["fulfillment"] -->|"OrderPlaced event type"| O
    I -->|"Order status query"| O
```

The graph reveals **two cycles** worth investigating: `ordering → payments → ordering` and `ordering → inventory → ordering`. Renaming `PaymentService` to `PaymentFacade` does not break the cycle if the implementation still imports `SalesOrderRepository` from Ordering.

### 4.1. Do not fix it by letting every module depend on every other module

Anti-pattern:

```java
@ApplicationModule(
    allowedDependencies = {
        "inventory", "payments", "fulfillment", "ordering"
    }
)
package com.example.shop.ordering;
```

Opening up all dependencies undermines the value of the quality gate and **does not** resolve a cyclic architecture. `allowedDependencies` must reflect **intentional permissions** after inspecting contract types, not a list written to silence `verify()`.

### 4.2. Choose a cycle-breaking path with business justification

Suppose the Payments → Ordering cycle exists only because Payment wants to update order status after receiving a callback. Options to compare:

- Payment publishes `PaymentCaptured`/`PaymentFailed`; Ordering listens and updates the order itself.
- Ordering exposes a narrow `OrderPaymentStatus` API if Payment has an accepted synchronous ownership need.
- An explicit application orchestration in a coordinating module, instead of two modules writing to each other's repositories.

There is no single best option for every system. If payment and order placement must currently run in **one physical transaction**, replacing it with an asynchronous event changes semantics and requires reconciliation/saga/idempotency. Before breaking a cycle, protect existing behavior with characterization tests.

### 4.3. Classify edges to prioritize

| Edge group | Example | Inspection priority | What must be proven |
| --- | --- | --- | --- |
| **Cross-repository/aggregate** | Ordering uses `StockRepository` | Very high | Owner of invariant, transaction, write path |
| **Type dependency cycle** | Payments calls Ordering and vice versa | Very high | How to break the cycle without changing behavior |
| **Events and consumers** | Fulfillment listens to `OrderPlaced` | High | Contract, commit phase, retry |
| **Query/read-only API** | Ordering checks availability | Medium–high | Contract, data consistency |
| **Pure utilities** | Converters, parsers without business state | Lower | Lives in the right common/shared package |
| **Infrastructure config/persistence** | Database client beans | Medium | Test scope, lifecycle, no leak into public API |

Record violation counts and types per **feature pair**, instead of keeping a single number like "38 dependency errors." A raw count does not tell you whether to write module tests for `ordering`, `inventory`, or `payments` first.

## 5. Find hidden dependencies: SQL, JPA, bean configuration, events, and transactions

`ApplicationModules.verify()` validates dependencies derivable from Java/module structure, but **cannot replace the investigator's understanding of all runtime links**. A legacy application often contains dependencies with much greater impact than an import statement.

### 5.1. Native SQL writing to another module's tables

For example, Ordering does not inject `InventoryStockRepository` but operates directly:

```java
package com.example.shop.ordering.internal;

@Service
class PlaceOrderService {

    private final JdbcTemplate jdbc;

    // ...
    void reserveLegacy(String sku, int quantity) {
        jdbc.update("""
            UPDATE inventory_stock
               SET available = available - ?
             WHERE sku = ?
            """, quantity, sku);
    }
}
```

In the Java dependency graph, this class depends only on `JdbcTemplate`. Yet it **writes to a table owned by Inventory**, bypassing invariants and reservation logic that may live in Inventory.

**Evidence to record:** source package containing the SQL, tables read/written, table owner team, transaction manager, idempotency/concurrency locks, and feasibility of replacing with a module API. A single `ApplicationModules.verify()` test **does not replace** concurrency/DB constraint tests and reviews of such SQL strings.

### 5.2. Cross-boundary JPA relationships

```java
// Suppose domain.OrderEntity belongs to Ordering.
@ManyToOne(fetch = FetchType.LAZY)
private PaymentEntity payment;
```

If `PaymentEntity` is moved into `payments.internal`, Ordering now has a type-level dependency on an internal entity. Questions to answer:

- Is this relationship truly a **same-aggregate** invariant or just an ID reference between bounded contexts?
- Is a joint transaction needed or only a status read model?
- When `PaymentEntity`'s schema changes, how many Ordering queries are affected?
- If the mapping is split, should the DB foreign key stay and how do we preserve referential integrity?

Do not **automatically** replace every association with a UUID string without verifying the dependent business constraints and transactions. Characterization tests must protect critical data paths before splitting.

### 5.3. Bean wiring and configuration

A legacy system may use:

```java
@Bean
StockService stockService(
    StockRepository repository,
    ApplicationEventPublisher events
) {
    return new StockService(repository, events);
}
```

If the bean is defined in a `config` package outside Inventory, an Inventory module test may miss the bean, or loading the configuration may pull in other repositories/modules. Record explicitly **where beans are defined**, how component scan/import works, and why they do or do not belong to the module.

Mechanisms that can hide dependencies:

- `@Import`, `@Configuration`, `@ConditionalOn...`, and bean qualifiers.
- Custom repository/entity scans reaching outside the module package.
- `ApplicationContext.getBean(...)`, reflection, or `Class.forName(...)`.
- Spring AOP, interceptors, filters, scheduled beans, global exception handlers.
- Multiple datasources/transaction managers and shared infrastructure configurations.

A test failing to load enough beans **may indicate an improper package boundary**, or it may be a test configuration missing a declared dependency. Distinguish the two before switching the bootstrap mode to `ALL_DEPENDENCIES`.

### 5.4. Events: type dependencies and timing coupling

For example, Inventory publishes `StockReserved`, and Fulfillment listens:

```java
// A contract that can be exposed by Inventory.
public record StockReserved(
    UUID reservationId,
    String sku,
    int quantity
) {}
```

```java
@ApplicationModuleListener
void whenStockReserved(StockReserved event) {
    // Save picking task, possibly in a separate transaction.
}
```

The inspection needs **two paths**:

```text
Java type:
  fulfillment → inventory::events

Runtime event:
  inventory --StockReserved--> fulfillment
```

Add event attributes to the ledger:

| Attribute | Mandatory questions |
| --- | --- |
| Producer | In which service is the event published—inside or outside a transaction? |
| Consumer | Which module hosts the listener, and with what configuration is it bootstrapped? |
| Phase | `@EventListener`, `AFTER_COMMIT`, or `@ApplicationModuleListener`? |
| Persistence | Is there an Event Publication Registry/outbox or broker? |
| Retry | If the listener fails, is it retried and is duplicate handling safe? |
| Contract | Does the event class live in an exposed API or an internal package? |

If a consumer is async or after-commit, mocking it as a synchronous `void on(...)` in a module test can **erase** critical transaction/commit risks present in the real system.

### 5.5. Transaction and data dependencies

Suppose a use case executes:

```text
Ordering place order:
  UPDATE inventory_stock
  INSERT sales_order
  INSERT payment_request
  COMMIT all on the same datasource
```

Before refactoring, the system may rely on **a single physical transaction** for all three tables. Replacing the Payment write with an `AFTER_COMMIT` event allows Payment to execute after the order has already committed—semantics are no longer atomic in the same sense. That may be an architectural improvement, **but it is a behavioral change**.

Therefore, record `transaction owner`, `datasource`, `rollback boundary`, `event phase`, and `idempotency` in the dependency ledger. A module test that only checks bean injection while ignoring these points does not protect the existing contract.

### 5.6. Data ownership table at the end of inspection

| Data/resource | Target owner | Currently used by | Access type | Risk |
| --- | --- | --- | --- | --- |
| `sales_order` | Ordering | Ordering, Payments | Write + status lookup | Cross-write/cycle |
| `inventory_stock` | Inventory | Inventory, Ordering | Direct update | Oversell/invariant bypass |
| `stock_reservation` | Inventory | Inventory, Fulfillment | Read/consumer join | Schema leak, coupling |
| `payment_request` | Payments | Ordering, Payments | Insert/update | Transaction ownership |
| `OrderPlaced` | Ordering | Fulfillment/Payments | Event type | Public contract/version |
| `StockReserved` | Inventory | Fulfillment | Event type | After-commit/retry |
| Event publication registry | Infrastructure | Managed listeners | Read/write/replay | Test schema and delivery |

This table is **for selecting tests and refactoring steps**, not a decree that every cross-table query must be removed immediately. Decide based on owners and invariants; at minimum, all cross-writes should be reviewed first.

## 6. Use `ApplicationModules.verify()` as a baseline diagnostic

Once you have a package map, use Spring Modulith to inspect **how the framework actually sees the application**. A minimal architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityBaselineTests {

    @Test
    void reportsInvalidModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the application modules model from the package structure and detection configuration; `verify()` checks architectural constraints, including **dependency cycles** and references to non-exposed packages under the active rules. For a legacy app, the first run **will likely fail**—that is **evidence to triage**, not a reason to open up all `allowedDependencies`.

### 6.1. Interpret errors by category

| Error/signal group | Likely cause | What to do before adding module tests |
| --- | --- | --- |
| Module names become `web`, `service`, `repository` | Package-by-layer directly under application root | Define target root/layout, avoid placing module tests by layer |
| Cycle `ordering ↔ payments` | Two features cross-import each other | Trace exact class/method and transaction semantics |
| Ordering accesses Inventory internal package | Repository/entity leak | Define a narrow interface or event/read model |
| Dependency not in `allowedDependencies` | API not yet exposed or unintended dependency | Review owner, fix contract/rule properly |
| Direct SQL dependency not shown | SQL string does not become a Java type edge | Supplement with review and data ownership tests |
| Module test missing bean despite valid graph | Bean config outside scope / custom scan | Inspect wiring, do not switch mode blindly |

**Do not turn a failing baseline into a test that stays `@Disabled` indefinitely.** You can separate the phase of recording violations from the phase of enforcing; once module boundaries are agreed upon, the architectural quality gate must genuinely run in CI. If a refactoring step retains an intentional violation temporarily, record **an owner and a removal plan**; do not allow dangerous dependencies just because "legacy still works."

### 6.2. Combine the tool's model with runtime observation

Three complementary checks:

1. **Module model:** Which packages/modules are actually detected by the framework?
2. **Static dependencies:** Which classes import/call/construct classes of other modules?
3. **Runtime coupling:** Which SQL/events/transactions/external IO are not fully represented by Java imports?

A green `verify()` is only one layer of evidence. It **does not** prove inter-module data ownership is right, async events complete, or module tests have the required fixtures. Do not conclude "module is independent" solely from a passing architecture test.

### 6.3. Report the baseline in structured records instead of error screenshots

```text
Finding ID: MOD-03
Caller: ordering.internal.PlaceOrderService
Target: inventory.internal.StockRepository
Cause: direct repository use
Business need: reserve stock atomically
Risk: inventory invariant bypassed
Suggested contract: inventory::reservations
Evidence: class constructor + stock update SQL
Verification after fix:
  - ApplicationModules.verify() PASS
  - inventory module test PASS
  - ordering→inventory integration test PASS
Status: OPEN
```

Recording **an actionable description** like this helps reviewers verify whether the refactoring fixes the real root cause. This content lives in the learner's documentation/issues; this Knowledge lesson does not require generating any audit files outside the assigned files.

## 7. Lock module candidates and narrow public contracts

Once you know who owns which data and which dependencies must be cut, you can propose **exposing narrow APIs**. For example, Ordering needs to reserve stock, not access the entire Inventory repository.

### 7.1. Inventory's contract

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public interface InventoryReservations {
    ReservationReceipt reserve(
        String sku, int quantity, UUID requestId
    );
}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

The `InventoryReservationService` implementation along with entities/repositories live in `inventory.internal`; Ordering only needs to depend on the public interface and record. Insufficient stock, timeouts, and idempotent retries must be defined in the real contract (for instance, a public exception or result type).

### 7.2. Dependency rules in Ordering

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

If Ordering also depends on a narrow Payments API for synchronous payment collection, decide whether to add `payments::collection` or remove the dependency via events/orchestration. **Do not** treat `allowedDependencies` as a mechanism that automatically manages transactions or acts like a Mockito mock.

### 7.3. Criteria for a genuinely "narrow" API

- API DTOs contain no JPA entities or `EntityManager`.
- Consumers cannot mutate the owner module's persistence objects.
- Contracts are named after **business commands/queries**, not table/CRUD repository names.
- Errors and results are clear enough for callers to handle without knowing the internal exception tree.
- Idempotency/transaction/correlation IDs are defined when the workflow requires them.
- Dependencies not yet removed have a documented reason and target timeline.

Façade anti-pattern:

```java
public interface InventoryFacade {
    StockRow findEntity(String sku);
    void saveEntity(StockRow row);
    void executeSql(String sql);
}
```

This is merely **the repository exposed under another name**. A module test might bootstrap more easily, but the business boundary remains unprotected.

### 7.4. Do not push implementation details into `shared`

A common refactoring mistake is moving `SalesOrderEntity`, `StockRepository`, and `PaymentTransaction` into `common` to avoid cycles. Doing so blurs ownership and widens cross-module dependencies. `shared` should contain only truly stable concepts, never write authority over an owner's aggregate.

**Conclusion of the inspection step:** If you cannot explain why an API is allowed to be exposed and which module owns an invariant, **you are not ready to add module tests assuming that boundary is already right**.

## 8. Characterization tests: lock legacy behavior before splitting modules

A dependency inspection only describes structure. Refactoring is much safer when you have **baseline behavioral evidence** for critical flows, especially when moving transactions and events between modules.

### 8.1. Choose the right paths to lock

| Legacy flow | Controlled input | Output/side effects to preserve |
| --- | --- | --- |
| Successful order placement | In-stock SKU, valid quantity, request ID | Order created, stock decremented accurately, payment request per policy |
| Out of stock | Quantity exceeds available stock | No invalid order/payment created, stock never negative |
| Successful payment callback | Callback/event for valid order | Payment/order state transitions properly, idempotent |
| Duplicate callback | Same transaction/provider reference | No double charge or duplicate recording |
| Rollback after stock decrement | Intentional error writing order/payment | DB restores invariant per current transaction |
| Order event | Order commits successfully / rolls back | Listener runs in the right phase, no false success published |

The goal is to **lock the business semantics that must be preserved**. If you discover clearly buggy legacy behavior (e.g., overselling), log it as a defect/risk and define clear target expectations rather than writing tests cementing that bug as the "canonical contract" forever.

### 8.2. Baseline integration test before good module boundaries exist

Simplified example on PostgreSQL/Testcontainers:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.service.PlaceOrderService;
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
class LegacyPlaceOrderCharacterizationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired PlaceOrderService orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void placingOrderPreservesExistingStockAndPaymentBehavior() {
        String sku = "IT-" + UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, 5)",
            sku
        );

        // Call service via Spring bean, with no @Transactional on the test.
        UUID orderId = orders.place(sku, 2, customerId);

        Integer remaining = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
        Integer ordersCount = jdbc.queryForObject(
            "SELECT count(*) FROM sales_order WHERE order_id = ?",
            Integer.class, orderId
        );
        Integer paymentsCount = jdbc.queryForObject(
            "SELECT count(*) FROM payment_request WHERE order_id = ?",
            Integer.class, orderId
        );

        assertThat(remaining).isEqualTo(3);
        assertThat(ordersCount).isEqualTo(1);
        assertThat(paymentsCount).isEqualTo(1);

        // Single scenario uses this class's dedicated container;
        // DB is discarded with the container lifecycle, not reused by other tests.
    }
}
```

**This is an illustrative test based on the example data model**, which must be adapted to actual table/column/constructor names and migrations. It assumes `PlaceOrderService.place(...)` currently creates `payment_request` synchronously, and that tables are created by production Flyway/Liquibase migrations. Spring Boot requires a compatible Testcontainers integration dependency when using `@ServiceConnection`.

The example dedicates **one container to a class with a single scenario**; Testcontainers tears down the environment after the class lifecycle, while `@DirtiesContext` prevents Spring's context cache from reusing a datasource pointing to a stopped container. It is not a pattern for shared databases. If you add multiple scenarios to the same class or use a singleton container, clean up by scenario key in `finally`/`@AfterEach`, or provision separate databases/schemas. If async event listeners/registries are involved, await completion or stop/cancel dedicated resources after the test; do not delete tables while workers are still running.

### 8.3. Why doesn't the baseline test use `@ApplicationModuleTest` yet?

Before moving packages, feature boundaries **may not exist yet**. A `@SpringBootTest` running the full legacy flow protects existing outputs and transactions. Once feature boundaries are defined and migrated slice by slice, add appropriately scoped `@ApplicationModuleTest` tests to verify individual modules.

This reduces risk: **characterization first, module isolation second**—not postponing module tests until the entire legacy codebase is refactored.

## 9. From the dependency map to properly scoped `@ApplicationModuleTest`

Only after a module candidate has a clear root package and API should you decide **which bootstrap mode actually tests the boundary**. Each mode answers a different question.

| Verification goal | Suggested mode/test type | What must be prepared |
| --- | --- | --- |
| Inventory runs with only the beans it owns | `@ApplicationModuleTest` `STANDALONE` | Beans, persistence config, database/migrations, Inventory fixtures |
| Ordering needs Inventory due to a declared direct dependency | `DIRECT_DEPENDENCIES` | Inventory contract/implementation within scope; fixtures for participating modules |
| Use case needs transitive dependencies per module graph | `ALL_DEPENDENCIES` with justification | Understand why transitive dependencies must load; avoid masking a broken boundary |
| Whole system and after-commit event consumers | Full `@SpringBootTest`/integration test | Async workers, Event Publication Registry, PostgreSQL, cleanup |
| Java dependency violations or module cycles | `ApplicationModules.verify()` | Proper package structure and module metadata |

**Remember:** `@ApplicationModuleTest` scopes **beans by module**, it **does not** create a separate schema/database per module by default. Flyway/JPA may bootstrap a shared datasource and require migrations for the entire application.

### 9.1. Isolated Inventory test after a contract exists

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InventoryReservations;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class InventoryModuleTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reservesStockWithoutImportingOrderingRepository() {
        String sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, 5)",
            sku
        );

        try {
            var receipt = inventory.reserve(sku, 2, requestId);

            Integer available = jdbc.queryForObject(
                "SELECT available FROM inventory_stock WHERE sku = ?",
                Integer.class, sku
            );
            Integer reservations = jdbc.queryForObject("""
                SELECT count(*) FROM stock_reservation
                WHERE reservation_id = ?
                """, Integer.class, receipt.reservationId());

            assertThat(available).isEqualTo(3);
            assertThat(reservations).isEqualTo(1);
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

**Conditions for this test to be meaningful:**

- `inventory` is already a candidate module package matching the target layout.
- `InventoryReservations` has a Spring bean implementation inside Inventory with proper transactions/persistence.
- Production migrations create `inventory_stock`, `stock_reservation`, and related constraints; the test database is not wiped by another test.
- The test is not wrapped in `@Transactional`; because the service commits on its own, JDBC queries inspect the persisted state.
- Cleanup touches only the scenario's keys; if the service triggers async listeners/registry entries or out-of-module side effects, a separate integration test and safe cleanup/draining are needed.

If an isolated Inventory test still needs to mock `PaymentRepository` or bootstrap `OrderController`, it likely still has a direct dependency or mixed-module configuration. **Do not immediately switch to `ALL_DEPENDENCIES`**; go back to the ledger to see why.

### 9.2. Ordering requires direct dependencies in the right direction

```java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderingWithInventoryTests {

    @Test
    void placingOrderUsesPublicInventoryContract() {
        // Given:
        //   seed Inventory stock and Ordering input for the scenario.
        // When:
        //   call Ordering API instead of StockRepository.
        // Then:
        //   order + reservation are accurate, without under-writing/overselling.
    }
}
```

This is a **target test skeleton**, requiring corresponding Spring beans, fixtures, and assertions. With `DIRECT_DEPENDENCIES`, other modules are loaded based on the resolved dependency graph; it **does not automatically include** listener modules running along the runtime event direction.

### 9.3. First module test failures are additional inspection data

| Test symptom | Backtrack question |
| --- | --- |
| Inventory service bean not found | Is the bean in another package/module? Where does `@Configuration` live? |
| Repository/JPA entity not found | Custom repository/entity scan or mapping outside root? |
| Module test loads unexpected beans | Wrong module root? `ALL_DEPENDENCIES` too broad? |
| Ordering test can call internal StockRepository | Dependency rule/API not locked yet? Test running full context? |
| Test DB missing tables despite beans loading | Are Flyway/Liquibase migration locations and test datasource right? |
| Producer publishes event but consumer does not run | Is listener module outside bootstrap scope or transaction uncommitted? |
| Test passes yet `verify()` still fails | Correct use case behavior does not imply valid dependency architecture |

**Do not treat symptoms by loading the full application for every module test.** If you need full context to test a workflow, write a clearly named integration test with that explicit goal; keep module tests focused on verifying real boundaries.

## 10. Refactor by slices: every step has "before/after" evidence

After inspection, a sequence of reviewable changes is usually safer than a single commit moving hundreds of classes.

### 10.1. Recommended roadmap

<escape>1.</escape> **Freeze a meaningful behavioral baseline.** Keep characterization tests for order placement, out-of-stock, rollback, payment callbacks, and key events. Store AS-IS architectural violations for comparison.

<escape>2.</escape> **Lock the owner of one aggregate.** For example, Inventory owns `inventory_stock` and reservations; decide which write paths must go through Inventory.

<escape>3.</escape> **Create the properly scoped feature package.** Move classes belonging to one slice along with required configuration. Avoid changing business rules and event semantics simultaneously when possible.

<escape>4.</escape> **Expose a narrow API.** Create `inventory::reservations`; migrate Ordering from direct repository use to `InventoryReservations`. Define transaction/error/idempotency contracts before changing callers.

<escape>5.</escape> **Re-run characterization tests.** Compare DB state, error outcomes, event phases, and transaction boundaries.

<escape>6.</escape> **Write minimal module tests.** Inventory `STANDALONE`; Ordering `DIRECT_DEPENDENCIES` when Inventory is needed. Do not broaden context to avoid confronting a violation that needs fixing.

<escape>7.</escape> **Run `ApplicationModules.verify()`.** Reduce violations in the dependency graph without adding overly broad `allowedDependencies` lists to mask cycles.

<escape>8.</escape> **Add integration/event/database gates.** Use production-type PostgreSQL for constraints/transactions; verify `AFTER_COMMIT` listeners, registry, and idempotency when part of the flow.

<escape>9.</escape> **Only when evidence passes, proceed to another module.** Prioritize high-risk cycles or cross-writes; do not move every package at once.

### 10.2. How to prove a slice improved

| Evidence | Before | After one slice |
| --- | --- | --- |
| Package tree | `service/repository/domain` mix features | Inventory entities/repositories in `inventory.internal` |
| Reservation path | Ordering injects `StockRepository` | Ordering uses `inventory::reservations` |
| Graph | Ordering → Inventory internal | Ordering → valid named interface |
| Transaction | Unclear owner/commit | Owner service/rollback policy tested explicitly |
| Module test | Business scope undefined | Inventory `STANDALONE` runs |
| Integration | Stock/order/payment unlocked | Characterization/integration preserve results |
| CI gate | No dependency check | `ApplicationModules.verify()` runs and blocks regressions |

**Stopping criteria:** If splitting packages makes a mandatory atomic use case non-atomic, causes a consumer to handle events before commit, or forces tests to mock excessive implementations to pass, you do not have enough evidence to mark the slice complete.

### 10.3. Avoid three "refactorings" that do not improve boundaries

- **Package renaming only:** `service.InventoryService` → `inventory.InventoryService` while Ordering still imports `inventory.internal.StockRepository`.
- **Fake façade:** New API returns entities/repositories externally, leaving callers controlling invariants directly.
- **Full-system module tests:** Putting `@ApplicationModuleTest(mode=ALL_DEPENDENCIES)` everywhere and allowing arbitrary dependencies to avoid bootstrap failures.

A better dependency graph is one with **clear permissions and fewer ownership-violating shortcuts**, not necessarily the graph with the fewest modules or fewest interfaces.

## 11. Inspection exercise and checklist before the first module test

### 11.1. Scenario

The team inherits a retail application with the following package tree:

```text
com.example.shop
├── ShopApplication.java
├── controller/
│   ├── OrderController.java
│   └── PaymentWebhookController.java
├── service/
│   ├── PlaceOrderService.java
│   ├── StockService.java
│   ├── PaymentService.java
│   └── ShipmentService.java
├── repository/
│   ├── OrderRepository.java
│   ├── StockRepository.java
│   ├── PaymentRepository.java
│   └── ShipmentRepository.java
├── domain/
│   ├── OrderEntity.java
│   ├── StockEntity.java
│   ├── PaymentEntity.java
│   └── ShipmentEntity.java
└── config/
    ├── DbConfiguration.java
    └── EventsConfiguration.java
```

Additional findings:

```text
PlaceOrderService:
  writes sales_order
  calls StockRepository.decrement(...)
  calls PaymentRepository.createPending(...)

PaymentService:
  reads/writes PaymentEntity
  calls OrderRepository.markPaid(...)

ShipmentService:
  listens OrderPlaced
  queries OrderRepository and creates ShipmentEntity

EventsConfiguration:
  registers event infrastructure

One native query in OrderRepository:
  UPDATE inventory_stock SET available = available - :qty
```

### 11.2. Assessable tasks

1. Draw the AS-IS package tree and identify the module names Spring Modulith may detect under the current root. State why they do **not** match features yet.
2. Write a **dependency ledger** with at least eight edges: caller, callee, purpose, owner, risk, refactoring direction.
3. Distinguish Shipment's **Java dependency** on `OrderPlaced` from the **runtime event direction** from Ordering to Shipment.
4. Point out at least one dependency **hidden in a SQL string** that `verify()` does not automatically detect as a package dependency.
5. Document data owners for `sales_order`, `inventory_stock`, `payment_request`, and `shipment`.
6. Identify two potential business cycles and the transactions tied together.
7. Propose a TO-BE package tree with `ordering`, `inventory`, `payments`, and `fulfillment`, plus narrow APIs on each module where needed.
8. Write a characterization test for successful order placement and an out-of-stock case on a test DB matching the production engine; explain cleanup.
9. Write `ApplicationModules.of(ShopApplication.class).verify()`; categorize baseline errors by package/layout vs. dependency rather than just fixing to pass.
10. After extracting Inventory, write an `@ApplicationModuleTest(STANDALONE)` calling the reservation contract; prove `PaymentRepository` is not needed.
11. Write a `DIRECT_DEPENDENCIES` Ordering test and explain why it needs Inventory.
12. Add CI gates: compile/unit + architecture + module DB tests + integration/event tests for the order placement flow.

### 11.3. Reference guidance for key checkpoints

| Signal | Interpretation | Minimum decision |
| --- | --- | --- |
| Root contains `controller/service/repository/domain` | Default detection may recognize them as technical modules | Propose feature packages, verify with `ApplicationModules` |
| `PlaceOrderService` calls `StockRepository` | Ordering crosses into Inventory's ownership | Expose `InventoryReservations` |
| Native SQL updates stock in `OrderRepository` | Ownership leak not necessarily visible via Java imports | Review SQL; move command to Inventory |
| `PaymentService` calls `OrderRepository` | Cycle if Ordering also calls Payments | Evaluate event/API/orchestration alongside semantics |
| Shipment listens to `OrderPlaced` | Typed event dependency vs. runtime direction differ | Expose `ordering::events` |
| Event config beans in `config` | Scope/config detection may not align with features | Distinguish common infrastructure vs. module-specific config |
| Module test missing `PaymentRepository` | Does Inventory still depend on it, or is test scope wrong? | Trace ledger; do not blindly enable `ALL_DEPENDENCIES` |

### 11.4. Inspection acceptance checklist

- [ ] Confirm `@SpringBootApplication` root, scan configurations, and actual module detection behavior.
- [ ] Produce an AS-IS package tree; distinguish package-by-layer from package-by-business-capability.
- [ ] Select business flows and entrypoints to inspect rather than only grepping the whole repo.
- [ ] Dependency ledger records **caller → callee**, purpose, type, and owner.
- [ ] Classify injections/imports, JPA mappings, native SQL, events, transactions, and external clients.
- [ ] Do not label every dependency an error: distinguish valid APIs from internal access and shared utilities.
- [ ] Identify dependency cycles and dangerous cross-write chains.
- [ ] Create an ownership table for aggregates, tables, events, and infrastructure state.
- [ ] Gather commit/rollback, listener phase, and retry evidence for key cross-module use cases.
- [ ] Run `ApplicationModules.verify()` to see the AS-IS model and violations rather than guessing from folders.
- [ ] Record baseline violations as tasks with owners and fix criteria; do not disable indefinitely.
- [ ] TO-BE module candidates have clear responsibilities and narrow public APIs.
- [ ] Do not move owner repositories/entities to `shared` just to dodge cycles.
- [ ] Do not indiscriminately expand `allowedDependencies` to make tests pass.
- [ ] Characterization tests protect behavior to be preserved before moving packages.
- [ ] Module test classes are placed in the exact candidate module package.
- [ ] Choose `STANDALONE`, `DIRECT_DEPENDENCIES`, or integration tests according to real dependencies.
- [ ] Module tests use appropriately scoped databases/schemas/migrations, not assuming each module has its own DB.
- [ ] "Missing bean" failures are traced back to package/wiring rather than enabling all dependencies.
- [ ] Refactoring outcomes are compared via graphs, tests, invariants, and CI gates—not just moved file counts.
- [ ] `ApplicationModules.verify()` actually runs as a quality gate once boundaries are locked.

**Conclusion:** Before adding `@ApplicationModuleTest` to a legacy application, identify **which packages Spring Modulith sees as modules**, which dependencies exist as Java types, and which couplings are hidden in SQL, JPA, transactions, or events. A trustworthy module test grows out of an **evidence-backed map of ownership and contracts**, not trial-and-error annotation choices. Once you have characterization tests and a dependency ledger, refactor slice by slice, then use `ApplicationModules.verify()`, module tests, and integration/CI gates to prove the new boundaries **genuinely reduce coupling without altering business behavior**.
