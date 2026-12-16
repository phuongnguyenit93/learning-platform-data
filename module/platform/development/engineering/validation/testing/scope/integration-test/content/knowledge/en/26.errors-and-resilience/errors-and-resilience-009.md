# Limiting Fault Injection Blast Radius and Preserving Root-Cause Attribution

## 1. Problem Statement: One Fault Experiment Must Not Break Other Tests

Consider the **course enrollment** flow of a learning platform. `POST /enrollments` authenticates the learner, checks course status via the Catalog API, writes the enrollment to PostgreSQL, stores an outbox event, and lets a worker publish `EnrollmentCreated`. An integration test wants to verify what happens when the Catalog API returns `503 Service Unavailable`.

The experiment sounds simple: break Catalog, call the API, and check the response. Yet overly broad fault injection causes a cascade of false failures:

- The test stops the entire Catalog service/container, causing unrelated tests sharing that service to fail.
- Toxiproxy cuts a network route shared by multiple tests; a report-export test fails even though it tests CSV generation, not resilience.
- WireMock is stubbed to return `503` for **all URLs** instead of a test-scoped operation.
- A test mutates retry/circuit breaker config across the entire application context; the `OPEN` state persists into the next test.
- The test slows down a shared database, causing timeouts elsewhere and hiding the real cause.
- While a consumer processes test A's events, test B purges the queue, resets group offsets, or stops the broker.
- A test receives the expected `500`, but cannot prove whether it came from the injected fault or from a migration error, misconfiguration, Java bug, or invalid fixture data.
- A background task continues running after the test ends and writes side effects into another run's database.

A sound resilience experiment must therefore satisfy **two conditions simultaneously**:

1. **Bounded blast radius:** only the authorized subject, request, connection, resource, or data slice experiences the fault.
2. **Traceable causality:** enough evidence exists to tie the specific fault to the observed request, service state, timing, and business outcome.

This lesson belongs to the **Errors and Resilience** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on integration testing real interactions among APIs, services, databases, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for CI stability.

### Learning Objectives

After this lesson, you will be able to:

1. Scope fault injection at the request, operation, connection, dependency, container, and CI-run levels.
2. Choose an injection point close enough to the boundary under test to avoid unintended impact.
3. Design a fault experiment with hypothesis, trigger, duration, owner, stop condition, control path, and oracle.
4. Use WireMock, Toxiproxy, or Testcontainers within test-owned scope to inject controlled faults.
5. Inspect request journals, logs, traces, metrics, and DB side effects to distinguish **root causes** from secondary consequences.
6. Verify both the faulted path and an unaffected control path concurrently.
7. Prevent error state, threads, database rows, broker messages, or circuit breakers from leaking into other tests.
8. Terminate experiments and clean up cleanly even on assertion failures, timeouts, or process cancellation.

## 2. Fault Injection vs. Mocking an Error Return Value

**Fault injection** intentionally introduces a failure condition at a chosen boundary to observe how the system responds. Examples include:

- Upstream returning HTTP 503.
- An HTTP response taking 800 ms instead of 30 ms.
- Dropping the connection between a service and a dependency.
- Making JDBC connections to a test database unavailable.
- Temporarily preventing a broker from accepting messages or a consumer from acking.
- Returning a write error from object storage for a specific object.
- Having a worker intentionally throw when processing a job/event carrying a test ID.

By contrast, `when(service.call()).thenThrow(...)` in a unit test primarily stubs a method call. It is valuable for exception-handling logic, but does not verify HTTP client settings, pools, sockets, Spring AOP, transaction boundaries, or broker delivery.

| Test Level | How Fault Is Induced | Evidence Obtained | Limitations |
| --- | --- | --- | --- |
| Unit | Mock method throws | Mapping/error-handling logic | Bypasses transport |
| Component/Spring slice | Bean stub or test double | Wiring and partial Spring context | May bypass real connections and retries |
| HTTP integration | WireMock status/delay/reset | Request counts, headers, client timeouts, retries | Does not cover every network failure mode |
| Network integration | Toxiproxy on client path | Connection, latency, packet loss, bandwidth | Fault affects **all traffic through that proxy** |
| Service/container integration | Stop test-owned dependency container | Realistic outage behavior | Wider blast radius; complex lifecycle |
| Controlled E2E/chaos | Fault across multi-service setup | End-to-end reaction | Requires strict operational constraints and scope |

**A lower-level fault is not automatically better.** If the goal is verifying that a controller maps HTTP 503 properly, WireMock suffices. There is no reason to stop PostgreSQL or kill the Docker network. Choosing the right boundary keeps tests faster, less conflicting, and easier to diagnose.

## 3. Blast Radius Model: What Is Actually Affected?

Faults can be categorized from narrow to wide scope:

| Scope | Example | Impact Level |
| --- | --- | --- |
| **Single request/event** | WireMock matching exact path and `X-Test-Run` | Narrowest, easiest to isolate |
| **Single business operation** | Worker throws only for test `jobId` | Affects one retryable job |
| **Single client connection** | Dedicated proxy for one client bean | Affects requests using that connection |
| **Single logical dependency** | Dedicated breaker/proxy for Catalog gateway | Affects operations sharing that gateway |
| **Single application instance** | Stop executor, alter test instance config | All requests hitting that instance |
| **Single container/broker/DB** | Stop test broker or DB | All clients using that resource |
| **Network/CI namespace** | Toxic on shared proxy/network | Multiple services or test jobs |
| **Shared environment** | Kill staging service or delete shared data | Unsuitable for automated tests without strict controls |

If your goal is "one request must time out," start with a fault matching only that request. If your goal is "the system survives losing the broker," own an isolated broker and prepare a broader oracle.

### Three Dimensions of Blast Radius

1. **Resource scope:** URL, topic, queue, pool, container, database/schema, tenant, or object key.
2. **Time scope:** from when the fault activates until removal; may extend across retries and background tasks still running.
3. **Side-effect scope:** data may have committed, messages emitted, retries scheduled, or caches mutated even after the fault is disabled.

For instance, WireMock might return 503 for only 200 ms, yet that request schedules a retry 500 ms later. A short fault window **does not** mean all side effects end immediately.

```mermaid
flowchart TD
    A["Test selects fault"] --> B["Assign run / request / resource identity"]
    B --> C["Inject fault at target boundary"]
    C --> D["Target request hits fault"]
    C --> E["Control request stays healthy"]
    D --> F["Record request count, trace, DB, events"]
    E --> F
    F --> G["Remove fault and await tasks"]
    G --> H["Verify post-cleanup state"]
```

