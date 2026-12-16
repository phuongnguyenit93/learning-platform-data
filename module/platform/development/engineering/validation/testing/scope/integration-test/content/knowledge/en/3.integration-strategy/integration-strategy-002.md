# Incremental Integration by Dependency and Business Capability

In a system with APIs, services, databases, message brokers, and external services, components may pass isolated tests yet still fail when combined: SQL incompatible with the database, a service calling an HTTP contract incorrectly, events sent before a transaction commits, or a consumer processing duplicates. If you wait until every component is “completely done” before wiring the whole system together, the development team has to diagnose too many causes at once.

**Incremental integration** is the practice of bringing groups of components onto a real execution path one step at a time, verifying the newly connected boundary, and keeping already-verified paths stable before expanding further. Two useful principles are:

1. **By dependency:** connect starting from the components or contracts that others depend on, so each step rests on a relatively stable foundation.
2. **By business capability:** select high-value or high-risk flows (order creation, inventory reservation, payment) and complete thin slices with observable outcomes rather than just “finishing” technical layers.

This lesson belongs to the **Integration Strategy** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. Its goal is to design an integration sequence and test real interactions across API, service, database, messaging, and external dependencies; and to practice organizing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so the integration suite remains stable in CI.

## 1. Why Do We Need an Incremental Strategy?

Suppose a team builds an ordering service. The API receives requests, the service creates an order in PostgreSQL, calls a payment service, and publishes an event for the warehouse. Each component already has unit tests. At the end of the sprint, the team turns on all connections at once and hits failures: duplicate orders are created, payment reports success while the DB rolls back, the broker receives messages missing fields, and the warehouse cannot process them.

With **big-bang integration**, a single red test has many possible causes. With an incremental approach, the team could have verified API → service → DB in one step, HTTP payment in another, and publish/consume in the next. The fault search space is smaller, and fixes tie directly to the change just introduced.

| Criterion | Big-Bang Integration | Incremental Integration |
|---|---|---|
| When cross-component defects appear | Usually late | As soon as a boundary is connected |
| Fault localization capability | Hard because many components change simultaneously | Better when each step has a clear verified state |
| Business value during construction | Easy to end up with only “components finished” | Can have small end-to-end flows working early |
| Upfront effort | Little need to plan an integration path | Requires mapping dependencies, defining contracts and fixtures |
| Risk of CI derailment | Prone to exploding at the final assembly batch | Detected and handled batch by batch |

Incremental does not automatically guarantee quality. If each batch only adds another mock without testing real boundaries, the suite can stay green while interaction bugs remain undetected.

## 2. Two Selection Axes: Dependency and Business Capability

### 2.1. Dependency Is the “What Is Needed to Run Correctly?” Relationship

A dependency can be:

- **Execution:** `CheckoutService` calls `OrderRepository` and `PaymentGateway`.
- **Data:** orders require the `orders` table, constraints, and migrations.
- **Contract:** the producer emits events matching a schema the consumer understands.
- **Infrastructure:** publish/consume requires a broker, topic/queue, and connection config.
- **Timing:** publishing an event after the order commits or after the outbox has been durably written.

A dependency graph highlights technical blockers; it does not necessarily tell you which flow should be prioritized from a business standpoint.

```mermaid
flowchart LR
    HTTP["Order API"] --> APP["Checkout application service"]
    APP --> ORD["OrderRepository"]
    ORD --> DB[("PostgreSQL")]
    APP --> PAY["Payment gateway port"]
    PAY --> EXT["External payment HTTP"]
    APP --> OUT["Outbox writer"]
    OUT --> DB
    OUT --> PUB["Outbox publisher"]
    PUB --> MQ[("Message broker")]
    MQ --> CON["Inventory consumer"]
    CON --> INV["Inventory database"]
```

In this example, arrows show that a component **depends on or interacts with** the downstream component; they do not necessarily represent chronological order. In an outbox-based implementation, `Outbox publisher` reads committed outbox data and sends it to the broker; the service does not need to directly publish a message before the order-saving transaction completes.

Distinguish two kinds of dependencies:

| Type | Meaning | How to Handle Before Integration |
|---|---|---|
| **Mandatory to preserve behavior** | Without it, the expected outcome cannot be proven | Stand up the real implementation or establish a verifiable contract |
| **Controllably substitutable** | Outside the goal of the current test | Use a stub/fake at the boundary and explicitly note the verification limit |

