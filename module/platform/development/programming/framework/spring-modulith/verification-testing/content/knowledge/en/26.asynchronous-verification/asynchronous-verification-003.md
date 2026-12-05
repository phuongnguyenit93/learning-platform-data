# Wait for Conditions Instead of Waiting for a Fixed Duration

> **Chapter:** Async verification  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Testing asynchronous tasks between Spring Modulith application modules using observable conditions rather than guessing latency with `Thread.sleep(...)`. This lesson combines `@ApplicationModuleTest`, after-commit events, databases, integration tests, architectural boundary verification, and CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `Thread.sleep(...)` typically makes asynchronous tests **slow, flaky, and short on evidence**.
2. Write wait conditions grounded in **real business outcomes**, with correlation IDs, time bounds, and sensible polling intervals.
3. Use Awaitility with `await().atMost(...).pollInterval(...).untilAsserted(...)` and `until(...)`.
4. Distinguish the milestones **event published**, **producer transaction committed**, **listener executed**, **side effect committed**, and **workflow completed**.
5. Test an `orders → fulfillment` flow using `@ApplicationModuleListener` with Spring Boot, JPA, and a database; avoid wrapping tests in the wrong transaction.
6. Design assertions for **non-occurrence**, timeouts, failures, retries, and idempotency without creating false positives.
7. Combine module tests, `ApplicationModules.verify()` architectural tests, and integration/E2E tests in CI quality gates.

**Key takeaway:** Do not ask “how many milliseconds is enough to sleep?”. Ask **“what must be true to conclude the work is done, and where can I observe it?”**

## 2. The Problem with Thread.sleep in Asynchronous Testing

Suppose the `orders` module just created an order and published `OrderPlaced`; the `fulfillment` module handles the event on an executor and persists a task.

An easy-to-write but weak test:

~~~java
@Test
void creates_task_eventually() throws Exception {
    UUID orderId = orders.place("CUS-001");

    Thread.sleep(2_000);

    assertThat(fulfillment.hasTask(orderId)).isTrue();
}
~~~

This test makes an implicit assumption: “Regardless of how busy the machine, thread pool, database, and CI are, the consumer will finish within two seconds.” That assumption is unproven and unstable.

### Two Ways It Fails

| Situation | `Thread.sleep(2_000)` | Consequence |
| --- | --- | --- |
| Consumer finishes in 40 ms | Still sleeps the full 2,000 ms | Wastes almost the entire duration |
| Consumer finishes in 2,300 ms | Test asserts at 2,000 ms | Fails even though the system may still satisfy its contract |
| Consumer is never invoked | Sleeps 2,000 ms then fails | Failure detected with no diagnostic context |
| Consumer already failed terminally | Still waits the full 2,000 ms | Delayed feedback |
| Multiple tests run in parallel | Variable delays | Flaky pass/fail depending on load |
| Consumer writes wrong order ID | Sleeping longer does not fix the oracle | Weak assertions can still miss it if not matched by ID |

**Increasing `sleep` from 2 seconds to 20 seconds does not fix the root cause**: the test may fail less often from slowness, but it will always waste 20 seconds on the happy path. If the system genuinely hangs, the test also waits much longer before noticing.

### The Classic Failure: “It Works on My Machine”

~~~text
Developer laptop:  task visible after 60 ms
Idle CI:           task visible after 180 ms
Busy CI:           task visible after 1,400 ms
Occasional CI:     task visible after 2,700 ms

Test: sleep(2,000 ms) then assert.
=> Fails only under high CI load; hard to reproduce.
~~~

These numbers illustrate variability only, **not a Spring Modulith benchmark**. Measure actual repository/CI latency before choosing timeouts or SLAs.

## 3. The Principle of Condition-Based Waiting

Instead of waiting “long enough”, a test should repeatedly check a **predicate** or **assertion** until it succeeds, bounded by a time limit.

~~~mermaid
flowchart TD
    A["Trigger asynchronous work"] --> B["Check completion condition"]
    B --> C{"Condition met?"}
    C -- "Yes" --> D["Test passes immediately"]
    C -- "No" --> E{"Deadline expired?"}
    E -- "Yes" --> F["Test fails with final state"]
    E -- "No" --> G["Wait poll interval"]
    G --> B
~~~

The core trio:

- **Completion condition (oracle):** For example `fulfillment.hasTask(orderId) == true`. It must rely on a **real** consumer outcome.
- **Deadline:** For example at most 10 seconds. This is a test budget, not automatically a business SLA.
- **Polling cadence:** For example every 100 ms. Avoids hammering the database while avoiding overly coarse waits.

If the work finishes in 40 ms, the test can pass on the first or next poll, **without waiting the full 10 seconds**. If a bug prevents the condition from ever being met, the deadline sets a clear bound.

### A Short Awaitility Example

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

UUID orderId = orders.place("CUS-001");

await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(fulfillment.hasTask(orderId)).isTrue());
~~~

Conclusion of the test: **the task for this specific order became observable within 10 seconds in the test environment**.

Do not conclude from this alone that:

- The event was delivered exactly once.
- No retries or intermediate failures occurred.
- Event publications survive restarts.
- An external carrier picked up the shipment.
- All production workflows finish in under 10 seconds.

## 4. From Business Promise to Observable Condition

A good wait condition starts with “completed *what*?”.

Order flow example:

~~~text
Client places order
  -> orders saves OrderEntity
  -> orders publishes OrderPlaced
  -> fulfillment listener handles event
  -> fulfillment saves FulfillmentTask
  -> shipping provider issues label
  -> carrier picks up parcel
~~~

Depending on the contract, the completion point changes:

| Testing goal | Reasonable condition | Insufficient condition |
| --- | --- | --- |
| Producer emits right event | `PublishedEvents` contains `OrderPlaced` with matching ID | Stubbed mock publisher |
| Order committed | Order readable from a fresh transaction | Service just called `save(...)` |
| Fulfillment creates task | `FulfillmentQueries.hasTask(id) == true` after commit | Event published or callback started |
| Shipping label created | `LABEL_READY` state and external receipt per contract | Provider HTTP returns 202 Accepted |
| All workflow branches complete | Orchestrator terminal state saved after required branches | Single consumer processed |
| Event reprocessed safely | No duplicate side effects; valid failure handling | Only checking task exists |

**Never wait for a weak signal and claim a strong contract.** Seeing an event in `PublishedEvents` only shows the producer published it; it does not prove an async listener committed.

### Components of an Adequate Oracle

A pragmatic oracle includes:

1. **Entity/correlation:** Query the exact `orderId` just created.
2. **Outcome:** The state or data required by the business.
3. **Visibility:** Data is readable via the appropriate API/repository after commit.
4. **Terminal semantics:** Does it distinguish in-progress from failed?
5. **Time budget:** If unmet, the test fails within a finite bound.
6. **Diagnostics:** On failure, report the ID and last state/exception if available.

## 5. Understanding Awaitility: until and untilAsserted

Awaitility is a library for awaiting asynchronous conditions with timeouts and polling. In Spring Boot test projects, Awaitility may be pulled in transitively by the test starter depending on the version; otherwise add `org.awaitility:awaitility` to test dependencies with a compatible version.

### 5.1. until: Predicate Returning Boolean

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .until(() -> fulfillment.hasTask(orderId));
~~~

This form fits when the predicate only needs to return true/false.

Or specify the poll interval explicitly:

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .until(() -> fulfillment.hasTask(orderId));
~~~

### 5.2. untilAsserted: Semantically Rich Assertions

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var state = fulfillment.statusFor(orderId);
            assertThat(state).isEqualTo(PreparationState.READY);
        });
~~~

`untilAsserted` retries the assertion until it no longer throws `AssertionError` or the deadline expires. It expresses expectations clearly and usually provides helpful assertion failure details on timeout.

### 5.3. Conditions with Multiple Properties

When a business outcome involves multiple fields, wait for **one consistent state**:

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var snapshot = fulfillment.findTask(orderId);

            assertThat(snapshot).isPresent();
            assertThat(snapshot.orElseThrow().orderId())
                    .isEqualTo(orderId);
            assertThat(snapshot.orElseThrow().status())
                    .isEqualTo(PreparationState.READY);
        });
~~~

This snippet **assumes an API `findTask(UUID)` returning `Optional<TaskSnapshot>`**. It is not part of the complete source in sections 8–10; when implementing, add the corresponding API or use `statusFor(...)` built in the example.

**Avoid splitting assertions across inconsistent reads** if state can change between reads. Reading one snapshot and asserting multiple attributes on that same snapshot enables sound reasoning.

### 5.4. When to Use Predicates vs. Assertions?

| Situation | Preferred | Reason |
| --- | --- | --- |
| Check task exists | `until(() -> hasTask(id))` | Concise and readable |
| Check multiple DTO fields | `untilAsserted(...)` | Clear failure expectation |
| Check specific terminal state | `untilAsserted(...)` | Helpful failure messages |
| Need early exit on FAILED | Separate terminal failure detection | Avoid polling until deadline when success is impossible |
| Verify non-occurrence | Never rely solely on `until(!condition)` | Can pass immediately; see section 15 |

## 6. Setting Timeouts and Poll Intervals with Justification

Do not pick `atMost` and `pollInterval` by guesswork. They serve different purposes.

- **Timeout:** Maximum total wait duration. Base it on test requirements, CI load, database latency, and event scheduling.
- **Poll interval:** Check frequency. Too small loads the DB/HTTP endpoint; too large adds test latency.
- **Poll delay:** Initial wait before the first poll if configured; avoid large delays that erase the benefit of “passing as soon as the condition holds”.

An illustrative table, not a default standard:

| Test type | Initial trial timeout | Trial poll interval | Notes |
| --- | --- | --- | --- |
| Local task with executor | 2–5 seconds | 20–100 ms | Tune to actual CI |
| Module event + database | 5–10 seconds | 50–200 ms | Includes commit and JPA |
| HTTP API polling | 10–20 seconds | 100–500 ms | Avoid excessive endpoint calls |
| Retry via broker or registry | Depends on real policy | Match backoff | Do not set deadline shorter than retry cycle |
| External provider sandbox | Per provider contract | Respect rate limits | Do not infer production SLA |

These numbers are only **starting points for measurement**. If a system must guarantee 99% of workflows under 2 seconds, a passing integration test with a 20-second timeout **does not verify that SLA**. SLAs require separate measurement via latency statistics, load, and percentiles.

### Sharing a Configuration When Appropriate

~~~java
private static final Duration ASYNC_TIMEOUT =
        Duration.ofSeconds(10);

private static final Duration POLL_INTERVAL =
        Duration.ofMillis(100);
~~~

