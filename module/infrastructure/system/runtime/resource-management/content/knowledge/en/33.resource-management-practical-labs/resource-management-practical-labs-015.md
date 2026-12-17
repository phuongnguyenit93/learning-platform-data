# Capstone Assessment with Budget Report and Resource Reclamation Evidence

The capstone assessment requires demonstrating two capabilities in a single technical report: designing a safe resource budget for a service under rising load, and proving that resources are released or return to a stable state once work completes. A pool configuration table or a single dashboard screenshot is insufficient to prove capacity or cleanup. The report must connect assumptions, calculations, load scenarios, observed metrics, lifecycle behavior, and post-drain verification results.

Within **RUNTIME_RESOURCE_MANAGEMENT**, the assessment spans CPU, heap and off-heap memory, threads, file descriptors, sockets, connection pools, queues, buffers, and downstream resources. You submit a reproducible report containing timestamped evidence, per-instance/fleet calculations, shared dependency limits, and before/during/after cleanup results. Figures in the lesson's examples are hypothetical data illustrating the reasoning; your final report must use measurements from your assigned environment.

## Assessment Objectives

After this lab, you will be able to:

- Build a resource inventory and identify owners/lifecycles for each resource type.
- Distinguish per-instance budgets, fleet budgets, node/zone budgets, and shared downstream budgets.
- Calculate peak serving instances and processes still holding resources during rollouts/drains.
- Calculate sustainable capacity based on goodput, SLOs, and headroom.
- Convert request rates into downstream rates/concurrency using fan-out and resource hold times.
- Allocate CPU, memory, thread, FD, socket, connection, queue, and pending-byte budgets.
- Design a test matrix covering baseline, ramp, peak, soak, failure, and cleanup.
- Collect evidence via JVM metrics, OS/container metrics, pool metrics, and lifecycle logs.
- Prove resources closed/released or returned to a valid plateau after load stopped.
- Distinguish leaks from bounded pools/caches retaining resources for reuse.
- Write evidence-backed conclusions, residual risks, and operational recommendations.

## 1. Prompt and Scope

You are responsible for a capacity review of a containerized Java service. The service receives HTTP requests, accesses a database, calls a remote API, runs background tasks, and coordinates work with executors/queues. The service can scale via HPA and deploys with rolling updates.

You must submit a capstone report to the operations team. The report must answer:

1. How many requests/second can one replica sustain while still meeting SLOs?
2. During scale-out and rollouts, how many total resources can the fleet retain?
3. How much request rate, concurrency, connections, and byte throughput can shared dependencies sustain?
4. Which limit determines the service's final operating capacity?
5. When load ends, how are requests/tasks, threads, FDs, sockets, connection leases, queues, and buffers released?
6. What evidence demonstrates the system cleaned up properly and does not keep accumulating resources?
7. Which limits or assumptions remain unverified?

### 1.1. Required Scope

| Category | Items to Assess |
|---|---|
| CPU | Requests/limits, usage, throttling, runnable work, goodput |
| Heap | Used/committed/max, allocation, GC, and retained objects |
| Native/off-heap | Direct/mapped buffers, NMT, RSS, and cgroup memory |
| Threads | Platform/virtual threads, executors, blocked workers, shutdown |
| File descriptors | Open FDs, `RLIMIT_NOFILE`, files/pipes/sockets |
| Sockets | TCP states, connection churn, timeouts, and close lifecycles |
| Connection pools | Active/idle/pending, acquire waits, max size, leases |
| Queues/buffers | Queue counts, pending bytes, direct buffers/allocators |
| Downstream | Database/API/broker quotas, fan-out, rates, and concurrency |
| Cleanup | Drain, cancellation, close/release, plateaus, and recovery |

Not every service uses every resource type. If a category does not exist in your architecture, state why along with confirming evidence; never enter 0 without measuring.

### 1.2. Assessment Rules

- Every number must include units, timestamps, measurement scope, and data source.
- Distinguish configured limits, measured peaks, safe budgets, and current usage.
- Never infer successful cleanup merely from a request returning a response or a `Future` being cancelled.
- Never infer a leak merely because RSS or pooled memory did not drop immediately.
- Every calculation must state assumptions for fan-out, concurrency, hold times, and replica counts.
- Illustrative figures from this guide must never be copied as real measurements.
- Where metrics or permissions are missing, state the gap and its impact on conclusions.

## 2. Workload and Deployment Scenario

To keep reports comparable across teams, use the following workload profile as a baseline template. Parameters may change when the real assignment requires it, provided changes are documented.

| Property | Baseline Value |
|---|---|
| Runtime | Containerized Java service |
| Ingress | HTTP request/response |
| Dependency A | Database via JDBC connection pool |
| Dependency B | Remote HTTP API via reusable client |
| Background work | Executor and bounded queue |
| Memory | Heap and direct/native allocations |
| Deployment | Kubernetes Deployment + HPA |
| Rollout | Rolling update with `maxSurge` |
| Lifecycle | Readiness drain, `SIGTERM`, graceful shutdown |

