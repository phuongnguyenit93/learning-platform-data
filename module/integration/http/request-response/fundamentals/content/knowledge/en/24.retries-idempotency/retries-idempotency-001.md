# Which Failures Retries Recover From in HTTP Communication

## Lesson Objectives

After completing this lesson, you can:

- Explain what a **retry** is, when it helps recover from a *transient failure*, and why retries cannot fix every HTTP status code.
- Distinguish errors **before sending a request**, errors **during transmission**, errors **waiting for a response**, gateway errors, and application errors; determine when a request's outcome is **uncertain**.
- Identify cases generally worth considering for retry: transient network errors, `408`, `429`, `502`, `503`, and `504`; recognize cases **not to retry automatically**.
- Distinguish a **safe method**, an **idempotent method**, and operations that **can duplicate side effects**; understand the role of `Idempotency-Key` as a dedicated API contract.
- Design retries with **attempt limits**, **timeouts**, **deadlines**, **exponential backoff**, **jitter**, and support for `Retry-After` where appropriate.
- Read request–response flows, analyze errors caused by proxies, caches, redirects, and transmission paths; verify with `curl` and a Java `HttpClient` example.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module progresses from URIs, methods, status codes, headers, bodies, and protocol versions to caching, redirects, content negotiation, and transport errors. **Retry** sits at the intersection of *connection reliability* and *request semantics*: resending an HTTP request is only safe when you understand whether that request might already have been processed.

> **Core takeaway:** Retrying is appropriate when an error **is likely to resolve on its own** and **resending the request does not cause incorrect business outcomes**. A timeout or dropped connection does not prove the server did not execute the operation.

---

## 1. What Is a Retry? Which Failures Does It Recover From?

A **retry** means repeating an HTTP operation after a previous attempt failed to achieve the desired result, for example:

1. The client builds the request.
2. The client sends the request to the server or gateway.
3. The client encounters a connection error, a timeout, or an HTTP response indicating a temporary condition.
4. The client **decides whether to resend**.
5. If yes, the client waits an appropriate interval and sends a new request according to the defined policy.

Example:

```text
Attempt 1: GET /lessons/42 -> gateway returns 503 Service Unavailable
Wait a short interval according to the retry policy
Attempt 2: GET /lessons/42 -> 200 OK
```

Retries help if the backend is temporarily overloaded or an instance has just restarted. However, if the URI is wrong or the token is invalid, resending the exact same request usually improves nothing.

### Classifying Failures Before Deciding

| Error category | Examples | Can retrying help? | Safety question |
| --- | --- | --- | --- |
| **Transient network error** | Brief connection drop, TCP reset, unexpected connection close | Possibly | Did the request reach the server? |
| **Timeout** | Connect timeout, read timeout, request timeout | Possibly | Might the server have processed it successfully? |
| **Temporary infrastructure issue** | Gateway lost upstream, backend maintenance, overload | Often yes | Is there a `Retry-After` or rate limit? |
| **Rate limiting** | `429 Too Many Requests` | Usually only after waiting | Will retrying immediately worsen overload? |
| **Persistent client error** | Malformed JSON, wrong media type, missing permission, wrong URI | Usually no | Does the request or credential need fixing? |
| **Business conflict** | Insufficient balance, wrong update precondition | Do not retry blindly | Did the resource condition or version change? |
| **Unknown server error** | `500 Internal Server Error` | Only when there is reason to believe it is transient | Have side effects already occurred? |

This table only guides **evaluation**; it is not an automatic retry rule for every application. **Business safety** matters just as much as the likelihood that a temporary error will clear.

## 2. Errors Before Sending Differ from Errors After the Server May Have Processed

Consider three failure points along the path:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as Gateway
    participant S as Server
    Note over C,G: Case A: connection not yet established
    C-xG: Connect timeout
    Note over C: Request was not sent over this connection
    Note over C,S: Case B: while transmitting request
    C->>G: POST /orders (partially sent)
    G-xC: Connection dropped
    Note over C: Unknown whether gateway/upstream received it all
    Note over C,S: Case C: server processed it but response was lost
    C->>G: POST /orders
    G->>S: Forward request
    S->>S: Order created successfully
    S-->>G: 201 Created
    G-xC: Response lost / read timeout
    Note over C: Client does not know order was created
