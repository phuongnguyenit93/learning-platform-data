# Module Dependencies in Spring Modulith

## 1. Why are dependencies central to module boundaries?

In a **modular monolith**, features still run within a single process, yet are separated into **application modules** along business boundaries. For instance, an e-commerce system has `order`, `inventory`, and `notification` modules. Even though they all run inside Spring Boot, each module must clearly know **which modules it may depend on and which components it is allowed to use**.

Good module design is not just having tidy Java package folders. If `order` directly calls `inventory`'s internal repository, or `inventory` calls back into an internal bean of `order`, the business boundary is broken even though the application still compiles and runs.

Spring Modulith helps you:

- Analyze dependency relationships between application modules from source code.
- Distinguish **exposed API** from **internal** implementation details.
- Check for cyclic dependencies and boundary violations through `ApplicationModules.verify()`.
- Optionally restrict which modules can be used via `@ApplicationModule(allowedDependencies = …)`.
- Organize communication through **application events**, reducing direct knowledge of receiving modules in the event-publishing module.

This lesson focuses on **module dependencies** in the **SPRING_MODULITH_APPLICATION_EVENTS** learning service. Examples connect direct dependencies with publishers/listeners to show why event-driven architecture reduces coupling, while also highlighting the static dependencies that still exist when a listener imports an event type.

## 2. What is a module dependency?

A module `A` **depends on** module `B` when `A`'s code references a type, bean, or contract defined by `B`. Common references include:

1. **Java type dependency:** importing an interface, class, record, enum, or annotation owned by another module.
2. **Spring bean dependency:** a service constructor in `A` receives an interface/bean provided by `B`; this is simultaneously a type dependency.
3. **Event contract dependency:** a listener in `A` declares a parameter whose type is an event residing in `B`.
4. **Configuration or shared contract dependency:** using configuration types exposed by another module.

Example:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryManagement inventory;

    public OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
```

Here, `order` **depends on** `inventory` because `OrderService` references `inventory.InventoryManagement`. The relationship direction is written:

```text
order  ───────► inventory
 (uses the API of)
```

This **does not mean** `inventory` also depends on `order`. A reverse relationship only exists if `inventory`'s code actually references types belonging to `order`.

### 2.1. Static dependencies differ from runtime execution flow

In Spring Modulith, two questions must be kept separate:

| Question | Example | What is being analyzed? |
| --- | --- | --- |
| **Which module knows about which module in code?** | `order` imports `InventoryManagement` | Static dependencies between modules, verifiable architecturally |
| **Who calls or triggers whom at runtime?** | `order` calls `inventory.reserve()` | Synchronous flow at runtime |
| **Who publishes the event, and who handles it?** | `order` publishes `OrderPlaced`, `notification` listens | Event-based communication flow at runtime |
| **Whose event type must the listener know?** | `notification` imports `order.OrderPlaced` | Static dependency `notification → order` |

When `order` publishes an event for `notification` to handle, it creates a runtime flow **`order → notification`**, yet the publisher **does not need to import the listener bean or class**. If `OrderPlaced` belongs to `order`'s API, the `notification` module instead holds a **static dependency `notification → order`** to know the event type. This is an important distinction when reading module diagrams.

## 3. Exposed API and internals determine valid dependencies

With Spring Modulith's default detection, each direct sub-package beneath the application package can become a module:

```text
com.example.shop
├── ShopApplication.java
├── order/                            [order module]
│   ├── OrderService.java             module API
│   ├── OrderPlaced.java              public event
│   └── internal/
│       └── OrderRepository.java      internal
├── inventory/                        [inventory module]
│   ├── InventoryManagement.java      module API
│   └── internal/
│       └── InventoryService.java     internal
└── notification/                     [notification module]
    └── internal/
        └── OrderPlacedListener.java  internal
```

The bootstrap class sits in the root package, for example `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Under the default **closed** module model:

- `public` types placed directly in **the module's root package** form the unnamed API (*unnamed interface*) that other modules may use.
- Types in sub-packages such as `inventory.internal` or `order.internal` are considered **internal**, even if Java declares them `public`.
- A sub-package can be intentionally opened as a **named interface**. Once exposed, types in that interface can be used from other modules.
- A module marked `OPEN` relaxes internal access rules, though this should generally only be used as a gradual migration aid for legacy code.