### 2.1. Workload Mix

Define a reproducible mix, for example:

| Operation | Share | DB calls/request | HTTP calls/request | Characteristics |
|---|---:|---:|---:|---|
| Read | 60% | 1.0 | 0.2 | Small payload, cache hit/miss |
| Write | 25% | 1.5 | 0.4 | Transactions and validation |
| Aggregate | 10% | 2.0 | 1.0 | Parallel fan-out |
| Export | 5% | 1.0 | 0.5 | Streaming and large payloads |

Ratios and fan-out are examples. In real testing, use an agreed request mix and version the dataset/scenario.

### 2.2. Deployment Profile

Record:

- Minimum and maximum replicas.
- Ready replicas before the test.
- `maxSurge` and `maxUnavailable`.
- Termination grace period and `preStop` behavior.
- Node/zone placement and topology spread.
- Whether sidecars/agents consume resources.
- Workers, CronJobs, or migration jobs sharing dependencies.

Distinguish three quantities:

- `N_serving`: replicas capable of receiving new traffic.
- `N_resource`: live processes still holding resources, including `Terminating` Pods.
- `N_available`: replicas remaining available under node/zone failure scenarios.

Never use a single replica number for both throughput and resource budgets.

## 3. Evidence and Reproducibility

### 3.1. Evidence IDs

Each measurement needs a unique evidence ID, for example:

| Evidence ID | Contents |
|---|---|
| `E-ENV-01` | Runtime, JVM flags, container limits, node |
| `E-WORK-01` | Workload mix, payloads, and load generator config |
| `E-BASE-01` | Pre-load baseline |
| `E-PEAK-01` | Metrics during steady peak |
| `E-SCALE-01` | HPA max and rollout overlap |
| `E-CLEAN-01` | Snapshot right after drain/cancel/close |
| `E-IDLE-01` | Snapshot after idle/eviction window |
| `E-REC-01` | Restart/recovery or post-cleanup soak results |

Evidence IDs appear in the report, dashboard exports, log excerpts, and attachments. Never use un-timestamped screenshots or screenshots lacking instance identity as sole evidence.

### 3.2. Required Metadata

Every piece of evidence must record:

- Start/end timestamps and timezone.
- Environment, namespace, service/version, and test run ID.
- Pod/container, node, PID, or process start time where applicable.
- JVM version/flags and container requests/limits.
- Workload rate, concurrency, payload profile, and duration.
- Tool/metric/query/command used.
- Units, aggregation window, and calculation method.
- Pre-capture conditions: warm-up, traffic, drain, GC, or idle.

### 3.3. Preserving Raw Data

Archive raw metrics/histograms and policy-filtered logs. Dashboard screenshots are only visual summaries; reports should attach verifiable CSV/JSON exports or query outputs where allowed.

Never alter raw values to make charts prettier. If data is aggregated or transformed, specify the query, buckets, sampling interval, and transformation.

### 3.4. Data Protection

Redact credentials, tokens, PII, connection strings, and sensitive payloads. Thread dumps, heap dumps, JFR files, and logs can contain production data; store them in approved locations, restrict access, and enforce appropriate retention.

## 4. Inventory and Ownership Matrix

Before calculating capacity, list every resource with its owner, allocation site, and release condition.

| Resource | Owner/Component | Allocation | Release/Cleanup | Evidence |
|---|---|---|---|---|
| Request context | HTTP server/framework | Request received | Response complete/cancel | In-flight count |
| JDBC connection | DataSource/pool | Lease acquired | Connection handle closed | Active/idle/pending |
| HTTP connection | HTTP client pool | Connect/reuse | Pool eviction/client close | Per-route pool metrics |
| Files/streams | Application/channel | Open | `close`/`try-with-resources` | FD inventory |
| Worker threads | Executor | Submit/execute | Task end/shutdown | Thread dump/count |
| Queue slots | Executor/application queue | Enqueue | Dequeue/drop/cancel | Queue depth |
| Direct buffers | JDK/framework allocator | Allocate/retain | Cleaner or release API | Buffer/allocator metrics |
| Sockets | Client/server transport | Connect/accept | Close/cancel | `ss` + pool metrics |
| Scheduled tasks | Scheduler | Schedule | Cancel/shutdown | Scheduler queue |
| Permits/leases | Limiter/coordinator | Acquire | Release/expiry/recovery | Active permit metrics |

When ownership transfers between components, clearly document the transfer point and which party owns cleanup. Any resource without a clear owner is a risk to document in the report.

### 4.1. Lifecycle States

For each resource, describe its applicable states:

1. Not allocated.
2. Allocated/acquired.
3. In use/owned.
4. Returned/released/closed.
5. Reusable in pool or reclaimed.
6. Expired/evicted.

