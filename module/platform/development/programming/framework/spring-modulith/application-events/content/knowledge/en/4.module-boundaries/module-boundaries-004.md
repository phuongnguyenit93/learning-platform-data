# Named Interfaces

In Spring Modulith, an **application module** is not merely a group of similarly named packages. It is a business ownership boundary: other modules should only use data types and behaviors that are intentionally exposed. But what happens when an `orders` module wants to place the `OrderPaid` event contract in the `orders.events` sub-package so that the `loyalty` and `notifications` modules can listen to it?

Under Spring Modulith's default module conventions, types in **the module's root package** belong to the default public API, whereas types in sub-packages are considered internal unless exposed through an appropriate mechanism. Putting a Java `public record` into `orders.events` **is not enough** to make it an API allowed across module boundaries under Spring Modulith architectural verification.

A **named interface** solves this exact problem: naming a **portion of a module's public API**, letting you expose precisely the types needed in a sub-package while keeping the remaining implementation behind the boundary. In the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, this is an important tool for exposing *event contracts* to publishers and listeners without pulling in dependencies on internal repositories, entities, or services.

After this lesson, you should be able to do four things: identify which package is the default API; define a named interface using `@NamedInterface`; constrain consumer modules with `@ApplicationModule(allowedDependencies = ...)`; and verify boundaries using `ApplicationModules.verify()`.

## 1. The problem: a Java-public event can still be module-internal

Consider a modular monolith application with these modules:

- **orders** records orders and publishes `OrderPaid` when payment status is confirmed;
- **loyalty** receives `OrderPaid` to award points to the customer;
- **notifications** receives `OrderPaid` to enqueue notification delivery requests.

An initial design might look like this:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   └── OrderPaid.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderRepository.java
├── loyalty
│   └── LoyaltyOnOrderPaid.java
└── notifications
    └── NotifyOnOrderPaid.java
~~~

Both `OrderPaid` and `OrderEntity` may be declared `public` in Java syntax. However, Java visibility and **module API rules** are two distinct layers.

| Perspective | What it checks | Limitation |
| --- | --- | --- |
| **Java `public`** | Whether a type can be referenced across packages visible on the classpath | Does not distinguish which dependencies are architecturally appropriate |
| **Application module API** | Which module is allowed to use which types of another module | Requires exposing an API surface and running architectural verification |
| **Named interface** | A named set of public types inside a module | Does not create networking, a message broker, or transactions on its own |
| **`allowedDependencies`** | Which modules or named interfaces the current module is allowed to depend on | Does not replace transaction and business testing |

Under standard module detection, `orders` is the module root package. `public` types in the `com.example.shop.orders` package reside on the module's **unnamed/default interface**. Sub-packages such as `orders.events` and `orders.internal` are not automatically API surfaces for other modules.

If `loyalty` imports `com.example.shop.orders.events.OrderPaid` before this package is exposed, Java may compile, yet Spring Modulith's structural verification can report that the module is accessing an internal package. Moving the event to the root package is one option, though it becomes inconvenient if a module wants to organize multiple contracts across `events`, `api`, `spi`, etc. Named interfaces let you keep a cleaner structure.

## 2. What is a named interface?

A **named interface** is a *named public surface* belonging to an application module. It describes a set of types that other modules are permitted to use. Naming the interface makes dependencies more specific: `loyalty` does not need access to every API in `orders`, only the `orders::events` group of event contracts.

The standard reference syntax is:

~~~text
<module-name>::<interface-name>
~~~

With default module name `orders`, `events` is the named interface identified as `orders::events`. The two parts carry different meanings:

- **Module name = `orders`**: the module owning the contracts;
- **Interface name = `events`**: the specific exposed API slice.

A module can have multiple named interfaces depending on its boundaries: `orders::events`, `orders::queries`, or `orders::spi`. Splitting API surfaces by consumer needs helps avoid a bloated `api` package that lets every module use everything.

~~~mermaid
flowchart LR
    subgraph Orders["orders — application module"]
        Events["Named interface: events<br/>OrderPaid"]
        Default["Default interface<br/>Public types in root package"]
        Internal["internal<br/>Entity, Repository, Implementation"]
    end
    Loyalty["loyalty"] -->|"orders::events"| Events
    Notify["notifications"] -->|"orders::events"| Events
    Loyalty -. "no access" .-> Internal
    Notify -. "no access" .-> Internal
