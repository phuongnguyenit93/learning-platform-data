# Events Emitted After an HTTP Request

## Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship between an **HTTP request**, **application service**, **Spring application event**, and transaction.
2. Distinguish **having called `publishEvent(...)`**, **having committed the transaction**, **having run the listener**, and **having completed external module side effects**.
3. Design a `POST /orders` endpoint where the `OrderPlaced` event is published inside the application service, without depending directly on the consuming module's implementation.
4. Use `@ApplicationModuleTest` + `@AutoConfigureMockMvc` and the JUnit `PublishedEvents` parameter to verify **event type, count, and payload** after a request.
5. Verify a successful request, invalid input data, and a transaction rollback **after** `publishEvent(...)` was called.
6. Use `@TransactionalEventListener(phase = AFTER_COMMIT)` to verify listeners execute only after transaction commit.
7. Understand how to test subscribers in other modules using `Scenario`, as well as differences among `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
8. Know when you need **Event Publication Registry**, idempotency, retries, Testcontainers, and event integration tests rather than checking HTTP status alone.
9. Put event emission tests, module boundaries, database checks, and HTTP contracts into CI quality gates.

This lesson belongs to the **Web module testing** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The track aims at verifying Spring Modulith architectural boundaries using `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, events, databases, and integration. Here, the focus is **proving an HTTP request triggered the right business event with clear transaction semantics and module scope**, rather than only checking responses.

> **Illustrative versions:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, JUnit 5, Spring MVC, and Spring Data JPA. The `PublishedEvents` and `Scenario` APIs match Spring Modulith 1.4 documentation. Spring Boot 4 changes some test starters/imports; use dependencies matching your actual version set.

## 1. "Events Emitted After an HTTP Request" Does Not Necessarily Mean Published After the Response

Suppose a client sends:

```http
POST /orders
Content-Type: application/json

{"sku":"BK-42"}
```

The system creates an order, persists it to the database, and emits `OrderPlaced`. A common diagram looks like:

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant Web as OrderController
    participant Service as OrderApplication
    participant DB as Orders database
    participant Events as ApplicationEventPublisher
    participant Listener as AFTER_COMMIT listener
    Client->>Web: POST /orders
    Web->>Service: place("BK-42")
    Note over Service: Begin transaction
    Service->>DB: saveAndFlush(order)
    Service->>Events: publishEvent(OrderPlaced)
    Note over Service,Events: Event is published while transaction is still open
    Service-->>Web: OrderReceipt
    Note over Service,DB: Commit transaction
    Events-->>Listener: Triggered after commit
    Web-->>Client: 201 Created
```

The diagram depicts a **synchronous listener bound to `AFTER_COMMIT`**. If the listener is annotated with `@Async` or `@ApplicationModuleListener`, listener execution may continue **after the HTTP response has already been sent**. Do not treat line order in a sequence diagram as a strict timing guarantee across all implementations.

Four milestones must not be conflated:

| Milestone | What Is Proven | What Is **Not Yet** Guaranteed |
| --- | --- | --- |
| Service calls `events.publishEvent(event)` | Event entered Spring's application event mechanism | That the transaction will commit |
| `PublishedEvents` observes the event | Test recorded an event emission by type/payload | That an `AFTER_COMMIT` listener ran |
| Transaction commits successfully | DB changes in the transaction committed | That asynchronous listeners finished processing |
| Listener finishes successfully | One post-event reaction completed | That external brokers/systems succeeded without separate confirmation |

**Key point:** `ApplicationEventPublisher.publishEvent(...)` is usually invoked **inside the use case's transaction**, not necessarily after the request finishes. What is deferred until **after commit** is the **phase-bound listener**, not the publish call itself.

## 2. Why Use Events Between Application Modules?

Suppose the system has:

- `orders`: manages order creation.
- `notifications`: sends notifications after an order is created.

Direct dependency design:

```text
OrderService -> NotificationService.sendEmail(...)
```

If `OrderService` had to inject `notifications.internal.EmailSender`, that would also be a **Spring Modulith boundary violation** because one module references another module's internal implementation. Even if injecting a public API, it still couples `orders` directly to email-sending work.

Event-driven design:

```mermaid
flowchart LR
    H["HTTP POST /orders"] --> O["module orders"]
    O --> P["ApplicationEventPublisher"]
    P --> E["OrderPlaced<br/>public event type"]
    E --> N["module notifications<br/>listener"]
    E --> A["module analytics<br/>listener"]
```

In this model:

1. The `orders` module publishes the `OrderPlaced` business event in its module API.
2. `orders` does not need to know the class names for sending emails or analytics.
3. The `notifications` module can reference `orders`'s **public event type**.
4. Listeners decide how to react, handle transactions, retry, and tolerate failures.

**This does not mean every event is asynchronous.** A plain `@EventListener` may run **synchronously upon publish**, inside the publisher's transaction. For secondary side effects like email, prefer `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`.

## 3. Exercise Structure

We choose `com.acme.bookstore`. The primary HTTP test bootstraps only **the `orders` module**, while the consuming `notifications` module is tested separately in an extension section.

```text
src/main/java/com/acme/bookstore/
├── BookstoreApplication.java
├── orders/
│   ├── OrderApplication.java              <- public application API
│   ├── OrderReceipt.java
│   ├── OrderPlaced.java                   <- public event contract
│   ├── OrderRejectedException.java
│   ├── internal/
│   │   ├── PurchaseOrder.java
│   │   ├── PurchaseOrderRepository.java
│   │   └── DefaultOrderApplication.java
│   └── web/
│       ├── OrderController.java
│       └── OrderErrorAdvice.java
└── notifications/
    ├── NotificationQueued.java           <- notifications event
    └── internal/
        ├── NotificationEventHandler.java
        └── NotificationAsyncConfiguration.java

src/test/java/com/acme/bookstore/
├── ModuleArchitectureTests.java
├── orders/
│   └── OrdersHttpEventTests.java
└── notifications/
    └── NotificationsEventTests.java
```

Under default module detection, `orders` and `notifications` are **two sibling modules**. Packages `orders.web`, `orders.internal`, and `notifications.internal` are internal packages of their owning modules.

Primary HTTP test target:

```text
MockMvc POST /orders
    -> OrderController                 (real)
       -> DefaultOrderApplication      (real, @Transactional)
          -> PurchaseOrderRepository   (real, test H2)
          -> ApplicationEventPublisher (real)
             -> PublishedEvents        (JUnit recorder)
             -> AfterCommitProbe       (test-only listener)