```

### A. Error Before the Request Is Sent

For example, a connection to the destination cannot be established:

```text
connect timeout
connection refused (may be temporary)
DNS lookup timeout (may be temporary)
```

If you are certain **no request bytes were sent to the server**, retrying carries a lower risk of duplicating the operation. Still, you should not assume every DNS or connection failure is temporary: a nonexistent domain, wrong address, misconfigured proxy, or invalid TLS certificate typically **cannot be fixed by retrying alone**.

### B. Error While Sending the Request

A connection can be reset after the client has sent **part** or **all** of the request. The client usually cannot confirm how much the server received and processed. When a reverse proxy, load balancer, or buffering mechanism is present, the number of bytes sent by the client does not guarantee how many bytes the final application received.

With `GET`, resending is usually straightforward. With a transaction-creating `POST`, resending can create **two transactions** if the first one was already processed.

### C. Error While Waiting for the Response

The server may have **already committed the transaction** while the response was lost in transit. This is the highest-risk scenario when retrying operations with side effects:

```text
Client: sends POST /orders
Server: creates order #101, commits successfully
Network: 201 response is lost
Client: observes "Read timed out"
Client retries unprotected -> server creates order #102
```

**A timeout is an observation on the client side, not proof that the server failed.** Because of this uncertainty, retries must be paired with idempotency and an API contract.

## 3. Which Status Codes Commonly Relate to Retries?

There is no mandatory single list of "HTTP status codes to retry" for every client. You must evaluate **status semantics, temporary context, method, failure timing, and service policy**.

| Status | Brief meaning | Retry evaluation |
| --- | --- | --- |
| `408 Request Timeout` | Server did not receive the complete request within the time it was prepared to wait | May retry on a new connection if safe; must consider whether the request has side effects |
| `429 Too Many Requests` | Client exceeded rate limit | Usually **wait** per `Retry-After` if present; do not retry aggressively |
| `500 Internal Server Error` | Server encountered an unexpected error | **Conditional**: not guaranteed transient; limit retries and check side effects |
| `502 Bad Gateway` | Gateway received an invalid response from upstream | Often worth considering for transient infrastructure errors; upstream outcome may be uncertain |
| `503 Service Unavailable` | Server temporarily unable to handle requests, often due to overload/maintenance | Often worth considering after waiting; respect `Retry-After` if present |
| `504 Gateway Timeout` | Gateway did not receive a timely response from upstream | May retry, but upstream **may have already executed** the request |
| `421 Misdirected Request` | Request was sent to a server unable to produce a response for that authority/target | May resend over **another appropriate connection**; not a blind retry on the same connection |
| `425 Too Early` | Server is unwilling to process a request that might be replayed, often related to TLS early data | Retry only via the appropriate mechanism, e.g. resending **without early data**; do not treat as general overload |

Some status codes **should generally not be retried with the exact same request**:

| Status | Why blind retry is usually unhelpful | When is there a controlled exception? |
| --- | --- | --- |
| `400 Bad Request` | Malformed or invalid request | Fix the request first |
| `401 Unauthorized` | Missing or failed authentication | Refresh credential/token **once**, then conditionally resend |
| `403 Forbidden` | Insufficient permissions | Permissions or policy must change |
| `404 Not Found` | Resource not found | Poll only under an **eventual consistency contract**; do not treat `404` as transient by default |
| `405 Method Not Allowed` | Method not supported | Use the method specified in the documentation |
| `409 Conflict` | Resource state conflict | Re-read state, reconcile conflict, then send a new request if needed |
| `412 Precondition Failed` | Precondition such as `If-Match` was not met | Fetch a fresh validator and resolve conflict; do not repeat unchanged |
| `413 Content Too Large` | Body exceeds limit | Reduce size or upload in parts per contract |
| `415 Unsupported Media Type` | Request media type/content coding is unsupported | Convert body and metadata properly |
| `422 Unprocessable Content` | Server understands syntax but cannot process content | Fix data according to business rules |

**A 3xx redirect does not mean retrying a failed request.** Following `Location` has its own HTTP rules, especially when changing URI or method; do not lump redirects unconditionally into an uncontrolled retry loop.

### `500` Is Not an Automatic License to Retry

An endpoint may return `500` after writing data but failing while building the response or calling a secondary system. With an unprotected `POST`, retrying on `500` can duplicate side effects. Rely on the contract, deduplication capability, and system observability before enabling retries for write operations.

## 4. Retries and Idempotency

**Idempotency** in HTTP semantics means that multiple **identical** requests executed in sequence have the **same intended effect on the server** as executing a single request. That **does not mean** every retry returns the same status, the same body, or produces no extra logs/metrics.

| HTTP method | Safe? | Idempotent by method semantics? | Retry handling guidance |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Usually suitable for retry if needed; mind cost and limits |
| `HEAD` | Yes | Yes | Similar to GET |
| `OPTIONS` | Yes | Yes | Can retry within limits |
| `TRACE` | Yes by HTTP semantics | Yes | Rarely used and often disabled for security reasons |
| `PUT` | No | Yes | Can retry **same content/target** once contract and conditions are verified |
| `DELETE` | No | Yes | Can retry **same request**; subsequent status may differ |
| `POST` | No | Not guaranteed | Retry only when the application provides protection or verified safety |
| `PATCH` | No | Not guaranteed | Retry only when the specific operation semantics/API idempotency allow |

**Safe** means the client does not request **state-changing effects** according to method semantics, even though the server may still record logs, collect metrics, and perform side effects not requested by the caller. **Idempotent** refers to the intended effect when repeating identical requests.

### `PUT`: Idempotent Does Not Mean Identical Responses

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"nickname":"An"}
```

