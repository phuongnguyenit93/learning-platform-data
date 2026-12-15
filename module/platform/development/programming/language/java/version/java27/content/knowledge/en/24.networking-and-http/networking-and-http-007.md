# Retries, Backoff, and Idempotency When Calling External Services in Java 27

In distributed systems, an HTTP call can fail due to **transient connection interruptions**, **service overload**, **rate limiting**, or **client timeouts**. Retrying (*retry*) can recover from transient errors, yet it can also duplicate side effects, trigger a *retry storm*, and worsen an already overloaded system.

This lesson belongs to Java 27's **Networking and HTTP** chapter and focuses on three tightly coupled decisions:

1. **Is retrying allowed?** Consider the HTTP method, business semantics, response status, and request body replayability.
2. **When and how many times to retry?** Apply **exponential backoff**, **jitter**, `Retry-After`, attempt caps, and an overall deadline.
3. **Will retrying duplicate a transaction?** Design **idempotency** for side-effecting actions such as creating orders, charging payments, and submitting commands.

The examples use `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse`, `Duration`, and `ThreadLocalRandom`—all stable Java SE APIs in **Java 27**, requiring no `--enable-preview`. Concepts are aligned with Java SE 27 Javadocs and HTTP Semantics **RFC 9110**. Legacy I/O mechanisms or deprecated HTTP libraries are not recommended.

## 1. What Errors Do Retries Solve and What Risks Do They Introduce?

A system with a client and server can encounter this scenario:

```text
Client                        Network                      Server
  |-------- POST /orders -------->|-------------------------->|
  |                               |                           | commit order
  |<--------- response -----------X   (connection breaks)     |
  | timeout / IOException         |                           |
  |                                Unknown whether server committed or not
  |-------- POST /orders -------->|-------------------------->| duplicate?
```

The client **not receiving a response** does not mean the server **did not process the request**. If the initial command already committed, resending a `POST` that creates an order with a server-generated ID can create **two orders**.

Classifying scenarios:

| Situation | Safe to Retry? | Required Conditions |
| --- | --- | --- |
| Connection drop, connect timeout on GET | Usually yes | GET genuinely has safe semantics; time budget remains |
| `503 Service Unavailable` | Possible | Respect `Retry-After`, cap attempts, avoid duplicating side effects |
| `429 Too Many Requests` | Possible | Respect rate-limit guidance and `Retry-After`; avoid load spikes |
| `502 Bad Gateway` / `504 Gateway Timeout` | Possible | Assess transient error; operation must be safely replayable |
| `400 Bad Request` / `422 Unprocessable Content` | Usually no | Fix input rather than repeating the same request |
| `401 Unauthorized` / `403 Forbidden` | Do not retry blindly | Handle auth/permissions; refresh credentials per separate contract |
| `404 Not Found` | Usually no | Retry only if business logic explicitly expects **eventual consistency** |
| `409 Conflict` | Not by default | May indicate a duplicate conflict in progress; follow API contract |
| Lost response on a payment `POST` | **No** without idempotency guarantees | Requires key and server-side deduplication or transaction status lookup |

**Retrying is a business decision**, not “catch every Exception and call again.” A good retry algorithm must have stopping conditions and clearly explain **why** a request is replayed.

## 2. HTTP Safe and Idempotent Semantics: The Foundation of Retry Decisions

### 2.1. Safe Differs from Idempotent

Per **RFC 9110 §9.2**:

- **Safe method:** the client does not request a state change on the resource as an intended effect. `GET`, `HEAD`, and `OPTIONS` are safe examples; the server may still record logs, metrics, or ancillary side effects.
- **Idempotent method:** executing **the same request multiple times** has **the same intended effect on the server as executing it once**. Safe methods, `PUT`, and `DELETE` are idempotent by HTTP definition.
- **Non-idempotent by default:** `POST` and `PATCH` carry no general idempotency guarantee, although a **specific** endpoint can be designed to be idempotent.

| Method | Safe per HTTP? | Idempotent per HTTP? | Retry Guidance |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Suitable for retrying transient errors if the endpoint obeys semantics |
| `HEAD` | Yes | Yes | Similar to GET without expecting a response body |
| `OPTIONS` | Yes | Yes | Retry only when genuinely needed and supported by server |
| `PUT` | No | Yes | Retryable if payload represents the same target state and endpoint contract aligns |
| `DELETE` | No | Yes | Retryable; second call's status may differ from first |
| `POST` | No | Not by default | Retry only with idempotency protection or proof request was not applied |
| `PATCH` | No | Not by default | Retry only if patch operation is designed idempotently with proper safeguards |

Examples:

- `PUT /profiles/42` with the same full representation typically brings the resource to **the same target state**. The first call might return `201`, subsequent calls `200` or `204`; **status codes need not match**.
- `DELETE /records/42` might return `204` the first time and `404` the next, yet the intended effect “record no longer exists” is unchanged.
- `POST /payments` may create a new transaction **on every receipt** if the API lacks an idempotency key.

**Note:** idempotent does not mean **exactly-once execution**. The server may execute processing repeatedly and produce different logs/metrics; what is guaranteed semantically is the **intended effect** of equivalent requests.

### 2.2. Do Not Inspect Only the HTTP Method Name

Even for a method defined as idempotent by the RFC, verify the application's contract matches. For example, an endpoint using GET to increment view counts or trigger jobs violates safe semantics; applying generic retries would behave unpredictably.

With `PUT`, payload, update conditions, resource ID, and relevant headers must **remain consistent** across attempts. Use `If-Match`/ETags if you need protection against overwriting concurrent updates. Retrying an idempotent operation can still interact with **other clients' operations** without a concurrency control strategy.

## 3. Classifying HTTP Status Codes and IOException

### 3.1. Selective Retry Policy

An **illustrative** policy for GET operations:

```java
static boolean retryableStatus(int status) {
    return status == 429
        || status == 502
        || status == 503
        || status == 504;
}
```

This is an **application policy**, not a mandatory list enforced by `HttpClient` itself.

- **429**: rate-limited; slow down and honor `Retry-After` when present.
- **502**: proxy/gateway received an invalid upstream response; may be transient.
- **503**: overloaded or under maintenance; may include a suggested retry delay.
- **504**: gateway timed out waiting for upstream; be especially cautious: upstream may have processed the request before the response was lost.

`408 Request Timeout` and certain other `5xx` errors may be retried under **a specific policy**, but should not be added by default without evaluating semantics. `500` is not always transient. Never retry `404`, `401`, `403`, `409`, or arbitrary `4xx` indefinitely.

### 3.2. Do Not Retry All IOExceptions

`HttpClient.send(...)` can throw `IOException` on I/O failures. Yet many errors **should not** be retried:

- Invalid TLS certificates (`SSLHandshakeException`), TLS misconfiguration: normal retries will not fix these.
- Invalid host/URL, unresolvable DNS due to misconfiguration: inspect environment.
- Connection refused, connect timeout, request timeout: may be transient, yet require bounded policies.
- Connection closed mid-transmission: server may have processed all or part of the request; **do not** auto-retry an unprotected POST.

In the GET example, we specifically catch and retry **`HttpTimeoutException` and `ConnectException`**. Other `IOException`s propagate for the caller to inspect—there is **no** blanket `catch (IOException e) { retry... }` for every error.

Java SE 27 documents that when a thread executing `HttpClient.send` is **interrupted**, the default implementation **attempts** to cancel the HTTP exchange and throws `InterruptedException`; **it does not guarantee** the request wasn't sent or processed by the server. Handle this exception as a cancellation signal, **not** an automatic retry trigger.

### 3.3. A Returned Response Is Not an Exception

`HttpClient.send(request, handler)` **does not automatically throw an exception on HTTP status 429/503/404**. A protocol-level successful response still carries `response.statusCode()` for the application to classify. Never infer from `send` not throwing that the business API succeeded.

## 4. Backoff: Why Not Retry Immediately?

If 10,000 clients receive 503 and retry immediately, the overloaded server gets hit with 10,000 simultaneous requests. This is a **retry storm / thundering herd**.

A common strategy is **capped exponential backoff**:

```text
cap(n) = min(maxBackoff, baseDelay × 2^(n-1))
n = consecutive failure count (starting from 1)
```

With `baseDelay = 200 ms` and `maxBackoff = 3,000 ms`:

| After Failure # | Backoff Cap | Full Jitter Random Range |
| --- | --- | --- |
| 1 | 200 ms | [0, 200] ms |
| 2 | 400 ms | [0, 400] ms |
| 3 | 800 ms | [0, 800] ms |
| 4 | 1,600 ms | [0, 1,600] ms |
| 5 onward | Exponential growth capped at 3,000 ms | [0, 3,000] ms once cap reached |

`full jitter` picks a uniform random delay from `0` up to the current cap so clients spread out their retries. Jitter is randomness **for load coordination**, not a security secret; `ThreadLocalRandom` is appropriate and `SecureRandom` is unnecessary.

### 4.1. Code for Bounded Exponential Full Jitter

```java
import java.util.concurrent.ThreadLocalRandom;

static long jitterMillis(int failedAttempt) {
    if (failedAttempt < 1) {
        throw new IllegalArgumentException("failedAttempt must be >= 1");
    }

    long baseMillis = 200;
    long maxMillis = 3_000;

    // Bound shift to avoid overflow.
    int shift = Math.min(failedAttempt - 1, 4);
    long cap = Math.min(maxMillis, baseMillis << shift);

    return ThreadLocalRandom.current().nextLong(cap + 1);
}
```

