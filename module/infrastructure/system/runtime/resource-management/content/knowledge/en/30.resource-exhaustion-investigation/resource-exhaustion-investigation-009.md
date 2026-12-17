# Shedding Load, Isolating Failure Sources, and Bounded Recovery

When a runtime runs out of threads, heap, direct memory, sockets, file descriptors, or connection pools, immediately adding capacity rarely solves the cause. If requests are waiting on an already overloaded database, adding workers only adds waiters. If a retry storm is occupying sockets, expanding the connection pool can push load onto the dependency. If containers are near their memory limit, scaling out more replicas can raise total backend load faster than the system can recover.

The right response requires three steps in order: **reduce new incoming work**, **isolate the failure domain generating pressure**, and then **restore load incrementally within bounds**. The goal is to preserve capacity for critical work, protect resources reserved for health checks/observability/control planes, and prevent incidents from cascading from one dependency or tenant across the entire service.

This lesson belongs to module **RUNTIME_RESOURCE_MANAGEMENT**: learn to manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, bound load, track JVM/container metrics, and handle bottlenecks or leaks. The focus is on investigating resource exhaustion, selectively shedding load, isolating failure sources, and re-admitting traffic once evidence confirms stable capacity.

## 1. Objectives When Handling Resource Exhaustion

During an incident, the goal is not merely to make one dashboard number drop. You must simultaneously:

1. Stop the trend of consuming resources faster than they are released.
2. Retain minimum capacity for critical requests and administrative operations.
3. Prevent one dependency, route, tenant, or workload from monopolizing shared resources.
4. Avoid generating extra load through retries, reconnects, cache refreshes, or consumer redelivery.
5. Preserve data integrity and the semantics of in-flight operations.
6. Gather enough evidence to determine the root cause.
7. Recover gradually and prove the system sustains load before fully reopening traffic.

### 1.1. Distinguishing Symptoms and Causes

| Symptom | Possible Causes |
|---|---|
| CPU near 100%, latency rising | CPU-bound work, retry amplification, serialization, GC, or lock contention |
| Heap climbing steadily | Object retention, unbounded caches, accumulating queues/payloads |
| Container memory rising with stable heap | Direct/native memory, thread stacks, page cache, mmap, tmpfs, or kernel memory |
| Thread count rising, requests stalled | Blocking I/O, pool starvation, thread leaks, or retry waits |
| JDBC pending rising | Slow queries, long transactions, connection leaks, or unsuitable pool capacity |
| Open FDs near limit | File/socket leaks, broken log rotation, or connection churn |
| Socket/ephemeral port pressure | Connection churn, unclosed peer sockets, rising TIME_WAIT, or NAT limits |
| Disk full | Log floods, temp files, dumps, spools, or uncleaned growing data |
| Queue age rising | Slow consumers, unavailable downstream, admission exceeding service rate |

A single metric is rarely enough to choose an action. For example, low CPU with request timeouts can mean threads blocking on connections; high CPU with growing queues can mean genuine overload. Always combine request metrics with resource metrics and dependency health.

## 2. Initial Response Playbook

When alerts signal resource exhaustion, run a brief triage loop before altering capacity:

1. Identify affected services, replicas, routes, dependencies, and workloads.
2. Check which resource is approaching its limit: CPU, memory, threads, FDs, sockets, pools, queues, or disk.
3. Compare current usage against configured limits and recent baselines.
4. Check growth rate, remaining time before hitting the limit, and user impact severity.
5. Check in-flight requests, queue age, timeouts, rejections, and work still running after caller timeouts.
6. Determine whether new load comes from normal traffic, bursts, retries, batches, a hot tenant, or a dependency.
7. Pick a load-shedding measure with the smallest scope sufficient to halt the trend.
8. Monitor effects after each change; record timestamp, scope, and outcome.

Do not wait until OOM or FD exhaustion before shedding load. When `memory.high`, queue age, pool pending, or rejections begin climbing persistently, that is already the signal to protect capacity.

### 2.1. Protecting the Control Plane and Observability

Reserve capacity for:

- Health/readiness checks and essential management endpoints.
- Metrics scraping, trace export, and logging pipelines.
- Graceful shutdown and consumer coordination.
- High-priority requests that help the system complete critical work.

