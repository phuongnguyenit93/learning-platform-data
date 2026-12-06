# 408 Request Timeout and 429 Too Many Requests: Wait Time and Rate Limits

When an HTTP request does not finish as expected, a client might see a **timeout** notice, **too many requests**, or simply a connection failure. Two status codes frequently confused in this area are **`408 Request Timeout`** and **`429 Too Many Requests`**. Both may prompt clients to consider retrying, yet **their causes are completely different**:

- **`408 Request Timeout`:** The server **did not receive a complete request message within the time it was prepared to wait**. The focus is **waiting to finish receiving the incoming request on the server**.
- **`429 Too Many Requests`:** A client, account, token, or request group has **exceeded the rate limit enforced by the server**. The focus is **request volume/rate**, not an individual request transmitting too slowly.

These two statuses belong to the **Status Codes** chapter of HTTP request–response fundamentals. Handling them properly requires inspecting **URL, method, request headers, request body, response status, response headers, response body, protocol version, and connection**. In particular, distinguish an **HTTP response with status `408`** from a **client-side timeout where no HTTP response arrived at all**.

> **Remember:** `408` says *the server stopped waiting to finish receiving the request*. `429` says *the server received more requests than permitted*. Meanwhile, a timed-out `fetch()` Promise **does not prove the server returned `408`**.

## 1. Quick Comparison Table

| Question | `408 Request Timeout` | `429 Too Many Requests` |
|---|---|---|
| Core nature | Did not receive a complete **request message** within server wait limit | Exceeded **request rate/frequency limit** |
| Layer to inspect | Network link, header/body sending, idle timeout, server/gateway config | Rate limiter, quota, token/IP/user, time window, concurrency/policy |
| Did the server definitely receive the whole request? | Per `408` semantics, **not yet completely received** where status was emitted | Usually server received enough to count/apply limit; no guarantee about every downstream tier |
| Notable response header | `Connection: close` in HTTP/1.1 when appropriate | `Retry-After` if server supplies wait guidance |
| Is automatic retry safe? | Only after evaluating method, execution state, and body replayability | Only after checking quota, wait duration, method, and idempotency |
| Means server hit an internal bug? | **Not necessarily** | **Not necessarily** |
| Means request body was too large? | No; issue is time to receive request | No; issue is request frequency |
| Standard spec reference | RFC 9110, `408` | RFC 6585, `429` |

A short cheat sheet for clients:

```text
HTTP 408  -> check whether the request finished sending,
             network/connection/timeouts, and whether retrying is safe?

HTTP 429  -> check rate limit/quota, Retry-After, and send cadence;
             slow down or wait instead of resending immediately.
```

**Do not use a single "retry immediately on error" branch for all `4xx` codes.** `408` and `429` have distinct recovery strategies, and both require safety checks when requests cause side effects.

## 2. What Stages Does an HTTP Request Pass Through?

Suppose a client uploads a file via HTTP/1.1:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[1,048,576 bytes of binary content]
```

In practice, a request moves through several stages:

1. **Connection setup:** DNS, TCP, TLS, or HTTP/2/HTTP/3 session establishment as needed.
2. **Sending HTTP headers:** Method, URI, `Host`/`:authority`, and content metadata.
3. **Sending HTTP body:** Uploading payload data, possibly across multiple writes or frames.
4. **Server receipt and processing:** Syntax checks, auth, limits, application handler.
5. **Server sending response:** Status code, response headers, and body if any.
6. **Client reading response:** Possible redirects, caching, retries, or displaying output.

**`408` primarily relates to the server waiting to finish receiving the request**. If the server already received the full request and business processing took too long, a gateway timeout typically carries a different semantic, such as **`504 Gateway Timeout`**. **`429`** typically originates from traffic-control logic when a server/gateway determines the request exceeded policy.

### Recognizing Real Responses in HTTP/1.1

```http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

```

And:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit exceeded","status":429}
```

Both status lines belong to **responses from the server**. They differ from library exceptions like `TimeoutError` or `HttpTimeoutException`: client exceptions can happen when **no valid HTTP response ever reached the client**.

## 3. `408 Request Timeout`: Server Did Not Receive the Full Request in Time

Per RFC 9110, `408 Request Timeout` indicates the server **did not receive a complete request message** within the time it was prepared to wait. Servers enforce read timeouts on headers or bodies so slow or abandoned connections do not tie up resources indefinitely.

### Scenario 1 — Client Sends Body Too Slowly

Suppose the server allows 15 seconds to receive a request per policy. The client sends headers declaring a body and begins uploading, yet the link stalls so the server does not receive the complete payload on time:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[only part of the data reached the server; client stalled]
```

This illustration is **not a complete HTTP message**: the bracketed line merely represents incomplete transmission. If the server decides to stop waiting, it can send:

```http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

