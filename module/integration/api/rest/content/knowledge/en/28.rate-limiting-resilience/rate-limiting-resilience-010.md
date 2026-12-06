# Retry storms and retry multiplication across layers

In a REST API system, **retries** help recover from brief network glitches or temporary service unavailability. However, if the API Gateway and multiple microservices each retry the same operation independently, one initial request can multiply into dozens or hundreds of downstream calls. This phenomenon is called a **retry storm**: a recovery mechanism accidentally generates extra load, widening and prolonging the outage.

This lesson belongs to the **Rate limiting and resilience** topic, focusing on identifying retry multiplication factors, setting bounded retry policies for REST APIs, and implementing them safely with Java/Spring.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why multi-layer retries create exponential load and trigger a positive feedback loop.
2. Calculate maximum calls hitting a downstream service when each layer configures `maxAttempts`.
3. Choose a single retry owner and bound overall duration, attempt counts, and retry budgets.
4. Distinguish retryable HTTP errors from non-retryable ones; handle `429`, `503`, `Retry-After`, and non-idempotent operations.
5. Design observability, testing, and incident response for retry storms in Java/Spring systems.

## 2. From a transient error to a retry storm

Consider a synchronous call path:

```text
Client → API Gateway → Order Service → Payment Service → Ledger Service
```

`Ledger Service` returns `503 Service Unavailable` for a few seconds. Each upstream layer has a policy: “on `503`, try up to 3 times.” None of those layers knows the others are also retrying.

- `Payment Service` tries calling Ledger 3 times for one Payment request.
- `Order Service` tries calling Payment 3 times; **each** Payment call can trigger 3 Ledger calls.
- `API Gateway` tries calling Order 3 times; **each** Order call can trigger 9 Ledger calls.

Consequently, **one request entering the Gateway can produce 27 calls to Ledger**, even though the user sent one request. If the Client itself also retries up to 3 attempts, Ledger calls can reach **81**.

```mermaid
flowchart LR
    C["Client: 1 request"] --> G["Gateway"]
    G -->|"up to 3"| O["Order"]
    O -->|"3 × 3 = 9"| P["Payment"]
    P -->|"3 × 3 × 3 = 27"| L["Ledger"]
```

These numbers are **worst-case bounds**, when errors exhaust every layer's attempts and every attempt reaches the bottom layer. Actual call counts also depend on timeouts, circuit breakers, wait delays, business logic, and how far each attempt progresses.

### Multiplication formula

Let `a_i` be the **maximum attempts, including the initial call**, across the `i`-th hop. Over `h` retrying hops:

```text
Maximum calls reaching the final layer:
A = a1 × a2 × ... × ah

Total HTTP calls generated across all hops:
T = a1 + (a1 × a2) + ... + (a1 × a2 × ... × ah)
```

With three hops each at `maxAttempts = 3`:

| Measurement point | Max calls per 1 Gateway request |
|---|---:|
| Gateway → Order | 3 |
| Order → Payment | 9 |
| Payment → Ledger | 27 |
| **Total internal HTTP calls** | **39** |

Across **4 hops** with 3 attempts each, the deepest layer can receive `3^4 = 81` calls; total across all four hops is `3 + 9 + 27 + 81 = 120`. Do not confuse `maxAttempts = 3` with “3 retries”: three attempts mean **one initial attempt plus two retries**.

For example, at 100 inbound requests/second, Ledger can face vastly higher traffic as retries multiply across layers. Do not assume all 2,700 theoretical calls land inside the exact same second, since attempts spread over time and concurrency caps constrain them; the key takeaway is **load amplification can far exceed user traffic**.

### Positive feedback loop

```text
Service slows down or returns errors
    ↓
Multiple layers retry simultaneously
    ↓
RPS, open connections, and in-flight requests rise
    ↓
Queues grow longer, timeouts increase
    ↓
Layers retry even more
    ↺
```

By Little's Law, steady-state in-flight work approximates `L = λ × W`, where `λ` is request rate and `W` is average processing time. Retries both raise `λ` and increase `W` via resource contention. Thus simply raising timeouts or retry counts rarely fixes the root cause.

