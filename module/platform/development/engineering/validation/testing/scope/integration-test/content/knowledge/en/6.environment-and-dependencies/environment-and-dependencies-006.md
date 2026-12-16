# Distinguishing Infrastructure Provisioning Failures from Product Integration Failures

## 1. Why Must We Identify the Exact Failure Class?

When an integration test fails, the message "integration test failed" does not identify the cause. Perhaps the **PostgreSQL container failed to start** because the Docker daemon stopped; or perhaps PostgreSQL was ready yet the **application wrote the wrong data** due to a change in JPA mapping. Both turn the pipeline red, yet their remediation, owner, and product quality implications differ completely.

In the **Environment and Dependencies** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, learners must operate suites verifying real interactions across **APIs, services, databases, messaging, and external dependencies** using **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation**, while keeping results stable in CI. Accurate failure classification is the prerequisite for a test suite to deliver useful engineering signals rather than ambiguous alerts.

**First distinction to remember:**

- **Test infrastructure provisioning/startup failure:** resources needed to execute the scenario were never provisioned or never became ready. Examples: Docker unreachable, container image failed to pull, network port unallocated, broker failed to start.
- **Product integration failure:** the application or product component crossed a boundary under test yet collaborated improperly—for instance, wrong JSON mapping, SQL incompatible with schema, uncommitted transaction, HTTP client sending wrong headers, or consumer failing to process a valid event.
- **Test harness / fixture failure:** the test itself prepared invalid data, held false assumptions, misused helper APIs, leaked state, or cleaned up incorrectly so results do not reflect a product defect. This third category must be separated to avoid blaming infrastructure or the product when the test itself is buggy.

These three groups are **diagnostic root-cause classifications**, not three mutually exclusive exception classes. An `ApplicationContext` startup error can stem from a missing test environment secret, or from a bean wiring bug in product code. Observe the **stage of occurrence, earliest trace, and owning component** before concluding.

### Learning Objectives

After this lesson, you will be able to:

1. Identify whether a test failed at **provisioning, startup, wiring, migration, execution, or assertion**.
2. Recognize signals from Docker/Testcontainers, PostgreSQL, brokers, HTTP servers, Spring TestContext, and fixtures.
3. Separate **unready environments** from **products incompatible with ready dependencies**.
4. Use evidence from JUnit failures, container logs, startup logs, datasource/JDBC, HTTP traces, Kafka consumers, and correlation IDs.
5. Design preflight checks, readiness, fixtures, timeouts, and cleanup to reduce spurious failures in CI.
6. Write failure reports with evidence-backed conclusions, avoiding automatically labeling every startup failure as infrastructure.

## 2. Lifecycle of an Integration Test

A Spring Boot + Testcontainers test passes through several stages before the first assertion runs:

```mermaid
flowchart TD
    A["CI runner and Docker"] --> B["Pull image / create container"]
    B --> C["Container started / service ready"]
    C --> D["Spring TestContext creates beans and connections"]
    D --> E["Migrations, schema, fixtures"]
    E --> F["Trigger scenario: HTTP / service / message"]
    F --> G["Interact with DB, broker, external API"]
    G --> H["Observe outcome and assertions"]
    H --> I["Cleanup and close resources"]
```

Each stage carries its own diagnostic question:

| Stage | Question to Answer | Common Failures |
|---|---|---|
| 1. CI runner | Does the host have Docker, network, permissions, and sufficient resources? | Cannot reach Docker daemon, out of disk space, runner forbids containers. |
| 2. Provision container | Was the image pulled and container created? | Image pull timeout, registry rate limit, missing image, mount error. |
| 3. Readiness | Is the process inside the container serving connections? | PostgreSQL not accepting TCP yet; Kafka broker unready; wrong wait strategy. |
| 4. Spring context | Did product beans and config initialize validly? | Missing required property, bean cycle, wrong URL target, datasource unreachable. |
| 5. Migration/fixture | Were schema and preconditions set up properly? | Migration SQL error; fixture violates unique key; invalid seed order. |
| 6. Act | Did the call actually reach the API/service/broker? | HTTP 404, 401, timeout, wrong route, or wrong topic. |
| 7. Integration | Did components exchange and persist data properly? | Incompatible JSON, transaction rollback, wrong message schema, consumer exception. |
| 8. Assert | Does the observed outcome match the contract? | HTTP 200 instead of 201; missing DB row; projection in wrong state. |
| 9. Cleanup | Were test resources cleaned properly? | Cleanup SQL failure, consumer still running, next test data-contaminated. |

