# Isolating Data, Ports, Timeouts, and Asynchronous Results

An HTTP client test passes on a developer's machine but fails intermittently when CI runs in parallel: test A receives JSON enqueued by test B; port `8080` is already in use; a `CompletableFuture` has not completed when the assertion runs; or a 100 ms timeout is skewed by CPU overload on the runner. These are not merely annoying "flaky" tests. They mask real bugs, erode the engineering team's trust in the test suite, and sometimes accidentally call real services.

For repeatable HTTP client testing, you must master **four boundaries**: (1) test data and state, (2) network endpoints/ports, (3) clocks, deadlines, and timeouts, and (4) completion or cancellation of asynchronous operations. Using `MockWebServer`, `WireMock`, `WebClient`, `CompletableFuture`, or `StepVerifier` does not guarantee determinism on its own if any of those four boundaries still shares unintended state.

This lesson belongs to the **Client Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, focusing on designing reliable HTTP clients across URIs, headers, methods, responses, authentication, timeouts, retries, connection management, and observing abnormal network scenarios. Examples favor Java 17, JUnit 5, JDK `HttpClient`, Spring `RestClient`/`WebClient`, Reactor, and MockWebServer. There is no additional `SPECIAL_NOTE`.

> **Goal:** each independent test can accurately describe its **input data**, **target server**, **clock/budget**, **I/O start/end points**, and **number of requests that actually occurred**. Pass/fail outcomes must rely on behavior, not on thread ordering or "sleeping long enough."

## 1. Why are HTTP client tests prone to non-determinism?

Suppose an adapter calls `GET /v1/orders/42` with a 2-second timeout and one retry on `503`. A seemingly simple test has many sources of variance:

| Source of variance | Example | Consequence |
| --- | --- | --- |
| Shared fixture or state | Two tests share the same `MockWebServer` queue | Test receives the wrong response |
| Fixed port | Tests A and B both use `localhost:8080` | Bind failure or calling the wrong service |
| Global client config | One test alters the system proxy/cookie store | Other tests are affected |
| Wall-clock time | `Thread.sleep(100)`, token expiry using `Instant.now()` | Failures depend on runner speed |
| Thread scheduling | Future not yet completed, callback runs after assertion | False pass/false failure |
| Implicit retries | JDK/OkHttp/Spring/SDK or middleware retries automatically | Actual HTTP attempt count differs from expected |
| Socket lifecycle | Unclosed response stream, shared pool | Port/thread/resource leaks |
| Test environment | DNS, TLS CA, proxy, clock skew, external partner | CI fails to reproduce local runs |
| Async cancellation | `cancel()` is called, yet transport still sends the request | Side effects after the test ends |
| Data-dependent behavior | Auto-generated Order ID omitted from assertions | Overly loose assertions fail to catch wrong routing |

### 1.1. Four axes of isolation

```mermaid
flowchart LR
    A["Single test case"] --> B["Data isolation<br/>fixtures / auth / cookies / cache"]
    A --> C["Port isolation<br/>ephemeral loopback server"]
    A --> D["Time isolation<br/>Clock / deadlines / schedulers"]
    A --> E["Async isolation<br/>await / cancel / cleanup"]
    B --> F["Repeatable results"]
    C --> F
    D --> F
    E --> F
```

A test can verify pure Java mapping logic without needing a network port. However, if the goal is to test URI encoding, headers on the wire, TCP reset, or response timeout, you need a **real HTTP exchange against a stub server on loopback**. That is a real network test, even though it does not call a production partner. Choose the right test layer: mapper tests, HTTP mock-exchange tests, and socket tests complement one another; do not force every test to open a port.

### 1.2. Independent test structure pattern

```text
JUnit test case
  -> create isolated fixture, synthetic tenant/token
  -> create isolated MockWebServer, start() to acquire ephemeral port
  -> create isolated HTTP client or inject a clearly scoped builder
  -> enqueue/dispatch test-specific responses
  -> invoke one logical operation
  -> await with a bounded timeout
  -> assert result + actual received requests
  -> close streams / cancel tasks / shutdown server
```

You do not always need to create a brand-new connection pool per test; transport can be reused if mutable state is controlled. However, in isolated testing examples, **test-local client + test-local server** is usually easier to reason about and less order-dependent.

## 2. Data isolation: fixtures are inputs, not shared property

Test data should be **traceable in origin, immutable, and clearly namespaced**. Do not reuse the same mutable `Map`/JSON object modified by multiple tests during execution.

### 2.1. Use synthetic but meaningful data

```json
{
  "id": "ord-test-42",
  "state": "PAID",
  "amount": "125.50",
  "currency": "VND",
  "buyer_id": "buyer-synthetic-7"
}
```

Attributes such as ID, state, and amount need to be specific enough for precise assertions. However, never use production access tokens, session cookies, accounts, or personal data in fixtures; CI logs and assertion failure outputs may be retained for a long time and shared with many people.

### 2.2. Factory returning a fresh object per test

```java
import java.math.BigDecimal;

public final class OrderFixtures {
    private OrderFixtures() {}

    public static PartnerOrderDto paidOrder(String id) {
        return new PartnerOrderDto(
            id, "PAID", new BigDecimal("125.50"),
            "VND", "buyer-synthetic-7");
    }
}
```

`PartnerOrderDto` is a DTO following the module's contract, for example:

```java
import java.math.BigDecimal;
import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerOrderDto(
    String id,
    String state,
    BigDecimal amount,
    String currency,
    @JsonProperty("buyer_id") String buyerId
) {}
```

The `public` top-level types in this lesson are examples placed in separate Java files when integrated into a project. A DTO record has reference-immutable fields, reducing the risk of test A mutating test B's fixture. For mutable `List` or `Map` fields, make defensive copies if the object is shared.

### 2.3. Avoid mutable statics and order-dependent tests

```java
// ANTI-PATTERN
static final Map<String, String> TEST_TOKENS = new HashMap<>();

@Test
void testA() {
    TEST_TOKENS.put("tenant", "tenant-A");
}

@Test
void testB() {
    assertEquals("tenant-A", TEST_TOKENS.get("tenant"));
}
```

`testB` depends on `testA` running first. When run standalone or with JUnit parallel execution, the outcome is no longer deterministic. Replace this with per-method fixtures or `@BeforeEach` initialization for each test; share only immutable constants.

### 2.4. Do not share the same principal, cookie jar, or cache across two tenants

If the client holds a `CookieManager`, `Authorization`, token refresh cache, or application cache, you must control their scope. For example:

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