~~~

In the diagram, the `orders` module still owns `OrderPaid`; having consumers import the record only creates a dependency **on the contract**. `orders` does not have to import `LoyaltyService` or `NotificationService`, so the producer can publish events without knowing the specific consumers that will react.

> **Distinction:** "interface" in *named interface* refers to a module API surface concept—**it does not have to be a Java `interface`**. It can expose `record`, `class`, `enum`, and other suitable Java types, depending on how you organize the API.

## 3. Defining `@NamedInterface` via `package-info.java`

The standard way to expose a sub-package is placing the `@NamedInterface` annotation on the package via `package-info.java`.

Suppose the event contract lives in:

~~~text
src/main/java/com/example/shop/orders/events/
├── package-info.java
└── OrderPaid.java
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `orders/events/OrderPaid.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

/**
 * Order has been confirmed as paid according to the rules of the orders module.
 */
public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        Instant occurredAt
) {}
~~~

Here:

1. `package-info.java` binds **an interface name** to the `orders.events` package.
2. `OrderPaid` is a `public` type belonging to the exposed API slice.
3. Consumers may import `com.example.shop.orders.events.OrderPaid` across this boundary.
4. Other sub-packages such as `orders.internal` **do not become exposed merely because `orders.events` carries the annotation**.

The annotation belongs on the **exact package to expose**. Placing `@NamedInterface` inside `orders/package-info.java` and assuming it automatically applies to every sub-package misses the mark. Likewise, creating a Java class named `NamedInterface` or naming a folder `events` does not cause Spring Modulith to expose an API automatically.

### Why use `package-info.java`?

In Java, `package-info.java` holds package declarations and package-level metadata. This keeps API exposure declarations alongside source code rather than scattered across service or controller classes. A reviewer only needs to open the file to see that `orders.events` is an intentionally exposed module surface.

If `orders.events` later adds `OrderCancelled` and `OrderShipped`, appropriate public types placed in the same package become part of the `orders::events` surface. Therefore, **every `public` type added to this package must be reviewed as an API change**. Do not accidentally place `OrderRepository`, DTOs containing sensitive data, or implementation helpers inside the `events` package.

### Naming named interfaces

| Name | When to use | Notes |
| --- | --- | --- |
| `events` | Consumers only need application event contracts | Well suited for event-based communication lessons |
| `api` | Contains public DTOs/service APIs, not limited to events | Easy to over-expand if arbitrary entities are dumped in |
| `queries` | Other modules only need read queries via an offered contract | Do not directly expose internal repositories if business rules cannot be controlled |
| `spi` | The module lets external parties implement an intentional extension point | Requires documentation on implementer responsibilities and lifecycle |

The name `events` is chosen by the project team, not a hardcoded name mandated by Spring Modulith. What matters is that the name **signals intended usage** and is used consistently in dependency configurations.

## 4. Producer in the event-owning module

After exposing `orders::events`, the producer code still belongs to `orders`. It has the right to use the contract owned by its own module and only needs `ApplicationEventPublisher`.

Minimal example:

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPaid;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPaymentService(
            OrderRepository repository,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.repository = repository;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(UUID orderId, UUID paymentId) {
        Order order = repository.findById(orderId).orElseThrow();

        // Illustrative domain API: returns true only when an actual new transition occurs.
        boolean newlyPaid = order.markPaidIfNew(paymentId);
        if (!newlyPaid) {
            return;
        }

        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                paymentId,
                clock.instant()
        ));
    }
}
~~~

`Order`, `OrderRepository`, and `markPaidIfNew` are hypothetical components to be implemented inside the `orders` module; the snippet does not verify external payments, but instead receives an **already-verified** result. With JPA, the example assumes `Order` is a managed entity within the transaction so updates are flushed on commit.

Principles to uphold:

- The producer owns the **meaning** of `OrderPaid`: the event is created when a valid payment causes the order to transition its business state.
- The event has an **`eventId`** so consumers can identify a single occurrence; `paymentId` identifies the payment transaction and protects the producer against duplicate callbacks.
- The producer does not import `loyalty` or `notifications`.
- `publishEvent` **does not mean the transaction has committed**; how listeners run depends on the listener type and transaction configuration.
- A named interface only specifies **valid source code dependencies**; it does not alter dispatch timing, persist events durably, or trigger retries.

## 5. Consumers import only the exposed contract

In `loyalty`, the listener receives `OrderPaid` from **`orders::events`** and takes sole responsibility for recording points.

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsOnOrderPaid {

    private final LoyaltyLedger ledger;

    AwardPointsOnOrderPaid(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        ledger.awardOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`LoyaltyLedger.awardOnce(...)` is an illustrative API belonging to **loyalty**, not a built-in Spring Modulith API. When implemented, the ledger should record `eventId` with a unique constraint inside the transaction so redelivering the same event does not award points twice.

For `notifications`, the listener code can depend on the exact same contract:

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotifyOnOrderPaid {

    private final NotificationRequests requests;

    NotifyOnOrderPaid(NotificationRequests requests) {
        this.requests = requests;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        requests.enqueueOnce(
                event.eventId(),
                event.customerId(),
                event.orderId()
        );
    }
}
~~~

Thus there is **one producer, multiple consumers** reacting to the same event. `orders` does not need to add a new call when a new consumer joins; `loyalty` and `notifications` do not need to reference `OrderRepository` to build their reactions. Each consumer manages duplicate deliveries, failures, and completion status within its own module.

**`@ApplicationModuleListener`** supports handling events post-commit, asynchronously, and in a dedicated transaction. It is convenient for inter-module events, yet **not a mandatory part of a named interface**. Consumers can choose other listeners depending on business needs; boundaries are still governed by which types of `orders` are imported.

## 6. Restricting dependency permissions with `allowedDependencies`

Exposing `orders::events` answers the question **"which APIs does orders allow other modules to see?"**. A stricter step is letting `loyalty` declare **"which parts of other modules do I intend to depend on?"**.

In `loyalty/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.loyalty;
~~~

