# Choosing Real Dependencies, Mocked/Stubbed Services, or Sandbox Environments

> **Chapter:** Integration Strategy  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across API, service, database, messaging, and external services using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so tests run reliably in CI.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **real dependencies**, **mocks/stubs/fakes/emulators**, and **sandboxes** based on which boundary is actually verified.
2. Select an approach matching the target risk to detect: SQL/transactions, HTTP serialization, messaging, infrastructure config, or partner contracts.
3. Design an integration test suite with multiple verification tiers rather than forcing every scenario to hit every live service.
4. Use PostgreSQL Testcontainers and HTTP stubs in Spring Boot/JUnit to keep critical boundaries real while retaining control over data and failures.
5. Specify prerequisites that must be met before putting sandbox-backed tests into CI: accounts, rate limits, cost, test data, cleanup, repeatability, and failure evidence.

## 1. The Problem: “Call Real Dependencies” Is Not Enough to Decide

A `POST /orders` endpoint may flow through a controller, service, PostgreSQL, Kafka, and a payment provider. If every test always connects to all of those systems, the test suite quickly becomes slow, requires many access secrets, and fails due to network or third-party outages. Conversely, if repositories, HTTP clients, and message publishers are all mocked, tests can pass despite broken SQL, HTTP payloads diverging from contracts, or events failing to reach the broker.

**Dependency selection must start from the defects you need to catch.** For example:

- To catch wrong data types, SQL queries, or unique constraints, use **real PostgreSQL** (typically via Testcontainers).
- To verify the app builds proper HTTP headers/bodies and handles `429`, `500`, and timeouts, use a **real HTTP client calling an HTTP stub** whose return statuses you control.
- To catch discrepancies between app payloads and the live contract with a payment provider, you need **contract verification** or calls to a **provider-supplied sandbox**, depending on the contract and controllability.
- To prove events reach Kafka and consumers deserialize them, run a **real Kafka broker** in an isolated test environment.

Thus, there is no “more real is always better” rule for every dependency. What you optimize is **evidence confidence for the target behavior** within CI time, resource, and reproducibility constraints.

## 2. Understanding the Options Properly

### 2.1. Real Dependencies

A **real dependency** is an actual running implementation invoked by the SUT across a meaningful boundary in the scenario. It can be:

- A PostgreSQL instance started via Testcontainers: real SQL engine, transactions, and constraints.
- A real Kafka broker running in a container: real protocol, producer/consumer, serialization, and offsets.
- Real Redis running locally or in a container: real TTL, eviction, commands, and data types.
- An internal microservice running as a separate executable/container: real HTTP/gRPC server, authentication, controllers, and persistence adapters.

**Real does not mean identical to production.** A local container is still a real dependency for the protocol in use, yet may differ from production in version, replication, network policies, configuration, load volume, or cloud-managed features. The test only guarantees behaviors exercised and asserted under the test configuration.

### 2.2. Mock, Stub, Fake, and Emulator

These terms are sometimes used interchangeably, yet for an integration test strategy the distinctions are very useful:

| Type | How It Works | When to Use | What It Does Not Prove |
| --- | --- | --- | --- |
| **Mock** | A test double recording expectations/invocations, e.g., Mockito mock of `PaymentClient` | Checking orchestration logic in a service, unit tests, or isolating an out-of-scope branch | HTTP transport, serialization, TLS, URL, headers, provider behavior |
| **Stub** | Returns predetermined results; can be an **HTTP server stub** like WireMock or MockWebServer | Controlling external dependency responses/errors, testing a real HTTP client | Partner-side implementation |
| **Fake** | Simplified but working implementation, e.g., an in-memory repository | Testing business flows needing state without targeting a DB engine | SQL dialect, real constraints/transactions, operations of the replaced system |
| **Emulator** | Simulates a service/platform via API or protocol, e.g., a local emulator for cloud storage | Testing SDKs, request structures, and many local API branches | Full quotas, IAM, consistency, failures, and operational traits of real cloud |

A fake database is not equivalent to PostgreSQL; an in-memory message channel is not equivalent to a Kafka broker. Whenever **correctness depends on the replaced implementation itself**, using a test double misses the exact class of defects you need to catch.

An especially important distinction: **directly mocking an HTTP client bean** only proves code called the bean; an **HTTP stub server** lets the real HTTP client send requests over the network (usually `localhost`), passing through serializers, URLs, headers, and response handling. These are two different levels of verification.

### 2.3. Sandbox

