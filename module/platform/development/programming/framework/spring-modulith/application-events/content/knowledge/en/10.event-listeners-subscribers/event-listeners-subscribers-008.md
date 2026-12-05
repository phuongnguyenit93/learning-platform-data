# Listeners by Package in Spring Modulith

In Spring Boot, a method annotated with `@EventListener` or `@ApplicationModuleListener` can receive an application event without the publishing module directly calling that method. Yet **which package the listener class lives in** affects the architecture: who owns the behavior, which modules are allowed to depend on which, which classes belong to the public API, and whether Spring discovers the listener bean at startup.

For example, the `ordering` module publishes `OrderPlaced`. The `notification` module needs to send emails and the `analytics` module needs to update reports. Putting all listeners into the `ordering` package simply because they receive `OrderPlaced` blurs responsibility boundaries. The proper structure is to **place each listener in the consuming module, inside that module's implementation package**, and let it depend only on the event contract exposed by `ordering`.

This lesson **"Listeners by Package"** belongs to the **Listeners and subscribers** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`. It focuses on organizing, discovering, and verifying listeners in a modular monolith, combining reduced coupling, post-commit listeners, the Event Publication Registry, retries, and processing observability.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **Java package**, **application module**, **public module API**, and **internal package**.
- Explain why the package containing a listener should reflect **the module owning the reaction**, not merely the name of the event it receives.
- Place publishers, event contracts, and listeners in separate packages while honoring Spring Modulith boundaries.
- Understand the role of `@Component`, component scanning, and listener annotations in how Spring registers handlers.
- Write listeners with `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` using accurate transaction semantics.
- Restrict dependencies via `@NamedInterface` and `@ApplicationModule(allowedDependencies = ...)`.
- Verify structure with `ApplicationModules.verify()` and test publish, commit, rollback, failure, and duplicate-delivery scenarios.

## 2. "By package" means organizing listeners by ownership

A Java package groups related types. In Spring Modulith, under default module detection conventions, direct subpackages under the application package are **application modules**.

Suppose the main class resides at `com.example.shop.ShopApplication`. The packages `com.example.shop.ordering`, `com.example.shop.notification`, and `com.example.shop.analytics` correspond to three application modules. Subpackages such as `notification.internal` still belong to `notification`.

**Core rule:**

> A listener implementing a module's business responsibility belongs in a package of that module. The receiving module only needs to know the event contract published by the source module.

This leads to distinct locations:

| Component | Example package | Reason |
| --- | --- | --- |
| `OrderPlaced` event contract | `ordering.events`, exposed as a named interface | The `ordering` module owns the fact "an order was placed" |
| `OrderingService` publisher | `ordering.internal` | The `ordering` module decides when that fact is emitted |
| Notification listener | `notification.internal.listener` | `notification` owns sending emails and notification state |
| Metrics listener | `analytics.internal.listener` | `analytics` owns metrics formulas and analytics data |

Naming a package `listener` or `subscribers` purely to organize code is an organizational choice; **a package name does not automatically register a method to receive events**. Event reception still requires a Spring-managed bean and a listener annotation or equivalent registration mechanism.

## 3. Sample package layout

~~~text
com.example.shop
├── ShopApplication.java
├── ordering/                              # Module owning order placement
│   ├── OrderFacade.java                   # Default public API
│   ├── events/
│   │   ├── package-info.java              # @NamedInterface("events")
│   │   └── OrderPlaced.java               # Event contract
│   └── internal/
│       ├── OrderingService.java           # Publisher
│       ├── OrderRepository.java
│       └── OrderEntity.java
├── notification/                          # Module owning notifications
│   ├── package-info.java                  # allowedDependencies
│   └── internal/
│       ├── listener/
│       │   └── OrderNotificationListener.java
│       ├── ConfirmationSender.java
│       └── NotificationRepository.java
└── analytics/                             # Module owning analytics
    └── internal/
        ├── listener/
        │   └── OrderAnalyticsListener.java
        └── SalesMetrics.java
~~~

In this layout, each listener lives in the module handling the reaction. If email is later replaced by push notifications, changes stay primarily in `notification`; if reporting formulas change, changes stay in `analytics`. `ordering` does not import any implementation from either module.

~~~mermaid
flowchart LR
    subgraph O["ordering"]
        P["internal/OrderingService"]
        E["events/OrderPlaced<br/>Public contract"]
        P -->|"publish"| E
    end
    subgraph N["notification"]
        NL["internal/listener/<br/>OrderNotificationListener"]
        NS["internal/<br/>ConfirmationSender"]
        NL --> NS
    end
    subgraph A["analytics"]
        AL["internal/listener/<br/>OrderAnalyticsListener"]
        AM["internal/<br/>SalesMetrics"]
        AL --> AM
    end
    NL -->|"import event contract"| E
    AL -->|"import event contract"| E
~~~

The diagram illustrates both **source-code dependencies** and processing ownership: `notification` and `analytics` import `OrderPlaced`; `ordering` does not import any listener. At runtime, Spring's event infrastructure routes events from the publisher to matching listeners. Publishing does not imply consumers have finished processing successfully.

## 4. Public APIs and internal packages determine valid dependencies

In Spring Modulith's default application module model:

- Eligible types placed directly in the **module root package** belong to the default API surface.
- **Subpackages** are internal details unless intentionally exposed, for example via `@NamedInterface`.
- A Java `public` type in an internal subpackage does not automatically become an API that other modules are allowed to import.

Because the event is consumed by other modules, place its contract in an exposed API. Two common options exist:

1. Place `OrderPlaced` directly in `com.example.shop.ordering`.
2. Place `OrderPlaced` in `com.example.shop.ordering.events` and expose that package as a named interface.

Example of the second option:

~~~java
// com/example/shop/ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

`OrderPlaced` is a plain Java record; Spring can publish it as an application event without requiring it to extend `ApplicationEvent`. Its three fields identify the event, the order, and when the business event occurred. In practice, validate required fields as non-null and define clearly when `OrderPlaced` is published.

The `notification` module needing only this contract can declare:

~~~java
// com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
~~~

The string `ordering::events` specifies the named interface `notification` is allowed to depend on. Thus importing `com.example.shop.ordering.events.OrderPlaced` is an intentional dependency, whereas importing `com.example.shop.ordering.internal.OrderRepository` is a boundary violation under default rules.

`@NamedInterface` and `allowedDependencies` establish **architectural rules**, not a JVM security sandbox. The Java compiler may still allow importing a `public` class from an internal package; architecture verification catches violations when run.

## 5. Publisher in the source package, listener in the target package

### 5.1. Ordering module publishes the event

~~~java
// com/example/shop/ordering/internal/OrderingService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderingService(
            OrderRepository repository,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.repository = repository;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(OrderDraft draft) {
        // OrderRepository and OrderDraft are illustrative domain types in ordering.
        UUID id = repository.create(draft);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                id,
                clock.instant()
        ));
        return id;
    }
}
~~~

This snippet illustrates where the event is emitted. `OrderRepository`, `OrderDraft`, and the `Clock` bean must be defined in a real project. The event is created after saving the order, yet **inside the active transaction**; it does not yet prove the transaction committed.

### 5.2. Notification module receives the event in its package

~~~java
// com/example/shop/notification/internal/listener/OrderNotificationListener.java
package com.example.shop.notification.internal.listener;

import com.example.shop.notification.internal.ConfirmationSender;
import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final ConfirmationSender confirmations;

    OrderNotificationListener(ConfirmationSender confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.sendConfirmation(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

`ConfirmationSender` is an interface/service of the `notification` module; `sendConfirmation(eventId, orderId)` is application-defined, **not a built-in Spring Modulith method**. In this example layout, `ConfirmationSender` must be `public` if a listener in subpackage `internal.listener` imports it from `internal`. Being `public` within the same module does not mean exposing it as an API to other modules.

Making `OrderNotificationListener` **package-private** limits Java code outside the package from depending directly on the listener class. Spring can still detect beans annotated with `@Component` when the package falls under component scanning, though reflection/proxy requirements of the target runtime should be verified. To simplify internal visibility, you can place both the listener and `ConfirmationSender` in the same `notification.internal` package.

### 5.3. Analytics module registers an independent subscriber

~~~java
// com/example/shop/analytics/internal/listener/OrderAnalyticsListener.java
package com.example.shop.analytics.internal.listener;

import com.example.shop.analytics.internal.SalesMetrics;
import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAnalyticsListener {

    private final SalesMetrics metrics;

    OrderAnalyticsListener(SalesMetrics metrics) {
        this.metrics = metrics;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        metrics.recordAcceptedOrder(event.eventId(), event.orderId());
    }
}
~~~

`SalesMetrics` is a service in `analytics` requiring Java visibility compatible with the listener's package. Adding this listener does not require `OrderingService` to know it exists. Each module owns its own event-processing logic and state.

## 6. Conditions for Spring to actually register a listener

**Putting a file in the right package is not enough for Spring to invoke the listener.** Three things must hold:

1. **The class is on the classpath and within component-scan scope:** Spring discovers the bean via `@Component` or an equivalent bean declaration.
2. **The method is recognized as a listener:** `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` is placed properly on the handler.
3. **The event is published with matching type and conditions:** the listener matches by parameter type and annotation rules; transactional listeners also depend on transaction state.

Example main application class:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

With `ShopApplication` in `com.example.shop`, default component scanning covers subpackages such as `ordering.internal`, `notification.internal.listener`, and `analytics.internal.listener`. Thus `@Component` listeners in those packages are registered in the `ApplicationContext`.

### When a listener is not discovered

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Listener bean not found in context | Package outside scan scope, missing `@Component`, profile/conditional excludes the bean | Check base packages, bean configuration, profiles |
| Bean exists yet method never runs | Missing listener annotation or mismatched event type | Check handler signature and published event type |
| `@TransactionalEventListener` does not run | Published without a transaction, or transaction rolled back | Check transaction boundaries and phase |
| Listener runs synchronously despite expecting async | `@Async` infrastructure not enabled/configured as expected | Check `@EnableAsync`, executor, and annotation used |
| Listener runs yet fails to persist data | Post-commit listener lacks an appropriate new write transaction, or bad data permissions | Define listener transaction, e.g., `REQUIRES_NEW` |

Never fix "event not received" by arbitrarily moving a listener into the publisher's package. First verify scanning, registration, event type, transactions, and runtime configuration.

## 7. Package and annotation are two independent axes

**Package** answers: *Who owns the listener's source code and dependencies?* **Annotation** answers: *By what mechanism is the listener triggered?*

| Annotation | Typical timing | Key traits to understand |
| --- | --- | --- |
| `@EventListener` | Synchronously when `publishEvent(...)` is called by default | May run before commit; exceptions from sync listeners usually propagate to the publisher |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT` when published in a transaction | Does not automatically open a new write transaction; skips if there is no transaction by default |
| `@ApplicationModuleListener` | Combines post-commit listener, `@Async`, and a new transaction per Spring Modulith semantics | Suits independent cross-module reactions; requires managing async infrastructure, registry, and errors |