Valid example:

```java
// order/OrderService.java
import com.example.shop.inventory.InventoryManagement;
```

Boundary-violating example:

```java
// order/OrderService.java
import com.example.shop.inventory.internal.InventoryService;
```

If `InventoryService` is `public`, the Java compiler will allow the second import statement. However, **`ApplicationModules.verify()` can still reject** the dependency on another module's internal package. This shows that Spring Modulith's rules are an **additional architectural verification**, not a mechanism that alters Java language visibility itself.

> Keep two pieces of information separate: **which module is depended on** and **which part of that module's API is depended on**. A dependency targeting the right module name can still be wrong if it references internal code.

## 4. Three rules for controlling dependencies

Spring Modulith provides key structural checks when calling `verify()`:

| Rule | Meaning | Sign of violation |
| --- | --- | --- |
| **No cyclic dependencies** | The module dependency graph must contain no cycles | `order → inventory → order` |
| **Access only exposed APIs** | Other modules do not reference types inside internal packages of closed modules | `order` imports `inventory.internal.JpaStockRepository` |
| **Obey `allowedDependencies` when declared** | A module depends only on the listed modules/named interfaces | `order` is allowed to use `inventory` but depends on `notification` |

Two situations should be distinguished:

**Case A: `allowedDependencies` is omitted.** This does not disable all boundaries: cycle checks and API/internal checks remain in effect. A module may reference exposed APIs of other modules unless prohibited by another rule.

**Case B: `allowedDependencies` is present.** The list constrains outgoing dependencies **from the declaring module**. It does not require the module to actually call every listed module; nor does it by default forbid code outside the application module model, such as shared Java/Spring libraries.

### 4.1. Dependency cycles: why avoid them?

Suppose:

```mermaid
flowchart LR
    O["order"] -->|"reserveStock()"| I["inventory"]
    I -->|"loadOrderDetails()"| O
```

At order placement time, `order` calls `inventory` to reserve stock. But `inventory` calls back to `order` to fetch order details. The two modules now form a static cycle, becoming difficult to change and hard to test in isolation.

The fix is not always turning one call into `@Async`. Switching to asynchronous execution **does not eliminate** the dependency if a module still imports types from the other module's internals. Instead, re-examine:

- Which module **owns the data and rules** being passed back and forth?
- Can the required data be passed as parameters of the public API instead of calling back to fetch it?
- Should an event be used so the module completing a business step announces it, while interested parties handle it on their own?
- Can a small shared contract with a clear owner be extracted to break the cycle?

Do not dump all models/services into a `common` package just to "bypass" a cycle error. Doing so only obscures business boundaries and muddies data ownership.

## 5. Designing direct dependencies properly

A direct dependency is appropriate when the calling module needs an **immediate result** to make a business decision. For example, `order` must know whether enough stock exists before accepting an order.

### 5.1. Expose a stable interface in the inventory module

File `src/main/java/com/example/shop/inventory/InventoryManagement.java`:

```java
package com.example.shop.inventory;

public interface InventoryManagement {

    void reserve(String sku, int quantity);
}
```

Place the implementation inside the module:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class InventoryService implements InventoryManagement {

    @Override
    public void reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid stock reservation");
        }

        // Illustrative example. A production system must check inventory, handle locking/contention,
        // and persist changes in storage with an appropriate transaction.
    }
}
```

`InventoryManagement` is a contract of the `inventory` module. `order` depends on that contract, while `InventoryService` can change its implementation without forcing `order` to alter its imports.

### 5.2. order uses the interface without accessing internal repositories

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryManagement;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final InventoryManagement inventory;
    private final ApplicationEventPublisher events;

    public OrderService(
            InventoryManagement inventory,
            ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(String sku, int quantity) {
        inventory.reserve(sku, quantity); // Direct call, immediate result needed

        UUID orderId = UUID.randomUUID();

        // In a real application: persist the order to the database within this transaction.
        events.publishEvent(new OrderPlaced(orderId, sku, quantity));

        return orderId;
    }
}
```

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

**Responsibility breakdown:**