notifications.internal.NotificationEventHandler
    -> NOT bootstrapped in standalone orders tests
```

This lets us verify the **producer's event-publishing behavior** without depending on subscriber speed or an email gateway.

## 4. Dependencies for Spring MVC, JPA, and Module Event Tests

Gradle Groovy DSL example with a compatible Spring Boot/Spring Modulith BOM declared in the project:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testRuntimeOnly 'com.h2database:h2'
}
```

`spring-modulith-starter-test` supplies test support such as `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`. H2 serves only as the test database; production data requires a proper DBMS and migrations.

**You do not need Event Publication Registry to prove an `ApplicationEventPublisher` published an event in tests.** The Registry is a **separate feature** that tracks and recovers delivery for transactional listeners; we will discuss it in section 20.

Spring Boot application in the root package:

```java
// src/main/java/com/acme/bookstore/BookstoreApplication.java
package com.acme.bookstore;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BookstoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(BookstoreApplication.class, args);
    }
}
```

## 5. Designing a Public Event Contract

Place the event type directly in **the `orders` module's base package**:

```java
// src/main/java/com/acme/bookstore/orders/OrderPlaced.java
package com.acme.bookstore.orders;

public record OrderPlaced(Long orderId, String sku) {
}
```

Rationale:

- `OrderPlaced` describes a **business fact that occurred**.
- `orderId` is the order identifier so subscribers can look up or correlate records.
- `sku` is the minimal payload needed by the sample subscriber.
- Immutable record, easy to assert with `equals` and easy to serialize when needed.
- Contains no `PurchaseOrder` JPA entity, `EntityManager`, repository, or `orders.internal` implementation.

By default in Spring Modulith, `public` types in the base package form the module's API. Thus `notifications` can reference `orders.OrderPlaced` without accessing `orders`'s internals.

### Do Not Put Full JPA Aggregates Inside Events

Avoid:

```java
// DESIGN ILLUSTRATION TO AVOID FOR CROSS-MODULE EVENTS
// public record OrderPlaced(PurchaseOrder entity) {}
```

Events carrying entities can leak implementation/persistence context details, lazy-loading state, or sensitive data to other modules; after commit, the entity may also become detached.

When events feed external integration, also consider **event ID**, **version**, **occurredAt**, **correlation ID**, and schema compatibility policies. This lesson keeps the payload lean to focus on testing event emission.

## 6. The `orders` Application API

```java
// src/main/java/com/acme/bookstore/orders/OrderReceipt.java
package com.acme.bookstore.orders;

public record OrderReceipt(Long id, String sku, String state) {
}
```

```java
// src/main/java/com/acme/bookstore/orders/OrderApplication.java
package com.acme.bookstore.orders;

public interface OrderApplication {
    OrderReceipt place(String sku);
}
```

```java
// src/main/java/com/acme/bookstore/orders/OrderRejectedException.java
package com.acme.bookstore.orders;

public class OrderRejectedException extends RuntimeException {

    public OrderRejectedException(String message) {
        super(message);
    }
}
```

The controller uses only `OrderApplication`; it **never calls `ApplicationEventPublisher` directly**. This is an intentional architectural choice: creating the order **and publishing `OrderPlaced`** belong to the same use case, regardless of whether the use case is triggered from HTTP, a batch job, or a command handler.

## 7. Internal Entity and Repository

```java
// src/main/java/com/acme/bookstore/orders/internal/PurchaseOrder.java
package com.acme.bookstore.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String sku;

    protected PurchaseOrder() {
    }

    PurchaseOrder(String sku) {
        this.sku = sku;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
```

```java
// src/main/java/com/acme/bookstore/orders/internal/PurchaseOrderRepository.java
package com.acme.bookstore.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;

interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

Entity and repository live in `orders.internal`; neither the controller nor the `notifications` module **needs to know** about these classes. Data is genuinely saved in H2 during `orders` tests, letting us observe commits/rollbacks independently of whether events were published.

## 8. Application Service: DB Write and Event Publish Inside a Transaction

```java
// src/main/java/com/acme/bookstore/orders/internal/DefaultOrderApplication.java
package com.acme.bookstore.orders.internal;

import com.acme.bookstore.orders.OrderApplication;
import com.acme.bookstore.orders.OrderPlaced;
import com.acme.bookstore.orders.OrderReceipt;
import com.acme.bookstore.orders.OrderRejectedException;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final PurchaseOrderRepository orders;
    private final ApplicationEventPublisher events;

    DefaultOrderApplication(
            PurchaseOrderRepository orders,
            ApplicationEventPublisher events) {

        this.orders = orders;
        this.events = events;
    }

    @Override
    @Transactional
    public OrderReceipt place(String sku) {
        PurchaseOrder saved = orders.saveAndFlush(
                new PurchaseOrder(sku));

        // Publish event while the use case transaction is still open.
        events.publishEvent(
                new OrderPlaced(saved.getId(), saved.getSku()));

        // INTENTIONAL failure branch to test rollback after publish.
        if ("FAIL-42".equals(sku)) {
            throw new OrderRejectedException("DEMO_REJECTED");
        }

        return new OrderReceipt(
                saved.getId(), saved.getSku(), "PLACED");
    }
}
```

**What to understand accurately:**

1. `place(...)` is called through a Spring-managed bean/proxy; `@Transactional` creates a transaction for the use case when no suitable transaction exists.
2. `saveAndFlush(...)` sends SQL to the database inside the transaction; **flush does not mean commit**.
3. `events.publishEvent(...)` is called **before the proxy commits**.
4. Only when the method returns normally does the transaction interceptor commit.
5. When `OrderRejectedException` exits the method, the transaction **rolls back by default** since it is an unchecked exception.

**The `FAIL-42` branch is educational fault injection**, not a business rule to ship to production. Its purpose is creating a scenario where **an event was published yet the transaction rolled back**, highlighting the difference between the `PublishedEvents` recorder and an `AFTER_COMMIT` listener.

In real systems, validate business invariants before publishing whenever possible, while still designing listeners to tolerate transaction failures.

### Why Not Publish Events in the Controller?

A controller doing the following causes problems:

```java
// ANTI-PATTERN ILLUSTRATION, do not use in production:
var receipt = application.place(request.sku());
events.publishEvent(new OrderPlaced(receipt.id(), receipt.sku()));
return ResponseEntity.ok(receipt);
```

The publish call sits **after the service already returned**, likely **outside the transaction**. Consequently, `@TransactionalEventListener` with `fallbackExecution = false` may **not run**, and the event is no longer tied directly to the order-writing transaction.

Keeping event publication inside the use case ensures any entry point calling `OrderApplication.place(...)` follows the same business rule.

## 9. HTTP Controller and Responses

```java
// src/main/java/com/acme/bookstore/orders/web/OrderController.java
package com.acme.bookstore.orders.web;