```

Here, `408` does not mean the file is **too large**. When a server rejects a payload for exceeding size limits, the specialized code is typically **`413 Content Too Large`**. `408` addresses **the elapsed time waiting for the request**, regardless of payload size.

### Scenario 2 — Connection Opened Without Sending a Complete Request

A client may open an HTTP/1.1 connection and then fail to send headers or body in time. Servers apply timeouts to avoid exhausting sockets and resources. Some servers send `408` and close; others simply **close the connection before the client reads any `408` response**. Never assume every idle-closed socket produces a `408`.

In logs, separate these timeout settings:

| Timeout Type | Meaning | Must It Produce HTTP `408`? |
|---|---|---|
| **Request header timeout** | Time limit for receiving request headers | May emit `408` if server can still respond |
| **Request body/read timeout** | Time limit for receiving full body/request stream | May emit `408` |
| **Keep-alive idle timeout** | Connection idle between requests too long | May close socket with **no response**; some implementations emit `408` |
| **Client-side deadline** | Client exceeded its own wait limit for a response | May have **no HTTP response**, not automatically `408` |
| **Upstream/gateway timeout** | Proxy did not receive a timely response from upstream | May be **`504 Gateway Timeout`**, not `408` |

Exact timeout thresholds **are not dictated by code `408`**; they depend on the server, gateway, load balancer, protocol, and product configuration.

### `Connection: close` in HTTP/1.1

RFC 9110 notes that a server **should** send the `close` connection option in a `408` response over HTTP/1.1, because it has decided not to continue waiting on that connection:

```http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

```

The client must not try to reuse a closed connection. If the request was interrupted mid-send and the app chooses to retry, it must use a **new connection/stream as appropriate**.

**Protocol version note:** `Connection` and connection-specific headers **are not used the same way in HTTP/2 or HTTP/3**. HTTP/2/HTTP/3 manage streams/connections natively; never copy `Connection: close` verbatim into HTTP/2/3. Nonetheless, the semantics of status `408` remain governed by HTTP Semantics.

### `408` Does Not Require JSON

A `408` response may carry an explanatory body, yet a **body is optional**. A gateway might return HTML, an API might return Problem Details, and a server might send only headers and close the connection. Clients must inspect `Content-Type` before parsing, never assuming every `408` contains JSON.

## 4. `429 Too Many Requests`: Rate Limiting

`429 Too Many Requests` is defined in RFC 6585 and indicates the user/client sent **too many requests in a given amount of time**. It is one of the primary ways servers protect capacity, distribute quotas fairly, and prevent one client from monopolizing resources.

### Example — API Permits 100 Requests/Minute

Suppose an API documents that each access token is allowed **100 requests per one-minute window**. A client exceeds that threshold:

```http
GET /api/products?page=8 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json

```

The server can return:

```http
HTTP/1.1 429 Too Many Requests
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Request limit exceeded for the current window."
}
```

`Retry-After: 30` guides the client to **wait roughly 30 seconds** before trying a new request. It **does not guarantee** sufficient quota afterward, because other clients may share the same token or additional limits may apply.

### Who Gets Rate Limited?

RFC 6585 **does not prescribe how servers identify users or count requests**. A system can enforce limits per:

| Limit Scope | Example | What to Note |
|---|---|---|
| **Access token/API key** | 100 req/min/token | Multiple devices sharing one token impact each other |
| **Account/organization** | 10,000 req/hour/org | Multiple services share a single quota pool |
| **IP address or network** | 300 req/min/IP | NAT or proxies can group many users behind one IP |
| **Endpoint/method** | Report export: 5/min; list read: 100/min | Expensive `POST` endpoints often have tighter limits |
| **System-wide/region** | Applied temporarily during traffic spikes | Different clients may all receive `429` |
| **Multi-tier combined** | Per token and per organization | One bucket can exhaust even while another has headroom |

Therefore, **`429` does not prove the request was malformed**, nor does it reveal by itself whether the quota is tracked by IP or by token. Consult API documentation, response headers, or structured error codes when provided.

### Rate Limiting vs. Concurrency Limiting

**Rate limits** cap request count over a window or average throughput; **concurrency limits** cap the number of **simultaneously running** requests/tasks. An API can enforce both. When a policy is tripped, the returned status is a design choice; **`429`** normally expresses rate/frequency limits, whereas a temporarily overloaded system may return **`503 Service Unavailable`**.

Clients must never hardcode assumptions like "`429` only triggers after exactly 100 requests" or "every `429` requires waiting 60 seconds." Rates may be enforced via **fixed windows, sliding windows, token buckets, leaky buckets**, or other algorithms.

## 5. `Retry-After`: How Long to Wait and How to Parse It

`Retry-After` is a standard HTTP header allowing servers to advise clients **how long to wait** before issuing a follow-up request. On `429`, a server **may** send this header; it is **not mandatory on every `429` response**.

### Form 1 — Non-Negative Integer Seconds

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
Content-Length: 0

```

Value `120` means **delta-seconds = 120 seconds**. There are no `ms` or `s` unit suffixes. Syntactically `Retry-After: 0` requires no extra delay, though clients still need backoff/quota checks to avoid tight retry loops.

### Form 2 — Absolute Timestamp via HTTP-date