Suppose the first call creates the resource and the server returns `201 Created`. A second call setting the same state might return `200 OK` or `204 No Content`. The **final intended effect** is still `nickname = "An"`, so idempotency is not broken simply because the response differs.

However, if the client changes the payload each time—such as generating a new timestamp—it is **no longer an identical request** in terms of effect. Systems may also trigger out-of-contract side effects like sending an email on every update; test the specific API semantics before retrying casually.

### `DELETE`: The Second Attempt May Return `404`

```text
Attempt 1: DELETE /documents/42 -> 204 No Content
Attempt 2: DELETE /documents/42 -> 404 Not Found
```

Even though the status codes differ, the resource still **does not exist** after both attempts. If the client's goal is to ensure the resource is gone, `404` after a successful delete may be treated by the contract as reaching the target state; however, do not alter status semantics automatically without reading the API documentation.

### `POST`: Example Unsafe for Blind Retry

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":15,"quantity":1}
```

If each `POST` request creates a new order, sending it twice can create **two orders**. Even when two requests share the same body, **HTTP does not guarantee `POST` to be idempotent by default**.

For financial actions, order creation, sending emails, funds transfers, or ticket issuance, avoid automatic retries unless a mechanism prevents duplicate side effects.

## 5. When Can You Retry `POST`? The `Idempotency-Key` Contract

Some APIs provide an **idempotency key** so a client can resend the same logical operation when the previous outcome is unclear. This mechanism must be **supported and documented by the server**; you cannot simply add a header and assume it is safe.

Example of a hypothetical API allowing the `Idempotency-Key` header:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-attempt-7f89a2

{"productId":15,"quantity":1}
```

On the first call, the server creates order `#101` and stores the association among:

- **Key scope** (e.g. tenant, account, endpoint).
- **Idempotency key**.
- **Operation/payload identifier** to verify the client is not reusing the key for a different operation.
- **Processing result** or in-progress state per API rules.

If the client times out after the server has processed the request, it resends **the same key with the same data**. Under a contract supporting deduplication, the server will not create another order; it may return the previous result or respond with an in-progress status.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Orders API
    participant D as Database
    C->>S: POST /orders + Idempotency-Key: K
    S->>D: Check K; create order 101 and record K
    D-->>S: Commit succeeded
    S--xC: 201 response lost
    Note over C: Previous outcome unknown
    C->>S: Retry POST, same key K and same payload
    S->>D: Look up K and compare payload
    D-->>S: Order 101 already exists
    S-->>C: Return result per contract, do not create new order
```

### Rules That Must Be Explicitly Documented

| Rule | Why it matters |
| --- | --- |
| Header/field name for sending the key | `Idempotency-Key` only works if the endpoint processes it |
| Key generated per **logical operation** | Reuse the exact key for retries; generate a new key for a new operation |
| Key scope and retention window | Keys can expire; retrying after TTL risks becoming a new operation |
| Same key with different payload | Must be detected/handled explicitly; usually an error or conflict per contract |
| Two concurrent requests with same key | Requires contention control and atomic recording |
| State while first request is still processing | API may return pending status, conflict, or final result |
| Presence of secondary systems | API-level deduplication does not automatically ensure external emails/payments happen only once |

**An idempotency key does not mean system-wide "exactly once."** If creating an order in the database and calling a third party are not inside the same transaction, you need outbox patterns, deduplication, or appropriate reconciliation. Likewise, do not treat any idempotent HTTP method as a guarantee of distributed transaction processing.

### Alternatives When the Server Does Not Support Idempotency Keys

For a write operation whose previous attempt timed out:

1. Do not automatically resend a `POST` that could create a new resource.
2. Use a **business reference ID** or status check endpoint if the API provides one.
3. Query whether the operation has already completed.
4. Send a new request only with sufficient evidence or when the contract permits.
5. If verification is impossible, report an **uncertain** status and reconcile instead of pretending it failed.

This approach is especially critical for payments, bookings, and operations that are hard to reverse.

## 6. `Retry-After`: Waiting at the Right Time Instead of Retrying Immediately

When overloaded or rate-limited, a server can instruct the client to wait before sending the next request.

### `503 Service Unavailable` with `Retry-After`

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain; charset=utf-8
Retry-After: 5

Server is under temporary maintenance.
```

`Retry-After: 5` indicates a **5-second delay**. The client can wait at least the indicated duration before retrying, provided the overall deadline permits.

### `429 Too Many Requests` with `Retry-After`

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

Retrying immediately after `429` can increase load, extend rate-limit enforcement, or cause multiple clients to fail together. For rate-limited APIs, first reduce request rate and honor the provided wait hint.

