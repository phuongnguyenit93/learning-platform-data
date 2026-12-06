# Retry-After and How Clients Honor Server Signals

## 1. Scenario: Server Asks to Wait—Clients Must Not Retry Immediately

An application calls `GET /products/p-42` to fetch product details. The API is rate-limiting per account and responds:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Please try again later.",
  "code": "rate_limit.exceeded"
}
```

The `30` in `Retry-After` tells the client it should **wait 30 seconds before resending**. If thousands of clients retry immediately, the API degrades further. If all of them retry at exactly 30 seconds, another traffic spike occurs. Thus you must combine **server wait hints**, **client retry bounds**, and **jitter**.

This lesson belongs to the **Idempotency and Retries** chapter of the `INTEGRATION_API_REST` module. It focuses on how REST clients parse `Retry-After`, decide whether retrying is safe, and test behavior with HTTP/Java/Spring. The module context spans resources, URIs, HTTP methods, status codes, data contracts, idempotency, caching, OpenAPI, authentication/authorization, and error handling.

**After this lesson, you will be able to** parse both `Retry-After` formats, handle 429/503 properly, protect POST/PATCH operations from duplicate side effects, design deadlines/backoff/jitter, implement testable retry policies, and document the API contract.

## 2. Standard Semantics of Retry-After

`Retry-After` is a **response header** indicating how long the server suggests the user agent wait before making a follow-up request. Under HTTP Semantics (RFC 9110), values take one of two forms:

```abnf
Retry-After = HTTP-date / delay-seconds
delay-seconds = 1*DIGIT
```

| Format | Example Header | Interpretation |
| --- | --- | --- |
| **delay-seconds** | `Retry-After: 30` | Wait at least the indicated duration in **seconds** |
| **HTTP-date** | `Retry-After: Fri, 01 Jan 2027 00:00:30 GMT` | Do not resend before the specified absolute timestamp |

`delay-seconds` is a **non-negative** decimal integer. `0` is valid; `0.5`, `-1`, or `30ms` are invalid. The date form uses HTTP-date syntax, not arbitrary ISO 8601 strings.

### Common Status Codes

| Status | Relevant Meaning | How Retry-After Is Used |
| --- | --- | --- |
| **429 Too Many Requests** | Client/group exceeded rate limit (defined in RFC 6585) | Response **may** carry `Retry-After` suggesting when to retry |
| **503 Service Unavailable** | Server temporarily unable to handle requests, e.g., maintenance or overload | Server **may** carry `Retry-After` estimating wait time |
| **3xx Redirection** | Client should follow redirect | Under RFC 9110, specifies minimum wait **before making the redirected request**, not a 429 error |
| **413 Content Too Large** | Server rejects oversized content; refusal may be temporary | May occasionally include `Retry-After`; client must still adjust size/policy |

Not all 429/503 responses include `Retry-After`. Conversely, **having the header does not guarantee the next request will succeed**: quotas, system health, or caller permissions can still change.

Some APIs expose custom rate-limit headers such as remaining quota or reset timestamps. These provide extra context, yet **do not automatically replace `Retry-After` semantics**; names, units, and precedence depend on the specific contract.

## 3. Parsing Both Header Formats Correctly

### 3.1. Delay-Seconds Format

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
```

The client can compute the earliest retry instant upon receiving the response, then schedule the wait using a **monotonic clock** so system wall-clock jumps do not interfere. A client with a 20-second overall deadline must not block 120 seconds inside the request: **exit the retry loop and return a controlled deferred/failure outcome**—never shrink 120 down to 20 seconds and retry earlier than requested.

### 3.2. HTTP-Date Format

```http
HTTP/1.1 503 Service Unavailable
Date: Fri, 01 Jan 2027 00:00:00 GMT
Retry-After: Fri, 01 Jan 2027 00:00:30 GMT
```