HttpClient tenantAClient = HttpClient.newBuilder()
    .cookieHandler(new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpClient tenantBClient = HttpClient.newBuilder()
    .cookieHandler(new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

These are two independent cookie stores for testing. Cookie domain/path/scheme rules do not partition sessions by port; simply using two ephemeral ports on the same hostname is not enough to test tenant isolation if the client shares a cookie jar. A cookie-scope test must **actually verify the headers that were sent**, rather than merely seeing two distinct client instances.

### 2.5. Isolate framework-held state

| State | Common mistake | How to handle |
| --- | --- | --- |
| Spring Security context | Test A sets a user and does not clear it | Use test support or `SecurityContextHolder.clearContext()` after the test |
| MDC / tracing context | Trace ID or tenant context lingers in thread pool | Close scope/clear MDC, use proper context propagation |
| Static singleton auth cache | Token A gets used in test B | Inject test-local cache/provider or reset per contract |
| Caffeine/Redis | Stale entry causes cache hit instead of sending HTTP | Per-test namespace/instance and cleanup |
| HTTP cookies | Global cookie jar shared by multiple principals | Separate CookieManager or explicit valid clearing |
| Feature flags | Test mutates global flag | Inject immutable config per test |
| System properties | `http.proxyHost` changes process-wide | Avoid global changes; use per-client config |
| Clock/timezone/locale | Relies on CI machine timezone | Inject `Clock`, configure locale explicitly |

For shared Redis or databases in integration tests, use a random namespace/key prefix per test suite and clean up in `finally`/lifecycle hooks. Do not wipe the entire shared database to "reset tests" if other suites are running concurrently.

## 3. Port isolation: use ephemeral ports instead of fixed numbers

In real socket tests, letting the operating system pick an available port is the safest approach:

```java
MockWebServer upstream = new MockWebServer();
upstream.start(); // OS selects an ephemeral port.

String baseUrl = upstream.url("/").toString();
// Example: http://127.0.0.1:49152/ or the corresponding loopback hostname.
```

Do not hardcode port `8080` or `9090`, or assume the address is always `127.0.0.1` if the server returns another valid URI. Use the **exact URL provided by the stub** to match the test's host, port, and protocol.

### 3.1. Why not "grab a port then release it" yourself?

```java
// ANTI-PATTERN: TOCTOU race
int port;
try (ServerSocket s = new ServerSocket(0)) {
    port = s.getLocalPort();
}
server.start(port); // Another process may claim the port after close.
```

Once `ServerSocket(0)` closes, the port becomes available for allocation to other processes. This is a race between check and use. Let the stub itself bind port 0 and keep the socket open throughout the test.

### 3.2. JUnit 5 test-local MockWebServer lifecycle

```java
import java.io.IOException;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class PartnerHttpFixture {
    MockWebServer partner;

    @BeforeEach
    void startServer() throws IOException {
        partner = new MockWebServer();
        partner.start();
    }

    @AfterEach
    void stopServer() throws IOException {
        if (partner != null) {
            partner.shutdown();
        }
    }
}
```

In JUnit 5, test instances are created per method under the default lifecycle. Do not switch to `@TestInstance(PER_CLASS)` and share mutable fields with parallel execution without accounting for concurrency. When a test starts a server inside a method, use `try/finally` or `try-with-resources` if the library version supports AutoCloseable.

### 3.3. Mock server receiving a real request from JDK HttpClient

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class EphemeralPortHttpClientTest {
    @Test
    void usesOnlyThePortOwnedByItsLocalServer() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ready"));
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/health").uri())
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertEquals("ready", response.body());
            RecordedRequest recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("/health", recorded.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

This test **actually** goes through the loopback HTTP socket, request-target, and JDK client parser. It does not yet verify TLS/certificates or outbound Internet access. Never replace `server.url(...).uri()` with a production host in a fixture and let the test depend on an external network.

## 4. Two servers to test redirects, tenants, and isolation

Some bugs only surface when an HTTP client must choose between two destinations—for example, redirecting to a different host/port, failover, or cookie session scoping. Use two independent servers:

```java
MockWebServer source = new MockWebServer();
MockWebServer target = new MockWebServer();
source.start();
target.start();

try {
    source.enqueue(new MockResponse()
        .setResponseCode(302)
        .addHeader("Location", target.url("/collect")));
    // Credential-bearing client uses Redirect.NEVER and a policy checking
    // each Location before sending a new request.
} finally {
    source.shutdown();
    target.shutdown();
}
```

**Two different ports are two different HTTP origins** even on the same hostname. When testing credential protection, assert:

1. Source receives the request with the properly scoped token.
2. An out-of-allowlist target receives **0** requests, or at least receives no credentials per the contract.
3. The app rejects or handles cross-origin redirects according to the chosen policy.
4. `Authorization`, `Cookie`, `Proxy-Authorization`, or API keys are never automatically copied to the target.

Do not treat "client threw `SecurityException`" as sufficient proof: if the secret was already sent to the target before the exception was thrown, the test must still fail.

## 5. Time: distinguish four timeout types in a single test

| Timeout | What does it govern? | How to test it? |
| --- | --- | --- |
| **Connect timeout** | Time to establish a connection when opening a new connection is required | Controlled network/proxy connect fault; not just delaying response headers |
| **Response/read timeout** | Time waiting for response/bytes, transport-dependent | Stub delaying headers/body or aborting the stream |
| **Request/operation deadline** | Total time for a single attempt or an entire logical operation | Budget/Clock/Scheduler and error category |
| **Test harness wait timeout** | How long the test itself is allowed to wait for an assertion/future | `Future.get(timeout)`, `StepVerifier.verify(Duration)`, `takeRequest(timeout)` |

These timeout types do not substitute for one another. A test failing with `Future.get(1, SECONDS)` timeout only proves **the test did not wait long enough**; it does not prove the HTTP client cancelled the request. Conversely, an HTTP `request.timeout(300ms)` can throw an exception before the test harness `get(3s)` expires.

### 5.1. Deadline diagram

```text
Logical operation deadline: 3.0 s
  attempt 1: acquire -> connect -> request -> 503   (0.4 s)
  backoff:                                         (0.2 s)
  attempt 2: acquire -> request -> slow headers     (1.5 s)
  backoff:                                         (0.4 s)
  remaining budget: 0.5 s
  attempt 3 must not start with a fresh 3.0 s deadline
```

If each retry resets the full operation deadline, total duration can exceed the SLO. In retry tests, you must **assert both the attempt count and the budget**; do not merely assert the final outcome after a few seconds.

### 5.2. Do not use sleep duration as a stopwatch

```java
// ANTI-PATTERN
var future = client.sendAsync(request,
    HttpResponse.BodyHandlers.ofString());
Thread.sleep(100);
assertTrue(future.isDone()); // Depends on CI speed.
```

`Thread.sleep(100)` is a request to the scheduler to wait at least that duration, not synchronization with event completion. If the runner pauses or the network handshake is slow, the test can fail intermittently. Use `future.get(...)` to await completion, `CountDownLatch` or `StepVerifier` for signals, and an injected `Clock` for business time.

## 6. Testing a real HTTP timeout with a bounded JUnit wait

The following example tests a `java.net.http.HttpClient` HTTP request timing out because the **local server is slow to send response headers**. Two limits are kept distinct:

- `HttpRequest.timeout(Duration.ofMillis(400))`: the client itself enforces the timeout.
- `future.get(3, SECONDS)`: JUnit waits for a bounded result so the test never hangs.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class AsyncHttpTimeoutTest {
    @Test
    void clientTimesOutBeforeTestHarnessDeadline() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setHeadersDelay(4, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("late"));
        server.start();

        CompletableFuture<HttpResponse<String>> future = null;
        try {
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/slow").uri())
                .timeout(Duration.ofMillis(400))
                .GET()
                .build();

            future = client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
            CompletableFuture<HttpResponse<String>> pending = future;

            ExecutionException failure = assertThrows(
                ExecutionException.class,
                () -> pending.get(3, TimeUnit.SECONDS));
            assertInstanceOf(
                HttpTimeoutException.class, failure.getCause());
        } finally {
            if (future != null && !future.isDone()) {
                future.cancel(true);
            }
            server.shutdown();
        }
    }
}
```

This is an example of a **request timeout after TCP may already be connected**, not a connect timeout test. `get(...)` can throw `TimeoutException` if the **harness** waits too briefly; that is a different failure from `ExecutionException` wrapping `HttpTimeoutException` raised by the client. For other JDK/HTTP transport variants, verify the actual exception wrapper.

### 6.1. Why not assert exact wall-clock time?

Do not write:

```java
long elapsedMs = /* System.nanoTime() delta */;
assertEquals(400, elapsedMs);
```

Wall-clock time is affected by scheduling, GC, connection setup, thread contention, and CI virtualization. For network integration tests, assert that **the client timeout triggers within a reasonably wide wait bound**. For budget/retry calculation algorithms, use a fake clock/scheduler to assert exact time boundaries without actually waiting.

### 6.2. `assertTimeout` and `assertTimeoutPreemptively` are not the same

JUnit Jupiter provides `assertTimeout(Duration, Executable)` and `assertTimeoutPreemptively(Duration, Executable)`.

- `assertTimeout` executes on the calling thread and checks elapsed duration; it **does not interrupt** a blocking HTTP call. If I/O hangs indefinitely, the entire test can still hang.
- `assertTimeoutPreemptively` runs the code on a separate thread and reports a timeout at the limit; however, **you should not rely on preemptive timeout for guaranteed I/O cleanup**, and the other thread may lack Spring transaction/security/ThreadLocal context.
- For asynchronous HTTP operations, prefer a **real client deadline** plus `Future.get(timeout)`/`StepVerifier.verify(Duration)`. Cancellation and resource closing must still be handled.

Do not use JUnit timeouts as a timeout management mechanism for production HTTP clients. It is a **harness safeguard**, not a replacement for `HttpClient`/`RestClient`/`WebClient` transport configuration.

## 7. Fake clocks: test expiry and retry budgets without real waiting

Not every "timeout" is a network timeout. Token expiration, cache TTL, `Retry-After`, circuit breaker reset, and total deadlines are **time-based logic**. If code calls `Instant.now()` directly, tests depend on the system clock and become hard to verify right at boundaries.

### 7.1. Inject `Clock` into pure Java logic

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class TokenExpiryPolicy {
    private final Clock clock;
    private final Duration refreshSkew;

    public TokenExpiryPolicy(Clock clock, Duration refreshSkew) {
        this.clock = Objects.requireNonNull(clock);
        this.refreshSkew = Objects.requireNonNull(refreshSkew);
        if (refreshSkew.isNegative()) {
            throw new IllegalArgumentException("Negative skew");
        }
    }

    public boolean refreshNeeded(Instant expiresAt) {
        Objects.requireNonNull(expiresAt);
        return !clock.instant()
            .plus(refreshSkew)
            .isBefore(expiresAt);
    }
}
```

Boundary test without sleeping:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TokenExpiryPolicyTest {
    @Test
    void refreshesExactlyAtExpiryMinusSafetySkew() {
        Instant expiry = Instant.parse(
            "2030-06-01T10:00:00Z");

        TokenExpiryPolicy before = new TokenExpiryPolicy(
            Clock.fixed(
                Instant.parse("2030-06-01T09:59:29Z"),
                ZoneOffset.UTC),
            Duration.ofSeconds(30));
        TokenExpiryPolicy onBoundary = new TokenExpiryPolicy(
            Clock.fixed(
                Instant.parse("2030-06-01T09:59:30Z"),
                ZoneOffset.UTC),
            Duration.ofSeconds(30));

        assertFalse(before.refreshNeeded(expiry));
        assertTrue(onBoundary.refreshNeeded(expiry));
    }
}
```

`Clock.fixed` verifies the time formula down to the exact boundary without making TCP calls or waiting 30 seconds. This test is a **policy unit test**, not an HTTP timeout test. If production uses a scheduler for retry delays, inject the scheduler or use corresponding virtual time—do not just inject `Clock` while leaving `Thread.sleep` inside retry code.

### 7.2. Difference between wall-clock and monotonic elapsed time

- `Instant.now(clock)` is appropriate for timestamps, UTC token expiry, `Retry-After` HTTP-dates, and absolute-time scheduling.
- `System.nanoTime()` or a monotonic `Ticker` is appropriate for computing **elapsed duration** and deadlines when the system clock may be adjusted by NTP/VM.
- In virtual-time tests, the clock and scheduler **must stay consistent**; faking the clock while retry backoff still uses a real scheduler can make tests slow/flaky.

Do not treat `System.currentTimeMillis()` as a reliable latency stopwatch. In business policy tests, verify calculations with an injected clock; in network tests, use real client timeouts and harness bounds.

## 8. Asynchronous results: await completion, do not guess timing

With JDK `HttpClient.sendAsync(...)`, the call returns `CompletableFuture<HttpResponse<T>>`. The result may not be immediately ready. The test must establish:

1. When the asynchronous operation is actually initiated.
2. What condition marks success.
3. How exceptions are wrapped/propagated to the future.
4. The wait time limit.
5. Cancellation/cleanup behavior if the test fails.

### 8.1. Successful outcome with `get(timeout)`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class AsyncGetResultTest {
    @Test
    void awaitsHttpResultAndChecksRecordedRequest() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"ord-42\"}"));
        server.start();

        CompletableFuture<HttpResponse<String>> future = null;
        try {
            HttpClient http = HttpClient.newHttpClient();
            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/v1/orders/ord-42").uri())
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

            future = http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
            HttpResponse<String> result = future.get(
                3, TimeUnit.SECONDS);

            assertEquals(200, result.statusCode());
            assertEquals("{\"id\":\"ord-42\"}", result.body());
            var recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("/v1/orders/ord-42", recorded.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            if (future != null && !future.isDone()) {
                future.cancel(true);
            }
            server.shutdown();
        }
    }
}
```

`get(timeout, unit)` returns the result or throws `InterruptedException`, `ExecutionException`, or `TimeoutException`. `join()` takes no deadline and wraps failures in `CompletionException`; in tests involving network I/O, use `get(timeout)` or an outer bounded timeout with cleanup to prevent CI from hanging.

### 8.2. Distinguishing three "timeout" outcomes

| Symptom | Common meaning | What to check |
| --- | --- | --- |
| `ExecutionException(HttpTimeoutException)` | HTTP request timeout from the JDK client | Request `timeout` and response delay |
| `TimeoutException` directly from `future.get(3s)` | Harness has not received future completion after 3s | Whether client has a timeout and whether cancel/cleanup runs |
| `CancellationException` | Future was cancelled or terminal cancellation propagated | Whether a request was already sent and whether side effects occurred |

If you want to assert a specific error, unwrap the exact cause. Do not use `assertThrows(Exception.class, ...)`: all three types will pass and the test fails to distinguish a client bug from a test infrastructure issue.

### 8.3. Cancellation is best-effort, not a rollback

`CompletableFuture.cancel(true)` on `sendAsync` is a cancellation request; the JDK HTTP client may attempt to stop the exchange/close the stream/connection per protocol, but it does not guarantee that all side effects of the request have been reverted. A `POST` request may already have been committed upstream before the client cancels or times out.

Therefore:

- Cancellation tests verify **future/subscription lifecycle** and contract-defined cleanup.
- Idempotency/replay safety tests verify **business behavior**, not just future state.
- Never retry a mutation thinking `cancel(true)` proves the server never received the request.
- When using HTTP/2, cancelling a stream does not necessarily close the shared TCP connection.

## 9. Do not lock tests to future completion order

Two GET requests to two resources can complete in any order. Tests must assert results **by request identity**, not assume the first response belongs to whichever request was initiated first.

### 9.1. MockWebServer `Dispatcher` routing by path

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class ConcurrentRequestsIsolationTest {
    @Test
    void routesResponsesByPathNotArrivalOrder() throws Exception {
        MockWebServer server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return switch (request.getPath()) {
                    case "/orders/A" -> new MockResponse()
                        .setResponseCode(200).setBody("result-A");
                    case "/orders/B" -> new MockResponse()
                        .setResponseCode(200).setBody("result-B");
                    default -> new MockResponse().setResponseCode(404);
                };
            }
        });
        server.start();

        CompletableFuture<HttpResponse<String>> a = null;
        CompletableFuture<HttpResponse<String>> b = null;
        try {
            HttpClient http = HttpClient.newBuilder().build();
            HttpRequest reqA = HttpRequest.newBuilder(
                    server.url("/orders/A").uri())
                .timeout(Duration.ofSeconds(3)).GET().build();
            HttpRequest reqB = HttpRequest.newBuilder(
                    server.url("/orders/B").uri())
                .timeout(Duration.ofSeconds(3)).GET().build();

            a = http.sendAsync(
                reqA, HttpResponse.BodyHandlers.ofString());
            b = http.sendAsync(
                reqB, HttpResponse.BodyHandlers.ofString());

            CompletableFuture.allOf(a, b).get(
                4, TimeUnit.SECONDS);
            assertEquals("result-A", a.join().body());
            assertEquals("result-B", b.join().body());

            var first = server.takeRequest(2, TimeUnit.SECONDS);
            var second = server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertEquals(Set.of("/orders/A", "/orders/B"),
                Set.of(first.getPath(), second.getPath()));
            assertEquals(2, server.getRequestCount());
        } finally {
            if (a != null && !a.isDone()) a.cancel(true);
            if (b != null && !b.isDone()) b.cancel(true);
            server.shutdown();
        }
    }
}
```

`MockWebServer.enqueue(...)` is a queue ordered by when requests **arrive at the server**, not the order in which code calls `sendAsync`. Using a route-based dispatcher lets the test deterministically resolve each request's outcome even when threads are scheduled differently. This test does not prove arrival order; that is the whole point.

### 9.2. Do not use `allOf` and then ignore failed futures

`CompletableFuture.allOf(futures...)` completes when all associated futures have completed; if any fails, the aggregate future completes exceptionally. After `allOf(...).get(timeout)`, inspect each result or error by identity. One failing HTTP call should not cause assertions on the other HTTP call to be skipped if the test needs to report both; use `handle(...)`/result wrappers when you need to collect all outcomes.

If production requires *fail-fast cancellation* rather than waiting for all calls, test that behavior separately. Do not assume `allOf` automatically cancels remaining futures when one future fails.

## 10. WebClient and Reactor: subscription is the starting point, not creating `Mono`

`WebClient` returns a publisher; a newly constructed `Mono<Order>` typically has **not** sent an HTTP request yet. `StepVerifier` is the tool for testing reactive signals and can enforce a bounded timeout for verification. To prove real HTTP activity, combine it with a listening server and `RecordedRequest`.

### 10.1. Local socket test: before and after subscription

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientAsyncIsolationTest {
    @Test
    void requestStartsOnSubscriptionAndCompletesWithinBudget()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-test-42\"}"));
        server.start();

        try {
            WebClient web = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

            Mono<String> operation = web.get()
                .uri("/v1/orders/{id}", "ord-test-42")
                .retrieve()
                .bodyToMono(String.class);

            // Publisher is only declared; HTTP has not executed yet.
            assertEquals(0, server.getRequestCount());

            StepVerifier.create(operation)
                .expectNext("{\"id\":\"ord-test-42\"}")
                .expectComplete()
                .verify(Duration.ofSeconds(5));

            var recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals(
                "/v1/orders/ord-test-42", recorded.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test requirements: Spring WebFlux, Reactor Netty (or another actually configured HTTP connector), and `reactor-test` in test scope. `StepVerifier.verify(Duration)` is the **test verifier's limit**; if the client request lacks a timeout/response budget, the verifier timeout does not guarantee that sockets and background I/O stopped immediately. Configure timeouts at the client or use-case layer and verify cancellation.

### 10.2. `Mono.timeout`, HTTP timeout, and StepVerifier timeout are three distinct layers

```java
Mono<String> bounded = web.get()
    .uri("/slow")
    .retrieve()
    .bodyToMono(String.class)
    .timeout(Duration.ofSeconds(2));

