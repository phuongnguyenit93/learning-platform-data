# Allocating Deadlines Across Multiple Calls and Multiple Retries

## 1. The Problem: Every HTTP Call Has a Timeout Yet the Whole Task Still Times Out

This lesson belongs to the **Timeouts and Cancellation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In service-integration applications, reliable HTTP client design spans URIs, headers, HTTP methods, responses, authentication, timeouts, retries, connection pooling, observability, and abnormal network error testing. This lesson focuses on **allocating a business request's time budget across multiple HTTP calls, including retries**.

Suppose `GET /checkout/preview` must respond within **1,500 ms** and needs to:

1. Call the Identity API to verify the user.
2. Call the Inventory API to check stock.
3. Call the Pricing API to compute pricing.
4. Combine the data and return the result to the client.

Every HTTP client has `readTimeout = 1,000 ms`. Executed sequentially with retries added, the whole API can consume **several seconds** even though no individual timeout was violated. This is the flaw of **local timeouts failing to reflect the overall deadline**.

After this lesson, you will be able to:

- Distinguish connect timeout, pool-acquire timeout, response/read timeout, **per-attempt timeout**, **overall deadline**, and **retry budget**.
- Calculate **remaining time** using a monotonic clock, propagate deadlines across service layers, and stop early when budget runs low.
- Allocate time for **sequential** and **parallel** dependency chains, including backoff and retries.
- Apply these patterns in synchronous JDK `HttpClient`, Spring `RestClient`/Apache HttpClient 5, and Spring `WebClient`/Reactor.
- Handle cancellation/interrupts, HTTP 429/503, socket timeouts, and side-effecting POSTs without uncontrolled retries.
- Write tests using simulated clocks, slow servers, mid-body failures, verifying SLAs and actual attempt counts.

**Example scope:** Java 17+, Spring Framework 6.x, and Reactor 3.x where Spring is mentioned. HTTP transport timeout and cancellation depend on versions; examples illustrate mechanisms and must be tested against actual dependencies.

## 2. Concepts That Must Be Kept Distinct

| Limit | Where does it apply? | What does it not guarantee? |
|---|---|---|
| **Pool acquire / connection request timeout** | Time a request waits to borrow a socket from the connection pool. | Does not bound upstream processing or body delivery time. |
| **Connect timeout** | Opening a new TCP connection to server/proxy. | Does not fully cover all DNS/TLS phases in every client, or requests reusing sockets. |
| **Response/read timeout** | Waiting for response or I/O per transport semantics. | Not a task-wide deadline across all chunks, attempts, and backoff. |
| **Per-attempt timeout** | Bounds **one attempt** to call upstream, across implementation-covered phases. | Does not cap total retries without an outer deadline. |
| **Overall deadline** | Latest point in time the **entire business operation** is allowed to run. | Does not automatically cancel sockets/backends if merely recorded as a timestamp. |
| **Retry budget** | Caps attempts, total time, and/or allowed retry volume. | Does not make an un-idempotent POST safe. |
| **Safety margin / reserve** | Sets aside time for parsing, processing, sending responses, cleanup, and unexpected delays. | Does not replace measuring real latencies. |

**Timeout** is typically configured as a duration for **one stage**. **Deadline** is the final instant by which the **global** operation is allowed to finish, e.g., "no later than 1,500 ms from now". A deadline must decrease as work progresses; it must never be refreshed at each layer.

Basic condition:

```text
remaining = max(0, overall_deadline - now)
allowance_for_next_step = min(step_cap, remaining - safety_margin)

If allowance_for_next_step <= 0: stop early, do not issue a new HTTP call.
```

**Do not sum independent timeouts expecting total latency to bound itself.** With retries, the approximate total duration for one dependency includes:

```text
total_dependency_time
  = Σ(attempt_duration_i)
  + Σ(backoff_duration_i)
  + local_processing_time
```

When executing multiple dependencies sequentially, total time adds each dependency's duration. When running in parallel, latency is generally governed by the **slowest branch** (critical path), though resource usage and concurrent requests increase.

## 3. Example Deadline Allocation for a Business Chain

Given an end-to-end SLO of **1,500 ms** starting when the handler begins executing. Reserve **150 ms** to combine results, emit traces, serialize, and send the response; leaving at most **1,350 ms** for HTTP dependencies.

An initial budget proposal:

| Step | Trial cap | Dependency |
|---|---:|---|
| Identity API | 300 ms | Must finish before subsequent steps. |
| Inventory API | 500 ms | Can run in parallel with Pricing after Identity. |
| Pricing API | 600 ms | Can run in parallel with Inventory after Identity. |
| Final total reserve | 150 ms | Result processing and response. |

If Identity actually takes 220 ms, Inventory and Pricing launch in parallel, and the slower branch takes 540 ms, the critical path totals roughly `220 + 540 + 150 = 910 ms`, excluding queueing/scheduling. Do not compute `220 + 500 + 600 + 150` to estimate parallel latency.

If Identity takes 800 ms due to retries, **700 ms** remain until the overall deadline; after reserving 150 ms, only **550 ms** remain for Inventory and Pricing combined. A fixed `Pricing readTimeout = 600 ms` is now **larger than the remaining budget**. The orchestration layer must pass remaining time down to cap subsequent steps.