When `failedAttempt = 1`, the algorithm draws a random millisecond count in `[0,200]`. On later attempts, the cap never exceeds `3_000 ms`. This is **full jitter**; other variants such as equal or decorrelated jitter exist and depend on the workload.

### 4.2. Do Not Rely Only on Backoff for Load Management

Backoff only spreads out attempts. You also need:

- **max attempts**: prevent infinite loops, e.g., at most 4 attempts **including the first call**.
- **total deadline**: bound the entire chain of attempts and sleeps.
- **retry budget**: limit the percentage or total volume of retries across the system to prevent amplification.
- **rate limiter / bulkhead**: bound connections and concurrent calls to external services.
- **circuit breaker** when downstream suffers prolonged failure: avoid piling on extra load.
- **metrics**: attempts, retryable status, backoff, budget exhausted, success-after-retry, cancellation.

Overly generous retry policies at multiple layers multiply load: 3 attempts at the gateway × 3 at the service × 3 at the client becomes **27 attempts** hitting downstream for one incoming request. Assign **one layer to own retries**, or allocate retry budgets across layers.

## 5. Retry-After: When the Server Tells the Client to Wait

**RFC 9110 §10.2.3** defines the `Retry-After` header with two formats:

```http
Retry-After: 120
```

Meaning **wait 120 seconds** after receiving the response.

```http
Retry-After: Fri, 27 Nov 2026 14:00:00 GMT
```

Meaning a specific timestamp in **HTTP-date** format.

Servers may send `Retry-After` with `503 Service Unavailable`, `429 Too Many Requests` (RFC 6585), or certain redirect responses per HTTP semantics.

### 5.1. Honor Server Guidance While Respecting the Deadline

When retrying a response with a valid `Retry-After`, wait **at least** the duration requested by the server. If the client's jittered backoff is longer, wait the longer interval:

```text
wait = max(clientBackoffWithJitter, serverRetryAfter)
```

However, if `wait` **exceeds the remaining request budget**, **do not** “shorten `Retry-After` and retry early” to beat the deadline. Instead, stop retrying and report timeout/budget exhaustion to the caller or reschedule at an appropriate layer.

Edge cases to handle:

- Header absent or malformed → fall back to policy backoff.
- Very large `delay-seconds` → guard against overflow when converting to nanoseconds and stop if budget is insufficient.
- HTTP-date in the past → server delay can be treated as 0, still applying client backoff.
- Server/client clocks may drift → maintain a clock-skew policy; do not assume exact synchronization.
- If an API specifies custom quotas or rate-limit headers, follow that contract instead of relying solely on this one header.

## 6. Overall Deadline and Two-Tier Timeouts in HttpClient

