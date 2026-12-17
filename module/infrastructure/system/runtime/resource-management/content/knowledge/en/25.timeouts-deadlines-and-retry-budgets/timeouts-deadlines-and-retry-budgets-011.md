# Preventing Multi-Layer Retries from Amplifying Load and Pinning Connections

Retries help requests recover from transient failures, yet every retry adds load onto services, databases, brokers, and networks. When multiple layers retry simultaneously, call counts multiply exponentially. If requests keep holding connection leases, transactions, response bodies, or buffers during backoff, retries also exhaust pools and pin resources longer right when dependencies are slow.

Safe design requires a single clear retry owner layer, capped attempt counts and per-dependency retry budgets, a shared deadline across all attempts, retrying only recoverable errors, and ensuring operations are safe to repeat. Before waiting out backoff, terminate the current attempt and return connections, sessions, and streams to their owners. Circuit breakers, bulkheads, and admission control shed load when dependencies degrade; retries must never mask overload.

## 1. How does retry amplification happen?

A request may traverse multiple layers, each with its own retry logic:
- API client or SDK.
- HTTP client.
- Service mesh or proxy.
- API gateway.
- Business service.
- JDBC driver or database client.
- Message broker producer.
- Another downstream service.

If each layer retries without knowing upper layers also retry, a minor fault spawns huge volumes of operations.

### 1.1. Attempts multiply across layers

Suppose each layer allows up to 3 attempts, including the initial call:

~~~text
Caller:       3 attempts
  Service A:  3 attempts per Caller call
    Service B: 3 attempts per Service A call

Worst case at Service B = 3 × 3 × 3 = 27 attempts
~~~

If configured as 3 retries on top of the initial call, each layer gets 4 attempts:

~~~text
4 × 4 × 4 = 64 attempts at the leaf layer
~~~

General formula:

~~~text
downstream attempts
    = original logical requests
      × product(max attempts at each retrying layer)
~~~

If a request also fans out to F dependencies or partitions, total operations multiply further by F. That is why a downstream timeout can generate traffic orders of magnitude larger than incoming load.

### 1.2. Retries can form an amplification feedback loop

A common incident pattern:
1. Database slows down; queries time out.
2. Repository retries queries.
3. Service layer retries the entire method.
4. HTTP client retries requests.
5. Gateway retries requests on 503.
6. Caller retries on timeout.

Each layer is unaware other layers already retried. Meanwhile, the database continues executing old queries or slowly cancelling them while fresh attempts consume connections and CPU.

### 1.3. Retries raise concurrency, not just request count

Because each attempt takes longer when a dependency is slow, prior attempts may still be running when new attempts start. Overlapping retries drive up in-flight concurrency.

Actual total load depends on:
- Incoming original request rate.
- Attempts per layer.
- How long old attempts keep running after timeouts.
- Fan-out factor.
- Concurrency levels.
- Retry backoff and queueing.
- Whether cancellation genuinely stops old work.

Never assume a client timeout means the server stopped processing.

## 2. Designate a single retry owner layer

Each operation should have one primary layer owning its retry policy. Other layers may retry internally only when explicitly budgeted into the overall limits and observed.

Examples:
- Business service owns retries for the entire HTTP operation.
- HTTP client retries only specific transport failures if accounted for in the attempt budget.
- Service mesh disables extra retries on the same route, or operates under an explicit shared budget.
- JDBC driver does not silently retry transactions when the application already retries transactions.
- Message consumers retry via broker redelivery or application retry queues under one unified policy.

### 2.1. Retry ownership matrix

| Layer | Role | Decision to align |
| --- | --- | --- |
| Caller/API gateway | May retry upon receiving service errors | Does it preserve the same request ID? |
| Business service | Understands idempotency and business deadlines | Is it the primary retry owner? |
| HTTP/Redis/DB client | May contain built-in transport retries | How many hidden retries exist? |
| Service mesh/proxy | May retry connects or status codes | Does it duplicate application retries? |
| Message broker | Redelivery, retry topics, or DLQs | Where are attempt counts and expiry tracked? |
| Database | Transaction-level deadlock/serialization retries | Does the application also retry whole transactions? |

