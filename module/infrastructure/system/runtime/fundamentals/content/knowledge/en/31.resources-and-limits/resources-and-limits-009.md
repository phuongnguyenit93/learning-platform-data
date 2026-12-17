# Resource Exhaustion, Load Shedding, and Conditions for Rejecting New Work

A runtime can run normally under low load yet become slow, unstable, or stop accepting requests when demand exceeds serving capacity. The cause is not limited to full CPU or memory. A system can also run out of threads, file handles, sockets, connection pools, disk space, bandwidth, external service quotas, or queue slots. Even before any resource hits its absolute ceiling, deep queues and growing wait times can prevent the system from meeting deadlines.

**Resource exhaustion** occurs when a component lacks enough of a needed resource to continue work. **Load shedding** is rejecting, canceling, deferring, or dropping a portion of work when overloaded. **Admission control** decides which work is permitted to enter the system based on current serving capacity and policy.

This lesson belongs to the **Resources and Limits** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime within this scope means the runtime of **programs and software in general**, not tied to a specific programming language. Examples apply to applications, processes, workers, services, and distributed systems; exact metric names, quotas, APIs, and limiting mechanisms depend on the platform.

## 1. What Are Runtime Resources?

Runtime resources are finite capabilities a program needs to execute work. Some reside within the process, some are managed by the operating system, some are shared across a host or cluster, and some belong to external services.

Examples:

- CPU time and usable core count.
- Memory, heap, native memory, and shared memory regions.
- Active threads, processes, and tasks.
- File descriptors, handles, sockets, and connections.
- Disk space, inode counts, and read/write throughput.
- Network bandwidth, packet buffers, and ephemeral ports.
- Database connections, transaction slots, and query capacity.
- Queue slots, worker slots, and message-holding memory.
- GPU memory, accelerator queues, and device contexts.
- API quotas, rate limits, license seats, or resources leased from external services.

Each request can consume multiple resources simultaneously. A file-upload request may use network, buffer memory, file handles, disk I/O, worker threads, and a connection to a storage service. Consequently, a limit on a single resource can bottleneck the entire processing path.

## 2. Resource Exhaustion, Saturation, and Overload

Three states are closely related yet not identical:

- **Resource exhaustion:** a required resource has hit its limit or cannot be allocated further—for instance, running out of file handles or disk space.
- **Saturation:** a resource is operating near its full serving capability—for instance, CPU continuously busy, connection pools always full, or workers having no idle time.
- **Overload:** incoming work exceeds processing capacity over the required timeframe, driving up queues, latency, or errors. Overload can occur before any resource hits its absolute ceiling.

A service may still have free memory yet be overloaded because every request waits on workers. A database may still have connection slots while query latency climbs from saturated I/O. An API may have spare CPU while its provider quota is spent.

| State | Signals | Impact |
| --- | --- | --- |
| Normal | Short queues, steady latency, available headroom | Can accept more work |
| Saturated | Resources near maximum, rising wait times | New work struggles to finish on time |
| Overloaded | Arrival rate exceeds service capacity over an interval | Queues grow, timeouts and retries appear |
| Exhausted | Unable to allocate more of a specific resource | Certain operations fail immediately |
| Recovering | Demand drops, queues drain, resources free up | Can gradually reopen admission per policy |

~~~mermaid
flowchart TD
    A["Demand increases"] --> B["Headroom shrinks"]
    B --> C["Resources saturate"]
    C --> D["Queues and latency grow"]
    D --> E{"Limit exceeded?"}
    E -- "Yes" --> F["Resource exhaustion / operation failure"]
    E -- "No" --> G["Overloaded with resources remaining"]
    F --> H["Shed load and recover"]
    G --> H
~~~

Detecting overload before the system enters cascading resource exhaustion is critical.

## 3. Capacity, Demand, and Headroom

**Capacity** is the amount of work a component can process within an interval under given conditions. **Demand** is actual or expected work needing processing. **Headroom** is the margin between the operating limit and current usage.

There is no single fixed capacity for all workloads. The same service can process many small requests yet only a few large ones. CPU capacity also depends on computational complexity; memory capacity depends on data sizes and retention durations.

A conceptual model:

~~~text
available_headroom = safe_operating_limit - current_usage
incoming_demand = expected_resource_cost_of_new_work
admit_work only when required_headroom remains available
~~~

The safe operating limit is usually lower than the hard limit. Waiting until the hard limit to reject can leave the system without enough resources to log, clean up, return errors, or recover.

### 3.1. Why Is Headroom Needed?

Headroom helps the system absorb:

- Short-term traffic bursts.
- Variance in request size.
- Unexpected background work.
- GC, compaction, flushing, or maintenance.
- Time required to scale up workers or machines.
- Estimation errors in resource cost.
- Requests running slower than expected.

A system running constantly at its limit easily destabilizes on minor fluctuations. Headroom is not wasted resources; it is the reserve maintaining responsiveness and recoverability.

## 4. Every Request Has a Resource Cost

A request is not merely a unit count. Two requests can carry vastly different costs.

Examples:

- Request A reads small metadata and returns immediately.
- Request B decompresses a large file, allocates substantial memory, and writes to disk.
- Request C calls multiple external services and holds connections long.
- Request D runs a CPU- and I/O-heavy query.

If admission control bounds only request count without considering resource cost, a handful of heavy requests can exhaust all resources.

Expected cost can be described as a vector:

~~~text
request_cost = {
    cpu_time,
    memory_bytes,
    worker_slots,
    connection_slots,
    disk_bytes,
    network_bytes,
    external_quota_units
}
~~~

This is a conceptual model. A system need not compute every component precisely upfront, but can estimate via request class, size estimate, tenant tier, or history.

### 4.1. Fan-Out and Work Amplification

One incoming request can generate many child operations:

- Calling multiple services.
- Running multiple queries.
- Spawning parallel tasks.
- Reading many objects.
- Emitting many events.
- Retrying certain operations.

If one request spawns N child operations, downstream load can be many times the incoming request rate. This is **work amplification**.

Admission control should factor in downstream cost and fan-out; otherwise, a host may accept seemingly modest request volume while exhausting connections or quotas at backend services.

## 5. Resource Limits Have Multiple Scopes

Limits can be enforced at multiple levels:

| Scope | Example Limits |
| --- | --- |
| Operation | Input size, step count, or processing duration |
| Request | Memory budget, deadline, query count |
| Session | Concurrent requests, subscription count |
| Tenant/user | Rate, concurrency, storage quota |
| Component | Worker count, queue size, cache budget |
| Process | Memory, threads, handles, CPU quota |
| Host | CPU, RAM, disk, network |
| Cluster | Total workers, total connections, regional capacity |
| External service | API quota, licenses, database limits |

A request may still have tenant-level quota yet be rejected because the process is nearly out of memory. Or the process may have resources yet the tenant has exceeded its own quota.

Admission control must inspect relevant limits in proper order and scope, avoiding letting one level break another.

### 5.1. Hard Limits and Soft Limits

- **Hard limit:** maximum level that cannot be exceeded or is strictly enforced by the system.
- **Soft limit:** warning threshold or operational threshold where the system starts shedding load.
- **Target:** desired utilization level preserving sufficient headroom.
- **Burst allowance:** temporary overage permitted by policy.

For example, a process may have a 2 GB hard memory limit while the service sets a 1.5 GB soft threshold to start rejecting heavy requests and trimming caches. Actual values must reflect workload and platform behavior.

## 6. Resource Budgets

A **resource budget** is the resource allowance granted to a request, tenant, component, or operation.

Budgets may include:

- Deadlines or maximum execution times.
- Maximum memory or payload sizes.
- Maximum record counts.
- Maximum concurrent sub-operations.
- Maximum database queries.
- Maximum retries.
- Maximum output sizes.
- Maximum disk usage.
- Maximum external API units.

Budgets constrain an individual request before it consumes excessive shared resources.

### 6.1. Budgets Must Propagate Downward

If a request has a 2-second deadline yet each child service sets its own 2-second timeout, total elapsed time can far exceed the original deadline. If a request has a 100-operation cap yet each layer grants 100 new operations, total fan-out can explode exponentially.

Pass the budget or its remaining balance down to child components:

~~~text
request_budget = {
    deadline,
    remaining_work_units,
    remaining_external_calls,
    maximum_output_bytes
}

child_operation receives remaining_budget
child_operation must not exceed it
~~~

Components must deduct what they consumed and avoid minting fresh budgets independent of the root request.

### 6.2. Budgets Cannot Always Be Measured Precisely

CPU time and peak memory can be hard to predict upfront. Approaches include:

- Estimating from input size.
- Hard size caps.
- Workload classification.
- Per-tenant quotas.
- Runtime measurement and cancellation.
- Reserving before executing work.

When accurate estimation is impossible, combine admission estimates with runtime enforcement.

## 7. What Is Admission Control?

**Admission control** decides whether to accept new work into the system. It checks serving capacity, resource budgets, quotas, priorities, and dependency health.

Admission control can occur:

- At the API gateway before requests enter services.
- At the host before dispatching plugins or workers.
- At queue producers before enqueueing.
- At services before opening transactions or allocating resources.
- At individual dependencies before issuing child operations.

The goal is avoiding accepting more work than the system can complete on time.

~~~mermaid
flowchart TD
    A["New request"] --> B["Authenticate and classify"]
    B --> C["Check quota / deadline / cost"]
    C --> D["Check capacity and queues"]
    D --> E{"Admissible?"}
    E -- "Yes" --> F["Reserve capacity / enqueue"]
    F --> G["Execute"]
    E -- "No" --> H["Reject / defer / shed"]
    H --> I["Return appropriate status"]
~~~

### 7.1. Admit Before Allocating Resources

Whenever possible, check conditions before:

- Allocating large buffers.
- Opening transactions.
- Acquiring connections.
- Spawning batches of tasks.
- Reading entire payloads into memory.
- Opening files or creating temporary artifacts.
- Calling quota-limited external services.

Rejecting only after allocating expensive resources spends headroom needed for other requests.

### 7.2. Reservation and Release

Some systems reserve slots or quota before execution:

1. Check capacity.
2. Atomically reserve a slice of budget.
3. Perform the work.
4. Record actual consumption.
5. Release unused portions on completion or cancellation.

Reservations need clear lifetimes and cleanup. If a request crashes without releasing or expiring its reservation, quota can leak.

## 8. Early Rejection vs. Late Rejection

**Early rejection** occurs before the system invests substantial resources in a request. **Late rejection** occurs after some work has already been done.

Early rejection generally cuts waste:

- No parsing entire payloads.
- No opening unnecessary connections or transactions.
- No spawning child tasks only to cancel them.
- No holding memory for requests destined not to be processed.

However, some information needed for decisions emerges only after authentication or reading metadata. Place checks at the earliest point where sufficient information exists.

### 8.1. Rejecting After Side Effects Have Occurred

If a request already produced side effects before rejection, returning an error is not enough. Determine:

- Which side effects completed?
- Which side effects are in flight?
- Can they be rolled back?
- Is compensation required?
- Would retries create duplicates?
- Is the final outcome failed or unknown?

Good admission control sits ahead of irreversible side effects.

## 9. What Is Load Shedding?

**Load shedding** is a policy that proactively drops or reduces part of incoming work during overload to protect overall availability.

Actions may include:

- Rejecting new requests.
- Dropping requests past their deadlines.
- Dropping stale or duplicate events.
- Reducing result quality.
- Disabling secondary features.
- Bounding fan-out.
- Shrinking batch sizes or concurrency.
- Prioritizing critical requests.
- Switching to generic/cheap paths.
- Canceling background work that can rerun later.

Load shedding does not necessarily mean failing every request. It preserves critical requests while shedding lower-value load.

### 9.1. Goals of Load Shedding

A good policy aims to:

- Keep the system alive and observable.
- Protect in-flight requests from stretching indefinitely.
- Preserve sufficient capacity for critical work.
- Prevent unbounded queue growth.
- Stop retries and fan-out from amplifying overload.
- Give the system room to recover when demand subsides.

### 9.2. Where to Shed Load?

Load can be shed across multiple layers:

- Edge/gateway: reject requests before they reach backends.
- Admission layer: stop admitting new requests.
- Queue: drop expired or low-priority jobs.
- Workers: lower concurrency or skip optional work.
- Dependency clients: stop calling failing services.
- Background schedulers: defer maintenance or batch jobs.

Shedding closer to the load source avoids wasted work in downstream layers. Yet each layer needs policies to avoid wrongly dropping already-committed work.

## 10. Bounded Queues: Queues Must Have Limits

Queues absorb short-term bursts, yet queues do not add processing capacity. If long-term arrival rate exceeds worker completion rate, the queue keeps growing.

Let:

- \(\lambda\): work arrival rate in requests/second.
- \(\mu\): completion rate in the same units.
- \(Q\): number of waiting items.

If \(\lambda > \mu\) long enough, the queue tends to grow. Unbounded queues can exhaust memory, spike latency, and retain work that is no longer useful.

~~~mermaid
flowchart TD
    P["Producer"] --> Q["Bounded queue"]
    Q --> W["Workers"]
    Q --> D{"Queue full?"}
    D -- "No" --> A["Accept job"]
    D -- "Yes" --> R["Reject / block / drop by policy"]
~~~

### 10.1. Why Are Long Queues Dangerous?

Long queues can:

- Retain payloads and contexts in memory.
- Hold connections or resource reservations.
- Cause requests to miss deadlines before even starting.
- Increase latency for every request.
- Trigger retries sending duplicate work.
- Slow recovery because massive backlogs must drain.

A queue should be only large enough to absorb reasonable bursts, not mask chronic capacity shortages.

### 10.2. Little's Law

In a stable system, the average relationship among work count in the system, arrival rate, and residence time is described by Little's Law:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items in the system.
- \(\lambda\): average throughput (items/second).
- \(W\): average time an item spends in the system.

For example, if a system completes an average of 100 requests per second and each stays in the system for 0.5 seconds on average, average requests in the system are roughly 50.

This is an average relationship for stable systems measured consistently; it does not directly predict tail latency or bursts. When queues grow uncontrollably, wait times rise and work in the system rises too.

### 10.3. Sizing Queue Capacity by Deadline

If a request has only 200 ms of deadline left yet must wait 5 seconds in a queue, accepting it yields no useful outcome. Systems can:

- Reject when estimated queue wait exceeds remaining deadline.
- Drop expired jobs before dispatching.
- Bound queues by wait duration, not item count alone.
- Prioritize jobs with tight yet still-feasible deadlines.

Queue capacity must tie to wait times and service rates, not just memory bytes.

## 11. Backpressure

**Backpressure** slows down or limits producers when consumers cannot keep pace. Instead of accepting unbounded work, consumers signal that intake capacity has dropped.

Approaches:

- Producers send only when consumers signal demand.
- Consumers grant credits or slots.
- Full queues block producers or return retry signals.
- APIs return busy/overloaded statuses.
- Streams pace transmission rates.
- Brokers throttle delivery rates.
- Worker pools reduce in-flight requests.

### 11.1. Backpressure Differs from Load Shedding

