# Avoiding One Test Type for Every Risk

> **Chapter:** Test types  
> **Learning Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith application architectural boundaries, module dependencies, `@ApplicationModuleTest`, events, databases, integration, and CI quality gates.  
> **Core Idea:** No single test type simultaneously provides reliable evidence for business logic, module structure, HTTP, persistence, transactions, asynchronous events, and failure recovery.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why relying **only on unit tests**, **only on `@SpringBootTest`**, **only on E2E**, or **only on `ApplicationModules.verify()`** leaves verification gaps.
2. Classify risks by **fault source**, **impact**, **likelihood**, and **observation point**, instead of picking tests out of tool preference.
3. Assemble a well-balanced test portfolio for a Spring Modulith application: unit, slice, application module, architectural, contract, event/integration, database, and E2E.
4. Distinguish **proving an event was published**, **a transaction committed**, **a listener finished processing**, and **an event can recover on failure**.
5. Pick the smallest Spring context scope that still provides sufficient evidence; understand trade-offs between `@ApplicationModuleTest` and `@SpringBootTest`.
6. Design *negative controls* to verify a test actually catches the failure class it is meant to guard against.
7. Build a risk-based CI quality gate that blocks invalid dependencies and regressions without letting slow tests bottleneck feedback.

**Expected outcome:** When a pull request modifies the `orders` module, you do not say "running all `@SpringBootTest` is enough"; instead, you specify which claims require unit tests, architecture verification, event integration, and E2E, along with why.

## 2. The "One Test Type for Every Risk" Fallacy

A team might write hundreds of unit tests and still break deployment due to misconfigured Spring beans. Another team might have dozens of passing E2E tests while letting the `billing` module import `orders`'s internal repository directly. Another might boot `@SpringBootTest` just to multiply two numbers, slowing down CI while a simple assertion still misses edge cases.

The flaw is not that any particular test type is "bad." The flaw is a **mismatch between the evidence scope and the claim being proven**.

### Seven Common "Monoculture" Patterns

| Relying solely on… | Can still pass when… | Why a gap remains |
| --- | --- | --- |
| **Unit tests with mocks** | Spring beans fail to start, JPA queries are wrong | Mocks do not reproduce real wiring or persistence |
| **`@WebMvcTest`** | Service writes wrong DB data or skips publishing events | Web slice only verifies the loaded MVC layer |
| **`@DataJpaTest`** | Controller mishandles JSON, listener isn't registered | Persistence slice does not traverse other modules |
| **`@ApplicationModuleTest` for producer** | Consumer in another module fails to handle events | Context may exclude consumer listeners |
| **`ApplicationModules.verify()`** | Totals are wrong, exceptions wrong, events missing | Analyzes dependency graph, does not execute use cases |
| **`@SpringBootTest` for everything** | Suite runtime balloons, errors are hard to isolate, edge cases missed | Full context does not automatically create strong assertions |
| **Happy-path E2E** | Duplicate events create duplicate side effects; module boundaries broken | A single success flow does not cover all failure modes |

Each test type produces **one kind of observation**. Never assign a green result more meaning than the scope the test actually exercised.

### "Lots of Tests" Does Not Equal "Diverse Evidence"

Suppose an order endpoint always returns `201 Created` even when downstream persistence fails. Writing 50 tests asserting only status `201` can still miss the bug. One integration test checking the committed order, plus one event integration test observing the consumer's task, provide distinct evidence that 50 status assertions cannot supply.

Therefore, your **test portfolio** must diversify **by risk**, not merely to collect annotations.

## 3. Start from Risk, Not from Annotations

Template for specifying a check:

~~~text
Claim to protect:
    "After an order commits, fulfillment creates a task with the matching orderId."

Risk:
    Listener does not run / transaction did not commit /
    event payload wrong / consumer DB write fails.

Stimulus:
    Invoke placeOrder(...) with valid data.

Observation point (oracle):
    Read the task via the fulfillment API with matching orderId.

Components that must run for real:
    Producer + consumer + transaction + event dispatch + persistence.

Appropriate test type:
    Multi-module integration test; bounded async wait condition.

What remains unproven:
    Whether events survive a restart;
    whether modules have rule-violating package dependencies.
~~~

Choose the tool only after completing a specification like this. If the risk is rounding math, unit tests may suffice. If the risk is a PostgreSQL unique constraint under two racing transactions, tests using H2 or a mocked database may fall short.

### Two Essential Questions

**Question 1: Which layer can fail?** Logic, web adapter, JPA, Spring wiring, module boundaries, events, transactions, networking, or external infrastructure?

