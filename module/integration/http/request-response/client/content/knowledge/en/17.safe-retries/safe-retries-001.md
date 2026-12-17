# Classifying Retryable Failures by Semantics and Processing State

> **Chapter:** Safe Retries  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing with JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network scenarios.  
> **Scope:** Classifying HTTP and transport errors by request semantics, level of certainty about whether the server processed the request, request replayability, and time budget. Examples use Java 17+, Spring Framework 6.1+, Reactor, and JDK HttpClient; adjust APIs according to your actual version.

## 1. Why can't we retry based solely on exceptions?

An ordering application sends:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-op-42

{"sku":"P-42","quantity":2}
```

The server saved the order, but the connection was reset before the `201 Created` response reached the client. On the application side, the call throws an exception. If the code handles every exception with `retry(3)`, the client may resend the POST and create an additional order.

In another scenario, the client cannot connect to the host because DNS fails to resolve. The request never reached the server. Retrying after a short interval may be reasonable if the DNS error is only transient. Both situations can be represented by an exception, yet **the processing state of the request is completely different**.

Therefore, a retry decision must answer four questions simultaneously:

1. **Which layer does the error belong to?** HTTP response, DNS, TCP, TLS, timeout, decoding error, or business error?
2. **How far did the request get?** Definitely not sent, response received, or sent without knowing how far the server processed it?
3. **Is repeating it safe?** Does the HTTP method have idempotent semantics, does the server support an idempotency key, and is the body replayable?
4. **Is there budget remaining?** Do the deadline, retry budget, `Retry-After`, and current load allow retrying?

**Retrying is not a way to turn a failed request into a successful one. Retrying is a conditional decision to replay an operation.**

### Learning Objectives

After this lesson, you will be able to:

- Distinguish between potentially transient errors, permanent errors, and errors requiring business intervention.
- Classify into three states: **definitely not sent**, **response received**, and **outcome unknown**.
- Understand safe/idempotent according to HTTP semantics and practical limitations when retrying.
- Determine when GET, PUT, DELETE, POST, and PATCH are allowed to be retried.
- Use `Retry-After`, exponential backoff, jitter, retry budgets, and overall deadlines.
- Design a stable idempotency key for a logical operation.
- Avoid multi-layer retries, retry storms, non-replayable request bodies, and masked errors.
- Test the actual number of requests reaching the server, including the case where the server processed the request but the response was lost.

## 2. Three classification axes: failure, processing state, and replayability

### 2.1. First axis: where did the error come from?

| Category | Examples | HTTP response received? |
| --- | --- | --- |
| HTTP client received error response | 400, 401, 403, 404, 409, 429, 503 | Yes |
| Name resolution | DNS lookup failure | No |
| Connection | Connection refused, connect timeout | No |
| TLS | Certificate expired, hostname mismatch, handshake failure | Usually no HTTP response from origin |
| Sending request | Write timeout, connection reset during upload | May not have sent the full body |
| Reading response | Read timeout, truncated body, reset after headers | May have received a partial response |
| Decode/contract | Invalid JSON schema, incorrect content type, unknown enum | Usually response received |
| Business | Version conflict, insufficient stock, invalid command | Usually valid HTTP response received |
| Local resources | Pool lease timeout, worker queue full, bulkhead reject | Not certain the request went over the network |

Not every error without a status is transient. For example, an expired certificate, hostname mismatch, or misconfigured URL will usually not disappear on their own after 200 ms. Conversely, an HTTP 503 may indicate a temporarily overloaded upstream, or it could be a persistent configuration error.

### 2.2. Second axis: what does the client know about the processing state?

This is the most critical axis when a request has side effects.

<box>
  <title>Three states to distinguish</title>
  <box border radius="lg" padding={3} gap={1}>
    **A. Definitely not sent / not accepted**

    The client has evidence that the request did not reach a stage where the server could process it, for example a DNS resolution error before a connection was established. If the body and operation are replayable, a retry can generally be considered.
  </box>
  <box border radius="lg" padding={3} gap={1}>
    **B. HTTP response received**

    The client knows the status and headers. Classify by status, API contract, error code, and `Retry-After`. A 4xx/5xx response does not automatically mean it is retryable.
  </box>
  <box border radius="lg" padding={3} gap={1}>
    **C. Outcome unknown**

    The request may have reached the server and caused a side effect, but the response never arrived or the body was cut off. The client cannot infer that the server did not process it. Only retry when there is an idempotency/deduplication contract or a reconciliation mechanism.
  </box>
</box>

### 2.3. Third axis: is the request replayable?

An operation should only be retried when **both business semantics and payload** permit replaying:

- Can the request body be recreated with the exact same content?
- Can a partially read file stream be reopened?
- Are the multipart boundary and metadata validly regenerated?
- Must the token, timestamp, signature, or nonce be regenerated?
- Is the idempotency key preserved across attempts of the same operation?
- Does the server store the result by key and return the previous result upon receiving a duplicate key?

**A replayable body does not mean a replayable operation.** A POST body can be resent byte-for-byte, yet the business logic may still create two orders.

### 2.4. General decision matrix

| State | Safe/idempotent operation? | Replayable body? | Preliminary decision |
| --- | --- | --- | --- |
| Definitely not sent | Yes | Yes | Can retry if error is potentially recoverable and deadline remains |
| Definitely not sent | No | Yes | Can retry because there is no side effect yet, but must verify the request truly was not sent |
| Definitely not sent | Yes | No | Cannot replay body; recreate body from a controlled source or stop |
| Response 429/503 received | Yes | Yes | Can retry according to `Retry-After`/backoff, budget, and contract |
| Response 400/401/403/422 received | Any | Any | Usually fix input/auth/permissions first; do not retry indefinitely as-is |
| Outcome unknown | Has idempotent semantics | Yes | Can retry with limits if server honors semantics and contract |
| Outcome unknown | POST with server-supported idempotency key | Yes | Can retry with the same key per retention/contract |
| Outcome unknown | Not idempotent, no deduplication | Yes | Do not retry blindly; query status or reconcile |
| Any | Any | No | Do not retry automatically if payload cannot be safely recreated |

This is a **decision matrix**, not an automatic algorithm for every API. You must know what the server actually does with statuses and keys, rather than looking only at the HTTP method.

## 3. HTTP methods: what do safe and idempotent mean?

HTTP defines several semantic properties of methods:

- **Safe:** the client does not request the server to perform a business state change through that method. `GET` and `HEAD` are typical safe methods.
- **Idempotent:** executing the same request multiple times has the same intended effect as executing it once. `PUT` and `DELETE` have idempotent semantics according to HTTP.
- **POST:** neither safe nor idempotent by default.
- **PATCH:** not idempotent by default; depends on the patch document and endpoint semantics.

### 3.1. Method and retry table

| Method | Safe? | Idempotent per HTTP semantics? | Retry guidance |
| --- | --- | --- | --- |
| GET | Yes | Yes | Usually can retry transient errors, while still bounding load/deadline |
| HEAD | Yes | Yes | Similar to GET; check response semantics |
| OPTIONS | Yes | Yes | Usually can retry on temporary errors |
| PUT | No | Yes | Can retry with the same representation and appropriate preconditions |
| DELETE | No | Yes | Can retry per intended effect; subsequent status may differ |
| POST | No | Not by default | Requires idempotency key or deduplication contract before retrying unknown outcomes |
| PATCH | No | Not by default | Depends on patch type; must have an explicit contract |

### 3.2. Idempotent does not mean identical responses

For example:

```http
DELETE /v1/items/P-42 HTTP/1.1
```

The first time, the server deletes the resource and returns `204 No Content`. The second time, the resource is already gone, and the server may return `404 Not Found`. The responses differ, yet the intended effect—"the resource no longer exists"—has been achieved.

The same applies to PUT: the same representation may return `200` the first time and `204` the next time, depending on the API. With `If-Match`, the first update changes the ETag; a retry with the old ETag may receive `412 Precondition Failed`. Therefore, **idempotency does not permit ignoring preconditions or interpreting statuses arbitrarily**.

### 3.3. Safe does not mean resource-free

GET may be semantically safe, yet it still:

- Consumes quota/rate limits.
- Triggers audit/access logs.
- Increases database/cache load.
- Returns sensitive data depending on the token.
- Causes side effects if the server violates HTTP semantics.

Do not retry GET infinitely just because the method is safe. Safe/idempotent is a semantic condition, not a resource budget.

### 3.4. PATCH can be idempotent if designed that way in the contract

A patch like "set status to CLOSED" can have an idempotent intended effect. A patch like "increment quantity by 1" is not idempotent:

```json
{"op":"replace","path":"/state","value":"CLOSED"}
```

versus:

```json
{"op":"add","path":"/quantity","value":1}
```

If the second request is applied repeatedly, quantity may be incremented twice. You must examine the media type, patch format, and business logic, rather than inferring from the word PATCH.

## 4. Classifying HTTP statuses by semantics

A status is an important signal, but it is not a complete retry policy.

### 4.1. 2xx: HTTP-level success, business processing may not be finished

| Status | Common meaning | What to do |
| --- | --- | --- |
| 200 OK | Request processed successfully | Validate body and business result |
| 201 Created | Resource created | Read `Location`/body; do not re-POST just because caller lost the response |
| 202 Accepted | Request accepted for processing | Track operation ID; do not resend POST just because job is not finished |
| 204 No Content | Success with no body | Do not attempt to deserialize JSON |

If a client receives `202` and polls for status, the polling GETs are **separate requests**. Retrying the POST is not a way to wait for the operation to complete.

### 4.2. 4xx: usually requires changing the request or business handling

| Status | Common meaning | Retry the same request? |
| --- | --- | --- |
| 400 Bad Request | Invalid syntax/parameter/body | Usually no |
| 401 Unauthorized | Missing or invalid credentials | May refresh token and resend **once within limits**, if audience matches and body is replayable |
| 403 Forbidden | Authenticated but insufficient permissions | Usually no; fix scope/permission |
| 404 Not Found | Resource/route does not exist or hidden by permissions | Not by default; per contract may represent an empty result |
| 405 Method Not Allowed | Method not supported by endpoint | No |
| 408 Request Timeout | Server/gateway returned HTTP timeout | May retry if operation is safe and policy allows |
| 409 Conflict | Business/state conflict | Usually must re-read or resolve conflict |
| 412 Precondition Failed | `If-Match`/precondition no longer holds | Do not blindly retry with the old ETag |
| 413 Content Too Large | Body exceeds limit | No; reduce/split payload if contract supports |
| 415 Unsupported Media Type | Unsupported Content-Type | Fix media type/encoding |
| 422 Unprocessable Content | Data failed business validation | Do not retry as-is |
| 425 Too Early | Server rejects request with risk of premature replay | Retry only per appropriate semantics and transport/protocol policy |
| 429 Too Many Requests | Rate limit | May retry after waiting period, considering `Retry-After` |

### 4.3. 5xx: not every status is transient

| Status | Common interpretation | Handling guidance |
| --- | --- | --- |
| 500 Internal Server Error | Server encountered internal error | May be transient or a code bug; bounded retry if safe |
| 501 Not Implemented | Server does not support functionality | Usually do not retry |
| 502 Bad Gateway | Gateway received invalid response from upstream | May be transient; check source and retry budget |
| 503 Service Unavailable | Service overloaded/maintenance | May retry per `Retry-After`, load limits |
| 504 Gateway Timeout | Gateway did not receive response in time | Operation outcome may be unknown; retry only if safe/idempotent |
| 505 HTTP Version Not Supported | Unsupported HTTP version | Do not retry with same protocol/config |

**500 does not mean "retrying will definitely succeed."** If the server consistently throws an error due to invalid data or a deterministic bug, retrying only multiplies load. Stable error codes, correlation IDs, and upstream observability are required.

### 4.4. HTTP 408/504 vs. client-side timeouts

| Event | What does the client receive? | Classification |
| --- | --- | --- |
| Server returns `408` | An HTTP 408 status response | HTTP failure with response |
| Gateway returns `504` | An HTTP 504 status response | HTTP failure from gateway |
| JDK throws `HttpTimeoutException` | Client-side timeout | Not an HTTP status |
| OkHttp throws `SocketTimeoutException`/`IOException` | Phase-specific I/O error | May not have a complete response |
| Reactor `timeout` emits `TimeoutException` | Publisher did not emit signal in time | Client-side cancellation; does not prove server rollback |

Do not convert every timeout exception into "upstream returned 504" in metrics. If your API wants to return 504 to its caller, that is **mapping at your own server boundary**, not the original response from upstream.

## 5. Classifying transport errors by request state

### 5.1. Errors before the request can be sent

Situations where you can usually tell the request did not reach the origin:

- Malformed URI before calling the client.
- DNS lookup failed before obtaining a route.
- TCP connection refused when unable to connect to origin.
- Failed to acquire a connection from the pool before the request started, if the client explicitly reports this phase.
- TLS certificate validation failed before sending the HTTP request within an established tunnel.

These errors may **not yet have caused side effects at the origin**, but retrying is still not necessarily useful. Permanent DNS errors, wrong ports, expired certificates, or misconfigured trust stores require fixing configuration, not repeating 10 times.

### 5.2. Errors while sending the request

Examples:

- Write timeout during upload.
- Connection reset while sending the body.
- Caller cancelled while the request body was streaming.

The client may know it sent part or not all of the body, but not every transport provides strong enough evidence of how many bytes the origin received and processed. A proxy may buffer the request before forwarding; the server may start processing before the client finishes writing.

**Without clear evidence that the request was not accepted, be conservative and treat the state as outcome unknown with respect to side effects.**

### 5.3. Errors while waiting for/reading the response

This is the dangerous situation:

1. The client sent the full request.
2. The server may have committed the transaction.
3. The server sent the response, but the network reset or the client timed out before receiving it completely.
4. The client only sees an exception.

For GET, retrying is usually reasonable if deadline remains. For a POST creating a payment/order/reservation, **an exception is not proof that the resource was not created**.

### 5.4. Do not guess state from the exception name alone

An `IOException` or `ResourceAccessException` can wrap many causes. To classify more accurately, inspect:

- The exception cause chain.
- HTTP status/headers if a response was received.
- Transport phase/metrics if provided by the client.
- How much of the request body was subscribed/written.
- Proxy/gateway logs by request ID.
- Server operation/idempotency record.

If there is insufficient evidence, choose the **outcome unknown** branch; do not artificially inflate certainty.

## 6. Retry decision table by error and semantics

| Error | GET/HEAD | PUT/DELETE | Side-effecting POST/PATCH | Additional conditions |
| --- | --- | --- | --- | --- |
| Transient DNS | May retry | May retry if body is replayable | Only if definitely not sent; if unclear, requires idempotency | Cap attempts, deadline |
| Connection refused | May retry | May retry | Depends on evidence that request was not sent | Check endpoint/health |
| Connect timeout | May retry | May retry | Only when not connected/could not have sent request | Distinguish proxy/origin |
| TLS certificate invalid | No | No | No | Fix trust/cert/hostname |
| Write timeout/reset during upload | May retry | Requires replayable body | Outcome may be unknown | Idempotency/reconciliation |
| Read timeout after sending | May retry | May per idempotent contract | Do not retry blindly | Server may have processed |
| HTTP 400/422 | No | No | No | Fix request |
| HTTP 401 | Refresh then may resend once | Similar, consider replayability | Only after bounded auth refresh and safe/idempotent operation | Do not loop |
| HTTP 403 | No | No | No | Fix permissions |
| HTTP 404 | Per contract | Per contract | Per contract | May be a domain outcome, not transient |
| HTTP 409/412 | Not blindly | Not blindly | Not blindly | Re-read state/ETag and resolve conflict |
| HTTP 429 | May | May if idempotent | Only if idempotent/deduplicated | `Retry-After` + rate control |
| HTTP 500 | Conditionally | Conditionally | Only with idempotency/reconciliation | Identify deterministic errors |
| HTTP 502/503/504 | Often conditionally | Conditionally | Outcome may be unknown | Deadline, retry budget, body replay |
| JSON decode/schema error | No | No | No | Contract/version/decoder bug |
| Local bulkhead reject | May try again later | May | May if not sent | Avoid creating further queue overload |

The word "may" does not mean always retry. It means **eligible for consideration after passing the remaining conditions**.

## 7. Idempotency key: protecting the logical operation, not each attempt

### 7.1. One key for one business operation

Suppose a user clicks "Create Order" once. The application generates:

```text
logical operation = create-order-42
idempotency key  = 7e8d... (opaque random value)

