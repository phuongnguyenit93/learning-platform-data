# Concurrency Limits, Bounded Queues, and Preventing Load Amplification

## 1. Opening: when retries turn a minor hiccup into a full NoSQL cluster outage

A Java application receives around 4,000 requests/second. Each request may read a document, update a counter, or commit a transaction in a NoSQL cluster. The system runs smoothly until one shard slows down due to compaction, a replica disconnects, or the cluster undergoes failover.

A scenario like this can unfold:

~~~text
Normal:
  API -> NoSQL: 4,000 requests/s
  DB p99:        60 ms
  Error rate:    low

After some replicas slow down:
  DB p99:        900 ms
  Client timeout: 500 ms
  API automatically retries 3 times
  Gateway also retries
  API-side queue grows
  Connection pool stays saturated
  New retries slow the DB down even further
~~~

Many teams only look at the “database error” and increase timeouts, thread counts, connection counts, or retry counts. Yet if **generated load already exceeds processing capacity**, those changes can make the system worse.

An overload-resistant design must answer all of these simultaneously:

1. **How many requests are allowed into the system?** That is *admission control*.
2. **How many requests are allowed to execute concurrently?** That is *concurrency limit*.
3. **How many requests are allowed to wait, and for how long?** That is *bounded queue*.
4. **What happens when capacity is full?** That is *load shedding/backpressure*.
5. **How many extra requests can retries generate?** That is *retry amplification*.
6. **How are resources divided across tenants, shards, and endpoints?** That is *bulkhead/fairness*.
7. **How do we detect whether limits are too tight or too loose?** That is *metrics and control*.

The lesson **“Concurrency Limits, Bounded Queues, and Preventing Load Amplification”** belongs to the **“Distributed Failures and Retries”** chapter of the NoSQL Database module. The focus is protecting the database, API, and users when part of the system slows down or becomes unavailable—not forcing every request to succeed at all costs.

### Learning objectives

After this lesson, you will be able to:

- Distinguish *rate limit*, *concurrency limit*, *connection pool*, and *queue capacity*.
- Use Little's Law and queueing models to estimate work in progress.
- Understand why unbounded queues increase latency, memory pressure, and retry storms.
- Calculate the impact of multi-layer retries and fan-out on distributed NoSQL databases.
- Design bounded executors, semaphores, timeouts, deadlines, and retry budgets in Java.
- Apply bulkheads, token buckets, circuit breakers, and backpressure appropriately.
- Analyze hot partitions, quorum reads/writes, scatter-gather queries, and multi-region timeouts.
- Design 429/503 responses, idempotency, and unknown commit outcome handling.
- Build dashboards, canaries, stress tests, and overload runbooks.
- Choose different policies for reads, writes, background jobs, and critical transactions.

---

## 2. Four distinct resources: rate, concurrency, queues, and connections

The following limits are related, yet **not interchangeable**:

| Concept | Quantity | Solves | Does not automatically solve |
|---|---|---|---|
| Rate limit | Requests/s or tokens/s | Controls arrival rate within a window | Sudden spikes in task duration |
| Concurrency limit | Number of active requests | Bounds concurrent work and resource usage | Rapid arrival bursts without admission control |
| Queue capacity | Number of waiting requests | Absorbs short controlled bursts | Sustained average load exceeding capacity |
| Connection pool limit | Number of DB connections used | Limits/reuses connections to DB | Logical operation count under multiplexing or outside the pool |
| Deadline | Max duration for a request | Cuts off expired work | Excessive incoming load without rejection |
| Retry budget | Allowed count/ratio of retries | Prevents retries from amplifying load | Baseline workload exceeding capacity |
| Bulkhead | Per-group resource cap | Prevents one group from starving others | Global overload if total capacity is mis-sized |

For example, suppose an update request suddenly takes 2 seconds instead of the usual 20 ms. Even if requests/s remains unchanged, the number of active operations can jump roughly 100x. A static rate limit will not necessarily save the connection pool.

### 2.1. Rate limit governs “how fast work enters”

A token bucket might allow 500 requests/s on average with a 100-token burst. It controls the **admission pace**, yet slower-running requests can still pile up inside.

### 2.2. Concurrency limit governs “how much is running right now”

A semaphore with 40 permits for DB operations means at most 40 operations pass the guard simultaneously. This fits whenever each in-flight operation holds a connection, memory, DB CPU, or a remote slot.

### 2.3. Bounded queue governs “how much work may wait”

A queue capped at 80 requests helps absorb brief bursts. However, if the DB serves 100 requests/s while sustained arrivals are 300 requests/s, the queue fills up; **no finite queue can absorb imbalanced load indefinitely**.

### 2.4. Connection limits differ from concurrency in some drivers

A single connection may carry multiple in-flight requests in multiplexing drivers; conversely, one logical request may touch multiple connections during fan-out or quorum operations. Therefore, do not use connection count as the sole proxy for concurrency; observe actual in-flight operations and driver semantics.

---

## 3. Little's Law: estimating requests inside the system

For a stable system under valid measurement conditions, Little's Law states:

\[
L=\lambda W
\]

where:

- \(L\): average number of jobs inside the **system boundary under study**, including both executing and waiting jobs if the boundary includes a queue.
- \(\lambda\): average arrival/completion throughput of the stable system, in jobs per second.
- \(W\): average time a job spends inside that boundary, in seconds.

Example:

\[
\lambda=500\text{ req/s},\quad W=0.04\text{ s}.
\]

Then:

\[
L=500\times0.04=20.
\]

Roughly 20 requests are in the system on average if the law's assumptions hold.

### 3.1. When latency spikes, concurrency surges

Keep incoming throughput at 500 requests/s, while time in the system rises from 40 ms to 800 ms:

\[
L=500\times0.8=400.
\]

If only 50 DB connections are configured and there is no admission control, the remaining requests pile up in queues, connection pools, or upstream layers. Cascading queues can drive total latency sharply upward.

### 3.2. Do not mistake the formula for a p99 SLA

Little's Law describes **averages in a stable system**. It does not predict p95/p99, heavy-tailed service times, correlated failures, or deadline compliance.

Never deduce from \(L=20\) that “20 permits guarantees p99 under 40 ms.” Measure empirically and leave headroom.

### 3.3. Define the exact boundary for L and W

When analyzing a DB executor:

~~~text
Queue wait:    30 ms
DB execution:  50 ms
Total:         80 ms
~~~

To count requests **in queue + executor**, use \(W=80\) ms. To count requests **actively executing on the DB**, use 50 ms and the corresponding active throughput.

Mixing end-to-end latency with single-component concurrency yields wrong numbers.

### 3.4. Queue stability

Let:

- \(\lambda\): arrival rate of work.
- \(\mu\): sustainable service capacity of the worker/DB path.

If over the long run:

\[
\lambda\ge\mu,
\]

the backlog cannot drain back to 0 by lengthening the queue. The queue only **delays the moment of rejection**.

Even when \(\lambda<\mu\), queues still grow temporarily due to bursts, variance, and slow tasks. That is why you need **headroom, bounded queues, and deadlines** together.

---

## 4. Distinguishing offered load, accepted load, and completed load

During overload, a system may report “steady successful throughput,” fooling operators into thinking nothing is wrong.

Example:

~~~text
Offered requests:      9,000/s
Accepted into API:     6,000/s
Completed successfully:4,500/s
Rejected promptly:     3,000/s
Timed out after wait:  1,500/s
~~~

If the dashboard only shows 4,500 completed/s, it hides **9,000 offered/s**.

### 4.1. Variables to measure

- `offered_requests_total`: requests arriving at the admission boundary.
- `accepted_requests_total`: requests admitted for processing.
- `rejected_overload_total`: rejections due to capacity or budget limits.
- `inflight_requests`: requests currently executing inside the protected scope.
- `queue_depth` and `queue_wait_ms`.
- `completed_requests_total`, `failed_requests_total`.
- `deadline_exceeded_total`.
- `client_canceled_total`.
- `retry_attempts_total`.
- `attempts_per_logical_request`.

These metric names are illustrative, not default names from a specific tool.

### 4.2. Fewer successes does not always mean bad admission control

When a cluster can only serve 4,500/s, promptly rejecting 4,500 excess requests protects the p99 of admitted requests. Admitting everything only to let requests time out typically creates wasted work.

### 4.3. One logical request can produce multiple physical attempts

A user clicks **Book Ticket** once. The gateway calls the service, the service calls the DB, and each layer retries. Never count retries as fresh business demand.

Track:

~~~text
logicalRequestId = checkout-9001
attemptId        = attempt-1, attempt-2, ...
~~~

to separate true user demand from system-generated amplification.

---

## 5. The nature of unbounded queues: deferring failure instead of fixing it

A default `LinkedBlockingQueue` without an appropriate bound—or a custom list-backed unbounded queue—lets requests accumulate unchecked.

~~~mermaid
flowchart LR
    C["Clients"] --> A["API"]
    A --> Q["Unbounded queue"]
    Q --> W["Workers"]
    W --> D["NoSQL"]
    D -. "Slow / timeout" .- W
    Q --> M["Memory grows"]
    Q --> T["Queue wait exceeds deadline"]
    T --> R["Clients retry"]
    R --> A
~~~

### 5.1. Memory can be exhausted

If each queued job holds 32 KiB of state, 100,000 queued jobs consume roughly:

\[
100000\times32\text{ KiB}=3\,200\,000\text{ KiB}
\approx3.05\text{ GiB}.
\]

This is an illustrative calculation; real requests also hold object graphs, closures, trace contexts, body buffers, and connection/response state, making memory footprint more complex.

### 5.2. Expired requests still burn resources

Suppose the client deadline is 500 ms, while queue wait reaches 1.5 seconds. By the time a worker picks up the job, the user has already given up. If the server still queries the DB and writes a response nobody receives, it wastes precious capacity.

### 5.3. Larger queues make p99 worse

