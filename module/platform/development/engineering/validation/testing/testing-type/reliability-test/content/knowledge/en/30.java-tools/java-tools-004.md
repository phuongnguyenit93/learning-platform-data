# WireMock for Controlling Slow, Error, and Malformed Responses

A service may work fine when dependencies respond quickly and in the expected format, yet fail when a dependency returns transient errors, responds slowly, closes connections, or sends invalid data. These situations are hard to test reliably if you have to wait for an external service to genuinely experience an outage. They are also hard to reproduce using manual network cuts or mutating shared dependency state.

WireMock is a tool for creating fake HTTP services (stub/mock servers) to control requests and responses during testing. You can configure fake endpoints to return specific HTTP statuses, arbitrary bodies, headers, fixed delays, connection faults, and stateful response sequences. As a result, tests can deliberately and reproducibly recreate dependency faults and verify call counts alongside request contents.

In reliability testing, WireMock helps verify timeouts, retries, circuit breakers, fallbacks, malformed data handling, idempotency, and recovery behavior. The tool simulates HTTP behavior on the dependency side; it does not replace testing packet loss, bandwidth, DNS, routing, or failover at the network and infrastructure layers.

## 1. What Is WireMock Used to Test?

WireMock sits in the position of an HTTP dependency called by the application. Instead of sending requests to a real service, the application sends them to WireMock. The test controls WireMock to return the desired outcome and observes how the application responds.

Scenarios that can be simulated:

- HTTP 4xx or 5xx such as 400, 401, 404, 429, 500, 502, 503, and 504.
- Slow responses to trigger client timeouts or slow-call policies.
- JSON bodies missing fields, with wrong data types, or containing out-of-range values.
- Missing or wrong headers, incorrect content types, and empty responses.
- Reset connections, prematurely closed responses, or invalid response data according to WireMock's fault capabilities.
- Failing once and succeeding on subsequent calls.
- Failing multiple times consecutively before recovering.
- Different responses by path, query parameter, header, or request body.
- Verifying actual requests sent, retry counts, and payloads.

WireMock is well suited when you want to control the HTTP contract and client behavior. For example, you need to prove `InventoryClient` times out after 300 ms, retries at most twice on 503, and does not retry on 400. Tests can configure each response and verify the exact number of requests reaching the stub.

## 2. Operating Model: Stubbing, Request Matching, and Verification

A WireMock test typically has three parts:

1. **Stub:** defines which requests match and what response to return.
2. **Request matching:** specifies method, URL, query, headers, and body to distinguish requests.
3. **Verification:** checks whether requests were sent the expected number of times, to the right endpoint, with the right headers and payload.

Simple flow:

```text
Test case
   |
   | configure stub
   v
WireMock HTTP server <----- HTTP request ----- Application under test
   |
   | return status/body/delay/fault
   v
Application handles timeout, retry, fallback, or error
   |
   | assertions
   v
Test verifies result and request count received by WireMock
```

Stubs must match precisely enough. If a stub fails to match a real request, WireMock typically returns an unconfigured default response, causing the test to fail for a different reason than the intended fault. When a test fails, check unmatched requests and the request journal before concluding the application handled the error incorrectly.

## 3. Adding WireMock to Java Tests

Choose a WireMock artifact and version compatible with your project's Java, JUnit, and dependency management. WireMock 3 has its own artifact; some older projects use different artifacts or integrations. Do not mix APIs from different library generations in the same example. Place the dependency in `test` scope so the mock server does not become a runtime dependency of the application.

Example Maven declaration for WireMock 3, using a project-managed version placeholder:

```xml
<dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <version>WIREMOCK_VERSION</version>
    <scope>test</scope>
</dependency>
```

Replace `WIREMOCK_VERSION` with the version approved by your project. With Gradle, declare it under `testImplementation` and manage the version via a version catalog or project dependency constraints.

A server can run on a dynamic port to avoid collisions between tests or with services running on the machine:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

WireMockServer dependency = new WireMockServer(options().dynamicPort());
dependency.start();

String dependencyBaseUrl = dependency.baseUrl();

// Configure the application under test to use dependencyBaseUrl.

