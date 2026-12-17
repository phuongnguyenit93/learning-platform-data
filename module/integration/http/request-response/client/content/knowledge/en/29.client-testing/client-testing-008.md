# Testing Retries, Retry-After, Idempotency Keys, and Call Counts

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must handle URIs, headers, methods, responses, authentication, timeouts, retries, and connections when networks or partner services are unstable. A request may return 429/503, reset mid-way, or receive no response even after the server executed the action. Designing retry logic right is not enough: you must **precisely test call counts, wait intervals, replay safety, and final outcomes**.

This lesson belongs to the **Client Testing** chapter, focusing on **testing retries, `Retry-After`, idempotency keys, and call counts**. We will practice Java 17+, JUnit 5, Spring `RestClient` (Spring Framework 6.1+), `MockRestServiceServer` (`spring-test`), `MockWebServer` 4.x, and Spring `WebClient`/Reactor where appropriate. Spring Boot `@RestClientTest` examples target Boot 3.2+; verify actual version imports and auto-configuration if using Boot 4.x.

> **Core principles:** `maxAttempts=3` typically means **one initial attempt + up to two retries**; `Retry-After` accepts **delay-seconds** or an **HTTP-date**, never milliseconds by default; and a side-effecting POST may only be retried when the server provides an explicit **idempotency contract**. Within the same logical operation, keep the idempotency key and business payload identical across every attempt.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish logical operations, HTTP attempts, retries, and wire requests.
2. Test retries for 429/503, network failures, and non-retryable statuses.
3. Parse `Retry-After` as delay-seconds or HTTP-date using an injected `Clock`.
4. Test delays without running real `Thread.sleep`.
5. Verify retry backoff, jitter, max attempts, max wait, and total deadlines.
6. Use `MockRestServiceServer` to verify response sequences and how many requests the client sends.
7. Use `MockWebServer` to count real requests over the HTTP engine and loopback socket.
8. Verify POSTs always send the same `Idempotency-Key` across attempts.
9. Distinguish HTTP method idempotency from partner-guaranteed idempotency.
10. Avoid blindly retrying 400/401/403/409/422 or JSON/schema errors.
11. Recognize **unknown outcomes** when a POST reaches the server yet the response is lost.
12. Test cancellation, interruption, and retry budgets.
13. Use Reactor `StepVerifier.withVirtualTime` when testing `WebClient.retryWhen`.
14. Control retry amplification when multiple layers or multiple replicas retry simultaneously.
15. Build test matrices and metrics to observe retries in production.

## 2. One Logical Operation Can Produce Multiple HTTP Attempts

Assume the application sends a GET:

~~~http
GET /v1/orders/A-101 HTTP/1.1
Host: orders.partner.example
Accept: application/json
~~~

The server returns:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
~~~

The client waits at least two seconds, then retries:

~~~http
GET /v1/orders/A-101 HTTP/1.1
Host: orders.partner.example
Accept: application/json
~~~

The second attempt succeeds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"A-101","status":"PAID"}
~~~

~~~mermaid
sequenceDiagram
    participant App as Application service
    participant C as Retry coordinator
    participant P as Partner API
    App->>C: getOrder(A-101)
    C->>P: Attempt 1 GET
    P-->>C: 503 + Retry-After: 2
    Note over C: Delay >= 2s if budget permits
    C->>P: Attempt 2 GET
    P-->>C: 200 + Order JSON
    C-->>App: OrderView(A-101, PAID)
~~~

In the example: there is **one logical operation**, **two HTTP attempts**, **one retry**, **one wait interval**, and **one final outcome**.

### 2.1. Common Off-by-One Mistakes

| Parameter name | Common meaning | Total calls if value is 3 |
| --- | --- | --- |
| `maxAttempts` | Includes initial attempt | Up to 3 |
| `maxRetries` | Number of retries **after the first** | Up to 4 |
| Reactor `Retry.max(3)` | Number of retries | Up to 4 subscriptions |
| `MockRestServiceServer.ExpectedCount.times(3)` | Required mock requests | Exactly 3 |
| `MockWebServer.getRequestCount()` | Requests received by loopback server | Depends on client/transport |

**Always read each library's semantics.** `maxRetries=3` does not automatically mean three total requests.

### 2.2. One App Attempt Does Not Always Equal One Wire Request

Depending on implementation, the HTTP engine may auto-retry certain transport failures, follow redirects, or perform proxy/authentication handshakes. For example, three attempts made by a service decorator can turn into more than three requests on the wire.

Therefore, test suites should cover **two levels**:

- Mock/unit tests: count attempts issued by the retry coordinator.
- HTTP-loopback tests: count actual requests received by `MockWebServer`.

## 3. Classify Failures Before Writing Retry Policy

A policy is right only if it knows **when not to retry**.

| Situation | Read-only GET | Order-creating POST with server-side idempotency | Mandatory test |
| --- | --- | --- | --- |
| Valid 200/201 | No | No | 1 attempt |
| 429 | May retry | Only if contract permits | Honor `Retry-After` |
| 503 | May retry | Only if safe replay | Bounded retries |
| 502/504 | Conditional | Conditional | Unknown outcome |
| 408 | Depends on API | Depends on API | Retry budget |
| Connection refused | Possibly | Classify carefully | Transport error |
| Connection reset after sending body | Possibly | Do not conclude uncommitted | Same key/reconcile |
| 400 | No | No | 1 request |
| 401/403 | Not with same credentials | No | 1 request |
| 404 | Per port contract | Per business semantics | Do not retry by default |
| 409/422 | Usually no | Usually no | Business conflict |
| 200 + malformed JSON | Usually no | Never blindly | Protocol error |
| TLS trust/hostname failure | No | No | Security failure |
| Caller cancellation | No | No | Send no new retries |
| Total deadline exhausted | No | No | Stop immediately |

HTTP statuses differ from transport exceptions. On 429/503, you can inspect `Retry-After` in the response. When connect fails, there are no response headers to read. When JSON parsing fails, the body arrived yet violated the contract; retrying does not fix broken data.

### 3.1. Never Catch Every Exception and Retry

Wrong:

~~~java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return callPartner();
    } catch (Exception e) {
        // WRONG: retries 400, 401, invalid JSON,
        // cancellation, and mapper bugs alike.
    }
}
~~~

Instead, retry only **typed transient errors** per operation; propagate authentication, authorization, business rejection, protocol, and cancellation errors immediately.

### 3.2. Retrying Error Responses Differs from Mid-POST Timeouts

A POST may be committed by the server right before the response is lost. The client cannot deduce that the operation rolled back. For side-effecting requests, **idempotency keys and outcome reconciliation** must be part of the contract.

## 4. HTTP Method Idempotency vs. Idempotency Keys

Under HTTP semantics, GET/HEAD are safe and idempotent; PUT/DELETE are usually idempotent in intended effect. POST/PATCH are **not idempotent by default**. A DELETE returning 204 first and 404 second can preserve the same intended effect; idempotency does not require identical HTTP responses.

### 4.1. One Key Per Logical Command

~~~text
Logical command: createOrder(customer=C-7, amount=12000)
Key: idem-abc-123

Attempt 1: POST /v1/orders, Idempotency-Key: idem-abc-123
Attempt 2: POST /v1/orders, Idempotency-Key: idem-abc-123
Attempt 3: POST /v1/orders, Idempotency-Key: idem-abc-123
~~~

Reuse the same key **and the same payload**. Never generate the key inside the retry lambda:

~~~java
// WRONG: each attempt generates a brand new logical key.
retry.execute(() -> restClient.post()
        .uri("/v1/orders")
        .header("Idempotency-Key", UUID.randomUUID().toString())
        .body(command)
        .retrieve()
        .body(OrderView.class));
~~~

Create the key before retrying:

~~~java
String operationKey = UUID.randomUUID().toString();

// Use only when partner truly guarantees deduplication.
retry.execute(() -> restClient.post()
        .uri("/v1/orders")
        .header("Idempotency-Key", operationKey)
        .body(command)
        .retrieve()
        .body(OrderView.class));
~~~

The snippet illustrates only where to create the key; declare dependencies and map responses per API contract. The key is created once per operation and preserved if a job restarts from a checkpoint. A distinct logical command must use a distinct key.

### 4.2. Header Presence Does Not Prove Exactly-Once

A mock request verifying the header was sent **does not prove the server deduplicates**. If the partner has an idempotency contract, check:

- How long keys are stored (TTL).
- Whether keys are scoped per tenant/account.
- What result is returned for same key + same payload.
- How same key + different payload is rejected.
- Whether two concurrent requests with the same key produce two side effects.
- Whether the server stores the key before, during, or after the transaction.
- What semantics apply to retries arriving while the initial request is still in progress.

For servers you own, write stateful test servers proving `2 HTTP requests → 1 business commit`. For external partners, rely on API contract evidence and sandbox/integration tests.

### 4.3. Bodies Must Be Replayable

If the request body is a byte array or re-serializable JSON DTO, retries can replay it. If it is an already-consumed stream or a one-shot custom `BodyPublisher`, retries can send an empty or broken body. Tests must verify both attempts carry **the same payload**, not just the same key.

## 5. `Retry-After` Has Two Formats

`Retry-After` is the server's hint on how long to wait before the next request, commonly returned on 429 and 503.

### 5.1. Delay-Seconds

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

The value `3` means **3 seconds**, not 3 milliseconds. `Retry-After: 0` means the server requests no extra delay; the client may still apply a minimum local backoff.

### 5.2. HTTP-Date

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 11 Dec 2026 12:00:10 GMT
~~~

The client computes the delta from current time to the specified GMT date/time. Use an injectable `Clock` so tests do not depend on when CI runs or OS timezones.

### 5.3. Cases the Parser Must Handle

| Input | Meaning |
| --- | --- |
| `2` | 2 seconds |
| `0` | Zero duration |
| Future HTTP-date | Date minus now |
| Past HTTP-date | 0 seconds |
| Missing header | No server delay |
| `-1` | Invalid |
| `1.5` | Invalid delay-seconds |
| Number overflowing `long` | Invalid or rejected per policy |
| Malformed date | Invalid |
| Very large delay | Must check against overall deadline/max wait |
| Multiple header values | Explicit contract/parser policy |

**Never sleep an hour if the job has only ten seconds left.** When the header exceeds the budget, stop/record throttled or schedule an appropriate follow-up; never retry earlier than the server requested.

## 6. Parsing `Retry-After` with `Clock`

Java example decoupling time units from the environment:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfter {
    private RetryAfter() {}

    public static Optional<Duration> parse(
            String rawHeader, Clock clock) {

        if (rawHeader == null || rawHeader.isBlank()) {
            return Optional.empty();
        }

        String value = rawHeader.trim();

        try {
            long seconds = Long.parseLong(value);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Could be an HTTP-date.
        }

        try {
            Instant until = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();

            Duration wait = Duration.between(
                    clock.instant(), until);

            return Optional.of(
                    wait.isNegative() ? Duration.ZERO : wait);
        } catch (DateTimeParseException ignored) {
            return Optional.empty();
        }
    }
}
~~~

`Optional.empty()` means unparseable or missing header. In this example, the retry layer falls back to client backoff. Production code may choose to record a malformed-header metric or treat it as a protocol error per contract.

Notes:

- HTTP-date headers rely on **wall clock**; monitor clock skew.
- Measure total elapsed deadline using monotonic time/ticker, not `Clock.systemUTC()` which NTP can adjust.
- One raw header value does not necessarily represent all duplicate headers; define a policy for multi-valued headers.
- Delay-seconds are non-negative integers; never pass header numbers directly to `Duration.ofMillis`.
- Reject waits exceeding the budget regardless of parse success.

## 7. JUnit Parser Tests Without Real Sleeping

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import org.junit.jupiter.api.Test;

