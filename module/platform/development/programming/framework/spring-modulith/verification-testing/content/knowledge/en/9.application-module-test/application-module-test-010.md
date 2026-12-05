# ScenarioTestBootstrapper and Testing Event Flows in Spring Modulith

## 1. Why Test an Entire Event Flow?

In a Spring Modulith application, a use case may publish a domain event for another component to process afterward. For example, `order` accepts a request, persists data, and emits `OrderRequested`; a listener picks up the event after transaction commit, executes business logic, and emits `OrderHandled`. Merely checking that `OrderRequested` was published is **not enough** to prove the listener ran or updated data properly, especially under asynchronous processing.

The name **ScenarioTestBootstrapper** in the topic title describes the need to *bootstrap tests around event-driven scenarios*. In Spring Modulith's public API, there is no standard annotation or bootstrap mode named `@ScenarioTestBootstrapper`. The tool documented in references and Javadoc is **`org.springframework.modulith.test.Scenario`**, a DSL injected as a JUnit method parameter in classes annotated with `@ApplicationModuleTest`. `Scenario` lets you express **stimulus → expected outcome → wait condition → assertion → cleanup**.

This lesson belongs to the **ApplicationModuleTest** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum: building skills to verify module boundaries via `ApplicationModules`, test with `@ApplicationModuleTest`, verify events, databases, and integrations, and set up CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

- Distinguish `PublishedEvents` from `Scenario` and pick the right tool for the testing goal.
- Write `scenario.publish(...)` and `scenario.stimulate(...)` to wait for matching-ID events or database state changes.
- Understand how **new transactions** affect `@TransactionalEventListener`, asynchronous listeners, and test rollbacks.
- Configure timeouts, assert event non-arrival, clean up data, and diagnose timed-out tests.
- Choose the appropriate module scope for cross-module event flows and integrate verification into CI.

## 2. Three Frequently Confused Concepts

| Concept | Official API | What does it verify? |
| --- | --- | --- |
| **Module bootstrap** | `@ApplicationModuleTest` with `BootstrapMode` | Which beans from the target module and dependencies initialize in the context? |
| **Capturing published events** | `PublishedEvents`/`AssertablePublishedEvents` | Was the event published during the test with the expected payload? |
| **Testing event flows** | `Scenario` | After a stimulus action/event, does the resulting event or state appear **within the wait timeout**? |

`Scenario` **does not replace** `@ApplicationModuleTest`: the test still needs the required application context, listeners, and transaction manager. `Scenario` also **does not automatically create** databases, message brokers, or modules outside the selected scope.

A simple flow:

```mermaid
sequenceDiagram
    participant Test as JUnit + Scenario
    participant UseCase as OrderWorkflow
    participant DB as Database
    participant Listener as OrderEventHandler
    Test->>UseCase: stimulate(requestOrder)
    UseCase->>DB: INSERT order (in transaction)
    UseCase-->>Listener: publish OrderRequested
    Note over DB,Listener: Transaction commit
    Listener->>DB: INSERT order_receipt (async)
    Listener-->>Test: publish OrderHandled
    Test->>DB: assert receiptExists(orderId)
```

For this diagram to hold in a real environment, the listener must be loaded, event processing must be configured, and the transaction must commit; the sections below work through each requirement in detail.

## 3. Structure of a `Scenario` Test

Spring Modulith allows injecting `Scenario` directly as a `@Test` method parameter:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderEventFlowTests {

    @Test
    void eventFlow(Scenario scenario) {
        // Declare stimulus, expected outcome, and verification step here.
    }
}
```

The general flow has four parts:

1. **Stimulus:** `scenario.publish(event)` to publish an input event, or `scenario.stimulate(() -> service.method())` to invoke a real use case.
2. **Execution tuning:** set timeouts via `andWaitAtMost(Duration)` or customize Awaitility details via `customize(...)`; optionally add `andCleanup(...)` to clean up data after the Scenario completes.
3. **Expectation:** `andWaitForEventOfType(Event.class)`/`forEventOfType(...)` to wait for an event, or `andWaitForStateChange(...)`/`forStateChange(...)` to observe state.
4. **Terminal check and verification:** `toArriveAndVerify(...)`, `toArrive()`, `andVerify(...)`, or `notToArrive()` depending on the expectation type. Execution actually begins when the terminal method is invoked.

A concise snippet to read the structure (business types will be defined in the hands-on section):

```java
scenario.stimulate(() -> workflow.request(orderId, "SKU-01"))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(OrderHandled.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event -> {
            assertThat(event.sku()).isEqualTo("SKU-01");
        });
