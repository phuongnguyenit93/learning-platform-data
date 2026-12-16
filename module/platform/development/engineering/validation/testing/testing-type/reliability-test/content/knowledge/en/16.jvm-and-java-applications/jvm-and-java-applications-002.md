# Prolonged GC Pauses and Their Impact on Timeouts or Heartbeats

*Chapter: JVM and Java Applications*

A Java application can stop responding for a period of time even while the process remains alive. One cause that must be tested is a garbage collection (GC) pause: the JVM temporarily suspends some or all application threads to perform heap management, synchronize state, or process at a safepoint. During that pause, in-flight requests do not return responses, schedulers do not run on time, heartbeats are not sent, and lease-management threads may fail to renew in time.

The consequences can propagate beyond the JVM. Load balancers mark the instance unhealthy, service meshes reset connections, clients time out and retry, cluster coordinators evict the node from membership, queue consumers lose message ownership, or distributed locks expire their leases. When the JVM resumes, many retried requests may arrive simultaneously, increasing load and triggering a second wave of degradation. A single pause can therefore turn into a failure cascade if timeouts, heartbeats, retries, and recovery are not properly designed.

This lesson guides how to model prolonged GC pauses, measure their impact on timeouts/heartbeats, design fault injection, and verify system recovery. The focus is on distinguishing JVM pause time from actual slow request execution, understanding how failure detectors react, verifying the safety of retries and leases, and correlating results with the service's SLI/SLOs in VALIDATION_TESTING_TYPE_RELIABILITY_TEST.

## 1. What Is a GC Pause and Why Does It Affect Applications?

Garbage collection reclaims heap memory no longer used by the program. Depending on the collector and collection phase, the JVM may need to stop application threads to inspect or move objects, update references, resize heap regions, or reach a safe synchronization state.

Some GC work runs concurrently with application threads; some phases still require stop-the-world (STW). An STW pause is the duration during which application threads are halted at a safepoint. While the relevant threads are stopped, Java code cannot continue processing requests, sending heartbeats, or executing callbacks until the JVM allows execution to resume.

Not all GCs produce the same pause profile. Duration depends on the collector, heap size, allocation rate, live-set size, object graph, fragmentation, CPU, memory bandwidth, JVM configuration, and host load. An application may experience many short pauses and still meet its SLO; a rare but prolonged pause can cause many requests to time out simultaneously.

### 1.1. GC Pauses vs. Process Uptime

The process may still exist, sockets may not be closed, and the operating system still sees the JVM running, yet application threads make no progress. Health checks executed inside the JVM may also fail to respond during the pause. From an external perspective, the instance may appear hung.

Distinguish three states:
- **Process alive:** the operating system has not observed the process terminating.
- **Application progressing:** threads and requests are still being processed by the scheduler.
- **Service ready:** the instance passes required probes and operations within latency bounds.

Liveness only reflects whether the process or runtime is alive as defined by the probe. Readiness must reflect the ability to serve workload. A short GC pause does not necessarily mean the process is dead; however, if readiness or heartbeat timeouts are too short, the system may evict an instance that is still capable of recovering.

### 1.2. Stop-the-World and Concurrent Work

Modern collectors typically combine STW phases with concurrent or parallel work. For example, G1 has STW evacuation pauses and concurrent marking phases; ZGC and Shenandoah target short pauses by moving much of the work to concurrent phases, yet they still have synchronization/pause points and remain subject to CPU, memory, allocation, and safepoint limits.

Never conclude that a collector is pause-free. Measure actual pauses on the exact JDK, collector, heap configuration, container limits, and running workload.

### 1.3. Full GC and Allocation Pressure

High allocation rates, insufficient heap headroom, or a growing live set can cause GC to run more frequently. When the collector cannot reclaim fast enough, the JVM may perform heavier collection cycles or a Full GC. Full GCs are notable because they can be prolonged and inflate tail latency, but you must read the specific logs rather than assuming every Full GC has the same duration or semantics.

OOM is a different failure mode: the process may terminate after GC fails to free enough heap. Tests must distinguish a long pause where the JVM continues operating from an actual OOM/restart.

## 2. Impact Chain from GC Pause to Timeouts and Heartbeats

A GC pause affects more than just requests currently executing inside the JVM. It can delay any activity that requires application threads, timer callbacks, or schedulers.

~~~mermaid
flowchart TD
    A[Allocation pressure or heap pressure] --> B[GC phase / safepoint]
    B --> C[Application threads paused]
    C --> D[Requests and callbacks make no progress]
    C --> E[Heartbeat or lease renewal delayed]
    D --> F[Client / gateway timeout]
    E --> G[Failure detector suspects node disconnected]
    F --> H[Retries and reconnects increase]
    G --> I[Instance evicted or partitions reassigned]
    H --> J[Traffic shifts to remaining instances]
    I --> J
    J --> K[CPU, queue, and allocation pressure rise]
    K --> A
    J --> L[Verify recovery and data invariants]
~~~

