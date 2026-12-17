# Preventing Nested Retries from Amplifying Traffic

A system receives 1,000 order creation requests per second. The API Gateway layer allows up to **3 total attempts** (one initial call and two retries), the Order service also allows up to 3 attempts, and the SDK calling the warehouse service also allows up to 3 attempts. When downstream begins to overload, each layer thinks it is "improving reliability," yet a single request can trigger **27 calls to the same target**. As downstream slows further, timeouts multiply; extra retries make recovery even harder.

This is the problem of **nested retries** and **retry amplification**. The goal is not to "turn off all retries," but to define **who owns retry authority**, **how many extra attempts are permitted**, **whether sufficient deadline, capacity, and business semantics exist to retry**, and then verify *actual* request counts rather than merely counting Java method invocations.

This lesson belongs to the **Safe Retries** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. Concepts are framed in designing reliable Java HTTP clients from URIs, headers, methods, responses, authentication, timeouts, retries, and connection management to observability and testing abnormal network conditions. Examples use Java 17, JDK `HttpClient`, Spring `RestClient`/`WebClient`, Spring Cloud OpenFeign, OkHttp, and Apache HttpClient; some configuration examples depend on library versions, so verify against your actual dependency APIs.

## 1. A retry is a new HTTP request, not a promise to "just try a little longer"

A single retry can consume:

- A connection/pool slot allocation, TCP/TLS handshake, or HTTP/2 stream.
- CPU and memory to encode the request, parse the response, authenticate, and log.
- Partner quotas, connection limits, threads, or service event-loop capacity.
- Server-side data writes if the request has side effects and is **not deduplicated**.

Distinguish key terms:

| Term | Meaning | Easily confused with |
|---|---|---|
| **Logical request** | One caller business intent, e.g., "fetch order #42" | One HTTP network attempt |
| **Attempt** | One actual try to execute the operation | A single adapter API call |
| **Retry** | An additional attempt after the initial attempt | Total attempts |
| **Max attempts = 3** | At most **1 initial + 2 retries** | "Retry three times" |
| **Max retries = 3** | Usually **1 initial + 3 retries = 4 attempts** | "Max 3 attempts" |
| **Fan-out** | One request calling multiple downstream operations | Retrying the same downstream operation |
| **Hedging** | Sending a parallel duplicate attempt to cut tail latency | Sequential retries after failure |
| **Retry budget** | Quota dedicated to extra requests, separate from primary traffic | Timeout/deadline or error budget |
| **Overall deadline** | Time limit for the *entire* intent, including retries/backoff | Read timeout of a single attempt |

Across libraries, property names like `maxAttempts`, `maxRetries`, or `maxRetryAttempts` follow different conventions. **Verify whether the initial attempt is already counted.** Just misreading "3 attempts" as "3 retries" causes every layer to send an unexpected extra round.

## 2. Why do retries across multiple layers multiply?

Suppose the call path is:

```mermaid
flowchart LR
    U["Caller<br/>1 intent"] --> G["API Gateway<br/>max 3 attempts"]
    G --> O["Order service<br/>max 3 attempts"]
    O --> S["Warehouse SDK<br/>max 3 attempts"]
    S --> W["Warehouse API"]
```

If every attempt fails in a retry-triggering way and every layer exhausts its quota, maximum calls hitting the Warehouse API:

\[
A_{\mathrm{downstream,max}}=\prod_{i=1}^{n}a_i.
\]

With three layers each having `a_i = 3`:

\[
3\times3\times3=\mathbf{27\ attempts}.
\]

This is a **configured upper bound**, not a claim that this exact request count always happens. Deadlines, error types, response timing, backoff, circuit breakers, or non-replayable bodies can keep actual attempts lower. However, during widespread outages, the probability of hitting full quotas rises sharply.

| Number of retry layers | Max 2 attempts per layer | Max 3 attempts per layer |
|---|---:|---:|
| 1 | 2 | 3 |
| 2 | 4 | 9 |
| 3 | 8 | 27 |
| 4 | 16 | 81 |
| 5 | 32 | 243 |

A config that looks harmless in isolation—"each layer only retries twice"—has **non-linear** consequences when chained.

### 2.1. Impact of fan-out

The Order service must write to three systems: Inventory, Pricing, and Shipping. If the entire operation re-executes whenever the outer request retries, all three downstreams can be called again.

\[
\text{Max total network attempts}
\;\le\;
\left(\prod_i a_i\right)\left(\prod_j f_j\right)
\]

where `a_i` is the allowed attempts at retry layers and `f_j` is the fan-out width along a path *under modeling assumptions*. In reality, parallel branches have varying policies; you cannot blindly apply a product formula to every topology. Build the **actual call graph** and calculate per downstream.

Simple example: 3 branches, 3 outer attempts, each branch having 3 inner attempts → at most `3 × 3 × 3 = 27` calls spread across three targets. If another hop also retries the whole operation, this grows further. Measuring "Order service received three requests" hides downstream pressure.

### 2.2. Amplification feedback loop under load

```mermaid
flowchart TD
    A["Downstream slow/overloaded"] --> B["Timeouts and 5xx increase"]
    B --> C["Multiple layers trigger retries"]
    C --> D["Attempts, connections,<br/>threads, CPU, and queues grow"]
    D --> E["Tail latency spikes<br/>pool saturation"]
    E --> A
    C --> F["Caller hits deadline<br/>but old attempts may still run"]
    F --> D
```

This is a positive feedback loop: **a transient error can escalate into a prolonged outage caused by the recovery mechanism itself**. If retries are also synchronized on a fixed schedule (e.g., everyone retries at exactly 1 second), downstream endures periodic "retry waves."

## 3. Quantifying pressure: use actual attempts, not Java calls

Let:

- `B`: arriving logical requests per second.
- `A`: average network attempts per logical request toward a downstream.
- `R`: additional *retry attempts* per second.

Approximate relationship:

\[
\lambda_{\mathrm{downstream}}=B\times A,\qquad
R=B(A-1).
\]

If `B=1,000 requests/s` and an outage causes every request to run all 3 attempts at two layers, the upper bound is `9,000 attempts/s`, of which `8,000` are extra requests. Adding an attempt does not mean the network instantly has capacity to send it; queues, deadlines, and backoffs can bunch traffic into bursts. Hence you must **measure both attempts and concurrency**.

Intuitively from Little's law, when average latency rises while attempt rates stay high, in-flight work tends to grow too:

\[
\text{in-flight}\approx\text{arrival rate}\times\text{latency}.
\]

For example, 2,000 attempts/s at 0.2 seconds latency means ~400 in-flight attempts; if latency climbs to 2 seconds, in-flight can reach ~4,000 unless bounded by admission control. Numbers are illustrative and depend on work-flow stability.

**Do not equate "high post-retry request success rate" with "beneficial retries."** If the system cuts visible errors from 5% to 1% while sextupling traffic and spiking p99, that policy is unsustainable during larger outages.

## 4. Inventory retries across all layers before configuring

A Java application may harbor retries in places invisible when reading only the service layer.

