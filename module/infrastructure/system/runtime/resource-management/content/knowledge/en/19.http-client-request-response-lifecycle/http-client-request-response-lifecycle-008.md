# Redirects, Retries, and Bounding Network Attempts

In module **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management**, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. An HTTP client does not simply send one request and receive one response. A server may tell the client to follow another URL via a redirect; transient network errors or responses may cause the client to retry. Every re-transmission consumes time, CPU, DNS/TCP/TLS, sockets, connection pool slots, and server capacity.

Left unbounded, redirect loops can spawn infinite request chains; retry storms can multiply load when a dependency is already overloaded; multi-layer retries can cause network attempt counts to grow exponentially. Proper design separates **redirects**, **retries**, and the **total network-attempt budget**, while applying deadlines, body-replay limits, idempotency, and clear response-handling policies.

## 1. Redirects and Retries Solve Two Different Situations

A **Redirect** is an HTTP response indicating that the resource or endpoint should be accessed at a different URI. The server typically returns a 3xx status with a `Location` header. The client issues the next request to the specified URI according to the status semantics and client policy.

A **Retry** is when the client repeats an operation after a potentially transient failure, such as a connect timeout, connection reset, or a response like 429/503. Retries typically target the same logical operation, though the request may pass through different DNS, connections, or backends.

| Aspect | Redirect | Retry |
|---|---|---|
| Cause | Server returns 3xx and `Location` | Transport error or response deemed transient |
| Goal | Continue to the new URI | Re-attempt the logical operation |
| Method/body | May change depending on status and client policy | Usually needs to preserve semantics and safely replay body |
| Specific limit | Max redirect hops | Max retry count |
| Impact | Can change host, DNS, TCP, TLS, and trust boundary | Can repeat side effects and increase server load |
| Shared control | Every send consumes the attempt budget | Every send consumes the attempt budget |

A redirect is not a retry. However, each redirect hop is a new HTTP exchange and must count toward the total network attempt budget.

## 2. Common Redirect Statuses

| Status | Meaning | Method/Body Semantics to Watch |
|---|---|---|
| `301 Moved Permanently` | URI moved permanently | User agents may switch `POST` to `GET` under common compatibility behavior; do not assume the body is always preserved |
| `302 Found` | Temporary redirect | Similar to 301, `POST`-to-`GET` switching is common but needs explicit policy |
| `303 See Other` | Access result at another URI | Typically switches to `GET`; `HEAD` may remain `HEAD`; do not replay original body |
| `307 Temporary Redirect` | Temporary redirect | Must preserve method and body |
| `308 Permanent Redirect` | Permanent redirect | Must preserve method and body |

`Location` may be an absolute URI or a relative reference. The client must resolve relative URIs against the current response's URI. If `Location` is missing, malformed, or uses a disallowed scheme, do not guess the target URL.

### Redirects Can Change Origins

An origin is defined by scheme, host, and port. A redirect from `api.example.com` to `files.example.net` is cross-origin, even if both use HTTPS. Switching origins can trigger fresh DNS lookups, TCP connects, and TLS handshakes, while changing where request data is sent.

Do not automatically forward `Authorization`, `Proxy-Authorization`, cookies, or headers containing secrets to a different origin. Use domain-scoped cookie jars/client policies; strip credentials when the origin changes unless an explicit destination authentication mechanism is designed.

## 3. Redirect Policy in Java HttpClient

`java.net.http.HttpClient` provides three policies:

- `HttpClient.Redirect.NEVER`: do not follow redirects automatically.
- `HttpClient.Redirect.NORMAL`: follow redirects, except downgrades from HTTPS to HTTP.
- `HttpClient.Redirect.ALWAYS`: allow following redirects even from HTTPS to HTTP.