**Principle:** where a failure is detected narrows the investigation, yet **does not automatically determine its category**. For example, a migration failure appears before test methods run, yet if the migration was introduced by new product code and fails consistently on the right PostgreSQL version, that is usually a product compatibility bug, not "weak CI."

## 3. Classification Criteria Based on Cause and Evidence

### 3.1. Test Infrastructure Failures

These failures prevent required resources from **being provisioned per the test environment contract**. Examples:

- Docker socket unreachable; daemon stopped or CI runner lacks Docker support.
- Registry cannot serve images due to outage, network restrictions, or missing pull auth.
- Container created but killed by runner memory/CPU/disk limits.
- Missing network/container DNS enabling test resources to communicate.
- Port binding blocked, or startup/wait strategy mismatched with runner topology.

In these cases, the scenario **never got a chance to run against ready dependencies**. Failure does not prove product business logic is broken. However, if the application itself must run in that same topology in production, a network/config error can become a product or deployment issue requiring system-level verification.

### 3.2. Product Integration Failures

Failures occur when components are provisioned validly yet the product integration path is defective. Examples:

- Repository sends SQL incompatible with a validly migrated PostgreSQL schema.
- Service saves an order yet fails to emit an outbox event per contract.
- Controller maps a JSON field incorrectly onto an entity.
- HTTP client uses a path, header, or media type violating the provider contract.
- Consumer receives a message on the right topic/schema yet deserializes or updates the database wrongly.
- Transaction boundaries are wrong, causing partial commits where atomicity is required.

A useful indicator is **reproducibility**: with valid environment configuration and ready dependencies, rerunning the same input fails at the same product boundary. Even so, product race conditions may appear only intermittently; intermittency alone is **insufficient** to blame CI.

### 3.3. Test Harness, Fixture, and Assertion Failures

- Test hardcodes `localhost:5432` while Testcontainers maps a dynamic port.
- Fixture inserts two records with the same unique key and reports "database failure."
- HTTP test uses `@Transactional` expecting rollback of server-committed data, leaving stale rows for the next test.
- Assertion reads an entity still sitting in JPA's first-level cache and concludes it was written to DB.
- Test sends a message before the test consumer receives partition assignments, causing the probe to miss the record.
- Test computes expected from actual, or asserts against the wrong contract, making pass/fail meaningless.
- Timeout is lower than measured CI startup duration; test reads projection before consumer finishes.

These cases require fixing test design or fixture mechanisms rather than arbitrarily raising retries or altering business logic to "make the test pass."

### 3.4. Overlapping Cases

An exception like `Connection refused` can belong to multiple categories:

| Observed Circumstance | High Probability | Next Verification |
|---|---|---|
| PostgreSQL process not bound to port yet; container just started | Readiness/setup | Check wait strategy, PostgreSQL logs, and startup timeout. |
| PostgreSQL healthy; app connects to old hostname or hardcoded port | App/test harness config | Compare `spring.datasource.url` and `getJdbcUrl()`, plus where properties are overridden. |
| PostgreSQL healthy; production app pod has wrong network policy | Deployment integration | Check routing, policies, secrets, and production-equivalent topology. |
| PostgreSQL killed mid-scenario due to CI OOM | Infrastructure/resources | Container exit code, OOM events, runner memory, and logs. |
| Consumer test runs before Kafka topic exists due to missing setup | Fixture/readiness | Verify topic creation step and consumer assignment. |
| Topic supposed to be created by app was not created due to config/logic bug | Product integration | Check topic initialization contract and configuration beans. |

A good diagnostic result can temporarily state **"insufficient evidence; need log X and state Y."** Avoid forcing an ambiguous error into infra or product labels prematurely.

## 4. Quick Diagnostic Decision Map

