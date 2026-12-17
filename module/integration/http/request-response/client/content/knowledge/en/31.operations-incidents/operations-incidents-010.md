# Retry Storms, Open Circuit Breakers, and Provider Rate Limits

A Checkout service calls Payment Provider to authorize payments. The provider begins returning `503 Service Unavailable` and `429 Too Many Requests`. The client retries three times; the API gateway also retries; the service mesh adds another retry layer; multiple workers share a single connection pool. One initial request quickly fans out into many repeated attempts. As the provider slows down, requests live longer, the pool fills up, queues lengthen, and retries continue pouring in. When the provider starts recovering, the queued retry backlog triggers a fresh load surge, crashing the recovering dependency all over again.

This is a **retry storm**: request volume amplified by retry mechanisms, typically while a dependency is degraded. A **circuit breaker** halts outbound calls to a failing dependency for a period, while **rate limiting/concurrency limiting** governs request velocity and in-flight call counts. The three complement one another, each guarding a distinct boundary.

This lesson belongs to the **Operations and Incidents** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. The module covers reliable HTTP client design from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, observability, and testing abnormal network behavior. Here we focus on operating under provider throttling or outages using JDK `HttpClient`, Spring `RestClient`/`WebClient`, and Resilience4j to build bounded resilience.

> **Principle:** Retrying only makes sense when the next attempt has a real chance of succeeding within the remaining deadline and budget. A circuit breaker does not replace a rate limiter; a rate limiter does not replace timeouts; a timeout does not prove a write never executed. Every write retry must preserve its idempotency contract and handle `UNKNOWN` outcomes properly.

Providers, thresholds, quotas, and numbers in this lesson are **illustrative examples**. Consult your provider's API docs, SLAs, rate-limit scopes, idempotency retention windows, and operational policies before applying them. Never run load tests or fault injection against a live third-party provider without explicit approval.

## 1. Identifying Retry Storms and Failure Amplification

A single retry can make sense for transient errors on safely repeatable operations. Yet retries are never free. They consume:
- bandwidth, connection/stream slots, and provider quota;
- CPU for serialization/parsing, TLS, authentication, and response handling;
- threads, event loops, executors, and memory while waiting;
- the operation's retry budget and caller deadline;
- recovery headroom of an already overloaded provider.

### One Request Multiplies into Many Attempts

Suppose each layer allows up to 3 attempts (including the initial try):

```text
Caller
  -> API Gateway: maxAttempts = 3
      -> Order Service: maxAttempts = 3
          -> Payment Adapter: maxAttempts = 3
              -> Provider

Worst-case attempts per logical call = 3 × 3 × 3 = 27
```

If 1,000 logical calls/s fail simultaneously, worst-case outbound traffic reaches **27,000 attempts/s**, excluding service-mesh or load-balancer retries. This simple upper bound illustrates multiplicative retries across layers; actual volume depends on error classification, timeouts, backoff, and whether every layer resends.

**Retry ownership should live at a single layer that understands business semantics and idempotency** — typically the integration adapter or operation coordinator. Lower layers must not silently retry arbitrary failures when upper layers enforce retry policies. Narrow transport retries may still exist only if counted inside a **shared attempt budget** and properly observed.

### How a Retry Storm Builds Up

```mermaid
flowchart TD
    A["Provider slow / 429 / 503"] --> B["Request duration rises"]
    B --> C["In-flight & pool occupancy rise"]
    C --> D["Timeouts / caller deadlines hit"]
    D --> E["Clients retry simultaneously"]
    E --> F["Provider receives extra traffic"]
    F --> A
    E --> G["Queues / executors / pools saturate"]
    G --> H["Unrelated requests slow down too"]
    H --> E
```

This forms a **positive feedback loop**: a localized glitch can cascade into a multi-service outage. Circuit breakers, admission controls, bounded queues, retry budgets, and jitter break different links in this loop.

### Warning Signs

- Attempts/s climbs sharply without matching growth in logical operations/s.
- Requests per logical operation exceed baseline.
- Provider `429`/`503`/`504` or connect/read timeouts climb.
- Pool pending acquisitions, in-flight requests, executor queues, and memory swell.
- p95/p99 latency and deadline failures jump while goodput drops.
- Many clients fire retries in lockstep.
- As the provider recovers, backed-up retries or half-open probes trigger a secondary surge.

Do not declare a retry storm solely from a large retry counter: controlled retries can succeed cleanly without hurting goodput. Confirm **traffic amplification alongside degraded goodput or resource/provider stress**.

## 2. Distinguishing Retries, Timeouts, Circuit Breakers, Rate Limits, and Bulkheads

These controls are often lumped under "resilience", yet each defends something distinct:

| Mechanism | What It Bounds | Trigger | What It Cannot Solve Alone |
| --- | --- | --- | --- |
| Timeout/deadline | Maximum wait time | A phase or full operation expires | Does not prove remote side skipped execution |
| Retry | Attempt count | Transient error with remaining budget | Can still overwhelm provider without rate/budget caps |
| Backoff + jitter | Retry timing | Prevents synchronized retry bursts | Does not bound total attempts without a cap |
| Retry budget | Total permitted retries | Retries exceed allotted fraction | Does not bound initial request traffic |
| Circuit breaker | Whether calls may proceed | Failure/slow-call threshold breached | Does not cap RPS while circuit is `CLOSED` |
| Rate limiter | Arrival rate per window | Quota requests/time exceeded | Does not cap concurrent calls when latency spikes |
| Concurrency limiter/bulkhead | In-flight calls | Max slots reached | Does not enforce provider per-second quotas |
| Bounded queue | Pending work depth | Queue full | Does not speed up slow dependencies; must reject/degrade |
| Load shedding | Dropping non-essential work | Out of capacity/deadline | Cannot undo an operation whose side effect already ran |
| Fallback/cache | Behavior during dependency outage | Optional dependency unavailable | Must never fabricate payment/auth success |

### Coordinating Controls Across a Single Request

```mermaid
flowchart TD
    A["Logical operation + absolute deadline"] --> B["Admission / per-tenant rate limit"]
    B --> C{"Circuit permits?"}
    C -->|No| X["Fail fast / approved fallback"]
    C -->|Yes| D["Bulkhead concurrency permit"]
    D --> E["HTTP attempt with phase timeouts"]
    E --> F{"Outcome?"}
    F -->|Valid success| G["Return result; release permit"]
    F -->|Permanent / unsafe| H["Return terminal error"]
    F -->|Transient and retry-safe| I["Check retry budget + deadline"]
    I -->|No budget| H
    I -->|Allowed| J["Backoff + jitter + Retry-After"]
    J --> C
    F -->|Unknown write outcome| K["Reconcile / same idempotency key"]
    K --> G
    K --> H
```

Rate limiters typically execute **before** acquiring scarce concurrency permits; retries must pass through traffic limiters too. Circuit breakers check eligibility before each attempt, and error classification updates breaker state afterward. Bulkhead permits must release along every exit path including timeouts and cancellations; for async body streams, never release permits early while network resources remain open.

## 3. Understanding Provider Rate Limits from Contracts

Providers enforce quotas along different dimensions:
- API key, OAuth client, merchant/account, tenant, or subscription;
- endpoint/operation (e.g., `authorize` vs. `GET /catalog`);
- source IP/egress region, organization, or whole provider;
- requests per second, requests per minute, or concurrent operations;
- weighted cost based on payload, page size, or operation expense.

Never infer rate limits from one header value. Read API contracts, response headers, and error bodies to capture **scope, window, burst capacity, reset semantics, and policy**.

### `429` and `Retry-After`

