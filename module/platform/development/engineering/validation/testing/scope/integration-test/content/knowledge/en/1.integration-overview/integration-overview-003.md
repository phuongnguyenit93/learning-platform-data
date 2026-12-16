# Distinguishing Unit, Integration, Contract, and E2E Tests

> **Chapter:** Integration Overview  
> **Scope:** Integration testing in systems with APIs, services, databases, messaging, and external dependencies. The lesson uses the Java ecosystem, JUnit, Spring TestContext, and Testcontainers as examples, while showing how to organize fixtures, transactions, and data so the test suite runs reliably in CI.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **unit tests**, **integration tests**, **contract tests**, and **end-to-end tests (E2E)** based on the *boundary actually being verified*, rather than class names or annotations.
2. Choose the right test level for the type of bug: flawed business rules, faulty component interactions, incompatible exchange interfaces, or broken user flows.
3. Identify which parts require real dependencies and which should be simulated in a controlled manner so tests stay reliable and easy to diagnose on failure.
4. Write a Spring Boot integration test using real PostgreSQL via Testcontainers and recognize common pitfalls with fixtures, transactions, data isolation, and CI.

## 2. One System, Four Different Questions

Suppose an e-commerce system executes the following flow:

1. A user sends `POST /orders` with `externalId`, a list of products, and quantities.
2. `OrderController` validates the input and calls `OrderService`.
3. `OrderService` applies business rules, then `OrderRepository` writes the order to PostgreSQL.
4. The system emits an `OrderCreated` event to Kafka; another service receives the event to process payment.
5. The UI shows the user that the order has been created.

```mermaid
flowchart LR
    U[User / Browser] --> API[Order API]
    API --> S[OrderService]
    S --> DB[(PostgreSQL)]
    S --> K[(Kafka)]
    K --> P[Payment Service]
    P --> PD[(Payment DB)]
```

No single test type proves everything about the flow above at the same cost and diagnostic precision:

- **Unit test:** Does the total calculation function or negative-quantity rejection work correctly under deterministic conditions?
- **Integration test:** Do the API, Spring context, service, JPA mappings, and real PostgreSQL work together to persist the order properly? Or does the producer actually send an event that the consumer can read through a real broker?
- **Contract test:** Do the caller and the API/event provider agree on field names, data types, status codes, and compatibility rules?
- **E2E test:** From user action to observable outcome, does the entire deployed system work properly?

### Quick Comparison Table

| Criterion | Unit Test | Integration Test | Contract Test | E2E Test |
|---|---|---|---|---|
| Primary Target | A small unit of logic | Collaboration among real components within a **chosen boundary** | Exchange agreement between two sides of an interface | Business flow across deployed components |
| Example for the Order System | `calculateTotal()` returns the right amount | `POST /orders` writes a record to real PostgreSQL | `OrderCreated` has `orderId`, `total`, `currency` per agreement | User places an order and sees the right status in the UI |
| Typical Dependencies | Mocks, stubs, fakes, or plain objects | Real database, broker, HTTP server, or framework within scope; mock out-of-scope parts when needed | Provider/consumer verified separately via schema, interaction, or contract artifact | Services and infrastructure close to the real runtime environment |
| Bugs Commonly Caught | Control branches, calculations, business validation | Mapping, SQL, serialization, transactions, wiring, broker, interaction ordering | Renamed fields, missing fields, data types, or incompatible API behavior | Routing, authentication, deployment configuration, cross-service flows, or UI behavior |
| Relative Speed / Cost | Usually fastest | Depends on number of components and real containers | Usually fast when verified in isolation | Usually slowest and hardest to diagnose |
| When the Test Fails | Narrow fault area | Fault area equals the assembled integration scope | Disagreement at the exchange boundary | Must isolate across multiple services, environments, and logs |

These levels **complement each other**. A test calling an API over HTTP is not automatically E2E; it can be an integration test if it only runs one application with a database. Conversely, a test starting multiple containers is not automatically E2E if it only verifies one technical interaction.

