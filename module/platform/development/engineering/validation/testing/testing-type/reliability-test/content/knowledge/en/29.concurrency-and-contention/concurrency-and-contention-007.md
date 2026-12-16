# Bounding Queues to Prevent Unbounded Accumulation

## Lesson objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), queues decouple work intake rate from processing rate. However, if a system accepts work faster than its processing capacity over an extended period without bounding item counts or storage volume, backlog grows continuously. Queues can exhaust memory, disk space, connections, threads, or quotas; latency grows until requests expire; stale work that no longer carries value keeps getting processed; and a slow dependency can cascade and bring down other components.

This lesson teaches how to design, configure, and test bounded queues. The focus is on sizing capacity from processing capability and business deadlines, controlling admission, applying backpressure and load shedding, managing concurrency, retries, and dead letters, tracking work age, and verifying that the system preserves resource bounds and drains backlog after overload ends.

After this lesson, you will be able to:

- Explain why unbounded queues turn temporary overload into prolonged outages.
- Distinguish queue depth, queue age, arrival rate, service rate, and wait time.
- Estimate capacity from throughput, memory, business deadlines, and bursts.
- Design bounded queues for synchronous requests, worker pools, and message brokers.
- Choose full-queue policies: block, reject, shed, persist, defer, or degrade.
- Apply backpressure, admission control, rate limits, and concurrency limits.
- Control retries, delayed messages, dead-letter queues, and expired work.
- Ensure fairness across tenants, priority groups, and job types.
- Design fault injection for slow consumers, failing dependencies, and burst traffic.
- Measure SLIs/SLOs, backlog recovery, resource usage, and recovery evidence.

## 1. Why do queues need bounds?

Queues store work waiting to be processed. They can exist in application memory, thread pools, connection pools, message brokers, schedulers, databases, API gateways, or cloud services. Wherever implemented, a queue has physical limits: memory, storage capacity, connection counts, thread counts, wait times, or business deadlines.

When arrival rate exceeds processing rate, backlog grows. An unbounded queue merely delays when failure appears. Instead of rejecting part of the requests early, the system holds everything until resources run out or the work is no longer useful.

For example, an invoice-processing service receives 800 tasks per second while workers complete only 500 tasks per second. Backlog grows by 300 tasks per second on average. After 10 minutes, the queue has accumulated roughly 180,000 tasks, before counting bursts or retries. If each task retains 8 KB of metadata and payload in memory, the queue occupies over 1.4 GB before object, reference, and runtime overhead. If stored on disk, it can still fill volumes, spike I/O, and lengthen recovery.

Long queues also generate latency. A request may be accepted successfully yet sit for hours before processing. If the job's deadline is only a few minutes, keeping it in the queue adds no value. When stale work finally runs, its outcome may be obsolete or cause inappropriate side effects.

### 1.1 Consequences of unbounded queues

- **Memory exhaustion:** objects, payloads, and metadata accumulate until heap or memory limits run out.
- **Disk exhaustion:** persistent queues, logs, retry topics, or spool files fill storage.
- **Increased latency:** new work waits behind stale backlog.
- **Timeout amplification:** clients time out and resend, adding duplicate work while originals remain queued.
- **Retry storms:** many failed tasks re-enter the queue simultaneously.
- **Resource starvation:** background work consumes threads, connections, or I/O needed by critical requests.
- **Deadline violations:** work executes after already expiring.
- **Prolonged recovery:** after an incident, huge backlogs take hours to drain.
- **Failure propagation:** a slow dependency causes callers' queues to grow, exhausting resources in upstream services.
- **Data retention risks:** messages linger past retention limits or get deleted before processing.

A bounded queue creates an explicit control point. Upon reaching threshold, the system can reject, defer, throttle, switch to degraded mode, or signal upstream to slow down. Behavior must align with the business meaning of the work.

## 2. Quantities to understand before setting capacity

Queue capacity cannot be an arbitrary guess. You must understand arrival rate, service rate, queue length, wait time, concurrency, and job size.

### 2.1 Arrival rate and service rate

- **Arrival rate (λ):** number of work items arriving per unit time.
- **Service rate (μ):** number of work items completed per unit time.
- **Queue depth:** number of items currently waiting.
- **In-flight work:** number of items pulled from the queue and actively executing.
- **Queue age:** age of the oldest item or how long an item has waited.
- **Wait time:** elapsed time from queue admission to start of processing.
- **Completion latency:** total elapsed time from intake to completion.

If λ exceeds μ for a sustained period, the queue grows. If λ is below μ, the system can drain backlog, provided spare capacity exists and no additional retries/bursts arrive.