attempt #1 -> Idempotency-Key: 7e8d...
attempt #2 -> Idempotency-Key: 7e8d...
attempt #3 -> Idempotency-Key: 7e8d...
```

**Do not generate a new key inside the retry function or a per-attempt interceptor.** If each attempt has a different key, the server treats them as distinct operations and may create multiple resources.

### 7.2. What must the server contract specify?

A reliable idempotency implementation must define:

1. **Scope:** is the key unique per tenant, account, endpoint, or system-wide?
2. **Payload matching:** what error is returned if the same key is sent with a different body?
3. **Atomicity:** are writing the idempotency record and the side effect protected within the same transaction/consistency boundary?
4. **Concurrent duplicates:** if two requests with the same key arrive simultaneously, does one process while the other waits/receives which result?
5. **Stored response:** does a retry with the same key receive the original status/body/headers or an operation status?
6. **Retention:** how long is the key kept? Can the client still retry after that window?
7. **Failure state:** if the server crashes before/after commit, what state is the record in?
8. **Security:** is the key scoped to principal/tenant and protected against information leakage?

The `Idempotency-Key` header is merely a convention until the provider implements and publishes the rules above.

### 7.3. Do not use an idempotency key to mask payload changes

If the first attempt sends:

```json
{"sku":"P-42","quantity":2}
```

but the second attempt with the same key sends:

```json
{"sku":"P-42","quantity":3}
```

the server must reject it or handle it per contract. The client must keep the **same logical payload** for an operation; if the user edits the quantity, that is a new operation with a new key.

### 7.4. Outcome unknown: query status before replaying

If the provider offers:

```http
GET /v1/operations/by-idempotency-key/{key}
```

the client can query the status by key after a timeout. The endpoint name is illustrative; you must use the API the provider actually supports. If there is no lookup endpoint, retrying with the same key is only safe when the server guarantees deduplication by key within the retention window.

## 8. Is the request body replayable?

A retry policy may choose the right status yet still fail because the body has already been consumed.

| Body source | Replayability | What to check |
| --- | --- | --- |
| Small DTO/JSON in memory | Usually recreatable | Preserve logical payload and serializer semantics |
| Byte array | Recreatable | Memory and size limits |
| File path | Usually reopenable | File is not modified between attempts; handle management |
| Already-opened InputStream | Usually cannot auto-rewind | Open a new stream or do not retry |
| Multipart with file stream | Depends on each part | Boundary, filename, content type, stream repeatability |
| One-shot data publisher | May not be replayable | Operator/source may emit only once |
| Live camera/socket/pipe | Usually not replayable | Needs bounded buffering/persistence or stop retrying |

### 8.1. Recreating the body from a stable source

If uploading from a file that has been saved and checksum-verified:

```java
import java.nio.file.Path;
import java.nio.file.Files;
import java.io.InputStream;

