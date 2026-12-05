# JUnit Timeouts and Scenario Timeouts in Spring Modulith

## 1. Why Does a Single Test Need Two Types of Timeouts?

Suppose the `order` module publishes `OrderPlaced` after accepting an order. The `notification` module handles the event **asynchronously** and publishes `NotificationSent` upon completion. The test needs to answer two different questions:

1. **Is the test running too long or hanging?** This is a **JUnit Jupiter**-level execution time limit, typically configured with `@Timeout`.
2. **After the stimulus, does the business outcome arrive on time?** This is the **condition-waiting** limit of **Spring Modulith `Scenario`**, typically configured with `andWaitAtMost(Duration)`.

If you only set `@Timeout(8)`, a test might wait for the event using `Thread.sleep(...)` and still misreport if the listener finishes slowly or never finishes. If you only use `Scenario.andWaitAtMost(Duration.ofSeconds(5))`, the test bounds the **event-waiting step** yet does not necessarily bound other parts such as setup, service-call stimuli, assertions, or cleanup if they hang.

The two limits therefore **complement rather than replace each other**. One limit serves as a *guardrail for the JUnit method*; the other expresses the *eventual consistency contract* of the scenario.

This lesson belongs to the **JUnit integration** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** module. The overarching goal is to build skills in verifying architectural boundaries with `ApplicationModules` and module dependency rules, practicing `@ApplicationModuleTest`, testing events/databases/integrations, and combining CI quality gates to prevent invalid dependencies and regressions. There is no additional `SPECIAL_NOTE`.

### After This Lesson, You Will Be Able To

- Explain the differences among `@Timeout`, `assertTimeout`, `assertTimeoutPreemptively`, and `Scenario.andWaitAtMost`.
- Choose `Timeout.ThreadMode.SAME_THREAD` to avoid breaking thread-bound transaction semantics in Spring Test.
- Use `Scenario` to wait for **an event with a matching correlation ID** or **an observable state** instead of `Thread.sleep(...)`.
- Distinguish timeouts for positive scenarios (*event must arrive*) and negative scenarios (*event must not arrive within the waiting window*).
- Design a sensible **timeout budget** across the test method, event wait, database, broker, CI runner, and cleanup.
- Diagnose flaky tests caused by unbootstrapped listeners, uncommitted transactions, wrong polling predicates, or slow infrastructure.
- Keep the `ApplicationModules.verify()` quality gate independent of timeouts and module bootstrap scopes.

## 2. Comparison Table of Time-Limit Layers

| Tool | Managed By | When Does It Start/End? | Key Point |
| --- | --- | --- | --- |
| `@Timeout(value = ..., threadMode = SAME_THREAD)` | JUnit Jupiter | Bounds the annotated test/lifecycle method | Interrupts on expiry; **does not guarantee canceling all external work** |
| `assertTimeout(Duration, executable)` | JUnit Assertions | Measures the `executable` block, evaluating once the block finishes | **Does not preemptively stop** slow work |
| `assertTimeoutPreemptively(...)` | JUnit Assertions | Runs `executable` on **another thread**, failing immediately on expiry | Dangerous with Spring test-managed transactions / `ThreadLocal` |
| `Scenario.andWaitAtMost(Duration)` | Spring Modulith Test / Awaitility | Waits for an event or state change after the stimulus | Stops **waiting for the condition** on expiry; does not cancel the listener |
| `Scenario.customize(factory -> factory.atMost(...))` | Spring Modulith / Awaitility | Customizes how a scenario waits | Allows tuning polling intervals and Awaitility settings |
| HTTP/JDBC/broker timeout | Client/driver/infra | For specific I/O operations | Has its own cancellation, retry, and exception mechanisms |
| Build/CI job timeout | Gradle/Maven/CI runner | Bounds the task/job or process | Outer safety rail; may kill the process and skip cleanup |

Note: `@Timeout` on a **test method** does not measure Spring `ApplicationContext` startup time before the method runs. `@Timeout` on a **class** applies to test methods, not automatically to `@BeforeEach`/`@AfterEach` lifecycle callbacks. To set separate timeouts on lifecycle methods, configure them accordingly.

```mermaid
flowchart TD
    B[JUnit test method starts] --> S[Stimulus: service/event publication]
    S --> T[Scenario waits for event or state change]
    T --> C{Condition met within Scenario timeout?}
    C -->|Yes| A[Assertions and cleanup]
    C -->|No| F[Scenario fails on unmet condition]
    A --> E[JUnit test method ends]
    F --> E
    J[JUnit @Timeout on method] -. Monitors method execution .-> S
    J -. Monitors while method waits .-> T
    J -. Monitors assertions/cleanup in method .-> A
```

This is a **logical scope diagram**; actual timing also depends on which thread JUnit runs callbacks on, how interrupts are handled, and real transactions/event listeners.

## 3. JUnit Jupiter `@Timeout`: Bounding Method Execution Time

`@Timeout` belongs to `org.junit.jupiter.api.Timeout`. The default unit is **seconds**, and you can choose `TimeUnit.MILLISECONDS`, `SECONDS`, `MINUTES`, etc. Below is a pure JUnit test with a real assertion:

```java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class JUnitTimeoutExamples {

    @Test
    @Timeout(value = 2, unit = TimeUnit.SECONDS)
    void computesResultWithinTwoSeconds() {
        int total = 1 + 2;
        assertThat(total).isEqualTo(3);
    }
}
```

JUnit detects when the method fails to finish within the configured limit. **This is not a stable performance benchmark**: a test running in 1.9 seconds on a laptop is not guaranteed to run in 1.9 seconds on a CI runner. Limits should catch hangs or abnormal delays, not impose production SLAs on every test in shared environments.

### Placing `@Timeout` on Classes and `@Nested` Classes

```java
@Timeout(value = 8, unit = TimeUnit.SECONDS)
class OrderTimingTests {

    @Test
    void firstScenario() {
        // Test body: subject to the 8-second limit.
    }

    @Nested
    class NestedScenarios {

        @Test
        @Timeout(value = 3, unit = TimeUnit.SECONDS)
        void fasterScenario() {
            // This method overrides the inherited limit with 3 seconds.
        }
    }
}
```