```mermaid
flowchart TD
    S["Integration test failed"] --> Q1{"Were containers/dependencies provisioned?"}
    Q1 -- "No" --> P["Collect Docker, image, network, runner logs"]
    P --> P2["Classify as infra if provisioning contract unmet"]
    Q1 -- "Yes" --> Q2{"Were dependencies ready and connected properly?"}
    Q2 -- "No" --> R["Check readiness, URL/port/credentials, and startup logs"]
    R --> R2{"Error in environment or product config?"}
    R2 -->|"Runner / waiting for service"| P2
    R2 -->|"App config / connection contract"| I["Investigate product integration"]
    Q2 -- "Yes" --> Q3{"Did Spring context/migration/fixtures succeed?"}
    Q3 -- "No" --> C["Read root cause, SQL, migrations, bean config, and seeds"]
    C --> H["Classify by failing component: product / fixture / infra"]
    Q3 -- "Yes" --> Q4{"Did the scenario reach the target boundary?"}
    Q4 -- "No" --> T["Check HTTP client, topic, test driver, and preconditions"]
    T --> H
    Q4 -- "Yes" --> Q5{"Assertion mismatch on observed data?"}
    Q5 -- "Yes" --> I
    Q5 -- "No, yet test failed" --> X["Check timeouts, harness, cleanup, observers"]
    X --> H
```

Do not treat the diagram as an automated absolute classifier. It merely guides **evidence collection in order**, from external dependencies inward to product boundaries. One initial cause can trigger cascading secondary exceptions: e.g., Kafka unready causes Spring context failure, consumer timeouts, and missing projection assertions. Find the **earliest relevant failure event**, not just the final "expected 1 but was 0."

## 5. Analyzing Docker and Testcontainers Failures

### 5.1. Docker Daemon Unreachable

Typically Testcontainers reports it could not find a valid Docker environment or cannot connect to the Docker endpoint. PostgreSQL/Kafka initialization never happened.

**Collect:** CI runner name, OS, permissions of the test user, Docker service/socket status, Docker environment variables, and Testcontainers logs. If Docker is not running, do not tweak SQL or assertions; they never got a chance to run.

**Action:** fix Docker permissions, runner configuration, or runner image; use a runner with container support. Never replace Testcontainers with a mock database just to turn the pipeline green when the goal is testing real PostgreSQL.

### 5.2. Image Pull Failures

Symptoms: registry query errors, nonexistent image tags, DNS, registry TLS, rate limits, or pull timeouts. No container instance exists yet.

**Action:** verify image/tag, registry, proxies, and CI pull policies; pin reproducible image versions. A single retry for demonstrably transient registry hiccups can be reasonable, provided original pull logs are kept and a passing retry is not treated as proof of zero issues.

### 5.3. Container Started Yet Service Unready

Container `running` only means the process/container exists; it **does not guarantee** PostgreSQL accepts JDBC, Kafka accepts producers, or Redis is ready.

**Distinguish:**

- **Startup/liveness:** process exists.
- **Readiness:** process can accept requests required for tests to proceed.
- **Functional correctness:** once ready, whether the process handles requests properly.

Testcontainers provides wait strategies and module-integrated startup checks. Use readiness conditions fitting each dependency—e.g., PostgreSQL accepting connections and Kafka brokers reachable at bootstrap. Never substitute `Thread.sleep(10000)`, because fast runs waste time and slow runs still fail.

### 5.4. Container Stopped Mid-Run

If a container became ready and served part of a scenario before stopping, determine why:

- OOM kill, disk full, or dependency process crash.
- A test/helper stopped the container prematurely.
- Lifecycle mismatch between per-class `@Container` and Spring context cache.
- Faulty dependency configuration supplied by the test.

Container status and exit code are key evidence, yet if **product code generated a workload crashing the dependency**, it cannot simply be dismissed as infra failure; analyze the triggering agent.

## 6. Analyzing Spring TestContext, Datasource, and Migrations

### 6.1. "Failed to Load ApplicationContext" Is Not a Final Conclusion

Spring TestContext initializes the context before calling test methods. The top stack trace line usually only shows **which step failed**, while the root cause can be:

- `BeanCreationException` from missing bean config or dependency cycles.
- Wrong datasource URL, wrong credentials, or unreachable database.
- Migration SQL/schema error.
- Required HTTP port already occupied when not using random ports.
- HTTP client bean missing base URL; test profile missing property.
- Container stopped while a cached Spring context retains the old endpoint.

Read the **deepest relevant root cause** plus the logs immediately preceding it, then match against the configuration owner. Do not blame all `ApplicationContext` failures on CI merely because the test method had not started.

### 6.2. Migration Failure: Infrastructure or Product?

Suppose PostgreSQL is ready yet Flyway/Liquibase fails:

```text
ERROR: column "status" of relation "orders" does not exist
```

