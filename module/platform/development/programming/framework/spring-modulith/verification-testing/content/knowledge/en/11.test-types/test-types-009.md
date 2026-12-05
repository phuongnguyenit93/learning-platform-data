# Choosing the Test Type Based on Required Evidence

> **Chapter:** Test types  
> **Program:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Practical Goal:** Select the right testing level to prove Spring Modulith architectural boundaries, module behavior, event communication, data integrity, and integration flows; turn that evidence into an executable CI quality gate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Translate a broad requirement like "the ordering module must work properly" into specific **verifiable claims** with observable inputs and outcomes.
2. Choose the **smallest test type with sufficient fidelity** for each claim rather than defaulting to `@SpringBootTest` for everything.
3. Distinguish **evidence** (proof produced by assertions), **assumptions** (test environment assumptions), **coverage** (what was checked), and **blind spots** (what remains unproven).
4. Apply a decision table across unit tests, slice tests, `@ApplicationModuleTest`, architecture verification, contract tests, event-driven integration tests, and E2E tests.
5. Partition asynchronous communication testing into **publish / commit / consumer / durable delivery**, never inferring the whole chain from a single assertion.
6. Build a traceability matrix linking requirements, risks, test files, and CI quality gates.
7. Avoid "green yet low-evidence" tests, especially with mocks, H2, rolled-back test transactions, and asynchronous event listeners.

**Core message:** Do not start with "which annotation should I use?". Start with **"What do I need to prove, and what observable signal lets me conclude it?"**. Only then pick the test environment and appropriate Spring Modulith tools.

## 2. Evidence-First Thinking: From Claims to Test Types

A statement like "the `orders` module is thoroughly tested" is not a verifiable criterion. Convert it into falsifiable claims:

- "`orders` does not access `inventory.internal` classes."
- "With two items at unit price 120.00 and quantity 3, the total is 360.00."
- "A `POST /api/orders` request missing `customerId` receives HTTP 400."
- "A valid order command persists an order record."
- "When the order commits, `OrderPlaced` is published with the matching ID."
- "The `fulfillment` module eventually creates a task for the newly created order."
- "If the order-creation transaction rolls back, the after-commit listener does not create a task."
- "If the consumer receives the same event again, side effects obey idempotency rules."

Each statement demands a different **observation point**.

### Selection Formula

~~~text
REQUIREMENT
   ↓ Rewrite as a falsifiable verifiable claim
CLAIM / RISK
   ↓ Identify inputs and observable outcomes
REQUIRED EVIDENCE
   ↓ Identify components that must run for real
MINIMAL EXECUTION SCOPE
   ↓ Choose test type, fixtures, and assertions
EXECUTABLE TEST
   ↓ Document what is proven and what is not proven
QUALITY GATE
~~~

An **evidence descriptor** can follow this template:

| Attribute | Question |
| --- | --- |
| **Claim** | What must hold true? |
| **Stimulus** | Which input, code change, or event triggers the test? |
| **Observation** | Do we read results via an API, event, database, HTTP response, or dependency graph? |
| **Oracle** | What is the expected value or invariant? |
| **Required realism** | Which components must be real: Spring MVC, transactions, JPA, broker, database? |
| **Isolation** | Which components may be mocked/faked without invalidating the evidence? |
| **Negative control** | If a bug is deliberately injected, does the test fail? |
| **Non-claims** | What does this test not prove? |

For example, the claim "the `orders` module does not import another module's internal implementation" needs no HTTP server, database, or transaction. Analyzing class/module structure suffices. Therefore, an **architectural test using `ApplicationModules.verify()`** fits and usually costs far less than integration/E2E tests.

Conversely, the claim "`fulfillment`'s listener creates a task **after commit**" cannot be proven by a mock event publisher receiving a call. It requires a real transaction, registered listener, event dispatch, and an observation point for the consumer module's side effect.

## 3. Evidence-Based Test Type Selection Matrix

