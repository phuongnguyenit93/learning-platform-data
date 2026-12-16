# Testing Timeouts, Retries, Circuit Breakers, and Fallbacks

## 1. Why Does an Integration Test Need Intentional Fault Simulation?

A learner clicks **Enroll** on a learning platform. The API writes the enrollment record to PostgreSQL, calls the course catalog service to check registration status, and then emits an event for the notification service. In a real environment, the catalog service can be slow, return HTTP 503, refuse connections, or drop the connection mid-flight. A test covering only the happy path will miss bugs such as:

- The API hangs because the HTTP client lacks an appropriate timeout.
- A transiently failing request is retried too many times, overloading the dependency further.
- Resending an enrollment command creates two records or emits two notifications.
- The circuit breaker is open, yet the service keeps calling the dependency because annotations bypass the Spring proxy.
- A fallback returns default data that looks like real data, hiding errors and leading to wrong business decisions.
- The test calls a mocked method directly, bypassing HTTP transport, timeout settings, Spring AOP, transactions, and real circuit breaker state.
- The suite passes when run in isolation but becomes flaky in CI because breaker state, stubs, fixtures, and thread pools are shared.

This lesson is part of the **Errors and Resilience** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module teaches how to design **integration tests across APIs, services, databases, messaging, and external dependencies** using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation toward a stable CI suite.

The focus is not merely verifying that a method carries `@Retry` or `@CircuitBreaker` annotations, but proving that **the system enforces the contract when a dependency fails**: when waiting stops, how many calls occur, breaker state transitions, client responses, data consistency, and side effects.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish connect timeout, read timeout, overall call timeout, and business deadline.
2. Determine which failures are retryable; estimate total duration, backoff, and load amplification.
3. Verify circuit breaker transitions `CLOSED → OPEN → HALF_OPEN`.
4. Design bounded fallbacks that preserve degraded signals and do not mask security or business errors.
5. Build integration tests over controlled HTTP stubs using WireMock, Spring Boot, JUnit, and Resilience4j.
6. Observe actual request counts, HTTP outcomes, DB rows, and published messages.
7. Reproduce hard failure scenarios: partial success, retry after commit, concurrency, shared breakers, and dependency recovery.
8. Isolate time, configuration, breaker state, and fixtures so tests remain stable in CI.

## 2. Four Mechanisms Solving Four Different Problems

| Mechanism | Question It Solves | Observable Output | Common Mistake |
| --- | --- | --- | --- |
| **Timeout** | How long at most should we wait for the dependency? | Operation ends or errors within deadline | Setting a timeout only on a `Future` without bounding socket/I/O |
| **Retry** | Which errors can be retried and how many times at most? | Attempt count, backoff, final result or error | Retrying every exception, including validation errors or non-idempotent writes |
| **Circuit breaker** | The dependency is failing continuously—should we pause calling it? | `CLOSED`, `OPEN`, `HALF_OPEN` states and blocked calls | Sharing one breaker across unrelated dependencies or leaking state across tests |
| **Fallback** | When the primary path is unavailable, what safe alternative exists? | Cached data flagged degraded, controlled error, or another defined response | Returning fake data as authoritative and corrupting business logic |

These mechanisms can be combined, but **nesting order (outer vs. inner) changes the outcome**. For example, a breaker outside retry may record one failed logical call after three attempts; a breaker inside retry may record each attempt individually. Tests must therefore define *what constitutes one call* under the active aspect/decorator configuration and assert the actual invocation count.

```mermaid
flowchart TD
    A["Enrollment API"] --> B["Resilience policy"]
    B --> C{"Circuit allows call?"}
    C -->|No: OPEN| G["Fallback or controlled error"]
    C -->|Yes| D["HTTP client with timeout"]
    D --> E{"Dependency returns result?"}
    E -->|Yes| F["Process result"]
    E -->|Retryable error| R{"Attempts and deadline remaining?"}
    E -->|Non-retryable error| G
    R -->|Yes| D
    R -->|No| G
```

The diagram illustrates only the business decision flow. In a real application, retry and circuit breaker wrappers may be ordered differently; verify with integration tests rather than guessing from annotation names.

## 3. Define the Contract Before Writing Tests

For each dependency, document explicitly:

| Decision | Example for Course Catalog Service |
| --- | --- |
| Operation | `GET /catalog/courses/{id}/title` |
| Operation type | Read-only, safe to retry |
| Connect timeout | 200 ms in test environment |
| Read timeout | 200 ms in test environment |
| Retryable errors | Network I/O timeout, HTTP 502/503/504 per policy |
| Non-retryable errors | 400, 401, 403, 404; schema or invalid data errors |
| Retry budget | Maximum 3 attempts **including the initial call** |
| Backoff | 50 ms for tests; production may use exponential + jitter |
| Breaker | Opens if failure rate reaches threshold after at least N calls |
| Fallback | Return cached value *marked stale*, or return 503; never invent course status |
| Side effects | GET creates no enrollment or notification |
| Observables | HTTP status, WireMock call count, breaker state, audit/metrics, DB |

Do not start with "test retrying three times" before specifying **which errors are retried**. A 404 exception may indicate the course does not exist, and retrying only adds load. Likewise, an HTTP 500 from a POST operation might occur **after the server already committed**, so immediate retry risks duplicating side effects.

In testing, separate three observation levels:

1. **Policy:** attempt count, retry events, breaker state, fallback reason.
2. **Boundary:** actual HTTP requests reaching the stub, wait duration, headers/correlation ID, transactions, and messages.
3. **Business oracle:** response returned to the client, database records, event/notification counts, and idempotency.

## 4. Timeouts: Know Which Layer You Are Bounding

An HTTP operation involves multiple wait intervals:

- **Connect timeout:** limit on establishing the TCP/TLS connection (client-dependent).
- **Read/response timeout:** limit on waiting for data or response; specifics depend on the HTTP client.
- **Connection-pool acquisition timeout:** waiting to borrow a connection from the pool.
- **Call timeout / overall deadline:** limit on the entire operation, potentially spanning retries and backoff.
- **Server-side timeout:** the server aborts or returns an error because processing took too long.
- **Business deadline:** after a given cutoff, the business flow must conclude `FAILED` or `PENDING`, even if background work continues.