**Question 2: Where must evidence be observed?** Java return values, exceptions, HTTP responses, DB rows, published events, consumer side effects, or the dependency graph?

A test is well chosen when it exercises **the layer that can fail** and asserts **an output capable of falsifying the claim**.

## 4. Risk → Test Type → Evidence Matrix

| Real risk | Preferred test type | Assertion / evidence | What cannot substitute for it |
| --- | --- | --- | --- |
| Wrong total calculation | Unit | Exact `BigDecimal` across boundary data | Does not need full application startup |
| Wrong HTTP validation | `@WebMvcTest` | Status `400`, error JSON per contract | Service unit tests do not test MVC binding |
| Broken JPA mapping/query | `@DataJpaTest` | Save/find/query and constraints | Mocked repositories do not test SQL |
| Module API fails to wire beans | `@ApplicationModuleTest` | Call public API via real bean | `new Service()` unit tests do not check wiring |
| Module imports `internal` package | Architectural test | `ApplicationModules.verify()` catches violation | Passing E2E does not prove boundaries |
| Consumer misuses public API | Contract/integration test | Inputs/returns/exceptions match contract | Java compilation misses semantic changes |
| Producer forgets to publish event | Module test + `PublishedEvents` | Event matches type/payload | Consumer mocks do not prove real publishing |
| Event unhandled after commit | Cross-module integration | Task appears after commit | `PublishedEvents` does not prove consumer execution |
| Duplicate events cause double effects | Reliability integration | Idempotency, retry state | Single-event happy path is insufficient |
| Query relies on PostgreSQL dialect | Testcontainers with PostgreSQL | SQL/migrations/constraints work | H2 does not fully represent production |
| HTTP entry point fails end-to-end | API E2E | POST then GET outcome, matching ID | Direct Java service calls do not check HTTP |
| Events lost across restarts | Durable publication/recovery test | Pending state recovers and resumes | In-process tests do not prove durability |

This table does not imply **one risk always needs exactly one test**. For example, changing `OrderPlaced` may require a producer module test, event contract test, consumer integration test, and architectural test to inspect different facets of the same change.

## 5. Running Case Study: orders → fulfillment

Suppose a Spring Modulith retail application has two modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/                              # application module
│   ├── OrderManagement.java             # public API
│   ├── OrderPlaced.java                 # public event
│   └── internal/
│       ├── OrderApplicationService.java
│       ├── domain/OrderTotalCalculator.java
│       ├── web/OrderController.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/                         # application module
    ├── FulfillmentQueries.java          # public API
    └── internal/
        ├── OrderFulfillmentListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

Under Spring Modulith's default module detection strategy, `orders` and `fulfillment` are application modules, each module's root package is its default API, and `internal` is implementation.

### Contract and Business Flow

- `OrderManagement.placeOrder(customerId, amount)` creates an order and returns `orderId`.
- `orders` publishes `OrderPlaced(orderId)` within the order-creation transaction.
- `fulfillment` receives the event after the order-creation transaction commits and creates a task.
- `FulfillmentQueries.hasTask(orderId)` reports whether the task exists.
- REST API `POST /api/orders` can invoke `OrderManagement` and `GET /api/fulfillments/{id}` can observe the outcome.

~~~mermaid
flowchart LR
    H["HTTP entry point"] --> O["orders service"]
    O --> DB1[("Orders DB")]
    O --> E["OrderPlaced"]
    E --> L["fulfillment listener"]
    L --> DB2[("Fulfillment DB")]
    L --> Q["FulfillmentQueries"]
    A["Architecture test"] -. "checks dependencies<br/>and API boundaries" .-> O
    A -. "checks dependencies" .-> L
~~~

**Distinguishing dependency direction:** At runtime flow goes from `orders` to `fulfillment` via events, yet `fulfillment`'s listener imports `orders.OrderPlaced`, so the static dependency is **`fulfillment → orders`**. The `orders` module never imports `fulfillment`'s implementation.

### Independent Claims

| ID | Claim | What if you only have happy-path E2E? |
| --- | --- | --- |
| R1 | Totals and domain validation are right | May miss boundaries and input combinations |
| R2 | HTTP JSON/validation works | May test only valid requests |
| R3 | Order JPA mapping and queries work | May miss special constraints/SQL |
| R4 | Beans inside `orders` wire properly | E2E may catch it, yet root-cause diagnosis is slow |
| R5 | Package/dependency boundaries are valid | Can compile and pass E2E despite bad imports |
| R6 | Event published with right type/payload | E2E may just time out without pinpointing publisher |
| R7 | Consumer runs after commit | Must observe side effects, not just POST status |
| R8 | Duplicates/retries create no double effects | One successful event proves nothing here |
| R9 | HTTP journey works across modules | Unit/module tests skip the network entry point |