dependency.stop();
```

In real tests, manage the server lifecycle with an appropriate JUnit extension, rule, or lifecycle hook. Always stop the server during cleanup even when assertions fail. If tests run in parallel, consider a dedicated server per test or a mechanism to isolate stubs and the request journal.

### 3.1. Configuring the dependency endpoint

The application should accept the dependency base URL via test-configurable properties. For example, `InventoryClient` uses the `inventory.base-url` property. During tests, pass the dynamic URL from WireMock. Never hardcode production endpoints into clients.

Injecting endpoints ensures:

- Tests never accidentally call real services.
- Each test can use its own server and port.
- Multiple fake dependencies with distinct behaviors can be created.
- Failover between primary and fallback endpoints can be tested if the application supports it.

Before running, verify all HTTP clients in the application point to WireMock. Some applications have multiple base URLs or construct clients in multiple places; changing one property alone does not guarantee all calls are redirected.

## 4. Stubbing Successful Responses and HTTP Errors

Example stub returning a successful JSON response:

```java
dependency.stubFor(
    get(urlPathEqualTo("/inventory/SKU-42"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"sku\":\"SKU-42\",\"available\":8}")
        )
);
```

Example returning `503 Service Unavailable`:

```java
dependency.stubFor(
    get(urlPathEqualTo("/inventory/SKU-42"))
        .willReturn(
            aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"code\":\"TEMPORARILY_UNAVAILABLE\"}")
        )
);
```

Helpers like `okJson`, `serverError`, or `badRequest` can be used if they match the WireMock version's API in your project. Explicit responses help test readers clearly see the simulated status, headers, and body.

### 4.1. Distinguishing HTTP error types

Do not test a single blanket branch of "retry all errors". Behavior must follow the dependency contract:

| Response | Typical Handling to Consider |
|---|---|
| 400 Bad Request | Invalid request; typically do not retry the same payload |
| 401 Unauthorized | Check token/credentials; refresh only if policy allows |
| 403 Forbidden | Permission denied; do not retry continuously |
| 404 Not Found | Missing data or wrong endpoint; depends on business rules |
| 409 Conflict | May need to re-read state or resolve conflict |
| 429 Too Many Requests | Respect `Retry-After` and retry budget |
| 500 Internal Server Error | May be transient or permanent; apply defined policy |
| 502/503/504 | Usually gateway or availability related; test bounded retries |

WireMock helps verify status mapping to exceptions or business outcomes. Tests should confirm that 400 is not retried pointlessly, 429 does not ignore `Retry-After` if supported by the client, and 503 does not cause unbounded retries.

## 5. Controlling Request Matching

A stub can match by:

- HTTP method.
- Full URL or path.
- Query parameters.
- Headers.
- Basic auth or supported authentication conditions.
- Body by string, JSON equality, JSONPath, or suitable matchers.

Example matching requests with headers and query parameters:

```java
dependency.stubFor(
    get(urlPathEqualTo("/inventory"))
        .withQueryParam("sku", equalTo("SKU-42"))
        .withHeader("X-Correlation-Id", matching(".+"))
        .willReturn(okJson("{\"available\":8}"))
);
```

Example matching JSON body by field:

```java
dependency.stubFor(
    post(urlPathEqualTo("/reservations"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("ORD-501")))
        .willReturn(
            aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"reservationId\":\"RES-501\"}")
        )
);
```

Overly broad matchers can let malformed requests still receive successful responses. Overly narrow matchers can cause valid requests to fall through to default responses. Match contract-significant fields and verify the rest using verification checks.

## 6. Simulating Slow Responses and Timeouts

A slow dependency can have greater impact than one that fails fast. Requests hold workers, connections, and buffers; in-flight request counts rise; callers may time out and retry while the initial request is still running.

WireMock can inject a fixed delay into a response:

```java
dependency.stubFor(
    get(urlPathEqualTo("/pricing"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withFixedDelay(1500)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"price\":120000}")
        )
);
```

If the client times out after 300 ms, the test can verify the request finishes per configured timeout instead of waiting 1.5 seconds. Actual elapsed time should be measured with an appropriate clock and allow tolerance for scheduler, CI load, and network loopback variance.

### 6.1. Testing timeouts at each layer

An overall request may involve multiple timeouts:

- Connection timeout when establishing the connection.
- Response/read timeout when waiting for data.
- HTTP client timeout.
- RPC or business request deadline.
- Gateway or caller timeout.

Tests must identify which timeout is triggered. Measuring only total duration and seeing the request finish early is insufficient to know whether the connection timeout or read timeout worked as intended.

### 6.2. Testing retries while the first request is still running

A dangerous failure mode is when a caller times out and sends a retry while the mock server is still waiting out its delay. In a real dependency, the first request may continue executing; the retry can create a second side effect.

Scenarios should verify:

1. WireMock returns a response slower than the client timeout.
2. The client retries according to policy.
3. WireMock records the number of requests received.
4. The application uses the same idempotency key for the same operation if required by contract.
5. Final business state is not duplicated.

Do not assert only that the client received a timeout. Verify request counts and application-side business effects.

## 7. Simulating Connection Faults and Malformed Responses

HTTP status codes do not cover all transport failures. WireMock supports several fault responses to simulate closed connections or broken responses at the HTTP server layer.

Example connection reset:

```java
import static com.github.tomakehurst.wiremock.http.Fault.CONNECTION_RESET;