class RetryAfterTest {
    private final Clock fixed = Clock.fixed(
            Instant.parse("2030-01-01T00:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void delaySecondsAreNotMilliseconds() {
        assertEquals(
                Duration.ofSeconds(3),
                RetryAfter.parse("3", fixed).orElseThrow());
    }

    @Test
    void httpDateUsesInjectedClock() {
        String date = DateTimeFormatter.RFC_1123_DATE_TIME
                .format(ZonedDateTime.now(fixed).plusSeconds(12));

        assertEquals(
                Duration.ofSeconds(12),
                RetryAfter.parse(date, fixed).orElseThrow());
    }

    @Test
    void pastDateIsClampedToZero() {
        String date = DateTimeFormatter.RFC_1123_DATE_TIME
                .format(ZonedDateTime.now(fixed).minusSeconds(10));

        assertEquals(Duration.ZERO,
                RetryAfter.parse(date, fixed).orElseThrow());
    }

    @Test
    void rejectsNegativeAndMalformedValues() {
        assertTrue(RetryAfter.parse("-1", fixed).isEmpty());
        assertTrue(RetryAfter.parse("1.5", fixed).isEmpty());
        assertTrue(RetryAfter.parse("garbage", fixed).isEmpty());
        assertTrue(RetryAfter.parse(null, fixed).isEmpty());
    }
}
~~~

HTTP-dates are generated from the frozen `Clock` so weekdays, GMT, and timezones are never mistyped manually. Add tests for dates right on the deadline, multi-valued headers, and huge numbers to round out the policy.

## 8. Testable Design: One Attempt and One Retry Coordinator

~~~mermaid
flowchart LR
    A["Application use case"] --> B["Retry coordinator"]
    B --> C["Typed retry policy"]
    B --> D["Clock / monotonic ticker"]
    B --> E["Sleeper / scheduler"]
    B --> F["One HTTP attempt"]
    F --> G["RestClient / JDK / WebClient"]
    G --> H["Partner API"]
~~~

Separate responsibilities:

1. **HTTP adapter** executes one request attempt, returning a result or typed failure.
2. **Retry coordinator** decides retryability, remaining attempts, delay, and deadline.
3. **Sleeper/scheduler** performs the pause, replaceable with a fake in tests.
4. **Clock** parses `Retry-After` dates; a monotonic ticker measures elapsed time.
5. **Operation context** holds idempotency key, correlation ID, tenant/deadline, and payload.
6. **Metrics** count attempts, retries, waits, exhaustions, and errors separately.

Never bury `Thread.sleep`, `Instant.now()`, or `UUID.randomUUID()` deep inside a retry lambda if that behavior needs deterministic tests.

## 9. Exception Taxonomy for Retries

Example separating retryable from non-retryable failures:

~~~java
public final class RetryableResponseException
        extends RuntimeException {

    private final int status;
    private final String retryAfter;

    public RetryableResponseException(
            int status, String retryAfter) {
        super("Retryable upstream response: HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }
}

public final class NonRetryableResponseException
        extends RuntimeException {

    private final int status;

    public NonRetryableResponseException(int status) {
        super("Non-retryable upstream response: HTTP " + status);
        this.status = status;
    }

    public int status() {
        return status;
    }
}
~~~

In Java, if marked `public`, each top-level class must live in its own `.java` file. These are snippets placed into the project's source files; this article covers theory and examples without creating source files in the workspace.

## 10. Fake `Sleeper` Instead of `Thread.sleep` in Unit Tests

~~~java
import java.time.Duration;

@FunctionalInterface
public interface Sleeper {
    void pause(Duration duration) throws InterruptedException;
}
~~~

Production (blocking worker thread):

~~~java
Sleeper realSleeper = duration ->
        Thread.sleep(duration.toMillis());
~~~

Test:

~~~java
List<Duration> recordedPauses = new ArrayList<>();

Sleeper fakeSleeper = recordedPauses::add;
~~~

In tests, `pause` simply appends the `Duration` to a list without real waiting. Production `Thread.sleep` is strictly for blocking execution models, **never run on Reactor Netty event-loop threads**.

## 11. Sample `BoundedRetry`: `maxAttempts`, Local Backoff, and `Retry-After`

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.function.Supplier;

public final class BoundedRetry {
    private final int maxAttempts;
    private final Duration maxSingleWait;
    private final Clock clock;
    private final Sleeper sleeper;

    public BoundedRetry(
            int maxAttempts,
            Duration maxSingleWait,
            Clock clock,
            Sleeper sleeper) {

        if (maxAttempts < 1 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                    "maxAttempts must be between 1 and 10");
        }
        if (maxSingleWait.isNegative()) {
            throw new IllegalArgumentException(
                    "maxSingleWait cannot be negative");
        }

        this.maxAttempts = maxAttempts;
        this.maxSingleWait = maxSingleWait;
        this.clock = clock;
        this.sleeper = sleeper;
    }

    public <T> T execute(Supplier<T> attemptCall) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return attemptCall.get();
            } catch (RetryableResponseException failure) {

                // Do not wait after the final attempt.
                if (attempt == maxAttempts) {
                    throw failure;
                }

                // Illustrative backoff: 100, 200, 400,
                // 800, 1600 ms (bounded by maxAttempts).
                long millis = Math.min(
                        2_000L,
                        100L * (1L << Math.min(attempt - 1, 4)));

                Duration clientDelay = Duration.ofMillis(millis);
                Duration serverDelay = RetryAfter.parse(
                        failure.retryAfter(), clock)
                        .orElse(Duration.ZERO);

                Duration wait = clientDelay.compareTo(serverDelay) >= 0
                        ? clientDelay : serverDelay;

                if (wait.compareTo(maxSingleWait) > 0) {
                    // Neither retry earlier than Retry-After
                    // nor wait beyond budget.
                    throw failure;
                }

                try {
                    sleeper.pause(wait);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Retry interrupted", interrupted);
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }
}
~~~

**Tested semantics:**

- `maxAttempts` includes the first attempt; exhaustion performs no extra sleep.
- `RetryableResponseException` is the only error retried in this sample.
- Effective delay is `max(clientBackoff, serverRetryAfter)`.
- If `Retry-After` exceeds `maxSingleWait`, stop instead of violating the server's instruction.
- The interrupted flag is restored if `sleeper` is interrupted.
- Jitter is omitted here for deterministic testing; production needs an injected jitter source.
- `maxSingleWait` **is not a total deadline**; add monotonic budgets, request timeouts, and cancellation at the orchestration layer.
- `Supplier<T>` must send **exactly one attempt** per invocation; it must not hide internal retries.

If `Retry-After` is absent, local backoff applies. If parsing the header fails, the sample falls back to local delay; production should emit a metric and define an explicit policy.

## 12. `RestClient`: Classifying Statuses Within One HTTP Attempt

Example DTOs:

~~~java
public record OrderView(String id, String status) {}

public record CreateOrderCommand(
        String customerId, long amount) {}
~~~

Client:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.RestClient;

public final class RetryingOrdersClient {
    private final RestClient restClient;
    private final ObjectMapper mapper;
    private final BoundedRetry retry;

    public RetryingOrdersClient(
            RestClient restClient,
            ObjectMapper mapper,
            BoundedRetry retry) {
        this.restClient = restClient;
        this.mapper = mapper;
        this.retry = retry;
    }

    public OrderView getOrder(String id) {
        return retry.execute(() ->
                restClient.get()
                        .uri("/v1/orders/{id}", id)
                        .accept(MediaType.APPLICATION_JSON)
                        .exchange((request, response) ->
                                decode(response, 200)));
    }

    public OrderView createOrder(
            CreateOrderCommand command,
            String idempotencyKey) {

        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Idempotency key required");
        }

        // Retry POST only if partner guarantees server-side
        // idempotency and command has a replayable body.
        return retry.execute(() ->
                restClient.post()
                        .uri("/v1/orders")
                        .accept(MediaType.APPLICATION_JSON)
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("Idempotency-Key", idempotencyKey)
                        .body(command)
                        .exchange((request, response) ->
                                decode(response, 201)));
    }

    private OrderView decode(
            ClientHttpResponse response,
            int expectedStatus) throws IOException {

        int status = response.getStatusCode().value();

        if (status == 429 || status == 503) {
            throw new RetryableResponseException(
                    status,
                    response.getHeaders().getFirst("Retry-After"));
        }

        if (status != expectedStatus) {
            throw new NonRetryableResponseException(status);
        }

        return mapper.readValue(
                response.getBody(), OrderView.class);
    }
}
~~~

Sample contract: GET expects **200**, POST expects **201**; 429/503 are retried, all others are not. If the partner validly returns 200/202/204, update the contract and tests explicitly. If the payload is malformed, Jackson throws a decoding error, which `BoundedRetry` does not catch to retry.

With `RestClient.exchange(...)`, the callback is responsible for inspecting status; `retrieve().onStatus(...)` does not run for the same call. The response is closed per the exchange lifecycle. If diagnostic error bodies are needed, read them with bounds and never log secrets.

**Never assume every `ResourceAccessException` is retryable.** TLS trust/hostname failures, authentication errors, or configuration bugs cannot be fixed by calling again. The adapter must classify the root cause.

## 13. `MockRestServiceServer`: Bind Before Building

Client test example using Spring Test's `MockRestServiceServer`:

~~~java
RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

RestClient realClientUnderTest = builder.build();
~~~

Bind to **the exact builder** creating the `RestClient` under test. `MockRestServiceServer` intercepts requests at the request-factory boundary without opening TCP sockets. Never build `RestClient` first and bind a different builder.

### 13.1. Test Fixture: `Clock.fixed` and Fake `Sleeper`

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RetryingOrdersClientTest {
    private MockRestServiceServer server;
    private RetryingOrdersClient client;
    private List<Duration> pauses;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://orders.test");

        server = MockRestServiceServer.bindTo(builder).build();
        pauses = new ArrayList<>();

        Clock fixedClock = Clock.fixed(
                Instant.parse("2030-01-01T00:00:00Z"),
                ZoneOffset.UTC);
        Sleeper fakeSleeper = pauses::add;

        BoundedRetry retry = new BoundedRetry(
                3, Duration.ofSeconds(5), fixedClock, fakeSleeper);

        client = new RetryingOrdersClient(
                builder.build(),
                new ObjectMapper(),
                retry);
    }

    @Test
    void retries429AfterTwoSecondsThenSucceeds() {
        String url = "https://orders.test/v1/orders/A-101";

        server.expect(requestTo(url))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS)
                        .header("Retry-After", "2"));

        server.expect(requestTo(url))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderView result = client.getOrder("A-101");

        assertEquals("PAID", result.status());
        assertEquals(
                List.of(Duration.ofSeconds(2)), pauses);
        server.verify();
    }
}
~~~

The article presents snippets for `RetryAfter`, `Sleeper`, `BoundedRetry`, DTOs, and the client in earlier sections. Place each `public` class in its own Java file if copying the examples verbatim.

**Why did the fake sleeper record 2 seconds?** First local backoff is 100ms; the server requested at least 2s; the policy picks `max(100ms, 2s) = 2s`. No real waiting occurred.

## 14. Testing 503 → 503 → 200: Exactly Three Attempts

The methods below reside in the same test class, reusing `server`, `client`, and `pauses` from `@BeforeEach` in section 13.