This loop can create an amplification effect:
1. A GC pause slows down a batch of requests.
2. Clients time out before the server finishes processing.
3. Client retries increase request volume.
4. The gateway or cluster marks the instance unhealthy.
5. Traffic shifts to the remaining instances.
6. Remaining instances bear higher load, allocation rate rises, and GC becomes heavier there too.
7. Queue backlogs and retries continue to climb.

Tests must measure both the initial cause and the cascading effect. Looking only at GC logs misses cluster node eviction; looking only at HTTP 5xx responses fails to pinpoint the pause as the cause.

## 3. Types of Timeouts to Distinguish

Timeouts typically exist across multiple layers. Each timeout measures a different segment and can be triggered by the same GC pause.

| Layer | Example | Consequence When Pause Exceeds Threshold |
|---|---|---|
| Client | HTTP/gRPC request deadline | Caller stops waiting and may retry |
| Gateway/load balancer | Upstream response timeout | Request is closed or upstream is marked unhealthy |
| Service mesh/proxy | Idle/request timeout | Connection reset or policy-based retry |
| Application | Future, scheduler, or transaction timeout | Task is cancelled or reports timeout |
| Database | Statement/transaction timeout | Query or transaction is aborted |
| Queue consumer | Poll interval, session timeout, visibility timeout | Consumer loses ownership or message is redelivered |
| Cluster membership | Heartbeat/session timeout | Node is suspected or evicted from membership |
| Distributed lock | Lease TTL | Ownership expires |
| Orchestrator | Liveness/readiness probe timeout | Container restarts or is removed from endpoints |

Do not assume timeouts across layers share the same meaning. For instance, an HTTP client timeout may only stop the client from waiting for a response; it does not guarantee the server aborted the transaction. A queue visibility timeout may cause a message to be delivered to another worker while the old worker still continues after GC finishes.

### 3.1. End-to-End Request Timeout Budget

A request may traverse a gateway, application, database, and dependencies. Define the total deadline and the time allocated to each step. Outer-layer timeouts generally must be compatible with inner timeouts and committed maximum processing times.

Illustrative example:
- Client deadline: 2.5 seconds.
- Gateway timeout: 2.2 seconds.
- Application operation deadline: 2.0 seconds.
- Database statement timeout: 1.2 seconds.
- Dependency call timeout: 800 ms.

This is only an example of budget relationships, not a universal recommended configuration. If a GC pause takes 1.8 seconds, very little time remains for the request. If every layer sets a 1-second timeout, multiple components may simultaneously declare failures and generate retries.

Measure deadlines using a monotonic clock within the process so wall-clock adjustments do not skew durations. When propagating deadlines across service boundaries, convert them into remaining budget suitable for the protocol; do not reset the total deadline at each hop.

### 3.2. Timeout Does Not Equal Cancellation

When a caller times out, the server might not have received the request yet, might be waiting for a worker, might be executing code, might have committed to the database without sending the response, might have sent side effects to a dependency, or might have completed while the response was lost.

Therefore, a timeout alone does not prove an operation stopped. For write operations, use operation IDs/idempotency keys, status queries, transaction markers, and reconciliation. When a request resumes after a GC pause, it should check cancellation/deadline state and avoid producing duplicate side effects.

## 4. Heartbeats, Leases, and Failure Detectors

Heartbeats are typically sent periodically to signal that a process or node is still alive. A failure detector considers a node suspected or disconnected when no heartbeat is received within a window. A GC pause can cause missed heartbeats even though the process has not died.

### 4.1. Heartbeat Interval and Timeout

Suppose a heartbeat is sent every 1 second and the coordinator evicts a node after 5 seconds without a heartbeat. A 6-second pause can cause the node to be marked unreachable. However, knowing only the interval and timeout is insufficient: network delay, scheduler delay, queueing, coordinator load, packet loss, and jitter must also be factored in.

A failure detector should have thresholds aligned with the environment's latency distribution. Too short a threshold causes false positives during pauses or network jitter; too long a threshold delays dead-node detection and prolongs recovery.

### 4.2. Lease Renewal

A worker may hold a lease for 30 seconds and renew it every 10 seconds. If a JVM pause lasts longer than the remaining lease time, another worker may be granted a new lease. When the old worker resumes, both may believe they own the same work unless storage fences stale owners.

Lease TTL must be evaluated alongside GC pause distribution, scheduling delay, network delay, and renewal duration. Monotonically increasing fencing tokens/epochs allow storage to reject writes from an old owner after ownership has transferred.

### 4.3. In-JVM vs. Out-of-JVM Heartbeats

Heartbeats executed by a Java scheduler, application thread, or event loop inside the same JVM can be paused. An external sidecar or agent outside the JVM may continue reporting that the process exists, but that does not prove application threads are serving requests. Determine whether a heartbeat measures process liveness, application progress, or readiness.

Do not replace an application heartbeat with a process-alive signal if the true goal is knowing whether the service can process work.

### 4.4. Failure Detectors and Membership Changes

When a node is evicted, the cluster may rebalance partitions, reassign queues, elect a leader, or run failover. If the node merely paused and returns, the cluster must handle stale membership and fencing. Test node rejoin, catch-up, partition assignment, and prevention of two owners committing concurrently.