HTTP `429 Too Many Requests` indicates rate limiting; providers may include `Retry-After` as delay-seconds or an HTTP-date. Follow RFC 9110 and the provider contract when parsing it. It is neither a guarantee that quota resets precisely at that instant nor permission to block indefinitely past your business deadline.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 1733911200
```

`RateLimit-Limit`, `RateLimit-Remaining`, and `RateLimit-Reset` here are **provider-specific conventions**, not guaranteed to exist or share semantics across APIs. Check provider documentation; `Retry-After` has standard HTTP semantics.

### `429` vs. `503`

| Response | Typical Meaning | Action |
| --- | --- | --- |
| `429 Too Many Requests` | Client/account exceeded rate/quota | Throttle the matching scope; honor `Retry-After` |
| `503 Service Unavailable` | Server temporarily unavailable/overloaded/maintenance | Bounded backoff/retry if safe; circuit breaker |
| `504 Gateway Timeout` | Proxy/gateway saw no timely upstream reply | Outcome ambiguous; follow operation semantics |
| Client connect timeout | Failed to establish TCP/TLS in time | Check phase; retry only if safe |
| Client read/response timeout | Full response missed deadline | For writes, remote state may be `UNKNOWN` |

`429` can come from a WAF or API gateway ahead of the origin; `503` can come from either origin or intermediary. Status alone cannot tell you which tier rejected the call; correlate headers, request IDs, and authorized provider telemetry.

### Rate-Limit Scope and Fairness

A single global limiter across tenants lets one noisy tenant consume the entire quota and starve others. Design for:
- global provider quota;
- per-provider-account/credential quota;
- per-tenant fair share or weighted quota;
- per-operation priority class (critical vs. optional);
- per-provider/region concurrency cap.

Avoid spawning unbounded per-tenant limiters that bloat memory and metric cardinality. Apply bounded lifecycle/eviction and omit tenant IDs from metric labels. Separate accounts with separate quotas require distinct limiter keys; never charge Account A's traffic against Account B's bucket.

## 4. Rate-Limiting and Concurrency-Limiting Models

### Token Bucket

A token bucket refills at `r` tokens/second up to capacity `B`. Each call consumes one or more tokens. Calls proceed when tokens suffice; otherwise they fail fast or wait briefly per bounded policy.

```text
Capacity B = 100 tokens
Refill rate r = 20 tokens/second

At full bucket:
  A burst of up to 100 requests can be admitted.
After burst:
  Sustained average admission rate is limited to ~20 requests/second.
```

Token buckets fit providers allowing brief bursts above a steady average rate. If a provider enforces a fixed window of "100 requests/minute", a 100/s token bucket mismatches its quota. Align algorithms with provider semantics.

### Fixed Window vs. Sliding Window

| Algorithm | Advantage | Risk |
| --- | --- | --- |
| Fixed window | Simple, minimal state | Boundary burst: double rate straddling two windows |
| Sliding log | Exact per-timestamp accounting | High memory/CPU under heavy volume |
| Sliding window counter | Smooth approximation, lower memory | Estimate dependent on window alignment |
| Token bucket | Explicit burst + sustained rate | Does not bound concurrency directly |
| Leaky bucket / paced queue | Smooths outbound bursts | Adds queue latency; needs depth caps/rejection |

When a provider enforces quotas per credential across multiple replicas, **in-process** limiters fail to cap global load. Ten pods allowing 100 req/s each can send 1,000 req/s upstream. Use a distributed coordinator/shared quota store, partitioned budgets with accounting, or conservative static per-replica slices.

### Rate Limits Are Not Concurrency Limits

A service permitting 100 req/s at 5 s latency holds ~500 in-flight calls at steady state (Little's Law: `L = λW`). With a 50-slot concurrency cap, throughput cannot reach 100 RPS at 5 s latency; conversely, with a 100/s rate limit and zero concurrency cap, slow responses pile up resources.

**Use both:**
- a rate limiter capping arrivals per unit time;
- a bulkhead/semaphore capping active in-flight calls;
- a bounded queue/admission timeout limiting wait time;
- an overall deadline capping total operation age.

### Reject vs. Wait

On synchronous user calls, queueing consumes caller deadlines and connections/threads. When saturated:
- fail fast with internal error / HTTP `429` or `503` per API contract;
- return `202` only after durably recording real async work;
- degrade optional dependencies where contracts allow;
- never queue without bounds.

A request rejected locally by an admission limiter **before hitting HTTP** is neither a provider attempt nor a provider failure; classify it as a local admission rejection.

## 5. Deciding Which Failures May Be Retried

Not every exception or HTTP status is transient. Combine five checks:
1. **Operation semantics:** read-only `GET`, payment-charging `POST`, state-updating `PUT`, side-effecting `DELETE`.
2. **Outcome certainty:** known un-sent pre-connect failure, terminal response, or `UNKNOWN` remote state.
3. **Provider contract:** retryable error codes, idempotency keys, and key retention.
4. **Time budget:** remaining absolute deadline and retry budget.
5. **Load health:** circuit, rate limit, queue depth, and provider quota allow another try.

### Sample Retry Matrix

| Error / Outcome | Retry by Default? | Rationale / Next Step |
| --- | --- | --- |
| Temporary DNS failure | Conditional | Bounded retry with jitter; halt on invalid hostname/config |
| TCP connect timeout/refused | Conditional | Only when operation is safe and dependency can recover |
| Invalid TLS cert/hostname | **No** | Config/trust/security issue; retries cannot fix it |
| Pool acquire timeout | Usually no immediate retry | Local saturation; retrying adds queue pressure |
| HTTP `408` | Conditional | Inspect whether processed and check contract |
| HTTP `429` | Yes | Honor `Retry-After`, quota scope, and deadline |
| HTTP `500` | No by default | Server may have committed side effects before failing |
| HTTP `502`/`503` | Conditional | Often transient, yet proxy/origin state can be ambiguous |
| HTTP `504` | Conditional | Gateway timeout never proves origin did not execute |
| HTTP `400`/`401`/`403`/`404`/`405`/`415` | Generally no | Client request/auth/route/media fix needed; contract exceptions only |
| HTTP `409` | Per typed error | Could be in-flight duplicate, version mismatch, or business conflict |
| HTTP `422` | Per typed error | Validation/decline is normally terminal; never resend same payload |
| JSON/schema/contract mismatch | No | Payload violates contract; check provider/client versions |
| Caller cancellation | No | Caller walked away; do not launch new attempts |
| Global deadline exceeded | No | Operation ran out of time budget |

Treat this as a starting baseline, not a substitute for provider contracts. For example, `404` may be eventual consistency on lookup; `409` may mean "same idempotency key is still processing"; `500` can happen before or after commit. Parse bounded **typed error codes** with clear contract meanings.

### Separating Safe Reads from Side-Effecting Writes

- Read-only `GET` calls are generally safe to retry when URI, headers, and semantics are truly side-effect-free.
- `PUT`/`DELETE` carry HTTP idempotent semantics, yet application side effects and version preconditions still require verification against contracts.
- `POST` is normally non-idempotent by default. Safe retries require provider idempotency keys/deduplication with identical canonical payloads across every attempt.
- A `POST` timing out after sending its body may have executed remotely. Record **`UNKNOWN`**, then look up/reconcile using the operation ID/idempotency key before deciding next steps.
- Never mint a fresh idempotency key to "retry" while the prior outcome remains unknown; a new key risks duplicate charges or orders.

### Retry Decision Tree

```mermaid
flowchart TD
    A["Attempt ended"] --> B{"Valid terminal success?"}
    B -->|Yes| S["Return success"]
    B -->|No| C{"Permanent contract/auth/business error?"}
    C -->|Yes| F["Stop; return terminal outcome"]
    C -->|No| D{"Remote write outcome unknown?"}
    D -->|Yes| R["Lookup/reconcile using same operation/key"]
    D -->|No| E{"Retry-safe and transient?"}
    E -->|No| F
    E -->|Yes| G{"Deadline + retry budget + limiter allow?"}
    G -->|No| F
    G -->|Yes| H["Backoff + jitter + Retry-After"]
    H --> I["Circuit/bulkhead/admission check"]
    I --> A
