# Splitting Fast Test Suites and Full-Infrastructure Test Suites

## 1. Problem to Solve

In the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, integration testing aims to verify real interactions across API, service, database, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, and data isolation mechanisms help us accomplish this, yet not every test case needs to boot the entire application and multiple supporting services.

Suppose an ordering application has these steps:

~~~mermaid
flowchart LR
    C[HTTP client] --> A[Orders API]
    A --> S[Order service]
    S --> DB[(PostgreSQL)]
    S --> O[(Outbox)]
    O --> P[Outbox publisher]
    P --> K[(Kafka)]
    K --> W[Payment consumer]
    W --> DB
    S --> H[HTTP client]
    H --> EXT[Delivery provider]
~~~

Every time you tweak a validation rule, if you have to wait for PostgreSQL, Kafka, Redis, and several other containers to start before getting test feedback, the developer feedback loop slows down. Conversely, if every test uses mocks, a migration, transaction, Kafka serialization, or HTTP client configuration defect may surface only in staging.

Therefore, we must separate a **fast test suite** from a **full-infrastructure test suite** according to *integration boundaries and risk*, then wire them into appropriate CI execution milestones.

After this lesson, you will be able to:

- Explain when a test case belongs in the fast group or the infrastructure-required group.
- Identify which interactions require real dependencies and which can use stubs/fakes while still testing the right objective.
- Organize JUnit 5 tags, Spring TestContext, Testcontainers, and Gradle execution commands for both groups.
- Design fixtures, transactions, and data isolation so both groups stay stable under parallel execution.
- Choose a CI policy that balances speed, confidence, and fault diagnosability.

## 2. Understanding the Two Test Groups Properly

Being “fast” or “full-infrastructure” is an **execution organization decision**, not an absolute label of test quality.

| Aspect | Fast Test Suite (*fast lane*) | Infrastructure-Required Suite (*infra lane*) |
| --- | --- | --- |
| Primary question | Does a narrow behavior or seam work properly? | Do real components collaborate properly in a realistic environment? |
| Common entry points | Public service method, Spring MVC slice, HTTP client with stub | App API, producer/consumer, job, or service with real DB/broker |
| Spring context | May need no context or load only a test slice | Typically loads many beans or the full application context |
| Dependencies | In-process fake/mock or controlled HTTP stub; occasionally one lightweight dependency | Real PostgreSQL/Kafka/Redis/message broker via Testcontainers or equivalent test env |
| Typical defects caught | Mapping, validation, service orchestration, request/response contract within test scope | SQL/migrations, transactions, broker routing, serializers, integration config, eventual consistency |
| Cost | Low startup overhead, run frequently | Higher startup and resource cost; requires managing containers, state, and timeouts |
| When run | Every code edit, pre-commit, or initial PR stage | PR when relevant code changes, mandatory pre-merge gate, scheduled full runs per risk |
| Limitations | Does not prove a real dependency integrates properly if substituted | Does not automatically prove all production services or system-wide E2E |

**Do not equate these suites with unit tests and integration tests.** A `@WebMvcTest` runs very quickly yet still integrates Spring MVC, routing, validation, and serialization; it does not test the database if the service is mocked. Conversely, a Spring Data JPA test against real PostgreSQL can run quite fast once the container is ready, yet still belongs in the infra group because correctness depends on real PostgreSQL.

Labels such as “fast,” “infra,” “component,” “contract,” or “integration” are team conventions; when tagging, document clearly which systems are real, which are substituted, and what the test proves.

## 3. Grouping by Integration Risk

### 3.1. Start from Behavior, Not from Tooling

Before picking `@SpringBootTest` or `@WebMvcTest`, answer three prompts:

1. **Which interaction is at risk of failing?** E.g., HTTP JSON binding, PostgreSQL SQL, transactions, Kafka serializer, partner REST calls.
2. **Which boundary must run for real to catch that defect?** E.g., use PostgreSQL instead of H2 if the risk lies in SQL dialect or constraints.
3. **Which observation point proves the result?** E.g., HTTP response, committed DB state, message received by broker, or post-consumer state.