1. `order` owns the decision to create the order and publish `OrderPlaced`.
2. `inventory` owns stock reservation logic and exposes the `reserve` API. `order` has no knowledge of internal repositories or inventory entities.
3. `OrderPlaced` is placed in **`order`'s API** so external listeners can validly reference it.
4. `@Transactional` defines the transaction boundary for the business operation. Persistence is omitted in the snippet to focus on dependencies; production code requires real data writes, error handling, and transaction configuration.

This way, `order → inventory` is an **intentional and valid** dependency. Not every direct call is bad. What matters is that the target module exposes a clear contract and that the synchronous flow matches business consistency requirements.

## 6. Restricting allowed module dependencies with allowedDependencies

Spring Modulith allows declaring module-level dependency policies using the `@ApplicationModule` annotation in `package-info.java`.

File `src/main/java/com/example/shop/order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

This rule means: code in the `order` module is allowed to reference **the exposed API of `inventory`**. If a class in `order` tries to import `notification.internal.EmailSender` or `notification`'s API, the structural test will report an error. At the same time, if `order` accesses `inventory.internal.InventoryService`, it is still invalid because that is internal.

A variant for multiple target modules:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "pricing" }
)
package com.example.shop.order;
```

Here `pricing` is just a hypothetical additional module; to apply the example, an actual `pricing` package/module must exist in the project.

### 6.1. Direction of declaration

Suppose the model has three modules:

```mermaid
flowchart LR
    N["notification"] -->|"uses OrderPlaced"| O["order"]
    O -->|"uses InventoryManagement"| I["inventory"]
```

Reasonable policy:

| Declaring module | `allowedDependencies` | Why |
| --- | --- | --- |
| `order` | `"inventory"` | Needs the stock reservation API |
| `notification` | `"order"` | Listener needs the `order.OrderPlaced` type |
| `inventory` | Not declared in this example | Needs no references to types from the other two modules |

Note the **dependency direction**: `notification` receives events from `order`, so `notification` has a static dependency on `order`'s event type; that does not require `order` to declare a dependency on `notification`.

**Do not misunderstand** `allowedDependencies` as a runtime API authorization mechanism. It expresses an architectural constraint verified against source code by tooling; it does not block an HTTP request or reflection call, does not manage data permissions, and does not guarantee an event was processed.

## 7. Named interfaces: exposing only a specific slice of a module's API

Suppose `order` has two API groups:

- `order.OrderManagement`: synchronous order handling interface for modules calling it directly.
- `order.events.OrderPlaced`: public event type intended for notification-receiving modules.

Putting the event into the `order.events` sub-package would mark that package as internal by default. To expose it, define a **named interface**:

```text
com.example.shop
├── order/
│   ├── OrderManagement.java
│   ├── package-info.java
│   ├── events/
│   │   ├── package-info.java       ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       └── OrderRepository.java
└── notification/
    ├── package-info.java           ← allowedDependencies = "order :: events"
    └── internal/
        └── OrderPlacedListener.java
```

File `src/main/java/com/example/shop/order/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.order.events;
```

File `src/main/java/com/example/shop/notification/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.example.shop.notification;
```

Code in `notification` can import `com.example.shop.order.events.OrderPlaced`, yet is restricted from calling `order.OrderManagement` just because both belong to the `order` module.

**Syntax to remember:**

| Declaration | Allowed scope |
| --- | --- |
| `"order"` | Root package API of `order` |
| `"order :: events"` | Named interface `events` of `order` |
| `"order :: *"` | Explicitly exposed named interfaces; **does not automatically include the root package API** |
| `"order :: **"` | All exposed APIs: root package and all named interfaces |

This is a **structural variation** compared to the example in Section 5: if moving `OrderPlaced` from `order` to `order.events`, you must synchronously update `package`, `import` statements in publisher/listeners, and dependency rules. Do not keep two copies of `OrderPlaced` in both packages and treat them as the same contract.

A named interface does not create an additional application module. It opens a named API slice inside the owning module; use it when a module has multiple contract groups (such as `api`, `events`, `spi`), each serving a distinct kind of consumer.

## 8. Communicating via application events to reduce coupling

For example, `order` places a purchase successfully, and then an email must be sent. If `OrderService` calls `NotificationService` directly, the dependency diagram becomes:

```mermaid
flowchart LR
    O["order"] -->|"calls sendEmail()"| N["notification"]
```