If one worker processes an average of 20 tasks per second, 10 workers have a theoretical capacity around 200 tasks per second. Real capacity can be lower due to contention, dependencies, locks, GC, network, or quota limits. Measure throughput under representative load instead of simply multiplying worker counts theoretically.

### 2.2 Little's Law

In a stable system, Little's Law describes the relationship:

\[
L = \lambda W
\]

Where:

- L is the average number of items in the system;
- λ is the average arrival rate;
- W is the average time an item spends in the system.

For instance, if a system intakes 100 items per second and average total time from enqueue to completion is 3 seconds, the average number of items in the system is roughly 300.

Little's Law helps sanity-check throughput, queue size, and latency. It does not by itself determine safe capacity during overload, skewed service-time distributions, or retries. Use empirical measurements and inspect percentiles, not averages alone.

### 2.3 Queue depth alone is insufficient

Two queues both holding 10,000 messages can carry very different risks:

- Queue A holds lightweight tasks where workers process 5,000 messages per second.
- Queue B calls an external partner where each message takes 2 seconds and only 20 workers exist.
- Queue C holds work that has waited 6 hours against a 10-minute business deadline.

Therefore, combine depth with oldest age, estimated drain time, message size, service rate, retry count, and deadlines. A queue with small depth yet large oldest age may be stuck due to a poison message or an unconsumed partition.

### 2.4 Estimating drain time

If backlog contains B items, current processing rate is μ, and ongoing arrival rate is λ, when μ exceeds λ the approximate drain time is:

\[
T_{\text{drain}} = \frac{B}{\mu-\lambda}
\]

For example, a backlog has 60,000 items, workers process 1,000 items per minute, and 400 new items per minute keep arriving. Net drain capacity is 600 items per minute, giving roughly 100 minutes to drain.

If λ equals or exceeds μ, backlog cannot shrink. Increasing queue capacity only increases wait times and resource consumption.

## 3. Choosing queue types and storage

Queues may reside in memory or in durable storage. Each choice carries distinct limits and recovery characteristics.

| Queue type | Example | Advantages | Risks to test |
|---|---|---|---|
| In-memory queue | BlockingQueue, channel, executor queue | Low latency, simple | Lost on process restart, consumes heap |
| Persistent broker | Kafka, RabbitMQ, cloud queue | Durable, decouples producer/consumer | Disk quota, retention, partitions, and backlog |
| Database-backed queue | Job table or outbox | Transactional with business data | Lock contention, index growth, polling load |
| Thread-pool queue | Executor task queue | Coordinates in-process concurrency | Thread starvation, queue memory, task age |
| Gateway/request queue | API gateway, load balancer | Absorbs short bursts | Long request holds, timeouts, connection exhaustion |
| Delayed/retry queue | Scheduled messages, retry topic | Isolates retries from main flow | Retry storms and expired messages |

No single queue type fits every workload. Choose based on durability, latency, ordering, throughput, replay, deadlines, and full-queue behavior.

### 3.1 In-memory queues

In-memory queues suit short-lived tasks that can tolerate loss on process restart or whose source data can be regenerated. Bound capacity strictly by memory budget. Account for payloads, object overhead, references, queue nodes, and data retained by running tasks.

If queues hold large objects, store IDs or references to durable payloads instead of holding full payloads on the heap. Ensure references remain valid and source data is retained long enough.

### 3.2 Persistent message brokers

Brokers persist messages durably yet still require bounds:

- topic/queue storage size;
- time-based or size-based retention;
- partition count and consumer concurrency;
- producer quotas;
- message size limits;
- retries and dead-lettering;
- replay rates;
- replica storage and log segments.

Persistent does not mean infinite. If producers keep writing while consumers fall behind, brokers can run out of disk or retention policies can delete needed messages. Set alert thresholds, quotas, and producer policies as brokers approach limits.

### 3.3 Database-backed queues

A job table may track `PENDING`, `RUNNING`, `COMPLETED`, and `FAILED` states. Without caps on job count or retention, the table grows indefinitely. Polling and status updates can trigger lock contention and index bloat.

Specify:

- capacity or quotas per tenant/job type;
- retention duration for completed jobs;
- cleanup/archival policies;
- indexes optimized for claiming;
- lease timeouts for crashed workers;
- worker counts and batch sizes;
- transactions linking business updates and job state;
- deduplication mechanisms.

Never delete unfinished jobs merely to shrink table size. Archive and enforce state-based retention so records can be recovered or investigated when needed.

## 4. Designing bounded queues