Retry storms worsen when many clients share a fixed backoff (e.g., waiting exactly 200 ms): retries synchronize in phase, producing periodic traffic spikes. This is commonly called a *thundering herd*.

## 3. When is retrying justified?

Retries should happen only when **the failure is likely transient**, **the operation is safe to repeat**, and **enough resources/time remain** to try again.

| Situation | Recommended policy | Rationale |
|---|---|---|
| `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` | Bounded retry if endpoint and deadline allow | Usually transient upstream issues, though next attempt is never guaranteed |
| `429 Too Many Requests` | Honor `Retry-After` if present; stop if wait exceeds deadline | Retrying immediately fights rate limiting itself |
| `408 Request Timeout` | Consider only for safe-to-replay operations | Must distinguish timeout before vs. after server execution |
| `500 Internal Server Error` | Retry only if API contract explicitly documents it can be transient | Code bugs rarely vanish on immediate retry |
| `400`, `401`, `403`, `422` | Do not retry unchanged | Caller must fix request, credentials, or permissions |
| `404 Not Found`, `409 Conflict` | Do not retry by default; exceptions require explicit API contract | Often valid business state, not a transient fault |
| Connection refused or dropped | Bounded retry only for safely repeatable operations | Network failures do not always tell whether server processed the request |
| TLS/certificate errors, bad host, misconfiguration | Do not auto-retry | Retries cannot repair static configuration errors |

**Timeout does not equal business failure.** For example, a client calls `POST /payments` and hits a read timeout: Payment Service may have recorded the payment while the response was lost. Retrying with a fresh request can create two charges.

### Idempotency is a prerequisite for write retries

- `GET` and `HEAD` are safe per HTTP contract; retrying reads is easier, though load must still be bounded.
- `PUT` and `DELETE` carry HTTP idempotent semantics when properly implemented; applications must still check side effects like emails, fees, or emitted events.
- `POST` is typically **not** idempotent. Supporting retries for order creation or payments requires an explicit contract with `Idempotency-Key` or a unique business request ID.

Example client request:

```http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: 8df0cfc3-1f38-4dbe-9c82-623e9d66d9e2

{"orderId":"O-123","amount":150000,"currency":"VND"}
```

The server must persist outcomes keyed to **caller, endpoint, and payload fingerprint**, handling concurrent duplicate checks/writes atomically. Resending the same key and body returns the contract-defined outcome; reusing the same key with a different payload must be rejected. Define explicit rules for key retention TTL, in-progress requests, and final status lookup.

`Idempotency-Key` prevents duplicate execution, yet **does not eliminate retry-storm load**: duplicate requests still consume sockets, CPU, cache/database operations, and gateway capacity. Always pair idempotency with retry bounds.

## 4. Designing retries without multi-layer multiplication

### 4.1. Designate one retry owner

Along a synchronous call path, **one explicitly designated layer** should own retries for a given failure. For example:

```text
Client ──1 attempt──> Gateway ──up to 2 attempts──> Catalog
```

The Gateway may retry a Catalog read once; Catalog should not blindly keep retrying every data-store call underneath. If a path truly needs retries at multiple points, enforce a **shared end-to-end budget and deadline**, and verify worst-case amplification on a call graph.

One request may perform legitimate fan-out (an order calling three distinct services). When measuring amplification, separate **necessary business fan-out** from **retry-induced calls**.

### 4.2. Bound retries along three dimensions

A safe retry policy combines all three:

1. **Attempt cap:** e.g., `maxAttempts = 2` (one initial call plus at most one retry).
2. **Overall deadline:** anchored when the request enters, spanning prior hops, per-attempt execution, and backoff. Never grant a fresh full deadline at every hop.
3. **Retry budget and concurrency caps:** limit extra retries as a share of client/service/tenant traffic while bounding in-flight requests. Once budget runs out, fail fast cleanly rather than trying to “save” every call.

For instance, “at most 10 extra retries per 100 original requests in a window” is an **illustrative threshold** to tune to SLOs, capacity, and traffic shape. Retry budgets count *extra attempts*, excluding initial calls. During low baseline traffic, cap token accumulation so pent-up budget does not cause a sudden burst later.