For pooled resources, release typically returns the resource to the pool rather than closing sockets/native memory immediately. The report must distinguish returned-to-pool from physically closed/reclaimed.

## 5. Per-Instance and Fleet Budget Model

### 5.1. Per-Instance Capacity

Measure a replica's sustainable capacity using goodput while p95/p99, error rate, CPU, memory, queues, and dependency waits stay within SLOs. Never use instantaneous throughput at saturation as capacity.

\[
C_{\text{instance,safe}} =
C_{\text{instance,measured}} \times (1-h)
\]

`h` is headroom chosen based on workload variance, bursts, tail latency, GC, and autoscaling lag.

### 5.2. Peak Serving Replicas

An illustrative model:

\[
N_{\text{serving peak}} =
N_{\text{HPA max}} + N_{\text{surge Ready}}
\]

Count surge replicas toward throughput only once they are Ready and able to take traffic. `Terminating` Pods must not be counted as capacity accepting new requests.

### 5.3. Resource-Holding Processes

\[
N_{\text{resource peak}} =
N_{\text{serving peak}} +
N_{\text{terminating overlap}} +
N_{\text{other concurrent workers}}
\]

Use `N_resource` to calculate connection pools, threads, FDs, memory, buffers, and leases that may still be held during drain/rollout.

### 5.4. Local Fleet Capacity

\[
C_{\text{fleet,local}} =
N_{\text{serving peak}} \times C_{\text{instance,safe}}
\]

This assumes replicas carry balanced workloads. If traffic skew or zonal placement causes uneven replicas, calculate capacity per group or zone.

### 5.5. Count and Byte Budgets

For resource counts:

\[
R_{\text{fleet}} =
N_{\text{resource peak}} \times R_{\text{per process}}
+ R_{\text{background}}
\]

Here `R_background` covers only fixed resources or external workloads not already counted in `N_resource`; never double-count workers/processes already included in `N_resource`.

For memory/bytes, sum by ownership region and avoid double-counting metrics with overlapping accounting. Never sum RSS, heap used, and direct memory as three independent regions if metrics already include one another.

## 6. Calculating Shared Downstream Budgets

### 6.1. Fan-Out

For dependency `j`, let `f_j` be the average calls to that dependency per service request:

\[
\lambda_j = \lambda_{\text{service}} \times f_j
\]

Include retries, hedges, cache misses, fallbacks, and background jobs. If fan-out varies by endpoint/tenant, report per class rather than relying solely on a fleet average.

### 6.2. Rate Budget

If the dependency grants `R_j` calls/second:

\[
\lambda_{\text{service}} \le \frac{R_j}{f_j}
\]

### 6.3. Concurrency Budget

By Little's Law, if each call holds the resource for an average of `W_j` seconds and the dependency budget is `K_j`:

\[
L_j = \lambda_{\text{service}} \times f_j \times W_j
\]

\[
\lambda_{\text{service}} \le
\frac{K_j}{f_j \times W_j}
\]

`W_j` must be the resource hold time at the dependency—do not blindly plug in end-to-end request latency if that time also includes queue wait or pool acquisition.

### 6.4. Connection and Byte Budgets

Connection caps, concurrent stream caps, and request concurrency are distinct quantities. HTTP/2 can multiplex many streams over one TCP connection; idle connections still consume backend connection budgets.

If the dependency limits `B_j` bytes/second and each request transfers `b_j` bytes:

\[
\lambda_{\text{service}} \le \frac{B_j}{b_j}
\]

With payload skew, calculate p95/p99/hard max and streaming pending bytes; averages alone can mask large bursts.

### 6.5. Global Safe Budget

\[
B_{\text{service}} =
B_{\text{hard}} -
B_{\text{other callers}} -
B_{\text{reserve}}
\]

Reserves cover administration, monitoring, migrations, recovery, failover, and measurement error. A single service must never claim 100% of a dependency's hard capacity.

### 6.6. Final Capacity

Convert all constraints into the same unit of service request rate:

\[
C_{\text{service,safe}} =
\min(C_{\text{fleet,local}}, C_{\text{DB}}, C_{\text{HTTP}},
C_{\text{broker}}, C_{\text{bytes}}, \ldots)
\]

If two constraints have different units, keep them separate and verify both simultaneously rather than comparing quantities of mismatched units directly.

## 7. Resource Budgets Required in the Report

