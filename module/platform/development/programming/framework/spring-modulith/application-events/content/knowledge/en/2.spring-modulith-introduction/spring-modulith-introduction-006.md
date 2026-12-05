# Integrating Spring Modulith with Spring Boot

## 1. Why Does Spring Modulith Integrate Naturally with Spring Boot?

Spring Boot simplifies building and operating Java applications through auto-configuration, dependency injection, transaction management, testing, and monitoring. Spring Modulith adds a layer for organizing **business modules within the same Spring Boot application**: detecting module boundaries, verifying dependency relationships, generating architectural documentation, module-scoped testing, and supporting communication via application events.

Within the scope of **SPRING_MODULITH_APPLICATION_EVENTS**, the integration goal is to let modules announce business events through Spring while other modules listen and handle them without directly calling each other's implementations. For instance, the `orders` module completes an order and publishes `OrderPlaced`; the `notifications` module receives the event to send a notification. Both modules still belong to **one Spring Boot deployment process**, yet responsibilities and dependencies are cleanly controlled.

After this lesson, you will be able to:

- Bootstrap a Spring Boot application integrated with Spring Modulith and choose suitable dependencies.
- Organize packages so Spring Modulith detects business modules.
- Use `ApplicationEventPublisher` and `@ApplicationModuleListener` to communicate after a transaction commits.
- Distinguish in-memory event mechanisms from durable tracking and recovery of event publications.
- Verify module architecture, test events, and identify common deployment issues.

> **Scope:** This lesson covers integration inside a single Spring Boot application, focusing on application events. Spring Modulith does not automatically turn an application into microservices or guarantee message delivery to an external broker merely via `publishEvent`.

## 2. Relationship Among Spring Boot, Spring Framework, and Spring Modulith

| Component | Responsibility | Role in Event-Based Communication |
|---|---|---|
| Spring Framework | `ApplicationEventPublisher`, `@EventListener`, `@TransactionalEventListener`, transactions, and `@Async` | Provides the infrastructure for publishing and handling events within the application. |
| Spring Boot | Auto-configures beans, transaction manager, datasource, async executor, test context, and Actuator | Wires infrastructure components together and supplies operational configuration. |
| Spring Modulith | Module detection, dependency verification, module testing, dedicated listeners, and the event publication registry | Applies module conventions and supports reliable event delivery across modules. |

Spring Modulith builds on Spring's existing event mechanism; it does not require a separate "event bus" for in-process modules to communicate. You still use `ApplicationEventPublisher` just as in Spring Framework. Spring Modulith's features clarify the **publishing unit**, **consuming unit**, and **processing state** of events.

### 2.1. When Should You Use It?

Suppose an e-commerce application consists of `orders`, `inventory`, and `notifications`:

- `orders` only needs to know that an order was created successfully.
- `inventory` needs to reserve stock quantities.
- `notifications` needs to send an email or notification.

If `OrderService` directly calls `InventoryService` and `NotificationService`, changes in consuming modules can propagate back to the order-creation module. With application events, `orders` publishes `OrderPlaced`, and other modules register listeners to handle their own business logic. This is a good choice when business requirements allow **post-commit processing, potential asynchrony, and some latency**. For operations requiring an immediate result to decide whether to commit the order, consider a synchronous call through the module's public API rather than forcing everything into events.

## 3. Preparing the Spring Boot Application

### 3.1. Version and Dependency Management

Create a Spring Boot application as usual (Spring Initializr or an existing project), then add the **Spring Modulith BOM** so Modulith libraries share a consistent version set. The Maven snippet below illustrates only the entries to add to `pom.xml`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>REPLACE_WITH_COMPATIBLE_MODULITH_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- Integrate core Modulith features -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>

    <!-- Support testing modules and events -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The Spring Modulith version must be **compatible with your project's Spring Boot/Spring Framework version**. Choose a matching version pair from the compatibility documentation of the release you are using rather than copying version numbers from another release's example. With Gradle, apply the same principle: import the BOM (or corresponding dependency management mechanism), then declare the core starter and test starter.

When a **durably persisted event publication registry** is needed, add a persistence mechanism matching your infrastructure, such as the JDBC starter for applications using Spring JDBC and a relational database:

```xml
<!-- Only add when choosing JDBC registry implementation -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
```