This snippet illustrates **annotation scoping**, not a business test suite since it lacks assertions; when adopting it in a project, add imports for `@Test`, `@Nested`, `@Timeout`, and `TimeUnit`. Class-level `@Timeout` applies to test methods in the class and nested classes; a method or nested class with its own annotation takes precedence.

`@Timeout` on `@ParameterizedTest` or `@RepeatedTest` applies **to each invocation**, not the combined total across all invocations. If 30 data cases each have a 3-second timeout, JUnit does not apply a single 3-second total budget to the entire parameterized method.

### `SAME_THREAD`, `SEPARATE_THREAD`, and `INFERRED`

| `Timeout.ThreadMode` | Behavior | Recommendation in Spring Modulith |
| --- | --- | --- |
| `SAME_THREAD` | Test code runs on the thread used by JUnit; on expiry, that thread is interrupted from another thread | **Preferred** with Spring transactions and `ThreadLocal` contexts |
| `SEPARATE_THREAD` | Test code runs on a separate worker thread with a preemptive timeout | Avoid with test-managed transactions; may leave side effects behind |
| `INFERRED` | Uses `junit.jupiter.execution.timeout.thread.mode.default`, typically falling back to `SAME_THREAD` if unconfigured | Valid, though less explicit than `SAME_THREAD` |

Example for a method interacting with transactions:

```java
@Test
@Timeout(
    value = 8,
    unit = TimeUnit.SECONDS,
    threadMode = Timeout.ThreadMode.SAME_THREAD
)
void executesOnTheSpringTestThread() {
    // Call repository/service within test-managed transaction if needed.
    // Do not wrap this call in assertTimeoutPreemptively.
}
```

This is an **annotation template**, not a standalone runnable test; it needs `@Test`, `@Timeout`, and related imports. With `SAME_THREAD`, JUnit **interrupts** the test thread after the limit, yet cannot promise every JDBC driver, HTTP client, or external call will stop immediately. An operation that ignores interrupts can continue running, which is why I/O timeouts and CI runner policies are still required.

## 4. `assertTimeout` and `assertTimeoutPreemptively` Are Not Equivalent

Sometimes only a small block inside a test needs a time limit. JUnit offers two assertions:

```java
package com.example.shop.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTimeout;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class LocalTimeoutAssertionsTests {

    @Test
    void calculatesWithoutUnexpectedDelay() {
        int result = assertTimeout(
                Duration.ofSeconds(2),
                () -> Math.addExact(2, 3));

        assertEquals(5, result);
    }
}
```

`assertTimeout` **executes the block on the calling thread** and measures elapsed time after the block finishes. If the code hangs indefinitely, this assertion **does not guarantee returning after 2 seconds**; to prevent a test from hanging forever, combine it with `@Timeout(SAME_THREAD)` and I/O-layer timeouts.

Conversely:

```java
// Illustrating the API only; do not use inside a Spring @Transactional test.
assertTimeoutPreemptively(
        Duration.ofSeconds(2),
        () -> slowOperation());
```

`assertTimeoutPreemptively` runs the block on **another thread** and reports timeout as soon as the deadline expires; reporting timeout does not guarantee all side effects in the worker stopped. With Spring TestContext, this can break `ThreadLocal`-bound transaction management.

### Especially Dangerous Case: Transaction "Rolls Back" Yet DB Still Has the Record

Spring Test manages test transactions by the thread running the test. The skeleton example below is **deliberately discouraged**:

```java
@ApplicationModuleTest
class UnsafeTransactionalTimeoutExample {

    @Autowired OrderRepository repository;

    @Test
    @Transactional
    void unsafeTimeout() {
        assertTimeoutPreemptively(Duration.ofSeconds(1), () -> {
            repository.save(new OrderEntity(/* test data */));
        });
    }
}
```

**This is an anti-pattern and only a skeleton**: `OrderRepository`, `OrderEntity`, datasource, and imports would need separate definitions; the example does not compile standalone. The test-managed transaction is bound to the calling thread, while code inside `assertTimeoutPreemptively` runs on a different thread. The save call may run **outside** the transaction Spring Test intends to roll back; data may **get committed** even though the test ends by rolling back the transaction on the calling thread.

**Preferred style:** Put `@Timeout(threadMode = SAME_THREAD)` on the method, use `assertTimeout` for blocks needing non-preemptive timing, and use `Scenario.andWaitAtMost(...)` for **eventual consistency conditions**. If you must enforce a preemptive timeout on an independent task, design that task's transactions and cleanup explicitly instead of relying on test-thread rollback.

## 5. Spring Modulith `Scenario` Waits for a **Condition**, Not Just Elapsed Time

`org.springframework.modulith.test.Scenario` is a DSL for testing a **stimulus** and its **expected outcome**, especially useful when `@TransactionalEventListener` or `@Async` introduces eventual consistency. `Scenario` is injected as a method parameter in `@ApplicationModuleTest`.

A scenario typically has four parts:

1. **Stimulus:** `scenario.publish(new Event(...))` or `scenario.stimulate(() -> service.command(...))`.
2. **Timing/cleanup options:** `.andWaitAtMost(Duration...)`, `.customize(...)`, and `.andCleanup(...)`.
3. **Completion condition:** `.forEventOfType(ResultEvent.class).matching(...)` or `.forStateChange(...)`.
4. **Terminal operation:** `.toArriveAndVerify(...)` or `.andVerify(...)` to execute the scenario on Spring Modulith 1.4; in **Modulith 2.2+** there is also `.notToArrive()` to assert the absence of an event.