import com.acme.bookstore.orders.OrderApplication;
import com.acme.bookstore.orders.OrderReceipt;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderApplication orders;

    public OrderController(OrderApplication orders) {
        this.orders = orders;
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<OrderReceipt> create(
            @Valid @RequestBody NewOrder request) {

        OrderReceipt receipt = orders.place(request.sku());

        return ResponseEntity
                .created(URI.create("/orders/" + receipt.id()))
                .body(receipt);
    }

    public record NewOrder(@NotBlank String sku) {
    }
}
```

Expected responses:

| Request | Logic | HTTP Response | Event |
| --- | --- | --- | --- |
| `{"sku":"BK-42"}` | Order created successfully | `201 Created` | `OrderPlaced` published, transaction commits |
| `{"sku":""}` | Bean Validation rejects | `400 Bad Request` | `publishEvent` never called |
| `{"sku":"FAIL-42"}` | Fault injection throws **after publish** | `409 Conflict` | Publish occurred, transaction rolls back |
| Malformed JSON | Jackson cannot bind DTO | `400 Bad Request` | `publishEvent` never called |

The controller does not inject `ApplicationEventPublisher` and knows nothing about `notifications`. Preserve this boundary during refactoring.

### Mapping the Demo Error to HTTP 409

```java
// src/main/java/com/acme/bookstore/orders/web/OrderErrorAdvice.java
package com.acme.bookstore.orders.web;

import com.acme.bookstore.orders.OrderRejectedException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorAdvice {

    @ExceptionHandler(OrderRejectedException.class)
    public ProblemDetail rejected(OrderRejectedException ex) {
        ProblemDetail detail =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        detail.setTitle("Order rejected");
        detail.setProperty("code", "DEMO_REJECTED");
        return detail;
    }
}
```

The advice handles the error only after the exception has already exited the transactional service/proxy. Ultimately returning HTTP 409 **does not turn a rolled-back transaction into a commit**.

## 10. Two Ways to Verify Events: Recorder and Listener

Before writing tests, clarify **what level of proof** you want:

| Mechanism | What It Observes | What It Does Not Prove Alone |
| --- | --- | --- |
| `PublishedEvents` | Events published during the test | Transaction commit, successful listener handling |
| `AssertablePublishedEvents` | Same as above, with fluent AssertJ assertions | Subscriber side effects |
| `@TransactionalEventListener(AFTER_COMMIT)` | Listener triggered upon transaction commit | External broker received the message |
| `Scenario` | Event or state change awaited after a stimulus | All downstream systems are consistent |
| Event Publication Registry | Per-transactional-listener delivery record, when persistence is configured | Exactly-once external side effects |

**This is the heart of the lesson:** A test asserting only `events.ofType(OrderPlaced.class).hasSize(1)` tests **producer event emission**, without proving consumers received it after commit.

We will combine three checks:

1. `PublishedEvents` to capture **publish time**.
2. A test-only `AFTER_COMMIT` listener to observe **transaction commit time**.
3. JDBC reading the real table to cross-check **persisted state**.

## 11. Creating a Test-Only Listener to Observe `AFTER_COMMIT`

We need a probe existing solely in tests, sending no emails and altering no production behavior:

```java
// Declarations below are nested members of OrdersHttpEventTests.
@TestConfiguration(proxyBeanMethods = false)
static class AfterCommitProbeConfig {

    @Bean
    AfterCommitProbe afterCommitProbe() {
        return new AfterCommitProbe();
    }
}

static class AfterCommitProbe {

    private final java.util.List<OrderPlaced> seen =
            new java.util.concurrent.CopyOnWriteArrayList<>();

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        seen.add(event);
    }

    java.util.List<OrderPlaced> received() {
        return java.util.List.copyOf(seen);
    }

    void clear() {
        seen.clear();
    }
}
```

Related imports:

```java
import com.acme.bookstore.orders.OrderPlaced;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
```

The probe has one job: record events **when an `AFTER_COMMIT` listener actually runs**. It opens no new transaction and performs no non-database I/O; recording into a list exists strictly for assertions.

Because this listener is **synchronous** (no `@Async`), when the transaction commits, the callback runs as part of transaction completion before the synchronous web flow ends. Thus the test can inspect `received()` right after `MockMvc.perform(...)`.

With real asynchronous listeners, **do not immediately call `assertThat(...).contains(...)` without bounded waiting**; use `Scenario` or conditional waiting utilities to avoid flaky tests.

## 12. Configuring `@ApplicationModuleTest` and `MockMvc`

Place the test class **under the `orders` package** so Modulith recognizes the target module.

```java
// src/test/java/com/acme/bookstore/orders/OrdersHttpEventTests.java
package com.acme.bookstore.orders;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@ApplicationModuleTest
@AutoConfigureMockMvc
@TestPropertySource(properties =
        "spring.jpa.hibernate.ddl-auto=create-drop")
@Import(OrdersHttpEventTests.AfterCommitProbeConfig.class)
class OrdersHttpEventTests {

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    ObjectMapper mapper;

    @Autowired
    AfterCommitProbe probe;

    @BeforeEach
    void resetState() {
        jdbc.update("DELETE FROM purchase_orders");
        probe.clear();
    }

    // Place @Test methods from sections 13-15 here.

    @TestConfiguration(proxyBeanMethods = false)
    static class AfterCommitProbeConfig {

        @Bean
        AfterCommitProbe afterCommitProbe() {
            return new AfterCommitProbe();
        }
    }

    static class AfterCommitProbe {

        private final java.util.List<OrderPlaced> seen =
                new java.util.concurrent.CopyOnWriteArrayList<>();

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_COMMIT)
        public void on(OrderPlaced event) {
            seen.add(event);
        }

