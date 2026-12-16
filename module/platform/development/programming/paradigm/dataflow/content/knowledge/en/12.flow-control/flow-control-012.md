# Choosing Policies When Load Exceeds Sustainable Processing Capacity

In **dataflow programming**, pipeline nodes receive, transform, and forward data along graph edges. When a source emits faster than downstream can process, queued data begins accumulating. If the mismatch occurs only during a short burst, queues can absorb it and drain afterward. Yet when incoming load exceeds sustainable processing capacity over an extended period, queues keep growing, latency breaches limits, memory or storage drains away, and failures can cascade to other services.

At that point the system needs an explicit **overload policy**: throttle the source, limit accepted work, reject requests, drop data by rule, shed non-critical quality, add processing capacity, or spill backlog into a durable system. No single choice fits every data type; decisions must rest on data semantics, zero-loss requirements, latency budgets, and resource bounds.

This lesson explains how to recognize sustained overload, distinguish throttling policies, choose behaviors aligned with data semantics, and implement admission control in Java.

## 1. When has load exceeded processing capacity?

Notation:

- \(\lambda\): request or event arrival rate, in items/second.
- \(\mu\): sustainable system service rate, in items/second.
- \(Q(t)\): number of items waiting at time \(t\).
- \(K\): maximum queue capacity if bounded.

In a simple model, if \(A\) items arrive and the system processes \(S\) items in an interval:

\[
Q(t+\Delta t)\approx
\max(0,\ Q(t)+A-S).
\]

Using average rates:

\[
\frac{dQ}{dt}\approx\lambda-\mu.
\]

When \(\lambda>\mu\) for long enough, backlog grows. A larger queue only lets the system endure longer; it does not make service capacity larger.

### 1.1. Capacity utilization

In a simple single-server model, you can use:

\[
\rho=\frac{\lambda}{\mu}.
\]

- \(\rho<1\): average service capacity exceeds arrival rate; the system can drain backlog if load stays steady and model assumptions hold.
- \(\rho=1\): the system has no spare capacity to absorb variance; even a small burst can build lingering queues.
- \(\rho>1\): backlog grows on average without throttling or shedding work.

With multiple workers, \(\mu\) must be the **measured aggregate capacity** of the entire stage under real operating conditions. Never assume total capacity equals worker count times single-worker speed: locks, CPU, databases, connection pools, networks, or hot keys can make aggregate capacity much lower.

Even when \(\rho < 1\), latency can spike sharply as load approaches full capacity, particularly when processing times vary or slow requests occur. Always leave headroom rather than running continuously near 100%.

### 1.2. Burst or sustained overload?

| Situation | Symptoms | Approach |
| --- | --- | --- |
| Short burst | Queue rises then drains when load returns to normal | Bounded queue large enough to absorb the burst, if latency permits |
| Peak-hour surge | Predictable cyclical pattern | Capacity planning, bounded autoscaling, time-based quotas |
| Sustained overload | Arrival rate stays above service rate long-term, queue never shrinks | Admission control, load shedding, scaling if capacity exists, or rejection |
| Downstream outage | Service rate drops suddenly, timeouts and retries surge | Circuit breaker, in-flight limits, fail fast, or durable buffer |
| One hot data slice | One key/tenant/partition consumes most resources | Quotas, fairness, repartitioning, or hot-key handling |

Distinguish these cases before picking a policy. Raising queue capacity may fit bursts, yet does not fix sustained overload or failing downstream dependencies.

## 2. Goals to prioritize under overload

A sound policy clarifies which goals matter most:

1. **Zero data loss:** every event must be processed or durably stored for later processing.
2. **Bounded latency:** overly stale data may become worthless even if eventually processed.
3. **Protect downstream services:** avoid sending more requests than DBs, APIs, or payment systems can handle.
4. **Preserve fairness:** prevent one tenant or source from starving all workers and queues.
5. **Maintain core functionality:** shed secondary features to keep primary business flows alive.
6. **Fail fast when unable to accept:** let callers know to retry, slow down, or fall back.

Goals can conflict. Keeping every event in RAM avoids immediate rejections, yet can exhaust the heap and degrade every request. Early rejection fails some requests, yet preserves service health for accepted work.

