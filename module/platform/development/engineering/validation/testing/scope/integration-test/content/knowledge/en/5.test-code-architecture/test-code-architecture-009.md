# Managing Shared Helpers Without Hiding Too Many Details

> **Chapter:** Test Code Architecture  
> **Scope:** Integration testing across APIs, services, databases, messaging, and external dependencies with JUnit, Spring TestContext, and Testcontainers; emphasizing fixtures, transactions, data isolation, and CI stability.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Decide which operations belong in **shared helpers** and which must stay inside the test so readers immediately see conditions, actions, and outcomes.
2. Distinguish helpers for **fixtures**, **triggering clients**, **observation probes**, **environment configs**, and assertion helpers.
3. Design small helper APIs whose names express their exact effects without silently mutating data, retrying, swallowing exceptions, or asserting beyond their declared scope.
4. Refactor an integration test from an “all-in-one helper” structure into explicit Given–When–Then steps backed by real PostgreSQL via Testcontainers.
5. Establish rules for managing helper lifecycles and changes so tests run independently, in parallel, and stably on CI.

## 2. Why Are Helpers Both Necessary and Potentially Harmful?

An integration test often requires repetitive operations: creating customers, products, and inventory; starting PostgreSQL/Kafka; sending HTTP requests; reading databases; awaiting messages; deleting fixtures. Helpers centralize technical mechanics and reduce the number of places to update when schemas or protocols evolve.

However, poorly designed helpers obscure the **evidence** a test must provide. Example:

```java
@Test
void createsOrder() {
    orderHelper.runHappyPath();
}
```

Readers cannot tell what state `runHappyPath()` creates, what request it sends, which dependencies are real, where assertions happen, whether commits are checked, or whether errors are retried. If the helper silently adjusts input data to fit or catches exceptions to just log them, the test can pass even when the product is broken.

Conversely, tests without helpers often accumulate dozens of lines of repeated SQL, JSON, container setup, and polling loops; changing a schema or event format forces edits across numerous tests.

**Goal:** use helpers to hide **repetitive mechanics**, while keeping **key scenario semantics** directly inside the test.

| Must Remain Visible in the Test | Can Move into a Helper |
|---|---|
| Which SKU, initial stock, and request key are used | `INSERT` SQL statement seeding stock |
| Which endpoint/action is invoked, order quantity | JSON serialization, setting `Content-Type` |
| Whether HTTP `201` or `409` is expected | Using `MockMvc` and returning `MvcResult` |
| Expected order status and remaining stock | SQL query reading rows and mapping to a DTO |
| Whether outbox or broker is observed, max wait time | Consumer polling, correlation ID filtering, reading events |
| Business rule under verification | Dynamic container ports, migrations, stub lifecycle |

## 3. Principles of Transparent Helper Design

### 3.1. Each Helper Has One Easily Named Purpose

Good names describe **actual behavior**:

- `fixture.givenStock(sku, 5)`: creates stock preconditions.
- `api.createOrder(requestKey, sku, 2)`: triggers the request and **returns raw results**, including errors.
- `probe.findOrder(requestKey)`: reads persisted state only.
- `events.awaitEvent(eventId, timeout)`: observes an event by ID, with a test-chosen timeout.

Suspicious names:

- `prepareEverything()`, `executeScenario()`, `verifySuccess()`, or `handleAllErrors()`: unclear boundaries and actions.
- `createOrder()` inside a fixture that silently calls the production API and asserts `201`: mixes Given, When, and Then.
- `readOrder()` that inserts a sample row when none is found: observation alters the very thing being inspected.

### 3.2. Parameters and Return Values Must Expose Key Decisions

Avoid helpers that silently pick `quantity=1`, retry three times, wait 30 seconds, or enforce an expected status hidden from the test. Defaults are acceptable for safe technical mechanics; for business choices, pass explicit parameters.

```java
// Vague: amount, timeout, and expected status are hidden.
helpers.createPaymentSuccessfully();

// Expressive: test defines data and oracle.
var response = payments.createPayment(paymentKey, orderId, 125_000);
assertThat(response.status()).isEqualTo(201);
assertThat(paymentProbe.amountOf(paymentKey)).isEqualTo(125_000);
```

Client helpers should never ignore `4xx/5xx` responses by default, since many integration scenarios intentionally verify error paths.

### 3.3. Distinguish “Setting Up,” “Triggering,” and “Observing”

