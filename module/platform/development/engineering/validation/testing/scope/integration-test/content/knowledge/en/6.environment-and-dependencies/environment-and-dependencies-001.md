# Choosing Local, Container, Shared, or Ephemeral Environments

An integration test can pass reliably on a developer's machine yet fail in CI because the database has a different version, the broker lacks the corresponding topic, data was modified by another test, or an external API does not respond. These situations show that a test environment is not merely a place where "the application can run": **the environment determines which interactions are verified, the level of reproducibility, and the feedback speed**.

In the **Environment and Dependencies** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the goal is to know how to choose how to provide APIs, services, databases, messaging, and external dependencies when writing integration tests with JUnit, Spring TestContext, and Testcontainers. A suitable environment must help the test catch the right interaction defects, handle fixtures and transactions clearly, isolate data between runs, and maintain stability in CI.

Four commonly encountered terms are **local**, **container**, **shared**, and **ephemeral**. They are not completely mutually exclusive:

- **Local** describes where the environment runs, usually on a developer's machine.
- **Container** describes how a dependency is packaged and operated.
- **Shared** describes ownership and the fact that multiple people or multiple jobs use the same resource.
- **Ephemeral** describes the lifecycle: the environment is created for one purpose and destroyed when no longer needed.

For example, one can run a **local PostgreSQL container**, use a **shared Kubernetes cluster** to spin up an **ephemeral namespace per pull request**, or provision a **dedicated ephemeral database container for each CI job**. Therefore, the engineering question to answer is: *which environment is sufficiently faithful, isolated, fast, and maintainable for the class of defects the test aims to detect?*

## 1. Define the Test Boundary Before Choosing an Environment

An integration test verifies collaboration between at least two components with real behavior, for example:

- Spring MVC controller → service → repository → PostgreSQL.
- Service → HTTP client → payment service (or an HTTP stub running over the network protocol).
- Producer → serializer → message broker → consumer.
- Application → migration → database schema and transaction.
- Deployed services → network, configuration, and access permissions.

A unit test calling `OrderService.create()` with a mock repository can prove total calculation rules, but cannot catch a PostgreSQL constraint error. Conversely, a test verifying SQL against a real PostgreSQL instance does not need to start Kafka as well if there is no messaging interaction within the test scope.

### 1.1. Dependency Map of an Order Placement Flow

Suppose an API creates an order, persists it to PostgreSQL, calls a payment gateway, and then sends an event to inventory:

```mermaid
flowchart LR
    U["Client"] --> API["Order API"]
    API --> S["Order Service"]
    S --> DB[("PostgreSQL")]
    S --> PAY["Payment HTTP API"]
    S --> OUT[("Transactional outbox")]
    OUT --> PUB["Outbox publisher"]
    PUB --> MQ[("Message broker")]
    MQ --> C["Inventory consumer"]
    C --> IDB[("Inventory DB")]
```

The outbox in the diagram is a design option to avoid losing events between database commit and publish operations; it is not mandatory for every system. When a system uses a different publishing mechanism, the environment must be chosen to test the actual mechanism.

| Defect to Detect | Dependency That Should Run Real | Dependency That Can Be Substituted | Required Environment Level |
|---|---|---|---|
| JSON binding, routing, validation defects | Relevant Spring MVC/controller/filters | DB and broker if outside scope | Local in-process, Spring TestContext |
| Migration, SQL dialect, transaction, constraint defects | Production-compatible PostgreSQL engine | Unrelated payment/broker | PostgreSQL container or dedicated test database |
| Payment request/response, timeout, status code defects | Real HTTP client, real HTTP communication | Payment provider via WireMock/MockWebServer | Controlled local/container stub |
| Serializer, topic, publish/consume, retry defects | Producer, compatible broker, consumer | Other unrelated services | Broker container or dedicated broker namespace |
| Service discovery, network policy, deployment config defects | Deployed services and infrastructure under test | External systems can use a sandbox | Ephemeral stack or isolated shared environment |

**Key point:** use the right real component at the **risk-bearing boundary**, then consider the placement and lifecycle of that component. Spinning up an entire production-like stack for every test usually does not increase value in proportion to its cost.

## 2. Four Options and Distinctions to Make

### 2.1. Local Environment

A local environment is under the test author's control. The application can run inside the JUnit/Spring TestContext JVM, while PostgreSQL can be an installed service on the machine, a Docker container, or an in-memory database.

**Benefits:**

- Edit code, rerun, and debug directly in the IDE.
- Create small per-case fixtures without requesting permissions on staging.
- Little impact from deployment schedules or another team's load.
- Can run offline if images/dependencies are already prepared and the test does not call external systems.

**Limitations:**