```mermaid
flowchart TD
    A[Inbound request: 1500 ms deadline] --> B[Identity]
    B --> C{Enough time left after reserve?}
    C -->|No| X[Fail fast / contract timeout]
    C -->|Yes| D[Inventory]
    C -->|Yes| E[Pricing]
    D --> F[Join results]
    E --> F
    F --> G{Deadline still valid?}
    G -->|Yes| H[Return response]
    G -->|No| X
```

The key is that **one root deadline** flows through the entire chain; never recreate `Duration.ofMillis(1500)` every time a dependency is called.

### 3.1. Fixed, Dynamic, and Priority-Based Budgets

Three common approaches:

- **Fixed allocation:** Identity max 300 ms, Inventory 500 ms, Pricing 600 ms. Simple to reason about, but wastes time when an earlier step finishes fast or forces failure when one step needs slightly more.
- **Dynamic allocation:** Each step receives `min(per-step cap, remaining - reserve)`. Adapts to real progress and helps prevent deadline overruns.
- **Priority-based allocation:** Mandatory steps receive budget first; optional steps use what remains and may be skipped or served from contract-allowed cached data.

No 30%/40%/30% split fits every API. Base allocations on p95/p99 latency, error rates, business goals, and critical-path length; budgets can vary by request type, not only service name.

## 4. Using a Monotonic Clock to Compute Remaining Time

For deadlines **within a single JVM**, use `System.nanoTime()` to measure elapsed time: it is a monotonic interval clock unaffected by system clock adjustments (NTP/time zone). **Do not use `System.currentTimeMillis()` to repeatedly subtract internal time**, because wall clocks can jump.

A simple Java utility:

```java
import java.time.Duration;

public final class Deadline {
    private final long startedAtNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        // Very large Duration values can throw ArithmeticException:
        // proactively cap budgets at configuration, e.g. seconds/minutes.
        this.budgetNanos = budget.toNanos();
        this.startedAtNanos = System.nanoTime();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedAtNanos;
        long nanosLeft = budgetNanos - Math.max(0L, elapsed);
        return Duration.ofNanos(Math.max(0L, nanosLeft));
    }

    public boolean expired() {
        return remaining().isZero();
    }

    public Duration allowance(Duration perAttemptCap,
                              Duration reserve) {
        if (perAttemptCap.isZero() || perAttemptCap.isNegative()
                || reserve.isNegative()) {
            throw new IllegalArgumentException("Invalid time budget");
        }

        long usable = remaining().toNanos() - reserve.toNanos();
        if (usable <= 0L) {
            throw new DeadlineExceededException();
        }

        return Duration.ofNanos(
                Math.min(usable, perAttemptCap.toNanos()));
    }

    public static final class DeadlineExceededException
            extends RuntimeException {
        public DeadlineExceededException() {
            super("Operation deadline exhausted");
        }
    }
}
```

**Assumptions in this code:**

1. Real budgets are bounded well below `nanoTime` subtraction overflow limits (e.g., milliseconds to a few minutes).
2. `remaining()` is **recomputed on demand**, never cached into a reusable `Duration`.
3. `allowance()` subtracts the reserve before granting budget to an attempt; if insufficient, it **throws before opening an HTTP call**.
4. This deadline is scoped to **a single process**. Never serialize `System.nanoTime()` and send it to another JVM: `nanoTime` origins across two processes share no absolute meaning.
5. When accepting deadlines from callers, take the **min** of the caller's deadline and the service's maximum cap; never allow external input to extend system-permitted limits.

### 4.1. Avoid Refreshing Budgets Inside Helpers

**Wrong:**

```java
String loadInventory() {
    Deadline attempt = Deadline.after(Duration.ofMillis(800));
    // Creates a fresh deadline on every call, even on the third retry.
    return callInventory(attempt);
}
```

**Conceptually right:**

```java
public CheckoutView loadCheckout(String orderId) {
    Deadline deadline = Deadline.after(Duration.ofMillis(1500));

    User user = identityClient.getUser(orderId, deadline);
    Stock stock = inventoryClient.getStock(orderId, deadline);
    Price price = pricingClient.getPrice(orderId, deadline);

    // Deadline remains the exact same object, never reset.
    if (deadline.expired()) {
        throw new Deadline.DeadlineExceededException();
    }
    return new CheckoutView(user, stock, price);
}
```

`CheckoutView`/`User`/`Stock`/`Price` and the gateways illustrate business structure; each gateway must recompute `remaining` and bound I/O. This snippet calls sequentially to highlight **sharing one deadline**, not to mandate sequential calls where parallel execution is possible.

## 5. Budgeting a Dependency with Retries

A minimal retry policy requires three independent parameters:

1. **`maxAttempts`**: total tries **including the first attempt**.
2. **`perAttemptCap`**: limit per single attempt so one slow failure does not consume the whole budget on the first try.
3. **`overallDeadline`**: no attempt or backoff may run past the remaining time of the entire operation.

Add **backoff** (typically exponential + jitter), a **retryable predicate**, reserve, and concurrency control.