Path source = Path.of("/data/outbound/report.csv");

// Each attempt opens a new stream from the same fixed file.
InputStream openAttemptBody() throws java.io.IOException {
    return Files.newInputStream(source);
}
```

This snippet only illustrates reopening a file. You must ensure the file is not written/replaced between attempts, close streams properly, bound byte counts, and verify the checksum. Do not keep a partially read InputStream and pass it to the next attempt.

### 8.2. WebClient and body publisher

```java
Mono<UploadReceipt> upload(Path path, String key) {
    return Mono.defer(() ->
            webClient.post()
                    .uri("/v1/uploads")
                    .header("Idempotency-Key", key)
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .body(BodyInserters.fromResource(
                            new FileSystemResource(path)))
                    .retrieve()
                    .bodyToMono(UploadReceipt.class));
}
```

`Mono.defer` helps recreate the request spec on each subscription, but **does not by itself prove every body source is replayable**. With a stable file path, the Resource can open a new stream; with a one-shot InputStreamResource, that may not hold. Test the number of file opens, actual bytes sent, and cleanup.

## 9. Retry-After: respecting the server's requested wait time

`Retry-After` commonly appears in `429 Too Many Requests` or `503 Service Unavailable` responses. It can express:

- **Delta-seconds:** number of seconds to wait, e.g., `Retry-After: 3`.
- **HTTP-date:** timestamp after which retrying is allowed, e.g., `Retry-After: Wed, 21 Oct 2026 07:28:00 GMT`.

### 9.1. Usage rules

1. Read the header from the actual response; do not parse from error body text.
2. Parse according to standard HTTP-date/seconds formats.
3. Account for clock skew when using HTTP-date; prefer synchronized system clocks and cap the duration.
4. Do not wait longer than the remaining business deadline.
5. If the server asks to wait 60 seconds but the caller has 5 seconds left, **do not retry** within the current operation; return an informative error.
6. Do not retry immediately just because the header is missing or fails to parse; use a defined fallback policy.
7. Respect service-wide rate limits, not just per-request limits.

### 9.2. Exponential backoff and jitter

A basic backoff:

\[
cap_n = \min(maxDelay,\ baseDelay \times 2^{n-1})
\]

Full jitter:

\[
delay_n \sim Uniform(0, cap_n)
\]

Example with `baseDelay = 200ms`, `maxDelay = 5s`:

| Retry index | Cap before jitter | Full jitter range |
| ---: | ---: | --- |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1,600 ms | 0–1,600 ms |
| 5 | 3,200 ms | 0–3,200 ms |
| 6+ | 5,000 ms | 0–5,000 ms |

Jitter reduces the likelihood of multiple clients retrying at the exact same moment. When `Retry-After` is present, the policy must coordinate the server value with local backoff and the deadline; **do not choose a shorter wait than the server requested** just to finish faster.

### 9.3. Application-level Retry-After parser example

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }
        String trimmed = value.trim();

        try {
            long seconds = Long.parseLong(trimmed);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Continue and try HTTP-date.
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    trimmed,
                    DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
            Duration delay = Duration.between(
                    clock.instant(), retryAt);
            return Optional.of(delay.isNegative()
                    ? Duration.ZERO : delay);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
```