A solid policy specifies the retry owner per dependency and operation. Never just state "retry up to 3 times"; specify which layer counts attempts, which attempts count, and which layer acts when the budget runs out.

### 2.2. Audit hidden retries

Before adding retries in application code, audit:
- HTTP client retry-on-connection-failure defaults.
- SDK retry policies.
- Proxy/service mesh retries.
- JDBC driver or transaction framework retries.
- Broker redelivery and consumer retries.
- DNS resolver or connection-setup retries.
- Load balancer failovers.
- Retries hidden inside internal wrappers or helpers.

Inspect exact library configurations and versions. One library might retry connects but not request bodies; a proxy might retry only before bytes are sent. These differences impact both semantics and attempt counts.

### 2.3. Do not retry at every layer to chase reliability

Multi-layer retries usually prolong failures and obscure classification. Instead:
- Pick one primary owner that understands idempotency.
- Keep hidden transport retries small and counted inside the budget.
- Propagate request IDs, attempt numbers, and deadlines.
- Document explicitly when operations cannot be retried safely.
- Stop retrying when dependencies show signs of overload.

## 3. Distinguish attempts, retries, and logical requests

A logical request is one business unit from the caller. An attempt is one execution toward a dependency. A retry is any attempt beyond the first.

Example:
- 1 logical request.
- Attempt 1 times out.
- Attempt 2 receives 503.
- Attempt 3 succeeds.

Result: 1 logical request, 3 attempts, 2 retries.

Metrics and logs must separate these three counts. Measuring only final request outcomes masks retry storms when final success stays high while dependencies receive multiples of normal traffic.

### 3.1. Do not reset attempt counts across child layers

If service A receives a request at attempt 2 and calls service B, service B must not treat it as logical attempt 1 under an unconstrained policy. Propagate metadata:
- Logical operation ID.
- Parent attempt ID.
- Retry owner.
- Attempt number.
- Original deadline.
- Remaining budget or retry budget tokens.

You do not have to expose internal details on public APIs, yet tracing and internal context must link retries back to their parent operations.

## 4. Per-dependency retry budgets

Capping `maxAttempts` per request is necessary but insufficient. As incoming traffic scales up, aggregate retries can still explode. A retry budget caps total retries permitted over time or as a ratio of initial requests.

### 4.1. Token buckets for retries

A retry budget can use a token bucket:
- Initial requests consume zero retry tokens.
- Each extra retry requires one token.
- Tokens refill at a configured rate.
- The bucket has a bounded burst capacity.
- When tokens run out, stop retrying and return the original error or an appropriate overload error.

Example:
- Bucket max capacity: 100 tokens.
- Refill rate: 10 tokens/second.
- Each retry consumes 1 token.
- During widespread downstream failure, retries cannot scale unboundedly with caller count.

Numbers are illustrative; tune to dependency capacity and SLOs.

### 4.2. Ratio-based retry budgets

Another policy caps retries as a share of initial requests in a window:
- 1,000 original requests.
- Allow up to 50 additional retries.
- Maximum 5% retry ratio in that window.

Once the retry ratio exceeds budget, halt extra retries or allow only strictly bounded probes. Compute ratios consistently across logical requests and attempts, avoiding counting one layer's retries as original requests at another layer.

### 4.3. Scope budgets by dependency

Never share one token bucket across all dependencies if a single failing dependency can drain the budget for healthy ones.

Maintain separate budgets by:
- Dependency or cluster.
- Operation class where latency/capacity differs.
- Tenant or priority class where fairness matters.
- Instance and fleet-level policies.

Local budgets protect individual processes; fleet-wide budgets or gateway/coordinator quotas control aggregate load across replicas. With local-only budgets, worst-case total retries equal per-instance budget multiplied by replica count.