```http
HTTP/1.1 429 Too Many Requests
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
Content-Length: 0

```

Here the server guides waiting until **09:05:00 GMT**, roughly 5 minutes from `Date`. Because client and server clocks can drift, well-behaved clients consider `Date` and real conditions rather than trusting local clocks blindly. `Retry-After` does not mean the request was queued to run automatically after that time.

### `Retry-After` Can Appear on Other Statuses Too

`Retry-After` has standard meaning on several other responses, such as:

- **`503 Service Unavailable`:** Suggests wait time while service is unavailable.
- **`3xx` redirects:** May indicate minimum wait time before automatically following the redirect.
- **`413 Content Too Large`:** If the size constraint is temporary, the server may advise waiting per applicable semantics.

Hence, **do not treat the presence of `Retry-After` as proof that the status must be `429`**. Conversely, a client receiving `429` **without `Retry-After`** must still throttle retries rather than hammering the endpoint.

### `Retry-After` vs. Quota Metadata Headers

Some APIs return headers describing limits, remaining calls, and reset times, such as custom API headers `X-RateLimit-Limit` or `X-RateLimit-Remaining`:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 25
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
Cache-Control: no-store
Content-Length: 0

```

`X-RateLimit-*` headers in this example are **conventions of the illustrative API**, **not mandatory `429` fields**. They provide helpful context, yet clients must consult docs to know which units/windows apply. **`Retry-After` directly specifies suggested wait time**, whereas quota metadata might describe just one quota bucket; numbers may not align 1-to-1 when multiple rate-limit layers exist.

## 6. Comparing `408` and `429` with Other Timeout/Overload Errors

| Code or Condition | Who Is Waiting/Limiting What? | Response Strategy to Consider |
|---|---|---|
| **`408 Request Timeout`** | Server did not receive the **full request message** in time | Check connection, upload speed, and safe retries |
| **`429 Too Many Requests`** | Request **exceeded rate limit/quota** | Read `Retry-After`, throttle rate, cap concurrency |
| **`503 Service Unavailable`** | Server temporarily unable to serve, often overload/maintenance | Backoff, honor `Retry-After` if present, consider circuit breaking |
| **`504 Gateway Timeout`** | Gateway/proxy **did not receive a timely response from upstream** | Inspect upstream, latency, controlled retries |
| **`502 Bad Gateway`** | Gateway received an invalid response from upstream | Debug upstream/proxy; do not blame slow client sends |
| **`413 Content Too Large`** | Request content exceeds server size limit | Shrink body/split per API contract |
| **`431 Request Header Fields Too Large`** | Request header fields too large | Trim cookies/tokens/headers, fix config |
| **Client-side timeout/abort** | Client hit its own deadline or cancelled | May have **no HTTP response**; verify whether request executed |

### How Can a Gateway Cause Confusion?

Suppose a client sends a request to a proxy sitting in front of an app:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Application
    C->>G: POST /api/reports
    G->>A: Forward complete request
    Note over A: Worker runs slowly, no response yet
    G-->>C: 504 Gateway Timeout
    Note over C,A: Do not assume the app cancelled the job
```

If the gateway already **forwarded the complete request** to the app and **timed out waiting for the upstream response**, `504` is more accurate than `408`. If the gateway **never received the full request from the client**, `408` fits. If the gateway **proactively throttles traffic**, `429` can fire immediately without ever reaching the application.

### `504` Does Not Guarantee Work Stopped Either

Even when the client receives `504`, upstream may still be running or may already have committed changes before the gateway timed out. For side-effecting `POST` operations, **do not blindly retry**: use an idempotency key or status lookup mechanism if the API supports one.

## 7. Retries: Read Status First, Evaluate Safety Second

A **retry** sends a brand-new HTTP request after an earlier attempt failed to achieve the desired outcome. Retries can recover from transient glitches, yet they can also cause **duplicate side effects** or worsen overload.

### What Is an Idempotent Method?

HTTP defines a method as **idempotent** if the intended server-side effect of multiple identical requests **is the same as a single request**. Common methods:

| Method | Idempotent in HTTP? | Example Effect on Retry |
|---|---|---|
| **`GET`** | Yes; also a safe method | Usually safe to re-fetch a representation |
| **`HEAD`** | Yes; safe | Re-check metadata |
| **`PUT`** | Yes regarding **intended effect** | Sets resource to the same requested state, even if status differs |
| **`DELETE`** | Yes regarding **intended effect** | Resource remains deleted, even if second call returns `404` |
| **`POST`** | **Not idempotent by default** | May create extra orders, payments, or jobs |
| **`PATCH`** | Not idempotent by default | Depends on patch format and API contract |

**Idempotent does not mean unconditionally safe to retry.** A request might carry `If-Match`, a single-read body stream, an expired token, or trigger side effects outside the target resource state. Ultimately, whether a request is safe to retry depends on both client and server policies.

### When Receiving `408`

RFC 9110 notes that if a client had a request in progress, it **may repeat that request on a new connection**. To do so safely, the client must evaluate:

1. How far did the request travel in a multi-tier architecture?
2. Is the method idempotent, and can the body be replayed intact?
3. Was the old connection/stream closed, avoiding concurrent duplicate sends?
4. If `POST`, does the API support an **idempotency key** or outcome lookup before retrying?

Never treat a **client-side timeout with no response** as equivalent to **having received `408`**. With no response, the client knows less and must be more cautious.

### When Receiving `429`

Clients should prioritize **waiting per `Retry-After` if present**, and only retry within **bounded attempt counts and total deadlines**. Without wait guidance, apply sensible exponential backoff and jitter; never resend immediately, since `429` signals the server wants **reduced traffic**.

A proper retry mechanism bounds:

- **Attempt count:** Never loop infinitely.
- **Total deadline:** Do not block UIs or workers forever.
- **Maximum sleep cap:** Do not sleep for an absurd duration due to a malformed header.
- **Application-wide rate:** Coordinate across concurrent failing requests; independent per-request retries trigger a "thundering herd."
- **Business safety:** For side-effecting `POST`/`PATCH`, retry only when the API contract ensures safety or supports idempotency.

## 8. Backoff, Jitter, and Quota Coordination

### Exponential Backoff

A simple policy when **`Retry-After` is absent**:

```text
1st 429: wait roughly 1 second
2nd 429: wait roughly 2 seconds
3rd 429: wait roughly 4 seconds
4th 429: wait roughly 8 seconds
...
Cap at a maximum, e.g. 30 seconds, and stop after configured max attempts.
```

These are **illustrative parameter choices**, not a formula mandated by RFC 6585. When the server sends a valid `Retry-After`, the client should **honor that guidance** rather than shortening it to a few milliseconds.

### Jitter: Preventing Synchronized Retries

If a thousand clients hit `429` together and all sleep exactly 30 seconds, they will all **wake up together** and spike the server again. **Jitter** adds controlled randomness to retry timing. Example:

```text
baseDelay = min(maxDelay, 2^attempt * initialDelay)
retryDelay = random(0, baseDelay)
```

When `Retry-After` is present, add jitter so the client **never retries earlier than the server's minimum advised wait**. In multi-worker systems, prefer a **shared rate limiter or queue** to throttle overall call rates rather than having every worker retry blind to shared quotas.

### `429` Is Not an Invitation to "Increase Concurrency to Go Faster"

If an API allows 100 requests/minute/token, bumping concurrency from 5 to 50 parallel connections just hits `429` sooner. Instead, **schedule against the quota**: queue requests, batch if supported by the API, cache reads, cut redundant calls, and slow down polling.

For asynchronous workflows returning `202 Accepted`, **poll conservatively**. Polling every 50 ms across thousands of jobs rapidly triggers `429`, even though each individual `GET` is tiny.

## 9. Does `Expect: 100-continue` Prevent `408` or `429`?

In HTTP/1.1, clients uploading large bodies can send **`Expect: 100-continue`** to ask for preliminary server approval before transmitting the full body:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 10485760
Expect: 100-continue

```

The server may:

- Return **`100 Continue`** so the client sends the body.
- Return a **final response** such as `401`, `413`, or `429` if headers already give enough reason to reject early.
- Fail to send `100` quickly, causing the client to start sending the body after a timeout per HTTP client rules.

**`100 Continue` does not mean the request succeeded.** It is merely an interim `1xx` response. If the client subsequently uploads the body too slowly and fails to finish, the server can still time it out. Conversely, if the server determines from headers/tokens that the rate limit is exceeded, it can reject early with `429` without reading the entire body.

Do not rely on `Expect: 100-continue` as an automatic cure-all for `408`: network failures, slow upload links, or idle connections still need proper timeouts and retry controls.

## 10. Caching and `408`/`429` Responses

Not all `4xx` error responses share the same caching rules.

### `429` Has Its Own Storage Ban

RFC 6585 specifies that **`429 Too Many Requests` responses MUST NOT be stored by a cache**. An API may also send:

```http
Cache-Control: no-store
```

... to make intent explicit, yet the rule **forbidding storing `429` responses** is already baked into the status specification. This keeps an intermediary cache from storing a "rate limit exceeded" response and serving it to later requests after quota has recovered.

**Do not abuse `429` to hide access policies** or serve a shared cached error across users. Keep responses safe and scope quotas appropriately to credentials/quotas.

### `408` Is Not Reusable as a Resource Outcome

`408` **is not among the statuses cached by default via heuristic freshness** like `404` or `410`. Upon encountering `408`, clients must address why the request failed to finish sending, never using an old error response to treat a URL as "permanently timing out."

Under caching standards, whether non-default-cacheable statuses may be stored depends on explicit directives, methods, and other rules. For APIs and gateways, returning `Cache-Control: no-store` when error bodies carry per-request details or to prevent error caching is practical.

### `Cache-Control` Does Not Bypass Rate Limits

Request `Cache-Control: no-cache` **does not mean "skip the rate limiter."** It governs caches, not quota grants. Conversely, effective `GET` caching can **reduce traffic hitting the origin**, though how much quota it saves depends on where rate limiting runs: a CDN might count requests before or after cache lookup.

## 11. HTTP Versions and Connection Failures

The semantics of `408` and `429` belong to **HTTP Semantics**, yet how statuses travel and how connections are managed differ.

| Protocol | How Status Appears | Errors That Are Not HTTP Statuses |
|---|---|---|
| **HTTP/1.1** | Status line, e.g., `HTTP/1.1 408 Request Timeout` | `Connection: close` has connection-level meaning |
| **HTTP/2** | `:status` pseudo-header holding `408`/`429` | Multiplexed streams on one connection; stream reset does not mean HTTP `408` |
| **HTTP/3** | `:status` pseudo-header inside HTTP/3 frames | Uses QUIC streams; transport/stream errors do not automatically become `408` |

### If the Connection Drops, Is There Always a Status?

No. A connection can reset, close, or time out before the client receives response headers. Tools may report `ECONNRESET`, `ETIMEDOUT`, `TimeoutError`, `HttpTimeoutException`, "network error," or similar messages. **These are not HTTP status codes.**

Conversely, when a client receives `HTTP/1.1 429 Too Many Requests` or `:status = 429`, an actual HTTP response was generated and delivered to the client layer, even if reading the response body fails afterward.

### Distinguishing Request Timeout, Response Timeout, and Idle Timeout

```text
Client --(sends headers/body slowly)--> Server
                  Server exceeds wait limit receiving request -> possible 408