### Two Syntax Formats

`Retry-After` supports:

1. **`delay-seconds`:** a non-negative decimal integer, e.g., `Retry-After: 3`.
2. **`HTTP-date`:** a future timestamp in HTTP-date format, e.g.:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

With an HTTP-date, the client must compute the remaining wait time and account for clock skew. If the field is invalid or exceeds the deadline, the client needs a clear fallback policy; **never sleep indefinitely**.

`Retry-After` is also used in some **3xx** responses to indicate the minimum wait before following the redirect; that is a **redirect** case, not a simple retry of the same URI. Not every `429`/`503` includes `Retry-After`.

## 7. Backoff, Jitter, Attempt Limits, and Deadlines

**Immediate, continuous retries** usually worsen overload failures. A practical strategy typically combines **capped exponential backoff** and **jitter**.

### Exponential Backoff

Suppose the base delay is `200 ms`:

```text
After failure 1: up to 200 ms
After failure 2: up to 400 ms
After failure 3: up to 800 ms
...
Backoff cap: e.g., 3,000 ms
```

These are **illustrative values**, not standard HTTP parameters. If many clients all wait exactly 200 ms, 400 ms, and 800 ms, they can still retry simultaneously and create a "thundering herd."

### Jitter: Randomizing Retry Timing

With **full jitter**, you can choose:

```text
backoffCap = min(maxDelay, baseDelay * 2^retryIndex)
delay = random(0, backoffCap)
```

Where `retryIndex = 0` corresponds to the first retry after the initial attempt; `random(0, backoffCap)` picks a delay within that range. Exact behavior and time units are determined by the system.

| Send attempt | State | Delay cap before next attempt | Actual delay with full jitter |
| --- | --- | --- | --- |
| 1 | Initial send | 200 ms | Random between 0 and 200 ms if retried |
| 2 | Retry 1 | 400 ms | Random between 0 and 400 ms if retried |
| 3 | Retry 2 | — | Stop if policy limits to **3 total attempts** |

Distinguish **max attempts** (including the initial send) from **max retries** (additional sends only). With `maxAttempts = 3`, there are at most **two retries**.

### Deadlines and Timeouts Are Two Different Limits

- **Connect timeout**: maximum wait to establish a connection.
- **Request/response timeout**: maximum wait for a single HTTP call per the client API.
- **Overall deadline**: maximum time for the **entire operation**, including attempts and waits.
- **Retry budget**: cap on total retry count or ratio to prevent overloading services during widespread failures.

Example:

```text
Overall deadline: 8 seconds
Per-attempt timeout: 2 seconds
Maximum total sends: 3
Backoff: capped + jitter
If remaining time is insufficient for next attempt: stop
```

Do not simply add up three 2-second timeouts and ignore backoff time. And do not start a new retry if it will clearly exceed the deadline or if the user has already cancelled the request.

### Retry Policy Pseudocode

```text
deadline = now + totalTimeBudget
for attempt = 1 .. maxAttempts:
    if cancelled or deadlineExceeded:
        stop

    result = sendOnce(
        sameLogicalRequest,
        perAttemptTimeout <= remainingTime
    )

    if success:
        return result

    if not isTransient(result):
        return failureWithoutRetry

    if not isSafeToRepeat(sameLogicalRequest, result):
        return uncertainOutcomeOrFailure

    if attempt == maxAttempts:
        return lastFailure

    delay = recommendedRetryAfter(result)
            or exponentialBackoffWithJitter(attempt)

    if delay + minimumTimeForNextAttempt > remainingTime:
        stop

    wait(delay)
return lastFailure
```

This is a **policy model**, not a standard HTTP algorithm. For `Retry-After`, the application must define how it coordinates with deadlines and backoff; do not ignore the server's hint just to retry faster.

## 8. Reading a Request–Response Example Through a Gateway

Suppose the client sends:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The gateway returns:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json

{"title":"Bad Gateway","status":502}
```

A **possible** reason is that the gateway did not receive a valid response from upstream. This is a reasonable candidate to retry for `GET`, since `GET` is safe/idempotent by semantics. Still, things to check include:

- Is the gateway pointing to a permanently misconfigured upstream?
- Is the failure happening on one instance or all instances?
- Is concurrency too high?
- Can a cache serve a valid stored response?
- Has the client's deadline already expired?

A bounded backoff retry might hit a healthy upstream and receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{"id":42,"title":"HTTP"}
```

However, if a route is misconfigured long-term, retrying only amplifies failed traffic. **Maximum retry counts are not a substitute for monitoring and fixing server issues.**

### `504 Gateway Timeout` Is Especially Dangerous for Writes

`504` only indicates the gateway did not receive a timely response from upstream; **it does not assert that upstream did not complete the operation**. For `POST /payments` or `POST /orders`, handle `504` with the same caution as a read timeout: verify idempotency or operation state before repeating.

