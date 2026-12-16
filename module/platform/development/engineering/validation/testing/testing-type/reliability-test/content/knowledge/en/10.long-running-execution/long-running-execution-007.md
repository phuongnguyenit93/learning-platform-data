# Comparing Freshly Started vs. Long-Running Processes

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish the behavior of a freshly started process from a process that has served load over a long period.
- Recognize the impact of warm-up, JIT compilation, caches, connection pools, and transient post-restart states.
- Detect cumulative degradation such as memory leaks, growing threads/file descriptors, backlogs, bloated caches, or expired connections.
- Design controlled comparisons between fresh processes and long-running processes.
- Evaluate performance, data correctness, SLIs/SLOs, and recovery capability across stages of the process lifecycle.

## 1. Why Compare Fresh Processes with Long-Running Processes

A short test typically starts an application, sends a batch of load, and measures latency, throughput, and error rates. Those results describe a very specific stage in the process lifecycle. After serving for hours or days, the process may occupy a different state: code has been JIT-compiled, caches have warmed up, connection pools have been exercised and recycled, queues have traversed multiple cycles, periodic jobs have run, and resources may have accumulated.

Consequently, the exact same workload can yield different results depending on when measurements occur. A fresh process may be slower due to empty caches or unoptimized JIT paths. A long-running process may be faster thanks to warmed state, yet slower and less stable due to resource leaks, unbounded cache growth, stale connections, or accumulated background work.

Reliability testing must answer two separate questions:

1. **After startup, does the system reach a stable serving state within an acceptable timeframe?** This concerns startup, warm-up, and initial load-acceptance capability.
2. **After serving continuously for an extended duration, does the system keep responding accurately and staying within SLOs?** This concerns cumulative degradation, long-lived state, and recovery.

Do not let results from one stage represent the entire lifecycle. A service may achieve great p95 right after warm-up yet leak memory after 12 hours; another may stay stable for days yet throw timeouts during the first few minutes after a restart.

## 2. States That Change with Process Age

Process age is the elapsed time since the process was created. It is not synonymous with system age or data age. A brand-new process can connect to a long-lived database, cache, or broker; conversely, an aged process might be moved to a fresh node or see a dependency restart. When designing tests, document which states are reset and which are preserved.

| Component/State | Freshly started process | Long-running process | Risks to test |
| --- | --- | --- | --- |
| JIT and runtime | Some code paths are not yet compiled or fully optimized. | Hot paths may be optimized; runtime profiles have accumulated. | Elevated initial latency or shifts across the warm-up phase. |
| In-memory cache | Cache is empty or holds only partial data. | Cache holds hot data, but may grow large or retain stale entries. | Startup cache misses; memory growth, stale data, or evictions over long runs. |
| Connection pools | Connections are opened gradually on demand. | Connections are reused; some may become stale or expire. | Post-restart connection storms, stale connections, pool leaks, or timeouts. |
| Heap and garbage collection | Heap contains few application objects; GC profile is not yet representative of steady load. | Long-lived objects, age distributions, and GC cycles have shifted. | Object leaks, lengthening GC pauses, or steadily rising post-GC heap. |
| Threads and file descriptors | Initial thread and handle counts are typically low. | May grow due to unclosed tasks, listeners, sockets, or resources. | Thread leaks, FD leaks, OS limit exhaustion. |
| Queues and background tasks | Initial backlog may be zero. | Scheduled jobs, retries, and backlogs have spanned multiple cycles. | Accumulating queues, retry storms, duplicate or missed jobs. |
| DNS, TLS, and credentials | Fresh DNS cache and TLS connections are established. | DNS cache, sessions, certificates, or credentials may near expiration. | Stale addresses, handshake failures, mid-run token/certificate expiration. |
| Business state | New process has no local state from earlier requests. | May retain sessions, caches, or temporary buffers. | Loss of unpersisted state on restart or inconsistent local data. |

The key distinction is between **process-local state** and **durable external state**. A restart clears in-memory caches and thread-locals, yet typically preserves data in databases, brokers, or object storage. Comparisons are meaningful only when these states are explicitly documented.

## 3. Behavior of a Fresh Process: Startup and Warm-Up

### 3.1 Startup Is More Than Process Existence

A process may have started yet still not be ready to serve fully. Startup steps often include reading configuration, initializing dependency injection, opening connections, loading metadata, restoring checkpoints, registering consumers, and running health checks. If readiness turns green too early, load balancers may route traffic before dependencies or caches are ready.

Distinguish these milestones:

- **Process start:** the OS creates the process or the container starts running.
- **Application initialized:** the application completes mandatory initialization steps.
- **Ready:** the service satisfies traffic-receiving conditions per its readiness contract.
- **Warm:** frequently used execution paths reach representative operating state—such as warm caches or stabilized JIT.