| Layer | Common mechanisms | What to inspect |
|---|---|---|
| **Service/controller** | `for`/`while` loops or fallback logic re-invoking methods | Total attempts and deadlines |
| **Spring Retry** | `@Retryable`, `RetryTemplate` | `maxAttempts` includes first attempt; exception filters |
| **Resilience4j Retry** | `@Retry`, decorators, or Registry | Config/name, exception/result predicates, AOP ordering |
| **Spring WebClient / Reactor** | `retry()`, `retryWhen(Retry...)` | Retry count, `timeout()` placement |
| **Spring Cloud OpenFeign** | Feign `Retryer`, `ErrorDecoder` returning `RetryableException` | Spring Cloud may default to `Retryer.NEVER_RETRY`; bean overrides |
| **OkHttp** | `retryOnConnectionFailure`, route/connection recovery | Network exchange counts and replayability |
| **Apache HttpClient 5** | Automatic retry strategy / recovery | Is auto-retry enabled, conditions, and attempt counts |
| **JDK HttpClient** | Internal recovery behaviors depending on JDK | Do not assume strictly one network attempt on every error |
| **Vendor SDKs** | Hidden retries, fallbacks, or polling inside SDK | Custom configs, version defaults |
| **API Gateway / ingress / service mesh** | Retry-on-status/reset, timeouts, outlier detection, hedging | Retries per route; can multiply all inner layers |
| **Job queues / event consumers** | Redelivery, job retries, dead-letter reprocessing | One logical task may re-run after HTTP client already retried |
| **External callers** | Mobile clients, crons, orchestration workflows | Request ID/idempotency across resends |

**Do not just grep for `retry` in code.** An HTTP library may automatically recover stale sockets or try alternate IP addresses, while the gateway defines YAML retries. Re-issuing requests via auth refresh, redirects, or load-balancer failovers may not be labeled "retry" by app teams yet still generate extra network traffic; measure from upstream to see reality.

### 4.1. Spotting "nested retries" in a Java example

```java
// ANTI-PATTERN example: each layer only sees "3 attempts".
@Retryable(maxAttempts = 3)
public OrderDto getOrder(String id) {
    return partnerClient.getOrder(id); // Underlying Retryer(3).
}
```

Assuming Spring Retry's annotation applies across proxy calls and a Feign `Retryer` allows up to 3 attempts: on eligible failure chains, the service method calls Feign **3 times**, and each Feign call can make **3 HTTP attempts** → 9 total. If an outer gateway also retries 3 times → 27.

This count climbs even further if a fallback accidentally **calls the same endpoint again** without sharing a budget or if the transport library adds extra retries.

### 4.2. Distinguishing HTTP retries, redirects, and auth refreshes

`301`/`302`/`307`/`308` redirects, resending after token refresh, or route failovers all generate new network exchanges. They do not carry identical semantics to transient-error retries, yet **all require observation**:

- `307`/`308` preserve method/body when changing URI; for POST, check auth/redirect mechanisms and origin scope.
- Token refresh issues a **separate token-grant request**; do not miscount it as an attempt against the target API, though it still loads the identity system.
- Redirecting to a different host risks leaking `Authorization`/cookies if the client or proxy is misconfigured.
- If an SDK auto-retries after refreshing a token and an outer layer also retries `401`, infinite loops can occur.

Hence a retry inventory should record **network emission type, target host, and conditions** rather than only total exception counts.

## 5. Designate one layer to own retries per call path

Effective design rule: **only one layer owns request/operation-level retries**, while remaining layers propagate errors upward without duplicating retries. "One layer" applies per **path to the same business effect**, not a mandate that the entire system have only one retry engine overall.

### 5.1. Who should own it?

The owning layer should know:

1. Whether the operation is **GET/HEAD/PUT/POST/PATCH/DELETE** and whether the contract permits replay.
2. Whether an **idempotency key** or server-side reconciliation mechanism exists.
3. Whether the request body is **replayable** or a single-use stream.
4. Whether the caller still has an **overall deadline** or cancelled.
5. Whether **retry budgets** and downstream quotas have capacity.
6. Whether `Retry-After`/rate-limit headers are present.
7. How many attempts lower layers have already made.

Typically this is the **adapter/service layer that holds business context while remaining close enough to the HTTP client to see responses**. For simple infrastructure calls, a well-designed SDK with retries can own it while upper layers skip duplicate retries. Never blindly dictate "always gateway" or "always service" regardless of the contract.

```mermaid
flowchart LR
    A["Logical operation"] --> O["Retry owner<br/>status + idempotency + budget"]
    O --> L["HTTP library<br/>no application-level retries"]
    L --> G["Gateway<br/>no retries on same operation"]
    G --> S["Partner API"]
    O -. "2nd retry attempt<br/>if permitted" .-> L
```

### 5.2. Reference policy by layer

| Component | Recommended starting policy |
|---|---|
| Controller/API Gateway | Propagate deadlines, auth, and errors; **do not auto-retry side-effecting operations** without a contract |
| Service orchestrator | Workflow-level retries only when state is known and deduplicated; never unconditionally retry entire fan-outs |
| Partner adapter | Designated retry owner for the operation; classifies HTTP/transport errors |
| HTTP transport | Recover only genuinely safe/appropriate errors; evaluate disabling hidden retries |
| Downstream service | Idempotency/deduplication, rate limits, `Retry-After`, and consistent error responses |

**Deliberate exception:** a transport might recover a stale connection before sending any bytes, while the adapter retries HTTP `503`. The two mechanisms differ, yet both must be **instrumented as real attempts**, verified not to multiply unintentionally, and guaranteed not to cause duplicate side effects. Do not turn off valuable transport recovery solely to force every metric to show `1` attempt; understand and control it instead.

### 5.3. Cross-team contract

When Order service calls Inventory through a gateway/service mesh, agree on:

- **Which operations** are retryable and which statuses/exceptions qualify.
- How max attempts are counted.
- **Who** allocates retry budgets and by which partner/route.
- How remaining deadlines are propagated or computed at each hop.
- Who generates idempotency keys, their TTL, and key scope.
- Who tracks logical-request telemetry vs. network-attempt telemetry.
- What the system must do when it cannot determine whether the server committed.

Without these agreements, every team optimizes local reliability and triggers cross-layer outages.

## 6. Choosing the right errors to retry: HTTP status vs. transport failure

Not every error is transient; nor is every transient error safe to retry.

| Situation | Retryable? | Conditions |
|---|---|---|
| GET `502`/`503`/`504` | Possibly | Bounded attempts, backoff, remaining deadline/quota |
| GET `429 Too Many Requests` | Possibly | Honor `Retry-After`/quota; do not retry early |
| GET `500` unknown cause | Needs contract/observation | May be deterministic logic bug; no blanket retry |
| `408 Request Timeout` from server | Per contract | Separate from client I/O timeouts; check if processed |
| `401` expired token | Possibly **one** controlled refresh | Separate from 5xx retries; no infinite loops |
| `403`/`404` | Usually no | Permissions, routing, nonexistent resource |
| `409`/`412` | Do not retry blindly | Conflict/optimistic concurrency; re-read state instead of overwriting newer version |
| `422` or invalid JSON schema | No | Fix request/contract |
| Transient DNS, connect timeout, reset | Possibly for replayable/safe requests | Progress uncertain; cap attempts |
| Invalid SSL certificate/hostname | No | Configuration/trust error; never disable TLS verification |
| `200` with malformed JSON body | Not by default | Data contract error, not transient overload |
| Caller cancelled or overall deadline expired | **No** | Stop generating traffic when no recipient awaits the result |