The test suite should assign **each risk to the layer closest to its failure source**, while keeping a focused set of integration/E2E tests to connect layers together.

## 6. Unit Tests for Logic Risks: Fast but Limited

Business example:

~~~java
package com.example.shop.orders.internal.domain;

import java.math.BigDecimal;

public final class OrderTotalCalculator {

    public BigDecimal total(BigDecimal unitPrice, int quantity) {
        if (unitPrice == null ||
                unitPrice.signum() < 0 ||
                quantity <= 0) {
            throw new IllegalArgumentException("Invalid line");
        }

        return unitPrice.multiply(
                BigDecimal.valueOf(quantity));
    }
}
~~~

Pure Java JUnit test:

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
    void uses_decimal_arithmetic() {
        assertThat(calculator.total(
                new BigDecimal("19.99"), 3))
                .isEqualByComparingTo("59.97");
    }

    @Test
    void rejects_non_positive_quantity() {
        assertThatThrownBy(() -> calculator.total(
                new BigDecimal("19.99"), 0))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

**Evidence:** Total calculation and validation logic match expectations for tested inputs.

**Does not prove:** Spring DI, `@Transactional`, JPA mapping, HTTP routing, or event listeners. Thus **writing only unit tests** for every risk in a Spring Modulith application falls short.

Conversely, putting `@SpringBootTest` on the class above while still only calling `new OrderTotalCalculator()` creates a Spring context without expanding evidence. Avoid that waste.

## 7. Slice Tests: Protecting Adapters Without Booting the Whole App

### 7.1. Web Adapter: @WebMvcTest

When you need to prove an HTTP request missing `customerId` is rejected, the web slice runs Spring MVC mapping, Bean Validation, and JSON binding while mocking the service.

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

**Assumptions:** `OrderController` uses a request DTO with `@Valid` and `@NotBlank` on `customerId`. This is an illustrative test snippet for an existing controller, not the full controller source.

`@MockitoBean` was introduced in Spring Framework 6.2 (typically Spring Boot 3.4+); older Boot projects may use `@MockBean`. Pick the annotation matching your actual version.

**Proven:** Within the configured MVC slice, the request is rejected with status `400`. **Unproven:** Whether the real service and repository work. Mocking is the right choice here because **the service is outside what is being verified**.

### 7.2. Persistence Adapter: @DataJpaTest

When the risk involves entity mapping, repository queries, or database constraints, use the persistence slice:

~~~java
package com.example.shop.orders.internal.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository orders;

    @Test
    void saves_and_finds_an_order() {
        var saved = orders.save(
                new OrderEntity("CUS-01"));

        orders.flush();

        assertThat(orders.findById(saved.getId()))
                .isPresent();
    }
}
~~~

**Assumptions:** `OrderEntity` has a constructor taking `customerId` and the repository is defined properly. `@DataJpaTest` typically wraps test methods in a rolled-back transaction and may substitute an embedded database per configuration.

**Proven:** JPA mapping and repository behavior against the test database. **Unproven:** Whether an event consumer runs after commit, since the test transaction may roll back.

### Different Risks Need Different Slices

- `@JsonTest` fits serialization/deserialization.
- `@RestClientTest` fits HTTP client adapters and response mapping.
- `@WebMvcTest` fits MVC contracts within slice scope.
- `@DataJpaTest` fits persistence adapters.

Do not use `@WebMvcTest` alone to claim SQL queries work, and do not use `@DataJpaTest` alone to claim REST APIs emit valid JSON.

## 8. Architectural Tests: Guarding What Behavioral Tests Miss

A Spring Modulith-specific risk is one module accessing another module's internal implementation, even when the code still compiles.

Example invalid reference inside `fulfillment`:

~~~java
// Violates the orders module's default boundary:
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

`OrderEntity` may be declared Java `public`, yet it **is not part of the public API** of the `orders` application module. An order-creation E2E test can still pass despite this dependency.