## 3. Map of overload policies

Policies are typically layered together:

```mermaid
flowchart TD
    I["Incoming work"] --> A["Admission control"]
    A -->|"Accepted"| Q["Bounded queue / in-flight limit"]
    A -->|"Insufficient capacity"| R["Reject / defer / shed"]
    Q --> C["Consumer workers"]
    C --> D["Downstream service"]
    D -->|"Slow or failing"| B["Backpressure / circuit breaker"]
    B --> Q
    B --> U["Throttle upstream"]
    R --> X["Bounded retry / durable store / fallback"]
```

| Policy | Core behavior | Goal |
| --- | --- | --- |
| Backpressure | Asks upstream to slow or pause emission | Avoid pushing data faster than consumption capacity |
| Admission control | Accepts work only while quota/capacity remains | Keep overload from penetrating deep into the pipeline |
| Bounded queue | Caps waiting backlog | Put a ceiling on memory and wait time |
| Reject / fail fast | Refuses new work under overload | Protect accepted work and signal clearly |
| Rate limiting | Caps rate over time | Protect APIs, tenants, or shared resources |
| Load shedding | Discards droppable work | Preserve quality for critical work |
| Graceful degradation | Disables or degrades secondary features | Keep core functionality running |
| Autoscaling | Adds workers/instances | Expand capacity when the bottleneck can scale |
| Durable spill / deferred work | Moves backlog to storage/broker | Defer processing while preserving data |
| Circuit breaker | Pauses calls to a failing downstream | Prevent failure amplification |

**Policies do not all replace one another.** For instance, autoscaling pairs with bounded queues; backpressure pairs with rate limiting; durable queues still need admission control and retention limits.

## 4. Backpressure: propagating pressure back to the source

Backpressure lets downstream report that it cannot accept more data at the current pace. Upstream slows down, pauses, or emits only against demand.

In Reactive Streams, a subscriber calls `Subscription.request(n)` to express demand for up to \(n\) additional items. The publisher honors the protocol by not emitting beyond remaining demand.

```mermaid
flowchart LR
    P["Publisher / Upstream"] -->|"onNext"| O["Operator"]
    O --> S["Subscriber / Downstream"]
    S -. "request(n)" .-> O
    O -. "demand propagation" .-> P
```

Backpressure fits when upstream can throttle, e.g.:

- Consumers reading from brokers can fetch fewer messages per poll.
- Reactive pipelines request more items only after processing earlier ones.
- Internal producers wait on semaphores or capacity signals.
- Cursor/page APIs fetch the next page only once the current page finishes.

Backpressure **cannot always reach external sources**. If the source is a webhook or sensor streaming data continuously, the system may have no authority to make it stop. There, rely on bounded buffers, rejection, durable storage, or contractual shedding.

## 5. Admission control: deciding before accepting work

Admission control checks capacity before creating or admitting work into the pipeline. Instead of letting requests traverse multiple stages only to fail from exhaustion later, reject early.

Common bounds:

- **Concurrency limit:** max running or in-flight tasks.
- **Queue capacity:** max waiting tasks.
- **Rate quota:** max requests in a time interval.
- **Per-tenant quota:** workers, queue slots, or requests allocated per tenant.
- **Resource budget:** limits based on memory, CPU, connections, or estimated cost.

For example, an image-processing service allows at most 8 concurrent tasks and 100 queued tasks. The 109th request should not keep holding a large payload in heap when no capacity exists. Return `503 Service Unavailable`, optionally with `Retry-After` if capacity is expected to recover.

### Choosing where to enforce admission

Checking early avoids wasted work, provided quotas accurately match the resources requests will consume. One request may take 1 CPU unit yet 10 DB connections; capping only total requests may fail to protect the DB.

In multi-stage pipelines, per-stage quotas may be needed:

```text
Ingress limit
  -> Parse concurrency
  -> Enrichment API quota
  -> Database write concurrency
  -> Sink queue capacity
```

A request passing ingress may still face rejection downstream if that stage's resources saturate. Define how quotas are refunded, partial work is cancelled, and callers are notified.

## 6. Reject and fail fast

