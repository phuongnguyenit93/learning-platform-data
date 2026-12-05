# Bounded Retries, Exponential Backoff, and Rate Limiting

A service broker frequently calls external systems to provision, update, bind, or deprovision resources. Those systems may become temporarily overloaded, return rate-limit errors, drop connections, or respond slowly. Retrying helps overcome transient failures, but if retries are unbounded or many clients retry continuously at once, the broker can overload the provider further and amplify an outage.

A safe retry policy must bound attempt counts, total elapsed time, call rates, and concurrent operations. Exponential backoff with jitter reduces the chance that many workers call again at the exact same instant. Rate limiting controls inbound traffic to the broker and outbound calls to providers. Idempotency ensures that resending the same intent does not create extra resources or repeat unintended side effects.

In the `SPRING_CLOUD_SERVICE_BROKER` module, these mechanisms must work alongside the Open Service Broker API (OSB API) contract, the operation store, and Spring reactive processing. This lesson focuses on selecting retryable failures, designing bounded backoff, honoring `Retry-After`, applying fair rate limits, and implementing safe retries when the provider's outcome is unknown.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish platform retries, internal broker retries, and operation polling.
- Classify transient errors, permanent errors, and unknown-outcome errors.
- Design retry counts, per-attempt timeouts, total deadlines, and retry budgets.
- Calculate bounded exponential backoff and add jitter.
- Handle `Retry-After` and HTTP `429 Too Many Requests`/`503 Service Unavailable`.
- Apply rate limiting and concurrency limits by tenant, provider, and operation type.
- Combine retries with idempotency keys, operation state, and reconciliation.
- Use Reactor `Retry` in Spring without blindly retrying side effects.

## 1. At Which Layers Do Retries Occur in a Service Broker?

An OSB flow can have retries triggered at several places. Clearly define which layer owns retries for each concern so the same request is not multiplied across layers.

| Layer | Who Retries? | Example | What to Control |
|---|---|---|---|
| Platform → broker | Cloud Foundry or platform resending a request after lost response/transient error | Resending `PUT` provision for the same `instance_id` | The broker must handle idempotently and recognize the existing operation. |
| Broker → provider | Provider adapter re-calling a database/cloud API | Provider returns `429` or `503` | Error classification, backoff, retry budget, and provider-side idempotency. |
| Worker/queue | Worker re-receiving a message after restart or visibility timeout | Provision message redelivered | Atomic claim, lease, and idempotent step execution. |
| Platform polling | Platform calling `last_operation` to read status | Polling an operation that is `in progress` | This is a state query, not re-running provision/update. |
| User/automation | User initiating a new request after seeing an error | Retrying binding creation after fixing configuration | Distinguish a new intent from a retry of an old operation. |

A single request can cross multiple layers. For example, the platform sends a provision request, the broker returns `202 Accepted`, the worker calls the provider and receives `503`, and then the worker retries. Meanwhile, the platform polls `last_operation`. Polling must never trigger additional database creation commands; the worker is the component responsible for provider retries.

### 1.1. Do Not Retry the Same Work at Every Layer

If `WebClient` retries three times, the worker retries three times, and the platform also resends the request three times, one failure can generate far more calls than intended. Assign one layer to own retries for each operation type, publish deadlines to external callers, and propagate idempotency identity end-to-end.

For example, the worker owns provider retries in an async operation. The platform only polls status and only resends the initial provision request if the original response was lost; when it resends, the broker looks up `instance_id` and answers consistently with the persisted operation.

## 2. Classifying Errors Before Deciding to Retry

Not every error can be resolved by resending the request. Retries help only when the cause is likely transient and the operation can be re-executed safely.

| Error Category | Examples | Action |
|---|---|---|
| Request / permanent error | Malformed JSON, parameters out of bounds, invalid service/plan | Do not auto-retry; return error so client fixes the request. |
| Authentication / authorization error | Wrong credentials, expired token, unauthorized tenant | Do not hammer with retries; fix credentials or permissions. |
| State conflict | Instance currently updating, binding ID bound to different config | Re-read state or return conflict; do not loop-retry immediately. |
| Identifiable transient error | HTTP `429`, `502`, `503`, `504`, connection refused before sending request | Bounded retry with backoff and rate-limit compliance. |
| Timeout / unknown outcome | Provider may have executed command but response was lost | Reconcile or look up resource/operation before retrying. |
| Programming / config bug | Null mapping, wrong endpoint, missing static config | Halt retries, record error, and fix root cause. |