This is an illustrative parser following the RFC 1123 date form commonly used in HTTP-date. Production needs to handle range overflow for delta-seconds, maximum caps, clock skew, HTTP-specification date formats/parsers, and parse failure logging without sensitive data. The parser returning a `Duration` does not mean the application must wait; the caller still checks against the deadline and max delay.

## 10. Backoff, retry budget, and overall deadline

Retries require three simultaneous limits:

- **Attempt limit:** maximum number of tries (explicitly state whether it is total attempts or retries after the first).
- **Time budget:** how much time remains in the logical operation.
- **Retry budget/load policy:** how many extra requests a service is allowed to consume for error recovery.

### 10.1. Total attempts vs. retries

`retry(3)` in many APIs means **three retries after the initial attempt**, i.e., up to four attempts total. Other configurations may define `maxAttempts=3` as three attempts total. Property names alone are not clear enough: read the documentation and write tests verifying the actual request count.

### 10.2. Computing the deadline before starting

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

final class Deadline {
    private final long startNanos = System.nanoTime();
    private final long budgetNanos;

    Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        this.budgetNanos = budget.toNanos();
    }

    Duration remaining() throws TimeoutException {
        long left = budgetNanos - (System.nanoTime() - startNanos);
        if (left <= 0) {
            throw new TimeoutException("Deadline exceeded");
        }
        return Duration.ofNanos(left);
    }
}
```

`System.nanoTime()` is for elapsed time within a single process, not a timestamp to send raw to another machine. When propagating deadlines across service boundaries, use a format/contract that accounts for clock skew and always cap by the receiving server's policy.

### 10.3. A retry decision algorithm

```text
on failure:
  1. If no deadline remains -> STOP
  2. Identify error type and HTTP status (if any)
  3. If permanent/config/auth/validation/conflict -> STOP or handle separately
  4. Determine request state:
       NOT_SENT / RESPONSE_RECEIVED / OUTCOME_UNKNOWN
  5. Check method semantics + idempotency contract
  6. Check whether request body is replayable
  7. Check attempts/retry budget/circuit breaker
  8. Compute delay = policy backoff + Retry-After
  9. If delay + attempt budget exceeds deadline -> STOP
 10. Resend the same logical operation, payload, and idempotency key
```

### 10.4. Retry budget prevents amplification

A service can set a retry quota—for example, additional retries may only represent a small percentage relative to successful requests within a time window. When upstream degrades and the retry budget is exhausted, **fail fast** instead of sending more load.

A retry budget differs from an attempt limit:

- Attempt limit bounds a single operation.
- Retry budget bounds **the entire system or a single downstream** over a period of time.
- A circuit breaker can stop calling a failing upstream; it does not replace idempotency.

## 11. Code for classifying failures before retrying

### 11.1. An illustrative decision model

Instead of an `isRetryable(Throwable)` function that only returns a boolean, you can represent the decision with a reason:

```java
enum ProcessingState {
    DEFINITELY_NOT_SENT,
    RESPONSE_RECEIVED,
    OUTCOME_UNKNOWN
}