### 4.4. Retry budgets do not replace maxAttempts

Combine:
- Max attempts per logical request.
- Max elapsed time/deadline.
- Retry token budget.
- Backoff cap.
- Concurrency/bulkhead limit.

A request must not keep retrying merely because tokens remain once its deadline expires or its attempt cap is reached.

## 5. Retry only recoverable failures

Not every exception or status code should be retried. Retries make sense only when errors are likely transient and operations can safely repeat.

### 5.1. Failures that may warrant retry

Depending on protocol and operation:
- Connection failures occurring before sending the request.
- Transient network/connection resets.
- HTTP 429 or 503 if policy allows and adequate wait time exists.
- HTTP 502/504 in certain gateway architectures.
- Database deadlocks or serialization failures when retrying the entire transaction.
- Temporary broker unavailability.
- Transient DNS or endpoint failovers.

Verify how far the request progressed and whether side effects could have occurred.

### 5.2. Failures that should not be retried by default

- Validation errors or malformed requests.
- Authentication/authorization failures.
- Business rule rejections.
- Permanent configuration or certificate errors.
- Unsupported protocols/versions.
- Caller cancellations.
- Expired deadlines.
- Local queue/pool exhaustion from the service's own overload.
- Data corruption unfixable by repeating.

Retrying local pool acquisition timeouts adds waiters and worsens pool pressure. Usually reject/apply backpressure or shed admission instead of retrying immediately.

### 5.3. Timeouts have unknown outcomes

If a client times out after sending a request, the server may have:
- Never received the request.
- Received it without starting.
- Still be processing it.
- Committed side effects while the response stayed in flight.
- Returned a response lost on the network.

Therefore, timeouts do not prove failure. Retry only with idempotency or protocols capable of verifying outcomes.

## 6. Idempotency and request replayability

Idempotent operations can execute multiple times without altering business outcomes beyond contract expectations. `GET` is usually safer than `POST`, though real semantics depend on the endpoint. `PUT`/`DELETE` may be idempotent by contract, yet implementations must uphold it.

For order creation, fund transfers, or resource creation:
- Attach a stable idempotency key per logical request.
- Persist outcomes by key on the server.
- Return the stored outcome for matching keys and payloads.
- Detect matching keys with mismatched payloads.
- Retain deduplication records longer than the retry window.

### 6.1. Idempotency keys never change across attempts

Never generate a fresh key per retry. Changing keys prevents the server from recognizing the same logical operation and allows duplicate side effects.

Track attempt numbers separately while keeping the logical operation ID/idempotency key constant.

### 6.2. Request bodies must be replayable

Retrying uploads requires repeatable body sources:
- `byte[]` or immutable payloads capable of creating fresh publishers.
- Files reopenable from offset zero if still intact and unmodified.
- Single-use `InputStream` instances generally cannot be replayed.
- Side-effecting streaming sources may not be replayable.

If a body is non-replayable, never retry automatically after sending begins. Spool bodies to quota-bounded temporary files or require callers to pass replayable body factories.

### 6.3. Transactions and retries

When a statement fails due to a deadlock or serialization conflict, typically roll back the transaction and rerun the entire transaction on a fresh connection/transaction. Never continue using a transaction marked rollback-only.

If a timeout occurs during `commit()`, the client may not know whether the commit succeeded. Require idempotency keys, transaction status lookups, or reconciliation before re-executing side effects.

## 7. Overall deadlines must govern all attempts

Attempts must never re-grant the full initial timeout. All retries share the logical request's deadline.

Use a monotonic clock within a process:

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}
~~~

Before every phase:
- Check remaining time.
- Cap connect/read/query timeouts to the remaining budget.
- Deduct backoff time.
- Reserve a safety margin for cleanup and response writing.
- Refuse to start new attempts when insufficient useful time remains.

### 7.1. Per-attempt timeouts vs. overall deadline