Client --(sends full request)--> Gateway -> Backend
                  Gateway waits too long for backend -> possible 504

Client --(sends request)--> Network ...
                  Client hits its own deadline -> possibly no HTTP status

Client --(sends rapid burst)--> Rate limiter
                  Quota exceeded -> possible 429
```

These are four distinct observable events. Never pick `408` just because server processing took long, and never pick `429` just because the system is slow.

## 12. JavaScript Fetch: HTTP `408`/`429` vs. Client-Side Timeouts

In browsers, **`fetch()` does not reject its Promise merely because the server returned `408` or `429`**. Code should inspect `response.status`. Promises reject when networking fails, requests abort, browsers block responses for CORS, or the client cancels via `AbortController`.

### Example: Safe Retry for `GET` with `Retry-After`

The snippet below **applies only to `GET`**, avoiding duplicate side effects:

```js
const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

function parseRetryAfter(headerValue, responseDate = null) {
  if (!headerValue) return null;
  const raw = headerValue.trim();

  // delta-seconds form: non-negative integer.
  if (/^\d+$/.test(raw)) {
    return Number(raw) * 1000;
  }

  // HTTP-date form; Date.parse can read valid HTTP-dates.
  const target = Date.parse(raw);
  if (!Number.isFinite(target)) return null;

  // Use server Date if available to reduce clock skew;
  // production code must also factor in Age/latency and client policy.
  const base = responseDate ? Date.parse(responseDate) : Date.now();
  if (!Number.isFinite(base)) return null;
  return Math.max(0, target - base);
}

async function getWithRateLimitRetry(url, maxAttempts = 4) {
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });

    if (response.ok) return response;

    const retryable = response.status === 429 || response.status === 408;
    if (!retryable || attempt === maxAttempts - 1) {
      throw new Error('HTTP ' + response.status);
    }

    const retryAfter = response.status === 429
      ? parseRetryAfter(
          response.headers.get('Retry-After'),
          response.headers.get('Date'))
      : null;

    // Example per-attempt cap; does not promise retries will succeed.
    // Jitter is used for backoff when no valid Retry-After is present.
    const exponentialMs = Math.min(30000, 1000 * (2 ** attempt));
    const backoffMs = Math.floor(Math.random() * exponentialMs);
    const waitMs = retryAfter === null
      ? backoffMs
      : Math.max(backoffMs, retryAfter);

    if (waitMs > 120000) {
      throw new Error('Wait time exceeds application limit');
    }
    await sleep(waitMs);
  }

  throw new Error('Exhausted retry attempts');
}
```

**Limitations of this example:** It omits a total deadline, `AbortSignal`, a shared cross-request queue, body stream handling, CORS handling, and policy-specific jitter. For date-form `Retry-After`, production systems must also account for **`Age`, network latency, and clock skew**; using `Date` here is simplified to demonstrate both syntax forms.

If an API returns `Retry-After` with `429`, the client **should not retry earlier** just because jitter produced a smaller delay. The code uses `Math.max` to avoid shortening the server's advised wait. At scale, a shared rate limiter beats independent per-request waiting.

### Example: Client Times Out Locally Without Ever Seeing `408`

```js
async function getWithClientDeadline(url) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 8000);

  try {
    const response = await fetch(url, {
      method: 'GET',
      signal: controller.signal
    });
    return { kind: 'http_response', status: response.status };
  } catch (error) {
    if (controller.signal.aborted) {
      return { kind: 'client_timeout_without_known_http_status' };
    }
    return { kind: 'network_or_policy_error', message: error.message };
  } finally {
    clearTimeout(timeoutId);
  }
}
```

When the 8-second timer aborts the request, the client **does not receive a `408` response**. The server may still be processing or may already have finished before the client aborted; outcome depends on network and architecture. If `AbortController` is used on `POST`, never assume retrying after abort is safe.

### Browsers, CORS, and Response Headers

For **cross-origin** requests, JavaScript cannot read `Retry-After` or quota headers unless the server exposes them via CORS. For example, the server may need:

```http
Access-Control-Expose-Headers: Retry-After
```

Similarly, a rejected CORS preflight `OPTIONS` can stop the browser from **sending the main request**, leaving code with only a CORS error. CORS is not a quota mechanism; clients must still handle authentication, authorization, and rate limiting per contract.

## 13. Java `HttpClient`: Status vs. `HttpTimeoutException`

Java 11+ provides `java.net.http.HttpClient`. The example below illustrates a **`GET`** request with a client-side timeout:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class RateLimitStatusExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/products"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (status == 408) {
                System.out.println("HTTP 408: server did not receive full request in time");
            } else if (status == 429) {
                String wait = response.headers()
                    .firstValue("Retry-After")
                    .orElse("(no guidance)");
                System.out.println("HTTP 429, Retry-After: " + wait);
            } else {
                System.out.println("HTTP status: " + status);
            }
        } catch (HttpTimeoutException ex) {
            // Timeout observed by HttpClient; no HTTP response to read.
            System.out.println("Java client timeout, do not assume HTTP 408");
        }
    }
}
```