enum RetryReason {
    TRANSIENT_CONNECT,
    RATE_LIMITED,
    UPSTREAM_UNAVAILABLE,
    AUTH_REFRESH_ONCE,
    PERMANENT_HTTP,
    VALIDATION,
    CONFLICT,
    TLS_CONFIGURATION,
    DECODE_FAILURE,
    LOCAL_OVERLOAD,
    UNSAFE_UNKNOWN_OUTCOME,
    BODY_NOT_REPLAYABLE,
    DEADLINE_EXHAUSTED
}

record RetryDecision(
        boolean retry,
        RetryReason reason,
        ProcessingState processingState,
        Duration delay) {}
```

These data types help metrics and logs show **why** a request was retried or stopped. In real systems, the processing state may not be known precisely; preserve `OUTCOME_UNKNOWN` rather than forcing every error into `DEFINITELY_NOT_SENT`.

### 11.2. Conditional HTTP status classification

```java
RetryDecision classifyHttpStatus(
        int status,
        boolean idempotentOperation,
        boolean bodyReplayable,
        Duration retryAfter,
        Duration remaining) {

    if (remaining.isZero() || remaining.isNegative()) {
        return new RetryDecision(false,
                RetryReason.DEADLINE_EXHAUSTED,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    if (!bodyReplayable) {
        return new RetryDecision(false,
                RetryReason.BODY_NOT_REPLAYABLE,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    boolean candidate = status == 408
            || status == 429
            || status == 502
            || status == 503
            || status == 504;

    if (!candidate) {
        RetryReason reason = status == 409 || status == 412
                ? RetryReason.CONFLICT
                : status == 400 || status == 422
                ? RetryReason.VALIDATION
                : RetryReason.PERMANENT_HTTP;
        return new RetryDecision(false, reason,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    if (!idempotentOperation) {
        return new RetryDecision(false,
                RetryReason.UNSAFE_UNKNOWN_OUTCOME,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    Duration delay = retryAfter == null
            ? Duration.ofMillis(200) : retryAfter;
    if (delay.compareTo(remaining) >= 0) {
        return new RetryDecision(false,
                RetryReason.DEADLINE_EXHAUSTED,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    return new RetryDecision(true,
            status == 429 ? RetryReason.RATE_LIMITED
                    : RetryReason.UPSTREAM_UNAVAILABLE,
            ProcessingState.RESPONSE_RECEIVED,
            delay);
}
```

This is a **teaching sample**, not a complete retry library:

- The candidate status set depends on the API/provider; 500 may be added conditionally.
- `retryAfter` must be parsed/capped and combined with jitter before being passed in.
- `idempotentOperation` must come from the actual contract, not just inferred from the method name.
- `bodyReplayable` must be verified against the actual body source.
- `remaining` needs to account for the next attempt's execution time as well, not just the delay.
- 401 token refresh, 407 proxy auth, 425, redirects, and transport failures require separate policies.

### 11.3. Transport errors need their own processing state

Do not write:

```java
boolean retryable(Throwable ex) {
    return ex instanceof IOException;
}
```

Because `IOException` can represent transient DNS, invalid TLS certificate, reset while sending POST, truncated response body, or local file error. You must analyze the cause, phase, and operation semantics.

A better classification interface:

```java
interface FailureClassifier {
    RetryDecision classify(
            Throwable error,
            RequestSemantics request,
            ProcessingState processingState,
            Duration remaining);
}

record RequestSemantics(
        String method,
        boolean idempotentByContract,
        boolean bodyReplayable,
        boolean serverDeduplicatesKey) {}
```

`RequestSemantics` is per-endpoint adapter metadata. Do not let callers arbitrarily set `idempotentByContract=true` just to get past an exception.

## 12. Example with JDK HttpClient: bounded GET retries

JDK HttpClient returns an `HttpResponse` for HTTP statuses like 429/503; it does not convert all 4xx/5xx into exceptions by default. Therefore, the code needs to **read the status and decide**.

### 12.1. A simple GET loop

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryReader {
    private final HttpClient client;

    public InventoryReader(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> getWithLimitedAttempts(URI uri)
            throws IOException, InterruptedException {
        int maxAttempts = 3; // Total attempts, including the first one.

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(3))
                    .header("Accept", "application/json")
                    .GET()
                    .build();
            try {
                HttpResponse<String> response = client.send(
                        request, HttpResponse.BodyHandlers.ofString());
                int status = response.statusCode();

                if (status == 429 || status == 502
                        || status == 503 || status == 504) {
                    if (attempt == maxAttempts) {
                        return response;
                    }
                    sleepBackoff(attempt);
                    continue;
                }
                return response;
            } catch (java.net.http.HttpConnectTimeoutException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
                sleepBackoff(attempt);
            } catch (java.net.http.HttpTimeoutException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
                sleepBackoff(attempt);
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static void sleepBackoff(int attempt)
            throws InterruptedException {
        long capMillis = Math.min(1000L, 100L << (attempt - 1));
        long delay = java.util.concurrent.ThreadLocalRandom.current()
                .nextLong(capMillis + 1);
        Thread.sleep(delay);
    }
}
```

This snippet illustrates **GET** and distinguishes response statuses from timeout exceptions. It is not yet production-ready: it does not parse `Retry-After`, does not propagate a workflow deadline, lacks a retry budget, does not analyze all IOExceptions, and `sleep` blocks the thread. Do not use this loop directly on a Reactor event-loop.

### 12.2. Do not automatically retry all IOExceptions

If you add:

```java
catch (IOException ex) {
    // Do not blindly retry every IOException.
}
```

...you could repeat TLS/certificate failures, file/body publisher errors, or resets after a POST has already been sent. Only add a branch once you know the **error type and processing state**.

## 13. Example with Spring RestClient: classifying error responses

`RestClient.retrieve()` maps many 4xx/5xx responses to exceptions by default. The caller can read status/headers/body from `RestClientResponseException`, but should limit error body processing.

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class CatalogGateway {
    private final RestClient client;

    public CatalogGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto find(String sku) {
        try {
            return client.get()
                    .uri("/v1/products/{sku}", sku)
                    .retrieve()
                    .body(ProductDto.class);
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 404) {
                throw new ProductNotFoundException(sku);
            }
            if (status == 429 || status == 503) {
                throw new RetryableUpstreamException(
                        status, ex.getResponseHeaders(), ex);
            }
            throw new UpstreamHttpException(status, ex);
        } catch (ResourceAccessException ex) {
            // Analyze cause/phase; do not default to retrying all cases.
            throw new UpstreamTransportException(ex);
        }
    }
}
```

`ProductNotFoundException`, `RetryableUpstreamException`, `UpstreamHttpException`, and `UpstreamTransportException` are application-defined exceptions. The GET example can be retried if the status is transient and deadline remains. For POST, the adapter needs **request semantics/idempotency** before allowing retries.

### 13.1. Reading Retry-After from response headers

```java
catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String retryAfter = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("Retry-After");
    if (status == 429 || status == 503) {
        // Parse, cap, and compare against remaining deadline.
        // Do not Thread.sleep on a WebFlux event-loop.
        throw new RetryableUpstreamException(
                status, retryAfter, ex);
    }
    throw ex;
}
```

This snippet is part of adapter handling, not a standalone complete method. Do not wait directly with `Thread.sleep` in a reactive flow; use an appropriate scheduler/async delay. Close/consume the response body per contract before the connection is reused.

## 14. Example with WebClient: retrying only specific errors

With WebClient, `retrieve()` usually turns 4xx/5xx responses into `WebClientResponseException` error signals. `retryWhen` **resubscribes** to the publisher; if the source is a cold HTTP request, resubscription may issue a new network request.

### 14.1. Retry GET only on 429/503

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ProductDto> findWithRetry(WebClient client, String sku) {
    return client.get()
            .uri("/v1/products/{sku}", sku)
            .retrieve()
            .bodyToMono(ProductDto.class)
            .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                    .filter(error -> {
                        if (error instanceof WebClientResponseException ex) {
                            int status = ex.getStatusCode().value();
                            return status == 429 || status == 503;
                        }
                        return false;
                    }));
}
```

`retry(2)` here means at most **two retries after the first attempt**, i.e., up to three HTTP attempts in the simple case. The example does not yet honor `Retry-After`, add jitter/deadline/retry budget, or control gateway/mesh retries. Add those conditions before going to production.

### 14.2. Do not apply GET retry to POST

Anti-pattern:

```java
Mono<OrderReceipt> unsafeCreate(OrderRequest request) {
    return webClient.post()
            .uri("/v1/orders")
            .bodyValue(request)
            .retrieve()
            .bodyToMono(OrderReceipt.class)
            .retryWhen(Retry.backoff(3, Duration.ofMillis(100)));
}
```

If the server already created the order and the response was reset, `retryWhen` may create an additional order. Only use retry for POST when the **provider supports idempotency** and the same key is kept stable across all subscriptions/attempts:

```java
Mono<OrderReceipt> createSafely(
        WebClient client,
        OrderRequest request,
        String operationKey) {
    return Mono.defer(() -> client.post()
            .uri("/v1/orders")
            .header("Idempotency-Key", operationKey)
            .bodyValue(request)
            .retrieve()
            .bodyToMono(OrderReceipt.class));
}
```

The snippet above only illustrates preserving the key when each subscription builds a request; **it does not yet have a retry policy** and does not prove the server deduplicates. If the caller generates a new `operationKey` for each retry, the benefit is lost. If multiple users share a publisher, scope/key must be protected per logical operation.

### 14.3. Mapping 404 to empty is not a retry

```java
Mono<ProductDto> optionalLookup = client.get()
        .uri("/v1/products/{sku}", sku)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
```

This is **business mapping** if 404 means "does not exist." Do not call it a retry. Do not turn 401/403/429/503 into empty because that hides errors.

## 15. Authentication retry is a separate policy

401 and 407 can trigger a one-time re-authentication, but must be distinguished:

| Status | Returning component | Challenge header | Related credential |
| --- | --- | --- | --- |
| 401 Unauthorized | Origin/API | `WWW-Authenticate` | `Authorization` |
| 407 Proxy Authentication Required | Forward proxy | `Proxy-Authenticate` | `Proxy-Authorization` |

### 15.1. Token refresh rules

When an API returns 401 due to an expired access token:

1. Check `WWW-Authenticate`/error code and the identity provider contract.
2. Refresh the token for the right principal, tenant, audience, and scope.
3. Keep the same logical request/body/idempotency key.
4. Resend at most once per the defined policy.
5. If it still returns 401, stop and report an authentication error.
6. Do not refresh on every 403; insufficient permissions cannot be fixed by repeating the same token.

### 15.2. Preventing a refresh storm

If 500 concurrent requests share an expired token, all refreshing simultaneously can generate 500 calls to the identity provider. Use **single-flight refresh** per token/principal, a cache with a sensible TTL, and a bounded wait time. Do not use a single global token across multiple tenants.

### 15.3. 407 is not 401

Do not swap the origin's Bearer token to fix a proxy 407 error. Configure proxy credentials at the transport layer and inspect the CONNECT route. Do not write `Proxy-Authorization` into logs.

## 16. Multi-layer retries create a retry storm

Suppose an operation passes through:

- Application: 3 attempts.
- API gateway: 2 attempts per app send.
- Service mesh: 2 attempts per gateway send.

Maximum network attempts in this multiplicative layering example:

\[
3 \times 2 \times 2 = 12
\]

One logical operation can turn into 12 requests, overloading an already overloaded upstream even further.

### 16.1. Choose a primary retry owner

Not all retries must live in a single library, but there must be **ownership and an overall budget**:

| Layer | Appropriate role | Risk if uncoordinated |
| --- | --- | --- |
| HTTP transport | Controlled protocol follow-ups such as connection recovery/redirects per policy | Hidden, unobserved retries |
| Client adapter | Per-endpoint/status/idempotency policy | Multiple clients stacking retries |
| Service orchestration | Multi-step workflow retries when business state is understood | Replaying the whole workflow, duplicate side effects |
| API gateway/service mesh | Routing/health policies for suitable requests | Lacks full knowledge of business idempotency |

For order/payment creation operations, the layer that has the **operation key and understands the business outcome** must decide on retries. Do not delegate arbitrary POST retries to a network proxy that does not know the contract.

### 16.2. Circuit breaker does not replace retry classifier

A circuit breaker can stop sending calls when downstream fails heavily, reducing pressure on upstream. It does not prove a request is safe to replay, nor does it know whether a POST was committed.

Common combination:

```text
Request
  -> deadline / admission control
  -> retry classifier (method + state + body + status)
  -> bounded retries with jitter
  -> circuit breaker / bulkhead (per policy)
  -> HTTP transport
```

The exact order depends on the resilience library's semantics. Test the actual attempt count and state transitions; do not assume a circuit breaker always wraps a single attempt or the entire logical operation unless explicitly configured.

## 17. Retries with Feign and blocking clients

Spring Cloud OpenFeign provides `Retryer`, but **you should not rely on Feign core defaults** to assume a Spring Cloud application is retrying. Spring Cloud OpenFeign commonly configures `Retryer.NEVER_RETRY` by default; custom beans/properties or wrappers can change this behavior.

### 17.1. Distinguishing Retryer from external retries

```java
@Bean
Retryer inventoryRetryer() {
    return Retryer.NEVER_RETRY;
}
```

This is an explicit no-retry example in Feign. If you want to retry:

- Create a policy only for the specific client.
- Classify `RetryableException`/`FeignException` per version and error decoder.
- Verify the request body is replayable.
- Cap attempts, delay, deadline, and idempotency.
- Check that gateway/mesh does not add extra retries outside the policy.

### 17.2. Do not retry every IOException via Reactor

```java
Mono<InventoryItem> result = Mono.fromCallable(
        () -> feign.getItem("P-42"))
        .subscribeOn(Schedulers.boundedElastic())
        .retry(3);
```

This is an anti-pattern if used in production without filtering errors. `retry(3)` resubscribes to the callable and invokes Feign again; it can repeat 4xx, TLS errors, decode failures, or POST side effects if applied to another method. Use a classifier based on endpoint semantics, status, and cause chain.

## 18. Testing: verify how many requests the server actually receives

Good retry tests must measure **actual request counts**, not just verify how many times a Java method was called.

### 18.1. GET 503 then 200 with MockWebServer

Example using OkHttp MockWebServer 4.x, JUnit Jupiter, WebClient, and Reactor Test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class RetryStatusTest {
    @Test
    void retries503ThenSucceeds() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("unavailable"));
        server.enqueue(new MockResponse()
                .setResponseCode(200).setBody("{\"sku\":\"P-42\"}")
                .addHeader("Content-Type", "application/json"));
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            var result = client.get().uri("/items/P-42")
                    .retrieve().bodyToMono(String.class)
                    .retryWhen(Retry.fixedDelay(
                            1, Duration.ofMillis(20))
                            .filter(error ->
                                    error instanceof WebClientResponseException ex
                                    && ex.getStatusCode().value() == 503));

            StepVerifier.create(result)
                    .expectNext("{\"sku\":\"P-42\"}")
                    .verifyComplete();
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

The test proves a single 503 is retried once and then receives 200. It does not yet test `Retry-After`, overall deadline, proxies, TLS, or concurrent load.

### 18.2. 400 does not retry

```java
server.enqueue(new MockResponse()
        .setResponseCode(400).setBody("invalid request"));

StepVerifier.create(result)
        .expectError(WebClientResponseException.BadRequest.class)
        .verify();

assertEquals(1, server.getRequestCount());
```

This snippet is the continuation in a corresponding test, after configuring `result` with a filter that only accepts 503. It proves a 400 error does not trigger a second attempt.

### 18.3. POST outcome unknown: server committed but response lost

The test must simulate:

1. Server receives POST with `Idempotency-Key: op-42`.
2. Server records the operation in a test store.
3. Server closes the connection before the client reads the response.
4. Client receives a transport error.
5. Client queries or retries with the same key per contract.
6. Server verifies there is only **one logical operation**.

Server-side pseudocode:

```java
// Pseudocode: store and server handler are test components.
String key = request.getHeader("Idempotency-Key");
Operation operation = store.getOrCreateAtomically(
        key, request.body());
connection.closeBeforeResponse();
```

Then:

```java
assertEquals(1, store.countOperationsFor("op-42"));
```

This tests the **server deduplication contract**. Counting client attempts alone is insufficient: the client may send twice while the server still ensures one logical operation via the key. Conversely, the client may send only once while the server commits before the response is lost.

### 18.4. Testing Retry-After and deadline

Scenario:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

If the remaining deadline is only 2 seconds, expect:

- Do not sleep 5 seconds and then resend.
- Do not ignore `Retry-After` and retry after 100 ms.
- Return an appropriate rate-limit result/error, with retry-time information if the contract allows.
- Do not block a thread just to wait for a duration exceeding the SLA.

Use a controllable clock/timer in tests to avoid sleeping for real seconds and reduce CI flakiness.

### 18.5. Comprehensive test matrix

| Case | Fixture | Request count / expected behavior |
| --- | --- | --- |
| DNS fails before request | Faulty resolver/test route | No request reaches origin; retry only if transient |
| Connect refused | Unlistened loopback port | No request reaches server; do not loop endlessly on misconfig |
| GET 503 → 200 | Two consecutive responses | Two attempts if policy permits |
| GET 400 | 400 response | One attempt |
| GET 401 → refresh → 200 | Old token then new token | At most one follow-up per auth policy |
| GET 403 | 403 response | One attempt, no blind refresh/retry |
| GET 429 + Retry-After | Seconds/date header | Delay honors server and deadline |
| POST reset after commit, same key | Store dedupes by key | One logical operation, at most allowed attempts |
| POST reset without idempotency | Origin may commit | Client does not auto-retry |
| PUT timeout | Contract-idempotent endpoint | Retry same representation/precondition if still valid |
| DELETE first 204, next 404 | Resource already deleted | Map per contract, do not report false business error |
| PATCH increment | Two identical patches | Prove no retry if patch is not idempotent |
| Non-replayable body | One-shot InputStream | Do not retry automatically |
| Deadline expires before backoff | Long Retry-After | Stop, do not issue next request |
| Multi-layer retries | App + gateway + mesh | Count total network attempts |
| Response body truncated | Server resets mid-body | Do not return successful DTO; release resources |
| Circuit open/bulkhead reject | Local overload | Do not confuse with HTTP response from origin |

## 19. Anti-patterns to eliminate

### 19.1. Retrying every exception

```java
try {
    return client.call();
} catch (Exception ex) {
    return client.call(); // Wrong: unclassified.
}
```

Validation, TLS, 401, 403, schema errors, and Java bugs are not fixed by an identical repeat call. You need a classifier based on status/cause/processing state.

### 19.2. Retrying POST with a new key

```java
// Wrong if a new key is generated on every attempt:
retry(() -> api.create(order, UUID.randomUUID().toString()));
```

Each send is treated as a new logical operation. Generate the key **once** before retry orchestration and keep the same payload/key.

### 19.3. Retrying when the body is not replayable

Reading an exhausted InputStream and resending it does not recreate the original payload. If retries are needed, there must be a stable reopenable source or bounded buffer. Otherwise, stop and ask the client/producer to resend over a safe protocol.

### 19.4. Retrying 401 and 403 identically

401 may relate to missing/expired credentials; 403 is insufficient permissions. Refreshing a token for 403 usually just creates identity provider load without fixing scope. Distinguish 401, 403, and 407.

### 19.5. Ignoring Retry-After

Retrying immediately after 429 can worsen rate limiting. Read the header, cap per policy and remaining deadline. If there is not enough time, return a rate-limited result.

### 19.6. No overall deadline

Three attempts of 10 seconds each plus 2-second backoffs can stretch an operation beyond 30 seconds. Bounding attempts without a deadline can still break SLAs.

### 19.7. Two retry layers both owning the policy

Feign retrying 3 times, Reactor retrying 3 times, and gateway retrying 2 times can amplify request counts. Choose an owner, cap total attempts, and observe logical operations.

### 19.8. Retrying after cancellation

The caller already closed the connection, yet an async retry scheduler continues issuing requests. Propagate cancellation to retry orchestration, check the deadline, and stop unstarted attempts. Do not assume local cancellation rolls back remote side effects already sent.

## 20. Scenario exercises and guided solutions

### Exercise A — Timeout after POST

An invoice creation API times out. Logs show the request body was written, but there is no response status.

**Question:** Can it be retried?

**Answer:** Not enough information. This is **outcome unknown**. If the provider has an idempotency key/deduplication contract, you can query or retry with the same key and payload within the retention window. If not, do not retry blindly; reconcile by business reference.

### Exercise B — 503 from gateway

GET stock receives 503 with `Retry-After: 2`, 6 seconds remaining on the deadline, replayable body.

**Answer:** You can consider retrying after at least the server-requested interval, plus jitter per policy, keeping enough time for the attempt. Cap the number of attempts and check the retry budget. If 503 repeats or deadline is insufficient, stop.

### Exercise C — 401 after token expiration

GET profile returns 401; client refreshes the token successfully, and the second request still returns 401.

**Answer:** Follow up only once per auth policy. A second 401 is a credential/audience/configuration error to handle, not an infinite refresh loop. Inspect `WWW-Authenticate` and do not log tokens.

### Exercise D — 403 Forbidden

API returns 403 because the role lacks permission. Client retries 5 times.

**Answer:** Wrong policy. 403 is usually a permanent authorization error for the current principal; fix permissions or return an error. Do not refresh/retry as-is.

### Exercise E — PUT with If-Match

PUT resource with an old ETag returns 412. Client wants to retry with the same body.

**Answer:** Do not retry blindly. Re-read the resource/ETag, resolve the conflict, and decide whether to update again per business logic. PUT's idempotent semantics do not eliminate precondition requirements.

### Exercise F — PATCH incrementing quantity

PATCH `{"op":"increment","path":"/quantity","value":1}` times out. Client does not know whether the server applied it.

**Answer:** Outcome unknown and the patch is not idempotent. Do not replay without an idempotency contract. Query the quantity or use a command API with an operation ID/deduplication.

### Exercise G — 429 with 1 second left on deadline

Server requests `Retry-After: 5`.

**Answer:** Do not retry within the current operation. Return an appropriate rate-limit error/response so the caller can retry later or schedule work outside the deadline.

### Exercise H — Wrong DNS hostname

DNS lookup fails repeatedly because config uses `inventroy.example.test` (typo).

**Answer:** Do not retry with long exponential backoff. This is a deterministic configuration error. Fail fast, alert, and fix the base URL.

### Exercise I — POST body is a one-shot InputStream

Upload times out mid-way; application retries with the same InputStream object.

**Answer:** Body is not replayable. Reopen a stable source (file/object storage) and verify content; if impossible, stop retrying. Use an upload session/resumable protocol if needed.

### Exercise J — 12 network attempts from one click

App retries 3, gateway retries 2, mesh retries 2.

**Answer:** Retry amplification. Establish ownership, cap attempts across the entire logical operation, and check retry budgets. Do not let every layer multiply attempt counts independently.

## 21. Pre-production retry enablement checklist

### Semantics and processing state

- [ ] Know what side effects the endpoint has; do not infer from the method name.
- [ ] Distinguish safe, idempotent, and non-idempotent according to the real contract.
- [ ] Classify request state: definitely not sent, response received, outcome unknown.
- [ ] Do not treat a transport exception as proof the server has not processed the request.
- [ ] For POST/PATCH, have idempotency/deduplication or reconciliation before retrying unknown outcomes.
- [ ] Keep the same operation key and payload across attempts of a logical operation.

### Errors and responses

- [ ] Have a per-endpoint retryable status allowlist; do not use blanket retries.
- [ ] Distinguish 401, 403, and 407.
- [ ] Distinguish 408/504 HTTP responses from client-side timeout exceptions.
- [ ] Do not blindly retry 400/405/413/415/422, TLS certificate/configuration, or schema failures.
- [ ] Handle 409/412 according to conflict/precondition rules.
- [ ] Read `Retry-After` from 429/503 and check against the deadline.
- [ ] Do not treat 202 Accepted as business completion; polling uses a separate GET.

### Body, time, and load

- [ ] Replayable body; stream/file/multipart can be safely reopened.
- [ ] Have max attempts and clear convention for total attempts vs. number of retries.
- [ ] Have exponential backoff, jitter, and a cap.
- [ ] Have an overall deadline/retry budget across attempts, queuing, and backoff.
- [ ] Do not retry when the next delay/attempt exceeds the remaining budget.
- [ ] Have concurrency/rate limits, bulkhead/circuit breaker per upstream.
- [ ] Count attempts across application, gateway, mesh, and transport.

### Testing and operations

- [ ] Test 503→200, 400 no retry, 401 bounded refresh, 403 no retry.
- [ ] Test 429 + Retry-After seconds/date and insufficient deadline.
- [ ] Test reset after POST commit, duplicate idempotency key, and key/payload mismatch.
- [ ] Test non-replayable body and truncated response body.
- [ ] Test cancel during backoff and no attempt issued after deadline/cancel.
- [ ] Metrics distinguish logical operations, attempts, statuses, and transport failures.
- [ ] Logs do not contain tokens, cookies, PII, or sensitive payloads.
- [ ] Have reconciliation for unknown outcomes and alerts for duplicate side effects.

**Conclusion:** Safe retry classification must combine **failure type, request processing state, business semantics, body replayability, and time budget**. GET/HEAD are generally easier to retry; PUT/DELETE have idempotent semantics yet still require checking preconditions; POST/PATCH require a deduplication contract when outcome is unknown. A production policy needs a status allowlist, `Retry-After`, jittered backoff, a deadline, a retry budget, and tests measuring actual request counts. **When you do not know whether the server has processed the request, treat the outcome as unknown — never assume the operation did not happen.**