StepVerifier.create(bounded)
    .expectNext("ok")
    .expectComplete()
    .verify(Duration.ofSeconds(4));
```

In the example above, `Mono.timeout(2s)` can cancel the subscription when no signal arrives on time; `verify(4s)` bounds how long the test waits. Reactor Netty's `HttpClient.responseTimeout(...)` is a policy at the HTTP transport layer and is not entirely synonymous with `Mono.timeout`, especially for streaming. Do not write a test with two identical timeouts and assert the exception source; choose a wide enough separation and assert at the right layer.

### 10.3. Do not use `block()` as a convenient synchronization shortcut

`block(Duration)` can be useful at the boundary of a **purely blocking test**, but avoid calling `block()` in code executing on the Reactor event loop, and avoid using `block()` to mask a production flow that requires reactive context. If the behavior under test is retry/timeout/cancellation/backpressure of the pipeline, `StepVerifier` expresses signals far more clearly.

## 11. Virtual time for Reactor retry/backoff, not for real networking

`StepVerifier.withVirtualTime` replaces Reactor's time scheduler with a virtual scheduler within the test scope. It lets you test `Mono.delay`, `timeout`, or `Retry.backoff` **without waiting in real time**. It **does not speed up TCP sockets, DNS, TLS, or partner servers** and cannot replace real HTTP integration tests.

### 11.1. Deterministic retry/backoff example

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class ReactorRetryVirtualTimeTest {
    @Test
    void retriesTwiceWithoutWaitingForRealSeconds() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Mono.defer(() -> {
                    int attempt = attempts.incrementAndGet();
                    return attempt < 3
                        ? Mono.<String>error(
                            new IOException("temporary failure"))
                        : Mono.just("recovered");
                }).retryWhen(
                    Retry.backoff(2, Duration.ofSeconds(1))
                        .jitter(0.0)))
            .thenAwait(Duration.ofSeconds(5))
            .expectNext("recovered")
            .verifyComplete();

        assertEquals(3, attempts.get());
    }
}
```

