# Controlling Automatic Retries and Entity Replay Conditions

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must construct accurate URIs, methods, headers, bodies, authentication, and responses while handling timeouts, network failures, and bounded connection management. **Apache HttpClient 5** supports retries at the HTTP client layer, yet whether a request *can be re-sent* and whether it *should be re-sent* are two separate decisions.

This lesson belongs to the **Apache HttpClient 5** chapter and focuses on **controlling automatic retries and entity replay conditions**. We distinguish `HttpRequestRetryStrategy` from `HttpEntity.isRepeatable()`, practice `disableAutomaticRetries()`, configure retry strategies, design budgeted retries, and test network failures against a real server.

> An HTTP request may be able to replay its body in full and **still must not be retried** because it causes side effects. Conversely, an idempotent HTTP method may be eligible for business-level retries yet **unable to replay its request body** if its entity can only be read once.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Identify which layers can perform retries and avoid having multiple layers retry the same request simultaneously.
2. Distinguish **I/O errors** from **HTTP status codes** such as `429` or `503`.
3. Understand how `CloseableHttpClient` uses `HttpRequestRetryStrategy` as well as `disableAutomaticRetries()` and `setRetryStrategy(...)`.
4. Explain `HttpEntity.isRepeatable()` and recognize byte-array, string, file, and stream entities.
5. Evaluate **idempotency**, **replayability**, transient error eligibility, and **deadlines** before retrying.
6. Design retries with backoff, jitter, attempt limits, `Retry-After` delays, and protections for POST operations.
7. Test server errors, dropped connections, partial body reads, and completed processing with lost responses.
8. Observe actual request attempt counts, retry termination reasons, and resource release behavior.

## 2. Where do automatic retries live?

Suppose a service calls `GET /orders/42` through Apache HttpClient 5. If the connection resets or the upstream returns a transient error, the client *may* retry depending on policy and request type. However, the application might also have retries configured at the service layer or via a resilience library.

~~~mermaid
flowchart TD
    A["App requests order lookup"] --> B["Business-layer retry?"]
    B --> C["CloseableHttpClient.execute(...)"]
    C --> D["Apache HTTP client retry?"]
    D --> E["Connection pool / TCP / TLS"]
    E --> F["Gateway / partner service"]
    F --> G["HTTP response or I/O error"]
    G --> D
    D --> H["Handler / final result"]
    H --> B
~~~

Suppose the application layer allows up to **3 calls** and the Apache client silently attempts up to **2 additional retries** per call. In the worst case, a single business operation could generate **9 HTTP sends** if retry conditions trigger across both layers. Those numbers are purely illustrative (3 × 3), not Apache's default behavior.

Key concepts to distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Attempt** | A single try at executing the request over the network | Sending a GET to the server |
| **Retry** | An additional try following a previous attempt | Waiting 300 ms and trying again |
| **Redirect** | A new request to a URI indicated by `Location` | `307` redirecting a POST to another URI |
| **Replay body** | Re-supplying complete bytes for another transmission | Reopening a file, re-sending JSON |
| **Idempotency** | Sending the same operation multiple times yields the same intended effect as once | PUT replacing a resource; POST with a deduplication key per contract |
| **Deadline** | Time budget for the entire operation | Connect, response, retries, and backoff together stay within 8 seconds |

Counting **API invocations in Java code** does not tell you how many real requests reached the upstream. You must measure at the client transport or test server, since automatic retries can happen inside `execute(...)`.

## 3. How does Apache HttpClient 5 decide whether to retry?

In Apache HttpClient 5's classic API, `CloseableHttpClient` holds a retry strategy, commonly configured via `HttpClients.custom()`:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

// Disable Apache automatic retries to coordinate explicitly at the app layer.
CloseableHttpClient client = HttpClients.custom()
        .disableAutomaticRetries()
        .build();
~~~

With automatic retries disabled, a `503` response reaches the response handler for the application to classify, and I/O failures surface via the API instead of being retried automatically by the retry executor. Disabling retries **does not** disable other behaviors such as authentication handling, redirects, or proxies/intermediaries retrying on their own. Verify each behavior with tests.

When you want to configure the built-in strategy:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.util.TimeValue;

CloseableHttpClient client = HttpClients.custom()
        .setRetryStrategy(
                new DefaultHttpRequestRetryStrategy(
                        2, TimeValue.ofSeconds(1)))
        .build();

// Close client when the application stops.
~~~

Here, `2` is the maximum number of **additional retries** permitted by the strategy under its rules—not a guarantee that every request gets sent three times. `TimeValue.ofSeconds(1)` is the strategy's default retry interval, not an overall deadline. Final behavior still depends on the error/status, the request, and entity replayability.

### 3.1. What signals does HttpRequestRetryStrategy evaluate?

