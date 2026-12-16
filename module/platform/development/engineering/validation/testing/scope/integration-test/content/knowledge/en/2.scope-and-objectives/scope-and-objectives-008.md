# Explicitly Documenting Replaced Dependencies and Evidence Boundaries

## 1. Why Must Integration Tests Disclose Replaced Dependencies?

In integration testing, a green result is meaningful only when readers know **which components actually participated** and **which components were replaced by test doubles or test environments**. For example, a test invoking `OrderService`, writing a row to real PostgreSQL, yet mocking `InventoryGateway` can prove the service collaborates properly with the repository and handles a predefined inventory response. That test **cannot prove** the real inventory service is healthy, HTTP connections to it succeed, or the JSON contract between both sides is compatible.

This is a core part of defining **scope and objectives** in module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: learning to design integration tests across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to run reliably in CI.

Start every test with two questions:

1. **Which interaction paths executed against real components?** E.g., service → JPA → PostgreSQL, or client → HTTP socket → stub server.
2. **Which interaction paths were replaced or never touched?** E.g., service → `InventoryGateway` returning values set up by Mockito; no request reached the inventory provider.

From there, write down the **evidence boundary**: what is supported by actual assertions and observations, and what must never be inferred. An integration test can be highly valuable even while replacing some dependencies, provided the replacements are explicitly documented and remaining risks are covered by other tests.

### Learning objectives for this lesson

- Map the system boundary under test and list real vs. replaced dependencies.
- Distinguish **mocks, stubs, fakes, emulators, and real services in a test environment** by test behavior.
- Describe evidence gained from Java calls, `MockMvc`, HTTP sockets, databases, and message brokers.
- Write JUnit/Spring tests that declare replacements clearly and place assertions on the remaining real boundaries.
- State what the test **proves**, **does not prove**, and which follow-up tests close the gaps.
- Keep the evidence record accurate when fixtures, transactions, CI settings, or dependency replacements change.

## 2. Four Concepts to Keep Separate

### 2.1. System under test (SUT)

The **SUT** is the system scope the test intends to verify. The SUT may be a service with its repository, an entire Spring Boot application, or two services connected over HTTP. Name concrete components instead of vague descriptions like "test the whole system."

Example: "`CheckoutService` and `OrderRepository` of the ordering application, running inside a Spring `ApplicationContext`; the PostgreSQL container belongs to the observed dependency environment."

### 2.2. Real dependency

A **real** dependency operates through the normal deployment mechanism being tested: repositories run JPA/JDBC queries, PostgreSQL enforces SQL and constraints, HTTP clients open real connections, brokers distribute real messages. A real dependency can still run on the test machine or inside a container—it does not have to be a production instance.

Calling PostgreSQL Testcontainers a **real database in a test environment** is much more accurate than saying "mocked database." Still, production instances, data, HA configuration, network permissions, and load differ from this environment.

### 2.3. Replaced dependency

A dependency is **replaced** when the component expected in production does not participate and a test mechanism takes its place. Distinguish these types:

| Mechanism | Characteristics | Example | Typical limitations |
|---|---|---|---|
| **Mock object** | Test programs responses and can verify calls | Mockito replacing Spring bean `InventoryGateway` | Does not run a real HTTP client; can verify method calls yet does not prove HTTP request/response |
| **Stub object** | Supplies canned responses, less concerned with call counts | `PaymentClient` test double always returning `APPROVED` | Does not prove handling of real responses or unsimulated errors |
| **Fake** | Lightweight implementation with its own state/behavior | In-memory repository replacing JDBC repository | Does not verify SQL, constraints, isolation levels, or production database transactions |
| **HTTP stub server** | Server simulates an API while the client uses real networking | WireMock/MockWebServer for shipping API | Tests outbound requests and app response handling; does not confirm real provider compatibility |
| **Emulator/simulator** | Reproduces part of another service/software's behavior | Local emulator for a cloud queue | Fidelity depends on emulator features and service version |
| **Container running real engine** | Uses real implementation in an isolated environment | PostgreSQL/Kafka/RabbitMQ Testcontainers | Tests real protocol/engine, yet omits production topology, config, and load |