## 4. Write the Experiment Contract Before Injecting the Fault

A fault experiment must be specified as a repeatable test case, not an ad-hoc sequence of environment tweaks.

| Element | Question to Answer | Example |
| --- | --- | --- |
| **Hypothesis** | Under this fault, what must the system do? | Catalog 503 makes API return 503 without creating an enrollment |
| **Injection point** | At which boundary does the fault sit? | HTTP GET Catalog from Enrollment service |
| **Target selector** | What identifies the exact request? | `courseId=test-course-42` + `X-Test-Run=<run-id>` |
| **Fault type** | What error is generated? | HTTP 503, no delay |
| **Fault window** | From when to when? | Only within one test method |
| **Owner** | Who provisions and cleans up the resource? | Test class owns `WireMockServer` |
| **Steady-state control** | Which path must continue working? | GET for another course returns 200 |
| **Oracle** | What proves pass/fail? | HTTP result, WireMock count, DB count, outbox count |
| **Stop condition** | When does the fault stop? | After expected requests or test timeout |
| **Cleanup** | How is it cleaned up even on error? | Reset test-owned stubs, await workers, stop server after class |
| **Diagnostic artifacts** | What must be logged on failure? | `runId`, request journal, root exception, job/trace ID |

Given–When–Then example:

> Given: Catalog API returns 503 **only** for lookups of `fault-course-<run-id>`, while `healthy-course-<run-id>` continues returning 200.
>
> When: The enrollment API is called with the faulted course.
>
> Then: the response carries the contract error, Catalog call count equals the retry budget; no successful enrollment/outbox exists for the faulted request; a control request remains unaffected.

Measuring the control path verifies the fault was scoped properly. If the healthy request also gets 503, the stub selector may be too broad or the dependency may genuinely be broken.

### Do Not Rely on a Single Symptom

Asserting only a `503` response is weak. The API might return 503 because the database failed to connect, authorization was missing, or a circuit breaker was left OPEN from a prior test. Strong experiments build an **evidence chain**:

```text
Fault configured and active
  -> request carrying runId/jobId reaches injection point
  -> upstream receives exactly N requests / right fault type
  -> application classifies expected failure kind
  -> API, DB, outbox, broker react per contract
  -> control request continues succeeding
  -> after cleanup, dependency returns to normal
```

## 5. Define the Boundary Before Choosing Tools

For the enrollment flow:

```mermaid
flowchart LR
    U["Learner"] --> API["Enrollment API"]
    API --> AUTH["Authorization"]
    API --> CAT["Catalog HTTP client"]
    CAT --> F["Fault boundary: WireMock/Toxiproxy"]
    F --> S["Catalog dependency"]
    API --> DB[("PostgreSQL")]
    DB --> OUT[("Outbox")]
    OUT --> MQ["Kafka/RabbitMQ"]
    MQ --> C["Notification consumer"]
```

A Catalog 503 occurring before DB writes has different effects from a database timeout after an enrollment commits. Choose the injection point that proves your exact objective:

- **Testing Catalog 503 mapping:** stub the Catalog response.
- **Testing retry when response is lost after server commit:** inject the fault on the response path and test server idempotency.
- **Testing no lost outbox events:** fail the publisher/broker after the DB committed.
- **Testing behavior when PostgreSQL drops:** use an isolated DB/container or fault the test connection pool/database, verifying transactions and recovery.
- **Testing worker retries:** fail a single `eventId` at the listener/business boundary and observe ack/DLT per policy.

Do not substitute `RuntimeException("boom")` for every fault type. A Java method exception does not capture connection resets, deadlines, consumer rebalancing, or post-send commit errors.

## 6. Assign Dedicated Identities and Resources to Each Experiment

A fault must match accurately. Each test run gets its own `runId`; each operation gets a `jobId` or `eventId`; fixtures sit in isolated namespaces. Hardcoded names or IDs like `123` easily collide with leftover data.

```java
import java.util.UUID;

String runId = "it-" + UUID.randomUUID();
String faultCourseId = "fault-" + UUID.randomUUID();
String healthyCourseId = "healthy-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
```

Propagate the same `runId` across HTTP headers, job metadata, and logs **if the contract permits**. However, client-supplied headers are never proof of authentication or authorization. Authenticate identity and tenant from trusted sources; `runId` is purely for isolation and diagnostics.

Example namespace layout:

```text
ci-run-<id>
  tenant-<test-id>
    enrollment-<uuid>
    outbox-event-<uuid>
    consumer-group-<uuid>
    storage-prefix-<uuid>/
  catalog-stub
    path=/catalog/courses/fault-<uuid>
    header=X-Test-Run: it-<uuid>
```

Never let test B reset the event journal, wipe schemas, purge queues, or reconfigure proxies owned by test A. If a resource is truly shared, coordinate sequential execution under a single owner or provision separate instances.

## 7. Scoping HTTP Faults with WireMock

WireMock excels when returning errors, delays, or resets **for an identified HTTP request**. Requirements:

1. A test-owned `WireMockServer` on a dynamic port.
2. Spring HTTP client configured with the base URL via `@DynamicPropertySource`.
3. Requests send IDs for matching and correlation.
4. Stubs match exact method, URL, and required headers; avoid catch-alls.
5. Verify the request journal to confirm the real application called the dependency.
6. Clean up stubs/journals after each test in the class; do not reset globally if methods run in parallel.
7. Stop the server once contexts/clients no longer use it, or close the Spring context before tearing down the resource.

### 7.1. Real HTTP Client Configuration in Spring

Example using Java 17+, Spring Boot 3.2+ (`RestClient`), Spring TestContext, JUnit Jupiter, and a WireMock version providing `WireMockServer`/`WireMockConfiguration`. For WebClient or Feign, follow the same structure with the corresponding client and exception classes.

```java
package example.resilience;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CatalogClient {
    private final RestClient client;

    public CatalogClient(@Value("${catalog.base-url}") String baseUrl) {
        var requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(300);
        requestFactory.setReadTimeout(300);

        this.client = RestClient.builder()
                .baseUrl(baseUrl)
                .requestFactory(requestFactory)
                .build();
    }

    public String findTitle(String courseId, String runId) {
        return client.get()
                .uri("/catalog/courses/{id}", courseId)
                .header("X-Test-Run", runId)
                .retrieve()
                .body(String.class);
    }
}
```