Rejection is appropriate when the system cannot accept more work within latency or resource budgets. Failing fast prevents requests from languishing in queues only to time out or error out late.

In HTTP APIs:

| Response code / header | Common use |
| --- | --- |
| `429 Too Many Requests` | Caller exceeded quota/rate limit |
| `503 Service Unavailable` | Service temporarily lacks capacity or dependency is unavailable |
| `Retry-After` | Suggests when the caller should retry, if estimable |

Callers must distinguish retryable errors from non-retryable business errors. Never auto-retry `429`/`503` infinitely; retries require backoff, jitter, retry caps, and honoring `Retry-After`.

Early rejection helps only if callers react properly: slowing down, displaying status, scheduling retries, or routing to a durable workflow. If callers ignore responses and hammer retries, load grows even worse.

## 7. Rate limiting: limiting rates instead of just queues

Queue capacity bounds waiting items; rate limiting bounds items accepted or processed per unit time. Even when a queue has free space, rate limits protect external APIs capped at 500 requests/second.

### Token bucket

A token bucket holds up to \(B\) tokens. Tokens refill at \(r\) tokens/second. Each request consumes tokens; if empty, the request waits or is rejected.

```mermaid
flowchart LR
    R["Refill rate r"] --> B["Token bucket<br/>capacity B"]
    B -->|"tokens available"| A["Admit request"]
    B -->|"out of tokens"| W["Wait / reject"]
```

A token bucket allows bursts up to accumulated tokens while bounding long-term average rates. It suits API quotas, tenant limits, or dependency protection.

### Rate limit scopes

- **Global:** caps overall service rate.
- **Per-user / per-tenant:** prevents one user from starving everyone else.
- **Per-route:** assigns separate quotas to expensive endpoints.
- **Per-dependency:** caps requests sent to specific DBs or APIs.

Distributed rate limits must share or partition quotas across instances. If each of 10 instances allows 500 requests/second locally, aggregate rate can approach 5,000 requests/second—unsafe if the dependency's quota is 500 requests/second.

## 8. Load shedding: dropping droppable work

Load shedding actively reduces load by discarding part of the work when all work cannot be handled. This decision rests on **data semantics**, not arbitrary technical convenience.

| Policy | Preserved | Potentially fits |
| --- | --- | --- |
| Drop newest | Already-waiting data; discards new arrivals | Update streams where newer updates may be dropped |
| Drop oldest | Newer data; discards oldest waiting items | Dashboards needing only the latest state |
| Sampling | A representative sample by ratio/rule | Telemetry or analytics not requiring every event |
| Coalescing | Merges updates into latest state | Cache refreshes, sensor states |
| Priority shedding | Drops lower-priority work first | Multi-tier SLA systems |
| Deadline shedding | Drops work already past its useful deadline | Results with short validity windows |

Never drop payment events, transaction commands, audit records, or reconciliation events merely to shrink queues. For such data, prefer backpressure, pre-admission rejection, durable queues, or controlled slower processing.

### Distinguishing shedding from processing errors

A record shed by policy is not the same as a failed record. Track:

- Count dropped and reason codes.
- Affected data types or tenants.
- Timestamps and load levels when shedding fired.
- Whether shed items can be replayed or recovered.

Without tracking and logging reasons, a system can appear healthy while silently losing data.

## 9. Graceful degradation: preserving critical features

Under rising load, not all features carry equal value. Graceful degradation scales back or disables secondary features to protect core business flows.

For example, a checkout page might:

- Temporarily disable personalized product recommendations.
- Serve stale cached recommendations instead of calling the recommendation service.
- Defer confirmation emails while still recording orders.
- Reduce dashboard refresh frequency.
- Disable CPU-heavy secondary reports during peak hours.

Crucially, classify **core paths** and **optional paths** upfront. Never skip inventory checks or payment authorization if business rules mandate them.

A clean design puts timeouts and fallbacks around optional dependencies and isolates their resources from the main flow. If all features share one queue and thread pool, a slow secondary dependency can still stall core functionality.

## 10. Autoscaling: expanding capacity where possible

Autoscaling adds workers or instances when backlog, CPU, request rate, or latency crosses thresholds. It works when work parallelizes horizontally and extra resources genuinely raise service rate.