## 3. Unit Tests: Proving Rules in a Narrow Scope

Unit tests focus on the behavior of a single function or object, with clear inputs and expectations. Dependencies outside the test target are usually replaced with mocks/stubs so failures do not originate from the database, network, or broker.

Example rule: an order with quantity `0` or negative must be rejected before accessing inventory. The illustrative code below assumes `OrderService` receives `InventoryGateway` via its constructor:

```java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock InventoryGateway inventory;
    @InjectMocks OrderService service;

    @Test
    void rejectsNonPositiveQuantityBeforeCallingInventory() {
        assertThrows(InvalidOrderException.class,
            () -> service.place("SKU-1", 0));

        verifyNoInteractions(inventory);
    }
}
```

Class names, methods, and exception types belong to the illustrative app; replace them with your project's real API when applying. The test outcome provides evidence for the `quantity > 0` rule; it does **not** prove that `OrderRepository` saves to the right table, the transaction commits, or an event is emitted to Kafka.

**Use unit tests when:** algorithms, discount policies, state transitions, boundary conditions, or data checks can be verified independently. Placing many edge cases at this level avoids repeating a huge test matrix at costlier layers.

## 4. Integration Tests: Proving Real Components Collaborate Properly

Integration tests pick a meaningful boundary and execute the components within that boundary together. For example:

- **API → service → database:** checks Spring routing, JSON mapping, validation, service logic, JPA/SQL, and PostgreSQL.
- **Repository → database:** checks queries, migrations, constraints, locking, or transactions against a real database.
- **Producer → broker → consumer:** checks serialization, topic/routing key, publish/consume, and message handling with real Kafka/RabbitMQ.
- **Service → HTTP dependency:** checks the HTTP client and timeout/status/body handling with an HTTP stub like WireMock; this test verifies client integration against the protocol/stub, not that the real external server is running properly.

**Classification criterion:** there must be at least one real interaction among the chosen components. Using `@SpringBootTest` while mocking every repository, broker, and HTTP client does not automatically yield integration evidence with those dependencies. `@WebMvcTest` is a useful *slice test* for checking the MVC layer, yet does not prove database persistence. `@DataJpaTest` checks JPA/repositories; if it defaults to H2, it does not prove PostgreSQL-specific behavior.

### 4.1. Spring Boot, JUnit, and Testcontainers Example