**Terminology note:** "stub" sometimes describes canned-response setup, whereas "mock" denotes a test double that can also verify interactions; a Mockito mock can be used purely to stub results too. What matters in a test record is **what was replaced and which boundary the test actually exercises**, rather than debating terminology.

### 2.4. Evidence boundary

The **evidence boundary** is the set of conclusions justified by the test's actions and assertions. A passing test confirms observed behavior strictly under **its exact input data, configuration, versions, environment, and simulated conditions**. It does not automatically prove unexercised error branches, real external services, load capacity, or every production case.

Example:

> "Given Mockito returning sufficient inventory and PostgreSQL 16 in a container, `CheckoutService` creates an order record matching the asserted fields and invokes `InventoryGateway` with the expected arguments."

This is a properly scoped conclusion. Saying "the ordering flow works end-to-end in production" overreaches the evidence gathered.

## 3. Map Dependencies Before Writing Assertions

Suppose the application receives order requests, checks stock, saves the order in PostgreSQL, and can emit `OrderCreated`. A test **focused solely on service + persistence** using Mockito for inventory:

```mermaid
flowchart LR
    T["JUnit test"] -->|"Java call"| S["CheckoutService: REAL"]
    S --> R["OrderRepository: REAL"]
    R -->|"Real JDBC/TCP"| D[("PostgreSQL container: REAL")]
    S -->|"Method call"| M["InventoryGateway: MOCK"]
    P["Inventory service: NOT RUNNING"]
    M -.-|"No HTTP request to provider"| P
```

Scope table accompanying the diagram:

| Component / boundary | Test implementation | Status | What can be concluded |
|---|---|---|---|
| `CheckoutService` | Real Spring bean | **Real** | Service business logic runs against test data. |
| `OrderRepository` / JPA mapping | Real Spring Data JPA | **Real** | Repository, SQL mappings, and asserted operations work. |
| PostgreSQL | PostgreSQL Testcontainers; app migrations | **Real engine, test instance** | Executed schemas, constraints, and queries are compatible with the test engine/version. |
| `InventoryGateway` | Mockito bean returning assumed results | **Replaced** | Service handles programmed results; call arguments verified at the interface. |
| HTTP and inventory provider | Not initialized / not called | **Out of scope** | No evidence regarding request serialization, networking, auth, or provider behavior. |
| Event publisher / broker | Processing path not initialized in this scenario | **Not tested** | No evidence events were published or properly consumed. |

If `CheckoutService`'s real execution path always publishes an event, the author **must state explicitly** whether the publisher runs for real, is replaced, or is disabled via a test profile. Never leave it silent, because a branch "unimportant to the assertion" can still produce side effects and break other tests.

A good boundary map answers: "When this test passes, which arrows in the diagram actually ran?"

## 4. JUnit 5 + Spring TestContext Example: Real Database, Replaced Inventory

Assume the application defines `CheckoutService`, `InventoryGateway`, `OrderRepository`, and entity `Order`. The service has `placeOrder(requestId, sku, quantity)`; the gateway has `hasStock(sku, quantity)`. This is an **illustrative example** to adapt to your application's API, not pre-existing classes in a specific repository.

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

@Testcontainers
@SpringBootTest
class CheckoutPersistenceIT {

    // Real dependency: running PostgreSQL, though a test instance.
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Replaced dependency: does NOT call the real Inventory API.
    @MockitoBean
    InventoryGateway inventoryGateway;

    // Real beans participating in the business path under test.
    @Autowired CheckoutService checkoutService;
    @Autowired OrderRepository orderRepository;
    @Autowired EntityManager entityManager;