Assume steady service throughput of 200/s and 1,000 requests sitting in the queue. Under an idealized average model, drain time is roughly at least:

\[
T_{\text{drain}}\approx\frac{1000}{200}=5\text{ s}
\]

with zero new arrivals, ignoring in-flight work and service-time variance.

An API with a 200 ms SLO **gains nothing** from “surviving” a 1,000-request queue if every request sits for seconds.

### 5.4. Garbage collection and retries amplify further

Large queues raise heap pressure and GC pauses. GC slows workers, slower workers lengthen queues, and client timeouts trigger more retries—forming a **positive feedback loop**.

### 5.5. Size queues based on wait time

Never size queues simply because free RAM exists. If the system serves 200/s and the queue budget is 100 ms, a 1,000-slot queue makes no sense for an interactive path. Base sizing on observed service rate, deadlines, and tail latency.

---

## 6. Bounded queues: fail early to protect the system

A bounded queue caps how many requests may wait:

~~~text
Active workers: 20
Waiting queue: 40
Additional request:
  if active+waiting capacity available -> accept
  else -> reject as overloaded
~~~

Key insight: **a full queue is not an unexpected bug; it is an intentional admission outcome**.

### 6.1. Policies when the queue is full

| Policy | Behavior | When appropriate |
|---|---|---|
| Reject immediately | Return 429/503 or typed error | Interactive requests, tight deadlines |
| Wait for a bounded time | Wait up to X ms for a permit/slot | Work with a sufficiently long deadline |
| Drop oldest | Evict oldest task to accept newest | Telemetry/coalescing where loss is acceptable |
| Drop newest | Drop incoming work | Certain best-effort streams |
| Persist to durable queue | Save intent, process asynchronously | Business workflows with a `PENDING` state |
| Coalesce/deduplicate | Merge identical requests | Cache refreshes, metrics, same-key reads |
| Synchronous fallback | Serve from another source | Only if fallback genuinely has capacity |
| Caller-runs | Calling thread executes the job | Only with carefully designed backpressure |

Never use a drop policy for monetary transactions or resource allocations unless the business contract permits it.

### 6.2. The `CallerRunsPolicy` trap

In a Java executor, `CallerRunsPolicy` makes the HTTP request thread run the DB task itself when the queue is full. This creates backpressure, but can also:

- Tie up event-loop or request threads for long periods.
- Stall connection acceptors.
- Propagate congestion from the DB up to the gateway.
- Execute tasks past their deadlines.

Understand the execution model before using it; **do not assume caller-runs is safer than rejection**.

### 6.3. Even a bounded queue can wait too long

Having 100 waiting slots does not mean every queued request stays valid. Check the deadline **before enqueuing, upon dequeuing, and right before starting any side effect**.

### 6.4. An in-memory bounded queue is not a durable message queue

If a process crashes, tasks living only in RAM are lost. For async workflows that promise execution after ACK, use a durable queue, transaction/outbox, or appropriate persistence mechanism.

**HTTP 202 Accepted is only honest if the application clearly defines how durably the intent was stored and that the business action is not yet complete.**

---

## 7. Where should concurrency limits live?

A request crosses multiple layers:

~~~text
Client
  -> Gateway
    -> Checkout API
      -> Inventory Service
        -> NoSQL router
          -> Shard A/B/C
~~~

You may need limits at multiple points, provided you know which resource each limit protects.

### 7.1. Gateway/global admission

Protects the entire system from excessive external arrival rates, abuse, or traffic spikes. Rate limits can key off tokens, users, IPs, tenants, or operations.

However, a global rate limit is blind to a single hot shard.

### 7.2. Service-level concurrency

For example, at most 100 checkout operations waiting/executing. Protects service threads, memory, connection pools, and downstream call volume.

### 7.3. Dependency-level bulkheads

If a service calls both Inventory DB and Search Engine, give each dependency its own quota:

~~~text
Inventory:
  max in-flight = 40

Search:
  max in-flight = 80

Analytics:
  max in-flight = 10
~~~

If Search becomes overloaded, it cannot exhaust Inventory's permits.

### 7.4. Per-shard / per-key limits

One hot tenant or overloaded partition should not consume the concurrency reserved for the whole cluster.

Example:

~~~text
Global DB in-flight <= 200
Per-shard in-flight <= 30
Per-tenant in-flight <= 15
Admin report in-flight <= 5
~~~

These numbers are illustrative; tune from real benchmarks and capacity.

### 7.5. Do not naively multiply local limits

If 10 API instances each allow 100 concurrent DB calls, the fleet can generate **1,000 in-flight calls**. A local limit is not a cluster-wide limit.

Achieving a global limit requires cluster-aware admission/coordination or splitting per-instance budgets alongside autoscaling plans.

---

## 8. Rate limiters: token bucket and leaky bucket

**Rate limiting** and **concurrency limiting** are frequently paired together.

### 8.1. Token bucket

A bucket has:

- Capacity \(B\) tokens.
- Refill rate \(r\) tokens/second.
- Each request consumes tokens per a cost policy.

Example:

~~~text
Refill rate: 100 tokens/s
Burst capacity: 200 tokens
1 simple read: 1 token
1 admin query: 20 tokens
~~~

Short bursts up to the budget succeed; sustained rate is throttled.

### 8.2. Leaky bucket

A leaky bucket buffers a bounded amount of work and releases it at a relatively steady pace, depending on the implementation. It helps when downstream prefers smooth flow, though holding requests too long still breaks deadlines.

### 8.3. Concurrency and rate are not equivalent

Compare two workloads both arriving at 100 requests/s:

- Request type A takes 10 ms -> average in-flight is about 1.
- Request type B takes 1 s -> average in-flight is about 100.

A shared 100 req/s rate limit **does not equally protect** against long-held resources. Concurrency limits are needed.

### 8.4. Weighted cost

A point lookup and a global scatter-gather query have vastly different costs. Compute token or capacity cost using:

- Shards touched.
- Expected records or index keys scanned.
- Aggregation complexity.
- Read/write units on managed services.
- Tenant tier or priority.

Calibrate cost estimates against telemetry; query planners can pick plans that differ from static estimates.

---

## 9. Preventing load amplification: why multi-layer retries are dangerous

Suppose a request crosses three layers A -> B -> C. Each layer is configured for **up to 3 attempts**, including the initial call.

If every layer exhausts retries and each attempt reaches C:

\[
3\times3\times3=27
\]

calls hit C for **a single user intent** in the worst case.

~~~mermaid
flowchart TD
    U["1 logical client request"] --> A["A: up to 3 attempts"]
    A --> B["B: up to 3 attempts per A attempt"]
    B --> C["C: up to 3 attempts per B attempt"]
    C --> R["Up to 27 deepest attempts"]
~~~

When the system is degraded, multiple layers are far more likely to exhaust all retries simultaneously, amplifying load precisely when the backend is weakest.

### 9.1. Bounding formula

With \(k\) independent retry layers where layer \(i\) allows up to \(a_i\) attempts, the upper bound on calls reaching the deepest layer under nested retries is:

\[
A_{\max}=\prod_{i=1}^{k}a_i.
\]

This is an **upper bound**, not a claim that every real request hits the maximum.

### 9.2. Expected attempts for one layer

If each attempt fails independently with probability \(p\), stopping on success or at max attempts \(m\):

\[
E[A]=1+p+p^2+\cdots+p^{m-1}.
\]

For \(m=3,p=0.1\):

\[
E[A]=1+0.1+0.01=1.11.
\]

For \(p=0.8\):

\[
E[A]=1+0.8+0.64=2.44.
\]

**The independence assumption breaks down during cluster overload:** failures correlate across time, nodes, partitions, and networks. Retries can therefore worsen instability beyond what simple math predicts.

### 9.3. Error-dependent retry load

Suppose baseline traffic is 2,000 logical requests/s, and during an incident each request averages 2.5 DB attempts:

\[
\lambda_{\text{physical}}
=2000\times2.5
=5000\text{ attempts/s}.
\]

A backend whose capacity already dropped from 2,500/s to 1,500/s now faces 5,000 attempts/s. Retries **push the imbalance much further**.

### 9.4. Retry storms are positive feedback loops

~~~text
Slow DB -> Timeouts -> Retries
  -> Higher in-flight -> Longer queues
  -> Even slower DB/connection pool -> More timeouts
  -> More retries -> ...
~~~

Breaking the loop requires **cutting offered work**, not merely raising connection counts or timeouts.

---

## 10. Retrying at the right layer with a shared retry budget

A generally effective rule: **make a single layer responsible for retrying a given error class and operation**, instead of letting gateway, SDK, service, and driver retry blindly atop one another.

### 10.1. Why single-layer retry ownership is easier to govern

The designated retry layer knows:

- Remaining request deadline.
- Whether the operation is idempotent.
- Whether the outcome can be verified.
- Whether the backend is overloaded.
- Which shard the prior attempt hit.
- Total attempts spent so far.
- Whether retrying on `429/503` is permitted.

### 10.2. Do not blindly disable all retries

Some drivers handle topology refreshes or retryable reads/writes according to published semantics. Do not strip those blindly if they handle transient faults cleanly.

Instead, **inventory all retry layers**, cap total attempts and deadlines, and prevent uncontrolled amplification of the same failure.

### 10.3. Ratio-based retry budgets

Instead of granting every request three retries unconditionally, impose an aggregate cap:

~~~text
Per 100 original succeeded/admitted requests
Allow at most 5 or 10 retry attempts
within the same window and workload class.
~~~

This is a policy example, not a universal ratio. A retry budget prevents unbounded secondary traffic when success rates collapse.

### 10.4. Per-request retry budgets

A single request might enforce:

~~~text
Total deadline: 600 ms
Max attempts:  2
Maximum retry wait: 100 ms
Remaining time before attempt 2: 250 ms
~~~