**Crucial distinction:** calling `future.get(250, MILLISECONDS)` bounds only how long the calling thread waits on the `Future`. It **does not guarantee** that the HTTP socket or background task stopped. If downstream keeps processing, it may still write to the DB or emit messages after the caller returned a timeout.

### Calculating Retry Timing

Suppose maximum 3 attempts, each with a 200 ms read timeout and 50 ms backoff between attempts. Ignoring connect/DNS, scheduling, and other delays:

```text
Approximate maximum = 3 × 200 ms + 2 × 50 ms = 700 ms
```

Actual elapsed time can be longer due to connect timeout, decoding, pool wait, application processing, and jitter. If the API SLA is 500 ms, the policy combination above can breach the SLA. You need an **overall call deadline** and per-attempt budget allocation. An external `TimeLimiter` or wrapper timeout does not automatically interrupt all ongoing I/O; combine transport-level timeouts with verified cancellation.

### Timeout Cases to Test

| Scenario | Fault Injection | What to Verify |
| --- | --- | --- |
| Cannot connect | Closed port, proxy refuses connection | Connect bound works and error is mapped properly |
| Connected but slow response | Stub delay longer than read timeout | Client stops waiting, retries if policy allows |
| Fast headers, slow body | Stub/proxy throttles body/stream | Read timeout triggers in the phase requiring protection |
| Multiple retry attempts | 2 slow responses then 3rd succeeds | Total duration and request count match contract |
| Overall deadline exhausted | Several slow attempts exceed budget | No new retry starts after deadline |
| Caller already timed out | Server finishes late | Do not assume cancellation rolled back side effects |

For timing tests, prefer **oracles on exceptions, state, call counts, and deadlines with margin**. Do not assert an exact "200 ms" on CI because thread scheduling and machine load fluctuate.

## 5. Retry: Error Classification and Controlling Side Effects

Resilience retries help with **transient** faults like 503 or socket timeouts. But retries cannot fix invalid data or broken configuration.

### Retry Decision Table

| Dependency Outcome | Retry by Default? | Notes |
| --- | --- | --- |
| HTTP 503 / 502 / 504 | Possible | Up to budget; honor `Retry-After` if policy supports it |
| Read/connect timeout | Possible | Unknown whether the server processed the request |
| HTTP 429 | Policy-dependent | Back off per quota signal; avoid retry storms |
| HTTP 400/422 | No | Request must be fixed |
| HTTP 401/403 | No | Authentication or authorization issue |
| HTTP 404 | Usually no | Exception if contract defines eventual consistency |
| Deserialization/schema mismatch | No | Resending the exact same payload rarely helps |
| Business conflict 409 | Contract-dependent | May reconcile idempotency instead of blind retry |
| DB write committed but response lost | Safe only with dedup/idempotency | "Timeout" does not prove the server failed |

**Attempt count** usually includes the initial call: `maxAttempts=3` means at most three total requests, not three retries after the first call. Always verify exact semantics for your library and version.

### Idempotency for Write Operations

An integration test can send the same `Idempotency-Key` on two POST calls, verifying the server handles duplicates per policy. For example:

```text
POST /enrollments
Idempotency-Key: enroll-unique-test-17
Body: { "studentId": "s-17", "courseId": "c-42" }

Server committed enrollment but response timed out.
Client retries with the same idempotency key.
Server returns the already-processed result / equivalent state,
without creating a second enrollment or message.
```

An idempotency key must be tied to the operation, scoped (tenant/user), bounded by TTL, and backed by durable result storage. Generating a new UUID on each retry **does not** provide idempotency; it causes the server to treat each attempt as a distinct request.

### Backoff and Jitter

Immediate retries from thousands of clients amplify load on a struggling service. Common strategies:

- Fixed delay: simple for tests verifying call counts.
- Exponential backoff: wait longer on each subsequent attempt.
- Jitter: adds randomness so clients do not synchronize.
- Retry budget: caps attempt count or total time, including connect/read timeouts.
- Respect `Retry-After`: requires a client/policy capable of reading the header; do not assume libraries apply it automatically.

In CI, prefer short backoffs configured via test properties and assert call counts rather than exact timing. If a test must verify jitter, inject a controllable random source or scheduler.

## 6. Circuit Breaker: Test the State Machine, Not Just Exceptions

Circuit breakers typically have these core states:

- **CLOSED:** allows calls through, recording outcomes in a statistical window.
- **OPEN:** blocks new calls, failing fast with an error such as `CallNotPermittedException`; does not call the dependency.
- **HALF_OPEN:** after the policy wait duration, allows a limited number of probe calls to evaluate recovery.
- Some libraries also support special states such as `DISABLED` or `FORCED_OPEN`, depending on configuration.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Sufficient calls and failure/slow rate exceeds threshold
    OPEN --> HALF_OPEN: Wait duration elapsed, trial call arrives
    HALF_OPEN --> CLOSED: Probe calls meet recovery criteria
    HALF_OPEN --> OPEN: Probe calls fail