The builder defaults to `NEVER`. Example:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
```

Automatic policy is convenient for simple redirects where client behavior is acceptable. If the application needs exact hop limits, host allowlists, method/body control, or per-origin header filtering, use `NEVER` and handle redirects manually.

### Do Not Rely on Internal Implementation Limits

The standard `HttpClient` API provides no public builder option to configure the maximum number of redirect hops. Implementations may have internal guards, but you should not rely on a number outside the API contract. When limits are an operational or security requirement, enforce redirects at the application layer.

## 4. Redirect Loops and Overly Long Redirect Chains

A redirect loop happens when URLs cycle back on themselves:

```text
/start -> /login -> /continue -> /start -> ...
```

Loops can also result from reverse proxy configuration, HTTP/HTTPS mismatches, canonical host rules, or trailing slashes. A chain that does not repeat URLs can still grow too long and waste time/resources.

Mitigations:

- Set a finite `maxRedirects`.
- Count every redirect hop within the same logical operation.
- Maintain a set of visited URIs to detect cycles early when appropriate.
- Set a total deadline for the entire chain.
- Permit only schemes/hosts/ports allowed by policy.
- Never follow redirects to unauthorized endpoints or unexpected internal networks.
- Log status, origin, and hop count to investigate misconfigured redirects.

Do not rely solely on a global URL visited set: the same URL can legitimately be requested many times across independent requests. Scope the visited set to a specific redirect chain.

## 5. Redirects Can Allocate Additional Network Resources

Each hop may need to:

- Resolve a new hostname or look up DNS cache.
- Lease a connection from the pool or open a new TCP socket.
- Perform TCP connect and TLS handshake if needed.
- Allocate request/response headers, body buffers, and protocol state.
- Hold a connection pool slot while receiving the response.
- Close or return the response body/connection per lifecycle.

If the redirect stays on the same origin, the client can reuse an existing connection without necessarily creating a new socket. If the origin changes, the connection pool generally must provide a connection matching the new destination. Thus, hop count and new physical connections are two separate metrics.

### Redirect Bodies Must Be Handled

3xx responses can include a body. When following redirects manually, consume or close the body before continuing so the connection can be reused or released. With `BodyHandlers.ofInputStream()`, close the redirect hop's response stream in `try-with-resources`. Do not abandon the response body just because its content is unneeded.

## 6. Example of Following GET Redirects with a Hop Limit

The snippet below illustrates a simple credential-free `GET` using `NEVER` and bounded redirects. The final body returns to the caller as a string, so use it only when response size is appropriately bounded; for large payloads, use a streaming handler and close the body explicitly.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class RedirectingGet {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    HttpResponse<String> get(URI start, AttemptBudget budget)
            throws IOException, InterruptedException {
        validateTarget(start);

        URI current = start;
        while (true) {
            HttpRequest request = HttpRequest.newBuilder(current)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

            budget.acquireAttempt();
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (!isRedirect(status)) {
                return response;
            }
            String location = response.headers()
                .firstValue("Location")
                .orElseThrow(() -> new IOException("Redirect missing Location"));
            URI next;
            try {
                next = current.resolve(URI.create(location));
            } catch (IllegalArgumentException invalidLocation) {
                throw new IOException("Invalid redirect Location", invalidLocation);
            }
            validateRedirect(current, next);
            budget.recordRedirect();
            current = next;
        }
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 || status == 303
            || status == 307 || status == 308;
    }

    private static void validateTarget(URI uri) throws IOException {
        String scheme = uri.getScheme();
        if (!uri.isAbsolute() || (!"https".equalsIgnoreCase(scheme)
                && !"http".equalsIgnoreCase(scheme))) {
            throw new IOException("Only absolute HTTP(S) URIs are allowed");
        }
        if (uri.getHost() == null || uri.getUserInfo() != null) {
            throw new IOException("Invalid URI authority");
        }
    }

    private static void validateRedirect(URI from, URI to) throws IOException {
        validateTarget(to);
        String scheme = to.getScheme();
        if ("https".equalsIgnoreCase(from.getScheme())
                && "http".equalsIgnoreCase(scheme)) {
            throw new IOException("HTTPS downgrade is not allowed");
        }
    }
}
```

The example assumes `AttemptBudget` is a per-logical-operation counter shared across retries. Each `send()` consumes one attempt before sending; each redirect counts against the operation's shared limit, even if a retry restarts from the original URL. This is a credential-free `GET`; the code validates absolute URIs, schemes, and authority, but does not yet implement host/IP allowlists. For server-side fetching of user-supplied URLs, add destination validation and SSRF policies at every hop. `BodyHandlers.ofString()` can hold the whole response on the heap; production code needs size limits or streaming. A real redirect chain needs remaining timeouts derived from an overall deadline. If 3xx response bodies are handled via streaming, close the body before sending the next hop.

## 7. Redirects with POST and Request Bodies

Redirecting requests with bodies is trickier than `GET`. Method and body handling must be decided explicitly by status:

- For 301/302, many user agents convert `POST` to `GET` for historical compatibility; the API or application must understand the specific policy.
- For 303, clients typically issue `GET` to `Location` (`HEAD` may remain `HEAD`) and do not resend the original body.
- For 307/308, method and body must be preserved; the body must be recreatable to send again.

An already-consumed stream cannot be replayed without a fresh stream source or bounded copy. With an `InputStream`-based `BodyPublisher`, the supplier must be able to open a fresh stream for each subscription; the supplier must close streams per lifecycle and never reuse an exhausted stream.

### Do Not Automatically Forward Sensitive Bodies

If a redirect changes origin, resending the body can expose uploaded data to another host. Before replaying, verify the destination is permitted to receive that payload and credentials. For large uploads, redirects can force re-reading/re-serializing data, holding temp files longer and increasing disk/network I/O.

## 8. Safe Redirects and SSRF Prevention

When a server-side application fetches user-supplied URLs, redirects are a major SSRF vector. The initial URL may look valid, yet a 302 response redirects to `127.0.0.1`, a link-local metadata endpoint, a private subnet, or an internal hostname.

At every hop, you must:

- Allow only `http`/`https` as required; typically forbid HTTPS-to-HTTP downgrades.
- Validate host/port against an allowlist when business logic targets a known set of destinations.
- Resolve and validate all target IPs against network policy; account for DNS rebinding and changes between validation and connect.
- Block loopback, link-local, private, multicast, and reserved addresses unless the use case permits them.
- Re-validate after every redirect, not just on the initial URL.
- Never forward `Authorization`, `Cookie`, or secret headers to a different origin.
- Cap redirect hops, response sizes, connect/read timeouts, and overall deadlines.
- Enforce egress firewall/network policies as an additional defense layer.

Checking only the URI string is insufficient against SSRF: hostnames can resolve to internal IPs, IPv6 has varied representations, and DNS can change after validation. Apply policies at the resolver/connect layer or network egress aligned with your threat model.

## 9. Retries: When Should a Request Be Retried?

Retries help when errors are likely transient and the operation can be safely repeated. Examples:

- Connect timeouts or connection resets before receiving a response.
- Certain transient DNS errors like resolver timeout/`SERVFAIL`.
- HTTP `408 Request Timeout`.
- HTTP `429 Too Many Requests`.
- Certain 5xx responses such as `500`, `502`, `503`, `504` depending on service policy.

Do not blindly retry every exception or every 5xx status. `400`, `401`, `403`, `404`, or certificate/hostname errors generally require fixing the request, credentials, configuration, or data; immediate retries only add load.

### Transport Errors with Indeterminate Outcomes

If a connection resets after the client sent the request body but before receiving the response, the client may not know whether the server processed the operation. For a payment `POST`, the server may have committed the transaction while the response was lost. Retrying without idempotency can cause duplicate side effects.

Retry only when:

- The method/operation has idempotent semantics or the server supports an idempotency key.
- The body can be replayed identically.
- The failure falls in a potentially transient category.
- Sufficient deadline remains.
- Retry budgets and rate limits permit.

## 10. Safe Methods, Idempotent Methods, and Idempotency Keys

HTTP distinguishes **safe** and **idempotent**:

- Safe methods are defined not to request server state changes by request semantics, such as `GET`, `HEAD`, and `OPTIONS`.
- Idempotent methods have the same intended effect on the server whether executed once or multiple times, such as `PUT` and `DELETE` per HTTP semantics; safe methods are also idempotent.
- `POST` is not idempotent by default.

Idempotent does not mean identical responses or zero side logs/metrics. It describes the intended effect of the request on server state.

### Idempotency Keys for POST

For `POST` operations that need retries, the client can send a unique idempotency key per logical operation. The server must atomically store the key alongside state/results and return the recorded result when receiving the same key again.

```http
POST /payments HTTP/1.1
Idempotency-Key: 8b7f6d6a-...
Content-Type: application/json

{"account":"A-123","amount":500}
```

Do not generate a new key per retry; all attempts of the same logical operation must share the same key. The server must define scope, retention, payload mismatch behavior, and concurrency semantics for the key. Simply sending the header without server-side idempotency handling provides no guarantee.

## 11. Status Codes and Retry Policies