Assume the app has a `POST /orders` endpoint returning HTTP `201` with `status = CREATED`, a table `orders(external_id, status, ...)`, and migrations configured to run at startup. The goal is to verify the path from HTTP request to a **real record in PostgreSQL**. The following test targets Java 17+, JUnit Jupiter, Spring Boot 3.1+ with `@ServiceConnection` support, along with Spring Boot Test, Spring JDBC, and Testcontainers PostgreSQL/JUnit Jupiter dependencies.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderApiPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndPersistsItInPostgres() throws Exception {
        String externalId = UUID.randomUUID().toString();
        String body = """
            {"externalId":"%s","amount":125000}
            """.formatted(externalId);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("CREATED"));

        Integer saved = jdbc.queryForObject(
            "select count(*) from orders " +
                "where external_id = ? and status = ?",
            Integer.class, externalId, "CREATED");
        assertThat(saved).isEqualTo(1);
    }
}
```

This is a **template to adapt to your project's API, schema, security, and dependencies**, not standalone code runnable without a corresponding application. If the endpoint emits to Kafka in the same flow, the test must configure a real broker or isolate the publisher outside scope; do not leave it calling a nonexistent broker. When events need verification, add another integration test using Kafka Testcontainers and verify that the consumer receives the payload after the transaction commits.

The test above traverses Spring TestContext, request mapping, the business layer, and JDBC to PostgreSQL. `MockMvc` executes Spring MVC without opening a real HTTP port; if you want to verify HTTP sockets, cookies, or deployed-server-level filters, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a real HTTP client.

**Key takeaways on Testcontainers:** a PostgreSQL container provides a real DBMS with SQL/transaction behavior closer to production than an in-memory database of a different engine. `@ServiceConnection` lets Spring Boot derive connection details from the container. CI runs require an environment permitted to start containers; image versions and migrations should be controlled for repeatable results.

### 4.2. Organizing Fixtures and Data Isolation

Integration tests fail randomly from shared data more often than from business logic. Recommended practices:

1. **Each test owns its data:** generate unique `externalId` values; do not assume IDs start at `1` or that the database is always empty.
2. **Minimal, purposeful fixtures:** create only the customer, order, and inventory required for the scenario; use factories/builders or `@Sql` for readable static reference data.
3. **Controlled data cleanup:** rollback, key-scoped deletion, or database/schema reset appropriate to the isolation level. Avoid `deleteAll()` on a shared database if tests run in parallel.
4. **Verify observable state:** query rows, check constraints, read messages from the broker; do not merely `verify(mock).save(...)` when the target is real persistence.
5. **No execution-order dependency:** tests must PASS whether run individually or as part of the suite, on developer machines and in CI.

`@Transactional` on a Spring test can roll back operations participating in the same test-managed transaction; however, it should not be treated as the default cleanup mechanism for all integration tests. For HTTP requests over a real port, asynchronous processing, transactions opened on another thread, or already-published messages, the test's rollback does **not** undo those side effects. With `MockMvc`, transaction propagation also depends on how the application opens transactions. To test **post-commit** behavior, let the request complete and read from another connection or use a hook/consumer observing the committed result.

### 4.3. Messaging and External Dependencies

In event-driven systems, publish/consume tests should answer concrete questions: does the message have the right key/topic, do serializer/deserializer match, is duplicate handling safe, how do retries and dead-letter queues behave, and what happens if the database commits yet publishing fails? To test real Kafka, run the broker via Testcontainers and write dedicated consumer/producer tests; to test event contracts, supplement with schema or consumer-driven contracts.

For third-party APIs, use WireMock or a mock HTTP server to stage `200`, `4xx`, `5xx`, timeout, and malformed-body responses when testing clients, retries, and fallbacks. Do not depend on the Internet or third-party accounts in integration suites running on every PR; if real external environment confirmation is required, organize a separate test with a clear schedule and operational conditions.

## 5. Contract Tests: Proving Both Sides Understand the Same Interface

A **contract** is an agreement on how systems exchange data: endpoints, methods, status codes, headers, fields, data types, semantics, and compatibility. For messaging, a contract covers event name/version, payload schema, keys, and conventions for optional fields.

Example of `Payment Service` consuming an event:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ord-123",
  "total": 125000,
  "currency": "VND"
}
```

Suppose the consumer requires `orderId` to be a non-empty string, `total` a non-negative integer, and `currency` a supported currency code. If the producer renames `total` to `amountInCents` without coordination, both services may still PASS their own unit tests—and even PASS their own integration tests against databases and Kafka—yet **are no longer compatible**.

Common approaches:

- **Schema-based:** define OpenAPI for HTTP, AsyncAPI/JSON Schema/Avro/Protobuf for events, then validate requests and responses/payloads against the schema alongside version compatibility rules.
- **Consumer-driven contract:** the consumer records its expectations when calling the provider; the provider runs verification against the published contract artifact, commonly using Pact or Spring Cloud Contract in matching ecosystems.
- **Provider verification:** actually run the corresponding endpoints/behaviors on the provider side with explicitly set-up provider states, avoiding merely comparing against a sample JSON written by the consumer alone.

Contract tests generally do not need to boot the entire payment system. They confirm that the **exchange interface** matches the agreement, yet do not prove data was persisted, the broker delivered the event successfully, or the payment flow completed. Contracts also do not replace agreeing on *semantics*: both sides could parse a field identically while interpreting currency units or timezones differently.