In Reactor `Retry.backoff(2, ...)`, `2` is the **number of additional retries**, so total attempts can be 3. Backoff can grow exponentially and jitter adds randomness; `jitter(0.0)` eliminates the random source in this policy test. The `5 seconds` value is **virtual time**, not 5 real seconds of test sleeping.

Key point: build the publisher **inside the supplier** passed to `withVirtualTime` so Reactor's scheduler picks up virtual time at the right moment. If you build the pipeline/time-based scheduler beforehand and capture the real scheduler, advancing virtual time may not behave as expected.

### 11.2. Virtual-time tests do not prove retries over HTTP

The test above only tests the **retry orchestration algorithm**. To verify how many attempts the HTTP client actually sends, add an integration test:

```text
MockWebServer:
  response 1: 503 Service Unavailable
  response 2: 200 OK
Adapter with configured retry policy:
  call GET once logically
Assert:
  final result = success
  server.getRequestCount() = 2
  each RecordedRequest has correct URI, headers, idempotency context
```

Never build a test suite containing only virtual retry policy tests with zero tests proving the retry code is actually wired to a real WebClient/RestClient.

### 11.3. Virtual timeout test for a Mono that never emits a signal

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorTimeoutVirtualTimeTest {
    @Test
    void timesOutAStuckPublisherUsingVirtualTime() {
        StepVerifier.withVirtualTime(() ->
                Mono.<String>never()
                    .timeout(Duration.ofSeconds(2)))
            .thenAwait(Duration.ofSeconds(2))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

This tests a **reactive operator timeout**, not an HTTP read timeout. It proves the timeout operator emits an error after a virtual duration when the publisher emits nothing. To test socket timeouts, use a slow HTTP stub and transport policy as in sections 6 and 10.

## 12. Asynchronous cancellation: verify outcomes after cancellation

Cancellation is often an important branch of logic that is hard to test:

- Caller disconnects.
- Operation deadline expires.
- Bulkhead/circuit breaker rejects or short-circuits the flow.
- `take(1)` stops a stream after the first element.
- A logical operation picks the fastest result and cancels remaining calls.

### 12.1. Deterministic `Mono` cancellation test without opening a socket

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class CancellationUnitTest {
    @Test
    void cancellationInvokesPublisherCleanup() {
        AtomicBoolean cancelled = new AtomicBoolean();
        Mono<String> never = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(never)
            .thenCancel()
            .verify();

        assertTrue(cancelled.get());
    }
}
```

This test verifies the **Reactor cancellation signal** and cleanup callback; it does not prove a real HTTP request was cancelled. A stream already processed upstream may still leave side effects; do not take `doOnCancel` as proof that a transaction did not commit.

### 12.2. To test HTTP streaming cleanup

A real socket test should:

1. Have the server begin sending a delayed/chunked body via `MockResponse`/streaming stub.
2. Have the client subscribe and start receiving data.
3. Have the client cancel at a deterministic condition (after one element/chunk).
4. Await a cancel/cleanup signal via the connector's **API/metrics** with a bounded timeout.
5. Verify that active/pending pool counts are not held forever, or that response resources are released.

Do not assert "the TCP connection must close immediately" for every client: HTTP/2 can cancel a stream while keeping the TCP session open; HTTP/1.1 keep-alive/pooling also has its own lifetime policy. Test **resource safety**, not transport details unguaranteed by the contract.

### 12.3. Future completion may run late after the test finishes

If a test simply calls:

```java
client.sendAsync(request, BodyHandlers.ofString());
// Future not retained, not awaited, not cancelled.
```

the request may continue after `@AfterEach`, hitting an already shut-down MockWebServer or leaking into another test's state. Always **retain the handle**, await/verify terminal state, and cancel in `finally` when needed. Similarly, never call `Mono.subscribe()` and discard the `Disposable` if the test does not know when the pipeline finishes.

## 13. Spring Boot: use the real configured client builder while still isolating ports

In Spring Boot 3.2+/Spring Framework 6.1+, the Boot-injected `RestClient.Builder` may carry `ObservationRegistry`, customizers, and transport settings. A test creating a raw `RestClient.builder()` outside the context still sends HTTP requests over a socket, yet may **bypass** timeouts, SSL, proxies, auth interceptors, or Micrometer instrumentation used in production.

### 13.1. Integration test using Boot-managed builder and ephemeral stub

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.client.RestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
class BootManagedRestClientPortTest {
    @Autowired
    RestClient.Builder bootBuilder;

    @Test
    void injectedBuilderCanCallItsOwnEphemeralStub()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("from-stub"));
        server.start();

        try {
            RestClient client = bootBuilder.clone()
                .baseUrl(server.url("/").toString())
                .build();

            String result = client.get()
                .uri("/v1/ping")
                .retrieve()
                .body(String.class);

            assertEquals("from-stub", result);
            var recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("/v1/ping", recorded.getPath());
        } finally {
            server.shutdown();
        }
    }
}
```

`clone()` is used to avoid mutating the state of a builder instance that another test or bean might still use. If your version does not support that API, obtain a fresh builder via an appropriate provider/test configuration. This is a **test skeleton** requiring a valid Boot application context; it was not executed in this lesson. If the app has default custom interceptors requiring real tokens, configure a safe synthetic token provider instead of calling a real partner.

### 13.2. When to use `@DynamicPropertySource`?

If the production client bean is built at startup from the `partners.orders.base-url` property, creating a new client inside the test might **fail to test the real production bean**. In that case:

1. Start the stub **before the Spring ApplicationContext reads the property**.
2. Register the dynamic URL via `@DynamicPropertySource` or the dynamic property injection mechanism supported by your version.
3. Inject **the exact gateway/client bean** used by the application.
4. Tear down the server after all tests sharing that context, or isolate contexts when URLs differ.

An illustrative pattern:

```java
import java.io.IOException;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
class ProductionWiringTest {
    static final MockWebServer SERVER = new MockWebServer();

    static {
        try {
            SERVER.start();
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void overridePartnerUrl(DynamicPropertyRegistry registry) {
        registry.add(
            "partners.orders.base-url",
            () -> SERVER.url("/").toString());
    }

    @AfterAll
    static void shutdown() throws IOException {
        SERVER.shutdown();
    }

    // @Autowired the exact production PartnerOrdersHttpGateway bean.
    // Each test enqueues responses and asserts RecordedRequest per contract.
}
```

Because a `@DynamicPropertySource` method is static and runs while preparing the Spring context, do **not** expect `@BeforeEach` to start the server after the context has already read the property. The static pattern above keeps the server running from class initialization; only use it when lifecycle and context caching are properly controlled.

If multiple test classes have different dynamic URLs yet Spring Test might reuse an existing context, design distinct keys/configurations or apply `@DirtiesContext` intentionally. Do not overuse `@DirtiesContext` on every test just to avoid understanding shared state: it slows the test suite down significantly.

### 13.3. Boot-managed WebClient builder

For `WebClient`, inject `WebClient.Builder` from the context rather than calling `WebClient.builder()` yourself if the goal is to test production customizers/observability. Configure the stub URL on a per-test isolated builder, use `StepVerifier` with bounded verify, and inspect `RecordedRequest` as in section 10. Avoid swapping out the connector/codec in tests if the bug resides in the production connector/codec configuration.

## 14. Thread synchronization: control event timing with signals

To test concurrency, tests sometimes need to force two operations to start together or pause a callback until a specific state is ready. `Thread.sleep` does not guarantee an event occurred; use synchronization primitives:

| Primitive | Purpose | When to use |
| --- | --- | --- |
| `CountDownLatch` | Wait for one or N signals | Confirm workers have reached a checkpoint |
| `CyclicBarrier` | Let N participants pass a barrier together | Intentionally test concurrent interleaving |
| `Phaser` | Flexibly synchronize multiple phases | Multi-step concurrency scenarios |
| `CompletableFuture` | Represent async completion/result/error | Async HTTP and composition |
| `AtomicInteger/AtomicBoolean` | Simple thread-safe state | Counting callbacks, cancellations, attempts |
| Reactor `StepVerifier` | Reactive next/error/complete/cancel signals | WebClient/Mono/Flux |
| `VirtualTimeScheduler` | Advance Reactor scheduled time | Retry/backoff/timeout operator tests |

### 14.1. `CountDownLatch` instead of `Thread.sleep`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ExplicitSignalTest {
    @Test
    void waitsForWorkerSignalInsteadOfGuessingSchedule()
            throws Exception {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<String> result = pool.submit(() -> {
                started.countDown();
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Release signal not received");
                }
                return "done";
            });

            assertTrue(started.await(2, TimeUnit.SECONDS));
            // Test knows the worker has started, rather than guessing timing.
            release.countDown();
            assertEquals("done", result.get(3, TimeUnit.SECONDS));
        } finally {
            release.countDown();
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(3, TimeUnit.SECONDS));
        }
    }
}
```

This is a concurrency unit test, not an HTTP test. It illustrates controlling interleaving at the application layer. When an HTTP application uses a custom executor, add tests with a local HTTP stub to verify context propagation, pool saturation, and cancellation in practice.

### 14.2. Do not assume `CountDownLatch` solves every race

A latch indicates a thread emitted a signal; it does not prove all side effects are committed or all callbacks have finished. Place the signal **after** the event you intend to observe, and await the future/publisher terminal state. Never reuse the same latch across multiple test runs unless it is explicitly reset.

### 14.3. In parallel tests, avoid asserting network arrival order

If two requests are independent, verify:

- Responses by request IDs/paths.
- The set of routes received by the stub.
- Attempt counts.
- Completion within the deadline.

Do not assert `firstRecordedRequest.path == "/A"` simply because the code invoked A before B, unless the contract itself requires that ordering and the code uses explicit synchronization/sequencing.

## 15. Retries, deadlines, and idempotency: isolate state across attempts

One HTTP operation can send multiple requests when retries occur. Tests must clarify:

- **Logical operation:** a single business request from the caller.
- **HTTP attempt:** an actual request sent over the wire.
- **Retry decision:** which errors/statuses may be retried, and under what limits.
- **Outcome uncertainty:** the client not receiving a response does not prove the server failed to commit.

### 15.1. Policy matrix

| Operation/error | Generally safe to retry? | Key condition |
| --- | --- | --- |
| Idempotent GET hitting `503` | Yes | Bounded attempts, backoff, budget |
| GET hitting `404` | Usually no | Unless a defined eventual consistency contract applies |
| GET hitting `429` | Yes | `Retry-After`, rate-limit policy |
| POST payment timeout after sending body | **No automatic retry** | Idempotency key + reconciliation |
| Idempotent PUT by resource | Yes | Replayable body, server contract, and concurrency control |
| PATCH depending on payload | Depends | Not all PATCH operations are idempotent |
| TLS certificate validation failure | No | Fix trust/config; do not trigger a retry storm |
| Connect refused before sending bytes | Yes under policy | Still account for total budget and failover target |

### 15.2. Assert attempts via the server, not only the final result

Suppose the retry policy lives in the adapter. Test:

```text
server.enqueue(503)
server.enqueue(200)
call gateway.getOrder("ord-test-42") once
assert result == expected order
assert server.getRequestCount() == 2
assert first and second request URI == /orders/ord-test-42
assert Authorization scoped correctly on both
assert Idempotency-Key stable if the operation requires it
```

Do not substitute two mapper calls with different DTOs for two HTTP attempts. If the HTTP client/SDK also performs implicit retries, the `RecordedRequest` count may exceed expectations; audit retries across **all** layers instead of bumping the asserted count just to make the test pass.

### 15.3. Retry backoff tests do not need real networking on every branch

A solid strategy:

1. Unit test the retry policy with a fake clock/scheduler or `StepVerifier.withVirtualTime`: verify attempt counts, policy, backoff, jitter, and deadline.
2. A few integration tests through MockWebServer: verify real HTTP request wiring, `429/503` response handling, replayable bodies, and auth headers.
3. Selective fault-injection tests: TCP reset/slow headers/stream abort, verifying the appropriate decision.

Inject the randomness source or disable jitter in policy unit tests, while keeping jitter enabled in production to prevent synchronized retry storms. Do not tie real network tests to delays of just a few milliseconds.

### 15.4. Idempotency key belongs to the logical operation

For idempotent POST operations, generate the key **once per logical operation**, not a fresh key on each attempt:

```java
String logicalRequestId = "payment-test-42";
String idempotencyKey = "idem-" + logicalRequestId;