    @Test
    @Transactional
    void placeOrder_persistsData_whenMockedInventoryAllows() {
        String requestId = "it-" + UUID.randomUUID();
        given(inventoryGateway.hasStock("SKU-42", 2))
            .willReturn(true);

        Order created =
            checkoutService.placeOrder(requestId, "SKU-42", 2);

        entityManager.flush();
        entityManager.clear();

        Order stored = orderRepository.findById(created.getId())
            .orElseThrow();
        assertThat(stored.getRequestId()).isEqualTo(requestId);
        assertThat(stored.getQuantity()).isEqualTo(2);
        then(inventoryGateway).should().hasStock("SKU-42", 2);
    }
}
```

**How to interpret the test result:**

1. `@SpringBootTest` loads Spring TestContext and application beans. `@MockitoBean` swaps `InventoryGateway` with a Mockito mock in the context; the application receives only the programmed gateway response. `@MockitoBean` requires Spring Framework 6.2 or newer; on older stacks, use the compatible bean-mocking mechanism.
2. `@Container` and `@DynamicPropertySource` wire the datasource to PostgreSQL Testcontainers. The test executes through JPA into PostgreSQL; it does not use a fake repository.
3. `flush()` forces Hibernate to send changes to the DB within the transaction, and `clear()` clears the first-level persistence cache so the next query reloads the entity from the DB. This tests persistence much better than asserting directly on the newly created object.
4. `then(inventoryGateway).should()` only proves **the mock method was called** with those arguments. It does not prove HTTP bytes were transmitted or the inventory service handled the request.
5. `@Transactional` on a test normally rolls back changes when the test ends if the service participates in the same test transaction (matching propagation, same thread). It **does not prove a successful commit** and does not roll back independently opened or cross-thread transactions.

**Valid evidence statement:** "Given mocked inventory reporting sufficient stock, the path service → repository → PostgreSQL 16 runs and persists the asserted fields; the service calls the gateway with `SKU-42` and quantity 2."

**Invalid conclusions:** "HTTP inventory was called," "the provider always has stock," "the order committed to the DB after the test transaction rolled back," or "the HTTP order API was tested." Proving those requires separate tests with corresponding boundaries.

### What if you need to prove a real transaction commit?

Write a separate test that does not rely on default rollback, observe state through another transaction/connection after commit, and clean up data by `requestId` in `finally` or fixture cleanup. For tests hitting an HTTP server or running a consumer on another thread, `@Transactional` on the test thread **does not wrap** work done by the server/consumer. In all cases, document **who commits, who rolls back, and who cleans up** in the evidence record.

## 5. Same Dependency, Different Substitutions Produce Different Evidence

Consider `InventoryGateway`. All four tests below can pass during order creation yet verify distinct boundaries.

| Inventory dependency configuration | Execution path | Supported evidence | Missing evidence |
|---|---|---|---|
| Mockito replacing `InventoryGateway` | Service → Java mock object | Service handles simulated results and calls interface with expected args | HTTP client implementation, request JSON, headers, timeouts, real provider. |
| WireMock HTTP stub server | Service → real HTTP client → TCP → WireMock | Serialization, HTTP path/method/headers, response parsing, and simulated timeouts/retries | Compatibility with real provider deployment and data. |
| Real inventory service in Testcontainers/test stack | Service → network → real service → own DB | Cross-service integration and asserted contracts under this version/config | Production HA, load, routing, and environment configuration. |
| Partner's Inventory API sandbox | Service → Internet/VPN → real sandbox | Specific interactions against the sandbox endpoint at test time | Production SLA, data, permissions, and behavior may differ from sandbox. |

Never lump these four approaches under one "integration test" label and imply equal confidence. Report **which dependency, at which layer it was replaced, and what still runs for real**.

### Illustration with an HTTP stub server

Suppose a WireMock server is started on a random port and the Spring HTTP client URL is pointed to it **before Spring initializes the client**. A stub for `POST /inventory/reserve` can be declared as:

```java
wireMock.stubFor(post(urlEqualTo("/inventory/reserve"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"reserved\":true}")));

// After running the business flow through the real HTTP client:
wireMock.verify(postRequestedFor(urlEqualTo("/inventory/reserve"))
    .withHeader("Content-Type", containing("application/json")));