Now if `analytics`, `loyalty`, or `shipping` also need to know about new orders, `OrderService` must know about more and more consumers. That causes the publishing module to change whenever secondary features are added.

Spring encourages publishing an event in the source module so each consumer registers its own listener:

```mermaid
flowchart LR
    O["order"] -->|"publish OrderPlaced"| E(("Application Event"))
    E --> N["notification"]
    E --> A["analytics"]
    E --> L["loyalty"]
```

This diagram illustrates the **runtime event flow**, not a static import diagram. In code, `notification`, `analytics`, and `loyalty` typically import `order.OrderPlaced` to register handlers; `order` does not need to import the listeners.

### 8.1. Writing a listener in the receiving module

File `src/main/java/com/example/shop/notification/internal/OrderPlacedListener.java`:

```java
package com.example.shop.notification.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Example: send notification, write log, or save an outbound email task.
        System.out.println("Email for order: " + event.orderId());
    }
}
```

File `src/main/java/com/example/shop/notification/package-info.java` in the structure where **the event resides in `order`'s root package**:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package com.example.shop.notification;
```

Here:

- `order` does not call `OrderPlacedListener` and does not need to know the `notification` module exists.
- `notification` statically depends on `order`'s **public API** `OrderPlaced`, not on `order.internal`.
- `@ApplicationModuleListener` is a Spring Modulith convenience annotation combining a transactional event listener, asynchronous execution, and a dedicated transaction for the listener. By default, this kind of listener triggers after the event-publishing transaction commits successfully.
- Because the listener belongs to **post-commit** communication, its behavior differs from the synchronous `inventory.reserve(...)` call inside the order placement transaction.

**Condition to understand properly:** If the publisher does not execute inside an appropriate transaction, a default `@TransactionalEventListener` may **never be invoked** (because there is no transaction commit to wait for). The Section 5 example declares `@Transactional` to illustrate that intent; a real application requires configuring a transaction manager, persisting data, and testing both commit and rollback cases.

### 8.2. Comparing direct calls and events

| Criterion | Direct API call | Publishing and receiving application events |
| --- | --- | --- |
| Typical static relationship | Caller → API-providing module | Consumer → event-defining module; publisher does not depend on consumer |
| Immediate result needed? | Appropriate | Inappropriate if business logic needs a synchronous result right away |
| Adding a new consumer | May require editing the caller | Typically add a listener; publisher needs no changes |
| Transaction boundary | Can share the same transaction | Depends on listener mechanism: synchronous by default or post-commit |
| When consumer fails | May fail the caller immediately | With post-commit listeners, failures are isolated from the source transaction; retry mechanism needed |
| Ease of testing per module | Requires stubbing/mocking target API or bootstrapping dependencies | Publishing of events can be verified independently of consumers |

**Not all events are asynchronous.** `ApplicationEventPublisher.publishEvent(...)` with a standard `@EventListener` still dispatches synchronously under default Spring configuration. Only when choosing an appropriate asynchronous/post-commit listener is processing decoupled from the source transaction.

### 8.3. Dependencies decrease but do not vanish completely

A common misconception is "switching to events removes all dependencies between modules". In reality:

1. **Publisher → consumer** is usually eliminated, because the publisher only knows the event it exposes.
2. **Consumer → event definer** still exists through importing the event type.
3. If two modules both publish and listen to each other's events, **a static cyclic dependency can still form**, requiring a review of ownership or splitting an appropriate contract.
4. An oversized event carrying an entire internal JPA entity can leak the data model even when communicating via events. Design events as small, stable, immutable contracts (such as a Java `record` containing IDs and necessary data).

Therefore, the goal is **intentional coupling reduction**, keeping dependencies unidirectional where sensible and protecting APIs—not eliminating every dependency at all costs.

## 9. Verifying real dependencies with ApplicationModules.verify()

All the previous boundary mistakes could still compile. Spring Modulith provides an automated verification step that can be included in CI.

With Gradle, an illustrative dependency setup includes Spring Modulith core, the event listener API, and the test starter (the project must manage a Spring Modulith version compatible with Spring Boot via a BOM or dependency management mechanism):

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    implementation 'org.springframework.modulith:spring-modulith-events-api'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

The example assumes the project already has the required Spring Boot starter, JUnit, and Spring transaction infrastructure. Specifically, when using the Event Publication Registry to persist publications, you must additionally configure the corresponding Spring Modulith event persistence starter and database; `spring-modulith-events-api` only provides the event/listener API and does not create a publication store on its own.

File `src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Suppose in `order` you have:

```java
import com.example.shop.inventory.internal.InventoryService;
```

Then `verify()` will detect an internal access violation on the `inventory` module. If a class in `inventory` imports an API type from `order` while `order` already depends on `inventory`, the cyclic dependency check can also fail. If `order` declares `allowedDependencies = "inventory"` yet imports an API belonging to `notification`, there will be a violation of the declared dependency restriction.

### 9.1. Workflow to fix a dependency violation

```mermaid
flowchart TD
    A["Run ApplicationModules.verify()"] --> B{"Any violations?"}
    B -->|"No"| Z["Keep test in CI"]
    B -->|"Yes"| C["Identify source and target modules"]
    C --> D{"Violation type?"}
    D -->|"internal API"| E["Move needed contract to public API<br/>or named interface"]
    D -->|"cycle"| F["Review ownership; flip to right direction<br/>or design an event"]
    D -->|"allowedDependencies"| G["Remove invalid import<br/>or adjust policy intentionally"]
    E --> H["Re-run verify() and behavioral tests"]
    F --> H
    G --> H
    H --> B
```

**Do not fix errors by unconditionally opening `Type.OPEN`** or adding every module to `allowedDependencies` just to make the test pass. Those two shortcuts may make sense during a legacy migration phase, yet they weaken boundary enforcement if applied without an architectural decision.

### 9.2. Observing the dependency graph