| Category | Per-Instance Evidence | Fleet/Shared Evidence | Budget Conclusion Needed |
|---|---|---|---|
| CPU | Usage, throttling, request/limit | Node allocatable, total requests/usage | Safe CPU demand |
| Heap | Used/committed/max, post-GC | Total heap and replica peaks | Heap headroom |
| Native | Direct/mapped, NMT, RSS | Total container working set | Native/container margin |
| Threads | Platform/virtual, pool active | Total threads/PIDs/node | Thread/stack budget |
| FD | Open FDs, soft/hard limits | Node `file-nr`/`file-max` | FD headroom |
| Sockets | TCP states, connection churn | NAT/conntrack/remote caps | Socket budget |
| DB pool | Active/idle/pending/acquire wait | Total connections across all callers | DB connection quota |
| HTTP pool | Per-host/total active | Remote concurrency/rate | API quota |
| Queues | Depth, oldest age, pending bytes | Total pending work/bytes | Backpressure limit |
| Buffers | Direct count/bytes/allocator | Total bytes across peak processes | Buffer budget |

Every row must list metric sources, baseline, peak, configured limit, safe budget, and conclusion. If a row could not be measured, record `NOT MEASURED` alongside the risk; never mark `PASS` arbitrarily.

## 8. Mandatory Test Matrix

### 8.1. Baseline

Run the service after startup/warm-up under low load or idle. Record process identity, resource metrics, pool sizes, queues, heap/GC, and downstream state.

### 8.2. Ramp and Steady Load

Step up offered load, holding each step long enough for latency/resources to stabilize. Locate the saturation knee and sustainable operating point.

### 8.3. Peak/Fleet

Drive HPA to `maxReplicas`; check aggregate pools, threads, memory, FDs, queues, and downstream calls. Run a rollout at `maxSurge` to measure overlap.

### 8.4. Spike

Ramp load sharply to evaluate bursts, admission, queue bounds, pool acquires, and retry amplification. Confirm the system rejects/applies backpressure before exhausting resources.

### 8.5. Soak

Hold workload near the operating limit long enough to detect leaks, pool growth, direct memory creep, FD/thread growth, and queue drift.

### 8.6. Failure/Degradation

Simulate one or more scenarios:

- Database latency spike or failover.
- Remote API slowness, timeouts, or 429/5xx responses.
- A Pod crashing while holding connections/permits.
- Loss of a node/zone.
- Limiter/coordinator losing connectivity.
- Consumer cancelled mid-message.

### 8.7. Cleanup/Recovery

Stop the load generator, close admission, drain in-flight work, cancel remaining tasks, shut down executors, and close clients/pools. Take snapshots immediately after cleanup and after an idle/eviction window. If needed, run a restart per test procedure and verify recovery and zero duplicate side effects.

| Run | Goal | Key Snapshots |
|---|---|---|
| T0 | Baseline | `E-BASE` |
| T1 | Steady per-instance | CPU/heap/pool/latency |
| T2 | Fleet peak | `N_serving`, `N_resource`, downstream aggregate |
| T3 | Spike/failure | Rejections, timeouts, queues, recovery |
| T4 | Immediately after cleanup | Active tasks/leases/FDs/sockets/buffers |
| T5 | Idle/eviction plateau | Pool, memory, FD, and thread trends |
| T6 | Soak/restart verification | Drift, duplicate side effects, recovery |

## 9. CPU and Compute Cleanup Evidence

CPU cannot be "closed" like a socket; you must prove background work stopped and CPU returned to an appropriate baseline.

Collect:

- Container CPU usage and throttled time.
- Process CPU time.
- Runnable thread count and executor active count.
- Load generator offered rate and service goodput.
- CPU profiles or flame graphs if hotspots need identifying.

After stopping load:

- Offered/accepted rates drop to idle.
- No workers remain stuck in infinite loops or retries.
- Scheduled tasks/consumers stop generating new work.
- CPU usage returns to the measured idle band.

If CPU remains high, capture thread dumps/profiles to locate active workers. Do not declare cleanup successful simply because endpoints stopped receiving requests.

## 10. Heap and Object Retention Evidence

### 10.1. Measuring Heap

Record heap used, committed, max, allocation rate, GC count/time, and post-GC trends. Compare the same process across baseline, peak, drain, and idle.

### 10.2. Proving Objects Are No Longer Retained

If retention is suspected, controlled heap histograms or heap dumps can expose classes/objects retaining requests, streams, buffer wrappers, queue entries, or cache values. The report must describe reference paths and owners.

Do not force `System.gc()` to manufacture cleanup evidence. GC timing is not a lifecycle API, and forced GC skews real runtime behavior.

### 10.3. Validity Criteria

Heap does not have to return to the exact baseline down to the byte. JIT, class loading, caches, and allocators can raise the new plateau. Accept when post-GC trends stabilize, do not grow with processed request counts, and object retention stays within budget.

## 11. Direct/Off-Heap/Native Memory Evidence

### 11.1. BufferPoolMXBean

Record count, `memoryUsed`, and `totalCapacity` of `direct`/`mapped` pools. Some runtimes may report unavailable values; treat those as unknown, not zero.

### 11.2. NMT

If Native Memory Tracking was enabled at JVM startup, capture summaries and baseline/diffs:

~~~bash
jcmd <pid> VM.native_memory baseline
# Run the load/cleanup phase, then compare against the baseline.
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Take the baseline at `B0` before starting the workload; run `summary.diff` at peak or after cleanup to compare the same process against that baseline. NMT does not cover all allocations by third-party native libraries. Cross-check with RSS, cgroup memory, allocator metrics, and process mappings.

### 11.3. Pooled Allocators

Pooled allocators can retain arenas/chunks for reuse after buffers are released. Measure both in-use/active bytes and reserved/committed bytes if exposed by the framework.

Strong evidence includes:

- Active buffer/reference counts returning to zero or expected baseline.
- Pending tasks no longer retaining buffers.
- Allocator used bytes dropping or stabilizing per contract.
- Reserved bytes plateauing within configured caps.
- No upward creep across multiple load/idle cycles.

Do not require RSS to drop back to baseline immediately; kernels and allocators may retain pages for reuse.

### 11.4. Reference Counting

With frameworks like Netty, record `retain`/`release` ownership, leak-detector findings, and `refCnt` at appropriate test checkpoints. Every `retain` must have a matching `release`; never read or use a buffer once its reference count reaches zero.

## 12. Thread, Executor, and Queue Evidence

Record:

- JVM platform thread count and virtual thread count if exposed by runtime.
- Executor pool size, active count, queue depth, and completed tasks.
- Blocked/waiting threads and stack traces of longest-running workers.
- Scheduler queues and consumer in-flight counts.

After cleanup:

- No business tasks remain active outside an explicit allowlist.
- Executors have terminated, or surviving tasks are listed with reasons.
- Unstarted tasks were cancelled/dropped per policy and reservations released.
- Queue depth and pending bytes returned to baseline.
- Unresponsive workers are reported as timeouts/failures, never as false `PASS`.

Interrupts are only cooperative requests. A cancelled `Future` does not prove the underlying task stopped. Use finite `awaitTermination` and verify actual threads/resources.

## 13. File Descriptor and Socket Evidence

### 13.1. Process FDs

~~~bash
PID=12345
cat /proc/$PID/limits
ls -1 /proc/$PID/fd | wc -l
lsof -nP -p $PID
~~~

Record soft/hard `RLIMIT_NOFILE`, open FD count, and breakdown by file/socket/pipe/`anon_inode`/deleted file. To inspect node-wide handles:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

### 13.2. TCP States

~~~bash
ss -s
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
~~~

Prolonged `CLOSE_WAIT` can indicate the local application failed to close sockets. `TIME_WAIT` normally persists after the process closes sockets and is not an open process FD. Idle `ESTABLISHED` sockets may be valid keep-alive pools.

### 13.3. Cleanup Criteria

- FD count returns to expected baseline/plateau after drain.
- No upward FD trend across multiple cycles.
- `CLOSE_WAIT` does not continue accumulating.
- Established connections match pool/client policies.
- `TIME_WAIT` decays per TCP lifecycle; do not count it as open process FDs.
- Deleted-but-open files and ownerless sockets are investigated.

If `Terminating` Pods still exist, document that old processes still hold resources and when they exit.

## 14. Connection Pool and Downstream Evidence

### 14.1. Database Pool

Record max, active, idle, pending, acquire wait, timeouts, connection creation/close rates, and leak detection if supported by the pool.

After cleanup, every lease must be returned or connections closed per policy. Idle connections may remain open in the pool; that is not a leak if totals stay within max and the pool owner remains active.

### 14.2. HTTP Pool

Record total/per-route connections, active/idle, stream concurrency if HTTP/2, pending acquires, connection churn, and response body lifecycles.

Verify that non-2xx, exception, timeout, retry, and cancellation paths all consume/close response bodies per contract.

### 14.3. Global Dependency Budget

Aggregate every caller sharing the backend. Do not sum only the evaluated service's pools if databases/APIs are also used by other services, jobs, or admins.

Evidence must show:

- Total active/idle connections.
- Downstream request rate and concurrency.
- Allocated quota versus active quota usage.
- Rejections/limiter waits.
- Reserves for other callers.
- Behavior during replica scale-out/scale-in.

## 15. Queue, Buffer, and Permit Evidence

### 15.1. Queues

Record queue count, oldest age, enqueue/dequeue/reject rates, and pending bytes. After drain, queues must be empty or contain only tasks durably persisted per recovery contracts.

### 15.2. Buffers

Record direct/mapped buffer counts, bytes, allocator active/used/reserved, and reference counts where applicable. Prove release/return happens after success, exceptions, timeouts, and cancellations.

### 15.3. Permits and Leases

Record acquired, active, released, expired, revoked, and recovered permits. Lease expiry does not automatically stop old operations; if permits are reassigned, cancellation/deadlines and fencing/idempotency are required when stale owners can write side effects.

## 16. Designing Before-and-After Cleanup Comparisons

### 16.1. Snapshot Timeline