dependency.stubFor(
    get(urlPathEqualTo("/profile"))
        .willReturn(aResponse().withFault(CONNECTION_RESET))
);
```

Other faults available in WireMock's API, depending on version, include empty responses, malformed responses, or sending random data then closing the connection. Verify the enums and semantics in your project's version before relying on a specific fault.

### 7.1. Connection reset

Check whether the client:

- Classifies transport errors correctly?
- Retries only within the configured budget?
- Evicts faulty connections from the pool?
- Preserves the overall request deadline?
- Logs/traces enough detail to distinguish a reset from HTTP 503?

### 7.2. Empty or malformed responses

A dependency may close the connection before sending a body or return unparseable data. Check:

- The client does not treat an empty response as valid output.
- The parser does not crash the process.
- Schema errors are clearly classified.
- Retries occur only if the error is recoverable per policy.
- Partial data is not saved into final business state.

### 7.3. Abnormal content types and schemas

You can return:

- Mismatched `Content-Type` relative to the body.
- JSON missing required fields.
- Fields with different data types.
- Enum values unknown to the client.
- `null` values in required fields.
- Payloads exceeding limits.
- Invalid timestamps or encodings.

Tests should verify that the application handles these cleanly, without persisting corrupt data or substituting dangerous default values into business logic. For contract versioning, define which fields are required and which may be ignored.

## 8. Stateful Scenarios: Failing Then Recovering

A real dependency may fail for a period and then recover. WireMock supports scenarios so responses change based on state.

Example: the first request receives 503, and subsequent requests receive 200:

```java
dependency.stubFor(
    get(urlPathEqualTo("/catalog"))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(
            aResponse().withStatus(503)
        )
        .willSetStateTo("recovered")
);