| Response | Common Policy | Notes |
|---|---|---|
| 408 | May retry | Only if operation is safe and deadline remains |
| 429 | May retry after waiting | Respect `Retry-After`, rate limits, and tenant budgets |
| 500 | Selective retry | May be a non-transient application error |
| 502 | Often retryable | Gateway received upstream error; verify idempotency |
| 503 | May retry after backoff | Service overloaded/maintenance; respect `Retry-After` |
| 504 | Controlled retry | Upstream timeout; operation outcome may be unknown |
| 400/401/403/404 | Usually do not retry | Fix request/credentials/route first |
| 3xx | Follow redirect policy | Counts toward redirect hops and attempt budget, not retries |

These are reference defaults, not universal rules for every API. The target service contract and business semantics determine which errors are retryable.

## 12. Retry-After

A server may send `Retry-After` in `429` or `503` responses to indicate how long the client should wait before retrying. The value may be:

- Seconds as `delta-seconds`.
- An `HTTP-date`.

Clients should parse the format properly and avoid retrying earlier than requested if the deadline permits. Cap wait times against the deadline and application maximum policy; if `Retry-After` exceeds the deadline, fail immediately instead of waiting pointlessly.

If the header is malformed, fall back to the client's backoff policy and record a metric. Do not treat `Retry-After` as a command to wait indefinitely; services require overall deadlines and retry budgets.

## 13. Exponential Backoff and Jitter

Immediate retries can cause many clients to retry simultaneously, triggering a retry storm. Exponential backoff scales wait intervals with attempt count:

\[
delay_n = \min(cap, base \times 2^n)
\]

Add random jitter to spread clients out:

\[
sleep_n \sim Uniform(0, delay_n)
\]

For example, with a 100 ms base and a 2-second cap: subsequent attempts widen their wait windows without exceeding the cap. Full jitter generally reduces retry synchronization better than every client waiting the exact same fixed interval.

### Do Not Back Off Past the Deadline

Before sleeping, compute remaining time. If the delay exceeds the remaining deadline or leaves too little time for a meaningful attempt, stop retrying. Backoff must not consume all the time the caller needs to process results.

### Do Not Block the Event Loop

With reactive/non-blocking clients, never call `Thread.sleep()` on the event loop. Use asynchronous schedulers/timers or backoff-enabled retry operators. With blocking workers, sleeping still occupies a worker thread; factor retry counts, wait durations, and executor capacity into sizing.

## 14. Bounding Network Attempts

An operation requires at least three distinct budgets:

- `maxRedirects`: maximum redirect hops.
- `maxRetries`: maximum additional retries after the initial attempt.
- `maxNetworkAttempts`: total network requests sent, including the initial request, redirect hops, and retries.

Setting a total cap prevents combined policies from multiplying sends unexpectedly. Example:

| Budget | Example Value | Meaning |
|---|---:|---|
| Max redirects | 3 | At most three `Location` follows per logical operation |
| Max retries | 2 | At most two retries on transient errors |
| Max network attempts | 6 | Total HTTP exchanges do not exceed six, including redirects and retries |
| Overall deadline | 8 seconds | The whole operation must not exceed its allotted time budget |

Values are illustrative; size them per SLOs and service contracts. Count every `send`/exchange before starting, even if it fails at DNS/connect/TLS before receiving a response. Hidden DNS resolver retries or transport retries inside libraries can push packet/socket attempts higher than HTTP exchanges; inspect client/network layers if tighter physical budgets are needed.

### Do Not Just Multiply maxRetries by maxRedirects

If every retry restarts from the original URL and reruns the redirect chain, maximum exchanges can scale by the product of both limits. A single total `maxNetworkAttempts` acts as a final guardrail ensuring budgets are respected even under complex policies.

## 15. Example of a Total Attempt Counter

A simple budget can count right before the client sends each request:

```java
final class AttemptBudget {
    private final int maxAttempts;
    private final int maxRedirects;
    private final int maxRetries;
    private int used;
    private int redirects;
    private int retries;

    AttemptBudget(int maxAttempts, int maxRedirects, int maxRetries) {
        if (maxAttempts <= 0 || maxRedirects < 0 || maxRetries < 0) {
            throw new IllegalArgumentException("Invalid network budget");
        }
        this.maxAttempts = maxAttempts;
        this.maxRedirects = maxRedirects;
        this.maxRetries = maxRetries;
    }

    void acquireAttempt() throws IOException {
        if (used >= maxAttempts) {
            throw new IOException("Network attempt budget exhausted");
        }
        used++;
    }

    void recordRedirect() throws IOException {
        if (redirects >= maxRedirects) {
            throw new IOException("Redirect budget exhausted");
        }
        redirects++;
    }

    void recordRetry() throws IOException {
        if (retries >= maxRetries) {
            throw new IOException("Retry budget exhausted");
        }
        retries++;
    }
}
```