Skeleton example:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-READY", 1))
        .andWaitAtMost(Duration.ofSeconds(4))
        .forEventOfType(NotificationSent.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
```

This is **not a standalone test file**: it still needs `scenario` from Modulith, event types, a loaded consumer, and transaction infrastructure; Section 8 provides a fuller example.

Unlike `Thread.sleep(4000)`, `Scenario` **waits until the condition is satisfied and finishes early**; if not met within the wait window, the test fails. A timeout does not claim the listener was canceled or that the event can **never** appear afterward. It only concludes that the expectation was **not met in time**.

### Choosing an Event or State as the Completion Signal

| Goal | Scenario API | Note |
| --- | --- | --- |
| Publish event and wait for resulting event | `forEventOfType(...).matching(...).toArriveAndVerify(...)` | Use correlation ID to avoid matching the wrong event |
| Wait for listener result written to state | `forStateChange(supplier, predicate).andVerify(...)` | Predicate must clearly define what **completed** state means |
| Assert no event arrives within wait window (**Modulith 2.2+**) | `forEventOfType(...).matching(...).notToArrive()` | Must **wait out the full duration** when passing; **absent in Modulith 1.4** |
| Tune Awaitility polling/time budget | `customize(factory -> factory.atMost(...))` | Do not confuse with JUnit's `@Timeout` |

By default, `Scenario` evaluates state changes from a supplier using "non-null value / non-empty `Optional`" semantics in the corresponding overloads. For `Boolean.FALSE`, that is still a **non-null** object; if you need to wait for `true`, use the overload taking a **predicate** such as `Boolean.TRUE::equals`.

## 6. Choosing a Reasoned Timeout Budget

Documentation and code reviews should separate **condition wait time** from **total method time**. Illustrative example for a listener flow that normally finishes quickly on a CI runner:

| Component | Example Budget | Why |
| --- | --- | --- |
| Scenario event/state wait | **4 seconds** | Allows short scheduling/commit variance; fails when outcome does not arrive |
| JUnit method `@Timeout(SAME_THREAD)` | **8 seconds** | Leaves headroom for stimulus, assertions, and cleanup in the body |
| DB/HTTP client | **Separate** limits per operation | Prevents socket/read calls from hanging past the budget |
| CI test task/job | **Larger** than expected suite + startup cost | Outer fail-safe when a test process hangs or infra is lost |

These are **teaching values**, not universal SLAs for every system. A listener waiting on a networked message broker or a retried transaction may require CI measurements and tailored timeouts.

**Rule:** Never set the outer timeout equal to or smaller than the Scenario wait (e.g., both at 4 seconds) and assume Scenario will always report a meaningful failure first. When JUnit interrupts before Scenario finishes or cleans up, diagnostics and side effects get muddier. Choose an **outer timeout with headroom**, and configure I/O timeouts independently.

```text
JUnit method:  @Timeout(8 seconds, SAME_THREAD)
|------------------------------------------------------------|
| stimulus/commit | Scenario wait <= 4s | assert/cleanup | margin |
|------------------------------------------------------------|

Scenario timeout: counts only the event or state-change wait window.
```

This diagram only illustrates budget allocation. When the condition arrives earlier, `Scenario` finishes ahead of the deadline; when the condition times out, the success assertion does not run, yet cleanup must still be designed to execute.

## 7. Setting Up the Sample Application: After-Commit Events and Async Listener

The end-to-end example uses **Java 17+, Spring Boot 3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5**, with compatible BOMs. We use H2 **only to provide a transaction manager in tests**, while notification state lives in an in-memory bean to clarify how `Scenario` waits for conditions. No real email, broker, or SQL tables are created in this example.

### 7.1. Module Structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── InventoryAvailability.java
│   │   └── InventoryService.java
│   ├── order/
│   │   ├── OrderPlaced.java
│   │   └── OrderService.java
│   └── notification/
│       ├── NotificationRecorded.java
│       ├── NotificationJournal.java
│       └── NotificationEventListener.java
└── test/java/com/example/shop/
    ├── ModuleArchitectureTests.java
    └── order/
        ├── OrderEventTimeoutTests.java
        └── OrderValidationTimeoutTests.java
```

With default application module detection, `order`, `inventory`, and `notification` are three sibling modules. `order` depends on `inventory`'s public interface, while `notification` depends on `order`'s **public event**. An `order` test **does not automatically load `notification`** because the dependency direction is `notification → order`.

```mermaid
flowchart LR
    O[order: OrderService] -->|calls API| I[inventory: InventoryAvailability]
    O -->|publishes OrderPlaced| E((OrderPlaced))
    N[notification: NotificationEventListener] -->|listens to| E
    N --> J[NotificationJournal]
    N -->|publishes| R((NotificationRecorded))
    T[Scenario test] -->|stimulates| O
    T -->|waits by correlation ID| R
```

### 7.2. Maven Dependencies

In a project with a compatible Spring Boot parent/BOM and Spring Modulith BOM, the essential dependencies are:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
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
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

`spring-boot-starter-jdbc` brings in JDBC and transaction infrastructure; H2 in **test scope** gives Spring Boot an embedded datasource in tests, creating `PlatformTransactionManager`/`TransactionTemplate` for `Scenario`. Because the code queries no tables, the example **does not need `schema.sql`**. In production, a real production datasource must be configured; test-classpath H2 alone will not run the app outside tests.

Do not treat this as a full `pom.xml`: the project's dependency management and Java/Spring Boot/Modulith configuration must already exist.

### 7.3. Root Spring Boot Class and Async Execution

File `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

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

`@EnableAsync` enables handling of methods annotated with `@Async`. Async does not guarantee a method finishes in a fixed time: it simply submits work to an executor. For production tuning, configure executors, queues, and rejection policies; test timeouts do not replace thread-pool management.

### 7.4. Public API of the `inventory` Module

File `src/main/java/com/example/shop/inventory/InventoryAvailability.java`:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean available(String sku, int quantity);
}
```

Real implementation, usable in integration tests with `DIRECT_DEPENDENCIES`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryService implements InventoryAvailability {

    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

In our `STANDALONE` `order` test, we will use `@MockitoBean InventoryAvailability` to avoid loading real `InventoryService`. That way, event-flow timeouts are not entangled with inventory logic or infrastructure.

### 7.5. Event and Service of the `order` Module

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final InventoryAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderService(InventoryAvailability inventory,
                        ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    @Transactional
    public UUID place(UUID orderId, String sku, int quantity) {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0 || quantity > 3) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!inventory.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        events.publishEvent(new OrderPlaced(orderId, sku, quantity));
        return orderId;
    }
}
```

`@Transactional` ensures the event is published **within a transaction** when the use case runs in the real application; the `AFTER_COMMIT` listener runs after the source transaction commits. `Scenario.stimulate(...)` also uses its own transaction mechanism, so event-flow tests can trigger listeners without relying on a transaction accidentally opened by the test method.

### 7.6. State and Resulting Event of the `notification` Module

File `src/main/java/com/example/shop/notification/NotificationRecorded.java`:

```java
package com.example.shop.notification;

import java.util.UUID;

public record NotificationRecorded(UUID orderId) {}
```

File `src/main/java/com/example/shop/notification/NotificationJournal.java`:

```java
package com.example.shop.notification;

import java.util.UUID;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public class NotificationJournal {

    private final Set<UUID> recordedOrders =
            ConcurrentHashMap.newKeySet();

    public void record(UUID orderId) {
        recordedOrders.add(orderId);
    }

    public boolean contains(UUID orderId) {
        return recordedOrders.contains(orderId);
    }

    public void remove(UUID orderId) {
        recordedOrders.remove(orderId);
    }
}
```

This is **in-memory** state; it does not prove an email or SMS notification was really sent. The name `NotificationRecorded` intentionally expresses **processing was recorded inside the module**, not that an external provider accepted or delivered a message.

### 7.7. Asynchronous After-Commit Listener

File `src/main/java/com/example/shop/notification/NotificationEventListener.java`:

```java
package com.example.shop.notification;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class NotificationEventListener {

    private final NotificationJournal journal;
    private final ApplicationEventPublisher events;

    public NotificationEventListener(NotificationJournal journal,
                                     ApplicationEventPublisher events) {
        this.journal = journal;
        this.events = events;
    }

    @Async
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced source) {
        journal.record(source.orderId());
        events.publishEvent(new NotificationRecorded(source.orderId()));
    }
}
```

When `OrderService.place(...)`'s transaction commits, the listener is triggered and runs on the executor managed by `@Async`. It records state in `NotificationJournal` and publishes `NotificationRecorded`. This sample has no retries/idempotency/broker; those requirements need dedicated tests when present in a production design.

**Architectural point:** The `notification` module is allowed to import `OrderPlaced` **from `order`'s public API**, without accessing `order.internal` implementations. Testing the business event flow and verifying module dependencies in CI are two distinct activities.

## 8. Complete Test: Outer `@Timeout` and Inner `andWaitAtMost`

File `src/test/java/com/example/shop/order/OrderEventTimeoutTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.notification.NotificationJournal;
import com.example.shop.notification.NotificationRecorded;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@Tag("integration")
@Tag("event")
@DisplayName("Order → Notification — two-layer timeouts")
@ApplicationModuleTest(extraIncludes = "notification")
class OrderEventTimeoutTests {