~~~java
@Test
void retriesTwiceAndStopsOnSuccess() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

    server.expect(requestTo(url))
            .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

    server.expect(requestTo(url))
            .andRespond(withSuccess(
                    """
                    {"id":"A-101","status":"PAID"}
                    """,
                    MediaType.APPLICATION_JSON));

    OrderView result = client.getOrder("A-101");

    assertEquals("A-101", result.id());
    assertEquals(
            List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
            pauses);
    server.verify();
}
~~~

**Three requests, two waits.** If the client sends an unexpected fourth request, the mock catches the unexpected call. If it sends fewer, `verify()` catches the unmet expectation.

### 14.1. Exhaustion: No Sleep After the Final Attempt

~~~java
@Test
void stopsAfterThreeFailedAttempts() {
    String url = "https://orders.test/v1/orders/A-101";

    for (int i = 0; i < 3; i++) {
        server.expect(requestTo(url))
                .andRespond(withStatus(
                        HttpStatus.SERVICE_UNAVAILABLE));
    }

    RetryableResponseException error = assertThrows(
            RetryableResponseException.class,
            () -> client.getOrder("A-101"));

    assertEquals(503, error.status());
    assertEquals(
            List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
            pauses);
    server.verify();
}
~~~

### 14.2. Immediate Success: Only One Attempt

~~~java
@Test
void firstAttemptSuccessHasNoRetry() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withSuccess(
                    """
                    {"id":"A-101","status":"PAID"}
                    """,
                    MediaType.APPLICATION_JSON));

    assertEquals("PAID", client.getOrder("A-101").status());
    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

## 15. Testing Non-Retryable Statuses and Parser Failures

When 401/403/400/404/409/422 are non-retryable per contract, **only one request occurs**. Example:

~~~java
@Test
void unauthorizedDoesNotRetry() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withStatus(HttpStatus.UNAUTHORIZED));

    NonRetryableResponseException error = assertThrows(
            NonRetryableResponseException.class,
            () -> client.getOrder("A-101"));

    assertEquals(401, error.status());
    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

Add separate tests for:

- `400`: bad input, no retry.
- `403`: permission/configuration error, no retry.
- `404`: missing order mapping per port contract, no default retry.
- `409/422`: business conflict, no infinite retry.
- `200` with invalid JSON: protocol error, no retry.
- TLS trust/hostname error: no retry with the same configuration.
- Caller cancellation/`InterruptedException`: no retry.

If the upstream has exceptions like 401 after token refresh or 409 while an operation is still processing, define a **dedicated bounded policy** and test those cases; never widen a catch-all retry.

## 16. Testing POST Preserves the Idempotency Key Across Retries

Assume Partner Orders API **guarantees** `POST /v1/orders` supports server-side idempotency keys for an adequate TTL. When 503 occurs and the next attempt returns 201, the test must verify **both requests** carry the exact same method, URL, idempotency key, and JSON body.

~~~java
@Test
void postRetriesWithSameIdempotencyKeyAndBody() {
    String url = "https://orders.test/v1/orders";
    String key = "idem-abc-123";

    server.expect(requestTo(url))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header("Idempotency-Key", key))
            .andExpect(content().contentType(
                    MediaType.APPLICATION_JSON))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(
                    HttpStatus.SERVICE_UNAVAILABLE));

    server.expect(requestTo(url))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header("Idempotency-Key", key))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(HttpStatus.CREATED)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("""
                          {"id":"A-102","status":"PENDING"}
                          """));

    OrderView created = client.createOrder(
            new CreateOrderCommand("C-7", 12000),
            key);

    assertEquals("A-102", created.id());
    assertEquals(
            List.of(Duration.ofMillis(100)),
            pauses);
    server.verify();
}
~~~

Explanation:

- **Two HTTP attempts**, one retry.
- **Same `Idempotency-Key` header**, no new UUID generated for attempt 2.
- **Same JSON body**, allowing the server to recognize the same logical command.
- **One delay** of 100ms local backoff since 503 had no `Retry-After`.
- Returns the decoded 201 result.
- Does not prove the partner executed the side effect exactly once; separate server-side tests are required for that.

### 16.1. Testing Missing Key: Zero Requests Sent

~~~java
@Test
void missingKeyRejectsBeforeSending() {
    assertThrows(IllegalArgumentException.class, () ->
            client.createOrder(
                    new CreateOrderCommand("C-7", 12000),
                    " "));

    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

No expectations are registered. If code accidentally emits an HTTP request, the mock server rejects it. This check makes sense only when the application contract **mandates** a key for the operation.

### 16.2. Testing Keys for Two Different Logical Operations

Declare two POST expectations:

- Operation A: payload `(C-7,12000)`, key `idem-A`.
- Operation B: payload `(C-7,12000)` or different payload, key `idem-B`.

Even with identical payloads, two independent operations must carry distinct keys so the server does not deduplicate them into a single transaction. Never use one constant idempotency key for all production traffic.

### 16.3. Testing Same Key with a Different Payload

For a **server you own**: the first call with key K + payload A creates the resource; the second call with K + payload B must be rejected per the idempotency contract without mutating the stored record. For external partners, test this against their sandbox and read the contract; `MockRestServiceServer` only echoes scripted scenarios and does not prove real partner behavior.

## 17. `Retry-After` Exceeding the Limit: Neither Sleep Nor Retry Early

Example server response:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3600
~~~

The client permits only `maxSingleWait=5s`. It must neither wait an hour nor wait 5s and retry early (violating the server's instruction). Test:

~~~java
@Test
void retryAfterBeyondWaitBudgetStopsImmediately() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withStatus(
                    HttpStatus.TOO_MANY_REQUESTS)
                    .header("Retry-After", "3600"));

    RetryableResponseException error = assertThrows(
            RetryableResponseException.class,
            () -> client.getOrder("A-101"));

    assertEquals(429, error.status());
    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

There is one request and zero waits. Production should map the terminal failure to `PARTNER_THROTTLED` or `RETRY_BUDGET_EXHAUSTED`, optionally including the earliest allowed rerun timestamp. Never mask the failure behind an empty result.

### 17.1. HTTP-Date in Integration Retry Tests

Use `Clock.fixed` as in section 7. In the test, format the HTTP-date from that clock:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC);

String httpDate = DateTimeFormatter.RFC_1123_DATE_TIME
        .format(ZonedDateTime.now(fixedClock).plusSeconds(3));

// 503 response includes Retry-After: httpDate.
// Assert fakeSleeper records Duration.ofSeconds(3).
~~~

This snippet needs the `Clock`, `Instant`, `ZoneOffset`, `ZonedDateTime`, and `DateTimeFormatter` imports from section 7. Never hand-write weekdays in HTTP-dates and rely on systems accepting an inconsistent date.

## 18. Total Deadline Differs from `maxAttempts` and `maxSingleWait`

Assume a logical operation has a 10-second total budget:

~~~text
Attempt 1 HTTP duration: 3.5 s
Retry wait 1:             2.0 s
Attempt 2 HTTP duration: 3.5 s
Remaining budget:         1.0 s
Retry-After next attempt: 5.0 s
~~~

The client cannot sleep 5s and run another attempt because the deadline would be exceeded. It must stop/record a terminal failure or schedule an out-of-band follow-up if the business workflow specifies one.

| Limit | Meaning | Test |
| --- | --- | --- |
| `maxAttempts` | Maximum HTTP attempts | 503 x N, `server.verify` |
| `maxSingleWait` | Maximum delay between two attempts | Huge `Retry-After` |
| `maxElapsedTime` | Entire logical call | Fake monotonic ticker |
| `connectTimeout` | Connect/TLS setup per engine | HTTP-loopback/TLS test |
| `responseTimeout` | Waiting for headers/body per client semantics | Delayed response |
| `rateLimit` | Request start rate | Fake token bucket |
| `bulkhead` | Concurrent operations | Controlled latches |
| `jobDeadline` | Network + processing + persistence | Orchestration test |