### 2.1. HTTP Status Is Only a Signal, Not the Entire Decision

A guiding table when calling providers:

| Status / Error | Usually Retryable? | Condition |
|---|---|---|
| `408 Request Timeout` | Possibly | Only when the operation is idempotent or the prior outcome was verified. |
| `429 Too Many Requests` | Yes | Honor `Retry-After`, rate limits, and retry budget. |
| `500 Internal Server Error` | Possibly in some cases | Must understand whether the provider may have already executed the side effect. |
| `502 Bad Gateway` | Possibly | Backoff; verify outcome if the request carries a side effect. |
| `503 Service Unavailable` | Yes | Honor `Retry-After` if present. |
| `504 Gateway Timeout` | Possibly, but outcome often unknown | Look up status before resending create/update commands. |
| `400 Bad Request` | No | The request must be fixed. |
| `401 Unauthorized` / `403 Forbidden` | No under normal auto-retry | Fix credentials/permissions; rapid retries will not help. |
| `404 Not Found` | Depends on operation | Could be a config error or expected state; must check provider contract. |
| `409 Conflict` | Do not retry immediately | Read latest state, resolve conflict, then decide. |

Do not apply this table mechanically to every provider. Some APIs use `409` for a transient state, or return `500` after a side effect has already completed. Adapters must map errors according to provider documentation and operation type.

### 2.2. Distinguishing Definite Failures from Unknown Outcomes

Suppose the broker sends a database creation command and waits for the provider response. The connection drops after the request was sent. There are at least two possibilities:

1. The provider never received or executed the command.
2. The provider created the database, but the response was lost.

If the broker sends a new create command when the provider does not support idempotency, it can create a duplicate resource. Therefore, a timeout after sending a request must be treated as `outcome unknown` until the broker looks up by resource name, provider request ID, or idempotency key.

For unknown outcomes, transition the operation to an internal state such as `RECONCILING`; do not mark it `FAILED` immediately and do not retry blindly.

## 3. Bounding Attempt Counts and Total Time

Retries must have a stopping point. Without bounds, workers can hold resources, queues, and connections indefinitely while the platform waits on an operation that never finishes.

A policy typically needs the following bounds:

- **Maximum attempts:** whether it counts retries after the initial call or total attempts; must be explicitly defined.
- **Per-call timeout:** maximum wait time for a single provider request.
- **Total deadline:** maximum elapsed time for the entire operation or retry group.
- **Maximum backoff:** wait interval capped at a threshold.
- **Retry budget:** limit on total retries within a time window or across a group of operations.
- **Concurrency limit:** limit on simultaneous provider calls.

Illustrative policy parameters for a provider call:

| Parameter | Example Value |
|---|---:|
| Per-call timeout | 4 seconds |
| Max retries | 3 |
| Initial backoff | 250 ms |
| Max backoff | 4 seconds |
| Jitter | 50% |
| Total operation deadline | 30 seconds |

These are only illustrative starting values, not defaults suitable for every service. Provisioning a database may require a longer deadline than reading a catalog; likewise, a synchronous operation should not hold an HTTP request open for a long duration just to wait out retries.

### 3.1. Distinguishing Attempt vs. Retry

If configured with a maximum of 3 retries, the total number of calls can be 4: one initial call plus three retries. Documentation, metrics, and code must use the same counting convention. For example, `attempt=1` can denote the initial call while `retry_count=0` indicates no retries yet. Avoid naming a variable `maxAttempts` in one place while interpreting it as retry count elsewhere.

### 3.2. Total Deadline Must Include Wait Time

Suppose three retries have backoffs of 1, 2, and 4 seconds, plus provider wait time on each call. The total operation can exceed the deadline even if each individual request has its own timeout. The broker must account for call time, backoff time, and reconciliation time together.

When the deadline expires, you cannot necessarily conclude the provider failed. If the final request was sent and timed out, the operation may still need reconciliation to determine its final state before returning `failed`.

## 4. Exponential Backoff and Jitter

Exponential backoff increases the wait duration after each failure. A basic formula:

`d_n = min(d_max, d_0 * 2^n)`

Where:

- `d_0` is the initial wait interval.
- `n` is the number of retries already performed, starting from 0.
- `d_max` is the maximum wait cap.
- `d_n` is the wait interval before the next retry.