Retries need both **connect timeout** and **request timeout**:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(java.time.Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(java.time.Duration.ofSeconds(5))
    .GET()
    .build();
```

- `HttpClient.Builder.connectTimeout(...)` caps **new connection establishment**, not total time across a retry sequence.
- `HttpRequest.Builder.timeout(...)` sets the timeout **for a single request execution**. Per Java SE 27 Javadoc, it applies at least from request start until response construction; **the default JDK implementation** extends it until the body subscriber finishes.
- Passing `Duration.ofSeconds(5)` for **every** one of 4 attempts can exceed 5 seconds in total, especially with backoff sleeps added.

Therefore, track **elapsed time** with `System.nanoTime()` and pass the **remaining budget** to each attempt:

```text
total deadline: 5 seconds
│
├── attempt 1: send request (2.2 s)
├── backoff:   sleep (0.2 s)
├── attempt 2: timeout capped at remaining time (2.6 s)
└── return result or stop due to expired deadline
```

`System.nanoTime()` is the right clock for measuring elapsed intervals **within the same JVM**; it is not a Unix timestamp and should never be sent as an absolute value across machines. Deadlines express orchestration bounds, **not** nanosecond-exact guarantees over OS schedulers or I/O cleanup.

### 6.1. Interruption Must Never Be Swallowed

`Thread.sleep(...)` and `TimeUnit.NANOSECONDS.sleep(...)` can throw `InterruptedException`. If a request is cancelled during backoff, **stop waiting and propagate** the signal rather than retrying. In methods declaring `throws InterruptedException`, propagate directly; restore `Thread.currentThread().interrupt()` only at layers that cannot declare it when contract requires.

## 7. Complete Java 27 Example: GET with Bounded Retries, Jitter, and Retry-After

The following program is an illustrative client compilable with Java 27. It retries only **GET** and only for selected HTTP statuses or network errors. To run, pass a real HTTPS API URL **that you manage/are authorized to call**; the example makes no requests when arguments are omitted.

**Implemented policies:**

- At most **4 attempts** including the first try.
- Overall budget of at most **5 seconds** in `main`.
- Before each attempt, build a fresh `HttpRequest` with timeout equal to remaining time.
- Retry `429`, `502`, `503`, `504`.
- On I/O errors, retry only `HttpTimeoutException` or `ConnectException`; other I/O errors are thrown outward.
- Bounded full jitter prioritizing valid `Retry-After`, never sleeping past the deadline.
- `InterruptedException` propagates to the caller; no retry when cancelled.
- Returns the **final HTTP status** once attempts are exhausted; the caller decides success/failure handling.

Save to `ReliableGetDemo.java`:

```java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.OptionalLong;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class ReliableGetDemo {
    private static final int MAX_ATTEMPTS = 4;

    private ReliableGetDemo() {}

    static boolean retryableStatus(int status) {
        return status == 429 || status == 502
                || status == 503 || status == 504;
    }

    static long remainingNanos(long started, long budgetNanos) {
        return budgetNanos - (System.nanoTime() - started);
    }

    static long fullJitterNanos(int failedAttempt) {
        int shift = Math.min(failedAttempt - 1, 4);
        long capMillis = Math.min(3_000L, 200L << shift);
        long millis = ThreadLocalRandom.current().nextLong(capMillis + 1);
        return TimeUnit.MILLISECONDS.toNanos(millis);
    }

    static OptionalLong retryAfterNanos(String header) {
        if (header == null || header.isBlank()) {
            return OptionalLong.empty();
        }
        String value = header.trim();

        if (value.matches("[0-9]+")) {
            try {
                long seconds = Long.parseLong(value);
                return OptionalLong.of(TimeUnit.SECONDS.toNanos(seconds));
            } catch (NumberFormatException tooLarge) {
                // Very large seconds value: must not be treated as retry immediately.
                return OptionalLong.of(Long.MAX_VALUE);
            }
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();

            Duration delta = Duration.between(Instant.now(), retryAt);
            try {
                return OptionalLong.of(Math.max(0L, delta.toNanos()));
            } catch (ArithmeticException overflow) {
                return OptionalLong.of(
                    delta.isNegative() ? 0L : Long.MAX_VALUE
                );
            }
        } catch (DateTimeParseException invalidDate) {
            return OptionalLong.empty();
        }
    }

    static void waitBeforeRetry(
            long started,
            long budgetNanos,
            int failedAttempt,
            OptionalLong retryAfter)
            throws InterruptedException, HttpTimeoutException {

        long nanos = fullJitterNanos(failedAttempt);
        if (retryAfter.isPresent()) {
            nanos = Math.max(nanos, retryAfter.getAsLong());
        }

        long remaining = remainingNanos(started, budgetNanos);
        if (remaining <= 0L || nanos >= remaining) {
            throw new HttpTimeoutException(
                "Insufficient overall budget for another attempt"
            );
        }

        TimeUnit.NANOSECONDS.sleep(nanos);
    }

    static HttpResponse<String> getWithRetry(
            HttpClient client,
            URI uri,
            Duration budget)
            throws IOException, InterruptedException {

        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be positive");
        }

        long started = System.nanoTime();
        long budgetNanos = budget.toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = remainingNanos(started, budgetNanos);
            if (remaining <= 0L) {
                throw new HttpTimeoutException("Overall GET deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(remaining))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> response;
            try {
                response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8
                    )
                );
            } catch (HttpTimeoutException | ConnectException transientError) {
                if (attempt == MAX_ATTEMPTS) {
                    throw transientError;
                }
                waitBeforeRetry(
                    started, budgetNanos, attempt, OptionalLong.empty()
                );
                continue;
            }

            if (!retryableStatus(response.statusCode())
                    || attempt == MAX_ATTEMPTS) {
                return response;
            }

            OptionalLong serverDelay = retryAfterNanos(
                response.headers()
                    .firstValue("Retry-After")
                    .orElse(null)
            );

            waitBeforeRetry(started, budgetNanos, attempt, serverDelay);
        }

        throw new AssertionError("Unreachable: retry loop exhausted");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println(
                "Usage: java ReliableGetDemo https://your-api.example/v1/items"
            );
            return;
        }

        URI target = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(target.getScheme())
                || target.getHost() == null) {
            throw new IllegalArgumentException(
                "This demo requires an HTTPS URI with a host"
            );
        }

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build()) {

            HttpResponse<String> response = getWithRetry(
                client, target, Duration.ofSeconds(5)
            );

            System.out.println("Final HTTP status = " + response.statusCode());
            // Avoid logging real response bodies if they hold sensitive data.
            System.out.println("Response characters = "
                    + response.body().length());
        }
    }
}
```

**Usage notes:**

- The example uses `BodyHandlers.ofString`: the entire response body is read into a String. For large or untrusted payloads, enforce **size limits** and pick a `BodyHandler`/subscription with appropriate policy to avoid excessive memory consumption.
- `connectTimeout` bounds connection time; `request.timeout` applies to each individual `send`. Neither automatically forms **one** overall SLA; the code computes a cross-attempt deadline.
- `fullJitterNanos` can yield a 0 delay, which is a property of *full jitter*. If a minimum floor is required, choose another variant and evaluate it alongside the `Retry-After` policy.
- If the server instructs waiting longer than the budget, the method throws `HttpTimeoutException` instead of retrying **earlier** than instructed.
- With the default `HttpClient`, `close()` waits for active requests managed by the client to complete; **reuse** a client across the component/application lifecycle instead of creating/closing per attempt.
- The program retries only GET per its contract; **do not copy this retry loop as-is for side-effecting POSTs**.
- The example intentionally does not catch `SSLHandshakeException`, `UnknownHostException`, or other `IOException`s so configuration errors aren't hidden. Expand the taxonomy once you understand the specific service's API/infrastructure.

### 7.1. Checking Behavior on Sample Responses

| Attempt 1 | Next Step | Result |
| --- | --- | --- |
| 200 | No retry | Returns 200 response |
| 404 | No retry | Returns 404 response to business layer |
| 429 + `Retry-After: 2` | Wait at least 2 s if deadline allows | Retries GET |
| 503 + future HTTP-date `Retry-After` | Wait per server hint and jitter | Retries if budget remains |
| 502, attempt 2 returns 200 | Backoff, then GET attempt 2 | Returns 200 |
| `HttpTimeoutException`, attempts remain | Random backoff | Next GET if budget suffices |
| `SSLHandshakeException` | No retry | Propagates exception |
| Caller interrupted in `send`/`sleep` | No retry | Propagates `InterruptedException` |
| All 4 attempts exhausted with 503 | No 5th attempt | Returns final 503 response to caller |
| Retry wait exceeds deadline | No new attempt sent | Throws `HttpTimeoutException` |

## 8. Sending POST: Idempotency Key Is Not `HttpClient` “Magic”

### 8.1. Why Is POST So Prone to Duplication?

Consider a `POST /orders` sending payload:

```json
{
  "customerId": "C-42",
  "itemId": "BOOK-27",
  "quantity": 1
}
```

If the client resends after a timeout while the server already created the order, two distinct order IDs can be generated. There is no way from **a client timeout alone** to know for sure the earlier request did not commit.

An **Idempotency key** is an identifier generated **once per logical operation** and reused across retries of that exact operation. The server must **enforce duplicate detection** to ensure replays do not cause extra business effects.

### 8.2. Example Building a POST with a Stable Key

Suppose an API **explicitly documents** support for an `Idempotency-Key` header with an unquoted UUID string:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

String payload = """
    {"customerId":"C-42","itemId":"BOOK-27","quantity":1}
    """;

// Generate the key once when the business operation starts, never per attempt.
String operationKey = UUID.randomUUID().toString();

HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://orders.example.com/v1/orders"))
    .timeout(Duration.ofSeconds(3))
    .header("Content-Type", "application/json")
    .header("Idempotency-Key", operationKey) // Per example server contract
    .POST(HttpRequest.BodyPublishers.ofString(
        payload, StandardCharsets.UTF_8))
    .build();
```