One helper may touch the database to **seed fixtures**, and another may touch the same database to **read outcomes**. These two actions differ fundamentally and belong in separate names and classes:

```mermaid
flowchart LR
    T[Test Given–When–Then] --> F[Fixture / Builder]
    T --> C[Triggering Client]
    T --> P[Read-Only Probe]
    F --> DB[(PostgreSQL)]
    C --> APP[Spring API + Service]
    APP --> DB
    APP --> O[(Outbox / Kafka)]
    P --> DB
    P --> O
    E[Environment / Spring TestContext] --> F
    E --> C
    E --> P
```

**Fixtures** establish Given. **Clients** trigger When across the chosen boundary. **Probes** supply data for Then. **Tests** decide PASS/FAIL. **Environment** provides real dependencies and repeatable lifecycles.

### 3.4. Do Not Turn Helpers into a “Secret Language”

An API like `scenario.withKnownUser().withAnySku().whenOkay().shouldBeGood()` looks terse, yet makes it hard to trace values or check what is actually simulated. Prefer plain business vocabulary with concrete parameters:

```java
String sku = fixture.newSku();
fixture.givenStock(sku, 5);
var response = api.createOrder(key, sku, 2);
assertThat(response.getResponse().getStatus()).isEqualTo(201);
assertThat(probe.available(sku)).isEqualTo(3);
```

Repeating a few key assertions is usually **better** than hiding expected values completely inside a complex DSL.

## 4. Choosing the Right Level of Reuse

Not every snippet appearing twice belongs in a `BaseIntegrationTest`. Before extracting, weigh:

| Situation | Recommended Approach | Why |
|---|---|---|
| Two tests both need a UUID | Small function or direct `UUID.randomUUID()` | Extra abstraction adds little value |
| Many tests seed the same complex-FK schema | `OrderFixture` or `CustomerFixture` | Centralizes seeding rules, eases migration updates |
| Many tests call the same endpoint | Thin `OrderApiClient` | Centralizes routes/headers/serialization |
| Many tests query the same table | `OrderProbe` with clear DTOs | Cuts repeated SQL while keeping assertions in tests |
| Many tests use real PostgreSQL | Shared `@TestConfiguration` / Testcontainers per boundary | Controls versions, ports, and lifecycles |
| Only one test uses a special data sequence | Private helper in that test or inline code | Easier to read than a single-caller shared API |
| Some tests need Kafka, others only need DB | Separate scope-specific support configurations | Avoids forcing every test to boot a broker |

**Extraction criterion:** helpers reduce repetition of *mechanics* without adding lookup hops to understand expected values. If modifying a helper unintentionally alters the semantics of unrelated tests, the reuse boundary is probably too broad.

## 5. Running Example: Testing Order Creation

### 5.1. Assumed Application Contract

Suppose a Spring Boot application behaves as follows:

1. `POST /orders` accepts `requestKey`, `sku`, and `quantity`.
2. If the SKU has stock, the service decrements inventory, creates an order in `PENDING_PAYMENT`, writes `OrderCreated` to the outbox within **the same PostgreSQL transaction**, and returns HTTP `201` with `orderId`.
3. If stock is insufficient, the API returns `409`, persists no order/outbox, and leaves stock unchanged.
4. `requestKey` is unique for order creation; retrying with the same key and payload produces no second effect.
5. A publisher can forward outbox events to Kafka asynchronously, which is **out of scope** for the API–database test below; in the test profile, the publisher is disabled via a mechanism the application genuinely supports.

Illustrative schema created by Flyway/Liquibase:

```sql
create table inventory (
    sku varchar(100) primary key,
    available int not null check (available >= 0)
);
create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity int not null check (quantity > 0),
    status varchar(40) not null
);
create table outbox_events (
    id uuid primary key,
    aggregate_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
```

This is an **illustrative assumed contract**, not a description of a concrete repository. Example classes and endpoints must be mapped to a real project before running. The goal is understanding helper design and verifying real interactions with JUnit, Spring TestContext, and Testcontainers.

### 5.2. Hard-to-Read Option: A Helper Doing Given, When, and Then

```java
@Test
void createOrder() throws Exception {
    helper.createDefaultOrderAndVerifyEverything();
}
```

Suppose this method seeds a product with stock 5, generates a random key, sends a request for quantity 2, `assert`s `201`, checks the database, clears all tables, and even retries on timeouts. From the test alone, a maintainer cannot tell:

- Why is quantity 2 and expected stock 3?
- Are database errors retried or reported immediately?
- Are assertions checking the committed outbox or Kafka consumer processing?
- If an out-of-stock case is added, might the helper silently take another happy path?

That is a telltale sign the helper **hid the behavior under guarantee**, despite making the test look short.

### 5.3. Code Layout by Responsibility

```text
src/test/java/com/example/orders/
  integration/
    CreateOrderIT.java
  support/
    environment/
      PostgresITConfiguration.java
    fixture/
      OrderFixture.java
    client/
      OrderApiClient.java
    probe/
      OrderProbe.java
src/test/resources/
  application-it.yml
```

This is a suggested layout. For small suites, helpers can be classes in the same package or private methods; creating every directory is optional. What matters is **responsibility** and how tests invoke them.

## 6. Environment Helper: Supply Dependencies, Never Scenario Data

With Spring Boot 3.1+ and `spring-boot-testcontainers`, a `@TestConfiguration` lets Spring manage the PostgreSQL container within the context lifecycle:

```java
// support/environment/PostgresITConfiguration.java
package com.example.orders.support.environment;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresITConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16.4-alpine");
    }
}
```

A test profile can enable migrations, validate schemas, and disable the illustrative app's publisher:

```yaml
# src/test/resources/application-it.yml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate

orders:
  outbox:
    publisher:
      enabled: false
```

The `orders.outbox.publisher.enabled` property is an **example**: the application must contain configuration code that actually reads it. If the app lacks support, choose another isolation strategy or run the real publisher/broker. Never assume an invented property stops background jobs.

With `@ServiceConnection`, connection details come from the container; avoid `localhost:5432` or production credentials in test files. With Spring TestContext caching, tying the container to the context lifecycle lowers the chance a cached context reuses a DataSource pointing at a stopped container from a prior class. Still, **data** must remain isolated, because sharing contexts/containers does not give each test an empty database.

**Never put request keys, `stock=5`, or expected statuses in environment config.** Those belong to individual scenarios in Given/Then.

## 7. Fixture Helper: Setting Up Given with Clear Ownership

Fixtures seed background data directly with SQL so tests avoid traversing the very order-creation path they are verifying:

```java
// support/fixture/OrderFixture.java
package com.example.orders.support.fixture;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderFixture {
    private final JdbcTemplate jdbc;

    public OrderFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String newSku() {
        return "sku-it-" + UUID.randomUUID();
    }

    public String newRequestKey() {
        return "req-it-" + UUID.randomUUID();
    }

    public void givenStock(String sku, int available) {
        jdbc.update("insert into inventory(sku, available) values (?, ?)",
                sku, available);
    }

    public void cleanup(String sku, String requestKey) {
        jdbc.update(
            "delete from outbox_events where aggregate_id in " +
            "(select id from orders where request_key = ?)", requestKey);
        jdbc.update("delete from orders where request_key = ?", requestKey);
        jdbc.update("delete from inventory where sku = ?", sku);
    }
}
```

Things this fixture **does not** do: call `POST /orders`, assert HTTP `201`, calculate expected remaining stock, delete all `orders`, or reuse a global `requestKey`.

Caveat to note: `cleanup` fits only **the illustrative schema and tests with no async workers operating on the same rows**. In schemas with multiple foreign-key tables, add deletion ordering, suitable transaction cleanup, or switch to isolated schemas/containers. Never `TRUNCATE` shared tables during parallel runs.

Keep `sku` and `requestKey` scoped to **each test instance/method**. Storing them in `static` mutable state risks collisions when JUnit runs in parallel.

## 8. Client Helper: Send Requests, Return Full Details to the Test

The client encapsulates HTTP plumbing without hiding statuses or asserting requests must succeed:

```java
// support/client/OrderApiClient.java
package com.example.orders.support.client;

import java.util.Map;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

public final class OrderApiClient {
    private final MockMvc mvc;
    private final ObjectMapper json;

    public OrderApiClient(MockMvc mvc, ObjectMapper json) {
        this.mvc = mvc;
        this.json = json;
    }

    public MvcResult createOrder(String key, String sku, int quantity)
            throws Exception {
        byte[] body = json.writeValueAsBytes(Map.of(
                "requestKey", key, "sku", sku, "quantity", quantity));
        return mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andReturn();
    }
}
```