For example, to prove PostgreSQL records orders with proper constraints, you must use a production-compatible database; the payment provider can be replaced with an HTTP stub if the test is not verifying the actual provider contract. To test publish/consume, the broker must be brought onto the real execution path.

### 2.2. Business Capability Is an Outcome Observable by Users

A **business capability** can be:

- Creating an order with one item and receiving an order ID.
- Resending the same idempotency key without creating a duplicate order.
- Receiving a payment decline and keeping order status consistent.
- Sending an inventory reservation request and getting a reserved or insufficient-stock status.
- Canceling an order, emitting an event, and releasing reserved quantities.

These capabilities can cut across multiple layers. Thus, “repository integrated” is a technical milestone, whereas “a user can create an order and read it back” is a business-meaningful milestone.

A small **vertical slice** can still include a real API, service, and database. When real payment is not yet available, an HTTP stub satisfying the agreed contract can be used to establish the flow first, then capabilities are expanded according to risk.

### 2.3. How to Combine Both Axes

Dependencies determine the **prerequisites** for a slice to work; business capabilities determine **what is worth prioritizing**. You do not have to finish the entire database layer, then the entire service layer, then the entire controller layer.

A practical rule:

1. Pick a valuable, small-scoped business outcome.
2. Trace the minimal path through the dependencies needed to achieve that outcome.
3. Mark which boundaries must use real components to catch the target bugs.
4. Integrate that path and run tests with observable assertions.
5. Expand to the next dependency or business scenario; keep previous steps regression-free.

## 3. Choosing Integration Order: More Than Just Sorting a Graph

### 3.1. Dependency Graphs and Topological Order

For an acyclic graph (DAG), **topological ordering** can find an order in which required dependencies are prepared before the components that use them.

Example:

```text
PostgreSQL + migration
         ↓
    OrderRepository
         ↓
    CheckoutService
         ↓
        Order API
```

That is a sensible order for standing up the persistence foundation, yet **you should not wait until the end to run HTTP → service → DB tests**. As soon as a minimal complete path exists, test that entire path.

Real systems often have mutual interactions—for example, service A emits events to B, and B calls back to A. This is a **system-level cycle** that cannot be forced cleanly into a simple topological order. When encountering a cycle:

- Define clear contracts at each boundary (OpenAPI, event schema, DTO).
- Break steps into small units around ports/interfaces or event contracts.
- Use stubs for unready dependencies, while scheduling replacement with real interactions.
- Guard against looping synchronous callbacks, circular Spring bean dependencies, and transactions held open across network calls.

Cyclically dependent components can be grouped into a cluster to plan how each contract and the cluster as a whole are verified. **Do not use topological ordering as an excuse to postpone real integration testing.**

### 3.2. Risk-Based Slice Selection Matrix

For multiple business capabilities awaiting integration, evaluate together as a team:

| Question | Signals High Priority |
|---|---|
| If a bug happens, who is impacted? | Money loss, lost orders, data exposure, inventory drift |
| Which boundary is new or never run for real? | New payment gateway, new broker, complex migration |
| Is unit testing enough to catch defects? | Not enough when real constraints, transactions, HTTP, or broker are needed |
| Do multiple teams depend on this contract? | Event schema with many consumers, public API |
| Is the outcome small enough to complete and prove? | Has a concrete output that can be observed and verified |

**Priority ≠ dependency count.** A “failed payment must not mark the order paid” flow may need testing earlier than an order listing feature, even though its path is more complex.

There is no need for false-precision scoring. When scheduling, a table with **high / medium / low** ratings, along with rationale and an owner for each boundary, is usually enough to make decisions.

## 4. A Sample Integration Roadmap for an Ordering Service

Suppose the first release scope is order creation, payment, and inventory reservation. The following batches illustrate moving from technical foundation to business value:

| Batch | Capability Achieved | Newly Connected Real Dependencies | Mandatory Assertions | What Is Not Yet Proven |
|---|---|---|---|---|
| **0 — Foundation** | Application starts against test database | PostgreSQL Testcontainers, schema migrations, datasource | Context starts; migrations/constraints valid | HTTP, ordering business logic |
| **1 — Order creation** | `POST /orders` creates order and `GET /orders/{id}` reads it back | Controller, service, repository, PostgreSQL | HTTP status/body; record committed and readable | Payment, message broker |
| **2 — Payment processing** | Order updates correctly on payment accept/decline/timeout | Real HTTP client with payment stub over socket | URL/body/headers, retry count, persisted state | Real compatibility with provider sandbox |
| **3 — Event emission** | Committed order produces valid `OrderCreated` schema | Outbox + publisher, broker container | Event reaches broker after commit; no event for rolled-back tx | Warehouse consumer business logic |
| **4 — Inventory reservation** | Consumer reserves stock from event | Consumer, inventory persistence, broker | Reservation record exists; duplicates and retries handled | Production deployment config |
| **5 — Cross-service flow** | Can create order, receive payment outcome, reserve stock | Full required chain in test environment | Final state, correlation ID, behavior when a step fails | Production load profile and all external edge cases |