Example with `d_0 = 500 ms`, `d_max = 8 s`:

| Retry Attempt | Backoff Without Jitter |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| 5 | 8 seconds |
| 6 onward | 8 seconds |

Backoff reduces pressure on the provider because requests are not resent continuously. However, if many workers fail at the same instant, all of them may wake up together after 1 second, then 2 seconds, then 4 seconds. This phenomenon is known as synchronized retries or a thundering herd.

### 4.1. Adding Jitter

Jitter adds randomness to the wait interval so workers do not retry at the exact same moment. One approach uses full jitter:

`d_n_jitter = random(0, min(d_max, d_0 * 2^n))`

Where `random(0, x)` is a uniformly distributed random value between 0 and `x`. Another approach applies jitter around the base backoff value. What matters is that the final wait interval still respects caps and deadlines.

For example, if the base backoff is 4 seconds with full jitter, one worker might wait randomly between 0 and 4 seconds—say 1.3 seconds, while another waits 3.7 seconds; calls are spread out over time.

### 4.2. Choosing Appropriate Backoff

- For rate-limit errors, prioritize the provider's `Retry-After` if present, then apply internal policy bounds.
- For overload errors, use sufficiently large backoff and jitter to relieve pressure.
- For brief network blips, a smaller backoff may fit, while still remaining bounded.
- For long-running background operations, persist `next_attempt_at` and let a scheduler/worker handle it; do not keep a thread sleeping during backoff.
- For non-retryable errors, apply no backoff because there is no next attempt.

## 5. `Retry-After` and HTTP 429/503

Providers may return `429 Too Many Requests` or `503 Service Unavailable` with a `Retry-After` header instructing the client to wait before sending the next request.

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/json

{
  "error": "rate_limit_exceeded",
  "message": "Too many requests"
}
```

The value `10` denotes the number of seconds to wait. `Retry-After` can also carry an HTTP-date. Clients must parse both formats per HTTP semantics and fall back to internal backoff policy for invalid values.

### 5.1. Combining `Retry-After` with Internal Backoff

If the provider asks to wait 10 seconds while internal backoff is 2 seconds, the broker must not call again after 2 seconds. The retry timestamp must honor the provider's guidance while staying within the total deadline and retry budget. If `Retry-After` exceeds the remaining deadline, the broker may defer the operation or end the attempt per policy; it must not ignore the header and continue adding load.

A practical rule is to pick a wait interval no shorter than `Retry-After`, then add appropriate jitter if policy permits without retrying earlier than the provider requested. For an HTTP-date, compute the delta against current time and handle clock skew cautiously.

### 5.2. Two Distinct Directions of `Retry-After`

Within a broker there are two separate flows:

1. **Provider → broker:** the provider returns `Retry-After` in a `429`/`503` response; the broker uses it to schedule the next provider call.
2. **Broker → platform:** the broker returns `Retry-After` when the platform polls `last_operation` or when the broker rate-limits requests; the platform uses it to know how long to wait.

Do not blindly copy the provider's header directly to the platform if its meaning and timing no longer fit. The broker must construct responses conforming to the OSB API contract and its own polling policy.

## 6. Retry Budgets: Preventing Retries from Amplifying Outages

Per-operation retry limits can still generate massive load when thousands of operations fail simultaneously. A retry budget caps the total volume of retries in a system over a time window.

For example, a broker might allow at most a certain number of extra retries per 100 original requests within a sliding window. When the budget is exhausted, new requests are not automatically retried until the budget recovers. Depending on criticality, the broker can transition the operation to `RETRY_WAIT`, `RECONCILING`, or `FAILED` once no safe retry path remains.

Retry budgets can be partitioned by:

- Provider or cloud account, so one overloaded dependency does not affect the entire system.
- Operation type, since provision carries a different cost than catalog reads.
- Tenant or service plan, so one tenant does not consume the entire budget of other tenants.
- Entire broker, to protect overall system resources.

Do not treat a retry budget as an inbound request limit. Original requests and retry requests must be tracked separately to expose failure-driven amplification.

## 7. Rate Limiting: Controlling Request Rates

Rate limiting determines how many requests a client or group of clients may send within a time interval. Its goal is to protect the broker, providers, and other tenants from excessive traffic.

Brokers typically need limits in two directions:

- **Inbound rate limit:** controls requests from platforms to the broker, such as catalog, provision, binding, and polling.
- **Outbound rate limit:** controls calls from the broker to providers, such as database management APIs or cloud accounts.

Both directions can use different limits. A platform may send many polling requests while a provider allows only a handful of resource-creation operations per second.

### 7.1. Common Algorithms

| Algorithm | How It Works | Pros | Notes |
|---|---|---|---|
| Fixed window | Counts requests in fixed intervals, e.g., per minute. | Simple, easy to implement. | Can allow bursts at window boundaries. |
| Sliding window | Counts requests in a rolling time window. | Smoother limiting than fixed window. | Requires storing/estimating timestamped counts. |
| Token bucket | Tokens refill steadily; each request consumes a token. | Allows bounded bursts while controlling average rate. | Requires synchronizing buckets across multiple replicas. |
| Leaky bucket | Requests drain at a steady rate through a queue. | Smooths bursts and stabilizes load. | Queue must be bounded; latency can increase. |

Token bucket is often well-suited for illustrating broker rate limits. Suppose a bucket has a capacity of 20 tokens and refills at 5 tokens per second. A burst of up to 20 requests can be accepted when the bucket is full; over the long run, the average rate remains capped around 5 requests/second.

### 7.2. Rate Limit Scoping

Do not limit solely by IP if multiple tenants or platform clients share a proxy. You can combine keys:

- Authenticated platform/client identity.
- Tenant or organization.
- Service ID and plan ID.
- Provider account or endpoint.
- Operation type: read, provision, update, bind, deprovision, polling.

For instance, catalog `GET` can have a higher quota than provision because catalog reads do not create resources. Polling can be limited separately so a single operation does not generate excessive status-read requests. Deprovision should receive sufficient priority so users can still release resources when the system is under load.

### 7.3. Responding When Rate Limits Are Exceeded

When the broker rejects a request due to rate limiting, the response typically uses `429 Too Many Requests` and may include `Retry-After` to tell the client when to try again. The response should contain a stable error code and safe description.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/json

{
  "error": "RateLimitExceeded",
  "description": "Request limit exceeded; please try again later"
}
```

