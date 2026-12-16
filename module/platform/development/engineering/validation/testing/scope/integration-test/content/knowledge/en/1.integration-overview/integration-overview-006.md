# Environment Fidelity, Feedback Speed, and Maintenance Cost

In integration testing, **the more production-like components you stand up, the better your chance of catching real interaction bugs**, yet preparing the environment typically takes longer, isolating state becomes harder, and maintenance costs rise. Conversely, a test using all mocks can run very fast while missing SQL, mapping, transaction, connection configuration, or messaging protocol bugs.

The design problem is not choosing *the most realistic environment at any cost*. The goal is **achieving enough fidelity to catch the class of bugs you care about, at acceptable feedback speed and maintenance cost**. This is an engineering trade-off repeated at every boundary across APIs, services, databases, message brokers, and external systems.

This lesson belongs to the **Integration Overview** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: learning how to verify real interactions with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so the test suite stays reliable in CI.

## 1. Three Criteria to Optimize Together

| Criterion | Core Question | Evaluation Signals |
|---|---|---|
| **Environment fidelity** | Does the test reproduce production characteristics capable of causing bugs? | Same database engine, schema/migrations, transactions, serializers, broker, HTTP contract, relevant configuration. |
| **Feedback speed** | How soon after editing code does a developer learn whether a change broke something? | Startup time, execution time, resource wait time, p95 suite completion time, time to diagnose failures. |
| **Maintenance cost** | How much effort does it take to keep the test trustworthy across system changes? | Fixture complexity, stability, data cleanup work, image upgrades, updating tests on contract changes, triaging flaky tests. |

These three criteria interact, yet form no rigid rule. A sensibly reused PostgreSQL container can be both more faithful than H2 and cheaper to maintain than a complex set of SQL mocks. On the other hand, a shared staging environment spanning many systems may closely resemble production components yet prove unreliable because data and load are mutated by others.

### 1.1. Fidelity Has Multiple Dimensions

Avoid applying a single "real" or "fake" label to an entire environment. A test can have high database fidelity while simulating the payment gateway.

| Fidelity Dimension | Example Divergence from Production | Bugs at Risk of Slipping Through |
|---|---|---|
| **Application execution** | Calling methods directly instead of going through the HTTP controller | JSON serialization, validation, routing, security filters, mapping errors to HTTP status. |
| **Database** | Using H2 instead of PostgreSQL | SQL dialect, `jsonb` types, constraints, locking, transaction isolation, migrations. |
| **Transactions** | Running everything inside a single test-opened transaction | Commit hooks, cross-transaction visibility, rollback behavior, post-commit events. |
| **Messaging** | Calling the consumer as a plain method | Serialization, topics/queues, partitions, offset/ack, retries, duplicate delivery. |
| **HTTP dependencies** | Mock object returning a fixed DTO | HTTP status/headers, timeouts, network errors, schema, authentication, and retry handling. |
| **Deployment/configuration** | Running an arbitrary profile different from deployed config | Wrong environment variables, pool config, TLS, secret bindings, network policies. |

**Rule:** raise fidelity along the exact dimension carrying the risk. To test PostgreSQL queries, use real PostgreSQL; do not spin up Kafka if the test never touches messaging. To test timeout handling on an external API, an HTTP stub controls timeouts more accurately and repeatably than calling a live service.

### 1.2. Feedback Speed Is More Than Method Runtime

We can approximate it as:

```text
Time to useful feedback
  = environment preparation time
  + test execution time
  + wait/rerun time from unstable failures
  + root-cause investigation time when a test turns red
```

A 90-second suite with clear failure reports can be more productive than a 45-second suite that fails intermittently and forces developers to rerun repeatedly. Therefore measure **end-to-end completion time and reliability**, not only the fastest green run.

In CI, also track Docker image pull/wait time, number of containers started, dependency caching, parallelizability, and contention over shared resources. Optimizing runtime by removing the interactions that needed verification undermines the purpose of the test.

### 1.3. Maintenance Cost Includes Both Effort and Loss of Trust

Cost is not limited to updating tests when a field is renamed. It also includes "hidden" expenses:

- Oversized fixtures make it hard for editors to tell which data pertains to the scenario.
- Tests depend on execution order, wall-clock time, network, or leftover state.
- Every red CI run requires digging through logs of multiple services to find the cause.
- Stubs lag behind provider contract updates.
- Shared staging environments prevent teams from reproducing failures locally.

A red flag is when **the development team starts treating red tests as normal**. A noisy suite loses its value at blocking real bugs, regardless of high code coverage.

## 2. Integration Test Environment Tiers

The table below describes common setups. "Fast/slow" and "low/high" are relative, depending on the application and infrastructure.

| Setup | Prominent Fidelity | Feedback Speed | Maintenance Burden | When to Use |
|---|---|---|---|---|
| Unit test with mocked collaborators | Logic of a single unit; very few real interactions | Very fast | Low initially, can rise if mocks couple tightly to implementation | Business rules, conditional branches, calculations. |
| Controller/slice test with simulated collaborators | HTTP mapping, binding, validation, or a narrow layer | Fast | Low to moderate | Checking API surface; insufficient to prove database operation. |
| Spring context + in-memory database | Mapping/JPA in certain cases | Fast to moderate | Moderate; rises if working around SQL differences | App genuinely uses an in-memory DB, or dialect-independent checks. |
| Spring context + PostgreSQL Testcontainers | JDBC/JPA, constraints, schema, migrations, and transactions on the right engine | Moderate | Moderate; managing images, Docker, seed/cleanup | Repositories, services, and APIs needing real persistence verification. |
| Spring context + database + broker container | Persistence, serialization, publish/consume, retry/ack | Slower | Moderate to high | Event flows and producer/consumer interaction bugs. |
| End-to-end on a production-like environment calling real external services | Multiple components and deployment configuration | Usually slow, variable | High; sensitive to shared resources | Critical cross-system journeys, pre-release smoke tests, controlled compatibility testing. |

One test layer does not fully replace another. A system needs **multiple fidelity tiers**, arranged by risk and run frequency. Behaviors provable with unit tests do not need to be re-verified through both a database and a broker across hundreds of integration tests.

> **Important distinction:** Testcontainers provides real dependent services inside containers, yet does not automatically make the entire test identical to production. Application code, configuration, network topology, permissions, and deployment procedures can still differ.

## 3. Running Example: Ordering Service

Consider a Spring Boot service receiving order creation requests. The API calls `OrderService`; the service saves the order in PostgreSQL, optionally calls a payment gateway over HTTP, and emits an `OrderCreated` event to a broker for the inventory service to process.

```mermaid
flowchart LR
    A["HTTP client"] --> B["OrderController"]
    B --> C["OrderService"]
    C --> D[("PostgreSQL")]
    C --> E["Payment HTTP API"]
    C --> F[("Message broker")]
    F --> G["Inventory consumer"]
```

Suppose we face different risks:

1. The API returns `201 Created`, yet the transaction fails to commit due to a constraint violation.
2. In the real environment, a SQL query is incompatible with PostgreSQL.
3. The event is published before the transaction commits; the consumer reads and finds the order does not exist yet.
4. The broker delivers the event twice, deducting inventory twice.
5. The payment gateway times out and the service retries too many times, creating duplicate charges.

A test calling `OrderService.createOrder()` with a mocked repository cannot prove items 1–3. Yet a test booting the entire system, including the broker and live payment gateway, is not the cheapest way to verify each item either.

### 3.1. Choosing the Setup by What You Want to Prove

| Behavior to Prove | Components to Keep Real | Components That Can Be Replaced | Rationale |
|---|---|---|---|
| API accepts JSON, validates input, returns right HTTP codes | Spring MVC + JSON conversion, relevant filters | Database/service can be simulated if only checking controller contract | Isolates HTTP protocol from persistence. |
| Creating an order has proper transactions, constraints, and migrations | Spring context + PostgreSQL matching production engine | Payment API and broker if out of scope | Catches real SQL/JPA/transaction bugs. |
| Service calls payment with right URL, headers, body, and handles `429`/`503`/timeout | Real HTTP client, HTTP stub over socket | Production payment provider | Checks request/response at the network boundary with controllable errors. |
| Producer and consumer exchange events properly | Serializer, producer, broker container, consumer | Unrelated external systems | Catches topic, serializer, ack, retry, and timing bugs. |
| Entire ordering workflow post-deployment | Deployed services with target infrastructure | Official sandbox may be used for payment | Surfaces misconfiguration and cross-system integration issues. |