Autoscaling is not instantaneous:

- Booting new instances takes time.
- Dependencies like DBs or external APIs may be the bottleneck and fail to scale equally.
- Hot keys or sequential steps cannot speed up merely by adding workers.
- Rapid scaling can add pressure to storage, networks, and downstream services.
- During scale-in as load drops, avoid killing active workers or losing state.

Therefore, pair autoscaling with bounded queues, admission control, and global concurrency limits. While new instances warm up, protective policies must still hold the line.

## 11. Durable spilling and deferred processing

When work cannot run immediately yet data must not be lost, backlog can spill to a durable broker or storage:

```mermaid
flowchart LR
    P["Producer"] --> A["Admission"]
    A --> Q["In-memory bounded queue"]
    Q --> C["Workers"]
    Q -->|"temporary overload"| B["Durable broker"]
    B --> C
    C --> S["Sink"]
```

Durable spilling decouples intake timing from processing timing. Yet storage is still finite: enforce quotas, retention, disk monitoring, consumer lag tracking, and near-full policies.

Deferred processing also ages data. If an alert must fire within 2 seconds, persisting it to a broker and processing it 10 minutes later fails business value. Durable queues preserve data, not its timeliness.

When consumers restart or lose ACKs, messages may be redelivered. Use idempotency keys, deduplication, or transactions to prevent duplicate side effects.

## 12. Retry storms and circuit breakers

One downstream failure can trigger an amplification loop:

1. An API slows down; requests begin timing out.
2. Callers retry immediately.
3. Retries send even more traffic to the already-overloaded dependency.
4. Latency climbs; more requests time out.
5. Retry volume keeps multiplying and worsens the outage.

To prevent retry storms:

- Exponential backoff: widen wait intervals after each retry.
- Jitter: add bounded randomness so clients do not retry in sync.
- Retry budget: cap total retry ratio or retry count.
- Concurrency limits: prevent retry traffic from consuming all workers.
- Idempotency: ensure retries never duplicate unintended side effects.
- Retry only recoverable errors; never retry business validation or malformed data errors.

A **circuit breaker** pauses calls to a dependency when error or timeout rates cross thresholds, transitioning to half-open periodically to probe recovery. It protects resources and gives the dependency breathing room. Circuit breakers do not replace retry policies, timeouts, or admission control; combine all three.

## 13. Fairness and priority when multiple sources overload together

A single shared FIFO queue can be monopolized by one tenant or task class, forcing critical low-cost requests to wait.

Coordination options:

| Mechanism | Meaning |
| --- | --- |
| Per-tenant quota | Each tenant gets an in-flight cap or separate queue |
| Weighted fair queue | Allocates capacity by weights |
| Priority queue | Runs higher-priority work first |
| Reserved capacity | Keeps a slice of workers/queues for core paths |
| Deadline-aware scheduling | Prioritizes work still able to meet its deadline |

Priorities should rarely be absolute if starvation is possible. Use aging to boost waiting work or reserve minimum quotas for lower tiers.

When task costs vary widely, request counts misrepresent resource consumption. One request spawning 1,000 child tasks costs far more than one single-row lookup. Use weighted admission based on CPU estimates, payload size, child count, or expected connections.

## 14. Policy selection matrix by data semantics

| Data / business domain | Usually suitable policies | What to avoid |
| --- | --- | --- |
| Payments, transactions, audit | Admission control, backpressure, durable queues, explicit reject | Arbitrary drops, non-idempotent retries |
| Sampleable telemetry | Sampling, coalescing, bounded queues | Unbounded backlog for stale data |
| Latest sensor state | Coalescing or drop-oldest per key | Processing every old update equally when history is unneeded |
| Quota-bound public APIs | Rate limits, 429/503, `Retry-After` | Unbounded queues and synchronized retries |
| Recommendations or secondary content | Graceful degradation, cached fallbacks | Letting optional dependencies starve core paths |
| Deferrable batch jobs | Durable queues, scheduled runs, concurrency limits | Holding entire batches unboundedly in heap |
| Short-deadline tasks | Admission control, deadline shedding, prioritization | Deep queues delivering results after they expire |
| Multi-tenant shared infrastructure | Per-tenant quotas, weighted fairness, reserved capacity | One tenant filling the entire queue |