A bounded queue has an explicit maximum capacity. When capacity is reached, behavior for incoming work must be clearly defined.

### 4.1 Determining capacity from multiple constraints

Capacity should satisfy all constraints:

1. **Memory budget:** total memory of queued payloads and overhead stays within budget.
2. **Storage budget:** persistent backlog stays within allocated quota or disk space.
3. **Deadlines:** new items do not wait longer than business deadlines.
4. **Drain objective:** maximum backlog can be cleared within an acceptable recovery window.
5. **Dependency capacity:** queued work cannot turn into bursts exceeding downstream capability.
6. **Fairness:** a single tenant or job type cannot consume all capacity.
7. **Operational headroom:** space remains for retries, recovery, and critical tasks.

Set warning thresholds below hard limits. For instance, warning at 70%, admission reduction at 85%, and rejection at 100%. These numbers are illustrative; calibrate them to backlog growth rate and reaction time.

### 4.2 Sizing capacity by memory

Initial estimate:

\[
C_{\text{memory}} =
\frac{M_{\text{queue budget}}}
{S_{\text{payload}} + S_{\text{overhead}}}
\]

Where:

- M is the memory budgeted specifically for the queue;
- `S_payload` is average or high-percentile payload size;
- `S_overhead` covers object headers, references, metadata, and queue structures.

For example, with a 256 MiB queue budget, 4 KiB average payload, and 2 KiB overhead, theoretical capacity is about 43,690 items. In practice, use high-percentile payloads, safety factors, GC headroom, and other components' memory demand. Never configure capacity right up to the theoretical ceiling.

### 4.3 Sizing capacity by deadline

If workers process μ items per second and n items are waiting, simple average wait time can be approximated as `n / μ` when service times are roughly uniform and other factors are minor.

For example, workers handle 200 items per second. With 20,000 items queued, estimated wait time already hits 100 seconds. If the business deadline is 30 seconds, a capacity of 20,000 is too large even if plenty of memory remains.

With variable service times, multiple workers, priorities, or partitions, simulate or measure actual wait times. Bound capacity so oldest age and p95 queue wait stay within targets.

### 4.4 Capacity by tenant and job type

A global queue can be monopolized by one tenant or job type. Use:

- per-tenant quotas;
- separate queues by priority;
- partitioning by key;
- concurrency limits per job type;
- weighted fair scheduling;
- reserved capacity for critical tasks;
- separate quotas for retries and replays.

Individual quotas must sit under an overall ceiling so the sum of tenants cannot exceed total system capacity. Do not set per-tenant limits while ignoring global capacity.

## 5. Full-queue policies

A full queue is a normal operating condition that must be designed for. Never let the runtime decide by allocating memory until the process dies.

### 5.1 Main policies

| Policy | Behavior | Best suited when | Risks |
|---|---|---|---|
| Block producer | Producer waits until space opens | Producer can absorb backpressure | Holds threads/connections, causes head-of-line blocking |
| Reject new work | Refuse incoming work | Caller can retry or report errors | Requires clear responses and retry policy |
| Load shedding | Drop low-priority work | Preserving capacity for critical paths | Must explicitly define droppable work |
| Defer upstream | Ask upstream to send later | Safe scheduling or retry exists | Clients may retry in synchronized waves |
| Persist to bounded storage | Write to quota-capped durable store | Work requires durability | Still subject to disk and retention limits |
| Degrade feature | Disable secondary features | Main flow can proceed | Must communicate degraded status accurately |
| Coalesce | Merge equivalent tasks | Tasks update to latest state | Unsuitable for events requiring every occurrence |

Select policies according to business semantics. For instance, never silently drop an accepted payment command; persist durably or reject before confirming `accepted`. Conversely, a cache-refresh task can safely coalesce multiple requests into one latest refresh.

### 5.2 Responses when rejecting

If the queue is full and the request is not durably persisted, the API must never return "accepted." Return an appropriate overload code such as 429 or 503, accompanied by `Retry-After` if the system can estimate a reasonable retry time.

Responses should distinguish:

- request was not accepted;
- request was saved and is queued;
- request was partially processed;
- outcome is indeterminate;
- request was rejected due to capacity.

If a producer times out after the broker already accepted the message, outcome may be unknown. Use message IDs or idempotency keys to look up/deduplicate before resending.

### 5.3 Drop oldest, drop newest, and coalesce

Some queues discard elements when full:

- **Drop newest:** reject new arrivals, keeping current backlog.
- **Drop oldest:** discard the oldest item to prioritize fresh data.
- **Drop lowest priority:** discard less critical tasks.
- **Coalesce by key:** retain only the latest task for a given target key.