`HTTP 503` is a **response with a status**, whereas socket resets, failed TLS handshakes, and pre-response read timeouts may **lack an HTTP status**. Do not map all of them internally into `503` under one retry policy; doing so corrupts telemetry and removes the basis for retry decisions.

### 6.1. Statuses 429 and 503 with Retry-After

`Retry-After` has two common forms:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Dec 2037 10:00:00 GMT
```

`5` is seconds; the date-time uses HTTP-date syntax. If the header asks to wait **30 seconds** while the logical request only has **2 seconds** of deadline left, **do not** "clamp down to 2 seconds and retry early"; stop retrying and return an appropriate error/status for the caller to handle later. Only use a delay shorter than the server's hint when contract and policy explicitly allow; by default treat it as a floor before which you must not retry.

Headers can be missing or malformed; use a length-bounded parser checking date validity, clock skew, and deadlines. Never sleep infinitely on header numbers or use raw header values as metric labels.

## 7. Business safety: a replayable body does not replace idempotency

`GET`/`HEAD` are safe per HTTP semantics; `PUT`/`DELETE` are idempotent in intended effect; `POST`/`PATCH` are **not idempotent by default**. Still, actual retry decisions must follow the contract, authorization, conditional headers, and network state.

```mermaid
sequenceDiagram
    participant A as Retry owner
    participant P as Payment API
    A->>P: POST /payments + Idempotency-Key K
    P->>P: Record transaction successfully
    P--xA: Response lost due to reset/timeout
    Note over A: Unknown whether server committed
    A->>P: Query by K or transaction reference
    P-->>A: Transaction already exists
    Note over A: Do not send new POST with different key
```

### 7.1. When is retrying a POST allowed?

Only retry a side-effecting POST when the partner API publishes a sufficiently strong mechanism, such as:

- A stable `Idempotency-Key` for the same **business intent**, deduplicated by the server within a defined scope and window.
- A status-lookup API using a known transaction ID before resending.
- A protocol with explicit request uniqueness guarantees, conditional creates, or transaction tokens.

Even with a key, verify how different payloads under the same key are handled, the key's TTL, responses while the first request is still running, and expired-key behavior. Never set a static client-wide `Idempotency-Key`; each new business intent needs a new key, while all retries of **the same intent** must preserve the key.

### 7.2. Is the body replayable?

| Request body source | Can bytes be recreated? | Implication |
|---|---|---|
| Immutable DTO serialized via Jackson | Usually yes, with stable serialization | POST still needs deduplication |
| Business-scoped immutable `byte[]` snapshot | Yes | Manage memory/size limits |
| Snapshotted file reopened from start | Possibly | Prevent file mutation between attempts |
| Single-read `InputStream` | Usually no | Do not retry without a replayable source |
| `Flux` from hot publisher/socket | Not guaranteed | Resubscription may miss/corrupt events |
| Multipart with file modified mid-way | Same bytes not guaranteed | Do not reuse idempotency key for altered payload |

A transport with internal connection retries **cannot assert every body is always safe to resend**, especially streams the server may have partially read. Measure requests the server *actually sees*, rather than inferring from `newCall(...)` or client subscriptions.

## 8. Jittered backoff to avoid synchronized retries

Do not configure all instances to retry at exact fixed intervals like `100ms, 200ms, 400ms` without jitter. When 1,000 clients all hit `503`, they will all come back together at each step.

A popular choice is **exponential backoff with full jitter**:

\[
C_k=\min(C_{\max},C_{\mathrm{base}}\times 2^{k-1}),
\qquad
W_k\sim U(0,C_k),
\]

where `k=1` is the **first retry**, `C_base` is the base delay, and `C_max` is the ceiling. Example with `C_base=100ms`, `C_max=1,600ms`:

| Retry # | Wait ceiling `C_k` | Full-jitter delay |
|---|---:|---|
| 1 | 100 ms | Random 0–100 ms |
| 2 | 200 ms | Random 0–200 ms |
| 3 | 400 ms | Random 0–400 ms |
| 4 | 800 ms | Random 0–800 ms |
| 5 and above | Grows up to 1,600 ms max | Never exceeds configured ceiling |

**Never** use jitter to undercut `Retry-After`. When the server asks to wait at least `5s`, sampling `200ms` is not a valid reason to send early. If deadline permits, wait at least the server-requested duration plus optional policy jitter; otherwise stop.

Full jitter can sample `0ms`. If the system needs to prevent instant retries under overload, policies can set a **minimum delay** or token bucket—an operational choice to verify under load testing.

### 8.1. Backoff alone cannot fix nested retries

If 3 layers each retry three attempts, adding jitter spreads timestamps slightly, yet **the upper bound remains 27 attempts**. Backoff addresses *temporal distribution*, whereas **single ownership and retry budgets** address *volume*.

## 9. Retry budgets: capping extra cost at the system level

`maxAttempts=3` only restricts a single logical operation. Under 100,000 logical requests, that same setting can still generate **200,000 retries**. A **retry budget** caps total retry traffic per client, partner, endpoint category, or deployment region.

Example:

- Baseline traffic `B=1,000 requests/s`.
- SRE/partner allows at most `10%` extra traffic from retries under target conditions.
- Retry budget is roughly `100 retry attempts/s`, not `1,000`.
- `maxAttempts=3` is the **per-operation ceiling**; the token budget can block even the first retry once the aggregate limit is full.

```mermaid
flowchart TD
    A["HTTP attempt failed"] --> B{"Error in transient set?"}
    B -->|No| Z["Stop: return error"]
    B -->|Yes| C{"Safe operation or<br/>idempotency contract?"}
    C -->|No| Z
    C -->|Yes| D{"Total deadline remains?"}
    D -->|No| Z
    D -->|Yes| E{"Max attempts remain?"}
    E -->|No| Z
    E -->|Yes| F{"Retry token and<br/>concurrency capacity available?"}
    F -->|No| Z
    F -->|Yes| G["Wait backoff / Retry-After"]
    G --> H{"Deadline still valid,<br/>not cancelled?"}
    H -->|No| Z
    H -->|Yes| I["Send new attempt"]