If the defect directly involves an external component, the corresponding test must connect to a sufficiently real component. Do not boot unrelated components merely to increase the feeling of “integration.”

### 3.2. Decision Matrix

| Risk or Requirement | Suggested Suite | Entry Point | Observation Point and Dependencies |
| --- | --- | --- | --- |
| Checking `@Valid`, JSON mapping, HTTP status | Fast | `MockMvc` via `@WebMvcTest` | HTTP status/body; service mocked at boundary |
| Branching logic or DTO mapping in application service | Fast | Invoke public service | Output and fake/stub interactions; draw no conclusions about real DB |
| HTTP client sends expected headers, path, and payload | Fast or infra depending on config | Invoke real client/service | HTTP stub like WireMock receives request; no Internet calls needed |
| JPA mapping, transaction isolation, PostgreSQL constraints | Infra | Repository/service | PostgreSQL Testcontainers, post-commit DB state |
| Flyway/Liquibase and schema at startup | Infra | Spring context startup | Migrations succeed on real DB; schema/data queries valid |
| Order and outbox writes must be atomic | Infra | API/service | Both tables commit together or roll back together in PostgreSQL |
| Kafka producer serializer and topic routing | Infra | Invoke producer/service | Test consumer reads expected record from broker |
| Kafka consumer processes event and writes DB | Infra | Publish event to broker | Persisted post-processing data, observed via bounded polling |
| Redis TTL, serialization, cache invalidation | Infra | API/service | Real Redis and time/key-based cache behavior |
| Handling `429`/`500` responses from partner | Fast if only client behavior is needed | Invoke HTTP client/service | WireMock returns error codes; assert retry/fallback or outcome |
| Contract compatibility with partner’s live version | Separate contract/partner checks | Provider contract or sandbox | Verify contract at provider side; do not infer from internal stubs |

The table lists default starting points. For instance, HTTP client tests may belong in the infra lane when checking TLS, proxies, service discovery, or real network configs. Conversely, you do not need to start Kafka just to test a pure DTO-to-event conversion function.

### 3.3. Decision Flowchart

~~~mermaid
flowchart TD
    A[Pick a behavior and risk] --> B{Does the defect depend on real DB, broker,\ncache, or infra?}
    B -- Yes --> I[Infra lane: run required components via\nTestcontainers or test environment]
    B -- No --> C{Are Spring routing, validation,\nserialization the target?}
    C -- Yes --> S[Fast lane: Spring test slice]
    C -- No --> F[Fast lane: unit/component test\nwith fake or stub]
    I --> O[Assert outcomes at real boundary]
    S --> O2[Assert contract at tested slice]
    F --> O3[Assert component behavior]
~~~

One endpoint can have **several complementary tests**: a fast test for validation, an infra test for transactions, and an infra test for message routing. Do not merge them into one giant test.

## 4. Building a Truly Useful Fast Lane

### 4.1. Common Test Shapes

- **JUnit without Spring context:** verifies pure-Java business rules and orchestration using fakes/stubs. These are typically unit/component tests supporting the integration strategy.
- **Spring MVC slice:** `@WebMvcTest` initializes the relevant MVC infrastructure, checking HTTP mapping, DTO validation, and JSON conversion; services can be mocked.
- **Data test slice:** `@DataJpaTest` checks repository/JPA. If real PostgreSQL is required, **even though it is a slice**, place it in the infra lane.
- **HTTP client test with stub:** real HTTP client sends requests to WireMock; responses are actively scripted. Runs fast when large containers are unnecessary.
- **Isolated serialization checks:** verifies object mappers/serializers and schemas against sample data; does not replace broker integration tests.

### 4.2. Fast Spring MVC Slice Example