With default module name `orders`, this configuration permits the `loyalty` module to depend on the `orders::events` named interface. Any other dependency from `loyalty` to unlisted parts of `orders` will be flagged by architectural verification when `verify` runs.

`notifications` can also declare its own constraint:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.notifications;
~~~

`allowedDependencies` is **optional**, yet especially valuable in large applications because it establishes a reviewable and verifiable allowlist of permitted dependencies. If `loyalty` also needs to call another public API of `orders`, make a deliberate decision and declare the appropriate dependency permission. Do not open up all of `orders` just to get past a `verify` failure.

### Exposing and permitting are two sides of control

| Declaration | Where it goes | Question answered |
| --- | --- | --- |
| `@NamedInterface("events")` | `orders.events/package-info.java` | "Which types belong to the `events` API exposed by orders?" |
| `@ApplicationModule(allowedDependencies = "orders::events")` | `loyalty/package-info.java` | "Which part of orders's API is loyalty permitted to depend on?" |
| `ApplicationModules.verify()` | Architecture test | "Do code imports obey exposed boundaries and module rules?" |

If a module identifier has been customized instead of using the default package-derived name, use **the actual module name recognized by Spring Modulith** in `allowedDependencies`. Do not assume the literal string `orders::events` works for every module layout in every project.

### Which dependencies should be blocked?

Example **to avoid** inside `loyalty`:

~~~java
package com.example.shop.loyalty.internal;

// Not part of orders's public API:
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.orders.internal.OrderEntity;
~~~

Even if the Java types are declared `public` and the code compiles, importing from `orders.internal` still breaks the module boundary. With the boundary configuration above, Spring Modulith's structural check will detect this dependency.

If a consumer needs data that the event does not yet carry, there are sound options:

1. **Add the needed snapshot field to the contract** if that information is semantically accurate at the moment the event occurred.
2. **Intentionally expose a separate query API**, such as `orders::queries`, if the consumer genuinely needs live data.
3. **Maintain a consumer-owned projection** if the read need is long-term and can accept eventual consistency.

Choose an option based on data ownership; do not expose an internal repository out of convenience.

## 7. Verifying boundaries with Spring Modulith

Java's `public` visibility does not automatically prevent a new developer from importing an internal package by mistake. Therefore, **architectural commitments must be verified automatically**.

A typical test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The example assumes `ShopApplication` is the bootstrap class in `com.example.shop`, modules are the direct sub-packages `orders`, `loyalty`, and `notifications`, and the project has appropriate Spring Modulith/JUnit dependencies.