If only 15 ms remain while DB p50 is 40 ms, another retry is unlikely to succeed. Stop and return an appropriate error.

### 10.5. Never retry business rejections

`ConditionalCheckFailed`, duplicate requests with a mismatched payload, out-of-stock, or validation errors are not transient failures to retry blindly. Classify errors before deciding.

---

## 11. Exponential backoff and jitter

A basic backoff policy:

\[
b_n=\min(b_{\max},b_0 2^{n-1})
\]

where \(n\) is the retry index (excluding the initial attempt) and \(b_0\) is the base delay.

### 11.1. Why is jitter needed?

If 10,000 clients time out together and all wait exactly 100, 200, and 400 ms, they will repeatedly **slam the backend in synchronized waves**.

Full jitter picks a random wait:

\[
wait_n\sim U(0,b_n).
\]

This spreads retries smoothly across time, reducing synchronized retry waves.

### 11.2. Example

~~~text
Initial attempt: immediate
Retry 1 cap:     100 ms -> wait random [0,100]
Retry 2 cap:     200 ms -> wait random [0,200]
Retry 3 cap:     400 ms -> wait random [0,400]
Total request deadline: 800 ms
~~~

This illustrates the mechanism, not a one-size-fits-all config. Wait times must fit within the **total deadline** so expired requests do not keep retrying.

### 11.3. Honor `Retry-After` when sensible

A `429 Too Many Requests` or `503 Service Unavailable` response may include a `Retry-After` hint. Clients can honor it if the business deadline allows and it will not induce a synchronized stampede.

`Retry-After` does not guarantee the backend will be healthy right at that second; pair it with jitter and retry budgets.

### 11.4. Slow retries can still corrupt state

Backoff lowers request rate, **not non-idempotency**. Retrying `chargeCreditCard()` with a fresh request ID can still double-charge even after waiting 30 seconds.

---

## 12. Deadlines, timeouts, and queue age

Distinguish:

- **Connect timeout:** time to establish a connection.
- **Acquire timeout:** time waiting for a connection or permit.
- **Queue timeout:** time allowed to wait in a queue.
- **Operation timeout:** time waiting for DB execution.
- **End-to-end deadline:** cutoff when the whole request must finish or abort.

### 12.1. End-to-end deadline matters more than isolated timeouts

Suppose an API has a 500 ms SLO, yet steps allow:

~~~text
Queue wait:         400 ms
Connection acquire: 300 ms
DB operation:       500 ms
Retry wait:         200 ms
DB retry:           500 ms
~~~

Total latency can blow far past expectations. Never grant every layer an independent 500 ms timeout without bounding the sum.

### 12.2. Deadline propagation

The API receives a deadline and passes remaining budget downstream:

~~~text
HTTP budget = 500 ms
Auth takes 30 ms
Queue wait takes 20 ms
Remaining = 450 ms

Inventory DB timeout <= remaining minus response reserve
~~~

These numbers are illustrative. Real code must reserve time for network transit, serialization, and response delivery.

### 12.3. Use a monotonic clock for durations

In Java, `System.nanoTime()` is suited for measuring elapsed time. Avoid relying solely on `System.currentTimeMillis()` for elapsed-time deadlines because wall-clock time can jump.

### 12.4. Canceling a request does not necessarily cancel a DB write

A client canceling a `CompletableFuture` or dropping an HTTP connection **does not guarantee** the DB operation stopped or failed to commit. Especially after a write timeout, the outcome may be `UNKNOWN`; handle it with idempotency and reconciliation.

### 12.5. Queues should drop expired jobs before running them

If a queued job reaches the head after its deadline, avoid hitting the DB just to generate wasted load. For mutating side effects, verify whether execution **had already started** so cancellation is not confused with rollback.

---

## 13. Admission control: decide before spending expensive resources

A protective processing pipeline:

~~~mermaid
flowchart TD
    R["Incoming logical request"] --> V["Authenticate, validate, classify"]
    V --> B{"Remaining deadline sufficient?"}
    B -- "No" --> E["Reject expired request"]
    B -- "Yes" --> T{"Tenant / rate budget?"}
    T -- "No" --> Q["429 / policy rejection"]
    T -- "Yes" --> P{"Concurrency permit available?"}
    P -- "No" --> O["503/429, retry hint"]
    P -- "Yes" --> D["Execute bounded DB operation"]
    D --> F["Release permit in finally"]
~~~

This sketch does not require every request to wait in a blocking manner. Early admission rejects excess work before allocating connections, transaction state, or data scans.

### 13.1. Place limits as close to the protected resource as practical

A global gateway limit cannot tell if one DB shard is hot. A per-shard limiter in the service or driver adapter reacts much more directly.

However, limiting only at the DB server after the API has already allocated 20,000 request objects can still exhaust application memory. **Layer defenses with clear scopes**, without duplicating retries.

### 13.2. Failing fast often beats failing slow

When queues/permits are full, returning 503 promptly with an explicit overload status helps clients:

- Avoid waiting for a timeout only to retry poorly.
- Fall back gracefully or prompt users to retry later.
- Preserve threads and connections for requests that can still succeed.

### 13.3. Return 429 or 503?

Typically:

- `429` fits client/tenant rate or quota limits, optionally with `Retry-After`.
- `503` fits system or dependency capacity unavailability.

These are **API design conventions**, not rigid rules overriding your existing contracts. Return clear errors, track retryable vs. permanent outcomes, and avoid leaking internal details.

### 13.4. Never report business completion when only queuing succeeded

If an API persists a request into a durable queue, it may return `202 Accepted` with a request ID and status endpoint. Never return `CONFIRMED` before the authoritative transaction commits.

---

## 14. Bulkheads: keep one failure from sinking other features

**Bulkheads** borrow the concept of watertight ship compartments: each workload gets isolated resources.

For example, an application might allocate:

~~~text
DB point reads:            80 permits
DB inventory transactions: 30 permits
Search queries:           40 permits
Admin analytics:           5 permits
Background reindex:        5 permits
~~~

If Search slows to 10 seconds, it cannot exhaust the permits needed for Inventory.

### 14.1. Dependency-based bulkheads

Separate:

- Connection pools for transactional DBs where needed and supported.
- Executors or semaphores for search.
- Dedicated worker pools for batch work.
- Separate queues for user-facing vs. background tasks.

### 14.2. Tenant-based bulkheads

One large tenant might send 90% of traffic. If all tenants share a single FIFO queue, the noisy tenant can monopolize queue slots.

Solutions:

- Per-tenant concurrency budgets.
- Weighted fair queueing.
- Per-tenant queue limits or quotas.
- Priority lanes for critical traffic.
- A global cap on top to protect the whole cluster.

### 14.3. Overly rigid bulkheads can underutilize capacity

If group A is idle while group B is overloaded, strict partitions leave A's capacity unused. Flexible designs can allow bounded borrowing under a global cap with clear thresholds and priorities.

Avoid building complex fairness schedulers unnecessarily for small workloads; start with observable limits and tune iteratively.

### 14.4. Bulkheads do not fix a hot shard

Two API instances with solid bulkheads both querying the same hot partition can still overload that partition. You need per-key/per-partition limits or data model changes.

---

## 15. Circuit breakers vs. concurrency limiters

A **circuit breaker** monitors error rates and latency and can temporarily pause calls to a dependency that appears unhealthy.

Its states are commonly illustrated as:

~~~text
CLOSED -> call normally, measure errors
OPEN -> fail fast for a cooldown interval
HALF_OPEN -> allow limited controlled probes
~~~

### 15.1. Two mechanisms solving different questions

- **Concurrency limiter:** “How much work is allowed to run right now?”
- **Circuit breaker:** “Is the dependency in a state where we should pause calling it?”

A slow dependency may still return successes while tying up resources; concurrency limits bound in-flight usage. Conversely, an immediate 100% failure rate might keep in-flight counts low; a circuit breaker sheds futile traffic.

### 15.2. Never trip a circuit breaker on business rejections

Out-of-stock, CAS conflicts, or request validation failures are valid business outcomes, not dependency outages.

### 15.3. Half-open needs a probe budget

If reopening a circuit lets 10,000 queued requests flood through at once, it triggers another storm. Half-open states need bounded probes and clear close/reopen criteria.

### 15.4. Fallbacks consume capacity too

Shifting all traffic from DB A to DB B when A fails can knock over DB B. Bulkheads and admission control must cover fallback paths so failures do not cascade to backups.

---

## 16. Adaptive concurrency: shrink in-flight limits when latency degrades

A static concurrency limit works well when capacity is steady. In NoSQL clusters, however, capacity fluctuates due to:

- Compaction and repair.
- Failover and leader elections.
- Autoscaling or resharding.
- Network jitter.
- Hot partitions.
- Diurnal traffic shifts.
- Backups and index builds.
- Shared cloud infrastructure.

An **adaptive concurrency limiter** uses signals like latency, queue wait, error rates, and outstanding requests to adjust limits safely.

### 16.1. AIMD intuition

A simple controller might:

- Increase the limit slowly when latency is healthy and headroom exists.
- Decrease the limit sharply upon detecting congestion.
- Enforce cooldown/hysteresis to avoid oscillation.
- Bound adjustments within safe min/max thresholds.

Illustrative behavior:

~~~text
Limit 40, healthy latency -> 41 -> 42
P99 spikes -> drop to 30
After stable recovery -> climb gradually
~~~

This is not a universal formula; validate with load tests and real telemetry.

### 16.2. Pitfalls of reacting to instantaneous p99

p99 is noisy and volume-sensitive. Cutting concurrency on a handful of slow samples—or raising it too eagerly after an idle lull—causes oscillation.

You need:

- Sufficiently large measurement windows.
- Hysteresis and cooldowns.
- Separation of upstream vs. downstream errors.
- Visibility into both throughput and queue wait.
- Caps on abrupt step changes.
- Ceilings keeping limits within cluster capacity.

### 16.3. Low latency alone does not prove spare capacity