```

Crucially, the `matching(...)` predicate must bind the scenario's **correlation ID** (`orderId`). Waiting only on `OrderHandled.class` could let an event from another test or operation falsely pass the test.

## 4. Preparing a Runnable Example: JDBC, Transactions, and Async Listeners

To clearly observe *event → transaction commit → listener → data → result event*, the example uses **a single `order` module** and an H2 test database. Keeping the listener in the same module lets the demo run in `STANDALONE`; moving the listener to another module is covered in section 9.

Environment assumptions: Java 17+, Spring Boot 3.x, compatible Spring Modulith 1.x, JUnit Jupiter, AssertJ. With Spring Boot 4 / Spring Modulith 2.x, verify the BOM, starters, and Javadoc of your actual stack before copying dependencies.

### 4.1. Source structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   └── order/
│       ├── OrderRequested.java
│       ├── OrderHandled.java
│       ├── OrderWorkflow.java
│       ├── OrderReadModel.java
│       └── internal/
│           ├── OrderAsyncConfiguration.java
│           └── OrderEventHandler.java
└── test/
    ├── java/com/example/shop/order/OrderEventFlowTests.java
    └── resources/schema.sql
```

Under the default module structure, `order.internal` is an internal sub-package **within the `order` module**, not an independent module.

### 4.2. Required dependencies