If the migration is part of product code and fails consistently on the intended engine/version, that is strong evidence of a **product schema or migration ordering defect**. Conversely, if tests point at the wrong schema, hit leftover data from another suite, or skip migrations due to a wrong test profile, the cause likely lies in **test setup**.

Investigation steps:

1. Verify the connected database is truly the provisioned Testcontainers instance.
2. Check which migrations ran, in what order, their outcomes, and target schema.
3. Compare expected schema state against actual state after each step.
4. Separate migration/compatibility SQL errors from fixture seed/cleanup errors.
5. Document evidence and classify by confirmed root cause.

### 6.3. URLs and Credentials

With Testcontainers, PostgreSQL usually maps to a dynamic host/port. Never assume the database lives at `localhost:5432`. Supply them dynamically:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

This wires dependency endpoints into Spring TestContext. If the app still connects to another DB, check property precedence, profiles, custom datasource beans, or context caching. Fix the misconfigured path; never raise timeouts to mask a nonexistent URL.

## 7. Integration Test Example: Observing the Right Boundaries

Suppose a Spring Boot application provides:

- `POST /api/orders` accepting valid `requestId`, `sku`, and `quantity`, returning `201 Created` with `id`.
- `OrderService` creating the order and writing to `orders` via a real repository.
- Flyway/Liquibase initializing the corresponding schema in PostgreSQL.