This example illustrates a broker rate-limit response. When applying it to the OSB API, ensure the status and error body match the endpoint and protocol version. Do not return `202 Accepted` if the broker has not actually accepted the operation.

### 7.4. Distributed Rate Limiting

If a broker runs multiple replicas, rate limiters keeping buckets in each JVM's local memory allow a higher aggregate limit than intended. For example, 4 replicas each allowing 10 requests/second can permit nearly 40 requests/second.

For a global quota, use a shared state store or a gateway/rate-limit service capable of distributed coordination. Token updates must be atomic so two replicas do not consume the same token. If the rate limiter depends on Redis or a database, define behavior when that store itself is unavailable: fail-open preserves availability at the risk of overload; fail-closed protects quotas at the risk of rejecting valid requests. Decide based on criticality and monitor it closely.

## 8. Concurrency Limits and Protecting Providers

Rate limits cap request rate over time; concurrency limits cap how many operations run simultaneously. The two mechanisms complement each other.

For example, a provider permits 10 requests/second, yet each provision takes 30 seconds. If the broker does not bound concurrency, in-flight requests can accumulate rapidly and exhaust connections, threads, or provider quotas.

A broker can use:

- Semaphores/bulkheads per provider or operation type.
- Concurrency caps within reactive pipelines.
- Durable queues with a fixed worker pool.
- Limits on active operations per tenant.
- Circuit breakers to temporarily pause calls to a dependency when failure rates cross a threshold.

A circuit breaker is not the same as retries or rate limiting. Retries resend a request after failure; rate limits control request rate; concurrency limits control active work; a circuit breaker temporarily blocks calls to an unhealthy dependency so the system can recover.

Do not hold a semaphore permit during backoff when the worker is not performing I/O. Release the slot when transitioning the operation to `RETRY_WAIT`, then re-claim a slot when `next_attempt_at` arrives.

## 9. Combining Retries with Idempotency

Retries are safe only when repeating the same intent does not produce duplicate side effects. That is why retries and idempotency must be designed together.

### 9.1. Use Stable Identifiers

In the OSB API, `instance_id` and `binding_id` are platform-supplied resource identifiers. The broker can combine them with the operation type and request fingerprint to recognize equivalent requests.

For provider APIs, if idempotency keys are supported, the broker should derive a stable key for the operation and reuse that exact key across every retry. Do not generate a new key on each attempt, as the provider could treat each attempt as an independent resource-creation request.