This is how you achieve "targeted fidelity": keep **real** the components that determine whether a bug is caught, while deliberately replacing unrelated dependencies.

## 4. JUnit + Spring TestContext + PostgreSQL Testcontainers Example

The example below verifies **HTTP API → Spring service → PostgreSQL**. It assumes the application exposes `POST /api/orders`, uses a `UUID` key on the entity, has a Spring Data `OrderRepository`, and runs migrations creating the schema. JSON field names should be adapted to your specific application.

Typical test dependencies in a Gradle-based Spring Boot project:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    // PostgreSQL JDBC driver must be on the test runtime classpath.
}
```

The test uses Spring TestContext to start the application, MockMvc to send HTTP requests through the MVC stack in-process, and Testcontainers to provide real PostgreSQL:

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
class OrderApiIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mockMvc;

    @Autowired
    OrderRepository orderRepository;

    @BeforeEach
    void prepareDatabase() {
        // Simple example: single table with no referencing foreign keys.
        // For real schemas, a dependency-ordered cleanup strategy is needed.
        orderRepository.deleteAll();
    }

    @Test
    void createOrder_returns201_andPersistsInPostgres() throws Exception {
        String request = """
            {
              "customerId": "customer-it-01",
              "items": [{"sku": "book-01", "quantity": 2}]
            }
            """;

        var result = mockMvc.perform(
                    post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andExpect(jsonPath("$.status").value("CREATED"))
                .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        assertThat(orderRepository.findById(UUID.fromString(id)))
                .isPresent();
    }
}
```

**What each piece does:**

- `@SpringBootTest` initializes the application context and wires real Spring beans; Spring TestContext can cache the context across tests with compatible configurations.
- `@AutoConfigureMockMvc` checks routing, JSON conversion, validation, and corresponding filters in Spring MVC without opening an application TCP port.
- `@Container` on a `static` field starts PostgreSQL once for the test class lifecycle via Testcontainers' JUnit Jupiter integration.
- `@DynamicPropertySource` supplies the container's JDBC URL, username, and password to Spring configuration before datasource-dependent beans initialize.
- The repository query after the API call verifies that data can actually be read back from the database, rather than trusting the HTTP response alone.

When running this test, the application needs the **PostgreSQL JDBC driver**, an available Docker/container runtime, matching migrations/schema, and test configuration independent of production. The example does not prove Kafka received an event or that the payment gateway works; those interactions require separate tests at their respective boundaries.

**Version note:** The example uses common annotations from Spring Boot, JUnit Jupiter, and Testcontainers. Starting with Spring Boot 3.1, `@ServiceConnection` can configure container connections in supported cases; pick one consistent mechanism rather than needlessly mixing manual JDBC URL wiring and connection details.

### 4.1. Making Tests Faster While Still Testing Real PostgreSQL

- Start only the containers required for the scenario under test; persistence tests should not pay broker startup costs.
- Group tests with compatible context configurations sensibly to leverage Spring TestContext caching.
- Share one container across multiple tests in the same class or suite when a clear data-isolation strategy exists; avoid booting a database per method.
- Keep migrations and test seeds lean; use small fixtures representing only the case to check.
- Pin image tags/versions deliberately and update periodically, avoiding floating tags that change unpredictably.
- Run in parallel only if each test owns distinct data or uses separate databases/schemas.

Do not "optimize" by replacing PostgreSQL with H2 if SQL dialect, migrations, or concurrency are the exact risks under test.

## 5. Fixtures, Transactions, and Data Isolation Determine Reliability

A container may match production's database engine, yet tests still suffer poor quality if data is not independent. Three tests editing the same order `id=1` easily produce order-dependent failures; parallel CI makes the issue surface even more often.

### 5.1. Designing Minimal Fixtures