Here the server suggests waiting until 30 seconds after its own clock. Watch out for **clock skew**: the client's clock may lead or lag the server's. A cautious implementation consults the response's `Date` header (and `Age` if served via cache) while measuring local arrival with a monotonic clock. In the simple case of synchronized clocks, the wait duration is `Retry-After` minus current time.

If the target timestamp is already in the past, the parser may return `0`; **the retry policy must still prevent hot loops** via attempt limits, minimum backoff, or rate limiting. If the header is invalid, never interpret it as "retry immediately".

### 3.3. Edge Cases Requiring Defensive Handling

- Missing header: fall back to internal retry policy; **do not assume the server requested a 0-second wait**.
- Huge/overflowing integers or unparseable dates: treat as an invalid hint and fall back safely.
- HTTP-dates contain a comma: **never split headers with `split(",")`**; use a proper HTTP-date parser on the full header value.
- Wait exceeds deadline or application limits: stop or hand off to a managed background schedule; **never retry before the server-suggested instant**.
- Multiple hops/proxies: inspect the actual headers reaching the client and timing metadata; do not assume edge and origin clocks match.

## 4. Retry-After Is a Timing Signal, Not Permission to Retry

Before asking **"how long should I wait?"**, ask **"is it safe to resend this request?"**.

| HTTP Method / Case | Should You Auto-Retry? | Conditions |
| --- | --- | --- |
| `GET`, `HEAD` | Usually yes | Safe under HTTP semantics; still enforce deadlines, limits, and auth |
| `PUT` | Yes, when designed with proper idempotent semantics | Watch `If-Match` preconditions and downstream side effects |
| `DELETE` | Yes, under idempotent semantics | Subsequent responses may differ (e.g., 404); still verify target outcome |
| `POST /orders` | **Not automatically** merely because 429/503 appeared | Needs idempotency-key/deduplication contract, or proof it was never executed |
| `PATCH` | **Not by default** | Retry only if designed idempotently or protected by dedupe and version preconditions |
| Payments / financial writes | Strict controls required | Idempotency, status lookup, and reconciliation before resending |

HTTP defines `PUT` and `DELETE` as idempotent regarding the **intended effect of multiple identical requests**, which does not mean returning the same status or body every time, nor guaranteeing identical auxiliary side effects like logs/metrics. `PATCH` can be designed idempotently, yet is not idempotent automatically.

### Timeouts Differ From 429/503 Responses

When receiving 429/503, the client received an explicit server response. In a **timeout/connection drop**, however, the client may not know whether the server committed. Especially for side-effecting POST and PATCH requests, uncontrolled retries can create two orders, two charges, or duplicate events.

Example using an idempotency key under an **API-specific contract**:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: "checkout-8b27"

{"customerId":"cus-12","items":[{"sku":"BOOK-01","quantity":1}]}
```

The server must store and verify keys by caller/endpoint scope, payload fingerprint, processing state, and retention per contract; never assume the header itself magically creates idempotency. On retry, clients **keep the exact same key for the same intent**, never minting a new key; if outcome is unknown, look up the resource/operation status before deciding.

## 5. Client Policy: Respecting the Server While Protecting the System

A retry policy needs four core bounds:

1. **Eligibility:** do status, method, and idempotency permit resending?
2. **Attempt limit:** e.g., at most 3 HTTP calls, **inclusive of the initial attempt**.
3. **Overall deadline:** total elapsed time allowed, covering network timeouts and waits.
4. **Wait duration:** never earlier than a valid `Retry-After`; combine backoff and non-negative jitter to smooth load.

An illustrative strategy:

```text
serverDelay = parse(Retry-After)       // if valid
localBackoff = exponential(attempt)    // e.g., 200 ms, 400 ms, 800 ms
jitter = random in [0, 150 ms]

delay = max(serverDelay or 0, localBackoff) + jitter

If delay > time remaining until deadline:
    STOP and return controlled outcome
Else:
    schedule wait for delay, then retry if safe