When rejecting 80% of requests, the p99 of the admitted 20% may look fantastic. Adaptive controllers must track offered load and rejection rates alongside latency.

### 16.4. Do not rely on autoscaling as the sole defense

HPA or database autoscaling takes time to provision nodes, move shards, warm caches, and stabilize. While arrivals exceed current capacity, admission control and bounded queues must protect the system **during the scale-up window**.

---

## 17. Fan-out amplifies load even without retries

A single search request can hit 16 shards:

~~~text
1 user query
  -> 16 shard queries
  -> each shard reads 2 replicas depending on consistency
~~~

Network operations quickly exceed 16. If that user query retries twice, the entire fan-out repeats.

### 17.1. Simple downstream load formula

Let:

- \(Q\): logical requests/s.
- \(F\): average downstream fan-out branches.
- \(A\): average attempts per branch.

An estimate:

\[
C_{\text{downstream}} \approx QFA.
\]

Example:

\[
Q=300,\quad F=12,\quad A=1.5
\]

gives:

\[
C\approx300\times12\times1.5=5400
\]

downstream branch attempts/s.

This assumes uniform topology and excludes internal quorum/redirect RPCs; always measure actual traffic.

### 17.2. Bounded fan-out per shard

Do not fire 100 shard tasks concurrently if the DB/client only sustains 10 active. Combine a global semaphore with per-shard limits to shave peaks, checking remaining deadlines before dispatching each branch.

### 17.3. One slow branch can fail the entire result

If a report requires all 20 shards, one lagging shard delays the whole query. Retrying all 20 shards after one branch times out wastes work on the 19 that succeeded.

Depending on the engine/API, you may retry only the failed branch per protocol—while ensuring **consistent snapshot/completeness** rather than stitching mismatched points in time for strict reports.

### 17.4. Partial results require an explicit contract

Search UIs can show clearly labeled partial results, whereas financial aggregations must never silently drop an unreachable shard and report a partial sum as exact. Load shedding must not violate completeness silently.

---

## 18. Hedged requests: lower tail latency at the risk of multiplying load

**Hedging** sends a second request to another replica/path when the first request is unusually slow. Carefully constrained, it can trim tail latency for idempotent reads.

Example:

~~~text
t=0ms: read -> Replica A
t=80ms: A has not responded
        hedge read -> Replica B
t=100ms: B returns result
         cancel A if supported
~~~

### 18.1. Hedging is not free

Every hedge adds another request. If the whole cluster is slow due to saturation, hedging injects extra load at the worst moment.

### 18.2. Hedge only within a strict budget

Policies often require:

- Only idempotent reads.
- Only trigger after latency exceeds an observed threshold.
- Only when an alternative replica with capacity exists.
- A cluster-wide cap on hedge percentage.
- At most one hedge per request.
- Canceling redundant in-flight requests if supported.
- Respecting total deadlines and consistency requirements.

### 18.3. Hedging writes is dangerous without special semantics

Two writes for one intent produce duplicate side effects if the backend lacks deduplication. Never “hedge a payment” or “hedge a decrement” with a new ID.

### 18.4. Driver speculative execution

Some database drivers support speculative execution under documented conditions. Inspect idempotency and consistency settings carefully; never enable it indiscriminately for non-idempotent operations.

---

## 19. Retrying NoSQL writes: outcomes can be unknown

The hard part is that **a write timeout does not prove the write rolled back**.

~~~text
Client -> DB write K
DB commits K
DB response lost
Client timeout
~~~

Retrying with a fresh key or request ID can cause:

- Double inventory deduction.
- Two orders created.
- Duplicate notifications sent.
- Double billing.
- Double counter increments.

### 19.1. Outcome classification

| Outcome | Meaning | Handling |
|---|---|---|
| `COMMITTED` | Valid proof of write under commit contract | Return result |
| `REJECTED` | Business condition failed or terminal error | Do not retry as transient |
| `UNKNOWN` | May have committed, client cannot tell | Verify via authoritative read/ledger |
| `OVERLOADED_BEFORE_ADMISSION` | Guaranteed DB call never started at rejection point | Client may retry per policy |
| `PENDING` | Intent persisted, business action still in progress | Status API + async processing |

Never conflate `UNKNOWN` with `OVERLOADED_BEFORE_ADMISSION`: their safety implications are fundamentally different.

### 19.2. Idempotency keys

A business request carries a stable ID:

~~~text
POST /reservations
Idempotency-Key: reserve-cart-9001
~~~

The DB operation or transaction must record that same ID so retries detect an existing outcome. If the first attempt committed, return the stored result; if the same ID arrives with a different payload, return a conflict.

### 19.3. CAS / conditional updates

An atomic conditional update protects invariants like `available >= quantity`. Doing separate `read available` then `write` steps leaves races that no retry or backoff can fix.

### 19.4. Outbox for side effects

When committing an Order requires publishing an event, persist the outbox event in the same transaction where supported; workers publish idempotently. If publishing times out and retries, consumers must deduplicate by event ID.

### 19.5. Deadlines cannot abort an already-committed transaction

An application may stop waiting after 500 ms, yet the DB commit can still succeed. Thus an HTTP handler `timeout` **is not a guaranteed rollback command**.

---

## 20. Java: bounded ThreadPoolExecutor for NoSQL calls

A Java example showing **fixed workers and a bounded queue**:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedDbExecutor implements AutoCloseable {

    private final ThreadPoolExecutor executor =
        new ThreadPoolExecutor(
            8,                         // core threads
            8,                         // max threads
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy()
        );

    public static final class OverloadedException
            extends RuntimeException {
        public OverloadedException(String message) {
            super(message);
        }
    }

    public <T> CompletableFuture<T> submit(
            Callable<T> operation) {

        CompletableFuture<T> result =
            new CompletableFuture<>();

        try {
            executor.execute(() -> {
                if (result.isCancelled()) {
                    return;
                }
                try {
                    result.complete(operation.call());
                } catch (Throwable failure) {
                    result.completeExceptionally(failure);
                }
            });
        } catch (RejectedExecutionException rejected) {
            result.completeExceptionally(
                new OverloadedException(
                    "DB executor at capacity"
                )
            );
        }

        return result;
    }

    public int queuedJobs() {
        return executor.getQueue().size();
    }

    public int activeJobs() {
        return executor.getActiveCount();
    }

    @Override
    public void close() {
        executor.shutdown();
    }
}
~~~

### 20.1. Scope of guarantees

- At most **8 running tasks** in this executor.
- At most **32 waiting tasks** in `ArrayBlockingQueue`.
- When full, `AbortPolicy` rejects new tasks, which the wrapper surfaces as `OverloadedException`.
- `CompletableFuture.cancel()` does not guarantee canceling or rolling back an in-flight network DB operation.
- `close()` only initiates shutdown; production code typically needs `awaitTermination` / forced shutdown tied to service lifecycle.

### 20.2. Why not use `Executors.newFixedThreadPool(8)` out of the box?

`newFixedThreadPool` uses a queue without a user-specified bound by default, letting backlogs grow enormously when arrival rates exceed service rates. `ThreadPoolExecutor` with `ArrayBlockingQueue` enforces an explicit rejection policy.

### 20.3. What production code still needs

This snippet omits:

- Deadlines and queue age checks.
- Driver operation timeouts.
- Cancellation/interrupt propagation.
- Per-tenant/per-shard fairness.
- Authentication, tracing, and metrics.
- Mapping rejections to HTTP overload responses.
- Thread naming and graceful shutdown.
- Retries and idempotency.
- DB connection pool sizing.
- Fleet-wide admission limits.

This is **one load-control building block**, not a complete production HTTP service.

### 20.4. Never create a new executor per HTTP request

If each request creates an 8-thread pool and 32-slot queue, the limit becomes meaningless and resources explode with request rate. Executors and bulkheads must share the **service, tenant, or dependency lifecycle**.

---

## 21. Java: Semaphore to limit in-flight DB operations

Not every path needs queuing. A semaphore using `tryAcquire()` fails fast when permits run out:

~~~java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

public final class DbConcurrencyGate {

    private final Semaphore permits;

    public DbConcurrencyGate(int maxConcurrent) {
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException(
                "maxConcurrent must be positive"
            );
        }
        this.permits = new Semaphore(
            maxConcurrent, true
        );
    }

    public <T> T execute(Callable<T> dbCall)
            throws Exception {

        Objects.requireNonNull(dbCall);

        if (!permits.tryAcquire()) {
            throw new OverloadedException(
                "No DB concurrency permit"
            );
        }

        try {
            return dbCall.call();
        } finally {
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }

    public static final class OverloadedException
            extends RuntimeException {
        public OverloadedException(String message) {
            super(message);
        }
    }
}
~~~

### 21.1. `finally` is critical

If a query throws an exception without releasing its permit, capacity leaks until every subsequent request is rejected.

### 21.2. Fair semaphore

`new Semaphore(maxConcurrent, true)` applies fairness on blocking acquire paths. However, zero-argument `tryAcquire()` does not honor fairness ordering and can barge; do not assume this example guarantees per-tenant or FIFO arrival fairness.

Cross-tenant fairness still requires dedicated admission and scheduling logic.

### 21.3. Failing fast is not queuing

`tryAcquire()` never makes a request wait—often ideal for latency-sensitive paths. If short waiting is desired, use `tryAcquire(timeout, unit)` and subtract wait time from the total deadline.

### 21.4. One local semaphore is not a global cap

Across 20 instances each with `maxConcurrent=40`, theoretical total concurrency is 800 in-flight calls at this layer. Partition budgets for scale, monitor fleet totals, and add cluster-wide limiting when needed.

---

## 22. Java: deadline tracking with a monotonic clock

A helper to prevent starting work that has already expired:

~~~java
import java.time.Duration;

public final class Deadline {

    private final long deadlineNanos;