An `HttpRequestRetryStrategy` can base decisions on:

- **I/O/transport errors:** such as closed connections, broken sockets, timeouts, or TLS errors. Not every `IOException` should be retried; some reflect misconfiguration or cannot recover upon replay.
- **HTTP responses:** such as overload/transient statuses like `429 Too Many Requests` or `503 Service Unavailable` per strategy configuration.
- **Execution count:** caps retries to prevent loops.
- **Current request:** method, entity state, and replayability conditions.
- **Wait interval:** default interval or response guidance such as `Retry-After`, depending on strategy/version.

`DefaultHttpRequestRetryStrategy` maintains specific rules for non-retriable exceptions, statuses, and intervals. **Never assume** that every I/O error retries, every 5xx retries, POST always retries, or only GET retries. Verify the exact behavior of **your pinned HttpClient 5 version** and write tests covering your application's requests.

### 3.2. Two distinct decision paths

~~~mermaid
flowchart TD
    A["Send HTTP request"] --> B{"What outcome arrived?"}
    B -- "I/O error" --> C["Assess whether error is recoverable?"]
    B -- "HTTP response" --> D["Check status, Retry-After, policy"]
    C --> E{"Request safe and replayable?"}
    D --> E
    E -- "No" --> F["Return error/response, do not retry"]
    E -- "Yes" --> G{"Attempts and deadline remaining?"}
    G -- "No" --> F
    G -- "Yes" --> H["Appropriate backoff + jitter"]
    H --> A
~~~

This diagram illustrates **application design rules**, not a claim about every branch inside `DefaultHttpRequestRetryStrategy`'s source code. Business-layer retry logic should evaluate richer context than a transport engine can infer from request/status alone.

## 4. Distinguishing HTTP errors from IOExceptions

A `503` response carries an **HTTP status**, headers, and possibly a body. A `SocketTimeoutException` happens when the HTTP exchange encounters a failure and may have **no** complete response. They differ in how they are observed and handled.

| Outcome | Valid HTTP response present? | How to evaluate retry |
| --- | --- | --- |
| `200 OK` | Yes | HTTP succeeded; validate business payload if applicable |
| `400 Bad Request` | Yes | Usually fix input; do not retry verbatim |
| `401/403` | Yes | Fix credentials/permissions; do not retry blindly |
| `404 Not Found` | Yes | May be a valid business state; retry only if contract allows |
| `408 Request Timeout` | Yes | Consider if operation is safe/idempotent and deadline remains |
| `409 Conflict` | Yes | Handle state/conflict per contract; do not retry broadly |
| `425 Too Early` | Yes | Check request/protocol semantics; avoid replaying unsafe ops |
| `429 Too Many Requests` | Yes | Honor `Retry-After`, cap concurrency, enforce retry budget |
| `500` | Yes | Do not automatically assume every 500 is transient |
| `502/503/504` | Yes | Often transient; require idempotency, limits, and testing |
| DNS resolution failure | No | Could be misconfiguration or brief outage; classify cause |
| Invalid TLS certificate | No | Rarely fixed by retrying identically |
| Connection reset | Response may not have arrived | Uncertain whether server processed request |
| Timeout after upload | Response may not have arrived | **Do not** assume server never received the body |

**Key rule:** an exception never reveals the exact **point where server processing stopped**. A POST may already have been committed to the database before the response vanished. Re-sending the same POST risks creating a second record.

## 5. Two independent requirements: idempotency and entity repeatability

### 5.1. Idempotency is a business/protocol rule

An idempotent method produces the same **intended server effect** whether applied once or multiple times. By HTTP semantics, GET/HEAD are safe, while PUT and DELETE are idempotent. Even so, the server can still record metrics/logs per request, and subsequent responses may differ.

| Method/operation | Relevant property | Should you retry? |
| --- | --- | --- |
| `GET /orders/42` | Safe, idempotent per HTTP | Usually safe for transient failures within limits |
| `HEAD /orders/42` | Safe, idempotent | Similar to GET |
| `PUT /orders/42` with stable representation | Idempotent per HTTP semantics | Can be suitable if body is replayable; verify contract |
| `DELETE /orders/42` | Idempotent in intended effect | Can be suitable; repeat status may become 404 |
| `POST /orders` creating new order | Not idempotent by default | **Do not retry freely** on uncertain outcome |
| `POST /payments` with `Idempotency-Key` | Can deduplicate if **server implements contract properly** | Evaluate based on scope, TTL, state, and replayability |
| `PATCH` incrementing quantity by 1 | Typically not idempotent | Do not retry without deduplication |
| `PATCH` setting field to fixed value | Can be designed idempotently | Verify concrete semantics and contract |

Never equate a method name with actual safety on a contract-violating API. A GET with side effects no longer satisfies standard safe semantics; a POST can be made safe with an idempotency key, **only when guaranteed by the server**.