**The runner in section 11 illustrates only `maxAttempts` and `maxSingleWait`**; it does not yet enforce a total elapsed deadline. Do not mistake it for a complete production resilience framework.

### 18.1. Using a Monotonic Ticker for Elapsed Time

`Clock` fits parsing HTTP-dates, yet `Clock.systemUTC()` can jump due to NTP adjustments. Elapsed time should use `System.nanoTime()` (monotonic ticker) or an equivalent abstraction:

~~~java
@FunctionalInterface
public interface Ticker {
    long nanoTime();
}
~~~

In production:

~~~java
Ticker ticker = System::nanoTime;
~~~

In tests:

~~~java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong();
Ticker ticker = nanos::get;

Sleeper fakeSleeper = duration ->
        nanos.addAndGet(duration.toNanos());
~~~

Fake HTTP operations can also advance `nanos` to simulate slow attempts. The orchestrator must check **remaining budget before starting a new attempt and before sleeping**. For requests with timeouts, pass remaining budget down to the HTTP engine if the API supports it.

### 18.2. Testing Exhausted Deadlines

Scenario:

1. Clock/ticker starts at 0.
2. Attempt 1 returns 503 after simulated 4s.
3. Server requests `Retry-After` 3s; 6s remain, so wait is accepted.
4. Fake sleeper advances ticker by 3s.
5. Attempt 2 takes 3s and returns 503.
6. Remaining budget is 0; attempt 3 is not scheduled.
7. Assert total HTTP attempts = 2 and terminal category `DEADLINE_EXCEEDED`.

Never sleep 10 real seconds in JUnit to prove this. Use a fake ticker/scheduler.

## 19. Exponential Backoff, Jitter, and Deterministic Tests

A reference backoff:

~~~text
baseDelay = 100ms
maxDelay  = 2000ms

retry 1 -> 100ms
retry 2 -> 200ms
retry 3 -> 400ms
retry 4 -> 800ms
retry 5 -> 1600ms
retry 6 -> 2000ms (cap)
~~~

Many instances may receive 503 simultaneously. If every client retries at exactly 100ms, 200ms, 400ms, they can trigger a **retry storm**. Jitter spreads them out:

~~~text
cap    = min(maxDelay, baseDelay × 2^(retryIndex-1))
delay  = random(0, cap)       // full jitter
actual = max(delay, Retry-After)
~~~

Note that `Retry-After` is the minimum delay per server policy; jitter must never cause a request to arrive earlier than that header.

### 19.1. Testing Jitter

Do not use `ThreadLocalRandom` directly and assert fixed values. Inject a `RandomGenerator`/`DoubleSupplier` or jitter source:

- Simulate `random=0`, assert within lower bound.
- Simulate `random` near 1, assert it never exceeds `cap`.
- Assert delay is non-negative.
- Assert `cap` does not grow infinitely or overflow for large `retryIndex`.
- Assert effective delay remains >= `Retry-After`.
- Assert sufficient remaining total deadline before waiting.
- You may use a seeded PRNG for a few tests, yet avoid depending on internal RNG implementation details.

### 19.2. Policy Tests Differ from Real-Clock Tests

- **Unit tests:** fake sleeper/clock, zero real waiting.
- **Reactive tests:** virtual-time scheduler.
- **Loopback tests:** real HTTP engine and sockets, short delays.
- **Load tests:** combined retry + rate limit + bulkhead under load.

Do not turn the entire test suite into hundreds of multi-second sleeps that make CI slow and flaky.

## 20. `MockRestServiceServer`: `ExpectedCount` and Request Ordering

`MockRestServiceServer` registers expectations for request method, URL, headers, body, and response. When all attempts return the same response, `ExpectedCount` is convenient:

~~~java
import org.springframework.test.web.client.ExpectedCount;

server.expect(
        ExpectedCount.times(3),
        requestTo("https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withStatus(
                HttpStatus.SERVICE_UNAVAILABLE));
~~~

After invoking the operation and asserting the final error, `server.verify()` requires the exact call count from the expectation. If the client sends fewer, an unfulfilled expectation remains; if it sends more, the mock typically flags an unexpected request.

If responses vary per attempt (503 → 200), register **two separate expectations**; do not use `times(2)` with one response hoping it changes status.

### 20.1. Request Ordering

`MockRestServiceServer` matches expectations in order by default. When multiple independent requests have no fixed order, some Spring Test versions support:

~~~java
MockRestServiceServer server = MockRestServiceServer
        .bindTo(builder)
        .ignoreExpectOrder(true)
        .build();
~~~

Depending on version, this API relaxes order matching. However, **it does not prove bounded network concurrency**. When measuring actual in-flight requests or connection-pool behavior, use a local HTTP test server and instrumentation.

### 20.2. Do Not Assert Too Many Incidental Details

Assert:

- Method, path/query, and scheme/host per contract.
- `Accept`/`Content-Type`/`Authorization` scope and `Idempotency-Key` when relevant.
- JSON fields rather than raw whitespace unless wire signatures demand byte-exactness.
- Exact attempt counts and policy delays.
- Final error category.

Avoid asserting internal helper invocation order, implementation-specific `User-Agent`, or JSON field ordering when not part of the contract.

## 21. `MockWebServer`: Counting Requests Reaching a Real HTTP Socket

`MockRestServiceServer` creates no sockets. When you need to test the real HTTP engine, use `okhttp3.mockwebserver.MockWebServer`, start a local server, and connect `RestClient`/JDK/`WebClient` to it.

### 21.1. Testing Actual Wire Requests from `RestClient`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class RetryingOrdersClientWireTest {

    @Test
    void countsRealLoopbackRequests() throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.start();

        try {
            upstream.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .setHeader("Retry-After", "1"));

            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("""
                            {"id":"A-101","status":"PAID"}
                            """));

            List<Duration> delays = new ArrayList<>();
            BoundedRetry retry = new BoundedRetry(
                    3, Duration.ofSeconds(5),
                    Clock.fixed(
                            Instant.parse("2030-01-01T00:00:00Z"),
                            ZoneOffset.UTC),
                    delays::add);

            RestClient rest = RestClient.builder()
                    .baseUrl(upstream.url("/").toString())
                    .build();

            RetryingOrdersClient client =
                    new RetryingOrdersClient(
                            rest, new ObjectMapper(), retry);

            OrderView result = client.getOrder("A-101");

            assertEquals("PAID", result.status());
            assertEquals(2, upstream.getRequestCount());
            assertEquals(
                    List.of(Duration.ofSeconds(1)),
                    delays);

            RecordedRequest first =
                    upstream.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest second =
                    upstream.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("GET", first.getMethod());
            assertEquals("GET", second.getMethod());
            assertEquals("/v1/orders/A-101", first.getPath());
            assertEquals("/v1/orders/A-101", second.getPath());

        } finally {
            upstream.shutdown();
        }
    }
}
~~~

Key differences:

- Real requests traverse the HTTP engine and loopback socket.
- `getRequestCount()` counts requests the server **received**.
- A connection refused before reaching the server can register an app attempt while server count stays 0.
- Does not prove TLS when the local server runs plain HTTP.
- Does not prove HTTPS/proxy/HTTP/2 behavior when the connector does not use them.
- Some HTTP engines have transparent network retries under certain conditions; wire count tests help expose them.

### 21.2. Inspecting POST Body and Key with `RecordedRequest`

When the loopback server enqueues 503 then 201 for the same POST:

~~~java
RecordedRequest first = upstream.takeRequest();
RecordedRequest second = upstream.takeRequest();

assertEquals("POST", first.getMethod());
assertEquals("POST", second.getMethod());