Constants keep policies consistent across tests. However, a test needing a 30-second broker retry should not be forced into the same timeout as a 100 ms local task merely for “style consistency”.

## 7. Why Is a Correlation ID a Prerequisite?

If a test writes:

~~~java
await().atMost(Duration.ofSeconds(10))
        .until(() -> fulfillment.countTasks() > 0);
~~~

It can pass because of a task from an earlier test. **Some task exists** is different from **the task for the request just submitted**.

Write instead:

~~~java
UUID orderId = orders.place("CUS-UNIQUE");
await().atMost(Duration.ofSeconds(10))
        .until(() -> fulfillment.hasTask(orderId));
~~~

Distinguish:

- **Correlation ID:** Connects events, requests, logs, and side effects of the same workflow.
- **Aggregate ID:** E.g., `orderId`; suffices for correlation when each order maps one-to-one with a workflow by design.
- **Idempotency key:** Helps the server recognize two retried HTTP requests as the same logical operation; not automatically identical to a correlation ID.
- **Event ID:** Distinguishes individual publications for deduplication/replay when needed.

For parallel tests, use unique data per case and do not assume sequential IDs start at 1 or the database is empty. If a shared database cannot be isolated, establish a concrete fixture/schema/transaction isolation strategy.

## 8. Spring Modulith Example: Module Structure

We use an application with two application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java                   # Public API
│   ├── OrderPlaced.java                    # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java             # Public API
    ├── PreparationState.java              # Public state
    └── internal/
        ├── OrderPreparationListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

Under the default module detection strategy, `orders` and `fulfillment` are direct modules under the application package `com.example.shop`. The default public API resides in the root package, while `internal` holds private implementation.

**Illustrative contract:**

1. Creating a valid order returns `orderId`.
2. `orders` publishes `OrderPlaced(orderId)` inside the transaction.
3. `fulfillment` receives the event after commit and creates a task.
4. `FulfillmentQueries.statusFor(orderId)` returns `READY` once the task has committed.
5. `NOT_OBSERVED` only means no task has been observed yet; it does **not** prove processing is underway or has failed.

## 9. Producer: Publishing OrderPlaced Inside a Transaction

### 9.1. Spring Boot Entry Point

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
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
~~~

`@EnableAsync` lets async listeners run on Spring's executor. Enabling the annotation does not automatically provide a durable queue, retry policy, or business completion verification.

### 9.2. Public API and Event

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    UUID place(String customerId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

Typed events in the public API should not contain JPA entities, lazy proxies, or internal producer repositories.

### 9.3. JPA Persistence of orders

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String customerId;

    protected OrderEntity() {}

    public OrderEntity(String customerId) {
        this.customerId = customerId;
    }

    public UUID getId() {
        return id;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

The example uses Jakarta Persistence compatible with Java 17+ and JPA supporting `GenerationType.UUID`. For projects using sequences or other identities, swap the ID strategy to match your database.

### 9.4. Application Service Publishing the Event

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.internal.persistence.OrderEntity;
import com.example.shop.orders.internal.persistence.OrderRepository;

@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public UUID place(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "customerId must not be blank");
        }

        var saved = orders.save(new OrderEntity(customerId));
        UUID id = saved.getId();

        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

`publishEvent` is invoked **inside transaction T1**. The after-commit consumer can start after the method returns, and consumer transaction T2 must finish before the task becomes readable. Tests must not attach “fulfillment is ready” to `place(...)` returning an ID.

## 10. Consumer: Observable Side Effects

### 10.1. Public Query API

**`src/main/java/com/example/shop/fulfillment/PreparationState.java`**

~~~java
package com.example.shop.fulfillment;

public enum PreparationState {
    NOT_OBSERVED,
    READY
}
~~~

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

import java.util.UUID;

public interface FulfillmentQueries {
    PreparationState statusFor(UUID orderId);
}
~~~

`NOT_OBSERVED` has a narrow meaning: the task is not visible yet. It is insufficient to distinguish in-progress, terminal failure, or a non-existent order ID. Production systems can use richer states like `ACCEPTED`, `PROCESSING`, `READY`, and `FAILED`.

### 10.2. Persistence

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTask.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "fulfillment_tasks")
public class FulfillmentTask {

    @Id
    private UUID orderId;

    protected FulfillmentTask() {}

    public FulfillmentTask(UUID orderId) {
        this.orderId = orderId;
    }
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTaskRepository.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface FulfillmentTaskRepository
        extends JpaRepository<FulfillmentTask, UUID> {}
~~~

### 10.3. After-Commit Listener

**`src/main/java/com/example/shop/fulfillment/internal/OrderPreparationListener.java`**

~~~java
package com.example.shop.fulfillment.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTask;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Component
class OrderPreparationListener {

    private final FulfillmentTaskRepository tasks;

    OrderPreparationListener(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!tasks.existsById(event.orderId())) {
            tasks.save(new FulfillmentTask(event.orderId()));
        }
    }
}
~~~

`@ApplicationModuleListener` typically processes events **asynchronously, after commit, and in a separate transaction** per Spring Modulith semantics. Hence, completing `orders.place(...)` does not guarantee the task has been written.

**Important note on idempotency:** `existsById` followed by `save` is not completely safe when two invocations process duplicate events concurrently. The primary key prevents two duplicate rows, but the second invocation can throw a unique-constraint exception. Section 18 proposes corresponding tests.

### 10.4. Query API Reading Consumer State