### 5.2. Entity repeatability is a technical property

Apache HttpClient 5 classic uses `HttpEntity` for the request body. The method:

~~~java
boolean replayable = entity.isRepeatable();
~~~

indicates whether the entity **can supply its body across multiple writes** according to its implementation contract. It does not answer whether the server can safely receive that body multiple times.

| Entity type | Typical replayability | Important caveats |
| --- | --- | --- |
| `StringEntity` | Repeatable | Suitable for small text/JSON; ensure correct charset |
| `ByteArrayEntity` | Repeatable | Bytes already in memory; avoid mutating backing array mid-flight |
| `FileEntity` | Repeatable per implementation | File must remain present, readable, and unchanged across attempts |
| `InputStreamEntity` | **Typically non-repeatable** | One-shot `InputStream` may already be consumed |
| Multipart entity | **Depends on its parts** | One non-repeatable stream part makes the whole entity non-repeatable |
| Wrapper, compressed/custom entities | Depends on design | Check `isRepeatable()` and verify actual output bytes |

This describes typical implementations. For custom entities, `isRepeatable()` must **reflect reality**; returning `true` while failing to emit identical bytes on retry violates the entity contract.

**Not every entity with a known content length is repeatable.** A stream can declare its byte count upfront and still be readable only once. Conversely, a repeatable entity may have an unknown length until serialized, depending on implementation.

### 5.3. Example inspecting entities

~~~java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.StringEntity;
import org.apache.hc.core5.http.io.entity.ByteArrayEntity;
import org.apache.hc.core5.http.io.entity.InputStreamEntity;

String json = "{\"orderId\":\"A-42\"}";
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

HttpEntity stringBody =
        new StringEntity(json, ContentType.APPLICATION_JSON);

HttpEntity bytesBody =
        new ByteArrayEntity(bytes, ContentType.APPLICATION_JSON);

HttpEntity streamBody = new InputStreamEntity(
        new ByteArrayInputStream(bytes),
        bytes.length,
        ContentType.APPLICATION_JSON);

System.out.println("String: " + stringBody.isRepeatable());
System.out.println("Bytes: " + bytesBody.isRepeatable());
System.out.println("Stream: " + streamBody.isRepeatable());
~~~

`ByteArrayInputStream` happens to hold bytes in memory and could be rewound if **managed manually by the caller**, yet once wrapped in `InputStreamEntity`, the entity is typically **non-repeatable**. Never assume HttpClient will call `reset()` to replay it.

For files, also verify **source integrity**. If `FileEntity` reads the same path across attempts while the file is modified in between, the entity reports repeatable even though the **bytes changed**. For signed or idempotent requests, snapshot or lock content during execution.

## 6. Why retries also depend on how far the body was sent

Consider three scenarios for `POST /payments`:

**Scenario A: failure before writing the body.** The client fails to open a TCP connection. Intuitively, the request never reached the destination server. Still, check proxies, gateways, and exact failure points; when uncertain, adhere to operation policy.

**Scenario B: failure mid-upload.** The server may have received 30% or 100% of the body. Behavior depends on the application protocol: the server might wait for the full body, stream-process, persist partial data, or abort the request. Re-sending consumes bandwidth and risks side effects.

**Scenario C: server finishes processing, response is lost.** The client sees a timeout or connection reset, yet the transaction **may have completed**. This is the riskiest case if you blindly retry a POST without deduplication.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as Payment server
    C->>S: POST /payments, Idempotency-Key: K
    S->>S: Commit transaction K
    S--xC: 201 response lost
    Note over C: Timeout does not prove payment did not happen
    C->>S: Retry POST with same K (only when contract guarantees)
    S-->>C: Return stored result for K / deduplicate
~~~

No `isRepeatable()` flag resolves this side-effect uncertainty. **Replayability is a necessary technical condition, not a sufficient business condition**.

### 6.1. Using idempotency keys properly

When a partner supports `Idempotency-Key`:

1. Generate one **unique key per business operation**.
2. Send **the same key** on every attempt of that operation.
3. Keep **payload and semantics identical** (or follow server rules if payload differs).
4. Know key expiration, scope, response behavior on replays, and conflict handling.
5. Once state remains indeterminate past retry bounds, query status by transaction ID rather than replaying forever.

Never generate a fresh key on each retry; doing so defeats deduplication. Likewise, never reuse the same key across **two** distinct business operations.

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-order-A42-req01

{"orderId":"A-42","amount":250000}
~~~

This header **does not magically make POST idempotent**. The server must persist state and deduplicate per contract.

## 7. Disabling automatic retries when business policy needs full control

If the application centralizes retries—e.g., at the service layer or via a resilience framework—the cleanest approach is **disabling Apache's automatic retries**:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