// Retry policy reuses idempotencyKey across every attempt.
// Test reads RecordedRequest of EACH attempt and compares the header.
```

Do not use `UUID.randomUUID()` inside the retry loop and merely assert "each attempt has a header"—the test would miss a severe business bug where every retry is treated as a brand-new transaction. Use a deterministic test key and assert equality across attempts.

## 16. Isolating authentication, cookies, caches, and tracing in parallel runs

HTTP client test isolation is not just giving each test its own JSON fixture. **Client instances, cookie jars, credential providers, caches, and tracing contexts** can also retain state across calls.

### 16.1. Common state leak vectors

| Shared state | Symptom | What the test must prove |
| --- | --- | --- |
| Global `RestClient.defaultHeader(Authorization, tokenA)` | Tenant B receives token A | Each request's header belongs to the right principal |
| Mutable singleton token provider | Concurrent requests get the wrong token | Correct provider scoping/immutability |
| Global `CookieManager` | Session A appears in request B | Per-principal/tenant cookie store or cookies disabled |
| Shared Redis cache keyed only by URL | Response A served to B | Authenticated key partitioning or no caching |
| Reactor Context / ThreadLocal | Trace/tenant context bleeds across requests | Proper context propagation and cleanup |
| Global client interceptor | One test adds a filter and another test picks it up | Build a fresh instance or restore configuration |
| Shared `MockWebServer` dispatcher/queue | Request B consumes response A | Isolated stub or deterministic router |

### 16.2. Two requests to the same resource with different tokens

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class TenantHeaderIsolationTest {
    @Test
    void eachRequestCarriesOnlyItsOwnCredential()
            throws Exception {
        MockWebServer partner = new MockWebServer();
        partner.enqueue(new MockResponse()
            .setBody("A"));
        partner.enqueue(new MockResponse()
            .setBody("B"));
        partner.start();

        try {
            HttpClient http = HttpClient.newHttpClient();
            var uri = partner.url("/v1/orders/42").uri();

            HttpRequest forA = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Authorization", "Bearer test-token-A")
                .GET().build();
            HttpRequest forB = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Authorization", "Bearer test-token-B")
                .GET().build();

            http.send(forA, HttpResponse.BodyHandlers.ofString());
            http.send(forB, HttpResponse.BodyHandlers.ofString());

            var a = partner.takeRequest(2, TimeUnit.SECONDS);
            var b = partner.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(a);
            assertNotNull(b);
            assertEquals("Bearer test-token-A",
                a.getHeader("Authorization"));
            assertEquals("Bearer test-token-B",
                b.getHeader("Authorization"));
        } finally {
            partner.shutdown();
        }
    }
}
```