```mermaid
flowchart TD
    A[Received deadline from caller] --> B{Deadline left + enough reserve?}
    B -->|No| X[Terminate due to deadline]
    B -->|Yes| C[Compute per-attempt budget]
    C --> D[Send HTTP request]
    D --> E{Outcome}
    E -->|Success| F[Return result]
    E -->|Non-retryable| G[Propagate original error]
    E -->|Transient| H{Attempts and backoff budget left?}
    H -->|No| G
    H -->|Yes| I[Bounded sleep/backoff]
    I --> B
```

### 5.1. Illustrative Budget Calculation

Overall deadline remaining is **900 ms**, final reserve is **100 ms**, per-attempt cap is **350 ms**, and the first attempt failed after 280 ms:

```text
At start:
  remaining = 900 ms
  usable = 900 - 100 = 800 ms
  attempt-1 cap = min(350, 800) = 350 ms

After attempt-1 actually took 280 ms:
  remaining = 620 ms
  usable = 520 ms

If backoff = 80 ms:
  after backoff remaining ~ 540 ms
  usable = 440 ms
  attempt-2 cap = min(350, 440) = 350 ms

If attempt-2 took 350 ms:
  remaining ~ 190 ms
  usable = 90 ms
  attempt-3 must shrink to <= 90 ms,
  or be skipped if min-attempt budget is > 90 ms.
```

**Do not hand all 900 ms to each attempt.** The retry layer must re-query the deadline after each response/error and after each backoff. For systems with high p99 latency, overly short attempt caps can inflate retry load and lower success rates; choose caps from latency distributions and historical data.

### 5.2. Accounting for Backoff Duration Before Retrying

Before sleeping, check:

```text
remaining_after_failure
  > desired_backoff + minimum_useful_attempt_time + final_reserve
```

If false, stop retrying. When time suffices, backoff must still be **cancellable** if the caller cancels/interrupts. Never wait out a `Retry-After` longer than the deadline. If insufficient time remains for a meaningful attempt, return an error/timeout per contract rather than issuing a tiny request just to exhaust attempt counts.

### 5.3. Distinguishing "Retryable" from "Should Retry"

| Scenario | Transport-retryable? | Business conditions |
|---|---|---|
| GET receives HTTP 429/503 | Possibly | `Retry-After` fits, deadline remains, backoff/jitter applied. |
| GET connect refused/reset before response | Possibly | Transient error, attempts and budget remain. |
| HTTP 400/401/403 | Typically no | Input/permission issue requiring fix; do not retry blindly. |
| Wrong TLS certificate/hostname | No | Fix trust/TLS configuration; retries will not help. |
| Payment POST loses response | No by default | Server-enforced idempotency key or lookup/reconciliation required. |
| Caller already cancelled/interrupted | No | Stop immediately; do not catch and silently resend. |

**An HTTP call with no response does not guarantee the upstream never processed the request.** Even if the client timed out and closed the socket, the server may have committed the transaction. Retrying is a business decision, not an automatic consequence of having leftover budget.

## 6. JDK HttpClient: Setting Per-Attempt Timeout from Remaining Time

JDK `java.net.http.HttpClient` provides `connectTimeout` on client creation and `HttpRequest.Builder.timeout(Duration)` per request. With `send(..., BodyHandlers.ofString())`, the body is received into a `String` before returning `HttpResponse<String>`. You can construct a fresh request for each attempt with a timeout computed at send time.

