# Overload responses and guiding clients to back off

## 1. Overload responses are part of resource management

When requests arrive faster than a service can process them, it must protect CPU, heap, threads, sockets, connection pools, and dependencies. Continuing to accept requests and queuing them makes the service retain ever more objects and resources while latency climbs. Eventually, requests time out, retries drive load higher, and the service may lose the ability to recover.

A well-designed overload response helps:

- Reject early before allocating expensive resources.
- Distinguish caller-specific quotas from shared service capacity.
- Provide timing or signals for clients to slow down.
- Prevent synchronized client retries and retry storms.
- Preserve capacity for health checks, cleanup, and critical traffic.
- Allow clients to terminate requests cleanly when insufficient deadline remains.

Overload responses do not create extra capacity. They are part of admission control and backpressure: the server signals that the current request cannot be accepted yet, and the client adjusts rate or concurrency so the system returns to stability.

## 2. Distinguishing caller quotas from service overload

Two situations can both lead to request rejection yet require different signals.

| Situation | Example | Common HTTP signal | Scope client should throttle |
|---|---|---|---|
| Caller exceeds quota | An API key sends too many requests in a time window | `429 Too Many Requests` | The limited API key, tenant, user, or route |
| Service lacks temporary capacity | Worker pool full, slow downstream, service shedding load | `503 Service Unavailable` | The affected origin/service or workload class |
| Payload exceeds limit | Upload exceeds max body size | `413 Content Too Large` | Shrink payload; do not retry verbatim |
| Invalid request | Missing fields or bad format | `400 Bad Request` | Fix request; retrying will not help |
| Unauthorized/forbidden | Credentials lack permission | `401`/`403` | Fix authN/authZ; do not retry blindly |
| Gateway waited too long on upstream | Upstream timeout | `504 Gateway Timeout` | Retry only if safe and deadline remains |

Do not return `429` for every full internal queue if the caller did not breach an individual quota. `429` guides the client to throttle within its enforced identity or quota scope. `503` is more appropriate when the service cannot take additional shared load.

Likewise, never return `503` to mask an invalid payload request. Clients need to know whether waiting helps or input must be fixed.

## 3. 429 Too Many Requests

`429` indicates the server rejected the request because the client sent too many requests over an interval or exceeded an applied quota.

Quotas can be scoped by:

- API key or access token.
- User or tenant.
- IP/network identity.
- Endpoint or endpoint group.
- Operation cost class.
- Combined dimensions, e.g., tenant and route.

Responses should indicate the quota scope without leaking sensitive details. For example, clients may learn that the current API key or tenant hit a quota, without receiving info about other tenants' quotas.

When possible, return `Retry-After` so clients know when to try again. Clients must still apply backoff, jitter, and retry budgets because many requests may receive the exact same reset timestamp.

`429` does not mean the request was queued. Unless the API defines a separate queuing/durable acceptance contract, clients must treat the request as rejected and resubmit only if the operation is safe.

Per HTTP semantics for `429`, this response is not cacheable. If intermediate proxies or custom caches sit in the path, verify configurations so one caller's quota response is never served to another caller.

## 4. 503 Service Unavailable

`503` indicates the service is temporarily unable to handle the request. Causes may include:

- Worker/thread pool reached its limit.
- Queue reached capacity and admission control rejected.
- Database or downstream connection pool is exhausted.
- CPU is throttled or the service is overloaded.
- An essential dependency is unavailable.
- Service is in maintenance or draining.
- Load shedding triggered to protect the rest of the system.

`503` should be returned early once the server knows the request cannot be accepted in time. Never park a request on a thread waiting indefinitely for capacity at an unknown time.

If recovery can be estimated, the server can send `Retry-After`. If when capacity will return is unknown, `503` can still be returned without promising a specific time. Clients must use bounded backoff and stop retrying once deadlines or retry budgets run out.

Never let health endpoints and shutdown/control endpoints get stuck behind business request queues. A service must retain enough capacity for operations that help it recover and be orchestrated.

## 5. Retry-After: guiding when to try again

`Retry-After` is a response header expressing either:

- A delay in seconds.
- An HTTP-date indicating when to retry.

Delay example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
~~~