    public Deadline(Duration budget) {
        if (budget == null || budget.isNegative()
                || budget.isZero()) {
            throw new IllegalArgumentException(
                "budget must be positive"
            );
        }
        this.deadlineNanos =
            System.nanoTime() + budget.toNanos();
    }

    public long remainingNanos() {
        return Math.max(
            0L, deadlineNanos - System.nanoTime()
        );
    }

    public boolean expired() {
        return remainingNanos() == 0L;
    }
}
~~~

### 22.1. Example limitations

This assumes a reasonable finite budget so `nanoTime + duration` stays safe from wraparound concerns. It is a local elapsed-time helper, **not a cluster-synchronized absolute deadline**.

Propagating deadlines over the network requires an explicit protocol for remaining budgets/timestamps, clock skew, and network transit reserve. Never send `System.nanoTime()` from one host and compare it on another.

### 22.2. Check before acquiring permits

~~~text
if deadline expired:
    reject without starting DB operation

else:
    attempt bounded permit acquisition

if insufficient time for useful work:
    do not start a retry
~~~

### 22.3. Never sum independent timeouts blindly

If 100 ms remain in the end-to-end deadline, do not grant 300 ms for connection acquisition and 500 ms for a DB read. Pass a bounded share of the **remaining budget** to each layer.

---

## 23. Rate limit + semaphore + queue: ordering the pipeline

A straightforward pipeline:

~~~mermaid
flowchart TD
    R["Incoming logical request"] --> A["Auth + validate"]
    A --> RL{"Rate/quota allowed?"}
    RL -- "No" --> X["429"]
    RL -- "Yes" --> D{"Deadline valid?"}
    D -- "No" --> Y["Deadline failure"]
    D -- "Yes" --> S{"Concurrency permit?"}
    S -- "Yes" --> DB["DB operation with timeout"]
    S -- "No" --> Q{"Bounded queue has slot and wait budget?"}
    Q -- "No" --> Z["503/429 overload"]
    Q -- "Yes" --> W["Wait bounded time"]
    W --> D
    DB --> F["Release permit"]
~~~

With queuing, be careful not to re-enqueue jobs repeatedly in a spin loop when permits are unavailable. This diagram depicts **decision flow**; real implementations use schedulers or condition variables.

### 23.1. Why rate-limit before hitting the DB?

Requests rejected for quota should not tie up DB connections or heavy payload parsing. Still, perform lightweight authentication first so quotas attach to the right tenant or user.

### 23.2. Why enforce concurrency close to the DB?

So in-flight DB operations never exceed cluster or partition capacity, especially when gateway queues cannot observe shard-level latency.

### 23.3. A very small bounded queue can suffice

If the DB sustains 100 requests/s and bursts arrive within 50 ms, a queue of 10–20 can smooth small spikes. A 10,000-slot queue adds zero throughput—only stale wait time.

### 23.4. Clean up queues when clients cancel

If a client disconnects, pending tasks that have not started should be removed from the queue when possible. For writes already in progress, cancellation does not prove rollback; distinguish **not started** from **in-flight unknown**.

---

## 24. NoSQL-specific: a single hot partition causes localized overload

Suppose a DynamoDB table has many partition keys, yet 40% of read/write traffic hits one key:

~~~text
tenant#VIP
~~~

The cluster overall may have plenty of spare capacity while the physical partition or access path holding that hot key saturates.

### 24.1. Global limiters can be too coarse

Slowing down all requests because of one hot partition unfairly penalizes tenants on healthy shards.

### 24.2. Key-aware concurrency

One way to layer limits:

~~~text
Global DB permits: 300
Per-tenant permits: 20
Per-hot-resource permits: 5
Background analytics permits: 10
~~~

These thresholds are illustrative. Practical tuning requires knowing partitioning, key colocation, and multi-key request behavior.

### 24.3. Retries cannot fix a hot key

If one key already receives 10,000 conditional writes/s, immediately retrying conditional failures multiplies load without increasing commit throughput.

Consider:

- Data model changes: bucketing/salting, coalescing.
- Per-key serialization or queuing where appropriate.
- Batching or pre-aggregation.
- Caching reads when freshness permits.
- Escrow/quota splitting when invariants allow.
- Throttling the hotspot tenant.

### 24.4. Conditional failures are business outcomes

When `available=0`, an atomic conditional update rejects the reservation. Do not retry with exponential backoff as if it were an infrastructure glitch when business state cannot change immediately.

### 24.5. Quorums multiply the cost of one logical operation

A `QUORUM` read at `RF=3` contacts multiple replicas. Thus `50 concurrent CQL requests` does not mean only 50 network RPCs. Monitor coordinator load, replica-side requests, read repair, and speculative execution.

---

## 25. Cassandra: consistency levels, timeouts, idempotence, and speculative execution

Standard Cassandra writes use a coordinator forwarding mutations to replicas according to replication strategy and consistency level.

### 25.1. A timeout does not guarantee the write never applied

A `QUORUM` write timeout can occur because only one replica answered before the deadline while others still applied the mutation. Retrying a non-idempotent statement can cause unintended business side effects.

### 25.2. Never mark all queries as idempotent

Setting a fixed column value is generally safer to retry than a counter update or an external-side-effect flow. Even setting identical payloads requires attention to timestamps and conflict resolution semantics.

Drivers rely on idempotence flags for retries and speculative execution. Mark a statement idempotent only when its true semantics allow it.

### 25.3. `LOCAL_QUORUM` and partitions

A single logical query on an `RF=3` partition hits multiple replicas. If one DC degrades, requests touching partitions hosted there see surging latency and retries.

Concurrency limits should consider **DC, token range, endpoint, and query class**, not merely application-wide QPS.

### 25.4. Speculative execution is not free or inherently safe

A driver may fire a backup read when the primary attempt stalls. That improves tail latency but increases replica load. Bound policies, idempotence, and budgets—never leave it unrestricted during cluster saturation.

### 25.5. Repair and compaction compete for resources

During repair or compaction, effective cluster throughput shrinks. If an adaptive controller keeps raising permits with demand, it worsens congestion. Track p99, pending compactions, coordinator errors, and replica timeouts.

### 25.6. LWT and contention

Lightweight Transactions (CAS) carry multi-phase overhead and different contention behavior than normal writes. Dedicated concurrency caps for hot LWT paths often protect fairness and tail latency.

---

## 26. MongoDB: pool wait queues, retryable writes, and transactions

The MongoDB Java driver exposes connection pooling and timeouts; exact option names must match your driver and server version.

### 26.1. Connection pool wait queues are still queues

If an API runs 500 concurrent handlers against a 50-connection pool, operations queue waiting for connections. If the service also has a large executor queue, you create **two queues in series**:

~~~text
HTTP queue -> executor queue -> connection-pool wait
  -> database execution -> response
~~~

Every layer adds latency; without an end-to-end deadline, timeouts trigger inconsistently across layers.

### 26.2. Retryable writes under the driver contract

MongoDB supports retryable writes under documented conditions. Still, never assume **every transaction body and side effect** is safe when re-executed by the driver or application.

A transaction callback may run multiple times during retries; never send emails or charge cards directly inside the callback without an idempotent protocol.

### 26.3. Majority writes and write-concern timeouts

A write applied on the primary that times out waiting for `majority` write concern leaves the client with an ambiguous outcome. Retry with a stable ID using driver semantics and a transaction ledger—never generate a new Order ID.

### 26.4. Query-class bulkheads

A multi-shard aggregation can run long and consume substantial memory; prevent it from starving point lookups or transactional writes.

### 26.5. Failover retry herds

During a primary election, thousands of clients see errors simultaneously and retry. Backoff with jitter, retry budgets, bounded queues, and topology refreshes keep the new leader from getting swamped.

### 26.6. Bounded executors cannot fix server-side lock contention

If a long transaction holds locks or a hot document sees heavy concurrent writes, adding workers usually increases lock contention. Fix transaction scope, indexes, data model, and concurrency caps.

---

## 27. DynamoDB: throttling, capacity, and `BatchWrite` retries

DynamoDB enforces provisioned/on-demand capacity alongside per-partition, index, and service limits. Exceeding capacity yields throttling exceptions or `UnprocessedItems` in batch APIs.

### 27.1. Throttling is a backend admission signal

Never treat throttling as “a random network blip—retry immediately as fast as possible.” It indicates that a partition or capacity bucket hit its limit.

### 27.2. Account for SDK retries inside the total budget

AWS SDKs implement configurable retry strategies depending on version; applications must account for SDK retries before layering application-level retries to prevent multiplicative retries.

### 27.3. `BatchWrite` and `UnprocessedItems`

In batch APIs, some items may succeed while others remain unprocessed. Retrying the entire batch indiscriminately wastes capacity and breaks assumptions.

Retry only **`UnprocessedItems` per the contract** with backoff and jitter, while respecting operation idempotency. `BatchWrite` is not an atomic cross-item transaction.

### 27.4. Hot partitions

A table with high aggregate capacity can still throttle on a single hot partition key. GSI queries and writes can also backpressure base-table operations.

### 27.5. API-level 429/503 protects DynamoDB

If the API knows a tenant exceeded its quota or the table is throttling, shedding excess load early cuts secondary retries. Never let each client retry 10 times against the same hot partition.

### 27.6. Strong reads and transactions cost different budgets

Strongly consistent reads, eventually consistent reads, transactions, and GSI queries have distinct capacity costs and semantics. A single flat “requests/s” limiter lets heavy workloads monopolize capacity.

---

## 28. Redis: single-threaded command execution does not mean unbounded queuing

Redis generally processes commands on a single event-driven execution thread per shard/instance; slow commands or heavy Lua scripts block all other commands.

### 28.1. An expensive Lua script is a bottleneck

If a script scans many keys or runs heavy logic, subsequent client calls queue up, time out, and retry. Adding API concurrency cannot make one Redis instance run a blocking script any faster.

### 28.2. Bound clients, buffers, and timeouts