| Milestone | Condition | Question |
|---|---|---|
| `B0` | Warm-up complete, low load | What is the stable baseline? |
| `P1` | Steady peak | Which resources scale with load? |
| `P2` | Peak after scale/rollout | Does fleet total exceed budgets? |
| `D0` | Intake stopped, drain begins | How much in-flight work remains? |
| `D1` | Drain/cancel/close complete | What did owners release? |
| `I1` | After idle/eviction window | Do resources plateau or reclaim? |
| `R1` | After restart/recovery if needed | Do leaks/duplicate side effects recur? |

### 16.2. Same Process vs. New Process

Prefer comparing the same PID/process start time to distinguish application cleanup from process restarts. When restarts are part of a test, mark the boundary clearly; never claim resources were "released by application cleanup" when the OS actually reclaimed them on process exit.

### 16.3. Deltas and Plateaus

For metric `M`:

\[
\Delta M = M_{\text{after}} - M_{\text{baseline}}
\]

Evaluate both absolute deltas and slopes across multiple snapshots. A small positive delta may reflect cache/pool warm-up; a persistent positive slope across cycles signals something to investigate.

### 16.4. Expected Retained Resources

Define an allowlist of valid post-cleanup retained resources:

- HTTP/database idle pools within max size.
- Caches with bounded weight/TTL.
- Internal JVM threads.
- Logging/metrics exporter threads active until process exit.
- Capped allocator reserved chunks.

Every entry needs an owner, bound, eviction/close policy, and metric. Never use an allowlist to legitimize unbounded resources.

## 17. PASS/FAIL Criteria

Specific thresholds must be locked before running tests. The table below is a framework, not universal thresholds.

| Category | PASS When | FAIL When |
|---|---|---|
| Capacity | Goodput meets target and SLOs | Goodput falls short or tail/errors breach SLOs |
| CPU | No sustained throttling/saturation beyond budget | CPU pressure drives latency increases |
| Memory | Heap/native/RSS within budget, stable trend | OOM, limit pressure, or unexplained drift |
| Threads | Pools/workers bounded, shutdown finishes | Workers/tasks grow or fail to stop without owner |
| FD/sockets | Adequate headroom, no continuous growth | Near limits, growing `CLOSE_WAIT`/FD leaks |
| Connections | Aggregate pools/active within global budget | Backend cap exceeded or acquire waits climb |
| Queues/buffers | Bounded counts/bytes, cleanup hits plateau | Pending bytes/allocator active grow unboundedly |
| Cleanup | Close/release proven via APIs and metrics | Relies solely on `Future` cancelled or process restart |
| Reproducibility | Raw evidence and test configs present | Only un-timestamped screenshots |
| Report | Assumptions, units, and risks clear | Conclusions untraceable |

### 17.1. NOT MEASURED Is Not PASS

If direct memory metrics are missing, you cannot conclude off-heap is stable from heap alone. If process identity is missing, you cannot claim FDs dropped from cleanup rather than a restart. Record `NOT MEASURED` and how the gap affects confidence.

### 17.2. Acceptable Limits

A resource may not return to the exact initial baseline immediately and still pass if it has a clear pooling contract, configured maximum, plateau, eviction, and zero upward drift across soak tests. The report must prove those conditions.

## 18. Capacity and Budget Calculation Example

Hypothetical example:

| Parameter | Value |
|---|---:|
| Sustainable capacity per Pod | 75 requests/s |
| HPA max | 8 |
| Ready surge replicas | 2 |
| Terminating overlap | 1 |
| Average DB calls/request | 1.1 |
| Average DB hold time | 40 ms |
| DB concurrency budget for service | 90 |
| DB rate budget for service | 700 calls/s |
| Average HTTP calls/request | 0.4 |
| HTTP API rate budget | 240 calls/s |
| DB pool max per process | 7 connections |

### 18.1. Serving Replicas and Resource-Holding Processes

\[
N_{\text{serving peak}} = 8 + 2 = 10
\]

\[
N_{\text{resource peak}} = 10 + 1 = 11
\]

Local fleet capacity:

\[
C_{\text{fleet,local}} = 10 \times 75 = 750\ requests/s
\]

### 18.2. DB Concurrency Constraint

\[
C_{\text{DB,concurrency}} =
\frac{90}{1.1 \times 0.040}
\approx 2045\ requests/s
\]

### 18.3. DB Rate Constraint

\[
C_{\text{DB,rate}} = \frac{700}{1.1}
\approx 636\ requests/s
\]

### 18.4. HTTP Rate Constraint

\[
C_{\text{HTTP}} = \frac{240}{0.4}
= 600\ requests/s
\]

### 18.5. Aggregate Capacity

\[
C_{\text{service}} = \min(750, 2045, 636, 600)
= 600\ requests/s
\]

With 15% headroom for workload variation:

\[
C_{\text{operating}} = 600 \times 0.85 = 510\ requests/s
\]