### 9.2. Persist State Before Side Effects

Before calling the provider, the broker should save the operation and idempotency identity in a durable store. On worker restart or queue redelivery, the worker queries the operation to see how far execution has progressed.

An internal record may contain:

```json
{
  "operation_id": "provision-901",
  "instance_id": "instance-123",
  "idempotency_key": "broker:provision:instance-123",
  "attempt": 2,
  "max_retries": 3,
  "state": "RETRY_WAIT",
  "next_attempt_at": "2026-11-27T10:15:00Z"
}
```

This is an example of internal data, not an OSB API response. Never store raw secrets in idempotency records or logs.

### 9.3. Timeouts Must Reconcile Before Retrying Side Effects

If the provider times out after receiving a resource creation command, the broker looks up by idempotency key, provider operation ID, or stable resource name. Resend the command only after confirming the provider has not executed it or the prior operation has ended. If the resource already exists and matches the request, the broker proceeds to update state instead of recreating it.

### 9.4. Do Not Retry Business Errors

For instance, a plan does not permit scaling storage from 100 GB to 2 TB. Retrying the same request will not magically give the plan more capacity. The broker returns an appropriate error, persists the error code, and stops retrying. The user must modify the request or select a different plan.

## 10. Designing Worker Retries for Asynchronous Operations

For long-running provision/update/deprovision operations, the broker should persist the next retry timestamp instead of calling `Thread.sleep` or keeping an HTTP request open.

A reference worker workflow:

1. Claim a `QUEUED` operation via an atomic update.
2. Read `attempt`, deadline, idempotency key, and `next_attempt_at`.
3. If the retry timestamp has not arrived yet, return the operation to a scheduled queue or yield the worker.
4. Call the provider within the per-attempt timeout.
5. On success, verify the result, save the provider resource ID, and transition the operation to a terminal state.
6. On a transient error, check the retry budget, compute backoff/jitter, and persist `RETRY_WAIT` with `next_attempt_at`.
7. On timeout or unknown outcome, transition to `RECONCILING` and query the provider before deciding.
8. On a permanent error or exhausted retry budget, terminate the operation per policy and update the instance state accurately.

```mermaid
flowchart TD
    A[Claim operation] --> B[Check deadline and retry budget]
    B --> C[Call provider with timeout]
    C --> D{Outcome?}
    D -->|Succeeded| E[Verify and save result]
    E --> F[SUCCEEDED]
    D -->|Transient error| G{Retry budget left?}
    G -->|Yes| H[Compute backoff + jitter / Retry-After]
    H --> I[Save next_attempt_at]
    I --> J[RETRY_WAIT]
    J --> A
    G -->|No| K[FAILED or intervention needed]
    D -->|Unknown timeout| L[RECONCILING]
    L --> M[Look up provider]
    M -->|Already completed| E
    M -->|Not executed, retryable| G
    M -->|Cannot determine| N[Alert and keep reconciliation-required state]
```

If the platform already received `202 Accepted`, the broker reports `in progress` in `last_operation` while the worker is retrying or reconciling. Once the operation ends, the broker returns `succeeded` or `failed`. Never let platform polling re-trigger workers.

## 11. Integrating Retries with Reactor in Spring

Reactor provides `Retry` and `retryWhen` to configure retries on a publisher. Place retries around the exact retryable call, bound the count, and filter exception types.