**`src/main/java/com/example/shop/fulfillment/internal/FulfillmentQueryService.java`**

~~~java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Service
class FulfillmentQueryService implements FulfillmentQueries {

    private final FulfillmentTaskRepository tasks;

    FulfillmentQueryService(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @Override
    @Transactional(readOnly = true)
    public PreparationState statusFor(UUID orderId) {
        return tasks.existsById(orderId)
                ? PreparationState.READY
                : PreparationState.NOT_OBSERVED;
    }
}
~~~

Tests observe via the **consumer module's public API**, without importing internal JPA repositories. When each poll runs in its own read transaction, it can see the row committed by the listener.

## 11. Module Test: PublishedEvents Is the Producer Oracle

Before testing the consumer, verify that the producer actually emits the event.

**`src/test/java/com/example/shop/orders/OrderPublicationTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-publish;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderPublicationTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_order_placed_for_created_order(
            PublishedEvents events) {

        UUID id = orders.place("CUS-PUBLISH");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void invalid_request_publishes_nothing(
            PublishedEvents events) {

        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

**Evidence from the test above:** The producer emits an event with the right type/ID; blank input is rejected before publishing.

**Not proven:** That the listener ran, the consumer database committed, or the publication survives a restart. `PublishedEvents` observes published events; the publisher may publish inside T1 before commit, and listeners in other modules may not be loaded in an `@ApplicationModuleTest` context.

`anySatisfy` only proves **at least one event matches**, not exactly one. If the contract requires cardinality, add an event-count assertion using the API appropriate for your library version.

## 12. Integration Test: Awaitility Instead of Thread.sleep

This is the core of the lesson. The test must include **both producer and consumer modules**, a transaction manager, a real listener, and a database.

**`src/test/java/com/example/shop/OrderFulfillmentAsyncTest.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

import com.example.shop.orders.OrderCommands;
import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-fulfillment;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderFulfillmentAsyncTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void eventually_creates_task_after_order_commit() {
        String customerId = "CUS-" + UUID.randomUUID();

        UUID orderId = orders.place(customerId);
        assertThat(orderId).isNotNull();

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(fulfillment.statusFor(orderId))
                                .isEqualTo(PreparationState.READY));
    }
}
~~~

### Why Is This Test Better Than Fixed Sleeping?

- The test can pass as soon as the `READY` task appears, without waiting out the timeout.
- Results rely on **readable business state**, not guessed timings.
- Assertions bind to the exact `orderId` of the current run.
- Finite timeout prevents CI from hanging indefinitely.
- If the listener drops its annotation, a transaction rolls back, or the wrong ID is written, the condition fails and the test catches it.

### Why Use @SpringBootTest(NONE)?

The evidence needed is Java/event communication across modules and the database, **not an HTTP server**. `WebEnvironment.NONE` avoids starting an embedded server and reduces unnecessary scope. Use a separate `RANDOM_PORT` test when verifying HTTP requests and status endpoints.

### Why Not Annotate the Test with @Transactional?

If the test method is annotated with `@Transactional`, calling `orders.place(...)` can join the transaction opened by the test. The test framework typically rolls back that transaction when the test ends; `AFTER_COMMIT` listeners may never run because there is no real commit.

In the test above, the producer service's transaction commits on its own via the Spring proxy, allowing the after-commit listener to fire as configured. Clean up test data via fixtures/isolation rather than using an outer rollback for “convenient cleanup” when after-commit behavior is what you are verifying.

## 13. Condition-Based Waiting via HTTP Polling

An external client may receive `202 Accepted` when creating an order and then poll a status endpoint.

~~~mermaid
sequenceDiagram
    participant C as Client/test
    participant API as Orders API
    participant F as Fulfillment status API

    C->>API: POST /api/orders
    API-->>C: 202 + orderId
    loop Until READY or deadline
        C->>F: GET /api/fulfillments/{id}/preparation
        F-->>C: PROCESSING or READY
    end
    Note over C,F: READY is the target outcome; initial 202 is not completion
~~~

### Illustrative Contract

- `POST /api/orders` returns `202` with `orderId`.
- `GET /api/fulfillments/{id}/preparation` returns status JSON.
- State `READY` means the task has been committed per contract.
- `FAILED` means terminal business failure; stop polling.
- `UNKNOWN` or HTTP 404 must be handled explicitly, not treated as forever pending.

Actual HTTP statuses depend on design. A status resource might always return HTTP 200 with a `state` field; returning HTTP 202 on every poll is not mandatory.

### HTTP Test with RANDOM_PORT

The example below is a **test skeleton** assuming the endpoints and JSON contract are implemented:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpPollingTest {

    @Autowired
    TestRestTemplate http;

    @Test
    void client_waits_for_ready_outcome() {
        var accepted = http.postForEntity(
                "/api/orders",
                Map.of("customerId", "CUS-" + UUID.randomUUID()),
                JsonNode.class);

        assertThat(accepted.getStatusCode())
                .isEqualTo(HttpStatus.ACCEPTED);
        assertThat(accepted.getBody()).isNotNull();

        String orderId = accepted.getBody()
                .path("orderId").asText();

        assertThat(orderId).isNotBlank();

        await()
                .atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> {
                    var status = http.getForEntity(
                            "/api/fulfillments/{id}/preparation",
                            JsonNode.class,
                            orderId);

                    assertThat(status.getStatusCode())
                            .isEqualTo(HttpStatus.OK);
                    assertThat(status.getBody()).isNotNull();
                    assertThat(status.getBody()
                            .path("orderId").asText())
                            .isEqualTo(orderId);
                    assertThat(status.getBody()
                            .path("state").asText())
                            .isEqualTo("READY");
                });
    }
}
~~~