HTTP-date example:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 04 Dec 2026 12:30:00 GMT
~~~

This header is commonly useful with `429` and `503`. Clients must parse both formats, handle malformed or missing headers safely, and never retry earlier than the server requested.

`Retry-After` is a minimum wait guidance, not a guarantee the request will succeed afterward. The service may remain overloaded or quotas may stay exceeded.

If the `Retry-After` timestamp falls past the request deadline, the client should fail or return a pending status per contract. Never extend deadlines indefinitely just to honor a single retry.

### 5.1. Handling HTTP-dates and clock skew

HTTP-dates rely on wall clocks. Clients and servers may experience clock skew. When parsing:

- Use standard HTTP-date parsers instead of ad-hoc string parsing.
- If the response includes a `Date` header, use it to estimate clock offset if needed.
- Convert to a wait duration once, then use a monotonic clock to track elapsed wait.
- Clamp negative durations to zero and apply policy limits.
- If unparseable, fall back to bounded local backoff.

Never repeatedly call `System.currentTimeMillis()` to measure wait duration, because wall clocks can be adjusted mid-wait.

### 5.2. Combining Retry-After with jitter

If thousands of clients receive `Retry-After: 30`, they may all retry nearly simultaneously 30 seconds later. Add jitter after the server-requested time to spread retries:

- The server specifies the earliest retry time.
- Clients never send before that time.
- Clients add a small random delay after that mark.
- Jitter stays within retry budgets and request deadlines.
- If insufficient time remains, clients stop retrying.

Never add negative jitter that causes requests to fire earlier than `Retry-After`. Never clamp a long `Retry-After` below what the server asked for.

## 6. Rate limit headers and quota feedback

APIs may expose additional quota metadata via standardized RateLimit fields in RFC 9331:

- `RateLimit-Limit`: limit enforced under the current policy.
- `RateLimit-Remaining`: remaining quota reported by the server.
- `RateLimit-Reset`: time remaining before the quota window resets.

These headers help clients proactively slow down before hitting `429`. They are useful only when the server clearly defines scope, units, windows, and semantics.

Clients should note:

- Quotas may be shared across multiple processes/clients.
- A response may already be stale on arrival as other requests spend quota.
- `Remaining` is not a reservation for the next request.
- `Reset` does not guarantee full quota availability if other policies apply.
- Headers may be stripped or altered by proxies.
- Never infer another identity's quota from the current response.

If an API does not publish quota metadata, clients can still adapt using `429`, `503`, `Retry-After`, and latency. Never assume custom headers carry standard semantics unless defined by the API.

## 7. Overload response bodies

Response bodies should follow a stable structure so clients and operators can process them. Problem Details or a consistent API error schema works well.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
Cache-Control: no-store
X-Request-Id: req-8f21
~~~

~~~json
{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Request rate limit exceeded",
  "status": 429,
  "detail": "The current API key has reached its request quota.",
  "code": "RATE_LIMITED",
  "retryable": true,
  "scope": "api-key"
}
~~~

Useful fields:

- Stable machine-readable code.
- HTTP status.
- Request/correlation ID.
- Retryable hint if the API defines a clear contract.
- Quota or overload scope at a safe granularity.
- `Retry-After` in the header, not solely in the body.

Never include stack traces, internal hostnames, pool names, thread dumps, database addresses, or secrets in responses. Those belong in internal logs/traces.

Clients should not decide retries solely from human-readable `detail` strings. Rely on status codes, headers, and machine-readable codes.

## 8. Rejecting early before holding resources

Servers should check capacity at the admission point before allocating many objects or occupying downstream resources.

Example sequence:

1. Parse minimal required headers.
2. Authenticate caller and determine quota scope.
3. Check payload size and request deadline.
4. Check rate/concurrency/queue budgets.
5. Only after acceptance, allocate large buffers, acquire connections, or submit tasks.
6. If a later step fails, release reservations and return the appropriate response.

Do not read an entire upload into the heap before returning `413` or `429`. For streaming requests, check declared `Content-Length` if present, yet keep counting actual bytes because headers may be missing or untrustworthy.

Admission reservations must be released if the request is not enqueued or processing fails to start. If reservations leak, the service rejects requests despite capacity having been freed.