## 5. Impact on Queues and Message Processing

A GC pause in a consumer can exceed the poll interval, session timeout, or visibility timeout. The broker may consider the consumer lost, reassign partitions/messages to another consumer, and initiate redelivery.

Cases to test:
- Consumer receives a message and pauses before processing.
- Consumer writes to the database and pauses before ACKing.
- Visibility timeout expires while the old consumer is still processing.
- New consumer receives the same message while the old consumer resumes.
- Old consumer wakes up and sends an ACK or commits an offset after the new owner.

Use idempotent consumers, inbox/dedup records, clear transaction boundaries, and fencing/epochs where needed. Verify each message produces side effects strictly according to delivery semantics. In at-least-once systems, duplicate delivery may be valid; duplicate business effects outside the contract are bugs.

Record message ID, partition/offset or delivery tag, consumer generation, attempt, processing start/end, commit marker, ACK time, and fault ID. Do not merely count ACKed messages; reconcile business records after the queue drains.

## 6. Why Prolonged GC Pauses Occur

GC pauses can grow for several reasons; tests should create or reproduce measurable conditions rather than merely toggling an arbitrary delay flag.

### 6.1. High Allocation Rate

Creating many short-lived objects during parsing, serialization, mapping, logging, request contexts, or buffers can trigger frequent GC. Increasing request concurrency often increases the number of concurrently live objects, especially when requests retain payloads, responses, or contexts for long durations.

Measure allocation rate over time and by operation type. Compare allocation bytes/request between baseline and stress profiles.

### 6.2. Large Live Set

Still-referenced objects cannot be reclaimed. Unbounded caches, sessions, request backlogs, in-memory queues, or accumulating collections can enlarge the live set. As the live set grows, the collector must process more objects and the heap has less headroom.

Monitor post-GC heap occupancy, old-generation occupancy, promotion, humongous allocations if supported by the collector, and upward trends over time.

### 6.3. Complex Object Graphs and Reference Processing

Highly interconnected object graphs, weak/soft/phantom references, finalization, or large data structures can increase GC work. This should be verified using heap dumps, JFR, or profiling; do not conclude solely from total heap size.

### 6.4. Heap Sizing and Container Limits

Too small a heap can make GC run frequently; too large a heap can increase the amount of data to manage and processing time in certain collectors/phases. Container memory limits must also accommodate metaspace, thread stacks, direct buffers, code cache, native libraries, and other overhead. Setting `Xmx` close to the memory limit can lead to container OOM even before the heap reaches `Xmx`.

Record `Xms`/`Xmx`, container memory limit, direct memory, metaspace, thread count, and RSS. Do not change heap size, collector, and concurrency in the same experiment if the goal is to isolate individual impacts.

### 6.5. CPU Contention and Safepoint Delays

Parallel GC work requires CPU. When a container is CPU-throttled or a host has noisy neighbors, GC phases can stretch out. Some safepoints can take time for threads to reach a safe state, so the time from safepoint request until the pause actually begins must also be examined.

Read safepoint and GC phase logs; distinguish time-to-safepoint, STW duration, and concurrent phase duration. Measure CPU throttling and host contention against the same timestamps.

### 6.6. Explicit GC and Diagnostic Side Effects

Some applications or libraries invoke `System.gc()` or trigger diagnostic actions that initiate collections. Heap dumps, class unloading, and tooling can also introduce overhead. Identify callers via logs, JFR, or authorized code/telemetry. Do not use explicit GC as a cleanup step in tests if the goal is simulating natural workloads.

## 7. Measuring GC Pauses and Actual Impact

### 7.1. GC Logs

On JDK 9 and later, unified logging can be enabled with a configuration similar to:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

On some JDK 8 builds, commonly used legacy options include:

~~~text
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/var/log/app/gc.log
~~~

Exact options depend on the JDK vendor and update version. Verify flags against the environment's actual runtime; do not copy configurations from another JDK without checking.

GC logs help identify collection types, pause durations, heap before/after, region/generation behavior, allocation failures, concurrent cycles, and safepoints. Maintain log rotation and reasonable size limits to avoid filling disks.

### 7.2. JFR and Runtime Diagnostics

Java Flight Recorder can provide GC pauses, allocations, thread parks, monitor contention, CPU samples, socket/file activity, and safepoint-related events depending on version. JFR helps link timelines between pauses and latency spikes.

Example of starting a recording on a supported runtime:

~~~text
jcmd <pid> JFR.start name=gc-investigation settings=profile duration=5m filename=/tmp/gc-investigation.jfr
~~~

JFR syntax and capabilities depend on the JDK. Some environments require permission or attach policy configuration. Use bounded recording durations and check overhead before enabling in heavy load tests.

### 7.3. JVM and Application Metrics