**Limitations:** This test assumes the endpoint does not return HTTP 200/READY while still pending, and returns `200` with the body once READY. If the endpoint returns a temporary 404, `getForEntity`/error handlers may produce responses or exceptions depending on client/config; wait conditions and retry policy must align with the contract. Do not blindly ignore all HTTP 500s — that could be a terminal failure or a bug the test should surface.

In production, checking status over a network also involves authentication, rate limits, consistency, and HTTP client timeouts, so choose poll intervals accordingly.

## 14. Terminal Failure State: Do Not Wait Until the Deadline in Vain

Suppose a workflow exposes states:

~~~java
public enum WorkflowState {
    ACCEPTED,
    PROCESSING,
    RETRY_WAIT,
    READY,
    FAILED
}
~~~

If the consumer already recorded `FAILED`, waiting for 10 seconds while repeatedly asserting `READY` only makes the test slow and harder to diagnose.

### Logical Model of the Wait Condition

~~~text
while (time < deadline):
    state = query(workflowId)

    if state == READY:
        return success

    if state == FAILED:
        fail("Workflow failed: " + reason)

    if state in [ACCEPTED, PROCESSING, RETRY_WAIT]:
        wait(pollInterval)

fail("Timed out; last state=" + state)
~~~

This is **pseudocode illustrating the policy**. Never use fixed `Thread.sleep` as the whole mechanism; when using a polling library, leverage early-exit and fail-fast checks on terminal states according to your library version's API.

### With Awaitility

One option is to detect terminal failure and throw a meaningful exception while configuring Awaitility **not to ignore that exception** per the API of your version. Avoid writing an `untilAsserted` block that swallows every HTTP/DB exception, as unrecoverable errors will turn into confusing timeouts.

**Conceptual boundary:**

| Observed outcome | Meaning | How to handle |
| --- | --- | --- |
| `READY` | Business success per contract | Pass |
| `FAILED` | Terminal failure recorded by server | Stop early, fail clearly |
| `ACCEPTED/PROCESSING/RETRY_WAIT` | Non-terminal | Keep polling within deadline |
| No state seen before deadline | Completion not observed | Timeout; do not assume business FAILED |

**Test timeout does not equal business `FAILED`.** A workflow might complete right after the test deadline expires, yet the test must still fail to indicate that the time/observability criterion was not met in that environment.

## 15. Asserting “Did Not Happen”: The Trap of until(!condition)

There is an important difference between **waiting for something to appear** and **proving something never happens**.

A flawed test:

~~~java
await()
        .atMost(Duration.ofSeconds(5))
        .until(() -> !fulfillment.hasTask(orderId));
~~~

If no task exists right after the order command, the predicate is **immediately true** and the test passes, even if a buggy listener creates the task milliseconds later. Such a test fails to prove the event is never handled.

### When You Need to Prove an Event Was Blocked by Rollback

For example, the producer publishes and then the transaction rolls back. A stronger strategy includes:

1. Confirm transaction T1 actually rolled back using orders data.
2. Confirm the listener uses the `AFTER_COMMIT` phase and has no out-of-transaction fallback configured.
3. Observe event delivery/transaction synchronization or publication state as appropriate.
4. If needed, use a test hook/controlled executor capable of draining relevant tasks before asserting.
5. Define a justified observation window when the contract says “must not occur within X seconds”, rather than calling it “never”.

### Awaitility during: Only When the Requirement Is a Stability Window

Awaitility provides ways to express that a condition must hold for a given window, such as `during(Duration)` depending on version:

~~~java
await()
        .during(Duration.ofMillis(500))
        .atMost(Duration.ofSeconds(2))
        .until(() -> !fulfillment.hasTask(orderId));
~~~

**Important:** This example only checks absence **during a 500 ms window**; it does not prove all async tasks in the system have drained or prove permanent absence. For rollbacks and eventual scheduling, combine transaction/dispatch control for strong evidence.

### Better Approach for Negative Tests

If the contract is “do not publish an event when validation fails”, a producer module test can assert `PublishedEvents.ofType(...).isEmpty()` after the validation call throws an exception **before publishing**. That is a well-founded synchronous condition.

If the contract is “do not create a task from a rolled-back order”, the test needs awareness of transaction phases and execution lifecycles; querying the consumer immediately is not enough.

## 16. Waiting with CountDownLatch When Ordering Must Be Controlled

Polling fits when observing final state. However, to test race conditions, ordering, or “listener started but not yet written”, you can use synchronization primitives inside test fixtures.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

// Inside controlled test port/gateway:
entered.countDown();