        java.util.List<OrderPlaced> received() {
            return java.util.List.copyOf(seen);
        }

        void clear() {
            seen.clear();
        }
    }
}
```

**Notes to prevent false test conclusions:**

- `@ApplicationModuleTest` defaults to **`STANDALONE`**, bootstrapping only `orders` and required infrastructure.
- `@AutoConfigureMockMvc` creates `MockMvc` for the Spring MVC web context.
- `@Import` adds the **test-only listener probe**; it does not pull the `notifications` module into the context.
- Entity, JPA repository, and `ApplicationEventPublisher` all **run for real in `orders` tests**.
- **Do not put `@Transactional` on the test class**: if Spring TestContext opens a transaction wrapping the entire test, the service may join the test transaction; the use case's commit and `AFTER_COMMIT` callbacks are then deferred until test end or skipped when the framework rolls back.
- `@BeforeEach` resets rows in a **dedicated test database**; do not run tests sharing tables/schemas in parallel.

`PublishedEvents` **does not need an `@Autowired` field**. Spring Modulith's test extension injects it as a **JUnit test method parameter**.

## 13. HTTP 201 Must Publish the Right Event with the Right Payload

Static imports for the test methods:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.springframework.http.MediaType;
```

Add the following method **to `OrdersHttpEventTests`**:

```java
@Test
void acceptedHttpRequestPublishesOrderPlaced(
        PublishedEvents events) throws Exception {

    var response = mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.sku").value("BK-42"))
            .andExpect(jsonPath("$.state").value("PLACED"))
            .andReturn();

    Long orderId = mapper.readTree(
            response.getResponse().getContentAsString())
            .path("id").asLong();

    // 1. Real event was published with the exact ID from the HTTP response.
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);

    // 2. Synchronous AFTER_COMMIT listener received the exact payload.
    assertThat(probe.received())
            .containsExactly(new OrderPlaced(orderId, "BK-42"));

    // 3. Data actually exists in the database after the request.
    Integer persisted = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders WHERE id = ?",
            Integer.class,
            orderId);

    assertThat(persisted).isEqualTo(1);
}
```

This test guards **three distinct truths**:

1. **Producer contract:** `OrderPlaced` was emitted exactly **once** for the HTTP-returned ID.
2. **Commit boundary:** the `AFTER_COMMIT` listener received the event upon successful transaction completion.
3. **Persistence boundary:** the matching row exists in the database after the request, not merely `saveAndFlush(...)`ed.

### Why Not Just Check `eventOfTypeWasPublished`?

```java
assertThat(events.eventOfTypeWasPublished(
        OrderPlaced.class)).isTrue();
```

This assertion works for smoke tests, yet **does not check payload or emission count**. An event from another order or a duplicate emission could still make it pass.

Prefer:

```java
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, orderId))
        .hasSize(1);
```

`matching(Function, value)` is an API on `PublishedEvents.TypedPublishedEvents` in Spring Modulith 1.4. Checking against **the response's own ID** beats hardcoding a database ID that may vary across runs.

### When You Need to Check SKU Too

```java
assertThat(events.ofType(OrderPlaced.class)
        .matching(event -> event.orderId().equals(orderId)
                && event.sku().equals("BK-42")))
        .hasSize(1);
```

This is an additional assertion fragment in the test above. `matching(Predicate)` allows checking multiple fields without manually iterating over Spring infrastructure events.

## 14. HTTP 409 After Publish: Recording an Event **Does Not Mean Commit**

In the sample service, SKU `FAIL-42` triggers an error **after** calling `publishEvent(...)`.

```java
@Test
void rolledBackRequestDoesNotDeliverAfterCommit(
        PublishedEvents events) throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"FAIL-42"}
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code")
                    .value("DEMO_REJECTED"));

    // Publish ran before the transaction rolled back.
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::sku, "FAIL-42"))
            .hasSize(1);

    // AFTER_COMMIT listener did not run on a rolled-back transaction.
    assertThat(probe.received()).isEmpty();

    // Flushed INSERT rolled back together with the use case.
    Integer persisted = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders",
            Integer.class);

    assertThat(persisted).isZero();
}
```

This is an important counterexample:

| Observation | Expected Value on Rollback | Explanation |
| --- | --- | --- |
| HTTP response | `409 Conflict` | Advice handled business exception |
| `PublishedEvents` | **Contains** `OrderPlaced("FAIL-42")` | Recorder saw the publish invocation |
| `AfterCommitProbe.received()` | **Empty** | `AFTER_COMMIT` listener runs only after successful commit |
| Order row | **Absent** | JPA transaction rolled back the insert |

**Do not write**:

```java
// WRONG for this lesson's fault injection:
// assertThat(events.ofType(OrderPlaced.class)).isEmpty();
```

because the event was published inside the transaction prior to rollback. This is also why **listeners with irreversible side effects should not carelessly use synchronous `@EventListener`** if the publisher can still fail afterward.

### Does `PublishedEvents` Capture Every Pre-Rollback Publish?

In the example setup, `PublishedEvents` hooks into Spring's application event infrastructure and observes publish calls, so it can capture events even when the transaction rolls back. If production uses an external broker, outbox, custom dispatcher, or custom externalization mechanism, identify the matching instrumentation point. **Do not assume `PublishedEvents` is a durable log of every broker message.**

## 15. HTTP 400: Input Rejected Before Publishing Any Event

```java
@Test
void invalidHttpRequestDoesNotPublishBusinessEvent(
        PublishedEvents events) throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":""}
                    """))
            .andExpect(status().isBadRequest());

    assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    assertThat(probe.received()).isEmpty();

    Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders",
            Integer.class);

    assertThat(count).isZero();
}
```

`@NotBlank` and `@Valid` stop the request before invoking the use case. Thus the test verifies:

- No `OrderPlaced` event was published.
- The after-commit listener received nothing.
- The database contains no new order.

**Difference from HTTP 409 in section 14:** Validation 400 happens **before the service runs**, whereas the intentional 409 scenario happens **after the service saved and published**. Both leave zero rows, yet **the event semantics differ**.

### Testing Malformed JSON