Collect:
- GC pause count and pause duration by collector/cause.
- Time spent in GC per window.
- Heap used/committed/max before and after GC.
- Old-generation occupancy after collection.
- Allocation rate and promotion rate.
- Safepoint time and time-to-safepoint if available.
- Thread counts: runnable/blocked/parked.
- CPU usage and throttling.
- Process RSS, direct memory, and container memory.
- Request latency and timeouts by endpoint.
- Scheduler lag and heartbeat send/ack delay.

### 7.4. Correlating by Timestamp

Synchronize timestamps across the JVM, gateway, client, database, broker, and coordinator. Use monotonic durations within each process, and wall-clock timestamps to align timelines across systems. Record run ID, instance ID, JVM start ID, and fault ID.

Plot or query over the same window: GC pause intervals, request p50/p95/p99, timeout/error counts, heartbeat intervals and missed heartbeats, queue depth/age, CPU throttling, rebalance/failover events, and retry rate/downstream load.

If latency rises before the GC pause, the workload or a dependency may have caused heap pressure; GC may be a symptom rather than the primary cause. Analyze event ordering rather than simply noting two metrics rising together.

## 8. Designing SLI/SLOs for Pauses and Availability

Do not set SLOs solely around "GC pause under X ms" if users care about request completion or operation correctness. GC pause is a technical signal; SLIs should reflect how the service actually performs.

Possible SLIs include:
- Fraction of requests completing within deadline.
- p95/p99 end-to-end latency by operation class.
- Timeout or retry rate due to unresponsive instances.
- Heartbeat miss/late rate.
- Rate of false evictions or unnecessary failovers.
- Queue age and processing completion latency.
- Rate of message redeliveries producing duplicate business effects.
- Fraction of operations with a deterministic outcome after timeout.
- Service recovery time after a pause/failover.

GC-specific indicators:
- Pause duration distribution.
- Pause frequency.
- Total STW time / observation window.
- Longest pause.
- Time-to-safepoint.
- Heap occupancy after GC.

SLOs should align with workload and business contracts. For instance, an interactive API has a tighter deadline than a batch job; node membership heartbeats may have different thresholds from lease heartbeats. Define the measurement window, denominator, included request types, and how test traffic/health probes are excluded.

### 8.1. Error Budgets and Pause Budgets

If part of the error budget is consumed by requests timing out during GC pauses, the team must determine what frequency and length of pauses remain acceptable. Do not sum total pause duration into downtime if pauses only affect a subset of requests; measure the actual fraction of affected requests.

### 8.2. Tail Latency Matters More Than Averages

A long pause may impact a batch of requests for a few seconds while the daily average latency stays low. Use histograms and percentiles with sufficient samples, and record the number of requests impacted during each pause. Do not aggregate percentiles across windows by taking a simple average.

## 9. Fault Injection: Reproducing Controlled Pauses

Fault injection must express exactly what you intend to test. There are at least two distinct approaches:

1. **GC-induced pause:** generate allocation pressure or heap pressure in a test JVM so the collector actually runs and produces pauses per configuration.
2. **Application-thread pause:** suspend or slow down a group of threads to test timeout/heartbeat behavior without assuming GC is the cause.

These two fault types are not equivalent. Stopping the process or pausing the whole container can simulate an unresponsive node, but does not prove GC is the cause. Record the exact fault type so conclusions are not misleading.

### 9.1. Generating GC Pressure in Test Environments

Use a workload generating bounded object allocations with known payloads and concurrency. Tune duration, allocation rate, and heap profile to produce observable GC activity. A dedicated workload harness in a test JVM or a controlled test-only endpoint can be used.

Do not use an infinite allocation loop or drive the heap to OOM as a default technique. Set max duration, memory guardrails, and stop conditions. If targeting a specific long pause, prefer reproducible test configurations and verify actual pauses via GC logs/JFR.

### 9.2. Controlled Thread Pauses

Test hooks, barriers, or scheduler stalls can prevent a group of worker/heartbeat threads from making progress for a defined duration. Use this to test failure detector, timeout, and lease behavior. Explicitly label this as a thread stall, not a GC pause.

Do not insert arbitrary `Thread.sleep` calls into production paths to inject faults. Fault hooks must only be enabled in test environments and must have a kill switch.

### 9.3. Pause Duration Matrix

Select levels based on timeout/heartbeat contracts:
- Shorter than one heartbeat interval.
- Close to one heartbeat interval.
- Longer than one interval but shorter than the detector timeout.
- Close to the detector timeout.
- Exceeding the detector timeout by a controlled margin.
- Close to the lease renewal window or lease TTL.
- Exceeding the request deadline of certain operations.

Values must be derived from verified configurations and targets. Do not use an arbitrary pause number across all systems.

### 9.4. One Variable per Experiment

Start with one instance and one workload type. Keep request mix, heap size, replica count, and timeout configuration constant while varying pause duration. Afterward, run separate experiments to explore heap pressure, CPU throttling, concurrency, or network jitter.

## 10. Timeout and Heartbeat Test Scenarios

### 10.1. Request Timeout During a GC Pause