    @Autowired OrderService orders;
    @Autowired NotificationJournal journal;

    @MockitoBean InventoryAvailability inventory;

    @Test
    @DisplayName("In stock → notification records matching order within 4 seconds")
    @Timeout(
        value = 8,
        unit = TimeUnit.SECONDS,
        threadMode = Timeout.ThreadMode.SAME_THREAD
    )
    void notificationEventArrivesWithinScenarioDeadline(
            Scenario scenario) {

        UUID id = UUID.randomUUID();
        given(inventory.available("SKU-READY", 1))
                .willReturn(true);

        scenario.stimulate(
                    () -> orders.place(id, "SKU-READY", 1))
                .andCleanup(() -> journal.remove(id))
                .andWaitAtMost(Duration.ofSeconds(4))
                .forEventOfType(NotificationRecorded.class)
                .matching(event -> event.orderId().equals(id))
                .toArriveAndVerify((event, returnedOrderId) -> {
                    assertThat(event.orderId()).isEqualTo(id);
                    assertThat(returnedOrderId).isEqualTo(id);
                    assertThat(journal.contains(id)).isTrue();
                });
    }

    @Test
    @DisplayName("Wait for recorded state instead of waiting for event")
    @Timeout(
        value = 8,
        unit = TimeUnit.SECONDS,
        threadMode = Timeout.ThreadMode.SAME_THREAD
    )
    void notificationStateBecomesTrueWithinScenarioDeadline(
            Scenario scenario) {

        UUID id = UUID.randomUUID();
        given(inventory.available("SKU-READY", 2))
                .willReturn(true);

        scenario.stimulate(
                    () -> orders.place(id, "SKU-READY", 2))
                .andCleanup(() -> journal.remove(id))
                .andWaitAtMost(Duration.ofSeconds(4))
                .forStateChange(
                    () -> journal.contains(id),
                    Boolean.TRUE::equals
                )
                .andVerify(result -> assertThat(result).isTrue());
    }
}
```

### Analyzing the Event Test

1. The test resides in package `order`, so `@ApplicationModuleTest` selects `order`. Because `notification` is a **consumer** depending on `order`, we explicitly add `extraIncludes = "notification"`.
2. `@MockitoBean InventoryAvailability` supplies the out-of-module dependency required by `OrderService`. It does not turn `OrderService` into a mock.
3. `scenario.stimulate(() -> orders.place(...))` calls the **real use case**. The `UUID` returned by the use case is retained as the *stimulus result* and verified in the `toArriveAndVerify(BiConsumer)` overload.
4. `Scenario` executes the stimulus inside a transaction to support `AFTER_COMMIT` listeners. Do not rely on a transaction opened by the test method; `Scenario` provides the required boundary itself.
5. `.andWaitAtMost(Duration.ofSeconds(4))` bounds **waiting for `NotificationRecorded`**, not Spring context startup before the method.
6. `.matching(...)` filters events by the **test case's unique UUID**; an event of the same type for a different order is not accepted.
7. `@Timeout(8, SAME_THREAD)` guards the **JUnit method**; its budget exceeds the Scenario wait to leave time for stimulus, assertions, and cleanup.
8. `.andCleanup(...)` deletes only this test case's journal state after the scenario ends, whether passing or failing under the API's cleanup contract.

Why check both the event and the journal? The listener publishes `NotificationRecorded` **after** updating the journal; the assertions confirm that the resulting event aligns with business state. If the listener were modified to publish the event before updating state, the test could detect the observable-ordering regression.

### Analyzing the State-Change Test

`NotificationJournal.contains(id)` returns `boolean`. If you use `.forStateChange(() -> journal.contains(id))` without a predicate, `false` could still be treated as a meaningful **non-null object** by the state-change detector. Therefore, the test passes `Boolean.TRUE::equals` so completion is recognized **only when `true` is observed**.

**Do not overclaim:** Both tests above use an in-memory journal and Spring application events. They **do not test** committed JPA data, successful email delivery, broker receipt, or retry/idempotency. When a real application requires those contracts, add integration tests against the corresponding infrastructure.

## 9. Testing Negative Branches on Spring Modulith **1.4**

In Spring Modulith 1.4, `Scenario.When.EventResult` provides `toArrive()` and `toArriveAndVerify(...)`, yet **does not yet have `notToArrive()`**. This is an important distinction when reading "current" Spring Modulith docs, because version 2.2 introduced waiting to assert an event does **not** arrive.

For a **synchronous** use case that rejects input before publishing an event, you can use `PublishedEvents` to verify **no source event exists when the test finishes**:

File `src/test/java/com/example/shop/order/OrderValidationTimeoutTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@DisplayName("Order — validation branch publishes no event")
@ApplicationModuleTest
class OrderValidationTimeoutTests {