Suppose `POST /api/orders` takes a DTO with `@NotBlank` on `sku`, the controller uses `@Valid`, and it delegates to `OrderApplicationService` when valid. We want to prove MVC returns `400 Bad Request` when `sku` is missing without booting a database.

~~~java
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Tag("fast")
class OrderControllerMvcTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderApplicationService orderApplicationService;

    @Test
    void missingSkuIsRejectedBeforeCallingService() throws Exception {
        mockMvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "clientOrderId": "request-001",
                                  "quantity": 2
                                }
                                """))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(orderApplicationService);
    }
}
~~~

**Assumptions of the example:** the app already has `OrderController` and `OrderApplicationService`; the DTO applies Bean Validation; the test context has matching MVC configuration. `@MockitoBean` is from Spring Framework 6.2+ (commonly paired with Spring Boot 3.4+); older versions must use the corresponding bean-mocking mechanism. If Spring Security/CSRF is enabled, configure authentication and CSRF for the request before evaluating validation outcomes.

This test catches MVC binding/validation errors and rejection of invalid requests. It does **not** prove the database, transactions, HTTP server socket, or successful order persistence by the service. That responsibility belongs to another test.

### 4.3. Fast Lane Criteria

A test belongs in the fast lane when:

- It requires no heavy out-of-process services, or uses only small stubs that initialize rapidly.
- It requires no Internet access, partner credentials, or Docker to run.
- It does not depend on wall-clock time, other tests’ order, or shared data.
- Re-running in any order yields identical results.
- It asserts a specific behavior/contract with diagnostics clear enough for quick fixes.

Do not force a test depending on real PostgreSQL/Kafka into the fast lane just because it takes 300 ms locally with an already-warm container. Grouping must stay explicit and sustainable on clean CI runners.

## 5. Building an Infra Lane to Verify Real Paths

### 5.1. Choose Infrastructure Exactly per Seam

`Testcontainers` lets PostgreSQL, Kafka, Redis, and other dependencies run in containers. Spring TestContext uses runtime properties so the app connects to those containers. The advantage is testing against real engines, exact versions, and configs closer to reality than mocks.

However, **infra lane does not mean booting every system dependency for every test**. Examples:

- A `service → PostgreSQL` test needs only relevant Spring beans and PostgreSQL.
- An `API → service → PostgreSQL + outbox` test needs the application context and PostgreSQL; it does not need Kafka if not testing the publisher.
- A `Kafka producer → broker → consumer → PostgreSQL` test needs both Kafka and PostgreSQL.
- An external HTTP partner test normally uses WireMock, unless specifically verifying connectivity to a real sandbox/provider.

Splitting by seam both sharpens fault localization and lowers runtime and resource consumption.

### 5.2. Example: Testing API and Real PostgreSQL

Suppose the app exposes `POST /api/orders`, saves the order in `orders`, and writes an `OrderCreated` event into `outbox_events` in the same transaction. The test invokes HTTP via Spring MVC, then queries the database via JDBC.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("infra")
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderPersistenceInfraTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mockMvc;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void creatingOrderPersistsOrderAndOutboxEvent() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();
        String body = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-001",
                  "quantity": 1
                }
                """.formatted(clientOrderId);

        mockMvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated());

        Integer orderCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ? AND status = ?
                """,
                Integer.class, clientOrderId, "CREATED");

        Integer outboxCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = ?
                """,
                Integer.class, clientOrderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
~~~

**Applicability conditions:** schema, column names, API contract, and migrations match the real application; dependencies include Spring Boot Test, Testcontainers, and PostgreSQL JDBC driver; Docker or a compatible container runtime is available. This is an adaptable example, not drop-in code for every project.

What is proven: Spring MVC calls the service, accesses real PostgreSQL, and creates the expected records for this request. Running Flyway/Liquibase during context startup can also be covered if the app configures corresponding migrations.