## 9. Overload signals should reflect the bottlenecked resource

Do not use a single threshold for every cause. Signals can include:

| Signal | What it suggests | Possibly appropriate response |
|---|---|---|
| Per-key request rate exceeds quota | Caller sending too fast | `429` |
| Concurrent request limit reached | Identity/workload capacity full | `429` or `503` depending on scope |
| Queue full | Workers cannot keep up with producers | `503` or internal reject |
| Database pool exhausted | Downstream capacity exhausted | `503` |
| Prolonged CPU throttling | Container lacks CPU budget | `503`/load shedding |
| Heap near limit or high GC pressure | Admitting more risks memory failure | Shed load early, usually `503` |
| File descriptors/sockets near limit | Native resources running dry | `503` or close related admission |
| Payload exceeds limit | Request itself exceeds bound | `413` |

Status codes must reflect the cause and API semantics, not just whichever metric crossed a threshold. A high heap metric alone does not indicate which caller breached a quota.

## 10. Server-side load shedding and recovery

Load shedding rejects a portion of requests to keep the service alive and give in-flight requests a chance to complete.

Common policies:

- Reject new requests when queues hit high-water marks.
- Reduce admission via concurrency permits.
- Reject best-effort workloads ahead of critical workloads.
- Cap high-cost payloads or operations.
- Reserve dedicated capacity for control/health traffic.
- Reopen admission gradually once resources return to safe zones.

Use hysteresis: close thresholds and reopen thresholds do not have to match. Toggling around one exact threshold causes the service to oscillate between accepting and rejecting.

Recovery should use gradual ramp-up. Once CPU/heap/connection pools recover, increase admission in steps while monitoring latency, error rates, and queue age. Opening full traffic at once can trigger a fresh overload wave.

Load shedding does not replace bounded queues, timeouts, cancellation, and cleanup. It prevents accepting excess new work; already-admitted tasks still follow their lifecycles.

## 11. Backpressure must propagate backward to producers

If the server returns `429`/`503` yet clients ignore it and keep sending at the same rate, overload does not subside. Backpressure works when signals propagate through layers:

- Server returns responses with appropriate status and `Retry-After`.
- HTTP clients reduce request rates or concurrency.
- Gateways do not retry infinitely.
- Consumers pause fetches when downstreams lack capacity.
- Internal producers wait on bounded permits or accept rejections.
- Inter-service queues have size and max-age bounds.
- Retry schedulers spread out resend timings.

An intermediate layer must never turn `429`/`503` into instant retries. If gateways, SDKs, and applications all enforce separate retry policies, one request can multiply into many downstream calls.

Designate one primary retry owner or divide responsibilities clearly, then enforce an overall end-to-end retry budget.

## 12. Exponential backoff

Exponential backoff lengthens wait intervals after each failure to relieve pressure on dependencies.

Typical policy:

- Short initial wait.
- Multiply delay by a factor on each subsequent failure.
- Cap at a maximum backoff.
- Stop when attempt budget or deadline expires.
- Combine with jitter so clients do not retry simultaneously.

For example, a base delay series might be 200 ms, 400 ms, 800 ms, 1.6 s, stopping at a cap. Actual values depend on dependency latency and recovery behavior.

Never retry in tight busy loops or very short fixed sleeps. Never hold threads idle during long waits when schedulers or asynchronous delays can be used.

Retries should happen only when errors are likely transient and operations are safe to replay. A `400` or `403` response is rarely fixed by backing off.

## 13. Jitter for retries

Jitter introduces randomness into wait times so clients do not synchronize retries.

Common variants:

- Full jitter: random delay from 0 up to the exponential backoff cap.
- Equal jitter: keep part of the base delay and add a random component.
- Decorrelated jitter: next delay depends on previous delay while staying within bounds.

With `Retry-After`, the server-supplied time is the earliest point. Add positive jitter past that point; never apply full jitter that could pick a wait shorter than `Retry-After`.

Avoid sharing one fixed random seed across the fleet if it causes clients to follow identical retry patterns. Randomness must be well-distributed while remaining capped and deadlined.

## 14. Retry only transient errors

Retry policies must consider status codes, operation semantics, and transport errors.