```

## 6. Exponential Backoff, Jitter, and `Retry-After`

If every client retries after a fixed 1 second, retries continue hitting upstream in lockstep. Exponential backoff widens wait intervals across attempts; jitter spreads retry timestamps out.

### Capped Exponential Backoff

Basic form:

\[
d_n=\min(d_{\max},d_0 \times 2^{n-1})
\]

With `d0 = 200 ms`, `dmax = 5 s`:

| Next Attempt | Base Delay |
| ---: | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6+ | 5,000 ms (cap) |

Multipliers need not equal 2. What matters is bounding delays to fit the retry deadline without backing up queues indefinitely.

### Jitter Strategies

| Strategy | Illustrative Formula | Effect |
| --- | --- | --- |
| Full jitter | `U(0, min(cap, base × 2^n))` | Wide spread, strong desynchronization |
| Equal jitter | `base/2 + U(0, base/2)` | Guarantees a minimum pause while spreading retries |
| Decorrelated jitter | `U(base, min(cap, previous × 3))` | Spreads based on previous sleep duration |

Never call `Thread.sleep(fixedDelay)` across all callers during an outage. Test jitter deterministically via seeded randomness in unit tests and secure/fast PRNGs in production.

### Handling `Retry-After`

RFC 9110 defines `Retry-After` as either:
- `delay-seconds`: non-negative integer seconds, e.g., `Retry-After: 3`;
- `HTTP-date`: valid HTTP timestamp.

Handling steps:
1. Parse per RFC; reject malformed, negative, or overflowed values.
2. For HTTP-date, compute wait against synchronized current clock accounting for skew.
3. Never shorten a provider-mandated minimum delay. Compare parsed delay against local max cap and remaining deadline; if budget falls short, abort synchronous retry and fail/defer per contract.
4. Add optional positive jitter when permitted so clients do not fire simultaneously at reset. Never drop below a mandatory minimum wait.
5. If `Retry-After` exceeds the remaining deadline, **do not retry synchronously**; return/defer/reconcile per contract.
6. Record applied waits in a histogram metric rather than putting raw delay values into labels.

If a provider says "wait at least 30 seconds" while the caller has 2 seconds left, returning/deferring cleanly beats violating `Retry-After`.

### Retry Only Within Remaining Deadline

Consider a 2-second caller deadline:
- attempt 1 consumes 700 ms;
- backoff consumes 200 ms;
- attempt 2 consumes 900 ms;
- total 1,800 ms used, leaving 200 ms for mapping/response.

Launching attempt 3 — even with a 1-second HTTP timeout — guarantees blowing the logical deadline. Individual HTTP timeouts **never replace** an absolute deadline propagated across layers.

### Java Helper for Full Jitter and `Retry-After`

```java
import java.time.Clock;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

final class RetryDelays {
    static Duration fullJitter(
            int retryNumber, Duration base, Duration cap) {
        if (retryNumber < 1 || base.isNegative() ||
                base.isZero() || cap.isNegative() || cap.isZero()) {
            throw new IllegalArgumentException("Invalid retry policy");
        }

        long multiplier = 1L << Math.min(retryNumber - 1, 30);
        long baseMillis = Math.min(
                cap.toMillis(),
                saturatingMultiply(base.toMillis(), multiplier));
        long jitterMillis = baseMillis <= 0
                ? 0
                : baseMillis == Long.MAX_VALUE
                    ? ThreadLocalRandom.current().nextLong(Long.MAX_VALUE)
                    : ThreadLocalRandom.current().nextLong(baseMillis + 1);
        return Duration.ofMillis(jitterMillis);
    }

    static Optional<Duration> parseRetryAfter(
            String header, Clock clock) {
        if (header == null || header.isBlank()) {
            return Optional.empty();
        }
        String value = header.trim();

        try {
            if (value.matches("[0-9]+")) {
                long seconds = Long.parseLong(value);
                Duration parsed = Duration.ofSeconds(seconds);
                return Optional.of(parsed);
            }
        } catch (ArithmeticException | NumberFormatException invalid) {
            return Optional.empty();
        }

        try {
            var retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME);
            Duration parsed = Duration.between(
                    clock.instant(), retryAt.toInstant());
            if (parsed.isNegative()) {
                parsed = Duration.ZERO;
            }
            return Optional.of(parsed);
        } catch (DateTimeParseException invalid) {
            return Optional.empty();
        }
    }

    private static long saturatingMultiply(long value, long multiplier) {
        try {
            return Math.multiplyExact(value, multiplier);
        } catch (ArithmeticException overflow) {
            return Long.MAX_VALUE;
        }
    }
}
```

This is an illustrative helper. Production implementations need malformed-header policies (skip retry or apply safe fallback per contract), protection against `base.toMillis()` rounding sub-millisecond values to 0 unintentionally, and **strict preservation of provider minimum waits**. Callers must check parsed delays against local maxima and remaining deadlines, stopping or deferring instead of retrying early. HTTP-date parsing also remains subject to clock skew, requiring NTP sync and monitoring.

## 7. Retry Budgets, Attempt Caps, and Stopping Retry Amplification

A retry budget limits **the fraction of total traffic permitted for retries**. It can be enforced via:
- max attempts per logical operation;
- ratio of retries to initial requests over a window;
- a dedicated retry token bucket;
- overall deadline;
- remaining provider/account quota;
- a global budget coordinated across pods/instances.

### Example Ratio-Based Budget

Suppose at most 10 retries are allowed per 100 initial attempts in a window. Once the retry token bucket empties, fresh **initial** requests still run if admission/rate policies allow, while retries are denied. Some designs charge initial traffic to a shared pool as well; document your exact semantics.

```text
initial attempts: 100
retry budget:      10 tokens
retry needed:      25
retry admitted:    10
retry denied:      15

Total outbound attempts = 110, not 125
```

10% is illustrative. At process startup, a full bucket permits an instant burst unless refill rate and initial fill are tuned carefully. If each pod maintains a local retry budget, cluster-wide retries equal the sum across pods, so scale budgets by replica count or share state centrally.

### Retry Budgets vs. `maxAttempts`

- `maxAttempts=3` caps one operation at three attempts, yet one million failing operations still emit three million attempts.
- A provider-wide retry budget caps aggregate retries over time, yet one noisy operation needs a per-operation cap so it cannot burn everyone's budget.
- Combine **per-operation attempt caps + shared retry budgets + absolute deadlines**.
- Retry budgets never substitute for initial admission rate limiters or concurrency bulkheads.

### One Unified Attempt Budget Across Layers

Carry an explicit logical operation context containing:
- `operationId` and absolute deadline;
- attempts consumed and max attempts;
- retry tokens/eligibility;
- provider quota key and operation class;
- stable idempotency key for writes;
- trace/correlation context.

Gateways, services, adapters, and transports must **never stack retries independently**. Pass validated internal metadata or designate a single retry orchestrator; never blindly trust untrusted callers' declared retry budgets.

## 8. Timeout Hierarchies and Retry Scheduling

Assign budgets by phase inside the overall operation limit:

```text
Caller / business deadline:     2,000 ms
  Admission queue max wait:       50 ms
  Pool acquire timeout:          100 ms
  Connect timeout:               300 ms
  TLS/handshake budget:           within connect/setup policy
  HTTP response/read timeout:    900 ms per attempt
  Retry backoff budget:          200 ms total (example)
  Mapping/validation reserve:    150 ms
  Safety margin:                 remaining budget
```

Values are illustrative. Never sum phase timeouts mechanically as if phases never overlap: DNS, TCP, TLS, request writes, server think time, and body reads overlap and vary by transport. Measure real timelines and clamp **each attempt's timeouts to the remaining absolute deadline**.

### Deadline Propagation

If service A has 800 ms remaining when calling service B, B must not run with a 2-second timeout. Propagate remaining budgets/deadlines internally (never honoring arbitrary external untrusted headers blindly), clamping each hop to:

\[
T_{\mathrm{attempt}} \leq
T_{\mathrm{remaining}} - T_{\mathrm{reserved\ mapping}} - T_{\mathrm{reserved\ response}}
\]

If remaining time is too short for a viable attempt, fail fast/defer. Never reset a fresh 2-second timeout on every retry, stretching a 2-second operation into 6–10 seconds.

### Cancellation Does Not Imply Remote Rollback

When callers cancel, `Mono.timeout` fires, futures time out, or sockets reset:
- local subscription/request work stops;
- streams close and connections release;
- **no guarantee exists** that the provider ignored or rolled back side effects;
- writes enter `UNKNOWN` state requiring lookup/idempotency.

Timeouts guard resources and time; idempotency and reconciliation guard business correctness. Design both separately so they work together cleanly.

## 9. Circuit Breakers: `CLOSED`, `OPEN`, and `HALF_OPEN`

A circuit breaker shields callers from repeatedly hammering an unhealthy dependency. It does not heal the provider; it **temporarily fast-fails outbound calls** based on prior attempt outcomes.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: permitted probes succeed
    HALF_OPEN --> OPEN: probe failure / slow call
    OPEN --> OPEN: calls rejected fast
```

### Three States

| State | Behavior | Meaning |
| --- | --- | --- |
| **`CLOSED`** | Admits calls; records outcomes | Dependency treated as healthy |
| **`OPEN`** | Fast-rejects calls (`CallNotPermitted`) | Avoids adding load to a failing dependency |
| **`HALF_OPEN`** | Admits limited probe calls only | Checks whether the provider has recovered |