Illustrative **idempotent GET** retry example for HTTP 503/429:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class InventoryClient {
    private final HttpClient client;
    private final URI baseUri;

    public InventoryClient(URI baseUri) {
        this.baseUri = baseUri;
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    public String readStock(Deadline deadline)
            throws IOException, InterruptedException {

        IOException lastFailure = null;
        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // Reserve 100 ms for post-response processing.
            Duration budget = deadline.allowance(
                    Duration.ofMillis(450),
                    Duration.ofMillis(100));

            HttpRequest request = HttpRequest.newBuilder(
                            baseUri.resolve("/stock"))
                    .timeout(budget)
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = client.send(
                        request, HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                if (status == 200) {
                    return response.body();
                }
                if (status != 429 && status != 503) {
                    throw new IOException(
                            "Non-retryable HTTP status: " + status);
                }

                lastFailure = new IOException(
                        "Retryable HTTP status: " + status);
            } catch (HttpTimeoutException e) {
                lastFailure = e;
            }

            if (attempt == maxAttempts) {
                break;
            }

            // Illustrative backoff with jitter; production also needs
            // concurrency limits and Retry-After parsing where appropriate.
            long backoffMillis = (long) (70 * attempt)
                    + ThreadLocalRandom.current().nextLong(30, 71);

            long leftMillis = deadline.remaining().toMillis();
            long minUsefulAttempt = 120;
            long finalReserve = 100;

            if (leftMillis <= backoffMillis
                    + minUsefulAttempt + finalReserve) {
                break;
            }
            Thread.sleep(backoffMillis);
        }

        throw lastFailure != null
                ? lastFailure
                : new IOException("No successful attempt");
    }
}
```

**Intentional limitations of the example:**

- Code retries only **HTTP 429, 503, and `HttpTimeoutException`**; other `IOException`s from `send()` propagate immediately without retry. This is a narrow policy tunable after real error/semantic classification.
- `Thread.sleep()` can throw `InterruptedException`, as can `client.send()`. The example **propagates** it so callers handle cancellation; never keep retrying after an interrupt.
- `HttpRequest.timeout(...)` is recomputed per attempt. Client `connectTimeout` should not exceed per-attempt budget in strictly bounded systems; if a connection is reused, connect timeout may not apply.
- `baseUri.resolve("/stock")` is an illustrative URL intentionally avoiding arbitrary input concatenation. User-supplied paths/queries must be encoded/validated and host-checked to prevent SSRF and credential leaks.
- `ofString()` suits small responses. For large streams/files, enforce a deadline across **complete body consumption**, close streams, and cap bytes rather than merely waiting for `send()` to return headers.
- If retrying 429 via `Retry-After`, safely read and parse the header and sleep only while deadline remains. Do not assume 429 responses can be retried infinitely or at zero resource cost.

### 6.1. Network Failures After Headers Arrive

With `BodyHandlers.ofInputStream()`, `send()` can return early right after headers while the body is still downloading. The timeout/request budget attached to `send` **must not be treated as a deadline for the entire caller-side `InputStream` read loop**. Bound time to last byte, byte count, and close/cancel the stream on expiry.

Similarly, with `HttpResponse.BodyHandlers.ofPublisher()`, the HTTP response object may appear before the publisher signals `onComplete`. Consider the operation complete only after the publisher genuinely finishes or is cleanly cancelled/closed.

### 6.2. Do Not Treat CompletableFuture.orTimeout as Guaranteed HTTP Socket Cancellation

`HttpClient.sendAsync` returns `CompletableFuture<HttpResponse<T>>`. `orTimeout(...)` acts on future completion state; **it does not guarantee the underlying HTTP request was cancelled or the server rolled back**.

If using `sendAsync`, implement **cancellation propagation** to the root future (e.g., calling `cancel(true)` when the deadline expires) and test the JDK client's ability to abort I/O. `cancel(true)` requests client-side cancellation per contract, **not backend termination**. Never fire-and-forget an unawaited future.

## 7. Spring RestClient and Apache HttpClient 5: Layered Timeouts

Spring `RestClient` is a synchronous facade. Using `HttpComponentsClientHttpRequestFactory` with Apache HttpClient 5 Classic lets you configure pool acquire/connect/response timeouts at the transport; **the gateway/application still owns the overall deadline**.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

var manager = PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setDefaultConnectionConfig(ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .build())
        .build();

var requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(4))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .disableAutomaticRetries()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://partner.example.com")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apacheClient))
        .build();

// In a Spring app, expose apacheClient as a bean with destroyMethod="close"
// and reuse it across requests; do not create or close pools per HTTP call.
```

**Important:** This example builds the transport. The 1/2/4-second timeouts **do not equal** a 4-second business deadline; multiple HTTP calls and retries can still exceed the total deadline. When the gateway receives a `Deadline`, apply per-attempt budgets at the proper boundary. Mutating global default `RequestConfig` on a shared `CloseableHttpClient` per request is unsafe. Configure request-specific contexts/client options per version API, or build per-upstream clients/policies; verify timeout effectiveness and ensure customizers do not overwrite the factory.

**Lifecycle note:** The Spring `CloseableHttpClient` bean must close on shutdown. Blocking `RestClient` does not automatically cancel all I/O in every circumstance; interrupts or executor cancellation still depend on transport support. When hard deadlines are needed, pair network-stack timeouts with supported close/cancel mechanisms instead of calling `Future.get(timeout)` and abandoning a blocked thread.

### 7.1. Do Not Confuse Pool Wait Timeouts with Slow Upstreams

A request can hit `connectionRequestTimeout` because 20 other requests hold the pool in a leased state. It **does not prove the upstream took 1 second**, and immediate retries will worsen pool congestion.

Measure `leased`, `available`, `pending`, latency, and concurrency. Set per-partner concurrency limits/bulkheads and classify pool saturation separately from upstream HTTP 503/504.

## 8. Spring WebClient: Pipeline-Wide Deadlines and Per-Attempt Timeouts

With Spring `WebClient`, the natural way to apply a deadline is to compose a `Mono`/`Flux` and place Reactor `timeout` at the **operation-wide scope**. `retryWhen` creates new subscriptions and resends HTTP requests; operator order is critical.

### 8.1. Outer Timeout Outside Retry to Encompass All Attempts

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> result = webClient.get()
        .uri("/items/{id}", itemId)
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .filter(error -> {
                    if (error instanceof WebClientResponseException response) {
                        int status = response.getStatusCode().value();
                        return status == 429 || status == 503;
                    }
                    return false;
                }))
        .timeout(Duration.ofSeconds(2));
```

`Retry.backoff(2, ...)` allows **2 retries after the initial attempt** (up to 3 HTTP attempts). `timeout(2s)` sits **after** `retryWhen` to cap the initial call, retries, and backoff combined. On timeout, upstream is cancelled per Reactive Streams; that **does not mean the server stopped processing**.

Written in reverse:

```java
bodyMono.timeout(Duration.ofSeconds(2)).retryWhen(retrySpec);
```

a per-attempt timeout is caught and **retried**, stretching the total chain past 2 seconds. Designs can use **both layers**: a tighter per-attempt timeout inside and a broader overall deadline outside. Do not expect a single operator to cover both scopes automatically.

### 8.2. Carrying One Deadline Across Parallel Dependencies

Suppose Inventory and Pricing are independent after user verification. They can run in parallel:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<CheckoutView> loadCheckout(String id) {
    return Mono.defer(() -> {
        Deadline deadline = Deadline.after(Duration.ofMillis(1500));

        Mono<Inventory> inventory = inventoryGateway.get(id, deadline);
        Mono<Pricing> pricing = pricingGateway.get(id, deadline);

        return Mono.zip(inventory, pricing)
                .map(tuple -> new CheckoutView(tuple.getT1(),
                                               tuple.getT2()))
                .timeout(deadline.remaining());
    });
}
```