| Required evidence | Preferred test type | Observation / Assertion | Not proven by itself |
| --- | --- | --- | --- |
| Pure Java calculation and validation logic | **Unit test** | Return values, exceptions, invariants | Spring wiring, JPA, HTTP |
| MVC adapter request/response mapping | **`@WebMvcTest`** | HTTP status, JSON, validation, security policy in slice | Real services/JPA and cross-module flows |
| JPA queries, entity mapping, constraints | **`@DataJpaTest`** | Query results, mapping, flush/constraints | Controllers and full-module use cases |
| Standalone JSON contracts | **`@JsonTest`** | Serialization/deserialization with real mapper | HTTP routing or database |
| HTTP client adapter to external services | **`@RestClientTest`** or matching client test | Request/response/error mapping with mock server | Real third-party provider behavior |
| Module wires its own beans and runs use cases | **`@ApplicationModuleTest`** | Module API, data, transactions, behavior | That all other modules are loaded |
| Dependencies, API packages, dependency cycles | **Architectural test** | `ApplicationModules.verify()` pass/fail | Runtime behavior |
| Provider/consumer contract via public API | **Module/contract test** | Real API outputs and exceptions | External protocol schemas if unchecked |
| Producer publishes the right event | **`@ApplicationModuleTest` + `PublishedEvents`** | Event type and payload | Whether listeners handled it or committed |
| Post-event side effects across two modules | **Cross-module integration test** | Consumer state after awaiting condition | Durability across restarts/external brokers |
| Retries, duplicates, idempotency, durable publications | **Infrastructure-backed reliability/integration test** | State, errors, publication registry, replay | Every production failure mode |
| Request traverses HTTP entry point to final outcome | **`@SpringBootTest(RANDOM_PORT)` / API E2E** | HTTP responses and downstream outcomes | Full browser or unattached external services |
| Java layers inside one module obey dependency direction | **Custom ArchUnit rule** | No policy-violating dependencies | Runtime behavior of those classes |

**The deciding keyword is not the framework name, but the evidence.** For instance, the same `placeOrder` method can appear in unit, module, integration, and E2E tests, yet at each layer it proves a different claim.

### "Smallest Test" Does Not Always Mean "Unit Test"

If the question is purely `BigDecimal` multiplication, starting Spring and PostgreSQL is unnecessary. But if the question is whether a SQL unique constraint truly protects data when two transactions race, a mocked repository or dialect-mismatched H2 may fail to produce trustworthy evidence. Use a production-compatible database and a real concurrency scenario.

**Sufficient-realism principle:** Replace a component with a fake/mock only when that component's real behavior **is not part of the claim being proven**.

## 4. Practical Decision Tree

~~~mermaid
flowchart TD
    A["What do I need to prove?"] --> B{"Is it a structural<br/>dependency/package rule?"}
    B -- "Yes" --> V["ApplicationModules.verify()<br/>or supplementary ArchUnit"]
    B -- "No" --> C{"Pure Java logic<br/>with no Spring needed?"}
    C -- "Yes" --> U["Unit test"]
    C -- "No" --> D{"Single adapter only:<br/>HTTP/JPA/JSON/client?"}
    D -- "Yes" --> S["Spring Boot slice test"]
    D -- "No" --> E{"Behavior stays inside<br/>a single module?"}
    E -- "Yes" --> M["@ApplicationModuleTest"]
    E -- "No" --> F{"Real HTTP entry point<br/>needed?"}
    F -- "Yes" --> H["@SpringBootTest<br/>RANDOM_PORT"]
    F -- "No" --> I["Cross-module integration test"]
    I --> R{"Need to prove<br/>replay/retry/restart?"}
    R -- "Yes" --> P["Add registry/broker/database<br/>and suitable failure injection"]
    R -- "No" --> T["Observe real outcome<br/>in consumer"]
~~~

This tree is a **starting point**, not a mutually exclusive rule. One requirement often needs **multiple complementary tests** to gather sufficient evidence; for example, a cross-module event flow needs structural verification, a producer contract test, and a consumer integration test.

Do not jump straight to `@SpringBootTest` whenever you hit `NoSuchBeanDefinitionException`. A missing bean error may signal you are trying to prove something outside a slice/module test's scope, or that a cross-module dependency violates the architecture. Re-examine your claim and scope before expanding the context.

## 5. Running Case Study: orders and fulfillment

Suppose a retail application is split into two application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderManagement.java          # public API
│   ├── OrderPlaced.java              # public event
│   └── internal/
│       ├── OrderApplicationService.java
│       ├── web/OrderController.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java       # public API
    └── internal/
        ├── OrderPlacedListener.java
        ├── web/FulfillmentController.java
        └── persistence/
            └── FulfillmentTaskRepository.java
~~~

Under Spring Modulith's default module mechanism, `orders` and `fulfillment` are application modules. Each module's root package is its default API; `internal` holds implementation that other modules must not import. The `fulfillment` module may import public `orders.OrderPlaced` to subscribe to events, but must not access `orders.internal.persistence.OrderEntity`.

### Requirement Set

**R1 — Boundaries:** `fulfillment` depends only on `orders`'s public API; no dependency cycles exist.