In Resilience4j, `waitDurationInOpenState` defines how long `OPEN` waits before transitioning to `HALF_OPEN`. `HALF_OPEN` permits only `permittedNumberOfCallsInHalfOpenState` probes — never full traffic. If probes satisfy recovery criteria, the breaker moves to `CLOSED`; if probes fail or run slow, it returns to `OPEN`.

### Circuit Breaker Thresholds

Breakers tune via:
- **failure rate threshold**: failure percentage within the sliding window;
- **slow call rate threshold**: percentage of calls slower than the slow-call threshold;
- **minimum number of calls**: sample floor before calculating rates;
- **sliding window type/size**: count-based or time-based;
- **wait duration in open state** and `HALF_OPEN` probe count;
- **exception/status predicates**: which outcomes count as failures vs. get ignored.

Example:
- sliding window: 20 calls;
- minimum calls: 10;
- failure rate threshold: 50%;
- slow-call duration threshold: 800 ms;
- slow-call rate threshold: 60%;
- open wait: 10 s;
- `HALF_OPEN` probes: 3.

These numbers are synthetic. An endpoint handling 2 requests/minute needs a different window/minimum-call setting than one serving 2,000 req/s. Low-traffic paths may open too slowly without synthetic health probes, longer time windows, or tailored rules.

### Never Count Every Error as a Provider Failure

Certain failures stem from client behavior or local admission:
- bad URLs/URIs, serialization bugs, schema validation errors;
- expected `400`/`401`/`403`/`404` responses per contract;
- local rate-limiter, bulkhead, or already-open circuit rejections;
- caller cancellations or expired pre-send deadlines.

Counting these trips breakers spuriously. Conversely, ignoring `429`/`503` or slow calls blinds breakers to genuine overload. Configure an explicit **documented allowlist/denylist** per operation/provider.

For HTTP writes timing out post-send, the breaker may count the slow/transport error to protect resources while **keeping business state `UNKNOWN`** — never converting it to `DECLINED_FINAL`.

### One Breaker per Dependency or per Endpoint?

- One breaker per provider account is simple, yet a broken optional endpoint can trip critical payments.
- Per-operation/route breakers isolate blast radius better, yet multiply breaker states and complicate global quota sharing.
- Per-tenant breakers risk unbounded state and cardinality explosions.
- Choose operationally meaningful keys — such as `payments-authorize-region-a` or `inventory-read-region-b` — from a bounded set.

During a provider-wide outage, multiple per-endpoint breakers open together. Group alerts by dependency/provider to prevent alert storms per breaker.

## 10. Rate Limiters, Bulkheads, and Circuit Breakers Working Together

Provider protection layers admission checks sequentially:

1. **Global/per-account rate limiter:** paces calls within provider quota.
2. **Per-operation limiter:** shields critical traffic from optional traffic.
3. **Circuit breaker:** blocks calls when failure/slow signals show degradation.
4. **Bulkhead:** limits active concurrency/in-flight resource footprints.
5. **Bounded queue/admission deadline:** caps waiting backlog.
6. **Retry budget:** reserves a bounded slice for retries instead of unbounded growth.

### Back-of-the-Envelope Sizing

Suppose provider quota is 120 req/s, average latency is 300 ms, and max latency budget is 1.5 s. By Little's Law, steady-state in-flight calls average `120 × 0.3 ≈ 36`. A bulkhead cap of 60 leaves headroom, yet p95 tails and fan-out require load testing. A 100/s rate limiter (leaving 20/s headroom) **does not guarantee** 60 slots suffice if provider latency climbs to 1 s (`L ≈ 100`). Under high latency you must reject/backpressure or reduce admission rates via health signals.

Never size max concurrency solely from average latency. Measure peak in-flight counts, p95/p99 latency, response sizes, retries, and real provider quotas.

### Coordinated Response Matrix During Degradation

| Signal | Rate Limiter | Circuit Breaker | Bulkhead |
| --- | --- | --- | --- |
| `429` surge | Throttle matching scope; honor `Retry-After` | Count per policy | Rarely changed |
| `503`/slow calls surge | Optionally lower rate | Open at failure/slow threshold | Caps in-flight load to protect client |
| Pool pending climbs | Lower admission | Breaker may not see local queueing yet | Tighten queue/concurrency cap |
| Provider recovers | Ramp rate gradually | `HALF_OPEN` probes → `CLOSED` | Maintain safe ceiling |
| Tenant A exhausts quota | Throttle A / enforce fair share | Avoid opening global provider breaker | Keep A from exhausting shared permits |
| Client DNS/TLS misconfig | Rate limiter cannot fix | May open if counted as failure | Prevents threads from stalling long |

### Must Retries Pass Through Rate Limiters and Circuit Breakers?

Every attempt must pass **retry budget, rate limiter, circuit breaker, and bulkhead checks**. A retry bypassing limiters hammers the provider right when it is overloaded. When a circuit is `OPEN`, never spin-wait on caller threads; fail fast or reschedule asynchronously per policy.

Exact decorator nesting depends on framework composition rules. Test ordering to verify:
- retries wrapping breakers record each attempt appropriately (whereas breakers outside retries see only final logical outcomes);
- rate limiters charge every attempt rather than letting retries escape quota;
- bulkhead permits are not held idle across backoff sleeps without active HTTP work;
- fallbacks are never recorded as provider successes.

A clean design runs retry orchestration at an outer layer where **each actual attempt** passes limiter/breaker/bulkhead once, while an outer operation timer spans the full sequence including backoff.

## 11. Resilience4j with Spring: Configuring Breakers, Limiters, and Bulkheads

Resilience4j provides modules for `CircuitBreaker`, `RateLimiter`, `Retry`, and `Bulkhead`; Spring integrations support AOP annotations or programmatic decorators. Manage versions via a BOM aligned with Spring Boot and check exact property names/semantics for your deployed version.

### Sample Configuration

```yaml
resilience4j:
  circuitbreaker:
    instances:
      paymentAuthorize:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallDurationThreshold: 800ms
        slowCallRateThreshold: 60
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: true
  ratelimiter:
    instances:
      paymentProvider:
        limitForPeriod: 100
        limitRefreshPeriod: 1s
        timeoutDuration: 0
  bulkhead:
    instances:
      paymentAuthorize:
        maxConcurrentCalls: 60
        maxWaitDuration: 0
```

This is **sample YAML**, not a verified provider contract. `RateLimiter` here allows 100 permits/sec per Resilience4j's period-refresh model, which need not match token-bucket bursts upstream. `timeoutDuration: 0` and `maxWaitDuration: 0` enforce fail-fast rejection rather than waiting; verify syntax/semantics against your exact version. When providers return `Retry-After` or dynamic bursts, adjust policies accordingly rather than trusting static `100/s`.

### Programmatic Calls with `RestClient`

```java
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.bulkhead.Bulkhead;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

final class ProtectedPaymentClient {
    private final RestClient http;
    private final CircuitBreaker breaker;
    private final RateLimiter limiter;
    private final Bulkhead bulkhead;

    ProtectedPaymentClient(
            RestClient http,
            CircuitBreaker breaker,
            RateLimiter limiter,
            Bulkhead bulkhead) {
        this.http = http;
        this.breaker = breaker;
        this.limiter = limiter;
        this.bulkhead = bulkhead;
    }

    PaymentReply authorize(PaymentCommand command) {
        // Retry orchestration lives in a single outer layer.
        // Each invocation here represents one actual HTTP attempt.
        var decorated = Bulkhead.decorateSupplier(bulkhead,
                RateLimiter.decorateSupplier(limiter,
                    CircuitBreaker.decorateSupplier(breaker,
                        () -> http.post()
                                .uri("/v1/charges")
                                .contentType(MediaType.APPLICATION_JSON)
                                .header("Idempotency-Key",
                                        command.idempotencyKey())
                                .body(command.toWireRequest())
                                .retrieve()
                                .body(PaymentReply.class))));
        return decorated.get();
    }
}
```

This demonstrates composition; **exact decorator order requires policy review and tests**. Here `CircuitBreaker` sits innermost, so local bulkhead/rate-limiter rejections never falsely feed the breaker (whereas if placed outside them, exception predicates like `ignoreExceptions`/`recordException` must exclude local admission exceptions). Write explicit tests proving bulkhead rejections never open the breaker.