- Backpressure tries to regulate work generation or sending rates so consumers keep up.
- Load shedding proactively drops or rejects part of proposed or accepted work.

Both mechanisms can work together. Backpressure fits when producers can slow down; load shedding is needed when not all work can be kept or deadlines have already passed.

### 11.2. Backpressure Must Propagate End-to-End

If layer A slows down while layer B still spawns child tasks without bound, overload merely shifts to B. Backpressure must propagate across layers:

~~~text
source
  -> ingress
  -> service queue
  -> worker pool
  -> downstream client
  -> external dependency
~~~

Each layer must reflect the next layer's capacity and bound held work.

## 12. Concurrency Limits

**Concurrency limits** cap simultaneously executing work. They protect resources consumed during execution, such as workers, connections, or memory.

Example:

~~~text
if active_jobs < concurrency_limit:
    reserve_slot()
    start_job()
else:
    reject_or_queue()
~~~

Concurrency limits differ from rate limits:

- Rate limits bound work over a time interval.
- Concurrency limits bound simultaneously active work at any instant.

A service might accept 100 requests/second yet run at most 20 concurrently. If each request takes 5 seconds, queues and admission policies still matter greatly.

### 12.1. Bounding by Resource Cost

When requests vary in cost, weighted concurrency can be used:

- Small requests consume 1 unit.
- Medium requests consume 3 units.
- Large requests consume 8 units.

Total active units must not exceed the budget. This reflects resource costs better than raw request counting, though it requires estimation and preventing large requests from starving forever.

### 12.2. Per-Tenant Concurrency

One tenant can flood requests and occupy all workers. Per-tenant caps prevent one customer from degrading service for others.

Combine:

- Global concurrency limit.
- Per-tenant limit.
- Per-operation limit.
- Reserved capacity for critical tasks.

Per-tenant limits alone do not protect total capacity if too many tenants run simultaneously.

## 13. Rate Limiting

**Rate limiting** caps the number of operations accepted per unit of time. It commonly protects APIs, tenants, databases, or external services.

Common algorithms:

### 13.1. Fixed Window

Counts requests within fixed time windows. Simple, though it allows large bursts across window boundaries.

### 13.2. Sliding Window

Calculates request volume over a sliding window to smooth boundary effects. May require storing timestamps or bucketed counters.

### 13.3. Token Bucket

Tokens refill at a steady rate up to a maximum capacity. Each request spends tokens; if insufficient tokens exist, it is rejected or waits.

~~~mermaid
flowchart TD
    A["Request"] --> B["Token bucket"]
    T["Refill at rate"] --> B
    B --> C{"Enough tokens?"}
    C -- "Yes" --> D["Deduct tokens and admit"]
    C -- "No" --> E["Reject / wait / defer"]
~~~

Token buckets allow short bursts up to bucket capacity while governing long-term average rate.

### 13.4. Leaky Bucket

Work enters a queue and drains at a relatively steady pace. When the queue fills, the system rejects or drops per policy. Leaky buckets smooth bursts yet can add queueing delay.

### 13.5. Rate Limits Do Not Replace Concurrency Limits

If requests take long to execute, even a low rate can accumulate many concurrent requests. Conversely, a concurrency limit does not stop a client from firing rapid tiny requests. The two protect different dimensions and often belong together.

## 14. Deadlines and Maximum Wait Times

A **deadline** is the final timestamp by which work remains valuable or permitted to continue. A **timeout** is the maximum wait duration for a specific operation.

A request with an overall deadline should pass remaining time to child steps. Once a request misses its deadline, continuing consumes resources for results the caller will never use.

### 14.1. Deadline Propagation

~~~text
request_deadline = ingress_time + allowed_duration

before each operation:
    remaining = request_deadline - now

    if remaining <= 0:
        cancel_or_reject()

    pass remaining to downstream operation
~~~

No layer should tack on a fresh timeout exceeding the root request's deadline.

### 14.2. Queue Deadlines

Jobs can expire before a worker starts them. Workers should check deadlines upon dequeue and discard stale jobs while logging reasons. Do not let expired jobs occupy workers just to return useless results.

### 14.3. Timeout Does Not Mean the Operation Stopped

A caller timeout may stop only the caller's wait. Downstream operations keep running and consuming resources. Cancellation protocols or completion checks are required to free resources safely.

## 15. Priority and Fairness

When capacity cannot serve every request, the system needs rules to choose what gets served.

Classes may include:

- Critical: essential or recovery operations.
- High: important interactive requests.
- Normal: ordinary work.
- Low: batch, analytics, or deferrable tasks.
- Best-effort: work droppable under overload.

### 15.1. Priority Scheduling

Priority scheduling serves higher-priority work first. However, if high-priority traffic arrives continuously, low-priority work can starve.

Starvation can be mitigated via:

- Aging: raising priority as jobs wait longer.
- Reserved capacity: dedicating capacity slices per group.
- Weighted fair queueing.
- Per-tenant fairness.
- Burst caps per priority level.

### 15.2. Fairness Does Not Mean Equal Shares

A tenant paying for a higher tier may hold a larger quota; recovery work may need priority over normal requests. Fairness must be defined per contract: per tenant, per user, per class, or per operation.

