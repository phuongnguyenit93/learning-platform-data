# Time Quotas, Retry Limits, and Concurrency Levels

> **Key takeaway:** Every stage in a dataflow needs an explicit resource budget. A deadline caps the total time an event may take across the graph; a timeout caps a single wait or call; a retry policy caps attempt counts and wait intervals between attempts; a concurrency limit caps simultaneous operations; a rate limit caps how fast new operations start. These limits complement one another. Simply increasing retries or worker counts when downstream slows down can trigger retry storms, unbounded queue growth, and cascading failures.

This lesson belongs to the **Security and Resources** chapter of the **DATAFLOW_PROGRAMMING** module. The module studies how to model dependencies as graphs, design pipelines, schedule work, apply backpressure, handle distributed execution, and implement flows with `CompletableFuture` or Reactive Streams. This lesson focuses on allocating time budgets, retry counts, and parallelism per stage so the system preserves latency, throughput, fairness, and resilience under rising load or failing dependencies.

## 1. Why Dataflows Need Quotas

An event may traverse multiple nodes: source ingestion, validation, API enrichment, aggregation, and sink writes. Each node consumes CPU, connections, memory, threads, queue slots, and time. Without bounds, a single node can hold resources too long or admit more work than it can process.

Consider a slow enrichment service:
- Requests hold connections longer.
- Waiting tasks continue occupying in-flight slots.
- Upstream queues before the stage grow.
- Producers keep emitting events.
- Timeouts trigger retries.
- Retries send additional requests to the already-slow dependency.
- Other stages suffer worker or memory starvation.

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> Q["Bounded queue"]
    Q --> E["Enrichment API"]
    E --> A["Aggregate"]
    A --> K["Sink"]
    E -. "timeout / retry" .-> R["Retry scheduler"]
    R -. "bounded retry" .-> E
    E -. "concurrency cap" .-> C["Bulkhead"]
~~~

Quotas prevent one stage from monopolizing graph resources. They also establish deterministic behavior when capacity is exceeded: bounded waiting, rejection, throttling, controlled retries, or durable backlog buffering.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish per-operation timeouts from end-to-end deadlines.
2. Allocate time budgets across stages while reserving time for sink/commit.
3. Define `maxAttempts`, retryable errors, and retry budgets.
4. Apply exponential backoff and jitter to reduce synchronized retries.
5. Design idempotency for operations with side effects.
6. Distinguish concurrency limits, rate limits, and queue capacity.
7. Bound parallelism according to CPU, connection pools, and downstream capacity.
8. Apply bulkheads, admission control, and bounded queues.
9. Coordinate timeouts, cancellation, retries, and backpressure.
10. Monitor quota utilization, rejected work, and retry amplification.

## 2. Five Quota Types to Distinguish

| Quota | Question answered | Common units |
| --- | --- | --- |
| **Deadline/time budget** | What is the maximum end-to-end time an event may take? | ms, s |
| **Attempt limit** | How many times may an operation be attempted? | count |
| **Retry budget** | How many extra retries may the system emit in a time window? | retries/request or tokens |
| **Concurrency limit** | How many operations may be in-flight simultaneously? | tasks, requests, connections |
| **Rate limit** | How many operations may start per unit of time? | requests/s, events/s |

Queue capacity is a sixth limit configured alongside these quotas: it bounds waiting work, not running operations.

Do not substitute one quota for another. Lowering concurrency does not cap requests/second if operations are very fast; a rate limit does not cap simultaneous requests if latency rises; timeouts do not bound total retries; `maxAttempts` does not stop millions of events from retrying at once.

## 3. Timeouts, Deadlines, and Time Budgets

A **timeout** is the maximum duration for a single operation or wait. A **deadline** is the absolute instant by which all work must complete. A **time budget** is the remaining duration allocated across stages.

Example of an event with a 2-second deadline:
- Queue wait: max 200 ms.
- Validation: max 100 ms.
- Enrichment: max 900 ms, including retries.
- Aggregation: max 200 ms.
- Sink/commit: max 300 ms.
- Remainder reserved for scheduling and variance.

These numbers are illustrative. Total budgets must align with actual SLOs and reserve headroom for final steps.

### 3.1. Propagate Deadlines Through the Graph

As an event flows through nodes, downstream nodes must know how much time remains. If every stage independently sets a 2-second timeout, an event can spend 2 seconds at each stage and far exceed the end-to-end SLO.