Production apps must also handle other `IOException` cases, TLS errors, thread interruptions, and retry policies. `HttpTimeoutException` is a **client-side exception**, not an `HttpResponse` carrying status `408`. Also never write full access tokens, cookies, or sensitive bodies into debug logs.

## 14. Observing with `curl` and Developer Tools

`example.test` URLs are **illustrative** only. Reproducing `408`/`429` requires a **controlled test environment**; never intentionally overload production services or throttle connections against systems you do not control.

```bash
# View current HTTP response and any quota guidance headers.
curl -i https://api.example.test/api/products

# Inspect protocol, connection, and response header details.
curl -v https://api.example.test/api/products

# Enforce a total client-side deadline in curl; if expired, it's a tool error,
# not an HTTP 408 response from the server.
curl --max-time 8 -i https://api.example.test/api/products

# When testing uploads in a permitted environment, observe request/response.
curl -v --data-binary @sample.bin \
  -H 'Content-Type: application/octet-stream' \
  https://files.example.test/api/uploads
```

`curl --max-time 8` sets a **client-side deadline**. If it reports a timeout error (a `curl` exit code, not an HTTP status), never record in business logs that the server returned `408` unless you actually saw that response status.

### What to Distinguish in DevTools?

| Observation Item | When Suspecting `408` | When Suspecting `429` |
|---|---|---|
| **Request Method/URL** | Is there an upload or long/streamed request? | Which endpoint is being called too frequently? |
| **Request Headers** | `Content-Length`, `Expect`, connection metadata | `Authorization`, API key, and rate-limited headers |
| **Status** | Is there an actual `408`, or just a network error? | Is there an actual `429` and `Retry-After`? |
| **Timing** | Stalled, upload/send, wait, connection closing | Burst of many requests in a short window? |
| **Response Headers** | `Connection: close` on HTTP/1.1 (if present) | `Retry-After`, quota metadata (if present) |
| **Response Body** | HTML/JSON/empty? | Problem Details explaining quota? |
| **Initiator** | Who triggered the request? Aborted on navigation? | Polling, fetch loop, multiple tabs, or auto-retries? |
| **Gateway/CDN** | Request never reached app or wasn't fully read? | Was limit enforced at edge or origin? |

A `429` from an API gateway may not show up in application handler logs because the request was rejected **before reaching the app**. A `408` emitted by a reverse proxy might likewise never appear in backend logs. Use correlation/request IDs and multi-tier logs (redacting credentials) to pinpoint which tier emitted the status.

### Two Sequence Timelines

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: POST /upload + headers
    C->>S: Send partial body
    Note over C,S: Client slow / incomplete before server deadline
    S-->>C: 408 Request Timeout
    Note over S: HTTP/1.1 may include Connection: close
```

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Rate limiter / API
    C->>R: GET /items (many times)
    R-->>C: 200 OK (while within quota)
    C->>R: Next GET /items
    R-->>C: 429 + Retry-After: 30
    Note over C: Slow down, wait, and coordinate retry
    C->>R: GET /items after appropriate delay
    R-->>C: 200 or 429 depending on current quota
```

## 15. Server Design: Timeouts and Rate Limits Are Separate Policies

### Request Receive Timeouts

Servers/gateways should cap header/body read times to guard against hung connections or slowloris-style transfers. However, overly aggressive timeouts can break **mobile networks, large uploads, or distant clients**.