1. Send a request with a stable operation ID.
2. Ensure the request is executing on the test instance.
3. Induce a GC pause verifiable in GC logs/JFR.
4. Overlap the pause with the request deadline.
5. Observe client/gateway timeout.
6. When the JVM resumes, verify whether the old request continued side effects or was cancelled.
7. Retry with the same idempotency key if policy permits.
8. Reconcile business effects and operation state.

Expected outcome must match the contract: the caller may receive a timeout, but no duplicate effects may be created and no wrong state may be reported when the original operation already committed.

### 10.2. Missed Heartbeats While Process Is Alive

1. Record membership state and heartbeat baseline.
2. Trigger a pause on the selected JVM node.
3. Measure the last sent heartbeat, missed intervals, and when the detector marks the node suspect.
4. Let the JVM resume before or after the detector timeout depending on the scenario.
5. Observe whether the node is evicted, partitions rebalance, and requests reroute.
6. Verify the node rejoins safely with no two owners processing concurrently.
7. Measure the time until membership stabilizes again.

### 10.3. Lease Expiration During a Pause

1. A worker acquires a lease and records the epoch/fencing token.
2. The worker starts the operation, then pauses before the write or renewal step.
3. Wait for the lease to expire and let another worker claim a new lease.
4. Resume the old worker.
5. Verify storage rejects writes carrying the old token.
6. Verify the new worker completes exactly one business effect.
7. Reconcile lease history, operation ledger, and data invariants.

### 10.4. Queue Consumer Losing Session

1. A consumer receives a message and begins processing.
2. Pause the JVM beyond the session/visibility timeout.
3. The broker reassigns or redelivers per semantics.
4. A new consumer processes the message.
5. Resume the old consumer.
6. Verify the stale consumer does not commit/ACK in a way that loses messages or creates duplicate effects.
7. Reconcile offsets, delivery attempts, and business records.

### 10.5. Retry Storm After a Pause

1. Run multiple clients with known timeout and retry policies.
2. Induce a pause on a subset of instances.
3. Observe client timeouts and retry rates.
4. Check whether backoff/jitter spreads out retries.
5. Observe traffic shifting to remaining instances and queue backlogs.
6. Resume the paused instances.
7. Measure the time until the system returns to a stable state.
8. Verify no prolonged retry amplification or duplicate business effects occur.

## 11. Designing Appropriate Timeouts and Heartbeats

Do not solve every pause by setting huge timeouts. Long timeouts reduce false positives but also delay dead-node detection, hold requests/leases longer, and slow down recovery.

Design must balance:
- Observed pause distribution on the real runtime.
- Network jitter and scheduler delay.
- Request deadlines by operation type.
- Heartbeat interval and detector timeout.
- Lease TTL and renewal cadence.
- Queue visibility/session timeouts.
- Target recovery time.
- Failure detection objectives.

Adaptive failure detectors can be used, but they must have clear, testable semantics. If timeouts auto-adjust to latency, set min/max bounds so a prolonged incident does not blind the detector to real failures.

### 11.1. Timeout Margin

Timeouts should include margin for pauses, networking, and scheduling. Margin is not a universal constant; compute it from observed distributions and failure-detection requirements. Evaluate both false positives and detection delay across multiple runs.

### 11.2. Heartbeat Threads and Scheduler Isolation

If heartbeats share an executor with request tasks, a long queue can delay heartbeats even without a GC pause. If a dedicated thread is used, a GC STW pause can still halt that thread. Separating executors reduces ordinary contention but does not eliminate STW.

Check thread priority, scheduler backlog, CPU starvation, and callback duration. Do not assume a dedicated thread guarantees punctual heartbeats.

### 11.3. Leases and Fencing

If ownership can transfer while a worker pauses, every critical write must be protected by a fencing token or equivalent mechanism at the state store. Validate the token at the final commit point, not only in application memory.

### 11.4. Retries and Idempotency

Retries should use jittered backoff, bounded attempts, and a total deadline. For write operations, preserve the idempotency key across all attempts. A client timeout does not mean the server rolled back; query state or reconcile before creating a new operation.

## 12. Distinguishing GC Pauses from Similar Causes

A latency spike alone does not prove GC is the cause. Other causes can produce similar symptoms:

| Symptom | Possible Cause | Evidence to Inspect |
|---|---|---|
| JVM stops processing requests, GC log shows STW at same time | GC pause | GC log, JFR, safepoints |
| JVM runnable but CPU throttled | CPU quota/host contention | Container metrics, scheduler, CPU profile |
| Threads BLOCKED | Monitor/lock contention | Thread dump, JFR monitor events |
| Threads WAITING/PARKED for a long time | Pool/condition/queue wait | Thread dump, executor metrics |
| Requests waiting on database | DB/network/dependency latency | Trace spans, pool wait, DB metrics |
| Gateway times out while app completes late | Timeout mismatch or response path | Gateway logs, traces, client timing |
| Heartbeats late with no GC pause | Scheduler backlog, network jitter | Executor queue, packet/network metrics |
| Process restarts and uptime resets | OOM, crash, orchestrator restart | Exit code, container events, heap/native memory |
| Long safepoint time-to-reach | Threads slow to reach safepoint | Safepoint logs, thread states, runtime events |