```

### 9.1. Token buckets and shared limits

A token bucket refills at `r` tokens/s with capacity `b` tokens; each **retry attempt** consumes one token. Primary traffic does not consume retry tokens. When tokens run out, **fail fast/propagate the error** without building unbounded retry queues.

In Java, use a shared rate limiter or token bucket scoped per partner; never instantiate a fresh token bucket per request, as isolated buckets permit unbounded aggregate retries.

For multi-pod/multi-instance deployments:

- **Per-instance** budgets do not protect cluster totals; 20 instances each granted 100 tokens/s can emit 2,000 retries/s.
- Partition budgets according to expected capacity, use centralized coordination, or adapt dynamically to load.
- If syncing Redis/central limiters on the hot path, the limiter itself adds latency and failure modes; define fail-safe policies and local bounds.
- Do not share one retry token pool across partners with distinct SLAs/quotas where one failing partner can starve the budget of another.

### 9.2. Budgets vs. circuit breakers and bulkheads

| Mechanism | Purpose |
|---|---|
| Retry max attempts | Prevents one intent from making too many tries |
| Retry budget | Prevents all intents combined from making too many extra tries |
| Circuit breaker | Stops/reduces requests to a failing downstream based on statistical health |
| Bulkhead / concurrency limit | Bounds concurrent tasks to avoid resource exhaustion |
| Rate limiter | Caps request send rate |
| Deadline | Bounds total useful time of an operation |
| Transport timeout | Bounds wait time for a single I/O phase |
| Load shedding | Rejects excess work when overloaded |

They complement each other and **do not replace one another**. A circuit breaker sheds load during sustained outages, while a retry budget curbs load immediately as failure rates rise. A bulkhead prevents thread/connection exhaustion but does not decide whether a POST may be resent.

## 10. End-to-end deadlines: every layer must know remaining time

Suppose your application API has a **2-second** SLO. If the gateway grants 2 seconds, Order service grants 2 seconds *per attempt*, and the SDK sets a 5-second read timeout, the logical operation has lost its time bound.

A sound policy starts with the **caller's deadline** and computes remaining time using a monotonic clock within each process:

\[
D_{\mathrm{remain}}=D_{\mathrm{deadline}}-t_{\mathrm{now}}.
\]

Before each attempt:

1. Check whether the caller cancelled or was interrupted.
2. Compute remaining time **after** queueing/waiting for a connection.
3. If `Retry-After` or backoff exceeds remaining budget (minus minimum execution margin), **do not resend**.
4. Cap the attempt's timeout by remaining time and transport limits.
5. Never let retries continue running in the background once the caller is no longer waiting.

### 10.1. Timeout placement matters greatly

Reactor example:

```java
// Deadline placed AFTER retryWhen covers all retries + backoff:
Mono<OrderDto> operation = client.get()
    .uri("/v1/orders/{id}", id)
    .retrieve()
    .bodyToMono(OrderDto.class)
    .retryWhen(retryPolicy)
    .timeout(Duration.ofSeconds(2));
```

If `timeout(Duration.ofSeconds(2))` sits **before** `retryWhen`, an attempt's timeout signal can trigger a retry and push the total logical operation past 2 seconds. In real configs, also configure connect/read timeouts at the connector; reactive `timeout` does not instantly halt all sockets or server-side effects.

### 10.2. Deadlines across services

Hops can pass "remaining time" or an absolute deadline via an **agreed internal header**, keeping in mind:

- Host clocks can drift; absolute timestamps need clear time-sync/clock-skew conventions.
- Headers from external Internet clients are **untrusted input**; validate and clamp upper/lower bounds.
- Never let downstream "add an extra 5 seconds" per hop when upstream only has 1 second left.
- Do not treat a custom header as a universal HTTP standard; it is a **private inter-service contract**.
- On caller cancellation, propagate cancellation where transport/framework supports it; never guarantee downstream rollback.

## 11. Java 17: single retry owner for GET using JDK HttpClient

The example below permits retries **only for GET**; it exposes no generic API that could accidentally retry POST. It enforces 3 **total attempts**, an **overall budget**, distinguishes HTTP statuses from I/O errors, honors valid `Retry-After`, and takes a shared **retry permit provider** (e.g., partner token bucket).

`SafeGetRetrier` is structurally complete as an illustration, not a drop-in replacement for production clients with metrics, tracing, body size limits, or TLS/mTLS.

```java
import java.io.EOFException;
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;

public final class SafeGetRetrier {
    private static final int MAX_ATTEMPTS = 3;
    private final HttpClient http;
    private final Duration totalBudget;
    private final BooleanSupplier retryPermit;

    public SafeGetRetrier(
            HttpClient http, Duration totalBudget,
            BooleanSupplier retryPermit) {
        if (http == null || retryPermit == null ||
                totalBudget == null || totalBudget.isZero() ||
                totalBudget.isNegative() ||
                totalBudget.compareTo(Duration.ofMinutes(1)) > 0) {
            throw new IllegalArgumentException("Invalid retry configuration");
        }
        this.http = http;
        this.totalBudget = totalBudget;
        this.retryPermit = retryPermit;
    }

    public HttpResponse<String> get(URI approvedUri)
            throws IOException, InterruptedException {
        // URI must be built/allowlisted at the partner adapter.
        long deadline = System.nanoTime() + totalBudget.toNanos();
        HttpResponse<String> lastResponse = null;
        IOException lastIoError = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Caller interrupted");
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("Logical GET deadline exceeded");
            }
            if (attempt > 1 && !retryPermit.getAsBoolean()) {
                if (lastResponse != null) return lastResponse;
                throw lastIoError;
            }

            remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("Logical GET deadline exceeded");
            }
            HttpRequest request = HttpRequest.newBuilder(approvedUri)
                .timeout(Duration.ofNanos(remaining))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = http.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
                lastResponse = response;
                lastIoError = null;

                if (!retryableStatus(response.statusCode())
                        || attempt == MAX_ATTEMPTS) {
                    return response; // Caller still sees 429/503 if attempts exhaust.
                }

                Duration wait = retryDelay(
                    response.headers().firstValue("Retry-After"),
                    attempt);
                if (wait == null || !sleepIfWithinDeadline(wait, deadline)) {
                    return response; // Do not retry earlier than Retry-After.
                }
            } catch (IOException ex) {
                lastResponse = null;
                lastIoError = ex;
                if (!retryableTransportError(ex)
                        || attempt == MAX_ATTEMPTS) {
                    throw ex;
                }
                if (!sleepIfWithinDeadline(jitter(attempt), deadline)) {
                    throw ex;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static boolean retryableStatus(int code) {
        return code == 429 || code == 502 ||
            code == 503 || code == 504;
    }

    private static boolean retryableTransportError(IOException ex) {
        // Do not blanket-retry all IOExceptions, especially SSL/TLS errors.
        return ex instanceof HttpTimeoutException ||
            ex instanceof ConnectException ||
            ex instanceof SocketException ||
            ex instanceof EOFException;
    }

    private static Duration retryDelay(
            Optional<String> retryAfter, int attempt) {
        if (retryAfter.isEmpty()) {
            return jitter(attempt);
        }
        String raw = retryAfter.get().trim();
        if (raw.length() > 128) return null;

        try {
            long seconds = Long.parseLong(raw);
            return seconds < 0 ? null : Duration.ofSeconds(seconds);
        } catch (NumberFormatException ignored) {
            // Try HTTP-date format below.
        }
        try {
            Instant target = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
            Duration until = Duration.between(Instant.now(), target);
            return until.isNegative() ? Duration.ZERO : until;
        } catch (DateTimeException ignored) {
            // Malformed header: do not retry instead of retrying too early.
            return null;
        }
    }

    private static Duration jitter(int attempt) {
        long capMillis = 100L << Math.min(attempt - 1, 4);
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMillis + 1));
    }

    private static boolean sleepIfWithinDeadline(
            Duration wait, long deadline) throws InterruptedException {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0 ||
                wait.compareTo(Duration.ofNanos(remaining)) >= 0) {
            return false;
        }
        TimeUnit.NANOSECONDS.sleep(wait.toNanos());
        return true;
    }
}
```

### 11.1. Usage with a shared retry permit

```java
HttpClient sharedHttp = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(1))
    .build();