assertEquals(
        "idem-abc-123",
        first.getHeader("Idempotency-Key"));

assertEquals(
        first.getHeader("Idempotency-Key"),
        second.getHeader("Idempotency-Key"));

assertEquals(
        first.getBody().readUtf8(),
        second.getBody().readUtf8());
~~~

This is a test assertion with fake data. Never log production raw bodies. If a serializer may reorder JSON fields, compare JSON structure via Jackson rather than raw text.

### 21.3. Never Create a New HTTP Client Per Retry

Reuse `RestClient`/JDK `HttpClient` and connection pools per lifecycle. Creating a fresh HTTP client on every attempt loses connection reuse, leaks resources, and causes default timeouts to diverge.

## 22. POST Lost Response: Uncertain Outcome

An important bug that a simple 503 → 201 response queue cannot catch: the server may have committed the side effect **before** the socket reset.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Partner server
    C->>S: POST /orders (key K)
    S->>S: Commit order O-1
    Note over C,S: Response lost due to reset/timeout
    C--xS: No complete response
    Note over C: OUTCOME_UNKNOWN
    C->>S: Retry POST (same key K), only if allowed
    S-->>C: Previously recorded result O-1
~~~

Conditions to test:

1. **Connect failure before sending request**: transport failure, likely no side effect yet.
2. **Reset after server received body**: server may already have committed.
3. **Timeout waiting for response**: outcome unknown.
4. **HTTP 503 after server commit**: status does not prove rollback.
5. **Caller cancel**: stops local work, does not roll back remote side effects.

### 22.1. `SocketPolicy` to Test Disconnects

MockWebServer 4.x provides `SocketPolicy` for abnormal socket behaviors:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

upstream.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));
~~~

Verify the exact semantics of `SocketPolicy` in your version and HTTP engine behavior; do not assume disconnection always lands on a specific byte boundary. Tests should confirm:

- POST is not reported as successful when the response is incomplete.
- Error category is `OUTCOME_UNKNOWN` or equivalent.
- No retry if the partner **lacks** an idempotency contract.
- When retries are permitted, **the same key and same body** are preserved.
- After retry, the application reconciles the result per the server contract.
- Connections/bodies are released with zero resource leaks.

### 22.2. Stateful Fake Server to Verify Exactly One Side Effect

A fake server can maintain an in-memory map:

~~~text
idempotencyKey -> {
    payloadHash,
    createdResourceId,
    storedResponse,
    expiry
}
~~~

Inside the request handler:

1. New key: validate body, create resource, commit, and store result atomically.
2. Existing key, same payload: return stored result without committing again.
3. Existing key, different payload: return conflict per contract.
4. Two concurrent requests with the same key: serialize/lock atomic execution to avoid double commits.
5. Count `httpRequestCount` and `businessCommitCount` separately.

Expected result can be **2 HTTP requests yet 1 business commit**. For external partners, that remains a simulated contract until verified via sandbox/provider evidence.

## 23. JDK `HttpClient` and Request Counts

JDK `java.net.http.HttpClient` does not use Spring's `ClientHttpRequestFactory`, so `MockRestServiceServer` does not intercept it directly. Use `MockWebServer`/WireMock to test wire behavior.

Example of one request attempt:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient http = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(
        URI.create(upstream.url("/v1/orders/A-101").toString()))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String retryAfter = response.headers()
        .firstValue("Retry-After")
        .orElse(null);
~~~

This is **one attempt**; an outer retry policy decides whether to call again. When testing a JDK adapter:

- `HttpRequest.timeout` is per-request timeout, not a job deadline.
- `HttpTimeoutException` is a subtype of `IOException`; do not write a multi-catch listing both subtype and supertype.
- `InterruptedException` must restore the interrupt flag.
- `BodyPublisher` must be replayable if retried.
- With `sendAsync`, test future completion/cancellation without spawning unbounded futures.
- Count actual requests via `upstream.getRequestCount()`.
- Never assume `CompletableFuture.cancel(true)` rolls back server-side side effects.

## 24. `WebClient`/Reactor: `retryWhen` and Virtual Time

`WebClient` uses Reactive Streams. Never sleep blocking threads on a Reactor Netty event loop. When using Reactor retries, watch semantics:

~~~java
Retry.fixedDelay(2, Duration.ofSeconds(3))
~~~

`2` is the number of **retries** after the initial subscription, making up to **3 subscriptions/attempts**.

### 24.1. Testing with `StepVerifier.withVirtualTime`

This test uses a fake `ExchangeFunction` and a virtual scheduler, opening no sockets and waiting zero real seconds:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class ReactiveRetryTest {

    @Test
    void retriesTwiceWithVirtualTime() {
        AtomicInteger calls = new AtomicInteger();

        ExchangeFunction fakeExchange = request ->
                Mono.fromSupplier(() -> {
                    int attempt = calls.incrementAndGet();

                    if (attempt <= 2) {
                        return ClientResponse
                                .create(HttpStatus.SERVICE_UNAVAILABLE)
                                .build();
                    }

                    return ClientResponse
                            .create(HttpStatus.OK)
                            .header("Content-Type", "application/json")
                            .body("""
                                  {"id":"A-101","status":"PAID"}
                                  """)
                            .build();
                });

        StepVerifier.withVirtualTime(() -> {
            WebClient client = WebClient.builder()
                    .exchangeFunction(fakeExchange)
                    .build();

            return client.get()
                    .uri("https://orders.test/v1/orders/A-101")
                    .retrieve()
                    .bodyToMono(OrderView.class)
                    .retryWhen(
                            Retry.fixedDelay(
                                    2, Duration.ofSeconds(3))
                                    .filter(error ->
                                            error instanceof
                                            WebClientResponseException
                                                    .ServiceUnavailable));
        })
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(6))
        .assertNext(order ->
                assertEquals("PAID", order.status()))
        .verifyComplete();

        assertEquals(3, calls.get());
    }
}
~~~

Points to remember:

- Fake `ExchangeFunction` opens no sockets; it counts subscriptions/attempts at the reactive layer.
- Build the publisher and retry operator **inside the supplier** passed to `withVirtualTime` so the scheduler attaches properly.
- If code captured a custom scheduler before virtual time was installed, inject that scheduler explicitly.
- Tests for the real `WebClient` HTTP connector should use `MockWebServer`, `StepVerifier`, and a local port.
- Never call `block()` inside a Netty event loop.

### 24.2. `Retry.fixedDelay` Does Not Automatically Read `Retry-After`

`Retry.fixedDelay`/`Retry.backoff` execute per local policy; they **do not automatically parse** `Retry-After` on 429/503 responses. To honor the header:

1. With `WebClient`, map 429/503 into a typed retryable error carrying the raw header.
2. Compute delay from `Retry-After` and local policy.
3. Use a reactive delay (`Mono.delay`/custom `Retry` companion), never blocking.
4. Bound retries, max delay, total deadline, and cancellation.
5. Test with a fake `Clock` + `StepVerifier` virtual scheduler.
6. Never retry mapping/schema errors or non-retryable HTTP statuses.

Fragment:

~~~java
Retry policy = Retry.from(signals ->
        signals.concatMap(signal -> {
            Throwable error = signal.failure();

            if (!(error instanceof RetryableResponseException failed)
                    || signal.totalRetries() >= 2) {
                return Mono.error(error);
            }

            Duration serverDelay = RetryAfter.parse(
                    failed.retryAfter(), clock)
                    .orElse(Duration.ZERO);

            Duration localDelay = Duration.ofMillis(100);
            Duration delay =
                    serverDelay.compareTo(localDelay) >= 0
                            ? serverDelay : localDelay;

            if (delay.compareTo(maxAllowedWait) > 0) {
                return Mono.error(error);
            }

            return Mono.delay(delay);
        }));