This illustrative test runs **sequentially**, because when requests to the same path execute concurrently, you cannot assume request A arrives at the server before B. For a concurrency test, attach a test-specific request correlation ID and assert mapping by ID, or use separate routes/dispatcher instead of relying on request arrival order.

This test verifies the **headers sent**; it does not by itself prove business authorization on the server. For shared cookie jars or caches, add real tests ensuring identities do not leak across requests.

### 16.3. Header secrets in test output

The test credentials above are **synthetic** strings; never use production tokens. When assertions fail, avoid dumping raw `Authorization` values or full HTTP headers into CI logs. Asserting against synthetic values in tests is acceptable, whereas production tracing/logging filters must redact `Authorization`, `Cookie`, `Proxy-Authorization`, `X-Api-Key`, and signed URL queries.

### 16.4. Do not rely on implicit `SecurityContextHolder`/MDC in async callbacks

A test thread's `ThreadLocal` does not automatically propagate to every callback thread. With WebClient/Reactor, context propagation depends on Reactor Context and Spring/Micrometer integration; with `CompletableFuture`, it depends on executors/decorators. Tests must establish principal/correlation context **using the production mechanism**, rather than just setting a `ThreadLocal` in the test and assuming callbacks can read it.

For logging MDC, close scopes in `finally` or use a context-management API with a clear lifecycle. Never record arbitrary trace IDs or tenant IDs as **low-cardinality metric labels**, as this explodes time series cardinality.

## 17. Resource lifecycle: test completion does not mean I/O has finished

A test running over HTTP sockets can leave behind:

- An unclosed listening port.
- Waiting executor threads.
- An unconsumed/unclosed response `InputStream`.
- An active reactive subscription.
- Keep-alive connection pools and background eviction tasks.
- Pending futures completing after the fixture has been torn down.
- WireMock admin mappings/recordings persisting across tests.

### 17.1. Symmetric cleanup principle

| Created resource | Corresponding cleanup | When |
| --- | --- | --- |
| `MockWebServer.start()` | `shutdown()` | `finally`/`@AfterEach`/`@AfterAll` |
| Java `ExecutorService` | `shutdown()`/`shutdownNow()` and await termination | After future completion/cancellation |
| JDK `HttpResponse<InputStream>` | Close body stream | Once reading finishes or fails |
| OkHttp `Response` | Matching `close()`/`use` pattern | When processing the response |
| WebClient streaming `Flux` | Consume/cancel subscription, clean up connector | Following publisher lifecycle |
| WireMock server | `stop()`/reset mappings/request journal | Per-test/per-suite ownership |
| Redis cache namespace | Delete keys belonging to the test namespace | End of suite; never wipe shared DB indiscriminately |
| Security/MDC context | Close scope/clear | End of each test or callback |
| Test temporary file | Delete within a test-owned directory | After the test stops I/O |

Do not always tear down the entire HTTP connection pool at the end of **every request**; production needs connection reuse. However, if a test constructs its own transport/client with dedicated resource ownership, clean up the resources according to that version's API. For instance, JDK 17 `HttpClient` does not have the same lifecycle close/shutdown API as newer JDKs; do not copy a `client.close()` snippet from another version and assume Java 17 supports it.

### 17.2. Streaming responses require closing the body

Example with JDK `HttpClient` streaming:

```java
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = http.send(
    request, HttpResponse.BodyHandlers.ofInputStream());
try (InputStream body = response.body()) {
    byte[] firstBytes = body.readNBytes(1024);
    // Assert or parse the required data.
}
```

This is a **code fragment**, assuming `http` and `request` are already constructed; `readNBytes(1024)` can still block if the stream has not delivered enough bytes, so the test needs appropriate request/body deadlines. Never read just 1 KB and abandon the stream without closing it. For large or unbounded response bodies, design dedicated cancellation/resource cleanup tests.

### 17.3. Shutdown order when async tasks remain active

The order should be:

1. Complete or cancel test-owned futures/subscriptions.
2. Wait for terminal signals/cleanup within a bounded timeout.
3. Close response bodies/streams.
4. Shut down test-owned executors/clients.
5. Stop the local server.

If you stop the server first, in-flight futures may receive `Connection reset` caused by your own test teardown, making failure reports hard to distinguish from production code bugs. Use `finally` to guarantee cleanup even when assertions fail; never rely on cleanup statements placed after `assertEquals` if the test can throw earlier.

### 17.4. Never blindly "reset" another test's state

With a shared WireMock instance or shared sandbox service, calling `resetAll()` in `@AfterEach` can wipe stubs belonging to another test running in parallel. To run in parallel:

- Use a dedicated server instance per test; or
- Partition namespaces/routes and request journals using a deterministic dispatcher; or
- Enforce an explicit lock/parallelism policy if a shared server is truly unavoidable.

Never call `resetAll()` on a shared instance to paper over a race without understanding ownership; it can create flakiness that is even harder to track down.

## 18. CI parallelism: isolate every test before scaling speed

Under JUnit parallel execution, the same JVM may execute multiple tests across multiple threads. When multiple forks/containers are enabled, each process also has its own ports, caches, and resources. A stable design must address both **test-level isolation** and **shared system pressure**.

### 18.1. CI decisions

| Decision | Preference |
| --- | --- |
| Local stub port | Allocate an ephemeral port; never hardcode |
| Fixture/data namespace | Per-test immutable IDs and no production data |
| Test timeout | Bounds on each future/request/verify and overall CI stage |
| Virtual time | Use for policy/scheduler tests; do not replace HTTP network tests |
| Network error tests | Run deterministically with minimal reliance on wall-clock time |
| Test class lifecycle | Understand per-method vs per-class; avoid shared mutable state |
| WireMock/MockWebServer | Per-test server or deterministic dispatcher + scoped reset |
| HTTP client transport | Reuse by purpose; isolate stateful cookies/tokens/pools |
| Spring context caching | Audit dynamic property/port ownership |
| Retry on test failure | Do not turn auto-rerun into a crutch hiding flaky tests |
| Failure artifacts | Redact secrets; include request method/path/status/trace |
| Resource limits | Cap threads, sockets, open files, body sizes |

### 18.2. Some tests should not run in parallel

If a test mutates global system properties, the JVM default timezone, a static tracer, a singleton cache, or static method mocks, refactor to inject dependencies. When that is impossible, deliberately mark a resource lock/disable parallel execution rather than relying on luck. JUnit 5 offers `@ResourceLock`/`@Execution(SAME_THREAD)` for specific cases; these are targeted safeguards or explicit policies, not substitutes for proper isolation design.