Batch 0 is a technical prerequisite, not a multi-week separate project. It can be completed in the same change as Batch 1. Batches in the table also do not have to correspond one-to-one with sprints; they are **checkpoints with verifiable outcomes**.

### 4.1. Batch 1: Minimal Path API → Service → PostgreSQL

```mermaid
sequenceDiagram
    participant C as Client/Test
    participant API as OrderController
    participant S as OrderService
    participant DB as PostgreSQL
    C->>API: POST /orders
    API->>S: createOrder(command)
    S->>DB: INSERT order + items
    DB-->>S: Commit succeeded
    S-->>API: orderId, CREATED
    API-->>C: HTTP 201 + orderId
    C->>API: GET /orders/{id}
    API->>DB: Read saved order
    DB-->>API: Order
    API-->>C: HTTP 200 + CREATED status
```

**Completion criteria:** API returns the right response, record is committed, schema is migrated, and the test runs from a clean database state in CI. This path must be kept as a regression test when adding payment and messaging.

At this stage, temporary adapters can be used for unintegrated systems, but adapters must be injected at clear boundaries (`PaymentGateway` / `EventPublisher`), not via “test mode” conditionals scattered through business logic.

### 4.2. Batch 2: Connecting HTTP Payment Without Relying on a Real Provider

Add a real HTTP client implementation pointing to an HTTP stub (e.g., WireMock). Minimum checks:

- Request includes correlation/idempotency key and body per contract.
- Success, decline, HTTP `503`, and timeout map to intended business states.
- Retries are bounded and do not loop endlessly to create duplicate transactions.
- When DB persistence fails, the design defines how discrepancies between payment and order are handled (if consistency is required, compensation or a pending reconciliation state is needed).

Tests with a stub verify the application’s HTTP behavior, **not** that the real provider accepts every field. Add contract checks or controlled sandbox tests before release.

### 4.3. Batch 3: Connecting Messaging at the Transaction Boundary

If `OrderCreated` is published right before the DB commit and the commit subsequently fails, consumers may receive an event for a nonexistent order. If published after commit via a plain network call, a gap exists: the DB committed, yet the broker never received the message due to a network drop.

A common way to reduce lost-event risk is **transactional outbox**: write the order record and the outbox record in the same database transaction; a publisher reads committed outbox rows and sends them to the broker.

```mermaid
sequenceDiagram
    participant API as Checkout API
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant MQ as Broker
    API->>DB: BEGIN, INSERT order + outbox row
    alt DB commit succeeds
        DB-->>API: COMMIT
        P->>DB: Read committed outbox
        DB-->>P: Pending event
        P->>MQ: Publish OrderCreated
        MQ-->>P: Ack
        P->>DB: Mark published
    else DB rollback
        DB-->>API: ROLLBACK
        Note over P,MQ: No committed outbox row to publish
    end
```

Outbox typically provides the basis for **at-least-once delivery**. The publisher can replay an event if an ack is lost or it crashes between publishing and marking published, so the consumer needs idempotency. Do not promise “exactly once” just because an outbox exists; end-to-end semantics also depend on the broker, consumer transactions, and duplicate message handling.

**Completion criteria:** for a committed transaction, a valid event eventually reaches the broker; on rollback, no committed outbox record exists; when publishing is interrupted, the system retries without corrupting business data.

### 4.4. Batches 4–5: Bringing the Real Consumer into Inventory Reservation

Start with a valid-schema event published through the real broker and verify the consumer creates one reservation. Then expand cases:

1. Event delivered twice: does not create two reservations.
2. Insufficient stock: transitions to the appropriate business state without negative inventory.
3. Consumer restarts: follows agreed ack/retry rules.
4. Downstream service fails: follows a clear retry, dead-letter, or compensation path.

Once the chain is complete, write a few **deliberate end-to-end tests** proving the create order → payment → reserve stock flow. Do not duplicate every combination of edge cases from lower layers into the end-to-end suite; edge cases belong mostly at the integration layer closest to the failing boundary.