```

This snippet illustrates WireMock's API and assumes `wireMock` is already configured and started. If a test **only** sets up the stub without running the flow that calls inventory, `verify` cannot pass. Once the app hits WireMock over a socket, the test proves **the HTTP client path to the stub**, not that the real provider accepts the payload. For API contract risks, add contract or sandbox tests to catch schema/version drift.

### Messaging: mock publisher or real broker?

- If you mock `EventPublisher.publish()`, the test only verifies the service invoked publish with the expected object; it does not test serializers, the broker, offsets, acknowledgments, or consumers.
- If you run Kafka/RabbitMQ via Testcontainers, send a real message, and wait via Awaitility for the consumer to process it, the test yields evidence for the broker, serializers, subscriptions, and asserted state fields. You still cannot conclude the production broker will handle every network fault, rebalance, or high throughput.
- If a consumer or HTTP server runs on another thread, verify when fixtures commit before expecting them to read the data. Wait on an **observable condition** with a deadline rather than using a fixed `Thread.sleep`.

## 6. How to Write an Evidence Statement: From Setup to Conclusion

A complete statement should include six parts:

1. **Objective:** the behavior and risk being tested.
2. **SUT:** which classes/services are actually instantiated and invoked.
3. **Real and replaced:** list of dependencies, types of doubles/engines, and versions/configs when relevant.
4. **Trigger and data:** inputs, fixtures, preconditions, and simulated faults.
5. **Observations:** assertions, HTTP requests, DB queries, messages, logs/correlation IDs, or contract checks.
6. **Limitations:** unsupported conclusions and which tests cover the remaining gaps.

Example evidence record for `CheckoutPersistenceIT`:

```text
ID: ORD-IT-012
Objective: Persist order when inventory reports sufficient stock.
Real SUT: CheckoutService + OrderRepository + JPA mapping.
Real dependencies: PostgreSQL 16 Testcontainers; app migrations.
Replaced dependencies: InventoryGateway via @MockitoBean;
                       hasStock("SKU-42", 2) => true.
Not executed: Inventory HTTP provider, HTTP controller, message broker.
Fixture: unique requestId, SKU-42, quantity=2.
Observations: findById after flush/clear; requestId, quantity;
              verify mock hasStock("SKU-42", 2).
Allowed conclusion: path service → JPA → PostgreSQL persists the
                    asserted data when the gateway returns a preset result.
Do not infer: inventory connection/contract, HTTP API, broker, prod commit.
Follow-up tests: InventoryClient HTTP + WireMock; RANDOM_PORT API;
                 consumer + Testcontainers broker; contract test.
Cleanup: @Transactional rollback on same test thread; manage any async
         side effects separately.