### 18.3. Flaky tests must be investigated, not merely rerun

To isolate an intermittently failing test:

1. Run it repeatedly in isolation with the same seed/config.
2. Run it repeatedly under parallel CI load.
3. Check for hardcoded ports, queue/dispatcher races, and mutable shared state.
4. Check for `Thread.sleep`, overly tight time-based assertions, and missing bounded waits.
5. Check whether futures/subscriptions continue running after the test ends.
6. Verify socket/thread cleanup and Spring context reuse.
7. Only then evaluate an appropriate timeout budget for the runner.

Do not blindly bump a 100 ms timeout to 30 seconds: that slows down the suite while still masking real races. Identify the **right completion signal** and a **reasonable deadline**.

## 19. Test matrix across the four isolation boundaries

For a partner-calling adapter, you can build a test matrix covering **data**, **addresses**, **time**, and **async outcomes**:

| Scenario | How to test | Key assertion |
| --- | --- | --- |
| Two calls to same URL, different principals | Synthetic A/B tokens, record requests | No token/cookie/cache entry from another principal is used |
| Two tests using the same fixture ID | Immutable or per-test namespaced fixtures | No cross-test interference under parallel execution |
| Two tests needing a listening HTTP server | Each test calls `MockWebServer.start()` on dynamic port | No collisions; client hits its own stub |
| Two concurrent requests to one stub | Dispatcher routing by URI | Responses matched by identity, not arrival order |
| Redirect changing hostname/port | Source/target servers | No credentials sent to out-of-allowlist target |
| Delayed response headers | `setHeadersDelay` + client request timeout | HTTP timeout fires within harness deadline |
| Connect timeout | Controlled proxy/network connect fault | Not confused with delayed response |
| Token nearing expiration | `Clock.fixed` | Refresh decision triggers at exact boundary |
| Retry backoff | Reactor virtual time/fake scheduler | Exact attempts/budget without real sleeping |
| `CompletableFuture` success | `get(timeout)` | Correct status/body, request recorded by stub |
| `CompletableFuture` failure | `ExecutionException.getCause()` | Exact error category, not just `Exception.class` |
| Cancelled future | Cancel/await cleanup | Does not treat cancel as rollback |
| `Mono` created but unsubscribed | Check request count before subscribe | Stub received zero HTTP requests |
| `StepVerifier` terminal completion | `verify(Duration)` | Next/error/complete within test budget |
| `Mono.timeout` | Virtual time or HTTP stub as appropriate | Distinguish operator timeout from transport timeout |
| HTTP streaming cancel | Stream stub + cancel + resource metrics | Stream/resource release matches contract |
| GET `503` → retry → `200` | Enqueue responses, assert attempts | Actual request count, headers, and outcome |
| POST timeout after sending body | Disconnect fault + idempotency policy | No duplicate mutations |
| WebClient finishing after teardown | Retain `Disposable`/subscription handle | No background work touches closed fixtures |
| Shared WireMock mappings | Per-test instance or dispatcher namespaces | No cross-test stub resets |
| Boot-configured Spring client | Inject builder/bean in test context | Does not bypass timeout/auth/observation customizers |
| Slow CI runner | Await signals, reasonable harness margin | Do not assert exact wall-clock milliseconds |
| Failed test cleanup | `finally`/`@AfterEach` | No leaked servers/streams/executors |
| Metrics/traces in tests | Assert bounded labels, redact secrets | No raw principals/tokens/URL queries logged |

### 19.1. Test at the right layer to reduce flakiness

Not every scenario needs real HTTP:

| Target | Layer to start with |
| --- | --- |
| Token refresh 30s before expiry | Unit test with injected `Clock` |
| Retry backoff and jitter policy | Unit test with fake scheduler/virtual time |
| JSON mapping, currency/enums | Pure mapper/codec tests |
| URI, headers, status mapping in Spring | `MockRestServiceServer` (no sockets) |
| Response timeout, reset, wire encoding | Local real HTTP socket/proxy |
| TLS trust/hostname, mTLS | HTTPS local stub with test CA |
| Distributed tracing across reactive callbacks | Boot-context + real client instrumentation test |
| Contract with real partner | Provider verification/sandbox (separate suite) |

A fake-clock policy unit test can exercise dozens of boundary cases in a few milliseconds; only a handful of local HTTP tests are needed to prove the policy is properly wired to the transport. Do not duplicate the entire matrix with socket tests if it only makes CI slow and flaky.

## 20. Common mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Using port `8080` in every test | Port collision/calling the wrong process | Bind stub to an ephemeral port, use `server.url()` |
| Opening `ServerSocket(0)` and closing to grab a port | TOCTOU race between check and bind | Let the server stub bind port 0 directly |
| Sharing one `MockWebServer` queue across parallel tests | Responses go to the wrong test | Per-test server or namespaced dispatcher |
| Using `enqueue` for concurrent calls and asserting order | Non-deterministic arrival order | Dispatch by path/request key |
| Using mutable static fixtures/maps | Test A's state affects B | Immutable/per-test fixtures |
| Sharing a cookie jar across tenants | Session leakage | Isolated cookie stores and wire assertions |
| Setting tenant A's default Authorization header on a shared client | Credential leak | Per-request credential scope |
| Cache key containing only URI | Cross-tenant response leak | Principal/tenant partitioning after authorization |
| Putting raw production tokens in tests | Secret leak via logs/CI | Synthetic test-only credentials |
| `Thread.sleep(100)` before asserting a future | Unknown whether callback finished | `get(timeout)` or explicit signal |
| Calling `future.isDone()` right after `sendAsync` | Races with scheduler | Await terminal state |
| Using `join()` with no deadline | Test can hang indefinitely | `get(timeout)`/test guard |
| Using `future.get(1s)` to "test HTTP timeout" | Only measures harness wait | Configure client timeout and assert HTTP cause |
| Wrapping un-timeouted I/O in `assertTimeout` | Does not interrupt blocking request | Client deadline + harness wait |
| Assuming preemptive JUnit timeout closes sockets | Side effects/background I/O remain | Cleanup/cancel in `finally` |
| Asserting timeout equals exact 100 ms | Sensitive to GC/CPU/network jitter | Fake clock for policy, wide bounds for network |
| Using `Clock.fixed` while retry still uses `Thread.sleep` | Backoff is not virtualized | Inject scheduler/fake sleeper |
| Using `withVirtualTime` to test TCP timeouts | Has no effect on real TCP | Local HTTP fault stub |
| Building reactive chain outside the virtual-time supplier | Real scheduler may be captured early | Construct publisher inside the supplier |
| Creating `Mono` and asserting server received request | Not subscribed yet, no HTTP sent | `StepVerifier`/subscriber |
| Calling `subscribe()` and dropping `Disposable` | Async work continues after test | Verify terminal state or dispose + cleanup |
| Treating `cancel(true)` as proof POST did not commit | Remote side effects may have occurred | Idempotency/reconciliation |
| Using `allOf` assuming sibling futures auto-cancel | Not part of contract | Explicit cancellation/coordination |
| Only asserting final result after retries | Misses extra attempts | Assert `getRequestCount()` and headers per attempt |
| Generating a new idempotency key on each retry | Risks duplicate business writes | One key per logical operation |
| `@DynamicPropertySource` while starting server in `@BeforeEach` | Property may be read earlier | Start stub before context creation |
| Reusing Spring context with different dynamic URLs unchecked | Bean may hold stale port | Clear context/URL ownership |
| Test uses `RestClient.builder()` unlike production bean | Skips Boot customizers | Inject the real builder/client in context |
| Calling `resetAll()` on shared WireMock in parallel | Wipes other tests' stubs | Per-test WireMock/namespace/lock |
| Leaving response streams unclosed | Pool exhaustion and thread/socket leaks | try-with-resources/cancel |
| Shutting down server before futures finish | Artificial resets from teardown | Cancel/await before server shutdown |
| Asserting logs contain raw headers for debugging | Exposes tokens/cookies | Structured redacted diagnostics |
| Using CI retry reruns to hide flaky tests | Real bugs linger | Diagnose races and isolation |
| Assuming local HTTP stub tests HTTPS/TLS | No TLS handshake occurred | HTTPS stub + test CA |

## 21. Case studies and answers

**Scenario 1.** Two JUnit tests both bind `http://localhost:8080`. Both pass sequentially, but in parallel one fails with `BindException`. What is the cleanest fix?