Instantiate one budget per logical operation, such as `new AttemptBudget(6, 3, 2)`. Call `acquireAttempt()` immediately before each request send, `recordRedirect()` when deciding to follow `Location`, and `recordRetry()` before starting a retry. Share the same budget object across restarts from the original URL to bound redirects/retries across the whole operation. The example assumes a single sequential coordinator driving the operation; if multiple threads update the budget concurrently, synchronize or use atomic state.

This budget counts application-level exchanges, not every DNS query, TCP SYN retransmission, or TLS record. If the client retries internally, configure or account for that policy so hidden attempts do not bypass limits.

## 16. Combining Retries with Redirects

A logical operation may hit a redirect followed by a `503` at the new endpoint. Decide where retries start:

- **Retry from the original URL:** reruns the whole chain; cleaner semantically, yet costs extra redirect hops and exchanges.
- **Retry at the final URL:** avoids repeating redirects, though the final URL might be ephemeral or chain-state dependent.

Neither option fits every service. If retrying at the final URL, ensure the redirect target remains valid and within its lifetime; if retrying from the start, count every repeated hop against the attempt budget. In either case, never exceed total `maxNetworkAttempts` or alter method/body contrary to semantics.

## 17. Can the Request Body Be Replayed?

Retries and 307/308 redirects require resending the body. Three cases arise:

1. **Small, immutable in-memory body:** can create a new publisher from a byte array; cap size to prevent heap pressure.
2. **File-backed body:** can reopen the file and create a new stream/publisher; ensure the file still exists, remains unchanged, and each stream is closed.
3. **Live stream/socket body:** usually cannot rewind; requires quota-bounded buffering/spooling or disallowing retries for that operation.

For large uploads, spool to a task workspace with disk-byte limits, retention, and cleanup. Never buffer unbounded bodies on the heap solely to enable retries.

### Retries Must Not Mutate Body Meaning

If bodies are generated dynamically with timestamps, each retry could emit a different payload. For signed requests with timestamps/nonces or checksums, regenerate according to the contract and idempotency key. The server must recognize all attempts belong to the same logical operation.

## 18. Overall Deadline Across Redirects and Retries

Per-attempt timeouts can make the total operation drag on very long. For example, 4 attempts × 5-second timeout + 3 backoffs can exceed the request deadline many times over.

Use a monotonic deadline:

```java
import java.time.Duration;

final class Deadline {
    private final long endNanos;

    Deadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        this.endNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0;
    }
}
```

Check the deadline before every redirect, retry, backoff, or new send. Each attempt's request timeout must not exceed the remaining time. With DNS, proxy, or client APIs having uninterruptible operations, application deadlines are best-effort unless the full stack supports cancellation/deadlines.

## 19. Multi-Layer Retries Amplify Load

Suppose an HTTP client retries 3 times, a service gateway retries 2 times, and the caller retries 2 times. If each layer treats downstream calls as independent operations, request counts multiply rapidly. A minor outage turns into a retry storm.

Rules:

- Designate one primary layer responsible for retries; avoid duplicating retry policies across every layer.
- Propagate deadlines and retry budgets down the layers.
- Bound total attempts per logical operation.
- Use backoff and jitter.
- Use circuit breakers/bulkheads to stop sending when a dependency loses capacity.
- Never retry non-transient errors or non-idempotent requests.
- Monitor the retry amplification ratio: attempts per logical operation.

An open circuit breaker fails fast without issuing new network attempts. When half-open, allow only a small number of probes to test recovery; do not let all clients reconnect simultaneously.

## 20. Retry-After, Rate Limits, and Fairness

Upon receiving `429`, clients must slow down rather than speed up. Alongside `Retry-After`, use token buckets or concurrency limiters per destination/tenant. When multiple tenants share a client, do not let one tenant's retries consume the entire pool and attempt budget of other tenants.

Fairness policies may include:

- Per-destination max concurrent attempts.
- Per-tenant retry budgets.
- Global connection/handshake caps.
- Queue admission limits and queue wait deadlines.
- Retry budgets as a ratio of successful/received requests to avoid endless retries during outages.

Never queue retries unboundedly on the heap. If an operation cannot retry before its deadline, return a clear error or persist to a durable job queue per business rules.

