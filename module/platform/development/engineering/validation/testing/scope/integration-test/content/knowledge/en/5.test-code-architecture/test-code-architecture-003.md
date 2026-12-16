# Keeping Component Public Entry Points in the Execution Path

> **Chapter:** Test Code Architecture  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Scope:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation techniques to build tests that are reliable in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Identify a component's **public entry point** according to its actual contract, distinguishing it from methods that merely carry the `public` keyword in Java.
2. Design integration tests starting from the proper entry point of an API, application service, message consumer, or adapter, rather than invoking internal steps directly to produce desired outcomes.
3. Explain which mechanisms can be bypassed when a test takes shortcuts: routing, serialization, validation, authentication, Spring proxies, transactions, messaging acknowledgments, and retries.
4. Select appropriate real boundaries, stubbed boundaries, fixtures, and oracles so tests both reflect real behavior and run stably in CI.
5. Write and critique Spring Boot/JUnit/Testcontainers tests that observe committed results in PostgreSQL and asynchronous behavior in Kafka.
6. Recognize when calling an application service directly matches the scope, and when execution must pass through HTTP or a broker to prove an external contract.

## 1. What Is a Public Entry Point?

A **component's public entry point** is the interface designed for another component or external actor to **initiate a supported behavior**. This interface can be an HTTP URL, an application service API, a topic/message handler, a command endpoint, or a repository/adapter contract. “Public” here refers to the **usage contract**, not merely method visibility in the programming language.

For example, a Spring class has the following methods:

```java
@Service
public class OrderApplicationService {
    public OrderResult placeOrder(CreateOrderCommand command) {
        // Business entry point used by other components.
        return doPlaceOrder(command);
    }

    private OrderResult doPlaceOrder(CreateOrderCommand command) {
        // Internal processing step.
        // ...
    }
}
```

If the module's contract is `placeOrder(CreateOrderCommand)`, an integration test between the module and database may invoke that method via the Spring-managed bean. It should not use reflection to call `doPlaceOrder` and infer that the entire ordering flow works. For external clients, the contract might be `POST /orders`; a test calling the service directly cannot prove the HTTP endpoint receives and handles requests properly.

| Component | Contract Entry Point | How to Trigger in Integration Tests | What Internal-Only Checks Miss |
|---|---|---|---|
| REST API | HTTP method + route + JSON/body/headers | HTTP client sends request to test server | Routing, JSON binding, filters, status, security |
| Application service/module | Supported public method | Invoke bean injected from Spring context | Bean wiring, interceptors/AOP if manually instantiated with `new` |
| Message consumer | Topic/queue + schema + headers/key | Publish message to real broker | Deserialization, subscription, offset/ack, retry |
| Scheduled component | Scheduler trigger and configured job | Trigger via scheduling infrastructure or equivalent test trigger | Cron/trigger wiring, locking, scheduling transactions |
| HTTP adapter/client | Adapter API, outbound HTTP call | Invoke adapter bean against HTTP stub server | URL, request body, headers, timeouts, retries |
| Repository | Repository interface/JDBC operation | Invoke repository bean connected to real DB | Mapping, transactions, queries, constraints |

**Rule:** Start the test at the **lowest entry point that still encompasses every boundary the test objective aims to prove**. Do not force every test through REST if the goal is solely the repository. Conversely, do not conclude a REST contract works when a test only calls the application service.

## 2. Why Does the Real Execution Path Matter?

In integration tests, an input triggers a collaborative chain across multiple parts. Each part can transform data, transactions, state, or how errors turn into responses. When a test “leaps” into the middle of the chain, it can stay green while the path real users traverse is broken.

Consider an order creation request:

```mermaid
flowchart LR
    C["HTTP Client"] -->|"POST /orders"| F["Filter / Security"]
    F --> J["JSON binding / Validation"]
    J --> API["OrderController"]
    API --> S["OrderApplicationService proxy"]
    S --> R["OrderRepository"]
    S --> O["OutboxRepository"]
    R --> DB[("PostgreSQL")]
    O --> DB
    O -.->|"after commit, separate publisher"| K[("Kafka")]
```

Along the real flow, bugs can surface at every stage:

- **HTTP and serialization:** wrong path, wrong content type, JSON fields failing to bind to DTOs, missing response headers, or wrong error status codes.
- **Filter/security:** unauthenticated requests still get processed, or unauthorized callers bypass checks.
- **Validation:** bean validation is never invoked, or validation errors become `500` instead of contract responses.
- **Spring dependency injection/proxies:** miswired beans, or `@Transactional`, `@Validated`, or retry advice not running as configured.
- **Persistence:** SQL dialect, migrations, unique constraints, isolation levels, and commits differing from assumptions.
- **Outbox/messaging:** saving an order without writing an event; marking publish succeeded before the broker received it; consumer receiving redelivered events and creating duplicate side effects.

### A Pair of Tests Yielding Different Conclusions

**Test taking a shortcut into the middle of the flow:**

```java
// Illustrative: tests service logic only, not the REST contract.
OrderResult result = orderService.placeOrder(command);
assertThat(result.orderId()).isNotNull();
```

**Test traversing the REST entry point:**

```java
// Illustrative: sends real HTTP to the application running on a random port.
ResponseEntity<OrderResponse> response =
    http.postForEntity("/orders", requestBody, OrderResponse.class);

assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(response.getBody().orderId()).isNotNull();
```

The first test can be completely valid when the goal is the **service contract**. The second test is necessary to prove **clients actually send HTTP and the app fulfills the request/response contract**. To prove database persistence, both still need assertions on persisted state or observable side effects; merely seeing an `orderId` in the return value is insufficient.

## 3. Choosing Entry Points by Goal and Boundary

Before writing code, complete the sentence: “When **actor X** uses **interface Y**, the system must produce **outcome Z**, observed at **location W**.”

| Test Objective | Appropriate Entry Point | Parts That Should Run Real | Outcome Evidence |
|---|---|---|---|
| JSON validation and HTTP status | `POST /orders` | Controller, binding, validator, related service | Error status/body; no data written |
| Module business rules and transaction | `OrderApplicationService.placeOrder` via Spring bean | Service, repository, PostgreSQL | Order + outbox commit/rollback properly |
| Unique constraints and JPA mappings | `OrderRepository.save`/`findBy...` | JPA/repository, PostgreSQL | Proper constraint error; reloaded data matches |
| HTTP adapter timeout handling | `InventoryGateway.check` | Real HTTP client, timeout config; stub HTTP server | Request to stub, error/retry/response mapping |
| Kafka consumer truly reads events | Topic `orders.created` | Serializer, broker, listener, consumer persistence | Side effect after consumer processing |
| Cross-service coordination | Documented REST/events at system perimeter | Participating services and dependencies | Final state of cross-service journey |

Keep **only the dependencies that must be real** to prove the failure hypothesis. If the goal is PostgreSQL transactions, the Inventory service can use an HTTP stub. If the goal is HTTP client protocol behavior, the external backend can be replaced with WireMock. If the goal is Kafka serialization and listeners, a direct call to `onMessage` is insufficient.

### Three Questions to Verify the Path

1. **Who is the real caller?** A browser calling REST, another module calling a bean, a broker invoking a listener, or a scheduler launching a job?
2. **Which components must execute for the conclusion to hold?** For example, an endpoint requires routing, binding, validation, service, and persistence; a listener requires a broker, deserializer, and consumer container.
3. **Is there any shortcut in the test accidentally bypassing bugs?** Test inserting rows instead of calling the API; invoking private helpers; invoking listeners as plain Java methods; mocking repositories while making claims about transactions.

## 4. Designing Tests Passing Through Real REST Endpoints

Suppose a Spring Boot application has an illustrative contract:

- `POST /orders` accepts `clientRequestId` (idempotency key), `customerId`, `sku`, and `quantity`.
- For valid data, the API returns `201 Created` with `orderId`; PostgreSQL inserts one `orders` row and one `outbox_events` row in the same transaction.
- `quantity` must be greater than 0; invalid requests return `400 Bad Request` and create no order.
- When Kafka is temporarily down, committed outbox rows remain for the publisher to send later; thus an HTTP response does not mean consumers have received the event.

These fields and statuses are **pedagogical assumptions**. To run on a real project, adapt them to that project's contracts, migrations, key types, and fixtures.