All three choices can live in `notification.internal.listener`. There is no rule that `@EventListener` must sit in the root package or `@ApplicationModuleListener` in `events`. Package placement serves ownership and dependency control; it does not replace listener semantics.

### 7.1. Using `@EventListener` when reacting in the publish flow

~~~java
@EventListener
void on(OrderPlaced event) {
    // May execute synchronously as soon as the publisher emits the event.
}
~~~

This can be intentional for certain in-process reactions. Yet if the handler immediately sends an email while the event was published inside a transaction that later rolls back, the system may send confirmations for unsaved orders.

### 7.2. Using `@TransactionalEventListener` to react after commit

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Processes only when the publishing transaction commits successfully.
}
~~~

`@TransactionalEventListener` requires an active transaction at publish time by default. Without one, the listener does not run unless `fallbackExecution = true` is specified. Because `AFTER_COMMIT` callbacks run after the source transaction finishes, writing additional data requires an appropriate new transaction.

### 7.3. Using `@ApplicationModuleListener` for independent module reactions

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Handles after commit within the appropriate listener context.
}
~~~

Spring Modulith provides this annotation to combine post-commit transactional listener mechanics, async execution, and an independent transaction (`REQUIRES_NEW`). **Verify your actual application version and setup**, including enabling async processing and configuring a suitable executor. Do not assume the annotation alone guarantees durable event storage, infinite retries, or exactly-once processing.