Tests receive `MvcResult` so they can assert `201`, `409`, error codes, or bodies themselves. Mocking HTTP responses inside the client helper defeats the API → service → database integration goal. `MockMvc` exercises Spring MVC **without opening a network port**; when real HTTP sockets are the target, use `RANDOM_PORT` and an appropriate HTTP client.

Do not add default retries inside `createOrder`. For operations with side effects, silent retries can mask idempotency bugs and create extra orders. If testing retries, the test must explicitly express attempt counts and expected behavior.

## 9. Probe Helper: Read Real Outcomes Only

Probes query PostgreSQL to supply evidence for assertions. They do not seed data, invoke the app to “fix” state, or define expected values:

```java
// support/probe/OrderProbe.java
package com.example.orders.support.probe;

import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderProbe {
    private final JdbcTemplate jdbc;

    public OrderProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public long countByRequestKey(String key) {
        Long n = jdbc.queryForObject(
                "select count(*) from orders where request_key = ?",
                Long.class, key);
        return n.longValue();
    }

    public OrderRow findByRequestKey(String key) {
        return jdbc.queryForObject(
                "select id, sku, quantity, status from orders " +
                "where request_key = ?",
                (rs, row) -> new OrderRow(
                        rs.getString("id"),
                        rs.getString("sku"),
                        rs.getInt("quantity"),
                        rs.getString("status")),
                key);
    }

    public int available(String sku) {
        Integer n = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
        return n.intValue();
    }

    public long outboxCountFor(String orderId) {
        Long n = jdbc.queryForObject(
                "select count(*) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
                Long.class, orderId);
        return n.longValue();
    }

    public record OrderRow(
            String id, String sku, int quantity, String status) {}
}
```

Reading with `JdbcTemplate` keeps the oracle relatively independent of the repository used for writes. If specific JPA mappings require verification, add repository integration tests. For “no order exists”, call `countByRequestKey` and assert `0`; avoid relying on `findByRequestKey` throwing exceptions to infer state.

**Note on transactions:** `repository.save()` or `flush()` does not prove data committed. For tests verifying persistence/after-commit behavior, avoid wrapping the test in default `@Transactional` rollback; observe post-request state from an independent connection/transaction when necessary. HTTP or Kafka side effects on other threads/processes will not roll back simply because the test rolls back.

## 10. Test Case After Separating Helpers

The test reads top-to-bottom: Given data, When action, Then outcome. Key expectations appear **directly in the test method**:

```java
// integration/CreateOrderIT.java
package com.example.orders.integration;

import com.example.orders.support.client.OrderApiClient;
import com.example.orders.support.environment.PostgresITConfiguration;
import com.example.orders.support.fixture.OrderFixture;
import com.example.orders.support.probe.OrderProbe;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
@Import(PostgresITConfiguration.class)
class CreateOrderIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    private OrderFixture fixture;
    private OrderApiClient api;
    private OrderProbe probe;
    private String sku;
    private String key;

    @BeforeEach
    void setUp() {
        fixture = new OrderFixture(jdbc);
        api = new OrderApiClient(mvc, json);
        probe = new OrderProbe(jdbc);
        sku = fixture.newSku();
        key = fixture.newRequestKey();
    }

    @AfterEach
    void tearDown() {
        fixture.cleanup(sku, key);
    }

    @Test
    void validOrderCommitsOrderStockAndOutbox() throws Exception {
        // Given
        fixture.givenStock(sku, 5);

        // When
        var result = api.createOrder(key, sku, 2);

        // Then: the test itself states business expectations.
        assertThat(result.getResponse().getStatus()).isEqualTo(201);
        var body = json.readTree(result.getResponse().getContentAsByteArray());
        String orderId = body.path("orderId").asText();
        assertThat(orderId).isNotBlank();
        assertThat(body.path("status").asText())
                .isEqualTo("PENDING_PAYMENT");

        assertThat(probe.countByRequestKey(key)).isEqualTo(1);
        var saved = probe.findByRequestKey(key);
        assertThat(saved.id()).isEqualTo(orderId);
        assertThat(saved.sku()).isEqualTo(sku);
        assertThat(saved.quantity()).isEqualTo(2);
        assertThat(saved.status()).isEqualTo("PENDING_PAYMENT");
        assertThat(probe.available(sku)).isEqualTo(3);
        assertThat(probe.outboxCountFor(orderId)).isEqualTo(1);
    }

    @Test
    void insufficientStockDoesNotPersistOrder() throws Exception {
        // Given
        fixture.givenStock(sku, 1);

        // When
        var result = api.createOrder(key, sku, 2);

        // Then: intentional error, not swallowed by client helper.
        assertThat(result.getResponse().getStatus()).isEqualTo(409);
        assertThat(probe.countByRequestKey(key)).isZero();
        assertThat(probe.available(sku)).isEqualTo(1);
    }
}
```