```

Use wording whose precision matches the evidence:

| Avoid claiming | Write instead |
|---|---|
| "End-to-end ordering flow succeeded" | "Service created an order on PostgreSQL Testcontainers when mocked inventory allowed it." |
| "Tested inventory integration" | "Tested interaction at Java interface `InventoryGateway`; did not traverse HTTP." |
| "Tested production database" | "Executed SQL on containerized PostgreSQL with test schema/migrations." |
| "Tested message delivery" when publisher is mocked | "Verified `publish()` was called with expected data; did not traverse broker." |
| "Test rollback guarantees clean data" | "Rollback applies to the same-thread test transaction; independent side effects need separate cleanup." |
| "Mock returned HTTP 200 so network is fine" | "Happy path with simulated response passed; no evidence for timeouts or network errors." |

**A failing test also requires boundary-aware reading.** If a mock returns wrong values, the bug may be in fixture/stubbing rather than proving the real provider is broken. If a test fails to connect to the PostgreSQL container, it may be a Docker/CI startup issue; do not immediately conclude persistence business logic is broken. Base conclusions on failure location and observed evidence.

## 7. Process for Designing a Dependency Table and Evidence Ledger

Keep a short **evidence ledger** alongside tests or in suite documentation so reviewers know when green results are trustworthy. No special tool is needed; a Markdown table updated alongside code changes suffices.

| Field to record | Question reviewers need answered |
|---|---|
| Test ID / objective | Which business or integration risk is being protected? |
| SUT and entry point | Does the test call the service directly, `MockMvc`, or real HTTP port? |
| Real dependencies | Which beans, databases/brokers/clients actually start up? |
| Replaced dependencies | Which beans/interfaces are swapped by `@MockitoBean`, stubs, fakes, or emulators? |
| Substitution fidelity | Does it traverse TCP, serialization, schemas, and real protocols? |
| Fixtures and data state | What data is seeded, from where, and is it isolated for parallel runs? |
| Simulated failure conditions | Are 400/500/timeouts/duplicates/retries covered, or only happy path? |
| Assertions / observations | At which layer do assertions inspect outcomes? Are side effects measured? |
| Cleanup / transactions | Who rolls back, who commits, and what remains after the test? |
| Limitations and compensating tests | What remains unknown and which scenarios prove the missing parts? |

### Step-by-step process

**Step 1 — Pick the risk.** E.g., "A schema change could break order persistence in PostgreSQL." This risk requires the real repository and PostgreSQL engine, not necessarily the real inventory provider.

**Step 2 — Draw the boundary.** Trace calls from test to assertions: test → service → repository → DB. Mark side paths like inventory HTTP or messaging.

**Step 3 — Make justified replacements.** Replace inventory only when the test focuses on persistence and provider stability is not the goal. Supply diverse mock responses so you do not accidentally test only the happy path.

**Step 4 — Set up fixtures and isolation.** Use unique request IDs; ensure a clean database or properly scoped transaction rollback; never depend on prior test state.

**Step 5 — Observe at the right layer.** When testing SQL, re-query the DB after flush/clear or via an appropriate connection; when testing HTTP, verify requests at the stub server; when testing messaging, observe the broker/consumer after processing.

**Step 6 — State conclusions and gaps.** Explicitly note which mocks determined the outcome and which real components did not run. Assign actionable follow-up tests for each significant risk gap.

**Step 7 — Update when code changes.** If you upgrade from mocked inventory to WireMock, evidence shifts from Java method level to simulated HTTP request/response; update the ledger. If you swap PostgreSQL for H2, update evidence limitations accordingly.

## 8. Misconceptions That Lead to Over-Interpreting Green Results

### 8.1. Mocking at the lowest layer while claiming full integration coverage

If you mock `OrderRepository` and verify `save()` was called, the test proves nothing about real SQL, schemas, transactions, or unique constraints. It may be a fine orchestration test, yet **does not** replace persistence tests.

**Fix:** keep the real repository/DB in tests meant to catch schema, mapping, or transaction bugs; replace only dependencies outside the primary risk.

### 8.2. Using a different database engine from production without noting it

H2 or in-memory fakes may accept queries that fail on PostgreSQL, or behave differently on JSON types, constraints, locking, timestamps, and isolation. Passing on H2 does not prove PostgreSQL compatibility.

**Fix:** when persistence is a risk, use the matching engine in Testcontainers and run real migrations; record versions/configs. H2 remains useful for lightweight tests when scope limits are declared.

### 8.3. Stubs that always return success

An "always 200 OK" stub eliminates the ability to catch timeouts, malformed JSON, HTTP 429/503, faulty retries, and idempotency bugs. Passing tests reflect only the programmed happy path.

**Fix:** design necessary scenarios per risk, especially business rejections, transient errors, responses missing fields, and duplicate events. Every case needs assertions observing consequences.

### 8.4. Interaction-only assertions

`verify(gateway).send(...)` is helpful, yet does not tell you whether the service saved to the DB properly or the consumer processed the message. Likewise, asserting on an entity right after `save()` may only read the object sitting in the persistence context.

**Fix:** pick assertions matching the goal: persisted rows, real HTTP statuses, received messages, post-consumer state; pair with interaction assertions when verifying arguments at a mocked boundary.

### 8.5. Failing to state transaction and cleanup scope

A `@Transactional` test invoking a service directly on the same thread usually rolls back. Yet an HTTP test on `RANDOM_PORT` or an async consumer runs its own transaction; they can commit data that the test transaction never cleans up.

**Fix:** document cleanup strategy per resource (DB, topics, queues, object storage) and ensure it runs even when assertions fail; never treat JUnit rollback as a system-wide cleanup tool.

### 8.6. Treating Testcontainers as full production parity

Real engines in containers provide strong evidence for core protocols and behavior, yet production settings like cluster size, network policies, TLS, replication, retention, RBAC, secrets, and latency can differ.

**Fix:** declare the tested environment, and use targeted smoke/contract or staging tests to verify deployment config; avoid turning every functional check into a heavy multi-service test.

## 9. Practice Exercise: Writing Evidence Ledgers for Three Test Styles

**Context:** an ordering system has `OrdersController`, `CheckoutService`, `OrderRepository`, PostgreSQL, `InventoryHttpClient`, and Kafka event `OrderCreated`. A team has three tests:

- **Case A:** calls `CheckoutService` directly; `InventoryHttpClient` is replaced with Mockito; repository + PostgreSQL Testcontainers are real; asserts DB has order in expected state.
- **Case B:** sends `POST /orders` to the app on a random port; real `InventoryHttpClient` points to WireMock; repository + PostgreSQL container are real; asserts HTTP 201, DB has order, and WireMock recorded the inventory request.
- **Case C:** real consumer reads event from Kafka Testcontainers; repository + PostgreSQL container are real; asserts projection table updates via Awaitility; the app's real producer is **not** invoked here because the test publishes the event directly.

### Tasks

1. For each case, list entry point, real dependencies, replaced dependencies, fixtures, assertions, and cleanup.
2. Identify at least two conclusions that **cannot be inferred** from each case.
3. Propose follow-up tests to verify the real inventory provider contract and the producer → broker path.
4. Explain why `@Transactional` in Case B does not guarantee rolling back the HTTP request's DB changes.

### Concise sample solution

| Case | Supported evidence | Unproven | Compensating tests |
|---|---|---|---|
| A | Service + repository persist accurately to PostgreSQL under mocked inventory result | HTTP inventory, controller, Kafka | HTTP WireMock/contract; API test; broker test |
| B | HTTP server receives request; client sends HTTP to WireMock; repository writes DB; response has asserted status | Real inventory provider; Kafka publish/consume; full production topology | Contract/sandbox inventory; producer and consumer over Kafka |
| C | Real consumer processes message read from test Kafka and updates projection | App producer emitting the right event; production Kafka topology | Producer → Kafka container payload check; deployment-config smoke test |

**Key point in Case B:** the test client's transaction and the server's HTTP-handling transaction run on different threads, so test-side rollback cannot undo data committed by the server. Clean up by ID or isolate the test-allocated database/schema. In Case C, wait for asynchronous processing to complete before asserting final state and cleaning up.

## 10. Integration Test Review Checklist

Before accepting conclusions from a green test, reviewers should verify:

- [ ] SUT and test entry point are described specifically.
- [ ] **Real**, **replaced**, and **unexecuted** dependencies are listed clearly.
- [ ] Every `@MockitoBean`, mock/stub server, fake, emulator, or implementation-swapping test profile is named alongside its simulated behavior.
- [ ] Real connections are verified at the proper level: SQL/JDBC, HTTP socket, broker; never infer "over network" merely from invoking a Java interface.
- [ ] Assertions observe the right target outcome; tests do not check only mock invocations when persistence/networking is the goal.
- [ ] Critical dependency versions/configs, fixtures, and data isolation mechanisms are specified.
- [ ] Transactions, async steps, and cleanup are accurately scoped so tests stay stable, including parallel CI execution.
- [ ] Result statements explicitly separate what is **proven** from what **cannot be inferred**.
- [ ] Gaps with real risk are paired with compensating tests: HTTP client contract, broker, staging, or smoke tests.

### Self-check questions

**1. Is a test that mocks `PaymentGateway` yet exercises all business branches still an integration test?** It can be an integration test of the **remaining real** components in the SUT; do not claim the real gateway/payment provider was tested. State the evidence boundary clearly.

**2. Does WireMock prove the partner API currently works properly?** No. It proves the client sends/receives HTTP per stubbed scenarios; contract tests or provider/sandbox tests are needed to assess real compatibility.

**3. Why must a PostgreSQL container still be declared in the dependency table?** Because although it runs the real engine, it is a **test instance and configuration**; it does not prove production data volume or cluster configuration.

**4. When a Kafka consumer test passes, can we say the producer emits the right events?** Not if the test injected the message into the broker itself; the producer never ran on that execution path.

**5. Why does every passing result need an evidence boundary?** Because a test verifies a finite set of behaviors under specific configurations; stating the boundary shows the team what is protected and where verification is still missing.

**Conclusion:** Documenting replaced dependencies is part of integration test design, not an afterthought footnote. Every time you use a mock, stub, fake, or Testcontainers, state **which components run for real, which boundaries are traversed, what assertions observe, and which limitations remain**. Done right, JUnit/Spring TestContext provides accurate evidence, while fixtures, transactions, and data isolation keep that evidence reliably reproducible in CI.