Use timelines with correlation IDs and timestamps to determine which event occurred first. If a GC pause appears after queues already backed up or CPU was already throttled, the pause may be one link in a causal chain.

## 13. Reading Thread Dumps and Analyzing Thread States

Thread dumps across multiple timestamps can reveal `RUNNABLE` threads making no progress due to CPU starvation, `BLOCKED` threads waiting on monitors, `WAITING`/`TIMED_WAITING` threads at queues/futures/conditions, delayed or backlogged scheduler threads, request workers waiting on connection pools, and heartbeat threads waiting on executors or locks.

A thread dump requested during an STW pause may be delayed or only captured after the JVM resumes, depending on the tool and collection method. Record both the request timestamp and the actual dump creation timestamp. Combine multiple dumps with JFR to avoid concluding from a single snapshot.

Do not share thread dumps publicly if stacks, request contexts, or resource names contain sensitive data. Store evidence according to environment policies.

## 14. Recovery After JVM Resumes

When a pause ends, the application may face a backlog of accumulated work: waiting requests resume, timer callbacks fire late, heartbeats are sent again, lease renewals arrive late, queue consumers resume polling, clients retry concurrently, connection pools recreate connections, and caches refresh or scheduled jobs run catch-up work.

This is a critical recovery phase. Measure the time from pause end until request latency returns to baseline/SLO, heartbeat cadence stabilizes, membership stops undergoing unplanned changes, queue backlogs start shrinking and drain, retry rates return to normal, CPU/allocation/GC stabilize, and operation ledgers and business invariants are reconciled.

If the pause triggered a failover, recovery can last much longer than the pause itself due to rebalancing, cache warm-up, reconnects, and replays. RTO must reflect when the service serves critical workloads again, not merely when GC finished.

## 15. Observability: Logs, Metrics, and Traces

### 15.1. Logs to Correlate

Record run ID and fault ID, instance ID, JVM start ID and JDK/collector version, GC cause/collector phase/pause duration, safepoint requested/reached/ended if available, heap occupancy before/after, request/operation ID and attempt, timeout layer and configured deadline, heartbeat sequence/send/ack time and detector state, lease owner/epoch and renewal result, queue partition/offset/message ID and delivery count, rebalance/failover events, retry delay/idempotency key reference/hash, and final business state/result reference.

Do not log credentials, raw tokens, or sensitive payloads.

### 15.2. Recommended Metrics

| Metric | Purpose |
|---|---|
| `jvm_gc_pause_seconds` | GC pause duration distribution |
| `jvm_gc_pause_total` | Total pause time per window |
| `jvm_gc_events_total` | Number of GC events by cause/type |
| `jvm_heap_used_bytes` | Heap currently in use |
| `jvm_heap_after_gc_bytes` | Heap occupancy after GC |
| `jvm_allocation_bytes_total` | Allocation rate |
| `jvm_safepoint_duration_seconds` | Safepoint duration |
| `jvm_safepoint_sync_seconds` | Time waiting for threads to reach safepoint |
| `jvm_cpu_throttled_seconds` | CPU throttled time |
| `app_request_duration_seconds` | Request latency |
| `app_request_timeout_total` | Request timeouts |
| `app_scheduler_lag_seconds` | Timer/scheduler execution lag |
| `heartbeat_send_delay_seconds` | Heartbeat send delay |
| `heartbeat_missed_total` | Missed heartbeats |
| `membership_suspect_total` | Nodes marked suspect |
| `membership_eviction_total` | Nodes evicted |
| `lease_renewal_late_total` | Late lease renewals |
| `lease_fencing_rejection_total` | Rejected stale-owner writes |
| `queue_redelivery_total` | Redelivered messages |
| `retry_attempts_total` | Generated retries |
| `queue_oldest_message_age_seconds` | Age of oldest message |
| `business_duplicate_suppressed_total` | Duplicates prevented by idempotency |
| `service_recovery_duration_seconds` | Time for service to stabilize again |

Do not use high-cardinality request IDs, message IDs, or tenant IDs as metric labels. Use traces/logs for fine-grained tracing.

### 15.3. Timeline Dashboards

A useful dashboard aligns GC pauses, safepoints, CPU throttling, p99 latency, timeouts, heartbeats, membership, queue depth, and retries on the same timeline. Annotate fault start/end and recovery milestones. Include both service-wide and instance-level views to spot individual nodes behaving differently.

## 16. Experiment and Fault Injection Matrix