Sample deadline budget:

```text
Total deadline: 800 ms
Attempt 1:      up to 300 ms
Backoff:        ~0–120 ms
Attempt 2:      up to remaining time (capped at 300 ms)
Deadline hit:   stop; never start Attempt 3
```

Timings above are illustrative. In real deployments, propagate `deadline` or `remaining time` across services via trusted internal context, clamping externally supplied values so clients cannot force infinite server deadlines.

### 4.3. Exponential backoff with jitter

A common policy:

```text
backoff_cap(k) = min(maxDelay, baseDelay × 2^(k-1))
delay(k)       = random(0, backoff_cap(k))     # full jitter
```

where `k` is the retry index starting at 1. With `baseDelay = 100 ms` and `maxDelay = 800 ms`:

| Retry # | Pre-jitter cap |
|---|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4+ | Max 800 ms |

*Full jitter* picks uniformly from 0 to the cap; other jitter variants also work if they spread arrivals out. Backoff slows retry pacing while jitter stops clients from waking up together. Neither **replaces a retry budget**.

When `Retry-After` (seconds or HTTP-date) is present, the server is indicating when to try next. If waiting until then exceeds your deadline or budget, **do not retry earlier**; fail back to the caller or schedule asynchronously if the business contract allows.

### 4.4. Coordinating with other resilience mechanisms

| Mechanism | Role during a retry storm | Note |
|---|---|---|
| **Circuit breaker** | Cuts calls early when downstream fails persistently, permitting controlled recovery | Avoid all layers hitting half-open simultaneously and causing a surge |
| **Bulkhead / concurrency limit** | Isolates connections, threads, or active requests per downstream | Prevents one failing service from exhausting global capacity |
| **Rate limiting** | Caps caller/tenant request rate; protects ingress resources | Remember to account for **internal** traffic added by retries |
| **Load shedding / backpressure** | Rejects or slows new work once capacity saturates | Failing fast beats holding requests in long queues |
| **Queue / async workflow** | Decouples request acceptance from execution when sync isn't needed | Still requires consumer caps, deduplication, and message retry bounds |
| **Cache / fallback** | Reduces calls to failing services when slight staleness is acceptable | Never serve stale data for strongly consistent operations |

Retries at the gateway, service mesh, HTTP client, SDK libraries, and message consumers can **coexist silently**. Inventory all “hidden” retries across those layers, including load-balancer or client-SDK automatic restarts.

## 5. Illustrative Java/Spring implementation

The example below uses Spring WebFlux `WebClient` and Reactor for **GET** calls to Catalog. The policy lives on the client of the service designated as retry owner, assuming other layers along this route do not also retry the call.

```java
import java.net.ConnectException;
import java.time.Duration;

import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

@Service
public class CatalogReadClient {
    private final WebClient client;

    public CatalogReadClient(WebClient.Builder builder) {
        this.client = builder
                .baseUrl("http://catalog-service")
                .build();
    }

    public Mono<CatalogItem> findBySku(String sku) {
        return client.get()
                .uri("/items/{sku}", sku)
                .retrieve()
                .bodyToMono(CatalogItem.class)
                .retryWhen(
                        Retry.backoff(1, Duration.ofMillis(120))
                                .maxBackoff(Duration.ofMillis(300))
                                .jitter(1.0)
                                .filter(this::isRetryable)
                )
                .timeout(Duration.ofMillis(800));
    }

    private boolean isRetryable(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            // Do not retry early if upstream requested Retry-After.
            if (response.getHeaders().containsKey(HttpHeaders.RETRY_AFTER)) {
                return false;
            }

            int status = response.getStatusCode().value();
            return status == 502 || status == 503 || status == 504;
        }

        // Minimal example: only treat connection refused as retryable
        // connect error. Real policies should classify by transport.
        if (error instanceof WebClientRequestException request) {
            return request.getCause() instanceof ConnectException;
        }

        return false;
    }
}

record CatalogItem(String sku, String title) {}
```