    @Autowired OrderService orders;
    @MockitoBean InventoryAvailability inventory;

    @Test
    @Timeout(
        value = 3,
        unit = TimeUnit.SECONDS,
        threadMode = Timeout.ThreadMode.SAME_THREAD
    )
    void rejectsInvalidQuantityWithoutPublishingEvent(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.place(id, "SKU-READY", 0))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        then(inventory).shouldHaveNoInteractions();
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .isEmpty();
    }
}
```

This test matches `OrderService.place(...)`'s contract: validation errors are thrown **before** calling inventory and publishing events. The empty-event assertion reflects **what was published during the test case**. It does not prove that a fully asynchronous system will **never** publish an event in the future; that requires a different verification with an explicit observation window and conditions.

### Extension Specifically for **Spring Modulith 2.2+**

On **November 19, 2026**, Spring Modulith 2.2 GA added `Scenario.When.EventResult.notToArrive()` and `notToArriveAndVerify(...)`. When a real project runs on **Modulith 2.2+ with compatible Spring Boot/Framework**, you can write negative scenarios:

```java
// Syntax example for Spring Modulith 2.2+ only.
// Assumes tryPlace(...) returns false without throwing an exception,
// and publishes no OrderPlaced when inventory reports out of stock.
scenario.stimulate(
            () -> orders.tryPlace(id, "SKU-OUT", 1))
        .andWaitAtMost(Duration.ofMillis(600))
        .forEventOfType(OrderPlaced.class)
        .matching(event -> event.orderId().equals(id))
        .notToArrive();
```

**This is an extension example and does not run against the 1.4 app above:** you must add a `tryPlace(...)` use case with a **non-throwing** rejection contract, choose a Modulith 2.2+ stack, and add imports. When `Scenario` succeeds with `notToArrive()`, it must **wait out the full duration** to conclude no matching event arrived; if the event appears during the window, the test fails early.

Do not "fake" event absence by calling `.toArrive()`, catching the timeout error, and treating that as success: that pattern easily swallows infrastructure or listener errors and makes broken tests pass.

## 10. Tuning `Scenario` Timeouts and Polling Intentionally

Spring Modulith 1.4 lets you customize how Awaitility waits for results via `Scenario.When.customize(...)`:

```java
scenario.stimulate(() -> orders.place(id, "SKU-READY", 1))
        .andCleanup(() -> journal.remove(id))
        .customize(factory -> factory
                .atMost(Duration.ofSeconds(4))
                .pollInterval(Duration.ofMillis(100)))
        .andWaitForStateChange(
                () -> journal.contains(id),
                Boolean.TRUE::equals)
        .andVerify(result -> assertThat(result).isTrue());
```

This is a **drop-in replacement inside an existing test** that already has `scenario`, `orders`, `id`, `journal`, stubbed `inventory`, and imports. The advantage of `customize(...)` is tuning multiple Awaitility properties together; for simple tests, `andWaitAtMost(...)` is usually easier to read.

`pollInterval(100 ms)` controls only **how often the state-change condition is checked**, not how often the `@Async` listener runs. Polling too aggressively increases DB/CPU load; polling too sparsely delays detection and risks exceeding the timeout.

### Why Avoid `Thread.sleep(...)`?

```java
// Anti-pattern:
orders.place(id, "SKU-READY", 1);
Thread.sleep(4000);
assertThat(journal.contains(id)).isTrue();
```

The snippet above has three flaws:

- If the listener finishes in 20 ms, the test still **waits the full 4 seconds**.
- If CI is overloaded and the listener finishes after 4.2 seconds, the test is **flaky** even though logic may be right.
- If the use case requires a transaction **commit** to trigger `AFTER_COMMIT`, calling it directly inside a test-managed transaction may not commit at the right time; sleeping longer does not fix transaction boundaries.

Replace it with `Scenario.stimulate(...).andWaitAtMost(...).forStateChange(...).andVerify(...)` to get both a valid transactional stimulus and an explicit completion condition.

### `ScenarioCustomizer` Across Multiple Tests

When scenarios in a group share uniform timeout/polling settings, Spring Modulith offers `ScenarioCustomizer`, registered as a **JUnit extension**. You can apply a default customizer at the class level and override on a specific scenario:

```text
@ApplicationModuleTest
  + @ExtendWith(MyScenarioCustomizer.class)
    ├── Event test A: uses default Awaitility timeout
    ├── Event test B: uses default Awaitility timeout
    └── Special test: adds custom .customize(...)
```

This is an **annotation diagram**, not compilable Java code. When implementing a real extension, check the `ScenarioCustomizer` Javadoc for your Modulith version (the `getDefaultCustomizer(...)` contract) and avoid storing timeout values in mutable static variables shared across test methods.

**Do not create two conflicting timeout sources** (e.g., calling both `andWaitAtMost(4s)` and `customize(...atMost(10s))`) and guessing precedence. Pick one clear mechanism per scenario and verify with real test logs.

## 11. Timing Out Does Not Automatically Halt All Side Effects

An asynchronous event can still appear **after** `Scenario` reports a timeout:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Scenario wait
    participant L as @Async listener
    participant D as Journal / DB
    T->>S: stimulate(OrderPlaced)
    S->>L: schedule after-commit handling
    S-->>T: 4s elapsed, test fails
    Note over L,D: Listener may still be running
    L->>D: writes state late
    L-->>S: publishes NotificationRecorded late
```