Example:
- Total deadline: 3 seconds.
- Attempt 1: up to 900 ms.
- Backoff: 100 ms.
- Attempt 2: up to 900 ms.
- Backoff: 200 ms.
- Attempt 3: runs only if sufficient budget remains.

Numbers are illustrative. If attempt 1 takes 1.4 seconds, attempt 2 cannot take 900 ms plus full backoff and breach the total deadline.

### 7.2. Deadlines across service boundaries

If service A has 1 second left, it must never give service B a 5-second timeout. Child operations must receive a deadline or remaining budget smaller than the parent's, leaving a safety margin for A's cleanup and response.

Never trust caller deadline headers blindly. Validate values, enforce maximum caps, and apply consistent clock policies. Across processes, transmit UTC absolute deadlines or remaining budgets per an agreed contract, converting to a local monotonic deadline upon receipt.

### 7.3. Deadlines and phase timeouts

Connect timeouts, pool acquisition timeouts, query timeouts, and read timeouts guard individual phases. They never add extra budget outside the deadline. Every phase is bounded by remaining time.

## 8. Backoff and jitter prevent synchronized retries

If many callers hit the same failure and all retry after exactly 1 second, they generate a synchronized load spike—a synchronized retry storm.

Exponential backoff widens waits per attempt:
~~~text
capDelay = min(maxDelay, baseDelay × 2^(attempt - 1))
~~~

Full jitter chooses a random delay within:
~~~text
delay = random(0, capDelay)
~~~

Example with `base = 100 ms`, `max = 2 s`:
- Retry 1: random 0–100 ms.
- Retry 2: random 0–200 ms.
- Retry 3: random 0–400 ms.
- Retry 4: random 0–800 ms.
- Later retries: capped at 2 seconds.

### 8.1. Why jitter matters

Jitter scatters retries across time instead of aligning thousands of callers at one timestamp. It cuts peak concurrency without making retries free; total retries still require budgets and deadlines.

### 8.2. Retry-After

On HTTP 429 or 503, servers may send `Retry-After`:
- Parse delta-seconds or HTTP date per contract.
- Never retry before the server-requested time.
- Bound waiting by the overall deadline.
- If `Retry-After` exceeds remaining deadline, stop retrying.
- Never bypass `maxAttempts` or retry budgets.

Never treat `Retry-After` as an order to wait forever. Callers still enforce deadlines and admission policies.

### 8.3. Avoid pinning worker threads just to sleep

In simple synchronous code under light load, `Thread.sleep` may suffice if threads hold no scarce resources. In high-task systems, use bounded schedulers or delayed queues to schedule later attempts.

Scheduled retries still occupy queue slots and payload memory. Enforce max pending counts, deadlines, cancellation, and cleanup just like ordinary queued tasks.

## 9. Never hold connections during backoff

A common bug places the retry loop inside the scope holding a connection lease:

~~~java
try (ConnectionLease lease = pool.acquire()) {
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return callDependency(lease);
        } catch (TransientFailure failure) {
            sleep(backoff(attempt));
        }
    }
}
~~~

If `callDependency` fails while the lease stays open, the code holds the connection through the entire backoff. Multiple concurrent requests doing this exhaust the pool even when zero I/O is occurring.

### 9.1. End each attempt before backoff

Proper lifecycle pattern:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return executeOneAttempt();
    } catch (RetryableFailure failure) {
        if (!retryPolicy.mayRetry(attempt, failure, deadline)) {
            throw failure;
        }
    } // executeOneAttempt has already closed response/lease here

    sleepOrScheduleRetry(backoffFor(attempt));
}
~~~

Each `executeOneAttempt` must:
- Acquire the connection in its own scope.
- Send the request and consume/close the response body.
- Close statements/result sets or return leases.
- Never return resources to pools while I/O is still running.
- Throw the retryable error only after attempt cleanup finishes.

Backoff happens outside connection leases, transactions, and response streams.