~~~

Here `clock` and `maxAllowedWait` are injected variables. This is a fragment, not a full class: production still needs HTTP error conversion, server idempotency checks, cancellation, and total deadlines. `StepVerifier.withVirtualTime` does not replace `Clock.systemUTC()`; inject `Clock` separately for the HTTP-date parser.

### 24.3. Cancelling Subscription During Backoff

A test should use virtual time or a controlled publisher to:

- Receive 503 and schedule a retry.
- Cancel the subscription **before the retry timer fires**.
- Verify request count remains 1.
- Verify zero success emissions occur after cancel.
- For POST, ensure no subsequent side-effect attempt is sent.

Never swallow cancellation and return `Mono.empty()` as if the operation succeeded.

## 25. Retries in Multi-Replica Systems

Distinguish:

- **`Retry-After`:** server asks to wait after a specific response.
- **Rate limiter:** bounds the rate at which requests start.
- **Bulkhead/concurrency limiter:** bounds concurrent logical calls in flight.
- **Connection pool:** bounds transport resources; HTTP/2 also adds multiplexing.

A service with 4 replicas, each permitting 10 QPS on the same credential, can hit an upstream with 40 QPS against a global 20 QPS quota. Retry attempts consume quota too. Calculate per-replica budgets or use shared/distributed limiters per provider contract.

### 25.1. Testing Retry Storms and Jitter

Launch 10 concurrent operations receiving 429 using a fake token bucket/scheduler:

- Global start-rate stays within policy.
- No unbounded waiting threads/queues open.
- No retry runs earlier than each response's `Retry-After`.
- Jitter desynchronizes concurrent retries.
- Cancellation frees pending requests.
- Per-operation `maxAttempts` remains enforced.
- When the circuit breaker is open, do not continuously retry `CallNotPermittedException`.

### 25.2. Nested Retry Amplification

Illustrative example:

~~~text
Transport retries:       2 attempts
Service decorator:       3 attempts
Job scheduler:           4 runs

Worst-case wire requests: 2 × 3 × 4 = 24
~~~

If the application counts only calls to `OrdersGateway.createOrder`, it may miss 24 requests hitting the wire. Use local server tests to count actual requests; separate token fetches, redirects, HTTP retries, and business operations before drawing conclusions.

## 26. Testing Cancellation and Interruption

### 26.1. Blocking Policy

If a fake sleeper throws `InterruptedException`:

~~~java
Sleeper interruptedSleeper = duration -> {
    throw new InterruptedException("test cancellation");
};
~~~

The sample runner restores the interrupted flag and throws `IllegalStateException` to stop. When testing on the current JUnit test thread, be careful **not to let the interrupted flag leak into subsequent tests**; run the test on a dedicated worker thread and inspect thread state/exceptions inside the worker.

What to assert:

- Zero new attempts after the interrupted wait.
- Exception propagates properly.
- No empty success returned.
- Request/response resources released.
- Cancellation does not roll back remote side effects.

### 26.2. Reactive Cancellation

- Cancel the subscription before the retry timer.
- Verify no subsequent request occurs.
- Cancel active requests/buffers per connector lifecycle.
- Never retry side-effecting operations if the parent task has been cancelled.
- `StepVerifier.thenCancel()` is handy for incomplete publishers.

### 26.3. Cancellation Is Not a Retryable Error

Never turn `InterruptedException`, `CancellationException`, or reactive cancel into `RetryableResponseException`. They signify the caller no longer wants to proceed, unlike transient upstream outages.

## 27. Which Request Counts Should You Measure?

| Counter | Measures | Tool |
| --- | --- | --- |
| Application service call | How many times use case called port | Fake/mock port |
| Retry supplier execution | Attempts seen by retry coordinator | `AtomicInteger` |
| Mock Spring HTTP request | Requests through Spring request factory | `MockRestServiceServer` |
| Loopback wire request | Requests received by local server | `MockWebServer.getRequestCount` |
| Business commit | Side effects actually committed by server | Stateful fake/DB assertion |
| Retry waits | Number and durations of waits | Fake `Sleeper` |
| Active HTTP calls | Concurrent requests | Server dispatcher/latches |
| Circuit rejects | Rejected by bulkhead/circuit before wire | Resilience metrics |

**These counters are not identical.** A connect failure can increment the application attempt count while never reaching `MockWebServer`. A redirected request or transparent retry can make wire counts higher than application attempts.

### 27.1. Suggested Metric Names

- `http.client.logical_operations`: count of logical calls.
- `http.client.attempts`: total HTTP attempts.
- `http.client.retries`: attempts after the initial attempt.
- `http.client.retry_delay`: delay duration.
- `http.client.retry_exhausted`: exhaustions.
- `http.client.throttled`: count of 429s.
- `http.client.outcome_unknown`: ambiguous POST outcomes.
- `http.client.operation_duration`: full operation duration.
- `http.client.pool_pending`: connection pool waits.

These are **illustrative names**, not automatic metrics emitted by frameworks. Keep tags low-cardinality (downstream, operation template, status class, outcome), never including raw keys, tokens, order IDs, or full URLs.

### 27.2. Tracing Logical Calls and Attempts

One parent span covers the logical operation; child spans/events cover attempts 1/2/3. A correlation ID header can stay the same across attempts, while each attempt records its own attempt index in telemetry. **Never use idempotency keys as metric labels.**

## 28. Comprehensive Test Matrix

| Scenario | Attempts | Wait | Idempotency | Outcome |
| --- | ---: | --- | --- | --- |
| Immediate GET 200 | 1 | 0 | Not needed | Success |
| GET 503 → 200 | 2 | 100ms | Not needed | Success |
| GET 503 → 503 → 200 | 3 | 100ms, 200ms | Not needed | Success |
| GET 503 three times | 3 | 2 waits | Not needed | Exhausted |
| GET 429 + `Retry-After` 2s → 200 | 2 | 2s | Not needed | Success |
| GET 429 + `Retry-After` 3600s | 1 if over budget | 0 | Not needed | Throttled / stop |
| GET 401/403 | 1 | 0 | Not needed | Auth/permission failure |
| GET 400/404/409 | 1 | 0 | Not needed | Non-retryable |
| GET 200 malformed JSON | 1 | 0 | Not needed | Protocol error |
| POST with key K, 503 → 201 | 2 | 100ms | **K on both** | Success per contract |
| POST missing key | 0 if validated locally | 0 | Missing | Input failure |
| POST without server dedup contract | 1 | 0 | Insufficient for safe retry | Unknown if response lost |
| POST socket reset after body | Per contract | Per policy | Key unchanged if replayed | Unknown/reconcile |
| Operation hits total deadline | No extra attempts | Never exceeds deadline | Per operation | Deadline exceeded |
| Caller cancels during backoff | No extra attempts | Timer cancelled | Keep state if resumed | Cancelled |
| Many operations get 429 | Bounded | `Retry-After` + jitter | One key per operation | No retry storm |

A good test suite asserts **both positive and negative cases**. Most bugs are not "failed to retry", but **retrying things that must not be retried or sending too many calls**.

## 29. Common Design and Testing Mistakes

**"maxRetries=3 means only 3 HTTP calls."** Not necessarily. It can mean initial + 3 retries.

**"Asserting the final 200 is enough."** Insufficient. Ten calls might have been sent beforehand.

**"Retry-After: 2 means 2 milliseconds."** Wrong. Delay-seconds are measured in seconds.

**"Retry-After is always an integer."** Wrong. HTTP-dates are also valid.

**"Use `Thread.sleep` in every unit test."** Slow/flaky tests. Inject `Sleeper`/virtual scheduler.

**"Use `Instant.now()` in date parser tests."** Depends on wall clock/timezone; inject `Clock`.