These are starting points, not rigid rules. Final choices must reflect data contracts, compliance/audit requirements, and business tolerance for loss or delay.

## 15. Java example: admission control with a bounded queue

The Java 17 example below bounds total **running plus waiting** work using a `Semaphore`, paired with a `ThreadPoolExecutor` backed by a bounded queue. When no permits remain, requests reject immediately; if the executor rejects due to shutdown or inability to accept, the permit is returned.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class AdmissionControlDemo {
    private static final int CORE_WORKERS = 4;
    private static final int MAX_WORKERS = 8;
    private static final int QUEUE_CAPACITY = 100;
    private static final int MAX_IN_FLIGHT =
            MAX_WORKERS + QUEUE_CAPACITY;

    private static final Semaphore permits =
            new Semaphore(MAX_IN_FLIGHT);

    private static final AtomicInteger accepted =
            new AtomicInteger();
    private static final AtomicInteger rejected =
            new AtomicInteger();

    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                CORE_WORKERS,
                MAX_WORKERS,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(QUEUE_CAPACITY),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int id = 0; id < 1_000; id++) {
                if (!permits.tryAcquire()) {
                    rejected.incrementAndGet();
                    continue; // Admission control: reject early.
                }

                try {
                    final int taskId = id;
                    executor.execute(() -> {
                        try {
                            process(taskId);
                        } finally {
                            permits.release();
                        }
                    });
                    accepted.incrementAndGet();
                } catch (RejectedExecutionException ex) {
                    permits.release();
                    rejected.incrementAndGet();
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(1, TimeUnit.MINUTES)) {
                executor.shutdownNow();
            }
        }

        System.out.println("accepted=" + accepted.get());
        System.out.println("rejected=" + rejected.get());
    }

    private static void process(int taskId) {
        try {
            // Simulate slow downstream work.
            Thread.sleep(50);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
}
```

Save as `AdmissionControlDemo.java`, compile, and run on JDK 17+:

```text
javac AdmissionControlDemo.java
java AdmissionControlDemo
```

### Example analysis

- The executor has up to 8 workers and a queue capacity of 100.
- The semaphore holds 108 permits, capping total accepted-but-unfinished tasks.
- When permits run out, tasks reject before entering the executor.
- If the executor rejects a task after a permit was acquired, the `catch` block returns the permit.
- Each task releases its permit inside `finally`, even if interrupted.
- Exact accepted/rejected counts vary by machine speed and worker scheduling; the guarantee is that in-flight tasks never exceed the admission limit.

This demonstrates single-JVM admission. Multi-instance deployments need distributed quotas or per-instance budget slices; a local semaphore does not bound cluster-wide load on its own. For event-loop applications, never block the loop waiting for permits; this example uses `tryAcquire()` to decide immediately.

## 16. Monitoring to know when to switch policies

Key metrics:

| Metric | Question to answer |
| --- | --- |
| Arrival rate and service rate | Is incoming load exceeding sustainable capacity? |
| Queue depth and queue age | How large is backlog and how long has the oldest item waited? |
| In-flight requests | Is too much work running or awaiting downstream? |
| Rejection rate | How much work is admission control refusing? |
| Timeout/retry rate | Is downstream slowing or are retries amplifying load? |
| p95/p99 latency | Are users breaching SLAs? |
| CPU, heap, GC, thread count | Is the bottleneck compute or runtime resources? |
| DB/API pool utilization | Which dependency is hitting its limit? |
| Per-tenant queue/quota | Is one source consuming capacity unfairly? |
| Durable backlog/consumer lag | Is processing keeping up with persisted data? |

Alert on trends and correlated signals. Queue depth climbing alongside queue age and p99 latency is a much stronger signal than a brief spike in utilization during a short burst. Rising rejections combined with falling service rate often point to a failing downstream dependency.

Do not set identical thresholds for every stage. A queue before a CPU-bound transform and a queue before a database write have different service rates, memory footprints, and latency budgets.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only increasing queue capacity on overload | Delays overload; latency and memory keep growing | Measure rate mismatch and adopt admission/backpressure |
| Using unbounded queues to avoid rejections | Heap exhaustion, cascading failures | Set bounds and overflow policies |
| Retrying immediately on `429`/`503` | Retry storm worsens load | Backoff, jitter, retry budget, and `Retry-After` |
| Dropping all data types identically | Lost transactions or audit records | Define semantics and criticality |
| Scaling workers without checking bottlenecks | DB/API becomes even more overloaded | Measure per-stage service rate and bound downstream concurrency |
| Applying only global rate limits | One tenant exhausts shared quota | Per-tenant quotas and fairness |
| Blocking inside event loops | Entire event loop stalls | Non-blocking admission or dedicated workers |
| Failing to track shed/rejected data | Silent data loss, hard reconciliation | Metrics, logs, reason codes, and auditing |
| Treating durable queues as infinite | Disk/retention still fills up | Capacity planning and retention policies |

## 18. Applied exercises

### Exercise 1 — Identifying overload

A stage receives an average of 2,000 events/second and processes 1,600 events/second. The queue starts empty. After 30 seconds at steady rates, roughly how large is the backlog?

**Hint:** The mismatch is 400 events/second; backlog grows by roughly \(400\times30=12,000\) events.

### Exercise 2 — Choosing a policy for transactions

A system accepts payment commands. Downstream is slow and the queue is full. Should it drop-oldest to keep accepting new commands?

**Hint:** Never drop commands that must be preserved. Reject explicitly before intake, apply backpressure if callers support it, or persist durably per contract; retries must be idempotent.

### Exercise 3 — Choosing a policy for dashboards

A dashboard shows current sensor temperature; older readings are unneeded once newer values arrive.

**Hint:** Coalescing per sensor or dropping older keyed data works, provided latest-update rules and drop observability are defined.

### Exercise 4 — Distinguishing queues and rate limits

A queue has 70% free capacity, yet an external API allows only 300 requests/second. The system is sending 500 requests/second. What mechanism is missing?

**Hint:** A per-dependency rate limit to stay under the quota; queue capacity alone only bounds backlog. Looking solely at remaining queue space is insufficient.

### Exercise 5 — Retry storms

A service times out and each caller immediately retries up to 5 times. Why can this worsen the outage?

**Hint:** Every original request spawns multiple new attempts right when the dependency is weakest. Use exponential backoff, jitter, retry budgets, circuit breakers, and in-flight limits.

### Exercise 6 — Autoscaling

Queues grow rapidly, CPU is only 25%, and the database connection pool is at 100% utilization. Should you immediately add more workers?

**Hint:** No. The database is the bottleneck; adding workers only adds more requests waiting on the DB. Bound DB concurrency, optimize queries, cache, or throttle intake.

## 19. Checklist for building an overload policy

Before deploying, answer:

1. What is the sustainable processing capacity of each stage?
2. What is the largest expected burst and its duration?
3. What are the latency and memory budgets for queues?
4. Which data must be kept, and which may be coalesced/sampled/dropped?
5. Does upstream support backpressure or pausing?
6. Where does admission control sit, and does it bound requests, tenants, or resources?
7. When over capacity, which errors return and how do callers respond?
8. Do rate limits protect each dependency and cluster-wide quotas?
9. Do retries include backoff, jitter, budgets, and idempotency?
10. Can secondary features degrade or scale out horizontally?
11. Does durable backlog have quotas, retention, and consumer-lag alerts?
12. Which metrics prove the policy is active and track rejected/shed data?

## 20. Summary

When load exceeds sustainable capacity over the long term, piling data endlessly into queues solves nothing. You must decide **which work is admitted, which waits, which is rejected or dropped, and where capacity can be expanded**.

Start by measuring arrival rates, service rates, queue age, latency, and dependency limits. Then align policies with semantics: backpressure and durable queues for data requiring preservation; rejection/admission control for requests that cannot wait; sampling/coalescing for replaceable data; graceful degradation for secondary features; autoscaling when the bottleneck can scale horizontally. Combine rate limits, retry budgets, circuit breakers, and fairness so a local bottleneck never snowballs into a system-wide outage.

A sound overload policy makes pipeline behavior **bounded, predictable, and observable**, even far beyond normal traffic levels.