Connections and output buffers consume memory. Client libraries often buffer queued commands internally; inspect both driver and Redis server configs instead of assuming safe defaults.

### 28.3. Redis Cluster hot slots

A single scorching key or hash slot still saturates its shard even in a large cluster. Key hashing spreads distinct keys—it does not split one hot key across multiple CPUs.

### 28.4. Retries across failovers

A write timing out near a failover may have applied on the old primary without reaching the promoted replica. Retrying non-idempotent increments can double-count, while durability depends on replication/persistence settings. Use request IDs, transaction semantics, or explicit loss/duplication tolerances per business contract.

### 28.5. Pub/Sub is not a durable work queue

If async jobs must survive crashes, never rely on ad-hoc in-memory queues or plain Pub/Sub and report “processed.” Redis Streams or a durable message broker fits better when acknowledgments, retries, and deduplication are needed.

---

## 29. Backpressure in message queues: Kafka/RabbitMQ and ingestion pipelines

NoSQL stores are often updated asynchronously:

~~~text
Producer -> Broker -> Consumer -> NoSQL
~~~

If NoSQL slows down, the consumer must regulate **in-flight messages** and **in-flight writes** rather than pulling endlessly from the broker.

### 29.1. Kafka consumers

A consumer can control:

- Records fetched per poll.
- Records processed concurrently.
- Pausing/resuming partitions when downstream saturates.
- Committing offsets only after required effects persist or reconcile per semantics.
- Deadlines, retry topics, or dead-letter policies.

Do not confuse `pause()` with durable completion guarantees: messages remain on the broker governed by retention, offset commits, and consumer group protocols.

### 29.2. RabbitMQ prefetch

Consumer prefetch bounds how many unacknowledged messages are delivered to a consumer/channel at once, providing essential backpressure.

However, `prefetch=50` does not cap DB calls at 50 if each message fans out into multiple DB writes.

### 29.3. ACKing before DB commit is dangerous

~~~text
Consumer receives message M
Consumer ACKs broker
DB write fails
~~~

Once the broker drops redelivery responsibility, the message can be lost from a business standpoint.

Conversely, committing to the DB and crashing before broker ACK causes M to be redelivered. Consumers therefore need **idempotent application logic** and aligned ack/transaction strategies.

### 29.4. Retrying poison messages

An invalid message retried endlessly stalls partitions and starves workers. Separate permanent errors from transient ones, route poison payloads to an audited dead-letter queue, and prevent indefinite head-of-line blocking.

### 29.5. Bounded buffers between broker and DB

~~~text
Broker backlog: durable, measured
Consumer in-flight: bounded
Local retry queue: bounded
DB in-flight: bounded
~~~

Long-term backlog belongs in durable storage designed for retention—**never on the API worker heap**.

---

## 30. Reactive Streams and virtual threads do not eliminate the need for limits

### 30.1. Demand-driven backpressure

In reactive systems, a consumer requests \(N\) items only when it has capacity to process them, keeping producers from flooding buffers.

Even so, backpressure only works when **every participating stage honors demand**, and unstoppable push sources still require bounded buffers or drop/error policies.

### 30.2. Concurrency is still a budget

A high-concurrency `flatMap` can ingest 10,000 events and fire 10,000 simultaneous DB calls. Non-blocking reactive code does not automatically enforce safe concurrency limits.

### 30.3. Virtual threads

Java virtual threads make blocking tasks much cheaper in thread overhead. They **do not give the database extra capacity**:

~~~text
100,000 virtual threads
  -> 100,000 in-flight DB calls?
~~~

Without bounds, connection pools, memory, remote shards, and networks still saturate. Keep semaphores, bulkheads, and driver limits in place even with virtual threads.

### 30.4. Bounded operator queues

Reactive operators often carry default buffer/prefetch sizes; verify them, as per-subscription or per-partition prefetch multiplies during fan-out.

---

## 31. Designing capacity by request class

An application serves varied workloads:

| Workload | Criticality | Relative cost | Policy |
|---|---|---|---|
| Profile point read | High | Small | Concurrency cap, valid caching |
| Inventory conditional update | Very high | Medium, contended | Strict admission, idempotency, priority |
| Multi-shard search | Medium | Large | Fan-out budget, separate bulkhead |
| Analytics aggregation | Low/async | Very large | Durable queue, off-peak scheduling |
| CDC event apply | Background critical | Batched | Bounded consumer in-flight |
| Repair/backfill | Operational | I/O heavy | Throttle by SLO/compaction state |
| Admin export | Low, long | Very large | Async job, paging, capacity budget |

### 31.1. Never let batch jobs starve interactive capacity

If a nightly job fires 5,000 concurrent writes, interactive checkouts can time out even when average cluster throughput looks fine. Enforce bulkheads and throttling on background writes.

### 31.2. Priority must not mean complete starvation

Serving only high-priority traffic indefinitely can stall reconciliation or outbox queues until business state drifts. Reserve a **minimum baseline or scheduled slice** for essential background tasks.

### 31.3. Failure domains and capacity

When one AZ fails, traffic shifts to surviving AZs. If limits are tuned assuming all AZs are healthy, remaining nodes will overload.

Plan capacity for major failure modes and shed non-essential features gracefully.

---

## 32. End-to-end capacity calculation example

Suppose:

~~~text
Logical checkout demand:      800 req/s
Each checkout runs 1 DB transaction
Mean DB service time:          30 ms
Sustainable DB throughput:  1,000 tx/s
API total deadline:           300 ms
~~~

### 32.1. Baseline average concurrency

By Little's Law, when steady without queuing:

\[
L=800\times0.03=24.
\]

Roughly 24 DB transactions are in flight on average.

### 32.2. When service time rises 5x

Due to failover or compaction, DB service time increases to 150 ms:

\[
L=800\times0.15=120.
\]

If the degraded DB only sustains 500 tx/s, then \(\lambda=800>\mu=500\). Queues will grow without bound even though naive arrival math suggests 120 in-flight. Little's Law's **steady-state equation cannot justify an unstable growing backlog**.

### 32.3. Retries double the load

If each checkout averages two transaction attempts:

\[
\lambda_{\text{physical}}=800\times2=1600\text{ attempts/s}.
\]

Against 500/s capacity, retries dramatically deepen the overload.

### 32.4. Bounded admission

During degradation, suppose the API permits at most 40 active DB attempts and waits up to 20 requests for 50 ms. Once exhausted, excess requests are rejected early or moved to an appropriate state.

This will not magically raise DB throughput from 500 to 800, yet it preserves latency for admitted requests and breaks futile retry loops.

### 32.5. Distinguish throughput from concurrency

Granting 40 permits does not fix exact throughput because of latency variance, transaction cost, and network behavior. Benchmarks must track p99, error rates, throughput, and queue occupancy together.

### 32.6. Never size the queue for “everything arriving within 300 ms”

A 300 ms end-to-end budget does not mean requests may sit 300 ms in the queue. Reserve budget for DB execution and response delivery; queue budgets might only be 20–50 ms depending on the workload.

---

## 33. Java: retries with budget, jitter, and deadline

Java pseudocode for an **idempotent read**:

~~~java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;

public final class BoundedRetry {

    public static <T> T callRead(
            Callable<T> operation,
            Duration budget,
            int maxAttempts) throws Exception {

        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                "maxAttempts must be positive"
            );
        }

        long deadline =
            System.nanoTime() + budget.toNanos();

        Exception last = null;

        for (int attempt = 1;
                attempt <= maxAttempts;
                attempt++) {

            if (deadline - System.nanoTime() <= 0L) {
                break;
            }

            try {
                // Driver call itself must have a timeout
                // bounded by remaining deadline.
                return operation.call();
            } catch (Exception failure) {
                last = failure;

                if (!isRetryableTransient(failure)
                        || attempt == maxAttempts) {
                    throw failure;
                }
            }

            long capMillis = Math.min(
                500L, 50L << Math.min(attempt - 1, 3)
            );

            long remainingMs = Math.max(
                0L,
                (deadline - System.nanoTime()) / 1_000_000L
            );

            long waitMs = ThreadLocalRandom.current()
                .nextLong(capMillis + 1L);

            waitMs = Math.min(waitMs, remainingMs);

            if (waitMs > 0L) {
                Thread.sleep(waitMs);
            }
        }

        throw new IllegalStateException(
            "Request deadline exceeded", last
        );
    }

    private static boolean isRetryableTransient(
            Exception failure) {
        // Placeholder: classify actual driver exception
        // types, server hints and operation semantics.
        return false;
    }
}
~~~

### 33.1. This is a conceptual example, not a production retry library

- `isRetryableTransient` intentionally returns `false`: implement exact driver error classification.
- Missing a service-wide retry budget.
- Does not propagate the deadline into connection pool or DB command timeouts.
- Omits tracing, metrics, and circuit breaking.
- Does not distinguish cancellation/interruption exceptions.
- Must not be used as-is for non-idempotent writes or payments.
- Never `Thread.sleep` on an event loop; use non-blocking schedulers in reactive/async code.

### 33.2. Starting work with insufficient time remains risky

If 5 ms remain and a DB call can block for 2 seconds, the helper cannot guarantee stopping on time. Deadlines must be enforced at the **actual I/O layer** or thread/cancellation boundary, and unknown write outcomes still require resolution.

### 33.3. Global retry budgets

Each instance can maintain a token pool for retries. When the budget empties, skip retries even if the request still has `maxAttempts` left—stopping system-wide self-amplification during broad outages.

---

## 34. Criteria for choosing queue capacity

No single default queue size fits every service. Base sizing on:

- Actual sustainable throughput at the boundary.
- Maximum acceptable queue wait for the workload.
- Service-time variance.
- Burst distribution.
- Memory footprint per queued job.
- p99 SLO and request deadline.
- Acceptable drop/rejection rate.
- Client retry behavior.