The HTTP API is the tightest constraint. A global limiter should hold the operating rate around 510 requests/s under this workload mix, while local per-Pod admission protects individual instances.

### 18.6. DB Pool Budget

\[
P_{\text{DB,fleet}} = 11 \times 7 = 77\ connections
\]

77 sits below the 90-connection budget, leaving 13 connections of headroom under these assumptions. If workers/migrations/other callers share the database, subtract them before concluding.

### 18.7. Interpretation

The example shows that local capacity of 750 req/s is not the service's operating capacity. The HTTP quota constrains the entire fleet at 600 req/s; after headroom, the operating target is 510 req/s. Terminating Pods do not accept new load, yet still count toward DB pool/process resources because they can hold connections while draining.

## 19. Capstone Report Template

Submit your report following this structure. Replace all illustrative figures with real measurements and attach Evidence IDs.

~~~markdown
# Resource Budget and Reclamation Assessment

## 1. Executive summary
- Service/version/environment:
- Test window and run ID:
- Sustainable capacity per instance:
- Peak serving replicas / peak resource-holding processes:
- Fleet operating capacity:
- Binding downstream constraint:
- Cleanup result:
- Overall decision: PASS / PASS WITH RISKS / FAIL

## 2. Scope and assumptions
- Workload mix and payload profile:
- Deployment/HPA/rollout settings:
- Dependencies and other callers:
- SLO and acceptance thresholds:
- Known limitations:

## 3. Resource inventory and ownership
| Resource | Owner | Per-instance cap | Fleet/shared cap | Release contract |
|---|---|---:|---:|---|

## 4. Capacity calculations
- N_serving peak:
- N_resource peak:
- Per-instance sustainable capacity:
- CPU/memory/thread/FD/socket/pool/queue budgets:
- Fan-out and retry assumptions:
- Downstream rate/concurrency/connection/byte constraints:
- Final operating capacity and headroom:

## 5. Test design
- Baseline, ramp, steady, peak, spike, soak, failure and cleanup runs:
- Load generator configuration:
- Data set and repeatability:

## 6. Results
| Metric | Baseline | Peak | Immediately after cleanup | Idle plateau | Budget | Evidence |
|---|---:|---:|---:|---:|---:|---|

## 7. Reclamation evidence
- In-flight tasks and executor termination:
- Thread and queue results:
- FD/socket results:
- DB/HTTP pool lease results:
- Heap/direct/native/buffer results:
- Resource retained by design and its bound:

## 8. Findings and remediation
- Finding:
- Evidence:
- Root cause:
- Change or mitigation:
- Retest result:

## 9. Risks and unmeasured areas
- NOT MEASURED:
- Assumptions:
- Residual risk:
- Follow-up owner and due date:

## 10. Final decision
- PASS / PASS WITH RISKS / FAIL:
- Approved operating rate:
- HPA/rollout limits:
- Downstream quotas:
- Required alerts/runbook:
- Reviewer and date:

## Appendix
- Raw metric exports and query:
- Commands and tool versions:
- JVM flags and container configuration:
- Test scripts and checksums:
- Thread dump/JFR/NMT/heap evidence references:
~~~

## 20. Before / During / After Evidence Table Template

Fill one row per meaningful metric. Use identical units and the same process identity when comparing lifecycles.

| Metric | Baseline `B0` | Peak `P1`/`P2` | Cleanup `D1` | Idle `I1` | Budget/Expected Plateau | Evidence ID |
|---|---:|---:|---:|---:|---:|---|
| Goodput req/s | | | | | SLO target | |
| CPU cores / throttling | | | | | Per-container budget | |
| Heap used / post-GC | | | | | Heap budget | |
| Direct memory bytes | | | | | Direct/allocator cap | |
| RSS / cgroup memory | | | | | Container limit | |
| Platform threads | | | | | Thread budget | |
| Active executor tasks | | | | | 0 or allowlist | |
| Queue count / bytes | | | | | Queue cap | |
| Open FDs | | | | | RLIMIT headroom | |
| `ESTABLISHED` sockets | | | | | Pool/remote cap | |
| `CLOSE_WAIT` | | | | | No sustained growth | |
| DB active/idle/pending | | | | | Global DB budget | |
| HTTP active/pending | | | | | Remote quota | |
| Active permits/leases | | | | | Global concurrency cap | |

If a metric does not exist in a phase, write `N/A` and the reason. Never omit columns merely because results look unfavorable.

## 21. 100-Point Grading Rubric