dependency.stubFor(
    get(urlPathEqualTo("/catalog"))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs("recovered")
        .willReturn(
            okJson("{\"items\":[]}")
        )
);
```

Scenarios are useful for testing a retry that succeeds after a transient failure. For multiple consecutive failures, design a state sequence or use a test mechanism supporting appropriate call counts. Avoid relying on nondeterministic request ordering when tests run in parallel.

### 8.1. Testing a circuit breaker

A circuit breaker test can:

1. Configure WireMock to return errors or delays long enough to breach thresholds.
2. Send enough requests to reach minimum calls and failure/slow-call thresholds.
3. Verify the breaker transitions to `OPEN`.
4. Send additional requests and verify WireMock receives no new calls beyond designed probes.
5. Transition the scenario to successful responses.
6. Wait out the open duration and verify `HALF-OPEN` allows a bounded number of probes.
7. Verify the breaker returns to `CLOSED` once enough probes succeed.
8. Check that latency, error rate, fallbacks, and retries do not create bursts.

Do not use WireMock request counts as a substitute for breaker state. Observe both the breaker's metrics/state and the actual requests reaching the stub. If breakers are per-instance, verify state scope matches the architecture.

### 8.2. Resetting scenarios between tests

Scenarios retain state in the server. If not reset, subsequent tests may receive responses from a previous state and yield flaky results. Reset stubs, scenario state, and the request journal according to an appropriate lifecycle. For parallel tests, use separate servers or isolate scenario names and request matchers.

## 9. Verifying Retries, Backoff, and Call Counts

WireMock records requests so tests can verify how many times the application called the dependency.

Example verifying the client called exactly twice:

```java
dependency.verify(
    exactly(2),
    getRequestedFor(urlPathEqualTo("/inventory/SKU-42"))
);
```

Criteria to verify:

- Retry count does not exceed max attempts.
- Non-retryable errors are not retried.
- Each retry uses the right method, path, headers, and body.
- Idempotency key stays constant across retries of the same operation.
- Retries apply backoff and jitter per policy.
- Total retry time stays within the caller's deadline.
- When retry budget is exhausted, the application returns an observable error and does not keep retrying indefinitely.

Backoff with jitter makes retry timings non-deterministic. Therefore, tests should verify time ranges or total bounds rather than asserting millisecond-exact timestamps. Use fake clocks or test schedulers if supported by the application to reduce randomness.

### 9.1. Do not confuse request counts with business executions

A request may be sent multiple times yet create only one business effect if the server is idempotent. Conversely, WireMock observes only HTTP requests; it does not know whether a real payment or reservation was written to another database.

To verify end-to-end, combine:

- WireMock request count verification.
- Idempotency key and body inspection.
- Application operation state checks.
- Test ledger or database reconciliation.
- Downstream event and side-effect checks.

## 10. Testing Fallbacks and Graceful Degradation

When a dependency is unavailable, an application may:

- Return a clear error.
- Return cached data marked with freshness.
- Use safe default values.
- Enqueue work into a durable queue.
- Omit a non-critical feature.
- Switch to a backup dependency.

WireMock can test each dependency response that triggers a fallback. However, pass criteria must be business-driven:

- Does the fallback have valid data and validity bounds?
- Is stale data clearly marked?
- Does the application accidentally return success for an uncommitted operation?
- Are queues bounded and idempotent?
- When the dependency recovers, is the backlog drained in a controlled manner?
- Is a retry storm avoided when switching back to normal mode?

For instance, when a promotions service fails, the application may continue displaying the catalog, but must not arbitrarily apply a default discount if that creates incorrect pricing. When a payment service fails, it must not assume payment succeeded merely to keep the checkout flow moving.

## 11. Testing Failover Between Primary and Fallback Endpoints

If a client supports multiple endpoints, WireMock can run two servers or two ports:

- Primary returns 503 or connection reset.
- Secondary returns valid responses.
- Client switches to secondary per policy.
- When primary recovers, does the client fail back or stay on the current endpoint per design?

Verify:

- Failover occurs only for configured error types.
- Do not fail over to a backup endpoint on caller validation errors.
- Backup endpoint shares the same contract and appropriate data.
- Do not send write operations to both endpoints simultaneously without idempotency/coordination.
- Detection and endpoint-switching time stays within target.
- When primary returns, failback does not create duplicate requests or split ownership.

WireMock verifies client-side endpoint selection logic. It does not prove real multi-region routing, DNS, health checks, or replication work properly. Those require testing in the corresponding infrastructure environment.

## 12. Testing Malformed Data and Contract Drift

A dependency may return responses that are syntactically valid yet semantically wrong. For example:

- Negative inventory counts.
- Negative or out-of-bounds prices.
- Unsupported currencies.
- Out-of-range timestamps.
- Missing IDs or IDs mismatched with the request.
- Business statuses outside known enums.
- Outdated response versions.
- Duplicate elements in lists.

WireMock can construct bodies containing these values. Tests must verify the application validates before using or persisting data—not merely that JSON parsing succeeds.

For schema evolution, test:

- Newly added fields.
- Missing optional fields.
- Missing required fields.
- New enum values not yet supported by the client.
- Changed data types.
- `null` instead of a value.
- Incompatible response versions.

Expected outcomes depend on contract: ignore unknown fields, reject invalid schemas, or transition to a state needing attention. Never silently map invalid data to default values if doing so corrupts business logic.

## 13. JUnit Example: Retry After 503 Then Succeed

Illustrative example using a dynamic server and scenario. Application config in the test must point `InventoryClient` to the server's base URL.

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.stubbing.Scenario;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

class InventoryClientReliabilityTest {
    private WireMockServer dependency;
    private InventoryClient client;

    @BeforeEach
    void setUp() {
        dependency = new WireMockServer(options().dynamicPort());
        dependency.start();
        client = new InventoryClient(dependency.baseUrl());
    }

    @AfterEach
    void tearDown() {
        if (dependency != null) {
            dependency.stop();
        }
    }

    @Test
    void retriesTemporaryFailureAndThenSucceeds() {
        dependency.stubFor(
            get(urlPathEqualTo("/inventory/SKU-42"))
                .inScenario("temporary-outage")
                .whenScenarioStateIs(Scenario.STARTED)
                .willReturn(aResponse().withStatus(503))
                .willSetStateTo("available")
        );

        dependency.stubFor(
            get(urlPathEqualTo("/inventory/SKU-42"))
                .inScenario("temporary-outage")
                .whenScenarioStateIs("available")
                .willReturn(okJson("{\"available\":8}"))
        );

        InventoryResult result = client.getInventory("SKU-42");

        assertEquals(8, result.available());
        dependency.verify(
            exactly(2),
            getRequestedFor(urlPathEqualTo("/inventory/SKU-42"))
        );
    }
}
```