`PaymentCommand`, `PaymentReply`, and `toWireRequest()` are illustrative domain adapters. On POST charges, retry orchestration must keep the exact idempotency key and immutable payload, mapping timeouts/resets to `UNKNOWN`/reconciliation rather than re-invoking with a new key.

### Retry Decorators: Never Stack Annotations Blindly

Resilience4j offers `Retry` and Spring AOP annotations, yet aspect precedence across Retry, CircuitBreaker, RateLimiter, and Bulkhead depends on proxy ordering. Short annotations can accidentally:
- retry local bulkhead rejections;
- invoke the breaker once per logical call instead of once per attempt;
- retry `401`/`403`/`400`;
- hold semaphore permits across backoff delays;
- create stacked retries alongside gateway/mesh layers.

For critical flows, compose retries **programmatically** so attempt boundaries and deadlines stay explicit. If using annotations, document aspect ordering and test exact upstream call counts, breaker metrics, limiter permits, and semaphore releases.

### Fallbacks Must Never Fake Success

- Optional profile enrichment may return cached/stale profiles with clear freshness indicators if contracts permit.
- Inventory lookups may return "temporarily unavailable/unknown" and block fulfillment safely.
- Payment authorization **must never** return synthetic success while a circuit is `OPEN`.
- Authentication/authorization checks must never be bypassed to preserve availability.
- Cache fallback hits must never count as upstream HTTP successes; track `fallback` outcomes separately.

### Observe Breaker and Limiter Health

Export metrics/events for:
- breaker state (`CLOSED`/`OPEN`/`HALF_OPEN`), failure rate, slow-call rate, buffered calls;
- calls rejected due to `OPEN`;
- rate limiter available permits and rejected calls;
- bulkhead available concurrency, rejections, and waits;
- retry attempts, budget rejections, and `Retry-After` waits;
- dependency status/latency, logical operation outcomes, and `UNKNOWN` backlogs.

Never construct metric labels from arbitrary caller-supplied breaker names. Configure instances from a bounded allowlist.

## 12. Resilience with `WebClient`: Each Subscription Is a New Attempt

In reactive pipelines, `retryWhen` resubscribes upstream, re-sending the HTTP request. Operator ordering governs how often each attempt passes through rate limiters, circuit breakers, and bulkheads.

A clear pattern applies an outer operation timer/deadline, a single retry orchestrator enforcing attempt caps/budgets, and per-attempt invocation of admission/rate/circuit/bulkhead guards exactly once. Each attempt emits its outcome; the outer operation emits one terminal outcome. Never stack concurrent retry policies simultaneously across gateway, Spring service, and WebClient connectors.

### Bounded Retry Example with `WebClient`

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

record ReadReply(String id, String state) {}

final class CatalogAdapter {
    private final WebClient http;

    CatalogAdapter(WebClient http) {
        this.http = http;
    }

    Mono<ReadReply> read(String id) {
        return Mono.defer(() ->
                http.get()
                    .uri("/v1/items/{id}", id)
                    .retrieve()
                    .bodyToMono(ReadReply.class))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(this::isRetryableReadFailure))
            .timeout(Duration.ofSeconds(2));
    }

    private boolean isRetryableReadFailure(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 429 || status == 502
                    || status == 503 || status == 504;
        }
        // Production: inspect allowlisted transport causes:
        // temporary DNS/connect/reset, not TLS trust or contract errors.
        return false;
    }
}
```

This models a read-only `GET`. `Retry.backoff(2, ...)` allows **at most two retries after the initial attempt** in Reactor's Retry API (up to three subscriptions total when all failures match the filter). Placing `.timeout(Duration.ofSeconds(2))` outside bounds the whole pipeline here, though exact semantics depend on Reactor versions and connector phase timeouts; moving timeout relative to retry changes whether outer timeouts feed into filters, so explicitly test attempt counts and cancellation.

**`Retry-After` is not yet wired into this snippet.** Production adapters must inspect response headers prior to converting statuses into exceptions, parse delays per Section 6, enforce remaining deadlines, and schedule the exact pause. Never retry `429`/`503` instantly via generic `Retry.backoff` ignoring `Retry-After`.

While a catalog `GET` permits bounded retries on `503`, a charge `POST` requires replayable/immutable bodies, an unchanged `Idempotency-Key` across attempts, atomic key+payload deduplication upstream, `UNKNOWN` reconciliation, and halting retries once key retention expires. A generic `WebClient` filter lacks that context; anchor retry policy in specific adapters/use cases.

Reactive bulkheads must **never block event-loop threads** waiting on semaphores. Use non-blocking concurrency operators or reactive-aware bulkheads (or isolate blocking calls onto bounded dedicated schedulers). Hold permits until body publishers finish/cancel cleanup rather than releasing immediately when headers arrive.

### JDK `HttpClient`: Policies Wrap External Orchestration

JDK `HttpClient` handles HTTP transport, pooling, and `send`/`sendAsync`; it provides no built-in circuit breaker, quota limiter, or business retry budget. Wrap **each attempt** with Resilience4j just like `RestClient`, ensuring accurate body lifetime management.

Illustrative snippet for small payloads whose maximum response size is bounded by the server/handler:

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.ratelimiter.RateLimiter;

Supplier<HttpResponse<byte[]>> oneAttempt = () -> {
    try {
        return httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray());
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new CancellationException("HTTP attempt interrupted");
    } catch (IOException transportFailure) {
        throw new CompletionException(transportFailure);
    }
};

// Apply admission/breaker/bulkhead to EACH attempt.
// Retry orchestration remains in a single outer owner.
var protectedAttempt = Bulkhead.decorateSupplier(bulkhead,
        RateLimiter.decorateSupplier(limiter,
            CircuitBreaker.decorateSupplier(breaker, oneAttempt)));

HttpResponse<byte[]> response = protectedAttempt.get();
```

This assumes properly configured `httpClient`, `request`, and Resilience4j instances; `ofByteArray()` suits small bounded responses only. For large payloads use `BodyHandlers.ofInputStream()` and retain the bulkhead permit until the body closes rather than releasing on headers. Configure the breaker to ignore cancellations/local admission failures and inspect `CompletionException` causes instead of recording every exception blindly.

Every retry constructs a fresh request with the **remaining absolute deadline**, identical URI/body/idempotency key, and operation ID. `HttpRequest.timeout` bounds that single request without preserving total budget across backoff. On `POST` bodies, use replayable `BodyPublisher`s with provider idempotency, reconciling `UNKNOWN` timeouts before deciding whether to retry. For `sendAsync`, bound concurrency and clean up on cancellation instead of launching unbounded futures.

## 13. A Simple In-Process Token Bucket Rate Limiter