Fixtures should clearly express **Given – When – Then**:

```text
Given: customer A exists; SKU X is in stock; no order exists for request R yet
When:  POST /api/orders with request R, quantity 2
Then:  HTTP 201; order persisted with status CREATED;
       contains the exact expected order items
```

Allocate unique keys per test (such as `UUID.randomUUID()` for request/correlation IDs), create only necessary records, and query by the keys owned by that test. Do not rely on "the first record" or total table row count if other tests' data might be present.

**Common isolation options:**

| Technique | Benefit | Conditions and Limitations |
|---|---|---|
| Test transaction rollback | Fast, convenient when everything shares one transaction | Does not reliably cover requests on other threads/transactions or asynchronously processed messages. |
| Ordered cleanup before/after test | Works with committed requests | Must handle foreign keys, shared data, and parallel execution conflicts. |
| Dedicated schema/database per test or group | Strong isolation, easy parallelism | Costs extra resources and migration/setup time. |
| Dedicated container per class/suite | Isolates DB processes and versions | Higher startup cost; still requires cleaning data between tests sharing the container. |
| Unique data keys and scoped queries | Low contention, easy tracing | Does not replace cleanup for data with side effects or quotas. |

### 5.2. Understanding the Limits of `@Transactional` in Tests

In Spring TestContext, `@Transactional` on a test can create a transaction rolled back when the test finishes. This helps some repository integration tests, yet creates a false sense of security when:

- Requests sent to a real server with `webEnvironment = RANDOM_PORT` run on a separate handler thread.
- Kafka consumers or `@Async` methods run on separate threads.
- Application logic starts an independent transaction, such as `REQUIRES_NEW`.
- An external system has already received a message or HTTP request; database rollback does not undo that side effect.

Moreover, automatic rollback can hide bugs that only occur at **commit** time. When persistence across a transaction boundary needs verification, let the application commit for real, read via an appropriate transaction, and perform explicit cleanup. You can use `@Sql`, repository helpers, or test-designed truncate/reset routines, while accounting for foreign keys and parallel execution.

### 5.3. Never Turn Execution Order Into an Implicit Precondition

Every test must be runnable standalone, rerunnable individually, and runnable alongside other tests with identical results. Avoid shared mutable static state, shared topics unfiltered by correlation ID, fixed system timestamps, and dependencies on data left by a previous test.

For tests needing "now," inject a `Clock` to control time in business logic; for tests measuring real infrastructure latency, use bounded timeouts and an explicit measurement setup.

## 6. With Messaging: Be Faithful to Asynchrony Without Making Tests Random

A test calling `consumer.handle(event)` directly checks only the handler logic. It does **not** test the serializer, publishing, routing, consumer group, retries, acknowledgements, or duplicate delivery. For those risks, run a production-compatible broker via Testcontainers and emit events through the real producer.

Instead of sleeping for a fixed duration:

```java
// Wrong: prone to failing on slow CI and wasteful when the consumer finishes quickly.
Thread.sleep(5000);

// Better: wait for a business condition, bounded with clear failure reporting.
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(inventoryRepository.reservationExists(orderId))
            .isTrue()
    );
```

The example uses Awaitility's `await()`; add `org.awaitility:awaitility` to test dependencies if your project does not already include it. The 10-second timeout is only illustrative and must be calibrated from observed CI metrics.

When testing messaging, explicitly specify:

- **Success criterion:** the consumer wrote the final outcome, not merely that the producer called `send()`.
- **Isolation:** each test attaches a unique correlation ID; topics/consumer groups and offsets are managed properly.
- **Event replay:** the system handles duplicates idempotently when the broker redelivers messages under *at-least-once* semantics.
- **Intentional failures:** malformed payloads, temporary broker outages, consumer retries, and dead-letter routes if present.
- **Transaction and publish:** if zero lost events after commit is required, verify the transactional outbox or equivalent mechanism at the right boundary.

Do not pull an entire broker into every repository test. A few well-isolated, dedicated messaging integration tests prove far more than dozens of indirect tests that are hard to diagnose.

## 7. External Dependencies: Stubs, Sandboxes, and Contract Tests