This snippet only illustrates constructing the request; it does not submit an order. **Apply only when the server defines a matching idempotency contract.** If the server merely logs the header without **deduplicating transactions**, the key does not eliminate duplication risk.

> **Current standard status (November 2026):** the `Idempotency-Key` header is being standardized in **Internet-Draft** `draft-ietf-httpapi-idempotency-key-header-09` (21/11/2026), and is **not yet an official RFC**. The draft uses *Structured Field String* syntax, which may require quotes around the value, e.g., `Idempotency-Key: "uuid..."`. Many APIs implement the header under custom contracts using a raw UUID. **Follow the actual service's contract**; never assume wire format or guarantee levels solely from the header name.

### 8.3. Rules for Using Keys

- **Generate once per business operation.** Retries reuse the **exact same key**, never generating a new one.
- **Never reuse a key for a different payload.** Servers may return an error when the key matches but the payload fingerprint differs.
- **Scope clearly** by tenant/account, endpoint, and operation type; never let two customers accidentally collide on keys.
- **Retain long enough** to cover retry/recovery windows; an expired server TTL can cause a late retry to execute as a brand-new operation.
- **Do not confuse with request ID / trace ID.** Trace IDs serve observability; idempotency keys constrain business execution.
- **Never expose sensitive data** in the key; use an opaque random value/UUID per contract without embedding personal data.
- **Reconcile outcomes** with server state when a response is lost, especially in payment/order APIs.