Architectural test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void module_dependencies_and_packages_are_valid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` analyzes the module model and architectural rules, such as dependency cycles, access outside module APIs, and declared dependency limits.

### Intentional Dependency Restrictions

Suppose `fulfillment` is permitted to depend only on `orders`. You can declare in `fulfillment/package-info.java`:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.fulfillment;

import org.springframework.modulith.ApplicationModule;
~~~

Update it only when the architecture truly changes; never add all modules to the whitelist just to pass tests.

**Evidence:** Dependencies and module API visibility conform to the detected model. **Does not prove:** That services inject cleanly or business logic works. Therefore **relying only on `ApplicationModules.verify()`** is insufficient for runtime risks.

### Negative Control

On a practice branch, deliberately have `fulfillment` reference `orders.internal.persistence.OrderEntity`, then run `ModuleArchitectureTest`. The test must turn red and identify the disallowed edge. Then revert. If it stays green, inspect package detection, named interfaces, and active rules.

## 9. @ApplicationModuleTest: Proving Real Module Execution

`@ApplicationModuleTest` sits between unit/slice tests and full integration. It starts a Spring context scoped to an application module and dependencies per bootstrap mode.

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
    void creates_order_through_public_api() {
        long id = orders.placeOrder("CUS-02");

        assertThat(id).isPositive();
    }
}
~~~

This snippet assumes the module provides `OrderManagement.placeOrder(String)` and suitable datasource/test fixtures. In a real test, also verify order state through the module's query API; **asserting only a positive ID is relatively weak evidence**.

### Three Bootstrap Scopes

| Mode | Modules included in context | When to use |
| --- | --- | --- |
| `STANDALONE` | Test's module | Internal use cases needing no real external dependencies |
| `DIRECT_DEPENDENCIES` | Test's module and direct dependencies | Need real contracts/beans from called modules |
| `ALL_DEPENDENCIES` | Test's module and transitive dependencies | Flow requires a dependency chain per design |

A test placed in `orders` with `DIRECT_DEPENDENCIES` **does not automatically load `fulfillment`** merely because `fulfillment` subscribes to `OrderPlaced`. The static dependency is `fulfillment → orders`; when selecting bootstrap mode, check **the dependency direction of the test's module**.

**Abusing wide modes:** Switching every test to `ALL_DEPENDENCIES` or `@SpringBootTest` just to silence missing-bean errors slows down the suite and can mask a poorly designed dependency or module boundary.

## 10. PublishedEvents: Evidence About the Publisher, Not the Consumer

When `orders` publishes `OrderPlaced`, a module test can observe the event:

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
    void publishes_order_placed_for_new_order(
            PublishedEvents events) {

        long id = orders.placeOrder("CUS-03");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
~~~

**Assumptions:** `orders.OrderPlaced` is a public event type with `orderId()`; `OrderManagement` publishes the event in its use case; the test has an appropriate datasource.

**Evidence:** At least one `OrderPlaced` was published with the matching payload. `anySatisfy(...)` does not prove **exactly one event**; to enforce cardinality, add a count assertion using your library version's API.

**Does not prove:** That the producer committed, the consumer listener ran, consumer side effects committed, the event registry is durable, or retries survive restarts. If the question is "did `fulfillment` create a task?", use a different test.

### Event Contract Boundaries

`OrderPlaced` belongs in `orders`'s public API and must not carry JPA entities, repositories, or internal types. If an event changes types/fields, you may need payload and serialization contract tests when crossing to an external broker outside the JVM. Architectural tests catch invalid imports, not semantic shifts in event payloads.

## 11. Integration Tests: Proving Consumers Process After Commit

A very different risk from producer publication is: **is the listener registered and does the side effect appear?**

Suppose `fulfillment` has an `@ApplicationModuleListener` handling `OrderPlaced`, creating a task, and exposing `FulfillmentQueries.hasTask(orderId)`. With matching Spring Modulith configuration, this listener typically runs asynchronously after the producer's transaction commits, in its own transaction.

The integration test needs both modules and a database:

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
    void creates_task_after_order_commit() {
        long orderId = orders.placeOrder("CUS-04");

        await()
                .atMost(Duration.ofSeconds(10))
                .untilAsserted(() ->
                        assertThat(fulfillment.hasTask(orderId)).isTrue());
    }
}
~~~

This is a **test skeleton for an application that already implements the repositories, transaction manager, listener, and datasource**. It will not run standalone without those components.

**Evidence:** Within the test context and infrastructure, the order command results in a task readable through the consumer API. Awaitility waits for a real condition with a timeout rather than relying on `Thread.sleep(...)`.

### Why Not Put @Transactional on the Test?

If a test **calls beans directly** and carries `@Transactional`, the service transaction usually joins the test transaction, which the test framework may later roll back. Listeners running in the `AFTER_COMMIT` phase never see a real commit. The test above lets the service-managed transaction commit on its own.

If a test sends HTTP requests through an embedded server, server-side and client-test transactions are separate boundaries; `@Transactional` on the client test does not roll back server-committed database changes. Always know which boundary you are testing.

### Negative Assertion Pitfall

Asserting `assertThat(fulfillment.hasTask(id)).isFalse()` immediately after a rollback **does not by itself prove** a task won't appear moments later. For asynchronous listeners, test rollback/dispatch with suitable mechanisms, inspect transaction state or the publication registry, and control the test's timing window and synchronization.

## 12. Reliability Tests: Duplicates, Retries, and Real Databases

**Risk:** A listener receives the same event multiple times due to retries, concurrent delivery, or replay. A happy-path integration test does not prove idempotency.

~~~text
Event OrderPlaced(42) attempt 1 → fulfillment_task(order_id=42)
Event OrderPlaced(42) attempt 2 → must cause no duplicate side effects
~~~

### Cases to Verify

| Case | Desired evidence |
| --- | --- |
| Two sequential deliveries | Still one valid task; handler throws no unhandled error |
| Two concurrent deliveries | No two tasks created; duplicate race handled cleanly |
| Transient consumer failure | Status/retries match configured policy |
| Producer rollback | No side effects from rolled-back transactions |
| Restart before completion | Pending publications recover if durability is required |
| Event schema change | Consumer reads or rejects per compatibility policy |

**Why "row count = 1" is not enough:** If the database has a unique constraint yet the second delivery repeatedly throws unhandled exceptions, data stays at one row while retries may get stuck in a loop. Tests must verify both **business state and failure handling** per policy.

Race condition example:

~~~text
Listener A: existsByOrderId(42) -> false
Listener B: existsByOrderId(42) -> false
Listener A: INSERT(42) -> commit
Listener B: INSERT(42) -> unique violation
~~~

A production design needs database constraints paired with idempotent operations, such as upserts or safe duplicate-exception handling. Never assume "check before insert" suffices under concurrency.

### Durable Publication Registry

Spring Modulith supports managing event publications with various durable adapters. **Persistence, resubmission, and retry behavior depend on the specific adapter, dependencies, and configuration.** Single-JVM tests do not prove events survive restarts.

If the business risk is losing fulfillment orders during an app crash, you need failure/restart tests against retained real storage, not just `PublishedEvents`.

### Match the Database to the Risk

H2 works well for fast feedback on simple mappings/flows, yet does not fully mirror PostgreSQL SQL dialects, locking, isolation, or constraints. When risks live in those traits, use PostgreSQL Testcontainers or a production-compatible database.

The slower speed of Testcontainers is a **cost traded for real evidence**, not a bad optimization. What is wrong is using containers for simple multiplication, or mocking the database when verifying real races/transactions.

## 13. Contract Tests: Green Compilation Does Not Mean the API Still Matches

Two modules can import the exact right public interface and still mismatch in **semantics**.

Suppose the `inventory` module exposes:

~~~java
package com.example.shop.inventory;

import java.util.Optional;

public interface StockAvailability {

    /**
     * Empty if SKU is unknown.
     * Throws IllegalArgumentException if quantity is not positive.
     */
    Optional<Boolean> canReserve(String sku, int quantity);
}
~~~

If the implementation changes from `Optional.empty()` to `Optional.of(false)` for unknown SKUs, the Java signature stays identical and `ApplicationModules.verify()` still passes. Yet the consumer module may treat those two states very differently.

**Provider contract tests** should inject the API's real bean and assert inputs/returns/exceptions against the contract. **Consumer-facing tests** should exercise the calling module's use cases with the real provider (when verifying collaboration), for example:

~~~java
package com.example.shop.ordering;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingInventoryContractTest {
    // Placed in the ordering module,
    // invokes ordering's API and verifies results
    // received through inventory's public API.
}
~~~

This snippet is a bootstrap-mode skeleton, not a complete test. It assumes `ordering` directly depends on `inventory`. If the module graph lacks that edge, this mode will not bring `inventory` into the context automatically.

**Do not substitute architectural verification for behavioral contract tests.** Nor use provider mock tests as proof that the real provider honors its contract.

## 14. E2E Tests: Essential, Yet Should Not Carry Every Case

When the requirement is "a client sends real HTTP and eventually reads the outcome at a public endpoint," use API E2E with an embedded server:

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
    void order_reaches_fulfillment_via_http() {
        var response = http.postForEntity(
                "/api/orders",
                Map.of("customerId", "CUS-E2E",
                       "amount", 120.00),
                JsonNode.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        long orderId = response.getBody()
                .path("orderId").asLong();

        assertThat(orderId).isPositive();

        await().atMost(Duration.ofSeconds(15))
                .untilAsserted(() -> {
                    var result = http.getForEntity(
                            "/api/fulfillments/{id}",
                            JsonNode.class,
                            orderId);

                    assertThat(result.getStatusCode())
                            .isEqualTo(HttpStatus.OK);
                    assertThat(result.getBody()
                            .path("orderId").asLong())
                            .isEqualTo(orderId);
                });
    }
}
~~~

**Assumptions:** REST controllers, JSON contracts, event listeners, and the database are implemented. In CI, use non-colliding test data across tests, such as unique generated customer IDs. This example illustrates E2E structure; adjust endpoints, authentication, bodies, and schemas to match your real contract.

**Evidence:** HTTP requests traverse the entry point, Spring beans, transactions, events, and read endpoint in the test environment. **Does not prove:** That browser/UI works without a browser, external services work when faked, or every duplicate/retry bug is covered.

### Why Not Cram Every Assertion into E2E?

- Starting the full application, database, and HTTP server usually costs far more than unit/slice tests.
- When an E2E test times out, many layers could be at fault: MVC, service, JPA, events, thread pools, transactions, listeners, or queries.
- E2E tests often exercise one happy-path dataset, missing edge cases.
- E2E tests pass even when a module illegally imports internal classes.

Reserve **key business journeys** for the E2E quality gate, while testing most logic and contracts closer to their fault sources.

## 15. Picking the Right Mix for Specific Changes

Not every pull request needs a new test at every single layer. Pick based on **what changed and what new risks arose**.

| Change | Primary tests | Additional tests when needed |
| --- | --- | --- |
| Tax formula change | Unit tests with edge cases | Module test if wiring/currency policy changed |
| Add JSON validation | Web slice | API E2E if a critical public contract changed |
| Switch JPQL query to native PostgreSQL | JPA integration with PostgreSQL | Module integration test for the use case |
| Move class across module packages | `ApplicationModules.verify()` | Module test for new bean wiring |
| Change public `OrderManagement` signature | Compile + provider/consumer contracts | E2E if HTTP contract changed |
| Change `OrderPlaced` payload | Producer `PublishedEvents` + consumer contract | Integration test with real listener |
| Switch listener to async after commit | Cross-module transaction/event integration | Rollback/failure timing tests |
| Add event retries | Registry/reliability integration | E2E for essential flows |
| Add security to an endpoint | Web/security slice | HTTP E2E with real test credentials |
| Upgrade Spring Boot/Modulith | Context/module/architecture + integration smoke | E2E on critical flows |

**Prioritization rule:** Place tests where the change can break, then add one higher layer to verify the seam whenever dependencies, transactions, or protocols carry risk.

There is no fixed unit/integration/E2E percentage valid for every project. A persistence-heavy event-driven application needs more integration tests than a pure-Java algorithm library.

## 16. Designing a Test Portfolio Around "Evidence Gaps"

A balanced portfolio for the case study might look like:

| Test | Primary risk | Observation point | Unproven |
| --- | --- | --- | --- |
| `OrderTotalCalculatorTest` | Monetary logic | `BigDecimal` | Spring wiring |
| `OrderControllerWebTest` | MVC validation | `MockMvc` status/JSON | Real repository |
| `OrderRepositoryTest` | JPA mapping | Queries/flush | Event consumer |
| `OrdersModuleTest` | Module wiring/use cases | `OrderManagement` | HTTP entry point |
| `ModuleArchitectureTest` | Dependencies/packages | `ApplicationModules.verify()` | Business behavior |
| `OrderPublicationTest` | Producer contract | `PublishedEvents` | Consumer commit |
| `OrdersFulfillmentIntegrationTest` | After-commit communication | `FulfillmentQueries.hasTask(id)` | Durability on restart |
| `FulfillmentRetryTest` | Idempotency/retries | DB state + publication state | Every real-world failure mode |
| `OrderJourneyE2ETest` | HTTP journey | POST + eventual GET | Every edge case |
| `PublicApiContractTest` | Java API contract | Method results/exceptions | External broker wire format |

Do not treat this table as a mandate to "write exactly ten classes." It is a **claim map** for evaluating coverage by risk. A team may combine several claims into one class if it keeps evidence clear, while keeping test names and assertions distinct.

### Evidence Traceability

~~~mermaid
flowchart TD
    R["Risk list"] --> CL["Verifiable claims"]
    CL --> OR["Oracle & observation"]
    OR --> UT["Unit / slice"]
    OR --> MT["Module / architecture"]
    OR --> IT["Integration / reliability"]
    OR --> ET["E2E"]
    UT --> CI["CI gates"]
    MT --> CI
    IT --> CI
    ET --> CI
~~~

An uncovered claim in the table is a gap to review—never paper over it by writing "ran `@SpringBootTest`" without matching assertions.

## 17. CI Quality Gates: Diversify by Risk, Not Only by Speed

A pipeline can layer checks to give fast feedback while preserving necessary heavier tests:

~~~mermaid
flowchart LR
    PR["Pull request"] --> F["Fast gate<br/>unit + architecture"]
    F --> M["Module gate<br/>slice + @ApplicationModuleTest"]
    M --> I["Integration gate<br/>DB + event + contract"]
    I --> E["Critical E2E / reliability"]
    E --> D{"All mandatory<br/>gates pass?"}
    D -- "Yes" --> OK["Allow merge/release"]
    D -- "No" --> FIX["Fix errors"]
~~~

| Gate | Primary defects to catch | Suggested cadence |
| --- | --- | --- |
| **Unit** | Logic, validation, edge cases | Every PR |
| **Architectural verification** | Invalid API imports, cycles, `allowedDependencies` | Every PR; mandatory |
| **Slice** | HTTP/JPA/JSON adapters | Every PR |
| **Module** | Spring wiring and in-module use cases | Every PR touching affected modules |
| **Contract** | Incompatible Java/event APIs | Every relevant PR or full suite |
| **Cross-module integration** | Transactions, listeners, DB | Every PR for critical flows |
| **Reliability** | Duplicates/retries/durable publications | Infra-enabled CI; pre-merge/release by risk |
| **E2E** | Request from entry point to final outcome | Selected essential journeys |

### Never Use Slowness as an Excuse to Drop Architecture Checks

Architectural tests with `ApplicationModules.verify()` need no Spring context startup; they are usually a reasonably priced gate. If CI feels slow, measure context cache usage, database/container startup, and unnecessary `@SpringBootTest`s before cutting coverage.

### Yet Do Not Cram Everything into a Single Job Either

Splitting unit/architecture and integration/E2E into separate jobs can speed up early feedback, provided mandatory jobs still run. Audit test discovery/tags/includes so no test layer is accidentally skipped. Parallelizing many jobs consumes extra compute and cold context/container startups, so measure in your real environment.

### Controlling Flakiness

Asynchronous event tests must await a **specific condition with a timeout**; never use fixed `Thread.sleep(...)`. Database fixtures must be isolated and independent of test order. When timeouts happen, preserve publisher, listener, transaction, and database logs for diagnosis.

Never disable a "flaky" reliability test without investigating races, shared state, executors, or CI configuration. An intermittent test often reveals a real flaw in asynchronous design.

## 18. Anti-Patterns to Spot During Pull Request Reviews

| Review claim | Why it is insufficient | Follow-up question to ask |
| --- | --- | --- |
| "We have 100% unit coverage, so no integration tests needed." | Unit mocks skip wiring/database/events | Which runtime dependencies have never run for real? |
| "E2E passed, so package dependencies must be clean." | Java `public` can still allow imports into `internal` | Is `ApplicationModules.verify()` running? |
| "`PublishedEvents` has OrderPlaced, so shipping processed it." | Publisher is not the consumer | Which task committed and where was it observed? |
| "`@SpringBootTest` on every test is safest." | Full context does not fix weak assertions | Could unit/slice/module tests cut cost without losing evidence? |
| "H2 passes, so PostgreSQL will pass." | Dialects/constraints/locking differ | Which SQL/migrations must run on a compatible DB? |
| "No task right after rollback, so no event fired." | Slow async execution also returns `false` | How were commit/dispatch phases observed? |
| "Unique key guarantees complete idempotency." | Concurrent duplicates can still cause errors/retries | Does the handler recover safely from duplicates? |
| "No contract tests needed; the compiler checks types." | Semantics can shift while signatures stay identical | Do returns/exceptions/payloads still match expectations? |
| "Tests are slow; drop this gate." | Loses protection if the gate guards real risk | Is the bottleneck context, containers, or test logic? |

**Review rule:** Every "it's tested" claim should name **which test, what it observed, in which environment, and what remains unproven**.

## 19. Hands-On Exercises

### Exercise A — Assigning Risks to the Right Test Type

Given these requirements:

1. Totals avoid `double` rounding errors.
2. Controller returns HTTP 400 if `customerId` is missing.
3. `orders` does not import `fulfillment.internal`.
4. `OrderPlaced` carries the right `orderId`.
5. After-commit listener creates a task.
6. PostgreSQL unique constraint blocks duplicate tasks.
7. Events can still recover after a restart.
8. Client creates an order over HTTP and reads the task over HTTP.

For each requirement, pick the smallest test type with **sufficient evidence**, describe the oracle, and name one thing that test does not prove.

### Exercise B — Catching the Failure of "Unit Tests Only"

A team writes `OrderApplicationServiceTest`, mocking `OrderRepository` and `ApplicationEventPublisher`. All tests pass, yet production fails to instantiate the fulfillment listener bean.

Propose at least two additional checks: one module/integration test verifying Spring wiring, and one integration test observing the consumer's side effect. Explain why the unit mock test remains useful and should not be deleted.

### Exercise C — Catching the Failure of "E2E Only"

An E2E test sends POST and GET successfully. Later, a developer imports `orders.internal.persistence.OrderEntity` directly from `fulfillment`. Write `ModuleArchitectureTest` and explain why E2E does not necessarily fail.

Next, temporarily introduce the violation on a practice branch to confirm the architecture test fails, then revert.

### Exercise D — Catching the Failure of "PublishedEvents Only"

The producer test observes `OrderPlaced` with the right type and ID. Someone removes `@ApplicationModuleListener` from the consumer listener, yet the producer test stays green.

Write a two-module integration test with a committed transaction and Awaitility waiting on `FulfillmentQueries.hasTask(orderId)`. Point out the difference between **event published** and **event handled**.

### Exercise E — Designing Anti-Duplicate Tests

Suppose `fulfillment` uses `existsByOrderId(...)` then `save(...)`. Design both a sequential redelivery test and a concurrent delivery test. Propose a database idempotency mechanism and verify duplicate errors are handled per policy rather than merely counting rows.

### Exercise F — Building a Quality Gate for a PR

A PR changes `OrderPlaced`, a JPA query, and async listener configuration. Create a table listing:

- New claims/risks.
- Tests to run.
- Required infrastructure: Spring context, DB, registry/broker.
- Assertions capable of falsifying each claim.
- CI job and merge/release conditions.

Do not accept a row that merely says "`@SpringBootTest`" without specifying the evidence.

### Self-Assessment Rubric

| Criterion | Needs work | Proficient |
| --- | --- | --- |
| Risk classification | Lists only tools | Identifies failure modes and impact |
| Test type choice | Defaults to one type for all | Picks smallest scope with sufficient evidence |
| Assertions | Checks only that no exception occurred | Verifies specific outputs/states/violations |
| Boundaries | Claims passing tests mean everything works | States non-claims for each test |
| Architecture | Skips `verify()` | Maintains an independent boundary test |
| Asynchronous behavior | Fixed `sleep` or premature assertions | Awaits condition, real transactions, bounded timeout |
| CI | Tests exist but may be skipped | Jobs run and block according to risk |

## 20. Checklist to Avoid "One Test Type for Everything"

- [ ] Verifiable claims are written by risk, not merely by desired annotation.
- [ ] Unit tests cover pure Java logic and important edge cases.
- [ ] Slice tests verify real adapters without booting the full app.
- [ ] Module-scoped bean wiring and behavior are verified where needed.
- [ ] `ApplicationModules.verify()` runs to guard packages, APIs, and `allowedDependencies`.
- [ ] Contract tests cover public APIs or events with important consumers.
- [ ] Producer event emission is distinguished from consumer side effects.
- [ ] Real transaction commits are verified when testing after-commit listeners.
- [ ] Real/production-like database strategies cover critical SQL and constraints.
- [ ] Duplicate/retry/idempotency behavior is tested whenever events can be redelivered.
- [ ] E2E tests focus on high-value public journeys rather than replacing lower-level tests.
- [ ] Mocks/fakes and the resulting unproven gaps are explicitly documented.
- [ ] Negative controls exist for key rules and tests.
- [ ] Tests are wired into CI by risk level and protected against silent skipping.
- [ ] Spring context/Testcontainers costs are measured before cutting coverage.

## 21. Key Takeaways

**Do not use one test type for every risk.** Unit tests protect logic fast and clearly; slice tests verify adapters; `@ApplicationModuleTest` tests in-module wiring and use cases; `ApplicationModules.verify()` guards dependency boundaries; contract tests check module APIs; integration tests prove transactions, events, and consumers; reliability tests protect retries and idempotency; E2E tests verify journeys through public entry points.

A strong test portfolio does not require every test to be huge, nor every test to be tiny. It requires **the right evidence at the right layer**, clearly stated limitations, and a CI quality gate strong enough to block both invalid dependencies and behavioral regressions in Spring Modulith.