## 8. One package can hold multiple listeners; one event can have multiple subscribers

You do not need a separate package per event. Both layouts below can be valid when ownership is clear:

~~~text
notification/internal/listener/
    OrderPlacedListener.java
    PaymentCapturedListener.java
    ShipmentDeliveredListener.java
~~~

Or group related handlers by use case:

~~~text
notification/internal/orderconfirmation/
    OrderConfirmationListener.java
    ConfirmationSender.java
    ConfirmationRepository.java
~~~

Choose package boundaries for **understandability and co-change**. When order confirmation has both a listener and a handling service, keeping them in the same package reduces Java visibility friction. As subscribers grow, grouping by business use case can be clearer than grouping by technical transport mechanism.

### Avoid grouping packages by publisher when it breaks ownership

Placing these classes in `ordering.listeners` is a design flaw to revisit:

~~~text
ordering/listeners/
    SendEmailListener.java
    UpdateAnalyticsListener.java
    AwardLoyaltyPointsListener.java
~~~

If those three handlers run business logic and depend on data from `notification`, `analytics`, and `loyalty`, placing them in `ordering` forces the ordering module to depend back on those implementations. It also defeats module boundaries even though events replaced direct calls.

**Fix:** move each handler back to the module owning its side effect. The `OrderPlaced` contract stays published by `ordering`. With listeners inside consuming modules, source dependencies flow from consumers to the contract, never from publisher to consumers.

