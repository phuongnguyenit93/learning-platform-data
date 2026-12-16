# Decoupling Endpoints, Credentials, and Namespaces from Test Code

> **Chapter:** Environment and Dependencies  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions among APIs, services, databases, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build repeatable integration tests in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish **endpoints**, **credentials**, and **namespaces**; identify who owns, provisions, and manages the lifecycle of each configuration type.
2. Keep URLs, ports, connection strings, and authentication details of external dependencies **out of hardcoded values in test code**.
3. Configure Spring Boot/Spring TestContext to receive Testcontainers, HTTP stub, or sandbox addresses at runtime.
4. Design dedicated namespaces for databases, Kafka, Redis, object storage, and fixtures to reduce data collisions during retries or parallel runs.
5. Establish rules for protecting secrets, controlling endpoints, and cleaning up resources so tests run reliably on developer machines as well as in CI.
6. Diagnose misconfiguration failures without confusing them with business logic, transaction, or messaging bugs.

## 1. Why Decouple Configuration from Test Code?

An integration test does more than call a Java method. It initializes a Spring context, opens JDBC connections, communicates over HTTP, produces or reads Kafka messages, and may connect to external services. If addresses, credentials, and resource names are hardcoded in test code, tests become machine-dependent and can interfere with another test's state.

An unsafe and hard-to-reproduce example:

```java
// Anti-pattern illustration: do not follow.
String jdbcUrl = "jdbc:postgresql://localhost:5432/orders";
String password = "company-db-password";
String paymentUrl = "https://api.payment.example/charges";
String topic = "orders-production";

// One day the test runs on CI where localhost has no PostgreSQL;
// or configuration is copied and requests accidentally hit a real service.
```

The values above mix up three distinct concerns:

- **Endpoint** is *where to connect*: host, port, URL, database, broker bootstrap server, base path, or protocol.
- **Credential** is *who is authorized to connect*: API token, password, client certificate, OAuth credential, or IAM role.
- **Namespace** is *which resources belong to this run*: schema, database, topic, consumer group, cache key prefix, bucket path, queue name, tenant/test-run ID.

These three configuration types have different lifecycles. A container address can change every run; a sandbox credential is typically provisioned and rotated separately; a namespace must be unique enough so two tests do not read or delete each other's data.

**Core principle:** Test code describes the **behavior to verify**. The execution environment is responsible for supplying the **connection target, access permissions, and resource scope**. Spring TestContext or a centralized configuration layer connects those two parts together.

## 2. Classify Configuration Before Designing Tests

| Type | Example | Appropriate Source | Allowed Hardcoded in Code? |
| --- | --- | --- | --- |
| Database endpoint | JDBC URL, username, port | `@ServiceConnection`/`@DynamicPropertySource` from Testcontainers or env config | Never hardcode port/container host |
| External HTTP endpoint | `payment.base-url`, stub URL, sandbox base URL | HTTP stub started on random port; env var for sandbox | Never embed in business tests |
| Messaging endpoint | Kafka `bootstrap.servers`, schema registry URL | KafkaContainer/RedpandaContainer or test system config | Never default to `localhost:9092` |
| Real credential | Password, API key, access token, TLS private key | Secret manager, CI secret, env var, or workload identity | **Never** commit in code, YAML, logs, or assertion messages |
| Local dummy credential | `local-stub-token`, fake test username | Test fixture or dynamic property of HTTP stub | Harmless dummy string allowed with explicit scope |
| Namespace | `it-<run-id>`, Kafka group, Redis key prefix, schema | Test/CI resource allocator | Naming rules may live in code; **shared fixed values** are unsuitable |
| Test behavior | Timeout, retry budget, enable/disable background worker | Test profile, test property, or fixture | Configurable in code/profiles if non-sensitive |

Decoupling configuration **does not mean moving hardcoded strings from Java into a YAML file and calling it done**. If committed YAML still contains real tokens, production URLs, or shared topics, the risk remains. You must define the **provisioning source** and **lifecycle** for every value.

