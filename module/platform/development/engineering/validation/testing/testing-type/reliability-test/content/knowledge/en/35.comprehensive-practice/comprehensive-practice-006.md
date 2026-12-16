# Running Long-Duration Tests to Detect Unbounded Resource Growth

A service may pass unit tests, integration tests, and even short load tests yet still degrade after hours or days of operation. Memory retained after each request, unclosed file descriptors, steadily accumulating threads, unbounded caches, growing queues, or uncleaned temporary files can cause resources to climb over time. Once process, container, host, or dependency limits are hit, the system begins timing out, restarting, rejecting requests, or failing to recover.

**Long-duration testing (soak/endurance testing)** sustains a representative workload long enough to observe resource lifecycles and detect uncontrolled growth trends. The goal is not merely checking whether CPU or memory is high. You must identify which resource is growing, under what conditions it grows, whether growth is released once work finishes, whether increases are proportional to valid data/work, and whether resources are approaching operational limits.

A graph that rises and falls cyclically may reflect normal garbage collector or cache warm-up behavior. A graph that climbs steadily across cycles without returning to a stable band can indicate a leak or backlog. Therefore, distinguish valid growth, bounded growth, and unbounded growth before drawing conclusions.

## 1. Objectives of Long-Duration Testing

Long-duration testing complements short load tests by observing behavior over time. It helps answer:

- Does post-GC memory stabilize around a level or climb steadily?
- Do thread, socket, file descriptor, and connection counts return to baseline after load drops?
- Are queues and backlogs processed at least as fast as they arrive under normal conditions?
- Do caches, maps, registries, or metric labels grow unboundedly in cardinality?
- Are log files, temp files, dumps, and local data rotated or deleted properly?
- Are retries, timers, listeners, subscriptions, and scheduled tasks canceled upon completion?
- After multiple fault and recovery cycles, do resources return to acceptable states?
- Do SLIs/SLOs degrade over time even while input throughput remains constant?

Scope must align with the reliability testing module's objectives: maintaining SLIs/SLOs, observing dependency faults and overload, verifying fault injection, failover, and recovery capability. A soak test delivers value when resource trends are linked to user behavior and operational evidence.

## 2. Distinguishing Valid Growth, Bounded Growth, and Leaks

Not every increase in resource consumption is a bug. An application may legitimately consume more memory as users, data, or caches grow. What must be verified is whether the increase fits the designed resource model and stays strictly bounded.

| Behavior Pattern | Symptom | Interpretation |
| --- | --- | --- |
| Warm-up | Memory/cache rises initially then stabilizes | Likely normal initialization |
| Cyclical | Resources rise with load then fall when load drops or cleanup runs | Likely bounded behavior if returning to baseline band |
| Bounded cache | Cardinality grows up to cap then eviction holds size steady | Bounded behavior if entries are evicted per policy |
| Growth with valid data | Storage grows proportionally to record count or retention | Expected growth; verify capacity and retention |
| Accumulating backlog | Queue depth/age climbs continuously because processing lags arrival | Insufficient capacity or stalled consumers |
| Leak | Resources past their lifecycle remain retained | Unintended growth |
| Cardinality leak | Maps, cache keys, metric labels, or registries keep adding entries | Unbounded growth in object/series counts |
| Resource handle leak | Sockets, file descriptors, connections, or threads are not freed | OS resources grow with operation count |

A leak may not produce a linear memory curve. For instance, heap jumps in steps when a specific request type arrives; threads grow only during retries; file descriptors climb after every reconnect. Track each resource type separately and correlate with creation/release events.

## 3. Identifying Resources and Limits to Monitor

Before running, list all resources with lifecycles in the application and dependencies. Do not measure heap alone:

| Resource Group | Metrics to Track | Signs Requiring Investigation |
| --- | --- | --- |
| Java heap | Used/committed heap, post-GC live set, allocation rate, GC pauses | Post-GC live set climbs across cycles |
| Native memory | RSS, direct buffers, metaspace, thread stacks, native allocations | RSS grows even when heap stays flat |
| CPU | Utilization, throttling, time in GC, runnable threads | CPU climbs steadily or sustained throttling occurs |
| Threads/tasks | Platform threads, virtual threads, executor active/queued, scheduled tasks | Counts grow unboundedly or fail to drop |
| File descriptors | Open files, sockets, pipes, handle counts | Open count climbs with requests or reconnects |
| Network | Connections, socket states, retransmissions, ephemeral port usage | Abnormal `TIME_WAIT`/`CLOSE_WAIT` or lingering sockets |
| Connection pools | Active, idle, pending, timeouts, create/close rates | Pool exhaustion or connection counts exceed projections |
| Queues | Depth, oldest age, enqueue/dequeue rates, retries/dead-letter | Backlog or message age climbs continuously |
| Caches/registries | Entry count, byte size, evictions, key cardinality | No cap or eviction fails to fire |
| Disk | Logs, temp files, spools, checkpoints, dumps, volume usage | Usage grows outside retention rules |
| External quotas | API quotas, cloud objects, leases, subscriptions | Out-of-process resources are not reclaimed |

Set limits by layer: application, container/cgroup, host, and dependent services. A JVM may report free heap while the container nears its memory limit due to direct buffers, native libraries, or thread stacks. Conversely, committed heap may sit high while post-GC live set stays flat; do not conclude a leak from committed heap alone.

## 4. Establishing Baseline and Resource Budgets

The baseline captures state before the long-duration workload begins. Record:

- Application, JDK, dependency, image, and configuration versions.
- CPU/memory limits, container limits, JVM heap settings, and GC algorithm.
- Instance count, pool sizes, thread/executor limits, and queue capacities.
- Cache maximum sizes, TTLs, eviction policies, and retention.
- Initial data volume, key/record counts, and disk usage.
- Workload rate, concurrency, read/write ratio, and payload sizes.
- Periodic tasks, batch jobs, rotations, backups, and cleanups.
- Measurement start time and telemetry sources.

Resource budgets must be defined upfront. For example, a service with a 2 GiB memory limit allocates budget across heap, metaspace, direct memory, thread stacks, native libraries, and runtime headroom. Never set max heap equal to the entire container memory limit.

Similarly, if the file descriptor limit is 16,384, reserve headroom for inbound/outbound sockets, log files, data files, and system handles. Maximum connections must fit database and broker capacities. Derive these figures from deployment configuration or operational requirements, not illustrative defaults.

## 5. Designing a Long-Duration Workload

The workload must be representative enough to exercise real resource lifecycles. A test sending the same simple request for hours can miss leaks triggered only by a specific endpoint, data type, or error branch.

Workload design should include:

- **Steady load:** throughput and concurrency near regular operating levels to observe baseline trends.
- **Variable load:** peak hours, off-peak hours, and bursts to verify resources scale up and back down with load.
- **Mixed operations:** reads, writes, updates, deletes, searches, uploads, or message processing in realistic proportions.
- **Growing data:** new keys, tenants, sessions, or records to test caches, maps, and indexes.
- **Periodic tasks:** schedulers, batches, token refreshes, log rotations, cleanups, and checkpoints.
- **Controlled dependency faults:** timeouts, connection resets, broker unavailability, or slow APIs to observe retry and cleanup paths.
- **Idle windows:** reducing or halting load to verify resources are reclaimed and backlogs drain.
- **Recovery cycles:** dependency restoration, failovers, or reconnects to detect leaks across repeated state transitions.

Do not enable every fault type at once. First run a fault-free long-duration baseline; then add individual fault profiles or dedicated matrices to isolate attribution. Triggering multiple faults concurrently makes it hard to tell which mechanism drove resource growth.

## 6. Choosing Duration Based on Resource Lifecycles

Duration should not be chosen arbitrarily as "run overnight." It must span the cycles that allocate or release resources:

- GC cycles and high-allocation load phases.
- Cache TTLs and eviction intervals.
- Token, lease, and connection expiration times.
- Log rotations, temp cleanups, and checkpoints.
- Hourly/daily batch jobs or reconciliation schedules.
- Maximum retry/backoff windows and circuit breaker recoveries.
- Credential or DNS cache refresh cycles.
- Retention and cleanup windows for messages, objects, or temporary data.

If a cleanup job runs every 24 hours, a 2-hour test cannot validate that cleanup. When targeting slow cumulative leaks, run long enough for projected growth to exceed measurement noise while remaining inside safe limits.

Structure the test into milestone phases:

1. Startup and warm-up.
2. Stable baseline.
3. Long-duration load.
4. Burst cycles or periodic tasks.
5. Reduced-load/idle phase.
6. Faults and recovery, if in scope.
7. Drain, cleanup, and final state measurement.

Record actual durations of every phase. Exclude warm-up from steady-state windows when estimating post-stabilization trends.

## 7. Distinguishing Heap Leaks from Garbage Collection Behavior

Heap normally rises as objects are allocated and drops when the garbage collector reclaims them. A sawtooth heap-used graph is normal in many applications. Observe the **live set after equivalent GC cycles**, not peak usage alone.

Signals:

- Heap used rises then drops back to a similar band: likely normal allocation churn.
- Post-GC heap climbs steadily across cycles under equivalent workload and data: suspect object retention.
- High allocation rate with flat live set: likely GC pressure rather than a leak.
- Growing GC pauses and old-generation occupancy: investigate object retention, promotion, and reclaimability.
- Flat heap but climbing RSS: investigate native memory, direct buffers, thread stacks, or allocator fragmentation.

To investigate, collect class histograms, heap dumps at comparable checkpoints, or Java Flight Recorder (JFR) recordings. Compare object counts and retained sizes by type over time. Heap dumps may contain sensitive data; restrict access, retention duration, and sharing.

Do not force full GCs repeatedly during the test merely to produce cleaner graphs. Forced full GCs alter system behavior and mask real impact. Use them only during controlled diagnostic captures, documenting exact timestamps and purpose.

## 8. Native Memory, Threads, and File Descriptors

Some leaks live outside the Java heap:

- Direct byte buffers allocated off-heap and held longer than intended.
- JNI or native libraries failing to free memory.
- Metaspace growing when old classloaders are not garbage-collected.
- New threads spawned per request or retry that never terminate.
- Executors, timers, listeners, or callbacks never shut down or unregistered.
- Sockets or file handles left open on error branches.

If post-GC heap stays flat while container RSS climbs, inspect native memory and thread counts. On supported JVMs, Native Memory Tracking (NMT) breaks down allocations by category when properly enabled. Enabling NMT carries overhead and must be noted in test configuration.

Measure file descriptors per process and by handle type if supported by the OS. Some sockets in `TIME_WAIT` naturally linger after closing; persistent `CLOSE_WAIT` often indicates the application failed to close sockets after the peer closed. Inspect trends, ages, and states—not merely total socket count at one instant.

## 9. Unbounded Queues, Retries, and Backlogs

A continuously growing queue is not a classic memory leak, yet still constitutes unbounded resource growth. If enqueue rate exceeds processing rate over time, backlogs, disk spools, and message ages grow until limits break.

Measure:

- Enqueue rate vs. completion/dequeue rate.
- Queue depth and age of the oldest message.
- Consumer concurrency, processing errors, and retry counts.
- Dead-letter counts and poison messages.
- Wait times, timeouts, and backpressure rejections.
- Disk or memory consumed by queues.

Under steady load, backlogs should stabilize around expected ranges or drain after bursts within target windows. If backlog grows linearly while input throughput stays flat, processing capacity is insufficient or consumers are wedged.

Retries can compound this. When a dependency slows, each request can spawn multiple attempts, timers, and retry records. Bound retry counts, retry durations, concurrency, and queue capacities; verify retries are cleaned up when requests finish or deadlines expire.

## 10. Caches, Registries, and Cardinality

Caches and registries often grow with key, tenant, user, URL, or label counts. Growth may be valid as data expands, but requires explicit bounding policies:

- Maximum entry count or byte size.
- TTL or time-to-idle.
- Eviction policies and eviction metrics.
- Key cardinality caps.
- Cleanup when tenants/sessions/users reach end-of-life.
- Handling unreferenced entries.

High-cardinality metric labels also consume telemetry memory and disk. Never put request IDs, user IDs, or unbounded free-form values into metric labels. Long-duration tests should track time-series counts and telemetry storage as workloads generate new identifiers.

A cache can achieve high hit rates yet grow unboundedly if eviction is misconfigured. A registry can retain callbacks or listeners after components unload. Generate realistic lifecycles of keys/sessions/subscriptions, then verify entry counts respect caps or drop after cleanup.

## 11. Disk, Logs, and Temporary Files

Disk growth is easily missed when watching only JVM metrics. Logs, traces, heap dumps, core dumps, temp files, spools, checkpoints, and test data can fill volumes.

Verify:

- Size/time-based log rotation and retention.
- Temp file deletion after requests/jobs finish, including exception paths.
- Cleanup of incomplete multipart uploads or partial files.
- Retention for traces, audits, and debug artifacts.
- Spool and dead-letter storage caps.
- Cleanup of old checkpoints after new ones confirm.
- Volume usage and inode counts if the platform enforces inode limits.

Do not delete logs or data via external scripts mid-test unless that reflects real operational automation. The test should verify the system's own rotation/cleanup policies. If post-test teardown is needed, document it separately so it is not confused with product self-cleanup.

## 12. Measuring Trends and Detecting Unbounded Growth

A single metric snapshot at the end of a test cannot prove stability. Save time series and evaluate trends:

1. Divide the workload into windows with equivalent conditions.
2. Record medians, p95s, or post-GC levels per window depending on resource type.
3. Compute growth slopes over time or per completed operation.
4. Compare against warm-up and baseline phases.
5. Check resources after idle/cleanup phases.
6. Estimate time-to-limit if positive slopes persist.

For example, if RSS grows by an average of 12 MiB per hour during steady state with 600 MiB of headroom remaining, simple linear projection gives roughly 50 hours until headroom hits zero. Treat this only as directional warning; actual rates shift with workload, GC, fragmentation, or cache eviction. Do not treat simple projections as exact forecasts.

Linear regression may be used on a steady-state segment when relationships look roughly linear and residuals lack structure. For cyclical data, use cycle-aligned windows or seasonal models. If step jumps appear, pinpoint the triggering event instead of fitting one straight line across the entire series.

Evaluate signals together:

- Sustained positive slope across multiple windows.
- Failure to return to baseline after idle or cleanup.
- Object/handle counts climbing proportionally with completed operations.
- Degrading SLIs or steadily shrinking headroom.
- Stepwise growth repeating after each fault/recovery cycle.

Do not declare a leak from a single spike. Check telemetry health, unplanned restarts, load changes, scaling events, and scheduled tasks before attributing root causes.

## 13. Designing Checkpoints and Evidence

Checkpoints enable comparing resource states at equivalent milestones. Each checkpoint should record:

- Timestamp and test phase.
- Release, config, JDK, image, and dependency versions.
- Workload rate, concurrency, completed requests/messages, and generated data.
- Heap used/committed and post-GC live set if available.
- RSS/container memory, native memory, threads, and file descriptors.
- Connection pools, queues, cache entries, and disk usage.
- CPU, GC pauses, latency, throughput, and error rate.
- Fault, failover, retry, cleanup, and deployment events.

Place checkpoints at end of warm-up, start of steady state, regular intervals, post-burst, post-idle, post-recovery, and end of test. Consistent sampling rules make comparisons meaningful.

Tag logs and metrics with Run ID/Experiment ID. Keep unique IDs out of metric labels to avoid high cardinality; put them in logs or traces. Store windowed histograms or percentiles alongside raw data needed for investigation per retention policy.

## 14. Procedure for Running a Soak Test

General workflow:

1. Identify at-risk resources, operational limits, and relevant SLIs/SLOs.
2. Select workload, dataset, task cycles, and duration covering targeted lifecycles.
3. Lock release, config, JDK, image, and dependency versions.
4. Verify telemetry, alerts, dashboards, and stop conditions before starting.
5. Run warm-up; record checkpoint and exclude from steady-state analysis if appropriate.
6. Run steady load long enough, collecting periodic checkpoints.
7. Introduce bursts, idle windows, or periodic tasks per schedule.
8. If using fault injection, run bounded fault profiles individually and log timestamps.
9. Restore dependencies; verify retries, pools, queues, and resource handles clean up properly.
10. Reduce or stop input load; observe draining, cleanup, and final resource states.
11. Evaluate trends, slopes, headroom, SLIs/SLOs, and remaining margins.
12. Archive logs, metrics, configurations, and evidence needed to reproduce.

Do not restart the application mid-test if the goal is detecting cumulative resource growth within a single process. If restarts are part of the scenario, document them clearly because restarts mask leaks and reset counters.

## 15. Safe Stop Conditions

Soak tests can exhaust resources and crash processes or hosts if leaks run unchecked. Configure automated stop conditions upfront:

- Memory or disk crosses safety thresholds.
- File descriptors, threads, or connections approach limits.
- Queue age/backlog exceeds maximum allowed caps.
- Error rate, timeouts, or latency exceed hard limits.
- Databases, brokers, or shared services suffer out-of-scope impact.
- Telemetry drops long enough to prevent safe observation.
- Maximum duration or test budget expires.

Stop conditions require an owner, load-shedding actions, fault-removal steps, and evidence preservation. Stopping safely does not mean passing; stopping because resources hit thresholds typically indicates failure or inconclusive results depending on defined criteria.

## 16. Example: Detecting Unregistered Listeners

Suppose every time a user opens a tracking session, the application registers a listener on an event bus. When the session closes, the listener should be removed. A bug on the timeout branch skips unregistering the callback.

In short tests, few sessions run, so memory growth is negligible. In a soak test:

1. Open and close sessions at a steady rate.
2. Record registered and unregistered listener counts.
3. Track live listener count, heap live set, and retained callbacks.
4. After each window, compare closed sessions against surviving listeners.
5. Run an idle phase to verify cleanup.

If surviving listeners grow proportionally with closed sessions, that is strong evidence of resource retention. A heap dump reveals reference paths from the registry to callbacks and session objects. After fixing, rerun the identical workload and verify listener counts return to baseline.

## 17. Example: Queue Growth While Requests Still Succeed

An API accepts events and returns HTTP 202 as soon as the message enters a queue. Consumers process slower than the enqueue rate. In a 10-minute load test, the queue grows slightly; in an 8-hour soak test, queue depth and oldest message age climb continuously.

Investigation compares enqueue rate against completion rate, consumer lag, retries, and downstream errors. Even with high API success rates, climbing queue age means the service misses business objectives. Remediation may require backpressure, admission throttling, scaling consumer capacity, or fixing bugs stalling consumers.

After stopping load, observe whether the queue drains and how long it takes. If the queue stays stuck, check poison messages, retry loops, consumer deadlocks, or downstream limits. Track which messages completed, remain pending, or moved to dead-letter to ensure zero loss or duplicate processing.

## 18. Scenario Matrix to Test

| Scenario | How Generated | Expected Evidence |
| --- | --- | --- |
| Heap retention | Create/close objects under sustained workload | Post-GC live set stabilizes or follows explained trend |
| Native memory growth | Allocate buffers or exercise valid native paths | RSS/NMT stays bounded; native resources freed |
| Thread leak | Repeated tasks, timeouts, or retries | Thread/task counts stay capped and drop after cleanup |
| File descriptor leak | Open/close files and sockets across requests | Open handles stay flat; error paths close resources too |
| Connection leak | DB load with mid-transaction errors | Pool active/pending returns to normal band |
| Queue backlog | Faster enqueue or controlled slow consumers | Backpressure, backlog, and queue age respect limits |
| Cache cardinality | Create many keys/sessions/tenants | Max size, TTL, and eviction keep cache within budget |
| Metric cardinality | Generate varied request IDs or label values | Time-series count does not grow unboundedly per ID |
| Disk growth | Generate logs, temp files, spools across cycles | Rotation, retention, and cleanup stay within disk budget |
| Retry accumulation | Periodic dependency timeouts | Bounded retries; timers and pending requests cleaned up |
| Scheduled cleanup | Run across one or more scheduler cycles | Expired resources reclaimed on schedule |
| Repeated fault/recovery | Controlled cycles of restarts, reconnects, failovers | Zero cumulative growth across cycles |