Ready and warm do not have to occur at the exact same instant. Do not delay readiness indefinitely just to fill caches; instead, define which capabilities must be ready immediately and which can warm gradually after taking traffic.

### 3.2 Warm-Up Can Skew Measurements

In JIT runtimes, frequently executed code is optimized after an initial execution phase. Caches also need real requests or preloading to populate. Connection pools may expand incrementally. Latency during the first few minutes is therefore rarely representative of steady state.

A benchmark should clearly separate:

1. **Warm-up period:** generate representative load without including it in the primary measurement window.
2. **Measurement period:** measure once indicators reach predefined stability conditions.
3. **Cool-down or recovery period:** reduce load and observe the system returning to normal state.

Warm-up exit conditions should rely on metrics rather than a fixed number of minutes. For example, p95 and throughput across consecutive windows no longer fluctuate widely, cache hit ratios stabilize, and GC behavior settles. Specific thresholds must match the workload and SLOs.

### 3.3 Restarts Can Generate Secondary Load

When multiple instances restart simultaneously, they may concurrently open database connections, populate caches, register consumers, or run health checks. This creates connection storms or cache stampedes, overloading dependencies even without an increase in user traffic.

Tests should check:

- Simultaneous startups versus staggered rolling deployments.
- Whether readiness/liveness probes accurately reflect application state.
- Whether connection creation rate limits, backoff, and jitter exist on retries.
- Whether caches use preloading or single-flight coalescing so concurrent requests do not stampede origin stores.
- Whether the system retains enough capacity while a subset of instances is restarting.

## 4. Behavior of a Long-Running Process

### 4.1 Cumulative Resource Degradation

Certain failures emerge only after many processing cycles:

- Unneeded objects remain referenced, driving post-GC heap gradually upward.
- Threads, timers, executors, or listeners are created without being stopped.
- File descriptors, sockets, or database connections are left unclosed or unreturned to pools.
- Cache cardinality grows by user or key without proper eviction.
- Retry queues and background tasks accumulate faster than processing capacity.
- Log buffers, metric labels, or trace exporters retain excessive data in memory.

To catch these, inspect trends over time rather than a single end-of-test value. For instance, steady RSS growth might reflect growing workload; cross-check load, post-GC heap, native memory, and connection counts to find the cause. Heap rising while load rises does not prove a leak; a stronger indicator is post-GC heap or live object counts rising continuously under steady load.

### 4.2 Expiring State and Dependencies

A long-running process may retain transient state longer than intended: DNS caches, connection pools, credentials, tokens, TLS sessions, or configuration metadata. A system may run fine for the first hour and then fail when certificates or tokens expire, DNS entries change, or pools hold connections already closed server-side.

Long-running tests should cover at least one critical expiration cycle if within test scope. When waiting for real expiration is infeasible, use a test environment with shortened lifetimes or simulate expired responses while explicitly documenting the simulation.

### 4.3 Periodic Tasks and Business Cycles

Some bugs surface only after schedulers traverse multiple cycles: duplicate job runs, stale checkpoints, climbing retries, cleanup jobs deleting valid data, or schedules shifting across time zones. Inspect outcomes across multiple cycles and reconcile data after each phase.

If the service consumes messages, track consumer lag, redelivery counts, dead-letter queues, and backlog drain times. If it runs batch jobs, test idempotency when jobs retry or processes restart mid-execution.

## 5. Fair Comparison Matrix

To compare a fresh process against a long-running process, clearly specify which variables remain fixed. A simple design uses three states:

| Test state | How to prepare | Primary question |
| --- | --- | --- |
| Fresh start | Launch a new process; record external cache and dependency states. | How do startup, readiness, and initial performance behave? |
| Warm steady state | Run representative workload until metrics stabilize. | What is serving capacity under normal conditions? |
| Aged process | Keep the same process running across extended time, job cycles, and defined load. | Are there degradation, resource accumulation, or time-based errors? |

To isolate the effect of process age alone, do not simultaneously change application versions, configurations, machine types, datasets, and loads. Maintain identical workload profiles, payload mixes, resource limits, and environments. Document unavoidable differences such as cache state or connection counts, since those may be the very variables under study.

### 5.1 Do Not Confuse Process Age with Cache Age or System Age

Separate causes with targeted test runs:

- **Fresh process, warm external cache:** restart the application while preserving Redis or shared caches. This isolates process effects from external caches.
- **Fresh process, cold external cache:** flush shared caches in the test environment before starting the app. This measures cold-cache impact, though origin store load risks must be controlled.
- **Aged process, warm local cache:** continue using the current process post-warm-up.
- **Aged process after multiple cycles:** keep running across scheduled jobs, expirations, and planned failure scenarios.