```

Opening criteria typically depend on `minimumNumberOfCalls`, `slidingWindowSize`, window type, and `failureRateThreshold`. For example, a window of 2 calls, minimum 2 calls, 50% threshold: after 2 failures, the breaker opens. The 3rd call is not sent upstream.

**Cases to understand clearly:**

- 4xx errors, validation exceptions, and slow calls can be configured to count differently.
- Breakers operate on **named instances**; multiple beans/methods sharing a name share state within an application context.
- Depending on whether retry wraps the breaker or vice versa, calls counted in the window need not equal HTTP attempts.
- When OPEN, a fallback may run while the upstream receives **zero requests**.
- Transition to HALF_OPEN may depend on when a trial call arrives or on automatic state transition settings. Do not rely on unconditional `Thread.sleep` waits.
- If a breaker retains state from a previous test, the next test may fail on its first call; reset via the registry or isolate contexts.

### Breaker Test Matrix

| Test | Given | When | Then |
| --- | --- | --- | --- |
| Closed | Fresh/reset breaker | Upstream 200 | Request reaches upstream; state CLOSED |
| Failure accumulation | Upstream 503 | Enough failures occur | State OPEN per threshold |
| Fail fast | State OPEN | Subsequent call | `CallNotPermittedException` or fallback; **no extra HTTP request** |
| Recovery | OPEN wait duration elapsed | Trial call succeeds | HALF_OPEN then CLOSED once enough samples pass |
| Reopen | HALF_OPEN | Trial call fails | Returns to OPEN |
| Ignored exception | Configured to ignore 404 | Upstream 404 | Failure rate excludes 404 per policy |
| Concurrency | Multiple parallel requests | State changes mid-flight | Stays within permitted semantics; side effects accurate |
| Isolation | Two tests sharing registry | Second test starts | No unintended inherited state |

## 7. Fallback: Alternatives Must Be Governed by Contract

Not every error has a safe fallback. For example:

- Viewing a course title: returning a cached title with `stale=true` may be acceptable.
- Viewing recommended courses: returning an empty list with a degraded flag may be acceptable if the UI supports it.
- Enrolling, paying, issuing certificates: must never fake success if the primary transaction failed.
- Authorization checks: **never** fall back to "allow" when the auth dependency fails.

A response clearly indicating the data source:

```json
{
  "courseId": "c-42",
  "title": "Latest cached title",
  "source": "CACHE",
  "degraded": true
}
```

If no reliable cache exists, a controlled error such as 503 is more accurate than a fabricated title. Beyond the returned payload, fallbacks should emit bounded metrics/logs with a correlation ID so operations notice the service degradation.

### What Tests Must Verify

1. Fallback runs **only** for exceptions or breaker states allowed by the contract.
2. No unrelated side effects or cross-tenant/user leakage occur.
3. The result distinguishes cached from live data; HTTP status/headers/body match contract.
4. 400/401/403/404 errors are not silently turned into "success" unless the product contract explicitly specifies it.
5. When upstream recovers, the system returns to the primary path rather than serving cache forever.
6. If the fallback itself fails, the application handles the failure cleanly without hiding the original stack trace from observability.

**Do not** write a fallback method catching every `Throwable` and returning an empty value as a valid outcome; programming bugs, authorization failures, and infrastructure outages have distinct semantics.

## 8. Tools: Enforcing Real Policies and Controlling Dependencies

Tests must balance realism and stability:

| Tool / Boundary | What It Verifies | Limitations |
| --- | --- | --- |
| **JUnit 5 + SpringBootTest** | Bean wiring, AOP, config, controller/service/DB | Context startup time |
| **WireMock** | HTTP 200/4xx/5xx, delays, response sequences, request count, headers | Does not fully replace real network |
| **Resilience4j** | Retry/CircuitBreaker/TimeLimiter/Bulkhead/fallback state | Annotations require AOP dependency and proxy invocation |
| **Testcontainers** | PostgreSQL, Kafka/RabbitMQ, containerized dependencies | Startup and Docker readiness must be managed |
| **Toxiproxy** | Latency, connection cuts, bandwidth loss between app and upstream | Client must route through proxy; toxics must be managed |
| **Awaitility / Future timeout** | Synchronize test with async outcomes within a deadline | Test timeout does not replace client timeout |
| **Metric/tracing exporter test** | Error rate, attempts, breaker events, correlation ID | Registry/exporter must be isolated and filtered per test |

For HTTP dependencies, a **WireMockServer on a dynamic port** is usually sufficient for retries, status codes, and read timeouts. For transport-level network faults, add Toxiproxy/Testcontainers. For DB rollbacks, message retries, or async jobs, run real containers at those boundaries.

You do not need to spin up the entire production infrastructure for every test. Choose the boundary matching the behavior under test, and state clearly what was simulated.

## 9. End-to-End Example with Spring Boot, Resilience4j, and WireMock

The following examples illustrate an external catalog service. They assume **Java 17+, Spring Boot 3.x, Spring Framework 6.x, JUnit Jupiter, Spring AOP, Resilience4j Spring Boot integration, and WireMock** at compatible versions. Dependency names and APIs may vary across major versions; match your project's versions. Place classes under the same application package so Spring component scanning discovers them.

### 9.1. Spring RestClient Making Real HTTP Calls

```java
package example.integration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CatalogHttpClient {

    private final RestClient restClient;

    public CatalogHttpClient(
            @Value("${app.catalog.base-url}") String baseUrl) {

        var requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(200);
        requestFactory.setReadTimeout(200);

        this.restClient = RestClient.builder()
                .baseUrl(baseUrl)
                .requestFactory(requestFactory)
                .build();
    }

    public String fetchTitle(String courseId) {
        return restClient.get()
                .uri("/catalog/courses/{id}/title", courseId)
                .retrieve()
                .body(String.class);
    }
}
```

When WireMock returns 503, `retrieve()` can throw `HttpServerErrorException`. When the HTTP response is delayed beyond the read timeout, Spring typically maps the error to `ResourceAccessException` with an I/O cause. Each test method should check the exact exception thrown by the client version in use.

The 200 ms value serves only for this test example. Production must choose timeouts based on SLOs, dependency characteristics, and the overall request budget. Tests should use the dynamic endpoint/port provided by WireMock.

### 9.2. Separate Policies Make Tests Easy to Pinpoint

```java
package example.integration;

import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

@Service
public class CatalogGateway {

    private final CatalogHttpClient http;

    public CatalogGateway(CatalogHttpClient http) {
        this.http = http;
    }

    // Baseline path: used directly to test transport timeouts.
    public String rawTitle(String courseId) {
        return http.fetchTitle(courseId);
    }

    @Retry(name = "catalogRetry")
    public String titleWithRetry(String courseId) {
        return http.fetchTitle(courseId);
    }

    @CircuitBreaker(name = "catalogBreaker")
    public String titleWithBreaker(String courseId) {
        return http.fetchTitle(courseId);
    }

    @CircuitBreaker(name = "catalogBreaker", fallbackMethod = "cachedFallback")
    public CourseTitleView titleWithFallback(String courseId) {
        return new CourseTitleView(
                courseId, http.fetchTitle(courseId), "REMOTE", false);
    }