Spring Modulith provides `Documenter` to generate documentation and relationship diagrams from `ApplicationModules`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateModuleDiagrams() {
        var modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();
    }
}
```

This is a good way to watch dependencies grow after each feature addition. `spring-modulith-starter-test` includes the test and documentation components needed in compatible Spring Modulith versions. Generated diagrams reflect the current code, so re-run the test whenever modules or imports change to keep outputs up to date.

Another practice is using `@ApplicationModuleTest` to run tests scoped to a single module. In **STANDALONE** mode, beans in the tested module may need mocks for dependencies from other modules; a bootstrap mode including dependencies can be used when real integration tests are needed. This verifies dependencies from a **module startup** perspective, complementing `verify()`, which checks **source code structure**.

## 10. Dependencies, retries, and event delivery reliability

In systems that handle emails, follow-up payments, read model updates, or notifications, reducing dependencies through events enables decoupling, while introducing reliability requirements:

- **Post-commit:** process secondary work only after the primary transaction succeeds when required by the business; never send a notification for an order that rolled back.
- **No lost events on failure:** use an appropriate publication storage mechanism if asynchronous listeners can fail or the application can crash.
- **Controlled retries:** incomplete publications need to be tracked, retried, or manually intervened according to policy.
- **Idempotency:** listeners must tolerate the possibility of processing the same event multiple times, for instance based on `orderId` or an idempotency key.
- **Observability:** monitor pending publications, failed publications, processing duration, and retry counts.

Spring Modulith includes the **Event Publication Registry** to record publications for eligible transactional event listeners within the same source transaction, once registry persistence is configured. If a listener fails, this mechanism helps identify incomplete publications for recovery using appropriate configuration/tooling. The registry **does not automatically turn external side effects into exactly-once execution**, nor does it replace idempotency or cross-system transaction management between two independent systems.

`@ApplicationModuleListener` alone does not automatically provide durable event persistence: the project must add the corresponding registry persistence backend (for example, a JDBC/JPA starter matching the stack) and appropriate connection/transaction configuration. Replay options, lifecycle, and retry behavior can vary across Spring Modulith versions; consult the documentation for the exact version your application uses.

At the architectural level, choosing events addresses **inter-module coupling**; choosing post-commit execution, the registry, retries, and idempotency addresses **communication semantics and reliability**. Both sets of requirements are closely tied yet must be verified with separate layers of tests.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `order` imports a repository in `inventory.internal` | Bypasses the API, hard to change target module implementation | Expose required behavior in `inventory.InventoryManagement` |
| Two modules inject each other's services | Creates a cycle, prone to boot errors and hard to test | Review ownership, break the cycle with a contract or event |
| Placing an event class in `order.internal` while another module's listener imports it | Boundary violation | Place the event in the root API or expose a named interface |
| Assuming `@Async` removes the dependency | Imports remain, static cycle remains | Inspect the import graph, redesign dependency direction |
| Putting `allowedDependencies` on the target module instead of the source | Policy fails to restrict the right dependency edge | Declare it in the module that **uses** the other module |
| Declaring `"order :: events"` yet importing `order.OrderManagement` | Only the `events` named interface is permitted | Adjust the contract or intentionally declare permission |
| Publishing an event outside a transaction while expecting `@ApplicationModuleListener` to run | After-commit listener may never trigger | Establish an appropriate transaction and test commit/rollback |
| Listener retries and sends the email twice | Duplicate side effect | Use an idempotency key and persist processed state |
| Putting an entire JPA entity into an event | Internal model leakage, higher coupling | Use stable IDs/value objects/event DTOs |
| Only running functional tests without running `verify()` | Dependency violations go undetected early | Add an architecture test and run it in CI |

## 12. Exercise: redesigning dependencies between modules

**Context:** the `com.example.booking` application has three modules: `reservation`, `payment`, and `email`.

Initially, `reservation.ReservationService` calls `payment.internal.PaymentJpaRepository` to check payment and calls `email.internal.EmailSender` to send confirmation; meanwhile `payment.PaymentService` imports `reservation.internal.ReservationJpaRepository` to fetch booking details.

### Tasks

1. **Draw the graph:** accurately list the initial static dependency edges among the three modules; identify the cycle and the internal-access edges.
2. **Design the API:** expose the required payment behavior on `payment.PaymentManagement`. Have `reservation` depend directly on this interface if deciding booking confirmation requires an immediate result.
3. **Convert notification into an event:** create `reservation.ReservationConfirmed` containing `reservationId` and minimal data. Have `reservation` publish the event and `email` register an `@ApplicationModuleListener`.
4. **Declare restrictions:** write `package-info.java` for `reservation` with `allowedDependencies = "payment"`; and for `email` with `allowedDependencies = "reservation"`. Explain why the publisher does not need to declare `email`.
5. **Verify:** add an `ApplicationModules.of(BookingApplication.class).verify()` test; intentionally import `payment.internal` to see the test turn red, then fix it back to the public API.
6. **Consider reliability:** when the email-sending listener fails after commit, determine what happens to the booking transaction and propose Event Publication Registry, retries, and idempotency for a production system.

### Suggested solution

Before the fix, `reservation` depends on `payment` and `email` via internal imports; `payment` depends back on `reservation`, forming a `reservation ↔ payment` cycle. After redefining APIs, the static graph can look like:

```mermaid
flowchart LR
    E["email"] -->|"imports ReservationConfirmed"| R["reservation"]
    R -->|"uses PaymentManagement"| P["payment"]
```

`reservation` still makes the synchronous business decision with `payment`, while email delivery is decoupled via an event. A post-commit listener failure does not roll back the already-committed booking transaction; publications must be persisted and processed reliably, ensuring the handler can be safely re-executed.

## 13. Project application checklist

Before merging changes involving two modules, check:

- Which **business capability** does the module being modified own? Which package holds its public API?
- Do all cross-module imports go through the root package or an exposed named interface?
- Does the dependency direction match ownership without creating a cycle?
- Does `allowedDependencies` on the source module accurately reflect the permitted dependencies?
- Do tasks needing an immediate result use a synchronous API, and can secondary work use an application event?
- Do events represent stable contracts, avoiding internal/entity types and keeping the publisher unaware of consumers?
- Do post-commit listeners have transactions, registry persistence, retries/idempotency, and observability where needed?
- Have `ApplicationModules.verify()` and module communication tests passed?

Module boundaries are well protected when **dependencies are directional, justified by the business domain, and go only through public contracts**. Spring Modulith turns those principles into concrete checks, while application events decouple the origin of an action from the modules that need to react to it.

### References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): API/internal, named interfaces, `allowedDependencies`, and open modules.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): cyclic dependencies, API access, and verification.
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): events, `@ApplicationModuleListener`, publication registry, and retries.
- [Spring Modulith Reference — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating module diagrams from actual dependencies.
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): testing modules standalone and with dependencies.