```java
@Test
void malformedJsonCannotTriggerOrderPlaced(
        PublishedEvents events) throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":
                    """))
            .andExpect(status().isBadRequest());

    assertThat(events.ofType(OrderPlaced.class)).isEmpty();
}
```

Unreadable JSON never even constructs `NewOrder`, so the use case never runs. If the app has security filters, supply an authenticated request and CSRF token; otherwise, requests may be rejected by security before validation/JSON checks run.

## 16. Testing with `AssertablePublishedEvents`

Spring Modulith also allows injecting `AssertablePublishedEvents` into JUnit methods:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.modulith.test.AssertablePublishedEvents;

@Test
void matchesPublishedEventWithFluentAssertion(
        AssertablePublishedEvents events) throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isCreated());

    assertThat(events)
            .contains(OrderPlaced.class)
            .matching(OrderPlaced::sku, "BK-42");
}
```

`PublishedEvents` fits when you want standard AssertJ assertions over the event set. `AssertablePublishedEvents` offers a fluent API to express expectations by type and payload directly.

**Do not use either API as a production bean**; they are **test infrastructure**, not an event store for business logic.

In the main lesson, the three tests in sections 13–15 use `PublishedEvents` to distinguish **publish/commit/rollback** clearly. The fluent test above simply illustrates a shorter notation.

## 17. Three Listener Styles and Transaction Semantics

Spring Framework and Spring Modulith support distinct listener styles:

| Declaration | Processing Timing | Transaction | Testing Notes |
| --- | --- | --- | --- |
| `@EventListener` | Default: runs **at publish time** | Can run inside producer transaction if synchronous | Can run even if producer later rolls back |
| `@TransactionalEventListener(AFTER_COMMIT)` | After successful commit | Callback occurs after producer transaction; does not open a new write transaction by default | Test commit and rollback separately |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | After rollback | Intended for deliberate observation/cleanup | Never use for success handling |
| `@ApplicationModuleListener` | Asynchronous transactional event listener, after commit by default | Gets its own **`REQUIRES_NEW` transaction** for the listener | Needs tests waiting for outcomes plus retry/idempotency |

`@ApplicationModuleListener` in Spring Modulith conceptually combines **`@Async`**, **`@Transactional(propagation = REQUIRES_NEW)`**, and **`@TransactionalEventListener`**. It reduces temporal coupling between producer and consumer, yet **does not turn event delivery into exactly-once**.

### Why Not Write DB Data Directly in `AFTER_COMMIT` Without a New Transaction?

Inside an after-commit callback, transaction resources may still be bound to the thread, yet the producer transaction **has already committed**. Performing new DB writes without starting an appropriate transaction can cause confusing behavior or prevent changes from committing as expected.

For listeners needing their own database writes, start **a new transaction** via an appropriate service/annotation (`REQUIRES_NEW`) and test the persisted state. `@ApplicationModuleListener` already pairs a new transaction with async delivery for module integration use cases.

### Without an Active Transaction

`@TransactionalEventListener` by default **does not fire** if an event is published without an active transaction, unless `fallbackExecution = true` is set. Therefore, a test calling `events.publishEvent(...)` directly **outside a transaction** does not replicate the `@Transactional` flow in section 8.

When testing transaction-bound listeners, use `Scenario` or `TransactionTemplate` to create an explicit transaction.

## 18. Testing Event-Consuming Modules with `Scenario`

So far, `OrdersHttpEventTests` tests only **the producer module**. If `notifications` has a real listener, write an **independent** test in that module.

### `notifications` Event Contract

```java
// src/main/java/com/acme/bookstore/notifications/NotificationQueued.java
package com.acme.bookstore.notifications;

public record NotificationQueued(Long orderId) {
}
```

### Listener in the `notifications` Module

```java
// src/main/java/com/acme/bookstore/notifications/internal/
// NotificationEventHandler.java
package com.acme.bookstore.notifications.internal;

import com.acme.bookstore.notifications.NotificationQueued;
import com.acme.bookstore.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationEventHandler {

    private final ApplicationEventPublisher events;

    NotificationEventHandler(ApplicationEventPublisher events) {
        this.events = events;
    }

    @ApplicationModuleListener
    void on(OrderPlaced order) {
        // Demo does not send real email; only signals queued state.
        events.publishEvent(
                new NotificationQueued(order.orderId()));
    }
}
```

To run `@Async` for real, the application needs async processing enabled per configuration. For the sample module:

```java
// src/main/java/com/acme/bookstore/notifications/internal/
// NotificationAsyncConfiguration.java
package com.acme.bookstore.notifications.internal;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class NotificationAsyncConfiguration {
}
```

`notifications` references `OrderPlaced` from `orders`'s module API, creating static dependency **`notifications → orders`**. `orders` never imports `notifications.internal.NotificationEventHandler`.

### Testing the Consumer with `Scenario.publish(...)`

```java
// src/test/java/com/acme/bookstore/notifications/
// NotificationsEventTests.java
package com.acme.bookstore.notifications;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.bookstore.orders.OrderPlaced;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class NotificationsEventTests {

    @Test
    void queuesNotificationAfterOrderPlaced(Scenario scenario) {
        scenario.publish(new OrderPlaced(41L, "BK-42"))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(NotificationQueued.class)
                .matching(event -> event.orderId().equals(41L))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isEqualTo(41L));
    }
}
```

Here:

1. The test lives in `notifications`, so the module test **bootstraps the subscriber**, not `orders`'s web controller.
2. `Scenario.publish(...)` publishes `OrderPlaced` **inside a Scenario-managed transaction**, satisfying the transactional listener requirement.
3. `@ApplicationModuleListener` handles the event after commit, asynchronously and in a fresh transaction.
4. The test waits up to 5 seconds for `NotificationQueued(41L)`, rather than guessing durations with `Thread.sleep(...)`.

**Prerequisites:** Requires a transaction manager, async infrastructure, and version-matching test dependencies. In our demo project, Spring Data JPA and H2 are present; if splitting `notifications` into a project with no transaction manager at all, add appropriate transaction infrastructure so `Scenario`/transactional listeners can function.

**Limitation:** `NotificationQueued` is a demo internal signal and **does not prove an email left an SMTP server**. Real email/brokers require adapter tests, fake servers, or integration tests confirming receipt.

### Why Not Use `Scenario.publish(...)` Instead of HTTP Tests?

`Scenario.publish(new OrderPlaced(...))` **skips the controller and `OrderApplication.place(...)`**. It suits testing **how the subscriber reacts to an event**, without proving the `POST /orders` endpoint emitted the event.

Conversely, `MockMvc` + `PublishedEvents` proves the HTTP → service → publisher path, without automatically bootstrapping out-of-module subscribers. **Both tests serve distinct goals and should run together in CI.**

## 19. Module Scope: Why `DIRECT_DEPENDENCIES` Does Not Automatically Start `notifications`

This is a common Spring Modulith reasoning error:

```text
notifications.NotificationEventHandler
       |
       | references OrderPlaced type
       v