// Manage apache as a shared resource; close on application shutdown.
~~~

Benefits of placing retry control clearly in one layer:

- One place knows **max attempts**, **deadline**, **idempotency key**, and **circuit breaker** state.
- Business errors can be classified from response bodies and HTTP statuses; the transport sees only partial context.
- Easier to track actual send counts and measure retry effectiveness.
- Avoids nested retries when Spring RestClient or a resilience library also retries.
- Can skip retrying requests whose body is single-use.

**Trade-off:** with automatic retries disabled, the application must implement all needed retry mechanics explicitly. Not every transient fault will be retried; that is acceptable and often essential for side-effecting APIs.

## 8. Configuring DefaultHttpRequestRetryStrategy for client-side retries

For high-volume safe calls, you may configure Apache's strategy:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.util.TimeValue;

CloseableHttpClient client = HttpClients.custom()
        .setRetryStrategy(
                new DefaultHttpRequestRetryStrategy(
                        2, TimeValue.ofSeconds(1)))
        .build();
~~~

**Do not judge a strategy by constructor arguments alone.** A retry policy comprises **failure selection rules**, **attempt caps**, and **wait intervals**. Across HttpClient 5 releases, `DefaultHttpRequestRetryStrategy` handles certain responses like 429/503 and honors `Retry-After` per its rules; non-retriable exceptions and request eligibility must be verified against your exact version.

Questions to settle before enabling:

| Question | Design consequence |
| --- | --- |
| Which responses retry? | `429`/`503` differ from `400`; `500` should not retry by default |
| Which exceptions retry? | Read timeouts, certificate errors, and refused connections have different causes |
| Retries vs. attempts? | `2 retries` typically permits up to 3 total attempts when conditions match |
| What backoff? | Avoid retry storms; consider `Retry-After`, exponential backoff, and jitter |
| Requests with bodies? | Entity must replay identical bytes if subsequent attempts resend body |
| Side-effecting POSTs? | Require idempotency keys or status verification |
| Another retry layer exists? | Prevent multiplicative attempts |
| Overall operation deadline? | Prevent cumulative backoff from exceeding SLA |
| Are attempts observable? | Measure actual requests hitting upstream, not just Java call counts |

### 8.1. What a strategy cannot know on its own

HttpClient cannot deduce whether `POST /payments` executed exactly once on the partner side, nor does it know your organization's latency budget for *the entire business operation*. A generic HTTP-layer retry policy cannot replace endpoint-specific policies.

Specifically, `isRepeatable()` cannot prove an operation is **semantically** idempotent. Conversely, server support for idempotency keys does not automatically make a streamed entity replayable.

### 8.2. Do not treat “defaults” as a contract

Default policies, retriable statuses/exceptions, and config APIs can change across dependency versions. Whenever behavior affects business outcomes, call `disableAutomaticRetries()` or `setRetryStrategy(...)` explicitly, pin `httpclient5`/`httpcore5` via a BOM, and write tests counting **actual requests** on the server.

HttpClient 4.x documentation and snippets using `HttpRequestRetryHandler` or `org.apache.http.*` packages belong to **another branch**—do not copy them into HttpClient 5 code without migrating to the right interfaces.

## 9. Handling responses and connections during retries

The library may decide to retry **before** the application sees the final response. If auto-retry is off and you orchestrate retries manually, consume/close the prior attempt's response before waiting and sending the next attempt.

With the classic API, prefer `HttpClientResponseHandler<T>` to process bodies and return connections cleanly to the pool:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import java.nio.charset.StandardCharsets;

record AttemptResult(int status, String body) {}

HttpClientResponseHandler<AttemptResult> handler = response -> {
    HttpEntity entity = response.getEntity();

    String text = entity == null
            ? ""
            : EntityUtils.toString(entity, StandardCharsets.UTF_8);

    return new AttemptResult(response.getCode(), text);
};

AttemptResult result = client.execute(
        new HttpGet("https://api.partner.example/v1/orders/42"),
        handler);
~~~

This handler buffers the **entire body as a String**, suitable only for size-bounded text/JSON payloads. For large files or responses, stream with byte limits within the response ownership scope. **Never return an open `InputStream` from a handler** to read after `execute` finishes.

Convenience handlers like `BasicHttpClientResponseHandler` throw an exception for statuses >= 300, making it awkward to inspect `Retry-After` and classify responses via catch blocks alone. For explicit retries, use a custom handler returning **status, needed headers, and bounded body**, then decide outside the handler.

## 10. A bounded manual retry loop for GET

The snippet below illustrates an **idempotent GET** with Apache automatic retries disabled. For clarity, it only retries `429`/`503` up to three total attempts with short backoff. Production code must also parse `Retry-After`, track the overall deadline, and add jitter.