If all workers, connections, or CPU are consumed by business workloads, the system can lose the ability to report status, route traffic, or shut down safely. Dedicate separate executors, threads, connection quotas, or admission lanes for control-plane work; do not let health checks depend on the same congested queue.

## 3. Reading Exhaustion Severity Before Choosing Action

Several measurements help separate saturation from leaks:

- **Usage:** quantity/bytes currently used relative to the limit.
- **Rate:** rate of allocation, opening, submission, or consumption per second.
- **Release rate:** rate of completion, closing, reclamation, or resource return.
- **Pending:** work waiting for the resource.
- **Age:** how long items or operations hold the resource.
- **Headroom:** remaining capacity before the limit.

If allocation rate is high while release rate is also high and usage stays flat, the workload may simply be busy. If usage climbs steadily while completion/release lags behind, a backlog or leak may be building.

### 3.1. Little's Law as a Signal

In a stable system, the approximate relationship is:

\[
L=\lambda W
\]

Where \(L\) is the average amount of work in the system, \(\lambda\) is average throughput, and \(W\) is average time spent in the system.

If throughput remains constant while latency rises, in-flight requests/operations generally increase. This explains why a slow downstream can fill thread pools, queues, and connection pools even without an increase in request rate.

Little's Law is meaningful only when measured over the same boundary and a stable interval. Do not take a single snapshot during queue buildup to infer exact capacity.

### 3.2. Computing Headroom and Time to Exhaustion

Given limit \(C\), usage \(U\), and net growth rate \(g\) bytes/second:

\[
H=C-U
\]

\[
T_{exhaust}\approx\frac{H}{g},\quad g>0
\]

For instance, if a cgroup has 600 MiB of headroom remaining and net memory climbs at 30 MiB/second, theoretical time to limit is roughly 20 seconds. This is an instantaneous estimate; reclamation, GC, traffic, and allocation rates can change. When growth rates fluctuate, use both short and long windows to avoid overconfident forecasts.

Do not look only at percentage utilization. A resource with 10% headroom growing very slowly may be less urgent than a resource with 30% headroom growing rapidly.

## 4. Shedding Load at Ingress and Admission

Admission control is the first layer preventing new work from consuming resources. You can limit by:

- Total service concurrency.
- Concurrency per route or operation class.
- Request rate per client/tenant.
- Byte budget per payload or retained buffer.
- Dependency-specific concurrency.
- Queue capacity and maximum wait time.

When resources run low, reduce admission selectively. Prioritize essential flows and reject early workloads that can retry later or consume excessive resources.

### 4.1. Prioritizing by Value and Cost

A policy can classify traffic into:

| Tier | Examples | Action Under Overload |
|---|---|---|
| Critical | In-progress payments, data-preserving operations | Reserve bounded quota; do not abort mid-transaction if unsafe |
| Important | Core business reads/writes | Keep concurrency within budget |
| Deferrable | Reports, exports, batch jobs, reindexing | Pause or route to a bounded queue |
| Optional | Recommendations, enrichment, secondary analytics | Degrade, skip, or serve stale results if semantics allow |
| Excessive/abusive | Bursts exceeding quota, oversized payloads | Rate limit or reject early |

Priority ordering must be defined by business needs. Do not assume writes are always more critical than reads; some systems must preserve read paths for recovery or investigation workflows.

### 4.2. Failing Overload Requests Early

If a request cannot be accepted, return an explicit overload result at the boundary closest to ingress. For HTTP, use appropriate statuses such as 429 for rate limiting or 503 when the service temporarily lacks capacity; choose semantics consistent with API contracts and gateways.

Responses may include `Retry-After` when the system knows a sensible retry window. Never send very short retry times while capacity remains exhausted; that creates a retry storm. Clients need exponential backoff, jitter, and retry budgets.

Do not keep requests queued past their deadline merely to avoid rejections. Queues should have bounds and maximum ages; reject expired tasks before starting them to avoid spending CPU/connections on results that no longer have value.

### 4.3. Limiting by Bytes, Not Just Request Count

One hundred tiny requests and one hundred multi-gigabyte uploads have vastly different costs. For payloads/buffers:

- Set a max request body size.
- Cap total pending retained bytes.
- Apply backpressure when consumers slow down.
- Stream in chunks instead of materializing full payloads.
- Limit concurrent uploads/downloads.
- Free buffers on cancel/reject/complete.