- Personal machine configuration differing from CI can cause "works on my machine" failures.
- Manually installed services easily differ in version, credentials, locale, timezone, or extensions.
- Using H2 instead of PostgreSQL can cause SQL dialect, locking, type mapping, and migration differences.
- Running brokers/containers simultaneously on a weak machine consumes RAM, CPU, and time.

A local environment is best suited for short feedback loops, especially when dependencies have a **reproducible** startup mechanism and require no manual intervention.

### 2.2. Container-Based Environment

A container packages a service process along with its image and startup configuration. For Java integration tests, **Testcontainers** lets JUnit create PostgreSQL, Kafka, or other services aligned with the test lifecycle; Docker Compose can also provide a development stack.

**Benefits:**

- Uses the same database/broker family and a production-compatible version.
- Reduces reliance on manually installed services on developer machines.
- Allows creating and destroying dependencies per test class or CI job.
- Controls JDBC URL, dynamic ports, networks, and startup parameters.

**Limitations:**

- Requires a compatible container runtime on the test/CI machine.
- Pulling images, starting services, and running migrations takes time.
- A container does not automatically guarantee production-like configuration for TLS, topology, storage, CPU, or network policy.
- If a container is shared across multiple tests, a data isolation strategy is required; a real container does not stop tests from overwriting one another.

**A container is a deployment mechanism, not an absolute isolation level.** A single PostgreSQL container shared by an entire suite can still cause collisions if tests share schemas and data.

### 2.3. Shared Environment

A shared environment is an environment accessed concurrently by multiple people, branches, or pipelines: staging, an integration cluster, a centralized test database, a shared broker, or a team-managed provider sandbox.

**Benefits:**

- Reuses already-operated infrastructure; avoids creating every service for each test run.
- Suitable for testing deployment configuration, networking, identity, service discovery, and cross-team integration.
- Can be closer to production in topology or operational components than a test running inside a single JVM.
- Useful for contract verification between services owned by different teams.

**Limitations:**

- Deploys or data changes by another team can alter results.
- Hard to run in parallel, roll back, and reproduce an isolated failure.
- Staging is not guaranteed to hold the exact version of the pull request.
- Depends on access permissions, network, maintenance windows, and shared quotas.

When using a shared environment, **rules for data ownership and deployed versions** are required. A test running on staging without knowing which code version is deployed gives an unreliable signal when evaluating that pull request.

### 2.4. Ephemeral Environment

An ephemeral environment is created for a defined lifecycle: per test suite, CI job, pull request, or pre-release run. It can be a group of Testcontainers, a fresh database/schema, a Kubernetes namespace, or an entire service stack.

**Benefits:**

- Easy to tie the application version to the exact commit/PR under test.
- Better isolation between runs when both state and auxiliary resources are separated.
- Can be created from infrastructure-as-code configuration and destroyed upon completion to reduce leftover data.
- Reduces the risk of one pipeline accidentally modifying another pipeline's data.

**Limitations:**

- Startup, provisioning, image pull, and migration overhead.
- May require infrastructure quotas, cleanup automation, and dynamic secret management.
- Creating many environments without limits can incur high cloud costs.
- An ephemeral environment can still depend on a **shared** broker or sandbox, so it does not automatically isolate end-to-end.

For example, a new namespace per PR that still uses a shared Kafka topic and shared consumer group is not truly isolated. Isolation must be verified at **every stateful resource**, not just the namespace name.

## 3. Comparison Matrix for Choosing a Configuration

The assessments below are **relative**, assuming configuration is properly managed. No single setup is best for every integration test.

| Criterion | Local with Pre-installed Services | Dedicated Container per Test | Shared Staging/Integration | Ephemeral Stack per PR |
|---|---|---|---|---|
| Startup speed once prepared | Usually fast | Moderate; depends on image/startup | Fast if already running | Can be slow due to provisioning |
| Reproducibility on other machines | Low if installed manually | Good when version/config are pinned | Depends on shared state | Good when deployment config is versioned |
| Data isolation | Must be designed manually | Good if resource scope is dedicated | Hard; requires separate namespace/keys | Good if all stateful resources are separated |
| Production similarity | Depends on installation | Right engine, though topology may differ | Can be high in topology | Can be high if built close to deployment config |
| Direct resource cost | Personal machine | Personal machine or CI runner | Always-on operational infrastructure | Provisioning + lifetime duration |
| Ability to test deployment/network | Limited | Limited when app runs in JVM | Good | Good if full stack is provisioned |
| Risk of affecting others | Low | Low if no shared resources are used | Higher | Lower if fully isolated |
| Suitability as PR gate | Yes, when reproducible | Very suitable for tests with real dependencies | Only with well-controlled data/versions | Good for a few critical flows, but time-consuming |