| Category | Points | Evidence Required for Full Marks |
|---|---:|---|
| Scope, workload, and reproducibility | 10 | Workload/config/version/time explicit; raw evidence traceable |
| Inventory and ownership | 10 | Complete resources, owners, acquire/release contracts, and lifecycles |
| Per-instance capacity | 10 | Goodput/SLO/saturation/headroom backed by measurements |
| Fleet and downstream budgets | 20 | `N_serving`/`N_resource`/`N_available`, fan-out, Little's Law, global quotas accurate |
| Resource budgets | 15 | CPU, heap/native, threads, FDs/sockets, pools, queues/buffers capped with headroom |
| Cleanup evidence | 20 | Before/during/after; tasks/leases/FDs/sockets/buffers proven released or valid plateau |
| Findings and remediation | 10 | Root causes backed by evidence, retesting, and residual risks |
| Report quality | 5 | Clear conclusions, correct units, Evidence IDs, and stated limitations |
| **Total** | **100** | |

### 21.1. Passing Conditions

Suggested thresholds:

- 85–100: PASS.
- 70–84: PASS WITH RISKS, requiring an action plan with owners/deadlines.
- Below 70: FAIL, requiring additional measurement/testing.

Mandatory fail conditions regardless of total score:

- Missing per-instance capacity or global downstream budget evidence.
- Missing post-load cleanup evidence.
- Resources exceeding hard limits or unaddressed leak trends.
- Using `Future` cancellation/process restart as sole proof of cleanup.
- Reporting hypothetical numbers as real measurements.

## 22. Report Defense Questions

Learners must be able to explain:

1. Why do `N_serving peak` and `N_resource peak` differ?
2. Why do local pool caps fail to protect a database during HPA scale-out?
3. How do fan-out and retries alter downstream request rates?
4. When do you apply Little's Law with connection hold time, and why not arbitrarily use p99?
5. Why does HTTP/2 connection count not equal concurrent request count?
6. Why does stable heap not prove native memory is stable?
7. When can direct buffer memory plateau at a high level without being a leak?
8. Why must `CLOSE_WAIT` and `TIME_WAIT` be interpreted differently?
9. Does `Future.cancel(true)` prove a worker has stopped?
10. What evidence proves tasks/permits/connections were released?
11. If RSS does not drop after cleanup yet allocator active bytes return to baseline, what do you conclude?
12. If a Pod crashes while holding a global permit, how does the system recover the quota?

## 23. Mistakes That Undermine Report Credibility

- Including only dashboard screenshots without queries/exports or timestamps.
- Listing pool max without multiplying pools by replica count.
- Using current HPA replicas instead of the peak deployment model.
- Counting `Terminating` Pods toward throughput while ignoring resources they still hold.
- Using one end-to-end latency figure as connection hold time.
- Omitting retries, hedges, or background callers from fan-out.
- Comparing RSS and heap as two independent regions.
- Calling `TIME_WAIT` an open process FD.
- Calling idle pooled connections a leak without checking pool bounds.
- Concluding direct memory was reclaimed solely from a heap histogram.
- Concluding a task stopped solely from `Future.isCancelled()`.
- Skipping measurements after the idle/eviction window.
- Omitting `NOT MEASURED` items.
- Skipping retesting after remediation.

## 24. Submission Checklist

### Report and Calculations

- [ ] Executive summary and PASS/PASS WITH RISKS/FAIL decision included.
- [ ] Workload mix, SLOs, versions, environment, and test windows clearly stated.
- [ ] Resource inventory, owners, and lifecycles included.
- [ ] `N_serving`, `N_resource`, and `N_available` included.
- [ ] Per-instance capacity and fleet capacity included.
- [ ] Fan-out, retries, and rate/concurrency/connection/byte budgets included.
- [ ] Global reserves and other callers' quotas included.
- [ ] Resource budgets for CPU/memory/threads/FDs/sockets/pools/queues/buffers included.

### Evidence

- [ ] Baseline, peak, cleanup, and idle snapshots have timestamps.
- [ ] Raw metrics/queries/commands and Evidence IDs archived.
- [ ] JVM heap/direct/NMT/RSS distinguished.
- [ ] Thread/executor/queue states verified.
- [ ] FDs and TCP states verified.
- [ ] DB/HTTP pool active/idle/pending verified.
- [ ] Buffer/allocator active and reserved distinguished.
- [ ] Success/error/timeout/cancel cleanup paths tested.
- [ ] Restart not used as sole proof of application cleanup.

### Conclusions

- [ ] Operating capacity states headroom and binding constraints clearly.
- [ ] Post-cleanup retained resources have owners and configured bounds.
- [ ] Leaks/risks have remediation and retesting or an action plan.
- [ ] All gaps marked `NOT MEASURED`.
- [ ] Report can be reproduced and audited by a reviewer.

The capstone assessment is complete only when the report links the capacity model to operational evidence. Per-instance capacity must meet SLOs; fleet budgets must accurately account for serving replicas and resource-holding processes; downstream quotas must include fan-out, retries, and other callers. Once load stops, you must prove tasks, threads, FDs, sockets, connection leases, queues, and buffers were closed/released or returned to bounded plateaus. Strong conclusions distinguish reclaimed resources, resources returned to pools for reuse, and unmeasured areas; all residual risks must have owners and mitigation plans.