### 9.2. HTTP response bodies must be closed

When response bodies are streams:
- Drain the body when connection reuse requires it.
- Or cancel/close the body per contract.
- Never hold an `InputStream` across backoff sleeps.
- Never retry while a prior body is still being read by another worker.

If error responses carry huge bodies, read a bounded diagnostic prefix and close the remainder via the API. Never buffer unbounded error bodies.

### 9.3. JDBC transactions must end before retrying

When retrying transactions:
1. Cancel/await completion of the old statement.
2. Roll back the old transaction if still valid.
3. Close `ResultSet` and `Statement`.
4. Return the connection lease.
5. Wait out backoff without holding any connection.
6. Acquire a fresh connection and begin a new transaction.

Never sleep inside a transaction holding row locks or connections. If `commit()` outcome is unknown, verify idempotency/status before re-executing.

### 9.4. Threads and virtual threads are still resources

Virtual threads make blocking threads cheaper in many workloads, yet never make connections, file descriptors, direct memory, or downstream quotas infinite. Never hold connections while a virtual thread sleeps in backoff. Use semaphores/bulkheads to guard truly scarce resources.

## 10. Retry budgets and connection pools must work together

Pools limit connection counts while retry budgets limit extra attempts. Rising retries drive up connection acquisition and lease turnover.

Monitor:
- Pool active/leased counts.
- Pool idle/available counts.
- Pool pending/waiters.
- Connection acquisition latency.
- Connection lease duration.
- Query/request duration.
- Retry counts per dependency.
- Remaining retry budget.
- Backoff durations.
- In-flight attempts.
- Connection creation/churn.

### 10.1. Pool exhaustion may be a symptom, not a retryable error

If a caller hits a pool acquisition timeout:
- Do not repeatedly retry acquisition within the same request.
- Do not hold other resources while waiting.
- Reject/apply backpressure when pool pending counts are already elevated.
- Investigate long-held connections, leaks, or slow queries.
- Increase pool size only if the database or remote dependency has spare capacity.

Retrying local pool acquisition lengthens pending queues and pins request contexts longer.

### 10.2. Never hold semaphore permits across backoff when permits guard active calls

If a semaphore bounds active concurrent calls to a dependency, release the permit after the attempt ends and before backoff. Re-acquire a permit when the next attempt begins.

If a permit represents ownership of an entire logical workflow or business reservation, semantics differ; name and scope it explicitly. Never pin scarce permits merely while callers sleep through retry delays.

### 10.3. Retry budgets can trip before pools exhaust

When a dependency slows down:
- Retry token buckets drain rapidly.
- Fresh requests can still run initial attempts under admission policies.
- Extra retries are rejected.
- Circuit breakers can open if failure rates exceed thresholds.
- Bulkheads cap concurrent in-flight operations.

This relieves retry pressure while keeping capacity available for new traffic.

## 11. Circuit breakers, bulkheads, and admission control

These mechanisms complement retries:

| Mechanism | Goal | Behavior when dependency fails |
| --- | --- | --- |
| Retry | Recover from transient faults | Issues bounded extra attempts |
| Retry budget | Cap total retries | Rejects retries once tokens exhaust |
| Circuit breaker | Stop calling failing dependencies | Opens, fails fast; later runs bounded probes |
| Bulkhead | Isolate concurrency per dependency | Prevents one dependency from exhausting all workers/connections |
| Admission control | Cap accepted work | Rejects or bounds queueing under overload |
| Rate limiter | Cap request rate | Delays or rejects per quota |
| Deadline | Cap total elapsed time | Halts new steps once budget expires |

### 11.1. Circuit breakers are not retry loops

Circuit breakers typically use `CLOSED`, `OPEN`, and `HALF_OPEN` states:
- `CLOSED`: allows requests through and measures failures.
- `OPEN`: fails fast during cooldown.
- `HALF_OPEN`: permits bounded probes.