`InventoryClient` and `InventoryResult` are illustrative application types, not WireMock classes. This example assumes the client retries exactly once and no other requests share the scenario. In real projects, inject clients via dependency injection and load retry policy from test configuration instead of building a test-only implementation.

## 14. Example Testing Timeouts and Circuit Breakers

A timeout test can configure a response slower than the read timeout:

```java
dependency.stubFor(
    get(urlPathEqualTo("/rates"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withFixedDelay(1200)
                .withBody("{\"rate\":1.2}")
        )
);

long startedAt = System.nanoTime();

assertThrows(
    DependencyTimeoutException.class,
    () -> client.getRate()
);

long elapsedMillis =
    java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - startedAt
    );

assertTrue(elapsedMillis < 900);
dependency.verify(
    exactly(1),
    getRequestedFor(urlPathEqualTo("/rates"))
);
```

The 900 ms threshold merely illustrates a client timeout smaller than the 1,200 ms delay. In real tests, choose tolerances based on configured timeouts and environment overhead; avoid overly tight assertions that flake in CI.

For circuit breakers, tests should call through the application service that uses the real breaker, then read state or metrics provided by the breaker library. WireMock only supplies errors and records requests. Verify:

- The breaker opens after the configured sample count and threshold.
- Requests blocked while `OPEN` do not continue reaching WireMock.
- `HALF-OPEN` permits only a bounded number of probes.
- Failed probes return the breaker to `OPEN`.
- Sufficient successful probes return the breaker to `CLOSED`.
- After `CLOSED`, SLIs and latency return to baseline.

Do not test a breaker merely by observing an exception thrown. A client without a breaker can throw a similar exception.

## 15. WireMock and Long-Running Fault Testing

WireMock is well suited for short, deterministic tests integrated into CI. For long-running tests, it can serve as a controlled fake dependency to create distinct windows:

- A normal-response period.
- An elevated-latency period.
- A 5xx-error period.
- A connection-fault period.
- A recovery period.

In each phase, measure:

- Request success/error rate.
- p50/p95/p99 latency.
- Retry rate and actual call counts.
- Circuit breaker state.
- In-flight requests and connection pools.
- Queue depth and backlog age.
- Memory, thread, and worker utilization.
- Recovery time after stubs switch back to normal responses.

Do not run a single multi-hour JUnit test if the goal is a full-system soak test. You can run WireMock as a controlled dependency in a test/staging environment while the load generator and observability run as a dedicated campaign. The WireMock server must have enough resources not to become an unintended bottleneck.

### 15.1. Measuring mock server overhead

WireMock is itself a process with CPU, memory, connection, and throughput limits. Under high load, latency may come from WireMock rather than the application or the simulated fault.

To avoid false conclusions:

- Monitor WireMock's CPU, memory, and connections.
- Measure WireMock's baseline without injected delays.
- Keep payloads and request rates appropriate.
- Separate the mock server's load from the service under test if needed.
- Document test environment limitations.
- Never treat WireMock response times as a direct proxy for production dependency latency.

## 16. Test Isolation and Repeatability

Reliability tests are useful only when repeatable. Common causes of flaky WireMock tests:

- Fixed ports claimed by another test.
- Servers sharing state across parallel tests.
- Unreset scenarios.
- Overly broad stubs matching the wrong requests.
- Stale request journals causing verification to count previous runs.
- Clients keeping connection pools pointing to stopped servers.
- Tests finishing before retry requests complete.
- Clocks/schedulers causing retry timing drift.

Best practices:

1. Use dynamic ports.
2. Use a separate server per test or strictly isolate scenarios.
3. Reset stubs, scenarios, and the request journal before tests.
4. Stop the server in teardown/`finally`.
5. Wait for asynchronous operations to finish before verification.
6. Use unique request IDs to distinguish tests.
7. Set an overall timeout per test to prevent hangs.
8. When running tests in parallel, avoid static global WireMock configurations that can cause races.