```

**Jitter here is added non-negatively**, never subtracted from the server-requested wait. If `Retry-After: 30`, waiting 29 seconds "for randomness" disobeys the server's signal. When the header exceeds application bounds, **never clamp it down and retry early**; stop or defer to a long-term scheduler if one exists.

A system-wide retry budget should also cap aggregate retry volume over time, not just per-client attempts. Even with 3 attempts per client, origin traffic can multiply during outages.

### Do Not Apply One Policy to Every Error

| Outcome | Recommended Reaction |
| --- | --- |
| 429 with Retry-After | If request is safe, wait per header and bounds |
| 503 with Retry-After | Treat as transient hint; retry only when safe |
| 429/503 without header | Apply backoff with jitter, attempt limit, and deadline |
| 400/415/422 | Fix request; retrying verbatim is usually futile |
| 401/403 | Handle auth/authorization; do not retry like a transient failure |
| 409/412 | Resolve conflict, re-GET/`If-Match` as needed; do not retry verbatim |
| Timeout after POST | Query status/idempotency before resending |

## 6. Client Decision Flow

```mermaid
flowchart TD
    A["Send request"] --> B{"Response received?"}
    B -- "No: timeout/connection lost" --> C{"Safe to resend? Outcome known?"}
    C -- "Uncertain" --> D["Query status/idempotency; no blind retry"]
    C -- "Yes" --> H["Check retry budget and deadline"]
    B -- "Yes" --> E{"HTTP 429 or 503?"}
    E -- "No" --> F["Handle by status; no generic retry"]
    E -- "Yes" --> G{"Method/operation allows retry?"}
    G -- "No" --> D
    G -- "Yes" --> H
    H --> I{"Attempts and wait time remain?"}
    I -- "No" --> J["Stop; report deferral or failure"]
    I -- "Yes" --> K["Parse Retry-After; backoff + jitter"]
    K --> L["Wait no earlier than server-suggested time"]
    L --> A
```

This diagram illustrates client rules, not an obligation to retry every GET: the user navigating away, request cancellation, or tight deadlines are all valid reasons to stop.

### Avoid Creating a "Retry Storm"

Even when every client obeys `Retry-After`, thousands of clients can still wake up at the same instant. Counter this with **positive jitter, concurrency limits, queues/bulkheads, retry budgets, and circuit breakers**. If API quotas apply per API key or tenant, coordinate retries across requests sharing that key so multiple threads do not repeatedly blow the limit together. A wait signal on one request can also advise temporarily throttling sibling traffic sharing the same quota scope; document that scope rather than guessing from a 429 alone.

## 7. Complete HTTP Walkthrough: From 429 to Success

Suppose a client GETs a product with a local limit of at most three attempts. First attempt:

```http
GET /products/p-42 HTTP/1.1
Host: api.example.test

HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/rate-limit","status":429}
```

The client waits **at least 3 seconds** plus non-negative jitter if budget remains, then retries:

```http
GET /products/p-42 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-r8"

{"id":"p-42","name":"Fountain Pen"}
```

Once `200` arrives, the retry loop ends. If the second attempt receives another 429, compute the **new wait from the new response**, never reusing the first call's 3 seconds blindly. If the server sends `Retry-After: 300` while only 10 seconds remain in the deadline, stop retrying in this turn and optionally show:

> Service is currently rate-limiting requests. Please try again later.

Never promise the service will recover at an exact timestamp; `Retry-After` is a wait hint, not an SLA.

## 8. Java: A Testable Retry-After Parser

This sample handles both common formats and accepts `Instant now` externally so tests do not depend on real system clocks:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

final class RetryAfterParser {
    private RetryAfterParser() {}

    static Optional<Duration> parse(String raw, Instant now) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }
        String value = raw.trim();

        if (value.matches("[0-9]+")) {
            try {
                return Optional.of(
                    Duration.ofSeconds(Long.parseLong(value))
                );
            } catch (NumberFormatException ex) {
                return Optional.empty(); // overflow
            }
        }

        try {
            Instant due = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            Duration remaining = Duration.between(now, due);
            return Optional.of(
                remaining.isNegative() ? Duration.ZERO : remaining
            );
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
```