Never flush shared caches or data in live user-facing environments to create cold states. Data-clearing actions must stay strictly scoped inside test environments.

### 5.2 Run Ordering and Repetition

If fresh runs always execute first and aged runs second, differences might stem from environmental drift or time-of-day effects. Where possible, repeat tests across equivalent instances, alternate run ordering, or perform multiple iterations to reduce confounding variance.

Log timestamps, versions, image digests, configurations, nodes, replica counts, loads, cache states, and events throughout the test. If an instance is rescheduled onto a different node, record that change before comparing.

## 6. Metrics to Compare

Do not compare only CPU and average latency. Choose metrics covering performance, reliability, and data correctness.

| Category | Metrics or evidence | How to interpret |
| --- | --- | --- |
| Startup | Process start time, time-to-ready, time-to-first-success | Distinguishes process existence from ability to complete valid transactions. |
| Latency | p50, p95, p99, max, and timeouts per endpoint/journey | Identifies tail latency and onset of degradation. |
| Throughput | Arrival rate, completion rate, successful business operations | Ensures requests complete properly rather than merely being accepted. |
| Memory | Heap used/after GC, RSS, native memory, allocation rate | Uncovers cumulative growth trends and separates heap from off-heap memory. |
| Runtime | GC count/pauses, thread count, deadlocks, file descriptors | Detects GC pressure, thread leaks, or handle exhaustion. |
| Connections | Pool active/idle/wait, connection creations, timeouts, resets | Identifies pool exhaustion, stale connections, or connection storms. |
| Cache | Hit/miss, evictions, size, entry counts, stale responses | Evaluates warm-up and cache growth by process age. |
| Queues | Queue depth, consumer lag, retries, dead-letter, oldest age | Catches backlogs and post-load drain capability. |
| Infrastructure | CPU throttling, memory pressure, restarts, disk/network errors | Separates application bugs from platform limits. |
| Correctness | Missing/duplicate records, invalid transaction states, event reconciliation | Confirms extended runs do not corrupt business data. |

Evaluate SLIs/SLOs per stage. A fresh process may show briefly higher latency while still meeting committed time-to-ready targets; an aged process may show strong throughput while breaching valid transaction ratios due to stale data or duplicate events. Examine both service outcomes and business outcomes.

## 7. Test Design Procedure

1. **Select representative business flows.** Identify read/write operations, dependencies, data, and invariants to preserve.
2. **Define states to compare.** Specify fresh process, warm steady state, or aged process; explicitly note whether caches, databases, brokers, and dependencies are reset or preserved.
3. **Lock the workload.** Use identical arrival rates or virtual users, payload mixes, think times, and durations across corresponding comparisons.
4. **Capture initial baseline.** Save runtime, resource, latency, throughput, queue depth, and data state metrics before starting.
5. **Criteria-based warm-up.** Define metric stability criteria to start the measurement period; do not arbitrarily discard slow startup phases if startup itself is under test.
6. **Execute long run.** Maintain planned load across scheduler cycles, cache expirations, and connection lifetimes under test.
7. **Inject controlled faults if relevant.** For example, simulate dependency timeouts, restart an instance, or sever connections in a defined window; observe both aged and fresh processes during recovery.
8. **Reconcile data.** Check confirmed transactions, events, retries, duplicate/missing records, and final states.
9. **Compare and conclude.** Cross-check equivalent measurement windows, identify trends, SLO breaches, and evidence supporting hypotheses.

Establish stop conditions prior to running, such as error rate thresholds, near-limit memory, filling disks, runaway backlogs, or corrupted business data. If a stop condition triggers, stop raising load or injecting faults and recover per the runbook.

## 8. Example: Comparing Freshly Started vs. 24-Hour Aged Checkout Service

Suppose a checkout service runs on the JVM, using a local cache, a database connection pool, and a scheduler cleaning up pending payment orders.

**Fresh run:** deploy a fresh instance while keeping the database and broker intact. Record time from process start to readiness and first successful transaction. Run a representative workload through warm-up, then measure p95/p99, throughput, cache hits, connection pools, and GC.

**Aged run:** keep the identical version and configuration running for 24 hours with the same cyclic load profile. Include multiple scheduler runs and credential/connection renewal points if within scope. Record periodic metrics, especially post-GC heap, RSS, thread counts, FDs, cache size, pool waits, and consumer lag.

**Comparison:**