## 3. An Operable Configuration Model

Organize into three layers of responsibility:

1. **Application configuration contract:** The application only knows property names such as `app.payment.base-url`, `app.payment.api-token`, `spring.datasource.url`, `spring.kafka.bootstrap-servers`, and `app.integration.namespace`. They are injected into beans; business logic does not read arbitrary environment variables on its own.
2. **Test environment:** Spring profiles and JUnit extensions decide which dependencies run, which addresses are provisioned, which workers are enabled, and which timeouts apply.
3. **Runtime allocator:** Testcontainers supplies JDBC host/port, HTTP stubs supply dynamic port addresses, CI supplies sandbox secrets/namespaces, and test fixtures supply unique business keys and correlation IDs.

```mermaid
flowchart LR
    Code["Application / test code<br/>contains no fixed addresses"] --> Names["Property names<br/>app.payment.base-url<br/>spring.datasource.*<br/>app.integration.namespace"]
    TC["Testcontainers<br/>host, mapped port, JDBC"] --> Registry["Spring TestContext<br/>runtime configuration"]
    Stub["HTTP stub<br/>dynamic port"] --> Registry
    Env["CI / secret manager<br/>sandbox URL + secret"] --> Registry
    Run["Test runner<br/>run ID + resource prefix"] --> Registry
    Registry --> Names
    Names --> Dep["Selected dependencies<br/>PostgreSQL / Kafka / HTTP"]
```

### Static Configuration vs. Runtime Values

Suitable for the `integration` profile: timeouts, retry budgets, log levels, scheduled job toggles, and serializers used in tests. Supplied at runtime: container ports, stub URLs, sandbox secrets, and per-run namespaces.

**Illustrative configuration** example in `src/test/resources/application-integration.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: integration

app:
  payment:
    connect-timeout: 1s
    response-timeout: 3s
  background-jobs:
    enabled: false
```

Do not add passwords, tokens, production hosts, or random ports to this file. Keys like `app.*` are examples of application-defined properties; to take effect, application code must actually read and apply them.

In Spring, `@DynamicPropertySource` provides dynamic values with higher precedence than many regular application configs. With Spring Boot supporting `@ServiceConnection`, a properly declared container can automatically supply database connection details to the application. If using both mechanisms for the same connection property, verify which source wins and avoid confusing overlaps.

## 4. Designing Endpoints by Test Boundary

### 4.1. Database: Never Guess Host and Port

Testcontainers usually maps a container's internal port to a free port on the host machine. For example, the container uses PostgreSQL port `5432` internally, while the external endpoint might be `localhost:49173` or another value. Hardcoding `localhost:5432` in tests breaks parallel execution and CI runs.

In Spring Boot **3.1+**:

```java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

Spring Boot automatically supplies connection details to corresponding components when an appropriate Testcontainers integration module is present. In projects not using `@ServiceConnection`, register them explicitly via `@DynamicPropertySource`:

```java
@Container
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