If a test merely calls `journal.remove(id)` during cleanup and the listener then writes the record **after cleanup**, late data can leak into another test case. `andCleanup(...)` running after the scenario ends is helpful, yet **it is not a hard synchronization barrier** for background work already queued in an executor.

For tests with persistent side effects, design explicitly:

1. **Unique IDs** per stimulus — never reuse one fixed UUID across the suite.
2. **Wait limits and completion conditions**, usually grounded in observable outcomes.
3. **Failure/timeout handling**: safely cancel if APIs support it, await executor completion when needed, or clean up by ID in isolated infrastructure.
4. **No uncleaned shared state** across tests running in parallel.
5. **Never treat a timeout as a database or broker rollback**.

This is why tests with async listeners often need **isolated fixtures/test databases** or cleanup keyed by event/transaction ID. If a test observes leftover data after a timeout, fix data ownership and task lifecycles — do not just bump the wait duration.

## 12. Configuring Default Timeouts for JUnit Jupiter

JUnit Jupiter supports default timeouts via `junit-platform.properties` or JUnit Platform configuration parameters. Values can include a number and unit such as `500 ms`, `8 s`, `2 m`.

Example `src/test/resources/junit-platform.properties` in a project wanting to catch hanging tests:

```properties
# Default limit for @Test methods without an explicit @Timeout.
junit.jupiter.execution.timeout.test.method.default=10 s

# When threadMode is unspecified, prefer the same thread as Spring Test.
junit.jupiter.execution.timeout.thread.mode.default=SAME_THREAD

# Optionally disable @Timeout when debugging via JDWP.
junit.jupiter.execution.timeout.mode=disabled_on_debug

# Useful when diagnosing hung test threads.
junit.jupiter.execution.timeout.threaddump.enabled=true
```

**Scope note:** This is a **project configuration example**, not a file to create in the current Markdown step. Apply it only once the team agrees on a timeout budget and the JUnit runner supports those parameters.

### JUnit Default Timeout Levels

| Configuration Parameter | Scope |
| --- | --- |
| `junit.jupiter.execution.timeout.default` | General fallback for testable and lifecycle methods |
| `junit.jupiter.execution.timeout.testable.method.default` | Testable methods such as `@Test`, `@TestTemplate`, `@TestFactory` |
| `junit.jupiter.execution.timeout.test.method.default` | Specifically `@Test` methods |
| `junit.jupiter.execution.timeout.testtemplate.method.default` | `@ParameterizedTest` and `@RepeatedTest` (test templates) |
| `junit.jupiter.execution.timeout.lifecycle.method.default` | Lifecycle callbacks in general |
| `junit.jupiter.execution.timeout.beforeeach.method.default` | Specifically `@BeforeEach` |
| `junit.jupiter.execution.timeout.aftereach.method.default` | Specifically `@AfterEach` |

When multiple settings apply, **more specific levels override general ones**; an explicit `@Timeout` on a method or class follows its annotation rules. Therefore:

- An explicit `@Timeout(8)` on a scenario test overrides the `10 s` default.
- A `@ParameterizedTest` without `@Timeout` uses `testtemplate.method.default`, not `test.method.default`.
- `@Timeout` on a **class** does not automatically bound `@BeforeEach`, so when setup/infra hangs, inspect lifecycle timeouts or client/runner timeouts.

### While Debugging

`junit.jupiter.execution.timeout.mode=disabled_on_debug` is handy when paused at a breakpoint: JUnit attempts to detect debug mode and disable its timeouts accordingly. However, **`Scenario.andWaitAtMost(...)`** is an **Awaitility/Scenario** timeout and is **not automatically disabled** by `junit.jupiter.execution.timeout.mode`. When debugging a listener, adjust the scenario timeout in the test under investigation or use appropriate debugging tools instead of assuming the JUnit property turned off all timeouts everywhere.

### Thread Dump on Timeout

When `junit.jupiter.execution.timeout.threaddump.enabled=true` and JUnit's timeout support allows it, JUnit can log stack traces of threads before interrupting the test thread. This helps determine whether a test is waiting on `Awaitility`, a JDBC connection, a lock, or another call. A thread dump is a **diagnostic signal**, not proof of root cause. Combine it with application logs, transaction logs, and event correlation IDs to reach a conclusion.

## 13. Transactions, Databases, and Timeouts: Especially Costly Mistakes

In Spring TestContext, `@Transactional` on a test method typically starts a **test-managed transaction** and rolls it back afterward. This binds transaction state to the thread. Meanwhile, Spring Modulith's `Scenario.stimulate(...)` and `Scenario.publish(...)` can use **a separate transaction to trigger transactional listeners**, ensuring `AFTER_COMMIT` events are handled.

| Case | When Does the Transaction End? | Risk |
| --- | --- | --- |
| `@Transactional` test calling repository synchronously | Rolls back when the test method ends | Generally safe when on the same thread/transaction |
| Test calling `assertTimeoutPreemptively` around DB work | Worker thread differs from test transaction | Writes may commit and **not roll back** |
| `@Timeout(SAME_THREAD)` on transactional test | JUnit interrupts the test thread on expiry | Does not switch threads; still needs proper I/O and rollback handling |
| `Scenario.publish(...)` with `AFTER_COMMIT` listener | Stimulus commits in a Scenario-managed transaction | Committed side effects **do not roll back with an outer test transaction** |
| `@Async` listener opening its own transaction | Separate thread/transaction | Late-committed state may remain after test timeout |
| HTTP server with `RANDOM_PORT` | Separate server thread | Client test rollback does not guarantee cleaning server DB |

### Why Shouldn't You Just Put `@Transactional` on a Scenario Test?

If a transactional test calls `orders.place(...)` itself and immediately waits for `AFTER_COMMIT`, the test transaction **has not committed yet**, so the listener may never fire and `Scenario` times out. Choose one deliberate design:

1. Let `Scenario.stimulate(...)` execute the stimulus with an appropriate transaction.
2. If you want to test committing via a test transaction, control it with `TestTransaction.flagForCommit()` / `TestTransaction.end()` inside **the same test case**, then clean up committed data.
3. If the listener runs outside the test transaction, wait for the **actual resulting state/event** and clean up by correlation ID.

**Never** try "increasing `andWaitAtMost` from 4 seconds to 40 seconds" when the source transaction is going to roll back and **will never commit**. A longer deadline cannot create a commit that never happens.

### Test Data Must Have Clear Ownership

With H2/JDBC/JPA or Testcontainers, every test case should use a unique UUID. If `Scenario` times out after the stimulus transaction already committed, cleanup must cover data created by the stimulus **and by the listener** if applicable. For tests running in parallel:

- Do not wipe an entire table to clean up one test case unless the database/schema is isolated.
- Do not use global mock resets to cope with an async listener that is still running.
- Do not treat `@DirtiesContext` as a tool to erase committed PostgreSQL data.
- When testing retries/idempotency, verify the actual event publication registry/broker mechanism rather than only in-memory `PublishedEvents`.

## 14. Diagnosing a `Scenario` Timeout in the Right Order

When an event/state wait fails, the first step is not increasing the timeout. Verify **whether a valid path exists from stimulus to completion condition**.

```mermaid
flowchart TD
    A[Scenario timeout] --> B{Is listener in a bootstrapped module?}
    B -->|No| B1[Use extraIncludes or test in consumer module]
    B -->|Yes| C{Did stimulus publish the right event?}
    C -->|No| C1[Check service, mocks, validation]
    C -->|Yes| D{Did the transaction commit?}
    D -->|No| D1[Check Scenario transaction / test rollback]
    D -->|Yes| E{Did listener run successfully?}
    E -->|No| E1[Check @Async executor and exception logs]
    E -->|Yes| F{Does predicate match type and correlation ID?}
    F -->|No| F1[Fix filter / state acceptance criteria]
    F -->|Yes| G{Is infra slower than valid budget?}
    G -->|Yes| G1[Measure CI latency and tune budget]
    G -->|No| G2[Inspect polling, races, cleanup, event ordering]
```

| Symptom | Probable Cause | How to Investigate |
| --- | --- | --- |
| `OrderPlaced` published yet no `NotificationRecorded` | `notification` module not loaded | Check `extraIncludes` and `org.springframework.modulith=DEBUG` logs |
| `AFTER_COMMIT` listener silent | No transaction, transaction rolled back, or lifecycle mismatch | Verify `PlatformTransactionManager`, commit, and listener registration |
| `@Async` does not run or errors out | Executor inactive, or exception not surfaced on test thread | Inspect async executor, logs, and resulting state |
| `Scenario` sees matching event type yet fails predicate | Wrong `orderId` or stale test data | Log correlation IDs and source/result payloads |
| State polling finishes early with `false` | Supplier returns non-null `Boolean`, missing predicate | Use `forStateChange(..., Boolean.TRUE::equals)` |
| `Scenario` waits until expiry despite changed state | Poll supplier reads wrong store/transaction or cannot see commit | Read in appropriate transaction; check visibility |
| Timeout occurs only in CI | Overloaded CI, slow broker/DB, executor starvation | Measure duration/p95 and check infra before loosening budgets |
| `@Timeout` fails before `Scenario` | Outer budget too short | Leave headroom and separate timer scopes |
| Test hangs despite `@Timeout(SAME_THREAD)` interrupt | Driver/I/O or code ignores interrupts | Add client/infra timeouts; keep outermost runner timeout |
| Later test sees record from earlier timed-out test | Listener committed after cleanup, or shared fixture IDs | Await/isolate background work; clean up by ID |
| DB still has row despite `@Transactional` rollback | Used preemptive timeout or separate transaction/thread | Remove `assertTimeoutPreemptively` around DB work; fix tx boundaries |
| `Scenario.notToArrive()` fails to compile on Modulith 1.4 | API introduced in Modulith 2.2 | Use `PublishedEvents` for sync validation, or upgrade stack accordingly |

**Investigation method:** Capture timestamps for stimulus, commit, listener start/end, resulting event, and wait condition. Logging correlation IDs separates "no event arrived" from "event arrived with mismatched filter" — two bugs with completely different fixes.

## 15. CI Quality Gates: Timeouts Must Expose Failures, Not Hide Them

In a multi-module project, timeouts are **execution bounds**, not architectural protection rules. Combine them with:

| Quality Gate | Example | What It Protects |
| --- | --- | --- |
| Architecture gate | `ApplicationModules.verify()` | Cycles, invalid dependencies, internal API access under Modulith rules |
| Module behavior tests | `@ApplicationModuleTest(STANDALONE)` + `PublishedEvents` | Validation, source events, business rules |
| Cross-module event flow | `@ApplicationModuleTest(extraIncludes = ...)` + `Scenario` | Listeners/state reach conditions within wait budget |
| DB integration | JDBC/JPA + transactions and cleanup | Real persistence, rollback/commit, concurrent effects |
| Broker integration | Testcontainers/real-protocol provider stub | Serialization, transport, retries, idempotency |
| CI task timeout | Gradle/Maven/runner job limit | Prevents entire pipeline from hanging indefinitely |

### Architecture Gate Runs Independently of Event Scenarios