**Answer:** Let each `MockWebServer`/WireMock server bind an ephemeral port and use the URL provided by the server. Never probe for a port with `ServerSocket(0)` and close it before binding.

**Scenario 2.** A test creates `Mono<String> operation` and immediately asserts `MockWebServer.getRequestCount()==1`. Why does it fail?

**Answer:** WebClient publishers are typically lazy; without subscribing, no HTTP request is sent. Use `StepVerifier.create(operation).verify(Duration)` or an appropriate subscriber, then assert the request.

**Scenario 3.** `sendAsync()` returns a future; the test runs `Thread.sleep(100)` and then `assertTrue(future.isDone())`. CI fails intermittently. How do you fix it?

**Answer:** Await `future.get(timeout, unit)` or a terminal callback/latch, and assert the actual response/error. Set a separate client request timeout and clean up the future when needed.

**Scenario 4.** `future.get(500ms)` throws `TimeoutException`; a developer concludes the HTTP read timeout triggered. Is that accurate?

**Answer:** No. That means the test harness ran out of time waiting for the future. You must configure an HTTP request/response timeout and assert the error cause from the client to prove a transport timeout.

**Scenario 5.** The server stub sends headers after 5 seconds, client request timeout is 400 ms, and the harness calls `get(3s)`. What error is the expected test outcome?

**Answer:** Under JDK behavior, the future completes exceptionally with `HttpTimeoutException` and `get` throws `ExecutionException` wrapping that cause. If `get` directly throws `TimeoutException`, the harness expired before the client reported the expected error.

**Scenario 6.** A token refresh policy checks `Instant.now()` against expiry 30 seconds out, and the test uses `Thread.sleep(30_000)`. What is a better approach?

**Answer:** Inject `Clock` and test with `Clock.fixed` right before and right at the boundary. Do not wait in real time to verify a time comparison.

**Scenario 7.** A Reactor retry policy uses 1, 2, 4-second backoffs. You want to unit test the attempt count without waiting. What should you use?

**Answer:** `StepVerifier.withVirtualTime` and `Retry.backoff` with controlled jitter. Construct the publisher inside the supplier. Add a separate local-socket integration test to verify real HTTP attempts.

**Scenario 8.** Two `CompletableFuture` instances call `/A` and `/B` concurrently. The stub uses `enqueue(responseA)` followed by `enqueue(responseB)`. Occasionally the test reads responses in swapped order. How do you fix it?

**Answer:** Use `Dispatcher.dispatch(RecordedRequest)` by path/request ID. Assert outcomes by identity, not by the order requests arrive at the server.

**Scenario 9.** Future A fails; you used `allOf(A,B)` assuming B is automatically cancelled. Is that true?

**Answer:** No. `allOf` does not cancel sibling futures by default. If fail-fast cancellation is required, coordinate it explicitly and verify both cleanup and side effects.

**Scenario 10.** A test calls `future.cancel(true)` after a POST, then automatically retries with a new key believing the old request never committed. What is the risk?

**Answer:** The POST may already have been committed by the server before cancellation. Use a stable idempotency key across attempts, reconciliation, and a safe retry policy.

**Scenario 11.** Two tenants share the same hostname on different ports, and the client uses a global `CookieManager`. Are cookies guaranteed not to be shared across the two ports?

**Answer:** No. Cookie domain/path/secure rules typically do not treat port as a boundary. Isolate cookie stores/principal contexts, and assert sent `Cookie` headers with local HTTP tests.

**Scenario 12.** `@DynamicPropertySource` returns the server URL, yet the server only starts in `@BeforeEach`. Why does the Spring bean occasionally receive the wrong URL?

**Answer:** The Spring context can read dynamic properties before `@BeforeEach` runs. Start the server before context creation or use a dynamic endpoint registration mechanism with a matching lifecycle; manage context caching when multiple classes use dynamic URLs.

**Scenario 13.** A network test fails intermittently when CI runner CPU is busy; raising the timeout from 100 ms to 30 seconds makes it pass. Is the problem solved?

**Answer:** Not necessarily. It may merely hide a race or a missing terminal await. Check client deadlines, synchronization signals, resource pressure, cleanup, and the true root cause of the timeout before adjusting wait limits.

**Scenario 14.** A test starts MockWebServer and receives `200` over HTTP. Does that prove TLS hostname verification works?

**Answer:** Not if the server uses plain-text HTTP. You need an HTTPS stub, test certificates with valid/invalid SANs, and real trust policy; never enable trust-all.

**Scenario 15.** Test A's callback runs after `@AfterEach` has already shut down the server. Test B occasionally sees strange errors. What is the solution?

**Answer:** Retain future/subscription handles and await/cancel per contract before shutting down the server; clean up streams/executors and avoid shared state between tests.

## 22. Checklist for building a reliable HTTP client test suite

### Data and ownership

- [ ] Every test uses synthetic and immutable/per-test fixtures; no production data.
- [ ] No static mutable fixtures, mutable token caches, or shared cookie jars outside explicit policy.
- [ ] Tenant/principal, Authorization, Cookie, and application cache contexts are isolated.
- [ ] Multi-tenant tests assert **actual headers and data received** at the stub, not just distinct client instances.
- [ ] No tests depend on execution order, static global timezone/proxy, or another test's side effects.
- [ ] Logs/traces/test reports redact credentials, signed URLs, PII, and sensitive response bodies.

### Ports and network boundaries

- [ ] Server stubs bind port 0/ephemeral ports and keep sockets open throughout the test.
- [ ] Clients derive their base URL from the running server; never hardcode localhost ports.
- [ ] Each test has its own server or a deterministic Dispatcher when running in parallel.
- [ ] Redirect/fallback tests use two origins and assert secrets never go to the wrong destination.
- [ ] HTTP socket tests are clearly separated from `MockRestServiceServer` (socketless) and real partner E2E tests.
- [ ] HTTPS, mTLS, proxy, and DNS fault tests are designed explicitly where production requires them.

### Time and asynchronicity

- [ ] Connect, response/read, request, logical operation, and harness timeouts are kept distinct.
- [ ] Client/operation carries an appropriate deadline; JUnit `get(timeout)`/`verify(Duration)` does not replace client timeouts.
- [ ] Token expiry/cache TTL/Retry-After policy tests use an injected `Clock` or scheduler/fake time.
- [ ] Reactor backoff/timeout operator tests use virtual time where appropriate without assuming virtual time governs TCP.
- [ ] Never use `Thread.sleep` or exact wall-clock millisecond assertions to synchronize tests.
- [ ] Futures/subscriptions are awaited to terminal state or explicitly cancelled/cleaned up.
- [ ] Concurrent requests are asserted by identity, not arrival order.
- [ ] Retry tests assert actual attempt counts, headers, idempotency keys, and total budget.
- [ ] Cancellation tests do not assume remote side effects were rolled back.

### Cleanup, Spring, and CI

- [ ] Response streams, test-owned connections, futures, executors, and local servers are cleaned up in `finally`/lifecycle hooks.
- [ ] Spring context tests use the real Boot-managed client builder/bean when verifying production wiring.
- [ ] Dynamic properties/ports initialize before Spring context startup without cached contexts pointing to stale ports.
- [ ] JUnit parallel tests never reset shared WireMock/client state belonging to another test.
- [ ] Explicit timeouts exist on CI steps and wait APIs; no indefinitely hanging tests.
- [ ] Test suite is layered: pure mapper/clock, mock HTTP exchange, local HTTP socket, targeted faults, contract/E2E.
- [ ] Test flakiness is diagnosed via state/port/time/async signals, not merely by bumping timeouts or rerunning.
- [ ] Coverage includes `200/404/429/503`, network timeouts/resets, retries, cancellation, and auth isolation per contract.
- [ ] On failure, logs expose redacted route/method/attempt/error category without leaking secrets.

**Takeaway:** A stable HTTP client test must isolate **data, ports, time, and async lifecycles**. Let stubs bind **ephemeral ports**, use **immutable test fixtures**, keep **client deadlines separate from harness timeouts**, use **`Clock`/virtual schedulers** for time-based logic, and deliberately **await/cancel/clean up** futures or Reactor subscriptions. For concurrency, route responses by request identity rather than arrival order. For retries and cancellation, count **actual requests on the wire** and never treat cancellation as a server-side rollback. Such a test suite both catches real HTTP bugs and runs reliably in parallel under CI without depending on scheduler luck.
