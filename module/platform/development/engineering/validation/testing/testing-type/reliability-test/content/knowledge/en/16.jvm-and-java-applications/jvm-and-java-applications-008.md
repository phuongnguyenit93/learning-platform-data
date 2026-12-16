# Java Flight Recorder, GC Logs, and Thread Dumps for Diagnostics

Restarting a JVM may clear a transient faulty state, but it can also wipe out crucial evidence about the root cause. In a stateful application with multiple dependencies, a restart also impacts in-flight requests, transactions, message consumers, connection pools, caches, and in-memory sessions. Seeing only that the new process starts and health checks turn green leaves the team blind to why the old JVM degraded or whether the application actually recovered cleanly.

Java Flight Recorder (JFR), GC logs, and thread dumps offer three complementary diagnostic views: JFR records runtime events over time; GC logs explain memory activity and pauses; thread dumps show which threads are running, waiting, or blocked at a point in time. Correlating them with application logs, metrics, restart timestamps, and dependency states enables teams to pinpoint causes before restart and verify behavior afterward.

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, these evidence sources support reliability testing of Java applications during dependency failures, overload, long-running tests, and recovery. This lesson focuses on controlled collection of JFR, GC logs, and thread dumps, especially in JVM restart scenarios where applications hold state or depend on databases, brokers, caches, and external services.

## 1. Why Evidence Must Be Collected Before and After Restart

Restarts wipe away the runtime state that caused the incident. Once the new process boots, deadlocked threads are gone, the old heap is gone, connection pools are recreated, and queue consumers may be rebalanced. Failing to collect evidence before stopping the JVM forfeits the chance to diagnose the cause.

Questions to answer before restart:

- Was the JVM slow due to GC pauses, allocation pressure, lock contention, thread pool exhaustion, or dependency latency?
- Which threads were `RUNNABLE`, `BLOCKED`, `WAITING`, or holding key locks?
- How did heap, old generation, metaspace, and allocation rate change before degradation?
- Which requests or messages were in-flight; had transactions committed or were they pending?
- Did the JVM lose connectivity to the database/broker, or were dependencies healthy while the client pool was exhausted?

After restart, continue answering:

- Did the new JVM start and achieve readiness within targets?
- Did connection pools, broker consumers, caches, and dependencies reconnect stably?
- Were in-flight messages or requests from before the restart lost, duplicated, or left in an incomplete state?
- Did GC, threads, and latency return to baseline after warm-up?
- Were there restart loops, memory leaks, queue backlogs, or connection leaks after recovery?

A solid evidence bundle covers before, during, and after the restart. Capturing JFR only after the new JVM boots cannot explain what happened in the old process; capturing thread dumps only before restart does not prove the application recovered.

## 2. Roles of JFR, GC Logs, and Thread Dumps

| Evidence Source | Primary Observations | Diagnostic Questions |
|---|---|---|
| Java Flight Recorder | JVM events, CPU, allocations, locks, I/O, class loading, GC, and custom events | What did the JVM spend time doing during the degradation window? |
| GC log | GC cycles, pre/post-GC heap, pauses, promotion, concurrent cycles, and safepoints | Did memory or GC cause latency, long pauses, or resource pressure? |
| Thread dump | Stack traces, thread states, monitors/locks, deadlocks, and thread pools | Where were threads running, waiting on dependencies, contending on locks, or stuck? |
| Application log | Requests, dependency errors, transactions, restart hooks, and lifecycle | Which business events occurred around JVM termination? |
| Metrics | CPU, RSS, heap, pauses, request latency, pools, queues, and restart time | What was the severity of impact and duration of recovery? |

No single source explains an entire incident alone. JFR provides a time-based runtime picture yet needs logs/metrics to establish business impact. GC logs show collection timing and types yet do not explain which lock a specific request waited on. A thread dump is a single snapshot; consecutive dumps are needed to distinguish long-term stuck threads from normal waiting.

## 3. Java Flight Recorder: Recording Runtime Activity