Payment gateways or third-party APIs can be quota-limited, slow, require real tokens, change data, or suffer occasional network errors. Calling them directly from every PR ties results to external availability. Yet mocking at the HTTP client method misses URL, header, and JSON bugs.

A balanced choice is running an **HTTP stub server** (e.g., WireMock) on a real network port to return predefined responses. The test still exercises the HTTP requests the application builds and how it handles them:

```text
Case A: HTTP 200 + valid body     -> persist payment succeeded status
Case B: HTTP 429 + Retry-After    -> retry up to configured limit
Case C: HTTP 503                  -> transition to transient failure state, do not mark paid
Case D: connection timeout        -> handle timeout, do not spawn infinite duplicate requests
```

Stubs have a limit: they only represent the contract the dev team **believes** the provider offers. When the provider changes its contract, an outdated stub can still pass. Supplement with versioned contract tests and a small set of **official sandbox** tests, run on a schedule or before releases, to verify assumptions at the live boundary.

Keep sandbox data isolated, avoid real transactions, and do not dismiss quota/provider outage failures as application bugs without investigating.

## 8. Organizing Suites by Feedback Loop

The same application should have multiple test layers with increasing scope. Below is an **organizational example**, not a rigid mandate for every project:

| Timing | Test Set | Goal |
|---|---|---|
| While editing code and running locally | Unit + slice tests + a few integration tests close to the changed area | Early feedback on logic, API mappings, and key repositories. |
| Every pull request | Unit/slice + integration tests with PostgreSQL and broker for critical paths | Block regressions in real interactions and migrations. |
| Scheduled or pre-release | Broad integration suite, provider sandbox, retry/failure checks, and essential E2E | Catch contract, configuration, and cross-system coordination issues. |
| Post-deployment | Small smoke test with appropriate observability and rollback plan | Verify configuration and critical paths in the target environment. |

Measure each group separately: setup time, p50/p95 duration, irreproducible failure rate, rerun counts, and investigation time. When a suite slows down, pinpoint the bottleneck first:

1. **Startup:** Are multiple application contexts/containers being recreated due to trivial config differences?
2. **Data:** Do migrations and fixtures create unnecessarily huge datasets?
3. **Synchronization:** Are fixed `Thread.sleep` calls, coarse polling intervals, or oversized timeouts being used?
4. **Resources:** Do CI runners lack CPU/RAM, lack cached images, or overload a shared broker?
5. **Design:** Do many full-stack tests repeat the exact same rule already proven by unit tests?

For example, 12 test classes each taking 20 seconds to boot a context can burn around 240 seconds on startup alone, whereas classes sharing compatible configurations can leverage caching. That is only an arithmetic illustration: actual times depend on the project, test split, containers, and CI hardware. **Never share mutable state carelessly in exchange for speed.**

### 8.1. Separating Tests by Purpose in CI

JUnit 5 tags can separate execution cadences:

```java
@Tag("integration")
@SpringBootTest
class OrderPersistenceIntegrationTest {
    // Tests with a real database
}

@Tag("external-contract")
class PaymentSandboxContractTest {
    // Tests depending on sandbox, run on a schedule
}
```

The build configuration must be set up to select tags corresponding to each pipeline. A tag name by itself does not move a test into a separate job; the actual grouping must be defined in Gradle/Maven and CI.

## 9. Diagnosing Trade-Offs Through Real-World Scenarios

| Symptom | Common Cause | Adjustment |
|---|---|---|
| Tests pass on H2, fail on production PostgreSQL | Different SQL dialect, schema, or transaction behavior | Use PostgreSQL Testcontainers for risky persistence paths. |
| Tests pass with mocked service, real API returns wrong JSON | Mocks bypass serializer/controller mapping | Add slice or API integration tests at the HTTP boundary. |
| Entire CI slows down from broker startup | Broker pulled into tests that do not use messaging | Narrow contexts and dependencies; group necessary messaging tests. |
| Tests only fail when run in parallel | Fixtures share keys/resources | Unique UUIDs/correlation IDs, separate schemas, or tune parallelism. |
| Tests fail intermittently on async events | Fixed sleeps used instead of awaiting final state | Bounded polling, assert final outcomes, log correlation IDs. |
| Rollback tests pass, bugs appear after commit | Transaction scope differs from production | Test real commits and verify post-commit state/side effects. |
| Stub API always passes, sandbox fails | Stub contract is stale | Version contracts and run controlled provider/sandbox compatibility checks. |
| CI turns red because staging shared data changed | Environment and data are not owned by the test | Provision ephemeral environments, isolated namespaces/schemas, or independent datasets. |
| Bulk test edits needed after small refactor | Assertions tied to internals and oversized fixtures | Test observable behavior, cut internal mocks, use concise clear fixtures. |