This example illustrates **making infrastructure errors obvious during setup**, then verifying business behavior at HTTP and database boundaries. Entity, controller, schema, and DTO names must match your project; without the matching app, the snippet cannot run standalone. Uses Java 17+, Spring Boot, JUnit Jupiter, Testcontainers, and AssertJ.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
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

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpDatabaseIT {

    // Provision real dependency in test environment.
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createOrder_returns201_andPersistsRequestedData() {
        requestId = "it-" + UUID.randomUUID();
        var request = new CreateOrderRequest(requestId, "SKU-42", 2);

        // ACT: request flows through real HTTP server and service.
        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders", request, OrderResponse.class
            );

        // ASSERT: expectations on API contract.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();

        Long orderId = response.getBody().id();
        assertThat(orderId).isNotNull();
        assertThat(response.getBody().requestId())
            .isEqualTo(requestId);

        // ASSERT: data persisted in PostgreSQL.
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE id = ? AND request_id = ?
                  AND sku = ? AND quantity = ?
            """,
            Long.class, orderId, requestId, "SKU-42", 2
        );
        assertThat(count).isEqualTo(1L);
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(Long id, String requestId) {}
}
```

### 7.1. Reading Failure Points

| Failure Point | Direct Evidence | What to Investigate |
|---|---|---|
| `postgres` fails to start | Testcontainers provisioning/startup error | Docker, image, disk, network, ports, container logs. |
| Context fails to initialize | Spring stack trace before test method | Beans/config, datasource, migrations, container lifecycle. |
| `postForEntity` fails to connect | HTTP/TCP error | Embedded server readiness, port/base URL, context, client. |
| Response other than `201` | Actual HTTP status/body | Routing, validation, security, service, server errors. |
| `jdbc.queryForObject` throws SQL error | DB reached yet query failed | Schema, mapping, migrations, datasource, test probe query. |
| `count == 0` | Expected row missing in queried DB | Transaction commit, mapping, DB target, request ID, service. |
| Cleanup SQL fails | Teardown error | FKs, deletion order, lost connection, async side effects. |

**Important:** never classify purely by exception name. `Connection refused` in `postForEntity` may mean the embedded server failed to start, yet if the app is configured to bind a real port and binding config is broken, investigate product code/config as well.

### 7.2. Evidence Scope of This Example

This is an **HTTP → Spring application → PostgreSQL** test. It does not test Kafka, payment APIs, or external providers. If the application also creates outbox rows, order items, or emits async events, cleanup in the example must expand according to data relations and consumer completion timing. Never extrapolate from a minimal example to claim the entire system is tested end to end.

`@Transactional` on an HTTP test **does not roll back** transactions committed by requests running on server threads. Therefore use explicit cleanup, isolated DBs/schemas, or suite-level containers; never mistake stale data for product bugs. If cleanup fails because the DB lost connection, record that as a **secondary failure** following the primary fault.

## 8. Analyzing Integration Failures Across HTTP, Database, and Messaging

### 8.1. Unexpected HTTP Responses

Suppose the backend returns `404` when the test calls `POST /api/orders`:

- Check where the request actually went (base URL, path, HTTP method, routing).
- Read controller and filter logs to see if the request entered the application.
- If `TestRestTemplate` points to the right app and the endpoint was removed or altered breaking contract, that is a product integration defect or API regression.
- If the test driver misspelled the path while the product contract is accurate, that is a test harness defect.
- If the request hit a different service due to misconfigured gateway/test DNS, investigate environment and routing.

On `401/403`, distinguish missing/expired fixture tokens from faulty product security handling. On `500`, gather the trace with its request ID and server-side root cause; HTTP 500 is a **symptom**, not the final root cause.

### 8.2. Database Returns an Error During Business Execution

For example, the database is healthy and migrations ran, yet server logs show:

```text
org.postgresql.util.PSQLException:
ERROR: null value in column "customer_id" violates not-null constraint
```

If the request carried a valid `customerId` and the controller/service dropped the field while mapping, evidence points toward a product integration bug. If the fixture built a request missing `customerId` violating scenario preconditions, that may be a test bug. Trace **input values, mapping path, real SQL, and constraints** before deciding.

### 8.3. Unready Kafka Broker vs. Broken Consumer

Both failures can end with "projection not found":

| Situation | Traces to Inspect | Initial Assessment |
|---|---|---|
| Kafka broker fails to start/become ready | Container exit, broker logs, bootstrap connection failure | Infrastructure or test broker configuration. |
| Producer uses wrong bootstrap server | `spring.kafka.bootstrap-servers` config, client logs | Wrong test/app config; identify owner. |
| Producer publishes to wrong topic | Producer logs, broker topics/records | Product contract bug if expected topic was specified. |
| Consumer fails to deserialize valid event | Consumer stack trace, schema version, record | Message/consumer integration bug. |
| Consumer not subscribed when test starts observing | Partition assignment, listener readiness, test consumer group | Setup/readiness bug or test race. |
| Consumer succeeds yet assertion queries different DB | JDBC URL/probe, schema/tenant | Test probe/configuration bug. |
| Consumer retries legitimately yet test timeout is too short | Measured processing duration, retry logs | Adjust deadline to match contract and test goals. |

**Never replace `Thread.sleep(5000)` with `Thread.sleep(30000)` to paper over every failure.** Wait on an observable condition with a bounded deadline:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        long count = projectionRepository
            .countByRequestId(requestId);
        assertThat(count).isEqualTo(1L);
    });
```

This assumes repository/projection components exist in the app under test. On timeout, log topic, partition, consumer group, record key/eventId, listener exceptions, and transaction commits. `ConditionTimeoutException` alone only states the condition was not met before the deadline; it **does not prove** the broker is broken.

### 8.4. External Services and HTTP Stubs

If `PaymentGateway` is replaced by WireMock, distinguish two scenarios:

- WireMock fails to start/bind port: stub dependency provisioning or test environment configuration failure.
- WireMock received the request yet the app sent the wrong path/headers/JSON or mishandled a valid HTTP 200: HTTP client integration defect against the stub contract.
- Stub serves data contradicting the provider contract: faulty test harness, even though the client fails.

An HTTP stub helps tests reproduce timeouts/5xx errors, yet **does not prove the production provider currently works**. Document clearly which paths use real dependencies and which are simulated.

## 9. Evidence Pack: What to Preserve on CI Failure

So someone who did not run the test directly can still classify the failure, preserve a small, boundary-focused evidence pack:

| Evidence Type | Contents to Keep | Notes |
|---|---|---|
| JUnit report | Test class/method, timestamp, duration, exception chain, expected/actual | Keep full root cause and suppressed exceptions. |
| CI runner | Runner ID/OS, CPU/RAM/disk, Docker availability, resource limits | Exclude secrets or tokens. |
| Testcontainers | Image/tag, container IDs, lifecycle, exit codes, startup logs, wait outcome | IDs vary across runs; tie to job ID. |
| Spring startup | Active profiles, bean/config errors, redacted datasource URL, migration status | Avoid dumping all env vars or passwords. |
| HTTP | Method, path, status, correlation ID, request/response timestamps | Redact Authorization, cookies, PII, sensitive payloads. |
| PostgreSQL | SQLState, constraint/query errors, schema/version, transaction info when useful | Do not dump entire production-like datasets. |
| Kafka/messaging | Topic, partition, offset, key/eventId, consumer group, serializer/listener errors | Log minimal sanitized payloads. |
| Fixtures/cleanup | Generated IDs, seed steps, whether cleanup executed | Helps uncover stale data or cross-test collisions. |

### 9.1. Correlating Traces with One Shared ID

When HTTP and Kafka are both involved, generate one unique `requestId` per scenario and propagate it into logs/correlation metadata:

```text
CI job: build-1842
Test: OrderCreatedIT.validOrderReachesProjection
requestId: it-91a3...
POST /api/orders -> HTTP 201, orderId=9321
orders row -> found: orderId=9321
outbox -> created: eventId=evt-b7...
Kafka orders.created -> partition=2, offset=187
consumer -> failure: invalid field type in event payload
projection -> missing at 20s
```

From this trace, we have evidence the DB and broker handled part of the flow, plus a deserialization failure at the consumer. Do not label this "Kafka infra failed" merely because the projection assertion timed out.

### 9.2. Watch Primary Failure vs. Cascading Failures

For example, a test calls an API and hits a SQL error from bad mapping; afterward `@AfterEach` attempts cleanup on an aborted transaction and throws another error. Preserve the stack trace of the **first error**, any extra teardown errors, and the timeline. Looking only at the final cleanup exception risks fixing the wrong helper while missing the business defect.

## 10. Designing CI So Failures Localize by Stage

A stage-clear pipeline can be structured as:

```text
Stage A — Runner preflight
  Check Docker availability, disk/memory budget, and network policy.
  If failed: mark provisioning failed with runner logs.

Stage B — Dependency provisioning
  Testcontainers pulls images, starts PostgreSQL/Kafka, waits for readiness.
  If failed: save container logs and startup exceptions.

Stage C — Application bootstrap
  Spring context, migrations, HTTP server, and listeners start.
  If failed: preserve bean/migration root cause and property sources.

Stage D — Integration scenarios
  Create fixtures, trigger HTTP/service/message, observe DB/broker,
  assert outcomes, and clean up.
  If failed: save JUnit assertions, requestId, traces, and artifacts.

Stage E — Report
  Apply preliminary evidence-based label and investigation owner;
  never auto-convert every test failure into infra.
```

This is a **separation of responsibilities**, not a mandate to create five separate CI jobs. If the test framework cannot execute test methods because `ApplicationContext` failed, reports should show a bootstrap failure preserving the root cause rather than emitting a bogus assertion error.

### 10.1. Separating Infrastructure and Product Outcomes

Triage labels can include:

- `INFRA_PROVISIONING`: resources were not allocated or did not start, backed by logs.
- `TEST_SETUP`: faulty fixtures, scripts, helpers, or observers.
- `PRODUCT_INTEGRATION`: product path crossed ready dependencies yet violated the contract.
- `UNDETERMINED`: insufficient trace data; more information needed.
- `ENVIRONMENT_CONTRACT`: mismatch between app and test environment configuration; assign owner (app, CI, platform).

These are **investigation labels** and should not overwrite JUnit's native pass/fail status. A test failing due to the product must still fail CI; a test unable to run due to provisioning should clearly report **product verification did not run**, not "product passed."

### 10.2. Retrying the Right Target for the Right Purpose

Retries can fit **evidenced transient provisioning faults**, such as a brief network glitch pulling an image. Retries can also be **business behavior** under test, such as an HTTP client retrying HTTP 503 per policy.

Never rerun an entire integration test just to treat a second-try pass as success. If rerunning to collect flakiness data, record both the first failure and the rerun result, and analyze root cause. A test passing on retry does not erase evidence of race conditions, fixture leaks, or unstable connections.

### 10.3. Setting Timeouts per Layer

| Timeout | Applies To | What to Inspect When Exceeded |
|---|---|---|
| Container startup | Docker/image/service start/wait strategy | Container exits/logs, wait condition, runner resources. |
| Application bootstrap | Spring context, migrations, listener readiness | Bean, SQL, config, or broker connection root cause. |
| HTTP client connect/read | Sockets and responses | App server readiness, handler latency, network. |
| Async polling | Consumers/events/projections | Broker records, group assignment, consumer errors, DB commits. |
| Whole test | Suite/CI duration cap | Timeline showing which step hung; do not just raise total timeout. |

An overly short global deadline can cut off initialization mid-flight and surface as a misleading error in a later stage. Measure normal durations and set sensible budgets with per-stage logging.

## 11. Fixtures, Transactions, and Data Isolation: Bugs Often Mistaken for Infrastructure

### 11.1. Leaked Fixtures Create "Random Failures"

Two tests inserting `requestId="ORDER-1"` can hit unique constraint failures even when PostgreSQL and the app are flawless. This is a fixture/isolation design bug.

Fixes:

- Use unique IDs/keys per test run attached to requests or events.
- Ensure tests do not depend on execution order.
- Use dedicated schemas/databases when parallel execution risks contention.
- Clean up state on failure, not just on the happy path.
- Ensure listeners or async work stop/complete before cleanup runs.

### 11.2. Transaction Boundaries Breaking Teardown

With Spring TestContext, `@Transactional` rolls back changes from synchronous service calls made on the same thread within that transaction. Yet HTTP tests via `RANDOM_PORT` use separate server threads with independent committed transactions. Kafka consumers also run on separate threads with their own transactions.

Hence, if an HTTP test creates a row and the next test hits a duplicate key, do not blame "PostgreSQL keeping weird state." Check cleanup, fixture IDs, commit/rollback boundaries, and DB scope.

### 11.3. Wrong Database Read Path

If the server writes to PostgreSQL container A while the assertion probe reads container B, tests may observe empty rows despite valid product logic. Verify JDBC URLs of both application datasource and test `JdbcTemplate`, schemas/tenants, and transaction isolation. Never print raw credentials in logs; log redacted host/port/database/schema only.

### 11.4. Context Cache and Container Lifecycles

Spring TestContext can cache `ApplicationContext` across test classes; Testcontainers static `@Container` manages containers per class. If class A stops PostgreSQL yet the context is cached and reused in class B, the datasource can point to a dead port. This is a **test harness lifecycle coordination bug**, often appearing only when running the full suite.

Remediation options include aligning container/context lifetimes, minimizing context sharing across differing configurations, or provisioning suite-wide containers. Never modify SQL queries to work around connecting to a stopped container.

## 12. Practice Exercise: Investigating Five CI Incidents

Suppose suite `OrderIntegrationIT` uses Spring Boot, PostgreSQL Testcontainers, and Kafka Testcontainers to verify the order creation API, outbox, and consumer projection. Provide a preliminary classification and list the evidence to collect.

### Incident A — Docker Not Found

```text
Could not find a valid Docker environment
org.testcontainers.dockerclient.DockerClientProviderStrategy
```

**Assessment:** very likely a runner/provisioning failure; the scenario never ran. Check Docker endpoint/daemon/permissions and CI configuration. Never use this failure as evidence that the order service is broken.

### Incident B — PostgreSQL Healthy Yet Migrations Fail

```text
Flyway migration V14 failed
ERROR: relation "order_items" does not exist
```

**Assessment:** insufficient grounds to call this infrastructure. PostgreSQL is ready; inspect migration V14, ordering, and target schema. If a product migration change missed a table, that is a product integration/schema bug. If test config targeted the wrong schema or skipped a fixture migration, it is setup. Collect SQL logs and schema versions.

### Incident C — HTTP 201, DB Has Row, Consumer Creates No Projection

```text
POST /api/orders -> 201
SELECT COUNT(*) FROM orders ... -> 1
Awaitility ConditionTimeoutException after 20s
```

**Assessment:** timeout signals a missing outcome, not yet its cause. Inspect outbox, Kafka broker/topic, producer records, consumer group, deserialization/handler logs, and transactions. If the record reached the broker and the consumer threw a mapping exception, it is a product integration failure. If the broker was unready or the test disabled the consumer, it may be setup.

### Incident D — Passes Alone, Fails Parallel on Unique Key

```text
ERROR: duplicate key value violates unique constraint "orders_request_id_key"
Key (request_id)=(ORDER-1) already exists
```

**Assessment:** inspect fixtures sharing hardcoded keys, cleanup, and DB scope. Usually a test isolation defect—though if the product contract requires idempotency for duplicate request IDs, add a dedicated test clarifying expected behavior.

### Incident E — Inventory Stub Receives Request with Wrong Path

```text
Expected POST /inventory/reserve
Actual POST /inventory/reservations
HTTP 404 returned by WireMock
```

**Assessment:** if the stub matches the agreed contract, the product HTTP client called the wrong path. If the stub is outdated and the provider contract validly changed, the test/contract must be updated. Gather specification/schema versions and base URL config before concluding.

### Sample Incident Report Form

```text
CASE: OrderIntegrationIT.validOrderReachesProjection
PHASE: Scenario execution / async assertion
OBSERVED: HTTP 201; orders row persisted;
          projection missing after 20 seconds
DEPENDENCY STATUS: PostgreSQL ready; Kafka container running
EVIDENCE: requestId, orderId, outbox row, topic, partition/offset,
          consumer group, handler exception, JUnit stack trace
PRELIMINARY_CLASS: UNDETERMINED
NEXT CHECK: Did Kafka receive the OrderCreated event?
OWNER: Assigned after tracing producer and consumer logs
OUTCOME: Test failed; product behavior not yet verified
```

The strength of this reporting format is that it is **evidence-based and specifies the next check**. It never turns a timeout into a premature certainty.

## 13. Diagnostic Checklist When Integration Tests Turn Red

Before deciding the root cause, verify:

- [ ] Identified the earliest failure in the timeline, not just the last exception?
- [ ] Docker/runner has sufficient permissions and resources to provision dependencies?
- [ ] Correct image/tag; image pull and container creation succeeded?
- [ ] Container `running` vs. service readiness clearly distinguished?
- [ ] Did Spring `ApplicationContext` initialize; is root cause bean, config, datasource, or migration?
- [ ] Do both app and test probes target the right dependency endpoints/schemas/credentials?
- [ ] Do fixtures hold valid data, unique IDs, and zero reliance on prior tests?
- [ ] Did the scenario actually traverse the intended HTTP/service/database/broker boundaries?
- [ ] Do assertions verify the real contract without inferring real dependency outcomes from mocks?
- [ ] On async timeout, inspected records/topics/groups, consumer logs, and transactions?
- [ ] Are timeouts, wait strategies, context caching, and container lifecycles sensible?
- [ ] Does cleanup run after failures, and is stale data left from prior tests?
- [ ] Does the report preserve root cause, startup logs, SQLState, HTTP traces, and needed correlation IDs?
- [ ] Is the classification label backed by verified cause, accepting `UNDETERMINED` when data is lacking?
- [ ] Is a passing retry recorded as flakiness telemetry rather than erasing the prior failure?
- [ ] Explicitly stated whether the product **could not be executed** or **executed and produced the wrong outcome**?

## 14. Self-Check Questions

**1. If Testcontainers fails to pull the PostgreSQL image, can we say the service writes data wrongly?** No. No database was ready to execute the write path; this signals a provisioning failure requiring image/registry/runner logs.

**2. Is "Failed to load ApplicationContext" always an infrastructure error?** No. It can stem from environment properties, product bean wiring bugs, bad migrations, test profiles, or unready dependencies. Always read the root cause.

**3. If the container is healthy yet the Kafka consumer fails to deserialize a valid event, which category is it?** Typically a product integration bug in the message contract/consumer; verify schema versions and actual input records.

**4. If a test passes alone yet fails in the suite due to a fixed request ID, where should we fix it?** Fix test fixtures/isolation/cleanup; do not raise timeouts or blame PostgreSQL.

**5. Why is Awaitility's `ConditionTimeoutException` insufficient to claim the broker is broken?** Timeout only indicates the end condition was not reached; causes can lie in producer, consumer, transaction, test observer, readiness, or business logic.

**6. Does retrying the whole test until green fix the cause?** No. Retries mask race conditions or leaks; only retry under explicit policy with clear evidence, always preserving the first failure.

**7. If a migration fails due to SQL incompatible with PostgreSQL running the exact target engine/version, is this a provisioning error?** Usually not. The dependency is ready; inspect product migrations or how fixtures configure schemas to classify accurately.

**8. Why separate cleanup errors from the original error?** Because teardown can fail after an earlier assertion or exception; without preserving ordering and the initial failure, investigations go astray.

**Conclusion:** What decides between infrastructure and product integration failures is **evidence of which boundaries were ready and which behaviors actually executed**. Inspect sequentially across Docker/Testcontainers, readiness, Spring TestContext, migrations/fixtures, HTTP–service–database–messaging, and assertions; then identify the real root cause and the limits of the conclusion. A high-quality integration suite not only catches bugs, it also tells the team whether to fix infrastructure, product code, or test architecture itself, keeping CI signals trustworthy.