### 34.1. Rule-of-thumb formula

If a service sustains \(\mu\) jobs/s and allows at most \(T_q\) seconds of queue wait, a rough guideline is:

\[
Q_{\text{budget}}\lesssim \mu T_q.
\]

For example, with \(\mu=400/s,T_q=0.05s\):

\[
Q\lesssim20.
\]

This is a **heuristic**, not a worst-case guarantee. With heterogeneous job sizes, priority/fairness, and tail latency, empirical measurement matters more.

### 34.2. Queue length counts jobs, yet costs vary

A queue holding 10 point lookups vs. 10 global scans differs vastly in memory, CPU, and I/O. Use **weighted admission** by estimated cost or separate queue classes.

### 34.3. Never autoscale threads indefinitely when queues fill

Spawning 500 extra threads while the DB is already saturated increases context switching, connection-pool contention, and remote overload. Worker scaling must align with downstream capacity or stricter limits.

### 34.4. Measure queue-wait histograms

Low queue depth does not rule out tail latency: requests may be stuck behind the connection pool or router. Measure **wait time at every layer**.

### 34.5. Queued work loses value once the caller gives up

If 30% of queued jobs have already missed their deadlines, executing them inflates “work done” while delivering zero user value. Drop expired jobs before execution and track wasted work.

---

## 35. Testing overload, retries, and backpressure

Never test only the happy path. Test partial failures explicitly.

### 35.1. Baseline

Measure under healthy DB conditions:

- Offered load and success throughput.
- Mean/p95/p99 service times.
- Queue wait and active permits.
- Errors, timeouts, and retries.
- DB CPU, disk, network, and partition hotspots.
- Memory/GC and connection pool wait.

### 35.2. Step load

Ramp offered traffic in steps:

~~~text
100/s -> 200/s -> 400/s -> 600/s -> 800/s
~~~

Observe where queues grow and p99 inflects. Aim to find the **knee of the curve**, not just peak pre-crash throughput.

### 35.3. Slow dependency

In staging, inject controlled latency into one replica or shard. Verify limiters keep in-flight counts, queue wait, and deadlines within budget.

### 35.4. Failover

Simulate primary failover or node unavailability in an authorized environment; measure synchronized retries, driver topology refresh speed, overload rejections, and recovery.

### 35.5. Hot partition

Send most traffic to a single tenant or key, and verify per-shard limiters, fairness, and responsiveness for healthy tenants.

### 35.6. Retry amplification

Log logical request IDs alongside attempt IDs across gateway, service, and driver. Measure total attempts per request across `timeout`, `429`, `503`, conflicts, and validation errors.

### 35.7. Cancellation and deadlines

Have clients cancel immediately after requests enter the queue. Verify unstarted tasks are evicted, while in-flight writes are marked with unknown outcomes when appropriate.

### 35.8. Durable queue recovery

Crash a consumer right after DB commit and before broker ACK. Confirm the message redelivers and the idempotent handler avoids duplicating side effects.

### 35.9. Safety

Perform fault injection, network partitions, or destructive load tests only in approved environments. Never induce production cluster overload without runbooks and guardrails.

---

## 36. Multi-dimensional dashboards and alerts

| Category | Metric | Question answered |
|---|---|---|
| Admission | Offered vs. accepted vs. rejected | What is the true incoming load? |
| Concurrency | Active in-flight / permits | Are we hitting limits? |
| Queue | Depth, age, wait p95/p99 | How long are requests waiting? |
| Retry | Attempts/logical request | Is amplification happening? |
| Deadline | Expired before execution | Are we doing wasted work? |
| DB | Per-shard p99, throttling, failover | Which path is congested? |
| Pool | Active/idle connections, acquire wait | Has the pool become a queue? |
| Fairness | Rejections by tenant/endpoint | Is one tenant starving others? |
| Fan-out | Shards per query, RPCs/request | How many branches per request? |
| Hedging | Hedged reads, hedge win rate | Is the extra load worth it? |
| Memory | Heap, GC pauses, queued bytes | Are queues pressuring memory? |
| Errors | 429/503/timeout/conflict | Are failures classified accurately? |
| Success | Goodput, SLO-compliant responses | Are users receiving real value? |
| Side effects | Duplicate writes, unknown outcomes | Are write retries safe? |
| Background | Repair/compaction/index backlog | Is background I/O taking DB capacity? |

### 36.1. Goodput vs. throughput

**Throughput** may count every attempt or operation executed. **Goodput** measures useful work delivering valid outcomes to users and the business.

A service running 5,000 DB ops/s to complete only 1,000 checkouts/s because 4,000 ops are wasted retries is worse than completing 1,000 checkouts/s with 1,200 DB ops.

### 36.2. Classify 429/503 properly

Overload rejections often mean limiters are protecting the system—not automatically a bug. Still, persistently high rejection rates signal a need to adjust capacity plans or limits.

### 36.3. Alert on queue age, not depth alone

A queue depth of 20 is harmless at 1,000/s throughput, yet severe at 5/s. Queue wait/age reflects user experience far more directly.

### 36.4. Guard against retry herds after recovery

When a dependency recovers, many clients may have scheduled retries around the same time. Keep jitter, gradual ramp-up, and half-open caps active so recovery isn't knocked right back down.

---

## 37. Runbook when a database begins overloading

### Step 1 — Pinpoint the real bottleneck

Inspect:

- DB CPU, disk, IOPS, network, compaction.
- Hot shards/keys, leader elections, replica lag.
- Connection pool wait.
- Executor queues.
- Gateway offered load.
- Background jobs.
- Retry amplification.

Never raise thread counts before identifying where the bottleneck sits.

### Step 2 — Protect critical endpoints

Temporarily throttle or pause analytics, exports, backfills, and heavy search. Preserve permits for checkout, inventory, and status paths per business priority.

### Step 3 — Cut secondary traffic

- Constrain retries to the designated layer.
- Enable backoff + jitter.
- Disable unnecessary hedging.
- Narrow wide fan-out queries.
- Deduplicate identical concurrent key requests where safe.

### Step 4 — Enforce clear admission limits

Set global, per-tenant, and per-shard limits aligned with current capacity. Reject unservable traffic early instead of growing queues indefinitely.

### Step 5 — Shed stale queued work

Drop unstarted tasks whose deadlines have expired where safe. Never cancel an in-flight write with an unknown commit outcome and tell the user it definitely failed.

### Step 6 — Preserve correctness during failures

If the primary is failing over:

- Let drivers refresh topology.
- Stop routing writes to stale leaders.
- Retry idempotently per contract.
- Never equate timeouts with uncommitted writes.
- Track pending/reconciliation requests.

### Step 7 — Consider capacity upgrades or splitting hot keys

Scale nodes or partitions when justified, keeping bootstrap, rebalancing, and cold-cache overhead in mind. Do not expect autoscaling to relieve pressure instantly.

### Step 8 — Recover gradually

Raise concurrency slowly while tracking p99, queue age, DB errors, and retry attempts. Do not close the incident solely because errors dipped after offered traffic subsided.

### Step 9 — Write the postmortem

Document offered load, effective capacity, active retry layers, peak amplification, queue sizes, rejection counts, lost/duplicate side effects, recovery timeline, and preventive actions.

---

## 38. Common misconceptions

| Misconception | Consequence | Correct understanding |
|---|---|---|
| “More threads boosts throughput.” | Higher contention | Only helps if downstream has spare capacity |
| “Longer queues mean fewer errors.” | Timeouts, OOM | Bounded queues + fast rejection |
| “Rate limiting alone is enough.” | Slow ops monopolize concurrency | Concurrency caps are also needed |
| “Concurrency caps replace rate limits.” | Bursts cause excessive rejections | Combine based on workload |
| “100-connection pool caps whole app at 100 ops.” | Per-instance pools; multiplexing | Measure true in-flight operations |
| “Little's Law guarantees p99.” | Misusing averages | Steady-state average relation only |
| “Retries speed up recovery.” | Retry storms | Require budgets, backoff, jitter |
| “3 retries at every layer is fine.” | Up to 27x amplification across 3 layers | Coordinate retries end-to-end |
| “Timeout proves the write failed.” | Duplicate orders/payments | UNKNOWN outcome + idempotency |
| “Canceling a future rolls back DB writes.” | Corrupted business state | Cancellation is not rollback |
| “429 is always a server bug.” | Misreading admission control | Often proper overload protection |
| “On 503, clients should retry immediately.” | Adds more load | Retry with deadlines, jitter, budget |
| “CallerRunsPolicy is always better.” | Blocks HTTP/event loops | Match to execution model |
| “Virtual threads give DB infinite capacity.” | In-flight explosion | Still enforce bulkheads/semaphores |
| “Circuit breakers replace semaphores.” | Too much load on slow deps | Distinct complementary tools |
| “Raising timeouts fixes a slow DB.” | Request pileups | Fix bottleneck, bound load |
| “One shared FIFO queue is fair to all tenants.” | Noisy neighbor | Per-tenant fairness |
| “20-shard fan-out is just one request.” | 20+ branch operations | Budget by actual cost |
| “Hedging trims tail latency for free.” | Amplifies load | Hedge only conditionally within budget |
| “Background jobs don't impact OLTP.” | Compaction/I/O contention | Separate bulkheads and throttling |
| “Missing from GSI/search means uncommitted.” | Retries create duplicates | Verify at authoritative source |
| “Per-instance quota is cluster quota.” | Scaling out multiplies limits | Sum across all instances |
| “Kafka pause ACKs transactions.” | Confusing broker state | Offset/ACK and DB commit are separate |
| “In-memory queues are durable.” | Jobs lost on crash | Use durable queues for workflows |
| “Scaling out fixes every hot key.” | Hot partition doesn't split automatically | Fix data model or per-key limits |
| “Low p99 means no overload.” | Measures only admitted requests | Track offered load, rejections, goodput |
| “Early rejection during overload is bad.” | Wasted resources admitting all | Load shedding protects SLOs |