What is **not** proven: the event reached Kafka, the consumer processed it, real HTTP TLS/networking, or automatic transaction rollback in failure cases. Those goals require separate tests. `MockMvc` runs inside the Spring test process; when real sockets/networking must be verified, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and an HTTP client hitting the real port.

### 5.3. Asynchrony: Broker Ack Differs from Business Completion

An infra-lane test for a Kafka consumer typically follows this sequence:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant K as Kafka Testcontainer
    participant C as Spring listener
    participant D as PostgreSQL
    T->>D: Seed fixture order=PENDING
    T->>K: Publish PaymentCaptured(eventId)
    K-->>T: Producer ack
    K->>C: Consumer receives message
    C->>D: Commit order=PAID
    loop Bounded polling
        T->>D: Query by orderId
        D-->>T: Current status
    end
    T->>T: Assert PAID and expected paymentId
~~~

Core logic, assuming `KafkaTemplate`, fixtures, tables, and containers are configured:

~~~java
String eventId = UUID.randomUUID().toString();

kafkaTemplate.send(
        "payment.captured",
        eventId,
        new PaymentCaptured(eventId, orderId))
    .get(5, TimeUnit.SECONDS);  // Broker ack, not consumer completion.

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        String status = jdbcTemplate.queryForObject(
                "SELECT status FROM orders WHERE id = ?",
                String.class,
                orderId);
        assertThat(status).isEqualTo("PAID");
    });
~~~

`await()` is Awaitility. The snippet is illustrative and requires appropriate imports and serializer/deserializer configuration. Never use `Thread.sleep(...)` as the default wait; it makes tests needlessly slow and causes flakiness under shifting CI loads.

### 5.4. For Transactions, Verify Committed Outcomes

In JUnit/Spring, `@Transactional` on a test can open a transaction that the test framework rolls back at test end. That suits certain data slices, yet is **not evidence** of the application’s real commit behavior:

- With mock MVC on the same thread, test reads may see uncommitted data inside the transaction.
- With a real HTTP server or separate consumer thread, the test’s transaction usually does not wrap server/consumer execution.
- To verify atomicity between `orders` and `outbox_events`, include a controlled failure scenario asserting both roll back together, with an independent post-transaction observation.

Therefore, define transaction boundaries right in the test design. Never pick `@Transactional` merely for “free data cleanup” when verifying commits, retries, or concurrency.

## 6. JUnit 5 Tagging and Gradle Execution

### 6.1. Tagging Convention

JUnit 5 provides `@Tag`. A simple convention:

- `@Tag("fast")`: tests requiring no out-of-process infrastructure per team policy.
- `@Tag("infra")`: tests requiring PostgreSQL/Kafka/Redis or other real dependencies.
- Tags can sit at the **class** level when all tests in the class share a group, avoiding repetitive annotations.
- Never apply both tags to the same test if the lanes use mutually exclusive filters, unless intentionally running it in both.

Example:

~~~java
@Tag("fast")
@WebMvcTest(OrderController.class)
class OrderControllerMvcTest {
    // ...
}

@Tag("infra")
@SpringBootTest
@Testcontainers
class OrderPersistenceInfraTest {
    // ...
}
~~~

Tag names should be short, consistent, and recognized by CI. Ensure every meaningful test belongs to a group; untagged tests may be skipped if CI runs only `includeTags`.

### 6.2. Gradle Kotlin DSL Pattern with a Single Test Source Set

In a Gradle project using the Java plugin and JUnit Platform, `build.gradle.kts` can be configured as follows:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        excludeTags("infra")
    }
}

val infraTest by tasks.registering(Test::class) {
    description = "Runs tests requiring real infrastructure"
    group = "verification"

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("infra")
    }

    shouldRunAfter(tasks.test)
}
~~~

In this pattern:

- `./gradlew test` runs tests **without** the `infra` tag, covering both `fast` and untagged tests. This prevents accidentally skipping legacy tests, though you must audit so Docker-dependent tests are not left untagged.
- `./gradlew infraTest` runs only tests tagged `infra`.
- `./gradlew test infraTest` runs both groups. `shouldRunAfter` only orders execution when both tasks are requested; it does **not** automatically wire `infraTest` into `check`.
- On Maven projects, a similar setup works via Surefire/Failsafe and JUnit tags, adjusted to existing plugin conventions.

Using a single source set is a simple starting choice. Larger projects may split `src/test` and `src/integrationTest` to manage dependencies, fixtures, and runtime more cleanly; doing so requires configuring an additional source set, classpath, and task for the new lane.

### 6.3. Critical Note on Skipped Tests

Do not rely solely on a green `./gradlew test` result. If `infraTest` has not run, that result confirms only the fast lane. CI must report executed test counts, skipped test counts, and results separately for each lane. When adding a new infra test, run `./gradlew infraTest` to confirm JUnit discovers the class and tag properly.

## 7. Designing the CI Pipeline for Speed and Risk

A typical pipeline looks like:

~~~mermaid
flowchart LR
    A[Pull request] --> B[Compile + static checks]
    B --> C[Fast lane]
    C --> D{Fast pass?}
    D -- No --> X[Fail early]
    D -- Yes --> E[Infra lane]
    E --> F{Infra pass?}
    F -- No --> X
    F -- Yes --> G[Allow merge per policy]
    H[Scheduled run] --> I[Full infra suite and trend reporting]
~~~

The goal is **failing fast on easy-to-find bugs**, then verifying key integrations before letting changes advance.

A reference policy:

| Event | What Runs | Rationale |
| --- | --- | --- |
| Developer workstation | Fast lane frequently; relevant infra lane when editing seams | Feedback close to edited code |
| Every pull request | Compile, static checks, fast lane | Catch basic defects early |
| PR touching SQL/migrations/transactions, messaging, infra, serialization | Relevant infra lane and impacted risk suites | Do not wait overnight to catch severe integration bugs |
| PR prior to merging to main | Mandatory infra tests per project policy | Protect main branch reliability |
| Nightly/scheduled | Full infra suite and heavy configuration combinations | Broad coverage and flakiness tracking |
| Pre-release | All mandatory lanes, plus contract/provider or dedicated E2E if product requires | Verify boundaries outside the integration suite’s scope |

Basic CI command snippet:

~~~bash
./gradlew test
./gradlew infraTest
~~~

These two commands can run in separate jobs with the infra job after fast, or in parallel when runners have enough capacity and both lanes report failures independently. When running in parallel, ensure shared data/containers cannot cause race conditions.

**Do not push all critical infra tests to nightly.** If a schema change breaks core functionality, the relevant test must gate the pull request/merge. Nightly belongs to heavy suites less tied to every change or broad configuration matrices.

### 7.1. Avoid Using a Single Time Threshold as the Sole Criterion

No fixed number like “tests under 1 second are fast” holds across all organizations. Measure full-lane duration, container startup time, P50/P95, and flaky failure rates on your actual CI. You can set internal operational targets—for example, fast lane giving feedback in a couple of minutes and infra lane completing within the PR budget. Those figures are **targets to measure and tune**, not inherent properties of JUnit or Spring.

## 8. Optimizing the Infra Lane Without Losing Reliability

### 8.1. Intentionally Reuse Spring Contexts and Containers

Spring TestContext caches application contexts when configurations match. Testcontainers also allows organizing containers by appropriate lifecycles.

- Share the same test configuration unless differences are needed, avoiding extra contexts caused by unnecessary per-class config variations.
- Group tests sharing the same dependency set into test groups with clear fixtures.
- Avoid indiscriminate `@DirtiesContext`, which reloads contexts and dramatically inflates runtime.
- Consider class-scoped or suite-scoped containers when isolation holds. Sharing a container never grants permission for tests to share business data.
- When combining `@DynamicPropertySource` with class-scoped containers and Spring context caching, watch lifecycles carefully: a cached context pointing at the URL/port of a stopped container causes hard-to-diagnose failures. Keep container and context lifecycles consistent.