    // Illustrative contract: degrade only on dependency/breaker errors.
    public CourseTitleView cachedFallback(
            String courseId, RuntimeException failure) {

        if (!(failure instanceof HttpServerErrorException
                || failure instanceof ResourceAccessException
                || failure instanceof CallNotPermittedException)) {
            throw failure;
        }

        // In a real app, replace with a tenant-scoped cache with TTL.
        return new CourseTitleView(
                courseId, "Latest cached title", "CACHE", true);
    }
}
```

```java
package example.integration;

public record CourseTitleView(
        String courseId,
        String title,
        String source,
        boolean degraded) {}
```

In this example, each method isolates **one policy**. When combining policies in production, verify aspect/annotation ordering and fallback signatures. Annotated methods must be invoked through the **injected Spring proxy**, not via `this.titleWithRetry(...)` inside the same bean under standard proxy AOP.

The sample fallback does not actually read a cache; in production, back it with a verified cache/repository, versioning, and TTL. If no valid fallback data exists, return an error rather than fabricating a title.

### 9.3. Configuring Test Policies with YAML

```yaml
# Example configuration for the test profile; do not apply directly to production
resilience4j:
  retry:
    instances:
      catalogRetry:
        maxAttempts: 3
        waitDuration: 50ms
        retryExceptions:
          - org.springframework.web.client.HttpServerErrorException
          - org.springframework.web.client.ResourceAccessException

  circuitbreaker:
    instances:
      catalogBreaker:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 2
        minimumNumberOfCalls: 2
        failureRateThreshold: 50
        waitDurationInOpenState: 30s
        permittedNumberOfCallsInHalfOpenState: 1
```

**Regarding 5xx:** the configuration above illustrates `HttpServerErrorException` thrown by `RestClient` for 5xx responses. If your client uses a different exception type, update `retryExceptions` or a custom predicate; never assume all HTTP clients throw the same exception class. To selectively retry HTTP 429/503 or honor `Retry-After`, design and test a dedicated policy.

The Spring AOP starter/integration must be present for annotations to take effect. The simplest verification is asserting the HTTP request count: if `maxAttempts: 3` produces only one request on 503, inspect the proxy, configuration, and exception classification.

## 10. Integration Test for Retry over Real WireMock HTTP

Place the test class in a package scanned by Spring Boot test; `CatalogGateway` and `CatalogHttpClient` are the application beans defined above. This test starts a WireMock server on a random port and injects the URL via `@DynamicPropertySource` **before Spring creates the HTTP client**.

```java
package example.integration;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;

@SpringBootTest(properties = {
        "resilience4j.retry.instances.catalogRetry.maxAttempts=3",
        "resilience4j.retry.instances.catalogRetry.waitDuration=50ms",
        "resilience4j.retry.instances.catalogRetry.retryExceptions[0]="
                + "org.springframework.web.client.HttpServerErrorException",
        "resilience4j.retry.instances.catalogRetry.retryExceptions[1]="
                + "org.springframework.web.client.ResourceAccessException",
        "resilience4j.circuitbreaker.instances.catalogBreaker.slidingWindowType=COUNT_BASED",
        "resilience4j.circuitbreaker.instances.catalogBreaker.slidingWindowSize=2",
        "resilience4j.circuitbreaker.instances.catalogBreaker.minimumNumberOfCalls=2",
        "resilience4j.circuitbreaker.instances.catalogBreaker.failureRateThreshold=50",
        "resilience4j.circuitbreaker.instances.catalogBreaker.waitDurationInOpenState=30s"
})
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class CatalogResilienceIT {

    private static final WireMockServer BACKEND =
            new WireMockServer(options().dynamicPort());

    static {
        BACKEND.start();
    }

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("app.catalog.base-url", BACKEND::baseUrl);
    }

    @Autowired
    CatalogGateway gateway;

    @Autowired
    CircuitBreakerRegistry breakerRegistry;

    @BeforeEach
    void resetDependencyAndPolicy() {
        BACKEND.resetAll();
        breakerRegistry.circuitBreaker("catalogBreaker").reset();
    }

    @AfterAll
    static void stopBackend() {
        BACKEND.stop();
    }

    @Test
    void retries503ExactlyThreeTotalAttempts() {
        BACKEND.stubFor(
                get(urlEqualTo("/catalog/courses/c-42/title"))
                .willReturn(aResponse().withStatus(503)));

        assertThrows(HttpServerErrorException.class,
                () -> gateway.titleWithRetry("c-42"));

        BACKEND.verify(3,
                getRequestedFor(
                    urlEqualTo("/catalog/courses/c-42/title")));
    }

    @Test
    void circuitOpensAndBlocksTheThirdCall() {
        String url = "/catalog/courses/c-42/title";

        BACKEND.stubFor(get(urlEqualTo(url))
                .willReturn(aResponse().withStatus(503)));

        assertThrows(HttpServerErrorException.class,
                () -> gateway.titleWithBreaker("c-42"));
        assertThrows(HttpServerErrorException.class,
                () -> gateway.titleWithBreaker("c-42"));

        CircuitBreaker breaker =
                breakerRegistry.circuitBreaker("catalogBreaker");

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        assertThrows(CallNotPermittedException.class,
                () -> gateway.titleWithBreaker("c-42"));

        // Third call is blocked in-app; upstream receives only 2 requests.
        BACKEND.verify(2, getRequestedFor(urlEqualTo(url)));
    }

    @Test
    void timeoutFailsWithinTheConfiguredReadBoundary() {
        String url = "/catalog/courses/slow/title";

        BACKEND.stubFor(get(urlEqualTo(url))
                .willReturn(aResponse()
                    .withFixedDelay(900)
                    .withStatus(200)
                    .withBody("Too late")));

        assertThrows(ResourceAccessException.class,
                () -> gateway.rawTitle("slow"));

        BACKEND.verify(1, getRequestedFor(urlEqualTo(url)));
    }
}
```

The test uses **a single WireMockServer on a dynamic port** scoped to the class lifecycle. `@DirtiesContext(AFTER_CLASS)` prevents caching a Spring context whose HTTP client points to a stopped server. In production codebases, retry/breaker configuration belongs in a test profile or application config rather than inline test properties; inlining properties here keeps the example self-contained.

**Oracle explanation:**

- 503 retry: verifies the final exception and **3 HTTP requests**, not just that `@Retry` is present.
- Circuit breaker: reset before the test, two 503s transition state to `OPEN`, the third request fails fast and **does not** hit WireMock.
- Timeout: upstream delays the response by 900 ms; the 200 ms RestClient read timeout fails the call at the transport layer.
- Dynamic property: the HTTP client uses WireMock's dynamic port, avoiding hardcoded `localhost:8080` or real servers.

This example assumes methods in the class do not execute in parallel since they share WireMock and the breaker. If JUnit method-level parallelism is enabled, provision per-test stubs/servers/registries or synchronize resource isolation; do not rely on `@BeforeEach resetAll()` to guard global state across concurrent methods.

### Stability of Timeout Tests

The injected fault delay should be **significantly larger** than the client timeout (900 ms vs. 200 ms) to avoid races near the threshold. If CI is heavily loaded, widen the gap or record the exception cause, rather than raising timeouts indefinitely to "fix" flakiness. In some clients, socket timeouts may be wrapped in another exception type; verify against the actual library.

Do not assert that the test completes in exactly 200 ms: the Java scheduler, HTTP connection setup, server queue, and GC make wall-clock test duration differ from the configured timeout.

## 11. Testing Recovery on Retry: Fail Twice, Then Succeed

A proper retry policy must prove both **rejecting/giving up on failures** and **recovering from transient errors**.

WireMock supports scenarios to change responses across sequential calls. Example:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

String url = "/catalog/courses/c-42/title";

BACKEND.stubFor(get(urlEqualTo(url))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs(STARTED)
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("FAILED_ONCE"));

BACKEND.stubFor(get(urlEqualTo(url))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs("FAILED_ONCE")
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("READY"));

BACKEND.stubFor(get(urlEqualTo(url))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs("READY")
        .willReturn(aResponse().withStatus(200)
                .withBody("Distributed Systems")));

assertEquals("Distributed Systems", gateway.titleWithRetry("c-42"));
BACKEND.verify(3, getRequestedFor(urlEqualTo(url)));
```