Implementation guidelines:

1. Set **deliberate** limits for header read timeout, body read timeout, and keep-alive idle timeout; keep them distinct.
2. Account for **upload sizes and real transfer speeds** before picking deadlines.
3. When returning `408`, honor the HTTP version's connection behavior; on HTTP/1.1 consider `Connection: close`.
4. Cap resources against slow header/body sends, yet do not turn slow backend processing into `408`.
5. Log request ID, whether headers/body finished arriving, connection close timestamp, and which tier generated the response.

### Rate-Limiting Policy for `429`

A server can use a **token bucket** or **sliding window** to enforce quotas. API docs should state:

- **Subject being limited:** user, organization, token, IP, endpoint, region, or a combination.
- **Time window:** requests/second, requests/minute, daily quota, or concurrency cap.
- **Response behavior:** when `429` triggers, whether `Retry-After`/quota metadata is sent, and error format used.
- **Fault tolerance:** how quotas are stored/synchronized across multiple gateways or regions.
- **Safety:** prevent quota metadata from leaking tokens or other accounts' info.

Never blindly trust a client-supplied `X-Forwarded-For` header to rate-limit by IP; only trust forwarded headers from **trusted proxies** per your architecture. Also, if an entire organization shares one quota, expose **shared limit** signals clearly so client workers do not compete and retry in a loop.

### When Should a Server Use `503` Instead of `429`?

If a client exceeded **its applied quota/rate limit**, `429` clearly describes the issue. If the service **is temporarily unable to serve traffic due to overload or maintenance**, `503` usually communicates that more accurately. Both can include `Retry-After`, yet they **do not share the same meaning**. A server may enforce multiple control layers and choose the status matching the actual cause at the responding tier.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "`408` means the client waited too long for a response." | `408` means the server **did not receive the full request message** within its wait time; waiting on upstream is typically `504`. |
| "Every timeout in `fetch` or `curl` is HTTP `408`." | Client-side timeouts may have **no HTTP response** at all. |
| "`408` and `429` are both due to server overload." | `408` involves receiving the request; `429` involves exceeding rate/quota limits. |
| "`429` means the JSON request is broken." | Malformed JSON relates to `400`; `429` is request rate limiting. |
| "Upon seeing `429`, retry immediately to get a result fast." | You must **slow down**, honor `Retry-After`, and cap retries. |
| "`429` always includes `Retry-After`." | This header is **optional**, though very helpful. |
| "`Retry-After: 60` means 60 milliseconds." | It means **60 seconds**, not milliseconds. |
| "Having `Retry-After` guarantees the request succeeds once the timer expires." | No guarantee; quotas and system load can still change. |
| "`Retry-After` appears only with `429`." | It can also appear with `503` and other statuses per HTTP semantics. |
| "Adding more parallel connections bypasses `429`." | It hits the limit even sooner and increases load. |
| "If `POST` errors out, just resend the same body." | `POST` is not idempotent by default; retrying can create duplicate transactions/jobs. |
| "`GET` is idempotent, so infinite retries are fine." | You still need caps on duration, attempts, quota, and backoff. |
| "`429` can be cached to reduce load." | RFC 6585 mandates **never storing `429` responses**. |
| "`Connection: close` must appear in HTTP/2 `408` error responses." | Connection-specific headers are not used like HTTP/1.1 in HTTP/2/3. |
| "A server always emits `408` before closing an idle socket." | It may close without the client reading any status; depends on implementation. |
| "`Expect: 100-continue` guarantees the server agreed to process the whole request." | `100 Continue` is only an interim notice, not a guarantee of final success. |
| "`429` from a gateway always appears in application logs." | The gateway can reject before the request reaches the application. |

## 17. Scenario Exercises and Answers

**Scenario 1 — Upload too slow.** Client sends `POST /upload` headers, yet after 20 seconds the server still has not received the full body and hits its receive deadline. If the server sends a response, which code fits?

**Answer:** **`408 Request Timeout`**, because the server did not receive a complete request message within its wait time. If the cause were **exceeding size**, `413` would fit instead.

**Scenario 2 — Exceeding token quota.** API allows 60 req/min/token; client sends 100 requests in 10 seconds. Server rejects the next request. Which code?

**Answer:** **`429 Too Many Requests`**. The client should throttle down, honor `Retry-After` if present, and cap retries.

**Scenario 3 — Confusing timeouts.** Java `HttpClient` throws `HttpTimeoutException` after waiting 8 seconds for a response. Can monitoring log "HTTP 408"?

**Answer:** **No.** That is a client-side timeout and no HTTP status may have been received. Categorize network/client timeouts separately.

**Scenario 4 — Gateway waiting on backend.** Client sent a complete request. Gateway waits 30 seconds for backend, gets no response, and times out. `408` or `504`?

**Answer:** Usually **`504 Gateway Timeout`**, because the gateway **failed to get a timely upstream response**, not because the client sent an incomplete request.

**Scenario 5 — `Retry-After` in seconds.** Server returns `429` with `Retry-After: 45`. How should the client interpret it?