**"Having `Retry-After` means POST can be retried."** Wrong. The header instructs how long to wait, not whether the operation is idempotent.

**"Generate a new UUID on each attempt."** Wrong for the same logical command; keys must stay stable.

**"Use the same key for every order to save storage."** Wrong. Distinct logical operations must carry distinct keys.

**"Testing the `Idempotency-Key` header proves exactly-once."** Wrong. You must test server-side dedup/stateful contracts.

**"Retry every `IOException`."** Risks retrying TLS trust failures or already-committed operations; classify them.

**"Retry every 4xx."** Causes auth/bad-request retry loops.

**"JSON parse errors are transient network failures."** Usually not; they are protocol/data contract failures.

**"`MockRestServiceServer` proves network timeouts."** Wrong. It runs no real TCP/TLS.

**"Rate limits are separate from retries and need no coordination."** Wrong. Retry attempts consume rate quota too.

**"Cancelling a future rolls back the server."** Wrong. Cancellation never guarantees remote side effects stop.

**"No need to test hidden retries in the HTTP engine."** Wrong. Wire request counts can exceed application attempts.

**"After exhaustion, return an empty list for convenience."** Turns data-loss failures into silent success—extremely dangerous for exports/pagination.

## 30. Implementation and Testing Checklist

- [ ] Verify `maxAttempts` vs. `maxRetries` per library API.
- [ ] Maintain a retry matrix by method, operation, status, and exception.
- [ ] Never retry disallowed auth/validation/protocol errors.
- [ ] Retry POST only when the provider supports matching server-side idempotency.
- [ ] Generate the key once per logical operation and keep it identical across attempts.
- [ ] Keep body/important headers stable when replaying an operation.
- [ ] Issue a new key for a new logical operation; never reuse a key with a different payload.
- [ ] Test concurrent same-key requests and dedup if you own the server.
- [ ] Test parsing `Retry-After` seconds/HTTP-date/past/invalid/huge values.
- [ ] Never sleep less than the server's `Retry-After`.
- [ ] Enforce max attempts, max single delay, and a monotonic total deadline.
- [ ] Implement backoff and jitter, injecting randomness for deterministic unit tests.
- [ ] Unit tests use fake sleeper/clock, zero real sleeps.
- [ ] Tests cover immediate 200, 503→200, 503xN, and 429 + `Retry-After`.
- [ ] Tests cover 401/403/400/409 and malformed JSON without retrying.
- [ ] Tests verify unexpected extra HTTP requests are caught.
- [ ] Tests verify POST keeps same key/body across retries and rejects missing keys pre-network.
- [ ] HTTP-loopback tests count actual wire requests.
- [ ] Tests cover socket resets/response timeouts and outcome-unknown scenarios.
- [ ] Tests verify cancellation/interruption spawns zero new attempts.
- [ ] Tests verify `Retry-After` exceeding deadline/budget stops properly.
- [ ] Retry attempts share concurrency/rate budgets without amplifying across layers.
- [ ] Never log raw `Authorization`, idempotency keys, or sensitive bodies.
- [ ] Metrics separate logical operations, attempts, retries, exhaustions, waits, and unknown outcomes.
- [ ] Distinguish mock request tests from TLS/HTTP/2/pool/network integration tests.
- [ ] CI tests are independent of real wall clocks, public DNS, and production partners.

## 31. Comprehensive Practice Exercise

You implement a Partner Orders API client with `GET /orders/{id}` and `POST /orders`. The Partner rate-limits at 20 requests/second per credential, returns 429/503 under load, and supports POST idempotency keys for 24 hours scoped by tenant + payload.

1. Design a retry policy table for GET/POST across 400/401/403/404/409/429/503 and transport errors.
2. Explain how many retries `maxAttempts=3` permits.
3. Implement a `Retry-After` parser supporting delay-seconds and HTTP-dates.
4. Test the parser with a fixed `Clock`; never use `Instant.now()` in assertions.
5. Implement a fake sleeper recording wait durations without real sleeping.
6. Test GET 503→200, counting exactly 2 requests.
7. Test GET 503→503→200, waits 100ms and 200ms.
8. Test GET 503x3, exhaustion with no 4th attempt.
9. Test 429 `Retry-After=2s`, effective delay no less than 2s.
10. Test oversized `Retry-After`, neither sleeping nor retrying early.
11. Test 401, 403, 400, 409 never retry.
12. Test 200 malformed JSON never retries.
13. Test POST 503→201 preserving `Idempotency-Key` and body.
14. Test POST blank key rejected before sending any request.
15. Test two logical POST operations use distinct keys.
16. Design a stateful fake server proving 2 HTTP requests yet 1 business commit.
17. Use `MockWebServer` to count actual wire requests and inspect request headers.
18. Simulate socket reset after POST, classifying as `OUTCOME_UNKNOWN`.
19. Add a 5s monotonic deadline and fake ticker to test exhausted budgets.
20. Add an injected jitter source, verifying delays stay within policy bounds.
21. Use `WebClient` fake `ExchangeFunction` and `StepVerifier.withVirtualTime` for 503x2→200.
22. Verify Reactor `Retry.fixedDelay` does not automatically parse `Retry-After`.
23. Simulate 10 concurrent logical calls getting 429, checking the shared rate budget.
24. Cancel an operation during retry backoff, verifying request count does not grow.
25. Put nested retries in both adapter and decorator, uncovering retry amplification via wire counts.
26. Write a metrics and test coverage report: logical calls, attempts, retries, waits, exhausted, throttled, outcome unknown.

### Self-Check Questions

**1.** How many retries at most does `maxAttempts=3` permit?  
**Answer:** Two retries after the initial attempt.

**2.** What does `Retry-After: 5` mean?  
**Answer:** Five seconds, not five milliseconds.

**3.** Does `Retry-After` support HTTP-dates?  
**Answer:** Yes, compute duration relative to an injected `Clock`.

**4.** Why avoid `Thread.sleep` in retry unit tests?  
**Answer:** Tests become slow and flaky; fake `Sleeper` or virtual schedulers give deterministic results.

**5.** Is a POST carrying an `Idempotency-Key` header automatically safe to retry?  
**Answer:** No; the server must guarantee deduplication and the client must preserve the same key/payload within the operation.

**6.** When a POST loses its response after sending the body, what remains unknown?  
**Answer:** The server may have committed the side effect; outcome is unknown, requiring reconciliation or idempotent replay per contract.

**7.** What does `MockRestServiceServer.verify` verify?  
**Answer:** That mock expectations were met; it does not prove TLS/socket timing or business deduplication.

**8.** When should you use `MockWebServer`?  
**Answer:** When you need a real HTTP engine/socket, wire request counts, and disconnect/timeout/TLS tests.

**9.** How many attempts does Reactor `Retry.fixedDelay(2, ...)` typically generate?  
**Answer:** Up to three subscriptions: initial + two retries.

**10.** Does `Retry.fixedDelay` automatically honor `Retry-After`?  
**Answer:** No. You must parse the header and build a custom reactive delay policy.

**11.** When `Retry-After` exceeds the total deadline, what do you do?  
**Answer:** Stop or schedule a follow-up per business policy; never wait past budget and never retry before the server's delay.

**12.** Why separate logical operation count from wire request count?  
**Answer:** Transparent retries, redirects, and nested retry layers can produce more wire requests than application-level calls.

> **Takeaway:** Retry tests must prove **exact attempt counts, exact delays, right retryable errors, identical replayed keys/bodies, and proper termination conditions**. `MockRestServiceServer` suits testing Spring `RestClient` request contracts; `MockWebServer` tests actual HTTP requests. For side-effecting POSTs, **never assume uncommitted state when responses are lost**: retry only with an explicit partner idempotency contract and always use **the same key for the same logical operation**.