**Meaning and limitations of this example:**

- `Retry.backoff(1, ...)` means **at most one retry**, not one call total: up to two HTTP attempts per invocation.
- `jitter(1.0)` randomizes Reactor backoff to break client synchronization; do not assume it matches the exact *full jitter* formula above.
- `timeout(800 ms)` wraps the **entire** call-plus-retry chain. It bounds caller-observed duration, though client cancellation does not guarantee the server stopped working.
- `429` is never auto-retried. `503` carrying `Retry-After` also surfaces back to the orchestrator instead of retrying early. To wait per header, parse both seconds and HTTP-date forms and check remaining deadline before scheduling.
- This shows **per-call policy** only. Real systems also configure transport connect/read/response timeouts, cross-hop deadlines, retry budgets, concurrency caps, circuit breakers, and telemetry, validated via load and fault testing.

With Spring MVC using `RestClient` or `RestTemplate`, the same principles apply: cap attempts, overall timeouts, backoff+jitter, and exception/status filters. If using `@Retryable` or Resilience4j, verify defaults and AOP proxy scope so retry annotations never stack atop gateway, SDK, and service-mesh retries.

### Stopping retries when downstream rate-limits

Downstream may respond:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5

{"type":"about:blank","title":"Too Many Requests","status":429}
```

Clients must treat this as a signal to **ease off for at least the stated delay**. If a synchronous request has only 800 ms left, never ignore `Retry-After: 5` and resend after 120 ms. Return an appropriate failure to the caller; for async tasks, reschedule after the full wait while keeping the same idempotency key if needed.

On a Spring server, emit the corresponding header when proactively shedding load:

```java
return ResponseEntity.status(429)
        .header(HttpHeaders.RETRY_AFTER, "5")
        .body(problemDetail);
```

`problemDetail` is a pre-built application error object; this snippet highlights status and header rather than a full controller. Base the wait duration on actual limiter/capacity state rather than promising a recovery time the backend cannot meet.

## 6. Observing and detecting retry storms

Collect metrics keyed by **caller service → callee service**, distinguishing original requests from extra retry attempts:

| Metric / signal | What to detect |
|---|---|
| `http.client.requests` by outcome/status | Total outbound volume and shifts during faults |
| `retry.attempts` and `retry.exhausted` | Extra attempts generated and how often caps run out |
| `retry.budget.exhausted` | Retries blocked by budget limits |
| `retry.success_after_retry` | Whether retries actually recover requests or merely add load |
| p95/p99 latency, timeouts, in-flight, queue depth | Slowing services and building work backlogs |
| Circuit breaker state, `429`, `503`, `Retry-After` | Signs downstream is defending itself |

Two useful ratios to monitor:

```text
retry_ratio = extra_retry_attempts / original_attempts

observed_amplification =
    actual_downstream_calls / expected_downstream_calls_without_retry