| ID | Fault/Scenario | Key Observations | Invariants to Preserve |
|---|---|---|---|
| GC-01 | Allocation pressure causing short pauses | Pauses and request latency | No duplicate writes |
| GC-02 | Pause near request deadline | Client/gateway timeouts | Deterministic operation outcome |
| GC-03 | Pause exceeding heartbeat interval | Missed heartbeats | Safe node rejoin |
| GC-04 | Pause exceeding detector timeout | Suspect/eviction/rebalance | No dual owners |
| GC-05 | Pause near lease TTL | Renewal delay | Fencing rejects old owner |
| GC-06 | Pause exceeding queue session timeout | Reassignment/redelivery | No lost messages |
| GC-07 | Simultaneous pauses on multiple instances | Capacity and cascading latency | SLO and data integrity |
| GC-08 | GC pressure with CPU throttling | Pause duration and CPU | Distinguish the two causes |
| GC-09 | Pause during request that sent DB write | Commit outcome | No partial/duplicate effects |
| GC-10 | Pause before response after commit | Client retries | Same idempotency key returns same result |
| GC-11 | Pause with scheduler backlog | Timer lag | Catch-up timers do not trigger unbounded bursts |
| GC-12 | Pause then resume with retry storm | Recovery duration | Retry budget and backoff maintained |
| GC-13 | Pause on consumer before ACK | Redelivery | Idempotent consumer |
| GC-14 | Pause in membership coordinator | Cluster state | No split-brain |
| GC-15 | Repeated pauses in soak test | GC trend and SLO | No unbounded backlog accumulation |

Each scenario needs a hypothesis, baseline, fault duration, target instance, workload profile, timeout/heartbeat settings, stop condition, expected state, and evidence queries. Run one fault at a time before combining multiple faults.

## 17. Practical Example: Delayed Heartbeats in a JVM Service

Suppose a Java service has a 2-second heartbeat interval, 8-second membership timeout, 3-second HTTP request deadline, 20-second lease TTL, 5-second renewal interval, and three instances serving the same workload. These numbers are hypothetical for illustration; always verify the actual values in the running configuration first.

### 17.1. Hypothesis

An STW pause of around 5 seconds on one instance may delay heartbeats and some requests without exceeding the membership timeout. A pause longer than the timeout may cause the coordinator to mark the node suspect and trigger rebalancing. When the node resumes, it must rejoin without writing under an old lease or creating duplicate operations.

### 17.2. Setup

- Pin JDK, collector, heap size, and container CPU/memory limits.
- Run a representative workload with recorded request mix and allocation rate.
- Record heartbeat sequences, membership states, and lease epochs.
- Attach operation IDs/idempotency keys to write requests.
- Collect GC logs, JFR, application metrics, and coordinator events.
- Set stop conditions if error rate, queue age, or memory crosses thresholds.

### 17.3. Execution and Observation

Run a baseline, then induce pause levels shorter than the heartbeat interval, between the heartbeat interval and detector timeout, and exceeding the detector timeout. Verify actual pauses via GC logs/JFR. For each run, record GC pause start/end, last heartbeat before pause and first heartbeat after pause, timestamps of suspect/evicted/rejoined events, request timeouts and retries, lease renewals/owners/fencing epochs, queue redeliveries/backlogs, business effect counts, and final operation states.

### 17.4. Expected Results

If the pause is below the detector timeout, the node may not be evicted; requests may time out, yet retries with the same key must return the same result or a clear pending status. If the pause exceeds the detector timeout, the coordinator may fail over/reassign; when the old node returns, it must be fenced and rejoin per protocol. No two workers may produce side effects for the same operation.

## 18. Sample GC Pause Experiment Specification

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "VALIDATION_TESTING_TYPE_RELIABILITY_TEST"
  scenario: "gc-pause-timeout-heartbeat"
  environment: "<approved-test-environment>"
  build: "<commit-or-image-digest>"

runtime:
  jdk_vendor_version: "<vendor-and-version>"
  collector: "<collector-name>"
  heap_initial: "<xms>"
  heap_max: "<xmx>"
  container_memory_limit: "<limit>"
  container_cpu_limit: "<limit>"
  gc_logging: "<configuration-reference>"
  jfr_recording: "<artifact-reference>"

workload:
  profile: "<representative-workload-reference>"
  arrival_rate: "<rate>"
  concurrency: "<count>"
  allocation_rate: "<measured-rate>"
  operation_mix: "<profile-reference>"
  operation_id_prefix: "<run-scoped-prefix>"

timeouts:
  client_deadline: "<duration>"
  gateway_timeout: "<duration>"
  application_deadline: "<duration>"
  heartbeat_interval: "<duration>"
  failure_detector_timeout: "<duration>"
  lease_ttl: "<duration>"
  lease_renewal_interval: "<duration>"
  queue_session_or_visibility_timeout: "<duration>"

fault:
  fault_id: "<unique-fault-id>"
  type: "gc-induced-pause | application-thread-stall"
  target_instance: "<instance-reference>"
  trigger: "<allocation-profile-or-test-hook>"
  target_pause_duration: "<duration>"
  observed_pause_duration: "<duration-or-unknown>"
  start_time_utc: "<timestamp>"
  end_time_utc: "<timestamp>"

expected:
  no_duplicate_business_effects: true
  stale_lease_writes_rejected: true
  heartbeat_recovery_deadline: "<duration>"
  membership_recovery_deadline: "<duration>"
  request_outcome_resolution_deadline: "<duration>"
  queue_drain_deadline: "<duration>"
  rto_target: "<duration>"

