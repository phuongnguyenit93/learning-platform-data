# Defining the Completion Point of an Asynchronous Flow

> **Chapter:** Async verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Defining when an asynchronous workflow across application modules is truly complete; observing results after transaction commit, testing producers/consumers, and protecting architecture with CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **request accepted**, **event published**, **producer committed**, **listener invoked**, **consumer committed**, and **workflow completed**.
2. Express a **completion criterion** in terms of business behavior, observable data, correlation ID, and deadline.
3. Use `@ApplicationModuleTest` with `PublishedEvents` to verify the producer, without mistaking publication evidence for consumer completion evidence.
4. Write integration tests for `@ApplicationModuleListener` after commit, using Awaitility to wait for results in the database through the consumer module's public API.
5. Distinguish test timeouts from the business `FAILED` state, as well as verify rollback, retry, duplicate delivery, and idempotency.
6. Design clear HTTP status/polling or completion callbacks when the client cannot wait for the entire workflow.
7. Combine `ApplicationModules.verify()`, module tests, database tests, and E2E tests in CI quality gates to prevent invalid dependencies and asynchronous regressions.

**Central question:** If `POST /api/orders` has returned successfully, `OrderPlaced` has been published, and the listener has started running, at what point are we allowed to state that **“delivery preparation has completed”**?

The answer must be based on **a business contract and a trustworthy observation point**, not on an annotation name or a log line.

## 2. Completion Is a Business Contract, Not a Method Call

Consider a Spring Modulith application consisting of `orders` and `fulfillment`. After an order is placed, the `fulfillment` module creates a delivery preparation task.

~~~mermaid
sequenceDiagram
    participant C as Client / Test
    participant O as orders
    participant DB1 as Orders DB
    participant EV as Spring Events
    participant F as fulfillment
    participant DB2 as Fulfillment DB

    C->>O: placeOrder(customerId)
    O->>DB1: INSERT order in transaction
    O->>EV: publish OrderPlaced(orderId)
    Note over O,EV: Publishing does not mean committed
    O->>DB1: Commit order
    O-->>C: orderId / HTTP 202
    EV-->>F: Listener runs after commit
    F->>DB2: INSERT fulfillment task
    F->>DB2: Commit consumer transaction
    C->>F: Check preparation status
    F-->>C: READY
~~~

Each milestone provides a different kind of evidence:

| Milestone | Signal | What can be concluded | What cannot yet be concluded |
| --- | --- | --- | --- |
| A — Accepted | Server returns ID or HTTP `202 Accepted` | Request has been accepted per contract | Downstream tasks are finished |
| B — Published | `publishEvent(...)` is called | Producer requested event publication | Producer transaction has committed |
| C — Producer committed | Order row readable after commit | Producer data exists in DB | Consumer processed successfully |
| D — Listener invoked | Callback/log in consumer | Consumer started processing | Side effect has committed |
| E — Consumer committed | Task readable via query in another transaction | Specific side effect exists | Parcel has physically been delivered |
| F — Business terminal state | State `READY`/`DELIVERED` per contract | Defined business stage is complete | Steps outside that stage |

**Specifically:** The producer can call `publishEvent(...)` *before* the transaction commits. In an after-commit listener configuration, a consumer callback should not fire for an event published in a transaction that ultimately rolls back.

### Defining a Good Completion Criterion

Each criterion needs to answer five questions:

1. **Subject:** Which workflow, identified by which `orderId` or `workflowId`?
2. **Stage:** Task creation, label issuance, handoff to carrier, or hand delivery?
3. **Success condition:** Which exact state or side effect must be true?
4. **Observation source:** Public API, committed row, confirmation callback, or receipt from an external system?
5. **Deadline and failure:** Is waiting indefinitely allowed? How are timeout/failed/retry handled?

Example:

> “The **fulfillment task preparation** step for `orderId=42` is complete when the `fulfillment` module has committed a task for order 42, and a fresh read through the public query API returns `READY`.”

This definition does **not** claim that the parcel has been picked up by the carrier or delivered to the customer. Those are separate completion criteria.

## 3. Choosing the Endpoint Milestone for the Right Workflow

An event can branch into multiple flows:

~~~text
OrderPlaced
  ├── fulfillment: create delivery preparation task
  ├── notifications: send confirmation email
  ├── billing: initiate payment request
  └── analytics: update metrics
~~~

You do not always wait for all four branches. If the API only promises **“order accepted”**, committing the order is enough. If reporting **“ready for shipping”**, the corresponding task/label creation steps must finish. If promising **“email delivered”**, an email provider HTTP client returning 202 can only prove the email request was accepted, not necessarily that it reached the inbox.