### Example: JUnit + Spring TestContext + PostgreSQL Testcontainers

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpEntryPointIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void validHttpRequest_createsOrderAndOutboxEvent() {
        String clientRequestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "clientRequestId", clientRequestId,
            "customerId", "customer-01",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId =
            UUID.fromString(response.getBody().path("orderId").asText());

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND client_request_id = ? " +
            "AND sku = ? AND quantity = ?",
            Long.class, orderId, clientRequestId, "BOOK-001", 2
        );
        Long outboxEvents = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated"
        );

        assertThat(orders).isEqualTo(1L);
        assertThat(outboxEvents).isEqualTo(1L);
    }

    @Test
    void invalidQuantity_returns400_withoutPersistingOrder() {
        String clientRequestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "clientRequestId", clientRequestId,
            "customerId", "customer-01",
            "sku", "BOOK-001",
            "quantity", 0
        );

        ResponseEntity<String> response =
            http.postForEntity("/orders", request, String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE client_request_id = ?",
            Long.class, clientRequestId
        );
        assertThat(orders).isZero();
    }
}
```

**Assumptions to turn this template into a runnable test:** the project has matching endpoints, DTOs, and schemas/migrations; `BOOK-001` is valid; if there is an Inventory API call, an HTTP stub returning sufficient stock is configured; Spring Boot Test, Spring JDBC, JUnit 5, AssertJ, and Testcontainers dependencies are included in the build; and the CI environment provides a compatible container runtime.

### Execution Path and Oracle of the Example

1. `TestRestTemplate` sends real HTTP to the server on a random port: the test traverses routing, JSON binding, validation, controller, and configured handlers.
2. Spring TestContext initializes the application context; `@DynamicPropertySource` configures the datasource pointing to PostgreSQL in Testcontainers.
3. `JdbcTemplate` observes **data after the request**, because the response and the two persisted rows provide more independent evidence than asserting a DTO alone.
4. `clientRequestId` is generated uniquely per test to avoid false conclusions based on data from another test.
5. A passing test **does not automatically prove** rollback on outbox write failure, Kafka publishing, retry/idempotency, or production behavior; those paths need separate tests.

For a validation test to also conclude “no outbox written”, the event schema needs a queryable **correlation key** (`clientRequestId` or a request-linked key). Querying only `orders` without checking the outbox only supports concluding “no order was created”, not “no side effects occurred”.

### Verifying Security and HTTP Contracts When Required

If an endpoint requires authentication, the test must send a token/session or credentials over HTTP like a real client. A test calling `OrderController.createOrder(...)` directly **does not pass through the security filter chain**. Include at least contract cases such as: unauthenticated → `401`, insufficient permissions → `403`, and valid authorized request → success. These status codes follow common conventions; a specific application may define a different contract.

Do not use a mocked security context to claim end-to-end HTTP authentication works when the filter/token flow itself is the target of the test; mocked authentication fits narrower authorization logic tests better.

## 5. When the Entry Point Is a Public Application Service

Not every integration test needs a web server. If the contract between two modules is `OrderApplicationService.placeOrder(...)`, invoking the **Spring-provided bean** is the module's proper entry point. This yields a smaller test that often diagnoses persistence/transaction failures more clearly than a full HTTP test.

```java
@SpringBootTest
class OrderServiceTransactionIT {

    @Autowired OrderApplicationService orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void placeOrder_writesOrderAndOutbox() {
        String requestId = "service-" + UUID.randomUUID();
        var command = new CreateOrderCommand(
            requestId, "customer-01", "BOOK-001", 2
        );

        OrderResult result = orders.placeOrder(command);

        assertThat(result.orderId()).isNotNull();
        // Continue querying orders/outbox on real DB to verify commit.
    }
}
```

This short snippet **illustrates test structure**; `OrderApplicationService`, `CreateOrderCommand`, `OrderResult`, and datasource configuration are assumed application APIs. Executing it requires integrating a real database (such as Testcontainers), fixtures, migrations, and full assertions.

**Why does injecting the bean matter?** In Spring, mechanisms such as `@Transactional`, method validation, or retries may be implemented through proxies/advice. Manually calling `new OrderApplicationService(...)` bypasses Spring mechanisms even while Java logic still runs. Even when injecting the bean, understand **self-invocation**: a method in the same object calling another method via `this` usually bypasses Spring AOP proxies, so advice placed on an internal method may not apply as expected.

**Limitation:** invoking the application service does not verify HTTP routes, request body deserialization, servlet filters, or HTTP status mapping. Name tests and report results under the **service → database boundary**, avoiding calling it a “REST endpoint integration test”.

## 6. When the Entry Point Is a Message: Publish Through the Broker

A message listener can look like a public method:

```java
@KafkaListener(topics = "orders.created", groupId = "notifications")
public void handle(OrderCreatedEvent event) {
    // Process event and persist outcome.
}
```

Calling `handler.handle(event)` directly **does not pass through Kafka**. That approach works for unit testing event handling logic, but does not verify consumer groups, topics, keys, deserializers, listener containers, acknowledgments, retries, or redelivery.

When the goal is messaging integration, trigger through the topic:

```mermaid
flowchart LR
    T["Test producer"] -->|"OrderCreated / eventId"| K[("Kafka Testcontainers")]
    K -->|"Deserializer + listener container"| L["Notification listener"]
    L --> DB[("Notification DB")]
    DB --> A["Test assertion: 1 effect per eventId"]