JFR is an in-JVM event recording mechanism with timestamps, metadata, and configurable detail levels. A recording can capture CPU, thread scheduling, allocation, garbage collection, monitor contention, file/socket I/O, class loading, and application-emitted events.

JFR is useful when you need to:

- Find periods of high CPU and pinpoint CPU-consuming methods or threads.
- Inspect allocation rates, object allocation hot spots, and object creation pressure.
- Identify lock contention or blocked threads.
- Correlate GC pauses with request latency.
- Analyze slow I/O or abnormal class-loading activity.
- Compare the JVM before and after restart under the same workload.

### Continuous Recording and Ring Buffers

For long-running applications, you can maintain a disk-backed recording bounded by age/size to retain the most recent window. This is helpful when incidents strike unexpectedly: teams can dump the stored recording prior to restart. Check disk capacity, write permissions, and rotation so recordings never fill the disk.

JFR offers configurations such as `default` and `profile`; `profile` typically collects finer detail and may incur higher overhead and storage size. Choose settings based on goals, JDK version, and verified overhead budgets. Never turn on all events or high-detail stack traces in production without evaluating impact.

Example `jcmd` usage on JFR-capable JDKs:

```bash
# Check existing recordings
jcmd <pid> JFR.check

# Start a recording bounded by age and size
jcmd <pid> JFR.start name=Reliability settings=profile disk=true maxage=30m maxsize=256m dumponexit=true

# Dump the recording before restart
jcmd <pid> JFR.dump name=Reliability filename=/var/tmp/reliability-before-restart.jfr

# Stop the recording if no longer needed
jcmd <pid> JFR.stop name=Reliability
```

These commands are examples; exact syntax and support depend on JDK version, attach permissions, and runtime configuration. Run `jcmd <pid> help JFR.start` on the actual running JDK. Ensure output directories exist, have enough capacity, and are protected under data policies.

### Reading JFR by Question, Not Just Dashboards

When analyzing, isolate the exact time range and run ID. Key event groups include:

- **Execution/CPU:** which threads consumed CPU, and were there hot methods or abnormal loops?
- **Allocation:** which object types were allocated heavily, and did allocation rate spike?
- **Garbage Collection:** did GC pauses and cycles align with request latency?
- **Monitor/lock contention:** which threads waited on monitors, and which locks were contended?
- **Thread park/sleep:** did pools have many threads waiting or held by dependencies?
- **Socket/file I/O:** did I/O operations experience high latency or unusual errors?
- **Class loading/JIT:** did startup or warm-up spend excessive time in class loading or compilation?

JFR can include custom application events. For instance, a service might emit a `PaymentCall` event with a synthetic operation ID, dependency name, and duration. Never log tokens, personal data, or sensitive payloads in events. Custom events bridge runtime internals and business flows, provided schemas stay stable and data stays safe.

## 4. GC Logs: Understanding Memory Activity and Pauses

GC logs record collection cycles, pre/post-GC heap sizes, pause durations, concurrent phases, and safepoints. On modern JVMs, unified logging is configured via `-Xlog`.

Example configuration for JDKs supporting unified logging:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Key components:

- `gc*`: captures tags related to garbage collection.
- `safepoint`: records safepoint events to analyze JVM pauses.
- `time,uptime`: includes wall-clock timestamps and JVM uptime.
- `filecount` and `filesize`: caps file count and individual file size for rotation.

Exact syntax may vary by JDK/vendor. Verify the JVM accepted the flags, log files are created, and rotation works. Never allow GC logs to grow unboundedly on container or host filesystems.

### Signs to Analyze

- **Long pauses:** stop-the-world times increase and coincide with p99 latency or timeouts.
- **High allocation rate:** the application creates objects faster than collection reclaims them, triggering frequent GCs.
- **Increased promotion:** long-lived objects promote to old generation; may reflect growing caches, object retention, or shifting workloads.
- **Old generation not shrinking:** after appropriate GC cycles, heap keeps rising; combine with JFR/heap analysis to distinguish memory leaks from large working sets.
- **Frequent Full GCs:** may indicate heap pressure, allocation patterns, explicit GC, or collector settings.
- **Growing metaspace:** classloaders or dynamic class generation may keep classes loaded longer than intended.
- **Safepoint delays:** time-to-safepoint can introduce pause time beyond the reported GC time itself.