A single global FIFO lets one noisy tenant fill the queue ahead of every other tenant.

### 15.3. Avoiding Priority Inversion

A high-priority request may depend on a resource held by a low-priority request. Without appropriate policy, high-priority work still stalls. Bound resource hold durations, avoid long locks, and consider priority inheritance or separate pools where suitable.

## 16. Circuit Breakers

A **circuit breaker** stops a component from repeatedly calling a failing or overly slow dependency. It protects callers from repeating doomed calls and relieves pressure on the dependency.

Conceptual states:

- **Closed:** allows normal calls while monitoring errors.
- **Open:** temporarily rejects calls to the dependency.
- **Half-open:** permits limited probes to check whether the dependency recovered.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: errors / timeouts exceed threshold
    Open --> HalfOpen: wait duration elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
~~~

Circuit breakers differ from general admission control. Admission control decides work entry based on overall system capacity; circuit breakers focus on one dependency's health. Both complement each other.

## 17. Retries and Retry Storms

When requests fail due to overload, callers may retry. If every caller retries immediately, load spikes just when the system is weakest. This is a **retry storm**.

Retries need:

- Exponential backoff.
- Jitter to spread out retry times.
- Maximum attempts.
- Overall deadline.
- Retry budget per tenant or dependency.
- Classification of retryable vs. non-retryable errors.
- Idempotency keys for operations with side effects.

### 17.1. Do Not Retry Every Error

Examples:

- Invalid input: do not retry.
- Authentication/authorization failure: do not retry until credentials/policies change.
- Rate limit: retry only after an appropriate wait.
- Transient network failure: may retry per policy.
- Operation timeout with unknown outcome: inspect state or ensure idempotency before retrying.

### 17.2. Retry Budgets

You can cap the ratio of retries relative to initial requests. Once the retry budget is spent, callers fail rather than amplifying load further.

Retries count as demand. Admission control must factor in retry traffic, not only initial requests.

## 18. Graceful Degradation

**Graceful degradation** reduces non-essential features or quality to keep vital functions running when resources run low.

Examples:

- Returning cached results instead of fresh queries.
- Disabling non-essential recommendations or analytics.
- Lowering image resolution.
- Reducing result counts or search depth.
- Switching to cheaper algorithms.
- Deferring reports or batch jobs.
- Returning core data first and supplemental data later.

### 18.1. Classify Features Upfront

Before overload hits, classify features:

- Mandatory functions.
- Important functions that can accept reduced quality.
- Optional functions that can be disabled.
- Background work that can be deferred.
- Work that can be dropped completely under overload.

Without prior classification, degradation choices during incidents become inconsistent.

### 18.2. Make Degradation Explicit to Callers

If returning stale cache data or partial results, responses should indicate status and limitations if contracts permit. Do not silently return results that violate caller-expected semantics.

## 19. Bulkheads and Resource Pool Isolation

A **bulkhead** partitions resources into separate pools or limits so failure/overload in one group cannot consume capacity of another.

Examples:

- Separate pools for interactive requests vs. batches.
- Separate connection pools for reads vs. writes.
- Dedicated workers for large tenants.
- Separate limits per plugin or workload type.
- Splitting queues by priority.

~~~mermaid
flowchart TD
    A["Incoming work"] --> B["Admission / classification"]
    B --> C["Interactive pool"]
    B --> D["Batch pool"]
    B --> E["Background pool"]
    C --> W1["Interactive workers"]
    D --> W2["Batch workers"]
    E --> W3["Background workers"]
~~~

Bulkheads prevent one workload from exhausting shared resources. Yet creating too many tiny pools can leave capacity idle in one pool while another overflows. Choose boundaries based on workloads and safe sharing.

## 20. Handling Specific Resource Types

Each resource has distinct signals and mitigations. A load-shedding policy watching only CPU will miss many forms of exhaustion.

### 20.1. CPU Saturation

Signals:

- Sustained high CPU utilization.
- Growing run queues.
- Rising request latency.
- Workers having no idle time.
- Per-request processing time growing with load.

Mitigations:

- Bound concurrency.
- Reduce fan-out and background work.
- Prioritize critical requests.
- Cap CPU budgets per request.
- Use caches or cheaper algorithms.
- Scale out capacity if workload is distributable.

Brief high CPU utilization is not necessarily an incident. Evaluate alongside latency, throughput, queues, and CPU throttling.

### 20.2. Memory Pressure

Signals:

- Memory usage near limit.
- Allocation failures.
- Heavy GC or memory reclaim activity.
- Rising page faults or swap activity.
- OOM events or process termination.

Mitigations:

- Cap payload and object sizes.
- Bound request concurrency.
- Bound queues.
- Stream data rather than buffering everything.
- Evict caches under policy.
- Reject heavy requests before allocating.
- Keep memory reserves for cleanup and error responses.

Do not simply raise heap if native memory, shared memory, or another process's memory is driving the pressure.

### 20.3. Thread and Process Exhaustion

Signals:

- Inability to spawn new threads/processes.
- Rising scheduler overhead.
- High context switching.
- Thread pools with many waiting threads.
- Process/thread limits hit.