**Sample scope:** `DateTimeFormatter.RFC_1123_DATE_TIME` handles the modern date format (IMF-fixdate) used in the examples. A full HTTP-date parser may need to accept legacy formats permitted for HTTP compatibility; consider a dedicated HTTP library. When server and client clocks skew, production code should consult `Date`/`Age` and compute elapsed intervals consistently. The parser **does not decide whether to retry**; it returns a duration or flags an unparseable header.

### Testing the Parser Without Sleeping

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Duration;
import java.time.Instant;

class RetryAfterParserTest {
    private static final Instant NOW =
        Instant.parse("2027-01-01T00:00:00Z");

    @Test
    void parsesDelaySeconds() {
        assertEquals(Duration.ofSeconds(30),
            RetryAfterParser.parse("30", NOW).orElseThrow());
        assertEquals(Duration.ZERO,
            RetryAfterParser.parse("0", NOW).orElseThrow());
    }

    @Test
    void parsesHttpDateAndClampsPastToZero() {
        assertEquals(Duration.ofSeconds(5),
            RetryAfterParser.parse(
                "Fri, 01 Jan 2027 00:00:05 GMT", NOW
            ).orElseThrow());
        assertEquals(Duration.ZERO,
            RetryAfterParser.parse(
                "Thu, 31 Dec 2026 23:59:59 GMT", NOW
            ).orElseThrow());
    }

    @Test
    void rejectsInvalidOrOverflow() {
        assertTrue(RetryAfterParser.parse("-1", NOW).isEmpty());
        assertTrue(RetryAfterParser.parse("1.5", NOW).isEmpty());
        assertTrue(RetryAfterParser.parse(
            "9999999999999999999999999", NOW).isEmpty());
        assertTrue(RetryAfterParser.parse(null, NOW).isEmpty());
    }
}
```

These tests verify **syntax and duration math**, not attempt limits, deadlines, or HTTP client integration.

## 9. Spring RestClient: Safe, Bounded GET Retries

This example uses **Spring Framework 6.1+ `RestClient`**. Using `exchange` preserves status codes and headers even on 429/503 responses instead of letting `retrieve`'s default error handling hide needed metadata. The loop is **blocking**, suitable for bounded workers/commands; never call `Thread.sleep` on a WebFlux event loop.

```java
// Illustrative imports: java.time.*, java.nio.charset.StandardCharsets,
// java.util.function.Supplier, org.springframework.http.*,
// org.springframework.web.client.RestClient.

@FunctionalInterface
interface Sleeper {
    void sleep(Duration delay) throws InterruptedException;
}

final class ProductApiClient {
    private final RestClient client;
    private final Clock clock;
    private final Sleeper sleeper;
    private final Supplier<Duration> jitter;

    ProductApiClient(RestClient client, Clock clock,
                     Sleeper sleeper, Supplier<Duration> jitter) {
        this.client = client;
        this.clock = clock;
        this.sleeper = sleeper;
        this.jitter = jitter; // 0 to 150 ms, non-negative
    }

    ResponseEntity<String> getProduct(String id)
            throws InterruptedException {
        Instant deadline = clock.instant().plusSeconds(10);

        for (int attempt = 1; attempt <= 3; attempt++) {
            ResponseEntity<String> response = client.get()
                .uri("/products/{id}", id)
                .exchange((request, raw) ->
                    ResponseEntity.status(raw.getStatusCode())
                        .headers(raw.getHeaders())
                        .body(new String(
                            raw.getBody().readAllBytes(),
                            StandardCharsets.UTF_8
                        ))
                );

            int status = response.getStatusCode().value();
            if ((status != 429 && status != 503) || attempt == 3) {
                return response;
            }

            Duration serverDelay = RetryAfterParser.parse(
                response.getHeaders().getFirst(HttpHeaders.RETRY_AFTER),
                clock.instant()
            ).orElse(Duration.ZERO);

            // 200 ms after attempt 1; 400 ms after attempt 2.
            Duration backoff = Duration.ofMillis(
                200L * (1L << (attempt - 1))
            );
            Duration baseline = serverDelay.compareTo(backoff) > 0
                ? serverDelay : backoff;
            Duration wait = baseline.plus(jitter.get());

            if (clock.instant().plus(wait).isAfter(deadline)) {
                return response; // Do not retry earlier than server hint.
            }
            sleeper.sleep(wait);
        }
        throw new IllegalStateException("Unreachable");
    }
}
```

Illustrative wiring:

```java
RestClient restClient = RestClient.builder()
    .baseUrl("https://api.example.test")
    .build();