The practical choice is usually a **combination**: most integration tests run with Spring TestContext + Testcontainers in CI, a smaller group runs on an ephemeral stack per PR, and some smoke/compatibility tests run on shared staging or a provider sandbox.

## 4. Risk-Driven Environment Selection Process

Instead of starting with the question "should we use Docker?", follow this sequence:

1. **State the defect to detect.** For example: PostgreSQL rejects a migration; the consumer drops a message; deployment configuration is wrong.
2. **Mark mandatory real boundaries.** Is the same database engine needed? Is an HTTP socket needed? Is a broker supporting ack/retry needed? Are multiple deployed services needed?
3. **Determine the required data isolation level.** A table, schema, database, topic, namespace, tenant, or full stack?
4. **Choose the smallest sufficient lifecycle.** Per test, per test class, per CI job, or per PR?
5. **Estimate startup, cost, and diagnostic difficulty.** Is there waste from repeatedly starting multiple contexts/containers?
6. **Set completion criteria.** Does the test run independently, repeatedly, and in CI with the same result?

```mermaid
flowchart TD
    A["Class of integration defect to catch"] --> B{"Must verify deployment config and networking across multiple services?"}
    B -- "Yes" --> E["Ephemeral stack or controlled staging"]
    B -- "No" --> C{"Need a real DB/broker engine or real network protocol?"}
    C -- "Yes" --> D["Testcontainers or reproducible local service"]
    C -- "No" --> F["Appropriate Spring TestContext / slice test"]
    D --> G["Isolate data, version, ports, and fixtures"]
    E --> G
    F --> G
    G --> H["Measure speed and stability in CI"]
    H --> I{"Meets target at acceptable cost?"}
    I -- "Not yet" --> A
    I -- "Yes" --> J["Place into the corresponding run cadence"]
```

Testing may require **multiple environments across layers**, rather than picking strictly one. Unit tests for pricing logic run in-process, DB integration tests run in a PostgreSQL container, and multi-service collaboration tests run in an ephemeral PR environment.

### 4.1. Concrete Decision Examples

| Goal | Usually Reasonable Decision | What Does Not Need to Be Added to This Test? |
|---|---|---|
| Verify repository, migration, and unique constraint | PostgreSQL Testcontainers + Spring TestContext | Kafka, payment provider |
| Verify REST mapping and validation | Spring MVC slice/MockMvc, controlled collaborators | Full Kubernetes stack |
| Verify HTTP client handling of 429, 503, timeouts | Real client + HTTP stub over socket | Production payment |
| Verify publish, deserialize, and retry | Real broker in container + real producer/consumer | Deployed Inventory service if only testing one consumer |
| Verify ingress, service discovery, ACL, TLS across services | Ephemeral environment with target-like deployment/network | Hundreds of input validation edge cases |
| Verify provider sandbox remains contract-compatible | Shared sandbox with limited data/quota/credentials | All business logic regressions |

Do not use a production provider to test scenarios that intentionally trigger payment failures or create data; use a stub or a provider-published sandbox.

## 5. Example: JUnit + Spring TestContext + PostgreSQL Testcontainers

Suppose a Spring Boot system exposes `POST /api/orders`, accepts `customerId` and a list of items, returns `201 Created` with `id`, and writes the order to PostgreSQL. We want to verify the chain **HTTP mapping → service → repository → real database**.

The application can run inside Spring TestContext while the database is created ephemerally by Testcontainers. This is an example test structure assuming the project already has `OrderRepository`, migrations, corresponding DTO/controller, and the PostgreSQL driver.