Do not diagnose a memory leak from one heap snapshot or one GC cycle. Compare trends across multiple cycles under identical workloads and elapsed post-warm-up times. A high post-GC heap may be a valid working set; seek proof of object retention or unbounded growth.

## 5. Thread Dumps: Thread States and Stacks

A thread dump snapshots threads at a point in time: names, IDs, states, stack traces, and lock/monitor relationships. Use `jcmd`:

```bash
jcmd <pid> Thread.print -l > /var/tmp/threads-before-1.txt
```

To catch persistent issues, take multiple dumps a few seconds apart within the same window, system conditions permitting:

```bash
jcmd <pid> Thread.print -l > /var/tmp/threads-before-1.txt
# Wait briefly per runbook and capture subsequent snapshots
jcmd <pid> Thread.print -l > /var/tmp/threads-before-2.txt
jcmd <pid> Thread.print -l > /var/tmp/threads-before-3.txt
```

Never conclude a thread is hung from a single dump. Threads normally enter `WAITING` or `TIMED_WAITING` when awaiting queues, timers, or pools. Compare stacks across multiple snapshots and correlate with requests/metrics.

Common thread states:

| State | General Meaning | What to Examine |
|---|---|---|
| `RUNNABLE` | Thread is running or ready to run in the JVM | CPU hot loop, syscall, or actually consuming CPU? |
| `BLOCKED` | Waiting to acquire a monitor lock | Which thread holds the lock; lock contention or deadlock? |
| `WAITING` | Waiting indefinitely for a condition | Which queue, future, latch, lock, or coordination? |
| `TIMED_WAITING` | Waiting with a timeout | Sleep, timed wait, socket/client timeout, or backoff? |
| `TERMINATED` | Thread has exited | Are any thread pools/tasks depleted or failing to respawn? |

Notable signs:

- Multiple threads waiting on a monitor held by a single thread.
- Request threads `BLOCKED` on a shared lock.
- Many workers inside socket read/connect calls to the same dependency.
- Pool out of idle workers; task queues climbing.
- JVM-detected deadlocks or circular lock-dependency chains.
- Scheduler/background task threads making zero progress across multiple dumps.

Thread dumps can expose thread names, SQL, URLs, usernames, or stack/argument values. Treat them as sensitive artifacts: restrict access and redact when necessary.

## 6. Combining the Three Sources to Pinpoint Causes

A symptom like rising p99 can stem from many causes. Use metrics to isolate the window, JFR to analyze runtime behavior inside that window, GC logs to examine pauses/memory, and thread dumps to see what threads are waiting on.

| Symptom | JFR | GC Log | Thread Dump |
|---|---|---|---|
| Rising p99, high CPU | Hot methods, CPU samples, and allocations | GC pauses may or may not rise | Many `RUNNABLE` threads on the same code path |
| Rising p99, low CPU | Socket/I/O latency, park, or lock events | Pauses may be normal | Many threads waiting on network, futures, or locks |
| Timeouts on slow database | Socket/monitor events and call durations | GC may be unrelated | Threads waiting on connection pool or DB calls |
| Long pauses | GC events and allocations | Pauses, heap, and safepoint timeline | Thread dumps may show impact at pause time |
| Slow post-restart startup | Class loading/JIT and startup events | GC during warm-up | Threads waiting on DNS, secrets, DB, or broker |
| Thread pool exhaustion | Thread parks/locks and execution | GC pressure may be a secondary factor | Blocked workers, queues, and repeated stacks |

For example, if p99 rises while GC pauses remain short and steady and thread dumps show most workers waiting on database connections, the primary cause is likely pool/dependency contention rather than GC. If JFR shows surging allocations and GC logs record long pauses coinciding with timed-out requests, investigate allocation/retention before raising timeouts.

Never elevate one source to "sole truth." Construct a timestamped timeline and corroborate major conclusions with at least two independent signals.