```

Example core lines of a test after initializing the Spring context, Kafka Testcontainers, serializer/consumer, and event schema:

```java
String eventId = UUID.randomUUID().toString();
OrderCreatedEvent event = new OrderCreatedEvent(
    eventId, orderId, customerId
);

kafkaTemplate.send("orders.created", orderId.toString(), event)
    .get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

`kafkaTemplate`, `notificationRepository`, `orderId`, and `customerId` in the snippet are prepared by fixtures; `await()` comes from Awaitility. `Future.get(...)` confirms sending according to the producer's configuration, **not that the consumer has finished**. The subsequent polling assertion verifies the side effect produced by the consumer.

To test **idempotency**, resend the **same `eventId`** and wait for observable evidence that the consumer processed or rejected the redelivery; then verify only one logical side effect occurred. Counting immediately after the second publish without knowing whether the consumer has read it can yield a false positive pass.

### Delivery and Retry Are Part of the Boundary

Tests should make delivery assumptions explicit:

- When a consumer throws an exception before acking/committing offsets, how does the system retry or route to a dead-letter topic per policy?
- If processing succeeds before a crash prior to ack, can the event be redelivered? Does the application have an idempotency key or unique constraint?
- If a topic has multiple partitions, does the key keep messages requiring ordering in the same partition?
- When a message carries an unsupported `schemaVersion`, how does the listener reject/log errors?

These behaviors cannot be concluded from calling a listener method directly. An integration test through a real broker should use unique keys/event IDs, appropriately isolated topics or consumer groups, and bounded polling. When using Kafka Testcontainers, configure bootstrap servers to point to the container so both the test producer and Spring consumer connect to it.

## 7. External Dependencies Can Be Stubbed While Keeping the Real Path

“Keeping the public entry point” **does not mean every external dependency must run real in every test**. The goal is preserving the **execution path relevant to the boundary under evaluation**.

For example, testing `InventoryGateway` must use the application's real HTTP client, while the Inventory provider can be replaced with a controlled WireMock/HTTP stub:

```mermaid
flowchart LR
    Test["Test calls public API or gateway"] --> S["Real Spring bean"]
    S --> C["Real HTTP client"]
    C --> W["WireMock / HTTP stub"]
    S --> DB[("Real PostgreSQL if in scope")]
```

This lets the test verify URLs, HTTP methods, headers, JSON serialization, timeouts, `429/503` errors, and bounded retries. Mocking `InventoryGateway.checkAvailability()` directly and asserting return values **does not prove** the HTTP adapter works.

| Target Boundary | Should Run Real | Substitutable Dependency | What Remains Unproven |
|---|---|---|---|
| Orders API REST contract | HTTP server, controller, binding, validation | Inventory API via stub | Compatibility with real provider |
| Order transaction | Spring service, repository, PostgreSQL | Email/Inventory if outside transaction | Kafka publishing, external system processing |
| Inventory HTTP adapter | HTTP client, serialization, error handler | Inventory provider via HTTP stub | TLS/auth/rate limits or live provider behavior |
| Kafka consumer | Broker, deserializer, listener, persistence if needed | Email provider via HTTP stub | Actual email delivery outside sandbox |
| Domain pricing logic | Domain class/function | Mock collaborators where reasonable | HTTP/DB/Kafka, Spring configuration |