Spring Modulith offers other storage options depending on release and technology (such as JPA). Not every application needs every starter. Declaring dependencies **does not replace** configuring the datasource, transaction manager, event publication table, and corresponding recovery mechanisms.

### 3.2. Placing the Main Class and Organizing Packages

With convention-based package structure, Spring Modulith treats direct subpackages of the application's root package as **application modules**:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java          // Public event for other modules
│   ├── OrderService.java         // Publisher
│   └── internal
│       └── OrderRepository.java  // Internal implementation details
├── inventory
│   ├── InventoryListener.java    // Consumer
│   └── internal
│       └── StockRepository.java
└── notifications
    ├── NotificationListener.java
    └── internal
        └── NotificationSender.java
```

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

`@SpringBootApplication` initializes the Spring context and scans components across subpackages. `@EnableAsync` enables execution of methods marked with `@Async`; this configuration is essential for asynchronous listeners such as `@ApplicationModuleListener`. In production, configure an appropriate executor rather than assuming arbitrary amounts of asynchronous work will be handled safely.

**Distinguishing two meanings of "module":** Spring Modulith business modules are primarily determined from package structure and dependency rules. You are not required to split every module into a Maven/Gradle subproject. Splitting into multiple build modules is a separate architectural decision.

### 3.3. Defining the Module's Public API

In a simple organization, types needed by other modules—including the `OrderPlaced` event—are placed in the `orders` root package. Classes inside `orders.internal` are considered internal details and should not be directly depended upon by other modules.

An event should carry **data describing what happened** (`orderId`, timestamp, correlation ID if needed) rather than carrying JPA entities or services. That avoids lazy association access when listeners run after commit, limits coupling to internal models, and facilitates publication persistence and recovery.

## 4. End-to-End Example: Placing an Order and Publishing an Application Event

### 4.1. Defining the Event

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
```

A `record` is well suited to represent immutable event data. Name it in the **past tense** to express an event that already occurred. `OrderPlaced` is the communication contract; listeners should not rely on the implementation classes `OrderService` or `OrderRepository` to inspect `orders` internals.

### 4.2. Publisher Inside the Order-Creation Transaction

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = orders.save(Order.from(command));
        UUID orderId = order.id();

        publisher.publishEvent(new OrderPlaced(orderId, Instant.now()));
        return orderId;
    }
}
```

This is an **illustration of the business flow**: `OrderRepository`, `Order`, and `PlaceOrderCommand` are types in the `orders` module that need to be defined according to the actual domain model. The crucial point is that saving the order and calling `publishEvent(...)` happen inside the same `@Transactional` method.

Calling `publishEvent(...)` **does not mean the database has committed at the moment of the call**. Spring dispatches the event to its listener infrastructure; actual behavior and execution timing depend on the listener type. A standard `@EventListener` may run immediately on the current thread, whereas a transactional listener waits until after commit by default.

### 4.3. Listener in Another Module

```java
package com.acme.shop.notifications;