The `X-Test-Run` header here is for testing. In production systems, do not force business APIs to accept arbitrary test headers outside the contract; use supported request/correlation IDs or target distinct fixture URLs/resources. Unvalidated headers must never determine tenant or privilege.

### 7.2. Integration Test with Narrow Fault and Healthy Control Path

```java
package example.resilience;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.client.HttpServerErrorException;

@SpringBootTest(classes = CatalogFaultScopeIT.TestApp.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Execution(ExecutionMode.SAME_THREAD)
class CatalogFaultScopeIT {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(CatalogClient.class)
    static class TestApp {}

    private static final WireMockServer BACKEND =
            new WireMockServer(options().dynamicPort());

    static {
        BACKEND.start();
    }

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) {
        registry.add("catalog.base-url", BACKEND::baseUrl);
    }

    @Autowired
    CatalogClient catalog;

    @BeforeEach
    void cleanStubsAndRequests() {
        // Only this test class owns BACKEND; methods run sequentially.
        BACKEND.resetAll();
    }

    @AfterAll
    static void stopBackend() {
        BACKEND.stop();
    }

    @Test
    void faultOnlyAffectsTheTargetOperation() {
        String runId = "it-" + UUID.randomUUID();
        String badId = "fault-" + UUID.randomUUID();
        String goodId = "ok-" + UUID.randomUUID();

        String badPath = "/catalog/courses/" + badId;
        String goodPath = "/catalog/courses/" + goodId;

        BACKEND.stubFor(get(urlEqualTo(badPath))
                .withHeader("X-Test-Run", equalTo(runId))
                .willReturn(aResponse().withStatus(503)
                    .withHeader("X-Fault-Case", "catalog-unavailable")));

        BACKEND.stubFor(get(urlEqualTo(goodPath))
                .withHeader("X-Test-Run", equalTo(runId))
                .willReturn(aResponse().withStatus(200)
                    .withBody("Distributed Systems")));

        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> catalog.findTitle(badId, runId));
        assertEquals("Distributed Systems",
                catalog.findTitle(goodId, runId));

        BACKEND.verify(1, getRequestedFor(urlEqualTo(badPath))
                .withHeader("X-Test-Run", equalTo(runId)));
        BACKEND.verify(1, getRequestedFor(urlEqualTo(goodPath))
                .withHeader("X-Test-Run", equalTo(runId)));
    }
}
```

**Key observation:** this test does not take down the container's network; only one URL + run header receives `503`. The control path proves the client, WireMock, and connection path remain healthy. Both requests are verified in the journal. To test retries, attach the policy to a dedicated Spring bean and assert `maxAttempts` in the request journal. Do not assume a controller returns HTTP 503 merely because `CatalogClient` throws; add an API mapping test.

The class owns a static server and calls `resetAll()` per test; `@Execution(SAME_THREAD)` prevents *methods in the class* from resetting each other's state. If multiple classes share a static server from another helper, enforce separate ownership or synchronization. `@DirtiesContext` prevents reusing a client/context pointing to a stopped server in a subsequent test class.

### 7.3. Loose Matching Causes False Positives

Dangerous example:

```java
// EXTREMELY BROAD: every GET on WireMock returns 503.
BACKEND.stubFor(get(anyUrl())
        .willReturn(aResponse().withStatus(503)));
```

If another test sharing WireMock tests image, course-content, or profile APIs, it fails too. Even within a single class, receiving `503` on the target request does not prove accurate configuration if the stub matches unintended requests.

Design safeguards:

- Match exact method, URL, and required body/headers; use explicit priorities when fallback stubs exist.
- Assign unique paths/resource IDs instead of wildcard matches.
- Assert **the target request arrived** and **the control request succeeded**.
- Avoid calling `resetAll` while async requests are still in flight.
- Log unmatched requests on failure; they reveal when code hits an unexpected URL.

## 8. Injecting Delays and Timeouts: Preserving Fault Semantics

An HTTP 503 differs from a server failing to reply. With timeouts, know which phase the client is waiting on and how much retries can extend total latency.

### Per-Request Delay

```java
String slowId = "slow-" + UUID.randomUUID();
String path = "/catalog/courses/" + slowId;

BACKEND.stubFor(get(urlEqualTo(path))
        .withHeader("X-Test-Run", equalTo(runId))
        .willReturn(aResponse()
                .withStatus(200)
                .withFixedDelay(1200)
                .withBody("late result")));

// CatalogClient above configures a 300 ms read timeout;
// Spring typically wraps this in ResourceAccessException.
assertThrows(org.springframework.web.client.ResourceAccessException.class,
        () -> catalog.findTitle(slowId, runId));

BACKEND.verify(1, getRequestedFor(urlEqualTo(path))
        .withHeader("X-Test-Run", equalTo(runId)));
```

This snippet is a test body using the `BACKEND` and `catalog` fixtures; generate `runId` and reset stubs appropriately before running.

**Do not assert exact timing** like "call finished in 300 ms" in CI: real duration includes scheduling, connection setup, and GC. Maintain a wide gap between client timeout and fixed delay, verifying exception type and request journal. To enforce an overall SLA, assert a bounded deadline with margin and inspect total attempt counts.

### Avoid Confusing Timeout with Cancellation

A `Future` timing out does not prove work stopped. Server-side retries or tasks may continue after client timeout:

```text
T0: Client sends POST
T1: Server commits DB
T2: Response delayed / lost
T3: Client times out, retries
T4: Server receives the same request again
```

Tests must document whether the operation uses an idempotency key, unique constraint, outbox/deduplication, or compensation. Verify **final record and event counts**, not just the HTTP client exception.

## 9. Network Faults: Toxiproxy Needs Its Own Scope Too

Toxiproxy can inject latency, drop connections, or throttle bandwidth between an app and an upstream. Unlike WireMock, a toxic typically affects **every connection passing through that proxy** while active, risking unintended collateral failures.

### Proper Topology Design

```mermaid
flowchart LR
    subgraph TestA["Test A"]
        A["App A"] --> PA["Proxy A"]
        PA --> DA["Dependency A"]
    end
    subgraph TestB["Test B"]
        B["App B"] --> PB["Proxy B"]
        PB --> DB["Dependency B"]
    end
```