## 9. Retries Differ from Redirects, Polling, and Cache Validation

Several mechanisms issue multiple HTTP requests, but they serve different purposes.

| Mechanism | Purpose | Typical indicators |
| --- | --- | --- |
| **Retry** | Repeat an operation after a transient error or failure | Timeout, `503`, `429` |
| **Redirect** | Follow HTTP rules to another URI | `301`, `302`, `303`, `307`, `308` with `Location` |
| **Polling** | Check the status of an asynchronous job | `202 Accepted`, `/jobs/{id}` endpoint |
| **Cache revalidation** | Verify whether a stored response is still valid | `If-None-Match`, `ETag`, `304 Not Modified` |
| **Token refresh** | Obtain fresh credentials and resend under control | `401` and API authentication rules |

### `202 Accepted` Does Not Mean Resend the Creation Request

Example:

```http
POST /exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"format":"csv"}
```

The server replies:

```http
HTTP/1.1 202 Accepted
Location: /jobs/99

```

If the contract states the job was accepted for asynchronous processing, **do not retry POST just because the file is not ready yet**. The client should poll `GET /jobs/99` per the polling policy. Retrying `POST` could create another job.

### `304 Not Modified` Is Not an Error to Retry

When a cache/client sends a conditional request and receives `304`, it means the cache condition matched; handle it per validation rules rather than treating `304` as a failure to retry endlessly.

### `401` May Require Token Refresh, Not Infinite Raw Retries

If a token expires, a client may refresh the token once and resend **once** per policy. That is **restoring authentication state**, not treating `401` itself as a transient error. Endless refresh/retry loops must be prevented.

## 10. Designing Tailored Policies per Endpoint Group

Do not apply a single default retry configuration across **every method and every URI** in an application.

| Illustrative endpoint | Effect | Viable retry policy |
| --- | --- | --- |
| `GET /lessons/42` | Read data | Bounded retry on network timeout/`502`/`503`/`504` if no suitable cache exists |
| `HEAD /lessons/42` | Fetch metadata | Similar to GET |
| `PUT /profiles/42` | Set resource state | Can retry **identical** request when PUT contract is truly idempotent; check `If-Match` if used |
| `DELETE /documents/42` | Delete resource | Can retry per idempotent semantics; define how `404` after prior deletion is interpreted |
| `POST /orders` | Create order | Retry automatically only if API provides sufficiently safe idempotency/deduplication |
| `POST /payments` | Transfer/payment | Requires strong idempotency and reconciliation; never retry blindly when outcome is unclear |
| `POST /jobs` | Start background task | Do not resend just because job output is not ready; poll via job ID |
| `PATCH /counters/42` with `+1` increment | Relative change | Do not retry blindly, as repeating increments multiple times |

**`PUT` and `DELETE` are idempotent by HTTP method semantics**, yet the application must still uphold the contract, handle race conditions, and manage cost. `PATCH` can be designed idempotently for specific patch documents, though HTTP does not guarantee it by default as with `PUT`.

## 11. Java `HttpClient` Illustration: Bounded Retry for GET