When you need to assert **no outbox event** on a rejected request, the event or outbox must carry a correlation key queryable by that rejected request. You cannot reliably verify this by querying the outbox by `orderId` when no order ID exists. Counting total events across a shared database can also pick up events from other tests. If the schema lacks traceability, document the observation limitation and add a correlation ID as system requirements allow.

This is a **well-structured template** tied to an illustrative app, not a test already executed against this repository. With real security enabled, the client must also attach matching authentication; with an active outbox publisher, adapt observation or intentionally isolate the publisher.

## 11. Helpers for Messaging and HTTP Dependencies

### 11.1. For Kafka: Helpers Return Events for Tests to Assert

Integration tests with a real broker typically need:

- `EventFixture`: constructs events with `eventId`, `orderId`, version, correlation ID, and targeted valid/invalid payloads.
- `KafkaTestClient`: publishes/subscribes with dedicated topics, serializers, and consumer groups; manages offsets and lifecycle.
- `EventProbe`: polls messages by key with a timeout, returning observed events; when verifying consumer side effects, queries the downstream database.

A clear helper API:

```java
Duration timeout = Duration.ofSeconds(10);
OrderCreated event = eventProbe.awaitOrderCreated(orderId, timeout);

assertThat(event.orderId()).isEqualTo(orderId);
assertThat(event.eventVersion()).isEqualTo(1);
```

The `awaitOrderCreated` helper is a **custom contract to implement**, not a built-in Kafka/Testcontainers method. It must avoid dropping messages during polling, bound timeouts, and surface useful failure context (topic, key, offset, correlation ID). The test decides wait limits and required fields.

Avoid:

```java
// Hides verification milestones and timeouts; one helper does everything.
kafkaHelper.publishWaitConsumeAndVerifyEverything();
```

**Distinguish observation milestones:** committed outbox row, broker receipt, and consumer completion are three distinct outcomes. A probe reading the broker does not prove the downstream database updated payment state. Under at-least-once delivery, duplicate messages can arrive; the critical criterion is usually **one business effect** after duplicate handling, not claiming the broker physically delivered once.

### 11.2. For HTTP Stubs: Shared Lifecycle, Per-Case Responses

Suppose `OrderService` calls an HTTP Inventory API. Place WireMock server initialization and dynamic port wiring in the environment, while `200`, `404`, `429`, `503`, or timeout responses belong to individual scenarios:

```java
// Snippet: wireMock is initialized and base URL injected before tests.
wireMock.stubFor(get(urlEqualTo("/stock/" + sku))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"error\":\"UNAVAILABLE\"}")));

var response = api.createOrder(key, sku, 2);
assertThat(response.getResponse().getStatus()).isEqualTo(503);
assertThat(probe.countByRequestKey(key)).isZero();
```

This is an illustrative snippet, omitting initialization, mapping resets, imports, and retry config. With HTTP stubs, ensure each test gets isolated stub state or timely resets. Never let a helper turn `503` into `200` just to “reduce flakiness”. When testing retries, attempt counts and time limits must be observable expectations in the test.

**Evidence boundary:** stubs prove the HTTP client reacts properly to simulated responses. They do not prove the external provider remains compatible; contract verification or dedicated provider tests handle that.

## 12. When Can Assertions Live Inside Helpers?

The “assertions in tests” principle does not prohibit all assertion helpers. When a rule is **stable, repetitive, and named with full clarity**, extracting it can be sensible:

```java
assertOrderPersisted(
        probe.findByRequestKey(key),
        orderId, sku, 2, "PENDING_PAYMENT");
```

However, such helpers must stay transparent about what they check. Never name one `assertEverythingOkay()` while quietly verifying inventory, Kafka, and payments. An alternative is keeping key assertions directly in the test and encapsulating only data-reading mechanics inside `probe`; that approach is often easier to maintain as expected values vary across cases.