## 7. Preparing Diagnostics Before Restarting a JVM

In stateful applications, restarts require sequencing to preserve data and evidence. Before restarting, determine:

- Which JVM instance/pod will restart; do remaining replicas still have enough capacity?
- How can in-flight requests, open transactions, and un-ACKed messages finish or hand off?
- Which state lives purely in the heap: sessions, caches, locks, in-memory queues, schedulers, or local checkpoints?
- Which state is already durably stored in databases, brokers, or storage?
- Which dependencies are needed when the new JVM boots: DNS, secret manager, database, broker, cache, identity service?
- What conditions govern draining the instance out of the load balancer and re-enabling readiness?

Before stopping the process, if the system remains stable enough:

1. Record run ID, instance ID, JVM PID, JDK version, image/config revision, and timestamp.
2. Start or verify a JFR recording covering the investigation window.
3. Dump JFR to durable artifact storage before the process exits.
4. Save recent GC logs and rotation configuration.
5. Capture consecutive thread dumps if deadlocks, lock contention, or stuck workers are suspected.
6. Record metrics: heap/RSS, CPU, GC pauses, request latency, pool usage, queue depth, consumer lag, and dependency health.
7. Record in-flight request/transaction/message counts and ACK/commit statuses if safely obtainable.

If an emergency restart is required because the process is unresponsive or the host is failing, never delay recovery just to gather every artifact. Rely on externally streamed telemetry and available logs; document missing evidence sources. Shutdown hooks are not guaranteed to run during hard kills, OOMs, or abrupt host loss.

## 8. Managing State and Dependencies During Restart

A JVM restart wipes the old process's heap. Any memory-only state vanishes unless the application reconstructs it or it was durably stored.

| Component/State | Restart Risk | Required Checks |
|---|---|---|
| In-flight HTTP requests | Client timeouts; server may have committed without sending response | Idempotency keys, request status, and transaction reconciliation |
| Database transactions | Uncommitted transactions roll back; commit may occur before response loss | Transaction ledger, commit outcomes, and retry safety |
| Message consumers | Un-ACKed messages may redeliver; offsets may skew | Commit/ACK after durable processing, deduplication, and consumer lag |
| In-memory sessions/caches | Lost sessions or cold caches increase load | Session externalization, cache rebuild, and warm-up policies |
| Distributed locks/leases | Leases may expire while old JVM still operates | Fencing tokens, lease ownership, and exclusive write enforcement |
| Scheduled tasks | Tasks may be missed or run twice when new instance boots | Durable schedulers, leader/leases, and idempotent execution |
| Connection pools | Stale sockets; simultaneous reconnects overload dependencies | Close old pools, jittered reconnects, and concurrency bounds |
| Local queues/checkpoints | Unpersisted work can be lost | Durable queues/checkpoints or explicit loss-acceptance rules |

Never assume a JVM restart is "stateless" simply because primary data lives in a database. Sessions, caches, schedulers, consumer offsets, leases, and in-flight requests all carry state requiring control.

### Safe Shutdown Sequence

A graceful shutdown procedure typically follows:

1. Mark the instance out of traffic (readiness false or drain from load balancer).
2. Stop accepting new requests/messages via framework and broker hooks.
3. Wait for in-flight requests/transactions to finish within a defined timeout.
4. Commit data and ACK messages in order; never ACK before durable persistence.
5. Stop schedulers/producers/consumers per policy; save necessary checkpoints.
6. Close connection pools and dependency clients.
7. Dump JFR, flush GC/app logs, and save final state.
8. Terminate the JVM within the shutdown grace period.

If graceful shutdown times out, enforce timeout policies and handle incomplete work cleanly. Do not stall deployments indefinitely, nor ACK or mark uncommitted tasks complete.

## 9. Booting the New JVM and Verifying Readiness

A running new process does not mean the application is ready to serve. Startup may include class loading, JIT warm-up, configuration, secrets, database/broker connects, cache warm-up, consumer rebalancing, and health checks.

Startup checks must verify:

- Runtime uses the exact approved JDK, JVM flags, heap/container limits, and agents.
- Configuration and secrets load the right versions; secrets are never logged.
- Database connection pools initialize within sensible bounds without stampeding reconnects.
- Broker consumers join groups, receive partitions, and resume from valid checkpoints.
- Caches warm up per policy; avoid database stampedes on cold caches.
- Schedulers do not double-run tasks from the old instance if leader/leases apply.
- Readiness flips true only after required dependencies and initialization invariants pass.
- Traffic ramps gradually if needed, monitoring SLI/SLOs and remaining replica capacity.

Post-restart JFR can reveal whether startup time is dominated by class loading, compilation, allocation, or I/O. GC logs show whether warm-up triggers allocation bursts. Thread dumps expose startup threads stalled on DNS, secret managers, databases, or brokers.

## 10. Designing Reliability Tests for JVM Restarts

An experiment must define its hypothesis, restart scope, workload, and data criteria prior to execution.

Example hypothesis:

> During a controlled restart of one JVM instance serving requests and consuming messages, surviving replicas continue meeting SLOs; in-flight requests/messages finish or replay safely; the new instance receives traffic only after dependencies are ready; no business effects are lost or duplicated; and the service recovers within the approved RTO.

Phases:

1. **Baseline:** run representative workload; collect JFR, GC logs, thread dumps if needed, metrics, and dependency states.
2. **Pre-restart capture:** mark timestamp, dump JFR recording, GC logs, thread dumps, and list of in-flight requests/messages.
3. **Drain:** remove instance from traffic, stop new work intake, and await completion within bounds.
4. **Restart:** stop target JVM and start new process with the recorded identical configuration.
5. **Dependency recovery:** verify database, broker, cache, DNS, and secrets; measure reconnect and consumer rebalance times.
6. **Readiness/canary:** run smoke tests and ramp traffic in steps while collecting telemetry.
7. **Verify:** measure SLI/SLOs, queue drain, transaction reconciliation, duplicate/missing messages, and recovery duration.

Restart only one instance at a time if testing rolling restarts where capacity must be preserved. If testing loss of an entire failure domain, design a separate scenario with explicit scope and stop conditions; never extrapolate from a single-process restart.

## 11. Metrics and Criteria to Monitor

| Group | Metrics | Meaning |
|---|---|---|
| JVM lifecycle | Process uptime, restart count, startup-to-ready time | Does the new JVM boot and reach readiness within target? |
| Heap/runtime | Heap used/committed, RSS, metaspace, allocation rate | Is there memory pressure or abnormal growth post-warm-up? |
| GC | Pause duration, frequency, full GC, safepoint time | Does GC degrade latency? |
| Threads | Live/blocked threads, pool active/queue, deadlocks | Is there thread starvation or lock contention? |
| Requests | Success/error rate, p95/p99, timeouts, and in-flight | How long are user journeys impacted? |
| Dependencies | Connection success, pool wait, DB latency, broker rebalance | Are dependencies available and stable post-restart? |
| Async work | Consumer lag, queue depth, redelivery, dead-letter | Are messages safely reprocessed and backlogs drained? |
| Correctness | Missing/duplicate transactions, invariant mismatches | Is business state preserved accurately? |
| Recovery | Time to service ready, SLI restored, data reconciled | Are RTO/RPO met? |

Define RTO milestones explicitly. You can separately measure process start time, readiness time, journey SLO restoration time, and data/queue convergence time. Never rely on a single milestone if service contracts require both service and data recovery.

RPO should be grounded in confirmed data and consistent recovery points. Restarting the same process against the same database may minimize primary RPO risk, yet un-ACKed messages, local checkpoints, or in-memory state can still be lost. Identify every state sitting outside the durability boundary.

## 12. Linking JFR, GC Logs, Thread Dumps, and Timelines

Every test run needs `test_run_id`, `scenario_id`, `instance_id`, and `restart_id`. Record UTC timestamps for milestones:

- `baseline_started`
- `pre_restart_capture_started`
- `drain_started`
- `jvm_shutdown_started` and `jvm_exit`
- `jvm_startup_started`
- `dependency_connected`
- `readiness_passed`
- `traffic_restored`
- `sli_restored`
- `queue_drained` and `data_reconciled`