Code assumes gateways return `Mono<Inventory>` and `Mono<Pricing>`. `Mono.defer` creates the deadline upon **subscription**, not at bean creation or publisher declaration. Both branches share the **same deadline** and execute concurrently via `zip`. If one branch fails, `zip` typically cancels the sibling in flight; the cancelled branch's server may still have received the request.

However, this version evaluates `.timeout(deadline.remaining())` when assembling the chain inside `defer`, which bounds total subscription time at this boundary without subtracting a response-processing/serialization reserve or enforcing per-attempt budgets inside each gateway. In production, choose an explicit **reserve** and let each gateway recompute `allowance` when **each attempt actually starts**.

### 8.3. Recomputing Budget Upon Each Attempt's Subscription

Core idea for a reactive gateway:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> inventoryWithDeadline(Deadline deadline, String id) {
    return Mono.defer(() -> {
        Duration attemptBudget = deadline.allowance(
                Duration.ofMillis(450),
                Duration.ofMillis(100));

        return webClient.get()
                .uri("/inventory/{id}", id)
                .retrieve()
                .bodyToMono(String.class)
                .timeout(attemptBudget);
    })
    .retryWhen(Retry.backoff(1, Duration.ofMillis(80))
            .filter(this::retryable));
}
```

`Mono.defer` makes `deadline.allowance(...)` recompute **on each subscription**, including retries. `retryable(Throwable)` is an application-implemented predicate that must exclude `DeadlineExceededException`, unrecoverable TLS errors, validation errors, and unsafe cases; never blindly retry every `TimeoutException`.

**Still needed at the orchestration layer:** an outer timeout matching remaining deadline, checking backoff before retrying, avoiding overly tiny attempts, and enforcing concurrency limits. This `retryWhen` lacks `Retry-After` handling or a shared multi-upstream budget, so it illustrates only the recalculation mechanism.

### 8.4. Cancellation When Deadline Expires

In Reactor, `timeout` cancels the upstream publisher and propagates `TimeoutException` downstream. A `doFinally` operator placed before `timeout` observes `SignalType.CANCEL`; one after `timeout` sees `ON_ERROR`. Cancellation propagates along a properly composed chain, **not into independent subscriptions launched via manual `subscribe()`**.

Use `WebClient` like this:

```java
return webClient.get()
        .uri("/inventory/{id}", id)
        .retrieve()
        .bodyToMono(String.class)
        .timeout(deadline.remaining());
```

Never call `subscribe()` arbitrarily inside a WebFlux controller or filter: that creates orphaned HTTP work that keeps running after the caller cancels. For streaming responses and pooled `DataBuffer`s, handle release/cleanup across the full lifecycle, especially when a download cancels mid-stream.

## 9. Propagating Deadlines Across Services: Relative Budget or Absolute Timestamp?

Deadlines may also traverse multiple microservices:

```mermaid
sequenceDiagram
    participant A as API Gateway
    participant B as Order Service
    participant C as Inventory Service
    participant D as Pricing Service
    A->>B: HTTP request + remaining budget
    Note over B: min(local policy, incoming budget)
    B->>C: HTTP request + new remaining budget
    C-->>B: Stock or timeout
    B->>D: HTTP request + new remaining budget
    D-->>B: Price or timeout
    B-->>A: Response if deadline remains