**Speedups must never make tests order-dependent.** If re-running a single test standalone after the full suite fails, fix the fixture design or lifecycle management.

### 8.2. Use Infrastructure at the Right Level

A test checking only PostgreSQL should not start Kafka. A test checking only HTTP mapping does not need a full-application `@SpringBootTest`. A Kafka consumer test should not boot a real partner service when a stub suffices.

Organize classes or groups by dependency set:

| Group | Required Infrastructure | Purpose |
| --- | --- | --- |
| `mvc-fast` | Spring MVC slice | Request mapping, validation, responses |
| `db-infra` | PostgreSQL | Repositories, migrations, constraints, transactions |
| `message-infra` | Kafka + DB if persisting | Producer/consumer, event processing, idempotency |
| `cache-infra` | Redis + DB if related | Cache serialization, TTL, invalidation |
| `external-http` | HTTP client and WireMock | Request/response and failure handling |
| `workflow-infra` | Dependencies of the flow under test | Business paths spanning critical seams |

This table describes **subgroups** usable for finer filtering; they do not have to be literal JUnit tags in every project.

## 9. Data Isolation and Fixtures Are Prerequisites for Splitting Lanes Successfully

Both fast and slow tests require independent data, yet the infra lane is more prone to state leakage because databases/brokers/caches outlive individual tests.

### 9.1. Every Test Owns Its Own IDs

Use `UUID`s for `clientOrderId`, `eventId`, `correlationId`, or cache namespaces. When checking outcomes, query by the test’s ID.

**Avoid:**

~~~sql
SELECT COUNT(*) FROM orders;
~~~

This query may count data from another test.

**Prefer:**

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = :clientOrderId;
~~~

When asserting idempotency, reuse the same `eventId` across multiple sends within **that single test**, then verify only one business side effect occurred.

### 9.2. Choose a Cleanup Strategy per Boundary

| Scenario | Usually Suitable Strategy | What to Avoid |
| --- | --- | --- |
| Same-thread test, framework-managed tx | Rollback if aligned with test objective | Using rollback to “prove commit” |
| Real API, consumer thread, or async job | Post-test data cleanup, dedicated schema, or dedicated DB container | Believing the test’s tx rolls back server writes |
| Shared PostgreSQL across suite | Per-ID fixtures, FK-ordered cleanup, isolated schemas/namespaces | `TRUNCATE` shared tables while parallel tests run |
| Shared Kafka topic | Unique message keys/`eventId`, consumer group isolation if needed | Shared group/offset causing cross-test coupling |
| Shared Redis | Dedicated key prefixes and sensible TTLs, prefix cleanup | `FLUSHALL` while other tests are running |
| Shared HTTP stub | Per-test stub reset or dedicated stub instances | Assertions accidentally matching requests from other tests |

No single cleanup scheme fits every suite. Choose based on cost, parallelizability, and correctness of the observation point.

### 9.3. Preventing Race Conditions and Flakiness

- Never assert consumer state immediately after producer ack; use bounded polling on the final condition.
- For time-based jobs, inject a `Clock` or trigger the handler directly if handler logic is the goal.
- Never use public networks or partner sandboxes for tests expected to run reliably on every PR.
- Set finite timeouts and explicit success conditions; never retry the entire suite to mask underlying bugs.
- On failure, capture container logs, app logs, correlation IDs, and before/after state for diagnosis.
- If a test is “sometimes passing, sometimes failing,” treat it as a defect to fix; never demote it to a less-frequent suite just to keep the pipeline green.

## 10. Observing and Measuring the Health of Both Lanes

Optimizing solely for total runtime often leads to deleting high-value tests. Track both speed and reliability together.