**Where you substitute dependencies matters:** stub **outside the boundary** to keep the segment under proof real. Do not stub the very adapter or service that is the subject of the test.

In a microservice system, contract tests can complement provider–consumer guarantees alongside selective sandbox tests. HTTP adapter tests with stubs do not by themselves prove the live provider is up or honoring every contract version.

## 8. Structuring Test Code to Prevent Accidental Shortcuts

A maintainable test code architecture typically separates:

1. **Fixture / Given:** create initial data and required dependency state.
2. **Driver / When:** trigger the **exact chosen public entry point**.
3. **Assertions / Then:** observe responses, DB, broker, or side effects across the appropriate boundary.
4. **Infrastructure setup:** Testcontainers, Spring context, stub servers, and connection config.

Example sequence:

```text
Given:
  - unique clientRequestId for the test
  - product BOOK-001 enabled for ordering by fixture
  - PostgreSQL container and migrations ready
When:
  - HTTP POST /orders via test HTTP client
Then:
  - 201 Created, valid orderId
  - orders has exactly 1 row for clientRequestId
  - outbox_events has exactly 1 OrderCreated for orderId
```

### Where Are Fixtures Allowed to Act Directly?

Fixtures **may** execute SQL or call repositories to seed data **before** triggering behavior, provided that operation is not what the test is proving. For example, inserting an available SKU to test `POST /orders` is valid setup. However, inserting into `orders` directly, then calling only the outbox publisher, and claiming “the order creation API and outbox work” **bypasses the behavior under test**.

Distinguish two kinds of operations:

- **Setup:** prepares preconditions needed for reliable execution with clear traceability.
- **Act:** **one primary execution path** starting at the public entry point of the component under test.

Cleanup and assertions can use internal observation paths (SQL queries) when the goal is verifying persisted data. Reading the DB does not turn the test into a “bypass” because **the behavior under test is still triggered through the proper entry point**. However, avoid reading an external system's database directly unless that is a supported access contract.

### Avoid Helpers That Hide Test Intent

Helper names should clearly state what they do:

```java
// Setup: creates fixture, not the behavior under test.
fixtures.productAvailable("BOOK-001");

// Act: primary execution path through public entry point.
OrderResponse response = orderApiClient.createOrder(request);

// Assert: observable outcomes across HTTP and persistence.
assertions.orderCreated(response, request.clientRequestId());
```

These helpers are **illustrative test-design code**, not standard library APIs. If `orderApiClient.createOrder` merely calls `OrderService.placeOrder` in the same JVM, naming it “ApiClient” misleads readers into thinking REST is being tested. The driver must use the exact protocol declared by the test.

## 9. Transactions, AOP, and Common Pitfalls in Spring Testing

Keeping the public entry point is especially critical when Spring adds behavior via proxies or infrastructure. Distinguish four cases:

| Invocation Style | What Executes | Risk of Over-Broad Conclusions |
|---|---|---|
| `new OrderService(...)` | Test-constructed Java logic, no Spring advice | `@Transactional`/`@Retryable`/DI may not run |
| Calling `@Autowired OrderService` bean | Spring bean/proxy and real collaborators per context | Does not prove HTTP routing/filters if no HTTP |
| Calling `@RestController` method directly | Controller logic and collaborators invoked directly | Bypasses HTTP binding, security filters, response converters |
| Sending HTTP to `RANDOM_PORT` | Servlet web path, bean/proxy, and configured downstream | Does not prove broker/external systems if stubbed or uninvolved |

### Test Transactions Differ from Server Transactions

In Spring TestContext, `@Transactional` on a test typically opens a **test-managed transaction** and rolls it back afterward. This works well for repository tests invoked on the same thread. However, when `TestRestTemplate` calls a server over `RANDOM_PORT`, requests execute on a **server thread** and may commit independent transactions. Rolling back on the test thread **does not delete data committed by the server**.

Therefore:

- Do not rely on test `@Transactional` to clean up data created by REST calls.
- Use unique request/correlation IDs per case and query data by those IDs.
- Use isolated databases/schemas or controlled cleanup as needed; avoid `TRUNCATE` on shared resources during parallel test runs.
- When testing business rollback, inject faults **before commit along the target execution path**; verify data after the request finishes using an independent query.