A **sandbox** is an environment supplied by a vendor or owning system to exercise APIs/workflows without creating production transactions. Examples: a test payment environment, a test messaging account, or a staging environment of an internal service. A sandbox may run the provider’s real implementation, or it may simulate parts of production behavior.

Sandboxes are especially useful when proving:

- API requests are actually accepted by the provider (authentication, URL, headers, schema).
- Business/contract states that hand-written stubs tend to misassume.
- SDK/client compatibility with the partner’s API version and validation rules.
- Webhook/callback flows processed through a provider’s test environment.

**Limitations:** a sandbox does not automatically prove the product works in production. Sandboxes can differ from production in behavior, data, quotas, routing, timing, policies, and versions. Clearly state conclusions drawn from sandbox results.

### 2.4. Two Independent Decision Axes

Do not view “real / stub / sandbox” as three mutually exclusive tiers. There are **two questions**:

1. **Which implementation runs on the other side of the boundary?** Real, fake, emulator, or stub?
2. **Where does it run and who controls it?** In-JVM, local container, dedicated CI environment, staging, or third-party sandbox?

For example, PostgreSQL Testcontainers is a *real implementation in an isolated local environment*. A payment sandbox is a *remote environment managed by the provider*, possibly executing real logic. WireMock is a *local HTTP stub*, yet the application’s HTTP client still runs for real.

## 3. Selection Matrix by Defect to Detect

| What Needs to Be Proven | Preferred Choice | Why | Supplemental Test If Needed |
| --- | --- | --- | --- |
| JPA mapping, native SQL, migrations, constraints, locking | Real DB engine via Testcontainers | SQL dialect, transaction, and constraint differences appear on the real engine | Staging to check managed DB settings, replication, or permissions |
| HTTP client builds URL, JSON, headers and handles 4xx/5xx | Real HTTP client + HTTP stub | Observes real requests and returns controlled responses | Contract tests/sandbox to prevent stub drift from provider |
| Payment API accepts current payload/token | Provider sandbox; paired with contract verification for data shape | Auth and token-handling proof comes from the provider environment; contract tests catch schema drift | Controlled post-deployment operational checks |
| Kafka serialization, topic/key, producer and consumer | Real Kafka broker in container | Real protocol and serialization/broker behavior | Staging for ACLs, topology, specific broker configs |
| Service logic calls repository properly | Mock dependency in unit tests | No external systems needed to verify internal orchestration | Separate real-DB test to prove persistence |
| Redis TTL, key format, invalidation, Lua scripts | Real Redis | In-memory fake maps do not execute TTLs and Redis commands | Staging for cluster/failover and operational policies |
| S3 client uploads right metadata, key, stream | Emulator or sandbox depending on goal | Emulators fit many local API paths | Cloud sandbox to verify IAM, bucket policies, provider quirks |
| Microservice A calls B over real contract | Real B or independent contract tests | Catches serialization, authentication, and wire contract mismatches | Selective end-to-end against staging |
| Emails are formatted and dispatched properly | Request-capturing HTTP/SMTP stub | Avoids sending real emails, reproduces failures | Provider sandbox with test mailbox/address to verify integration |
| Refund/payment fails mid-way between two steps | Stub scripting failure scenarios for resilience; sandbox for compatibility | Need to deliberately inject timeout/500/duplicate to test compensation | Smoke tests per provider-supported flow |

**Do not cram every guarantee into one test.** For instance, to protect provider integration, you may need both client-with-stub tests (full error branches, fast and repeatable) **and** a few sandbox tests (live contract confirmation). Each protects against a different risk.

## 4. A Decision-Making Process

### Step 1: Define the SUT Objective and Boundaries

Write a verifiable statement:

> When a customer places an order, the service saves exactly one order in PostgreSQL and processes an `AUTHORIZED` response from the payment API; when payment times out, the service does not mark the order paid.

The entry point can be `POST /checkout`, and outputs are the HTTP status plus the post-commit database record. For this goal, **real PostgreSQL** and a **payment HTTP stub** form a sound choice.

If the goal changes to “the real provider accepts our idempotency key and creates a test transaction,” you need another test using a sandbox or live contract—you cannot deduce that from an HTTP stub.

### Step 2: Map Dependencies and Label Each Edge