~~~java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

record FetchResult(int status, String body) {}

public static FetchResult fetchWithRetry(URI uri) throws Exception {
    try (CloseableHttpClient client = HttpClients.custom()
            .disableAutomaticRetries()
            .disableRedirectHandling()
            .build()) {

        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // Create a fresh request per attempt.
            HttpGet request = new HttpGet(uri);
            request.setHeader("Accept", "application/json");

            FetchResult result = client.execute(request, response -> {
                HttpEntity entity = response.getEntity();
                String body = entity == null
                        ? ""
                        : EntityUtils.toString(
                                entity, StandardCharsets.UTF_8);
                return new FetchResult(response.getCode(), body);
            });

            boolean retryableStatus =
                    result.status() == 429 || result.status() == 503;

            if (!retryableStatus || attempt == maxAttempts) {
                return result;
            }

            long backoffMillis = 200L * (1L << (attempt - 1));
            Thread.sleep(backoffMillis);
        }
        throw new IllegalStateException("Unreachable branch");
    }
}
~~~

**Limitations of this illustrative snippet:**

- Handles only `429`/`503` **HTTP responses**, not **`IOException`** retries. I/O exceptions bubble up for separate policy handling.
- `Thread.sleep` occupies a thread. For high scale or reactive code, use scheduled/non-blocking backoff without blocking event loops.
- Does not inspect `Retry-After`; production code should honor server-requested waits within allowed bounds.
- Lacks an **overall deadline**, **jitter**, and overload protections. Per-attempt timeouts alone are not enough.
- Each `execute` uses a handler and consumes the response before the next attempt.
- Creating/closing the client inside the method suits **short demos only**; long-running services must inject a shared `CloseableHttpClient`.

To retry I/O failures, target recoverable failure categories specifically while preserving request semantics and deadlines. Never write `catch (Exception e) { retry; }`, which retries parse errors, auth failures, and programming bugs.

## 11. Backoff, Retry-After, and end-to-end deadlines

### 11.1. Exponential backoff and jitter

A common formula is:

\[
\mathrm{backoff}(n) = \min(B_{\max}, B_0 \times 2^{n-1})
\]

where `n` is the retry index, `B0` is the initial wait, and `Bmax` is the cap. For example, with `B0 = 200 ms`, base intervals are 200 ms, 400 ms, 800 ms, ... up to `Bmax`.

**Jitter** adds bounded randomness to retry schedules so many clients do not hammer the server in lockstep after an outage. “Full jitter,” for instance, samples randomly between 0 and the computed backoff. Cap both attempt count and total duration so jitter never causes runaway delays.

### 11.2. Retry-After is not always an integer number of seconds

A server may return:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

or an **HTTP-date**:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
~~~

`Retry-After` can be **delta-seconds or an HTTP-date**. Parse both formats, compute relative to current time, and account for clock skew. Missing, malformed, or excessively long values must be handled by policy; never sleep unboundedly or sleep while a handler holds an unconsumed response and pool connection.

If the server asks to wait longer than the caller's **deadline**, return an error/timeout immediately rather than sleeping only to retry past the point of usefulness.

### 11.3. The deadline must cover all attempts

Suppose your latency budget is 5 seconds, yet each attempt has `responseTimeout = 4s`, three attempts, and backoff. Without an overall deadline, elapsed time can exceed 12 seconds.

A controlled flow should:

1. Compute `deadline = now + totalBudget` before the first attempt.
2. Before each attempt, compute **remaining budget**.
3. Never wait a backoff longer than remaining time.
4. Bound connect, pool acquire, and response timeouts by remaining budget and client capabilities.
5. Stop when too little time remains for a new attempt to succeed usefully.
6. Record the termination reason: non-retryable, max attempts exhausted, deadline exceeded, cancelled, or succeeded.

When threads are interrupted, never swallow `InterruptedException`; typically restore the interrupt flag and cancel cleanly. Timeouts are only one stopping condition and never tell you whether side effects occurred.

## 12. Controlling repeatable entities in a POST operation

Consider an order-creation request:

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.ByteArrayEntity;

String payload = "{\"sku\":\"CA-PHE\",\"quantity\":2}";
byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);

HttpPost post = new HttpPost(
        "https://api.partner.example/v1/orders");

post.setEntity(new ByteArrayEntity(
        bytes, ContentType.APPLICATION_JSON));

post.setHeader(
        "Idempotency-Key", "create-order-A42-once");

boolean bodyCanReplay = post.getEntity().isRepeatable();
// bodyCanReplay is typically true.
~~~

Even when `bodyCanReplay == true`, the application **must not** assume it can resend the POST safely: it must confirm the server enforces `Idempotency-Key` semantics and evaluate the prior attempt's state.

If the entity is a one-shot stream:

~~~java
import java.io.InputStream;
import org.apache.hc.core5.http.io.entity.InputStreamEntity;

// inputStream comes from file/socket/caller and may not be re-readable.
InputStream stream = obtainUploadStream();

post.setEntity(new InputStreamEntity(
        stream, -1, ContentType.APPLICATION_OCTET_STREAM));

boolean bodyCanReplay = post.getEntity().isRepeatable();
// For a typical InputStreamEntity: false.
~~~

`obtainUploadStream()` is an illustrative application helper. When using a one-shot stream, decide whether a fresh source can be opened for another attempt. Alternatives include `FileEntity` (if the file is immutable), a custom entity opening fresh streams per contract, or a resumable upload protocol. Never buffer multi-GB files into RAM solely to flip `isRepeatable` to `true`.

### 12.1. Do repeatable entities require byte-consistency checks?

**Yes**, when requests are signed or carry idempotency keys:

- Construct byte arrays once and do not mutate them while sending.
- Snapshot files, lock/verify immutability, or compute before/after checksums as needed.
- Serializers embedding current timestamps, random nonces, or dynamic fields must not regenerate differing payloads under the same idempotency key.
- Compressed/multipart entities can emit differing bytes across sends if boundaries, timestamps, chunk ordering, or inputs vary; adhere to contract if the endpoint expects byte-for-byte consistency.

`isRepeatable() == true` indicates technical replayability, **not a cryptographic guarantee that emitted bytes are identical**. For APIs relying on signatures, hashes, or payload deduplication, testing SHA-256 parity at the target endpoint is a worthwhile check.

## 13. Both retries and redirects may require replaying the body

Beyond errors and statuses, **`307/308` redirects** require keeping the method and body when following. Technically, that is another body replay. `301/302` may turn POST into GET per client policy, while `303` typically switches to GET to retrieve a result.

Consequently, if an `HttpPost` holds a one-shot entity and the client follows 307/308 automatically, body replay can fail or the redirected endpoint can receive incomplete/missing content depending on implementation.

For APIs with side effects or sensitive bodies:

- Consider **disabling automatic redirects** via `disableRedirectHandling()`, inspecting `Location`, and handling manually.
- Verify the target URI lies within the same trust boundary: scheme, host, port, allowlist, and credential scope.
- Never forward `Authorization`, cookies, or secrets to another origin automatically.
- Replay bodies only when sources are replayable and business rules allow.
- Count both redirect hops and retries against overall send and time budgets.

Separate **retrying the same URI** from **redirecting to another URI** so traffic spikes are diagnosed accurately. A final HTTP 200 never proves earlier sends had no side effects.

## 14. Integrating Spring RestClient and avoiding double-layer retries

Apache HttpClient 5 can serve as `Spring RestClient`'s transport via `HttpComponentsClientHttpRequestFactory`, giving Spring apps a fluent API backed by Apache's connection pool and transport.

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries() // Retries controlled at the service layer.
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();
~~~

In this example:

- `RestClient` owns request building, message conversion, and Spring-level status handling.
- `HttpComponentsClientHttpRequestFactory` bridges to the Apache classic client.
- `apache` executes the HTTP exchange, manages connections, and runs automatic retries if enabled.
- If the service layer uses Resilience4j `Retry` or similar, **avoid enabling Apache retries concurrently** without a shared budget.
- Manage `apache` and its connection manager lifecycle on shutdown.

Note that `RestClient.retrieve()` maps 4xx/5xx to Spring exceptions by default. Classify statuses via those exceptions or use `exchange(...)`; do not expect Apache's `ClassicHttpResponse`/`HttpClientResponseHandler` directly through the Spring facade.

**Specifically for WebClient:** Spring `WebClient` uses different connectors/transports; do not apply classic `HttpClientResponseHandler` patterns mechanically to reactive pipelines. Reactor retries also have their own subscription/replay semantics and must match body sources and idempotency rules.

## 15. Testing retries against a real server, not just mocked methods

Tests must verify **how many requests reached the server**, **each attempt's method and body**, **wait times**, and **final state**. Mocking `HttpClientResponseHandler` or seeing a final 200 does not prove Apache retried properly.

### 15.1. Local HTTP server returning 503 first, then 200

Java 17+ example using JDK `HttpServer` and Apache HttpClient 5 classic. We explicitly configure a retry strategy, issue a **GET**, and count hits on the server:

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.TimeValue;