```

Two common approaches:

| Propagation style | Pros | Risks |
|---|---|---|
| **Remaining duration** (e.g., header `X-Request-Timeout-Ms: 850`) | No wall-clock synchronization needed across processes | Transit delay ages the value; every hop must subtract overhead and never reset upward. |
| **Absolute wall-clock deadline** (epoch milliseconds timestamp) | Multiple hops reference one point in time | Clock skew/NTP adjustments; services must cap inputs and reserve skew margin. |

Within one JVM, `System.nanoTime()` is the choice for elapsed time. But **never send `System.nanoTime()` over HTTP**, as it has no shared origin across processes.

### 9.1. How Should a Relative Header Be Processed?

Suppose Order Service receives:

```text
X-Request-Timeout-Ms: 850
```

It should:

1. Parse strictly one valid numeric value within allowed bounds; missing, negative, oversized, or malformed values must be rejected or given explicit defaults.
2. Take `min(incomingBudget, localPolicyMax)` and subtract a safety margin; **never allow callers to extend deadlines**.
3. Create a **new monotonic deadline on the receiving service** with the clamped budget.
4. Before every downstream call, forward the **current remaining time**, not the original 850 ms.
5. Account for network latency, proxy queues, and hop-boundary overhead; relative headers do not yield exact cross-process deadlines like a unified clock.

Simply adding a custom header does not create automatic propagation: the HTTP client must apply that value to timeouts/cancellation, and every upstream must actively honor it.

### 9.2. Never Trust External Deadlines Unconditionally

An untrusted inbound request might send `X-Request-Timeout-Ms: 999999999` to tie up connections and resources indefinitely. Always clamp to **local limits**, authenticate callers as required, and never turn a deadline/remaining header into an entitlement to unlimited resources.

If no inter-service deadline-propagation contract exists, document "downstream budget propagation unsupported" and enforce policy-based local timeouts; do not assume every hop understands your custom header.

## 10. When Little Time Remains: Fail Fast, Degrade, or Hedge?

Not every workflow must attempt all dependencies when near deadline expiration. An operational policy can take three branches:

- **Fail fast:** stop immediately if `remaining <= reserve + minimumUsefulAttempt`; return a contract error/timeout rather than adding load to upstreams unlikely to finish.
- **Graceful degradation:** omit optional data (such as a price hint) or return age-bounded cached data if contractually allowed, clearly flagging stale/partial results instead of silently claiming completeness.
- **Hedged requests:** send a duplicate equivalent request to another replica when one attempt lags to cut tail latency, though it **adds load**, consumes budget, and fits only safely repeatable operations; never apply by default to side-effecting POSTs.

Hedging differs from sequential retries. Two requests run simultaneously; cancelling the losing request does not roll back server work. Enforce quotas and clear thresholds/sampling, and avoid triggering hedging when upstreams are already overloaded.

### 10.1. Allocate Based on Critical Path Rather Than Even Splits

In a workflow with two independent branches, Inventory and Pricing, group latency approximates the slower branch plus overhead. Setting an overly tight identical timeout on both can fail the whole group because Pricing naturally takes longer.

A sound policy might:

- Cap Inventory at 350 ms, Pricing at 600 ms, under a 900 ms outer deadline.
- Shrink both budgets if Identity ran slowly beforehand.
- Avoid giving each branch private retry budgets that bypass the shared deadline.
- When one branch fails unrecoverably, cancel the sibling if its result is no longer useful.
- If Pricing has a cache and the contract permits stale values, use an explicit fallback instead of extending the whole task.

Measure p95/p99 **per dependency and along the critical path**, not just average per-HTTP-call times.

## 11. Retry Budgets Also Bound Load

Deadlines cap the duration of one operation, yet if thousands of requests hit HTTP 503 and retry together, the system can still trigger a **retry storm**. Also add:

- **Max attempts** per operation; count **HTTP requests actually sent**, not just gateway method invocations.
- **Exponential backoff + jitter** so clients do not retry in lockstep.
- **Rate limiting / retry token budget** per upstream to cap total retries across all requests.
- **Circuit breaker** to fail fast when an upstream is persistently failing; does not replace deadlines.
- **Bulkhead/concurrency limit** so requests waiting on pools or downstreams do not tie up unbounded threads/sockets.
- **Respect `Retry-After`** when deadline permits; if the header exceeds remaining time, stop retrying instead of breaching SLO.

For instance, a GET allows up to 3 attempts, 120 ms remain on the deadline, and the next backoff is 200 ms. The third attempt **must not happen** even though attempt quota remains. **Attempts are a ceiling, not a quota to spend.**

### 11.1. Avoiding Stacked Retries Across Layers

In a chain:

```text
OrderService
  -> resilience layer retries
  -> Spring HTTP client
  -> Apache/Feign internal retry
  -> upstream