```mermaid
flowchart LR
    T["JUnit HTTP test"] -->|"Real HTTP"| API["Checkout API"]
    subgraph SUT["Spring Boot Application"]
        API --> Service["CheckoutService"]
        Service --> Repo["OrderRepository"]
        Service --> Client["PaymentHttpClient"]
        Service --> Pub["Event publisher"]
    end
    Repo -->|"Real SQL/JDBC"| PG[("PostgreSQL<br/>Testcontainers")]
    Client -->|"Real HTTP"| Stub["Payment HTTP stub<br/>WireMock"]
    Pub -.->|"separate Kafka test scenario"| Kafka["Real Kafka<br/>Testcontainers"]
    Client -.->|"separate contract check"| Sandbox["Provider payment<br/>sandbox"]
```

Note: Kafka and the sandbox in the diagram represent **separate testing tracks**, not mandatory inclusions in the API → PostgreSQL → payment stub test under discussion. For every scenario, specify which edges are real, simulated, and out of scope.

### Step 3: Identify Defects Only Real Dependencies Expose

Ask yourself:

- Does the defect involve the **engine/protocol** (SQL types, transaction isolation, Kafka record format, Redis expiry)?
- Does the defect involve **deployment configuration** (IAM, ACLs, TLS, secrets, networking, topology)?
- Does the defect involve the **provider’s contract** (required fields, business states, API version)?
- Do we need to simulate **rare failures** and verify error handling (timeouts, `429`, `503`, malformed responses)?

If risk lies in the engine/protocol, use a real or sufficiently equivalent dependency. If risk lies in application-side error handling, a test double at the **protocol boundary** usually gives better scenario control. If risk lies in the provider’s live contract, include sandbox/contract verification in the strategy.

### Step 4: Evaluate Control and Cost

Consider startup time, transaction fees, retry counts, network conditions, rate limits, leftover data, secret requirements, parallelizability, and diagnosability. A dependency can be very real yet unsuitable to run on every pull request.

### Step 5: Record Boundaries and Acceptance Evidence

Example short selection record:

```text
Scenario: Checkout returns AUTHORIZED and persists payment status.
SUT: REST API, Spring service, repository, PaymentHttpClient.
REAL: HTTP server, PostgreSQL 16, JDBC/JPA, HTTP client.
SIMULATED: Payment provider at HTTP boundary via WireMock.
OUT OF SCOPE: Live payment provider API, Kafka publication.
PASS: HTTP 201; DB stores matching status after commit;
      WireMock receives exactly one POST with idempotency key/payload.
SEPARATE: Contract/sandbox tests verifying provider compatibility.
ISOLATION: unique request ID per test; stub reset; DB cleanup or dedicated schema.
```

## 5. Hands-On: Real PostgreSQL + Payment HTTP Stub in Spring Boot

Suppose the system exposes `POST /checkout` accepting `requestId`, `sku`, and `quantity`. The checkout service sends `POST /charges` via an HTTP client to `payment.api.base-url`, stores `payment_status` in the `orders` table, and returns HTTP 201 when approved.

Goal of the example: **real integration from HTTP into Spring Boot and PostgreSQL, while inspecting the outbound HTTP request to a payment stub**. The illustrative example must be adapted for concrete DTOs, schemas, authentication, migrations, and app logic; it is not a standalone runnable project yet.