Verification catches issues such as dependencies on unexposed internal packages, dependencies exceeding `allowedDependencies`, or cyclic dependencies violating module rules. It is a **structural check**—it does not prove that listeners received events, transactions committed, or the registry saved publications.

### Deliberate failure-testing exercise

Run one positive scenario and one negative scenario:

| Step | Change | Expectation |
| --- | --- | --- |
| 1 | `loyalty` imports `orders.events.OrderPaid`, `orders.events` has `@NamedInterface("events")` | Verify PASSES if all other dependencies are valid |
| 2 | Remove `@NamedInterface` from the `orders.events` package | Verify detects that the consumer references an unexposed package |
| 3 | Restore the annotation, add an import from `orders.internal` inside `loyalty` | Verify FAILS due to internal dependency |
| 4 | Remove the invalid import, keep `allowedDependencies = "orders::events"` | Verify returns to PASS |
| 5 | Intentionally depend on another named interface not yet permitted | Verify FAILS until the design or allowlist is intentionally updated |

This is an exercise in **deliberately breaking code in a branch/sandbox and then reverting it**, not advice to keep invalid imports in main code.

### What else needs testing beyond `verify()`?

- The producer only publishes `OrderPaid` when a valid state transition occurs.
- Consumers actually receive the event after commit when using `@ApplicationModuleListener`.
- Transaction rollback produces no post-commit side effects.
- Consumers handle duplicate deliveries of the same `eventId` without duplicating business effects.
- When using the Event Publication Registry, a post-commit consumer failure leaves an incomplete publication and has a recovery mechanism.

You can use `@ApplicationModuleTest` and utilities like `PublishedEvents` or `Scenario` to test event behavior. **`ApplicationModules.verify()` and event delivery tests serve two different purposes; both are necessary** when evaluating module quality.

## 8. Named interfaces and application event reliability

Named interfaces **solve source code boundaries**, whereas event reliability depends on transactions and delivery infrastructure. Do not confuse these two groups.

~~~mermaid
flowchart TD
    Contract["orders::events<br/>Exposed event API"] --> Dependency["Dependency verification<br/>allowedDependencies"]
    Contract --> Publish["Producer publishes OrderPaid"]
    Publish --> Commit["Source transaction commits"]
    Commit --> Registry["Publication Registry<br/>if durable storage is configured"]
    Registry --> Listener["Consumer processes after commit"]
    Listener --> Outcome{"Succeeded?"}
    Outcome -->|"Yes"| Done["Complete publication"]
    Outcome -->|"Not yet"| Recovery["Pending publication<br/>controlled retry/resubmit"]
    Recovery --> Listener
~~~

**Architectural axis:** `@NamedInterface` and `allowedDependencies` govern where consumers may use the `OrderPaid` type. They do not make events automatically asynchronous, create new transactions, persist messages durably, or guarantee exactly-once delivery.

**Operational axis:** after a producer publishes an event inside a transaction, a post-commit listener may fail even though source data already committed. When using an appropriate registry and durable storage, the application can track incomplete publications and organize resubmissions. Consumers must be idempotent because an event may be redelivered after a crash or retry.

| Question | Mechanism to evaluate |
| --- | --- |
| May the consumer import `OrderPaid`? | Named interface, allowed dependencies, and `verify` |
| Does the listener run before or after commit? | `@EventListener`, `@TransactionalEventListener`, `@ApplicationModuleListener` |
| If the JVM stops after commit, does a record of the work remain? | Event Publication Registry with appropriate persistence and configuration |
| Does redelivering the event award points twice? | Idempotency, unique constraints, and consumer transaction |
| Can pending events be forgotten? | Logs, metrics, alerts, retry/resubmit procedures |

Thus `orders::events` is a **contract**, not a **message transport channel**. The same contract can be used by synchronous or post-commit consumers as needed, though consistent conventions help avoid side effects running before source state commits.

## 9. Governing changes to named interfaces

When multiple consumers rely on `orders::events`, any contract change can ripple across the remaining modules. Named interfaces make dependency sites visible, yet do not make every change compatible.

### Common types of changes