// retryBudget is a partner-scoped retry coordinator.
// tryAcquire() must be thread-safe and only issue tokens for retries.
SafeGetRetrier retrier = new SafeGetRetrier(
    sharedHttp,
    Duration.ofSeconds(3),
    () -> retryBudget.tryAcquire());

HttpResponse<String> response = retrier.get(
    URI.create("https://api.partner.example/v1/orders/42"));

if (response.statusCode() != 200) {
    throw new IllegalStateException(
        "Partner HTTP " + response.statusCode());
}
// Parse/validate JSON per contract; never buffer unbounded bodies.
```

`retryBudget` is an application-provided abstraction, **not a built-in JDK API**. This snippet lives inside a Java method/class with existing context; never create a new bucket inside `get`. In production, construct URIs from validated base URLs to prevent SSRF.

### 11.2. Why does this example prevent amplification?

- **Single retry loop** for GET inside the adapter; upper layers do not wrap this call in unconditional retries.
- `MAX_ATTEMPTS=3` is **total**, not three retries beyond the first.
- **Retry budget** is checked only when an extra attempt is about to occur; out of tokens returns the last error response or throws the observed I/O exception.
- **Overall deadline** bounds both network attempts and backoff; if `Retry-After` exceeds remaining budget, never retries early.
- HTTP `429`/`503` errors return as `HttpResponse` when policy stops; callers **must inspect status** rather than treating any returned object as success.
- `IOException` is selectively classified; never retries TLS handshake configuration errors arbitrarily.
- `InterruptedException` **propagates upward**, letting callers halt immediately without issuing more attempts.

### 11.3. Limitations of the example

`HttpResponse.BodyHandlers.ofString` buffers large responses; production needs body size caps, streaming, and cleanup. Specific `HttpClient`/JDK versions or proxies may perform internal recovery before the loop observes them; measure actual network attempts. `Retry-After` logic uses the wall clock for HTTP-date and monotonic clock for deadlines, so clock skew must be considered. A simple `BooleanSupplier` does not manage distributed budgets, partner priorities, or metrics.

In multi-hop architectures, capping `MAX_ATTEMPTS` in this class **does not stop** gateways or callers from retrying the entire method; **single ownership** across the whole path is still required.

## 12. Spring WebClient: avoiding double retries in Reactor

In Reactor, `retryWhen` can re-subscribe upstream and send a **new HTTP request**. If the method is also wrapped by `@Retryable` or Resilience4j `@Retry`, both mechanisms multiply attempts.

### 12.1. Anti-pattern example

```java
// ANTI-PATTERN: Spring Retry 3 attempts + Reactor 2 retries.
@Retryable(maxAttempts = 3)
public OrderDto load(String id) {
    return webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100)))
        .block();
}
```

If both retry layers apply and every attempt fails eligibly, `3 × (1+2) = 9` HTTP requests are possible. In true reactive WebFlux, Spring Retry's `@Retryable` on a **publisher-returning** method may only wrap creating the `Mono` rather than subscribing and handling error signals; inspect proxies/aspects/versions. The snippet above deliberately uses `block()` at an **imperative boundary** to show retry nesting—**never** drop it onto an event loop.

### 12.2. Single retry owner in a reactive chain

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<OrderDto> getOrderWithSingleRetry(
        WebClient client, String id) {
    Retry policy = Retry.backoff(2, Duration.ofMillis(150))
        .maxBackoff(Duration.ofMillis(600))
        .jitter(0.5)
        .filter(error -> {
            if (!(error instanceof WebClientResponseException ex)) {
                return false;
            }
            int code = ex.getStatusCode().value();
            // Illustrates retrying 502/504 only. 429/503 need a policy
            // honoring Retry-After and are excluded from this sample.
            return code == 502 || code == 504;
        });

    return client.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .retryWhen(policy)              // Single retry operator.
        .timeout(Duration.ofSeconds(2)); // Overall deadline after retries.
}
```

Here `Retry.backoff(2, ...)` means **at most 2 retries after the initial attempt**, making 3 HTTP attempts. The example deliberately excludes `429`/`503` because it does not parse `Retry-After`; production can add an explicit header-parsing and remaining-deadline policy.

**Note:** This method does not implement a retry budget shared across multiple subscriptions, does not handle circuit breakers/bulkheads, and has no built-in knowledge of downstream limits. To use it as a production policy, integrate a token budget (or a shared admission control mechanism) and instrument attempt counts.

### 12.3. Ordering of circuit breaker, retry, and timeout

`Retry`, `CircuitBreaker`, `Bulkhead`, and `Timeout` do not commute. For example:

- Retry **outside** the circuit breaker: each attempt can be recorded by the circuit breaker, depending on how the decorators are applied.
- Circuit breaker **outside** retry: can observe a single logical operation rather than individual attempts.
- A timeout after `retryWhen` bounds the **entire chain**; a timeout before `retryWhen` easily becomes a *per-attempt* timeout.
- A fallback that calls the downstream via another path **is still a network attempt** and must count toward the budget.

Do not infer ordering solely from annotation line order when using Spring AOP: aspect/config ordering, library versions, and imperative vs. reactive code all need verification. Establish the actual ordering with tests and telemetry.

## 13. Spring Cloud OpenFeign and underlying automatic retries

In Spring Cloud OpenFeign, you can register a `Retryer` bean per client:

```java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class PartnerFeignConfiguration {
    @Bean
    Retryer partnerRetryer() {
        // Disable Feign retries at this layer when the adapter/service
        // is designated as the owner of application-level retries.
        return Retryer.NEVER_RETRY;
    }
}
```

Across many versions, Spring Cloud OpenFeign provides `Retryer.NEVER_RETRY` by default, unlike Feign core in some setups. Do not rely on memory regarding defaults: **verify the active bean, dependencies, and properties**. If a client intentionally delegates retry ownership to Feign, upper layers must **not** also place `@Retryable` on the same operation, except in explicitly designed and tested cross-layer budget exceptions.

### 13.1. ErrorDecoder does not grant retry permission on its own

`feign.codec.ErrorDecoder` translates HTTP errors into exceptions. It can produce a `RetryableException` under certain policies, yet **whether an actual retry happens** still depends on the `Retryer` and the contract. Do not let a decoder return a retryable exception for all `5xx` responses and cause Feign to retry a payment POST.

For `429`/`503` with `Retry-After`, the decoder should preserve the status/headers and let the deadline-aware retry owner decide; do not sleep inside the decoder and do not write a new retry loop inside `decode(...)`.

### 13.2. OkHttp: connection recovery must be counted too