orders.OrderPlaced
```

In terms of Java type dependencies, **`notifications` depends on `orders`**, not **`orders` on `notifications`**.

Therefore:

| Test Being Bootstrapped | `STANDALONE` | `DIRECT_DEPENDENCIES` |
| --- | --- | --- |
| Test in `orders` | `orders` module | `orders` and modules **`orders` directly references** |
| Test in `notifications` | `notifications` module | `notifications` and `orders` if directly referenced |

Switching `orders` tests to `DIRECT_DEPENDENCIES` **does not automatically bootstrap `notifications`** just because `notifications` listens to events published by `orders`.

To test a scenario from HTTP producer to real subscriber, you can:

- Use a **full-context integration test**.
- Configure bootstrapping to include target modules via `extraIncludes` when appropriate.
- Or pair producer tests in `orders` with `Scenario` consumer tests in `notifications`, as in the sample.

An example explicitly stating integration scope:

```java
// Integration test variant; does NOT replace standalone orders tests above.
@ApplicationModuleTest(extraIncludes = "notifications")
@AutoConfigureMockMvc
class OrdersWithNotificationsIntegrationTests {
    // Place test under package com.acme.bookstore.orders.
    // Include notifications dependencies/config when implementing.
}
```

**Do not expect cross-module event listeners to run in `STANDALONE` tests.** Without `notifications`'s listener in context, `PublishedEvents` can still observe `OrderPlaced`, yet that cannot prove `notifications` handled it.

## 20. Event Publication Registry: From Event Emission Tests to Delivery Reliability

When using asynchronous listeners, the producer can commit before the subscriber runs. If the process crashes at that moment or the listener throws, publishing once to `ApplicationEventPublisher` **does not guarantee recoverable delivery**.

Spring Modulith provides the **Event Publication Registry** to persist publications targeting transactional listeners and track completion status. In Spring Modulith 1.4, matching persistence starters include:

```groovy
// Choose ONE persistence mechanism when actually using the registry:
implementation 'org.springframework.modulith:spring-modulith-starter-jpa'
// or:
// implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
```

This configuration is a **production/integration-test extension step**, unnecessary for the three HTTP `PublishedEvents` tests above. When enabling the registry:

- Configure storage/schema/migrations for the corresponding publication table/collection.
- The registry typically records publications per transactional event listener as part of the producer transaction.
- After a listener succeeds, the publication is marked completed per configuration mode.
- Incomplete publications need retry/resubmission policies and monitoring.
- Side effects like emails, HTTP callbacks, or payments **still require idempotency** because retries can invoke handlers multiple times.

**Do not equate `PublishedEvents` with the Event Publication Registry.** `PublishedEvents` is an event recorder inside a **JUnit test run**. The Registry is a **persistent runtime component** for delivery lifecycles, backed by starters/configuration.

### Different Verification Levels

| Check | Tool | Evidence |
| --- | --- | --- |
| Did the producer call `publishEvent`? | `PublishedEvents` | Matching event in test |
| Did the transaction commit and listener receive it? | `@TransactionalEventListener` probe | Post-commit callback ran |
| Did the consumer produce follow-up side effects/events? | `Scenario` + module listener | Outcome arrived within timeout |
| Does the registry keep incomplete publications on listener error? | Integration test with real registry | Persistent publication state |
| Are retries safe? | Idempotency and replay tests | No hazardous duplicate side effects |
| Did external broker receive the message? | Broker integration test/Testcontainers | Message present with right payload/routing |

Do not use green `PublishedEvents` tests to claim **at-least-once delivery** or **exactly-once processing** without configuring and testing those guarantees.

## 21. HTTP 201, 202, and Side-Effect Completion Timing

An endpoint returning `201 Created` means **the order resource was created and committed**. It **does not necessarily** mean emails were sent, analytics updated, or inventory synced.

```mermaid
sequenceDiagram
    participant Client
    participant Orders
    participant DB
    participant Notifications
    Client->>Orders: POST /orders
    Orders->>DB: Save order
    Orders->>Orders: publish OrderPlaced
    Orders->>DB: COMMIT
    Orders-->>Client: 201 Created
    par Async processing
        Orders-->>Notifications: OrderPlaced (after commit)
        Notifications->>Notifications: Process / retry if needed
    end