Even with a strong random UUID, idempotency still depends on the server: concurrency handling, transactions, and persistence. The client **cannot unilaterally guarantee exactly-once**.

## 9. Server-Side Idempotency: What Must Be Stored?

A minimal server-side mechanism should include:

```text
(scope, idempotencyKey) --> state + payloadFingerprint + outcome
                           │
                           ├─ IN_PROGRESS
                           ├─ COMPLETED(result/status)
                           └─ FAILED/EXPIRED per policy
```

Recommended workflow:

1. **Receive request:** validate key, identify tenant/endpoint/operation; compute payload fingerprint if required by contract.
2. **Atomic key registration:** ensure two concurrent requests with the same key cannot both initiate side effects. Use transactions/unique constraints or sufficiently strong distributed primitives.
3. **New key:** execute business logic; tie outcome persistence to the transaction or build an appropriate recovery protocol.
4. **Completed duplicate:** return a response consistent with the original outcome (status/body per API contract).
5. **In-progress duplicate:** wait, return conflict/retry-later, or respond per API; never silently run in parallel as a fresh operation.
6. **Same key with different payload:** reject; never return the original result for non-equivalent input.
7. **Expired key:** publish TTL policy and transaction lookup endpoints so clients avoid resending after key expiration.

State examples:

| Input | Stored State | Handling |
| --- | --- | --- |
| Key K1 and payload P1 | Not present | Reserve K1, run P1 once per transaction policy |
| Key K1 and payload P1 | COMPLETED | Return original outcome |
| Key K1 and payload P1 | IN_PROGRESS | Do not execute twice; return waiting/conflict status per contract |
| Key K1 and payload P2 | Any still-valid K1 state | Report key-reuse / payload-mismatch error |
| Key K2 and payload P1 | New key | Distinct logical operation; **do not** deduplicate by default |

**Important:** storing keys only in a non-atomic or non-durable cache, or persisting before side effects and then crashing, can leave stuck states. Depending on business logic, design transaction boundaries, recovery states, and lookup by business ID.

Idempotency does not automatically guarantee downstream payment gateways, email senders, or message brokers share the same semantics. When a server invokes subsystems, propagate transaction IDs/idempotency keys or apply outbox/deduplication patterns at each required boundary.

## 10. Can the Request Body Be Replayed?

For `POST`/`PUT` retries, **idempotent semantics** alone are insufficient; the data must also **replay faithfully**.

### 10.1. Reusable BodyPublishers

Java SE 27 factories:

```java
HttpRequest.BodyPublisher smallJson =
    HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8);

HttpRequest.BodyPublisher inMemory =
    HttpRequest.BodyPublishers.ofByteArray(payloadBytes);
```

This snippet assumes `json` and `payloadBytes` are already defined in the calling method. When the body is small and already in memory, using an immutable source lets you create fresh requests per attempt with **identical bytes**. If using `byte[]`, never mutate the array after creating the publisher.

### 10.2. Stream Bodies Can Be One-Shot

`HttpRequest.BodyPublishers.ofInputStream(Supplier<InputStream>)` takes a **supplier** to obtain a fresh stream whenever the request needs to be retried:

```java
HttpRequest.BodyPublisher fileBody =
    HttpRequest.BodyPublishers.ofInputStream(
        () -> {
            try {
                return java.nio.file.Files.newInputStream(path);
            } catch (java.io.IOException ex) {
                throw new java.io.UncheckedIOException(ex);
            }
        }
    );
```

This snippet assumes `path` is defined. The supplier must return **a new InputStream with equivalent content** on each invocation. Returning an already-exhausted stream or `null` on subsequent calls causes retries to fail.

Never build a publisher around a one-time network stream or already-consumed source expecting identical replays. For multipart uploads or files modified mid-retry, use snapshots/versioning and policies ensuring body immutability.

### 10.3. Closing Response Bodies Properly

`BodyHandlers.ofString` loads the entire body into memory (suitable for small examples), while `BodyHandlers.ofInputStream` returns a stream for reading the body, which the caller must drain or close when finished to free HTTP resources:

```java
HttpResponse<java.io.InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream()
);

try (java.io.InputStream body = response.body()) {
    // Read and process or discard the body per policy.
}
```

**Never** ignore a streaming error-response body without reading, closing, or cancelling its subscription; doing so can pin connections and hinder `HttpClient` shutdown. If returned content is very large, enforce size limits and avoid unconditional `ofString`.