**Answer:** Guidance to wait **45 seconds** before retrying, not 45 milliseconds. Does not guarantee the next attempt succeeds.

**Scenario 6 — `Retry-After` as HTTP-date.** Response has `Date: Sun, 29 Nov 2026 09:00:00 GMT` and `Retry-After: Sun, 29 Nov 2026 09:03:00 GMT`. What is the server's wait guidance?

**Answer:** Roughly **3 minutes** based on the provided timestamps, before accounting for latency and clock skew.

**Scenario 7 — Missing `Retry-After`.** Server returns `429` without a wait header. Should the client immediately retry 100 times?

**Answer:** **No.** Apply backoff, jitter, retry limits, and quota coordination; check API docs for policy.

**Scenario 8 — Retrying duplicates an order.** Client calls `POST /orders`, loses connectivity before receiving the response, and resends the same body. Can two orders be created?

**Answer:** **Yes.** If the first request ran, the second can create a duplicate order. Use an idempotency key or lookup mechanism per API contract; never treat an absent HTTP status as proof the request didn't run.

**Scenario 9 — Organization-wide rate limit.** Five workers share one token or org quota and all retry after `429`. Why can they still overload the service even if each backs off?

**Answer:** Because the quota is **shared**; uncoordinated workers can all retry simultaneously. Use a shared rate limiter/queue and jitter.

**Scenario 10 — Browser reports CORS.** Network tab shows `429`, yet JavaScript `fetch()` rejects and cannot read `Retry-After`. Can code just inspect `response.status`?

**Answer:** **No**, if the browser denies app access to the response. Configure CORS on error responses, expose headers where needed, and handle network/policy failures separately.

**Scenario 11 — `Expect: 100-continue`.** Client wants to upload 50 MiB, and server sees from headers that the token already exceeded quota. Must it send `100 Continue` before `429`?

**Answer:** **No.** The server can emit a final `429` early to reject without asking the client to transmit the full body.

**Scenario 12 — Cache receives `429`.** A shared cache wants to store a `429` response and serve it to other requests for 30 seconds. Is that compliant?

**Answer:** **No.** RFC 6585 mandates that `429` responses **must not be stored by caches**.

**Scenario 13 — HTTP/2 stream reset.** Client sends an HTTP/2 request and gets a stream reset before `:status` arrives. Can we assert the server returned `408`?

**Answer:** **No.** There may be no HTTP response at all; inspect stream/connection failures and gateway logs.

**Scenario 14 — Distinguishing rate limit vs. payload size.** Client sends a single 500 MiB upload where the endpoint limit is 10 MiB, well within req/min limits. Which code fits better than `429`?

**Answer:** **`413 Content Too Large`**, because the failure is **request content size**, not request frequency.

## 18. Practical Handling Checklist

When a request fails, go in order:

1. **Was an HTTP response received?** If only DNS/TLS/timeout/connection reset occurred, do not assign `408` or `429`.
2. **Read the exact status:** `408` means full request didn't arrive in time; `429` means rate/quota limit exceeded.
3. **Check URL and method:** Which request failed, and is it a side-effecting `POST`/`PATCH`?
4. **Inspect request headers/body:** `Content-Length`, `Expect`, streaming body, tokens, and request type.
5. **Inspect response headers:** `Retry-After` and quota metadata on `429`; `Connection: close` on HTTP/1.1 `408` if present.
6. **Pinpoint which tier emitted the status:** Browser, CDN, WAF, gateway, or application? Check logs/correlation IDs.
7. **Pick client action:** Wait/backoff on `429`; check request transmission/connection on `408`; never blindly retry.
8. **Protect data and state:** For writes, use idempotency or check outcomes when supported; bound both attempt count and total duration.
9. **Account for cache/CORS/HTTP version:** `429` must not be cached; browsers cannot read headers unless exposed via CORS; HTTP/2/3 use `:status`.
10. **Track separate metrics:** `408` count, `429` count, client timeouts, upstream `504`s, retry volume, and post-retry success rate are distinct signals.

**Conclusion:** `408 Request Timeout` indicates the server **did not receive the complete request in time**; `429 Too Many Requests` indicates **traffic exceeded the applied limit**. Separating their causes lets clients decide **whether to retry, how long to wait, whether to shed load, or how to fix connection streaming**, preventing duplicate operations and avoiding worsening overload.

### References

- [RFC 9110 — `408 Request Timeout`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.9): meaning of incomplete request receipt within wait time and HTTP/1.1 connection guidance.
- [RFC 6585 — `429 Too Many Requests`](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): rate limiting semantics, `Retry-After`, and cache storage prohibition.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): delta-seconds and HTTP-date formats.
- [RFC 9110 — `503 Service Unavailable`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4) and [`504 Gateway Timeout`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.5): distinguishing temporary service unavailability from gateway upstream timeouts.
- [RFC 9110 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): method implications when retrying requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): caching mechanisms, freshness, and response storage limits.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): representing structured error details in APIs.