---

## 39. Exercise 1: calculating Little's Law and concurrency limits

A service observes:

~~~text
Accepted throughput: 600 requests/s
DB operation mean: 50 ms
Queue wait mean:   20 ms
~~~

Answer:

1. What is the average number of in-flight DB operations?
2. What is the average number of requests in queue + DB?
3. If mean DB time rises to 250 ms while 600/s accepted throughput holds, what is the average DB concurrency?
4. If sustainable DB throughput drops to 300/s while offered load remains 600/s, can the system stay stable?
5. Which problems do concurrency limits and queue capacities solve, and which do they not?
6. Why can't averages be used to promise p99 latency?

### Hints

\[
L_{\text{DB}}=600\times0.05=30.
\]

\[
L_{\text{total}}=600\times(0.05+0.02)=42.
\]

When mean DB = 250 ms:

\[
L_{\text{DB}}=600\times0.25=150.
\]

Holding 600 successful ops/s must be verified against actual capacity; if sustainable capacity is 300/s, backlogs cannot stabilize at 600/s offered load.

---

## 40. Exercise 2: multi-layer retry amplification

Suppose Gateway, Service A, and Service B each allow up to 3 attempts before failing. One logical request hits Gateway, and the deepest layer is one DB call.

1. What is the maximum DB attempts under nested retries?
2. If 1,000 logical requests/s hit prolonged errors and exhaust retries, how many deepest attempts/s can occur in the simple model?
3. If only one layer retries with max 2 attempts, what is the upper bound?
4. With \(p=0.3,m=3\), compute \(E[A]\) assuming independence.
5. Why do correlated overload failures invalidate the independence assumption?
6. How can aggregate retry budgets bound retries?

### Hints

Upper bound:

\[
3^3=27.
\]

If all logical requests complete full retries within the measurement window, peak load in the simple model reaches 27x; **do not use raw multiplication as an exact throughput forecast when backoff, deadlines, and queuing exist**.

For \(p=0.3\):

\[
E[A]=1+0.3+0.09=1.39.
\]

---

## 41. Exercise 3: designing a bounded executor

An API has 8 worker threads and a 300 ms end-to-end SLO. DB mean = 40 ms, p99 = 120 ms.

Requirements:

- Do not use an unbounded queue.
- Justify queue capacity using the latency budget.
- Reject with typed exceptions on overload.
- Measure p95/p99 queue wait.
- Cancel unstarted jobs when the client deadline expires.
- Never equate canceling an in-flight write with rollback.
- Configure graceful shutdown.
- Separate bulkheads for point reads vs. analytics.

Write a Java `ThreadPoolExecutor` skeleton and explain why `CallerRunsPolicy` can be unsuitable for HTTP event loops.

---

## 42. Exercise 4: rate limits and concurrency

Two endpoints:

~~~text
GET /profile:
  1,000 req/s
  10 ms mean DB time

POST /reserve:
  200 req/s
  500 ms mean DB transaction time during contention
~~~

1. What is the mean in-flight count of each endpoint?
2. Under a shared 1,200 req/s limiter, which endpoint consumes far more concurrent resources?
3. Why are bulkheads or weighted permits needed?
4. If one endpoint hits a hot key, will enlarging the connection pool solve it?
5. Define queue-full policies for each endpoint.

Hints:

\[
L_{\text{GET}}=1000\times0.01=10,
\]

\[
L_{\text{POST}}=200\times0.5=100.
\]

`POST` has lower QPS yet holds 10x as many concurrent resources.

---

## 43. Exercise 5: classifying retries and unknown outcomes

For NoSQL writes:

| Error/outcome | Retry immediately? | Requires idempotency? | Is it UNKNOWN? |
|---|---|---|---|
| Validation rejected before DB call | ? | ? | ? |
| Conditional update returned condition false | ? | ? | ? |
| HTTP gateway timeout after DB call started | ? | ? | ? |
| DB write ACK success | ? | ? | ? |
| Overload rejected before admission | ? | ? | ? |
| Primary failover during transaction commit | ? | ? | ? |
| Search GSI has not seen new item | ? | ? | ? |
| Payment provider connection reset after charge request | ? | ? | ? |

Specify the verification path, request IDs to persist, and safe next action for each case.

---

## 44. Exercise 6: fan-out and retry budgets

An admin query hits 24 shards, one query per shard. The application retries the whole global query 3 times if any single shard times out.

1. How many shard attempts can one logical query generate?
2. At 200 admin queries/s, what is the modeled peak offered shard attempts/s?
3. Can only the failing shard be retried? What snapshot/completeness constraints apply?
4. With only 8 concurrent shard permits, what must fan-out scheduling do?
5. If one shard is unavailable, return partial results or an error?
6. How do you isolate analytics from the inventory bulkhead?

Hint: \(24\times3=72\) branch attempts per logical query in the simple model, while partial vs. global retry semantics depend on consistency requirements.

---

## 45. Exercise 7: consumer backpressure

A Kafka consumer group receives 50,000 events/s, each triggering a DB update. During compaction, NoSQL only sustains 20,000 writes/s.

1. What happens if consumers keep pulling and buffering without bounds?
2. How should maximum in-flight DB writes be capped?
3. How do partition pause/resume or poll limits help?
4. What risk arises from committing offsets before DB success?
5. What happens on crash after DB success but before offset commit?
6. Why must handlers enforce idempotency by `eventId`?
7. When backlog grows, will adding more consumers help if the DB still handles only 20,000/s?
8. Which metrics track event lag and unprocessed event age?

---

## 46. Exercise 8: real-world incident runbook

Context:

~~~text
5 application instances.
Each instance has 60 DB connection slots.
MongoDB is electing a new primary.
Gateway retries 3 attempts.
Application retries 3 attempts.
p99 jumps from 80 ms to 2 seconds.
Every instance has an unbounded queue.
One tenant drives 45% of traffic.
Background reports also scan the collection.
Several payment callbacks are timing out.
~~~

Propose:

1. The first metrics to inspect.
2. How retry layers should be coordinated.
3. Per-instance concurrent DB operation limits.
4. Bounded queues and queue-wait budgets.
5. Background report bulkhead isolation.
6. Per-tenant fairness controls.
7. Protecting unknown payment outcomes and idempotency.
8. When to return 429, 503, or 202.
9. Metrics/alerts confirming the retry storm is subsiding.
10. Criteria for gradually raising concurrency after primary recovery.

Do not pick 60 permits mechanically just because the pool holds 60 connections; tune using driver semantics, capacity, and SLOs.

---

## 47. Design checklist against overload and retry amplification

Before taking a NoSQL service to production, answer:

1. Are **offered vs. accepted load** measured separately?
2. Do client/tenant/endpoint **rate limits** exist?
3. Are **concurrency limits** tied to actual DB operations?
4. Are **all queues** at gateway, executor, connection pool, and broker bounded?
5. Is the **queue-wait budget** properly smaller than the end-to-end deadline?
6. Do **admission rejections** fail fast with clear typed errors?
7. Does each error class have single-layer **retry ownership**?
8. Do **retry budgets** cap attempts per logical request and fleet-wide?
9. Do **backoff + jitter** prevent synchronized retry waves?
10. Are **timeouts/deadlines** propagated end-to-end?
11. Are **unknown write outcomes** distinguished from pre-admission rejections?
12. Do **idempotency keys/ledgers** protect retryable writes?
13. Do **CAS/transactions** preserve business invariants under concurrency?
14. Do **bulkheads** prevent search/analytics from starving checkout?
15. Do **per-shard/per-tenant limits** isolate hot partitions?
16. Are **fan-out/hedging** counted inside downstream load budgets?
17. Do **async consumers** enforce backpressure and proper ACK ordering?
18. Are **DB driver retries** inventoried alongside gateway/app retries?
19. Does **autoscaling** account for startup lag, cold caches, and rebalancing cost?
20. Do **metrics** track goodput, p99, queue age, rejections, retries, and shard load?
21. Do **load tests** cover slow replicas, failovers, partial outages, and bursts?
22. Does **recovery** ramp limits gradually and suppress retry herds?
23. Do **runbooks** clarify when to shed load, when to scale, and when to protect correctness?
24. Do **postmortems** separate logical requests from physical attempts?

---

## 48. Summary

Surviving distributed failures in NoSQL does not mean **admitting as many requests as possible**—it means **sustaining useful work within real capacity** without amplifying localized faults into cluster-wide outages.

Key principles to remember:

1. **Rate limits control arrival pace; concurrency limits cap active work; bounded queues cap waiting work.** Each solves a distinct problem.
2. **Little's Law connects throughput, latency, and average concurrency** in steady state; never treat it as a p99 or overload-capacity guarantee.
3. **Unbounded queues create zero throughput**; they accumulate latency, memory pressure, and expired work.
4. **Early rejection protects goodput**, provided APIs respond clearly and clients do not retry relentlessly.
5. **Multi-layer retries amplify load exponentially.** Enforce retry ownership, deadlines, aggregate budgets, backoff, and jitter.
6. **One logical request can fan out into many DB ops**, plus quorums, hedging/speculative execution, and retries. Measure true downstream attempts.
7. **Bulkheads and fairness shield critical paths** from hot tenants, hot shards, search, and background jobs.
8. **Write timeouts can be `UNKNOWN`.** Never retry non-idempotent mutations with fresh IDs; rely on request ledgers, CAS, transactions, and reconciliation.
9. **Reactive streams and virtual threads do not grant DBs infinite capacity.** In-flight permits and backpressure remain mandatory.
10. **Recover gradually.** After failovers or compactions, uncapped concurrency and unthrottled retries can trigger a second overload wave.

**Key takeaway: “When the system slows down, never dump requests into a bottomless queue and never retry blindly. Cap active work, cap waiting work, shed excess load early, and only retry when time, capacity, and safety permit.”**