File `src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void applicationModulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test **needs no Spring `ApplicationContext`** and waits on no listeners, so there is no reason to apply the Scenario test's 8-second timeout merely to "unify timeouts." It checks structural rules enforced by Spring Modulith; if the project needs specific dependency restrictions, declare `allowedDependencies` or add custom ArchUnit rules.

### Do Not Let Filters/Runners Drop the Architecture Gate

An event-flow test might carry:

```java
@Tag("module")
@Tag("integration")
@Tag("event")
```

whereas the architecture test uses `@Tag("architecture")`. If CI runs only `module & !integration`, it **neither selects** cross-module event flows **nor selects** architecture tests. Run a dedicated architecture stage and appropriate integration stage; verify **actual test counts**, not just a green build status.

### Outer CI Timeouts Do Not Replace Business Timeouts

If the runner kills the entire job on timeout, logs may say only "job exceeded time limit" without identifying which listener was missing or which predicate failed. Therefore:

1. Set a **Scenario wait budget** to fail meaningfully when events/state never arrive.
2. Set a **JUnit method timeout** with enough headroom to catch hanging test bodies.
3. Set **DB/HTTP/broker timeouts** for each managed I/O operation.
4. Set an outermost **runner/job timeout** to stop runaway pipelines.
5. In CI, retain test reports/logs on failure so transactions, listeners, thread dumps, and correlation IDs can be inspected.

Never turn a flaky test into "passed" by dropping its `integration` tag or catching timeout exceptions and skipping assertions. If a budget is genuinely too tight for the environment, measure execution times and adjust with evidence.

## 16. Practice Exercises

1. Run `JUnitTimeoutExamples` and replace `@Timeout(2s)` with `@Timeout(1 ms)`. Explain why tiny arbitrary limits should not be used to benchmark performance.
2. Compare `assertTimeout(Duration)` with `assertTimeoutPreemptively(Duration)` in a plain Java example. Note which block runs on the calling thread and which runs on a worker thread.
3. Create a JPA/H2 repository with an `@Transactional` test and try the preemptive timeout *anti-pattern* on an isolated test database; then rewrite it with `@Timeout(SAME_THREAD)` and cleanup. Never run transaction-breaking experiments on a database with real data.
4. Run `OrderEventTimeoutTests` in Section 8. Record total method duration and Scenario wait duration when `NotificationRecorded` arrives early.
5. Temporarily disable `@EnableAsync` or the listener, observe the difference between synchronous event handling and uncreated events, and explain why a fast green test does not prove concurrency by itself.
6. Remove `extraIncludes = "notification"` from the `order` test. Observe module scope and explain why `ALL_DEPENDENCIES` from `order` does not automatically load reverse-dependent consumers.
7. Deliberately break `.matching(...)` to compare the wrong `orderId`; observe Scenario timing out even though the listener published `NotificationRecorded` of the right type.
8. On `.forStateChange(() -> journal.contains(id), ...)`, try removing the `Boolean.TRUE::equals` predicate. Explain why `false` can make the condition appear satisfied.
9. Try a 100 ms Scenario timeout on a slow CI runner; measure valid processing latency before choosing a new budget rather than raising it blindly.
10. Replace `.andWaitAtMost(...)` with `.customize(factory -> factory.atMost(...).pollInterval(...))`. Observe how many times the state supplier is polled and the effect of the poll interval.
11. For Spring Modulith **1.4**, confirm `EventResult.notToArrive()` **does not exist** in the Javadoc. Then read the **2.2+** Javadoc and state the difference in negative conditions and waiting out the full window.
12. Write `OrderValidationTimeoutTests` to verify `INVALID_ORDER` happens before calling inventory and before publishing events. Explain `PublishedEvents`'s limitations in async scenarios.
13. Create a listener that updates the journal late after a Scenario timeout; build ID-based cleanup or isolated infrastructure so the next run never sees stale data.
14. Introduce an illegal dependency from `order` into `inventory.internal`, then run `ApplicationModules.verify()`. Explain why raising JUnit or Scenario timeouts has **nothing** to do with fixing architectural violations.
15. Design CI with three timeout layers (event wait, JUnit method, runner job) and a mandatory architecture gate. Verify which tests get selected when filtering only `module & !integration`.

### Pre-Merge Checklist

| Question | Passing Criterion |
| --- | --- |
| Do JUnit and Scenario timeouts serve distinct purposes? | One bounds the method; the other bounds condition waiting |
| Is `assertTimeoutPreemptively` avoided with test transactions? | Code expecting rollback is never moved to another thread |
| Does `@Timeout` use an appropriate thread mode? | Prefer `SAME_THREAD` in Spring Test |
| Do Scenario waits use unique IDs and strict predicates? | Never matches events from other test cases |
| Does the state-change predicate define "done" clearly? | Non-null `false` is not treated as success |
| Is the listener present in the required context? | `extraIncludes` or test placed in consumer module as appropriate |
| Does the stimulus transaction commit on time? | `AFTER_COMMIT` listeners have trigger conditions met |
| Is state cleaned up after scenario failures/timeouts? | Committed or late-arriving side effects are handled |
| Does the outer budget have headroom? | JUnit does not interrupt before Scenario reports meaningfully |
| Are I/O timeouts configured separately? | Drivers/brokers/clients cannot hang indefinitely |
| Does `notToArrive` usage match the library version? | Used only on Spring Modulith 2.2+ |
| Does CI preserve diagnostic logs? | Reports, event IDs, and transaction/async logs kept on failure |
| Does the architecture gate run? | `ApplicationModules.verify()` is never dropped by tag filters |

**Key takeaway:** JUnit's `@Timeout` is a **guardrail for method execution time**; `Scenario.andWaitAtMost(...)` is a **deadline for reaching an event or state condition**. With Spring Test, prefer **same-thread** timeouts and avoid preemptive timeouts that break transaction rollbacks. In Spring Modulith, ensure listeners are bootstrapped, transactions commit, predicates match correlation IDs, and cleanup handles side effects. At the same time, always keep `ApplicationModules.verify()` in CI: an event arriving on time does not prove module dependencies are valid.

### References

- [JUnit Jupiter 5.14 — Timeouts in Tests](https://docs.junit.org/5.14.3/api/org.junit.jupiter.api/org/junit/jupiter/api/Timeout.html)
- [JUnit 5 User Guide — Timeouts, Thread Modes, and Debugging](https://docs.junit.org/5.14.0/user-guide/index.html)
- [JUnit 5 API — Assertions.assertTimeout and assertTimeoutPreemptively](https://docs.junit.org/5.14.3/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html)
- [Spring Framework — TestContext Transaction Management and Preemptive Timeouts](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Scenario Javadoc](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith 1.4 — Scenario.When Javadoc](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.When.html)
- [Spring Modulith 1.4 — EventResult Javadoc](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.When.EventResult.html)
- [Spring Modulith 2.2 — EventResult.notToArrive Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html)
- [Spring Modulith 2.2 GA Release Notes — Negative Event Assertions](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