if (!release.await(5, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Test gate not released");
}

// Continue delegating to the real implementation.
~~~

**This is a snippet inside a test gateway**, not production implementation. In the test:

1. Configure the gateway to block the task creation step.
2. Trigger the order/event.
3. Use `entered.await(5, TimeUnit.SECONDS)` to confirm the listener entered the gateway.
4. Before calling `release`, assert the task does not exist yet.
5. Call `release.countDown()`, then await task appearance with Awaitility.
6. Always release in `finally` so the executor does not hang if an assertion fails.

This pattern proves **listener invocation** differs from **consumer completion** with deterministic ordering, without relying on `Thread.sleep`.

### Comparing Polling and Latches

| Technique | Best used for | Should not be used to |
| --- | --- | --- |
| Awaitility on public query API | Waiting for final business outcome | Substitute for the contract of the observed outcome |
| `CountDownLatch` in test fixture | Synchronizing a specific execution point | Infer transaction committed if placed before commit |
| `CompletableFuture`/promise from test-controlled dependency | Coordinating the outcome of the task under test | Claim external system finished if future only enqueued |
| `Thread.sleep` | Very rarely: simulating delay inside a controlled fake | Prove an async flow finished |

**Do not turn a “listener entered” latch into a “task persisted” oracle.** They are two distinct milestones.

## 17. Rollback and Transactions in Spring Modulith

Suppose the producer runs:

~~~text
BEGIN T1
    INSERT order
    publish OrderPlaced(orderId)
    error occurs
ROLLBACK T1
~~~

`PublishedEvents` may have observed the event even though T1 rolled back. With an after-commit `@ApplicationModuleListener`, the consumer should not create a task for a rolled-back transaction.

### Triggering an Intentional Rollback

Snippet inside an integration test with `OrderCommands` and `TransactionTemplate` injected:

~~~java
@Autowired
TransactionTemplate transactions;

@Test
void rolls_back_an_order_after_publication() {
    UUID orderId = transactions.execute(status -> {
        UUID created = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return created;
    });

    assertThat(orderId).isNotNull();

    // Needs a dedicated public query API or test fixture to
    // confirm the order row did not commit; do not infer from UUID.
}
~~~

This example is **not yet a complete test for absence of side effects**. Simply calling `fulfillment.statusFor(orderId)` right after the transaction and seeing `NOT_OBSERVED` could still miss an erroneous side effect arriving after a slight delay.

A complete test must verify data rollback, listener phase, fallback policy, and sufficiently strong observation for async tasks. Do not attach `@Transactional` to after-commit consumer tests if the test rolls back the entire transaction and prevents listeners from firing as in production.

## 18. Retry, Duplicate Delivery, and Idempotency: Waiting for the Right Post-Error Condition

For workflows with retries, the consumer may receive an event multiple times, or events may be redelivered after failures.

~~~text
OrderPlaced(42) -> consumer attempt #1 -> transient error
                 -> consumer attempt #2 -> writes task
                 -> consumer attempt #3 due to replay -> ?
~~~

**The evidence required is not merely “a task eventually exists”.** You also need:

- The task belongs to the right order ID.
- Side-effect count matches the contract (e.g., only one task).
- The handler does not get stuck on duplicate/unique-constraint errors.
- Failures are recorded per policy; retries/resubmissions do not multiply effects.
- If a durable publication registry is present, the publication is processed/completed per adapter.

### Race Condition in the Example

Handler:

~~~java
if (!tasks.existsById(event.orderId())) {
    tasks.save(new FulfillmentTask(event.orderId()));
}
~~~

Two concurrent invocations can both observe “does not exist” and both insert. The primary key prevents two rows, but one invocation can hit a unique violation. Production designs need idempotent upserts or duplicate-key handling with proper transactions, backed by concurrency tests.

### Waiting for Eventual Success Does Not Guard Against All Bugs

~~~java
await().atMost(Duration.ofSeconds(10))
        .until(() -> fulfillment.statusFor(orderId)
                == PreparationState.READY);
~~~

This snippet proves `READY` appeared, **not that there were no failing retries**. When idempotency/reliability is a promise, add integration tests observing publication state, duplicate attempts, unique constraints, and recovery.

**Never assume Spring Modulith always retries indefinitely out of the box.** Tracking incomplete publications and resubmitting depends on the specific Event Publication Registry adapter, dependencies, version, and configuration.

## 19. Production-Like Databases: Polling Must Read Real State

H2 keeps examples compact and fast, yet transaction isolation, locking, native SQL, and unique constraints can differ from production PostgreSQL/MySQL. When testing claims involving those properties, use Testcontainers with a compatible database.

~~~java
package com.example.shop;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrderFulfillmentPostgresTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject OrderCommands and FulfillmentQueries,
    // run the same await status == READY oracle as section 12.
}
~~~

This is a **configuration skeleton**, not a complete test method. It requires `spring-boot-testcontainers`, Testcontainers Jupiter/PostgreSQL, JDBC driver, and a container runtime. `@ServiceConnection` comes with Spring Boot 3.1+; use a compatible version.

### Transaction Pitfalls While Polling

If a test or query holds onto a stale transaction snapshot, repeated reads may still fail to see a row just committed by another listener. Remember to:

- Never wrap the entire polling loop in a rolling-back test transaction.
- When needed, open a short read transaction via the public query API on each poll.
- Watch out for database isolation levels, cache/JPA persistence contexts, and replica lag.
- Avoid repeatedly reading the same stale managed entity expecting it to refresh automatically.
- For eventually consistent read models, check version or final state from the observation point chosen by the contract.

**Polling cannot fix a stale-read design.** It only retries; if every retry reads a stale snapshot, raising the timeout will not help.

## 20. Event Publication Registry: Wait for the Registry or Wait for Business Outcomes?

Spring Modulith provides an Event Publication Registry to track event publications with an appropriate adapter. Yet three milestones are often confused:

| Signal | Used to prove | Insufficient to prove |
| --- | --- | --- |
| `PublishedEvents` contains event | Producer published | Consumer processed |
| Registry marks publication completed | Listener finished per registry semantics | External workflow completed |
| `FulfillmentQueries.statusFor(id) == READY` | Fulfillment task appeared via API | Event can recover across restarts |
| Receipt from shipping provider | External step reached provider-confirmed state | All internal modules respect architecture |

For example, a listener only calls an external API and receives HTTP 202 to enqueue label creation. The listener can return successfully and the registry can complete the publication, **yet the label has not been generated**. If the contract requires “label ready”, wait for the provider callback/receipt poll or a module-owned workflow state recorded after the final outcome arrives.

### Recovery Tests

When the requirement is that events are not lost across restarts:

1. Use a real persistent publication registry adapter.
2. Deliberately fail the consumer.
3. Confirm the publication is recorded as pending per adapter mechanism.
4. Clear the fault and trigger resubmission/restart per supported policy.
5. Wait for the business side effect with a reasonable deadline.
6. Confirm idempotency and publication status per contract.

Do not hard-code table names or resubmission APIs across all versions; test with the project's actual dependencies and configuration.

## 21. Verifying Architectural Boundaries When Using Events

In our example, `fulfillment` imports the public event:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

That complies with the default API of the `orders` module. It must not import:

~~~java
// Violates Modulith's default package boundary:
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