| Metric | How to Interpret | Action When Abnormal |
| --- | --- | --- |
| Total fast-lane duration | Baseline feedback speed | Audit context startups or tests pulling infra in |
| Infra-lane duration / P95 | PR gate cost under realistic load | Inspect container count, context cache, fixtures, polling |
| Executed test count per group | Are tags/filters actually running? | Catch skipped tests or misconfigured filters |
| Flakiness / rerun rate | Result trustworthiness | Hunt shared state, races, network, timeouts |
| Defects caught per seam | Value of each test group | Strengthen tests in risky areas, trim redundant overlap |
| Time to diagnose failures | Is fault localization clear enough? | Capture logs, correlation IDs, break overly broad tests |
| Runner and resource cost | Is the pipeline hitting CI limits? | Tune parallelism, container reuse, job splitting |

Do not treat a high count of infra tests as success by itself. One infra test catching a migration mismatch matters far more than ten tests repeating the same HTTP 201 check.

## 11. End-to-End Design Scenario

Requirement: “Customers place orders via the API; the order and outbox event must be written atomically; the publisher forwards events to Kafka; a consumer updates order status on payment; a shipping service receives an HTTP call.”

Proposed decomposition:

| Test | Lane | Entry Point | Primary Observation | Infra Needed or Not |
| --- | --- | --- | --- | --- |
| Missing SKU returns `400` | Fast | `POST /api/orders` via `@WebMvcTest` | HTTP 400, service not invoked | No PostgreSQL/Kafka needed |
| DTO maps to command accurately | Fast | Controller/service boundary | Command or component output | Fake/mock at boundary |
| Shipping HTTP client sends expected payload | Fast | Invoke shipping client/service | WireMock captures request, stub response handled | HTTP stub, no Internet |
| Order and outbox commit together | Infra | `POST /api/orders` | Rows in both PostgreSQL tables | PostgreSQL Testcontainers |
| Outbox write failure rolls back order | Infra | API/service with controlled fault | No partial commit | PostgreSQL Testcontainers |
| Publisher sends event to right topic/key | Infra | Trigger publisher | Record readable from Kafka | Kafka Testcontainers, DB if publisher reads outbox |
| Consumer handles payment event | Infra | Publish Kafka message | Order turns `PAID` for event ID | Kafka + PostgreSQL |
| Duplicate message does not double-pay | Infra | Send duplicate with same event ID | Only one business side effect | Kafka + PostgreSQL |

We obtain focused tests where each test pinpoints a seam far more clearly than one monolithic test spanning API, broker, DB, and shipping provider.

### 11.1. Pull Request Selection

- Editing controller validation: run fast lane immediately; mandatory infra lane still follows project merge policy.
- Editing Flyway migrations or repository queries: run relevant `db-infra` on the PR.
- Editing event schemas, serializers, or listeners: run relevant `message-infra` on the PR.
- Editing HTTP client configuration: run external HTTP tests with WireMock; if TLS/proxy/provider contracts are affected, add matching integration checks.
- Editing transactions/outbox: run both happy-path **and** rollback failure-path tests before merge.

Always consider **cross-seam impact**: a seemingly controller-local change altering a JSON field consumed downstream still needs producer/consumer or contract tests.

## 12. Misleading Ways of Splitting Test Suites

| Practice | Problem | Corrective Direction |
| --- | --- | --- |
| “All integration tests use `@SpringBootTest`” | Slow, loads unrelated beans | Choose suitable test slices/boundaries |
| “If it has a mock, it cannot be called an integration test” | Ignores real integration among the slice’s components | Document real scope and substituted dependencies clearly |
| “H2 works, so production PostgreSQL will work” | SQL dialects, indexes, locks, migrations differ | Run real DB engine for persistence risks |
| “Containers are warm, so this test belongs in the fast lane” | Docker and runtime dependency remain on clean CI | Group by infrastructure needs and actual runtime |
| “Full infra means calling every live Internet system” | Flaky, tied to partners and credentials | Use Testcontainers/stubs; verify providers separately when needed |
| “Run infra only at night” | PRs can merge broken transactions/schemas | Gate infra on critical changes |
| “Test passed, so the transaction must have committed” | Test transaction may roll back after assertions | Verify transaction boundaries and committed data |
| “Sleep 5 seconds is enough for the Kafka consumer” | Slow CI fails; fast machines waste time | Poll state with bounded timeout |
| “Share one clean DB across all parallel tests” | Cleanup between tests deletes each other’s data | Isolate schemas/fixtures/keys or limit parallelism |
| “Retry CI until green” | Masks flaky tests and erodes gate trust | Diagnose root causes, track flakiness |