This snippet is a **test body** using the `BACKEND`/`gateway` fixture from section 10. Reset scenarios before each test so request counts and states do not leak.

Useful additional instrumentation: `RetryRegistry`/event publisher/metrics confirm exactly two retries and one successful call. Test-specific event listeners must follow proper lifecycle/cleanup; do not register duplicate listeners on a shared registry causing later tests to fire events twice.

Another test must verify **404 is not retried**: upstream returns 404, the gateway throws `HttpClientErrorException.NotFound`, and WireMock observes exactly **1 request**, matching the retry configuration targeting only `HttpServerErrorException` and `ResourceAccessException`.

## 12. Half-Open and Recovery: Test the Transition Back to CLOSED

A breaker test is incomplete if it stops after verifying OPEN. A resilient system must probe upstream and reopen traffic when the dependency becomes healthy.

Given–When–Then steps:

1. Given the breaker is CLOSED, upstream returns enough failures to trip the breaker to OPEN.
2. When called again while OPEN, the gateway fails fast and WireMock's request count does not increase.
3. Given the configured HALF_OPEN wait time has elapsed, upstream begins returning 200.
4. When probe calls up to the permitted count are made, requests pass through.
5. Then the breaker returns to CLOSED per policy, and subsequent requests are served normally.

Illustrative example with `CircuitBreakerRegistry`:

```java
CircuitBreaker breaker =
        breakerRegistry.circuitBreaker("catalogBreaker");

assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

// Transitioning directly in a narrow test can verify probe-allowance
// logic, but it does NOT prove the wait duration policy.
breaker.transitionToHalfOpenState();

assertEquals(CircuitBreaker.State.HALF_OPEN, breaker.getState());

// Stub upstream 200, invoke gateway via Spring proxy;
// if configured for 1 successful probe, the breaker transitions to CLOSED.
```

**Distinguish two test styles:**

- **State-machine test:** trigger state transitions directly to verify allow/block/probe behavior quickly without wall-clock dependency.
- **Time-policy integration test:** keep a real `waitDurationInOpenState`, wait using bounded conditions/timeouts, and verify the breaker permits probes only after the wait elapses. If the library supports a controllable clock/scheduler, prefer that. Never use a manual state transition to claim automatic wait-duration correctness.

A breaker configured with a long production OPEN duration should not force CI tests to sleep for tens of seconds; override it in the test context. Still, test at least one scenario verifying time-based transition without manual state overrides.

## 13. Testing Fallbacks: Degraded Success Without Masking Errors

For `CatalogGateway.titleWithFallback`, we can test:

```java
@Test
void returnsExplicitDegradedResultWhenUpstreamFails() {
    BACKEND.stubFor(get(urlEqualTo("/catalog/courses/c-42/title"))
            .willReturn(aResponse().withStatus(503)));

    CourseTitleView result = gateway.titleWithFallback("c-42");

    assertEquals("c-42", result.courseId());
    assertEquals("CACHE", result.source());
    assertTrue(result.degraded());
    assertNotNull(result.title());

    BACKEND.verify(1, getRequestedFor(
            urlEqualTo("/catalog/courses/c-42/title")));
}
```

The sample fallback returns a placeholder; in a real application, assert the exact cache entry by `tenantId`, `courseId`, and timestamp/TTL. If the cache misses, assert the exception or HTTP 503 per contract.

An important negative test:

```java
@Test
void doesNotUseFallbackForNotFound() {
    BACKEND.stubFor(get(urlEqualTo("/catalog/courses/missing/title"))
            .willReturn(aResponse().withStatus(404)));

    assertThrows(org.springframework.web.client.HttpClientErrorException.NotFound.class,
            () -> gateway.titleWithFallback("missing"));

    BACKEND.verify(1, getRequestedFor(
            urlEqualTo("/catalog/courses/missing/title")));
}
```

The fallback method rethrows runtime exceptions outside the dependency-degradation scope, ensuring **404 is not turned into a fake title**. This test requires the breaker registry to be reset beforehand so the call actually reaches upstream rather than hitting an OPEN breaker left by an earlier test.

### Fallbacks at the HTTP API