Each policy carries different semantics. Dropping oldest can discard work already promised for execution; dropping newest can leave fresh state un-updated; coalescing is safe only for idempotent state updates, not historical events.

## 6. Backpressure and admission control

Backpressure helps upstream slow down when downstream lacks capacity. Admission control decides whether to accept additional work based on current capacity and health.

### 6.1 Backpressure from downstream signals

Producers can be throttled based on:

- queue depth;
- oldest message age;
- consumer lag;
- service rate;
- CPU/memory or connection pool usage;
- downstream error/timeout rates;
- disk utilization;
- deadline budgets.

Do not rely on depth alone. Queue depth can look low while consumers are completely halted, or look high while workers have massive drain capacity. Combining multiple signals produces sounder decisions.

### 6.2 Admission control

Before admitting work, an admission controller can check:

1. Is sufficient overall capacity available?
2. Has the tenant/job type exceeded quota?
3. Does enough time remain to process before deadline?
4. Is a required dependency's circuit breaker open?
5. Can the work be durably persisted?
6. Is an appropriate idempotency key or deduplication present?
7. Is the system currently in recovery or load-shedding mode?

If checks fail, reject or defer with an explicit status. Never accept work simply because writing one more record is possible when there is no realistic capacity to finish it within deadline.

### 6.3 Backpressure across multiple services

In a chain `A → B → C`, if `C` slows down, `B`'s queue can build up while `A` keeps sending. `B` must propagate slowdown or rejection signals so `A` stops pushing more load.

If every hop uses unbounded queues, backlogs multiply across the entire chain. Place bounds at every boundary and define who owns retries. Avoid having `A`, `B`, and `C` all retry independently for a single operation.

### 6.4 Load shedding

Load shedding drops or rejects work when thresholds are crossed. Priorities can include:

- preserving critical interactive requests;
- pausing non-essential analytics or reporting;
- reducing refresh frequency;
- dropping non-essential telemetry per sampling policy;
- rejecting new batch jobs;
- deferring emails or notifications;
- protecting capacity for reconciliation and recovery.

Never shed work already acknowledged as `accepted` with a processing commitment, unless explicit compensation and notification workflows exist.

## 7. Concurrency limits and worker pools

Queue capacity bounds waiting work; concurrency limits bound actively executing work. Both must work together.

Too low concurrency leaves capacity underutilized. Too high concurrency can exhaust connections, memory, CPU, or downstream quotas.

### 7.1 Estimating concurrency

Initial concurrency can be estimated via Little's Law:

\[
N \approx \lambda T
\]

Where `N` is needed concurrent tasks, `λ` is target throughput, and `T` is average processing duration. For instance, targeting 100 tasks/sec with 0.2s average processing needs roughly 20 concurrent tasks in steady state.

This is only an estimate. Run load tests to locate where throughput stops scaling while latency, locks, or resource contention climb steeply. Concurrency must be capped by dependency capacity, not worker CPU alone.

### 7.2 Queues and worker pools

A worker pool configuration should specify:

- minimum/maximum worker count;
- queue capacity;
- task timeout/deadline;
- rejection policy;
- shutdown behavior;
- task cancellation;
- active/queued/rejected metrics;
- task recovery strategy on process restart.

Java bounded-queue example:

~~~java
int workers = 8;
int queueCapacity = 500;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

This example caps execution at 8 concurrent tasks and 500 queued tasks. When full, `AbortPolicy` rejects new tasks with `RejectedExecutionException`. The application must catch it and translate it into an appropriate overload response. Never catch the exception and silently discard tasks if the caller was already told `accepted`.

### 7.3 CallerRunsPolicy and backpressure effects

`CallerRunsPolicy` forces the calling thread to run the task when pool and queue are full, creating natural backpressure. However, if the caller is a request thread or event loop, blocking it can stall unrelated requests.

Testing must verify:

- which thread executes rejected tasks;
- how far request latency rises;
- whether event loops get blocked;
- whether timeouts and cancellation still function;
- whether callers hold connections open too long.

Do not pick a rejection policy out of convenience. Understand where execution shifts and which resources it impacts.

### 7.4 Shutdown and deployments

During process stops or deployments, in-memory queues can lose items. Define:

- whether new tasks stop being accepted before shutdown;
- whether workers drain in-flight tasks;
- whether queued tasks are persisted;
- graceful shutdown timeout;
- whether interrupted tasks can be safely retried;
- whether leases or locks expire so another worker can take over.

For critical tasks, in-memory queues are generally insufficient without durable source state to reconstruct work.