If both A and B traverse **the same Proxy A**, a toxic slowing A also impacts B. Use dedicated proxy instances per test or CI shard for network faults, or run sequentially if separate instances cannot be provisioned.

### Lifecycle of a Network Fault

1. Start the test-owned dependency/container and proxy.
2. Point the client/app **genuinely through the proxy** (using Testcontainers' `getProxyPort()` or assigned endpoint).
3. Verify the baseline route returns healthy results.
4. Enable the toxic within a bounded window and condition.
5. Issue the test request and collect evidence: proxy state, request ID, exception, call count.
6. Remove the toxic in `finally`, regardless of assertion outcome.
7. Wait for pending work to finish or terminate cleanly.
8. Send another control request along the same route to verify recovery.

Illustrative pseudocode:

```java
// Pseudocode: method names/toxic types depend on Testcontainers Toxiproxy
// version; requirement is rolling back the fault in finally.
Proxy proxy = createOwnedProxyForThisTest();
assertHealthyThrough(proxy);

try {
    enableLatencyToxic(proxy, 800);  // only this test's proxy
    assertClientTimeoutAndExpectedSideEffects();
} finally {
    removeOwnedToxics(proxy);
}

assertHealthyThrough(proxy);
```

This is **pseudocode**, not a verbatim Testcontainers Java API. In real implementations, use the Toxiproxy classes/APIs matching your dependency. Critically, failing to verify the client endpoint can produce a **false positive** where the test installs a toxic on a proxy while the app connects directly to the dependency.

Never run `docker network disconnect`, disable the host network, or alter shared runner firewalls to test a single request. Those actions expand the blast radius far beyond the test.

## 10. Database Faults: Transactions and Data Scope Must Be Explicit

A PostgreSQL container or schema shared across tests will break if you stop the DB to test one transaction. There are at least three distinct fault levels:

| Fault Level | Example | Scope |
| --- | --- | --- |
| Business/query | Intentional constraint violation, row conflict | Single transaction/fixture |
| Connection/client | Pool exhausted or dedicated DB proxy cut | Requests using that pool/proxy |
| Server/container | PostgreSQL container stop/restart | All connections to that DB |

Constraint errors and lost connections carry different semantics. To test rollback of an enrollment write, an intentional duplicate key may suffice. To test DB connection loss, inject faults at the connection/server level on a **test-owned** container.

### Choose Narrow Units of Impact

- Generate unique `enrollmentId` and `tenantId`; affect only rows/transactions bound to those IDs.
- When testing lock timeouts, lock a **dedicated fixture row**, not an entire shared table.
- Never run `DROP DATABASE`, `TRUNCATE` whole tables, or kill a shared Postgres container to simulate a single query failure.
- If you must restart the DB, provision a dedicated `PostgreSQLContainer` not reused by unrelated tests.
- Use `@DynamicPropertySource`/`@ServiceConnection` so Spring beans receive the right container endpoint.
- If the Spring context caches a DataSource whose container was stopped, synchronize context/container lifecycles, e.g. with `@DirtiesContext` at the proper boundary.

### Rollback Does Not Undo External Side Effects

A DB transaction rollback does not retract an already-sent HTTP request, published Kafka message, or written file. Example:

```mermaid
sequenceDiagram
    participant API as Enrollment service
    participant DB as PostgreSQL
    participant MQ as Message broker

    API->>DB: INSERT enrollment
    API->>MQ: Publish EnrollmentCreated
    MQ-->>API: Accepted
    DB-->>API: Commit fails
    Note over API,MQ: Broker already accepted event; DB rollback does not retract it
```

Fault experiments must therefore observe **both the DB and messaging**, using a transactional outbox where required. Integration tests must verify commit/rollback from an independent connection or transaction, not by inspecting entities inside an open persistence context.

In JUnit/Spring Test, if the test method is `@Transactional` and rolls back at teardown, workers on other threads do not join that transaction. The test might silently skip `AFTER_COMMIT` paths. When testing outbox or background processing, let the application commit real transactions, await commit, and query from an independent thread.

## 11. Kafka/RabbitMQ Faults: Isolate Resources and Consumers

Messaging faults have a different blast radius from HTTP requests:

| Fault Type | Narrow Injection Approach | Evidence |
| --- | --- | --- |
| Single poison event | Specific payload/event ID rejected by handler | Retry count, DLT/DLQ, healthy events unblocked |
| Slow consumer | Controlled block inside handler for test event | Lag/backpressure, timeout, ack behavior |
| Single-event publish fail | Scope-appropriate publisher stub/layer or dedicated broker | Outbox state, event ID, retries |
| Broker disconnect | Dedicated proxy between app and broker | Producer/consumer reconnect, no duplicates |
| Pause a consumer | Dedicated test-owned listener container | Poll/ack/rebalance or queue backlog |
| Stop broker | Dedicated broker container | All clients in test experience fault, recovery |

### Poison Events Must Not Starve Other Events

If a listener receives `eventId=poison-A` and throws, tests must verify retries do not stall the entire partition/queue indefinitely. Verify:

- The failing event retries the configured number of times with expected backoff.
- It moves to DLT/DLQ or failed status per contract afterward.
- Healthy events on the same stream continue processing per broker ordering and policy.
- No fake "success" DB record exists for the failing event.
- Other tests' event IDs are not hijacked due to shared group IDs or queues.
- After the test, test-owned listeners/containers/groups are stopped or reset by their owner.

**Kafka:** group IDs/offsets have lifecycles; do not assume `auto.offset.reset=earliest` "clears" old offsets. Parallel tests sharing a group/topic steal partitions and messages from each other. Use isolated topic/group namespaces or per-test/suite isolation.

**RabbitMQ:** do not delete a shared exchange/queue after a test if other tests' consumers use it. Provision dedicated test queues and bindings with distinct routing keys. Multiple competing consumers on one queue do not each receive every message.

### Key Test Flow

1. Publish a failing event with a test `eventId`.
2. Wait until the consumer actually receives the event via the broker.
3. Verify retries/DLT/ack per policy.
4. Publish a healthy event with another ID and confirm normal side effects.
5. Independently assert DB state for both IDs.
6. Clean up only test-owned topics, groups, queues, or containers.

Do not call `listener.onMessage(...)` directly and claim broker semantics are tested; that bypasses serialization, routing, offsets/acks, and redelivery.

## 12. File and Object Storage Faults

A report-export test may write to local files, NFS, or S3-compatible object storage. Common faults include:

- Removing write permissions on a **test-owned directory**.
- Returning an error from the storage adapter for one specific object key.
- Slow uploads exceeding the deadline.
- Storage returning an error after persisting the object, causing retries to create duplicates.
- Cleanup failing while file handles remain open.
- Object deleted while a consumer is reading it.

**Never** alter system directory permissions, delete shared buckets, or fill up the CI runner's disk to test a single request. Create a dedicated `@TempDir` or object prefix; for quota faults, constrain a test-owned container/volume while respecting test environment limits.

Example with JUnit `@TempDir`:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class StorageScopeTest {

    @Test
    void faultFixtureLivesOnlyInItsOwnedRoot(@TempDir Path root)
            throws Exception {
        Path operationDir = Files.createTempDirectory(root, "export-");
        Path staging = Files.createTempFile(operationDir, "result-", ".part");

        // Invoke storage service with test-owned root/path, injecting a specific fault.
        // Do not touch java.io.tmpdir or volumes belonging to other tests.
        Files.writeString(staging, "fixture");
    }
}
```

This illustrates fixture allocation and ownership, not failure behavior verification. A real integration test must go through the storage service/API and assert other files/objects are untouched; if async tasks exist, await completion before JUnit cleans up `root`.

## 13. Time Boundaries: Activate, Observe, Revert

Targeting the right subject at the wrong moment still yields unreliable tests. A test might inject a fault **before** the client connects, or **after** the request finishes while thinking it measured a timeout.

Structure experiments into phases:

```mermaid
sequenceDiagram
    participant T as Test
    participant F as Fault controller
    participant A as Application
    participant D as Dependency

    T->>D: Baseline control request
    D-->>T: Healthy
    T->>F: Install fault (scoped)
    F-->>T: Fault active / ready
    T->>A: Send target request (runId)
    A->>D: Dependency call
    D-->>A: Injected error/delay
    A-->>T: Expected result
    T->>F: Remove fault in finally
    T->>A: Control request / recovery probe
    A-->>T: Healthy
```

**Readiness is mandatory:** a fault controller reporting "command sent" does not prove the fault is active on the client's route. Require a reliable ack or probe rather than fixed sleeps.

### Side-Effect Windows Outlast Fault Windows

Removing a fault does not stop already-launched tasks. Retry schedulers, listener containers, outbox publishers, and background workers may keep running. Cleanup must:

1. Stop triggering new test requests.
2. Await or controllably cancel outstanding operations.
3. Remove the fault.
4. Wait for the system to settle or reset state per contract.
5. Collect final evidence and verify recovery.
6. Clean up fixtures, jobs, queues/topics/prefixes, and test-owned servers/containers.

Depending on your goal, you may remove the fault before awaiting retries to test recovery, but document that sequence in the test contract. Never have `@AfterEach` delete DB rows while a worker is still processing them.

## 14. Preserving Evidence: Stimulus, Observation, Outcome

Root-cause attribution requires three layers:

**Stimulus (what was done):** fault type, target, start/end, config, expected exception, `runId`.

**Observation (what actually happened):** request journal, downstream status, retry attempts, breaker state, log/trace spans, transaction state, broker deliveries.

**Outcome (business result):** HTTP result, enrollment count, outbox count, projection row, object storage state, job status, and recovery.

Example observation table:

| Signal | Source | Meaning |
| --- | --- | --- |
| WireMock received target GET and returned 503 | Request journal | Fault actually occurred at HTTP boundary |
| HTTP client threw `HttpServerErrorException` | App log/exception | Client layer received and classified 5xx |
| `RetryRegistry` recorded two retries | Metrics/events | Policy executed two retries |
| Breaker OPEN | `CircuitBreakerRegistry` | State transitioned per threshold |
| `POST /enrollments` returned 503 | HTTP API | Error contract mapped outward |
| DB has no enrollment for `requestId` | Independent PostgreSQL query | No invalid side effect |
| Outbox has no successful event for that ID | DB/broker | No false success signal emitted |
| Healthy request after reset returns 200 | Control probe | Recovery and blast radius confirmed |

Never treat a single "timeout" log line as complete evidence. It could stem from the test harness timing out, DB pool exhaustion, or HTTP network waits. Combining journal + exception chain + business oracle establishes the cause.

## 15. Correlation IDs, Traces, and Logs for Diagnostics

Consistent IDs link components, provided you distinguish them:

- `testRunId`: identifies the test run for isolation/logging.
- `requestId`: identifies one HTTP request.
- `operationId/jobId/eventId`: durable business operation spanning retries.
- `traceId`: distributed trace identifier.
- `spanId`: single execution step within a trace.
- `retryAttempt`: attempt index within a logical call.

A retried request spawns multiple network attempts and spans; **never use a span ID as an idempotency key**. With Kafka/RabbitMQ, business event IDs stay stable across redeliveries.

### Structured Logs

```text
time=... level=INFO  event=fault-installed  runId=it-13
    target=catalog/course-fault-13 fault=http-503
time=... level=WARN  event=dependency-call  runId=it-13
    operationId=enr-13 attempt=1 outcome=http-503 traceId=...
time=... level=WARN  event=retry-scheduled runId=it-13 attempt=2
time=... level=ERROR event=enrollment-rejected runId=it-13
    operationId=enr-13 reason=CATALOG_UNAVAILABLE
time=... level=INFO  event=fault-removed   runId=it-13
```

These lines illustrate structure, not a mandatory format. Never log access tokens, passwords, full payloads containing learner info, or endlessly repeated stack traces just for diagnostics. When logging tenants, comply with organizational data-security policies.

### Traces and Causal Relationships

A useful trace reveals:

```mermaid
flowchart TD
    R["HTTP POST /enrollments"] --> C["Catalog client call"]
    C --> A1["HTTP attempt 1: 503"]
    C --> A2["HTTP attempt 2: 503"]
    C --> A3["HTTP attempt 3: 503"]
    R --> F["Error mapping: 503"]
    R --> V["DB query: no enrollment"]
```

Depending on instrumentation, retry attempts may appear as child spans or events on the same span. Do not hardcode "exactly 3 child spans" if your library emits events instead; assert relationships, tags/status, and network attempt counts from the journal.

**An MDC string containing `traceId` alone** does not prove distributed tracing propagation. For async/messaging flows, inject/extract context using a real tracer/propagator and inspect span parents/links.

## 16. Distinguishing Injected Faults from Accidental Failures

The system might already be failing before you inject a fault. When a test asserts an expected exception yet the dependency never received the request, the test creates a **false positive**.

Use a controlled experimental design:

1. **Pre-fault baseline:** call a healthy path to the same dependency, proving connectivity and fixtures work.
2. **Fault active:** confirm the controller installed the fault for the target selector.
3. **Target request:** assert the expected failure and verify the target appears in the journal.
4. **Concurrent control:** where appropriate, send another request through the same dependency not matching the selector and assert success.
5. **Recovery:** after removing the fault, re-invoke the target/healthy path and verify normal operation returns.
6. **Negative checks:** confirm no DB rows, messages, or files appear from failed requests outside contract allowances.

A major source of error is **environment misconfiguration**: a new WireMock starts while the HTTP client still caches the old server's base URL, or Toxiproxy has a toxic while the client connects directly upstream. Baseline/control requests and request journals catch this discrepancy immediately.

### Never Conclude from HTTP Status Alone

| Test Sees Only | Could Actually Be | Additional Evidence Needed |
| --- | --- | --- |
| API 500 | Catalog 503, DB failure, NullPointerException | Catalog journal + root exception |
| API timeout | Slow upstream, exhausted pool, test deadlock | Phase timings, thread dump, downstream journal |
| Circuit OPEN | Threshold met or stale state | State reset + events + counts |
| No DB row | Proper rollback or service never received request | API invocation + transaction log |
| No Kafka message | Outbox not written or consumer already consumed it | Outbox query + producer ack + consumer probe |
| Worker exception | Injected fault or broken fixture | Job/event ID + error type + trigger evidence |

## 17. Post-Fault State Cleanup Is Part of the Test Result

If a test trips a breaker OPEN, registers a WireMock stub, enables a toxic, or locks a row and exits without cleanup, the next test may fail from residual state.

### Recommended Lifecycles

| Resource | Owner | Cleanup |
| --- | --- | --- |
| Per-class `WireMockServer` | Test class | Reset stubs/journal at safe point; stop after class |
| Per-test Toxiproxy | Test method/container | Remove toxic in `finally`, stop owned proxy |
| Circuit breaker | Spring test context or test case | `breaker.reset()` within test-owned scope |
| Kafka topic/group | Suite/test namespace | Clean or dispose per lifecycle; never delete shared resources |
| RabbitMQ queue/binding | Test resource owner | Delete dedicated queue/binding after consumer stops |
| PostgreSQL fixtures | Test transaction or unique IDs | Rollback/clean committed state properly |
| Storage path/object | `@TempDir` or test prefix | Close streams/workers then delete root/prefix |
| Async worker | Executor/context owner | Await/cancel with deadline, shut down per lifecycle |
| Metrics/tracing exporter | Test context | Filter and purge records by test/registry |

**Do not invoke broad cleanup to mask a narrow bug.** For example, `@DirtiesContext` helps when a context holds stopped resources, but does not clean external topic/queue/container state outside Spring. Calling `resetAll()` on a shared WireMock breaks stubs serving other tests. Stopping a shared Docker container does the same.

### Cleanup When Assertions Fail

```java
// Pattern when fault controller supports scoped teardown:
var fault = faultController.installFor(runId, target);
try {
    invokeTarget();
    assertExpectedResponse();
    assertExpectedSideEffects();
} finally {
    fault.close();              // roll back fault
    awaitOutstandingWork();     // or contract-defined order
    recordDiagnostics(runId);   // if needed, no secrets
}
```

This is pseudocode because `faultController` is project-defined. Key point: fault rollback executes in `finally` or an `AutoCloseable` to prevent leaks when assertions throw. Steps after `fault.close()` can also fail; in production harnesses, ensure cleanup exceptions do not mask the original failure (e.g., record suppressed exceptions or use a test extension that aggregates failures).

If a CI runner is hard-killed, `finally`/`@AfterAll` might not run. Combine initial resource isolation with ephemeral environments, namespace TTLs, and post-run cleanup by expired `runId`, rather than relying solely on Java hooks.

## 18. Spring TestContext, Testcontainers, and Parallel Execution

In Spring, singleton beans and context caching can cause tests to share `HttpClient`, `CircuitBreakerRegistry`, `Executor`, connection pools, or retry state. Testcontainers also has its own lifecycle, which does not automatically match `ApplicationContext` lifecycles.

### Avoid Two Incompatible Reuse Patterns

- Context cache keeps an HTTP client pointing to a stopped server/container: subsequent test classes hit `Connection refused` without injecting any fault.
- Container is reused while topics/queues/DB rows linger from a previous run: new tests consume stale events or hit dirty breaker/consumer states.

Options:

1. Scope containers/proxies to the **context or suite** and isolate each operation by ID/prefix.
2. Create dedicated instances per test class and use `@DirtiesContext` at the proper boundary so stale endpoints are not reused.
3. For a genuinely shared resource, enforce sequential execution/locking to prevent concurrent resets or stops.
4. To run in parallel, provision separate servers/queues/tenants/schemas/proxies rather than resetting global state.

Never use a static mutable global `faultEnabled=true` in a shared application context. Test A turns it on and Test B sees the failure; even resetting in `@AfterEach` leaves a race window.

### Testcontainers with Proxies

Distinguish clearly:

- **Host port** used by the test JVM to call HTTP stubs.
- **Container network port/alias** used by a containerized app to reach dependencies.
- **Proxy port** inside Toxiproxy, if used.
- **Spring dynamic property** evaluated during context creation.

The actual connection path must match the fault direction. If the app runs inside Docker while WireMock runs on the host, `localhost` inside the container refers to the container itself, not the host. Use hostnames/ports provided by Testcontainers and verify from both sides.

## 19. Building Failure Oracles for Asynchronous Systems

Resilience flows often extend past the HTTP response: outbox publishers, retry schedulers, email notifications, object exports, and Kafka consumers. Asserting immediately when the controller returns 202 can be wrong because the job hasn't finished.

### Separate the Milestones

```text
Request accepted
    -> transaction committed
    -> outbox publisher scheduled
    -> broker accepted message
    -> consumer received message
    -> consumer DB commit
    -> ack/offset committed
    -> downstream side effect visible
```

Each milestone has its own oracle. `KafkaTemplate.send().get()` proves only producer send outcome, not consumer DB commit. `RabbitTemplate.convertAndSend()` does not prove queue consumer processing. `Future.get(timeout)` awaits the task result, not external work spawned asynchronously by that task.

Therefore:

- Use Awaitility, latches, or status APIs with timeouts to await terminal state.
- Query the DB using an independent connection/transaction when verifying commits.
- Match messages by `eventId`, never by total count in a shared topic/queue.
- During retries, distinguish **attempts** from **logical events**.
- After a failure test, publish a healthy event to verify the consumer still progresses.
- Never delete fixtures while a retry is waiting in backoff.

### Awaitility Assertion Example

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        // Real application repository; query by isolated run/job ID
        ExportJob job = exportJobRepository.findByJobId(jobId).orElseThrow();
        assertEquals("FAILED", job.getStatus());
        assertEquals("DEPENDENCY_UNAVAILABLE", job.getFailureReason());
    });
```

`ExportJob` and its repository represent illustrative application types. To avoid false positives, confirm `FAILED` came from the injected fault using logs/events/journals keyed by `jobId`, rather than relying on a single DB column.

## 20. Secondary Reactions: Retry, Circuit Breaker, and Fallback

A small fault can trigger cascading reactions:

```mermaid
flowchart LR
    F["Catalog returns 503"] --> R["Retry 3 attempts"]
    R --> CB["Breaker accumulates failures"]
    CB --> FB["Fallback or fail fast"]
    FB --> H["API response"]
    H --> OP["DB/outbox side effects"]
```

State clearly **which error is the cause**, **which behavior is the reaction mechanism**, and **which observation is the consequence**:

- Cause: Catalog returned 503 for `runId=it-13`.
- Reaction: client retried per policy; breaker transitioned to OPEN past threshold.
- Consequence: API returned 503 or degraded fallback; no successful enrollment/outbox created.
- Recovery: fault removed, breaker probes after OPEN duration, new requests work normally.

If the breaker was already OPEN before the test started, Catalog may receive **zero requests**. HTTP fault tests must therefore reset/confirm the breaker is CLOSED before starting, unless intentionally testing fail-fast when OPEN.

### Decorator Order Alters Evidence

```text
CircuitBreaker( Retry( HTTP call ) )
  -> breaker may count one logical request after all attempts

Retry( CircuitBreaker( HTTP call ) )
  -> breaker may count each attempt and open sooner
```

Spring Resilience4j AOP applies aspect order by version/configuration. Do not guess ordering from line order in source code. Collect **WireMock request count + `RetryRegistry` events + `CircuitBreakerRegistry` events** to prove real behavior. Filter registry metrics by instance name/ID and reset by owner rather than wiping metrics of unrelated tests.

### Fallbacks Must Not Hide Failures

A fallback always returning `200 OK` with default data can hide both injected faults and real bugs. When a fallback exists, tests must assert:

- The response marks substitute data, e.g., `source=CACHE` and `degraded=true`.
- No fallback executes for authorization or validation errors when forbidden by contract.
- Caches/prefixes are tenant-scoped so data never leaks from other tests.
- Metrics/logs still record the dependency failure.
- After recovery, the primary path resumes.

## 21. "Fail Closed" Principle When Fault Injection Fails to Engage

A fault test must never turn green if it cannot prove the fault was active. For instance, if a test targets 503 yet WireMock's journal records no matching request, the API may have returned 503 for an unrelated reason.

Treat **failure to inject the fault** as a setup error or inconclusive test failure—never a "pass":

- Creating Toxiproxy toxic fails → fail setup.
- Fault selector matches zero requests → fail assertion.
- App does not route through proxy → fail baseline/routing probe.
- Broker not ready before fault injection → fail precondition.
- Missing fixture or wrong tenant → fail preflight.
- Circuit breaker already OPEN before HTTP fault experiment → reset or isolate context per goal.
- Test loses cleanup permissions → fail and name the resource; never swallow to keep the suite green.

An overly wide fault must also fail the test: if the concurrent control request also receives 503, the blast radius requirement was violated.

## 22. Triage Process for Flaky Fault Tests

When a test passes alone but fails in the full suite:

1. Record `runId`, test name, worker/shard, Spring context ID, and dependency endpoint (masking sensitive values).
2. Verify fault config targeted the right resource at the right time.
3. Inspect the request journal/consumer metadata: did the target actually reach the injection point?
4. Check whether unrelated requests accidentally hit the fault.
5. Inspect exception chains and HTTP client/broker/DB logs at the timestamp of failure.
6. Compare retry counts, breaker states, and running background tasks.
7. Query side effects independently by fixture ID to see what committed.
8. Check cleanup: lingering toxics, unreset stubs, deleted shared schemas/queues, stopped containers, or context caches holding stale endpoints.
9. Re-run under CI concurrency with isolated resources; never add `Thread.sleep` to mask races.
10. Produce a short timeline showing **cause → response → side effect → recovery** backed by evidence.

Symptom table:

| Symptom | Common Likelihood | First Check |
| --- | --- | --- |
| Target gets 503, control also gets 503 | Wildcard stub/shared proxy or real dependency broken | WireMock mappings, proxy ownership |
| API 503 yet WireMock sees no request | Circuit OPEN, pre-client failure, wrong URL | Circuit state, app logs, dynamic property |
| Timeouts continue after fault removal | Background retries still running, pool exhausted | Thread pool, pending futures, retry scheduler |
| Later test gets unexplained 503 | Leftover stub/toxic | Per-test cleanup, shared state |
| DB row exists despite HTTP error | Server committed before response was lost | Transaction timeline, idempotency key |
| No message yet DB row exists | Outbox publisher didn't run or broker failed | Outbox status, producer callback, consumer |
| Another test's Kafka event appears | Shared group/topic/offset | `eventId`, group ID, topic namespace |
| Passes solo, fails in parallel | Resource collision or ordering dependency | JUnit parallel config, shared context |
| Toxiproxy fault changes nothing | Client bypasses proxy | Proxy port, routes, packet/journal |
| Fault stays active too long | Cleanup skipped when assertion threw | `finally`/`AutoCloseable`, process lifecycle |
| Broken distributed trace | Missing context propagation | `traceparent`, span parent/link |
| Cannot pinpoint root cause | Asserted API status only, no evidence | Journal + exceptions + DB oracle |

## 23. Lab: Isolating Catalog Faults in the Enrollment Flow

### Context

`Enrollment API` calls `Catalog API` to verify course registration is open, then writes to PostgreSQL and creates an outbox event for Kafka. The suite runs in parallel with export/notification tests in CI. Your task is to test Catalog fault tolerance **for a single request**, keep other operations healthy, and collect full attribution evidence.

### Steps

1. Set up a Spring Boot integration test with `EnrollmentController`, `EnrollmentService`, and a real database via `PostgreSQLContainer` where commit verification is needed.
2. Start a dedicated `WireMockServer` (dynamic port) for Catalog and inject its URL via `@DynamicPropertySource`.
3. Generate dedicated `runId`, `requestId`, `tenantId`, `courseId`, and `enrollmentId` per test.
4. Establish baseline: Catalog returns 200 for the healthy course, API works, DB fixture is valid.
5. Stub the fault **only** for `GET /catalog/courses/<faultCourseId>` + header `X-Test-Run`.
6. Call the enrollment API with the faulted course; capture HTTP response and exception/trace.
7. Assert WireMock received the exact attempt count matching the retry policy.
8. Query PostgreSQL by request/enrollment ID and verify no "succeeded" enrollment/outbox exists if contract forbids enrolling when Catalog fails.
9. Concurrently send another request with the healthy course and verify accurate response + row/outbox unaffected by the fault.
10. Reset the fault, await any pending retries/jobs, and confirm new requests succeed.
11. Intentionally throw an exception mid-test to confirm cleanup runs via `finally` or JUnit lifecycle hooks.
12. Run two test methods or CI shards in parallel; refine namespace/registry allocation if collisions appear.
13. If testing real network faults, place an isolated Toxiproxy in front of the test's Catalog client and confirm routing via baseline.
14. Include at least the fault timeline, journal, error class, trace ID, and DB assertions in failure reports.

### Given–When–Then Matrix

| Given | When | Then |
| --- | --- | --- |
| Catalog healthy, no fault injected | Call healthy course | 200 and accurate data |
| 503 stub matching only `faultCourseId`/`runId` | Call faulted course | Contract error, N attempts, no invalid side effects |
| Fault stub active | Call healthy course | 200; fault does not spill over |
| Caller retries POST after lost response | Send same idempotency key | No duplicate enrollment/outbox |
| Unreset breaker already OPEN | Start HTTP experiment | Preflight fails/resets, never conclude from fake 503 |
| Toxic on dedicated proxy | Call through proxy | Right error kind; off-proxy requests stay healthy |
| Worker retrying | Begin cleanup | Await/cancel cleanly, no data leaks into next test |
| Fault handler throws | Test enters `finally` | Fault removed, control probe recovers |
| Failing event consumed | Send healthy event after | Retry/DLT works and healthy event progresses |
| Spring context cache points to stopped server | Run next test class | No stale URL; context/resources synchronized |

### Self-Assessment Questions

1. Beyond the number of faulted services, what are the axes of blast radius?
2. Why is `get(anyUrl())` in WireMock usually dangerous in parallel suites?
3. How do you tell an API 503 caused by Catalog returning 503 apart from one caused by an already-OPEN circuit breaker?
4. Why keep a control request healthy while a fault is active?
5. Why must timeout tests verify the HTTP client actually traverses the faulted route?
6. Does removing a toxic guarantee all retries and background jobs have finished?
7. Why does rolling back a DB transaction not retract already-sent messages?
8. How do shared Kafka group IDs/topics cause cross-test interference?
9. What does `@DirtiesContext` solve, and which external non-Spring state does it leave behind?
10. For what reasons can an exception-only assertion produce a false green?
11. If a server commits a POST then loses the response, what must be checked before retrying?
12. Why use a stable `eventId` instead of `traceId` as a deduplication key?
13. Which three layers of evidence are needed to trace root cause?
14. When CI is hard-killed, what prevents fault state from persisting?
15. When is stopping an entire broker container truly justified, and who owns doing so?

## 24. Pre-Merge Test Checklist

- [ ] Fault defines hypothesis, boundary, selector, owner, duration, and stop condition.
- [ ] Every manipulated resource is owned by the test or suite.
- [ ] No faults injected into shared services/staging/brokers/databases outside agreed scope.
- [ ] Dedicated run ID, business ID, event ID, and isolated fixtures used.
- [ ] Healthy baseline before fault and control request during active fault.
- [ ] Fault verified active; test fails if selector matches nothing.
- [ ] App genuinely routes to the faulted endpoint/proxy.
- [ ] HTTP stubs match exact method, path, and required conditions.
- [ ] No wildcard stubs or killing shared resources when testing a single request.
- [ ] Retries, breakers, timeouts, and fallbacks observed at both policy and HTTP journal layers.
- [ ] Root exception, request count, and business outcomes checked, not HTTP status alone.
- [ ] DB/outbox/broker queried after commit by isolated ID within a bounded timeout.
- [ ] Impact on healthy requests and post-cleanup recovery verified.
- [ ] Toxics, stubs, breaker state, and consumers have explicit reset/removal lifecycles.
- [ ] Cleanup runs on assertion/exception failure without hiding the original error.
- [ ] Spring TestContext caching aligns with container, server, and connection lifecycles.
- [ ] Under parallel runs, no test resets or stops another test's resources.
- [ ] Traces/logs/metrics have clear correlation without exposing tokens or learner data.
- [ ] Tests do not rely on fixed sleeps or tight CI wall-clock thresholds.
- [ ] Resource TTL/teardown exists in case the process is killed.
- [ ] Failure reports distinguish **injected faults** from **pre-existing system errors**.

## 25. Summary

Intentional fault injection produces reliable evidence only when **the fault is confined to the target boundary** and sufficient telemetry exists to attribute the cause. An HTTP 503, timeout, or broker disconnect is the experiment's *stimulus*; attempt counts, breaker states, responses, DB commits, and message deliveries reveal how the system actually reacted. Healthy control paths and recovery probes expose overly broad injections or lingering state.

In integration tests using JUnit, Spring TestContext, Testcontainers, databases, messaging, and external dependencies, assign isolated namespaces, place faults close to the behavior under test, await async states at true milestones, gather evidence by request/job/event ID, and clean up by owner even when tests fail. Then CI failures have **controlled blast radius, explainable root cause, and verifiable business outcomes**, instead of triggering random failures across unrelated tests.