If the outbox publisher runs asynchronously, you may need to disable or safely configure publishing in transaction-focused tests so another consumer does not process the event and make assertions unpredictable. When doing so, document clearly that **messaging is not proven**.

### Self-Invocation and Advice

If a service has an outer method `placeOrder` calling `this.persistOrder(...)`, and `@Transactional` is only placed on `persistOrder`, the internal call may bypass the Spring proxy. A test calling `persistOrder` directly from outside the bean may pass because it hits the proxy, whereas the real `placeOrder` flow fails to apply the expected transaction.

Hence, when testing the order placement transaction, **call the entry point that production actually uses** and trigger the failure at the transaction step. Do not “fix” tests by calling annotated internal methods directly to get a green run.

## 10. Anti-Patterns and Fixes

| Anti-Pattern | Why It Fails to Prove Desired Integration | Fix |
|---|---|---|
| Using reflection to invoke private order method | Bypasses interface and upper coordination | Call public application service or HTTP API per goal |
| Manually calling `new` on `@Transactional` Spring service | Skips Spring proxies and bean config | Inject bean from Spring context and connect real DB |
| Calling `controller.createOrder(dto)` claiming REST passed | Skips JSON converter, filters, HTTP route/status | Send HTTP via appropriate `TestRestTemplate`/`WebTestClient` |
| Using H2 to claim production PostgreSQL SQL works | Dialect, schema, and constraints can differ | Run PostgreSQL Testcontainers if DB is a boundary to prove |
| Calling `listener.handle(event)` claiming Kafka passed | Skips topic, deserializer, ack/retry | Publish to real broker, assert consumer side effects |
| Only `verify(repository.save(...))` | Does not verify commits or constraints | Query DB after request; add rollback failure paths |
| Inserting orders directly to test “create order API” | API creation path is skipped | Call `POST /orders`; use SQL only for non-target fixtures |
| `@Transactional` on HTTP test expecting rollback | Server transaction runs off the test thread | Unique data/cleanup; inspect state post-commit |
| Waiting for Kafka via `Thread.sleep(1000)` | Machine/CI-speed dependent, prone to false negatives | Poll outcomes by condition with timeout |
| Mocking gateway when testing HTTP timeouts | Does not verify real HTTP client | HTTP stub server, configure URL/timeouts, verify retries |

**Reasonable exception:** a **unit** test is allowed to call separated logic through extracted interfaces, use mocks, or invoke handlers as Java methods when evaluating handler logic alone. The issue is not the tool, but **drawing conclusions beyond what actually executed**.

## 11. Keeping Tests Stable When Traversing Real Entry Points

Tests with many real components are susceptible to race conditions or state coupling. Do not sacrifice verification value by taking shortcuts to dodge instability; instead, design proper **isolation, readiness, and oracles**:

| CI Hazard | Test Organization Strategy |
|---|---|
| Two tests reuse `clientRequestId` | Use unique UUIDs; verify by correlation ID |
| Tests share a database or topic | Dedicated database/schema/topic/group as needed, or controlled sequential cleanup |
| Slow Kafka consumer processing | Poll side effects with timeouts; log `eventId`; avoid fixed sleeps |
| PostgreSQL unready or migrations unrun | Let container readiness and migrations complete before Act |
| Unstable external services | Use HTTP stubs with deterministic responses/timeouts for adapter tests |
| Unknown which producer/consumer wrote a row | Unique correlation keys and event IDs, precise data assertions |
| Spring context cache reused after prior class container stopped | Align container lifecycle with context/suite lifecycle |
| Retries masking bugs | Verify retry counts, timeouts, and final outcomes per policy; no infinite test retries |

Pin appropriate image/database versions, run identical migrations, and collect server and container logs on test failure. If authentication, feature flags, or endpoint paths change, tests should surface the change via public entry points. If tests only touch internal methods, breaking contract changes can slip past CI undetected.

### When Should Tests Be Split?

A suite needs only a representative set of **HTTP → service → PostgreSQL** tests for public contracts, paired with smaller repository/service tests for specific failure paths, and focused **Kafka → consumer** tests for messaging. Organizing by boundary reduces CI runtime and pinpoints where failures originate.

Name tests by **entry point + condition + observable outcome**, for example:

- `postOrders_withValidRequest_commitsOrderAndOutbox`;
- `placeOrder_whenOutboxInsertFails_rollsBackOrder`;
- `ordersCreated_whenEventRedelivered_doesNotDuplicateNotification`.