## 21. Response Bodies and Connection Reuse During Retries

Before retrying after an HTTP response like `429`/`503`, the client must handle the response body according to the library's contract. With streaming responses, close the body or consume within limits so the connection is properly reused or closed. Do not keep response bodies open during backoff when unneeded.

If the body is too large, do not read all of it into the heap just to free the connection. Use bounded streaming discard or close the stream so the client manages the connection per implementation. Record close/eviction reasons if connections fail reuse.

When errors occur before a response arrives, there may be no body to close, yet sockets/connections still need lifecycle handling by the client/pool. Never create a new client per retry when clients and pools can be properly reused.

## 22. Observability for Redirects and Retries

Track logical operations and individual network attempts separately:

| Metric | Meaning |
|---|---|
| Logical request count | Operations requested by callers |
| Network attempt count | Total HTTP exchanges executed |
| Redirect hop count | Number of `Location` follows |
| Retry count | Repeated attempts due to transient errors |
| Attempt amplification ratio | Network attempts / logical operations |
| Redirect loop/limit exceeded | Redirect cycles or overly long chains |
| Retry budget exhausted | Stopped due to exhausting attempt budget |
| Retry reason/status | Breakdown of transport errors and HTTP statuses |
| Retry delay / `Retry-After` | Wait time before next attempt |
| Deadline exhausted | Stopped because no time remained |
| Request body replay count/bytes | Cost of re-serializing/re-spooling bodies |
| Connection reuse/new connection | Evaluating DNS/TCP/TLS churn |
| Final outcome | Success, client error, server error, timeout, cancelled |

Each attempt's log should include logical request ID, attempt index, redirect index, method, status/error category, normalized destination, and elapsed time. Never log `Authorization`, `Cookie`, sensitive bodies, or full query strings containing personal data.

### Alerts

- Sudden spike in attempt amplification ratio.
- High retry counts alongside `429`/`503`/`504`.
- Rising redirect limit exceeded or loop detections.
- Rising pool waits, new connection rates, or TLS handshake rates.
- Operations exhausting deadlines after multiple attempts.
- One destination's retries consuming a large fraction of total client capacity.

## 23. Testing Redirects and Retries

Tests should cover:

1. Single same-origin redirect hop.
2. Cross-origin redirect verifying credentials/headers are not forwarded.
3. Relative `Location` redirect.
4. Redirect loops and max hop exceeded.
5. HTTPS-to-HTTP downgrade rejected per policy.
6. `301`/`302`/`303`/`307`/`308` with `GET`, `POST`, and body replay semantics.
7. Missing/malformed `Location`.
8. Retrying `429`/`503` with `Retry-After` delta-seconds and HTTP-date.
9. Retrying transport failures before responses vs. errors after the server may have committed.
10. Deadline expiring during backoff or mid-redirect chain.
11. Exhausting total max attempts even while individual retry/redirect budgets still have quota.
12. Body streams properly closed and replayed; no connection/FD leaks.
13. Multi-layer retries and circuit breakers producing no unexpected amplification.
14. Servers returning large or slow bodies; client cleaning up response bodies per lifecycle.

Load tests should simulate partial outages, high latency, `429` bursts, cross-host redirects, and cold-start pools. Measure attempt rate, CPU, FDs, sockets, memory, p95/p99, and downstream load.

## 24. Procedure When a Client Generates Excessive Requests

1. **Measure logical requests vs. network attempts:** determine the amplification ratio.
2. **Separate redirects from retries:** how many requests come from 3xx vs. transport/status retries.
3. **Inspect destination chains:** check for redirect loops, cross-origin hops, or DNS rotation.
4. **Inspect retry reasons:** statuses, exceptions, timeout phases, and idempotency.
5. **Audit retry layers:** check whether caller, SDK, gateway, service mesh, and HTTP client are all retrying.
6. **Check deadlines:** verify attempts/backoff do not exceed the request budget.
7. **Check bodies:** see if bodies are re-serialized/spooled, oversized, or non-replayable streams.
8. **Check pools/sockets:** new connection rates, pool waits, FDs, ephemeral ports, and TLS handshakes.
9. **Reduce amplification:** lower retry budgets, add jitter, honor `Retry-After`, trip circuit breakers, and bound concurrency.
10. **Re-run load tests:** confirm network attempts are bounded and dependencies recover without traffic pileups.