- If the fresh run has elevated p99 that drops as cache hits and JIT stabilize, this points to a warm-up effect. Inspect time-to-stable and decide whether readiness needs adjustment.
- If the aged run shows post-GC heap climbing across windows under steady load, inspect object retention and cache cardinality.
- If the aged run shows rising pool waits and connection resets, inspect connection lifecycles, idle timeouts, validation, and retries.
- If the aged run shows queue depth rising after each scheduler cycle, inspect job overlaps, processing speed, and idempotency.
- If restarts spike errors on remaining instances, inspect connection storms, cache stampedes, and reserve capacity.
- Finally, reconcile order counts, payment statuses, and emitted events. Do not accept good latency numbers if data is missing or duplicated.

An illustrative result table may look like this; numbers solely demonstrate how to compare:

| Metric | Fresh after warm-up | Aged after 24 hours | Follow-up question |
| --- | ---: | ---: | --- |
| p95 latency | 180 ms | 260 ms | Did queue waits or GC pauses increase? |
| p99 latency | 420 ms | 1,100 ms | Is tail latency tied to job cycles or pool waits? |
| Post-GC heap | 1.2 GB | 2.1 GB | Which objects are retained and is the cache bounded? |
| Thread count | 95 | 148 | Are executors/listeners created repeatedly? |
| Pool wait p95 | 4 ms | 75 ms | Are connections stale or unreturned to the pool? |
| Invalid/duplicate transactions | 0 | 3 | Do retries, schedulers, or event handlers violate idempotency? |

Differences are signals to investigate. Collect multiple runs or equivalent windows before concluding causality.

## 9. Recovery and the Effect of Restarts

Restarts are a common operational mitigation, yet they do not automatically prove a bug is solved. A restart frees leaked local resources and temporarily improves metrics. If the underlying cause persists, symptoms will reappear after some time or number of work cycles.

During testing, observe:

- Time from restart until the instance becomes ready and completes valid transactions.
- Failed requests during the transition and traffic shifting across healthy replicas.
- Connections, cache preloading, consumer rebalancing, and backlog once the instance returns.
- Whether in-flight requests at restart time are lost, duplicated, or left in indeterminate states.
- Whether resources return to normal levels post-restart and whether they continue climbing with process age.

If a restart temporarily relieves resource exhaustion, measure the time until symptoms recur. Recurrence intervals provide valuable evidence for estimating accumulation rates and setting alert schedules, though they never replace finding the root cause.

## 10. Common Comparison Mistakes

| Mistake | Why it skews conclusions | Remedy |
| --- | --- | --- |
| Comparing un-warmed fresh runs with aged steady state | Mixes startup effects with process age effects. | Report startup, warm-up, and steady state separately; compare equivalent windows. |
| Restarting caches/databases too while calling it a fresh process | Multiple variables shift simultaneously, obscuring root causes. | Track and control process state, cache state, and persistent state separately. |
| Checking only current heap | Heap fluctuates with GC and workload. | Track post-GC heap, allocations, RSS, and multi-window trends. |
| Stopping soak tests before key jobs or expirations | Misses time-dependent failures. | Choose durations covering relevant cycles or document simulations explicitly. |
| Using restarts to mask symptoms | Resources reset temporarily while cumulative bugs persist. | Measure recurrence time and locate retained objects/resources. |
| Comparing only average latency | Tail latency, rare errors, and data drift stay hidden. | Compare p95/p99, error rates, queues, resources, and business outcomes. |
| Ignoring secondary post-restart load | Connection storms or cache stampedes can trigger fresh outages. | Test rolling restarts, retry caps, and headroom capacity. |

## 11. Pre-Acceptance Checklist

- [ ] Clearly defined process age and states of caches, databases, brokers, nodes, and dependencies.
- [ ] Separated process start, application initialized, ready, and warm milestones.
- [ ] Warm-up and measurement periods have clear start/end criteria.
- [ ] Workload, payload mix, resources, and versions are held equivalent across comparisons.
- [ ] Monitored trends in post-GC heap, RSS, GC pauses, threads, FDs, connection pools, caches, and queues.
- [ ] Run duration covers the job, retry, or expiration cycles under test.
- [ ] Evaluated connection storms, cache stampedes, and serving capacity during restarts.
- [ ] Checked in-flight transactions, durable data, and events after restarts.
- [ ] Evaluated SLIs/SLOs separately at startup, steady state, and aged process stages.
- [ ] Conclusions rest on multiple equivalent measurement windows with reproducible evidence.

## Conclusion

Fresh processes are shaped by startup, cold caches, JIT compilation, and initial connection establishment; long-running processes benefit from warmed state yet risk resource accumulation, stale data, and cyclic failures. Reliable comparisons separate process age from cache and dependency state, hold workloads equivalent, measure trends over time, and verify business data after restarts. In doing so, tests expose both startup problems and degradation that emerges only after extended operation.