**Distinguishing contract and integration tests:** integration tests ask *do two real components collaborate properly?* Contract tests ask *does each side adhere to the interface the other depends on?* Both can be verified in the same pipeline, yet their verification targets differ.

## 6. E2E Tests: Proving the User Journey on a Deployed System

An E2E test for the ordering system might open a browser, log in, select a product, place an order, and wait for the UI to display a valid order code. Here the user traverses routing, session/authentication, frontend, backend, database, and potentially several other services in a test environment.

Example behavior specification in Playwright (selectors and URLs are illustrative only):

```javascript
test('user can create an order', async ({ page }) => {
  await page.goto('/shop');
  await page.getByRole('button', { name: 'Add to cart' }).click();
  await page.getByRole('button', { name: 'Place order' }).click();
  await expect(page.getByText(/Order has been created/)).toBeVisible();
});
```

In a real project, you must prepare authenticated state, products, inventory, and an independent test environment, and verify that the final result carries business value. A UI showing success from fake data or a hardcoded message is insufficient evidence if the goal requires the real backend to process the order.

Because E2E has a wide scope, it is prone to flakiness from synchronization timing, environment, dependencies, data, or network issues. Keep E2E coverage focused on **critical journeys**, wait on observable conditions (not fixed `sleep` calls), and capture logs/traces/screenshots on failure for fast root-cause analysis.

## 7. Choosing Test Types by Real Risk

| Situation to Verify | Appropriate Starting Point | Rationale |
|---|---|---|
| 10% discount price is calculated and rounded accurately | Unit | Many edge cases, pure rules |
| JPA query returns wrong orders on PostgreSQL | Integration: repository + PostgreSQL | Needs real SQL, mapping, and engine |
| `POST /orders` returns `201` yet no row appears in DB | Integration: API + service + DB | Must prove request → persistence path |
| `currency` field in event was renamed | Contract: event producer/consumer | Compatibility break at exchange interface |
| Kafka consumer processes duplicate message causing two orders | Integration: consumer + broker + DB | Needs real idempotency and transactions observed |
| User can log in yet cannot complete checkout | E2E | Risk spans frontend, auth, and multiple services |
| HTTP client mishandles `429` and `Retry-After` | Integration: client + HTTP stub | Needs HTTP protocol and retry behavior without real provider |

**Scoping workflow:** (1) write down the behavior/bug class to catch; (2) identify the lowest boundary where the bug remains observable; (3) use real dependencies *inside* that boundary; (4) explicitly simulate what lies outside; (5) add higher-level tests for configuration and cross-system wiring risks. Do not decide based solely on tools or annotations.

### Decision Flow

```mermaid
flowchart TD
    A[Behavior to guarantee] --> B{Purely logic inside one unit?}
    B -->|Yes| U[Unit test]
    B -->|No| C{Primary concern is API/event compatibility?}
    C -->|Yes| CT[Contract test]
    C -->|No| D{Need to verify real components interacting?}
    D -->|Yes, within chosen boundary| IT[Integration test]
    D -->|Need full deployed system journey| E[E2E test]
```

This is a starting heuristic, not a rigid partition: a critical feature may need unit tests for pricing rules, integration tests for transactions, contract tests for events, and E2E tests for the checkout journey.

## 8. Designing a High-Signal CI Pipeline

A pragmatic strategy is to run unit tests and fast contract checks on every relevant change; run integration tests with real databases/brokers in CI for PRs or impacted changes; and use a curated set of E2E tests to verify vital flows after provisioning an environment and before or after release depending on team workflow. There is no fixed percentage split applicable to every product.

For stable integration tests, pay attention to:

| Risk | Mitigation |
|---|---|
| Developer and CI environments have different PostgreSQL versions | Pin Testcontainers image versions, run real migrations, avoid substituting H2 when SQL behavior matters |
| Parallel tests leak data | Unique keys per case, separate schemas/containers when needed, ownership-based cleanup |
| Fixtures depend on order or system clock | Create data directly in the test, inject `Clock` when time logic needs determinism |
| Asynchronous communication fails intermittently | Wait on conditions with finite timeouts (e.g., Awaitility), not `Thread.sleep` and hope |
| Tests hang due to external dependencies | Set timeouts, use controlled stubs/fixtures, cap retries, and collect logs |
| Containers take time | Reuse contexts/fixtures within safe scopes without sharing dirty state; optimize after reliability is established |
| Tests PASS without verifying outcomes | Assert both HTTP status/body and real side effects (rows/messages/observable state) |

Do not overuse `@DirtiesContext`: this annotation forces Spring TestContext into costly context restarts. Use it only when a test genuinely mutates the context; business data should be isolated and cleaned via a dedicated strategy.

## 9. Common Confusions to Avoid

1. **"Having a Spring context means it's definitely a full integration test."** False: know which dependencies are actually wired and verified. MVC tests with mocked repositories do not catch database schema bugs.
2. **"Integration tests must run every service in the system."** False: integration scope should be just narrow enough to catch target bugs and aid diagnosis.
3. **"A contract test calling the real API is enough."** Insufficient: you must verify meaningful consumer agreements, including required fields, data types, states, and semantics; one successful call does not guarantee compatibility.
4. **"E2E is the best level and can replace all others."** False: E2E is resource-heavy, hard to diagnose, and unsuitable for testing all edge cases.
5. **"Tests with `@Transactional` automatically undo everything."** False: a test's transaction does not roll back operations committed in other threads/processes or messages already emitted to a broker.
6. **"Using an in-memory test database is equivalent to production."** False for behavior tied to dialect, constraints, isolation levels, or migrations; use the real engine when that is the verification target.

## 10. Self-Check Exercise

For the feature "every order request must have a unique `externalId`, and upon creation must emit exactly one `OrderCreated` event," choose the test type for each question below:

| Question | Test Type to Write |
|---|---|
| If `externalId` is blank, does the service reject before saving? | **Unit:** focuses on validation logic and interaction with mocked repository |
| Do two requests with the same `externalId` create duplicate rows under concurrency? | **Integration:** real PostgreSQL, unique constraint/transactions, and two competing requests |
| Can the consumer read `externalId` and `orderId` per the agreed schema? | **Contract:** verifies producer/consumer event compatibility |
| Does the producer write the event and the consumer receive it via real Kafka? | **Integration:** producer + broker + consumer, verifying message and timeout |
| Can a user place an order on the UI and track its status? | **E2E:** journey across the deployed system |

**Open question:** If the database committed yet Kafka did not receive the message, which test should catch it? You need an integration test covering the handoff mechanism between the order-saving transaction and event emission (such as transactional outbox if the system uses it). Contract tests cannot verify delivery durability; E2E may detect the symptom yet struggle to pinpoint the broken mechanism.

## 11. Pre-Pull-Request Checklist

- [ ] Each test has a name describing the observable behavior and verified boundary.
- [ ] Unit tests cover business rules, invalid inputs, and edge cases without needing I/O.
- [ ] Integration tests use real dependencies at high-risk points (database, broker, HTTP mapping, transactions) and assert corresponding side effects.
- [ ] Provider/consumer contracts are verified when changing APIs or events.
- [ ] E2E focuses on essential journeys and captures diagnostics on failure.
- [ ] Tests have independent fixtures, no order dependency, and parallel-safe cleanup.
- [ ] Asynchronous tests wait on conditions with timeouts; no reliance on fixed `sleep`.
- [ ] CI uses version-controlled images/dependencies and can run required containers.

**Conclusion:** What a test is called depends on **what it actually verifies**. Unit tests guarantee local logic; integration tests guarantee real interactions within a chosen scope; contract tests guarantee compatibility between sides; E2E tests guarantee system journeys. Combining the levels properly catches bugs close to their origin, keeps CI feedback fast enough, and still verifies risks when components operate together.