evidence:
  gc_log: "<artifact-reference>"
  jfr: "<artifact-reference>"
  application_traces: "<artifact-reference>"
  heartbeat_timeline: "<artifact-reference>"
  membership_events: "<artifact-reference>"
  lease_history: "<artifact-reference>"
  queue_metrics: "<artifact-reference>"
  business_reconciliation: "<artifact-reference>"

assessment:
  result: "pass | fail | inconclusive"
  longest_observed_pause: "<duration>"
  request_timeout_count: "<count>"
  missed_heartbeat_count: "<count>"
  node_eviction_count: "<count>"
  duplicate_effect_count: "<count>"
  observed_recovery_time: "<duration>"
  limitations: ["<evidence-gap>"]
~~~

Do not populate assumed numbers in the results report. If the fault hook fails to produce an observable pause or lacks GC evidence, do not conclude it as a successful GC pause experiment.

## 19. Common Mistakes

- **Equating a live process with a healthy service:** application threads may be making no progress. Measure readiness and request progress.
- **Assuming every collector is pause-free:** concurrent collectors still have pause points. Measure on the exact runtime.
- **Increasing timeouts indefinitely:** reduces false positives but slows dead-node detection and recovery.
- **Looking only at average latency:** long pauses primarily impact tail latency. Use histograms/percentiles and affected request counts.
- **Looking only at GC logs:** misses timeouts, evictions, retries, and queue redeliveries at other layers.
- **Calling a thread stall a GC pause:** without GC evidence, record the exact fault type.
- **Using `System.gc()` as a production model:** explicit GC may not represent natural allocation pressure.
- **Retrying with a new key after timeout:** can duplicate already-committed transactions.
- **Allowing old workers to keep writing after lease expiry:** enforce fencing at the final commit point.
- **Running heartbeats on a congested shared executor:** scheduler backlogs can mimic GC pauses. Measure executor lag.
- **Not measuring CPU throttling:** pauses can lengthen due to CPU starvation, not just heap pressure.
- **Ignoring queue session timeouts:** messages can be redelivered while old consumers are still running.
- **Testing only one instance:** misses retry storms and traffic redistribution.
- **Not measuring recovery after the pause:** GC ending does not mean queues and SLOs have stabilized.
- **Changing multiple variables at once:** hinders root-cause attribution and prevents reproducibility.

## 20. Verification Checklist

- [ ] GC pauses are distinguished from process crashes and application-thread stalls.
- [ ] JDK, collector, heap, and container limits are recorded.
- [ ] GC logs/JFR include timestamps and pause durations.
- [ ] Safepoint delays are examined where data is available.
- [ ] Request latency is measured by operation class and percentiles.
- [ ] Timeouts across client, gateway, app, database, and dependencies are mapped.
- [ ] Heartbeat interval and failure detector timeout are specified.
- [ ] Lease TTL, renewal cadence, and fencing tokens are verified.
- [ ] Queue session/visibility timeouts and redeliveries are verified.
- [ ] Timeouts are not mistaken for rollbacks or cancellations.
- [ ] Retries use stable idempotency keys and retry budgets.
- [ ] Node rejoin creates neither dual owners nor stale writes.
- [ ] Load generators and CPU throttling do not distort results.
- [ ] Fault durations cover levels around timeout/heartbeat boundaries.
- [ ] Faults are confirmed by GC evidence when claimed as GC-induced.
- [ ] Retry storms, rebalances, and queue backlogs are monitored.
- [ ] Business invariants are reconciled after every run.
- [ ] Recovery time is measured until the workload stabilizes.
- [ ] SLI/SLOs, RTO, and stop conditions are defined beforehand.
- [ ] PASS/FAIL/INCONCLUSIVE is based on complete evidence.

## 21. Conclusion Criteria

A test passes when pauses are measured and the fault type is accurately identified; impact on request deadlines and tail latency is quantified; heartbeats/failure detectors react per contract; lease expiration prevents stale owners from writing data; queue redeliveries and client retries create no duplicate business effects; nodes safely rejoin the cluster or are evicted in a controlled manner; retries, reconnects, and backlogs do not cause prolonged failure cascades; business outcomes after timeouts can be determined and reconciled; the service recovers within RTO and target SLI/SLOs; and evidence suffices to connect GC pauses with timeouts/heartbeats and the recovery timeline.

- **PASS:** GC evidence matches the fault; the system preserves data invariants; timeout/heartbeat behavior follows contract; recovery meets targets.
- **FAIL:** duplicate/lost effects, stale lease writes, out-of-contract false evictions, retry cascades, or SLO/RTO violations.
- **INCONCLUSIVE:** pause could not be confirmed, missing timestamps/traces, saturated load generator, or unable to distinguish GC from CPU/network/executor bottlenecks.

A prolonged GC pause is an event inside the JVM, yet its consequences can span multiple system layers. Reliable testing must connect pauses to request deadlines, heartbeats, leases, queues, retries, and final data state. Only when every layer has clear timeout budgets, retries preserve idempotency, leases are fenced, and recovery is measured until workload stabilization can a team conclude that the system withstands realistic pauses while meeting reliability objectives.