## 5. Combining Top-Down, Bottom-Up, and Vertical Slices

| Approach | Where It Starts | Advantages | Limitations |
|---|---|---|---|
| **Bottom-up** | Infrastructure / repositories / low-level adapters | Catches migration, SQL, and connection bugs early; stable base | May lack observable business flows early on |
| **Top-down** | API or user entry point | Validates client-facing contracts and behavior early | Needs stubs for missing adapters; easy to over-trust mocks |
| **Sandwich / hybrid** | Both sides progress and join at services | Parallelizes API and infrastructure work | Requires effort to manage contracts and seams |
| **Vertical slice** | A small business capability across layers | Early end-to-end value, clear acceptance criteria | Requires choosing a small enough slice and minimal dependencies |

For a Spring Boot application with multiple dependencies, a good fit is often **vertical-slice hybrid**: prepare the required foundational dependencies, then push a small capability through API → service → persistence; payment and messaging branches are wired in according to risk. This is a context-dependent choice, not a fixed rule.

### 5.1. Contract Before Implementation When Waiting on Other Teams

When the Payment team and Checkout team work in parallel, agree on the contract first:

```yaml
# Illustrative minimal event contract, not a complete schema.
eventType: OrderCreated
schemaVersion: 1
eventId: "uuid"
orderId: "uuid"
occurredAt: "2026-01-01T00:00:00Z"
items:
  - sku: "book-01"
    quantity: 2
```

Before integrating the broker, producer tests can verify the serializer outputs the right fields; consumer tests can use fixtures matching this contract. When wiring for real, run publish/consume tests to prove both read the same format. Also establish schema compatibility rules for adding, renaming, or removing fields.

Contract tests do not replace integration tests. They check **what both sides pledge to say to each other**; integration tests check **that they actually talk successfully in a live running environment**.

## 6. Designing Tests per Batch with JUnit and Spring TestContext

### 6.1. Batch 1 Test Example with PostgreSQL Testcontainers

The following snippet illustrates testing a small capability: creating an order via Spring MVC, then reading persisted data from PostgreSQL. It assumes the application has `POST /orders` accepting `customerId` and `sku` and returning `id`; has an `OrderRepository` bean; and the service does not yet need real payment/broker at this stage. Domain names and configuration are adapted to the specific application.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class CreateOrderSliceIT {

    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @BeforeEach
    void cleanup() {
        // Illustrative only when orders table has no dependent rows.
        // Real schemas require appropriate cleanup or isolation.
        orders.deleteAll();
    }

    @Test
    void createsOrderThroughApiAndPersistsIt() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String body = """
            {"customerId":"%s","sku":"book-01","quantity":1}
            """.formatted(customerId);

        var result = mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        // Verify result after request processing, via real repository.
        assertThat(orders.findById(UUID.fromString(id))).isPresent();
    }
}
```

**Key points to understand:**

- `@SpringBootTest` initializes the Spring application context; `@AutoConfigureMockMvc` runs through the Spring MVC stack in the same process and does not test the application’s TCP networking.
- `@Testcontainers` and `@Container` run one PostgreSQL container for the test class; `@DynamicPropertySource` injects the dynamic JDBC URL into Spring TestContext.
- The test reads the entity from the real DB to prove an additional part of the integration path beyond the HTTP status.
- Do not annotate this test with `@Transactional` if the goal is to verify commit behavior and read data after API handling; under some configurations, test rollback can mask commit failures.
- The example assumes `OrderRepository` uses `UUID` IDs, the schema is migrated, the application has the JSON contract, and unnecessary adapters are suitably configured. PostgreSQL JDBC driver and Spring Test, JUnit Jupiter, and Testcontainers dependencies are needed at test runtime; the code is a learning skeleton and cannot run standalone without the application domain.

A `findById` assertion illustrates persistence, while a production test should also verify customer ID, items, status, constraints, and transactions per acceptance criteria.

### 6.2. A Batch 2 Test Should Check the HTTP Boundary, Not Just Method Mocks

When the Payment API returns `503`, the goal is not to prove `PaymentGateway` was invoked once, but to check that the HTTP client builds the right request, retries within bounds, and keeps order status consistent.

Given–When–Then example:

```gherkin
Given HTTP payment stub returns 503 twice then 200
  And a PENDING_PAYMENT order is persisted in PostgreSQL
When  checkout service requests payment processing
Then  stub receives request with expected path, idempotency header, and body
  And invocation count does not exceed retry policy
  And order status reflects the final outcome per contract