```

In async flows, the HTTP response **can be sent before notifications complete**. Clients must understand this contract:

- `201 Created`: the order resource was created per endpoint contract.
- `202 Accepted`: typically used when the server merely accepted async processing and primary resource/action outcomes may not be complete yet.
- Never return `201` just because an event was published if creating the resource itself **hasn't succeeded and committed**.

Choose status codes from **the true state of the primary action** and API documentation, not the presence of `ApplicationEventPublisher`.

### Events and HTTP Retry Idempotency

If a client retries a POST after a timeout, the system may create **two orders** and emit **two `OrderPlaced` events** without an idempotency contract. A test showing one request creates one event does not verify retry handling.

In real systems, consider:

1. An `Idempotency-Key` or client-supplied business command ID.
2. Unique constraints/processed-command records in the database.
3. Unique event IDs/correlation IDs saved inside the business transaction.
4. Consumers tracking processed event IDs to avoid duplicate side effects on retry/replay.

These are essential extension tests if your real system supports retries or async broker processing.

## 22. The `@Transactional` Test Trap and Waiting for Listeners

A common mistake:

```java
// DO NOT USE to prove AFTER_COMMIT callbacks ran
@ApplicationModuleTest
@Transactional
class MisleadingEventTests {
    // ...
}
```

With synchronous Servlet `MockMvc`, a `@Transactional` service using default `REQUIRED` propagation can **join the test's transaction**. Spring TestContext usually rolls that transaction back at test end. Consequences:

- `PublishedEvents` may observe the published event.
- `@TransactionalEventListener(AFTER_COMMIT)` does not run without a commit.
- JDBC queries in the same transaction see uncommitted rows, inviting false conclusions.

**In these HTTP + commit/rollback tests, deliberately omit `@Transactional` on the test class.** When test-managed transactions are needed, use `TestTransaction` APIs mindfully regarding commits/rollbacks, never mixing uncommitted evidence with committed state.

### If Switching to `RANDOM_PORT`

With `@ApplicationModuleTest(webEnvironment = RANDOM_PORT)` and a real HTTP client, the server handles requests on a **separate thread/transaction**; test-thread managed transactions do not cross HTTP. Hence client-side automatic test rollbacks **do not clean up server-committed rows**.

If server-side event listeners are asynchronous:

- HTTP 201 may arrive before the listener finishes.
- Use **bounded waiting conditions** to verify downstream results.
- Never use `Thread.sleep(1000)` assuming every CI runner finishes within 1 second.
- Include **correlation IDs/order IDs** in assertions to avoid matching events from other tests.

## 23. Spring Security, Validation, and Unwanted Events

With Spring Security active, `POST /orders` can be rejected with **401/403** before reaching the controller due to authentication, authorization, or CSRF.

Example test under a security policy requiring role `CUSTOMER` and CSRF:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

@Test
void permittedRequestPublishesEvent(
        PublishedEvents events) throws Exception {

    mvc.perform(post("/orders")
            .with(user("alice").roles("CUSTOMER"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isCreated());

    assertThat(events.ofType(OrderPlaced.class))
            .hasSize(1);
}
```

This is a **variant applicable only when Spring Security is configured with a matching policy and `spring-security-test` is on the test classpath**. It is not a mandatory part of the security-free sample in section 4.

Also test rejection paths:

| Scenario | Response | `OrderPlaced` |
| --- | --- | --- |
| Missing authentication | 401 or per entry point | Not published |
| Insufficient authority/role | 403 | Not published |
| Missing CSRF token when CSRF enabled | 403 | Not published |
| Validation failure | 400 | Not published |
| Use case rolls back after publish (fault injection) | 409 | Recorder may see publish, AFTER_COMMIT listener does not run |

If a disallowed request still emits events and triggers side effects, that is a **serious security/business regression**. Thus event tests complement security tests rather than replacing them.

## 24. Diagnosing Failing Event Tests

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| HTTP 201 yet `PublishedEvents` empty | Service forgot to publish, test used different publisher, or request skipped target service | Check `ApplicationEventPublisher`, module bootstrap, logs, and event type |
| Event present yet wrong ID/SKU | DTO → domain mapping or event payload bug | Assert `matching(OrderPlaced::orderId, id)` and SKU |
| Two `OrderPlaced` events for one request | Published in both controller and service, internal retry, or duplicate handler | Lock count with `hasSize(1)`, locate publish sites |
| 400/403 yet event emitted | Event published too early, bypassing validation/authorization | Move publish into use case after proper checks |
| 409 after rollback yet `PublishedEvents` has event | Publish happened before rollback | **Expected here**; check `AFTER_COMMIT` listener and DB |
| `AFTER_COMMIT` listener didn't run on HTTP 201 | Test `@Transactional`, service lacks transaction, or listener unregistered | Check transaction manager, proxy, `@Import`, phase |
| Listener called before commit | Used plain `@EventListener` instead of `@TransactionalEventListener` | Switch phase as needed and test rollback |
| `notifications` subscriber didn't run in `orders` test | `STANDALONE` excludes `notifications` | Test subscriber separately with `Scenario` or expand scope deliberately |
| `DIRECT_DEPENDENCIES` of `orders` didn't load `notifications` | Static dependency is **`notifications → orders`** | Don't confuse direction; use `extraIncludes`/full-context when needed |
| `Scenario` didn't trigger transactional listener | Test outside transaction or missing transaction manager/config | Use `Scenario.publish(...)` in `@ApplicationModuleTest`, provision infra |
| Flaky async test | Assertion ran before callback | Use `Scenario`/Awaitility with timeout and correlation ID |
| Event present yet email/broker received nothing | Test only checked internal publishing | Add broker/adapter integration tests and retry policy |
| Event registry didn't save publication | Persistence starter missing or wrong schema/config | Check event store starter, migrations, transaction |
| Listener runs twice after retry | Consumer not idempotent | Store event ID/processed marker and test replay |
| Database still has row after 409 | Wrong transaction boundary or rollback rule inactive | Check service proxy, `@Transactional`, exception path |
| `verify()` fails | Consumer module accessed `orders.internal` or cycle exists | Import only event type from module API, fix production dependencies |

### Six-Step Investigation Workflow

1. **HTTP:** Did the request reach the controller and application service, or was it rejected by security/validation?
2. **Producer:** Where is `publishEvent(...)` called, and does the payload carry the right order ID/correlation ID?
3. **Transaction:** Did publishing happen before or after commit; does `@Transactional` on the test defer commits?
4. **Listener:** Does it use `@EventListener`, `AFTER_COMMIT`, or `@ApplicationModuleListener`; is it in bootstrap scope?
5. **Asynchrony:** Did you wait conditionally with a timeout; could another event of the same type interfere?
6. **Persistence/architecture:** Are DB and event registry configured properly; did `ApplicationModules.verify()` run?

## 25. CI Quality Gate for HTTP-to-Event Flows

Add independent static boundary verification:

```java
// src/test/java/com/acme/bookstore/ModuleArchitectureTests.java
package com.acme.bookstore;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesStayValid() {
        ApplicationModules.of(
                BookstoreApplication.class).verify();
    }
}
```

A proper quality gate needs these layers:

| Test Group | Representative Test | Evidence |
| --- | --- | --- |
| Module boundaries | `ApplicationModules.verify()` | Consumers depend only on producer's module API, never internals |
| HTTP producer | `acceptedHttpRequestPublishesOrderPlaced` | POST 201, DB commit, right event payload |
| Input validation | `invalidHttpRequestDoesNotPublishBusinessEvent` | No event emitted on invalid input |
| Rollback | `rolledBackRequestDoesNotDeliverAfterCommit` | Publish may have occurred, AFTER_COMMIT listener skipped, DB rolled back |
| Consumer | `NotificationsEventTests` with `Scenario` | Subscriber reacts to `OrderPlaced` after commit |
| Reliable delivery | Registry + integration tests | Publication state, retries, idempotency |
| External adapters | Testcontainers/broker/email sandbox | Message/notification genuinely received |