| Result | Common handling |
|---|---|
| `429` | Wait per `Retry-After` if present, lower rate/concurrency within quota scope |
| `503` | Back off, lower concurrency to origin, retry within retry budget |
| `502`/`504` | May retry if operation is safe and deadline remains |
| `408` | May retry safe requests; verify whether server already received partial request |
| `500` | Retry only per API policy and operation type |
| `400`/`401`/`403`/`404`/`413` | Usually never retry verbatim; fix input, credentials, or route |
| `501`/`505` | Usually never retry due to capability/protocol mismatch |
| Connection reset/timeout | Outcome may be unknown; retry only if operation tolerates duplicates |

Never treat every `5xx` as retryable. Server misconfigurations or schema bugs can fail repeatedly if clients blindly retry.

Never retry a response determined to be permanent simply because attempt budget remains.

## 15. Idempotency and duplicate-execution risks

A request timeout does not prove the server never executed side effects. The server may have committed to the database before the response was lost in transit. Resubmitting a payment or order-creation command can execute the side effect twice.

Principles:

- `GET`, `HEAD`, and contractually idempotent operations are easier to retry.
- `PUT` and `DELETE` are defined as idempotent in intended effect, though applications must still ensure implementations honor those semantics.
- `POST` is normally non-idempotent unless the API provides an explicit mechanism.
- Use a stable `Idempotency-Key` for side-effecting operations when supported by the API.
- The server stores outcomes bound to the key and replays the appropriate result on duplicates.
- Never generate a new key for each retry of the same logical operation.

`Idempotency-Key` must stay identical across retries of the same operation. Generating fresh keys per attempt defeats deduplication.

If an API lacks idempotency support and an operation has unsafe side effects, clients must not blindly retry after ambiguous outcomes. Query operation state or trigger reconciliation instead.

### 15.1. Bodies must be replayable

A streaming request may have partially consumed its `InputStream` when a connection resets. Clients cannot assume streams can rewind.

Before enabling retries on uploads or streaming requests, define how bodies replay:

- Small bodies can be buffered within memory limits.
- Large bodies can spool to quota-bounded, cleaned-up temp files.
- Body producers can supply a fresh stream per attempt.
- If the body cannot be recreated, mark the request non-retryable once sending starts.

Never buffer unboundedly just to enable retries; retry support must never push heap or disk usage past budget.

## 16. Retry budgets and capping total attempts

Retry budgets cap the extra load generated by retries. They apply at multiple levels:

- Max attempts per logical request.
- Max retry duration.
- Max retry ratio relative to original requests over a window.
- Dedicated token bucket for retry traffic.
- Per-dependency or per-tenant budgets.
- End-to-end budgets across the entire service chain.

For example, a client may allow at most two retries per request while still stopping early if insufficient deadline remains. Specific values depend on SLAs and dependency latency.

Do not let every layer retry multiple times independently without summing totals. If three layers each retry three times, one original request can multiply into far more downstream calls than expected.

Retry traffic should carry its own cap so it cannot drown out fresh requests as a service recovers. In some systems, prioritizing fresh requests over retries prevents stale backlogs from consuming all capacity.

## 17. End-to-end deadlines

A request should carry a total deadline covering:

- Admission or queue wait time.
- Server processing time.
- Network transit.
- Retries.
- Backoff delays.
- Response parsing and handling.

Before every retry, the client computes remaining time. If remaining time cannot cover backoff plus one useful attempt, stop retrying.

Propagate deadlines or timeout budgets downstream instead of letting every service enforce long independent timeouts. Services should stop working once callers abandon requests if operations can cancel safely.

`Retry-After` may exceed the remaining deadline. In that case, clients finish or return pending state per contract; never silently ignore deadlines.

Use monotonic clocks for elapsed times and remaining budgets. Wall clocks are needed only when converting HTTP-dates into durations.

## 18. Lowering concurrency on overload

Rate and concurrency are two distinct limits:

- Rate caps requests started per unit time.
- Concurrency caps requests simultaneously holding workers, connections, or resources.
- Queue limits cap waiting requests.

A client can send at a low rate yet retain many in-flight requests if latency is huge. Conversely, a client can have low concurrency yet send short bursts exceeding rate quotas.