| Change | Risk | How to handle |
| --- | --- | --- |
| Adding `OrderRefunded` to `orders.events` | Expands public API and needs clear semantics | Review schema, event semantics, and contract tests |
| Adding a component to Java `record OrderPaid` | Consumer constructors/accessors or compiled code may need updates | Update producer and affected consumers; assess compatibility |
| Changing the meaning of `OrderPaid` to "payment request sent" | Consumers may award points before payment actually succeeds | Do not silently change semantics; define another event for that milestone |
| Moving `OrderPaid` to `orders.internal` | Consumers using the contract lose dependency permission | Keep valid API or plan a migration |
| Exposing all of `orders.internal` to silence a verify error | Leaks all implementation details | Expose only purposeful types |
| Deleting `orders::events` | Breaks every module permitted to depend on this named interface | Assess consumers and replace/migrate before deletion |

For a jointly compiled modular monolith, contract breaks usually surface at build time; however, changes in business meaning can pass compilation without errors. Therefore, alongside structural tests, you need tests expressing **when `OrderPaid` is valid** and **how consumers react**.

### Do not make named interfaces too broad

If you create:

~~~text
orders.api
├── OrderPaid.java
├── OrderEntity.java
├── OrderRepository.java
├── DiscountCalculator.java
└── PaymentGatewayClient.java
~~~

and expose the entire `orders::api`, receiving modules may end up depending on too many details of `orders`. This design is valid in terms of exposure yet weakens independent evolvability. **Do not treat "passing verify" as the sole measure of good design**: ask whether exposing that type is truly needed by consumers.

You can cleanly separate `events` for facts that occurred, `queries` for read APIs, and `spi` for extension points. Each group has its own change lifecycle and set of consumers. However, do not create dozens of interfaces just because you can; start with a boundary matching real needs and split further when business reasons arise.

## 10. Common misconceptions

**Misconception 1: `public record` automatically means a module public API.** `public` is a Java visibility level. A type in an unexposed sub-package can still be internal to Spring Modulith. To use it across module boundaries, expose the package or type with a framework-supported mechanism and verify it.

**Misconception 2: Naming a package `events` makes Spring Modulith recognize it automatically.** Folder names only organize code; annotations and API structure declare intent. For the example being studied, use `orders.events/package-info.java` containing `@NamedInterface("events")`.

**Misconception 3: A named interface is a Java `interface` requiring an implementation.** No. It is an API surface composed of Java types, which can be event records or DTOs.

**Misconception 4: Having `@NamedInterface` automatically restricts all consumers.** No. A named interface exposes an API on the owning module's side; to restrict a consumer so it can only depend on `orders::events`, use `allowedDependencies` and architectural tests.

**Misconception 5: Running verify replaces business tests.** No. Verify checks whether dependency relationships are compliant; it does not know whether a listener awarded points properly, rolled back a transaction, or received an event twice.

**Misconception 6: A named interface is a broker/topic.** No. A named interface package has no queue, offset, or replay mechanism. When reliable post-commit event delivery is required, study transactional listeners, the publication registry, retries, and idempotency separately.

**Misconception 7: Importing only contracts eliminates all coupling.** Coupling to the name, fields, and semantics of `OrderPaid` still exists. The goal is making **dependencies intentional, small, and stable**, not removing every dependency.

**Misconception 8: Opening broad dependency permissions just to make tests pass.** When verify fails, identify which import is wrong and choose between fixing the code or exposing an appropriate API. Opening an entire module merely hides architectural problems.

## 11. Guided hands-on exercise

### Problem statement

A ticketing application has `payments`, `tickets`, and `notifications` modules. After recording a successful payment, `payments` publishes `PaymentCompleted`. `tickets` needs to issue tickets, while `notifications` creates an email-sending request. Neither module may import internal repositories of `payments`.

**Goal:** establish the named interface **`payments::events`** and allow the two consumers to depend only on that contract.

### Implementation steps

1. **Design modules:** create root packages `com.example.ticketing.payments`, `com.example.ticketing.tickets`, and `com.example.ticketing.notifications`.
2. **Expose event:** create `payments.events.PaymentCompleted` with `eventId`, `reservationId`, `paymentId`, and `occurredAt`.
3. **Declare named interface:** add `@NamedInterface("events")` in `payments.events/package-info.java`.
4. **Constrain consumers:** add `@ApplicationModule(allowedDependencies = "payments::events")` to `tickets/package-info.java` and `notifications/package-info.java`.
5. **Write producer:** when a payment genuinely transitions to its new state, publish `PaymentCompleted` with `ApplicationEventPublisher` inside an appropriate transaction.
6. **Write listeners:** both consumers use `@ApplicationModuleListener` to react independently, without importing `payments.internal`.
7. **Verify structure:** run `ApplicationModules.of(TicketingApplication.class).verify()`; fix any dependencies crossing boundaries.
8. **Test failure:** intentionally import an internal repository from a consumer and observe the verify error; remove the invalid import and verify PASS.
9. **Test behavior:** write tests for post-commit, rollback, and duplicate delivery; use appropriate storage/registry if the exercise implements publication recovery.
10. **Observe:** log `eventId`, consumer name, and processing status; distinguish structural dependency errors from runtime listener errors.