Do not merely shrink `maxRetries` to fix everything. Redirect loops require fixing routing/config; stale DNS requires managing pool lifetimes; certificate errors require fixing trust; non-idempotent requests require changing semantics. Choose fixes based on root cause.

## 25. Synthesis Example: Calling an API Across Redirects and Retries

A client calls `https://api.example.com/v1/report`. The gateway returns `302` to `https://reports.example.net/v1/report`. The new endpoint occasionally returns `503` with `Retry-After: 1`. If the client auto-follows redirects, the SDK retries three times, and the gateway also retries, total network exchanges can vastly exceed caller-initiated operations.

Controlled design:

1. Use one shared HTTP client with a connection pool and redirect policy `NEVER` when tight control is required.
2. Allow redirects only to allowlisted HTTPS hosts.
3. Cap redirect hops, e.g., at most two hops for this operation.
4. Do not forward credentials/sensitive bodies to another origin unless permitted.
5. For `503`/`429`, retry within budget and honor `Retry-After`.
6. Use exponential backoff with full jitter and an overall deadline.
7. Count every `send()` toward total `maxNetworkAttempts`, including both redirects and retries.
8. Retry only idempotent operations or `POST`s with server-enforced idempotency keys.
9. Close every attempt's response body before backoff or redirecting.
10. Monitor redirect count, retry count, attempt amplification, pool wait, TLS handshakes, and final outcomes.

Example budget: an operation allows at most six network exchanges, at most two redirect hops, at most two retries, and an eight-second deadline. If the redirect chain and retries exhaust six exchanges, the client stops even if individual sub-budgets remain. Thus, no dependency failure can make an operation spawn infinite connections/requests.

## 26. Review Checklist

When reviewing HTTP client policies, verify:

1. Is redirect policy `NEVER`/`NORMAL`/`ALWAYS` or custom, and what is the rationale?
2. Is there a max redirect hop limit and loop detection?
3. Is `Location` resolved/validated by scheme, host, port, and allowlist?
4. Are HTTPS downgrades and SSRF via redirects blocked?
5. Are `Authorization`/cookie/secret headers prevented from forwarding to other origins?
6. Do `301`/`302`/`303`/`307`/`308` preserve/switch methods and bodies per proper semantics?
7. Are request bodies replayable; are files/streams reopened and closed properly?
8. Are retry statuses/exceptions selective and compatible with idempotency?
9. Are `Retry-After`, exponential backoff, and jitter honored?
10. Are both `maxRetries` and total `maxNetworkAttempts` bounded?
11. Do redirect hops and retries share the total attempt budget?
12. Does the overall deadline cover queue waits, network attempts, and backoff?
13. Are stacked retries across caller, SDK, gateway, and service mesh avoided?
14. Are response bodies consumed/closed before retries/redirects?
15. Do metrics track logical requests, attempts, redirects, retries, reasons, and amplification ratios?

## 27. Key Takeaways

- Redirects are 3xx responses pointing the client to another URI; retries repeat a logical operation after potentially transient errors.
- Statuses `301`/`302`/`303`/`307`/`308` differ in method/body semantics; `307`/`308` preserve method and body.
- Java `HttpClient` has `NEVER`, `NORMAL`, `ALWAYS`; the standard API exposes no public option to set max redirect count.
- Every redirect hop is an HTTP exchange and can incur new DNS/TCP/TLS/resource costs.
- Cross-origin redirects require allowlist checks and stripping credentials/secret headers per policy.
- Retries should apply only to transient errors and idempotent operations or those with server-side idempotency keys.
- `429`/`503` may contain `Retry-After`; combine with backoff, jitter, and deadlines.
- Separately bound `maxRedirects`, `maxRetries`, and total `maxNetworkAttempts`; count initial requests, redirects, and retries.
- Per-attempt timeouts do not replace overall deadlines; backoff also consumes the deadline.
- Request bodies must be replayable before retries/`307`/`308`; never buffer unboundedly on the heap.
- Avoid multi-layer retries, retry storms, and retrying unprotected side-effect operations.
- Monitor attempt amplification, redirect/retry reasons, connection reuse, pool waits, TLS handshakes, and final outcomes.

Redirects and retries are useful mechanisms, yet every resend consumes resources and can duplicate side effects. Separating hops, retries, and attempt budgets while controlling method/body handling, origins, idempotency, and deadlines enables HTTP clients to recover from transient faults while keeping network attempts bounded and protecting backend dependencies.