JFR carries its own timestamps and uptime; GC logs usually contain both wall-clock and uptime; thread dumps should record capture time in filenames or manifests. Correlate them with application logs and metrics via `test_run_id` and time range. If host clocks drift, record clock skew and never infer ordering solely from log ingestion timestamps.

An example artifact layout:

```text
jvm-restart-run-0042/
  manifest.json
  final-status.json
  timeline.json
  before-restart/
    recording.jfr
    gc.log
    thread-1.txt
    thread-2.txt
  after-restart/
    recording.jfr
    gc.log
    startup.log
    thread-1.txt
  metrics/
    jvm-summary.json
    service-sli.json
    dependency-recovery.json
  validation/
    transaction-reconciliation.json
    consumer-offsets.json
    state-invariants.json
```

Not every test run requires thread dumps or `profile`-level JFR. The manifest must specify which sources were captured, which windows are missing, and why. If JFR could not be dumped because the JVM crashed, mark the status partial and rely on externally streamed telemetry.

## 13. Practical Example: Restarting a Consumer JVM with Database and Broker

Suppose a Java application both accepts HTTP requests to create orders and consumes events from a broker. It uses a database for order persistence and a cache for lookup data. The team wants to restart one JVM instance to test graceful shutdown and recovery while dependencies remain under load.

**Before restart:**

- Record `test_run_id`, JDK version, JVM flags, container limits, image digest, and config revision.
- Start a JFR recording; save GC logs and heap/CPU/thread/connection/queue metrics.
- Take consecutive thread dumps if workers are slow or lock contention appears.
- Record in-flight HTTP requests, un-ACKed messages, consumer lag, and the transaction ledger.

**Drain and shutdown:**

- Mark the instance out of traffic for new requests and pause new message consumption.
- Wait for requests/transactions to complete within the grace period.
- Commit transactions before ACKing messages; save checkpoints per semantics.
- Dump JFR, flush logs, and capture a final thread dump if needed; then exit the JVM.

**Startup:**

- Boot the new JVM with the exact version and configuration logged in the manifest.
- Verify database pool, broker group, cache, and secrets connect cleanly.
- Enable readiness only when required dependencies are healthy and consumers are in a valid state.
- Monitor startup JFR, GC warm-up, threads, and connection pools; ramp traffic gradually.

**Reconciliation:**

- Compare received, committed, and ACKed messages; verify redeliveries are handled idempotently.
- Reconcile order/transaction IDs to catch lost or duplicate side effects.
- Verify the cache rebuilds and read data honors freshness policies.
- Measure time for the service to meet SLO, queue drain, and data reconciliation.

If pre-restart JFR shows workers waiting on database connections, thread dumps confirm pool waits, and metrics show active connections at capacity, the team has grounds to investigate pool exhaustion. If post-restart pools work yet queue backlogs do not shrink, examine capacity and consumer concurrency rather than assuming the restart fixed the incident.

## 14. Sample Collection Commands and Operational Notes

The following illustrates diagnostic commands on JFR-capable JVMs with `jcmd`. Substitute PIDs and paths for your environment; execute under authorized operational permissions.

```bash
# JVM info and available JFR commands
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> JFR.check

# Capture recording and thread dump before restart
jcmd <pid> JFR.dump name=Reliability filename=/var/tmp/before-restart.jfr
jcmd <pid> Thread.print -l > /var/tmp/before-restart-threads.txt

# After new JVM boots, identify new PID and start new recording
jcmd <new-pid> VM.version
jcmd <new-pid> JFR.start name=AfterRestart settings=default disk=true maxage=20m maxsize=128m
jcmd <new-pid> Thread.print -l > /var/tmp/after-restart-threads.txt
```

The PID changes after restart; do not keep targeting the old PID. Pre- and post-restart JFR recordings need distinct filenames to avoid overwriting. Attach commands can fail due to permissions, container namespaces, JVM flags, or unsupported runtimes; log failures explicitly rather than ignoring them.