```

WireMock/MockWebServer can be used for the HTTP stub alongside a PostgreSQL container when transactions and committed state must be observed. Do not call a real provider on every PR; still maintain a mechanism to verify compatibility against a sandbox/provider when appropriate.

### 6.3. Batches 3–4 Need Time-Bounded Asynchronous Assertions

A successful consumer test must observe **processed state**, not just verify that the producer called `send`:

```java
// Illustrative; requires Awaitility and a dedicated fixture for orderId.
publishOrderCreated(orderId);

await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(reservationRepository.findByOrderId(orderId))
            .isPresent()
    );
```

Do not use `Thread.sleep(5000)` followed by an immediate check: it is both slow when processing is fast and prone to flakiness when CI is slow. Timeouts should be based on CI measurements; upon expiration, logs should identify `orderId`, `eventId`, consumer group, and related exceptions.

To test duplicate events, publish the **same event ID** twice and confirm only one business side effect occurs. To test rollback, intentionally fail the order-writing transaction and ensure no corresponding event is emitted from a committed outbox.

## 7. Fixtures and Data Isolation as Each Batch Expands

Incremental integration only works if older tests continue running reliably. When introducing a broker, consumer, or payment, shared data can cause Batch 1 tests to become order-dependent.

| Source of Interference | Appropriate Solution |
|---|---|
| Two tests share the same order ID or idempotency key | Use per-test UUIDs / correlation IDs |
| Test A leaves an order behind, Test B counts the whole table | Ordered cleanup or isolated database/schema; assert on test-owned data |
| Consumer still running when test ends | Wait for final condition; isolate topic/consumer group or correlation ID |
| Test rollback does not undo published messages | Clean up side effects separately; avoid assuming DB rollback cancels events |
| Migrations/test data differ between local and CI | Same database engine/version, standard migrations, reproducible setup |
| Parallel test classes clobber static fixtures | Avoid mutable global state; limit parallelism if isolation is incomplete |

**Pick the right transaction boundary:** requests sent to a `RANDOM_PORT` server or consumers running on separate threads/transactions do not automatically join the test method’s rollback. Even with `MockMvc`, check specific transaction propagation; do not slap `@Transactional` onto tests mechanically when you want to observe real commits.

Prefer simple fixtures expressing business intent:

```text
Given:
  customer = unique(testRunId)
  item = book-01 (stock = 3)
  idempotencyKey = unique(testRunId)
When:
  POST /orders, quantity = 2
Then:
  exactly one order is persisted
  status = CREATED
  item quantity = 2