This snippet illustrates the token-bucket algorithm inside **a single JVM**. It is not a distributed quota coordinator and cannot cap cluster-wide load across pods.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class LocalTokenBucket {
    private final ReentrantLock lock = new ReentrantLock();
    private final double capacity;
    private final double refillPerNano;
    private double tokens;
    private long lastRefillNanos;

    LocalTokenBucket(double capacity, double tokensPerSecond) {
        if (capacity <= 0 || tokensPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid bucket");
        }
        this.capacity = capacity;
        this.refillPerNano =
                tokensPerSecond / TimeUnit.SECONDS.toNanos(1);
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    boolean tryAcquire() {
        lock.lock();
        try {
            long now = System.nanoTime();
            long elapsed = Math.max(0L, now - lastRefillNanos);
            tokens = Math.min(capacity,
                    tokens + elapsed * refillPerNano);
            lastRefillNanos = now;

            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

As a process-local limiter, 10 pods configured at 100 tokens/s each can still fire 1,000 requests/s total. Token buckets allow an initial burst up to `capacity`, which mismatches fixed-window quotas upstream. `System.nanoTime()` measures elapsed time safely within one JVM without persisting across restarts. Local rejections must not increment provider failure counts. Production requires metrics for granted/rejected permits, remaining tokens, capacity, refill rate, and bounded keys rather than unbounded per-tenant allocations. The design rejects without blocking threads; add distributed coordination or partitioned budgets whenever quotas span multiple pods.

### Fairness and Priority Classes

If critical payments and optional profile enrichment share one limiter, optional traffic can starve payments. Enforce a provider-wide ceiling, reserve weighted capacity for critical operations, enforce per-tenant fair scheduling, bound low-priority queues, and shed optional traffic first when providers rate-limit. Never assign two independent limiters 100% of a shared quota each (100 req/s for payment + 100 req/s for catalog still breaks a 100 req/s ceiling).

## 14. Handling `429`/`503` at Runtime and Throttling Traffic

When receiving `429` or `503`, follow an observable response sequence:

1. **Classify:** record status/error code, provider account/operation, and relevant non-secret response headers.
2. **Respect provider hints:** parse `Retry-After`, quota reset, and request correlation IDs per contract.
3. **Reduce admission:** lower rate/concurrency strictly for the throttled scope instead of throttling unrelated accounts.
4. **Bound retries:** honor retry budgets, max attempts, deadlines, and jitter.
5. **Open circuits when warranted:** fast-fail once failure/slow-call signals indicate provider inability.
6. **Protect critical work:** prioritize essential operations; shed/cache optional work where contracts allow.
7. **Reconcile writes:** `POST` timeouts/`502`/`503` may leave `UNKNOWN` state; look up via the same key/operation.
8. **Observe recovery:** relax throttling incrementally only once probes and telemetry confirm stability.

### Never Dump Traffic Immediately After Closing the Circuit

When a breaker transitions `HALF_OPEN` → `CLOSED`, clients must not unleash accumulated queues all at once. Use small half-open probe counts, gradual ramp-up, rate-limiter ceilings, jittered job/retry schedules, expiring bounded queues, and priority ordering by deadline/business criticality.

### Quota Headers and Adaptive Concurrency

When provider headers report remaining/reset quotas per account, update limiters keyed cleanly per account, handle missing/malformed headers and clock skew, reject untrusted client quota claims, clamp adaptive min/max bounds, add hysteresis/smoothing against oscillation, and avoid cross-replica write races.

Adaptive concurrency shrinks limits as latency/queues rise and expands slowly during stability. This acts as a feedback controller — over-aggressive gains or noisy signals oscillate violently. Start with conservative static caps backed by baselines before testing adaptive algorithms in staging with strict min/max limits, slew caps, cooldowns, kill switches, and provider-specific signals. Never deploy unvetted adaptive controllers directly onto critical payment paths mid-incident.

## 15. Metrics, Logs, Traces, and Alerting for Retry Storms

Counting retries alone is insufficient. Track **inbound demand, outbound attempts, business outcomes, limiter/circuit state, and resource saturation**.

### Minimum Metric Set

| Metric | Type | Bounded Labels | Purpose |
| --- | --- | --- | --- |
| `outbound_http_attempts_total` | Counter | `dependency`, `operation`, `result` | Outbound HTTP attempts and outcomes |
| `outbound_retries_total` | Counter | `dependency`, `operation`, `reason` | Retries executed |
| `outbound_retries_denied_total` | Counter | `dependency`, `reason` | Retries blocked by budget/deadline |
| `logical_operations_total` | Counter | `dependency`, `operation`, `outcome` | Terminal logical outcomes (`success`/`failed`/`unknown`/`fallback`) |
| `outbound_attempt_duration_seconds` | Histogram | `dependency`, `operation`, `result` | Single-attempt latency |
| `logical_operation_duration_seconds` | Histogram | `dependency`, `operation`, `outcome` | End-to-end operation duration including backoff |
| `outbound_inflight_requests` | Gauge | `dependency`, `operation` | Active in-flight attempts |
| `outbound_pool_pending_acquires` | Gauge | `dependency`, `pool` | Waiters queued for connections/streams |
| `outbound_pool_active` | Gauge | `dependency`, `pool` | Active pool resources in use |
| `resilience_circuit_state` | Gauge | `dependency`, `operation`, `state` | Breaker `CLOSED`/`OPEN`/`HALF_OPEN` |
| `resilience_circuit_rejected_total` | Counter | `dependency`, `operation` | Calls fast-failed due to `OPEN` |
| `resilience_rate_limited_total` | Counter | `dependency`, `scope`, `reason` | Local/provider admission rejections |
| `resilience_bulkhead_rejected_total` | Counter | `dependency`, `operation` | In-flight cap rejections |
| `retry_after_delay_seconds` | Histogram | `dependency`, `operation` | Provider-requested waits |
| `payment_unknown_age_seconds` | Histogram/Gauge | `dependency`, `operation` | Age of unresolved operations |
| `provider_quota_remaining` | Gauge | `dependency`, `account_alias` | Remaining quota if exposed by provider |

Names above represent **lesson conventions**, not exact Spring/Resilience4j defaults. Exact Micrometer/Prometheus/Resilience4j meter names vary by version; verify scrape outputs and prevent duplicate registrations.

### Computing Retry Amplification

A clear indicator:

\[
\text{attemptsPerOperation} =
\frac{\text{outbound HTTP attempts}}{\text{logical operations}}
\]

Normal baselines stay near `1.0`. Jumping toward `2.5` while goodput falls and `503`/`429` plus latency spike indicates amplification. If one logical operation fans out across 3 dependencies, compute per **dependency/operation** rather than dividing total outbound calls by one coarse business counter.

Illustrative PromQL using these convention names:

```promql
sum by (dependency, operation) (
  rate(outbound_http_attempts_total[5m])
)
/
sum by (dependency, operation) (
  rate(logical_operations_total[5m])
)
```

This ratio is valid only when one logical operation maps 1:1 to that dependency/operation label and counters share the exact cohort. For async/pending flows, terminal counters lag attempts; monitor in-flight counts/ages separately to avoid distorted ratios.

### Combining Alert Signals

```promql
sum by (dependency) (
  rate(outbound_retries_total[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

This computes **retry share** per specific meter definitions; because `outbound_http_attempts_total` includes both initial and retry tries, this ratio differs from `retries / initial`. Always clarify denominator definitions before setting thresholds.

Critical alerts:
- retry attempts/operation exceed baseline while goodput drops;
- `429`/`503` spike and `provider_quota_remaining` hits 0;
- circuits stay `OPEN` for extended periods or repeatedly fail `HALF_OPEN`;
- rate-limiter/bulkhead rejections drive caller failures;
- pool pending and in-flight calls grow while queue age crosses deadlines;
- retry budget exhaustion surges;
- `UNKNOWN` write operations breach SLAs or age limits;
- exporter/telemetry pipelines go dark (never assume missing data means zero errors).

### Essential Dashboards

1. **Overview:** logical goodput, failed/deadline/unknown counts, p95/p99 latency, request rate.
2. **Attempts:** initial vs. retry attempts, attempts/operation, HTTP status/transport breakdown.
3. **Admission:** provider quota, local limiter permits/rejections, bulkhead in-flight/rejections, queues.
4. **Circuit Breaker:** state changes, failure/slow-call rates, `OPEN` duration, half-open probes.
5. **Resources:** connection pools, threads/event loops, CPU, heap/direct memory, GC, network bytes.
6. **Business Recovery:** `UNKNOWN` backlog/age, idempotency lookups, webhook reconciliation, manual reviews.

Exclude raw URLs, user IDs, tenant IDs, API keys, idempotency keys, and exception messages from metric labels. Use allowlisted dependency/operation tags and store diagnostic IDs strictly in access-controlled redacted logs/traces.

## 16. Incident Runbook: Retry Storm or Provider Throttling

When alerts fire, **cut amplification and safeguard business correctness** before trying to turn dashboards green.

### Phase A — Verify and Isolate Scope

1. Identify affected environment, dependency/provider account, region, and operations.
2. Compare logical operations/s vs. HTTP attempts/s; calculate attempts/operation.
3. Separate `429`, `503`, `504`, connect/read timeouts, and pool acquire timeouts.
4. Check provider quota headers, `Retry-After`, account/merchant scope, and status pages.
5. Check breaker states, limiter rejections, bulkhead saturation, pool pending, and queue age.
6. Audit recent deployments/config edits, retry knobs, DNS/TLS/token rotations, and gateway/mesh retries.
7. Quantify `POST` operations stuck in `UNKNOWN` requiring reconciliation.

### Phase B — Targeted Mitigation

| Situation | Immediate Action | Avoid Doing |
| --- | --- | --- |
| Per-account `429` | Throttle that account, honor `Retry-After`, apply fair-share quotas | Increasing retries or throttling healthy accounts globally |
| Widespread `503`/slow calls | Lower concurrency/rate, use circuit breaker, shed optional calls | Forcing breakers closed or dumping backlogs |
| Retry amplification | Disable duplicate retry tiers, lower max attempts/budgets | Raising attempts to "recover success rate" |
| Pool/executor saturation | Bound admission, verify stream/body cleanup | Raising pools/threads without bounds |
| TLS/DNS misconfiguration | Roll back bad config/cert/trust, verify resolver | Disabling cert/hostname validation |
| `401`/`403` after rotation | Restore proper scope/secret/audience | Looping retries or borrowing another tenant's credentials |
| Payment write timeout | Mark `UNKNOWN`, look up/reconcile via same key | Issuing a fresh `POST` with a new idempotency key |
| Optional dependency outage | Degrade per contract/fresh cache | Fabricating success or corrupt data |

### Phase C — Controlled Recovery

- Wait for provider health signals and verified `HALF_OPEN` probe passes.
- Hold rate ceilings; ramp traffic gradually rather than flushing queues simultaneously.
- Drain backlogs prioritized by remaining deadline and business value; expire stale jobs.
- Reconcile `UNKNOWN` operations first instead of re-sending with fresh keys.
- Track logical goodput, p95/p99 latency, `429`/`503`, retry amplification, pool pending, and breaker states.
- Once healthy, close the incident yet keep monitoring trailing backlogs, delayed webhooks, and duplicates.

### Phase D — Post-Incident Review

Capture timeline (alert → ack → mitigation → recovery), root cause, blast radius, customer impact, amplification factor, provider quota behavior, policy/config diffs, alert false positives/negatives, and assigned action items with owners/dates. Confirm test coverage exists for retry budget exhaustion, breaker transitions, cross-replica limits, and `UNKNOWN` write reconciliation.

### Quick Triage Decisions: Should You Retry Now?

```text
Provider returned 429 + Retry-After 10s
Caller deadline remaining 2s
=> Do not retry synchronously; fail/defer according to API contract.

Provider returned 503
Read-only GET, deadline remaining 3s, retry budget available
=> One bounded retry with jitter; re-check limiter/circuit/bulkhead.

POST charge timed out after request body sent
=> Mark UNKNOWN, query provider with same operation/idempotency key.
   Do not create a new charge attempt with a new key.

Circuit OPEN
=> Fail fast or approved fallback; do not poll the breaker in a tight loop.
```

Solid incident response goes beyond restoring throughput: it guarantees **zero duplicate side effects, zero quota violations, and zero lost durable work**.

## 17. Fault Injection and Game Days: Proving Guardrails Actually Work

Resilience cannot be verified by reading YAML alone. Prove with tests that each guardrail blocks traffic cleanly, frees resources, emits accurate metrics, and preserves business correctness.

### Mandatory Test Matrix

| Fault / Condition | What to Prove |
| --- | --- |
| Provider `429` with `Retry-After` delay-seconds | Client respects wait and sends nothing early |
| Provider `429` with `Retry-After` HTTP-date | Correct date parsing, clock handling, deadline enforcement |
| Malformed/overflowed `Retry-After` | Safe fallback behavior without infinite waits |
| Transient `503` | Bounded retries, jitter, retry budget, and breaker recording work |
| Sustained `503` | Breaker opens at threshold and subsequent calls fail fast |
| Successful `HALF_OPEN` probes | Only allowed probe count passes; gradual ramp-up afterward |
| Failed/slow `HALF_OPEN` probes | Breaker snaps back to `OPEN` without opening floodgates |
| `401`/`403`/invalid TLS cert | Zero retry storms; security/config error surfaced cleanly |
| Bulkhead saturated | Excess calls reject/degrade per policy; permits release properly |
| Empty local rate-limiter bucket | Zero HTTP attempts reach provider; local rejection metrics increment |
| N replicas sharing quota | Combined throughput stays within allocated provider ceiling |
| Retry budget exhausted | Initial calls proceed while retries are rejected; denied counter increments |
| Deadline expires mid-backoff | Next attempt never launches |
| HTTP `POST` times out post-commit | State becomes `UNKNOWN`; reconciliation via same key prevents duplicates |
| `Circuit OPEN` + fallback | Fallback returns strictly contract-approved data |
| Slow response holding body stream | Permits/connections stay held until body cleanup completes |
| Client cancellation | Subscriptions, sockets, and streams close without leaking permits |
| Provider recovery with retry backlog | Ramp-up, jitter, and queue caps prevent recovery storms |

### JUnit/Resilience4j: Opening the Breaker and Failing Fast

Framework-level unit test independent of a specific network stack:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.junit.jupiter.api.Test;

class PaymentCircuitBreakerTest {
    @Test
    void opensAfterConfiguredFailuresAndRejectsNextCall() {
        var config = CircuitBreakerConfig.custom()
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .failureRateThreshold(50)
                .waitDurationInOpenState(Duration.ofSeconds(30))
                .permittedNumberOfCallsInHalfOpenState(1)
                .build();

        CircuitBreaker breaker =
                CircuitBreaker.of("payment-test", config);
        AtomicInteger calls = new AtomicInteger();

        for (int i = 0; i < 4; i++) {
            assertThrows(IllegalStateException.class,
                    () -> CircuitBreaker.decorateRunnable(breaker, () -> {
                        calls.incrementAndGet();
                        throw new IllegalStateException("simulated 503");
                    }).run());
        }

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());
        int before = calls.get();

        assertThrows(CallNotPermittedException.class,
                () -> CircuitBreaker.decorateRunnable(breaker, () -> {
                    calls.incrementAndGet();
                }).run());

        assertEquals(before, calls.get(),
                "OPEN breaker must reject without invoking provider");
    }
}
```

This verifies count-based thresholds; confirm exact event timings and transitions against your project's Resilience4j version. For full HTTP integration, enqueue `503` sequences followed by `200` on `MockWebServer` to check request counts, status classification, and response cleanup.

### Testing `Retry-After` and Deadlines

Inject fake `Clock`s and schedulers for deterministic coverage of:
- `delay-seconds = 3`;
- future `HTTP-date`;
- past `HTTP-date`;
- malformed/negative/overflow values;
- `Retry-After` exceeding remaining deadline;
- simulated clock skew;
- staggered client retries under jitter.

Avoid `Thread.sleep(3000)` in unit tests; use virtual time/fake schedulers to avoid slow, flaky suites.

### Controlled Game Days

Before execution:
1. Target dedicated test/sandbox servers and isolated namespaces.
2. Document quota/concurrency/duration limits, abort conditions, and observers.
3. Capture baseline, then inject one fault class at a time.
4. Ramp load in approved increments rather than running unbounded traffic.
5. Watch provider calls, amplification, breaker/limiter states, pools, queues, and business states.
6. Abort immediately if resources, quotas, or side effects breach thresholds.
7. Restore configs and confirm queues/backlogs/`UNKNOWN` items drain cleanly.

A game day succeeds not simply because a breaker turned `OPEN`, but by proving callers get meaningful responses, critical flows stay insulated, optional flows degrade gracefully, zero duplicate side effects occur, and recovery completes smoothly.

## 18. Case Study: Checkout Hits `429` Then `503` Across Multiple Replicas

An Order Gateway running 8 replicas calls Payment Provider. The merchant account holds a 400 req/s quota with 80-request max burst. Baseline Checkout fires 250 logical authorizations/s, normally 1 `POST` each. A promotion pushes load to 350 ops/s. Simultaneously, a recent deploy accidentally enabled 3 adapter retries on top of 2 gateway retries.

### 18.1. What Happened

- Every logical call could spawn `2 × 3 = 6` attempts.
- When 350 logical ops/s hit failures simultaneously, outbound load peaked near 2,100 attempts/s.
- The provider began emitting `429`, causing both gateway and adapter to retry.
- A 5-second `Retry-After` was ignored by a generic retry interceptor.
- Pool active/pending counts surged; p95 exceeded business deadlines.
- Post-send `POST` timeouts left payment outcomes unknown.
- Provider load degraded into `503`, with no circuit breaker configured.

### 18.2. Incident Response

**Step 1 — Halt amplification.** Disable duplicate retries via an approved config/feature flag, keeping a single retry owner in the payment coordinator. Cap max attempts, enforce a retry budget, and honor `Retry-After`.

**Step 2 — Cut admission.** Throttle per-merchant-account traffic well below provider quota to preserve headroom, lower concurrency, and shed optional calls. Never allocate 400 req/s per pod because the quota is **global per merchant**.

**Step 3 — Enforce circuit policies.** Enable breaker tracking on `503`/slow calls so `OPEN` fails fast and `HALF_OPEN` sends only a handful of probes. Never force circuits closed to drain queues.

**Step 4 — Reconcile `UNKNOWN`.** Query all post-send timed-out `POST` operations by idempotency key/merchant reference. Never issue replacement charges under new keys. Route unresolvable items to manual review.

**Step 5 — Recover.** Once healthy, drain retry backlogs smoothly ordered by deadline and business priority. Watch remaining quota, `429`/`503`, goodput, attempts/operation, pool pending, and `UNKNOWN` backlog age.

### 18.3. Post-Incident Architecture Changes

- Single retry owner; gateway/mesh retries permitted only for reviewed safe methods/conditions.
- Global merchant quota coordinator or static partitioned budgets across the 8 pods.
- Per-operation rate/concurrency caps, bounded queues, and retry budgets.
- Critical operation/region circuit breakers tracking both failures and slow calls.
- Stable idempotency keys, immutable wire payloads, and a reconciliation worker.
- Alerts covering attempts/logical ratios, `429`/`503`, `OPEN` breakers, limiter rejections, and `UNKNOWN` backlogs.
- Pre-release load tests injecting bursts, `429` `Retry-After`, `503`, and response timeouts.

### 18.4. Post-Incident Quota Math

Given a 400 req/s provider limit, reserve 20% headroom for auxiliary flows:
- Checkout total attempt ceiling: at most 320 attempts/s;
- Across 8 static pods: 40 attempts/s per pod;
- With a 5% retry share budget, initial admission stays below the ceiling to leave space for retries.

Never equate 40 attempts/s/pod with 40 logical operations/s whenever retries or fan-out exist. Track **initial attempts** and **retry attempts** separately. If average attempts/operation is 1.1, initial admission must remain below the attempt ceiling; capacity planning must account for worst-case/bounded retry budgets, not averages alone.

## 19. Self-Check Questions, Checklist, and References

### 19.1. Self-Check Questions

1. What is a retry storm and why does higher latency increase request volume?
2. How many attempts can one logical call generate across three nested retry layers allowing 3 attempts each?
3. Why should retry policy belong to a single owner?
4. How do retries differ from timeouts and circuit breakers?
5. How does a rate limit differ from a concurrency limit?
6. Which resources does a bulkhead protect?
7. Why do bounded queues matter during incidents?
8. How do HTTP `429` and `503` differ?
9. Which header formats can `Retry-After` take?
10. Why must clients never disregard a minimum `Retry-After` wait?
11. Why can synchronized retry delays trigger a retry storm?
12. What does full jitter achieve?
13. How does a retry budget differ from `maxAttempts`?
14. Why use an absolute deadline rather than resetting timeouts per attempt?
15. What outcome can a timeout after `POST` leave behind?
16. When should you look up/reconcile rather than resending a `POST`?
17. What are the three states of a circuit breaker?
18. Does `HALF_OPEN` allow all traffic through?
19. What is `minimumNumberOfCalls` for?
20. Why shouldn't local bulkhead rejections count as provider failures?
21. What operational risk comes with per-tenant circuit breakers?
22. Why doesn't an `OPEN`-capable circuit cap RPS while `CLOSED`?
23. Why must retries also pass through the rate limiter?
24. With 10 pods each capped locally at 100 req/s, how much traffic can reach the provider?
25. Why don't per-process token buckets enforce global provider quotas?
26. Why avoid flushing entire backlogs when the provider recovers?
27. Can fallbacks fabricate payment success?
28. Which metrics reveal retry amplification?
29. How should a client act when `Retry-After` exceeds the caller's deadline?
30. What scenarios belong in a resilience game day?

**Answer hints:** (1) Retries add load right while a dependency is degraded. (2) 27. (3) Avoids multiplying attempts across layers. (4) Retries re-attempt; timeouts bound waits; breakers fail fast when unhealthy. (5) Arrivals/sec vs. concurrent in-flight calls. (6) Threads/connections/streams/capacity. (7) Prevent unbounded queues. (8) Quota vs. unavailability. (9) `delay-seconds` or `HTTP-date`. (10) Violates quota and prolongs outages. (11) Clients retry in lockstep. (12) Spreads retry times out. (13) Per-call cap vs. aggregate retry traffic cap. (14) Prevents unbounded total operation time. (15) `UNKNOWN`. (16) Whenever remote effects may already have executed. (17) `CLOSED`/`OPEN`/`HALF_OPEN`. (18) No, only bounded probes. (19) Avoid tripping breakers on tiny sample sizes. (20) Because the provider was never called. (21) State/cardinality explosion. (22) It only halts traffic when `OPEN`, not pacing traffic while `CLOSED`. (23) Retries consume upstream capacity too. (24) 1,000 req/s. (25) Each process has its own bucket. (26) Recovery storms. (27) No. (28) Attempts/operation, retry share, logical goodput, `429`/`503`. (29) Skip synchronous retries; fail/defer per contract. (30) `Retry-After`, `503`, slow calls, breakers, rate limits, budgets, cancellation, `UNKNOWN`/idempotency, recovery.

### 19.2. Implementation Checklist

- [ ] Single retry owner with explicit max attempts and overall deadline.
- [ ] Retries restricted to allowlisted transient errors on replay-safe operations.
- [ ] `POST`/write calls carry stable idempotency keys, immutable payloads, and provider dedup contracts.
- [ ] Post-write timeouts mark `UNKNOWN` and route to lookup/reconciliation/manual review.
- [ ] Capped exponential backoff with jitter; `Retry-After` honored per RFC/provider contract.
- [ ] Per-operation attempt cap, shared retry budget, and propagated deadlines.
- [ ] Rate limiters scoped to provider/account/operation quotas rather than pod-local alone when quotas are global.
- [ ] Concurrency bulkheads, bounded queues/admission waits, and load shedding configured.
- [ ] Circuit breakers tuned with failure/slow thresholds, minimum calls, sliding windows, open wait, and half-open probes.
- [ ] Local admission errors, expected `4xx`, caller cancellations, and schema bugs excluded from provider failure counts per policy.
- [ ] Retries pass through limiter/circuit/bulkhead; permits release only after body completion/cancel cleanup.
- [ ] Fallbacks never fake payment/auth success; optional fallbacks expose freshness/contract semantics.
- [ ] Telemetry tracks retries, attempts/operation, breaker state, limiter/bulkhead rejections, pool pending, and `UNKNOWN` age.
- [ ] Alerts watch retry amplification, `429`/`503`, `OPEN` breakers, queue/pool saturation, and business impact.
- [ ] Runbooks cover `429`/`503`/outages, mitigation, and phased recovery ramp-up.
- [ ] Tests cover `Retry-After` seconds/dates/malformed values, `503`, permanent TLS/auth failures, deadlines, and exhausted retry budgets.
- [ ] Tests verify `CLOSED`→`OPEN`→`HALF_OPEN`→`CLOSED`/`OPEN` and ensure local rejections never trip breakers.
- [ ] Tests cover multi-replica shared quotas, fairness, bursts, slow providers, and recovery backlogs.
- [ ] Fault injection runs solely against approved fake/sandbox/test targets with explicit abort criteria.
- [ ] Post-incident reviews record root causes, amplification factors, customer impact, and corrective owners.

### 19.3. References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — `429`, `503`, `Retry-After`, method semantics, and status codes.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — specification of `429 Too Many Requests`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — caching semantics for safe read fallbacks.
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) — state machine, sliding windows, failure/slow-call rates.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry) — max attempts, wait durations, and retry predicates.
- [Resilience4j — RateLimiter](https://resilience4j.readme.io/docs/ratelimiter) — refresh periods, permits, and timeouts.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead) — semaphore/thread-pool bulkheads.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP pipelines, status handling, and cancellation.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` and synchronous HTTP adapters.
- [Reactor — Retry API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html) — `retryWhen`, backoff, and jitter.
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — overload, retries, backpressure, and cascading failures.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — admission control, load shedding, and capacity.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — SLO-driven alerts and error budgets.
- [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — designing retries, backoff, jitter, and timeouts.
- [Microsoft Azure Architecture Center — Throttling pattern](https://learn.microsoft.com/azure/architecture/patterns/throttling) — quota/rate limiting.
- [Microsoft Azure Architecture Center — Bulkhead pattern](https://learn.microsoft.com/azure/architecture/patterns/bulkhead) — isolating resource pools.
- [Martin Fowler — CircuitBreaker](https://martinfowler.com/bliki/CircuitBreaker.html) — circuit breaker pattern.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — latency distributions and alert metrics.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — controlled HTTP failures and fault injection.