Each scenario needs its own workload, duration, thresholds, stop conditions, and pass/fail criteria. Rely on a single resource metric as a proxy only with proof it covers the risk; combining multiple signals is usually required.

## 19. Result Evaluation Criteria

A soak test can be evaluated across three dimensions:

**Resource stability**

- Bounded resources stabilize or grow only per expected model.
- No sustained positive slope after excluding warm-up and valid cycles.
- After idle/cleanup, resources return to baseline band or defined levels.
- Sufficient headroom remains for target load and expected variance.

**Service behavior**

- SLIs/SLOs stay within thresholds across the test window.
- Latency and error rates do not degrade over time.
- Queues and backlogs do not accumulate past limits.
- Retries, timeouts, and circuit breakers do not form amplification loops.

**Recovery capability**

- After dependency errors, old resource handles are released.
- Pools, workers, queues, and caches return to operational state.
- Multiple fault/recovery cycles produce no cumulative growth.
- Data and work reconcile accurately.

If telemetry drops, infrastructure outside scope stops the test, or duration fails to span required cycles, mark the result inconclusive. Never mark a run as passing solely because the process did not crash.

## 20. Common Pitfalls

- Running long durations with unrepresentative workloads that never trigger real resource lifecycles.
- Using committed heap instead of post-GC live set to diagnose leaks.
- Ignoring native memory, threads, sockets, file descriptors, and disk.
- Mistaking bounded cache warm-up for a leak without checking caps/eviction.
- Failing to monitor queue age and completion rate.
- Restarting processes mid-test, erasing evidence of accumulated resources.
- Skipping baselines or checkpoints, making trend computation impossible.
- Merging warm-up, bursts, and steady state into a single trend line.
- Applying linear regression blindly to cyclical or step-change series.
- Omitting stop conditions, letting tests impact shared hosts or dependencies.
- Checking resources only at the very end while ignoring growth and recovery phases.
- Treating survival without crashing as passing even when headroom nears zero or SLOs degrade.

## 21. Long-Duration Testing Checklist

- [ ] Resources and limits across process, container, host, and dependencies listed.
- [ ] Baseline, resource budgets, and SLIs/SLOs defined upfront.
- [ ] Workload covers operations, data growth, bursts, idle windows, and periodic tasks.
- [ ] Duration spans relevant TTL, cleanup, rotation, retry, and batch cycles.
- [ ] Warm-up excluded from steady-state analysis windows.
- [ ] Heap live set, native memory, RSS, threads, FDs, sockets, and pools monitored.
- [ ] Queues, caches, registries, metric cardinality, and disk monitored.
- [ ] Checkpoints and Run IDs enable comparing equivalent phases.
- [ ] Trends evaluated alongside workload, cycles, and change events.
- [ ] Idle/cleanup phases confirm expired resources are reclaimed.
- [ ] Repeated fault/recovery cycles produce zero cumulative growth.
- [ ] Safe stop conditions and responsible owners defined.
- [ ] SLIs/SLOs, headroom, and data evidence reconciled.
- [ ] Duration and telemetry limitations documented in the report.

Long-duration testing delivers value when it proves resources remain stable over time under representative load, or pinpoints exactly which resource is growing and why. Measure both heap and native/system resources, watch queues/caches/disk, run through cleanup and fault-recovery cycles, and compare trends against headroom and SLIs/SLOs. Doing so lets teams catch leaks and backlogs early before they escalate into user-facing outages.