With Spring Boot **3.1+**, JUnit Jupiter, AssertJ, Testcontainers, and WireMock, the test can be structured as follows:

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
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CheckoutIntegrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // HTTP stub runs on a random port; application client still uses real HTTP.
    static final WireMockServer paymentStub =
            new WireMockServer(options().dynamicPort());

    static {
        paymentStub.start();
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("payment.api.base-url", paymentStub::baseUrl);
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void resetStub() {
        paymentStub.resetAll();
    }

    @AfterAll
    static void stopStub() {
        paymentStub.stop();
    }

    @Test
    void approvedPaymentIsPersisted() {
        String requestId = UUID.randomUUID().toString();

        paymentStub.stubFor(post(urlEqualTo("/charges"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId)))
                .willReturn(okJson("""
                        {"authorizationId":"auth-test-1",
                         "status":"AUTHORIZED"}
                        """)));

        var response = http.postForEntity(
                "/checkout",
                Map.of("requestId", requestId,
                       "sku", "BOOK-1",
                       "quantity", 1),
                Map.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        // Traversed real HTTP client and stub received the request.
        paymentStub.verify(1, postRequestedFor(urlEqualTo("/charges"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId))));

        // Read state from real PostgreSQL after endpoint returns response.
        String status = jdbc.queryForObject(
                "select payment_status from orders where request_id = ?",
                String.class, requestId);
        assertThat(status).isEqualTo("AUTHORIZED");
    }
}
```

**Test dependencies to prepare:** `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql`, and WireMock providing `WireMockServer`; the application needs the PostgreSQL JDBC driver, `JdbcTemplate`, and matching migrations/schema. Java text blocks `"""` require Java 15+ (Spring Boot 3.x uses Java 17+).

Explaining the test boundary:

1. `@SpringBootTest(RANDOM_PORT)` uses a real HTTP server to invoke the endpoint rather than calling controller methods directly.
2. `@ServiceConnection` configures the connection to the PostgreSQL container used by the app. If migrations/constraints are part of the goal, Flyway/Liquibase or the real schema mechanism must run in the test.
3. `@DynamicPropertySource` overrides the payment client’s base URL with the HTTP stub’s random-port address. The real client still serializes JSON, performs HTTP, and parses the response.
4. `paymentStub.verify(...)` confirms the actual request reached the stub with the right idempotency key; `JdbcTemplate` reads committed state from the database.
5. `paymentStub.resetAll()` isolates expectations/recorded requests between tests. Unique `requestId` avoids key collisions yet **does not clean tables automatically**; apply cleanup or schema/database isolation per suite policy.

**What cannot be inferred:** the test above has not checked the real payment provider, provider tokens, TLS with the provider, production payment processing, Kafka, or all error branches. Those branches require dedicated tests if corresponding risks exist.

### Variant: Controlled External Error Testing

If the payment API returns `503 Service Unavailable`, we can swap the scenario’s stub for:

```java
paymentStub.stubFor(post(urlEqualTo("/charges"))
        .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"error\":\"unavailable\"}")));
```

Then assert the HTTP response and order status match the business contract, retries stay within allowed limits, and payment is not marked successful. `withFixedDelay(...)` can simulate responses slower than the configured **client timeout**, provided you set a sensible deadline so tests do not hang.

Do not pack `200`, `400`, `429`, `500`, disconnects, and timeouts into one giant test. Each error branch should have its own fixture and assertions, named after the behavior; this makes broken scenarios easy to recognize in CI.

## 6. When Do You Need a Sandbox Instead of a Stub?

For example, the payment HTTP stub may return:

```json
{
  "authorizationId": "auth-test-1",
  "status": "AUTHORIZED"
}
```

The application handling that response properly does **not** mean the real provider accepts the request. The live provider might require an idempotency header, an extra field, a different API version, or different status values. An independent source of confirmation is needed:

- **API contract / consumer-driven contract:** compare client expectations against OpenAPI/schemas or verify contracts with the provider. Contracts written solely by the client team without provider verification can still be wrong.
- **Provider sandbox:** execute selected valid test transactions and error cases supported by the sandbox; assert actual requests, responses, and callbacks.
- **Post-deployment smoke test:** verify deployment-specific connectivity/config when permitted, bounded safely with test accounts.

Sandboxes are especially valuable for checking authentication, webhook signatures, callback URLs, and real provider data rules. However, sandboxes are usually poorly suited to forcing hard-to-reproduce error branches like an exact 3-second timeout, race conditions, and repeating the exact same 500 response N times. **Stubs** fit deterministic error-injection scenarios far better.

### Sandbox Operations Rules

| Item | What Must Be Designed Upfront |
| --- | --- |
| **Environment separation** | Base URL, credentials, and accounts strictly for sandbox; never confuse with production endpoints |
| **Secret management** | Pull tokens from secret manager/CI environment; never commit keys to repo or logs |
| **Test data** | Use test identifiers and permitted data; avoid PII or live transactions |
| **Cleanup** | Delete/close test entities as provider supports; design for cases where sandbox cannot roll back |
| **Idempotency** | Attach unique request keys per run; understand provider replay limits |
| **Rate limits / cost** | Cap frequency, volume, and concurrency; avoid unapproved load testing against sandboxes |
| **Availability** | Bounded timeouts, conditional retries; distinguish sandbox outages from application bugs |
| **Evidence** | Capture request IDs, correlation IDs, and sanitized error codes for debugging |
| **Versioning** | Record API version and contract date/source to avoid stale expectations |
| **Execution permissions** | Define which people/pipeline branches may call the sandbox and how to toggle intentionally |

A sandbox test failing due to a third-party outage **must still be reported**; never ignore failures or auto-convert them to passes. Clearly classify **contract defects**, **network/credential/quota issues**, and **sandbox dependency outages** so the right owner handles them.

## 7. Combining Multiple Test Tiers in the Pipeline

A pragmatic strategy distributes guarantees by fidelity and cost:

| Where It Runs | Objective | Suitable Dependencies | Criteria |
| --- | --- | --- | --- |
| **Every commit/PR** | Fast, repeatable feedback | PostgreSQL/Kafka/Redis Testcontainers for critical boundaries; HTTP stubs for external providers | Stable duration, no dependency on external credentials/third-party networks |
| **Merge/main or dedicated integration pipeline** | Check critical cross-service scenarios | Multiple real services in isolated environment, contract verification | Observes cross-component compatibility defects |
| **Scheduled / pre-release** | Confirm real provider behavior and contract drift | Sandbox + selected smoke tests with test data | Credentials and endpoints managed; outcomes classifiable |
| **Staging / post-deploy** | Catch infra config, permissions, networking, secrets | Environment-topology dependencies | Execute only controllable behaviors; avoid production side effects |

This is a **suggested layout**, not a rigid rule. If a provider contract is critical and the sandbox is stable enough, select sandbox tests may serve as a pre-release gate. Conversely, avoid making every PR wait on an unstable sandbox when a repeatable test layer already covers client logic.

### Failure Classification Rules

Log sufficient detail to tell them apart:

- **Business or mapping bug:** request/response/DB assertion mismatch → application defect to fix.
- **Integration defect:** schema mismatch, SQL constraint, broker serialization, provider contract → compatibility bug to investigate.
- **Test environment:** container fails to start, missing Docker, missing secrets, sandbox down → infra or configuration incident.
- **Indeterminate:** unclear timeout/evidence → improve test diagnostics rather than assuming a harmless flake.

Sandbox-backed tests should not be stripped from quality visibility simply because they “tend to flake.” Separate reporting, bound retries, and fix root causes to get more reliable signals.

## 8. Technical Pitfalls When Mixing Real and Simulated Dependencies

### 8.1. Application Accidentally Calls the Real Endpoint

If the payment base URL in the test profile is not overridden properly, a test intending to use a stub might call the live external endpoint. Pin and assert test configuration, use random ports, and ensure the stub starts before the client initializes. For sensitive systems, block network egress outside a test allowlist.

### 8.2. Mocking Too Close to Code

For instance, replacing `PaymentHttpClient` with `@MockitoBean`/`@MockBean` and running `verify(charge(...))` skips serialization and HTTP. That remains helpful in unit/service tests, yet cannot be reported as verified HTTP integration. If the REST client is the target, keep the real HTTP client and place the stub across the network boundary.

### 8.3. Transactions Masking Post-Commit Outcomes

Repository tests running inside Spring TestContext’s transaction roll back cleanly, whereas with `RANDOM_PORT` hitting a real HTTP server, requests run in a separate transaction/thread. `@Transactional` on the test method **does not automatically roll back data committed by the server**. Choose cleanup, FK-ordered truncate/reset, or isolated schemas/databases. When testing outboxes and events emitted **after commit**, wait for the actual commit before verifying.

### 8.4. Equating an Outbox Row with Message Delivery to the Broker

If messaging is the target, checking that the DB has an outbox row is insufficient. Run the real relay, real broker, and a test reader/consumer capable of capturing the right event. Verify key, schema, payload, group, readability after publish, and retry/duplicate behavior.

### 8.5. Shared Data Causing Tests to Collide

Sharing a PostgreSQL container across tests saves time, yet tables, idempotency keys, and migrations must be managed. WireMock servers also need stubs and request journals reset between tests. For Kafka, isolate group IDs/topics or correlation IDs so one test does not read another test’s events. Never rely on test execution order.

### 8.6. Asynchrony and Fixed Sleeps

If a service emits an event and a consumer updates the database, use condition-based polling with a deadline (e.g., Awaitility). `Thread.sleep(5000)` proves neither completion nor timing: slow CI runners may still fail while fast runners waste time. Deadlines should reflect testing SLOs and telemetry, not infinite waits.

### 8.7. Overly Permissive Stubs Causing “False Passes”

If WireMock matches any `POST` and returns `200`, broken URLs, JSON, headers, or idempotency keys still pass. Configure stubs to match critical methods/paths/headers/bodies; verify requests after the test. For key contracts, generate schemas/fixtures from a managed source and add contract or sandbox tests to catch drift.

### 8.8. Real Container with Different Configuration Than Production

A PostgreSQL 16 container catches application SQL bugs, yet does not automatically verify a different production DB version, TLS, replication, restricted permissions, or failover. Pin consistent images/versions and add staging tests for infrastructure traits local containers cannot represent.

## 9. Scope Decision Practice

**Context:** A `Subscription` system accepts `POST /subscriptions`, saves records via JPA/PostgreSQL, sends `SubscriptionCreated` to Kafka, a consumer calls an external email service, and status is cached in Redis.

The team states four goals:

1. “Catch transaction and unique-constraint errors on duplicate `customerId + planId` subscriptions.”
2. “Prove `SubscriptionCreated` events can be deserialized and persisted by the consumer.”
3. “Prove the email HTTP client sends proper JSON and headers, and handles `429` per retry policy.”
4. “Confirm the email provider accepts credentials and payloads for the current API version.”

**A suitable plan:**

| Goal | Real SUT / Boundary | Stub / Sandbox | PASS Evidence |
| --- | --- | --- | --- |
| **1. DB constraint** | Service, JPA, PostgreSQL Testcontainers; real migrations | Email, Kafka, Redis out of scope if path does not need them | Valid creation succeeds; duplicate rejected per contract; DB has no duplicate rows post-commit |
| **2. Kafka** | Kafka container, serializer, listener, service, DB if consumer persists | Upstream producer can be a test publisher; email out of scope | Consumer reads the right event and writes state; replay/duplicate tested |
| **3. HTTP email client** | Email HTTP client, JSON serializer, HTTP transport | WireMock/MockWebServer returning `200`/`429`/`500` | Request has expected method/headers/body, bounded retries, no wrong side effects |
| **4. Provider compatibility** | Email client calling provider’s test endpoint | Provider **Sandbox** | Provider accepts auth and payload and returns valid response per current contract |

**Self-check question:** If goal (3) uses Mockito to mock `EmailClient` and checks `send` was invoked, what is missing? **Answer:** no evidence of URL, HTTP method, JSON serialization, authorization header, timeouts, or HTTP `429` handling. If goal (4) uses developer-written WireMock, what evidence is missing? **Answer:** the real provider may expect or return different behavior; contract verification/sandbox tests are needed to prove compatibility.

### Extension Exercise

Build a table for a new system comprising an API, PostgreSQL, Redis, Kafka, and a payment provider. For each dependency, record:

```text
Dependency:
Target risk to catch:
Mode: real / stub / fake / emulator / sandbox / out of scope
Execution environment:
Rationale for choice:
Post-boundary observable assertion:
Fixture data + cleanup method:
Evidence limits:
Test group / pipeline:
```

If you cannot point to an assertion **beyond the boundary**, you probably have not defined the objective clearly enough to choose the dependency mode.

## 10. Pre-Implementation Test Checklist

- [ ] I have clearly stated the defect to catch and the outcome to observe.
- [ ] I have distinguished the **SUT**, real dependencies, simulated dependencies, and out-of-scope components for *each scenario*.
- [ ] I use real DB/broker/cache where engine or protocol properties must be verified.
- [ ] When testing an HTTP client, I let the real client send requests to an HTTP stub and verify data at the boundary.
- [ ] I have contract/sandbox tests for critical third-party contracts that stubs alone cannot prove.
- [ ] I know how the sandbox differs from production and do not overclaim from sandbox results.
- [ ] I manage sandbox endpoints, credentials, secrets, versions, timeouts, quotas, and side effects.
- [ ] I design fixtures, cleanup, idempotency keys, and isolation for parallel test execution.
- [ ] I understand transaction boundaries; I do not rely on test rollback when HTTP requests run on a server thread.
- [ ] When testing messaging/asynchrony, I collect evidence at the broker/consumer and poll with a deadline.
- [ ] I separate fast, repeatable PR tests from remote-environment tests for clear reasons.
- [ ] CI reports contain enough detail to classify application, contract, and infrastructure failures.

## Summary

Choosing dependencies in integration testing is a decision about **evidence**. Run real dependencies where engine, transaction, or protocol behavior can fail. Use stubs/fakes/emulators intentionally to control non-focal boundaries, while understanding what they omit. Use sandboxes or contract verification when provider-side behavior must be confirmed, paired with environment controls so tests stay reproducible. Organized this way, a JUnit/Spring TestContext/Testcontainers suite tests key integrations in CI while remaining easy to isolate, explain, and maintain.