An integration test can still pass even if the consumer accesses internal JPA entities of the producer. Therefore, a separate architectural test is required:

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void modules_respect_public_api_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` checks the dependency graph, dependency cycles, and public API visibility per Spring Modulith's model, plus allowed dependencies if configured. It does **not** prove the event consumer committed, so it does not replace `OrderFulfillmentAsyncTest`.

If `fulfillment` may only depend on `orders`, you can declare:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.fulfillment;

import org.springframework.modulith.ApplicationModule;
~~~

The whitelist should reflect reviewed design; never add modules just to turn tests green. When using `@NamedInterface` for a dedicated event package, update the whitelist with the matching named interface.

## 22. Troubleshooting: Condition Never Becomes True

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `PublishedEvents` green, Awaitility times out | Consumer listener not bootstrapped | Check context and annotations |
| Event published, consumer does not run | T1 rolled back or after-commit listener has no suitable transaction | Check transaction phase |
| Test has `@Transactional` and always times out | Test rolls back; no AFTER_COMMIT | Let producer commit via service proxy |
| Listener logs “started”, task never appears | T2 failed/rolled back or still running | Check exceptions and DB state |
| Task exists in DB, query misses it | Stale snapshot, cache, or wrong ID | Check transaction/isolation, correlation |
| Test flaky in CI | Variable executor/DB latency | Use Awaitility and measure latency |
| Test passes fast despite broken rollback | `until(!condition)` returns true immediately | Design negative test around phase/synchronization |
| Polling creates excessive load | Interval too small | Adjust interval/backoff |
| API returns 404/500 then test only times out | Overly broad exception ignoring | Classify transient vs. terminal errors |
| Retry happens but duplicate task/handler fails | Weak idempotency | Test duplicates/concurrency |
| Testcontainers runs slow | Image pull, startup, or migrations | Separate infra overhead from test logic |
| HTTP status 202 yet client assumes finished | Confusing acceptance with completion | Expose clear terminal endpoint/status |
| Integration green yet architecture red | Consumer imports `internal` | Fix public API/dependencies, keep `verify()` |

### Effective Investigation Steps

1. Log `orderId`/`workflowId` from request creation.
2. Check whether the producer transaction committed.
3. Verify the producer published the event with the right payload.
4. Verify the consumer listener is registered and received the event.
5. Inspect consumer exceptions and transaction commit/rollback.
6. Query state using the same ID, avoiding stale reads.
7. If a registry exists, check publication state and retry policy.
8. Only then evaluate whether the timeout/CI capacity is too tight.

Increasing timeouts indefinitely only masks design bugs. Observable conditions and diagnostics uncover root causes.

## 23. CI Quality Gates for Asynchronous Testing

~~~mermaid
flowchart LR
    PR["Pull request"] --> U["Unit + adapter tests"]
    U --> A["ApplicationModules.verify()"]
    A --> P["Publisher module tests"]
    P --> I["Consumer Awaitility integration"]
    I --> R["Retry / idempotency / recovery"]
    R --> E["Critical HTTP E2E"]
    E --> G{"Required gates pass?"}
    G -- "Yes" --> M["Allow merge/release"]
    G -- "No" --> F["Diagnose and fix"]
~~~

| Gate | Evidence | Enforcement |
| --- | --- | --- |
| Unit/slice | Validation and adapter contracts | Run on every PR |
| Architectural verification | No module API/dependency violations | `ApplicationModules.verify()` on every PR |
| Producer module | Right event type/payload | `@ApplicationModuleTest` + `PublishedEvents` |
| Consumer integration | Post-commit side effect | Awaitility on public query API |
| Database integration | Real transactions/constraints | Testcontainers when production-like engine needed |
| Reliability/recovery | Duplicates, retries, and registry | Failure injection and restart when promised |
| API E2E | Client sees terminal outcome | HTTP polling on exact ID |

### CI Time Management Principles

- Run unit and architecture tests early for fast feedback.
- Critical async tests must have finite deadlines, never hanging indefinitely.
- Measure p50/p95 latency and timeout rates in integration jobs to choose `atMost` on data.
- Avoid widespread `Thread.sleep` calls that slow the whole suite.
- Separate infrastructure jobs when helpful, without accidentally skipping mandatory quality gates.
- On test timeouts, attach correlated producer/consumer logs and final observed state.
- Keep test data isolated; never depend on execution order.
- CI guards against both **illegal dependencies** and **behavioral regressions**; one test layer cannot replace all others.

A production SLA promise must be measured under appropriate load environments; it cannot be inferred from a single passing `await().atMost(10s)` integration test.

## 24. Practice Exercises

### Exercise A — Fix a Test Using Thread.sleep

Start from:

~~~java
UUID id = orders.place("CUS-A");
Thread.sleep(3_000);
assertThat(fulfillment.statusFor(id))
        .isEqualTo(PreparationState.READY);
~~~

Convert it to Awaitility with suitable `atMost` and `pollInterval`. Explain why the new test passes early when work finishes quickly and fails within bounds when real bugs occur.

### Exercise B — Catch a Forgotten Listener

Write `OrderPublicationTest` and `OrderFulfillmentAsyncTest`. In a practice branch, temporarily remove `@ApplicationModuleListener` from the consumer. Explain why the publisher test can still pass while consumer integration times out. Restore the annotation.

### Exercise C — Create a Controlled Race Condition

Use a `CountDownLatch` or fake test port to pause the listener right before the DB write step. Confirm the listener has started while the task has not yet appeared. After releasing, Awaitility must observe the `READY` task. Do not use fixed sleeps to enforce ordering.

### Exercise D — Negative Assertion

A developer writes `await().until(() -> !hasTask(id))` to test that transaction rollback creates no task. Explain the false positive, then design evidence combining producer data rollback, `AFTER_COMMIT` phase, dispatch control, and a justified observation window.

### Exercise E — Terminal States

Extend `PreparationState` to `ACCEPTED, PROCESSING, RETRY_WAIT, READY, FAILED`. Design polling that stops successfully at `READY`, fails fast at `FAILED`, and times out when state remains non-terminal. Distinguish test timeout from business failure.

### Exercise F — Durability and Retries

If the project uses a persistent Event Publication Registry, simulate consumer failure, restart, or resubmit per the configured mechanism. Wait for the final side effect, then verify publication completion and idempotency. Explain why in-JVM tests alone cannot prove restart survival.

### Exercise G — Production-Like Database

Run the same consumer integration test on PostgreSQL Testcontainers and real migrations if production uses Flyway/Liquibase. Check stale reads, isolation, and unique constraints under concurrent duplicate delivery.

### Exercise H — Architectural Verification

Try importing `orders.internal.persistence.OrderEntity` from the `fulfillment` module. Run `ApplicationModules.verify()` and confirm the test fails; fix it to import only the public event `OrderPlaced`.

### Self-Assessment Questions

1. Why can `Thread.sleep(2_000)` be both slow and flaky?
2. On what stopping condition does Awaitility differ from sleep?
3. What does `PublishedEvents` prove, and what does it not prove?
4. Why does an after-commit `@ApplicationModuleListener` not run when a test transaction rolls back?
5. Why is `await().until(() -> !hasTask(id))` usually insufficient as a negative test?
6. Does `during(Duration)` prove a behavior will never happen?
7. When should you use `CountDownLatch` rather than polling alone?
8. Why is a timeout not synonymous with business `FAILED`?
9. Why does a task existing not prove an exactly-once business effect?
10. Why are architecture tests still needed even when integration tests pass?

## 25. Condition-Based Testing Checklist

- [ ] Claim to prove and business stage are clearly defined.
- [ ] Wait condition reads real output/state, not just mock invocations.
- [ ] Assertions use the test's exact `orderId`/correlation ID.
- [ ] Timeout is finite and fits the test type; not treated as an automatic SLA.
- [ ] Poll interval is gentle on DB/HTTP without being too sparse.
- [ ] Test can pass immediately once condition holds, without fixed full-duration sleeps.
- [ ] If a `FAILED` state exists, the test exits early and reports the cause.
- [ ] On HTTP/DB errors, not all exceptions are blindly ignored.
- [ ] Consumer tests run real listeners, committed producer transactions, and fresh query reads.
- [ ] Tests do not wrap themselves in outer rollback transactions that inadvertently suppress `AFTER_COMMIT`.
- [ ] Negative tests do not use `until(!condition)` to claim “never”.
- [ ] When needed, latches/gateways control execution ordering deterministically.
- [ ] Database fixtures and container lifecycles are isolated.
- [ ] Duplicates/retries/restarts have dedicated tests if required by contract.
- [ ] `ApplicationModules.verify()` runs in CI quality gates alongside event integration tests.

## 26. Key Takeaways

**Condition-based waiting** keeps asynchronous tests fast when work finishes early, bounded when work fails, and explicit about **the evidence actually observed**. `Thread.sleep(...)` only guesses a delay without confirming workflow completion. With Spring Modulith, use `@ApplicationModuleTest` + `PublishedEvents` to verify the producer, Awaitility and after-commit integration tests to observe consumer side effects, and reliability tests when retries, duplicates, or durability are required.

Do not overlook **negative assertions**, transaction boundaries, correlation IDs, and terminal states. Pair these checks with `ApplicationModules.verify()` and CI quality gates to both preserve application module boundaries and prevent regressions in asynchronous communication.