Never keep retrying while the breaker is `OPEN`. Return an appropriate error or fallback; probe strictly per policy.

### 11.2. Per-dependency bulkheads

Maintain dedicated concurrency caps for DBs, HTTP services, Redis, and brokers. One slow dependency must not starve threads, virtual tasks, connections, or queues across the entire service.

Size concurrency limits relative to dependency capacity and replica count. A local semaphore of 20 across 10 replicas permits 200 fleet-wide concurrent operations.

### 11.3. Admission control before buffering large payloads

If queues or retry budgets are full, reject before reading massive uploads or allocating huge buffers where the protocol permits. Avoid receiving hundreds of megabytes only to discover zero capacity remains.

## 12. Hedging differs from sequential retries

Hedged requests send an extra attempt before the first attempt fully times out, aiming to reduce tail latency. Hedging creates concurrent duplicate operations rather than sequential retries.

Hedging can lower latency when one replica is anomalously slow, yet adds load and requires:
- Idempotent operations or deduplication.
- Capped hedge counts.
- Shared retry/hedge budgets.
- Cancelling losers once one attempt succeeds.
- Hedging only when dependencies have headroom.
- Never retaining loser response bodies/connections after cancellation.

Never turn on hedging while dependencies are overloaded; it amplifies the exact failure mode you are fighting.

## 13. Example: retry loop with deadline, budget, and lease scope

The example below illustrates control flow. `RetryBudget`, `RetryPolicy`, and `executeOneAttempt` are application abstractions:

~~~java
Result callWithRetry(Request request, Deadline deadline) {
    RetryableFailure lastFailure = null;

    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        Duration remaining = deadline.remaining();
        if (remaining.isZero() || remaining.isNegative()) {
            throw new DeadlineExceededException(lastFailure);
        }

        try {
            // This method acquires and releases its own connection/response.
            return executeOneAttempt(request, min(remaining, PER_ATTEMPT_CAP));
        } catch (RetryableFailure failure) {
            lastFailure = failure;

            if (attempt == MAX_ATTEMPTS
                    || !request.isReplayableAndIdempotent()
                    || !retryPolicy.isRetryable(failure)) {
                throw failure;
            }

            Duration delay = fullJitterDelay(attempt);
            Duration remainingAfterAttempt = deadline.remaining();

            if (delay.plus(MIN_USEFUL_ATTEMPT)
                    .compareTo(remainingAfterAttempt) >= 0) {
                throw new DeadlineExceededException(lastFailure);
            }

            if (!retryBudget.tryConsume(request.dependency())) {
                throw failure;
            }

            sleepInterruptibly(delay);
        }
    }

    throw new IllegalStateException("unreachable");
}
~~~

Key takeaways:
- Even the first attempt obeys the deadline.
- Every attempt receives a timeout no greater than remaining budget.
- Retries require idempotency and replayability.
- Additional attempts consume from the retry budget.
- Backoff holds no connections because `executeOneAttempt` already closed its scope.
- Do not retry when remaining time cannot fit a useful attempt.
- Interruption stops retrying and preserves interrupt semantics.

In async services, replace sleep with bounded delayed scheduling; never build unbounded retry queues.

### 13.1. executeOneAttempt must own a single attempt's lifecycle

~~~java
Result executeOneAttempt(Request request, Duration timeout) {
    try (ConnectionLease lease = connectionPool.acquire(timeout)) {
        try (Response response = client.execute(lease, request, timeout)) {
            return consumeBoundedResponse(response);
        }
    }
}
~~~

This illustrates ownership rather than a concrete API. Response bodies must be consumed or closed; connection leases return only after the client ends the exchange and no I/O remains active. If a request times out while background operations continue running, do not release the lease prematurely.

## 14. Retries for databases and transactions

Database retries require extra care because connections, locks, and transactions may linger after errors.

### 14.1. Retry transactions at the outermost boundary