import com.acme.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationListener {

    private final NotificationService notifications;

    NotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
```

`NotificationService` is an internal API of the `notifications` module responsible for interfacing with the notification delivery system. `NotificationListener` depends only on the public event type `orders.OrderPlaced`. The two modules communicate without `OrderService` injecting `NotificationService`.

`@ApplicationModuleListener` is a convenience annotation from Spring Modulith designed for cross-module event handling. In releases supporting this annotation, it combines **transactional event listener**, **async execution**, and **a dedicated transaction for listener execution**. Actual behavior still depends on enabling async infrastructure and a valid transaction manager.

```mermaid
flowchart TD
    A["HTTP request: create order"] --> B["OrderService.placeOrder()"]
    B --> C["Save order in transaction"]
    C --> D["publishEvent(OrderPlaced)"]
    D --> E{"Source transaction committed successfully?"}
    E -->|Yes| F["NotificationListener handles after commit"]
    E -->|Rollback| G["AFTER_COMMIT listener does not run"]
    F --> H["NotificationService"]
    H --> I["Send notification / update status"]
```

### 4.4. What Happens with Each Listener Type?

| Listener Type | Typical Execution Timing | Suitable For |
|---|---|---|
| `@EventListener` | When the event is published; synchronous on the publisher's thread by default | Fast, same-thread handling; requires care around transactions and exceptions. |
| `@TransactionalEventListener` with `AFTER_COMMIT` | Once the publisher's transaction commits successfully | Side effects that must only run after business data has been saved successfully. |
| `@ApplicationModuleListener` | Post-commit transactional listener integrating asynchronous execution and its own processing transaction | Inter-module communication, reducing latency on the order-creation flow. |

`@TransactionalEventListener` uses the `AFTER_COMMIT` phase by default. When an event is published **outside a transaction**, transactional listeners normally do not execute unless `fallbackExecution` is enabled. Therefore, confirm that event-publishing call paths always have an active transaction if the design relies on after-commit execution.

With a synchronous `@EventListener`, an exception thrown by the listener can propagate back to the publisher and roll back the current transaction. With a post-commit listener, the order-creation transaction has already finished; a notification failure **cannot automatically roll back an already-committed order**. This distinction must be reflected in the business flow and error-handling strategy.

## 5. Transaction System, Async, and Event Delivery Guarantees

### 5.1. Commit Is a Business Boundary

Suppose `placeOrder` holds a transaction:

1. Save the order to the database.
2. Call `publishEvent(new OrderPlaced(...))`.
3. If the transaction rolls back, the `AFTER_COMMIT` listener does not send the email.
4. If the transaction commits, the listener can be triggered to run.

This condition prevents sending notifications for rolled-back orders. However, after commit, the process may crash, the executor may be overloaded, or the listener may throw an exception. **After-commit only orders execution; it does not automatically guarantee event recovery across all failures.**

### 5.2. What Problem Does the Event Publication Registry Solve?

Spring Modulith provides the **event publication registry** mechanism to track event delivery to listeners. When integrated with durable storage (such as JDBC/JPA depending on options supported by your release), the system can store pending publications and mark them completed after the listener finishes successfully.

Logical state examples:

| Moment | State to Observe | How to React |
|---|---|---|
| Order transaction committed, listener has not run yet | Incomplete publication | Retain so the listener can be recovered/reprocessed. |
| Listener finishes successfully | Publication marked completed | No need to re-run completed publications. |
| Listener fails or application stops | Publication remains incomplete | Investigate the failure and use supported resubmission/replay mechanisms. |

Distinguish **recording publications** from **automatic retries**. Retrying on startup, on a schedule, or conditionally depends on the Spring Modulith version and application configuration; do not assume every release automatically retries indefinitely. Check the resubmission mechanism in use, criteria for detecting incomplete publications, and how backlogs are monitored.

Choosing the JDBC or JPA starter also entails operational prerequisites:

- Datasource and transaction manager are properly configured by Spring Boot.
- The event publication schema exists, either managed by migrations or through intentional initialization per release.
- The event table and business data reside in the appropriate database/transaction when atomicity on the publisher side is required.
- Events can be serialized and deserialized by the serialization mechanism in use; evaluate impact when changing event types or schemas.
- A procedure exists to inspect and handle backlogged publications when deploying new versions.

If you only use in-memory events without persistence, the application **cannot reliably recover** publications lost during an abrupt process crash.

### 5.3. Retries Always Go Hand in Hand with Idempotency

A publication can be reprocessed if executing the side effect succeeded yet the listener failed before marking completion. Thus, consumers should be designed around **at-least-once delivery that may cause duplicate processing**, rather than relying on an "exactly-once" assumption.

For example, an inventory reservation listener should use `orderId` as a business key to ensure each order creates at most one reservation:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // This method must be safe if invoked with the same orderId multiple times.
    inventory.reserveIfAbsent(event.orderId());
}
```

The `reserveIfAbsent` method in the example must have a **unique constraint in the database** (or equivalent atomic mechanism) and run in an appropriate transaction. An `if (!exists) save(...)` check without a unique constraint is vulnerable to race conditions. For external services like email, payment APIs, or message brokers, prefer passing an idempotency key if supported by the receiver and persisting a reconcilable delivery status.

Note further: "email sent successfully" and "sent status saved successfully" are two distinct operations; no standard database transaction automatically turns them into a single atomic transaction.

### 5.4. Configuring the Async Executor in Spring Boot

Asynchronous listeners use Spring's executor. Under realistic traffic, choose thread pool size, queue capacity, and rejection behavior matching consumer I/O characteristics. Sharing a single executor between slow email sending and critical business logic can cause queue congestion.

Example of configuring a dedicated executor for listeners:

```java
package com.acme.shop;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class EventExecutorConfig {

    @Bean("eventTaskExecutor")
    Executor eventTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("modulith-event-");
        executor.initialize();
        return executor;
    }
}
```

The `eventTaskExecutor` bean only takes effect when **referenced by the running listener/async infrastructure**; naming a bean arbitrarily does not mean every `@ApplicationModuleListener` will automatically use it. When executor isolation is needed, configure it explicitly using the annotation's executor selection capability in your release or Spring's `AsyncConfigurer`. Also define a rejection policy when the queue is full and monitor load to avoid dropping or stalling work.

Do not assume callback ordering between two asynchronous listeners receiving the same event. If strict step ordering is required, model the workflow explicitly and use an appropriate coordination mechanism.

## 6. Verifying Module Boundaries in a Boot Application

A key strength of Spring Modulith is **catching dependency mistakes right in tests**, such as `notifications` directly accessing `orders.internal.OrderRepository` instead of depending only on public events/APIs.

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In convention-based configuration, Spring Modulith detects modules from subpackages and verifies supported architectural constraints. This test should be part of your CI pipeline. Do not treat a successful Boot startup as proof that module boundaries are sound: dependency injection can still work even with tightly coupled package design.

If you need to adjust module visibility or the scope of referenceable APIs, use Modulith metadata declarations appropriate for your release rather than making every internal class `public` just to bypass architecture errors.

## 7. Testing Publishers and Listeners

### 7.1. Testing That the Publisher Emits the Right Event

Spring Modulith provides `@ApplicationModuleTest` to initialize a test context around a module and `PublishedEvents` to observe published events. Example test placed in package `com.acme.shop.orders`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderModuleTests {

    @Autowired OrderService orders;
    @Autowired PublishedEvents publishedEvents;

    @Test
    void publishesOrderPlaced() {
        // Prepare valid data and command using the module's fixture.
        PlaceOrderCommand command = TestOrders.validCommand();
        var orderId = orders.placeOrder(command);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(orderId));
    }
}
```

`TestOrders.validCommand()` is an illustrative fixture; a real project needs to provide command initialization and an appropriate test database. This test verifies **that the event was published**, not that asynchronous listeners have finished their side effects.

### 7.2. Testing Post-Commit Listeners

To verify listeners and persistence, write tests where transactions genuinely commit, using appropriate wait conditions when running asynchronously. Avoid asserting results immediately after `publishEvent` or relying on fixed `Thread.sleep(...)` calls; scheduling timings vary between developer machines and CI.

Scenarios worth testing:

1. **Successful commit:** The listener is triggered and updates state accurately; use Spring Modulith's `Scenario` utility (if supported in your release) or await a condition with a timeout.
2. **Rollback:** An `AFTER_COMMIT` listener produces no side effects.
3. **Transient error:** Listener throws an exception; the durable publication can still be detected as incomplete.
4. **Retry:** Reprocessing the same `orderId` does not create duplicate reservation records.
5. **Architecture:** The `ApplicationModules.verify()` test still passes after adding a new consumer.

In tests annotated with `@Transactional` directly on the test method, the transaction may **roll back at the end of the test**. That prevents post-commit listeners from running as expected. Ensure a transaction actually commits, or use test transaction management utilities compatible with Spring Test when verifying this path.

## 8. Auto-Configuration, Observability, and Operations

Spring Boot integrates infrastructure pieces so Modulith works, yet the development team must still define operational conditions clearly.

| Area | What to Verify | Consequence if Ignored |
|---|---|---|
| Dependency/BOM | Spring Boot and Spring Modulith compatibility; starters matching requirements | Classpath errors, auto-configuration issues, or behavioral differences across releases. |
| Transaction | Publisher method genuinely runs inside a transaction; correct datasource | Post-commit listeners do not run or execute at unexpected times. |
| Async | `@EnableAsync` and resource-bounded executor | Listeners do not run as expected or work queues back up. |
| Registry | Publication store, schema, transactions, and replay strategy verified | Events can be lost or backlogged unnoticed. |
| Observability | Logs include `orderId`/correlation ID, latency and backlog metrics; Actuator/tracing if configured | Hard to tell who published, who received, and why a listener failed. |
| Idempotency | Side effects do not produce wrong results when an event is reprocessed | Double stock deductions, duplicate notifications, or duplicate records. |

Example of structured logging in a consumer:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    log.info("Processing OrderPlaced orderId={}", event.orderId());
    inventory.reserveIfAbsent(event.orderId());
    log.info("Processed OrderPlaced orderId={}", event.orderId());
}
```