## 17. What WireMock Does Not Prove

WireMock simulates HTTP behavior. It does not replace:

- Real packet loss or jitter on network interfaces.
- Bandwidth caps and bufferbloat.
- DNS propagation or resolver caching.
- TLS handshake failures, certificate rotation, and mTLS topology unless configured in an appropriate environment.
- Multi-zone network partitions.
- Database replication lag and quorum loss.
- Broker leader elections or partition reassignments.
- Load balancer, route, or service mesh failover.
- Resource limits of real dependencies.

A WireMock test proves the client responds properly to a generated 503 response or delay. It does not prove the production network can generate that exact fault or that infrastructure fails over properly. Combine client-level tests with integration tests and infrastructure-layer chaos/fault injection when needed.

## 18. Common Mistakes When Using WireMock

- **Stubbing only 500:** overlooking timeouts, resets, malformed responses, and 429s.
- **Not verifying request counts:** clients may over-retry while the test still passes.
- **Overly broad matchers:** wrong requests still receive successful responses.
- **Overly narrow matchers:** valid requests miss stubs and get default 404s.
- **Using fixed sleeps:** tests become slow and flaky; wait on conditions or use test clocks.
- **Not resetting scenarios:** state from a prior test leaks into the next test.
- **Sharing a server across parallel tests:** request journals and states mix together.
- **Checking only exceptions:** fails to prove fallback, breaker, or data correctness.
- **Not testing idempotency:** retries after timeouts can create duplicate side effects.
- **Equating HTTP stubs with network chaos:** misses DNS, routing, bandwidth, and packet loss faults.
- **Not measuring the mock server:** overloaded WireMock skews latency measurements.
- **Not verifying recovery responses:** tests prove only that faults are detected, not that the service resumes working.

## 19. Test Design Checklist

| Category | Verification Questions |
|---|---|
| Dependency | Which clients are pointed to WireMock? Are any call paths still calling real services? |
| Version | Are the WireMock API and artifact compatible with the project's Java/JUnit versions? |
| Matching | Do method, path, query, headers, and body match the exact requests to simulate? |
| Fault | Have appropriate statuses, delays, resets, empty/malformed responses, and abnormal data been tested? |
| Timeout | Are connection/read/request deadlines distinguished and verified? |
| Retry | Are max attempts, backoff, jitter, retryable statuses, and deadlines accurate? |
| Breaker | Are `OPEN`/`HALF-OPEN`/`CLOSED` verified alongside request counts? |
| Fallback | Are degraded results business-safe and marked with freshness? |
| Idempotency | Do retries of the same operation keep the key and avoid duplicate side effects? |
| Recovery | When the stub returns to normal, does the application recover and do SLIs return? |
| Isolation | Are dynamic ports, scenario resets, request journals, and parallel tests isolated? |
| Evidence | Are request counts, bodies, headers, timestamps, latencies, and app state saved? |
| Limits | Are HTTP stubs clearly distinguished from network/infrastructure fault injection? |

## 20. Conclusion Template

**Dependency and contract:** [service, endpoint, method, request/response schema].

**Test environment:** [Java, JUnit, WireMock version, port, application config].

**Injected fault:** [HTTP status, delay, connection fault, abnormal response, or scenario].

**Client behavior:** [timeouts, retries, backoff, breaker, fallback, and failover].

**Request evidence:** [request count, path, headers, body, idempotency key, and timestamps].

**Business correctness:** [operation state, data, events, and post-fault side effects].

**Recovery:** [stub recovery timestamp, probes, SLIs, and post-recovery backlog].

**Limitations:** [untested network or infrastructure faults, mock server overhead, environment differences].

**Conclusion:** [pass/fail criteria and next actions].

## 21. Key Takeaways

WireMock creates HTTP dependencies with controlled behavior: successful responses, HTTP errors, delays, connection faults, malformed bodies, and fail-then-recover state sequences. Request matching targets the exact endpoint and payload; verification confirms call counts, headers, and request contents.

A reliable test must verify the application's response rather than merely configuring a stub. Measure timeouts, retries, breakers, fallbacks, failover, idempotency, and final data; then return the fake dependency to normal state to verify recovery. Isolate servers, scenarios, and request journals so tests remain repeatable. Finally, clearly state limitations: WireMock proves behavior at the HTTP layer, while packet loss, bandwidth, DNS, routing, replication, and infrastructure failover must be tested in corresponding environments.