public class RetryProbe {
    public static void main(String[] args) throws Exception {
        AtomicInteger received = new AtomicInteger();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/orders", exchange -> {
            int count = received.incrementAndGet();
            int status = count == 1 ? 503 : 200;
            byte[] payload = (count == 1 ? "busy" : "ok")
                    .getBytes(StandardCharsets.UTF_8);

            exchange.sendResponseHeaders(status, payload.length);
            try (var output = exchange.getResponseBody()) {
                output.write(payload);
            }
        });

        server.start();
        try (CloseableHttpClient client = HttpClients.custom()
                .setRetryStrategy(
                        new DefaultHttpRequestRetryStrategy(
                                1, TimeValue.ofMilliseconds(50)))
                .build()) {

            String url = "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/orders";

            HttpGet get = new HttpGet(url);

            String result = client.execute(get, response -> {
                if (response.getCode() != 200) {
                    throw new IllegalStateException(
                            "Unexpected status: " + response.getCode());
                }
                return EntityUtils.toString(
                        response.getEntity(), StandardCharsets.UTF_8);
            });

            System.out.println("Response: " + result);
            System.out.println("Server received: " + received.get());

            if (!"ok".equals(result) || received.get() != 2) {
                throw new AssertionError(
                        "Retry behavior did not match expectations");
            }
        } finally {
            server.stop(0);
        }
    }
}
~~~

This verifies typical `DefaultHttpRequestRetryStrategy` behavior for `503` on a GET; **do not extrapolate** the result to POSTs or arbitrary I/O failures. With the Java module system, this requires module `jdk.httpserver`. When using a different HttpClient version or custom configuration, treat this test as verification of your setup rather than a universal law.

### 15.2. Required test cases

| Scenario | Fault setup | Assertions to verify |
| --- | --- | --- |
| Configured retry for GET/503 | Server returns `503` once then `200` | Request count matches limit, final result succeeds |
| Retries disabled | Same scenario with `disableAutomaticRetries()` | Server sees exactly one request; handler receives `503` |
| Request returns 400 | Server returns `400` repeatedly | No retry per policy, avoiding wasted traffic |
| Throttling 429 | `429` with `Retry-After` | Wait honored without exceeding deadline/concurrency |
| Connect failure | Unbound port | Exception classified; no server-side processing assumed |
| Timeout after sending POST | Server reads full body then holds response | **No** out-of-policy replay; business state treated as unknown |
| Connection reset mid-body | Server drops socket during upload | Failure classified, bytes received measured, retries capped |
| Repeatable entity | `ByteArrayEntity`, `StringEntity` | Attempts receive identical body bytes |
| Non-repeatable entity | `InputStreamEntity` | Does not silently resend an empty body; fails cleanly |
| Mutating source file | Same `FileEntity`, file modified between attempts | Detects changed bytes if byte stability is required |
| Retry + redirect | `307` then `503` then `200` | Count all HTTP hops/attempts; check method/body/credentials |
| Nested retries | Apache + service retries | Total requests stay within system-wide limit |
| Small pool | One connection, multiple retrying tasks | No retry storm or unbounded pending queue |
| Deadline exceeded | Long backoff or `Retry-After` | Stops instead of firing an attempt past deadline |

**Important:** `HttpServer` in the example produces real responses and counts hits, but accurately simulating **TCP resets, half-close, TLS handshakes, and partial bodies** may require WireMock, MockWebServer, or a specialized network fault proxy. Pure mock unit tests cannot verify socket behavior.

### 15.3. Two tests to separate replayability from idempotency

**Test A — replayability:** send a POST with `ByteArrayEntity` to a test server returning 307 first, then 200. Verify the body bytes arriving at the final endpoint match the original bytes when the transport follows redirects per policy. Repeat with `InputStreamEntity` and observe how the client behaves when replay is impossible. This tests **body reproduction**, not side effects.

**Test B — idempotency:** have the test server process a payment POST with `Idempotency-Key`, execute the operation once, and intentionally drop the response; on a repeat attempt with the same key, return the stored result **without creating a second payment**. Repeat with a different key to demonstrate duplicate-creation risk. This tests **server-side semantics**, beyond client-side `isRepeatable()`.

## 16. Observability and operations

A good retry policy must explain why a request was retried or why retrying stopped. Signals to track:

| Metric / field | Meaning |
| --- | --- |
| Attempt count by downstream/route template | How many actual HTTP attempts occurred |
| Retry count and reason | Retried due to I/O, 429, 503, or other reasons |
| Final status / exception class | Final outcome returned to the application |
| Redirect hop count | Separates retries from redirects |
| Applied backoff and `Retry-After` | Reveals whether traffic is ramping up too fast |
| Remaining deadline at attempt | Detects attempts fired past budget |
| Pool leased/available/pending | Shows whether retries are saturating the pool |
| Body size and replayability | Tracks large uploads and one-shot vs. replayable bodies |
| Idempotency-key reuse (sanitized) | Confirms the same key held across an operation |
| Trace/correlation ID | Links all attempts to one business operation |