### 9.1. Rule for Choosing Fidelity Level

```mermaid
flowchart TD
    A["Identify the integration bug to catch"] --> B{"Which boundary does the bug involve?"}
    B --> C["API: MVC, serialization, security"]
    B --> D["DB: engine, migration, transaction"]
    B --> E["Messaging: broker, serializer, retry"]
    B --> F["External HTTP: request/response, timeout"]
    C --> G["Use real components at that boundary"]
    D --> G
    E --> G
    F --> G
    G --> H["Replace other dependencies with appropriate controls"]
    H --> I["Isolate data, measure speed and flaky rate"]
    I --> J{"Target bug caught reliably?"}
    J -- "No" --> A
    J -- "Yes" --> K["Place into the right CI cadence"]
```

A test meets its goal when a change breaking the protected interaction **causes the test to fail reproducibly**, while unrelated changes do not force test edits.

## 10. Practice: Choosing Three Test Setups for One Requirement

**Context:** The order creation API must satisfy three requirements:

- Do not create two orders when a client retries with the same idempotency key.
- Do not emit an `OrderCreated` event for an uncommitted order.
- When the payment API returns `503`, order status must reflect a transient failure and not record a successful payment.

Design three independent integration tests:

| Test | Sensible Environment | Observations to Assert | How to Keep It Stable |
|---|---|---|---|
| **Idempotency** | Spring context + PostgreSQL container | Two requests with the same key create only one order and respond per contract | Dedicated data/keys, test real unique constraint or transaction concurrency. |
| **Publish after commit** | PostgreSQL + broker container + real producer/consumer | Event appears only for committed transactions; rollback leaks no event | Intentionally trigger commit/constraint failure, observe events by correlation ID, bounded timeout. |
| **Payment 503** | Spring HTTP client + HTTP stub + DB if persistence verification is needed | Bounded retries, order ends in right status, not marked "paid" | Stub deterministically returns `503`, verify call count, use controlled timeouts/clock. |

One way to check adequacy is to introduce a **fault-injecting change**: drop the unique constraint, publish the event before commit, or treat every HTTP `503` as success. If the corresponding test stays green, fidelity or assertions are not protecting the risk.

## 11. Checklist Before Putting Integration Tests Into CI

- [ ] Stated the interaction to protect and the bug class the test must catch.
- [ ] Used real components at the risky boundary: API, DB, messaging, or HTTP dependency.
- [ ] Database/broker versions, schema migrations, and related configs match the target environment.
- [ ] Fixtures are concise and each test owns its data; standalone and repeated runs yield identical outcomes.
- [ ] Did not rely on rollback assuming side effects outside the transaction are cleaned up.
- [ ] Async tests wait on **business conditions** with finite timeouts, never fixed sleeps.
- [ ] Assertions verify observable outcomes: HTTP responses, committed state, processed messages.
- [ ] Failures log enough detail to trace order ID, correlation ID, exceptions, and failed connections.
- [ ] Measured CI runtime and flaky rate; tiered suites by required feedback speed.
- [ ] Stubs/sandboxes are managed by contract with periodic compatibility checks.

## Conclusion

Environment fidelity, feedback speed, and maintenance cost are **three design decisions attached to every integration test**. Choose fidelity based on the bug you want to catch, keep real components at the right boundaries, isolate data, and measure CI stability. A good result is a test suite realistic enough to catch critical interaction bugs, fast enough for developers to run regularly, and clear enough to maintain over the long term.