```

if each layer retries three times, outbound requests can far exceed plans. Pick **one layer to own retry policy**, explicitly disable/configure internal transport retries, record attempt counts, and test with a server counting actual received requests.

`Connection reset` on stale sockets must also be classified carefully; a transport may silently retry GET before higher layers see an exception. Do not increase application `maxAttempts` over idle resets without checking internal transport behavior.

## 12. Cancellation: When the Deadline Expires, Stop Useful Work

When a deadline expires yet code keeps issuing requests or retries, it creates wasted load. How work stops depends on execution model:

| Model | Common cancellation mechanism | Practical limits |
|---|---|---|
| Blocking JDK `HttpClient.send()` | Thread interruption, request timeout, closing body stream when needed | `InterruptedException` does not prove the backend stopped processing. |
| `sendAsync()` + `CompletableFuture` | Cancel original future and check completion status | Future timeout alone does not guarantee socket/server cancellation. |
| Blocking Spring `RestClient`/`RestTemplate` | Request factory timeouts, interruption, and transport executor | `Future.get(timeout)` may expire while the HTTP task keeps running. |
| Spring `WebClient`/Reactor | `timeout`, subscription cancellation, lifecycle cleanup | Cancellation does not roll back or force server side effects to stop. |

On cancellation, you must:

1. Stop retries and all downstream dependent steps.
2. Release HTTP response bodies/streams; if downloading midway, close output and delete temp files.
3. Record outcome metrics such as `deadline_exceeded`, `cancelled`, or `upstream_timeout` with clear categories.
4. Preserve the cancellation signal up to callers; never swallow it in a broad `catch (Exception)` that triggers another HTTP retry.
5. Ensure callers receive a contract-compliant response if their connection remains open; if the client disconnected, do not force writing a response.

**Cancellation is not rollback.** For payment-creation POSTs, maintain idempotency/reconciliation to handle timeouts occurring after server commit.

### 12.1. InterruptedException in Blocking Java

If a thread waiting on `send()` or `Thread.sleep()` is interrupted, the call may throw `InterruptedException`. If your API can declare `throws InterruptedException`, propagate it. If caught and converted to an unchecked exception, **restore the interrupt flag** so upper layers see the signal:

```java
try {
    HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    return response.body();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("HTTP call interrupted", e);
}
```

Do not continue retrying after an interrupt. With thread pools or virtual threads, interruption still does not guarantee immediate socket closure or server termination.

## 13. Observability for Deadlines and Retries

Metrics, logs, and traces should reveal **how the deadline was actually spent**, not just the final status:

| Data | Meaning |
|---|---|
| `overall_budget_ms` and `remaining_ms` per dependency | Clearly shows when one upstream consumes excessive budget. |
| `attempt_number`, `max_attempts`, `retry_reason` | Distinguishes retries caused by 503, 429, reset, or timeout. |
| `backoff_ms` and `retry_after_ms` | Shows time spent outside HTTP exchanges. |
| Pool pending/leased, connection acquire timeout | Exposes local resource contention. |
| Connect, response/read timeout, TLS failure | Classifies I/O errors by phase. |
| p50/p95/p99 per upstream and whole operation | Tracks critical paths and overall SLOs. |
| `cancelled`, `deadline_exceeded`, `success`, `http_error` | Prevents lumping every failure into "HTTP 500". |
| Bytes sent/received and time to last byte | Exposes slow streaming responses and truncated bodies. |
| Correlation/trace ID and route template | Correlates calls without using user IDs/raw URLs as metric labels. |

**Deadline observations should use monotonic time inside the JVM.** Use wall-clock time for log timestamps, but never as the sole source for remaining budget since NTP adjustments can skew it. For cross-process tracing, attach correlation/trace metadata per your observability stack and propagate deadlines only under controlled contracts.

Never log Authorization headers, cookies, sensitive request bodies, raw URLs containing secrets, or unauthorized tenant metadata. Attempt counts and HTTP statuses suffice for most alerts without logging payloads.

## 14. Testing: Do Not Just Assert That a Timeout Happened

### 14.1. Unit Testing Deadline with a Fake Clock

`Deadline` in the earlier example uses `System.nanoTime()` directly; to test **budget decisions** without depending on `Thread.sleep`, abstract the monotonic clock:

```java
import java.time.Duration;
import java.util.function.LongSupplier;

final class TestableDeadline {
    private final LongSupplier nanos;
    private final long begin;
    private final long budget;

    TestableDeadline(LongSupplier nanos, Duration budget) {
        this.nanos = nanos;
        this.begin = nanos.getAsLong();
        this.budget = budget.toNanos();
    }

    long remainingNanos() {
        long elapsed = nanos.getAsLong() - begin;
        return Math.max(0L, budget - Math.max(0L, elapsed));
    }
}
```

In tests, use an `AtomicLong fakeClock` and advance it deterministically without waiting real time:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong fakeClock = new AtomicLong(1_000_000L);
TestableDeadline deadline = new TestableDeadline(
        fakeClock::get, Duration.ofMillis(1000));

assert deadline.remainingNanos() == 1_000_000_000L;

fakeClock.addAndGet(Duration.ofMillis(400).toNanos());
assert deadline.remainingNanos() == 600_000_000L;

fakeClock.addAndGet(Duration.ofMillis(700).toNanos());
assert deadline.remainingNanos() == 0L;
```

Java `assert` here illustrates the idea; in JUnit use actual assertion APIs rather than Java assertions that only run under `-ea`. Unit tests should also cover negative/empty budgets, overflow, reserve larger than remaining, and zero new calls after deadline expiration.

### 14.2. Testing Reactor with Virtual Time

`reactor-test` provides `StepVerifier.withVirtualTime` to verify timeouts/backoffs without waiting real seconds. With virtual time, **construct the publisher inside the supplier** so the virtual scheduler installs cleanly:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import java.util.concurrent.TimeoutException;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(10))
                .timeout(Duration.ofSeconds(2)))
        .thenAwait(Duration.ofSeconds(2))
        .expectError(TimeoutException.class)
        .verify();