## 9. Package-private, `public`, and testability

Spring event listeners are beans invoked by the framework; other modules do not need to call `on(...)` directly. A clean design uses **package-private listener classes** with minimal constructor/method visibility, while keeping event contracts `public` in the exposed API.

Minimal example when listener and service live in the same package:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final ConfirmationSender sender;

    OrderNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendConfirmation(event.eventId(), event.orderId());
    }
}
~~~

If `ConfirmationSender` is also package-private in `notification.internal`, there is no need to widen its visibility just so a handler in another subpackage can import it. Spring supports non-public listener methods in typical setups, though JDK interface proxies, native images, and specialized runtime modes should be verified in practice.

**Do not rely on Java access modifiers as your sole architectural enforcement.** A `public` service in `notification.internal` is still an internal detail in Spring Modulith. Module boundary tests enforce rules at the module level.

## 10. Verifying dependencies with `ApplicationModules.verify()`

An architecture test keeps boundaries intact as the number of listeners grows:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleBoundaryTest {

    @Test
    void keepsListenerDependenciesInsidePublicModuleApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Depending on the module model and active configuration, `verify()` detects:

- `notification.internal.listener` importing `ordering.internal.OrderRepository`.
- `analytics` using an API not included in `allowedDependencies`.
- Module graphs forming dependency cycles when a listener calls back into another module's implementation.

Violation example:

~~~java
// Boundary violation inside the notification module:
import com.example.shop.ordering.internal.OrderEntity;
~~~

If `OrderEntity` is `public`, the Java compiler accepts the import, yet Spring Modulith rejects it during boundary verification. Replace it with `OrderPlaced` or an intentionally exposed query API.

Architecture checks **do not prove the listener bean exists at runtime**, events publish properly, transactions commit, or emails are sent. Behavioral tests are required for those.

## 11. Testing listeners in the right package

### 11.1. Unit testing handler logic

Placing the test in the same Java package as a package-private listener lets you call its method directly without making the class `public`:

~~~java
package com.example.shop.notification.internal;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import com.example.shop.ordering.events.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderNotificationListenerTest {

    @Test
    void delegatesEventToNotificationService() {
        ConfirmationSender sender = mock(ConfirmationSender.class);
        OrderNotificationListener listener = new OrderNotificationListener(sender);
        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-25T08:00:00Z")
        );

        listener.on(event);

        verify(sender).sendConfirmation(event.eventId(), event.orderId());
    }
}
~~~