A queue of 100 items can still hold several gigabytes of heap if each item holds a large payload. Track both item count and byte count.

## 5. Isolating Failure Sources by Failure Domain

Never let one load source consume resources belonging to healthy parts of the system. Isolatable boundaries include:

- Dependency: database, cache, search, payment, or external API.
- Operation class: read, write, export, batch, or streaming.
- Tenant/client: a tenant with abnormal traffic or payloads.
- Route: high-CPU/memory endpoints.
- Replica/zone: an instance with a leak or abnormal host/container.
- Resource pool: executors, connection pools, buffer pools, or file workers.

### 5.1. Per-Dependency Bulkheads

Each dependency gets its own in-flight limit and timeout. When Inventory slows down, cap Inventory concurrency and preserve workers/connections for Catalog. If all dependencies share one executor and pool, failures can still spread even with separate retry budgets.

Tools include:

- Dedicated semaphores/bulkheads.
- Dedicated executors and finite-capacity queues.
- Dedicated connection pools with right-sized max sizes.
- Per-dependency timeouts and retry budgets.
- Circuit breakers to fail fast when a dependency is unhealthy.

The sum of separate pool capacities must fit within the process and backend budgets. Splitting into many pools that are each sized too large can push total threads/sockets past limits.

### 5.2. Isolating Tenants and Workloads

A noisy tenant can monopolize shared queues and connection pools. Use per-tenant or per-class quotas to:

- Bound concurrency and request rate.
- Bound payloads/retained bytes.
- Bound batch sizes and active jobs.
- Use dedicated queues or weighted fair queuing.
- Throttle offending tenants while preserving capacity for others.

Do not maintain unbounded limiter state per tenant ID. Use TTLs, capped entry counts, or quota mechanisms with bounded cardinality.

### 5.3. Isolating Faulty Replicas

If only one replica exhibits abnormal growth in threads, FDs, or memory:

1. Compare the same metric across replicas.
2. Check node/container, traffic distribution, and deployed version.
3. Take the replica out of traffic rotation if readiness/liveness and policy allow.
4. Drain in-flight requests within a bounded window.
5. Preserve evidence such as thread dumps, heap/native metrics, FD/socket snapshots, and logs.
6. Restart only after assessing impact and planning safe reintroduction.

Do not drain too many replicas simultaneously; remaining replicas can overload. If the cause is a bug in the deployed release, restarting the same version may merely free resources temporarily before recurring.

## 6. Retries, Reconnects, and Consumer Redelivery Must Not Amplify Incidents

During resource exhaustion, retries often increase load:

- HTTP/database retries generate extra attempts and sockets/connections.
- Synchronized reconnects trigger connection storms.
- Message redelivery generates duplicate work.
- Simultaneous cache misses trigger thundering herds.
- Scheduled jobs may catch up on all missed runs at once.

Countermeasures:

1. Bound retries with per-dependency budgets and max attempts.
2. Use exponential backoff with jitter; honor `Retry-After`.
3. Never retry non-retryable errors or expired requests.
4. Open circuit breakers and bound half-open probes.
5. Avoid overlapping retries while a previous attempt is still running, unless semantics permit.
6. Jitter reconnects and rate-limit connection creation.
7. For queues, apply proper backoff/redelivery policies and dead-letter handling.
8. For cache refreshes, use single-flight or request coalescing for identical keys.

Do not remove retry budgets or raise quotas just to keep requests retrying. When the backend has not recovered, halting retries is part of load shedding.

## 7. Actions by Exhausted Resource Type

Load shedding must match the exhausting resource. A fix for CPU may not help memory or FDs.

### 7.1. CPU Saturation

Symptoms:

- High process/container CPU or rising CPU throttling.
- Rising runnable threads and queues.
- Rising request latency/p95/p99.
- CPU profiles show hot paths burning cycles.

Actions:

- Pause or reduce concurrency of batches, exports, reindexing, and background jobs.
- Reduce admission on CPU-heavy routes.
- Curb retries and duplicate computation.
- Cache/coalesce repeated work where correctness allows.
- Use time-bounded CPU profiling/JFR to identify hot paths.
- Inspect GC CPU, lock contention, serialization, and regex/crypto workloads.