Run in CI via Gradle:

```bash
./gradlew test
```

Or Maven:

```bash
./mvnw test
```

If event registry or broker tests live in separate integration-test tasks/profiles, the pipeline must run **the corresponding required tasks**. Never treat a run of unit tests without real transactions and consumers as sufficient to protect event-driven flows.

### Conditions for CI Stability

- Use a **dedicated test database/schema**, never sharing data with other environments.
- Do not run tests performing `DELETE FROM purchase_orders` in parallel if they share the same H2 datasource.
- Use **specific IDs in matchers** to avoid counting events from other types or requests.
- Never use `Thread.sleep` to wait for async listeners; use DSLs/conditions with timeouts.
- With Testcontainers, verify migrations, event registry schema, and container lifecycle.
- Never hide architectural bugs by removing `verify()` from the pipeline.

## 26. Hands-On Exercise

**Scenario:** The `orders` module exposes `POST /orders`. After an order is created, the system must publish `OrderPlaced` for `notifications` to process; however, HTTP tests should not depend on a real email service.

**Tasks:**

1. Create `BookstoreApplication` and the `orders` and `notifications` modules matching the package tree in section 3.
2. Create the `orders.OrderPlaced(Long orderId, String sku)` event record in the public API without placing JPA entities in the payload.
3. Create `PurchaseOrder`, real `PurchaseOrderRepository`, and `DefaultOrderApplication.place(...)` with `@Transactional` + `saveAndFlush()`.
4. Call `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))` inside the service transaction.
5. Create `OrderController` and `OrderErrorAdvice` returning HTTP 201/400/409 as shown.
6. Create `OrdersHttpEventTests` with `@ApplicationModuleTest`, `@AutoConfigureMockMvc`, H2, and **no `@Transactional` on the test class**.
7. Write an HTTP 201 test, capture the response ID, and use `PublishedEvents` to confirm **exactly one event carrying that ID**.
8. Add a test-only `AfterCommitProbe`, verifying the event reaches the `AFTER_COMMIT` listener and the row committed.
9. Add a post-publish failure path to test 409: `PublishedEvents` still sees the publish while the listener does not run and the DB has zero rows.
10. Verify HTTP 400 and malformed JSON emit no `OrderPlaced` events.
11. Try swapping `@TransactionalEventListener` for `@EventListener` in the probe on a practice branch: compare what happens in the rollback case, then revert.
12. Create the `notifications` module with `@ApplicationModuleListener`, test `Scenario.publish(new OrderPlaced(...))`, and await `NotificationQueued`.
13. Explain why `DIRECT_DEPENDENCIES` of `orders` does not automatically bootstrap `notifications`. Use full-context/`extraIncludes` only when genuinely testing producer–consumer integration.
14. If production requires retries, enable an Event Publication Registry starter, test a failing listener, and verify publication state and resubmission.
15. Write `ApplicationModules.of(BookstoreApplication.class).verify()` and run all required test groups in CI.

**Completion criteria:** You accurately distinguish **publish**, **commit**, and **listener delivery**; verify event payloads across HTTP requests using `PublishedEvents`; understand why the recorder can see events from rolled-back transactions; test subscribers separately with `Scenario`; and have quality gates protecting both module boundaries and event-driven behavior.

## 27. Self-Check Questions

1. Does `events.publishEvent(...)` inside a `@Transactional` method typically execute before or after commit?
2. Why does HTTP 201 not automatically prove asynchronous subscribers finished?
3. Is `PublishedEvents` a persistent production event store or an observation tool in JUnit tests?
4. In the post-publish error path, why does `PublishedEvents` contain the event while the `AFTER_COMMIT` listener does not run?
5. Is `saveAndFlush()` enough to prove a transaction committed?
6. Why should `OrderPlaced` live in the base package or a published named interface instead of using an entity in `orders.internal`?
7. How can calling `ApplicationEventPublisher.publishEvent` inside the controller after `OrderApplication.place` alter transaction semantics?
8. How does `@EventListener` differ from `@TransactionalEventListener(AFTER_COMMIT)`?
9. What does `@ApplicationModuleListener` add compared to a synchronous `AFTER_COMMIT` listener?
10. `Scenario.publish(...)` guards the consumer; is it enough to prove the HTTP controller emitted the event?
11. Why doesn't `DIRECT_DEPENDENCIES` of `orders` run `notifications` by default?
12. What can happen if you put `@Transactional` on a `MockMvc` test class while checking `AFTER_COMMIT`?
13. Does the Event Publication Registry automatically guarantee exactly-once side effects on email/brokers? Why is idempotency still needed?
14. When retrying a POST after a timeout, what extra tests are needed to prevent duplicate orders/events?
15. Which layers of an HTTP-to-event flow should CI quality gates protect?

## Summary

**Events emitted after an HTTP request** must be verified milestone by milestone. With Spring Modulith, place `ApplicationEventPublisher.publishEvent(...)` inside a **`@Transactional` application service**, keep the HTTP controller calling only the use case, and put event contracts in the module's public API. Use **`@ApplicationModuleTest` + `MockMvc` + `PublishedEvents`** to prove requests produce the right event with expected payload/ID. Remember, however, that **`PublishedEvents` records publish calls, not commits**: a transaction can roll back after publishing, in which case **`AFTER_COMMIT`** listeners do not fire. Verify listeners and database state separately to confirm commit boundaries. For asynchronous consumers in other modules, use **`Scenario`** and `@ApplicationModuleListener` to verify outcomes, and consider **Event Publication Registry**, retries, and idempotency for reliable delivery. Finally, keep **`ApplicationModules.verify()`** and HTTP/event/database/integration tests in CI to prevent regressions in both **architectural boundaries** and **runtime behavior**.

### References

- [Spring Modulith 1.4 — Working with Application Events and PublishedEvents](https://docs.spring.io/spring-modulith/reference/1.4/events.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules and Scenario](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — PublishedEvents API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith 1.4 — TypedPublishedEvents API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html)
- [Spring Modulith 1.4 — Scenario API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith — ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/events/ApplicationModuleListener.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