| Workflow | Meaningful completion point | Common misconception |
| --- | --- | --- |
| Create order | Order committed | Controller method just entered |
| Prepare fulfillment | `READY` task committed | `OrderPlaced` event published |
| Send email via API | Provider confirms request received, if contract only promises enqueue | Send method invoked |
| Email successfully delivered | Delivery receipt per provider guarantee | HTTP 2xx from enqueue |
| Sync read model | Projection reaches expected aggregate version | Listener started |
| Payment | Payment reaches terminal state per gateway contract | Payment intent created |
| Export report | File/manifest finished and downloadable | Job triggered by scheduler |

**State names must have clear semantics.** `COMPLETED`, `READY`, `SUCCEEDED` can all fit, but it must be clear “completed *what*”.

### Sample State Model

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> PROCESSING
    PROCESSING --> READY: Side effect committed
    PROCESSING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> PROCESSING: Retry
    PROCESSING --> FAILED: Terminal error
    RETRY_WAIT --> FAILED: Retry conditions exhausted
    READY --> [*]
    FAILED --> [*]
~~~

This is a **suggested business state design**, not an enum automatically generated by Spring Modulith. An application may use different states or names; tests must follow the real contract.

## 4. What Does @ApplicationModuleListener Do and Not Do?

Spring Modulith's `@ApplicationModuleListener` is used for module listeners, typically following an **after-commit**, **asynchronous**, and **separate-transaction** execution model, given compatible async/transaction infrastructure and version.

This means:

- The producer method can return before the consumer finishes.
- With after-commit semantics, the listener should only execute side effects for events from committed producer transactions.
- The consumer can write data in its own transaction.
- Listener exceptions are not necessarily propagated back to the producer HTTP request.
- A callback being scheduled or started does not mean it has committed successfully.

~~~text
Transaction T1: orders
    INSERT order
    publish OrderPlaced
    COMMIT

Event hand-off / async executor
    (consumer may not have run yet)

Transaction T2: fulfillment
    INSERT fulfillment_task
    COMMIT
~~~

**Note on durability:** Spring Modulith provides an event publication registry mechanism and storage adapters. However, do not assume infinite retries, exactly-once delivery, or survival across restarts in every application. You must verify the specific dependencies, adapters, and resubmission/retry configuration.

### Testable Completion Condition

For the “create fulfillment task” stage, **reading the task after T2 commits** is a much more meaningful completion signal than calling `publishEvent` inside T1.

If the listener only calls an external API to enqueue a job, T2 committing does not necessarily prove the external job has finished. In that case, you must choose another terminal signal, such as a provider callback or receipt.

## 5. Sample Project: orders Publishes Event, fulfillment Creates Task

Illustrative structure:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java                 # Public API
│   ├── OrderPlaced.java                   # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       ├── web/OrderController.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java            # Public API
    ├── PreparationState.java              # Public enum
    └── internal/
        ├── OrderPreparationListener.java
        ├── FulfillmentQueryService.java
        ├── web/PreparationController.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

Under default module detection, `orders` and `fulfillment` are application modules. Types in the root package of each module form the default public API, while `internal` contains internal implementation details.

**Example contract:**

1. `OrderCommands.place(customerId)` creates an order in a transaction and returns the ID.
2. The producer publishes `OrderPlaced(orderId)`.
3. The consumer receives the event after commit and saves `FulfillmentTask`.
4. `FulfillmentQueries.statusFor(orderId)` returns `READY` when the task has been committed; if no task is seen yet, it returns `NOT_OBSERVED`.
5. `READY` here only means **delivery preparation task creation is finished**, not that shipping is complete.

`NOT_OBSERVED` is named intentionally: if no task is visible yet, we **do not yet know** whether it is pending, failed, lost, or the order ID does not exist. Production systems need richer states when required by the business.

## 6. Producer Java Code

### 6.1. Spring Boot Entry Point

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

`@EnableAsync` allows async methods to run on Spring's executor. Production requires defining pool size, rejection policy, and exception handling, especially under load.

### 6.2. Public API of orders

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

public interface OrderCommands {
    long place(String customerId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

public record OrderPlaced(long orderId) {}
~~~

Public event records should carry only the necessary data. Do not pass internal JPA entities or lazy-loaded objects directly to consumer modules.

### 6.3. Orders Persistence

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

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
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerId;

    protected OrderEntity() {}

    public OrderEntity(String customerId) {
        this.customerId = customerId;
    }

    public Long getId() {
        return id;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {}
~~~

### 6.4. Transaction and Event Publication

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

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
    public long place(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "customerId must not be blank");
        }

        var saved = orders.save(new OrderEntity(customerId));
        long id = saved.getId();

        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

The `place(...)` method is invoked through a Spring transaction proxy, so the service transaction commits per Spring semantics when the method finishes normally. However, **returning `orderId` does not mean the fulfillment task is ready**. The event is published inside the producer transaction, while the after-commit listener runs on its own execution schedule.

## 7. Consumer Java Code and the READY Completion Point

### 7.1. Public Query API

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

public interface FulfillmentQueries {
    PreparationState statusFor(long orderId);
}
~~~

### 7.2. Task Stored in the fulfillment Module

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTask.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "fulfillment_tasks")
public class FulfillmentTask {