Typical test dependencies in Gradle for Spring Boot using JUnit Jupiter:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    // PostgreSQL JDBC driver must be present on the test runtime classpath.
}
```

Code:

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
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @BeforeEach
    void cleanDatabase() {
        // Suitable when the orders table has no foreign keys requiring prior cleanup.
        // Real schemas require cleanup in dependency order.
        orders.deleteAll();
    }

    @Test
    void createOrder_persistsThroughRealPostgres() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String request = """
            {
              "customerId": "%s",
              "items": [{"sku": "book-01", "quantity": 2}]
            }
            """.formatted(customerId);

        var result = mvc.perform(
                    post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        var persisted = orders.findById(UUID.fromString(id));
        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

**What is verified:**

- `@SpringBootTest` initializes the Spring context and real beans matching the application configuration.
- `@AutoConfigureMockMvc` goes through the MVC stack in the same process; it does not open an application TCP port, so reverse proxy/TLS is not yet tested.
- `@Container` on a `static` field creates PostgreSQL for the class lifecycle via Testcontainers' JUnit integration.
- `@DynamicPropertySource` provides the container's actual JDBC URL/username/password to Spring.
- The test sends JSON, receives an HTTP response, and reads the persisted data from the database, helping detect mapping or persistence discrepancies.

In Spring Boot 3.1+, `@ServiceConnection` can be used for supported containers to supply connection details automatically, though you must choose a configuration approach compatible with your version and avoid mixing redundant mechanisms.

**Limitations:** this test does not prove that the payment gateway or broker works. If the application requires those dependencies to start, the test configuration must supply appropriate adapters/stubs while keeping the logic under test intact. Do not conclude from a green test that the entire order flow has been verified.

### 5.1. A Subtle Issue: Container Lifecycle and Spring Context Cache

Spring TestContext can cache the application context across test classes with compatible configurations. Meanwhile, `@Container` on a static field normally ties the container lifecycle to **each test class**. If multiple classes accidentally share a context while the previous class's container has stopped, the cached datasource may still point to the old host/port and cause confusing failures.

Safe ways to organize this:

- Use the same lifecycle strategy for both context and container, avoiding caching a context bound to a stopped container.
- Keep tests sharing one PostgreSQL configuration in a single test class, with separate fixtures and clear cleanup.
- If using a suite-level container or singleton pattern, manage shutdown and data intentionally for the whole suite; do not equate it with per-class `@Container`.
- Only use `@DirtiesContext` when discarding the context is genuinely necessary; overusing it increases startup time.
- Do not enable Testcontainers reuse mode indiscriminately in CI when tests require clean state and reproducibility.

Measure p95 runtime and failures when multiple classes run together; a test passing in isolation is not enough to conclude caching/lifecycle are correct.

## 6. Combining PostgreSQL, Broker, and HTTP Stub by Test Scope

Do not start every dependency by default for every test. An integration test suite can be divided into the following groups:

```mermaid
flowchart TB
    A["Integration suite"] --> B["API + PostgreSQL"]
    A --> C["Messaging + broker"]
    A --> D["External HTTP contract"]
    A --> E["Deployment / E2E"]
    B --> B1["Spring context + Postgres container"]
    C --> C1["Producer/consumer + broker container"]
    D --> D1["HTTP client + WireMock/MockWebServer"]
    E --> E1["Ephemeral stack / controlled staging"]
```

### 6.1. Real Database in Persistence Tests

Use PostgreSQL (or the exact engine the system runs) for tests of migrations, constraints, SQL queries, locking, transactions, unique indexes, and type mapping. Substituting H2 may speed things up, but if risks involve SQL dialect/transactions, its fidelity is insufficient.

Agree on:

- An image version compatible with the production version, avoiding uncontrolled dynamic tags.
- Migrations actually executed before assertions.
- Tests not sharing data outside their permitted scope.
- Containers running with reasonable network isolation and test-only credentials.
- Not claiming a database is "production-like" solely because the engine name matches if extensions, collation, or isolation differ.

### 6.2. Real Broker in Messaging Tests

When verifying publish/subscribe, serializers, consumer groups, retry/ack, or duplicate handling, a real broker in a container provides more value than calling a Java handler directly.

A messaging test can:

1. Create an order/test event with a distinct `eventId` and `correlationId`.
2. Publish via the real producer to the broker.
3. Wait for the final outcome in the database or consumer observable.
4. Confirm the consumer does not create duplicate side effects when receiving a duplicate.
5. Clean up test data and resources per policy.

For asynchronous processing, use bounded polling instead of a fixed sleep:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(reservationRepository.existsByOrderId(orderId))
            .isTrue()
    );
```

`await()` is an Awaitility API and requires the corresponding dependency. The 15-second duration is illustrative and must be tuned based on CI. Async tests should also log the event ID, topic, consumer group, and final outcome to narrow down timeouts.

If testing an outbox mechanism, assert that the event does not appear on transaction rollback and that eventual delivery occurs after commit. A broker in a container does not automatically solve transactional synchronization between DB and messaging.

### 6.3. HTTP Stub to Control External Systems

When testing a payment gateway, use a real HTTP client and a stub running over an HTTP socket to verify:

- Request path, method, headers, JSON body, and idempotency key.
- Responses `200`, `400`, `429`, `503`, timeouts, and connection resets.
- Bounded retries that do not cause duplicate payment states.
- Bodies missing fields or having wrong types are not silently treated as successful payments.

Mocking at the HTTP client method layer can be useful for unit tests, but does not test serialization, status mapping, or network timeouts. When the real provider changes its contract, a stub on its own can remain green; supplement with scheduled and bounded contract tests or sandbox tests.

### 6.4. When Is the Full Stack Needed?