## 11. Async Retries, Virtual Threads, and Cancellation

### 11.1. send and sendAsync

`HttpClient` supports:

- `send(request, bodyHandler)`: caller **waits** for result or exception; when the thread is interrupted, the default implementation attempts to cancel the exchange but does not guarantee the server did not process it.
- `sendAsync(request, bodyHandler)`: returns `CompletableFuture<HttpResponse<T>>` for asynchronous coordination.
- Virtual threads fit well when many tasks call blocking `send` and wait on I/O. They **do not** give external services infinite capacity.

When choosing async, avoid:

```java
client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
    .orTimeout(1, java.util.concurrent.TimeUnit.SECONDS);
```

and concluding **“underlying I/O was definitely cancelled.”** `CompletableFuture.orTimeout` only completes the future exceptionally on expiry; actual HTTP exchange/cancellation boundaries require checking the API and designing explicit lifecycle handling.

### 11.2. Avoid Blocking Crowds of Threads Just to Sleep for Backoff

In high-concurrency systems, calling `Thread.sleep` for backoff occupies the **current thread**; with virtual threads, waiting costs far fewer carrier resources than platform threads, yet still keeps many live tasks consuming quotas and memory.

In event-driven/async models, a `ScheduledExecutorService` can schedule retries without holding a sleeping platform thread per request. Regardless of approach, safeguard:

- Total attempts / overall deadline.
- Cancellation of scheduled retry tasks when a request is cancelled.
- Scoped propagation of context/trace IDs, preventing tasks from running after resources close.
- Never retrying non-idempotent operations without a contract.
- Bounding queued retries and downstream connection pools.

### 11.3. HttpClient Lifecycle

`HttpClient` is immutable once built and can send multiple requests. Clients generally manage connection pooling; creating **a new client per attempt** forfeits connection reuse and consumes extra resources.

Since Java 21, `HttpClient` provides lifecycle close APIs like `close()`/`shutdown()`. `close()` performs an orderly shutdown and can **wait for in-flight requests to complete**, especially if streaming bodies remain unread/unclosed. Let the component/application owning the client close it at the right time; **never** close a client shared by other requests just because one request timed out.

## 12. Protecting Systems from Retry Storms

A production retry policy should never be just a `for` loop:

### 12.1. Bound Both Attempt Count and Total Duration

If each layer allows 3 attempts across 4 layers, one user request can subject downstream to up to `3^4 = 81` calls under nested retries. Attempt count **includes the initial try**; “3 retries” means up to **4 attempts** when defined that way.

Specify explicitly:

- `maxAttempts` per operation.
- `totalDeadline` for the entire workflow.
- `perAttemptTimeout` less than or equal to remaining time.
- `maxBackoff` and `Retry-After` policy.
- `retryBudget` system-wide, not just per request.

### 12.2. Circuit Breakers, Bulkheads, Rate Limits

| Mechanism | What It Protects |
| --- | --- |
| **Retry budget** | Prevents total retries from consuming too much traffic share |
| **Backoff + jitter** | Spreads out retry attempts over time |
| **Circuit breaker** | Stops/reduces attempts when downstream fails continuously, probing via half-open |
| **Bulkhead / Semaphore** | Caps concurrent calls to an upstream service |
| **Rate limiter** | Honors quotas over a time window |
| **Queue backpressure** | Prevents unbounded task buildup when downstream slows down |
| **Cache / stale response / fallback** | Reduces call volume when business rules allow fallback data |

Not every application needs all mechanisms. What matters is placing **explicit bounds** wherever retries could amplify load.

### 12.3. Retries and Observability

Record controlled metrics or events:

- `service` / `operation` / `HTTP method`, status group, and exception class.
- Attempts made, retry count, retry reason.
- Chosen backoff, received `Retry-After`, total request duration.
- Outcome: success-first-try, success-after-retry, non-retryable failure, max-attempts, deadline-exceeded, cancelled.
- Active requests, pending tasks, connection limits, and retry budget usage.
- For side-effecting operations: lookup outcomes by **business operation ID** when the outcome was uncertain.

**Never log tokens/`Authorization` headers, request bodies with personal data, secrets, or idempotency keys if those keys can infer transactions.** Use safe trace IDs and deliberate redaction.