    @Id
    private Long orderId;

    protected FulfillmentTask() {}

    public FulfillmentTask(long orderId) {
        this.orderId = orderId;
    }

    public Long getOrderId() {
        return orderId;
    }
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTaskRepository.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface FulfillmentTaskRepository
        extends JpaRepository<FulfillmentTask, Long> {}
~~~

The primary key `orderId` protects the invariant of not storing two tasks for the same ID. It is **not enough** to handle concurrent duplicate events without triggering a unique-constraint exception; section 15 analyzes this in more detail.

### 7.3. Consumer Listener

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

In this example, the work is defined as **creating the task**. Once the listener transaction commits successfully, a new read can observe the task. If there are multiple steps such as generating a shipping label or submitting to a carrier, inserting the task must not be treated as the completion point for those external steps.

### 7.4. Query Service Reading Persisted Data

**`src/main/java/com/example/shop/fulfillment/internal/FulfillmentQueryService.java`**

~~~java
package com.example.shop.fulfillment.internal;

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
    public PreparationState statusFor(long orderId) {
        return tasks.existsById(orderId)
                ? PreparationState.READY
                : PreparationState.NOT_OBSERVED;
    }
}
~~~

**Data ownership:** The `fulfillment` module exposes a public query interface, without exporting `FulfillmentTaskRepository` to other modules. This provides both a **testable observation point** and protection for Spring Modulith boundaries.

## 8. Defining a Meaningful Oracle

An *oracle* is the condition that determines whether a test passes or fails.

### Assertions Insufficient for Completion

~~~java
long orderId = orders.place("CUS-001");
assertThat(orderId).isPositive();
~~~

This only proves the command returned an ID.

~~~java
assertThat(events.ofType(OrderPlaced.class))
        .anySatisfy(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
~~~

This only proves the publisher emitted at least one event with the matching ID, not that the consumer processed it.

~~~java
verify(listener).on(any(OrderPlaced.class));
~~~

This only proves a mock/spy call happened; it does not prove the consumer transaction committed or that output can be read.

### Oracle Matching the Example Contract

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(fulfillment.statusFor(orderId))
                        .isEqualTo(PreparationState.READY));
~~~

This condition observes **consumer-owned state**, matches the exact `orderId` from the test run, and succeeds only when the task is visible via query.

**Warning:** If the query implementation always returns `READY` even when no task exists, the oracle can still pass. That is why you need independent repository/query service tests and a negative control that intentionally removes the listener to verify the test actually catches missing side effects.

### “At Least One” Differs from “Exactly One”

`PublishedEvents.ofType(...).anySatisfy(...)` passes if at least one event matches. If the business contract requires **each order to publish exactly one event**, add a cardinality assertion using the `PublishedEvents` API of your version. Do not interpret `anySatisfy` as exactly-once.

## 9. @ApplicationModuleTest: Proving Producer Publication

Testing the producer module first helps catch defects close to their source.

**`src/test/java/com/example/shop/orders/OrderPublishedEventTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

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
class OrderPublishedEventTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_order_placed_with_generated_id(
            PublishedEvents events) {

        long id = orders.place("CUS-PUBLISH");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void does_not_publish_invalid_request(
            PublishedEvents events) {

        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

**What is proven:** A producer use case actually publishes the right event type/payload; input validation can prevent publication.

**What is not proven:** That the producer transaction committed when the event was recorded, that the consumer listener ran, that the event was durably persisted, or that the side effect completed. Those checks require different contexts/infrastructure.

**Test data note:** Tests should use dedicated fixtures or appropriate isolation. The example above uses H2 and Hibernate schema generation for learning purposes only; production should use project-standard migrations.

## 10. Integration Test: Observing READY After Commit

To prove producer → event → consumer → database, you need a Spring context with **both modules**, a transaction manager, and a real listener. If HTTP is not part of the test goal, you do not need to start a web server.

**`src/test/java/com/example/shop/OrderFulfillmentCompletionTest.java`**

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
        "spring.datasource.url=jdbc:h2:mem:fulfillment-flow;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderFulfillmentCompletionTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void finishes_when_fulfillment_task_is_committed() {
        String customerId = "CUS-" + UUID.randomUUID();
        long orderId = orders.place(customerId);

        assertThat(orderId).isPositive();

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(fulfillment.statusFor(orderId))
                                .isEqualTo(PreparationState.READY));
    }
}
~~~

### Concrete Evidence Obtained

- **Real stimulus:** Calls `orders.place(...)` through the producer's Spring bean.
- **Real commit:** The test does not open a default rollback outer transaction; the service manages its own transaction.
- **Real consumer:** Fulfillment's `@ApplicationModuleListener` is loaded in the full application context.
- **Real outcome:** The public query API reads state from the consumer repository.
- **Correlation:** Asserts the specific task for the newly created `orderId`.
- **Bounded waiting:** If `READY` does not appear, the test fails within the wait budget.

### Why Not Annotate the Test Class with @Transactional?

When a test calls a Spring service directly under `@Transactional`, a service with default propagation can **join the test's transaction**. The test framework usually rolls back the test transaction afterward, so `AFTER_COMMIT` listeners may never fire.

In the example above, the test method does **not** have `@Transactional` so the service commits on its own. For HTTP E2E tests via an embedded server, the server request transaction and the HTTP client test transaction are separate boundaries; keep this distinction in mind when structuring tests.

### What Does a Timeout Report?

If `await().atMost(10s)` expires, all we can say is **“READY was not observed within 10 seconds”**. The cause could be an unregistered listener, an exhausted thread pool, event failure, database rollback, querying the wrong ID, or simply a slow CI environment. Do not automatically conclude the event was lost.

## 11. HTTP API: Accepted and Ready Must Be Separate

In client-facing applications, the server usually does not keep a request open until all consumers finish. You need to provide an **entry endpoint** and a **status endpoint**.

### 11.1. Order Creation Endpoint

**`src/main/java/com/example/shop/orders/internal/web/OrderController.java`**

~~~java
package com.example.shop.orders.internal.web;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.orders.OrderCommands;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderCommands orders;

    OrderController(OrderCommands orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<AcceptedOrder> place(
            @Valid @RequestBody PlaceOrderRequest request) {

        long id = orders.place(request.customerId());
        return ResponseEntity.accepted()
                .body(new AcceptedOrder(id));
    }

    public record PlaceOrderRequest(
            @NotBlank String customerId) {}

    public record AcceptedOrder(long orderId) {}
}
~~~

HTTP `202 Accepted` here means **the request has been accepted for processing**, while fulfillment steps can continue after the response. Another API might choose `201 Created` for the order resource and expose fulfillment separately. There is no single mandatory HTTP status code for all workflows.

### 11.2. Completion Observation Endpoint

**`src/main/java/com/example/shop/fulfillment/internal/web/PreparationController.java`**

~~~java
package com.example.shop.fulfillment.internal.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;

@RestController
@RequestMapping("/api/fulfillments")
class PreparationController {

    private final FulfillmentQueries queries;

    PreparationController(FulfillmentQueries queries) {
        this.queries = queries;
    }

    @GetMapping("/{orderId}/preparation")
    ResponseEntity<PreparationResponse> status(
            @PathVariable long orderId) {

        var state = queries.statusFor(orderId);
        var response = new PreparationResponse(orderId, state);

        if (state == PreparationState.READY) {
            return ResponseEntity.ok(response);
        }

        return ResponseEntity.accepted().body(response);
    }

    public record PreparationResponse(
            long orderId, PreparationState state) {}
}
~~~

This is an **illustrative polling contract**, not a recommendation that GET status resources must always return HTTP `202` while waiting. Production systems commonly return `200 OK` with a state such as `ACCEPTED/PROCESSING/READY/FAILED`, or follow another consistent REST design.

**Limitation to address in real deployments:** This minimal endpoint does not verify whether the order ID exists. Non-existent IDs will return `202` forever. Production systems need to distinguish `404 UNKNOWN` from `PENDING` and `FAILED` via workflow state with clear ownership, along with authorization checks where appropriate.

### 11.3. API E2E Test Waiting for READY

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
import org.springframework.test.context.TestPropertySource;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:fulfillment-http;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class FulfillmentHttpCompletionTest {

    @Autowired
    TestRestTemplate http;

    @Test
    void client_observes_ready_state() {
        var created = http.postForEntity(
                "/api/orders",
                Map.of("customerId", "CUS-" + UUID.randomUUID()),
                JsonNode.class);

        assertThat(created.getStatusCode())
                .isEqualTo(HttpStatus.ACCEPTED);
        assertThat(created.getBody()).isNotNull();

        long orderId = created.getBody()
                .path("orderId").asLong();

        assertThat(orderId).isPositive();

        await()
                .atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(150))
                .untilAsserted(() -> {
                    var state = http.getForEntity(
                            "/api/fulfillments/{id}/preparation",
                            JsonNode.class,
                            orderId);

                    assertThat(state.getStatusCode())
                            .isEqualTo(HttpStatus.OK);
                    assertThat(state.getBody()).isNotNull();
                    assertThat(state.getBody()
                            .path("orderId").asLong())
                            .isEqualTo(orderId);
                    assertThat(state.getBody()
                            .path("state").asText())
                            .isEqualTo("READY");
                });
    }
}
~~~

**Evidence:** The HTTP request goes through the controller, service, transaction, event, consumer persistence, and HTTP observation point, reaching `READY` for the exact ID.

**Not proven:** Browser/UI behavior, mocked external services, recovery across restarts, and all duplicate/retry scenarios. Additional tests are needed when those guarantees are required.

## 12. Timeout, Terminal Failure, and Unknown State

A completion check must distinguish three categories of outcomes:

| Situation | Meaning | How to handle |
| --- | --- | --- |
| **READY** | Final business condition observed | Succeed and verify output |
| **FAILED** | Server recorded terminal failure per policy | Stop and report a meaningful reason |
| **TIMEOUT/UNKNOWN** | Terminal state not seen within budget | Do not assume business FAILED; inspect logs/further queries or fail test |

**An Awaitility timeout is not a business state.** A request may finish right after the client times out; if the client resends a creation request without an idempotency key, duplicate data may be created.

### Extended State Model

For production systems, you can design:

~~~java
package com.example.shop.fulfillment;

public enum WorkflowState {
    ACCEPTED,
    PROCESSING,
    RETRY_WAIT,
    READY,
    FAILED
}
~~~

This is an **extended design**, not a drop-in replacement for `PreparationState` in the code above unless the implementation is updated as well. With explicit states, a client can:

- Keep waiting during `ACCEPTED`, `PROCESSING`, `RETRY_WAIT`.
- Conclude success upon seeing `READY` with the expected result.
- Stop and report failure when the server records `FAILED`.
- Return “unknown” when the deadline expires before the server reaches a terminal state.

If a test can observe the terminal `FAILED` state, fail fast instead of polling until timeout as if it were still pending.

### Choosing Reasonable Timeouts

`atMost(Duration.ofSeconds(10))` or 15 seconds in the examples are only **illustrative test wait budgets**. They are not production SLAs. Production SLAs require considering percentiles, load, resources, and proper measurement environments.

Pick a reasonable `pollInterval` to avoid hammering the database/API or polling too sparsely. **Never use a fixed `Thread.sleep(...)`** in place of an observable condition.

## 13. Rollback: Event Published, Producer Not Committed

A transaction can publish an event and then roll back. Testing this requires triggering a **real transaction and real rollback**.

Example using `TransactionTemplate` in an integration test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.support.TransactionTemplate;

@Autowired
TransactionTemplate transactions;

@Test
void can_rollback_order_creation() {
    Long id = transactions.execute(status -> {
        long created = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return created;
    });

    assertThat(id).isPositive();

    // Add a query API or separate database fixture
    // to confirm the orders row was actually not committed.
}
~~~

This is a **rollback-triggering snippet**, not a complete test of “no side effects”. To prove that rollback does not trigger the after-commit listener:

1. Verify producer data rolled back using an appropriate query.
2. Verify the listener is configured as after-commit, with no fallback execution outside transactions unless intended.
3. Observe outcomes via an appropriate synchronization/transaction mechanism or publication state.
4. Do not use a single immediate negative assertion to conclude a side effect will never occur.

~~~java
// Weak evidence: NOT_OBSERVED at a single point in time
// does not prove the consumer will do nothing later.
assertThat(fulfillment.statusFor(id))
        .isEqualTo(PreparationState.NOT_OBSERVED);
~~~

`PublishedEvents` can record an **event published** inside a transaction that later rolls back. That does not mean an after-commit listener processed the event.

## 14. Completion Signals from External Workflows

Not every async flow ends inside a JPA transaction. For example, `fulfillment` calls a carrier API to generate a shipping label.

~~~mermaid
sequenceDiagram
    participant L as Fulfillment listener
    participant EXT as Shipping provider
    participant DB as Workflow DB

    L->>EXT: POST create-label
    EXT-->>L: 202 Accepted + jobId
    L->>DB: Save jobId / PROCESSING
    Note over L,DB: Listener returning does not mean label is created
    EXT-->>L: Callback label-ready
    L->>DB: Save receipt + READY
    Note over DB: Now the "label ready" completion criterion is met
~~~

If the listener succeeds after **enqueuing** the external job, the publication registry may consider the listener done. However, the business `READY` state for the **label** is not yet reached; you must wait for a callback, provider status polling, or an appropriate receipt.

### Questions for Choosing the Final Signal

- Does the external API return “received” or “completed”?
- Is the callback authenticated, tamper-resistant, and deduplicated?
- Does the receipt carry an ID linking it back to the original workflow?
- Are terminal failures distinguished from retries?
- If the callback arrives before or after another event, how is state handled?
- When the application restarts, can external state and publications be recovered?

**Do not equate listener callback completion with business completion**, unless the contract guarantees all required steps finished within that callback.

## 15. Duplicate Delivery and Idempotency

An event can be reprocessed due to retries, replays, or duplicate delivery. A strong completion criterion should be paired with side-effect invariants.

~~~text
OrderPlaced(42) attempt 1 -> task(42)
OrderPlaced(42) attempt 2 -> ?
~~~

Desired invariant: **each `orderId` has at most one valid task**, and handling duplicate events according to policy does not cause uncontrolled repeated failures.

### Race Condition

~~~text
Listener A: existsById(42) -> false
Listener B: existsById(42) -> false
Listener A: INSERT(42) -> commit
Listener B: INSERT(42) -> unique-constraint violation
~~~

The primary key protects row count, but a listener can still fail and cause the publication to retry indefinitely. The `existsById` then `save` pattern only illustrates the happy path and is **not a complete production idempotency implementation**.

Options depending on database and contract include upsert, handling duplicate keys with appropriate transaction boundaries, event ID/version tracking, deduplication tables, and enforcing idempotency at the external provider.

| Risk | Required test | Evidence |
| --- | --- | --- |
| Sequential duplicate events | Consumer integration | Single task; handler accepts valid replay |
| Concurrent duplicate events | Concurrency + DB transaction | No duplicates; no infinite retry errors |
| Transient consumer failure | Failure injection + retry | Eventually READY per policy |
| Stale event arrives after newer one | Ordering/version test | New state is not overwritten by old state |
| Client retries POST | API idempotency test | Same idempotency key does not create two orders |

**“A READY task exists” does not prove task creation ran only once.** Completion tests and reliability tests verify different assertions.

## 16. Event Publication Registry and Completion Durability

Spring Modulith provides mechanisms to manage event publications. When configured with an appropriate persistent adapter, the registry can track incomplete publications and processing state according to the version and configuration semantics.

Separate these milestones:

- **Producer published:** Event was published from the producer module.
- **Registry publication completed:** Registry confirms the handler/processing path completed per registry contract.
- **Business READY:** Final business outcome appeared per contract.
- **External DONE:** External provider issued the final receipt if required by the stage.

If the handler only enqueues work to an external system, registry completion **does not automatically prove the external job finished**.

### Testing Recovery When Truly Needed

1. Configure the persistent registry adapter matching your target system.
2. Trigger a controllable consumer failure.
3. Commit the producer and confirm the publication is incomplete per adapter API/semantics.
4. Restart or resubmit using the supported mechanism.
5. Verify the consumer side effect eventually reaches `READY` without duplicates.
6. Verify the publication completes in the registry according to the retention policy.

Avoid hard-coding table names, resubmission APIs, or assuming infinite retries across all versions. If durable delivery is not a requirement, in-JVM tests may suffice for basic integration flows; if **surviving restarts** is a business promise, you must test actual storage and restarts.

## 17. Correlation IDs and Avoiding False Positives

A test that only checks “is any task READY” can accidentally read a task left over from an earlier test.

**Rules:**

- Generate unique customer/request IDs for each run.
- Capture the exact `orderId` returned by the producer.
- Query the consumer using that exact `orderId`.
- For multi-system workflows, propagate `workflowId`/`correlationId` across events, logs, traces, and statuses.
- Do not assume the first order always has ID 1.
- Isolate databases/test fixtures when running in parallel.
- Distinguish **correlation ID** (for tracing) from **idempotency key** (for preventing duplicate requests).

Example of application-instrumented logs:

~~~text
workflowId=...
orderId=...
producerCommitted=true
eventType=OrderPlaced
consumer=OrderPreparationListener
attempt=...
lastObservedState=NOT_OBSERVED
elapsedWait=...
lastFailure=...
~~~

These fields are **not automatically logged by Spring Modulith with these exact names**; developers must add logging/tracing and pull data from the relevant infrastructure.

When Awaitility times out, logs should at minimum help answer: did the producer commit, did the listener run, what exception occurred, does the task row exist, which ID was queried, and are there pending publications in the registry?

## 18. Choosing the Right Test Type for the Milestone to Prove

| Evidence needed | Preferred test type | Reason |
| --- | --- | --- |
| Producer logic/validation | Unit test | No Spring context needed |
| MVC returns `202` and expected JSON | `@WebMvcTest` | HTTP adapter contract |
| Producer publishes `OrderPlaced` | `@ApplicationModuleTest` + `PublishedEvents` | Verify public event contract |
| Orders JPA mapping/commit | JPA/module integration | Real data and transactions |
| Consumer creates task after commit | Cross-module integration + Awaitility | Observe consumer side effect |
| Native SQL/locking/constraints | Testcontainers with production-like DB | Preserve DB semantics |
| HTTP client observes READY | `@SpringBootTest(RANDOM_PORT)` | Exercises real entry point |
| Events survive restart | Registry/recovery integration | Requires persistent adapter and restart |
| External label ready | External contract/callback integration | Requires final receipt from provider |
| Modules do not import other internals | `ApplicationModules.verify()` | Checks dependency graph |

A Spring Modulith app can process events correctly while still having illegal imports from `internal`. Likewise, a passing architecture verification does not guarantee the consumer committed. Both forms of evidence must be collected independently.

### Architecture Verification Test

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

The `fulfillment` module can import the public type `orders.OrderPlaced`, but must not import `orders.internal.persistence.OrderEntity` under default module boundaries. `verify()` detects illegal relationships and dependency cycles per applied rules; it does **not** verify that event listeners finish running.

## 19. Production-Like Databases and Testcontainers

Earlier tests used H2 to focus on the completion signal. If production uses PostgreSQL/MySQL with specific isolation levels, locking, unique constraints, or custom SQL, H2 is not sufficiently representative.

Testcontainers skeleton with PostgreSQL:

~~~java
package com.example.shop;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class FulfillmentPostgresIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject OrderCommands and FulfillmentQueries;
    // use the same READY oracle from section 10.
}
~~~

This is a **configuration skeleton**, not a complete test method. The project needs Spring Boot Testcontainers, Testcontainers Jupiter/PostgreSQL, the JDBC driver, and a container runtime. `@ServiceConnection` is available in Spring Boot 3.1+; use a compatible version.

With Flyway/Liquibase in production, key integration tests should run real migrations. When testing restart/recovery, storage must live long enough for the entire test cycle; do not shut down the container before the restarted context reads pending state.

### Illustrative Dependencies in Gradle Kotlin DSL

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.modulith:spring-modulith-starter-core")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testRuntimeOnly("com.h2database:h2")

    // If the current starter-test version does not include Awaitility:
    // testImplementation("org.awaitility:awaitility")

    // Add when using PostgreSQL Testcontainers:
    // testImplementation("org.springframework.boot:spring-boot-testcontainers")
    // testImplementation("org.testcontainers:junit-jupiter")
    // testImplementation("org.testcontainers:postgresql")
    // runtimeOnly("org.postgresql:postgresql")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is an illustrative dependency snippet, not a complete build script, and it **does not automatically enable a durable publication registry**.

## 20. Troubleshooting Missing Completion

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Event test passes, integration test times out | Consumer not loaded or not registered | Listener bean/context and annotations |
| Listener invoked, READY never appears | Exception/JPA rollback or wrong query ID | Transaction logs, repository, correlation |
| Test fails flakily on immediate read | Async work not finished yet | Await condition with timeout |
| `@Transactional` test does not invoke listener | Test transaction rolls back; no AFTER_COMMIT | Let service transaction commit normally |
| READY observed before external label exists | READY set too early | Redesign business completion point |
| API returns 202 forever for unknown ID | Status model lacks UNKNOWN distinction | Separate 404/unknown from pending |
| Timeout reported as FAILED | Mixing test deadline with business state | Keep state unknown, inspect server |
| Retry causes continuous unique errors on task | Handler not safely idempotent | Upsert/duplicate handling and concurrency tests |
| Registry completed but business not done | Handler only enqueues external work | Track external receipt/terminal state |
| Production PostgreSQL behaves unlike H2 | Different dialect/isolation/migrations | Test with production-like DB |
| E2E passes but `verify()` fails | Import crosses module boundary | Fix API/dependency, keep architecture gate |

When a test fails, do not just increase the timeout. Identify **which milestone in the flow** failed by checking producer commit, event, listener, consumer transaction, and the observation API in order.

## 21. CI Quality Gates for Completion Semantics

~~~mermaid
flowchart LR
    PR["Pull request"] --> U["Unit + adapter tests"]
    U --> A["ApplicationModules.verify()"]
    A --> P["Publisher module tests"]
    P --> I["Consumer after-commit tests"]
    I --> R["Retry / idempotency / registry"]
    R --> E["Critical HTTP E2E"]
    E --> G{"Required gates green?"}
    G -- "Yes" --> OK["Allow merge/release"]
    G -- "No" --> FIX["Investigate and fix"]
~~~

| Gate | Evidence | When it matters |
| --- | --- | --- |
| Unit/slice | Validation and mapping | Every PR |
| Architectural test | Valid dependencies/packages | Every PR, mandatory |
| Module + `PublishedEvents` | Producer emits expected events | Every workflow-related PR |
| Consumer integration | Observable side effects after commit | Critical asynchronous flows |
| Testcontainers integration | DB constraints/transactions behave accurately | When database risk is high |
| Reliability/recovery | Duplicates, retries, registry, and restarts | Per reliability guarantees |
| HTTP E2E | Client observes terminal READY via API | Critical public journeys |

In addition to pass/fail, consider tracking: latency from producer commit to READY, rate of workflows exceeding deadlines, pending publications, retry attempts, duplicate deliveries, and CI timeouts/flakiness. Thresholds must be grounded in project baselines and SLAs, not the 10–15 second example budgets.

If tests are split across multiple CI jobs, ensure required jobs actually run before merge/release. Do not skip consumer integration tests just because publisher tests are faster.

## 22. Practice Exercises

### Exercise A — Define Three Distinct Completion Points

For the `OrderPlaced → fulfillment → email → analytics` workflow, define:

1. **Order created:** Order is committed and has an ID.
2. **Fulfillment prepared:** `READY` task is committed.
3. **Email delivered:** Final receipt exists per provider contract (if supported).

For each criterion, state the correlation ID, observation source, deadline, and what remains unproven.

### Exercise B — Catch Premature READY Reporting

Extract a preparation port simulating a time-consuming step. Use a fake that can block execution to verify: before the required step completes, the state must not be READY; after that step succeeds and the transaction commits, it becomes READY.

**Pass condition:** The test fails if the application marks READY as soon as the listener starts.

### Exercise C — Producer Tests vs. Consumer Tests

Write a `PublishedEvents` test, then temporarily remove `@ApplicationModuleListener` from the consumer in a practice branch. The producer test can still pass; the integration test waiting for READY must time out. Restore the listener and re-run.

### Exercise D — Rollback After Publish

Using `TransactionTemplate`, call `orders.place(...)` and roll back. Verify the order row does not commit and design a test showing the after-commit listener does not create unintended side effects. Explain why an immediate `NOT_OBSERVED` assertion is not enough.

### Exercise E — Distinguish Timeout from Terminal Failure

Extend the state model with `ACCEPTED`, `PROCESSING`, `RETRY_WAIT`, `READY`, `FAILED`. Design polling: keep waiting on in-progress states, succeed on READY, fail fast on FAILED, and stop as unknown when the deadline expires. Handle non-existent IDs explicitly.

### Exercise F — Duplicates and Retries

Replay `OrderPlaced` with the same `orderId` twice sequentially, then concurrently. Verify the task is not duplicated and the handler does not cause infinite retries due to unique constraint violations. Propose a database-level idempotency strategy.

### Exercise G — Production-Like DB Verification

Switch from H2 to PostgreSQL Testcontainers and run production migrations if using Flyway/Liquibase. Observe transactions and unique constraints under competing consumer events.

### Exercise H — Protect Module Dependencies

Run `ApplicationModules.of(ShopApplication.class).verify()`. Try adding an import from `fulfillment` to `orders.internal.persistence.OrderEntity`, verify the architecture test fails, and fix it to depend only on the public event.

### Self-Check Questions

1. Why does `202 Accepted` not prove fulfillment is READY?
2. Does `PublishedEvents` prove the consumer transaction has committed?
3. When does a listener returning still not mean an external workflow is complete?
4. How do a test timeout and a business `FAILED` state differ?
5. Why is “no task yet” insufficient to conclude an order is pending?
6. Does a unique constraint automatically make a handler idempotent in every scenario?
7. When is it necessary to test the publication registry and restarts?
8. Why is `ApplicationModules.verify()` still necessary even when integration/E2E tests pass?

## 23. Completion Point Checklist

- [ ] Clearly defined the business stage considered complete.
- [ ] `orderId`/`workflowId` present to correlate each request with its outcome.
- [ ] Distinguished accepted, published, committed, invoked, and terminal outcomes.
- [ ] Oracle observes post-commit state, not just callback invocation.
- [ ] External side effects distinguish enqueue/ack from terminal receipt.
- [ ] UNKNOWN/PENDING/FAILED are not conflated when the business needs them distinct.
- [ ] Timeout is treated as an observation deadline, not converted into business FAILED.
- [ ] Async tests use wait conditions with timeouts; no fixed `Thread.sleep`.
- [ ] Test transactions do not accidentally roll back before after-commit listeners run.
- [ ] Test data is isolated and assertions use the exact ID from the current run.
- [ ] Duplicates/retries/idempotency are designed according to business risk.
- [ ] Durable publication and restarts are tested if promised.
- [ ] `ApplicationModules.verify()` guards inter-module dependencies.
- [ ] CI runs mandatory tests with logs/traces supporting diagnostics.
- [ ] Negative controls exist to catch premature READY or missing listeners.

## 24. Key Takeaways

**Defining the completion point of an asynchronous flow** means choosing an **observable business truth**, never mistaking request acceptance, event publication, or listener invocation for business completion. In Spring Modulith, `@ApplicationModuleTest` and `PublishedEvents` verify the producer's event publication contract; integration tests with `@ApplicationModuleListener`, the database, and Awaitility verify the consumer's post-commit side effects.

When a workflow relies on brokers, a publication registry, or external services, you must clarify durable delivery, retries, terminal states, and final receipts according to the actual contract. Combine completion testing with `ApplicationModules.verify()` and CI quality gates to simultaneously protect **asynchronous communication** and **application module architectural boundaries**.