On deadlocks or serialization failures:
- Roll back the transaction.
- Close statements and result sets.
- Return the connection.
- Back off outside any transaction.
- Acquire a fresh connection.
- Rerun the entire transaction if idempotent.

Never retry a single SQL statement inside a transaction already marked aborted or rollback-only.

### 14.2. Commit timeouts and unknown outcomes

If a connection drops during `commit()`:
- The DB may have committed.
- The client may have missed the acknowledgement.
- Subsequent rollback may have no effect.
- Retrying risks executing side effects twice.

Use transaction IDs, idempotency keys, unique constraints, or reconciliation queries to resolve state. Never assume a network error during commit proves the transaction failed.

### 14.3. Never hold connections during backoff

Connection leases and row locks must be released before waiting. If rollback fails or connection state is untrusted, let the pool evict the connection rather than returning a dirty connection.

## 15. Retries for message brokers

Broker redeliveries, retry topics, and application retries can stack multiplicatively.

Define clearly:
- Maximum delivery attempts.
- Original message deadline/expiration.
- Retry topics or delay queues.
- Dead-letter policies.
- Idempotency/message IDs.
- Consumer concurrency.
- Ack/commit points.
- Backoff and retry budgets.

Never combine immediate nack/requeue, in-consumer retries, and unlimited broker redelivery. Immediate requeues create tight hot loops.

### 15.1. Acknowledgements and retries must align with side effects

If a consumer commits to a DB and loses connection before acknowledging, the broker may redeliver. Consumers require idempotent processing or inbox/dedup records.

Once a message passes its deadline, do not retry merely because the consumer threw an error on an expired message. Route to dead-letter or acknowledge per business policy.

## 16. Observing retry amplification

Metrics should separate logical requests from attempts:

| Metric | Meaning |
| --- | --- |
| `logical_requests_total` | Incoming original requests |
| `dependency_attempts_total` | Total attempts sent to a dependency |
| `dependency_retries_total` | Additional attempts |
| `retry_ratio` | Retries / original requests or attempts per explicit definition |
| `attempts_per_logical_request` | Average and percentile attempts |
| `retry_budget_tokens` | Remaining tokens |
| `retry_budget_exhausted_total` | Retries skipped due to budget exhaustion |
| `retry_backoff_duration` | Wait duration before a new attempt |
| `retry_reason_total` | Retries broken down by reason |
| `deadline_exceeded_total` | Operations exceeding deadline |
| `in_flight_attempts` | Currently running attempts |
| `connection_pool_pending` | Callers waiting for connections |
| `connection_lease_duration` | Connection hold duration |
| `connection_pool_timeout_total` | Acquisition timeouts |
| `downstream_latency` | Latency per attempt and per logical request |
| `circuit_breaker_state` | `CLOSED`/`OPEN`/`HALF_OPEN` |
| `cancellation_completion_duration` | Time for operations to stop after cancel |

Never use request IDs or high-cardinality dependency URLs as metric labels. Use controlled traces/logs to tie logical requests to their attempts.

### 16.1. Parent spans and attempt spans

A trace should capture:
- Parent logical request span.
- Child span per attempt.
- Attributes for attempt number, retry reason, and backoff.
- Dependency name and endpoint class.
- Remaining deadline.
- Reused vs. new connection if exposed by the client.

This reveals whether a request was slow due to one long attempt or many short attempts.

### 16.2. Rate and load alerts

Alert when:
- Retry ratio spikes.
- Attempts per logical request climb above baseline.
- Retry budgets stay continuously exhausted.
- Pool pending counts and lease durations rise together.
- Downstream latency rises concurrently with retries.
- Circuit breakers open frequently.
- Retry queue age grows.
- Deadline exceeded climbs even while overall success rate looks high.

Retry success does not mean the system is healthy if attempts needed per success are surging.

## 17. Procedure for handling a retry storm