```

Compute the second ratio over comparable business flows, since legitimate fan-out and cache hits also shift call counts. Alert on combinations of **error rate**, **downstream RPS**, **retry_ratio**, and **latency**, not raw request growth alone.

In distributed tracing, tag each attempt span with `retry.attempt`, `downstream.service`, `http.status_code`, and `retry.reason` under the same root trace/operation to reveal the full call tree; never put `orderId`, access tokens, or `Idempotency-Key` into high-cardinality metric labels. Keep sensitive attributes sanitized per log-security rules.

## 7. Policy testing and controlled fault injection

Use WireMock, MockWebServer, or a fake upstream to inject controlled failures; in WebFlux, verify behavior with `StepVerifier`. Do not just check that `200` eventually returns: **count how many requests upstream received** and measure elapsed time.

| Scenario | Expectation |
|---|---|
| `GET`: first `503` without `Retry-After`, second `200` | Succeeds; upstream receives exactly **2** calls |
| `GET`: consecutive `503`s | Stops after **2** calls and surfaces error |
| `GET`: `503` with `Retry-After: 5` | WebClient example **does not** auto-retry; upstream receives 1 call |
| `GET`: `429` or `400` | No automatic retry |
| Downstream slower than 800 ms deadline | Caller times out; no new attempt starts past deadline |
| Connection refused then recovers | At most 1 extra attempt per network-error filter |
| Two layers each configured for 3 attempts | Test catches worst-case 9 calls at bottom layer; misconfiguration flagged |
| High concurrency, downstream continuously `503` | Retry budget/concurrency cap stops attempts from exploding |
| `POST /payments` times out after server commit | Resending with same idempotency key creates no second transaction |

To test synchronization, simulate hundreds of virtual clients hitting `503` simultaneously. Compare traffic waveforms between fixed 100 ms waits and jittered backoff, inspecting RPS peaks and active requests. Use fake clocks or virtual-time schedulers to test deadline boundaries and `Retry-After` deterministically.

### Exercise 1 — Calculating amplification

A request traverses 4 internal REST hops. Each client configures `maxAttempts = 3`, and every lower layer returns `503`. Calculate max calls reaching the deepest layer and total internal calls.

*Reference answer:* `3^4 = 81` calls to the deepest layer; total `3 + 9 + 27 + 81 = 120`. If only Gateway retries up to 2 attempts while the other three hops use 1 attempt each, total calls across the 4 hops drop to `2 + 2 + 2 + 2 = 8`, and the deepest layer receives at most 2 calls.

### Exercise 2 — Policy design

A system exposes `GET /inventory/{sku}`, `POST /orders`, and `POST /payments`. Build a table per endpoint specifying retryable errors, retry owner, `maxAttempts`, deadline, `Retry-After` handling, and whether `Idempotency-Key` or status inquiry is needed. Explain the risk if both Gateway and Order Service retry Payment Service.

*Verification hints:* GET can retry transient errors with a tight cap; both POSTs need explicit idempotency contracts and ambiguous-timeout handling. For Payment, checking transaction status by business ID is often safer than issuing a new command.

### Exercise 3 — Incident drill

Configure a mock downstream to return `503` for 30 seconds. Ramp up inbound traffic and record original RPS, downstream RPS, extra retries, timeouts, and p95 latency. Enable one by one: single-layer retries, jitter, retry budgets, and circuit breakers. Explain which control cuts attempt counts, which flattens traffic spikes, and which fails fast.

## 8. Mitigating an active retry storm in production

When downstream RPS climbs faster than inbound traffic alongside `503`s and timeouts, follow this practical sequence:

1. Identify which call path is multiplying attempts using traces, metrics, and actual configs of Gateway, client SDKs, and service mesh.
2. Reduce or disable redundant retries on overlapping layers; tighten `maxAttempts`, retry budgets, and concurrency at the designated retry owner.
3. Give downstream room to recover via circuit breakers, load shedding, or rate limits; honor `Retry-After`.
4. Fix the root cause—exhausted connection pools, database stalls, failing dependencies, or recent config changes.
5. During recovery, ramp load carefully while watching error rate, p95 latency, in-flight counts, and retry ratios before adjusting policies.

Never raise retry counts as an emergency “fix”: when overload caused the outage, more retries only extend recovery time.

## 9. Pre-production checklist

- [ ] Every critical call path maps all layers and SDKs capable of retrying.
- [ ] Retry ownership is unambiguous; attempts are capped and worst-case multiplication is measured.
- [ ] Overall deadlines, per-attempt timeouts, and expiration cancellation are enforced.
- [ ] Backoff uses jitter, paired with retry budgets and concurrency caps.
- [ ] HTTP/network filters retry only documented transient failures; `429`/`503` with `Retry-After` are handled properly.
- [ ] Write operations have idempotency contracts or status-inquiry flows for ambiguous outcomes.
- [ ] Metrics, traces, alerts, and fault-injection tests confirm actual attempt counts.
- [ ] Circuit breakers, load shedding, and rate limits coordinate to protect downstreams.

**Key principle:** A retry spends system resources to raise success probability. When multiple layers spend without coordination, cost grows as the product of attempts while success odds often lag behind. Design retries as a **finite budget across the entire REST call path**, anchored to idempotency, deadlines, and real system capacity.