Mitigations:

- Use bounded worker pools.
- Avoid spawning an unbounded thread per request.
- Use asynchronous I/O or suitable task schedulers.
- Bound in-flight tasks.
- Reap idle workers per policy.

Increasing thread count can worsen things if CPU or memory is already saturated.

### 20.4. File Descriptor, Handle, and Socket Exhaustion

Signals:

- Opening files/sockets fails.
- Connection pools fail to create new connections.
- Handle count climbs steadily.
- Resource leaks over time.

Mitigations:

- Cap connections and handles.
- Set connection timeouts.
- Close resources on all exit paths.
- Use pools with maximum sizes.
- Track handle counts by owner.
- Keep headroom for logs, health checks, and cleanup.

A process can run out of file descriptors even with spare CPU and memory.

### 20.5. Disk Space and Inode Exhaustion

Signals:

- File writes fail.
- Logs fail to write.
- Temporary files accumulate.
- Inodes run out despite free bytes.
- Compaction or checkpoints fail to finish.

Mitigations:

- Per-tenant or per-directory quotas.
- Rotation and retention policies.
- Cap upload/output sizes.
- Clean temporary artifacts by ownership.
- Reserve space for recovery.
- Monitor both free bytes and free inodes.

Do not arbitrarily delete files with unknown owners or files potentially in use by active processes.

### 20.6. Network Bandwidth, Sockets, and Ports

Signals:

- Network throughput hitting limits.
- Growing socket queues.
- Connection timeouts.
- Rising packet loss or retransmissions.
- Ephemeral port or connection tracking exhaustion.

Mitigations:

- Bound outbound concurrency.
- Reuse connections properly.
- Batch requests.
- Cap payloads.
- Apply stream backpressure.
- Use timeouts and retries with jitter.
- Cut fan-out and prevent retry storms.

### 20.7. Database Connections and Query Capacity

Signals:

- Connection pool constantly full.
- Rising query wait times.
- Lock contention.
- Long-lived transactions.
- Database CPU/I/O saturation.

Mitigations:

- Bound query concurrency.
- Size pools to database capacity.
- Set query timeouts.
- Shorten transaction durations.
- Cache or batch where sensible.
- Shed non-essential queries.
- Avoid raising pool sizes without bound.

A larger connection pool does not mean the database can execute more queries.

### 20.8. GPUs and Accelerators

Signals:

- Device memory near full.
- Growing command queues.
- Context or buffer allocation failures.
- Device resets or kernel timeouts.

Mitigations:

- Bound in-flight jobs.
- Reuse buffers carefully.
- Cap input dimensions.
- Fall back to CPU when semantics permit.
- Cancel stale work.
- Monitor device memory and queues separately.

### 20.9. External Quotas

External services may cap requests/second, operations, storage, licenses, or cost.

Mitigations:

- Track remaining quota.
- Rate-limit before calling.
- Cache and batch.
- Prioritize critical operations.
- Trip circuit breakers when quota runs out.
- Reschedule deferrable work.
- Do not keep retrying immediately when providers return quota exceeded.

## 21. Admission Control When Multiple Resources Are Constrained

A single request may simultaneously need memory, a worker slot, and a database connection. Reserving one resource and then blocking for another can hold resources idle or cause application-level deadlocks.

Strategies:

- Estimate and check all resources before admitting.
- Acquire in a consistent global order.
- Bound reservation hold durations.
- Release already-reserved pieces if a later step fails.
- Avoid holding expensive resources while waiting for others.
- Use separate queues for workloads with distinct resource profiles.

### 21.1. Partial Reservations

If all resources cannot be reserved at once, define rules for partial success. Roll back reservations, retry later, or route the request to another queue. Never let a request hold a memory slot indefinitely while waiting on a connection slot.

## 22. Adaptive Concurrency Control

A static concurrency limit is simple to implement yet may fit poorly when latency or capacity shifts.

**Adaptive concurrency control** adjusts concurrent request limits based on system signals:

- Queue waits.
- Request latency.
- Dependency latency.
- Error/timeout rates.
- CPU or memory pressure.
- In-flight request counts.

If latency climbs sharply as concurrency grows, the controller lowers the limit. When stable with spare headroom, it raises it gradually.

### 22.1. Controlled Adjustment

A controller needs:

- Min/max bounds.
- Slower increases than decreases when overload is detected.
- Stable measurement windows.
- Resistance to single transient spikes.
- Avoiding multiple controllers fighting over the same capacity.
- Logging decisions and input signals.

Adaptive control does not replace hard limits. It operates inside hard bounds to locate an optimal operating point.

## 23. Autoscaling Does Not Replace Admission Control

Autoscaling adds workers or instances as demand rises. Yet scaling has lag:

- Detecting load.
- Provisioning machines/containers/processes.
- Loading runtimes and dependencies.
- Warming caches.
- Registering with service discovery.
- Reaching readiness.

During that interval, the system must still survive current load. Admission control, bounded queues, and load shedding protect the service while capacity has not yet scaled.

Autoscaling also fails to help if the bottleneck sits in a database quota, external API, or non-scalable resource.

## 24. Resource Leaks and Quota Leaks