In the example above, `log` is the class logger (such as SLF4J) and `inventory` is an injected dependency. Do not write sensitive payloads, access tokens, or personal data directly to logs. You can include a correlation ID to connect the flow across HTTP → publisher → listener → external systems.

When integrating Boot Actuator and observability tools, prioritize tracking **incomplete publication count**, **listener processing duration**, **failure count**, **async queue depth**, and **retry latency**. Availability of individual metrics/tracing spans depends on enabled libraries and versions; where automatic instrumentation is absent, add measurements at business checkpoints.

## 9. Common Design Mistakes

| Symptom | Possible Cause | How to Address |
|---|---|---|
| `@ApplicationModuleListener` does not react to events | Publisher is not in a transaction, async is not enabled, or bean is not scanned | Check actual transaction, `@EnableAsync`, package scan, and listener annotations. |
| Email sent even when order rolls back | Used synchronous listener executing side effects too early | Switch to a post-commit listener when required by business rules. |
| Order committed yet notification never sent or recovered | Only in-memory events used; no durable registry or replay | Configure a durable publication registry and operate replay. |
| Listener slows down HTTP request | Used synchronous `@EventListener` or heavy work on publisher thread | Evaluate async/after-commit listeners and an appropriate executor. |
| Stock deducted twice | Assumed listener runs exactly once | Use idempotency keys, unique constraints, and atomic update logic. |
| `notifications` module imports `orders` internal repository | Wrong public contract placement, violating module boundaries | Expose needed events/APIs and re-verify with `ApplicationModules.verify()`. |
| Publisher test passes yet business flow is still broken | Only verified event publication | Add commit, consumer, replay, idempotency, and data-state verification tests. |
| New event breaks old publication records | Changed event type/schema without a compatibility plan | Manage event schema evolution and test recovery during upgrades. |