```

This tests Reactor's `timeout` semantics, **not Reactor Netty socket timeouts or cancellation**. Network tests still require real connectors.

### 14.3. Network Integration Test Matrix

Use WireMock, MockWebServer, local HTTP servers, or fault-injecting proxies (such as Toxiproxy) to introduce per-stage delays and count actual received requests:

| Scenario | What must be verified |
|---|---|
| A fast, B/C run in parallel | Total latency follows the critical path, not the sum of fixed timeouts. |
| A consumes nearly all deadline | B/C receive smaller remaining budgets or fail fast; never reset to the original deadline. |
| GET returns 503 then 200 | Correct attempt count, backoff fits within deadline, status classified. |
| GET returns `Retry-After` exceeding remaining | Does not wait and retry past SLO. |
| Server slow to connect | Connect timeout measured separately; DNS/TLS also observed where relevant. |
| Pool saturated | Acquire timeout not confused with upstream 503; retries do not worsen congestion. |
| Slow response per chunk | Overall deadline bounds until the last byte, not just headers. |
| Response severed mid-body | Partial file/JSON is not returned as success; cleanup runs. |
| POST commits then loses response | No duplicate-causing retry without idempotency; reconcilable. |
| Caller cancels during backoff | Zero new attempts post-cancel; timeout/cancel metrics accurate. |
| Wall clock adjusted | Monotonic-clock deadline does not jump with system time. |
| Downstream lacks deadline header support | Local timeouts still hold; never assume propagation worked. |
| Hundreds of requests simultaneously hit 503 | Jitter/bulkheads curb retry storms; measure total upstream traffic. |

**Exact verification approach:** Beyond asserting exceptions/HTTP statuses, record start/end timestamps of the whole request, call counts at each dependency, actual transport timeout configuration, remaining leased connections, and cleanup state. Many tests prove only `per-attempt timeout` without proving an **end-to-end deadline**.

## 15. Hands-On Exercise: Checkout with Three Dependencies and a Retry Budget

**Prompt:** Spring Boot exposes `POST /checkout/preview` with a **1,500 ms** SLO. After verifying Identity, the system calls Inventory and Pricing in parallel. Inventory intermittently returns 503; Pricing can lag by 600 ms. Requirements: never log tokens, avoid retry storms, never exceed the deadline, using either JDK HttpClient or WebClient per architecture.

Implement the following:

1. Create a monotonic `Deadline` with a 1,500 ms total budget and 150 ms reserve; pass the same deadline across gateways.
2. Build sequential and parallel variants, explaining the critical path and required connections/threads.
3. Each HTTP call takes `min(perAttemptCap, remaining - reserve)`; fail fast when budget is insufficient.
4. Retry only permitted transient errors on GET/idempotent operations; max three attempts including initial try, jittered backoff, honoring `Retry-After`.
5. When the outer deadline expires, cancel HTTP sources via the proper mechanism (interrupt, `CompletableFuture.cancel`, or Reactor subscription cancellation), close bodies/streams, and clean up temporary files if any.
6. If replacing `POST /checkout/preview` with side-effecting `POST /payments`, demonstrate why blind retries are unsafe and design server-side idempotency keys/reconciliation.
7. Propagate the deadline across one more HTTP hop via a validated/clamped remaining-budget header; downstream must never receive a fresh 1,500 ms budget.
8. Test with a fake clock and local servers: Identity consumes 1,100 ms, Inventory returns 503 twice, Pricing trickle-feeds its body, and caller cancels during backoff.
9. Collect remaining time, attempt count, backoff, per-stage timeouts, p95/p99 latency, and cancellation metrics; verify requests stop after deadline expiration.

**Pass criteria:** All downstream calls share a single decreasing budget; retries halt when time runs short; parallel branches cancel/clean up cleanly; potentially processed POSTs are reconciled; observed total latency respects the deadline within client-controllable cancellation bounds, not merely individual timeouts.

## 16. Common Pitfalls and Summary

- **"A 1-second timeout per HTTP call means a 1-second API timeout."** False: sequential calls and retries add up multiple times.
- **Creating `Deadline.after(1s)` inside each attempt.** False: refreshes the budget on retry, stretching execution indefinitely.
- **Using `System.currentTimeMillis()` for continuous elapsed checks.** False: NTP/clock adjustments can move time backward.
- **Transmitting `System.nanoTime()` over HTTP.** False: this counter has no shared origin across processes.
- **Setting only connect/read timeouts while ignoring pool wait/TLS/body/retry.** False: total duration can grow far longer.
- **Retrying all 503s or `IOException`s without checking idempotency.** False: multiplies side effects and load.
- **Thinking leftover attempts must all be spent.** False: attempts are an upper bound; remaining deadline decides whether to retry.
- **Assuming `CompletableFuture.orTimeout()` reliably closes sockets.** False: wire cancellation back to the source and verify transport behavior.
- **Assuming Reactor `timeout` triggers server rollback.** False: the server may commit before client cancellation arrives.
- **Omitting a response-returning reserve.** False: upstreams finishing right at the deadline leave the gateway no time to respond.
- **Treating arbitrary inbound deadlines as resource entitlements.** False: validate, clamp to local policy, and authenticate callers.
- **Retrying simultaneously in Feign, Apache, and Resilience4j.** False: actual attempts multiply, triggering retry storms.
- **Testing one HTTP timeout and claiming the SLA is guaranteed.** False: test the entire pipeline, attempt counts, and cleanup.

**Takeaway:** A deadline is a **shared, monotonically decreasing time budget** propagated across calls and retries. Each attempt borrows only a slice of what remains, reserving headroom to wrap up and send the response. Measure the critical path for parallel branches and the sum for sequential ones. HTTP client timeouts and cancellation are merely enforcement tools; real safety comes from idempotency, retry policies, deadline allocation, resource management, and realistic testing.

**Self-Check Questions:** Why can three calls each with `readTimeout=1s` still cause an API to take over 3 seconds? When the first attempt consumes 500 ms out of a 1,000 ms total budget, how much budget should the next attempt receive? Why does `System.nanoTime()` work within a JVM yet fail if sent directly to another service? When `WebClient.timeout` cancels a POST awaiting a response, can we be sure the server hasn't committed? Why shouldn't a client wait out `Retry-After: 5` when only 300 ms remain on the deadline?