1. Identify the dependency showing rising latency or error rates.
2. Measure logical request rate versus downstream attempt rate.
3. Audit retry policies across applications, SDKs, proxies, and service meshes.
4. Calculate worst-case attempt multiplication across layers.
5. Identify which attempts hold connections or transactions.
6. Inspect pool leased, pending, and lease duration metrics.
7. Disable or reduce redundant layer retries via a safe rollout.
8. Tighten retry budgets and `maxAttempts`.
9. Enforce jitter and remaining-deadline checks.
10. Open circuit breakers or shed admission if the dependency is overloaded.
11. Verify cancellation genuinely stops old attempts.
12. Monitor attempt rates, pool pressure, and latency after changes.

Never increase pool size solely to absorb more retries. When a dependency is saturated, more connections drive higher load and lock contention.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Retrying at every layer | Exponential attempt multiplication | Pick a retry owner and audit hidden retries |
| Bounding retries per request only | Total retries still scale with traffic | Add per-dependency retry budgets |
| Resetting timeouts per attempt | End-to-end SLA violated | Preserve the original deadline |
| Backing off while holding connections | Pools exhausted despite idle I/O | End attempt and release lease before waiting |
| Retrying pool acquisition timeouts | Adds waiters and pool pressure | Backpressure/reject and diagnose pool exhaustion |
| Retrying non-idempotent timeouts | Duplicate side effects | Idempotency keys / deduplication |
| Retrying non-replayable bodies | Corrupt or failed requests | Replayable body factories or skip retry |
| Fixed backoff without jitter | Synchronized caller retries | Exponential backoff with jitter |
| Unbounded `Retry-After` waits | Overruns deadlines | Compare against remaining budget |
| Retrying SQL on broken connections | Transactions keep failing / locks held | Roll back, return connection, retry full transaction |
| `Future` timeout while old attempt runs | Concurrent duplicate operations | Cancellation protocol and wait for termination |
| Retrying while breaker is `OPEN` | Continues hammering failing dependency | Fail fast and limit probes |
| Enlarging pools to survive retries | Overloads downstream further | Retry budgets, bulkheads, and admission control |
| Unbounded retry queues | Retains payloads and memory | Bounded delayed queues and byte budgets |

## 19. Design checklist

- [ ] A single primary retry owner is defined per dependency/operation.
- [ ] Hidden retries across SDKs, clients, proxies, meshes, drivers, and brokers have been audited.
- [ ] Metrics separate logical requests, attempts, and retries.
- [ ] Worst-case amplification across all layers and fan-out has been calculated.
- [ ] Per-request `maxAttempts` is configured.
- [ ] Scoped retry budgets exist per dependency.
- [ ] Only explicitly classified transient errors are retried.
- [ ] Timeouts are never treated as proof side effects did not occur.
- [ ] Operations enforce idempotency/deduplication as needed.
- [ ] Request bodies are replayable before enabling upload retries.
- [ ] A single deadline governs all attempts and backoff.
- [ ] Backoff applies exponential caps and jitter.
- [ ] `Retry-After` is honored within deadlines.
- [ ] Responses/transactions finish and connections release before backoff.
- [ ] Local pool exhaustion is not retried like a normal transient dependency error.
- [ ] Cancellation genuinely stops old attempts before releasing resources.
- [ ] Circuit breakers, bulkheads, and admission control are properly coordinated.
- [ ] Retry queues cap both task count and payload bytes.
- [ ] Attempts/original requests, budgets, pool waits, and lease durations are monitored.
- [ ] Slow dependencies, unknown-outcome timeouts, retry storms, and shutdowns are tested.

Retries improve resilience only when bounded and placed at the right layer. Multiple independent retry layers multiply attempts, overload dependencies, and lengthen connection hold times. Clear retry ownership, per-dependency budgets, end-to-end deadlines, jittered backoff, idempotency, and accurate cancellation semantics eliminate load amplification. Every attempt must complete its resource lifecycle before backoff; connections, transactions, response bodies, and permits return only when operations have genuinely stopped using them.