```java
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
    .retryOnConnectionFailure(false)
    .build();
```

The setting above can be useful when a team wants to enforce "retries only in the adapter." **However**, it also disables some of OkHttp's safe connection/route recovery mechanisms, which can increase errors from stale connections or multi-IP failovers. Do not treat this configuration as a universal default for every service. The decision should be based on request type, tests of actual attempt counts, transport behavior, and availability trade-offs.

If you keep `retryOnConnectionFailure(true)`, document it in your retry inventory. It is not equivalent to an HTTP `503` retry policy, and its behavior can vary across OkHttp versions, HTTP methods, and request bodies.

### 13.3. Apache HttpClient 5

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apacheClient = HttpClients.custom()
    .disableAutomaticRetries()
    .build();
```

`disableAutomaticRetries()` disables Apache HC5's built-in automatic retries in versions supporting this API; it **does not disable** retries in Resilience4j, gateways, or callers. If Spring `RestClient`/`RestTemplate` is using a different Apache client auto-configured by Boot, modifying an `apacheClient` bean without wiring the request factory properly **has no effect** on the actual request path.

Never disable a recovery mechanism without measuring the trade-off. For transports, distinguish **automatic network exchange retries** from **status-based application-level retries**, and account for both in load tests.

### 13.4. JDK HttpClient and partner SDKs

`java.net.http.HttpClient` can recover from certain connection scenarios at the implementation layer. System properties and internal retry mechanisms can vary by JDK version; do not assume every `client.send(...)` call corresponds to exactly one HTTP network attempt.

A partner SDK may enable default retries even when the application never uses `@Retryable`. Read the configuration documentation for the actual SDK/HTTP transport and verify with a stub under specific failures. If an SDK does not expose retry controls, upper layers may need to **reduce or remove additional retries** and adjust deadlines/budgets to compensate.

## 14. Gateway, service mesh, and orchestration: where amplification is often missed

At ingress/gateway/service mesh layers, retries are often configured by route, status code, connection error, or response timeout. Java developers may not even see these rules inside a microservice's repository.

```mermaid
sequenceDiagram
    participant C as Caller
    participant G as Gateway (3 attempts)
    participant O as Order service (3 attempts)
    participant W as Warehouse SDK (3 attempts)
    C->>G: One logical request
    loop Up to 3 gateway attempts
        G->>O: Attempt to call Order
        loop Up to 3 service attempts
            O->>W: Attempt to call Warehouse
            loop Up to 3 SDK attempts
                W--xO: Network / 503
            end
        end
        O--xG: Operation failed
    end
    G-->>C: Eventually fails
    Note over C,W: Up to 27 calls<br/>to Warehouse API
```

### 14.1. A service mesh may not know business context

The gateway sees `POST` and `503`, but does not know whether the server created the order before the response dropped. A mesh policy retrying "all 5xx" can duplicate operations; even for GETs, load surges can accelerate overload.

Coordinate with the platform team:

- Disable gateway/mesh retries on side-effecting routes unless explicit guarantees exist.
- For GET routes, if the gateway retries, consider **not retrying the same endpoint again in the application**.
- Propagate deadlines and cancellation; bound attempts across every hop.
- Use circuit breakers/rate limiters to shed load instead of multiplying requests.
- Emit retry metrics at **both gateway and application**, correlated to diagnose amplification.

### 14.2. Workflow/event consumers can replay the entire job

A job sends a POST, succeeds, and loses the response; the consumer reports failure and the queue redelivers the job. If the job also retries HTTP 3 times while the queue redelivers 5 times, total POSTs can become huge. **Message redelivery must also be counted as a form of business retry**, even though it happens outside the HTTP client.

To stay safe, design outboxes/inboxes, idempotent consumers, or business operation IDs, and reconcile by operation ID across deliveries.

## 15. Observability: logical requests, attempts, and amplification ratio

Logging `"getOrder failed"` once per method call will not expose SDK/gateway multi-retries. Measure at two levels:

| Metric | Meaning |
|---|---|
| `logical_requests_total` | Original business intents; does not increment on retries of the same intent |
| `http_client_attempts_total` | HTTP attempts proactively initiated by the application |
| `http_transport_exchanges_total` (if available) | Actual network exchanges reported by transport |
| `retry_attempts_total` | Additional attempts sent by the retry owner |
| `retry_denied_total` | Attempts blocked by budget, deadline, cancellation, or policy |
| `retry_recovered_total` | Logical requests succeeding after at least one failed attempt |
| `retry_exhausted_total` | Logical requests that ran out of max attempts |
| `retry_delay_seconds` | Distribution of backoff / `Retry-After` waits |
| `inflight_requests` / `pool_pending` | Connection/thread contention and queue pressure |
| `downstream_status_total` | Actual HTTP statuses `429`/`503`..., separated from transport failures |

Simple **amplification ratio**:

\[
\mathrm{Amplification}
=\frac{\text{HTTP network attempts to a target}}
{\text{initial logical operations calling that target}}.
\]

If one million logical GETs generate 1.2 million network attempts, the ratio is `1.2`; 200,000 attempts were additional. With fan-out, compute ratios **per downstream/operation** rather than dividing total network attempts across all partners by top-level API requests; a `3` in a three-downstream system is not necessarily a retry.

### 15.1. Distinguishing attempts across layers

```text
logical_operation_id=order-lookup-intent-42
partner=warehouse
http_method=GET
route=/v1/orders/{id}
retry_owner=order-adapter
logical_attempt=2
retry_reason=http_503
retry_permit_granted=true
http_status=503
remaining_deadline_ms=850
transport_exchanges=unknown
trace_id=<trace-id>
```

These fields are **illustrative internal telemetry**, not metrics automatically provided by Spring/Feign. Only populate `transport_exchanges` when instrumentation actually has the data; never default it to `logical_attempt`. Avoid order IDs, tokens, sensitive query strings, or raw request bodies as high-cardinality metric labels.

### 15.2. Alerts on critical symptoms

- Amplification ratio rising rapidly alongside downstream `503`/`429`.
- Retry budget continuously exhausted while primary load keeps climbing.
- `retry_recovered_total` low while `retry_attempts_total` high: retries burn resources without rescuing requests.
- `pending acquire` rising alongside retries: pool saturation caused by extra traffic.
- High p99 latency from multiple attempts and backoffs stacking inside the same deadline.
- Downstream error rate spiking after synchronized retry waves.
- Duplicate transactions increasing after POST timeouts.

Systems with fallbacks/hedging may need separate metrics for hedged attempts and duplicate suppression rather than lumping everything into retry for prettier reports.

## 16. Testing actual attempt counts with an HTTP stub

Retry tests must verify not only "eventually returns `200`," but also **exactly how many real requests were sent**, **when it stops**, **whether business keys stay intact**, and **whether another layer accidentally retries**.

### 16.1. Testing JDK HttpClient retrier with MockWebServer

Example using JUnit 5, OkHttp MockWebServer (`okhttp3.mockwebserver`), and `SafeGetRetrier` from section 11:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class SafeGetRetrierTest {
    @Test
    void exactlyThreeAttemptsForTwo503Then200() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(503));
        server.enqueue(new MockResponse().setResponseCode(503));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"42\"}"));
        server.start();

        try {
            SafeGetRetrier retrier = new SafeGetRetrier(
                HttpClient.newHttpClient(),
                Duration.ofSeconds(3),
                () -> true); // Test grants unlimited permits, max attempts=3 still holds.

            var response = retrier.get(server.url("/v1/orders/42").uri());

            assertEquals(200, response.statusCode());
            assertEquals(3, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void doesNotRetryBeforeLongRetryAfter() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(429)
            .addHeader("Retry-After", "30"));
        server.start();

        try {
            SafeGetRetrier retrier = new SafeGetRetrier(
                HttpClient.newHttpClient(),
                Duration.ofSeconds(2),
                () -> true);

            var response = retrier.get(server.url("/limited").uri());

            assertEquals(429, response.statusCode());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

These two tests verify network request counts and `Retry-After` limits against real requests. For jitter-dependent timing tests, use generous deadlines and avoid millisecond-exact assertions; to test timing policies deterministically, extract `Clock`, random supplier, and sleeper into controllable dependencies.

### 16.2. Test simulating attempt multiplication from two nested layers

This unit test intentionally demonstrates an **anti-pattern**; do not copy it into production:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class NestedRetryAmplificationTest {
    private static void repeatUpTo(int maxAttempts, Runnable operation) {
        RuntimeException last = null;
        for (int i = 0; i < maxAttempts; i++) {
            try {
                operation.run();
                return;
            } catch (RuntimeException ex) {
                last = ex;
            }
        }
        throw last;
    }

    @Test
    void twoLayersOfThreeAttemptsBecomeNineCalls() {
        AtomicInteger networkAttempts = new AtomicInteger();

        assertThrows(IllegalStateException.class, () ->
            repeatUpTo(3, () ->
                repeatUpTo(3, () -> {
                    networkAttempts.incrementAndGet();
                    throw new IllegalStateException("503 simulated");
                })));

        assertEquals(9, networkAttempts.get());
    }
}
```