Relevant Maven dependencies for the example (versions managed by a compatible BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

`spring-boot-starter-jdbc` plus H2 supplies `JdbcTemplate`, a datasource, and a suitable transaction manager for the demo. `Scenario` uses transactions, so the example includes a real test database rather than assuming a nonexistent transaction manager. For Spring Data JPA projects, use the transaction manager and repositories configured by the JPA stack along with appropriate migrations/schemas.

File `src/test/resources/schema.sql`:

```sql
CREATE TABLE orders (
    order_id VARCHAR(36) PRIMARY KEY,
    sku VARCHAR(80) NOT NULL
);

CREATE TABLE order_receipts (
    order_id VARCHAR(36) PRIMARY KEY,
    sku VARCHAR(80) NOT NULL
);
```

In a default setup with an embedded H2 datasource and Spring Boot SQL initialization, `schema.sql` runs when the test context initializes. If SQL initialization is disabled or an external datasource is used, configure `spring.sql.init.mode`, migrations, and schema cleanup accordingly.

### 4.3. Application configuration and event types

File `ShopApplication.java`:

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

File `OrderRequested.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderRequested(UUID orderId, String sku) {}
```

File `OrderHandled.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderHandled(UUID orderId, String sku) {}
```

Both events carry `orderId` as a correlation ID to avoid confusion with events from other orders.

### 4.4. Use case persisting data and publishing an event

File `OrderWorkflow.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWorkflow {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public OrderWorkflow(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void request(UUID orderId, String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        jdbc.update("INSERT INTO orders(order_id, sku) VALUES (?, ?)",
                orderId.toString(), sku);
        events.publishEvent(new OrderRequested(orderId, sku));
    }
}
```

`@Transactional` ensures writing the order and publishing the event occur within the same transaction. A listener using `@TransactionalEventListener(AFTER_COMMIT)` triggers **after the transaction succeeds**; if the transaction rolls back, an after-commit listener is not invoked.

### 4.5. Listener executing after commit on another thread

File `order/internal/OrderAsyncConfiguration.java`:

```java
package com.example.shop.order.internal;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
class OrderAsyncConfiguration {}
```

File `order/internal/OrderEventHandler.java`:

```java
package com.example.shop.order.internal;

import com.example.shop.order.OrderHandled;
import com.example.shop.order.OrderRequested;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderEventHandler {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    OrderEventHandler(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Async
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderRequested event) {
        jdbc.update("INSERT INTO order_receipts(order_id, sku) VALUES (?, ?)",
                event.orderId().toString(), event.sku());
        events.publishEvent(new OrderHandled(event.orderId(), event.sku()));
    }
}
```

This is a **listener inside the `order` module itself** so the example stays focused on `Scenario`. `@EnableAsync` lets `@Async` run after commit on an executor; in real systems, configure a bounded executor, error monitoring, and retry mechanisms as needed. The listener writes data before emitting the result event, so once `OrderHandled` arrives, the test can verify the receipt row exists.

### 4.6. Read model for observing state

File `OrderReadModel.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderReadModel {

    private final JdbcTemplate jdbc;

    public OrderReadModel(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public boolean hasReceipt(UUID orderId) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM order_receipts WHERE order_id = ?",
                Integer.class, orderId.toString());
        return count != null && count > 0;
    }
}
```

`hasReceipt(...)` returns a `boolean`, fitting state-change checks: `Scenario` treats `true` as sufficient to stop waiting. In production code, read models may use repositories, projections, or dedicated query APIs.

## 5. Test 1: Waiting for the Result Event and Verifying Payload

File `src/test/java/com/example/shop/order/OrderEventFlowTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderEventFlowTests {

    @Autowired OrderWorkflow workflow;
    @Autowired OrderReadModel readModel;
    @Autowired JdbcTemplate jdbc;

    private void deleteOrder(UUID orderId) {
        jdbc.update("DELETE FROM order_receipts WHERE order_id = ?", orderId.toString());
        jdbc.update("DELETE FROM orders WHERE order_id = ?", orderId.toString());
    }

    @Test
    void waitsForHandledEventAndVerifiesDatabase(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> workflow.request(orderId, "SKU-01"))
                .andCleanup(() -> deleteOrder(orderId))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(OrderHandled.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArriveAndVerify(event -> {
                    assertThat(event.sku()).isEqualTo("SKU-01");
                    assertThat(readModel.hasReceipt(orderId)).isTrue();
                });
    }

    @Test
    void waitsForDatabaseStateChange(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> workflow.request(orderId, "SKU-02"))
                .andCleanup(() -> deleteOrder(orderId))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(() -> readModel.hasReceipt(orderId))
                .andVerify(found -> assertThat(found).isTrue());
    }
}
```

Both tests share the same class because both verify the **`order` module**, using two different completion criteria:

1. `waitsForHandledEventAndVerifiesDatabase`: `stimulate(...)` invokes the real use case inside a `Scenario`-managed transaction, waits for `OrderHandled` with the matching `orderId`, then asserts the payload and persisted data.
2. `waitsForDatabaseStateChange`: requires no result event; polls `readModel.hasReceipt(orderId)` until it returns `true` within the timeout.

`andCleanup(...)` deletes records for that specific `orderId` after the scenario ends, keeping subsequent runs independent of prior test data. In production suites, cleanup should cover all generated rows, including publication logs or related tables; for flows that may finish late after a timeout, isolate the test database or await/drain background tasks before shutting down the test suite.

**Why avoid `Thread.sleep(1000)`?** Asynchronous execution timing on CI differs from a local laptop. `Scenario` uses explicit completion conditions with a timeout, letting tests pass immediately once evidence arrives and fail clearly if conditions are not met in time.

## 6. `publish(...)` vs. `stimulate(...)`: Two Different Ways to Trigger

| API | Action | When it fits |
| --- | --- | --- |
| `scenario.publish(new OrderRequested(...))` | Directly publishes an input event inside a Scenario-managed transaction | Focusing on **how a listener reacts to an event** |
| `scenario.stimulate(() -> workflow.request(...))` | Calls a real bean/use case; may emit multiple events during execution | Verifying **the chain from business trigger to final outcome** |
| `scenario.stimulate(() -> service.methodReturningValue())` | Calls a use case and retains its return value for downstream verification | Verifying both the return value and event/state consequences |

Example testing only the listener, bypassing `OrderWorkflow`:

```java
@Test
void handlerReactstoPublishedRequest(Scenario scenario) {
    UUID id = UUID.randomUUID();

    scenario.publish(new OrderRequested(id, "SKU-03"))
            .andCleanup(() -> deleteOrder(id))
            .andWaitForEventOfType(OrderHandled.class)
            .matching(event -> event.orderId().equals(id))
            .toArriveAndVerify(event ->
                    assertThat(event.sku()).isEqualTo("SKU-03"));
}
```

This snippet is an **additional method inside the same `OrderEventFlowTests` class** from section 5, reusing `deleteOrder(...)` and its injected beans. `OrderEventHandler` only inserts into `order_receipts`, so the absence of a row in `orders` causes no error under the sample schema. In applications with foreign keys or stricter constraints, set up appropriate fixtures before publishing events directly.

When the goal is proving order-creation business rules as well, use `stimulate(...)` instead of bypassing the use case with `publish(...)`.

## 7. Testing Non-Arrival of Events and Controlling Timeouts

`Scenario` supports ending with `notToArrive()` to assert that **no matching event appears within the wait window**. This checks a time-bounded window, not a mathematical proof that the event will never arrive afterward.

The example below illustrates a hypothetical business rule: `OrderHandled` is not emitted when a request is intentionally filtered out. This snippet only works once the application has a **real business branch skipping the request**; the listener in section 4 handles every `OrderRequested`, so this snippet cannot run unchanged against that listener:

```java
scenario.publish(new OrderRequested(orderId, "SKU-BLOCKED"))
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(OrderHandled.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
```

If you want to prove no event is emitted when a request is rejected **before publishing**, use `PublishedEvents` alongside an exception assertion on the use case rather than turning an input validation error into a pointless wait scenario.

Choose timeouts based on system behavior and test infrastructure: too short causes flakiness; too long slows down failing pipelines. `andWaitAtMost(Duration)` sets a per-scenario bound, while `customize(...)` tunes underlying Awaitility settings. In projects with many scenarios, register a `ScenarioCustomizer` on the JUnit extension to define a consistent default policy, overriding only genuine exceptions.

## 8. Transactions, Rollbacks, and Test Data: The Crucial Details

Spring Modulith executes a `Scenario` stimulus **in a new transaction** so transactional event listeners fire. This has several implications:

- `@TransactionalEventListener(phase = AFTER_COMMIT)` triggers when the stimulus transaction **commits successfully**; on rollback, after-commit listeners do not run through the commit path.
- `@Async` can run the listener on another thread; the original thread's transaction context **does not automatically propagate** to the new thread. If the listener needs atomic multi-statement writes, start a dedicated transaction for that handler.
- Data written during a `Scenario` transaction **is not automatically rolled back by the JUnit test method's transaction**, even if the test class carries `@Transactional`. Documentation recommends using `andCleanup(...)` to clean up committed changes.
- Using H2 or Testcontainers must satisfy the application's schema, foreign keys, isolation, and listener transactions; test annotations alone will not conjure up a database.

```mermaid
flowchart LR
    T[Test method] --> S[Scenario stimulus]
    S --> TX1[New transaction: insert orders]
    TX1 --> C[COMMIT]
    C --> L[AFTER_COMMIT listener]
    L --> TX2[Thread/insert receipt]
    TX2 --> A[Publish OrderHandled]
    A --> W[Scenario expectation met]
    W --> CL[Cleanup test data]
```

**Common pitfall:** writing test data inside the `@Test` method's transaction, then waiting for an `AFTER_COMMIT` listener before that transaction commits. The listener never fires as expected, and the test times out. Use `Scenario.stimulate(...)` or `Scenario.publish(...)` so the stimulus gets its own transaction that completes before waiting, and avoid relying on automatic test rollbacks.

Another failure mode happens when a listener throws an exception on an async executor: the result event is never emitted and the scenario times out. Inspect executor logs, exception handlers, transaction commits, and listener SQL statements instead of merely raising timeouts.

## 9. Cross-Module Event Flows and Bootstrap Limits

In real applications, listeners often live in **another module**. Suppose `order` emits `OrderRequested`, while `notification` consumes it and emits `OrderNotified`:

```mermaid
flowchart LR
    O[order] -- OrderRequested --> N[notification]
    N -- OrderNotified --> O
```

If the test class sits in `order` with default `@ApplicationModuleTest`, the bootstrap mode is **`STANDALONE`**, so listeners in `notification` do not initialize. `Scenario` does not automatically load event-consuming modules. To test **event publication from `order`**, `PublishedEvents` may suffice; to test **the `notification` listener actually processing it**, include the listener's module in context or write a separate test placed inside that module.

Example adding `notification` by logical name:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest(extraIncludes = "notification")
class OrderNotificationFlowTests {
    // @Test(Scenario scenario) with stimulus and OrderNotified expectation.
}
```

`extraIncludes = "notification"` assumes the real application model contains a module named `notification`. In the `notification → order` direction (`notification` references `order`'s API/events), setting `ALL_DEPENDENCIES` on an `order` test **does not automatically add** `notification`, because that dependency points the opposite way. If a valid direct dependency exists from the target module to the listener module, `DIRECT_DEPENDENCIES` may work; otherwise use `extraIncludes` or a separate integration test.

Another option is placing the test in the `notification` package and using `scenario.publish(new OrderRequested(...))` to test **the listener's own behavior** via the public event contract. That may require bootstrapping valid dependencies, datasources, and adapter configs used by the listener. Avoid reaching into `order.internal` or `notification.internal` from another module just to make tests pass.

**Choose boundaries by the question being asked:** Did the event source publish accurately, did the consumer handle it properly, or did the end-to-end chain complete? Each question has its own test scope and assertion criteria.

## 10. Comparing `PublishedEvents`, `Scenario`, and Broker Integration Tests

| Goal | Suitable tool | Limitations to remember |
| --- | --- | --- |
| Verify source event is published with expected type/ID | `PublishedEvents` in `@ApplicationModuleTest` | Does not prove consumer processing |
| Wait for result event from async listener | `Scenario` + `andWaitForEventOfType(...)` | Listener must be loaded; result event must actually be published |
| Wait for readable database/state change | `Scenario` + `andWaitForStateChange(...)` | Requires proper transactions, datasource, and fixture isolation |
| Verify no event appears within a short window | `Scenario` + `notToArrive()` | Only asserts within the timeout; does not guarantee permanent absence |
| Verify real Kafka/RabbitMQ broker, retries, serialization | Integration test with real infra or Testcontainers | In-context `Scenario` does not replace network/broker testing |
| Verify module boundaries and dependencies | `ApplicationModules.verify()` | Structural verification, not runtime validation of event flows |

When an application uses Spring Modulith's event publication registry or externalizes events to a message broker, also write dedicated tests for **publication durability**, retries/idempotency, and message contracts. A passing in-context `Scenario` test only proves the criteria observed inside the test environment.

## 11. Diagnosing `Scenario` Errors and Reducing Flaky Tests

| Symptom | Possible cause | How to inspect and fix |
| --- | --- | --- |
| JUnit cannot inject `Scenario` | Missing Modulith test starter/extension, or test lacks `@ApplicationModuleTest` | Check dependencies, import `org.springframework.modulith.test.Scenario`, annotations, and framework version |
| Context fails due to missing transaction manager | JDBC/JPA transaction infrastructure not configured | Provide matching datasource/transaction manager; `Scenario` needs transactions for stimuli |
| `@TransactionalEventListener` never fires | Event published outside a transaction or never committed | Use `Scenario.publish`/`stimulate`; inspect transaction logs and listener phase |
| Scenario times out despite other events arriving | `matching(...)` wrong correlation ID, or wrong event type | Log events, verify payload/IDs, and check publication order |
| Listener does not run in `STANDALONE` | Listener lives in another unloaded application module | Use `extraIncludes`, valid mode, or test inside the consumer module |
| Flaky CI runs | `Thread.sleep`, timeout too short, overloaded executor, leftover data | Use condition-based waiting, reasonable timeouts, and per-UUID fixtures |
| Database retains rows after test | Stimulus committed in a new transaction | Use `andCleanup`, clean related tables, or isolate test databases |
| Listener throws exception yet test only times out | Async exception not surfaced to JUnit thread | Inspect executor exception handler/logs and assert state or error events |
| Test passes yet real broker fails | Only verified in-context events | Add real broker / Testcontainers integration tests |
| CI reports module boundary violation | Consumer depends on internal API or forbidden module rule | Fix dependency structure rather than widening timeouts or modes |

To observe module bootstrapping, enable:

```properties
logging.level.org.springframework.modulith=DEBUG
```

When investigating async listeners, selectively enable logs for business/transaction packages, logging correlation IDs without sensitive payloads. For a scenario timeout, determine **whether the stimulus ran**, **whether the transaction committed**, **whether the listener registered**, and **whether the listener threw an exception** before adjusting wait conditions.

## 12. Protecting Event Flows and Architecture in CI

An event-flow test suite should include at least: one test checking the source event contract, one test verifying successful listener execution (result event or durable state), one test for a critical failure branch, and one module boundary verification test. The architecture test can look like:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` enforces dependency rules and module boundaries structurally. `@ApplicationModuleTest` also defaults to verifying architecture via `verifyAutomatically`, yet a separate test ensures CI reports architectural errors clearly even when only a subset of integration tests runs.

With Maven/Gradle, run JUnit tests in the appropriate test stage; when event-flow tests require H2 or Testcontainers, ensure runners provide the necessary datasource, schema, and resources. Keep timeouts bounded, assign unique correlation IDs per test, isolate data, and monitor async errors to prevent false positives or hanging pipelines. If running tests in parallel, ensure fixtures do not share keys or contend uncontrollably over executors/brokers.

## 13. Practice Exercises

1. Run the section 4 example and confirm `OrderHandled` appears only **after** the receipt is written. Try editing the listener to publish the event before the database insert; observe how asserting on persisted state catches the out-of-order bug.
2. Replace `stimulate(...)` with `publish(...)` and explain which part of the use case is no longer verified.
3. Add a test waiting on an `Optional<OrderReceipt>` state instead of `boolean`, or use a predicate for a custom condition. Ensure queries read only rows for the tested `orderId`.
4. Add a business branch that does not publish `OrderHandled`; use `notToArrive()` and explain the proof limits of a 1-second wait window.
5. Move the listener into a `notification` module. Compare a `STANDALONE` test in `order`, a test with `extraIncludes = "notification"`, and a test placed inside `notification`.
6. Disable the transaction manager or break the H2 schema to see the difference between bootstrap failures, stimulus failures, and timeout failures.
7. Have the listener throw an exception for a specific SKU; add observability for async executor failures instead of merely increasing timeouts.
8. Intentionally depend on another module's `internal` package; run `ApplicationModules.verify()` in CI and explain why a green `Scenario` test does not legitimize an invalid structure.

**Takeaway:** "ScenarioTestBootstrapper" is a descriptive lesson title; Spring Modulith provides **`Scenario`** to test *stimulus → expected event/state* inside `@ApplicationModuleTest`. Scope modules so listeners load, manage transactions intentionally, replace `Thread.sleep` with wait conditions, filter by correlation ID, and clean up data after every scenario. Combine event-flow tests, persistence tests, and `ApplicationModules.verify()` in CI to prevent both behavioral and architectural regressions.

### References

- [Spring Modulith Reference — Integration Testing Application Modules / Defining Integration Test Scenarios](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `Scenario`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith API — `Scenario.When` (timeout, cleanup, event, state change)](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html)
- [Spring Modulith API — package `org.springframework.modulith.test`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/package-summary.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