## 8. Deadlines, expiration, and stale work

A task can remain in a queue yet lose value by the time processing begins. Updating a UI status after 2 seconds is useful, whereas after 20 minutes it may be pointless.

Each job should carry:

- `created_at`;
- `deadline` or `expires_at`;
- `priority`;
- `tenant`/`job type`;
- `idempotency key`;
- `attempt count`;
- `payload reference`;
- `correlation ID`.

Workers should check deadlines before executing side effects. If expired, mark `expired` or coalesce per policy instead of processing just because the message still exists.

### 8.1 Queue age matters more than depth in many situations

Oldest age shows how long the oldest item has waited. Rising depth with low oldest age (high throughput) carries very different risk than low depth with one partition stalled for hours.

Monitor:

- oldest message age;
- p50/p95 queue wait;
- count of deadline-expired jobs;
- age by tenant, partition, and priority;
- redelivered message count;
- end-to-end processing time from `accepted` to `completed`.

### 8.2 Expiration and cleanup

Cleanup must avoid deleting messages still eligible for processing. Approaches include:

- transitioning expired jobs to a terminal state;
- keeping metadata for audits;
- deleting large payloads after retention;
- retaining idempotency records long enough to block late retries;
- archiving completed results;
- separating cleanup from main processing paths.

Retention must coordinate with retry windows, reconciliation windows, and audit requirements. Purging deduplication records too early allows replayed messages to cause duplicate side effects.

## 9. Retry queues and dead-letter queues

Retries are a major driver of backlog growth. If failing workers immediately push messages back onto the main queue, retries can monopolize capacity and starve new work.

### 9.1 Bounded retries

Define:

- which errors are retryable;
- maximum attempts;
- exponential backoff and jitter;
- total retry duration;
- job deadline;
- per-dependency retry budget;
- handling of unknown outcomes;
- idempotency and deduplication.

Never retry validation errors or contract violations infinitely. Those typically require isolation and investigation.

### 9.2 Delayed retries

Routing failed messages to a delayed queue or retry topic isolates waiting retries from the main flow. However, delayed queues also need capacity limits, retention, and expiration policies.

When a dependency recovers, never replay all delayed messages at once. Apply rate limits, jitter, and concurrency caps to prevent a retry storm.

### 9.3 Dead-letter queues

DLQs retain messages exceeding retry limits or unprocessable automatically. DLQs are not infinite storage either. Configure:

- quotas and retention;
- alerts on depth and oldest age;
- failure cause classification;
- access controls and handling procedures;
- controlled replay;
- audit trails for fixes and replays;
- idempotency verification during replay.

Poison messages must not be pushed back onto the main queue continuously, as they create error loops and consume capacity. Isolate them, preserve evidence, and handle via procedure.

## 10. Fairness and job prioritization

If one work group generates massive volume, it can consume the entire queue and worker pool, starving critical tasks.

### 10.1 Priority queues

Queues can be tiered into:

- critical;
- high;
- normal;
- bulk/background.

High priority can starve low priority if no fairness mechanism exists. Set quotas or weighted scheduling so every tier gets served per policy.

### 10.2 Tenant isolation

A single tenant sending a huge burst must not consume all capacity from other tenants. Use:

- per-tenant queue quotas;
- concurrency limits;
- token buckets;
- weighted fair queues;
- reserved capacity;
- maximum payload sizes;
- per-tenant admission rates.

Test both normal tenants and heavy-load tenants. Measure latency and completion rate per tenant to expose noisy neighbors.

### 10.3 Partitions and ordering

Key-based partitioning preserves ordering for an entity or business group, yet hot partitions can build isolated backlogs. Total queue depth may appear low while one partition is heavily overloaded.

Track lag and oldest age per partition. Changing partition counts or keys requires reviewing ordering guarantees, idempotency, and replay safety.

## 11. Durability and work preservation when queues fill

For work confirmed as `accepted`, the system must guarantee durable storage or a way to reconstruct it. Never return `accepted` before the message/job is persisted to storage with matching durability.

### 11.1 Acceptance boundary

Pinpoint when a request is officially `accepted`:

- placed in an in-memory queue;
- committed to a database;
- confirmed published by a broker;
- replicated per durability policy;
- outbox record committed alongside the business transaction.

If placed only in memory, a process restart loses tasks. If a broker confirms before required replication completes, failover can lose messages. The acceptance contract must state exactly what is guaranteed.

### 11.2 Full queues for high-value operations

For payments, order creation, or data deletion requests, never drop silently. Options:

- reject prior to acceptance with a clear overload code;
- persist to a quota-bounded durable queue and confirm success after commit;
- defer upstream if the caller can hold the operation;
- use admission tokens to cap acceptance;
- isolate a critical queue with dedicated reserved capacity.

Once `accepted` is returned, keep the operation ID queryable. If work cannot be retained, update state and compensate per business contract.

### 11.3 Queues and databases in one transaction

Transactional outbox ensures business changes and event emission intents commit atomically. However, outbox tables still need growth limits, indexes, and cleanup. A slow publisher can bloat the outbox table.

Monitor unpublished record age, publish rate, table size, and cleanup checkpoints. Never delete unpublished outbox rows merely to shrink backlog.

## 12. Designing bounded-queue tests

Every scenario should specify capacity, arrival rate, service rate, job types, full-queue policy, expected states, and evidence.

### 12.1 Queue capacity test

1. Configure a small capacity and verify the runtime setting.
2. Send work below service rate.
3. Raise arrival rate above service rate for a defined window.
4. Observe depth and oldest age climb.
5. Drive the queue past warning and admission-reduction thresholds.
6. Drive the queue to its hard limit.
7. Verify block/reject/shed/defer matches configuration.
8. Confirm memory, disk, threads, and connections stay within budget.
9. Lower arrival rate so workers drain backlog.
10. Verify the queue returns to normal with zero lost or duplicated jobs.

### 12.2 Producer faster than consumer test

Hypothesis: when producers outpace consumers, the system keeps backlog within capacity and triggers backpressure or rejections before resources run out.

Test multiple `λ/μ` ratios:

- `λ` lower than `μ`;
- `λ` near `μ`;
- `λ` higher than `μ` in short bursts;
- `λ` higher than `μ` sustained;
- `λ` spiking abruptly then dropping;
- consumers halted completely for a window.

Measure depth growth rate, time to threshold, rejection rate, oldest age, and drain duration. Verify the system never expands unboundedly or accepts work past capacity.

### 12.3 Slow or stopped consumer test

Slow, pause, or disconnect consumers from dependencies. Verify:

- queues grow up to the configured cap;
- producers receive backpressure signals;
- retries do not fill the entire queue;
- critical jobs continue being served per policy;
- when consumers recover, backlog drains at a safe rate;
- downstream is not overwhelmed by replay.

### 12.4 Full-queue behavior test

At full queue, verify each configured action:

- producer blocking is time-bounded and later unblocks;
- rejections return clear status codes and messages;
- shedding drops only droppable job classes;
- coalescing keeps the latest state per key;
- accepted jobs do not vanish;
- retries with the same idempotency key do not create duplicate jobs;
- rejection and queue-saturation metrics update.

### 12.5 Process restart test

For in-memory queues, restart the process while items are waiting. Verify loss/recovery behavior matches design. For persistent queues, restart brokers or workers and check no messages are lost, offsets/leases remain accurate, and no duplicate side effects occur.

Never assume messages execute exactly-once. Establish actual delivery semantics and test consumer idempotency.

## 13. Fault injection for queues and overload

Fault injection should create conditions where backlogs form and test the system's self-protection.

| Fault | How to inject | Outcome to verify |
|---|---|---|
| Consumer slowdown | Increase processing latency | Queue stays bounded, oldest-age alert fires |
| Consumer outage | Stop consumers in a controlled way | Producers experience backpressure/rejection at threshold |
| Downstream timeout | Slow or time out dependency | Retries stay bounded, queue does not grow infinitely |
| Burst producer | Spike arrival rate abruptly | Capacity caps and load shedding activate |
| Large payloads | Send payloads near size limits | Message size limits and memory budget hold |
| Poison message | Inject a permanently failing message | Moves to DLQ after configured retry count |
| Broker disk pressure | Constrain test storage | Producers blocked/rejected before broker destabilizes |
| Worker crash | Kill worker mid-processing | Leases/redelivery and idempotency work properly |
| Retry storm | Force widespread dependency failures | Backoff, jitter, and retry budgets curb bursts |
| Hot partition | Concentrate keys onto one partition | Partition lag is detected and isolated |
| Tenant noisy neighbor | One tenant sends a burst | Quotas/fairness shield other tenants |
| Scheduler catch-up | Create many overdue jobs | Catch-up rate and concurrency stay capped |

### 13.1 Defining stop conditions

Before injecting faults, set maximum capacity, resource thresholds, queue scope, duration, and cleanup plans. Abort if memory/disk hits safety limits, out-of-scope systems are affected, fault tooling loses control, or unrecoverable jobs risk being lost.