An ephemeral environment with multiple services is typically worthwhile when testing:

- Ingress, TLS, service discovery, and network policies.
- Environment variable configuration, secret/credential binding, and health checks.
- Version compatibility between deployed producers and consumers.
- Cross-service business flows that testing inside a single JVM cannot reproduce.

Do not use full-stack E2E tests to replace all lower-layer integration tests. A failing E2E test has more possible causes, takes longer, and makes it harder to pinpoint the offending field or method.

## 7. Fixtures and Data Isolation: Prerequisites for a Truly Reliable Environment

**A fresh environment does not mean clean data; a shared environment does not guarantee flakiness.** Results depend on the rules for creating, using, and cleaning up state.

Types of state to consider:

| Resource | Collision Example | Isolation Approach |
|---|---|---|
| Database | Two tests both update `orderId=1` | Dedicated keys, dedicated schema/DB, ordered cleanup |
| Broker | Test B reads Test A's message | Dedicated topic/group when appropriate, correlation ID filtering, offset management |
| Cache | Leftover key from a previous test | Namespace prefix per test run or dedicated cache |
| Object storage | File with same name overwritten | Dedicated bucket/prefix, post-test cleanup |
| Search index | Slow/unsynchronized index data | Dedicated index/alias, status polling |
| External sandbox | Shared quota, account, or data | Dedicated tenant/test account, uniquely identified data |
| System clock | Test compares timezone-dependent timestamps | Inject `Clock` and pin timezone policy where appropriate |

### 7.1. Choosing a Reset Strategy That Matches Transactions

**Rolling back the test transaction** is usually fast and convenient for repository tests running in the same transaction. However, it cannot always clean up data when:

- An HTTP request runs through a real server in a different thread/transaction.
- A Kafka consumer or `@Async` task commits independently.
- A service uses a `REQUIRES_NEW` transaction.
- A broker or external API has already received a side effect.

In these cases, explicit cleanup, separate schemas/databases, or dedicated containers are required. If the goal is to verify behavior at **commit** time, do not let `@Transactional` on the test mask the real behavior.

Example of an intentional fixture:

```text
Given:
  customerId = unique UUID for the current test
  sku = "book-01"
  no order carries correlationId X

When:
  POST /api/orders with quantity = 2

Then:
  HTTP 201; exactly one order belongs to correlationId X
  committed data has quantity = 2
  corresponding event (if in scope) carries the exact correlationId X

Cleanup:
  delete state owned by X or destroy dedicated database/schema
```

In a shared environment, avoid `TRUNCATE` on entire service tables if it can affect other tests or users. In a dedicated container with a controlled test schema, resetting whole tables can be appropriate and faster than per-record cleanup.

### 7.2. Which Level of Isolation Is Enough?

There are at least five common levels:

- **Record keys:** each test has its own ID; fast, but does not cover all unique/shared resources.
- **Schema:** each test group has its own schema, migrations, and search path; watch out for extensions and connection pools.
- **Database:** each job uses a dedicated database; clearer isolation of data and permissions.
- **Container/service:** each job or class uses a dedicated process; costs startup/RAM.
- **Full stack/namespace:** each PR has its own application and corresponding resources; more expensive, but tests deployment well.

Choose the **smallest level sufficient to prevent unintended interaction**. You do not have to provision a separate broker/container per test if consumer groups, topics, or event correlation already provide reliable isolation. Conversely, merely attaching a UUID to a payload is insufficient when tests need to alter shared topic configuration.

## 8. Designing Shared Environments to Reduce Noise

Shared staging still has value, especially for infrastructure/deployment-related tests. For results to be trustworthy, clear conventions must be set:

1. **Version:** identify the commit/tag of each service under test; avoid staging changing mid-run.
2. **Ownership:** designate a person/team responsible for infrastructure and deploy history; tests know where to fetch logs/metrics.
3. **Data:** dedicated accounts, tenants, namespaces, or prefixes; forbid tests from deleting out-of-scope data.
4. **Concurrency:** decide which tests can run in parallel and which require resource locking.
5. **External dependencies:** distinguish code defects from provider outages/quotas.
6. **Cleanup:** have retention limits and mechanisms to clean up orphaned data, subscriptions, topics, and namespaces.
7. **Access:** tests have only necessary permissions; credentials are not hardcoded and do not appear in logs.

A viable strategy is keeping a shared cluster for networking and infrastructure services while provisioning dedicated databases/schemas and namespaces per PR/test run. If the broker remains shared, isolation must be enforced at the topic/consumer group level and with appropriate access controls. If shared staging only holds a single deployed version, avoid using its results to conclude whether an undeployed pull request works correctly.

### 8.1. Distinguishing Environment Defects from Application Defects