## 10. Roadmap for Adopting in a Real Project

**Step 1 — Define business boundaries.** List event-publishing/receiving modules and scenarios requiring synchronous responses. For instance, placing an order emits `OrderPlaced`, while updating inventory or sending emails are post-processing tasks.

**Step 2 — Bootstrap Boot + Modulith.** Configure dependency management, core starter, and test starter for a compatible release; place the `@SpringBootApplication` class in the root package so modules are detected accurately.

**Step 3 — Create event contracts.** Use immutable DTOs/records containing required fields; keep events in the publisher's public API and avoid referencing internal entities.

**Step 4 — Publish events inside transactions.** After business state changes, use `ApplicationEventPublisher`. Verify that rollbacks do not trigger post-commit consumers.

**Step 5 — Create listeners.** For cross-module post-processing, consider `@ApplicationModuleListener`; configure async and transactions appropriately.

**Step 6 — Make processing reliable.** Choose a durable registry when losing events is unacceptable; add controlled replay, idempotency, and observability.

**Step 7 — Test and monitor.** Run `ApplicationModules.verify()`, publisher tests, post-commit consumer tests, and failure/recovery scenarios; monitor backlogged publications in production.

## 11. Summary and Self-Check Questions

Integrating Spring Modulith with Spring Boot reuses Spring's `ApplicationEventPublisher`, transaction management, dependency injection, and testing tools. What it adds is **explicit module boundaries** and **publication management mechanisms** that let modules communicate with looser coupling. When using post-commit events, distinguish three separate events: **the event was published**, **the business transaction committed**, and **the listener succeeded**. They do not occur at the same moment and do not share the same guarantees.

Check your understanding with these questions:

1. Why should `OrderPlaced` live in `orders`' public API rather than in `orders.internal`?
2. When `placeOrder` rolls back, how can `@EventListener` and `@ApplicationModuleListener` behave differently?
3. Why is after-commit alone not enough to recover an email if the process stops right after commit?
4. Why does an event publication registry not eliminate the idempotency requirement in consumers?
5. Which two different aspects do `ApplicationModules.verify()` and `@ApplicationModuleTest` test?

**Key takeaway:** Spring Modulith helps organize a Spring Boot application into manageable business modules communicating via application events. End-to-end reliability still requires transaction design, publication persistence, recovery mechanisms, idempotency, and observability tailored to your system's requirements.