Here inner retry allows 3 attempts and outer retry allows 3 attempts, producing `9` when all fail. The lesson is that multiplication **emerges directly from call structure**, not merely mathematical theory. Production must have one owner and never write a `repeatUpTo` helper catching every `RuntimeException` like this anti-pattern.

### 16.3. Testing an exhausted retry budget

With `SafeGetRetrier`, use a `BooleanSupplier` allowing one retry then denying further ones. Add this method to `SafeGetRetrierTest` along with section 16.1's imports and `java.util.concurrent.atomic.AtomicInteger`:

```java
@Test
void budgetDeniesThirdAttemptEvenWhenMaxAllowsIt() throws Exception {
    MockWebServer server = new MockWebServer();
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(200));
    server.start();

    try {
        AtomicInteger permitChecks = new AtomicInteger();
        SafeGetRetrier retrier = new SafeGetRetrier(
            HttpClient.newHttpClient(),
            Duration.ofSeconds(3),
            () -> permitChecks.getAndIncrement() == 0);

        var response = retrier.get(server.url("/v1/orders/42").uri());

        assertEquals(503, response.statusCode());
        assertEquals(2, server.getRequestCount());
        assertEquals(2, permitChecks.get());
    } finally {
        server.shutdown();
    }
}
```

This pattern checks **ordering**: only ask for a retry permit when a new attempt is needed. The first call consumes no token; the second is granted; the third is denied despite `MAX_ATTEMPTS=3`. In real applications, token budgets must be thread-safe, shared at the right scope, and never reset per logical request.

### 16.4. Test matrix applicable to every HTTP client

| Scenario | Required assertions |
|---|---|
| GET `503`, `503`, `200` | Max 3 attempts and final result `200` |
| GET `503` repeated > max attempts | Stops at exact total attempts, no infinite loop |
| GET `429` + `Retry-After: 30`, 2s deadline | Does not retry early, only one attempt |
| GET `503` + distant HTTP-date | Does not override deadline to sleep excessively |
| Budget empty after initial attempt | No retry emitted even when max attempts remain |
| Caller cancelled | No further requests sent, transport/workers cleaned up |
| TLS hostname/certificate error | Does not retry and does not disable TLS validation |
| `200` invalid JSON schema | Not treated as `503` and retried endlessly |
| POST after server commit loses response | No duplicate transaction; key retained/reconciled |
| PUT `If-Match` gets `412` | Does not strip precondition and retry |
| Single-read body upload | Does not resend consumed stream |
| Gateway + SDK + application retries | Count attempts **on the server**, not just method calls |
| Hidden HTTP client recovery | Network exchanges may differ from adapter attempts; measure |
| Many callers hit `503` simultaneously | Token bucket caps aggregate retries |
| Fan-out across multiple downstreams | Per-partner budget; normal fan-out not miscounted |
| Slow downstream + full pool | Deadlines/acquire timeouts and bulkheads stop unbounded queues |
| Retry + circuit breaker | Verify actual ordering and backend call counts |
| Fallback calling endpoint again | Also consumes attempts/budget |
| Queue redelivery after HTTP timeout | Same operation ID, no new side effect created |
| Load test after idle period | Stale connections do not trigger retry storms |

MockWebServer works well for verifying HTTP request counts and statuses over loopback; testing mid-body resets, TLS, proxies, service mesh retries, or LB idle timeouts requires HTTP/HTTPS stubs/fault injection with **real transports** and deployment-like configurations.

## 17. Incident response playbook for a "retry storm"

When downstream reports rising `503`s and CPU/connection pools exhaust, proceed in order:

1. **Stop amplification first.** Adjust retry configs at gateway/service/SDK per approved safe plans, cap attempts, and/or enable circuit breakers/load shedding. Never raise max attempts to "save success rate."
2. **Measure logical vs. network attempts.** Compute amplification ratios by partner, route, and time window; do not mistake three fan-out downstreams for three retries.
3. **Map the call graph.** Document every retry location, including transport, SDK, gateway, service mesh, job redelivery, and fallbacks.
4. **Assign a retry owner.** Choose the layer possessing full contracts, deadlines, and idempotency; disable/cap remaining application-level retries.
5. **Classify real failures.** Separate HTTP `429`/`503`, resets, connect timeouts, TLS, corrupted JSON, and caller cancellations.
6. **Check budgets and quotas.** Establish aggregate per-partner retry caps, concurrency limits, pending acquire limits, and rate limits.
7. **Tune backoff.** Add jitter to avoid synchronized waves; honor `Retry-After`, deadlines, and cancellation.
8. **Audit side effects.** Reconcile POST/PATCH calls with unknown outcomes, searching for duplicate business operations.
9. **Test with stubs/fault injection.** Assert real attempt counts and actual committed transactions, checking hidden network recovery too.
10. **Roll out observably.** Monitor error rate, p95/p99, retries per logical operation, retry budget exhaustion, pool saturation, and partner costs; keep rollback ready.

**Never fix an outage by turning up retries aggressively across all layers.** Doing so may temporarily polish a local success metric while weakening the entire system.