Names should indicate the boundary being proven. Never label a test “`endToEnd`” if it only instantiates a controller with a mocked repository.

## 12. Practice: Redesigning Tests That Take Shortcuts

**Context:** A payment service exposes `POST /payments`. The controller parses requests, checks authorization, calls `PaymentApplicationService`, writes to PostgreSQL, and creates `PaymentAuthorized` in the outbox. A publisher pushes events to Kafka; a consumer reconciles payment status.

The team currently has three tests:

```java
// Test A: manually constructs service, only checks payment ID presence.
PaymentService service = new PaymentService(mockRepository);
assertThat(service.create(command).id()).isNotNull();

// Test B: invokes controller as a Java method.
assertThat(controller.createPayment(dto).getStatusCode())
    .isEqualTo(HttpStatus.CREATED);

// Test C: invokes listener directly.
paymentListener.handle(event);
verify(reconciliationRepository).save(any());
```

These examples are pseudocode for design evaluation; do not assume the classes/configurations already exist in a project.

### Tasks

1. For **Test A**, identify what evidence is obtained and why transactions remain unproven. Design an **application-service integration test** using a Spring bean + PostgreSQL Testcontainers that injects an outbox write failure and verifies **no payment is committed**.
2. For **Test B**, replace the driver with an HTTP client sending `POST /payments` to a test server on a random port. Test unauthorized and valid requests; verify status, response body, and committed rows.
3. For **Test C**, bring Kafka Testcontainers into scope, publish events through the topic, await side effects by `eventId`, and redeliver the event to verify idempotency.
4. For each new test, state **Given**, **When (public entry point)**, **Then (oracle)**, real dependencies, stubbed dependencies, fixtures, and what the test does not prove.
5. Generate unique payment/event IDs; specify cleanup and asynchronous waiting strategies so tests can rerun and run in parallel in CI.

### Reference Answer Key

| Test | Entry Point | Real Parts | Key Oracle | Limitation |
|---|---|---|---|---|
| Improved A | `PaymentApplicationService.authorize` via Spring bean | Service/proxy + PostgreSQL | No payment/outbox exists when transaction fails | Does not test HTTP auth/serialization |
| Improved B | `POST /payments` over HTTP | Filters, controller, service, PostgreSQL | `401/403` when unauthorized per contract; `201` + payment row when valid | Does not prove Kafka publishing |
| Improved C | Kafka topic `payments.authorized` | Broker, serializer, listener, consumer persistence | One reconciliation outcome per `eventId` after both publishes | Does not prove external payment provider |

Reviewers should inspect the **execution path of Act**. If setup writes payments directly to the DB to test the API without sending HTTP, the test fails objective B. If it only asserts a listener method call, the test fails objective C.

## 13. Integration Test Code Architecture Review Checklist

- [ ] Test objective clearly states the contract to prove and the **real calling actor**.
- [ ] The **Act** statement starts at the public entry point matching the target boundary's protocol or interface.
- [ ] The test does not shortcut into private/internal helpers that skip routing, validation, AOP, transactions, or message infrastructure requiring verification.
- [ ] Components/dependencies that must be real actually run real; mocks/stubs replace only deliberate boundary edges.
- [ ] If Spring proxies are part of the behavior, the test uses Spring-managed beans.
- [ ] If testing REST, the test sends HTTP and observes contract status/headers/body.
- [ ] If testing databases, the test uses matching schemas/migrations and DB engine; assertions inspect committed data.
- [ ] If testing messaging, the test publishes/consumes via a broker and observes side effects and retry/ack behavior when in scope.
- [ ] Fixtures prepare preconditions and **do not substitute for the behavior under test**.
- [ ] Tests use dedicated correlation IDs/fixtures, bounded asynchronous waits, and CI-safe cleanup.
- [ ] Test names and reports state clearly what **is proven** and what **remains unproven**.

**Takeaway:** In integration testing, the public entry point is where real behavior begins from the perspective of a consumer of that component. Keeping that point in the execution path ensures the test observes the real contracts and integration mechanisms serving users or other systems. Choose sufficiently real boundaries, trigger through supported interfaces, and check outcomes at observable points: that is the foundation of a valuable, CI-stable integration test suite.