| Assertion Helper Pattern | Assessment | Condition |
|---|---|---|
| `assertThatOrderRowMatches(actual, expected)` | Acceptable | `expected` is visible in test; failure message names mismatched fields |
| `assertApiContract(response, 201, expectedStatus)` | Acceptable | Hides no other expectations; helpful when contract repeats widely |
| `assertHappyPath()` | Avoid | Unclear which fields are verified or what values are expected |
| `verifySystemIsHealthy()` after creating an order | Insufficient | Health/liveness does not prove business state |
| Helper catching exceptions and only logging | Defeats test purpose | Lets tests pass when critical interactions failed |

A good assertion helper **explains failures**; a harmful one erases the trail of **why a test passed or failed**.

## 13. Operational Rules: Lifecycle, Isolation, Errors, and CI

### 13.1. Shared Data Is a Bigger Risk Than Shared Code

Sharing helpers and a database container can be safe if each test uses its own `sku`, `requestKey`, and `eventId`. Sharing **mutable state** across tests easily triggers intermittent failures:

| Hazard | Impact | Mitigation |
|---|---|---|
| `static String currentOrderId` overwritten by another test | Assertions inspect another test's order | Keep IDs inside method/test instances |
| Helper holding shared mutable `currentResponse` | Race under parallel execution | Return responses to caller; store no globals |
| Table-wide cleanup | Other tests lose their fixtures | Clean up by owner keys or isolate schemas/containers |
| Spring TestContext cache holding connections to stopped containers | Intermittent failures across classes | Align container lifecycle with context lifecycle |
| Consumers sharing old group/offset | Reading stale messages or skipping messages | Unique groups/offsets and correlation IDs |
| Helpers with fixed sleeps | Flaky under CI load | Condition polling with finite timeouts |
| Helpers mutating Spring runtime config | Subsequent tests affected | Separate profiles/contexts when genuinely needed; limit `@DirtiesContext` |

Never treat `@Transactional` on a test as a universal cleanup mechanism: requests on other server threads or published messages will not roll back with the test transaction. When verifying commit/after-commit behavior, inspect from an independent transaction or completed boundary.

### 13.2. Helpers Must Never Obscure Failure Causes

A shared helper class should:

1. Propagate original exceptions or report contextual errors (request key, topic, SQL operation) instead of catching and ignoring.
2. Return raw responses/errors or rich DTOs so tests can assert error paths.
3. For polling, include correlation IDs, consumed message counts, and diagnostic details on timeout; never wait indefinitely.
4. Never automatically retry order-creation or payment actions unless the test is **intentionally verifying retry behavior**.
5. Never log sensitive data, tokens, or passwords when adding debug details.

Example to avoid:

```java
try {
    api.createOrder(key, sku, 2);
} catch (Exception e) {
    System.out.println("Request failed, continuing...");
}
```

Afterward, the test can continue and pass without ever checking the request outcome. If failure is part of the scenario, capture the real response and assert the error; otherwise, let the exception fail the test.

### 13.3. Shared Helpers Need Clear Contracts and Owners

In multi-team repositories, shared helpers should have:

- **Discoverable names and responsibilities**; minimal public APIs and brief notes on side effects.
- **Caller examples** for normal and error paths; warnings whenever a helper seeds or deletes data.
- **Compatible evolution:** when schemas/test protocols change, update probes/fixtures alongside affected tests; never silently tweak expected statuses inside helpers just to keep the suite green.
- **Sensible package/module boundaries:** Kafka helpers live near messaging tests; API helpers live near features; only truly common configuration is shared broadly.
- **Designated owners** maintaining helpers when migrations, message schemas, container images, or Spring Boot versions change.

You do not need dedicated unit tests for every one-line helper method. Complex helpers carrying their own risks (such as lossless Kafka polling, FK-ordered cleanup, clock simulation, and fault injection) may warrant targeted tests or deliberate verification in the suite to catch test-tooling bugs.

## 14. Process for Refactoring Obscuring Helpers

Suppose you start from:

```java
@Test
void retriesDoNotDuplicateOrders() {
    orderHelper.runIdempotencyScenario();
}
```

Refactor step by step:

1. **Read the helper implementation and callers** to identify Given, When, and Then steps; note hidden retries, transactions, and cleanup.
2. **Extract key inputs** into parameters or local test variables: `requestKey`, SKU, quantity, send count.
3. **Separate side effects:** seeding in fixtures, requests in clients, queries in probes; keep assertions in tests.
4. **Preserve contract meaning:** sending the same key twice commits one order, decrements stock once, and returns the same `orderId`.
5. **Delete the superseded path** once all callers migrate and related suites pass; avoid keeping two nearly identical helpers with different hidden defaults.