ProductApiClient api = new ProductApiClient(
    restClient,
    Clock.systemUTC(),
    delay -> Thread.sleep(delay.toMillis()),
    () -> Duration.ofMillis(
        java.util.concurrent.ThreadLocalRandom.current()
            .nextLong(0, 151)
    )
);
```

### Production Guardrails to Add

- Configure **connect/response timeouts** per HTTP attempt. This sample's deadline bounds only **retry wait scheduling**, not a hung HTTP socket.
- Handle `IOException`/connection errors separately: it may be unknown whether the request reached the server; never copy this GET policy to POST/PATCH without idempotency.
- For HTTP-dates, estimate server clock using `Date`/`Age` if needed; this sample uses `clock.instant()` directly.
- Enforce concurrency limits, retry budgets, cancellation when callers leave, and avoid blocking many sleeping threads.
- In reactive/non-blocking clients, use **non-blocking timers/schedulers** while keeping the exact same status, deadline, and server-delay rules.
- Never treat the presence of `Retry-After` as permission to retry 400/401/409/412/422.

**Note:** if the server asks to wait 120 seconds while 10 seconds remain in the deadline, the method returns the 429/503 response. Callers can notify the user, defer via a proper queue, or terminate the request. It **never retries after 10 seconds**, as that ignores the server's signal.

## 10. Testing Policies with Fake Clocks and HTTP Responses

In tests, **never call real `Thread.sleep`**: inject a fake clock/sleeper to verify planned delays and attempt counts. In Spring, pair `MockRestServiceServer` with `RestClient.Builder` or use a mock HTTP server in integration tests.

### Minimum Test Matrix

| Scenario | First Response | Client Behavior to Prove |
| --- | --- | --- |
| Numeric Retry-After | 429 + `Retry-After: 3` | Second GET occurs after at least 3 simulated seconds |
| Date Retry-After | 503 + future HTTP-date | Computes wait from target instant; never retries early |
| Missing header | 503, no Retry-After | Internal backoff + jitter policy applies |
| Invalid/overflow header | 429 + `Retry-After: 1.5` | No crash; bounded fallback |
| Header = 0 | 429 + `Retry-After: 0` | No hot loop; minimum backoff still applies |
| Header exceeds deadline | 429 + `Retry-After: 300` | Single attempt only; stops rather than retrying early |
| Immediate success | 200 | One attempt, no sleep |
| Success after failure | 429 then 200 | Two attempts, stops after 200 |
| Non-retryable error | 400/401/409/412/422 | One attempt; caller handles per status |
| Attempt cap reached | Three 503s | No fourth attempt |
| Unguarded POST | Timeout/503 after order POST | Does not auto-resend without idempotency |
| Many clients hit 429 | Varying jitter schedules | No synchronized burst at one instant |

### Spring Client Test Pseudocode

```java
@Test
void retryAfterIsRespectedBeforeSecondGet() {
    // MockRestServiceServer or mock web server responds sequentially:
    // 1. 429 Retry-After: 3
    // 2. 200 {"id":"p-42"}
    //
    // FakeClock and RecordingSleeper do not wait real wall time:
    // RecordingSleeper records duration and advances FakeClock accordingly.
    //
    // ProductApiClient uses jitter = () -> Duration.ZERO.

    ResponseEntity<String> result = client.getProduct("p-42");

    assertEquals(200, result.getStatusCode().value());
    assertEquals(2, mockServer.requestCount());
    assertEquals(List.of(Duration.ofSeconds(3)), sleeper.recorded());
}