Do not raise worker counts when CPU is already saturated. If a container is throttled by CPU quota, adding threads usually worsens context switching and queuing. Scaling out helps only when real CPU capacity exists and downstream dependencies can handle the load.

### 7.2. Heap Pressure

Symptoms:

- Post-GC heap occupancy climbs across cycles.
- High allocation rate, rising GC frequency/pauses.
- Growing old generation or retained objects.
- Queues/caches/payloads retaining many objects.

Actions:

- Reduce admission for large payloads and allocation-heavy requests.
- Cap queue length, cache size, batch size, and response aggregation.
- Switch to streaming or chunked processing.
- Pause non-essential workloads.
- Capture a heap dump when sufficient disk exists and pause/storage costs are assessed.
- Inspect dominators/retained sizes after stabilization or on an investigation replica.

Do not raise Xmx beyond the container budget. If a heap dump is needed, remember the file can approach heap size, fill disk, and cause major pauses. Never trigger simultaneous heap dumps across all replicas.

### 7.3. Off-Heap/Direct/Native Memory

Symptoms:

- Container memory climbs while heap stays relatively flat.
- Direct buffer count/capacity/used grows.
- NMT native categories or RSS/PSS grow.
- Native allocators or libraries retain memory.

Actions:

- Cap direct buffers and total retained bytes.
- Reduce concurrent network/file operations.
- Audit buffer retain/release and reference-counting ownership.
- Limit mapping windows and number of file mappings.
- Pause workloads creating large native allocations.
- Use NMT, process mappings, and cgroup metrics to classify growth.

Do not conclude a memory leak solely from rising RSS; page cache/mmap may be responsible. Do not use `System.gc()` as a default recovery mechanism for native/direct memory.

### 7.4. Thread Exhaustion

Symptoms:

- Thread count approaches process/container limits.
- Many threads WAITING/BLOCKED or stuck in I/O.
- High executor active counts and queues.
- Thread creation failures or unscheduled requests.

Actions:

- Reduce admission and concurrency of blocking workloads.
- Inspect thread dumps to group identical stack traces.
- Locate lock contention, pool starvation, and blocking calls without timeouts.
- Stop producers submitting tasks faster than consumers.
- Use bounded executors/queues and cap thread creation.
- Verify interrupts/cancellation and resource cleanup.

Do not raise max threads or blindly switch everything to virtual threads without checking carrier pinning, native calls, socket/DB limits, and downstream concurrency. Virtual threads do not give the backend extra connections or CPU.

### 7.5. File Descriptor and Socket Exhaustion

Symptoms:

- Open FDs near RLIMIT_NOFILE.
- `Too many open files` errors.
- Rising socket states, connect/accept failures.
- Exhausted ephemeral ports or NAT tables.

Actions:

- Stop or throttle clients causing connection churn.
- Classify FDs by type: sockets, files, pipes, logs, and temp files.
- Identify owners of long-lived FDs and inspect close lifecycles.
- Reduce connection creation rate; reuse pools where appropriate.
- Enforce connect/read timeouts and cap pending connects.
- Drain sockets/connections per protocol policy.

Do not raise ulimit or tweak kernel TCP settings on intuition. If there is a leak, a higher limit merely delays exhaustion. Do not kill processes or force-close sockets without understanding transaction/data semantics.

### 7.6. Connection Pool Exhaustion

Symptoms:

- Active connections hit max.
- Pending borrowers and acquire timeouts rise.
- Query/transaction durations lengthen.
- Connections fail to return to idle.

Actions:

- Reduce concurrency to the dependency.
- Pause batch/reporting jobs sharing the same pool.
- Check for connection leaks, long open transactions, and slow queries.
- Enforce acquire and query timeouts.
- Protect connection quotas for critical flows.
- Open circuits if the dependency is failing or lacks capacity.

Do not raise pool max if the database has already hit CPU, lock, IOPS, or connection limits. A larger pool can worsen database degradation.

### 7.7. Queue and Buffer Exhaustion

Symptoms:

- Queue depth/oldest age rises.
- Retained bytes grow.
- Consumer throughput lags behind producer rate.
- Rising rejections or deadline expirations.

Actions:

- Throttle producer/admission rates.
- Pause or throttle consumers to match downstream capacity.
- Bound queues by item count, bytes, and age.
- Drop tasks past their deadlines before execution.
- Coalesce duplicate tasks or deduplicate messages.
- Preserve ack/commit semantics; ack only after data is processed or durably stored per contract.

Do not increase queue sizes to mask a throughput deficit. Larger queues typically turn overload into memory growth and longer latency.

### 7.8. Disk Exhaustion

Symptoms:

- Filesystem nearly full or inodes exhausted.
- Logs/temp/spools growing rapidly.
- Dumps or exports holding substantial disk space.
- Write failures stalling requests or queues.

Actions:

- Stop log floods or jobs generating large files.
- Check space and inodes per filesystem/mount.
- Identify which application owns the files and their retention policy.
- Rotate/compress/delete temp files only after the owner confirms they are no longer in use.
- Pause dumps/exports and cap output sizes.
- Reserve sufficient disk for logs, journals, metadata, and recovery operations.

Do not delete open files or unverified data files. Unlinking an open file may not reclaim disk until handles close; check deleted-open files when disk usage fails to drop.

## 8. Isolating Dependencies with Circuit Breakers and Bulkheads

When a dependency degrades:

1. Cap concurrency and queues dedicated to that dependency.
2. Stop retries when budgets deplete or breakers open.
3. Fail fast new requests relying on that dependency.
4. Use fallbacks/caches/stale results if semantics permit.
5. Preserve capacity for other dependencies and health/control-plane traffic.
6. Allow only a small number of probes when half-open.

Circuit breakers stop hammering high-error dependencies. Bulkheads cap occupied resources. Retry budgets cap extra attempts. These three mechanisms complement each other; they do not replace admission control.

### 8.1. Fallbacks Must Have Their Own Budget

Fallbacks can also consume resources:

- Cache fallbacks can trigger cache stampedes.
- Stale reads can inflate cache memory.
- Local computation can raise CPU.
- A secondary database can get flooded with all traffic.
- Queuing deferred work can grow retained bytes.

Set quotas, TTLs, concurrency, and byte budgets for fallbacks. Never redirect unbounded load from dependency A onto dependency B.

### 8.2. Graceful Degradation

Reduce secondary features to preserve core functionality:

- Skip optional enrichment/recommendations.
- Return time-bounded cached/stale data clearly marked with freshness semantics.
- Disable non-urgent reports/exports/batches.
- Reduce response fields or page sizes.
- Restrict large uploads/streams.
- Return clear errors for operations that cannot execute safely.

Never return stale data for workflows requiring strict consistency. Fallbacks must be defined in contracts, not improvised in ways that violate business semantics.

## 9. Bounded Recovery

Once usage drops, do not reopen full traffic immediately. Capacity may not yet be stable; cold caches, empty connection pools, GC backlogs, or client retries can trigger a fresh load wave.

A recovery workflow:

1. Confirm resource usage trends have stabilized or fallen.
2. Confirm queue age and pending borrowers are draining.
3. Confirm dependency health via health signals and bounded probes.
4. Reopen a small traffic slice or step up admission/concurrency by one increment.
5. Observe latency, error rate, queues, pools, CPU, and memory over a sufficient window.
6. If metrics remain stable, increase by another increment.
7. If any resource climbs rapidly or SLO degrades, stop ramping and step back to the previous level.
8. Re-enable batch/consumer/optional workloads last.
9. Confirm backlogs drain at a rate not exceeding downstream capacity.
10. Keep enhanced alerts and guardrails active during the post-recovery phase.

### 9.1. Stepwise Load Ramping

An illustrative ramp plan:

| Stage | Admission | Transition Criteria |
|---|---|---|
| Stabilize | Keep critical traffic only | No net resource growth, error rate declining |
| Probe | Small probe volume | Stable dependency responses, no growing pending |
| Canary | Small fraction of normal traffic | Latency, queues, and resources within guardrails |
| Ramp | Stepwise measured increases | Each step stable across the observation window |
| Restore | Reopen remaining workloads | Backlogs, pools, memory, and SLOs stable |

Exact percentages must rely on capacity tests and incident severity; no single ramp schedule fits all systems. Hold each step long enough to observe tail latency, GC, connection reuse, and queue draining.

### 9.2. Do Not Drain Backlogs All at Once