A much clearer version:

```java
String sku = fixture.newSku();
String key = fixture.newRequestKey();
fixture.givenStock(sku, 5);

var first = api.createOrder(key, sku, 2);
var second = api.createOrder(key, sku, 2);

assertThat(first.getResponse().getStatus()).isEqualTo(201);
// Assumes idempotency contract returns 200 on redelivery.
assertThat(second.getResponse().getStatus()).isEqualTo(200);
String id1 = json.readTree(first.getResponse().getContentAsString())
        .path("orderId").asText();
String id2 = json.readTree(second.getResponse().getContentAsString())
        .path("orderId").asText();
assertThat(id2).isEqualTo(id1);
assertThat(probe.countByRequestKey(key)).isEqualTo(1);
assertThat(probe.available(sku)).isEqualTo(3);
assertThat(probe.outboxCountFor(id1)).isEqualTo(1);
```

Returning `200` on resend is an **illustrative convention**, not a mandatory HTTP rule for all idempotent APIs. If your product returns `201` or `202` on retry per contract, assert that value. In a real test, place this snippet within a scoped setup with cleanup and configuration like `CreateOrderIT` above.

What matters is not having the fewest lines, but enabling a reviewer to trace **requirement → action → assertion** directly.

## 15. Self-Practice Exercise

**Context:** `PaymentService` calls an HTTP Order API to verify `orderId`, saves a payment in PostgreSQL, and writes `PaymentRequested` to the outbox. A `PaymentHelper` class currently exposes `setupAndPay()`, `verifyHappyPath()`, `retryUntilSuccess()`, and `clearDatabase()`.

**Task:** redesign helpers so the following two tests read clearly:

1. **Valid order:** Order API stub returns `200`; send payment POST; API returns contract success code; one payment row exists with `amount=125000` and one outbox event linked to `paymentId`.
2. **Order API timeout:** stub simulates timeout; API returns agreed error/fallback; no new payment or outbox row is created; retry attempts do not exceed configured limit.

Classify each responsibility:

| Component | What It Should Do |
|---|---|
| `PaymentFixture` | Generate `paymentKey`, create required test-owned customer/order data |
| `OrderApiStub` | Configure `200`, timeouts, and record requests; reset state per test |
| `PaymentApiClient` | Send payment POST, return full HTTP response |
| `PaymentProbe` | Read-only query of committed payments/outbox using test keys |
| `PaymentITEnvironment` | Provide PostgreSQL Testcontainers, HTTP stub port, and Spring config |
| `PaymentCreationIT` | Select Given/When, assert status, payment row, event, retries, and absence of side effects |

**Open question:** When is adding a helper `assertNoPaymentWasCreated()` reasonable? A strong answer specifies which tables/effects the helper may inspect, who supplies the query key, whether it accidentally cleans up data, and whether expectations remain easily visible from the test.

## 16. Checklist Before Accepting a Shared Helper

- [ ] Helper name accurately states what it does without hiding multiple Given–When–Then stages in one call.
- [ ] Tests still display key input data, business actions, and expected values.
- [ ] Fixtures create and clean up only **test-owned** data without fabricating observed outcomes.
- [ ] Clients return both successes and errors; never swallow exceptions, alter statuses, or auto-retry unexpectedly.
- [ ] Probes are purely read-only, query by correlation key, and do not assume an exclusively owned database.
- [ ] Assertion helpers (if any) have explicit names, explicit parameters, and diagnosable failure messages.
- [ ] PostgreSQL/Kafka/WireMock lifecycles, dynamic ports, Spring contexts, and timeouts are controlled.
- [ ] No shared `static` mutable state causes cross-test races.
- [ ] Tests pass singly, on reruns, and in suites/CI under supported parallelism.
- [ ] Modifying a helper does not silently change the business contract expected by multiple tests.

## 17. Summary

Good shared helpers keep tests focused on behavior without obscuring test evidence. In integration testing, **separate fixtures to build Given, clients to trigger When, probes to observe Then, and environments to manage real dependencies**. Keep business values, expected statuses, committed states, and asynchronous effects clearly visible in the test. When helpers stay small with explicit lifecycles and side effects, JUnit/Spring/Testcontainers suites become easier to read, easier to change, less order-dependent, and far more trustworthy in CI.