**R2 — Pricing:** Total amount for a valid `quantity` must match exact decimal arithmetic.

**R3 — HTTP:** Clients sending invalid JSON to `POST /api/orders` must receive `400`.

**R4 — Use case:** A valid order command goes through real service/repository and persists a record.

**R5 — Event contract:** On successful order placement, `OrderPlaced` is published with the matching ID.

**R6 — Communication:** After the orders transaction commits, `fulfillment` creates a task for the same order.

**R7 — Reliability:** When receiving duplicate events, no two business tasks exist for the same order.

**R8 — E2E:** A client creates an order over HTTP and then reads the fulfillment outcome over HTTP.

These eight claims should not be lumped into one giant E2E test. Instead, each claim gets one or a few **specialized checks** so failures surface closest to their root cause.

### Evidence Scope Map

~~~mermaid
flowchart LR
    HTTP["HTTP request"] --> WC["orders web adapter"]
    WC --> OMS["OrderManagement"]
    OMS --> REPO[("Orders JPA")]
    OMS --> EVT["OrderPlaced"]
    EVT --> LIST["fulfillment listener"]
    LIST --> FDB[("Fulfillment JPA")]
    FDB --> QUERY["FulfillmentQueries"]
    A["Architecture verification"] -. "module graph" .-> OMS
    M["Module test"] -. "orders wiring" .-> REPO
    P["PublishedEvents"] -. "publisher contract" .-> EVT
    I["Integration test"] -. "consumer outcome" .-> QUERY
    E2E["HTTP E2E"] -. "public journey" .-> HTTP
~~~

This is a **coverage map**, not an assumption that every outcome is proven by any single test alone.

## 6. Evidence Example for R1: Dependency and Package Verification

**Claim:** No dependencies outside module APIs, and no forbidden dependency cycles.

**Test type:** Architectural test using `ApplicationModules`.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void dependencies_respect_application_module_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**Observation point:** The test fails whenever the dependency graph in the Spring Modulith model violates active rules, such as importing another module's internal class or forming a dependency cycle.

**Intentional negative control:** On a practice branch, add a reference from `fulfillment` to `com.example.shop.orders.internal.persistence.OrderEntity` and re-run the test. It must turn red; then revert. If it stays green, inspect module detection scope and active rules rather than assuming the structure is protected.

**Does not prove:** Whether Spring beans are injected, orders are persisted, or events reach fulfillment. Thus `verify()` does not replace module/integration tests.

If there are rules **within the same module**—for example, controllers must not call repositories directly—custom ArchUnit rules are required. `ApplicationModules.verify()` primarily protects application module boundaries and does not automatically know each project's internal layering conventions.

## 7. Evidence Example for R2: Pure Java Rule Unit Test

Suppose the domain has a total calculator class:

~~~java
package com.example.shop.orders.internal.domain;

import java.math.BigDecimal;

public final class OrderTotalCalculator {

    public BigDecimal total(BigDecimal unitPrice, int quantity) {
        if (unitPrice == null ||
                unitPrice.signum() < 0 ||
                quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid price or quantity");
        }

        return unitPrice.multiply(
                BigDecimal.valueOf(quantity));
    }
}
~~~

The test needs only Java and JUnit:

~~~java
package com.example.shop.orders.internal.domain;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {

    private final OrderTotalCalculator calculator =
            new OrderTotalCalculator();

    @Test
    void multiplies_price_by_quantity_exactly() {
        assertThat(calculator.total(
                new BigDecimal("120.00"), 3))
                .isEqualByComparingTo("360.00");
    }

    @Test
    void rejects_zero_quantity() {
        assertThatThrownBy(() -> calculator.total(
                new BigDecimal("120.00"), 0))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

**Evidence:** The calculation and validation for tested inputs are accurate. `@SpringBootTest` is unnecessary because there are no Spring dependencies.

**Blind spot:** The real service might not call this class, or JPA/HTTP mapping might pass the wrong data. When you need to prove wiring, add module/slice/integration tests per R3–R4.

**Currency note:** `BigDecimal.compareTo` compares numeric value without requiring matching `scale`; if the contract demands specific precision/rounding, add dedicated tests for `scale`, currency, or rounding policies.

## 8. Evidence Example for R3: Adapter HTTP Contract

**Claim:** Requests missing required fields must receive `400 Bad Request`.

If the goal is solely MVC mapping, validation, and responses, choose `@WebMvcTest` rather than starting the full system.

Example assuming `OrderController` depends on the `OrderManagement` interface and declares `@Valid` on the request DTO:

~~~java
package com.example.shop.orders.internal.web;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import com.example.shop.orders.OrderManagement;

@WebMvcTest(OrderController.class)
class OrderControllerWebTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderManagement orders;

    @Test
    void rejects_blank_customer_id() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"customerId":"","amount":100.00}
                        """))
                .andExpect(status().isBadRequest());
    }
}
~~~

This is a **test snippet assuming the adapter already exists**, not the full controller source. For it to pass, the controller must use Bean Validation and have validation dependencies on the classpath. `@MockitoBean` belongs to Spring Framework 6.2+ (typically Spring Boot 3.4+); Boot 3.2/3.3 versions commonly use `@MockBean`. Pick the annotation matching your version and do not mix both.

**Evidence:** Spring MVC handles the request, deserialization/validation, and status code inside the web slice as expected.

**Does not prove:** That real service beans are injected and persist data; that real transactions/events work; or real HTTP servers and real security outside test configuration. If Spring Security filters are active, tests must configure authentication/CSRF or verify the appropriate access policy. Never disable security just to get an expected status when access control is part of the contract.

## 9. Evidence Examples for R4 and R5: Application Module Tests

### 9.1. When Proving Wiring and Persistence

**Claim R4:** Through the public `OrderManagement` API, the `orders` module uses its real service and repository to persist and query data.

Choose `@ApplicationModuleTest` placed in package `com.example.shop.orders`. The default `STANDALONE` mode focuses on the test's module, fitting when beans from other modules are not needed.

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTest {

    @Autowired
    OrderManagement orders;

    @Test
    void persists_order_through_public_api() {
        long id = orders.placeOrder("CUS-001");

        assertThat(orders.findById(id)).isPresent();
    }
}
~~~

This is an **illustrative contract test skeleton**: it assumes `OrderManagement` exposes `placeOrder(String)` returning an ID and `findById(long)` returning `Optional`, and that the module has a real repository/transaction and configured test datasource. When adapting to a project, supply matching APIs, entities, schemas, and datasources. The point of the example is the observation point: **call the public API and read back via the public API**, without injecting another module's internal repository.

**Evidence R4:** Beans are wired by Spring, and the execution flow writes and reads data in the test environment. Mocking the repository would prevent concluding that JPA mappings/queries are right.

### 9.2. When Proving Only That an Event Is Published

**Claim R5:** Creating a valid order causes `OrderPlaced` to be published with the right ID.

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublicationTest {

    @Autowired
    OrderManagement orders;

    @Test
    void publishes_order_placed_with_generated_id(
            PublishedEvents events) {

        long id = orders.placeOrder("CUS-002");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
~~~

Assumes `orders.OrderPlaced` is a public API event with `orderId()`, and that datasource and service are configured for the illustrative use case.

**Evidence R5:** The producer published an event of the right type and observable payload during the test. `anySatisfy` proves **at least one matching event**, not "exactly one event". If the contract requires exactly one, add a count assertion using your library version's API.

**Does not prove:** That the producer transaction committed when the event was observed; that `fulfillment` was loaded; that the consumer handled it; or that the event was durably persisted and will survive a restart. This is a critical example of a passing assertion whose evidence scope is **insufficient** for R6 or R7.

### 9.3. Choosing BootstrapMode Deliberately

| `@ApplicationModuleTest` mode | Bootstrap scope | When to choose |
| --- | --- | --- |
| `STANDALONE` | Test's module | Want to prove only this module's behavior/wiring |
| `DIRECT_DEPENDENCIES` | Test's module and its direct dependencies | Need real beans from modules the test's module depends on |
| `ALL_DEPENDENCIES` | Test's module and its full transitive dependency chain | The claim genuinely traverses transitive dependencies |

**Read dependency direction accurately:** If `fulfillment` imports `orders.OrderPlaced`, then `fulfillment → orders` is the static dependency. Placing a test in `orders` with `DIRECT_DEPENDENCIES` **does not automatically load `fulfillment`**, because `fulfillment` is the consumer depending back on `orders`. To prove R6, pick a context containing both modules, such as a `@SpringBootTest` integration test or a module test in the consumer package with an appropriate mode if the dependency tree permits.

## 10. Evidence Example for R6: Consumer Actually Processes After Commit

**Claim:** When `orders` creates an order and the transaction commits, the `fulfillment` module eventually persists a task for that exact `orderId`.

A producer test with `PublishedEvents` is not enough. You need an integration test containing:

- Beans from both modules (producer and consumer).
- Transaction manager and test database.
- Real event listener with after-commit semantics.
- API to observe consumer state.
- Bounded wait condition if the handler is asynchronous.

The following example assumes `FulfillmentQueries.hasTask(long)` exists and the consumer is registered with `@ApplicationModuleListener`:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import com.example.shop.orders.OrderManagement;
import com.example.shop.fulfillment.FulfillmentQueries;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersFulfillmentIntegrationTest {

    @Autowired
    OrderManagement orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void creates_fulfillment_task_after_order_commit() {
        long id = orders.placeOrder("CUS-003");

        await()
                .atMost(Duration.ofSeconds(10))
                .untilAsserted(() ->
                        assertThat(fulfillment.hasTask(id)).isTrue());
    }
}
~~~

This test is a **skeleton tied to an application that already has both modules, the listener, and a database**, not a standalone runnable Spring Boot app from this snippet alone. Test data, migrations/schemas, and concurrency must be properly configured in the project. Awaitility may be included in `spring-boot-starter-test` depending on version; if missing, add the appropriate test dependency.

**Evidence R6:** A successful order-creation transaction leads to observable state in the consumer within the test environment.

**Does not prove R7:** The non-error case still passes even if the listener is not idempotent. Dedicated duplicate/replay tests are required.

### Why Omit @Transactional on This Integration Test?

In tests **calling services directly**, `@Transactional` on the test can cause the order-creation command to join the test's transaction and roll back when the test ends. `AFTER_COMMIT` listeners will then not run as they would in a real commit flow. The test above omits `@Transactional` so the service's command commits on its own.

Conversely, if a test sends HTTP requests to a server running on another thread, the client test's transaction does not wrap the server's transaction. Always understand the transaction boundary of each test type rather than slapping `@Transactional` on everything to "clean up data".

## 11. Evidence Example for R7: Duplicates, Rollbacks, and Retries

**R7 differs from R6:** R6 needs to see the task **appear**. R7 needs to ensure that if the same event is redelivered, **no duplicate side effect** or unhandled failure occurs.

A reliability test suite should partition by failure mode:

| Simulated incident | Required evidence | Appropriate environment |
| --- | --- | --- |
| Event delivered twice sequentially | Only one task/side effect; handler handles duplicates safely | Consumer integration test and unique constraint |
| Two concurrent events with same ID | No race violating invariants or infinite retries | Database/transaction concurrency test |
| Producer publishes then rolls back | No contract-violating after-commit side effects | Transaction integration test checking commit/rollback |
| Consumer fails transiently | Publication is managed per policy and completes after retry | Durable publication registry + failure injection |
| App restarts between publish and consume | Pending event persists and is reprocessed after restart if required | Persistent registry/broker and restart test |
| Event payload changes type/fields | Consumer or serializer catches incompatibility | Contract/schema tests |

**Observing only "no task right now" does not prove no task will appear later.** In asynchronous systems, negative assertions must be backed by a synchronization mechanism or justified observation window, along with knowledge of event/transaction state.

### PublishedEvents, Retries, and the Event Registry Are Not Equivalent

`PublishedEvents` is suited for seeing that an event **was published** in a module test. It is not evidence that the publication was persisted in a durable registry, completed by consumers, or survives crash recovery via retry/replay.

Spring Modulith offers mechanisms supporting an event publication registry, yet actual persistence and resubmission depend on specific adapters, dependencies, and configuration. If your claim is "events survive restarts," run tests with durable storage and simulate a restart; in-memory tests inside one JVM are insufficient.

### Idempotency Must Be Designed, Not Merely Tested

A unique key on `orderId` can block two duplicate rows, yet two concurrent handlers can still collide:

~~~text
A: existsByOrderId(42) -> false
B: existsByOrderId(42) -> false
A: INSERT(42) -> succeeds
B: INSERT(42) -> unique violation
~~~

Therefore, "no two rows" does not prove the system handles duplicates **gracefully with clean recovery**. You may need upserts, unique-violation handling, event IDs/versions, or an appropriate retry strategy. Reliability tests must reflect the chosen contract.

## 12. When You Need Real Database Evidence

The same data test can carry different confidence depending on the database:

| Claim | Is H2 likely enough? | When to use a production-like database |
| --- | --- | --- |
| Basic repository save/find | Often enough for fast feedback | When schemas/migrations have specific traits |
| JPA mapping of common entities | Can catch many mistakes | When dialects, types, or constraints differ |
| Native SQL, JSONB, stored procedures | Usually insufficient | Use Testcontainers / matching DB |
| Transaction isolation and locking | Do not extrapolate | Must run a production-like engine |
| Unique constraints under concurrency | H2 can illustrate | Need real DB and contention tests for critical risks |
| Production Flyway/Liquibase migrations | Hibernate auto-DDL is insufficient | Run real migrations on matching DB |

A module/integration test written with `@DataJpaTest`, `@ApplicationModuleTest`, or `@SpringBootTest` can use Testcontainers for a more accurate datasource. Pick the test type by **behavior scope** first; pick the database environment by **required fidelity** second.

Do not turn every unit test into a database test simply because production has a database. Test cost should scale proportionally with the risk it mitigates.

## 13. Evidence Example for R8: E2E Through Entry Points

**Claim:** A real HTTP client sends `POST /api/orders` and eventually observes the fulfillment task via `GET /api/fulfillments/{id}`.

When the claim includes the **HTTP server** and public endpoint contracts, choose `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an HTTP client. Skeleton example:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderJourneyE2ETest {

    @Autowired
    TestRestTemplate http;

    @Test
    void order_creation_reaches_fulfillment() {
        var created = http.postForEntity(
                "/api/orders",
                Map.of("customerId", "CUS-E2E"),
                JsonNode.class);

        assertThat(created.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        long id = created.getBody().path("orderId").asLong();
        assertThat(id).isPositive();

        await()
                .atMost(Duration.ofSeconds(15))
                .untilAsserted(() -> {
                    var result = http.getForEntity(
                            "/api/fulfillments/{id}",
                            JsonNode.class, id);
                    assertThat(result.getStatusCode())
                            .isEqualTo(HttpStatus.OK);
                    assertThat(result.getBody()
                            .path("orderId").asLong())
                            .isEqualTo(id);
                });
    }
}
~~~

This is likewise a **skeleton tied to the illustrative application's endpoints**; the test requires real controllers, schemas, and listeners. If the API expects amounts, authentication, or specific content types, requests must obey that contract; use unique IDs/fixtures to avoid data collisions under parallel execution.

**Evidence:** HTTP routing, deserialization, wiring, transactions, database, events, and the read endpoint collaborate in a running environment.

**Does not prove:** That browser/UI works; that unconnected external services work; that all distributed communication is reliable; or that the dependency graph is healthy. Large E2E tests also carry higher runtime and diagnostic costs, so they do not replace lower-level tests.

## 14. Traps Where Tests Pass with Weak Evidence

### 14.1. Mocking at the Wrong Seam

~~~text
Claim: JPA repository queries accurately.
Setup: mock repository and assert stubbed return value.
Result: test passes WITHOUT testing SQL/JPA.
~~~

Mocks fit when a dependency lies **outside** the claim under proof. For instance, a web slice mocks services to test MVC alone; a JPA slice must keep the real repository. When proving a module wires real Spring beans, do not mock away internal beans central to the use case.

### 14.2. Over-Claiming from Status 200

~~~text
Claim: order was saved and event was processed.
Assertion: POST /api/orders returns 200 or 201.
Missing: verifying committed data and consumer state.
~~~

An HTTP response proves only alignment with the status/response contract. In asynchronous flows, a success status usually means only **the request was accepted/processed at the initial step**, not that every downstream task finished.

### 14.3. Inferring Listener Success from PublishedEvents

~~~text
Claim: fulfillment created a task.
Assertion: PublishedEvents contains OrderPlaced.
Missing: consumer, transaction, persistence, and outcome.
~~~

You need an integration test observing the task, not just the producer event. If retries across restarts are required, you also need the real registry/broker in the test environment.

### 14.4. "Architecture Verification Passed, So the Software Works"

~~~text
Claim: application obeys module boundaries.
Assertion: ApplicationModules.verify() throws no errors.
Valid conclusion: dependency graph conforms to model rules.
INVALID conclusion: all APIs, business logic, DB, and events work properly.
~~~

Structural verification and behavioral tests complement each other. A strong architecture gate does not replace JUnit business tests; a passing integration test does not excuse violating package boundaries.

### 14.5. Test Transaction Rollbacks and Observation Timing

For after-commit listeners, `@Transactional` tests can roll back when finished. Consequently, listeners do not fire even though production will fire them on a real commit. Conversely, an immediate "no state yet" assertion can pass merely because the listener is still running slowly.

State explicitly **which transaction starts, which transaction commits, which event is published, and when observation occurs** before drawing conclusions.

### 14.6. Using an Embedded Database to Claim Production Compatibility

Green H2 tests do not automatically validate PostgreSQL/MySQL queries, migrations, locking, or constraints. If the claim is "PostgreSQL native SQL handles this properly," run PostgreSQL or sufficiently compatible infrastructure; Testcontainers is a practical choice.

## 15. Building a Requirement → Evidence → Quality Gate Traceability Matrix

A project can store a traceability matrix in engineering docs or tickets so everyone knows which tests guard which risks. Example for our case study:

| ID | Claim to prove | Example test/file | Assertion evidence | Gate |
| --- | --- | --- | --- | --- |
| R1 | No module API bypasses, no cycles | `ModuleArchitectureTest` | `verify()` passes | Every PR |
| R2 | Totals and input validation logic | `OrderTotalCalculatorTest` | Exact total, exceptions | Every PR |
| R3 | HTTP validation works | `OrderControllerWebTest` | Status 400, body per contract | Every PR |
| R4 | Module persists and queries data | `OrdersModuleTest` | `findById(id)` returns data | Every PR |
| R5 | Producer publishes right event | `OrderPublicationTest` | Event type, ID/payload | Every PR |
| R6 | Consumer creates task after commit | `OrdersFulfillmentIntegrationTest` | Await consumer state | Every PR for critical flows |
| R7 | Duplicates/retries preserve invariants | `FulfillmentReliabilityTest` | Unique side effect, recovery state | Mandatory infra CI per risk |
| R8 | Real HTTP journey works | `OrderJourneyE2ETest` | POST + GET matching ID | PR/deploy gate per risk level |

**Never use test count as a direct proxy for reliability.** Ten tests asserting the same status can provide less evidence than three tests targeting three independent failure modes. Quality lies in oracle precision and the ability to catch target defects.

### An "Evidence Card" for a Pull Request

Significant changes can be reviewed with a short template:

~~~text
Change: Switch OrderPlaced persistence to durable registry.
New claim: Pending events are retained if the consumer fails.
Existing tests: OrderPublicationTest, OrdersFulfillmentIntegrationTest.
Gap: No test for consumer failure and publication storage restart.
Added test: RegistryRecoveryIntegrationTest with persistent adapter.
Evidence: publication pending after failure, completed after resubmit.
Non-claim: external broker is untested if app uses no broker.
Gate: integration-reliability job mandatory before release.
~~~

This template makes test-type decisions transparent: we pick tests because of **gaps in evidence**, not because we just learned a new annotation.

## 16. Optimizing Cost Without Losing Evidence

Tests can be organized into **feedback tiers**:

~~~mermaid
flowchart LR
    PR["Pull request"] --> FAST["Fast: unit + architecture"]
    FAST --> MED["Medium: slice + module contract"]
    MED --> SLOW["Integration: database + event"]
    SLOW --> CRIT["Critical E2E / reliability"]
    CRIT --> G{"All mandatory<br/>gates pass?"}
    G -- "Yes" --> M["Merge / release"]
    G -- "No" --> F["Fix, inspect evidence"]
~~~

| Tier | Optimization priority | Non-negotiable |
| --- | --- | --- |
| Unit/architecture | Fast, run on every PR | Clear assertions, accurate module discovery |
| Slice | Small context, mock at right seam | Components defining slice behavior must be real |
| Module | Wiring and in-module use cases | Never mock out what you intend to prove |
| Cross-module | End outcome, bounded async wait | Transactions, events, and consumers must be present |
| Infrastructure reliability | Matching database/broker/registry | Failure injection and recovery must be realistic |
| API E2E | A focused set of essential business flows | Real HTTP entry points and public outcomes |

Not every expensive test has to run on a comment edit. However, if a high-risk claim is a merge/release requirement, the job guarding it must **actually run and be enforced**, not merely exist in the repository.

### A Lean Selection Workflow

1. Write the claim and oracle first.
2. Pick the smallest scope where the oracle remains meaningful.
3. Mock dependencies outside the claim; keep components inside the claim real.
4. Choose a sufficiently realistic environment, such as PostgreSQL Testcontainers if SQL dialect is a risk.
5. Verify via a deliberate fault injection that the test catches the error.
6. Place the test into the right CI job and define when it runs.
7. Revisit tests whenever architecture, event contracts, or infrastructure change.

## 17. Test-Type Selection Exercises

### Exercise 1 — Quick Classification

Choose the **smallest test sufficient to prove the claim** and state the assertion:

| Claim | Suggested direction |
| --- | --- |
| A 10% discount must be calculated accurately | Unit test with price and quantity examples |
| Controller returns 400 when JSON is missing a field | `@WebMvcTest` checking validation |
| Native JPA query works properly on PostgreSQL | Database integration/slice with PostgreSQL |
| `orders` module does not import `inventory.internal` | `ApplicationModules.verify()` |
| Real service publishes `OrderPlaced` with right payload | `@ApplicationModuleTest` + `PublishedEvents` |
| After-commit listener causes task to appear | Cross-module integration + await state |
| Retrying the same event creates no duplicate tasks | Reliability test with real consumer and constraints |
| HTTP client can create an order and query its status | `@SpringBootTest(RANDOM_PORT)` / API E2E |

**Additional requirement:** For each row, list **one thing the test does not prove**. For example, `@WebMvcTest` does not test repositories or event consumers by default.

### Exercise 2 — Identifying Missing Evidence

A team reports: "`PublishedEvents` saw `OrderPlaced`; therefore confirmation emails definitely succeed." Point out which claim **is proven**, which **is not**, and propose a consumer test with a fake mail adapter or integration with a test mail server per contract. If delivery guarantees across restarts are needed, add registry or broker checks accordingly.

### Exercise 3 — Choosing BootstrapMode

Suppose `fulfillment` depends on `orders` via public `OrderPlaced`. Compare three options:

- Test placed in `orders` with `STANDALONE`.
- Test placed in `fulfillment` with `DIRECT_DEPENDENCIES`.
- Integration test placed at root with `@SpringBootTest`.

Identify which options **can** bring both producer and consumer beans into the context, which cannot on their own, and why dependency direction is the deciding fact.

### Exercise 4 — Designing a Rollback Check

A use case publishes an event, then encounters an error and rolls back. Write an evidence card with claim, stimulus, observation, oracle, test environment, and non-claims. Explain why checking `shipping.hasTask(id) == false` **immediately after rollback** may be insufficient with an async listener.

### Exercise 5 — Using Negative Controls

Pick two tests from the case study:

1. Architecture verification: intentionally add an invalid import to another module's internal package.
2. Event publisher: intentionally remove `publishEvent(...)`.

Run the corresponding tests, confirm they turn red, and then revert. If a test fails to turn red, fix the environment or oracle before trusting the quality gate.

### Exercise 6 — Designing CI for a Change

Scenario: the team migrates a JPA query to PostgreSQL native SQL and rolls out a durable event publication registry. Update the traceability matrix:

- Which test provides new evidence for SQL dialect/migrations?
- Which test provides evidence for publication restart/retry?
- Should the architecture gate remain?
- Which tests belong in the PR gate and which can run in a separate infrastructure job while still blocking releases?

### Guiding Answers

There is no "one-size-fits-all" answer for all exercises because environments and contracts vary. However, a strong answer must specify **the property to prove**, **the observation point**, **what must not be mocked**, **the expected outcome**, and **evidence limits**. An answer consisting solely of an annotation name without an oracle is an incomplete test-type selection.

## 18. Checklist Before Accepting Test Evidence

- [ ] The claim is stated clearly and is falsifiable.
- [ ] The test exercises the exact entry point or component required by the claim.
- [ ] Assertions observe business or structural outcomes, not merely mock setup.
- [ ] Components determining whether the claim holds are not mocked away.
- [ ] Environment (database, transactions, event registry, broker) is realistic enough for the risk.
- [ ] For async behavior, the test awaits a condition with a timeout rather than relying on fixed `Thread.sleep`.
- [ ] For rollbacks and duplicates, the test verifies the right transaction phase and invariants.
- [ ] Architectural tests are not substituted for behavioral tests or vice versa.
- [ ] At least one reasonable negative control exists for critical tests/rules.
- [ ] Tests are discovered, executed, and enforced by CI at the appropriate gate level.
- [ ] What the test **does not prove** is documented so gaps can be covered when needed.

A test meeting this checklist does not guarantee zero bugs. It helps the team state accurately **which confidence rests on which evidence**, while spotting coverage gaps before incidents occur.

## 19. Key Takeaways

**Choosing the test type based on required evidence** is the central approach when testing Spring Modulith. Unit tests prove pure Java logic; slice tests prove adapter contracts; `@ApplicationModuleTest` proves module-scoped behavior and wiring; `ApplicationModules.verify()` proves dependency/package boundaries are respected; integration tests check transactions, events, and cross-module outcomes; API E2E tests verify flows through public entry points.

Always **state the claim, define the oracle, pick the minimal scope, check non-claims, and wire evidence into your CI quality gate**. For asynchronous systems, explicitly separate publish, commit, consume, and durable recovery. A strong test suite answers not only "green or red," but **"what was just proven, under what conditions, and what remains unproven?"**