```

For broker tests, fixtures should include both `eventId` and `correlationId` to trace across producer, consumer, and database. Every expansion batch must verify old data can be cleaned up without depending on side effects from other tests.

## 8. Quality Gates After Each Integration Step

Do not wait until the final batch to define “done.” Each step should have an **integration gate** with these questions:

1. **Contract:** are request/response or event schemas at the new boundary verified?
2. **Behavior:** do tests assert observable business outcomes (HTTP, committed state, processed event)?
3. **Failure path:** is there at least one critical failure scenario at the new boundary (timeout, constraint, retry, duplicate, rollback)?
4. **Isolation:** are tests stable when run alone, re-run, and run alongside the suite?
5. **Diagnostics:** when a test turns red, are order ID, request ID, event ID, and logs sufficient to narrow down the cause?
6. **CI:** do dependencies spin up automatically without manual edits, and without production data or real secrets?

A batch is considered complete when the criteria **relevant to that batch itself** are satisfied. Not every batch needs Kafka running, payment sandbox calls, or the full set of microservices booted.

### 8.1. Placing Tests in CI by Feedback Speed

An example structure suitable for many teams:

| CI Tier | When Run | Content | Purpose |
|---|---|---|---|
| **Fast feedback** | Every push/PR | Unit, slice, lightweight contract adapter tests | Catch code and API defects quickly |
| **Integration gate** | Every PR or sensitive PRs | PostgreSQL Testcontainers; broker tests for critical flows | Block interaction bugs and regressions in integrated slices |
| **Expanded integration** | Scheduled / pre-release | Multi-service combinations, failure injection, retry/duplicate | Catch coordination defects and hard scenarios |
| **Deployment smoke** | Post-deploy | Selected core flows through real deployment config | Catch environment and connection path errors |

Depending on flow criticality, teams may run broker tests on every PR, while measuring startup time, p95 suite duration, flaky rate, and rerun frequency. If CI slows down, shrink contexts, leverage Spring TestContext caching and fixtures, and optimize container counts and test scope before sacrificing real boundaries that need verification.

JUnit 5 tags such as `@Tag("integration")` and `@Tag("external-contract")` can be attached and wired into Maven/Gradle/CI to select appropriate groups. Annotations themselves do not orchestrate the pipeline.

## 9. Common Mistakes in Incremental Integration

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Finishing technical packages separately and waiting until the end to connect API to DB | No cross-layer flow exists; bugs surface only at the end | Pick a small vertical slice and get it into CI early |
| Mocking every dependency until release day | Tests verify team assumptions instead of real protocols | Replace mocks with DB/broker/HTTP stubs at risky boundaries |
| Booting every service and broker for every test | Slow suite, hard to isolate faults | Each batch uses only relevant dependencies; a few critical cross-system tests |
| Choosing order from architecture diagrams while ignoring business risk | Payment/idempotency defects may be caught too late | Prioritize by failure impact, uncertainty, and delivery capability |
| Not versioning event contracts | Producer and consumer drift apart; silent data corruption | Contract tests/schema versioning, compatibility policy |
| Using `@Transactional` tests to infer post-commit publishing is safe | Test rollback/transaction does not mirror production | Test real commit/rollback transactions and external DB side effects |
| Using fixed sleeps for consumers | Flaky on slow CI and wasteful on fast runs | Poll final state with a bounded timeout |
| Changing batch order without keeping regression tests | Old bugs return when adding new dependencies | Keep capability-based integration gates across every step |

## 10. Design Exercise: Adding a Refund Feature

**Scenario:** The system already creates and pays for orders. The team needs to add “cancel order and refund,” while restoring inventory. Three new boundaries exist: `Refund API`, payment refund HTTP, and an `OrderCancelled` event consumed by the inventory service.

Analyze along two axes:

**A. Dependencies:** the refund command requires the order in a valid state and a DB-updating transaction; the HTTP refund endpoint requires an idempotency contract; the event requires a schema and safe post-commit emission.

**B. Business capabilities:** prioritize a slice for “cancel unpaid order” (DB state change only), then “cancel paid order and receive refund accepted,” then “cancel order emits inventory-restoration event,” and finally “refund timeout/retry and duplicate event.”

A sample roadmap:

| Step | What Does It Prove? | Core Test |
|---|---|---|
| 1 | Canceling an unpaid order updates state properly without calling refund | API + service + PostgreSQL Testcontainers |
| 2 | Refund request includes idempotency key; status updates per HTTP response | HTTP stub + DB, assert retry count |
| 3 | `OrderCancelled` is emitted only when state transition commits | PostgreSQL + outbox + broker |
| 4 | Two identical events restore inventory only once | Broker + inventory DB + idempotent consumer |
| 5 | A paid-order cancellation journey works across services | Selected end-to-end integration tests with isolated data |

**Self-check questions:** If payment times out after the provider already refunded but the app did not receive the response, what state is persisted? How should provider status be queried or retried with the idempotency key? If the outbox emits a duplicate event, does the consumer restore stock once or twice? These questions decide exactly which tests must use real dependencies and which can use stubs.

## 11. Incremental Integration Planning Checklist

- [ ] Listed business capabilities to prove, with inputs and observable outcomes.
- [ ] Mapped critical dependencies/contracts, distinguishing mandatory real boundaries from stubbable ones.
- [ ] Prioritized flows by risk and business value, not solely by architectural position.
- [ ] Each batch is a small enough vertical slice with concrete completion criteria.
- [ ] Added contract checks at new boundaries and behavioral tests across connected components.
- [ ] Appropriate DB/broker verified via Testcontainers in batches with real behavioral risk.
- [ ] Fixtures and data isolated; tests runnable individually and in parallel where infra permits.
- [ ] Transactions, commits, retries, timeouts, and duplicate events addressed in relevant batches.
- [ ] Previous batch tests retained to catch regressions as dependencies are added.
- [ ] CI has fast feedback and appropriate integration tiers; runtime and stability measured.
- [ ] Upon completion, at least one test exercises critical business paths across real components.

## Conclusion

**Integrating by dependency** identifies the technical prerequisites for components to talk properly; **integrating by business capability** chooses which paths are worth completing first. An effective strategy combines both: pick a small business slice, prepare minimal dependencies, wire real boundaries by risk, verify observable outcomes, and keep tests stable in CI as the system grows. Consequently, defects across APIs, databases, transactions, messaging, and external services surface early, are better localized, and rarely pile up into end-of-cycle integration failures.