@DynamicPropertySource
static void configureDatabase(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

These two snippets are **alternatives** for the same test; there is no need to place both in one class. Container-generated passwords for test databases may be passed at runtime; that is no excuse to log them or commit them to the repository.

### 4.2. HTTP Stub: Keep the Real Client, Supply Base URL at Runtime

A test calling a payment service can start WireMock on a random port, then use `paymentStub.baseUrl()` to configure the real HTTP client. The test can drive 200, 429, 500, network errors, and timeouts without generating real payment transactions.

For applications using `RestClient`, `WebClient`, or OpenFeign, ensure the client reads `base-url` from injected configuration. If production code constructs `new URL("https://...")` inline inside methods, tests can hardly swap endpoints and the risk of hitting external systems rises sharply.

**Directly mocking `PaymentClient` and using an HTTP stub provide different evidence.** A mock only verifies an internal method call; an HTTP stub also verifies routing, headers, JSON serialization, and real responses over HTTP.

### 4.3. Messaging: Endpoint and Resource Names Are Two Separate Problems

With Kafka, you must manage both:

- **Bootstrap server** — which broker to reach? Typically obtained from Kafka Testcontainers.
- **Topic name and consumer group** — which resources to read/write? Requires a per-run or per-test naming convention.

Illustrative example with Kafka Testcontainers in a messaging-focused test class:

```java
@Container
static KafkaContainer kafka =
        new KafkaContainer(
                DockerImageName.parse("confluentinc/cp-kafka:7.7.1"));

static final String runNamespace =
        "it-" + UUID.randomUUID().toString().substring(0, 12);

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    registry.add("app.events.order-topic",
            () -> runNamespace + ".orders.created");
    registry.add("app.events.consumer-group",
            () -> runNamespace + ".orders.projection");
}
```

**Assumptions:** The class imports `KafkaContainer`, `DockerImageName`, `UUID`, uses `@Testcontainers`, and runs a Testcontainers version compatible with the image/module. Kafka topics must be **created before producers/consumers use them** via an appropriate application/test provisioning mechanism; merely registering a topic name does not auto-create topics in every configuration. With newer Kafka modules, image/container class choices may differ; apply the API matching your project's actual library version.

If a consumer group stays fixed across runs, consumers in a subsequent test can inherit offsets from the previous test. A dedicated group isolates offsets; a shared topic still requires event identifiers or dedicated topics to avoid reading the wrong data.

## 5. Provisioning Credentials at the Right Scope and Environment

**Credentials are sensitive data carrying privileges**, not ordinary business fixtures. Even sandbox tests can create transactions, persist data, hit rate limits, or send emails to test mailboxes.

### 5.1. Usage Rules

- **Local tests with stubs:** use dummy tokens like `local-stub-token` if auth headers must be checked; real provider tokens are unnecessary.
- **Sandbox tests:** obtain credentials via environment variables provided by a CI secret manager/workload identity; isolate accounts, scopes, and quotas from production.
- **Database container tests:** let Testcontainers supply connection details or use an isolated account with only necessary privileges.
- **Real security/authentication tests:** use controlled test issuers, keys/certificates, or identities; never disable authentication and claim security integration was verified.

### 5.2. Dedicated Profile for Sandbox

Example `src/test/resources/application-sandbox.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: sandbox

app:
  payment:
    base-url: ${PAYMENT_SANDBOX_BASE_URL}
    api-token: ${PAYMENT_SANDBOX_API_TOKEN}
    connect-timeout: 3s
    response-timeout: 10s
  integration:
    namespace: ${IT_NAMESPACE}
```

Here `PAYMENT_SANDBOX_BASE_URL`, `PAYMENT_SANDBOX_API_TOKEN`, and `IT_NAMESPACE` are **environment variable names**, not values. Omitting defaults for URLs/credentials prevents sandbox tests from **silently starting up against a different endpoint**. In real execution, add checks that the URL belongs to a sandbox allowlist and the account has least privilege.

Never do the following: put tokens into `application-sandbox.yml` in Git; put tokens into test names; print the entire `Environment`/HTTP Authorization header; emit tokens into test reports; reuse production credentials for "convenient verification."

### 5.3. Data Written to Logs

When tests fail, useful items to log are environment type, profile name, **redacted** host, namespace, correlation ID, HTTP status code, retry attempt, and dependency name. Do not log full request bodies containing personal information or headers/tokens.

A sensible diagnostic message:

```text
IT checkout failed:
  profile=integration
  dependency=payment-stub
  target=127.0.0.1:<dynamic-port>
  namespace=it-3f2a9d
  requestId=it-3f2a9d-42
  observedStatus=503
  expectedStatus=201
```

Never write secrets to logs even if logs stay inside CI: artifacts can be retained long-term, downloaded, or shared beyond the people authorized to hold the credentials.

## 6. Namespaces: Isolate *Resources*, Not Just Test Names

A namespace is a set of naming rules identifying which resources belong to a test or run. Depending on the dependency, a namespace can be an actual database/schema, topic name, consumer group, bucket prefix, cache key prefix, tenant ID, or correlation ID.

### 6.1. Choosing the Right Isolation Level

| Resource | Viable Isolation Levels | What to Verify |
| --- | --- | --- |
| PostgreSQL | Dedicated container/database, dedicated schema, or rows with unique keys | Migrations target right schema, search path, cleanup, foreign keys, transactions |
| Kafka | Dedicated topic + consumer group, or shared topic with unique correlation IDs | Offsets not unintentionally shared; topic provisioning/cleanup, broker retention |
| Redis | Dedicated DB index when appropriate, or dedicated key prefix | Prefix applied to **every** key; TTL/cleanup; never run `FLUSHALL` on shared Redis |
| Object storage | Test-dedicated bucket or prefix containing run ID | Delete only objects under prefix; watch lifecycle and eventual consistency |
| Cloud queue/topic | Dedicated test resources if allowed, with resource creation limits | Ownership-based cleanup, quotas, IAM, region |
| HTTP stub | Dedicated server/port or per-class state | Reset stubs/request journal; prevent requests from other tests leaking in |
| Tenant/domain entity | Dedicated tenant ID or business key | Tenant ID only isolates if the app enforces tenant filtering properly |

**Different prefixes alone do not guarantee isolation.** For instance, Redis keys can still collide if one code path forgets to apply the prefix; a separate Kafka group ID does not stop a consumer from reading records off a shared topic; a tenant ID does not replace database permissions. For high-risk tests, isolate using real resources or verify every data access path thoroughly.

### 6.2. Structure of a Namespace

A common convention:

```text
namespace = "it-" + <runId> + "-" + <workerId>

Example:
  it-1842-w03
  orders topic: it-1842-w03.orders.created
  consumer group: it-1842-w03.orders.projection
  redis key: it-1842-w03:order:123
  s3 prefix: it-1842-w03/orders/
```

Names should obey dependency character/length limits, resist collisions across runners, and be recognizable enough for cleanup. If multiple methods in one class must run in parallel, add a method-specific test ID or correlation ID.

**Per-class and per-test namespaces are not fully interchangeable:** if the Spring context consumes `app.integration.namespace`, the configured value is typically locked when the context initializes. Mutating a `static` field between test methods does not automatically recreate contexts, producers, connection pools, or configured beans. A stable namespace per context combined with distinct business IDs/fixtures per method is usually easier to manage.

### 6.3. Ownership and Cleanup

To clean up accurately, you must know which run **owns** each resource:

```text
Allocate  -> provision namespace/resources
Prepare   -> insert fixtures; create topic/queue if needed
Exercise  -> call API / send event
Assert    -> read only resources and IDs in scope
Cleanup   -> delete resources owned by this namespace
Expire    -> TTL/lifecycle policy sweeps leftovers if job is killed
```

Never run `TRUNCATE`, `DROP SCHEMA CASCADE`, `FLUSHALL`, or wipe an entire bucket on a **shared** environment unless that resource is completely dedicated and deletion is verified safe. When tests run in parallel, clean up by correlation/business key or exclusively owned resources.

## 7. Spring Boot Integration Example: Real PostgreSQL + Dynamic-Port HTTP Stub

**Example assumptions:**

- The application exposes `POST /checkout`, calls a payment HTTP client at `POST /charges`, and saves `payment_status` into the `orders` table.
- The application's HTTP client reads `app.payment.base-url` and `app.payment.api-token` from Spring configuration (e.g., `@ConfigurationProperties`).
- Requests carry `requestId` used as an idempotency key; the test queries the record by `request_id`.
- The external service is replaced by WireMock; PostgreSQL uses a real engine via Testcontainers; schema is created by the application's migrations.

This is a **structural template**; endpoints, DTOs, schemas, and property names must match the real project. The example uses Spring Boot 3.1+, JUnit Jupiter, AssertJ, PostgreSQL Testcontainers, and a compatible WireMock version.

```java
import java.util.Map;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class CheckoutConfigurationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static final WireMockServer paymentStub =
            new WireMockServer(options().dynamicPort());

    static final String namespace =
            "it-" + UUID.randomUUID().toString().substring(0, 12);

    static {
        paymentStub.start(); // Ready before Spring reads dynamic properties.
    }

    @DynamicPropertySource
    static void runtimeProperties(DynamicPropertyRegistry registry) {
        registry.add("app.payment.base-url", paymentStub::baseUrl);
        registry.add("app.payment.api-token",
                () -> "local-stub-token"); // Dummy fixture only.
        registry.add("app.integration.namespace", () -> namespace);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetStub() {
        paymentStub.resetAll();
    }

    @AfterAll
    static void stopStub() {
        paymentStub.stop();
    }

    @Test
    void checkoutUsesRuntimeEndpointAndIsolatedRequestKey() {
        String requestId = namespace + "-" + UUID.randomUUID();

        paymentStub.stubFor(post(urlEqualTo("/charges"))
                .withHeader("Authorization",
                        equalTo("Bearer local-stub-token"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId)))
                .willReturn(okJson("""
                        {"authorizationId":"test-auth-1",
                         "status":"AUTHORIZED"}
                        """)));

        var response = http.postForEntity(
                "/checkout",
                Map.of("requestId", requestId, "sku", "BOOK-1",
                       "quantity", 1),
                Map.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        paymentStub.verify(1, postRequestedFor(urlEqualTo("/charges"))
                .withHeader("Authorization",
                        equalTo("Bearer local-stub-token"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId))));

        String dbStatus = jdbc.queryForObject("""
                select payment_status from orders
                where request_id = ?
                """, String.class, requestId);
        assertThat(dbStatus).isEqualTo("AUTHORIZED");
    }
}
```

### Key Technical Takeaways

1. **No hardcoded ports:** `@ServiceConnection` supplies PostgreSQL connection details; `WireMockServer(options().dynamicPort())` supplies the stub's actual HTTP endpoint.
2. **Real secrets never appear:** The header in the example uses `local-stub-token` strictly for the HTTP stub. When targeting a sandbox, the property is supplied via environment variables/secret manager and kept out of source.
3. **Namespace tied to context:** `namespace` is generated once per test class; `requestId` adds a per-method identifier. This supports fixture isolation, yet **does not replace DB cleanup**.
4. **Outcomes observed at boundaries:** verifies the HTTP request actually received by the stub, then reads real PostgreSQL state. Checking HTTP 201 alone is insufficient.
5. **Spring context caching:** the test starts/stops dependencies at the class lifecycle. `@DirtiesContext(AFTER_CLASS)` prevents caching a context bound to a stopped stub/container for another class to accidentally reuse, though it increases initialization cost. In large suites, shared containers/stubs can be designed with lifecycles aligned with context caching.
6. **Cleanup:** real applications should delete fixtures by `requestId` (and related tables), or use dedicated schemas/databases. Do not assume `@Transactional` on an HTTP test rolls back transactions committed by the server.

In a real project, declare the proper test dependencies: `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql`, a compatible WireMock library, and the JDBC driver. If using `@ConfigurationProperties`, ensure the config bean is registered via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`.

### Swapping the Far End of the Boundary While Keeping the Scenario Intact

In a provider compatibility scenario, `app.payment.base-url` and `app.payment.api-token` remain the same. Swap the config source from WireMock to the sandbox environment with valid test secrets/URLs, and **do not** simultaneously activate `@DynamicPropertySource` overrides pointing to the stub. Select the target environment via profile or a separate test class.

**Never fall back to production** if sandbox variables are empty. For critical endpoints, fail fast when missing or when the host is outside the environment's allowlist. Ensure external calls only reach the test-allocated target.

## 8. CI Scenarios and Reproducibility Requirements

An integration test pipeline usually has two groups:

| Group | Endpoint | Credential | Namespace | Suggested Cadence |
| --- | --- | --- | --- | --- |
| **Local/PR integration** | Testcontainers, HTTP stub running with job | Dummy or container-issued credentials | Per job/class/worker and fixture | Every PR/commit |
| **Contract/sandbox** | Provider sandbox base URL supplied via CI config | Dedicated secret, least privilege, expiry/rotation | Per run and partitioned test account | Scheduled, pre-release, or conditional gate |

To run reliably in CI:

- **Automatic dependency startup:** containers created at runtime, dynamic ports, readiness/health checks instead of fixed sleeps.
- **Bounded execution time:** timeouts on network requests, async polling with deadlines and clear exit conditions; avoid fixed `Thread.sleep(...)`.
- **No configuration leaks:** do not print credentials at application startup or on test failure; mask Authorization headers and connection secrets.
- **Resource isolation:** runner namespaces do not collide; never reset another job's database/topic/queue.
- **Reproducible configuration:** pin critical images/versions, migrations, and serializers; record dependency versions when investigating failures.
- **Cleanup on failure:** attempt cleanup in `finally`/`@AfterEach`/`@AfterAll`, paired with TTL/lifecycle policies for abruptly canceled jobs.
- **No secrets in build caches/artifacts:** logs, reports, test snapshots, and dumps must omit or redact sensitive data.

### Local vs. CI Test Comparison Table

| Item | Developer Machine | CI Runner |
| --- | --- | --- |
| PostgreSQL | Test-launched container; dynamic port | Same image/container, dynamic port |
| Payment HTTP | Local WireMock; URL generated at startup | In-job WireMock; URL generated at startup |
| Dummy identity | `local-stub-token` | Same harmless fixture value |
| Namespace | Class UUID + per-test key | Run ID/worker ID + per-test key |
| Sandbox secret | Not needed for local tests | Supplied only to authorized sandbox jobs |
| PASS result | HTTP + DB + stub assertions | Same assertions, independent of fixed ports |

If a test has to know beforehand that "machine A uses port 5432" or "CI uses a fixed DB address," configuration is not properly decoupled. Differences between local and CI should live in **runtime provisioning sources and access permissions**, while test behavior stays identical.

## 9. Verifying Configuration and Detecting Environment Drift

To know which dependencies a test is actually exercising, run checks before sending requests:

1. **Do required values exist?** Endpoints must be valid URIs; sandbox credentials must be present; namespaces must be non-empty.
2. **Is the target the right environment type?** Sandbox tests may only connect to permitted sandbox domains; local tests only use provisioned stub/container addresses.
3. **Are resources ready?** Migrations complete, required tables exist in DB, topics are created, stubs are running and serving expected mappings.
4. **Is the namespace applied consistently?** Producers/consumers use the same topic; cache prefixes appear on every key; cleanup uses the exact provisioned namespace.
5. **What appears on failure?** Dependency name, connection/permission/timeout failure type, and correlation ID, without tokens or passwords.

For fail-fast configuration, use `@ConfigurationProperties` binding with Bean Validation (e.g., `@NotBlank` for sandbox credentials, `@NotNull` for URIs), combined with environment-specific host allowlist checks. Checking URI syntax alone cannot stop a valid production URL from being used by mistake.

### Classifying Failures by Origin

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `Connection refused` to `localhost:5432` | Test hardcoded port or container not ready | Inspect JDBC URL source and container readiness |
| `401 Unauthorized` calling sandbox | Wrong/missing token, scope, or credential from another environment | Check secret binding, account, scope; never log tokens |
| Test sends request but stub sees nothing | App still points to old URL, profile overridden, or client initialized early | Check property binding and stub/context startup order |
| Kafka consumer receives no events | Wrong topic, group ID, endpoint, uncreated topic, or unsubscribed | Verify runtime namespace/topic/group/offset config |
| Passes alone but fails in parallel | Duplicate namespace or cleanup deletes another test's data | Check ownership, transactions, keys, and cleanup rules |
| Async test fails intermittently | Polling too short, resource contention, cross-test data bleed | Check deadlines, correlation IDs, logs, and resource isolation |
| Spring context uses stopped stub's URL | Cached context outlives per-class stub/container | Align lifecycles; use `@DirtiesContext` when needed or controlled shared resources |
| Sandbox fails on external PR branch | CI withholds secrets from untrusted workflows | Separate sandbox jobs and define explicit trigger conditions |

These failures are **signals to investigate**, not excuses to blindly raise timeouts or ignore tests. When diagnosing, distinguish configuration bugs from business bugs or consistency assertion violations.

## 10. Common Anti-Patterns

### 10.1. Having Tests Mutate `application.yml` at Runtime

Modifying repository configuration files with runtime ports/accounts causes conflicts and dirty working trees on developer machines. Use `@DynamicPropertySource`, `@ServiceConnection`, or environment configuration instead; never turn the source tree into a test-state store.

### 10.2. Writing All Configuration Inside Business Logic

Code such as `if (testMode) paymentUrl = "http://localhost:8089"` couples the application to tests and risks wrong conditionals in production. Inject endpoints as configuration; profiles decide values while business logic performs behavior.

### 10.3. Using the Same Topic/Redis Key Across All Pipelines

Concurrent jobs can consume each other's events or delete each other's data. Per-run namespaces and separate group IDs provide partitioning, while still requiring checks on topic provisioning and event correlation.

### 10.4. Mixing Dummy Tokens and Real Credentials

A unit/integration test running against a stub can accept a dummy credential to assert headers. Sandboxes require provider-issued credentials. Never infer from a stub accepting `Bearer local-stub-token` that real OAuth, TLS, signatures, or scopes work.

### 10.5. Believing Namespaces Replace Authorization

A team-named prefix is not an access control mechanism. A service with permission to drop an entire database/bucket can still cause out-of-scope damage if cleanup code is buggy. For shared resources, apply least privilege and restrict cleanup APIs.

### 10.6. Adding `@Transactional` and Assuming Every Resource Rolls Back

With `@SpringBootTest(RANDOM_PORT)`, HTTP requests execute on separate server threads/transactions from the test; brokers, HTTP providers, and Redis are also outside the JDBC transaction. When tests write over HTTP or messaging, clean up against the real resources, await background tasks when needed, and do not expect shared rollback.

### 10.7. Mutating Dynamic Properties Per Method Within One Context

Spring context caching can retain beans/clients already constructed with old values. When different endpoints or namespaces are needed, use separate per-class contexts, per-request config if supported by the architecture, or a separate test suite. Limit unnecessary context creation/destruction as it increases runtime.

## 11. Practice Exercise

**Scenario:** A Subscription app exposes `POST /subscriptions`. The service saves to PostgreSQL, emits `SubscriptionCreated` to Kafka, a consumer updates Redis, and an HTTP client calls an external email service. Tests run in parallel across two CI runners.

An initial proposal:

```text
PostgreSQL = localhost:5432
Kafka      = localhost:9092
topic      = subscriptions
group      = subscription-worker
Redis key  = subscription:<id>
Email URL  = https://api.email-provider.example/send
Token      = real-ci-token-committed-in-config
```

**Task:** replace with a safe runtime configuration and namespace strategy.

### Sample Solution

| Component | Configuration Provisioning | Isolation Approach | Evidence to Verify |
| --- | --- | --- | --- |
| PostgreSQL | Testcontainers + `@ServiceConnection` | Dedicated DB/schema per job or unique fixture keys | Subscription persisted/committed and migrations succeeded |
| Kafka | Kafka container + dynamic bootstrap servers | Topic and consumer group include run/worker ID; events carry correlation ID | Record reaches broker/consumer with right topic/key/payload |
| Redis | Redis container + runtime host/port | Key prefix by namespace; cleanup scoped to prefix | Consumer updates right key, plus TTL if in scope |
| Email HTTP client | HTTP stub with dynamic URL for PRs; sandbox URL from env for contract tests | Stub resets request journal; sandbox uses test account/mailbox | Accurate HTTP request; sandbox verifies contract when needed |
| Credentials | No real tokens for stubs; sandbox secrets supplied by CI | Least privilege, isolated from prod, redacted in logs | Only sandbox jobs use valid credentials and target endpoints |
| Test data | Generate distinct `subscriptionId`, `eventId`, namespace | Ownership-based cleanup; never wipe shared resources | Two runners never read/delete each other's data |

A per-run namespace might look like:

```text
CI_RUN_ID=1842, CI_WORKER_ID=03
IT_NAMESPACE=it-1842-w03

topic          = it-1842-w03.subscriptions
consumer group = it-1842-w03.subscription-projection
redis key      = it-1842-w03:subscription:sub-91
fixture key    = it-1842-w03-sub-91
```

**Self-assessment questions:**

1. Why can creating a separate topic while keeping a fixed consumer group still cause interference when tests share a topic? Because the group ID manages offsets/distribution within the same group; tests must scope both topics and groups appropriately.
2. Why is `local-stub-token` acceptable in local tests yet invalid for asserting real email provider integration? Because stubs only verify outgoing requests and app-side handling, not provider credentials or authorization.
3. Why is adding a Redis prefix insufficient if cleanup executes `FLUSHALL`? Because `FLUSHALL` affects the entire Redis server, deleting keys outside the namespace.
4. Why might changing an environment variable after Spring context startup fail to update a client's endpoint? Because beans may have already bound/frozen configuration; config must be supplied prior to initialization or via a fresh context.
5. If a test calls HTTP and then reads the database, why can it not rely solely on JUnit `@Transactional`? Because the HTTP server runs a different transaction; test-thread rollback does not span the whole flow.

## 12. Checklist Before Bringing Integration Tests to CI

- [ ] I have specified which endpoints come from Testcontainers, stubs, sandboxes, or CI; no runtime hosts/ports are hardcoded in tests.
- [ ] Business code reads endpoints and credentials from Spring configuration rather than building test-mode URLs internally.
- [ ] Real credentials come only from secret managers/CI identities/protected env vars with least privilege.
- [ ] Local tests run completely with dummy credentials when using only stubs.
- [ ] Sandbox tests fail fast if URLs/tokens are missing or endpoints fall outside permitted environments.
- [ ] Namespaces are provisioned uniquely per job/worker/context and applied consistently across resources.
- [ ] Topics/groups, Redis prefixes, databases/schemas, or fixture keys are isolated according to test risk.
- [ ] I know who owns every resource and cleanup affects only that owned data.
- [ ] Dynamic properties are registered before clients/beans initialize; stub/container lifecycles align with Spring context caching.
- [ ] No passwords, tokens, private keys, Authorization headers, or sensitive data are logged on test failure.
- [ ] Transactions/commits, async workers, and bounded polling are accounted for before cleanup runs.
- [ ] CI can run multiple jobs concurrently and repeat tests without relying on execution order or leftover data from prior runs.
- [ ] When tests fail, reports capture enough environment metadata and correlation IDs to pinpoint the broken boundary.

## Key Takeaways

Decoupling **endpoints**, **credentials**, and **namespaces** from test code is the foundation of a trustworthy integration test suite. Endpoints are supplied at runtime from Testcontainers, HTTP stubs, or sandboxes; real credentials are managed as privileged secrets; namespaces explicitly define which resources belong to each run and how to clean them up. Spring TestContext connects those values to the application via property binding, `@ServiceConnection`, and `@DynamicPropertySource`. When configuration and resource lifecycles are controlled, JUnit can test real collaboration across APIs, services, databases, and messaging repeatedly, in isolation, and with clear diagnostics in CI.