Illustrative example:

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<ProviderResult> provision(ProvisionCommand command) {
    Retry retryPolicy = Retry.backoff(3, Duration.ofMillis(250))
            .maxBackoff(Duration.ofSeconds(4))
            .jitter(0.5)
            .filter(this::isRetryableProviderFailure)
            .onRetryExhaustedThrow((spec, signal) -> signal.failure());

    return Mono.defer(() -> providerClient.create(command)
                    .timeout(Duration.ofSeconds(4)))
            .retryWhen(retryPolicy);
}
```

The example uses at most three retries after the initial call, backing off from 250 ms to 4 seconds with 50% jitter. `isRetryableProviderFailure` must permit only safely classified failures; do not pass every exception into retries. `Mono.defer` creates a fresh invocation on every subscription/retry.

This snippet only illustrates a single retryable provider call. In a real system, `providerClient.create(command)` must pass the same stable idempotency key on every attempt. If a timeout makes the outcome unknown, the predicate should not retry directly; transition to reconciliation instead. A total operation deadline is also needed outside the per-attempt timeout.

### 11.1. Example Error Filter

A predicate can inspect normalized exception types produced by the adapter:

```java
private boolean isRetryableProviderFailure(Throwable error) {
    if (error instanceof ProviderRateLimitedException) {
        return true;
    }
    if (error instanceof ProviderUnavailableException) {
        return true;
    }
    if (error instanceof ProviderOutcomeUnknownException) {
        return false; // Route to reconciliation; do not blindly resend.
    }
    return false;
}
```

Adapters should translate HTTP responses and network errors into exceptions with clear semantics. For instance, `ProviderRateLimitedException` can carry the retry timestamp from `Retry-After`; the scheduler must honor that timestamp instead of relying purely on default backoff.

### 11.2. Do Not Block During Backoff

Do not call `Thread.sleep()` or `block()` on reactive request paths to wait out retries. Reactor schedules delays without parking request-handling threads. For operations spanning many seconds or minutes, persisting `next_attempt_at` in the operation store and letting a worker scheduler execute the next attempt is a much better approach.

### 11.3. Retries Do Not Replace Rate Limiters

`Retry.backoff` governs retry timing for a single publisher; it does not bound the total request count across all publishers or all replicas. Combine it with system-wide rate limiters, concurrency limiters, and retry budgets.

## 12. Distinguishing Operation Retries from OSB Polling

The OSB API supports asynchronous processing when the platform sends `accepts_incomplete=true` and the broker returns `202 Accepted`. The platform uses the `last_operation` endpoint to read operation status.

| Activity | Purpose | Causes Side Effects? |
|---|---|---|
| Retry provider call | Re-run a provider call step after a transient failure | Possibly; requires idempotency. |
| Worker retry operation | Resume a persisted operation | Possibly; must check state and completed steps. |
| Platform polling `last_operation` | Read operation status | No; read-only status lookup. |
| Platform retrying initial request | Recover when broker response is lost | Broker looks up `instance_id`/`binding_id` and existing operation first. |

The broker can return `Retry-After` in polling responses to advise the platform to wait longer between checks. This value is unrelated to how many times the worker will retry the provider. Both policies must be tracked separately.

If an operation must run asynchronously yet the platform did not send `accepts_incomplete=true`, the broker must follow the OSB API contract—typically rejecting with `422 Unprocessable Entity` and the `AsyncRequired` error. Do not hold a synchronous connection open for long periods just to retry repeatedly.

## 13. Combined Example: Provider Returns 429 During Provision

The platform requests provisioning a PostgreSQL instance and accepts async execution. The broker authenticates the request, validates the plan/parameters, writes the instance and operation, and returns `202 Accepted` with an operation ID.

The worker calls the provider. The provider returns `429 Too Many Requests` with `Retry-After: 8`.

The broker executes:

1. Classifies the error as a transient rate limit.
2. Verifies the operation still has remaining deadline and retry budget.
3. Computes a retry time no earlier than 8 seconds later, with jitter if policy allows.
4. Saves the attempt, `next_attempt_at`, and error code; transitions the operation to `RETRY_WAIT`.
5. Releases the concurrency slot while waiting.
6. Returns `in progress` when the platform calls `last_operation`.
7. When the retry time arrives, a worker claims the operation and calls the provider with the same idempotency key.
8. If the provider creates the resource successfully, the broker saves the resource ID and transitions the operation to `SUCCEEDED`.
9. If rate-limited until the budget is exhausted, the broker stops automatic retries, raises an alert, and terminates the operation per policy after determining provider state.

If the first provider request timed out instead of returning `429`, the broker must query the provider before retrying because the database may already have been created. Do not apply the same rule to every failure simply because they all caused the current call to fail.

## 14. Observability and Operations for Retries/Rate Limits

Metrics to monitor:

- Original requests vs. retry counts, broken down by provider, endpoint, and operation type.
- Rates of transient errors, permanent errors, and unknown outcomes.
- Mean and p95 retry counts per operation.
- Total operation duration and time spent in `RETRY_WAIT`.
- Counts of `429` and `503` responses and applied `Retry-After` durations.
- Remaining token bucket capacity, rate-limited request counts, and quota utilization.
- In-flight operations, active workers, and queue depth.
- Remaining retry budget and operations escalated to manual handling.
- Operations stuck in `RECONCILING` for too long.

Logs should include `operation_id`, `instance_id`, provider request ID, attempt number, delay, normalized error code, and next retry timestamp. Never log passwords, tokens, or full parameters containing secrets. Use correlation IDs to link platform requests, worker operations, and provider calls.

Alerts should fire when retry rates spike abnormally, retry budgets deplete, providers continuously return `429`/`503`, queues grow rapidly, or operations remain in `RETRY_WAIT`/`RECONCILING` past their deadlines. When a provider is overloaded, you can lower concurrency, trip circuit breakers, or pause lower-priority operation types.

## 15. Common Design Mistakes

- **Infinite retries:** workers never terminate and hold resources indefinitely.
- **No jitter:** many workers retry in lockstep and create a thundering herd.
- **Retrying every exception:** request errors, bad credentials, or code bugs repeat pointlessly.
- **Ignoring `Retry-After`:** the broker keeps calling the provider earlier than requested.
- **Generating a new idempotency key on every attempt:** the provider treats each try as a new operation and may create duplicate resources.
- **Blindly retrying timeouts:** the provider may have completed the side effect before the response was lost.
- **Rate limiting only in each replica's local memory:** total quota scales with replica count and exceeds provider limits.
- **No concurrency limits:** request rate looks compliant while simultaneous in-flight operations overwhelm capacity.
- **Holding workers/threads during backoff:** lowers throughput and ties up resources unnecessarily.
- **Confusing polling with retries:** every `last_operation` poll from the platform triggers another provider call.
- **Not separating original requests from retries in metrics:** hides retry storms and load amplification.
- **No deadline or retry budget:** a failing dependency causes unbounded queue buildup.

## 16. Retry Policy Checklist

- [ ] Identify the layer responsible for retries on every call.
- [ ] Classify transient, permanent, and unknown-outcome errors.
- [ ] Explicitly define total attempts vs. retry counts.
- [ ] Set per-call timeouts and total operation deadlines.
- [ ] Use bounded exponential backoff with jitter.
- [ ] Honor the provider's `Retry-After`.
- [ ] Enforce retry budgets at both operation and system levels.
- [ ] Use a stable idempotency key across all attempts.
- [ ] Reconcile provider state before retrying side effects with unknown outcomes.
- [ ] Apply rate limits by client/tenant/provider and operation type.
- [ ] Use concurrency limits, bulkheads, or circuit breakers where needed.
- [ ] Durably persist `attempt`, `next_attempt_at`, and operation state.
- [ ] Never use `Thread.sleep()`/`block()` on reactive request paths.
- [ ] Separate `last_operation` polling from worker retries.
- [ ] Have metrics, logs, and alerts for retry storms, exhausted budgets, and stuck operations.
- [ ] Test queue redelivery, provider `429`/`503`, timeouts, and repeated requests.

## 17. Self-Practice Exercises

### Exercise 1: Calculate Backoff

A provider adapter uses an initial backoff of 300 ms, multiplier 2, and cap of 5 seconds. Calculate the base wait interval for the first five retries. Then describe how jitter helps reduce a thundering herd.

### Exercise 2: Classify Timeouts

The broker sends a database creation command; the provider receives the request, but the response times out. Explain why the creation command should not be resent immediately, and which data should be used for reconciliation.

### Exercise 3: Handle `Retry-After`

The provider returns `429` with `Retry-After: 12`, while the operation's internal backoff is 2 seconds. How should the broker choose the retry timestamp? What should happen if only 5 seconds remain in the total deadline?

### Exercise 4: Design Rate Limits

A broker has 3 tenants sharing a single provider account. Propose a token bucket allocation strategy so one tenant cannot exhaust the entire quota while still respecting the provider's overall limit.

### Exercise 5: Reactor Retry

Write a `Mono` pipeline using `Retry.backoff` with at most three retries, jitter, per-attempt timeout, and a predicate that only allows retrying rate-limit or provider-unavailable errors. Explain how unknown-outcome errors are handled separately.

## Conclusion

Retries are helpful when failures are transient and operations can be repeated safely, provided they are bounded by attempt counts, per-call timeouts, total deadlines, and retry budgets. Exponential backoff with jitter spreads retry timing; `Retry-After` lets the broker respect provider capacity; rate limiting and concurrency limits protect both the broker and backing services. Combining these mechanisms with idempotency keys, durable operation state, and reconciliation allows Spring Cloud Service Broker to recover from failures without causing retry storms or duplicating resources.