## 13. Common Mistakes and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| An order is created twice after timeout | Retrying `POST` without idempotency | Per-operation key + server dedup or outcome query |
| `Idempotency-Key` header sent yet transactions still duplicate | Server does not enforce / TTL expired / race condition | Design atomic key reservation and transaction/recovery |
| Client generates a new key on every attempt | Duplicate looks like a brand-new request | Generate key once and reuse for the same payload |
| GET keeps retrying on 404 | Retrying every HTTP status | Retry only statuses classified as transient |
| `SSLHandshakeException` retried repeatedly | Catching all `IOException`s | Fail fast on TLS/config errors; retry only transient errors |
| GET still retries when caller is interrupted | Swallowing `InterruptedException` | Propagate, stop retrying, and clean up |
| 429 triggers immediate retry | Ignoring `Retry-After`/quotas | Wait per guidance and enforce rate limits |
| Huge `Retry-After` overflows on parse and gets ignored | Unhandled integer overflow | Represent “wait very long”; abort when exceeding budget |
| 5-second timeout yet retries take 20 seconds | Resetting timeout per attempt | Track overall deadline via `System.nanoTime()` |
| 503 hits thousands of clients, all retry together | Fixed backoff without jitter | Bounded exponential backoff + jitter |
| Multiple layers retry independently | Retry amplification | Designate one retry-owning layer and budget |
| Server committed yet client gets `IOException` | Response lost after processing | Treat outcome as **uncertain**; require idempotency/status query |
| Upload retry sends empty body | Publisher backed by a one-shot InputStream | Use replayable source / fresh supplier, keep payload stable |
| `BodyHandlers.ofString` used on huge responses | Buffers entire body in RAM | Bound size, use streaming handler with cleanup |
| Streaming error response left unclosed | HTTP connection/resources unreleased | Drain, close, or cancel response body |
| Retrying 504 on keyless debit operation | Upstream may already have committed | Retry only when business semantics protect against duplication |
| Treating `HttpClient.close()` as instant request cancel | Orderly close can wait on I/O | Manage app lifecycle and per-request timeouts/cancellations |
| No metrics after retries | Logging only final result | Record attempts/backoff/status/latency with redaction |

## 14. Design Checklist When Calling External Services

1. **Identify the operation:** GET/PUT/DELETE or POST/PATCH, and what side effects exist? Is it truly idempotent?
2. **Classify errors:** Which statuses are retryable, which exceptions are transient, and which failures must return immediately?
3. **Ensure body replayability:** Payload/headers stay constant across attempts; one-shot streams need a supplier/replay strategy.
4. **Cap max attempts:** Count **including** the initial attempt.
5. **Enforce overall deadline:** Measure with a monotonic clock; cap per-attempt timeouts to remaining time.
6. **Use capped exponential backoff with jitter:** Avoid synchronizing clients.
7. **Honor `Retry-After`:** Seconds or HTTP-date; never retry early when the server asks you to wait.
8. **Never swallow interruption:** Stop retrying when cancelled and clean up resources.
9. **For side effects:** Require server-side idempotency or an outcome-verification mechanism before retrying.
10. **Keep key per operation:** Same key/same payload across the whole retry chain; verify TTL/scope/fingerprint.
11. **Bound resources:** Rate limits, bulkheads, connection pools, retry budgets, and circuit breakers as needed.
12. **Never turn timeout into “definitely failed”:** Server may have committed; handle uncertain outcomes explicitly.
13. **Close bodies/clients in proper scope:** Streaming bodies must be consumed or closed; shared clients managed by the application.
14. **Instrument and test:** Test 429, 503, 502, 504, connect timeout, TLS failure, caller interrupt, large `Retry-After`, body replay, and concurrent duplicate POSTs.
15. **Read provider contracts:** Never assume every `Idempotency-Key` header follows a finalized standard or works automatically.
16. **Stay on current APIs:** Use Java 27 `java.net.http` and current HTTP RFCs; avoid legacy code assuming `HttpClient` is uncloseable or auto-retries all requests safely.

## 15. Official References

- [`HttpClient` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`/`sendAsync`, interruption, connection pool, and lifecycle.
- [`HttpRequest.Builder` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — `timeout(Duration)`, HTTP methods, headers, and request builder.
- [`HttpRequest.BodyPublishers` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — bodies from String, byte array, or InputStream supplier.
- [`HttpResponse.BodyHandlers` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — handling body as String, InputStream, or other types; streaming body lifecycle.
- [`HttpTimeoutException` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpTimeoutException.html) — request timeout.
- [`ThreadLocalRandom` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html) — non-cryptographic jitter.
- [RFC 9110 — HTTP Semantics, §9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) — semantics of safe/idempotent methods and retry conditions.
- [RFC 9110 — HTTP Semantics, §10.2.3 Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3) — header with target timestamp or delay seconds.
- [RFC 6585 — §4, 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) — rate limiting and Retry-After.
- [IETF HTTPAPI — Idempotency-Key Header, Internet-Draft -09 (21/11/2026)](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09) — draft undergoing standardization; **not yet an RFC**, does not replace provider contracts.