Record fault ID, timestamps, target, failure rate, background load, and stop conditions. After testing, verify the fault is removed and queues are draining.

## 14. Measuring SLIs/SLOs and backlog recovery

A healthy queue must be judged by both queue metrics and business outcomes.

### 14.1 Observable metrics

| Metric | Meaning |
|---|---|
| Queue depth | Number of waiting items |
| Oldest message age | Age of longest-waiting item |
| Queue wait p50/p95/p99 | Wait-time distribution |
| Arrival rate | Rate of incoming work |
| Completion rate | Rate of completed work |
| In-flight count | Number of actively executing items |
| Rejection rate | Fraction of work rejected |
| Backpressure duration | How long upstream was throttled |
| Retry rate | Fraction of work retried |
| DLQ depth and age | Count and age of quarantined messages |
| Estimated drain time | Projected time to clear backlog |
| Resource utilization | Memory, disk, threads, connections, CPU |
| Expired job count | Items passing deadline before execution |
| Business completion rate | Fraction achieving business completion |
| Duplicate side-effect rate | Rate of repeated side effects |

Break metrics down by queue, tenant, priority, partition, and job type as needed. Avoid high-cardinality message IDs or user IDs in metric labels.

### 14.2 Queue SLOs and business SLOs

Illustrative SLO examples:

- 99% of Class A jobs start processing within 5 seconds of acceptance.
- 99.9% of accepted jobs reach a final outcome within 2 minutes.
- Critical-flow queue oldest age stays below 30 seconds.
- Rejections return within 100 ms when capacity is full.
- Post-burst backlog drains within 10 minutes without breaching resource budgets.
- Zero lost accepted jobs and zero duplicate side effects under retry/restart scenarios.

SLOs must align with product commitments and business deadlines. Low aggregate queue depth does not prove SLO compliance if jobs remain stuck in one partition or DLQ.

### 14.3 Evaluating backlog recovery

Once load subsides or dependencies recover, measure:

- when arrival rate returns to normal;
- when service rate exceeds arrival rate;
- when oldest age begins dropping;
- how long backlog takes to return to baseline;
- expired job rate;
- any additional retry/DLQ growth;
- downstream latency during replay;
- when business completion rate stabilizes.

If backlog only drops when all new traffic stops, the system lacks recovery capacity under normal operating conditions. More capacity headroom or stronger admission control may be needed.

## 15. End-to-end example: notification queue

Suppose a Notification service receives 1,000 jobs per second while the email provider caps throughput at 600 emails per second. Without bounds, the queue grows by 400 jobs per second. After 15 minutes, backlog grows by roughly 360,000 jobs.

Design:

- Persistent queue with finite capacity.
- Per-tenant admission quotas.
- Worker concurrency capped to match provider quota.
- Rate limiter governing send rate.
- Jobs carry deadlines and idempotency keys.
- Retries use a delayed queue, exponential backoff, and jitter.
- Poison messages route to a DLQ.
- Status-update jobs may coalesce by recipient and notification type if allowed by contract.
- Critical emails have dedicated priority and reserved capacity.

Test scenario:

1. Measure baseline against a mock provider at 600 emails/sec.
2. Ramp producer to 1,000 jobs/sec for 10 minutes.
3. Verify queue depth rises yet stays within capacity.
4. Verify admission controller throttles or rejects per policy at threshold.
5. Make provider return 429 with `Retry-After`.
6. Confirm workers do not burst-retry and the delayed queue is also bounded.
7. Inject a poison message to verify DLQ routing.
8. Reduce producer to 300 jobs/sec.
9. Track backlog drain, oldest age, and provider latency.
10. Reconcile accepted, rejected, expired, sent, and DLQ counts.
11. Verify zero duplicate emails across retries or worker restarts.

If the user was told an email was `accepted`, the job must be durably stored. If the queue was full before acceptance, the API must reject explicitly. Never return "sent" when only recording the request.

## 16. Evidence and test reporting

A report should allow reconstructing how the queue grew, hit thresholds, enforced policies, and drained post-fault.

Capture at a minimum:

- queue name, queue type, and runtime configuration;
- hard capacity, warning thresholds, and quotas;
- payload size distribution;
- worker count, concurrency, and service rate;
- arrival rate and background load;
- queue depth, oldest age, and wait-time percentiles;
- timestamps of admission reduction, blocking, rejection, or shedding;
- memory, disk, threads, connections, and CPU;
- retry attempts, delayed queue, and DLQ stats;
- redacted/sampled operation IDs or message IDs;
- counts of accepted, completed, rejected, expired, and duplicate jobs;
- backlog drain duration;
- business SLIs/SLOs before, during, and after the fault;
- fault IDs, timeline, cleanup, and remaining limitations.