Resource exhaustion can result from high load or unreturned resources.

Examples:

- Unclosed file handles.
- Connections retained after timeouts.
- Unreleased queue reservations.
- Subscriptions retaining objects too long.
- Uncleaned temporary files.
- Retries holding old contexts and buffers.
- Dead workers whose leases have not expired.

Distinguish:

- **Capacity exhaustion:** demand genuinely exceeds capacity.
- **Leak-driven exhaustion:** resources accumulate due to broken lifecycles or cleanup.
- **Quota exhaustion:** policy limits are spent even while physical resources remain.

Adding capacity may temporarily hide leaks without fixing the root cause.

## 25. Error Responses and Contracts on Rejection

When admission control rejects a request, callers need to know whether it is:

- Temporary overload.
- Rate limit.
- Exhausted tenant quota.
- Input exceeding limits.
- Insufficient remaining deadline.
- Unavailable dependency.
- Unsupported operation.

Responses should include:

- Clear error/status class.
- Whether it is retryable.
- Suggested wait time if applicable.
- Request ID for lookup.
- No sensitive internal details.
- No encouragement to retry immediately while overloaded.

In HTTP APIs, some systems use 429 for rate limiting and 503 for service unavailable/overload. These are conventions per protocol and API contract; other systems may use their own statuses or error types.

## 26. Logging, Metrics, and Observability

To detect overload, do not monitor CPU or memory alone. Observe demand, queues, latency, and rejections too.

Useful metrics:

- **Resource utilization:** CPU, memory, disk, network, GPU.
- **Resource saturation:** wait times, queue depth, pool occupancy.
- **Resource errors:** allocation failures, handle exhaustion, quota rejections.
- **Arrival rate:** incoming requests/jobs per second.
- **Completion rate:** completed requests/jobs per second.
- **In-flight count:** active work.
- **Queue wait:** time spent waiting before execution.
- **End-to-end latency:** time from ingress to completion.
- **Rejection rate:** fraction of rejected requests.
- **Shedding rate:** count and class of dropped work.
- **Retry rate:** retried requests and attempts.
- **Deadline misses:** count of expired work.
- **Resource per request:** memory, CPU time, or query count per operation class.

### 26.1. Utilization Alone Is Insufficient

90% CPU can be healthy if throughput is high and latency stays steady. 50% CPU can still accompany overload if a dependency is slow or queues back up at a connection pool.

Evaluate together:

- Demand.
- Capacity.
- Queue waits.
- Saturation.
- Latency.
- Errors/rejections.
- Headroom.

### 26.2. Distinguish Policy Rejections from Crashes

Rising policy rejections can show admission control protecting the service. Rising crashes or allocation failures show policies acted too late or limits broke before rejection.

Categorize causes:

- Rejected by policy.
- Rate limited.
- Queue full.
- Resource allocation failed.
- Dependency unavailable.
- Request expired.
- Worker crashed.

Do not lump everything into a single error counter.

## 27. Testing Overload and Exhaustion

A system tested only at normal load has not proven it can survive overload.

Test types:

- **Load test:** ramp load to expected levels.
- **Stress test:** push past capacity to find breaking points.
- **Spike test:** inject sudden bursts.
- **Soak test:** sustain load long-term to catch leaks and degradation.
- **Recovery test:** drop load after overload and measure recovery time.
- **Fault injection:** simulate memory exhaustion, full disks, lost dependencies, or full queues.

### 27.1. Verify Expected Behavior

During tests, confirm:

- Queues never grow without bound.
- Memory and handles remain within budgets.
- Critical requests still get served.
- Rejected requests receive proper reasons.
- Retries do not amplify overload.
- Workers and connections are released.
- The system recovers once demand falls.
- No accepted work is lost or duplicated contrary to contract.

### 27.2. Test Recovery, Not Just the Overload Point

After load drops, a service can stay slow due to backlogs, cache misses, unrecovered connection pools, or lingering retries. Measure:

- Queue drain time.
- Time for latency to normalize.
- Time for worker/connection pools to recover.
- Count of stale requests discarded.
- Remaining retry counts.
- Whether resources return to baseline.

## 28. System Overload Response Workflow

A general operational sequence:

1. Identify the saturated resource or dependency.
2. Compare arrival rate against completion rate.
3. Check queue depth, queue wait, and deadline misses.
4. Enable or tighten admission control at ingress.
5. Shed stale, low-priority, or high-cost work per policy.
6. Cut retries and fan-out.
7. Preserve capacity for health checks, cleanup, and recovery work.
8. Scale if the bottleneck is scalable and real capacity exists.
9. Monitor queue draining and latency.
10. Relax limits gradually as headroom returns.
11. Perform root-cause analysis: insufficient capacity, leaks, workload shifts, or dependency failures.

Avoid raising every limit simultaneously during an incident. Raising queues, threads, and connections all at once can spread overload across multiple layers.

## 29. Designing Policies to Reject New Work

An admission/load-shedding policy can evaluate:

~~~text
admit(request):
    validate request and identity

    if request exceeds hard input limit:
        reject permanently

    if request deadline already expired:
        reject as expired

    if tenant quota is exhausted:
        reject or defer by tenant policy

    estimate resource cost

    if critical resource headroom is insufficient:
        shed or defer by priority

    if queue is full or estimated wait exceeds deadline:
        reject or shed stale work

    reserve bounded capacity
    accept request
~~~

This is conceptual pseudocode. In real systems, capacity checks and reservations must be synchronized or atomic so concurrent requests do not observe the same free slot and overshoot limits together.

### 29.1. Decisions Must Be Consistent

If multiple instances check a shared quota without coordination, total requests can exceed quota. You may need centralized limiters, partitioned quotas, leases, or appropriately consistent reservations.

Not every limit needs a central coordinator. Choose a model balancing required accuracy, coordination overhead, and tolerable overshoot.

### 29.2. Reserve Capacity for Recovery Itself

Under overload, the system still needs resources to:

- Send rejection responses.
- Write logs and metrics.
- Run health checks.
- Clean up resources.
- Process cancellations.
- Drain queues.
- Restart workers.

If regular requests consume every resource, the system may lose the ability to recover itself. Reserve a slice of capacity or maintain a separate control path for essential operations.

## 30. Common Misconceptions

**"It's only overloaded when CPU or RAM is full."** No. Queues, connection pools, file handles, disks, quotas, or dependencies can bottleneck first.

**"Bigger queues are better so requests aren't rejected."** No. Huge queues hold expired work, consume memory, and drive up latency.

**"Adding threads always boosts throughput."** No. When CPU, memory, or dependencies saturate, extra threads add contention and context switching.

**"Rate limits and concurrency limits are the same."** No. One caps rate over time; the other caps simultaneously active work.

**"A timeout means the request stopped."** No. The caller may stop waiting while the operation keeps running.

**"Retries help the system self-heal."** No. Uncontrolled retries trigger retry storms and overload dependencies further.

**"Autoscaling solves every overload."** No. Scaling lags and cannot solve fixed quotas or non-scalable bottlenecks.

**"Free memory in the process means free capacity."** No. Another resource may be spent, or latency may already exceed deadlines.

**"Rejecting requests signals system failure."** Not necessarily. Controlled rejection protects already-admitted work and keeps the service alive.

**"Load shedding just means dropping random requests."** No. Policies should weigh priority, deadline, tenant, cost, and work value.

**"Circuit breakers replace admission control."** No. Circuit breakers shield against failing dependencies; admission control governs overall intake capacity.

**"Rising resource usage always comes from rising load."** No. It may reflect leaks or incomplete cleanup.

**"Shared capacity splits evenly without fairness policies."** No. Large tenants or workloads can monopolize queues and workers from others.

## 31. Self-Check Questions

**Scenario 1.** CPU is at 40%, yet requests time out because the database connection pool is constantly full. Is the system overloaded?

Yes. The bottleneck sits in the connection pool or database path. CPU utilization does not fully reflect end-to-end capacity.

**Scenario 2.** Arrival rate is 150 jobs/second while workers complete only 100 jobs/second over a long interval. What happens if the queue is unbounded?

The backlog tends to grow, retaining more memory and raising wait times. Eventually the queue or related resources run out.

**Scenario 3.** A request's deadline has expired while sitting in a queue. What should the worker do?

Check the deadline before executing and discard stale jobs per contract. Continuing wastes capacity on results the caller will no longer use.

**Scenario 4.** Why do rate limits not replace concurrency limits?

Rate limits bound requests over a time window, yet long-running requests can accumulate into many concurrent operations. Concurrency limits protect active execution counts.

**Scenario 5.** A service returns overload responses and callers retry immediately. What is the risk?

Synchronized retries drive arrival rates even higher, sparking a retry storm. Callers need backoff, jitter, retry budgets, and deadlines.

**Scenario 6.** One tenant submits heavy batch jobs that slow interactive requests. Which techniques apply?

Per-tenant limits, priority queues, bulkheads, or dedicated pools so batch jobs cannot consume interactive capacity.

**Scenario 7.** A worker process times out on the host. Can the host immediately free a shared buffer?

No, if the worker might still be using the buffer. Require cancellation/completion acknowledgment or safe lifetime guarantees before releasing.

**Scenario 8.** The queue is full, yet an important recovery job must be admitted. What should policy do?

Use priority/reserved capacity or drop low-priority/stale jobs per contract to make room for critical recovery work.

## Summary

Resource exhaustion is a concrete failure mode; saturation and overload can emerge before hitting hard limits. Runtimes must understand demand, capacity, headroom, and the resource cost of each work type. Admission control governs accepting new work; bounded queues and concurrency/rate limits cap waiting and active work; backpressure paces producers; load shedding drops work that no longer fits; priorities, fairness, deadlines, and graceful degradation keep critical capabilities alive.

Under overload, uncontrolled retries, unbounded queues, and blindly raising concurrency typically worsen failures. Systems must monitor utilization alongside saturation, queue waits, arrival/completion rates, rejections, and resource-specific errors. **Timely rejection is part of capacity management: it protects already-admitted work, preserves headroom for cleanup and recovery, and keeps the runtime operational when demand exceeds serving capacity.**