Consumer restarts or dependency recovery can cause entire queues to be processed simultaneously. Use:

- Consumer concurrency caps.
- Per-dependency rate limits.
- Jitter for scheduled/batch jobs.
- Queue age and deadline expiration.
- Retry budgets and deduplication.
- Drain rates not exceeding backend service rates.

If backlogs have passed deadlines or lost value, apply expiration/quarantine per business policy rather than processing unconditionally.

### 9.3. Monitoring After Each Ramp Step

Required guardrails:

- CPU usage and throttling.
- Post-GC heap, allocation rate, and GC pauses.
- Container memory current/max and OOM/high events.
- Thread counts, runnable/blocked threads, and executor queues.
- FDs/sockets and connection pool pending counts.
- Request p95/p99, timeouts, rejections, and retry ratios.
- Queue oldest age, retained bytes, and consumer lag.
- Dependency latency/error rate and circuit state.

If metrics start degrading, halt ramping immediately. Never wait for hard limits or critical alerts before rolling back admission.

## 10. When to Restart or Scale Out?

Restarting can free resources held inside a process, but also erases part of the evidence and can trigger a reconnect storm. Restart only when:

- A specific replica is confirmed anomalous or unrecoverable in place.
- In-flight requests have been drained or loss is accepted per policy.
- Sufficient diagnostics have been saved.
- Remaining replicas have capacity to absorb traffic.
- Restart rates are capped and a warm-up plan is in place.

Scaling out helps when the bottleneck is a per-replica distributable resource and the backend still has capacity. Do not scale out to cure:

- Exhausted database connection limits.
- Shared downstream overload.
- Global quotas or rate limits.
- Shared filesystem/disk bottlenecks.
- Retry storms.
- Memory leaks recurring on every replica.

Before scaling, calculate the new total downstream concurrency. If each replica has pool max 40 and you scale from 5 to 10 replicas, potential database connections double from 200 to 400. The backend can overload further even while per-container CPU drops.

## 11. Coordinating Incidents and Logging Changes

During prolonged incidents, assign clear roles:

- **Incident lead:** decides severity, priorities, and sequence of actions.
- **Service owner:** understands request, queue, pool, and dependency semantics.
- **Runtime/platform owner:** monitors JVM, cgroups, OS, and container limits.
- **Communicator:** updates status and impact for stakeholders.

Record every change:

| Field | Content |
|---|---|
| Time | Timestamp and timezone |
| Scope | Service, replica, route, tenant, dependency |
| Signal | Metrics/logs/traces driving the decision |
| Action | Admission, pause, breaker, drain, restart, or ramp |
| Expectation | Which metric should drop/stabilize |
| Result | Observations after the change |
| Rollback | Conditions to revert to prior configuration |

Change only one related group of variables at a time if conditions permit. Raising pools, lowering timeouts, scaling out, and restarting all at once makes it hard to know which measure helped or caused side effects.

## 12. Post-Stabilization Investigation Workflow

Once pressure eases, find the root cause rather than stopping at load shedding:

1. Build a timeline from deployments, traffic shifts, dependency incidents, and resource metrics.
2. Identify the first resource that deviated from baseline, not just the last resource exhausted.
3. Distinguish leaks, bursts, overload, capacity mismatches, and external failures.
4. Identify the top contributing workload/route/tenant/dependency.
5. Audit allocation/release lifecycles, timeouts, and cancellations.
6. Check whether retries, queues, caches, or fallbacks amplified load.
7. Review capacity limits across JVM, containers, OS, and backends.
8. Identify missing or delayed guardrails and alerts.
9. Propose code/config fixes, quotas, observability, and runbooks.
10. Build load/fault tests reproducing the failure mode and validating preventive measures.

### 12.1. Classifying Root Causes

| Category | Signs | Long-Term Fix |
|---|---|---|
| Leak | Usage climbs across cycles without rising load | Fix ownership/close/release, bounded caches |
| Burst | Sudden load spike followed by natural drop | Admission control, rate limits, queue bounds |
| Overload | Sustained arrival rate exceeds service rate | Capacity planning, load shedding, backpressure |
| Dependency failure | Downstream latency/errors rise before exhaustion | Bulkheads, breakers, timeouts, fallbacks |
| Configuration mismatch | Pools/threads/heap mis-sized for container/backend | Recalculate budgets and limits |
| Retry amplification | Attempt rate grows faster than logical request rate | Retry budgets, jitter, single retry owner |
| Unbounded data | Queues/caches/buffers retain unbounded data | Item/byte/age caps and eviction |
| Host/container pressure | Cgroup/OS limits hit despite normal process metrics | Container sizing, node capacity, kernel limits |