This test targets **the listener version located in `notification.internal` from section 9**. If using the `notification.internal.listener` layout from section 5, place the test in that same package and use the corresponding implementation. The two identically named classes in those two sections are **alternative layouts**, not intended to coexist in one project.

This unit test verifies delegation to the internal service; it **does not prove** Spring discovered the annotation, the listener runs after commit, or execution is asynchronous.

### 11.2. Verifying the publisher with `PublishedEvents`

Spring Modulith offers `PublishedEvents` to collect events during a module test:

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderingEventTest {

    @Autowired
    OrderFacade orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID expectedId = orders.placeOrder(validRequest());

        assertThat(events.ofType(OrderPlaced.class))
                .extracting(OrderPlaced::orderId)
                .contains(expectedId);
    }

    private PlaceOrderRequest validRequest() {
        // Write a test fixture matching your project's domain and repository.
        throw new UnsupportedOperationException("Provide valid fixture");
    }
}
~~~

`OrderFacade`, `PlaceOrderRequest`, and `validRequest()` are illustrative components requiring real implementations and fixtures before execution. This test demonstrates verifying event publication, not proving subscribers finished processing.

### 11.3. Integration tests must prove listeners actually work

Using `@ApplicationModuleTest` or an appropriate Spring integration test, verify bean wiring, transaction semantics, and listener side effects. Focus on:

1. **Commit:** create an order via a service with a real transaction; confirm the `AFTER_COMMIT` listener executes its side effect.
2. **Rollback:** roll back the publisher's transaction after publishing; confirm the post-commit listener executes no side effects.
3. **Async:** wait on a verifiable condition rather than assuming side effects finish the moment the publisher method returns.
4. **Failure:** simulate sender failure; check publications and error states per configured infrastructure.
5. **Retry:** redeliver the same event ID; verify no duplicate side effects are created.

A common pitfall is annotating the test method itself with `@Transactional` and letting Spring Test roll back at the end. Without a real commit, `AFTER_COMMIT` listeners do not run even when the application is configured properly. Establish a committing transaction boundary—such as a Spring-managed service or `TransactionTemplate`—and use proper async waiting.

## 12. Dependency direction between listeners and internal services

A listener should be a **thin adapter**: receive the event, check required contract inputs, call an internal business service in the same module, and record the outcome. Putting raw SQL, email, HTTP, and retry logic directly inside `on(...)` makes testing and transaction control hard.

Example:

~~~text
notification/internal/
    OrderNotificationListener.java
    ConfirmationService.java
    NotificationRepository.java
    EmailGateway.java
~~~

~~~java
@Component
class OrderNotificationListener {

    private final ConfirmationService confirmations;