Do not take thread dumps excessively often or run heavy JFR profiles indefinitely without assessing overhead. Collect sufficient evidence to test hypotheses while monitoring the observation tools' own impact on CPU, disk, and latency.

## 15. Security and Retention of JVM Artifacts

JFR, GC logs, and thread dumps can contain sensitive information: internal class/package names, file paths, SQL, URLs, thread names, custom event payloads, and business values. Always:

- Store artifacts in access-controlled storage scoped by project/role.
- Encrypt in transit and at rest per policy.
- Redact secrets/tokens/credentials prior to export if sources might contain them.
- Never write personal payloads or full request bodies into custom JFR events.
- Retain checksums, run ID, JDK version, and creation timestamps for provenance.
- Set retention periods matching investigation needs and data policies; purge on an approved schedule.
- Never upload JFR/thread dumps to public shares or attach them to overly broad tickets.

Thread dumps and JFR files can be large. Store summaries/metadata alongside raw artifacts, record sizes and hashes, and verify uploads succeed before deleting local copies.

## 16. PASS, FAIL, and INCONCLUSIVE Criteria

**PASS** when:

- JFR, GC logs, and thread dumps are collected as planned or substitute sources are explicitly documented.
- The JVM shuts down cleanly per procedure; in-flight requests/transactions/messages complete or hand off safely.
- The new JVM runs the expected runtime/config and admits traffic only after dependencies/readiness pass.
- No business effects are lost or duplicated; queue/consumer states and caches recover per policy.
- SLI/SLOs return within target thresholds; RTO/RPO meet definitions.
- Pre- and post-restart artifacts correlate under the same run ID and remain readable.

**FAIL** when evidence shows mandatory criteria violated: ACKed requests/transactions lost, messages ACKed before durable processing, duplicate side effects, readiness flipped true while dependencies were unready, restart loops, breached RTO, or unrecovered SLIs.

**INCONCLUSIVE** when collectors missed critical windows, runner/JVM crashes caused missing evidence without substitute telemetry, load generators failed to reach target load, or dependency environments differed from the scenario, with no other mandatory failure confirmed.

Missing JFR does not automatically mean `FAIL` if other criteria have adequate evidence; however, if a test's explicit goal was diagnosing CPU/locks and no substitute source exists, the conclusion for that goal must be `INCONCLUSIVE`. Never mark `PASS` simply because the new process started.

## 17. Common Mistakes

- **Restarting before saving evidence.** Loses heap/runtime state and thread stacks of the failing process.
- **Using a single thread dump.** Fails to distinguish normal waiting from long-term stuck threads.
- **Looking only at GC pauses.** Misses allocations, safepoints, dependency waits, and lock contention.
- **Treating JFR as completely free.** Detailed recordings still consume CPU, disk, and space; bound settings.
- **Not rotating GC logs.** Logs can fill filesystems and cause secondary failures.
- **Using the old PID after restart.** Diagnostic commands no longer target the new process.
- **Enabling readiness as soon as the process is alive.** Dependencies, consumers, and caches may not be ready.
- **ACKing messages before commit.** Restarts can lose work the broker already considers finished.
- **Ignoring post-commit request timeouts.** Client retries can produce duplicate transactions.
- **Restarting all replicas simultaneously.** The system can lose capacity or quorum.
- **Assuming shutdown hooks always run.** Hard kills, OOMs, or host failures can bypass hooks.
- **Failing to link artifacts to timelines.** Prevents aligning JFR, GC logs, and thread dumps with the exact fault window.
- **Leaving artifacts unprotected.** Thread dumps/JFR can expose sensitive information.

JFR, GC logs, and thread dumps deliver the greatest value when collected intentionally before and after an event, tied to a shared timeline and run ID. In stateful JVM environments with dependencies, diagnostics must pair with draining, shutdown, startup, readiness, and data reconciliation procedures. Combining runtime evidence with SLI/SLOs, queue/transaction states, and RTO/RPO allows teams to diagnose degradation, assess restart impact, and prove the application recovered safely rather than merely seeing a fresh process running.