## 13. Checklist When Adding a Test

Before merging a new test, self-check:

- [ ] The test name clearly expresses the business behavior or seam under test.
- [ ] The risk the test must catch is identified.
- [ ] Entry point covers the risk and observation point is strong enough to conclude.
- [ ] Exactly which components run real vs. mock/stub is clear.
- [ ] Fast/infra chosen by infrastructure needs; tag matches CI commands.
- [ ] Test is not silently skipped due to missing tags or wrong filter config.
- [ ] Fixtures have unique IDs/correlations; independent of test order or leftover data.
- [ ] Transactions, cleanup, and parallelism match real threads/hosts.
- [ ] For async processing, completion condition and bounded timeout are defined.
- [ ] Critical failure behaviors like rollback, retry, and duplicates have proper tests.
- [ ] Logs and failure diagnostics are sufficient to localize faults.
- [ ] Test runs at the CI milestone matching its risk before changes advance.

## 14. Practice Exercises

**Exercise 1 — Classification.** Classify these cases and explain the boundary:

1. `POST /orders` DTO is missing `sku`; server must return `400`.
2. A migration adds a unique index on `orders.client_order_id`.
3. Kafka consumer receives two payment events with the same ID and must not credit payment twice.
4. HTTP client sends an `Authorization` header to WireMock.
5. Service computes order total from an item list without reading the database.

**Hint:** (1) fast MVC slice; (2) infra PostgreSQL; (3) infra Kafka + DB; (4) fast HTTP client + stub if checking request construction only; (5) fast unit/component test. If (4) aims to test TLS/real networking, the scope changes.

**Exercise 2 — Reliability Assessment.** A Kafka test publishes an event, calls `Thread.sleep(1000)`, and asserts any record exists in `payments`. Explain two causes of false positives/flakiness.

**Hint:** sleep is unsynchronized with the consumer so slow runners can fail; a query without event ID/payment ID can read another test’s data. Fix with unique IDs, polling on final state, and timeouts.

**Exercise 3 — CI Design.** A project has 180 fast tests (averaging tens of milliseconds each), 35 PostgreSQL tests, and 12 Kafka tests. Propose commands/tasks to run when a developer edits controller validation, on a migration PR, and when merging to main. Explain why PostgreSQL tests should not be deleted just to shorten CI.

**Hint:** fast lane runs continuously; migration PRs must run the PostgreSQL infra lane; merge policy runs critical infra gates (and the full suite if budget permits). Use test groups and container/context reuse rather than sacrificing schema/transaction defect detection.

## 15. Summary

Split tests by **integration risk and dependencies requiring verification**, then optimize runtime:

- The fast lane gives frequent feedback from JUnit/component tests and Spring test slices, enough to catch contract bugs within narrow scope.
- The infra lane uses Spring TestContext, Testcontainers, and isolated data to verify SQL, transactions, brokers, caches, and high-risk real interaction paths.
- CI must run the right lane at the right milestone; tests critical for pre-merge correctness should not be relegated solely to nightly.
- Fixtures, transaction boundaries, unique IDs, timeouts, and cleanup determine result reliability regardless of which suite a test belongs to.

A well-designed strategy gives developers rapid feedback on small changes while protecting boundaries that mocks or fakes cannot verify on behalf of the real system.