    OrderNotificationListener(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.handleOrderPlaced(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

`ConfirmationService` can handle deduplication, query allowed APIs, persist notification records, and invoke the appropriate gateway. This keeps the listener tied to the receiving module's package while business logic remains reusable and independently testable.

**Never create an application-wide `common.listeners` package just to hold all event handlers.** A "shared" package obscures which module owns the data and reaction flow, and easily invites dependency cycles or cross-module internal imports.

## 13. Transactions and registry tied to real listeners

Because `@ApplicationModuleListener` is a transaction-conditional event receiver, package placement is only half the design. Understand how events flow:

~~~mermaid
sequenceDiagram
    participant O as ordering
    participant DB as Database
    participant E as Spring events
    participant N as notification listener
    O->>DB: Save order in transaction
    O->>E: publish OrderPlaced
    alt Commit succeeds
        O->>DB: Commit
        E-->>N: Trigger AFTER_COMMIT
        N->>N: Process notification
    else Rollback
        O->>DB: Rollback
        Note over E,N: AFTER_COMMIT is not invoked
    end
~~~

The diagram depicts the post-commit listener trigger condition. In practice, an async listener may start at a different time than when the publishing service returns its response.

### 13.1. Post-commit does not mean guaranteed delivery

If the process stops between publisher commit and listener completion, the handler may not have finished. If the handler sends an email and crashes before recording completion, recovery may send the email again.

Spring Modulith includes the **Event Publication Registry** to track publications for supported listeners when appropriate persistence is configured. It helps detect incomplete publications and supports recovery/resubmission strategies. However, **listener annotations and package placement do not by themselves provide exactly-once guarantees or infinite retries**.

### 13.2. Each module owns idempotency for its side effects

`notification` can use `eventId` to avoid duplicate notifications; `analytics` can record `eventId` in the same transaction that updates metrics. Because one event can be received by multiple listeners, track processing state per **consumer/listener and event**, avoiding treating success in one module as completion in another.

A simple model:

~~~text
OrderPlaced(eventId=E100, orderId=O200)
   |
   +--> notification: E100 already processed? => send or skip
   |
   +--> analytics: E100 already processed?    => increment metrics or skip
~~~

Record processed markers in the same transaction as internal data updates whenever possible. For external APIs like email, evaluate idempotency keys or deduplication policies because local database transactions do not cover external side effects.

## 14. When multiple listeners subscribe to the same event type

Having listeners across multiple packages means **each eligible bean can be triggered**, not that they form a competing-consumer queue group like a message broker.

| Pattern | How it behaves | What to note |
| --- | --- | --- |
| Two `@EventListener` methods receiving `OrderPlaced` | Both eligible handlers are invoked by the dispatcher | Does not split work so only one handler runs |
| Two `@ApplicationModuleListener` methods receiving `OrderPlaced` | Each listener is a configured post-commit reaction | Can have two separate publications/processing states when supported by the registry |
| Multiple consumers on a single broker queue | Delivered per broker/consumer-group semantics | Never infer broker semantics from Spring events |
| Two active instances of the same listener | May process the same event twice if two beans were registered accidentally | Check bean registration and each subscriber's purpose |

Never use `@Order` or package naming to guarantee business ordering across asynchronous modules. If step B must wait for step A, model that dependency/workflow explicitly via business outcomes, state, or a follow-up event. Simply having multiple listeners on one event gives neither ordering nor cross-module atomicity.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting an email listener in `ordering` because `ordering` emits the event | Publisher depends on notification implementation | Move listener to `notification.internal` |
| Putting `OrderPlaced` in `ordering.internal` | Consumers must import an internal package | Expose the event in `ordering`'s API or named interface |
| Moving a listener to the root package so Spring sees it | Accidentally turns an implementation class into default API | Keep it in an internal subpackage and fix component scan/bean registration |
| Creating a `listeners` package without declaring a bean | Spring never registers the handler | Add `@Component` or an appropriate bean declaration |
| Confusing Java `public` with public module API | Hard-to-control internal dependencies | Run `ApplicationModules.verify()` |
| Using `@EventListener` to send emails before commit | May emit side effects for rolled-back orders | Use a post-commit listener when business rules require it |
| Using `@Async` and assuming events are durable | Pending work lost on process stop | Configure registry/persistence and recovery when needed |
| Letting a listener directly call another module's repository | Leaks data ownership | Use event payloads or public query APIs |
| Creating duplicate handlers from double scanning | Side effects execute twice | Check bean definitions and each listener's responsibility |
| Tests only calling `on(event)` directly | Misses scanning and transaction bugs | Add integration tests with Spring context and real commits |

## 16. Workflow for designing listeners by package

A practical workflow for adding a new reaction in a modular monolith:

1. **Identify the module owning the reaction.** For example, sending confirmations belongs to `notification`, not `ordering`.
2. **Select the source contract.** Verify the event genuinely states what to react to; `OrderPlaced` is not the same as `PaymentCaptured`.
3. **Check the exposed API.** Place the event in the root API or a named interface; declare dependency constraints if needed.
4. **Create the listener in the consumer's internal package.** Add `@Component` and the appropriate annotation; keep the handler thin.
5. **Determine transaction semantics.** Should the reaction wait until after commit or run synchronously in the source transaction?
6. **Design error handling.** Does a failed listener need retries? Is registry/persistence configured? What is the idempotency key?
7. **Verify Spring registration and boundaries.** Run architecture tests, module tests, and integration tests when side effects exist.
8. **Add observability.** Log/measure by `eventId`, listener, processing status, and attempt count; avoid unnecessary sensitive data in logs.

## 17. Practice exercise

**Scenario:** An application has `ordering`, `notification`, and `analytics`. The ordering module publishes `OrderPlaced` when an order succeeds; the other two modules must react after the data commits.

### Part A — Package organization

Create `ordering.events.OrderPlaced` and `ordering.events.package-info.java` declaring `@NamedInterface("events")`. In `notification`, create a listener in `notification.internal` (or `notification.internal.listener` if internal services have matching visibility). In `analytics`, create the corresponding listener in its internal package.

Verify whether `ordering.internal.OrderingService` imports any classes from `notification` or `analytics`. The goal is **zero source-code dependencies from publisher to consumers**.

### Part B — Verifying listener registration

Test these cases in sequence:

1. Remove `@Component` from a listener not declared as a bean elsewhere; verify Spring does not register it.
2. Move the listener outside component-scan scope; identify why it does not receive events.
3. Restore its location under `com.example.shop` and the appropriate annotation; verify the bean registers.
4. Add an analytics listener in its own module; prove the publisher requires no changes.

### Part C — Testing transactions and failures

Write a test ensuring the event is published when order creation succeeds. Then intentionally roll back the source transaction and verify the `AFTER_COMMIT` listener does not send an email. Simulate an email failure after commit, track the publication in the configured registry, and reprocess the same `eventId` to prove duplicate-sending protection.

### Part D — Acceptance checklist

| Criterion | Evidence |
| --- | --- |
| Listener resides in the module owning the side effect | Package layout and architecture review |
| Event contract belongs to public API | `@NamedInterface` or root API; `verify()` PASS |
| Spring discovers the handler | Spring context contains the bean and listener triggers in scenarios |
| Publisher is unaware of consumers | No consumer implementation imports in the publishing module |
| Rollback does not trigger post-commit side effects | Transaction integration test PASS |
| Retry does not duplicate work | Idempotency test by event ID |
| Failures can be investigated | Metrics/logs/registry identify the affected event and listener |

## 18. Self-check questions

**Q1. If `OrderPlaced` is published by `ordering`, where should the email-sending listener live?**

In `notification`, ideally inside an internal implementation package like `notification.internal`. The `OrderPlaced` contract remains in `ordering`'s exposed API.

**Q2. Does simply creating a `notification.listener` package make Spring receive events automatically?**

No. The class must be managed by Spring as a bean and the method registered via a listener mechanism. Packages only organize source code and affect component scanning scope.

**Q3. Why should listener implementations stay inside a module's internal subpackage?**

Because a listener is not a contract other modules call directly. Keeping it internal preserves a small API surface and makes implementation changes easy.

**Q4. Does `ApplicationModules.verify()` prove the listener sent an email successfully?**

No. It verifies architectural dependencies; integration tests or side-effect tests are needed to prove runtime behavior.

**Q5. If two listeners subscribe to the same event, does only one run like a queue consumer group?**

No. Standard Spring application events dispatch to all eligible handlers. Consumer groups are a messaging broker concept with a different delivery model.

**Q6. Does using `@ApplicationModuleListener` guarantee every event is processed exactly once?**

No. Design the registry, recovery, and idempotency per requirements; the system may reprocess a publication after failures.

## 19. Conclusion

**"Listeners by package" means placing each event reaction in the module that truly owns that behavior.** In Spring Modulith, the publisher and event contract belong to the publishing module; each consumer implements its listener in its own internal package and imports only the exposed event API. This structure minimizes direct coupling, keeps module boundaries verifiable, and lets each reaction evolve independently.

Packages alone only define ownership and influence component scanning. Event reception also depends on bean registration, listener annotations, and transaction boundaries. To make listeners reliable in practice, combine **post-commit handling**, the **Event Publication Registry when configured**, **retries and idempotency**, architectural tests alongside runtime tests, and per-consumer observability.