@Test
void retryAfterLongerThanDeadlineDoesNotRetryEarly() {
    // Mock returns 429 Retry-After: 300.
    ResponseEntity<String> result = client.getProduct("p-42");

    assertEquals(429, result.getStatusCode().value());
    assertEquals(1, mockServer.requestCount());
    assertTrue(sleeper.recorded().isEmpty());
}
```

This is **JUnit pseudocode**: `FakeClock`, `RecordingSleeper`, `mockServer`, and fixtures are project-defined. In real implementations, verify actual outgoing Spring headers, request ordering, and retry counts. For HTTP-date, add clock-skew tests and test `Date`/`Age` if your policy uses them.

## 11. Spring Server: Emitting Semantic Retry-After Headers

Clients can honor signals only if the server emits them accurately. Example when rate limiting blocks a request:

```java
// Spring MVC / Spring Framework 6+, imports omitted.
@RestControllerAdvice
class RateLimitProblemHandler {
    @ExceptionHandler(RateLimitExceededException.class)
    ResponseEntity<ProblemDetail> handle(RateLimitExceededException ex) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.TOO_MANY_REQUESTS,
            "Request quota exhausted. Please try again later."
        );
        body.setType(URI.create(
            "https://api.example.test/problems/rate-limit"
        ));
        body.setTitle("Rate limit exceeded");
        body.setProperty("code", "rate_limit.exceeded");

        long seconds = Math.max(0, ex.retryAfterSeconds());
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .header(HttpHeaders.RETRY_AFTER, Long.toString(seconds))
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
```

In production, `retryAfterSeconds()` must reflect actual rate-limiter state—how soon the bucket/quota refills enough capacity for the next call—not an arbitrary constant. For API-key quotas, enforce consistency across instances/gateways so nodes do not return conflicting values. For system overload, maintenance, or circuit breaking, 503 may originate at the gateway/load balancer rather than the controller; verify headers at the **outermost hop visible to clients**.

`ProblemDetail` provides clean RFC 9457 error formatting; `code` here is an API extension. **HTTP status and the `Retry-After` header** remain the core protocol signals for clients—never force clients to parse localized `detail` text to compute wait times.

## 12. OpenAPI: Documenting 429/503 and Retry Policies

Condensed OpenAPI 3.0.3 example:

```yaml
openapi: 3.0.3
info:
  title: Catalog API
  version: 1.0.0
paths:
  /products/{id}:
    get:
      summary: Fetch product details
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Product
          content:
            application/json:
              schema:
                type: object
                properties:
                  id: { type: string }
                  name: { type: string }
        '429':
          description: >
            Rate limit exceeded. Clients may retry when safe,
            honoring Retry-After if present and bounding retries.
          headers:
            Retry-After:
              description: >
                Non-negative integer seconds or HTTP-date; may be absent.
                Does not guarantee subsequent retry will succeed.
              schema: { type: string }
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '503':
          description: Service temporarily unavailable
          headers:
            Retry-After:
              description: Non-negative integer seconds or HTTP-date, when provided
              schema: { type: string }
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  schemas:
    Problem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }
```

This is an example contract. If the API supports POST or PATCH with idempotency keys, clearly document **scope, TTL, mismatched-payload handling, duplicate responses, and status lookup**. You cannot specify full retry behavior with just a header schema; descriptions and contract tests are still necessary.

## 13. Hands-On Exercise: Designing a Resilient Client Without Duplicate Orders

Suppose an e-commerce system exposes two operations:

- `GET /catalog/items/{id}`: public query, safe to retry under overload.
- `POST /orders`: creates an order, has side effects; supports `Idempotency-Key` under its own contract.

The server may return `429 Retry-After: 5` on quota exhaustion and `503 Retry-After: Fri, 01 Jan 2027 00:00:30 GMT` during maintenance.

**Task A — Classify.** For GET returning 429/503, select retry timing per header, budget, and deadline. For POST, explain why a timeout does not prove no order was created; describe preserving the idempotency key and looking up outcomes before resending.

**Task B — Write policy.** Max attempts is 3, local backoff is 200 ms and 400 ms, jitter is 0–150 ms, deadline is 10 seconds. Determine what happens upon receiving `Retry-After: 2`, `Retry-After: 20`, `Retry-After: 0`, and a malformed header.

**Task C — Test.** Use a fake clock and fake sleeper to prove the client never sends before `Retry-After`, never performs a fourth attempt, never retries status 422, and never re-calls POST after an uncertain outcome without idempotency protection.

**Task D — Observe.** Propose metrics for 429/503 rates, attempt counts, wait durations, deadline expirations, and requests prevented by the retry budget. Never use raw tokens, user IDs, arbitrary `Retry-After` strings, or error messages as metric labels.

### Answer Check Guide

| Case (with attempts remaining) | Decision with 10s Deadline Remaining |
| --- | --- |
| 429 + `Retry-After: 2` | Wait at least 2 seconds plus non-negative jitter |
| 503 + `Retry-After: 20` | **Do not retry in this attempt window**; do not shorten to 10 seconds |
| 429 + `Retry-After: 0` | Apply internal backoff to avoid hot loops |
| 503 + invalid Retry-After | Bounded fallback and log/metric the bad hint |
| POST timed out, order creation unknown | Query status/idempotency; never blind-retry |

## 14. Design Mistakes to Avoid

1. **Treating `Retry-After` as permission to retry any request**, including unguarded payment POSTs.
2. **Ignoring the header and retrying immediately** after 429/503, worsening origin load.
3. **Applying negative jitter or shortening server-specified delays**, causing clients to send earlier than requested.
4. **Truncating a long `Retry-After` to the deadline and retrying anyway**, instead of exiting the loop.
5. **Forgetting HTTP-dates contain commas**, breaking naive string-splitting parsers.
6. **Trusting client clocks unconditionally**, ignoring skew when parsing absolute dates.
7. **Omitting attempt or total-time limits**, causing retry storms and hung tasks.
8. **Putting `Thread.sleep` on reactive event loops**, stalling unrelated requests.
9. **Resending POST with a fresh idempotency key** after timeout, defeating deduplication.
10. **Matching Problem Details `detail` text to drive retries**, instead of reading status codes and headers.
11. **Treating `Retry-After` as an SLA guarantee that the server will recover on time**, creating misleading UX.
12. **Testing only HTTP status codes without testing retry timing**, missing scheduling bugs.

## 15. Self-Check Questions

1. What are the two valid formats of `Retry-After`? Is `Retry-After: 1.5` valid?
2. How does `429` differ in meaning from `503`? Must both always include `Retry-After`?
3. On `3xx` responses, how is `Retry-After` interpreted?
4. Given `Retry-After: 30` and 10 seconds left on the deadline, what must the client do?
5. Why should jitter be added non-negatively to the chosen delay when `Retry-After` is present?
6. Does `Retry-After: 0` authorize an immediate infinite retry loop?
7. Why must HTTP method and idempotency be checked **before** deciding to retry?
8. Why does a timeout after POST differ from receiving a 429 response?
9. If server HTTP-date and client clock differ, which timing signals reduce skew?
10. Why is per-client backoff alone insufficient to prevent retry storms?
11. In Spring, why capture both status and headers on 429/503 rather than catching a generic exception?
12. Which test proves `Retry-After: 300` is never clamped down to 10 seconds for an early retry?

**Key takeaway:** `Retry-After` is a **wait-timing signal**, never blanket permission to repeat an operation. Well-behaved clients verify safety/idempotency first, parse `delay-seconds` or `HTTP-date`, wait **no less than** valid hints, add backoff/jitter, and stop when retry budgets or deadlines expire. For side-effecting requests with unknown outcomes, favor **idempotency and status lookup** over blind retries.