### 16.1 Timeline template

| Milestone | Event | Evidence |
|---|---|---|
| T0 | Baseline | Depth, age, arrival/service rates, resources |
| T1 | Burst or fault starts | Fault ID, producer rate, consumer state |
| T2 | Queue grows | Depth, oldest age, estimated drain |
| T3 | Warning threshold hit | Admission policy and alerts |
| T4 | Queue full | Reject/block/shed metrics and API responses |
| T5 | Fault ends | Dependency/consumer health |
| T6 | Backlog drains | Completion rate, age, and resource utilization |
| T7 | Stabilized | SLIs/SLOs, job reconciliation, DLQ |

Do not conclude PASS merely because queue depth stayed under capacity. Verify accepted work was not lost, rejected work received clear responses, resources stayed within budget, and backlog recovered within targets.

## 17. Common mistakes

- **Using unbounded queues to absorb bursts:** only postpones failures and exhausts resources. Set hard capacity and full-queue policies.
- **Limiting only message count:** payload sizes vary widely. Bound bytes, message sizes, and memory budgets as well.
- **Monitoring only depth:** misses queue age, partition lag, and deadlines. Track oldest age and wait-time percentiles.
- **Sizing capacity to maximum machine limits:** leaves no headroom for requests, GC, caches, and recovery. Use dedicated budgets and safety factors.
- **Blocking producers indefinitely:** ties up threads and connections, propagating failures. Use bounded waits or rejections.
- **Returning `accepted` before persisting:** process restarts lose jobs. Define explicit acceptance boundaries.
- **Retrying immediately:** creates retry storms and fills queues. Use delayed retries, backoff, jitter, and retry budgets.
- **Leaving DLQs unbounded:** poison messages merely shift the problem to another queue. Configure quotas, retention, and alerts.
- **Omitting job deadlines:** stale work keeps consuming capacity with zero value. Use expiration and check before side effects.
- **Not isolating tenants:** one tenant can consume all capacity. Apply quotas and fair scheduling.
- **Increasing concurrency without checking downstream:** overwhelms dependencies. Cap concurrency by the narrowest capacity in the chain.
- **Replaying backlog at maximum speed:** triggers secondary overload. Rate-limit replays and monitor downstream.
- **Deleting accepted jobs to shrink backlog:** violates processing commitments. Shed only droppable classes and audit drops.
- **Skipping restart/shutdown tests:** in-memory queues can lose or duplicate jobs. Test durability and idempotency.
- **Equating empty queue with full recovery:** jobs may have expired or caused wrong side effects. Reconcile business outcomes.

## 18. Completion checklist

Before concluding that a queue is properly bounded and recoverable, confirm:

- [ ] Arrival rate, service rate, queue depth, queue age, and service times are established.
- [ ] Capacity is sized against memory, storage, deadlines, and drain objectives.
- [ ] Both item count and payload byte/volume limits exist.
- [ ] Queues have warning thresholds and hard limits.
- [ ] Full-queue policy is defined: block, reject, shed, defer, persist, or coalesce.
- [ ] APIs distinguish `accepted` from `rejected` and confirm only after durable acceptance.
- [ ] Backpressure and admission control propagate signals upstream.
- [ ] Worker concurrency fits dependency capacity.
- [ ] Tenants, priorities, and partitions are shielded from starvation/noisy neighbors.
- [ ] Jobs carry deadlines/expiration and explicit expiry policies.
- [ ] Retries are bounded with backoff, jitter, idempotency, and delayed queues.
- [ ] DLQs have capacity limits, retention, alerts, and replay procedures.
- [ ] Shutdowns/restarts neither lose nor duplicate work outside defined semantics.
- [ ] Tested bursts, consumer slowdowns/outages, full queues, poison messages, and retry storms.
- [ ] Memory, disk, threads, connections, and downstream load remain within budget.
- [ ] Backlog drain and business completions meet SLOs post-fault.
- [ ] Report includes runtime configuration, timeline, queue metrics, reconciliation, and remaining limitations.

## Conclusion

Queues must be bounded to turn overload into a controllable state. Capacity must reflect memory, storage, throughput, deadlines, and drain time; when full, the system must block with limits, reject, shed load, defer, or coalesce according to business semantics. Combining admission control, backpressure, concurrency limits, bounded retries, and queue-age monitoring protects resources and preserves critical work. Tests must prove proper handling of both accepted and rejected work, integrity across restarts, and the ability to drain backlog once faults end.