On receiving `429`, lower rate or concurrency within the reported quota scope. On receiving `503`, lower concurrency to the origin/service and ramp back up slowly once latency/error rates stabilize.

A simple strategy is additive increase, multiplicative decrease:

- On sustained success with steady latency, raise concurrency in small steps.
- On overload or latency breaching thresholds, cut concurrency proportionally.
- Enforce min/max concurrency bounds.
- Use observation windows and cooldowns to avoid reacting to single noisy samples.
- Never jump back up immediately after a single `200` response.

Clients cannot deduce absolute capacity from one response. Adaptive concurrency is a feedback controller needing metrics, smoothing, and safety bounds.

## 19. Client-side queues and waiter limits

Clients can self-inflict overload if responses slow down while callers keep generating new requests. Client-side queues also consume memory and retain request contexts.

Bound client-side queues by:

- Waiting request count.
- Total retained payload bytes.
- Maximum request age.
- Remaining deadline.
- Per-tenant or per-destination quotas.
- Waiters waiting for connections/concurrency permits.

When queues fill, return overload to callers or reject early. Never hold requests past deadlines just because the client can queue them. Drop expired requests from queues and release bodies/buffers/contexts.

Avoid stacking unbounded queues at every layer. If clients, gateways, service ingresses, and workers all queue, total queuing latency breaches deadlines without any single layer seeing the whole picture.

## 20. Circuit breakers do not replace rate limits

Circuit breakers and rate limiters solve different problems:

| Mechanism | Goal | Trigger |
|---|---|---|
| Rate limiter | Cap request start velocity | Quotas/windows/token budgets |
| Concurrency limiter | Cap in-flight requests | Max permits reached |
| Bounded queue | Cap waiting work | Queue capacity reached |
| Circuit breaker | Stop calling consistently failing dependencies | Failure/slow-call thresholds |
| Retry | Retry transient errors | Safe operations with remaining budget |
| Load shedding | Protect services by refusing load | Resources/capacity hit thresholds |

Circuit breakers usually have three states:

- Closed: requests flow and failures are recorded.
- Open: fail fast during a cooldown interval.
- Half-open: admit a few probes to check if the dependency recovered.

Never keep retrying when a breaker is open. Never use breakers as per-API-key quotas; quotas need dedicated rate limits. A dependency can be healthy while a client breaches quotas, or failing even while callers send minimal traffic.

## 21. Example client algorithm for handling 429/503

A client retry loop should coordinate status, `Retry-After`, backoff, idempotency, and deadlines:

~~~text
deadline = monotonic_now + request_budget
attempt = 0

while attempt <= max_retries:
    if remaining(deadline) <= 0:
        return deadline_exceeded

    response = send_request_with_same_idempotency_key()

    if response is success:
        return response

    if response is not retryable:
        return response

    if operation is not safe_to_replay:
        return response_or_reconciliation_required

    local_delay = capped_exponential_backoff(attempt)
    server_delay = parse_retry_after(response) or zero

    base_delay = max(local_delay, server_delay)
    delay = base_delay + positive_random_jitter()

    if delay + minimum_attempt_budget > remaining(deadline):
        return retry_budget_exhausted

    reduce_rate_or_concurrency(response)
    wait_without_blocking_worker(delay)
    attempt = attempt + 1

return retry_budget_exhausted
~~~

This pseudocode describes policy, not a complete implementation. In real code:

- Parse `Retry-After` as both delta-seconds and HTTP-date.
- Preserve the same idempotency key for the same logical operation.
- Never retry unreplayable bodies.
- Use monotonic time to check deadlines.
- Jittered delays must never fall below `Retry-After`.
- Never hold platform threads during waits if schedulers/async runtimes exist.
- Record metrics for each retry and stop reason.

On `429`, adjust limiters within the quota scope. On `503`, adjust concurrency/rate to the origin. Never apply the exact same feedback scope to all responses.

## 22. HTTP response and client behavior examples

### 22.1. Caller quota exhausted

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 20
Content-Type: application/problem+json
~~~

The client should pause or lower request rate within the relevant quota scope, wait at least the server-guided duration, and add positive jitter. Requests outside that quota scope may proceed if the API defines separate scopes.