If the business contract returns a degraded result, the API should expose `degraded` or a warning header as designed. If the fallback cannot satisfy business constraints, return an explicit error with a correlation ID; do not "just return 200 OK" to make availability charts look prettier.

When a fallback reads a local cache, test:

- Cache entries belong to the right tenant/user scope.
- Expired TTL entries are rejected.
- Sensitive data whose permissions were revoked is not served.
- Cache errors have a proper handling path.
- The fallback does not accidentally create enrollments, payments, or notifications.

## 14. TimeLimiter, Cancellation, and Asynchronous Work

Resilience4j `TimeLimiter` is commonly used for async calls returning `CompletableFuture`/`CompletionStage`. Unlike an HTTP client read timeout, it bounds the wait time for a future's result.

Conceptual example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

import io.github.resilience4j.timelimiter.annotation.TimeLimiter;

@TimeLimiter(name = "catalogDeadline")
public CompletableFuture<String> titleAsync(
        String id, Executor ioExecutor) {

    return CompletableFuture.supplyAsync(
            () -> catalogHttpClient.fetchTitle(id), ioExecutor);
}
```

This snippet only illustrates the async signature; in a real Spring app, `Executor` should be injected into the bean and the method invoked through a proxy. Add the required integration dependencies, scheduler, and configuration matching your Resilience4j version. Do not pass an arbitrary Executor from an HTTP request into an application method.

Sample configuration:

```yaml
resilience4j:
  timelimiter:
    instances:
      catalogDeadline:
        timeoutDuration: 500ms
        cancelRunningFuture: true
```

**Warning on cancellation semantics:** `cancelRunningFuture=true` does not guarantee interrupting blocking I/O or rolling back an active downstream transaction. Verify HTTP client timeouts, interruptibility, how the `CompletableFuture` is implemented, and post-timeout side effects. In particular, `CompletableFuture.cancel()` does not necessarily interrupt the running computation. Tests must therefore verify **no invalid mutations occur** after timeout, or apply idempotency/outbox/compensation per contract.

With multiple retries, the overall operation deadline and per-attempt timeout must coordinate. For example, a 500 ms overall deadline must prevent further retries once the budget is spent; verify via request counts and request timestamps rather than checking only a `TimeoutException`.

## 15. Concurrency: Preventing Retry Storms and Mis-Scoped Breakers

Parallel execution exposes behaviors that sequential tests miss:

- 100 concurrent requests hit 503, each retrying 3 times: upstream may receive up to 300 attempts.
- An OPEN breaker state is shared across multiple tenants even though the business requires isolation per tenant or endpoint.
- One tenant's bad calls trip a shared breaker, blocking other tenants from accessing a healthy dependency.
- When HALF_OPEN allows only a fixed number of probes, excess requests must fail fast.
- Worker thread pools get tied up by backoff sleeps, inflating request latency and queue depth.
- A fallback reads a shared cache without a tenant key, causing data leakage.

### Choosing Breaker Scope

| Scope | When Appropriate | Risk |
| --- | --- | --- |
| Per dependency/service | Shared upstream and shared failure mode | One bad endpoint impacts healthy endpoints |
| Per operation/endpoint | Each operation has distinct failure profiles | More breaker instances/states to manage |
| Per tenant | Tenant-specific policies or upstreams needed | Very high cardinality, memory and metrics overhead |
| Per request | Almost never appropriate | Breaker cannot accumulate enough history to detect faults |

Do not create a new breaker per HTTP request. Conversely, do not use a single global breaker for all dependencies if their failure characteristics differ.

### Concurrency Matrix

| Scenario | Oracle |
| --- | --- |
| Multiple callers fail simultaneously | Total requests and retry budget stay within contract |
| Breaker opens mid-burst | In-flight requests can finish; new calls are blocked |
| Limited HALF_OPEN permits | Only the permitted number of probes reach upstream |
| Different tenants A/B | No cross-tenant mixing of responses, caches, or fallbacks |
| Request times out after server commit | DB creates no duplicate; retry respects idempotency |
| Thread pool full/rejected | Failure is surfaced without silently dropping jobs/messages |

For deterministic concurrency tests, use `CountDownLatch` or barriers with timeouts at controllable boundaries. Do not rely on `Thread.sleep` to make two threads "concurrent enough".

## 16. Combining Retry, Breaker, and Fallback: Testing Execution Order

Two nesting orders produce different metrics and behavior:

```text
Option A: CircuitBreaker( Retry( HTTP call ) )
  -> breaker records the final outcome of one logical request
  -> retry may issue 3 HTTP attempts before breaker sees a failure

Option B: Retry( CircuitBreaker( HTTP call ) )
  -> breaker records each individual attempt
  -> breaker opens sooner; retry may catch CallNotPermittedException
```

Resilience4j Spring annotations have default or configurable aspect orders depending on integration/version. Do not infer ordering from the source-code order of annotations.

To test this:

1. Attach the combined policy to a **separate bean** (ensuring proxy invocation).
2. Have the upstream stub return 503 continuously.
3. Record request counts in WireMock.
4. Record `RetryRegistry` events and `CircuitBreakerRegistry` events/state.
5. Invoke enough logical requests and verify the breaker opens at the expected point.
6. Switch upstream to 200 and verify recovery without being masked by the fallback.
7. Assert no duplicate DB/message writes when one attempt produced a side effect.

Asserting only "eventually returns cached title" is insufficient, because retries might not have run or the breaker might not have opened while the fallback still returns the same value.

## 17. Side Effects Across Dependencies: API, Database, and Messaging

An integration test can pass if it checks only the response and ignores side effects.

Example:

```mermaid
sequenceDiagram
    participant U as Learner
    participant API as Enrollment API
    participant DB as PostgreSQL
    participant CAT as Catalog HTTP
    participant OUT as Outbox / Messaging

    U->>API: POST /enrollments
    API->>CAT: GET catalog (retry/timeout)
    CAT-->>API: 503 / timeout / success
    API->>DB: Commit enrollment + outbox when valid
    DB-->>API: Commit result
    API-->>U: 2xx or error/degraded per contract
    OUT->>OUT: Publish event from committed outbox