When an integration test fails:

| Symptom | Hypothesis to Check |
|---|---|
| Fails only on staging after another team's deploy | Version drift or shared data changed |
| Fails only in parallel CI | Fixture, port, topic, schema, or resource collision |
| Passes locally but CI cannot connect to container | Docker/runtime, DNS, port mapping, network/runner |
| Occasionally times out waiting for consumer | High broker load, polling/timeout, offset/consumer group |
| Multiple unrelated tests fail simultaneously | Shared outage: DB, broker, network, image registry |
| Fails only after a migration change | Different schema/extension/version or migration order |

**Do not automatically rerun until green.** Retries can hide real race conditions. If a diagnostic rerun mechanism exists, record the initial failure, retry count, and environmental cause rather than treating a green rerun as proof of a reliable test.

## 9. Ephemeral Environments in CI: Lifecycle and Ensuring Cleanup

A PR environment typically goes through these stages:

```mermaid
flowchart LR
    PR["PR/CI job starts"] --> A["Provision namespace, network, test secrets"]
    A --> B["Deploy service + DB/broker dependencies"]
    B --> C["Run migrations + readiness"]
    C --> D["Seed fixtures and integration tests"]
    D --> E["Collect logs, traces, test reports"]
    E --> F["Destroy resources in finally/cleanup"]
```

To prevent "ephemeral" processes from lingering long-term, you need to:

- Tag resources with the run/PR ID and an **expiration timestamp** where infrastructure supports it.
- Create/manage test-only credentials; revoke and delete them along with the environment.
- Execute cleanup even when tests fail or are canceled.
- Have an orphan-cleanup mechanism when a pipeline is terminated before cleanup runs.
- Cap concurrent stacks, CPU/RAM/storage quotas, and appropriate log retention.
- Collect logs and diagnostic artifacts **before** tearing down to avoid losing evidence.
- Verify readiness rather than fixed `sleep(30)`; use bounded timeouts.
- Define who is responsible if provisioning/teardown fails.

An environment destroyed upon completion is not necessarily cheaper than a shared environment. Actual cost depends on PR count, provisioning time, allocated resources, and lifetime. Measure job minutes, resource usage, and provisioning failures rather than choosing by gut feel.

### 9.1. External Systems and Secrets in Ephemeral Environments

A payment sandbox or email service often remains a shared resource even when internal services have dedicated namespaces. Prevent tests from sending real transactions or emails to real users. Instead:

- Use HTTP stubs for multi-case regression tests and intentional failure scenarios.
- Use per-team/per-job sandbox accounts with clear quotas and test data.
- Do not print tokens, passwords, personal data, or full payment responses to public logs.
- Do not grant production credentials to test pipelines.
- Verify DB/broker permissions only allow access to test resources.

The ability to create an ephemeral environment **does not** mean pipelines may interact freely with external dependencies; each adapter's target and effective permissions must be checked.

## 10. Optimizing Speed Without Sacrificing Defect Detection

Feedback time is the sum of setup, application startup, running assertions, async waiting, and failure handling. Trimming unnecessary parts is usually better than dropping a boundary that needs verification.

```text
Total useful feedback time
  = environment provisioning + dependency startup
  + migration/fixtures + test execution
  + async processing wait time
  + time spent rerunning or triaging noisy failures
```

Common levers:

| Bottleneck | Adjustment | Note |
|---|---|---|
| Repeated image pulls | Use appropriate image/registry caching in CI | Still pin versions and schedule security updates |
| Multiple Spring contexts | Standardize test configuration to leverage context caching | Never share a context pointing to a stopped container |
| Multiple database startups | Group tests with identical DB needs or manage suite-level containers | Must have data isolation |
| Oversized seed data | Minimal per-case fixtures | Do not skip constraints/behaviors under test |
| Long polling/sleeps | Wait on final conditions with bounded timeouts | Tune timeouts to CI to avoid flakiness |
| Redundant full-stack suites | Push edge cases down to the closest boundary test | Keep a few critical end-to-end paths |
| Under-resourced CI runners | Tune concurrency and CPU/RAM | Do not parallelize while state is still shared |
| Unstable shared staging | Provision dedicated namespaces/data or move test groups to ephemeral | Still need selective real deployment tests |

Do not enable Testcontainers reuse mode as a default CI optimization; reuse has different lifecycle characteristics and can leave leftover state across test runs. If actively reusing dependencies, enforce a consistent ownership, reset, and version model.

## 11. Tiering Test Execution by Environment Level

An illustrative CI strategy:

| Tier | Environment | Cadence | Suitable Tests |
|---|---|---|---|
| **Fast feedback** | Local/CI runner JVM, Spring slice tests | Every commit/PR | Validation, API mapping, logic, adapter contracts |
| **Integration gate** | Spring TestContext + PostgreSQL/broker containers as needed | Every PR | Migrations, transactions, producer-consumer, dependency errors |
| **Extended integration** | Ephemeral stack per PR or job | High-risk PRs / pre-release | Cross-service flows, rollout config, networking, compatibility |
| **Sandbox compatibility** | Controlled shared provider sandbox | Scheduled or on contract change | External APIs and contract changes |
| **Deployment smoke** | Target deployment environment | Post-deploy | Readiness, connectivity, a few essential business flows |

This is an illustrative tiering, not a rule that every project must adopt all five tiers. A monolith with a DB and a few external APIs might only need Spring TestContext + Testcontainers plus a set of contract tests.

### 11.1. Grouping with JUnit Tags

JUnit Jupiter supports tagging so pipelines can select the right test groups:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderRepositoryIntegrationTest {
    @Test
    void persistsOrderWithRealDatabase() {
        // Test with PostgreSQL Testcontainers.
    }
}

@Tag("external-contract")
class PaymentSandboxContractTest {
    @Test
    void acceptsDocumentedPaymentResponse() {
        // Run only when valid sandbox credentials and quota are available.
    }
}
```

Tag names do not by themselves dictate when tests run. Gradle/Maven and the pipeline must be configured to include/exclude tags per job. Some projects also separate source sets for integration tests, which likewise requires explicit build configuration.

### 11.2. Measuring the Right Metrics

Useful metrics:

- Startup duration for dependencies, migrations, and the full suite at p50/p95.
- Environment provisioning wait time and out-of-resource runs.
- Rerun counts and non-reproducible failure rates.
- Failure rate due to fixture collisions or shared dependencies.
- Developer time spent diagnosing red integration tests.
- Interaction defects caught at PR vs. defects found only post-deploy.
- Ephemeral environment cost per run when running on billed infrastructure.

Do not set rigid targets like "the whole suite must take under 2 minutes" as an absolute rule. Reasonable thresholds depend on the system, risk level, and expected development turnaround.

## 12. Decision Scenario: Extending the Order Service

Suppose a team develops three new features:

**Scenario A — Validating order quantity limits**

Rule: `quantity` must be positive; the API must not write an order if invalid. Some pure validation tests can run very fast via an MVC slice. For cases needing proof that PostgreSQL constraints block invalid data from both API and batch paths, use PostgreSQL Testcontainers. Staging or a broker is unnecessary for every input test.

**Scenario B — Committed orders must be published to the broker**

Rule: no event may be emitted for rolled-back transactions, and committed events must eventually reach the consumer. Requires PostgreSQL with the real outbox mechanism, a compatible broker, and real consumer/producer in a dedicated integration test. Containers on the CI runner can be used, isolating event IDs and awaiting final state. Shared staging should only supplement topology checks if the deployment path poses a distinct risk.

**Scenario C — Post-deploy, Inventory service cannot reach Order service**

The risk lies in service discovery, network policies, environment variables, or TLS. Tests running both services in a single Spring context are insufficient. Use an ephemeral stack with deployment and network configuration close to the target environment or a version-controlled shared integration cluster; collect networking logs and verify a deployed flow.

| Scenario | Primary Environment Choice | Why |
|---|---|---|
| A — Validation + DB constraint | Spring TestContext; PostgreSQL Testcontainers for constraints | Keeps feedback fast while still checking the real engine at the DB boundary |
| B — Transaction + broker | Dedicated PostgreSQL/broker containers per job or class | Verifies publish/consume interactions and isolates state |
| C — Post-deploy connectivity error | Ephemeral multi-service stack or controlled staging | Needs verification of network/deployment configuration |

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating container environments as always production-like | Misses TLS, network policies, resource limits | List fidelity dimensions to check and test deployment separately |
| Running all integration tests on shared staging | Flaky, hard to reproduce, wrong versions | Testcontainers for local boundaries; separate data/namespaces when using staging |
| Using H2 instead of PostgreSQL for migration/constraint tests | Misses SQL dialect or transaction behavior | Use real PostgreSQL via container |
| Creating a fresh database while sharing broker topics/groups | Events from other tests interfere | Isolate all relevant stateful dependencies |
| Putting `@Transactional` on every test and trusting rollback cleans all | Side effects in other threads, brokers, HTTP persist | Verify real commits, clean up, or separate resources |
| Letting a cached context point to a stopped container | CI fails intermittently depending on class order | Align context/container lifecycle and caching strategy |
| Reusing containers without resetting state | Tests can depend on prior runs | Isolate fixtures, reset, or use fresh environments |
| Waiting for services with fixed `Thread.sleep` | Startup varies; tests become flaky | Health/readiness + bounded polling |
| Failing to clean up ephemeral envs on pipeline failure | Wastes resources, leaks lingering test secrets | Cleanup across all exit paths + TTL/janitor |
| Sharing a provider sandbox for all negative tests | Unwanted quota usage and side effects | HTTP stubs for regression; bounded sandbox tests |
| Rerunning red tests until green | Masks races and data collisions | Record first failure and determine root cause |

## 14. Exercise: Designing an Environment Matrix

**Context:** The `Checkout` service handles three capabilities: creating orders in PostgreSQL, calling Payment HTTP, and sending `OrderCreated` to Inventory via a broker. Currently all unit tests pass; CI is slow and occasionally fails when two branches run concurrently.

### Requirements

Design environments and tests for five cases:

1. API rejects `quantity = -1` and writes nothing to DB.
2. Order creation SQL runs properly on real PostgreSQL.
3. Payment API returns `503`, causing the service to perform bounded retries.
4. Consumer receives the same event twice but writes only one reservation.
5. After deployment, Inventory service can connect to the broker and successfully process an order.

A reference plan:

| Case | Environment | Real Dependencies | Isolation / Observation |
|---|---|---|---|
| 1 | Local/CI Spring MVC test; add DB integration if persistence assertion needed | MVC; DB depending on goal | Assert HTTP 4xx; no order exists for request ID |
| 2 | PostgreSQL Testcontainers | DB engine, migrations, repository | Dedicated database per suite or reset fixtures |
| 3 | Spring HTTP client + WireMock | Client/stub HTTP protocol | Per-test stub, verify call/retry count |
| 4 | Broker container + matching consumer and DB | Broker, serializer, consumer | Unique `eventId`, assert only one final side effect |
| 5 | Ephemeral deployed stack or version-pinned staging | Services, broker, network/config | Test account/namespace, correlation ID, readiness/logs |

**Extension:** suppose case 4 fails only when two CI jobs run in parallel. Check broker group/topic, event ID, and database keys before increasing timeouts. If the cause is a shared consumer group, raising the timeout may merely delay the failure; fix the shared resource directly.

### Sample Environment Decision Record for Test Documentation

```text
Name: OrderCreated is processed by consumer exactly once
Defect to catch: duplicate delivery causing two reservations
Real boundary: producer -> broker -> consumer -> inventory DB
Environment: broker + DB containers on CI runner
Lifecycle: per test suite/job
Isolation: unique eventId/orderId, controlled state reset
Fixture: valid order; duplicate event with same eventId
Assertion: one reservation; consumer does not write duplicates
Timeout: bounded, based on CI measurements
Cleanup: delete test-owned resources/state
Diagnostics: eventId, correlationId, consumer group, DB state
```

Such a brief decision record helps maintainers understand **why a real dependency must be started** and what conditions would invalidate the test.

## 15. Checklist Before Finalizing an Integration Test Environment

- [ ] Integration boundaries and defect classes to detect are identified.
- [ ] Execution location (local), packaging mechanism (container), ownership (shared), and lifecycle (ephemeral) are clearly distinguished.
- [ ] Only real dependencies needed for assertions are started; critical boundaries are still tested for real.
- [ ] Engine/version/schema migrations and configuration have appropriate parity with the target environment.
- [ ] Exactly which stateful resources are dedicated and which remain shared is known.
- [ ] Fixtures, transactions, commit/rollback, and cleanup ensure tests run independently.
- [ ] Spring TestContext cache does not reuse connections to stopped containers.
- [ ] Async tests use bounded waiting and unique identifying data.
- [ ] Shared environments have clear versions, owners, and data policies.
- [ ] Ephemeral environments have readiness checks, artifact collection, and cleanup even on CI failure.
- [ ] External APIs are tested with stubs or purpose-scoped sandboxes, without production data/credentials.
- [ ] CI speed, flaky rate, diagnostic time, and infrastructure cost are measured to choose appropriate run cadences.

## Conclusion

Choosing an integration test environment is not an exclusive choice among **local, container, shared, or ephemeral**. These are four combinable attributes: execution location, packaging mechanism, sharing model, and lifecycle. An effective choice starts from the **defects to detect**, uses real dependencies at the right boundaries, isolates all critical state, and verifies observable behavior. Spring TestContext, JUnit, and Testcontainers typically form a reproducible foundation for testing API–service–database–messaging; shared/ephemeral environments add the ability to verify deployment, networking, and multi-service collaboration. When fixtures, transactions, cleanup, and CI are designed upfront, a test suite becomes sufficiently faithful, fast, and reliable for long-term maintenance.