### 22.2. Service overloaded

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json
~~~

The client should reduce concurrency to the service, stop sending fresh bursts, and retry safe operations after a jittered wait. If `503` persists, retry budgets and circuit breakers stop the client from adding load.

### 22.3. Payload too large

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
~~~

The client must shrink payloads, chunk per contract, or use an appropriate upload protocol. Retrying the identical payload will not bypass size limits.

### 22.4. Missing Retry-After

If `429`/`503` omits `Retry-After`, the client uses local backoff with jitter, max delay, max attempts, and deadlines. Never assume immediate retries are allowed.

## 23. Observability for overload and retries

Servers should track:

| Metric | Meaning |
|---|---|
| `http_requests_total{status}` | Requests by status |
| `overload_rejected_total{reason}` | Rejected requests by reason |
| `rate_limit_rejected_total{scope}` | Quota rejections with bounded-cardinality scope |
| `admission_in_flight` | Requests holding concurrency permits |
| `admission_queue_depth` | Requests waiting for admission/workers |
| `admission_wait_duration` | Admission wait times |
| `retry_after_seconds` | `Retry-After` values emitted by server |
| `load_shed_total{class}` | Shed requests by workload class |
| `dependency_pool_pending` | Waiters waiting for connections or resources |
| `resource_pressure` | CPU, heap, GC, file descriptors, and pool utilization |

Clients should track:

| Metric | Meaning |
|---|---|
| `client_response_total{status}` | Responses by status |
| `client_retry_total{reason}` | Retries by reason |
| `client_retry_delay` | Delays before retries |
| `client_retry_exhausted_total` | Requests exhausting retry budgets |
| `client_retry_after_seconds` | Parsed `Retry-After` values |
| `client_in_flight` | Running requests |
| `client_queue_depth` | Waiting requests at client |
| `client_deadline_exceeded_total` | Requests exceeding deadlines |
| `client_circuit_state` | Circuit breaker state |
| `client_effective_concurrency` | Current limiter concurrency |

Never use API keys, user IDs, request IDs, or URLs with unbounded query strings as metric labels. Use controlled-cardinality route templates, quota classes, destinations, and reason codes.

### 23.1. Reading metrics together

- `429` rising with zero quota remaining: callers or SDKs may be ignoring quotas.
- `503` rising alongside high queue age and high in-flight counts: service lacks capacity or downstreams are slow.
- Retry counts rising faster than original requests: retry storms are amplifying load.
- `503` dropping while p99 latency stays high: service may still hover near limits and queue too long.
- Client concurrency drops yet request rate stays high: many short requests may still breach rate quotas.
- `retry budget exhausted` rising: dependencies recover slower than client policies allow.
- Heap/GC pressure rising alongside client queue depth: clients may retain too many queued requests in memory.

Never alert solely on `429`/`503` ratios. Inspect absolute request volume, latency, queue age, retry amplification, and resource saturation.

## 24. Runbook when 429 or 503 increases

When overload response rates rise:

1. Distinguish quota-driven `429`s from capacity-driven `503`s.
2. Identify affected routes, tenant classes, or dependencies using bounded-cardinality metrics.
3. Check `Retry-After` and quota metadata emitted by servers.
4. Check whether clients retry early, omit jitter, or retry across multiple layers.
5. Inspect queue depth, oldest age, in-flight counts, and rejections.
6. Check CPU throttling, heap/GC, thread pools, and connection pools.
7. If downstreams are congested, cut admission/concurrency before adding workers.
8. Verify retry budgets and circuit breakers are working properly.
9. Once capacity recovers, reopen admission gradually and watch latency/error rates.
10. Confirm retry traffic drops and new requests make progress.

Never automatically raise rate limits or worker counts just because `429`/`503`s rise. If the bottleneck is a database pool or CPU quota, raising concurrency can worsen the situation.

## 25. Testing overload responses and client feedback

Cases to test:

- Over-quota callers receive `429` with the right scope.
- Shared service overload returns `503`.
- Delta-seconds `Retry-After` is parsed.
- HTTP-date `Retry-After` is parsed.
- Malformed or missing headers fall back to bounded local backoff.
- Clients never retry before `Retry-After`.
- Positive jitter spreads retry timings.
- `Retry-After` exceeding deadlines causes clients to stop.
- `400`/`401`/`403`/`413` are never retried blindly.
- `502`/`503`/`504` retry only when policies and operations allow.
- Non-idempotent `POST`s are not resent after ambiguous outcomes.
- Idempotency keys stay identical across attempts.
- Non-replayable streaming bodies are not retried once consumed.
- Retry budgets prevent retry amplification.
- Adaptive concurrency drops on overload and recovers gradually.
- Open circuit breakers make clients fail fast.
- Full client queues return overload and release buffers/contexts.
- Servers reject early before allocating buffers or borrowing connections.
- Load shedding uses hysteresis and avoids oscillation.

Use fake clocks, deterministic random sources, and mock HTTP servers to test timing, jitter, and attempt counts. Avoid long sleeps in unit tests. In integration tests, verify statuses/headers, total server request counts, and single-execution of side effects.

## 26. Common mistakes

- **Using `429` for all overload:** clients throttle the wrong quota scope while the service lacks shared capacity.
- **Using `503` for input errors:** clients may wastefully retry.
- **Omitting `Retry-After`:** clients are forced to guess wait times.
- **Retrying immediately on `429`/`503`:** creates retry storms.
- **Negative jitter relative to `Retry-After`:** clients send earlier than instructed.
- **Infinite retries:** stale requests occupy capacity and prolong outages.
- **Retrying non-idempotent `POST`s:** side effects can duplicate.
- **Minting new `Idempotency-Key`s per attempt:** breaks deduplication.
- **Retrying already-consumed body streams:** subsequent requests carry missing or corrupt payloads.
- **Independent retries at every layer:** downstream call counts multiply.
- **Unbounded client queues:** clients exhaust heap and retain request contexts.
- **Lowering rate without lowering concurrency:** slow requests keep occupying resources long.
- **Reopening admission the moment one metric dips:** service oscillates and re-enters overload.
- **Using circuit breakers instead of rate limiters:** fails to enforce per-caller quotas.
- **Exposing internal details in error bodies:** leaks information and increases coupling.
- **Ignoring retry amplification:** assuming the service receives only baseline load while retries multiply traffic.

## 27. Checklist for implementing overload feedback

- [ ] Distinguish quota violations from shared service overload.
- [ ] Use `429` for caller quotas and `503` for temporary capacity shortages per API semantics.
- [ ] Use `413` for oversized payloads.
- [ ] Return `Retry-After` when a useful retry time exists.
- [ ] Parse both delta-seconds and HTTP-dates on clients.
- [ ] Never retry before `Retry-After`; add positive jitter.
- [ ] Publish quota metadata when APIs define clear contracts.
- [ ] Use machine-readable error codes and request IDs.
- [ ] Reject early before allocating expensive resources.
- [ ] Keep queues and waiters bounded on both servers and clients.
- [ ] Cap attempts, retry duration, and retry ratios.
- [ ] Use idempotency for side-effecting operations.
- [ ] Retry only safely replayable bodies.
- [ ] Propagate deadlines and timeout budgets end-to-end.
- [ ] Lower rate/concurrency within the exact quota scope or origin.
- [ ] Distinguish rate limiters, concurrency limiters, and circuit breakers.
- [ ] Use hysteresis and gradual ramp-up during recovery.
- [ ] Monitor `429`/`503`, retry amplification, queue age, and resource pressure.
- [ ] Test duplicates, clock skew, `Retry-After`, jitter, and deadlines.
- [ ] Never log secrets or use unbounded identities as metric labels.

## 28. Principles in practice

Useful overload responses inform clients whether requests were rejected for individual quotas or shared capacity shortages, while signaling clients to slow down. `429` and `503` carry distinct semantics; `Retry-After`, quota metadata, backoff, and jitter help both sides coordinate instead of creating new bursts.

Clients need bounded retries, deadlines, idempotency, and safe body replay. Servers need admission control, bounded queues, load shedding, and resource cleanup. Only when both sides close the feedback loop correctly does overload subside without turning retries into a fresh source of traffic.