### Grading criteria

| Criterion | Passing condition |
| --- | --- |
| **Module boundaries** | `payments` does not import `tickets`/`notifications`; consumers do not import `payments`'s internals |
| **Named interface** | `payments::events` exposes the contract and only the necessary contract |
| **Allowed dependencies** | Consumers list only the exact interfaces they need to depend on |
| **Verify** | Valid structure PASSES; intentionally introducing an invalid dependency reproduces the error |
| **Event semantics** | `PaymentCompleted` reflects a recorded payment, not a payment request |
| **Transaction** | Post-commit listeners produce no side effects when the source transaction rolls back |
| **Idempotency** | Receiving the same event again does not issue duplicate tickets |
| **Observability** | Failed transactions/`eventId`s can be located and incomplete consumers identified |

### Self-assessment questions

**Question 1. Why can `loyalty` still violate module boundaries when importing `OrderPaid` even though it is a `public record`?**

Because Java `public` and module API rules are two different things. If the record resides in an unexposed internal sub-package, it is not yet part of the interface Spring Modulith allows consumers to use.

**Question 2. When should you use a named interface instead of placing a record in the module's root package?**

When you want to group a dedicated portion of the API, such as events in `orders.events`, and expose only that group under a clear name. For a very small module with just a few API types, placing them in the root package may suffice; named interfaces become helpful as the API grows and finer dependency permissions are needed.

**Question 3. Can `orders::events` guarantee every listener runs after commit?**

No. It is an API surface identifier, not a listener timing setting. Post-commit execution must be chosen via a transactional listener such as `@TransactionalEventListener` or the semantics of `@ApplicationModuleListener`.

**Question 4. Why is `allowedDependencies` still needed once `@NamedInterface` is declared?**

Because one side defines **which API slice can be used**, whereas the other defines **which API slice a consuming module is actually permitted to depend on**. Combining both sides makes architectural intent explicit and verifiable.

**Question 5. Can duplicate-delivery testing be skipped just because application module verification PASSES?**

No. Verify checks static dependencies. A consumer can still fail after commit, receive the event again, and duplicate effects if idempotency is missing.

## 12. Production application checklist

- [ ] Identify which module **owns the event** and the business point at which the event becomes valid.
- [ ] Distinguish the root public API package from internal sub-packages per application conventions.
- [ ] Create a dedicated package for event contracts to expose.
- [ ] Add `package-info.java` properly with `@NamedInterface("events")`.
- [ ] Place only necessary `public` types inside the named interface.
- [ ] Consumers import event contracts, not internal JPA entities/repositories of the producer.
- [ ] Consider `@ApplicationModule(allowedDependencies = "orders::events")` to constrain dependencies.
- [ ] Run `ApplicationModules.verify()` in the architectural test suite.
- [ ] Verify that at least one boundary violation case FAILS.
- [ ] Separately test transactions, post-commit timing, retries/idempotency, and the publication registry when required by the business.
- [ ] Review changes to event fields/semantics as inter-module API contract changes.
- [ ] Maintain logs, metrics, and `eventId` tracing for post-commit consumers.

## Takeaways

A **named interface** in Spring Modulith is a way to expose a portion of an **application module's API** with an explicit name. With `@NamedInterface("events")` in `orders.events/package-info.java`, the `orders` module can let `loyalty` and `notifications` use `OrderPaid` while keeping `orders.internal` behind the boundary. Use `@ApplicationModule(allowedDependencies = "orders::events")` on receiving modules and `ApplicationModules.verify()` to constrain and verify the design.

Named interfaces protect **dependency relationships between modules**; reliable event processing still requires choosing listeners with the right timing, managing transactions, the event publication registry, retries, idempotency, testing, and observability. These are two complementary halves so a modular monolith can both expand features with low coupling and handle post-commit failures cleanly.