## 18. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Every layer independently sets `maxAttempts=3` | Attempts multiply 3×3×3 | Designate one retry owner per call path |
| Confusing `maxRetries` with `maxAttempts` | One unexpected extra attempt per layer | Document total vs. additional attempts explicitly |
| Counting retries only in service, ignoring gateway/SDK | Artificially low amplification ratio | Instrument at server/gateway and HTTP stack |
| Retrying all HTTP `5xx` | Retries deterministic bugs and side-effecting POSTs | Allowlist transient statuses per contract |
| Retrying `429` after 200ms jitter despite `Retry-After: 30` | Violates rate limits, gets blocked longer | Wait fully or stop if deadline forbids |
| Placing timeout **before** `retryWhen` thinking it is total | Logical requests breach SLO multiple times | Wrap retry/backoff in an overall deadline |
| No aggregate retry budget | Heavy load spawns vast attempts despite per-request caps | Partner-scoped token budget, concurrency caps |
| Creating a separate token bucket per request | Aggregate budget is effectively unbounded | Use shared/cluster-aware admission control |
| Retrying POST just because JSON can re-serialize | Duplicate orders/payments | Server-supported idempotency key or reconciliation |
| Generating a new idempotency key after timeout | Loses deduplication for the same intent | Preserve key across every attempt of a business operation |
| Swallowing `InterruptedException` and retrying | Keeps sending traffic after caller cancelled | Propagate/restore flag and stop |
| Using unfiltered `retry()` in WebClient | Retries auth/schema/validation failures | Explicit status/exception predicate and deadline |
| Letting both decoder and Feign Retryer be "smart" | Hidden retries hard to trace | Define clear responsibility, configure per client |
| Disabling all transport recovery without evaluation | Increases stale-connection/route errors | Measure and pick suitable recovery level |
| Hedging without counting extra attempts | Tail-latency spikes cause load bursts | Share budget across retries and hedges if needed |
| Fallbacks re-calling same API uncounted | Silent amplification | Count all network exchanges |
| Logging raw request URLs/tokens to debug retries | Leaks PII/credentials, high metric cardinality | Route templates, redaction, safe IDs |
| Testing only "succeeded after retry" | Unknown whether 2 or 20 requests went out | Assert server-side request counts and timings |

## 19. Reasoning exercises

**Scenario 1.** Gateway max 2 attempts, service max 3, SDK max 4. During an outage, at most how many network attempts reach the target if no deadline/budget stops them?

**Answer:** `2 × 3 × 4 = 24`. This is the upper bound assuming all retry conditions trigger and every attempt has time to execute. Not `2+3+4=9`.

**Scenario 2.** 1,000 logical GET/s, each GET max 3 attempts. The team plans a retry budget of 10% of baseline traffic. What is the max retries/s budget?

**Answer:** Roughly `100 additional attempts/s` under the stated traffic and policy; `maxAttempts=3` remains the per-operation cap. The budget can deny retries even before using all 3 attempts.

**Scenario 3.** `POST /payments` times out after the client sends the full body. The gateway will automatically retry up to twice because "HTTP timeout is transient." What is the risk?

**Answer:** The server may have committed. A replayable body is insufficient for safety. Disable/restrict gateway retries for this route, and use idempotency keys or reconciliation.

**Scenario 4.** WebClient has `.timeout(2s).retryWhen(Retry.backoff(2,...))`. Is a 2-second overall deadline guaranteed?

**Answer:** No. `timeout` placed before retry bounds each attempt individually, and retry then starts another upstream subscription. Place the deadline over the entire chain (usually after `retryWhen`) and test network cancellation.

**Scenario 5.** Server returns `429 Retry-After: 20`, caller has 1 second left. Should you cap delay to 1 second and retry?

**Answer:** No. Shortening below server requirements can violate quotas. Stop retrying and return `429` or a normalized error for the caller to handle later.

**Scenario 6.** OkHttp retries on connection errors, service uses Resilience4j, and mesh also retries. After removing only Resilience4j, failures still produce many attempts. Why?

**Answer:** Transport recovery and mesh retries are still active. Inventory both, verify safety, and measure downstream request counts rather than merely searching Java annotations.

**Scenario 7.** Three downstream APIs are called once each per logical request. Telemetry shows 3 HTTP calls/logical request. Can you conclude "amplification ratio = 3 due to retries"?

**Answer:** No. That may simply be normal fan-out. Compute ratios **per downstream operation** or call graph and separate primary calls from retry attempts.

**Scenario 8.** `GET` fails with `503` on the first try, the token bucket has no tokens left, `maxAttempts=3`, and 5 seconds remain on the deadline. What should you do?

**Answer:** Do not retry merely because attempts/time remain. Return the observed `503` error; the retry budget exists to protect downstream load.

## 20. Production deployment checklist

### Policy and topology

- [ ] Map the call graph including gateway, service, SDK, HTTP transport, mesh, job redelivery, and fallbacks.
- [ ] Document **total attempts** vs. **additional retries** in every configuration.
- [ ] Designate one retry owner per downstream operation, avoiding overlapping application-level policies.
- [ ] Verify actual default retries of Feign, OkHttp, Apache HC5, JDK HttpClient, and proxies by version.
- [ ] Do not configure gateway/mesh retries on side-effecting POST/PATCH without a contract.
- [ ] Separate fan-out, hedging, and redirects from sequential retries when accounting for traffic.

### Safety, quotas, and deadlines

- [ ] Classify HTTP statuses, transport errors, JSON/schema errors, and cancellations separately.
- [ ] Retry only when method/idempotency/body replayability permit.
- [ ] Use a stable idempotency key for the same business intent; have reconciliation for unknown outcomes.
- [ ] Enforce max attempts, shared retry budget, concurrency/bulkhead, and overall deadline.
- [ ] Use jittered backoff without retrying earlier than `Retry-After`.
- [ ] Stop retrying on caller cancel, thread interrupt, or exhausted deadline.
- [ ] Avoid unbounded retry queues or stacked retries between tasks/jobs and HTTP clients.

### Observability and verification

- [ ] Measure logical requests, retry attempts, transport exchanges (if available), amplification ratio, and recovery value.
- [ ] Tag metrics by partner/route template; never attach tokens, PII, raw URLs, or bodies as labels.
- [ ] Have HTTP stub tests asserting **actual attempt counts**, timeouts, empty budgets, `Retry-After`, 503→200, and TLS errors.
- [ ] Test POST commit followed by lost response: zero duplicated transactions.
- [ ] Test gateway/SDK/transport configurations and fault injection, not just mocked service methods.
- [ ] Roll out via canary, comparing p99, error rates, retry traffic, connection pool pressure, and downstream quotas.

**Remember:** Retries are **real traffic and can create real side effects**. When multiple layers retry the same operation independently, attempts can **multiply**, hitting an overloaded downstream even harder as it struggles. The solution is **one context-aware retry owner**, **max attempts + retry budget + overall deadline**, **jittered backoff honoring `Retry-After`**, plus **idempotency/reconciliation** and **measuring actual network attempts**. A reliable HTTP client is not the one that tries the most times, but the one that knows **when not to retry**.