The following snippet illustrates a **GET-only policy**, up to three attempts, with per-attempt timeouts and backoff with jitter. It is not a complete HTTP retry framework; a production version needs an **overall deadline**, full parsing of both `Retry-After` formats, telemetry, and system-specific error rules.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public class RetryGetExample {
    private static final int MAX_ATTEMPTS = 3;

    private static boolean retryableStatus(int status) {
        return status == 408 || status == 429
            || status == 502 || status == 503 || status == 504;
    }

    private static long jitterDelayMillis(int attempt) {
        // attempt=1 -> cap 200 ms, attempt=2 -> 400 ms
        long cap = Math.min(2_000L, 200L << (attempt - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    public static HttpResponse<String> getWithRetry(
            HttpClient client, URI uri) throws IOException, InterruptedException {

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString()
                );

                if (!retryableStatus(response.statusCode())
                        || attempt == MAX_ATTEMPTS) {
                    return response;
                }

                // Jitter illustration only; production must honor
                // Retry-After on 429/503 and overall deadline.
                Thread.sleep(jitterDelayMillis(attempt));
            } catch (IOException transportError) {
                if (attempt == MAX_ATTEMPTS) {
                    throw transportError;
                }
                Thread.sleep(jitterDelayMillis(attempt));
            }
        }

        throw new IllegalStateException("Should not reach this branch");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpResponse<String> response = getWithRetry(
            client, URI.create("http://localhost:8080/lessons/42")
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

**Important limitations of this example:**

- Only retries `GET`, so it does not represent safety for `POST`/`PATCH`.
- `IOException` covers transport errors broadly; real systems must distinguish transient failures from configuration errors like invalid TLS certificates, nonexistent DNS, or non-replayable data.
- `Thread.sleep` can be interrupted; the code lets `InterruptedException` propagate so the caller can decide to cancel. If caught, preserve interrupt status appropriately.
- `429` and `503` may carry `Retry-After`; the sample code **does not handle it**, so do not copy it verbatim as a production retry policy.
- `MAX_ATTEMPTS = 3` means **three total sends**, not three additional retries.
- `BodyHandlers.ofString()` does not validate that the response is JSON; the application must inspect `Content-Type` and parse the schema after a successful status.

### Separating Policy from HTTP Transport Code

In real applications, build a configurable retry mechanism:

```text
retryPolicy:
  eligibleMethods: [GET, HEAD]
  eligibleStatuses: [408, 429, 502, 503, 504]
  maxAttempts: 3
  perAttemptTimeout: 2s
  totalDeadline: 8s
  backoff: exponential-with-full-jitter
  maxBackoff: 2s
  respectRetryAfter: true
```

This is an **illustrative configuration**, not standard YAML for any particular library. Write endpoints require a separate policy tied to idempotency/deduplication guarantees.

## 12. Practicing with `curl` and Observing Real Failures

The examples below target an API **you deploy yourself** at `http://localhost:8080` or a test environment. They do not claim the endpoint exists or that errors will occur exactly as scripted.

### 12.1. Bounded GET Retry

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

Parameter meanings:

- `--retry 2` allows **up to two retries** beyond the initial send, subject to the error conditions recognized by that curl version.
- `--retry-delay 1` sets an example fixed wait instead of curl's default backoff strategy.
- `--connect-timeout 2` bounds the connection establishment phase.
- `--max-time 5` bounds **a single transfer** as applied by curl; do not treat it as an overall deadline guarantee for the entire retry sequence.

Retry support by status, timeout errors, and options can vary across curl versions. Check `curl --help all` and your installed version's documentation before relying on exact behavior.

### 12.2. Checking `Retry-After`

If a hypothetical server returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3

```

observe whether the client/library uses this value to schedule the retry. When implementing your own client, parse both delay-seconds and HTTP-date; avoid retrying before the server's recommended time if the request still fits within its time budget.

### 12.3. Do Not Retry Order-Creating POST Without Protection

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"productId":15,"quantity":1}' \
  http://localhost:8080/orders
```

If the response is lost or times out, **do not immediately re-run the command** against a real system with side effects. Check the order status or the API's idempotency mechanism first.

If the test system **explicitly supports** `Idempotency-Key`, you can use:

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-7f89a2' \
  --data '{"productId":15,"quantity":1}' \
  http://localhost:8080/orders
```

When testing retries, resend **the same key and same payload**, and observe whether the server creates only **one logical operation**. Do not generate a new key for a retry of that same operation. Conversely, do not reuse an old key for a different new order.

### 12.4. When Is `--retry-connrefused` Needed?

Connection refused usually indicates no matching listener or that the service is not ready yet. Some tools like curl provide an option to treat this as a transient error for retrying. Enable it only when **there is solid reason to expect infrastructure will become ready shortly**, such as startup health checks; if host/port are misconfigured, retrying repeatedly accomplishes nothing.

Do not indiscriminately enable retry-on-all-errors for operations with side effects: such a policy can replay a `POST` that succeeded whose response was lost.

## 13. Retry Decision Matrix

The following table helps choose a retry policy for an API with both reads and writes:

| Scenario | Request | Observed outcome | Recommended decision | Reason |
| --- | --- | --- | --- | --- |
| T1 | `GET /lessons/42` | Transient `503` | Bounded retry, backoff | GET is idempotent; infrastructure may recover |
| T2 | `GET /lessons/42` | `429` with `Retry-After: 10` | Wait if deadline allows | Avoid increasing load/rate limit |
| T3 | `GET /lessons/42` | `404` due to wrong URI | Do not retry unchanged | Need to fix URI |
| T4 | `GET /lessons/42` | Invalid TLS certificate | Do not retry indefinitely | Config/security must be fixed |
| T5 | `GET /lessons/42` | Read timeout | May retry | GET is idempotent, if deadline remains |
| T6 | `POST /orders` | Connect error guaranteed before sending | Retry only when confirmed safe | Ensure not yet processed or idempotency exists |
| T7 | `POST /orders` | Read timeout after sending | Do not retry blindly | Order may have been created |
| T8 | `POST /orders` with server-supported key | Response lost | Retry with same key/payload per contract | Uses deduplication |
| T9 | `PUT /profiles/42` | `502` | May retry identical request | PUT is semantically idempotent, still check contract/conditions |
| T10 | `DELETE /documents/42` | `204` first, `404` on repeat | Handle per contract goal | "Does not exist" state is reached |
| T11 | `PATCH /counters/42` increment +1 | Timeout | Do not retry blindly | Could increment twice |
| T12 | `POST /lessons` | `415` | Fix media type/body | Retrying unchanged will not help |
| T13 | `POST /lessons` | Malformed JSON, `400` | Fix syntax | Persistent client error |
| T14 | `POST /payments` | `504` | Reconcile/idempotency before retry | Upstream may have already paid |
| T15 | `GET /lessons/42` | Persistent `502` | Stop when budget exhausted | Avoid amplifying incident |
| T16 | `POST /jobs` | `202 Accepted` | Poll job status | Avoid creating extra job |
| T17 | `GET` via cache | `304 Not Modified` | Apply cache validation rules | Not a retryable error |
| T18 | `GET` | `401` due to expired token | Controlled refresh, then resend | Changes auth condition, not raw retry |

This table represents **design recommendations** and cannot replace endpoint contracts or side-effect analysis.

## 14. Retries Can Also Make a System Worse

If an already overloaded server receives 1,000 requests/second and every client immediately retries three times upon error, incoming volume can surge severalfold. This is **retry amplification**: clients try to recover from an incident but inadvertently add pressure to the struggling system.

Mitigations include:

- **Limit attempt counts** and overall deadline.
- **Exponential backoff + jitter** instead of synchronized retries.
- **Retry budgets**: cap retry volume relative to total traffic.
- **Circuit breakers**: temporarily halt calls when a dependency fails persistently, reopening per policy.
- **Rate limiting / concurrency limiting**: prevent overwhelming the backend.
- **Honor `Retry-After`** and API rate-limit hints.
- **Avoid uncoordinated multi-layer retries**: SDK, gateway, and service all retrying can multiply upstream call volume.
- **Cancel when the user cancels** or the request loses relevance; stop background retries after the deadline.
- **Monitor and alert** when retry counts spike, latency stretches, or final success rates drop.

### Multi-Layer Retries: The Multiplicative Effect

Suppose the client allows up to **3 attempts**, and the gateway independently tries upstream up to **3 times** per request. When upstream fails consistently, one client operation can generate up to **9 upstream calls**. If an intermediate service also retries, the multiplier grows even higher.

Therefore, clarify **which layer owns retries**, which methods/statuses are eligible, how deadlines and idempotency keys propagate end-to-end, and how total load is capped.

## 15. Observability and Testing Retry Behavior

Successful retries can sometimes mask recurring underlying errors. A healthy system must distinguish **first-attempt success** from **success after retry**.

### Metrics Worth Recording

| Observation | Answers the question |
| --- | --- |
| Attempts per logical operation | Are we retrying too much? |
| Retry rate by status/transport error | Which failure types occur most often? |
| Latency including backoff | How long must users wait? |
| Success rate after retry | Are retries actually helping recovery? |
| Requests stopped by deadline/budget | Is the policy preventing runaway loops? |
| Idempotency key hits/mismatches | Are writes repeating or keys being misused? |
| `Retry-After` honored/ignored | Are clients respecting server hints? |
| Rate of `429`, `503` from dependencies | Is there overload or quota exhaustion? |

**Correlation ID / trace ID** links logs across client–gateway–server. It is **distinct** from an idempotency key: trace IDs serve observability; idempotency keys identify **a logical operation** for contract-based deduplication. A retry may have a new attempt ID while preserving the same idempotency key.

Avoid logging raw tokens, cookies, sensitive payloads, or idempotency keys containing personal data unnecessarily.

### Minimum Test Scenarios

1. **Transient failure then recovery:** simulate one `503` then `200`; verify one retry and success.
2. **Persistent failure:** return `503` continuously; verify stopping at `maxAttempts` or deadline without infinite loops.
3. **Rate limit:** return `429` and `Retry-After`; verify client waits per policy.
4. **Client error:** return `400`/`415`; verify no unchanged retry.
5. **Response loss after commit:** create order successfully but drop connection before client receives response; verify idempotent API does not create two orders.
6. **Unprotected POST:** simulate timeout; verify client does not automatically duplicate transaction.
7. **Request cancellation:** user/caller cancels; ensure subsequent retries stop.
8. **Multiple concurrent clients:** verify jitter spreads out retry bursts.
9. **Multi-tier gateway/service:** measure total upstream calls to detect retry amplification.
10. **Conditional/cached GET:** verify client handles `304` via cache validation rather than retrying as an error.

When testing uncertain outcomes, checking only the **final status** is insufficient: verify **how many times the server executed the business effect**, system data, and downstream logs.

## 16. Common Misconceptions

| Misconception | What to remember |
| --- | --- |
| "Timeout means the server hasn't processed it." | The server may have committed before the response was lost |
| "Every `5xx` must be retried." | Only some are likely transient; `500` can occur after side effects |
| "On `429`, retry as fast as possible." | Slow down and wait, typically per `Retry-After` |
| "GET and POST retry the same way." | GET is safe/idempotent; POST is not guaranteed idempotent |
| "Idempotent means status is always identical." | Intended effect is identical; responses may differ |
| "POST with the same body definitely creates only one record." | Not unless the server deduplicates per contract |
| "Adding `Idempotency-Key` makes it automatically safe." | Requires server support, payload checks, TTL, and concurrency handling |
| "Retrying any network error is harmless." | Errors after sending have uncertain outcomes |
| "`Retry-After: 5` is always an HTTP-date." | It can be delay-seconds; the header supports HTTP-date too |
| "Increasing retry counts always makes systems more resilient." | It can worsen overload and inflate latency |
| "A successful retry means no errors need monitoring." | Retries can mask frequent upstream incidents |
| "`202 Accepted` means retry POST until finished." | Usually requires polling job status, not creating extra jobs |
| "`404` is always a transient error." | Polling/retry applies only under a specific eventual consistency contract |
| "Idempotency keys guarantee exactly once across all services." | Distributed transactions, side effects, and reconciliation still matter |
| "`--retry 3` in curl means three total sends." | It specifies the number of **retries** as curl defines it; distinguish from SDK maxAttempts |

## 17. Self-Check Questions

**Q1.** A client sends `POST /orders`; the server creates the order successfully, but the response is lost. The client gets a read timeout. Can you conclude the order was not created? What is the risk of a blind retry?

**Q2.** Why is a `GET` returning `503` generally better suited for retrying than a payment `POST` receiving `504`?

**Q3.** `PUT` is considered idempotent, yet the first call returns `201` and the second returns `200`. Is that a contradiction?

**Q4.** What value formats does `Retry-After` accept? What should a client do if the wait time exceeds the deadline?

**Q5.** When a response is `429 Too Many Requests`, why can retrying immediately backfire?

**Q6.** What is the difference between `maxRetries=3` and `maxAttempts=3`?

**Q7.** `POST /jobs` returns `202 Accepted` with URI `/jobs/99`. Should the client retry POST or poll the job URI?

**Q8.** A `POST` includes a client-invented `Idempotency-Key`, but the server does not support this header. Is retrying safe yet?

**Q9.** Why is a `PATCH` like "increment counter by 1" dangerous to retry after a timeout?

**Q10.** If an HTTP client, gateway, and backend each retry up to 3 attempts, at most how many inner calls can occur when every layer exhausts its attempts?

**Q11.** Should a `415 Unsupported Media Type` response be retried unchanged? What needs fixing?

**Q12.** Name at least four conditions you would put in a safe retry policy for `GET`.

### Suggested Answers

1. No. The server may have committed; blind retry can create two orders. Idempotency or state reconciliation is required.
2. `GET` is safe/idempotent; `504` on POST does not prove upstream did not charge/pay.
3. No. Idempotency concerns intended effect, not requiring identical status codes or responses.
4. Non-negative integer seconds or HTTP-date. If insufficient time remains within the deadline, stop or defer per contract—never wait indefinitely.
5. It increases load and may violate limits; honor `Retry-After` and backoff.
6. `maxRetries=3` usually allows up to four total sends; `maxAttempts=3` includes the initial attempt plus up to two retries.
7. Poll `/jobs/99` per contract; do not create a second job.
8. Not yet. Server-side deduplication and a contract covering key/payload/retention are required.
9. If the first attempt succeeded in incrementing, repeating it can increment a second time.
10. Up to `3 × 3 × 3 = 27` inner calls, if all three layers genuinely nest as assumed.
11. Do not retry unchanged; choose an input media type/content coding supported by the server and actually convert the body.
12. For example: retryable error classes, max attempts, per-attempt timeout, overall deadline, backoff+jitter, `Retry-After`, cancellation, retry budget, and telemetry.

## Remember

- **Retries solve recoverable failures**, such as transient network glitches, overload/rate limits, and certain `408`/`429`/`502`/`503`/`504` statuses. They **do not fix persistent malformed requests**.
- **Timeouts do not prove whether the server processed the request**, especially when responses are lost after commit.
- **Idempotency determines safety when repeating**, not status code equality. `GET` and safe/idempotent methods are generally easier to retry than `POST`/`PATCH`.
- **Write operations need a contract**: `Idempotency-Key` only helps if the server genuinely deduplicates, handles concurrency, checks payloads, and defines TTL/state policies.
- **Retries must be bounded**: max attempts, deadlines, timeouts, backoff, jitter, honoring `Retry-After`, and avoiding load amplification.
- **Retries differ from redirects, polling, and cache revalidation**; do not resend a job-creation request simply because the job has not finished yet.
- When debugging HTTP, read the entire chain: **method/URI → failure point → whether request may have been processed → status/headers → retry policy → final business effect**.

When choosing between "retry immediately" and "verify the outcome," prioritize **verification or idempotency mechanisms** for requests with side effects that cannot be easily reversed. That is the foundation for recovering from transport errors without introducing business errors.