One calculation:

\[
RemainingBudget = Deadline - CurrentTime
\]

Before starting an operation:
- If remaining budget is exhausted, stop or transition to the timeout policy.
- Cap attempt timeout at the remaining budget.
- Schedule backoff only if sufficient time remains for another attempt.
- Do not start a new stage if there is no realistic time left to complete it.

### 3.2. Use a Monotonic Clock for Internal Deadlines

Within a single process, use `System.nanoTime()` to measure elapsed intervals. Avoid wall clocks, which can jump due to time synchronization or operator adjustments.

~~~java
record Deadline(long atNanos) {
    static Deadline after(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    long remainingNanos() {
        return Math.max(0L, atNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
~~~

When passing deadlines over the network, do not send one process's `nanoTime` value to another process because clock origins differ. Transmit either a protocol-level timestamp deadline or the computed remaining timeout, then create a fresh monotonic deadline on the receiving process. Host clocks across machines must be managed if absolute timestamps are used.

### 3.3. Client Timeout Does Not Mean the Operation Stopped

An HTTP client may complete a future with `TimeoutException` while the remote server continues processing the request. If the application immediately releases its semaphore or fires a retry, the old and new operations execute concurrently.

Check client and protocol cancellation semantics:
- Does cancellation send a cancel signal to the socket/request?
- Does the remote server abort processing?
- Is the connection returned cleanly to the pool?
- Can a late response arrive after timeout?
- Could side effects have committed before timeout?

Never treat a timeout as a rollback.

## 4. Allocating Time Budgets Across Stages

Do not split a deadline evenly across all nodes. Base allocations on latency distributions, dependencies, and commit requirements.

A practical method:
1. Establish the end-to-end SLO.
2. Measure p50/p95/p99 per stage.
3. Identify mandatory stages vs. optional/skippable stages.
4. Reserve budget for queues, serialization, and sink commits.
5. Cap per-attempt timeouts by remaining budget.
6. Cut off retries when insufficient budget remains.
7. Record which stage consumed the budget.

| Stage | Example budget | Policy when exhausted |
| --- | ---: | --- |
| Queue admission | 100 ms | Reject or exert backpressure |
| Parse/validate | 80 ms | Route to dead-letter if input invalid |
| Remote enrichment | 700 ms | Retry transient failures while budget remains |
| Transform/aggregate | 150 ms | Cancel pending task |
| Sink commit | 250 ms | Idempotent retry or report unknown state |
| Reserve | 220 ms | Scheduling and variance headroom |

Do not sum per-stage p99s and assume that equals end-to-end p99; distributions and correlations do not add linearly. Validate budgets using end-to-end measurements.

## 5. Attempt Limits: How Should Attempts Be Counted?

State the convention explicitly: **`maxAttempts` includes the initial call**.

For example, `maxAttempts = 3`:
- Attempt 1: initial call.
- Attempt 2: first retry.
- Attempt 3: second retry.
- Stop afterward.

If documentation says "retry 3 times" while code interprets "3 total attempts," behavior diverges. Use unambiguous configuration names like `maxAttempts` or `maxRetries`.

Attempt limits apply to a logical operation. If every node in a 5-node graph retries 3 times independently, one event can generate far more requests than expected. Account for retries at both stage and end-to-end levels.

## 6. Classify Errors Before Retrying

Not every error should be retried.

| Error category | Examples | Typical appropriate action |
| --- | --- | --- |
| Transient | Connection reset, temporary 503, throttling with `Retry-After` | Retry with backoff if deadline permits |
| Permanent input | Invalid schema, missing required field | Do not retry; reject/DLQ |
| Authentication/authorization | Expired token, 403 | Refresh credentials per policy or fail |
| Resource exhausted | Full pool, full queue, quota exceeded | Backpressure/admission; retry only on recovery signals |
| Conflict/version | Optimistic lock conflict | Re-read and retry per semantics |
| Unknown outcome | Timeout after sending a side effect | Check idempotency/status before repeating |

Retrying permanent errors only repeats the same failure and wastes capacity. Continuously retrying authentication errors loads the identity provider. Retrying validation errors never makes invalid data valid.

### 6.1. Retry-After and Server Guidance

If a dependency returns `Retry-After` or a standard throttling signal, the client should honor it within deadline and policy bounds. Do not retry earlier than the server requested simply because local backoff is shorter.

## 7. Exponential Backoff and Jitter

Simultaneous retries right after a timeout create a thundering herd. Exponential backoff increases the delay after each failure:

\[
Delay_n = \min(MaxDelay,\ InitialDelay \times 2^{n-1})
\]

Jitter adds randomness so clients do not retry in lockstep. A common option is full jitter:

\[
ActualDelay_n \sim Uniform(0, Delay_n)
\]

Example:
- Initial delay: 100 ms.
- Max delay: 2 s.
- Attempts: max 4.
- Backoff caps: 100 ms, 200 ms, 400 ms.
- Each retry picks a random delay between 0 and the cap.

~~~java
static Duration fullJitterDelay(
        int failedAttempt,
        Duration initialDelay,
        Duration maxDelay,
        RandomGenerator random) {

    if (failedAttempt < 1
            || initialDelay.isZero()
            || initialDelay.isNegative()
            || maxDelay.compareTo(initialDelay) < 0
            || random == null) {
        throw new IllegalArgumentException("Invalid retry delay policy");
    }

    long cap = initialDelay.toNanos();
    long maximum = maxDelay.toNanos();

    for (int i = 1; i < failedAttempt && cap < maximum; i++) {
        cap = cap > maximum / 2 ? maximum : cap * 2;
    }

    cap = Math.min(cap, maximum);
    long delay = (long) (random.nextDouble() * cap);

    return Duration.ofNanos(delay);
}
~~~

This function takes `failedAttempt = 1` for the first failure and caps the delay at `maxDelay`. In production, validate positive durations and consistent bounds when constructing the policy.

Never call `Thread.sleep` on event loops or worker threads serving other tasks. Schedule retries via a scheduler/timer so threads are not blocked during backoff.

## 8. Retry Budgets to Prevent Retry Storms

`maxAttempts` limits retries per event. A retry budget limits total retries across a service over a time window.

Example policy:
- Max 3 attempts per operation.
- Within each 1-minute window, retries must not exceed 10% of original requests, or use a dedicated retry token bucket.
- When the retry budget is exhausted, fail fast, return a controlled error, or defer to source replay.
- Emit a `retry_budget_exhausted` metric.

Retry budgets prevent 100% of traffic from generating extra load when a dependency is already overloaded.

### 8.1. Retry Amplification

If three nested retry layers each allow three attempts, calls to the deepest layer can reach $3 \times 3 \times 3 = 27$. Conversely, if three sequential stages each retry independently and each stage is called once, total attempts are additive: $3 + 3 + 3 = 9$. Model retry placement accurately to estimate traffic, and avoid uncoordinated nested retries:
- Designate which stage owns retries.
- Avoid retrying the same error at multiple layers unnecessarily.
- Propagate deadlines and attempt contexts.
- Count original requests and retries separately.
- Enforce retry budgets per dependency or tenant.
- Keep one clear owner responsible for retrying side effects.

## 9. Idempotency Before Retrying Side Effects

Retries are safest when operations can repeat without duplicating business outcomes. Read-only GETs are far easier to retry than transactions or payment charges.

For side effects:
- Use a stable idempotency key per logical operation.
- Persist the key and committed result at a durable boundary.
- Use unique constraints or transactions to block duplicates.
- When a timeout yields an unknown outcome, query status by key before resending.
- Never rely on a local boolean or static map to mark completion.

~~~java
record PaymentCommand(
    String paymentId,
    String idempotencyKey,
    long amountCents
) {}

CompletableFuture<PaymentResult> charge(PaymentCommand command) {
    return paymentClient.charge(
        command.idempotencyKey(),
        command.amountCents()
    );
}
~~~

This example assumes the payment provider supports idempotency keys. If a dependency does not, design transactions, outboxes, or reconciliation; a retry wrapper alone cannot provide exactly-once semantics.

## 10. Concurrency Limits vs. Rate Limits

**Concurrency limit** caps how many operations run simultaneously. **Rate limit** caps how many operations start within a time window.

Example:
- Average request latency = 2 seconds.
- Concurrency = 20.
- Sustained throughput is roughly 10 requests/second if latency is steady.
- If requests take only 10 ms, concurrency of 20 can drive a much higher rate.

Rate limits protect time-windowed quotas; concurrency limits protect held resources. Most systems need both.

### 10.1. Queue Capacity Is a Separate Limit

- Concurrency: how many items are actively running.
- Rate: how many items start per second.
- Queue: how many items may wait.
- Deadline: how long an item may wait at most.
- Retry budget: how much extra traffic may be generated.

Large queues do not add capacity; they merely buffer more work and can inflate latency.

## 11. Estimating Concurrency from Capacity

Little's Law:

\[
L = \lambda \times W
\]

Where:
- `L`: average in-flight operations.
- `lambda`: average throughput.
- `W`: average latency.

If downstream processes 100 requests/second at an average latency of 200 ms:

\[
L = 100 \times 0.2 = 20
\]

Roughly 20 in-flight requests correspond to that average throughput/latency. This is not a recommendation to set concurrency to exactly 20; leave headroom for tail latency, bursts, connection limits, and overload behavior.

### 11.1. Bound by the Narrowest Dependency

If service A has 100 workers while the database permits only 30 connections, database concurrency must respect database capacity. Adding workers does not make the database faster.

Set dedicated quotas for each resource:
- CPU transforms.
- Database connections.
- HTTP client connections.
- File descriptors.
- Memory/in-flight payloads.
- Sink write throughput.
- Per-tenant quotas.

## 12. Bulkheads: Isolating Resources Across Stages

Bulkheads partition pools or concurrency budgets by dependency/stage so one slow component cannot consume all workers.

Example:
- CPU transforms: fixed CPU executor.
- Database calls: per-DB semaphore and pool.
- External API A: dedicated concurrency cap.
- External API B: separate concurrency cap.
- Sink: dedicated queue and batching.

~~~mermaid
flowchart TD
    G["Dataflow graph"] --> C["CPU pool: 8"]
    G --> D["Database bulkhead: 24"]
    G --> A["API A bulkhead: 12"]
    G --> B["API B bulkhead: 6"]
    C --> O["Downstream stages"]
    D --> O
    A --> O
    B --> O
~~~

Numbers are illustrative. Bulkheads contain blast radius, but total threads, connections, queues, and memory must still sum below process-wide resource limits.

## 13. Semaphores for Bounding In-Flight Operations

For asynchronous clients, a `Semaphore` can cap genuinely active operations. Illustrative example:

~~~java
final class LimitedClient {
    private final Semaphore permits = new Semaphore(24);
    private final RemoteClient client;

    LimitedClient(RemoteClient client) {
        this.client = client;
    }

    CompletableFuture<Response> call(Request request) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("Concurrency quota exhausted")
            );
        }

        try {
            return client.callAsync(request)
                .whenComplete((response, error) -> permits.release());
        } catch (RuntimeException error) {
            permits.release();
            throw error;
        }
    }
}
~~~

This snippet assumes `client.callAsync` returns a future that completes only when the operation genuinely finishes, and synchronous exceptions are thrown before returning a future. If a timeout wrapper completes the future while the remote request keeps running, do not release the permit prematurely; tie release to actual client completion/cancellation signals.

`tryAcquire` fails immediately when quota is exhausted. If waiting is desired, use a bounded queue and deadline; never block indefinitely on an event loop.

## 14. Rate Limiting with Token Buckets

A token bucket permits short bursts while bounding the average rate:
- Bucket has capacity `B`.
- Tokens refill at rate `r` tokens/second.
- Each operation consumes one token.
- If empty, operations either wait within bounds or are rejected.

~~~mermaid
flowchart LR
    T["Token refill rate"] --> B["Token bucket"]
    R["Incoming requests"] --> B
    B -->|"token available"| A["Admit request"]
    B -->|"empty"| Q["Wait / reject"]
~~~

Token buckets fit API request/second limits or tenant quotas. Leaky buckets smooth output rates further. Fixed and sliding windows exhibit different burst behaviors; choose the algorithm matching your dependency's contract.

Rate limiters require appropriate clocks and state across multiple processes. A local limiter per worker multiplies total quota by worker count; cluster-wide quotas need centralized/distributed coordination or partitioned per-worker budgets.

## 15. Bounded Queues and Admission Control

Every queue holding payloads needs a capacity. When full, enforce a policy:
- Upstream backpressure.
- Early rejection.
- Persistence to a durable broker/store.
- Dropping only data permitted to be lost.
- Throttling producer rates.
- Tenant or priority separation.

Do not move work from one bounded queue into another unbounded queue. For instance, an executor backed by `ArrayBlockingQueue` still retains millions of objects on the heap if callers instantiate millions of futures prior to submission.

Admission control should happen before allocating many tasks or copying payloads. When remaining deadline is too short to finish, rejecting early saves more resources than admitting work only to time out later.

## 16. Combining Quotas with Reactive Streams Backpressure

Reactive Streams uses `request(n)` for subscribers to signal how many items they are ready to receive. Demand regulates item delivery, yet applications must still bound concurrency within each item.

A subscriber that requests 100 elements and spawns 1,000 unbounded async tasks can still overload the executor. Coordinate:
- Demand batches.
- In-flight operation counts.
- Queue capacity.
- Retry budgets.
- Per-event deadlines.
- Cancellation and error propagation.

Do not request additional items simply because a callback enqueued a task; request more only when downstream capacity genuinely allows it.

## 17. Coordinating Retries and Deadlines

Before scheduling a retry:
1. Is the error retryable?
2. Are attempts still remaining?
3. Does the retry budget have tokens?
4. Does the deadline have enough time for backoff plus a new attempt?
5. Did the dependency send `Retry-After`?
6. Is the side effect idempotent or can its outcome be verified?
7. Is concurrency quota available?

If any check fails, stop retrying and route to error handling, DLQ, source replay, or an appropriate pending state.

A retry without enough time left to complete only adds load and generates another timeout.

## 18. Cancellation and Orphan Work

When a deadline expires, cancelling a future or subscription may halt subsequent stages, but it does not guarantee all I/O or remote side effects have stopped.

Ensure you:
- Propagate cancellation across stages.
- Cancel pending retry timers.
- Refuse to submit new downstream stages after cancellation.
- Close resources and release permits at the right time.
- Verify whether clients truly support cancellation.
- Use idempotency/reconciliation for operations with unknown outcomes.
- Monitor orphan tasks and requests still running after caller timeout.

If a retry is scheduled and the event expires before it fires, cancel the timer or re-check the deadline in the callback before calling the dependency.

## 19. Per-Tenant Quotas and Fairness

One tenant can emit a burst that monopolizes connections or workers from other tenants. Configure:
- Global concurrency caps.
- Per-tenant concurrency caps.
- Per-tenant rate limits.
- Bounded priority queues.
- Weighted fair scheduling.
- Dedicated retry budgets per tenant or dependency.

Never enforce per-tenant limits without a global cap. The sum of tenant quotas must still stay safely below actual downstream capacity.

With key-partitioned streams, hot keys can saturate one worker while other partitions sit idle. Monitor queue age, key skew, and per-partition throughput; scaling workers will not speed up a serialized key if per-key ordering is required.

## 20. Example Pipeline Policy

A pipeline ingests `OrderEvent`, enriches via an API, computes results, and writes to a database. Illustrative policy:

| Component | Limit |
| --- | --- |
| End-to-end deadline | 2,000 ms |
| Queue admission | Max 100 ms |
| Enrichment attempt timeout | Max 500 ms or remaining deadline |
| Max attempts | 3, including initial call |
| Backoff | Exponential, full jitter, 200 ms cap |
| Retry budget | 10% of original requests in 1-minute window |
| API concurrency | 24 in-flight |
| API rate | 100 requests/s |
| API waiting queue | 200 operations |
| DB concurrency | Match connection pool, e.g., 16 |
| Sink reserve | 300 ms |
| On deadline expiration | Do not start new stage/attempt |

Numbers only illustrate how quotas compose. Benchmark and tune against real SLOs, API contracts, database capacity, and payload sizes.

### 20.1. Flow on API Timeout

~~~mermaid
flowchart TD
    A["Receive event + deadline"] --> B["Admission / rate limit"]
    B --> C{"Concurrency permit?"}
    C -->|"No"| R["Reject or bounded wait"]
    C -->|"Yes"| D["Call API with remaining timeout"]
    D --> E{"Success?"}
    E -->|"Yes"| F["Release permit and continue graph"]
    E -->|"No"| G{"Retryable + attempts left?"}
    G -->|"No"| H["Fail / DLQ"]
    G -->|"Yes"| I{"Retry budget and deadline?"}
    I -->|"No"| H
    I -->|"Yes"| J["Backoff + jitter"]
    J --> B
~~~

Each retry loop passes back through admission and concurrency control. Do not hold a permit during backoff. Permits should be held only while an operation is genuinely in-flight.

## 21. Essential Metrics and Alerts

| Metric | What it reveals |
| --- | --- |
| Deadline exceeded count | How many events failed to finish in time |
| Remaining budget at stage entry | Time budget available when entering each stage |
| Queue wait duration | Admission/worker wait time |
| Attempt count distribution | Average and tail attempt counts |
| Retry rate / original request rate | Retry amplification |
| Retry budget exhausted | Retry quota depletion |
| Backoff scheduled duration | Wait time before retries |
| In-flight concurrency | Active running operations |
| Semaphore rejections | Requests denied due to permit exhaustion |
| Rate-limit rejections | Requests exceeding allowed rate |
| Queue depth and oldest age | Backlog size and work age |
| Cancellation/orphan count | Work still running past deadline |
| Downstream latency/errors | Dependency health |
| Per-tenant quota usage | Fairness and noisy-neighbor tenants |

Alerts should not look solely at absolute retry counts. Correlate retry/original ratios, error rates, and dependency latency to distinguish legitimate high traffic from retry storms.

## 22. Common Mistakes

1. Setting independent 2-second timeouts per stage without an end-to-end deadline.
2. Treating `maxAttempts = 3` as three retries when configuration expects three total calls.
3. Retrying every exception, including validation and authorization failures.
4. Retrying immediately, synchronizing clients into bursts.
5. Omitting jitter so all workers retry simultaneously.
6. Nesting retries across multiple layers, multiplying request counts.
7. Retrying side effects without idempotency keys.
8. Holding semaphore permits during backoff.
9. Bounding concurrency without bounding rate or queue depth.
10. Using unbounded queues to avoid rejections.
11. Adding workers when the database or API is already saturated.
12. Releasing permits immediately on caller timeout while remote work continues.
13. Using local rate limiters while assuming they enforce cluster-wide quotas.
14. Letting one tenant monopolize all workers and connections.
15. Failing to measure retry amplification, queue age, and remaining deadlines.

## 23. Quota Design Process

1. **Define SLOs:** end-to-end latency, throughput, freshness, and availability.
2. **Map the graph:** sources, operators, dependencies, queues, and sinks.
3. **Measure baselines:** latency distributions, CPU, memory, connections, and queues.
4. **Set deadlines:** propagate remaining budget through the graph.
5. **Set attempt timeouts:** stay within deadlines and dependency contracts.
6. **Define retries:** error classification, `maxAttempts`, and retry ownership.
7. **Set retry budgets:** cap retry traffic per dependency/tenant.
8. **Choose backoff:** exponential, jitter, and `Retry-After`.
9. **Protect side effects:** idempotency keys or transactions.
10. **Set concurrency:** match CPU, connection pools, and downstream capacity.
11. **Set rate limits:** match API or tenant quotas.
12. **Set queue capacity:** bounded buffers and admission policies.
13. **Wire backpressure:** demand, pause, rejection, or durable backlogs.
14. **Design cancellation:** timers, futures, permits, and remote requests.
15. **Run load/failure tests:** bursts, dependency slowdowns, timeouts, and retry storms.
16. **Monitor and tune:** retry ratios, deadlines, queue age, and resource usage.

## 24. Practice Lab: Protecting the Enrichment Stage

A dataflow processes `OrderEvent`:
- Normal arrival rate: 80 events/s.
- Burst: 180 events/s for 20 seconds.
- Enrichment API quota: 100 requests/s.
- Normal API latency p95: 120 ms, can spike to 700 ms.
- End-to-end deadline: 1,500 ms.
- API permits up to 20 concurrent requests from the application.
- Some 503 errors are retryable; 400 errors are non-retryable.
- Sink requires a 250 ms commit reserve.
- Events may replay after restarts.

Design the policy and answer:

1. What is the maximum remaining deadline for enrichment if queue admission and validation consumed 200 ms?
2. How should `maxAttempts` be defined unambiguously?
3. How should 503 retries use backoff and jitter?
4. Why not retry 400 errors?
5. What concurrency limit and rate limit are needed for the API?
6. During a 180 events/s burst, how do admission/backpressure handle excess above quota?
7. How should the retry budget be capped per dependency?
8. What idempotency key fits if enrichment has side effects?
9. When the deadline expires while a remote call is still running, how should the permit be handled?
10. Which metrics detect retry storms and queue growth?
11. If API p95 rises to 700 ms, should `maxAttempts` be increased?
12. How do you verify event replays do not create duplicate side effects?

<details>
<summary>Suggested Solution</summary>

After 200 ms spent, 1,300 ms remain for enrichment, aggregation, and sink. Sink needs a 250 ms reserve; leave additional time for aggregation and scheduling instead of giving all remaining 1,050 ms to the API. Cap attempt timeout by remaining deadline, e.g., 500 ms per attempt, retrying only while sufficient time remains.

Set `maxAttempts = 3` covering the initial call plus up to two retries. Retry 503s with exponential backoff and full jitter while honoring `Retry-After`; 400 is a permanent input failure so fail/DLQ it. Cap API concurrency at 20 and rate at 100/s; keep queues finite so producers exert backpressure or buffer in durable storage when bursts exceed capacity. Start the retry budget at 10% of original requests in a rolling window and tune from measurements. Idempotency keys must be stable per logical enrichment operation/event ID. On timeout, release permits only when the client confirms the request has finished/cancelled; while remote work still runs, count it against in-flight capacity. Monitor retry/original ratio, 503 rate, deadline exceeded, queue age, in-flight count, semaphore rejections, and orphan requests. Slower API latency calls for reviewing concurrency, timeouts, and capacity; raising `maxAttempts` can amplify load. Replays require sink idempotency or deduplication by event/operation ID.

</details>

### Self-Check Questions

1. **How do timeouts and deadlines differ?** Timeouts bound a single operation; deadlines bound total time until an absolute instant.
2. **Does `maxAttempts` include the first call?** Specify explicitly; in this lesson, yes.
3. **Why is a retry budget needed?** To bound extra traffic when a dependency is failing.
4. **What does jitter solve?** It prevents clients from retrying in synchronized waves.
5. **Should 400 errors be retried?** Usually no, because unchanged input produces the same failure.
6. **What is an idempotency key used for?** Preventing one logical side effect from executing multiple times.
7. **How do concurrency limits differ from rate limits?** One bounds active in-flight work; the other bounds operation start rate over time.
8. **Does queue capacity replace concurrency?** No; queues hold waiting work while concurrency bounds executing work.
9. **Why not hold permits during backoff?** Because the operation is not in-flight and permits should go to active work.
10. **Does a timeout guarantee the remote operation stopped?** No; verify cancellation semantics.
11. **Is Reactive Streams `request(n)` enough to protect the whole pipeline?** No, if subscribers spawn unbounded tasks or push into unbounded queues downstream.
12. **When should retries stop?** When the error is non-retryable, attempts/budget/deadline are exhausted, or side effects are unsafe to repeat.

## 25. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Timeout** | Maximum duration for a single operation or wait |
| **Deadline** | Final instant by which an entire operation must complete |
| **Time budget** | Remaining time allocated across stages |
| **Attempt** | A single execution of an operation |
| **Max attempts** | Maximum executions, which by convention may include the first call |
| **Retry budget** | Quota on total retry traffic within a window |
| **Exponential backoff** | Increasing wait duration exponentially |
| **Jitter** | Randomizing retry delays |
| **Idempotency key** | Identifier for a logical operation to prevent duplicate side effects |
| **Concurrency limit** | Cap on simultaneously in-flight operations |
| **Rate limit** | Cap on operation start rate |
| **Bulkhead** | Resource isolation across stages/dependencies |
| **Admission control** | Deciding whether to accept, wait, or reject work |
| **Bounded queue** | Queue with finite capacity |
| **Backpressure** | Throttling upstream based on downstream capacity |
| **Retry amplification** | Extra traffic multiplier caused by retries |
| **Orphan request** | Request still executing after caller timeout/cancellation |
| **Retry-After** | Dependency signal advising clients to wait before retrying |

## 26. Conclusion

Time quotas, retries, and parallelism limits protect one another. Deadlines keep end-to-end latency within SLOs; attempt limits and retry budgets stop transient errors from turning into retry storms; backoff and jitter reduce synchronization; idempotency guards side effects; concurrency limits and bulkheads bound active resource consumption; rate limits protect time-windowed quotas; bounded queues and backpressure govern waiting work.

Propagate deadlines across the graph, retry only eligible errors while budget remains, hold permits strictly for the active operation lifecycle, and bound concurrency, rate, and queues together. Finally, measure retry amplification, remaining budgets, queue age, in-flight work, and dependency health under both steady state and bursts. A safe pipeline knows when to proceed, when to wait within bounds, and when to reject work to protect the whole system.