## 13. Scenario Example: Slow Database Exhausts Threads and Connections

Suppose request rate stays flat while database latency rises from 50 ms to 2 seconds:

1. Requests hold JDBC connections longer.
2. Active connections hit pool max.
3. New requests queue on the pool; workers remain held in waiting state.
4. Queues and in-flight requests grow.
5. Deadlines expire, callers return timeouts, yet old queries may still run.
6. Retries spawn new queries, adding database load and connection pressure.

Response:

- Reduce admission on database-dependent routes.
- Pause batch/reporting sharing the same database.
- Limit retries and open circuits when needed.
- Inspect queries, transactions, and connection releases.
- Reserve quotas for critical operations.
- Verify cancellation actually stops queries and returns connections.
- When the database recovers, run small probes and ramp concurrency in steps.

Do not raise JDBC pool max while the database is already slow and near its connection limit. Raising pool size can increase concurrent queries and prolong the incident.

## 14. Scenario Example: Growing Memory from Queues and Payloads

Suppose consumers process 500 messages/second while producers send 900 messages/second. Each message holds 256 KiB on average:

\[
\text{backlog growth}=400\ \text{message/s}
\]

\[
\text{retained growth}\approx400\times256\ \text{KiB}=100\ \text{MiB/s}
\]

That is before accounting for object overhead, decoded payloads, retry metadata, and buffer copies. Heap can grow rapidly even when individual messages are small.

Response:

- Throttle producers or pause non-urgent sources.
- Enforce queue caps by both item count and retained bytes.
- Shrink per-item footprint via streaming/chunking if the protocol supports it.
- Reject or expire messages past their deadline.
- Raise consumer concurrency only if downstream and CPU still have capacity.
- Monitor post-GC heap, queue age, and consumer lag while ramping.

Do not expand queue capacity to "avoid losing messages". Use durable brokers, acknowledgments, and proper retry policies rather than holding unbounded backlogs in heap.

## 15. Load Shedding, Isolation, and Recovery Checklist

### At Incident Start

- Identify the exhausting resource and effective limit.
- Measure usage, allocation/release rates, pending counts, age, and headroom.
- Identify the route, tenant, dependency, workload, or replica creating pressure.
- Protect health, metrics, and control-plane capacity.
- Pick a narrow-scope, rollback-safe load-shedding measure.

### During Load Shedding and Isolation

- Admission/concurrency/byte budgets are bounded.
- Queues are capped by items, bytes, and age.
- Batch/optional workloads are paused when needed.
- Bulkheads and connection quotas are separated per dependency.
- Tenant fairness prevents one source from monopolizing capacity.
- Retries/reconnects/redelivery have budgets, backoff, and jitter.
- Circuit breakers/fallbacks have independent budgets.
- Workers, pools, or queues are not enlarged before identifying the bottleneck.

### During Recovery

- Dependencies are probed with low concurrency.
- Queue/backlog drain rate does not exceed service rate.
- Traffic opens stepwise with sufficient observation at each step.
- CPU, heap, native memory, threads, FDs, sockets, pools, and queues retain headroom.
- Timeouts, rejections, retry ratios, and SLOs return to baseline.
- Rollback conditions are defined for each ramp step.
- Restarts/scale-outs are executed safely without causing reconnect storms.

### Post-Incident

- Timeline and root cause documented.
- Evidence exists for the first resource that lost headroom.
- Ownership, boundedness, timeouts, or admission policies fixed.
- Missing metrics/alerts/runbooks added.
- Load/fault tests reproduce and verify the new safeguards.

Selective load shedding prevents new work from continuing to consume resources; bulkheads and quotas isolate failure domains; stepwise recovery prevents backlogs, retries, and reconnects from triggering a second overload wave. Reopen full workloads only when resource usage, queue age, dependency health, and user-facing SLOs all show the system has stabilized.