```

Business design may call Catalog before or after commit, but the contract must be explicit:

- If Catalog has not confirmed the course is valid, may the API create an enrollment?
- When Catalog fails temporarily, does it return 503 and **create no row**?
- If the service accepts enrollment for deferred processing, must the response be 202/PENDING?
- If downstream fails response delivery after commit, does a client retry create a second row/message?
- Is a fallback allowed to decide prerequisites for granting course access?

### Example Data Matrix

| Given | When | Then |
| --- | --- | --- |
| Catalog 200, course open | POST enrollment | 1 enrollment, 1 outbox event, valid response |
| Catalog 503 on all 3 attempts | POST enrollment | Error response per contract; no enrollment if catalog is required first |
| Catalog slower than timeout | POST enrollment | Does not hang; no unintended DB rows or messages created |
| Catalog fails first attempt, 200 second | POST enrollment | Exactly 1 enrollment, retry logged properly |
| Server processes POST but response lost | Client retries with same idempotency key | No duplicate enrollment or message |
| Breaker OPEN | POST enrollment | Fails fast or safe fallback, no Catalog call |
| Stale fallback, course was cancelled | POST enrollment | Must not grant access based on stale data if contract forbids |
| Outbox publish fails | Worker retries | Same event ID, idempotent consumer |

**Do not confuse transactions:** `@Transactional` on a test method rolls back caller data but does not roll back transactions opened by async workers or broker consumers. When testing `AFTER_COMMIT` or outbox flows, let the application commit for real, query the DB independently, and clean up fixtures by test ID.

### Measuring Both Messages and Database

You can use `PostgreSQLContainer` and Kafka/RabbitMQ Testcontainers to observe:

- Enrollment row with matching ID/tenant.
- Outbox row with a unique event ID.
- Event emitted at most as allowed by contract.
- Idempotent consumer handling under retry/redelivery.
- When a dependency fails, no fake "success" event is emitted.

Each test uses its own tenant, enrollment ID, idempotency key, event ID, and consumer group namespace. Do not assert by "total table row count" when CI runs in parallel; query by your correlation ID or isolated fixture.

## 18. Testing Network Faults and Partial Failures

HTTP 503 simulates an explicit server response, but network errors take many forms:

| Fault | Appropriate Tool | Real-World Risk |
| --- | --- | --- |
| Delayed response | WireMock fixed delay | Read timeout / overall deadline |
| HTTP 502/503/504 | WireMock status | Retry, breaker, fallback |
| Connection refused | Unbound port / proxy | Connect timeout, fast failure |
| Connection reset | Network proxy fault / WireMock fault as appropriate | Mid-request/response failure, partial success |
| Packet loss, latency, bandwidth | Toxiproxy | Jitter, timeouts, degradation under poor network |
| Slow dependency startup | Testcontainers wait strategy | Readiness and startup ordering |
| DB deadlock / connection exhaustion | DB test + fault injection | Transaction retries without breaking consistency |
| Slow/unavailable Kafka broker | Kafka Testcontainers / client config | Producer timeout, backpressure, duplicates |

If using Testcontainers with Toxiproxy, ensure **the Spring client actually routes through the proxy**. Injecting a toxic on a proxy while the client connects directly to the container causes false greens. Update ports/endpoints via `@DynamicPropertySource` and start the proxy before the application context creates the client.

An HTTP timeout after sending a request does not indicate whether the server wrote to the DB. If a non-idempotent POST is retried afterward, side effects may duplicate. Tests must explicitly simulate "server succeeded but response was cut" if that boundary is in scope.

## 19. Lab: Ensuring Resilient Enrollment During Catalog Outages

**Context:** `EnrollmentService` receives an enrollment request, asks Catalog whether the course is open for registration, persists enrollment + outbox in PostgreSQL, and publishes `EnrollmentCreated`. The system must retry transient faults, trip early when Catalog is unhealthy, and prevent invalid side effects.

### Requirements

1. Build a Spring Boot test context with a real Catalog client and Resilience4j policy.
2. Run WireMock on a dynamic port for Catalog; inject the URL via Spring `@DynamicPropertySource`.
3. Configure connect/read timeouts, retry policy, and circuit breaker in a test profile.
4. Define which exceptions/statuses are retried; 404 and validation errors must not retry.
5. Test Catalog returning 503 twice then 200; assert exactly three requests and one enrollment.
6. Test Catalog returning continuous 503s: retry budget exhausted, no invalid enrollment/outbox rows.
7. Test upstream slower than read timeout: API completes per error contract without hanging indefinitely.
8. Test breaker transitioning CLOSED → OPEN; subsequent calls fail fast and WireMock receives no new requests.
9. Test HALF_OPEN via successful probe then CLOSED; verify via state and request count.
10. Test fallback if allowed: response has `source=CACHE` and `degraded=true`, without bypassing enrollment validation.
11. For POST enrollment, preserve a stable idempotency key across retries; assert one record and one event.
12. Use `PostgreSQLContainer` and a real broker if verifying database + outbox + messaging.
13. Test concurrency/tenant isolation, fallback exceptions, scheduler executor, and test cleanup state.
14. Run cleanly in CI with dynamic ports, isolated fixtures, safe timeout margins, and no hardcoded sleeps.

### Sample Given–When–Then Matrix

| Test | Given | When | Then |
| --- | --- | --- | --- |
| Happy path | Catalog 200 | Fetch info | 1 request, accurate data |
| Retry recover | 503, 503, 200 | Fetch info | Succeeds on attempt 3 |
| Exhausted retry | Catalog continuous 503 | Fetch info | 3 attempts, correct final error |
| Non-retryable | Catalog 404 | Fetch info | 1 attempt, no wrong fallback |
| Read timeout | Catalog delay > client timeout | Fetch info | Timeout error mapped properly |
| Breaker opens | Two failures meet threshold | Call again | OPEN, no extra HTTP requests |
| Half-open recovery | OPEN expired, Catalog healthy | Probe | Returns to CLOSED per policy |
| Fallback degraded | Breaker OPEN or transient fault | Call API | Returns cache marked degraded or clear error |
| Write idempotency | Server commits, response lost | Retry POST | Only 1 enrollment + 1 event |
| Concurrency | Many clients hit 503 | Concurrent calls | Within retry/permit policy |
| Rollback | Business rule rejects | Call API | No "succeeded" DB row or event |
| Isolation | Two tests in parallel | Finish and cleanup | No unintended shared breaker/fixtures |

### Self-Assessment Questions

1. Does `maxAttempts=3` mean three retries or three total requests?
2. Why does `Future.get(timeout)` not equate to cancelling the HTTP request?
3. When should HTTP 503 be retried, and when should it fail fast?
4. Why should HTTP 404 normally not be retried?
5. When retrying a POST where the server committed but lost the response, what risk arises?
6. How does the ordering of retry and circuit breaker affect failure counts?
7. Why must a `CircuitBreaker` OPEN test verify **no requests were sent** upstream?
8. Does manually transitioning a breaker to `HALF_OPEN` verify its wait duration?
9. How could a fallback violate authorization or enrollment rules?
10. Why can returning `200 OK` with a default title hide dependency unhealthiness?
11. Which test distinguishes a transport timeout from a future timeout?
12. Why might `@Retry` not execute when calling a method within the same bean?
13. How do you verify that retries do not produce duplicate messages?
14. Why do hardcoded ports and shared breaker registries cause CI flakiness?
15. Where do WireMock and Toxiproxy test different failure modes?

## 20. Troubleshooting Resilience Integration Tests

| Symptom | Possible Cause | First Check |
| --- | --- | --- |
| `maxAttempts` set to 3, yet only 1 request seen | Annotation bypassed proxy, wrong exception type, config not loaded | Spring bean wiring, `RetryRegistry`, exception class |
| More requests than expected | Retries stacked across HTTP client + gateway + consumer | Retry layers and request logs |
| Breaker test fails only in full suite | OPEN state leaked from prior test | Registry reset / context isolation |
| Circuit does not OPEN despite HTTP 503 | Minimum calls not reached, ignored exceptions, aspect order | `CircuitBreakerMetrics`/events |
| Breaker OPEN yet WireMock requests keep rising | Another call path, policy not on invoked gateway | Logs by correlation ID, bean proxy |
| Read timeout test does not throw | Read timeout not applied, wrong client, stub didn't match | Request factory and WireMock journal |
| Fallback always returns 200 | Fallback too broad or controller maps errors wrongly | Exception filter and API contract |
| Fallback returns another tenant's data | Cache key omits tenant, global mutable context | Cache key, tenant scope |
| Passes locally, times out in CI | Busy runner, stub delay too close to timeout, sleep waits | Timeout budget, traces, Awaitility |
| Retry succeeds but DB has duplicates | POST lacks idempotency or side effect before retry | Idempotency key, unique constraint, outbox |
| Broker/DB errors after test | Container shut down before worker or cached Spring context | Container/context lifecycle |
| Toxiproxy test stays green under heavy toxic | App connects directly to upstream | Dynamic endpoint and proxy port |
| Retry test passes without checking attempt count | Only final assertion checked, transport unverified | WireMock request journal |
| `TimeLimiter` times out yet worker writes DB | Cancellation didn't interrupt I/O or transaction | Worker logs, DB side effects after deadline |

### Triage Workflow

1. Identify the operation name, URL, tenant/request ID, and applied policy.
2. Compare HTTP request counts in WireMock/Toxiproxy with application logs.
3. Check the exception class at the HTTP client layer and the retry predicate.
4. Inspect retry events, breaker state/events, and AOP aspect order.
5. Verify timeout configuration on the **actually invoked** client bean, not another bean.
6. Check DB/outbox/queue state by business ID after commit.
7. Verify fixtures, breaker state, and consumer contexts are reset between tests.
8. Distinguish deterministic logic bugs from flakiness due to timing, concurrency, or lifecycle.

## 21. Pre-CI Review Checklist

- [ ] Contracts for timeout, retry, circuit breaker, and fallback are documented per dependency.
- [ ] HTTP client has connect/read timeouts; overall deadline if required by contract.
- [ ] Retries target only transient errors; 4xx/validation/authorization are classified cleanly.
- [ ] `maxAttempts` and backoff fit within the API SLA.
- [ ] Retries on write operations carry an idempotency key and duplicate protection.
- [ ] Circuit breaker has explicit threshold, sliding window, and minimum calls.
- [ ] Tests cover `CLOSED`, `OPEN`, `HALF_OPEN`, and recovery, with isolated/reset state.
- [ ] Fallbacks use explicit degraded semantics or error contracts without faking success.
- [ ] Annotations/decorators execute through the Spring proxy and proper executor.
- [ ] Tests use WireMock/Toxiproxy or real dependencies at the verified boundaries.
- [ ] Stubs use dynamic endpoints/ports and are reset by their owner.
- [ ] Assertions verify actual HTTP request counts and final errors, not only method calls.
- [ ] Timeout tests use wide margins and do not assert exact wall-clock timing in CI.
- [ ] Tests cover 503, 404, timeout, retry recover/exhausted, and fallback failure branches.
- [ ] Tests cover concurrency, circuit state isolation, and retries when the server already processed.
- [ ] DB, outbox, and messaging side effects are verified using isolated IDs.
- [ ] Test transaction rollbacks are not used to substitute for verifying worker commits.
- [ ] Containers, contexts, breaker registries, and background tasks have compatible lifecycles.
- [ ] Logs/metrics include correlation IDs without leaking tokens or sensitive data.
- [ ] Tests have bounded timeouts, failure diagnostics, and explicit cleanup.

## 22. Summary

Testing resilience does not end at confirming "the service retried" or "the circuit breaker opened." A strong integration test verifies **how the real system behaves across failure boundaries**: the HTTP client stops waiting on time, retries target the right exceptions and attempt limits, the breaker halts upstream calls while OPEN, HALF_OPEN probes recover per policy, and fallbacks honor business contracts and degraded signaling.

By combining JUnit, Spring TestContext, WireMock, Resilience4j, Testcontainers, and isolated fixtures, you can validate both operational behavior and consistency across APIs, databases, and messaging. Above all, retrying after an ambiguous outcome must never create duplicate records or events; a timeout must not be mistaken for a cancelled transaction; and a fallback must never alter authorization. These proofs enable integration suites to catch resilience defects before they cause CI or production incidents.