Never log raw `Authorization`, `Cookie`, payment payloads, secret URL tokens, or sensitive idempotency keys. For metrics, prefer normalized route templates and error codes; never use raw URLs or per-user IDs as high-cardinality labels.

A retry storm happens when many clients receive `503` simultaneously and retry on a fixed 1-second cadence. Consider jitter, in-flight caps, backpressure, circuit breakers, and load shedding alongside retry policies. **Retries add load to downstreams**: an active outage can worsen if every client keeps re-sending.

## 17. Common misconceptions

**“Entity `isRepeatable()` is true, so POST is safe to retry.”** False. `isRepeatable()` only concerns re-emitting body bytes; the server may already have executed side effects before the response was lost.

**“POST can never be retried.”** Too absolute. A POST backed by a server-enforced idempotency key or dedicated contract can be safely retried under strict bounds.

**“Every `IOException` is transient.”** False. Bad TLS certificates or nonexistent hosts/configs will not heal by repeating the identical call.

**“`429`/`503` are `IOException`s.”** No. They are HTTP response statuses; handlers or retry strategies may classify them and raise exceptions afterward.

**“Having a known `contentLength` makes an entity repeatable.”** No. A one-shot stream can know its length upfront and still not be repeatable.

**“A repeatable `FileEntity` always emits identical bytes.”** Not if the file changes between attempts. Repeatability does not replace checksums or snapshots.

**“One Java `execute` call equals one network request.”** Not necessarily. Redirects, automatic retries, and some auth challenges trigger additional HTTP exchanges.

**“Setting response timeout ensures the whole operation stays within SLA.”** False. Backoff, pool wait, redirects, connection setup, and retries add up; an overall deadline is required.

**“`BasicHttpClientResponseHandler` handles every retry scenario cleanly.”** Not quite: it throws on non-success statuses by design, making it harder to inspect `Retry-After` and classify responses per contract without extra work.

**“Enabling both Apache and Spring/Resilience retries is safer.”** It can multiply attempts and overload services. Assign one retry owner and one shared budget.

## 18. Synthesis lab exercise

You are building an HTTP client to fetch orders, create orders, and upload documents via Apache HttpClient 5. Implement:

1. A shared `CloseableHttpClient` with explicit pooling and timeouts; compare two variants: **no auto retries** vs. **bounded retry strategy**.
2. Send `GET /orders/{id}` against a server returning `503, 503, 200`; measure request count, latency, and vary `maxRetries`.
3. Test `429` with `Retry-After: 2` and an HTTP-date; verify the delay schedule actually enforced by the client/strategy.
4. Send `POST /orders` with `ByteArrayEntity`; inspect `isRepeatable()`, hash the body per attempt, and preserve the idempotency key.
5. Try an `InputStreamEntity` backed by a one-shot stream, then switch to an appropriate repeatable source without buffering huge files into RAM.
6. Simulate a server reading the full body and dropping the response; explain why a network error does not prove the request went unexecuted.
7. Enable a concurrent service-layer retry to observe nested retry multiplication, then consolidate into a single owner with an overall deadline and jittered backoff.
8. Wire the Apache client into Spring `RestClient` via `HttpComponentsClientHttpRequestFactory`, checking status mapping and actual request counts on the server.

**Self-check questions**

**1.** Does `disableAutomaticRetries()` mean Apache cannot receive HTTP 503?  
**Answer:** No. The client still receives the 503 response; only automatic retries are disabled so the handler or application decides.

**2.** Does `ByteArrayEntity.isRepeatable() == true` guarantee a payment POST is safe to retry?  
**Answer:** No. The body can be replayed, yet the server may have already processed the payment; idempotency or state verification is required.

**3.** Can an `InputStreamEntity` consumed in an earlier attempt be reused directly?  
**Answer:** Usually no. A one-shot input stream does not rewind automatically; use a re-openable source or an appropriate upload mechanism.

**4.** Does `DefaultHttpRequestRetryStrategy(2, interval)` mean every request always runs three times?  
**Answer:** No. Two additional tries is a cap under conditions allowed by the strategy; outcomes depend on the exception/status, request, and replayability.

**5.** Why must retries across Apache and the service layer be coordinated?  
**Answer:** Retries can multiply HTTP attempts, exceed deadlines, saturate pools, and trigger unintended side effects.

**6.** If the server returns `Retry-After: 10` while only two seconds remain before the caller's deadline, what should the client do?  
**Answer:** Do not wait 10 seconds to send an attempt past the deadline. Stop within budget and return a structured result or error to the caller.

> **Key takeaway:** Sound retry decisions combine **transient failure classification**, **semantics/idempotency**, **entity repeatability**, **attempt caps**, and **overall deadlines**. Apache HttpClient 5 supplies the execution machinery; the application must ensure each replay is justified, emits accurate bytes, and avoids duplicate side effects.
