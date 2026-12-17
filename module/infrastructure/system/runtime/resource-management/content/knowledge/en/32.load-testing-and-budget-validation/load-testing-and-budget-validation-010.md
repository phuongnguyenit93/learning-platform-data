# Tracking Resource Balances After Failures, Task Cancellations, and Shutdown

A load test is truly complete only when the system recovers to an explainable resource state after both normal load and fault scenarios. Throughput and latency can bounce back to healthy levels while threads, connections, buffers, file descriptors, or temporary files remain retained. Watching only CPU and request rate allows a slow leak to go unnoticed until the next load wave.

Tracking resource balances means reconciling created or allocated resources against those returned, closed, or freed, while identifying legitimately retained live resources. In the **RUNTIME_RESOURCE_MANAGEMENT** module, this must be performed across three situations: failed operations, canceled tasks, and process graceful shutdown. The goal is to confirm every resource has an owner, a cleanup path, and ultimately stabilizes within the defined budget.

## 1. What Is a Resource Balance?

For any countable resource, the balance at a point in time is the amount allocated or borrowed that has not yet been returned. For example:

- Connections currently borrowed by callers from a JDBC pool.
- Open file handles.
- Existing sockets.
- Buffers currently held by operations.
- Tasks admitted that have not yet reached a terminal state.
- Undeleted temporary files.
- Live threads belonging to an executor.

A simple view:

~~~text
outstanding(t)
    = acquired_total(t) - released_total(t)
~~~

This is an accounting model for acquire/release events in the same unit. It holds only when each acquire matches exactly one release, there is no double-counting, and both counters share the exact same scope. For pools, distinguish logical leases borrowed/returned from physical connections created/closed.

## 2. Distinguishing Legitimate Live Resources from Leaked Resources

Not every resource still alive after a request is a leak. Pools may keep idle connections for reuse; caches may retain objects by policy; executors may retain worker threads; allocators may retain memory arenas.

A resource is considered legitimately alive when:

- It has an active owner or a pool retention policy.
- It has clear capacity bounds and lifecycle.
- It is explainable by the baseline or current workload.
- It can be freed when policy requires.
- Its count stabilizes under steady load.

Signals worth investigating include a balance growing across multiple workload cycles, failing to return to the expected plateau after load stops, or exceeding budget even after traffic and concurrency drop.

## 3. Defining Measurement Units and Scopes

Before instrumenting metrics, specify exactly what is being counted:

| Resource | Appropriate unit | Scope to state |
|---|---|---|
| JDBC connection | Logical lease or physical connection | Single pool, datasource, process |
| File descriptor | Open handle | Single process or container |
| Socket | Open socket/connection | Process, network namespace, or remote peer |
| Heap | Bytes used/committed | Single JVM |
| Direct memory | Bytes allocated or used | Single JVM, per allocator if available |
| Buffer | Objects, references, or bytes | Single pool/allocator |
| Task | Tasks by state | Single executor or workload |
| Thread | Live threads | Single JVM or executor |
| Temporary file | Files and bytes | Single volume or workspace |

Do not sum quantities with different units. For example, logical JDBC leases cannot be equated directly to physical TCP sockets because pools can reuse sockets.

## 4. Establishing a Baseline Before Load Testing

Baseline is the resource state after the service has started, warmed up, and reached steady state under a representative workload. It may legitimately include a number of threads, idle connections, cache entries, and retained direct memory.

To measure baseline:

1. Start with production-like configuration.
2. Wait for startup and warm-up to finish.
3. Run steady workload at the chosen level.
4. Stop or reduce load in a controlled manner.
5. Wait for cleanup and background maintenance to finish.
6. Capture multiple snapshots spaced over time.
7. Record medians, ranges, and baseline conditions.

Do not take a single snapshot right after startup as the final baseline if caches, pools, or JIT are still warming up.

## 5. Comparing by Delta Rather Than Raw Absolute Values

A service might run 40 background threads right after startup. That number alone does not indicate a leak. Compare post-incident balance against the corresponding baseline.

~~~text
resource_delta = post_event_balance - baseline_balance
recovery_ratio = (peak_balance - current_balance)
                 / (peak_balance - baseline_balance)
~~~

Recovery ratio is meaningful only when peak exceeds baseline and measurements are comparable. If current remains above baseline, determine whether the delta reflects legitimate warm cache/pool retention or unreturned resources.

Record baseline, peak, post-event, and stable-after-quiescence values—not just a single "post-error" number.

## 6. Capturing Snapshots at Event Milestones

An investigation scenario should use consistent timeline milestones:

| Milestone | Timing | Purpose |
|---|---|---|
| T0 | Before injecting faults | Pre-incident baseline |
| T1 | During fault/high load | Observe peak and resource contention |
| T2 | Immediately after operation fail/cancel | Confirm cleanup has started |
| T3 | After drain/cleanup window | Measure remaining balance |
| T4 | After workload quiescence | Identify stable plateau |
| T5 | After restart if applicable | Verify new process and host/container recovery |

Use synchronized timestamps and event IDs to tie snapshots to test scenarios. If the scrape interval is wider than the incident duration, peaks can be missed; supplement with event-based snapshots or high-resolution metrics during tests.

## 7. Distinguishing Counters, Gauges, and Histograms

Three telemetry types serve distinct roles:

- Counter: total acquisitions, releases, failures, cancellations, or cleanup errors.
- Gauge: currently outstanding, active, pending, or retained resources.
- Histogram/timer: cleanup duration, resource hold duration, cancellation lag, or shutdown phase duration.

Counters show how often events happened. Gauges show current state. Histograms show timing distributions. Never substitute counters for gauges to claim how many resources are currently open.

Counters reset on process restarts. If deriving balances from counters, handle resets and process identity; preferably, export an `outstanding` gauge directly from the owner/pool whenever possible.

## 8. Fundamental Accounting Invariants

For tasks with mutually exclusive states, use an invariant:

~~~text
accepted
  = queued + running + succeeded + failed
    + cancelled_before_start + cancelled_after_start
~~~

States must be defined so each task belongs to exactly one bucket at a time. Rejected tasks that were never accepted are tracked separately. If tasks retry, decide explicitly whether you are counting logical operations or individual attempts.

For leased resources:

~~~text
acquired_total
  = released_total + outstanding
~~~

Within a single process without counter loss/resets, these identities expose missing releases, double releases, or duplicate event recording. Across process restarts, segment by process instance and start a new epoch.

## 9. Building a Per-Owner Resource Ledger

A resource ledger is a table or metric set tracking lifecycles by owner:

| Owner | Resource | Acquire | Release | Outstanding | Cleanup error |
|---|---|---:|---:|---:|---:|
| orders-repository | JDBC lease | 1,250 | 1,248 | 2 | 0 |
| report-worker | Temp file | 85 | 85 | 0 | 0 |
| image-pipeline | Direct buffer | 420 | 414 | 6 | 1 |
| async-consumer | Task | 900 | 870 | 30 | 0 |

Numbers are illustrative. Owner must be a bounded-cardinality component name, never a user ID or request ID. The ledger should reveal which resource remains unreturned, how long it has been held, and which code path/operation created it.

## 10. Measuring Cleanup Lag

Cleanup lag is the elapsed time from when an operation enters a termination path (success, failure, or cancellation) until the final resource owned by that operation is released.

Measure separately:

- Failure-to-release duration.
- Cancel-request-to-task-exit duration.
- Task-exit-to-resource-release duration.
- Shutdown-start-to-resource-close duration.

Long cleanup lag can result from workers ignoring interrupts, network calls lacking timeouts, blocking close operations, or cleanup tasks scheduled onto an already-stopped executor.

Do not equate `Future` completion time with full resource release. An async child operation may continue running after a parent future times out.

## 11. Monitoring Resource Hold Duration

Hold duration measures how long an owner keeps a resource from acquire to release. Hold duration distributions identify operations holding resources abnormally long.

Example for connections:

- Acquisition latency: time waiting to borrow a connection.
- Hold duration: time the caller holds the connection.
- Query duration: time the database spends executing the query.
- Transaction duration: lifetime of the transaction.

If hold duration vastly exceeds query duration, the application may be holding connections during CPU processing, HTTP calls, or lock waits. For buffers, measure from retain/allocate to release; for files, measure from open to close.

## 12. Failure Paths Must Share the Cleanup Contract of Success Paths

An operation often has multiple exit branches: success, validation failure, database exception, timeout, retry exhaustion, or cancellation. Every branch must flow through the proper cleanup path.

For Java `AutoCloseable` resources, `try-with-resources` guarantees closing on both success and exception:

~~~java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {
    copy(input, output);
}
~~~

If `copy` fails, Java still invokes `close` on opened resources. If `close` also throws, cleanup exceptions are preserved as suppressed exceptions. Log both primary and cleanup failures without exposing sensitive payloads.

## 13. Never Swallow Cleanup Errors

A cleanup failure can be a critical leak signal. Catching and ignoring exceptions from `close` lets resource balances climb while dashboards show zero failure signals.

Record at minimum:

- Resource type and owner.
- Operation phase.
- Cleanup outcome.
- Exception category.
- Duration.
- Process instance.
- Correlation ID in logs/traces if available.

Never use free-form exception messages as metric labels. Cleanup failure counters should increment exactly once per failed cleanup attempt.

## 14. Idempotent Release and Double-Close

Multiple code paths can trigger cleanup simultaneously: timeout handlers, cancellation callbacks, and `finally` blocks. If all three release the same permit or buffer, the system suffers double-release.

Use an ownership guard or atomic state transition so only one path executes the release:

~~~java
final class ResourceLease implements AutoCloseable {
    private boolean closed;
    private final AutoCloseable resource;

    ResourceLease(AutoCloseable resource) {
        this.resource = resource;
    }

    @Override
    public synchronized void close() throws Exception {
        if (!closed) {
            resource.close();
            closed = true;
        }
    }
}
~~~

This example illustrates an ownership wrapper. The `closed` flag is set only after `close` returns cleanly. If `close` throws, the wrapper has not confirmed release; retrying is appropriate only when the resource contract permits safe retries—otherwise record the failed cleanup state for investigation. For resources with release APIs other than `close`, follow the exact resource contract.

## 15. Cancellation Request Is Not Cancellation Completion

`Future.cancel(true)` requests cancellation and can interrupt the worker if the task is running. It does not force running code to halt instantaneously. A task may:

- Never check interruption status.
- Be inside a native call unresponsive to interrupts.
- Be blocked in uninterruptible I/O.
- Catch `InterruptedException` and keep running improperly.
- Have uncanceled async child tasks.
- Have exited while resource cleanup is still pending.

Therefore, emit distinct signals for `cancel_requested`, `cancel_acknowledged`, `task_exited`, and `resources_released`. Mark cancellation complete only when the operation contract reaches terminal state and cleanup is confirmed.

## 16. Handling `InterruptedException` Properly

When code catches `InterruptedException` and cannot propagate it upward, it usually must restore the interrupt flag so callers/worker loops recognize the stop request:

~~~java
try {
    queue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Never swallow interruption and continue holding connections, files, or buffers indefinitely. If the task holds open resources, place cleanup inside `finally` or `try-with-resources` so they close before exiting.

## 17. Canceling Queued vs. Running Tasks

Pending tasks in a queue may not have acquired resources yet, or may already hold permits/leases acquired upon submission. Running tasks may already hold open files, borrowed connections, or allocated buffers.

Track separately:

| State | Meaning | Cleanup to verify |
|---|---|---|
| Queued | Admitted, not yet started | Permits/leases reserved before submission |
| Running | Executing | Files, sockets, connections, buffers |
| Cancel requested | Cancellation requested | Whether worker observed cancellation |
| Cancelled before start | Never executed | Return all pre-acquired reservations |
| Cancelled after start | Worker exited | Resources in `finally` released |
| Terminal with cleanup error | Task ended but cleanup failed | Reconcile and alert |

Removing a `Runnable` from a queue does not automatically release every resource the task reserved. Tie cleanup to owners/leases rather than relying solely on queue removal.

## 18. Async Operations and Child Tasks

A parent task can spawn child futures, callbacks, or network requests. When the parent times out, child operations may keep running unless cancellation propagates.

Design structured ownership:

- The parent tracks child operations or a cancellation scope.
- When the parent finishes, children are completed or canceled per policy.
- Each child closes the resources it owns.
- The parent marks cleanup complete only once required children have stopped or ownership has been explicitly transferred.

Never close a buffer while a child task is still reading it. Never return a connection to the pool while an async callback still uses it.

## 19. JDBC Pool Balance

For JDBC, distinguish logical connection leases from physical pool connections:

- Active: logical connections currently borrowed by callers.
- Idle: physical connections ready for reuse.
- Total: physical connections currently open.
- Pending: callers waiting for a connection.
- Timeouts: acquisitions that failed within budget.

After errors/cancellations, active leases must drop once callers close their `Connection` proxy. Total may not drop because the pool keeps physical connections idle; that is valid state.

If active fails to drop after operations reach terminal state, check `try-with-resources`, transaction cleanup, async callbacks, and connection leak detection. If total is high because idle is high, check max/min/idle policies instead of assuming a leak.

## 20. File Descriptor and Socket Balance

Monitor open file descriptors at process scope along with relevant handle categories. A failed request can leave behind:

- Unclosed `FileInputStream` or channels.
- Unclosed sockets/channels.
- Unconsumed/unclosed response bodies.
- Unclosed `WatchService` or selectors.
- Lingering temp files even after the file descriptor closed.

A drop in FD count does not guarantee the disk file was deleted. A drop in socket count does not guarantee the remote peer finished protocol cleanup. Watch process FD count, socket states, temp bytes, and cleanup events together.

## 21. Direct Buffers and Reference-Counted Buffers

Off-heap buffers require tracking allocations, bytes, reference counts, or allocator usage depending on the library. In Netty, `ByteBuf` must be released per ownership contracts; only when reference count hits 0 can it be deallocated/recycled by the allocator.

A common bug is canceling a task while a final callback skips releasing the buffer. Conversely, releasing twice causes errors or use-after-release bugs.

For reference-counted buffers:

- Identify who allocates and owns the initial reference.
- Every `retain` must have a matching `release`.
- Ownership handoffs must be explicit across callbacks/handlers.
- Error/cancel paths must release.
- Log cleanup completion only once the operation's reference ownership ends.

Do not assume native memory returns to the OS immediately when a logical buffer is released; allocators may retain arenas for reuse.

## 22. Thread and Executor Balance

Thread counts can rise during bursts as executors add workers or frameworks spawn threads. After load subsides, thread pools may retain workers per keep-alive policies.

Measure:

- Live thread count per process.
- Active/idle workers.
- Executor queue depth.
- Tasks accepted, started, completed, failed, canceled, and rejected.
- Thread creation/termination rates.
- Task execution duration and queue wait.
- Workers still alive past executor termination deadlines.

Remaining worker threads in an executor are not automatically a leak if the pool is configured to keep core threads. Check core/max pool sizes, `keepAliveTime`, `allowCoreThreadTimeOut`, and lifecycle owners.

## 23. Heap Balance and Live-Set Recovery

Heap used can rise due to allocation bursts, cache warm-up, or objects awaiting GC. After errors, do not expect heap used to immediately drop back to exact baseline because GC runs on its own schedule and the heap may keep committed regions.

To evaluate recovery:

- Monitor allocation rate and promotion rate.
- Compare old-gen occupancy across equivalent GC cycles.
- Monitor post-GC live set where appropriate metrics exist.
- Inspect cache/queue/object retention.
- Use heap dumps or JFR when plateaus climb continuously and you have a specific hypothesis.

Never call `System.gc()` in production tests just to force metrics back to baseline. Explicit GC alters runtime behavior and can mask problems.

## 24. Temporary Disk and Artifact Balance

Failure paths can create temp files, upload parts, heap dumps, or log artifacts. Track both file counts and bytes because inode exhaustion can occur even while byte space remains.

Metrics should include:

- Temp files created/deleted.
- Temp bytes created/deleted/current.
- Oldest temp file age.
- Orphan file count.
- Diagnostic artifact sizes.
- Filesystem free bytes and free inodes.

A closed file descriptor still leaves the file on disk consuming space. Cleanup must handle both handles and file paths according to owner/policy.

## 25. Shutdown Is a Special Lifecycle Boundary

During graceful shutdown, a process may exit before monitoring scrapes the final gauges. Thus, you cannot rely solely on process metrics to prove resources were returned.

Before the process exits, record a final snapshot containing:

- Shutdown reason and process instance ID.
- In-flight tasks/requests.
- Active connection leases and pending acquisitions.
- Open FD/socket counts.
- Buffer/direct memory usage.
- Temp file count/bytes.
- Cleanup pending/failure counts.
- Phase durations and remaining shutdown budget.

After process exit, use container/node metrics, orchestrator events, and exported telemetry to confirm container/Pod termination. Never interpret a stale final gauge as live state of a dead process.

## 26. Distinguishing Process Resources from Host/Container Resources

When a process exits, its JVM threads and heap vanish. However, the container or node may still hold volumes, log files, `TIME_WAIT` sockets, sidecars, or uploaded artifacts.

Categorize measurement sources:

| Source | What to observe |
|---|---|
| JVM | Heap, threads, direct buffers, pool metrics |
| Process OS | FDs, sockets, RSS, CPU time |
| Container/cgroup | Memory, CPU throttling, ephemeral storage |
| Node | Disk/inodes, network, pressure |
| External services | DB sessions, broker leases, remote connections |
| Storage backend | Artifact copies, temp objects, retention |

A process restart does not prove all external resources were reclaimed. For instance, database sessions may linger until the server detects socket closure or timeouts expire.

## 27. Restarts Create a New Process Epoch

When the JVM restarts, in-process counters reset and the process ID can change. To compute resource balances across restarts, tag telemetry with process instance/epoch.

Never sum counters across two processes as one continuous counter without handling resets. Never compare an old process's heap gauge with a new process without marking the instance.

A fresh startup snapshot needs its own baseline. If external resources like DB sessions, temp objects, or cloud leases outlive process exit, track them by identifier/owner on the external system.

## 28. Cleanup After Partial Startup Failure

Startup can fail after some resources have already been created. For instance, a listener opens successfully while a datasource or scheduler fails to initialize.

Roll back in reverse order of creation:

1. Stop components that already began accepting traffic.
2. Cancel submitted background tasks.
3. Close resources created successfully.
4. Delete temp artifacts belonging to the startup attempt.
5. Log cleanup failures and final resource balance.
6. Leave process state failed so the supervisor restarts per policy.

Track resource ownership as soon as acquisition succeeds. Do not assume constructor failure automatically cleans up earlier resources if ownership already transferred to another component.

## 29. Retries Must Not Duplicate Resource Reservations

Retrying after a failure can spawn extra tasks, connections, buffers, or temp files. If the prior attempt has not finished cleaning up, the new attempt overlaps and inflates balances.

A retry policy should:

- Wait for or confirm the prior attempt released required resources.
- Enforce deadlines and retry budgets.
- Use backoff/jitter.
- Cap concurrent attempts.
- Clean up partial outputs before retrying.
- Use idempotency keys for business side effects where appropriate.

Count logical operations and attempts separately. An operation taking 3 attempts does not mean 3 business requests succeeded.

## 30. Failure Injection Must Target Multiple Lifecycle Points

To verify cleanup, inject faults at diverse points:

- Before acquiring resources.
- Immediately after acquiring.
- After opening files/sockets.
- Mid-buffer read/write.
- After submitting child tasks.
- Inside transactions before commit.
- After commit but before sending response.
- Inside cleanup/close itself.
- While cancellation is in progress.
- Across each shutdown phase.

Each point can leave behind a different resource subset. A test throwing an exception only at method entry does not prove `finally`/`close` blocks in later phases work properly.

## 31. Testing Cancellation in Both Queued and Running States

Create dedicated tests for:

- Task canceled before a worker pulls it from the queue.
- Task canceled right as execution begins.
- Task canceled during blocking I/O.
- Task canceled while holding a connection.
- Task with running child futures.
- Task interrupted during cleanup.
- Task unresponsive to interrupts that exceeds shutdown deadlines.

After each case, inspect task state, outstanding leases, FDs/sockets, buffers, and cleanup lag. Confirm the resource owner reached terminal state or is explicitly flagged as stuck.

## 32. Testing Shutdown Under Load and Under Faults

A shutdown test should run representative workloads and fault injection concurrently:

1. Start the service and warm up.
2. Capture baseline.
3. Ramp load to target level.
4. Inject faults or initiate cancellations.
5. Send the graceful shutdown signal.
6. Measure stop-accepting, drain, and resource-close durations.
7. Capture final snapshot before process exit.
8. Verify container/process exits within the grace period.
9. Check external resources and artifacts after exit.
10. Restart and compare the new process's baseline.

Do not test shutdown only while the system is idle; shutdown ordering bugs often surface only when tasks actively hold resources.

## 33. Identifying Recovery Plateaus

After load stops, resource balances may drop quickly and then level off. The plateau is the final stable level after cleanup, GC, and pool maintenance have had adequate time.

A healthy plateau:

- Falls within the defined baseline band.
- Does not climb across repeated identical test cycles.
- Shows zero unexplained outstanding leases.
- Shows no accumulating cleanup failures.
- Shows pools/allocators retaining resources only per policy.
- Shows temp files and queue backlogs returning to expected levels.

A plateau higher than baseline can be valid if caches warmed up or pools retained capacity. Explain it with policy and evidence rather than simply widening thresholds to make tests pass.

## 34. Setting Recovery Budgets

A recovery budget bounds time and remaining resource balances after an event. Example:

| Signal | Illustrative budget |
|---|---|
| Cancel request to task exit | p99 under 2 seconds |
| Task terminal to lease release | p99 under 500 ms |
| Failure to active JDBC leases in baseline band | under 5 seconds after quiescence |
| Temp artifact cleanup | under 30 seconds |
| Executor termination after shutdown | within phase budget |
| Outstanding tasks after drain deadline | 0, or documented per forced-shutdown policy |

Figures are examples only. Choose based on SLAs, timeouts, workloads, and resource contracts. Separate normal budgets from forced-shutdown budgets.

## 35. Recommended Metrics for Resource Balances

A suggested metric set:

| Metric | Type | Meaning |
|---|---|---|
| `resource_acquired_total` | Counter | Total acquisitions |
| `resource_released_total` | Counter | Total successful releases |
| `resource_outstanding` | Gauge | Resources currently retained |
| `resource_cleanup_failures_total` | Counter | Cleanup failures |
| `resource_hold_seconds` | Histogram | Resource hold duration |
| `resource_cleanup_seconds` | Histogram | Cleanup duration |
| `task_cancel_requested_total` | Counter | Cancellation requests |
| `task_cancel_completed_total` | Counter | Tasks stopped and cleanup finished |
| `task_inflight` | Gauge | Queued/running tasks by state |
| `shutdown_phase_seconds` | Histogram | Duration of each phase |
| `shutdown_outstanding_resources` | Gauge/snapshot | Balance at shutdown boundary |

Metric names are suggested conventions, not standard APIs. Export metrics only when owners and semantics are well-defined.

## 36. Cardinality and Process Identity

Never put request IDs, trace IDs, user IDs, or resource handles into metric labels. They cause massive cardinality explosions.

Use bounded-cardinality labels such as:

- `service`.
- `resource_type`.
- `owner_component`.
- `pool_name`.
- `outcome`.
- `phase`.
- `process_instance` to the extent needed by your backend and retention.

Trace IDs and operation IDs belong in logs/traces. You can log sampled resource lease IDs to debug a specific leak without turning them into metric labels.

## 37. Alerting on Balance Trends and Cleanup Lag

Effective alerts usually combine multiple signals:

- Outstanding resources climbing across multiple workload cycles.
- Acquire and release counters diverging continuously.
- Rising cleanup failures.
- Hold duration p95/p99 breaching budget.
- Cancel requests climbing while cancel completions lag behind.
- In-flight tasks remaining past the drain deadline.
- Active pool connections failing to drop after workload quiescence.
- FD/socket counts rising across iterations.
- Temp file age or bytes exceeding retention budgets.
- Shutdown phase timeouts or forced shutdowns increasing.

Do not alert merely because `acquired_total` exceeds `released_total` during a brief window while resources are still legitimately in use. Compare `outstanding` gauges and age distributions to avoid false alarms.

## 38. Distinguishing Leaks from Cache/Pool Retention

| Observation | Possible legitimate retention | Leak indicator |
|---|---|---|
| Idle JDBC connections | Pool maintains `minimumIdle` | Total grows unbounded or exceeds max |
| Worker threads | Core threads stay alive per policy | Threads grow each cycle without dropping |
| Heap | Cache warm-up or retained live set | Post-GC live set rises steadily without explanation |
| Direct memory | Allocator keeps arenas for reuse | Outstanding buffers/ref counts grow across cycles |
| Temp files | Artifacts still inside retention window | Orphan/expired files never cleaned |
| Sockets | Keep-alive or connection pool | Open sockets grow even as workload and pool usage fall |
| Tasks | Background maintenance running | Terminal task counts fail to match accepted and states |

What matters are policy, ownership, bounds, and trends. A high yet flat, budgeted number may be valid; a low number climbing endlessly always merits investigation.

## 39. Runbook When Balances Fail to Return to Baseline

1. Pick the resource type with the largest delta.
2. Identify the owner component and process instance.
3. Compare acquire/release counters and outstanding gauges.
4. Locate leases/tasks with the longest hold durations via logs/traces.
5. Inspect cancellation states and cleanup failures.
6. Capture thread dumps/JFR/heap dumps when guided by a concrete hypothesis.
7. Check external resources at the database, broker, filesystem, or remote services.
8. Determine whether resources are legitimately held or orphaned.
9. Recover via controlled cleanup paths or policy-guided restarts.
10. Rerun the exact same scenario and verify the plateau.

Restarting frees process-local resources but erases the root cause. Before restarting, capture necessary snapshots and artifacts if cost and risk permit.

## 40. Verification Checklist After Failures, Cancellations, and Shutdown

- [ ] Post-warm-up steady-state baseline captured.
- [ ] Resources measured in accurate units and scopes.
- [ ] Snapshots captured before, during, immediately after, and after quiescence.
- [ ] Acquire/release counters and outstanding gauges have unambiguous semantics.
- [ ] Task state accounting avoids double-counting terminal states.
- [ ] Cancel requests separated from task exits and resource releases.
- [ ] Histograms track cleanup lag and hold duration.
- [ ] JDBC logical leases distinguished from physical connections.
- [ ] File descriptors distinguished from files remaining on disk.
- [ ] Direct buffer allocator retention distinguished from outstanding references.
- [ ] Idle thread pool workers distinguished from thread leaks.
- [ ] Heap live set evaluated across equivalent GC cycles.
- [ ] Async child operations have cancellation/ownership contracts.
- [ ] Partial startup failures execute rollback.
- [ ] Retries never create overlapping resource reservations.
- [ ] Shutdown snapshot recorded before process exit.
- [ ] Process restarts start a new epoch for counters and gauges.
- [ ] External DB/socket/storage resources checked after exit.
- [ ] Failure injection covers acquire, execute, cleanup, and shutdown.
- [ ] Recovery plateau sits within baseline band or is explained.
- [ ] Alerts use thresholds and durations derived from recovery budgets.
- [ ] Runbook exists for when outstanding resources fail to drop.

Resource balances are meaningful only when you know who owns each resource, when it was acquired, and when cleanup started and completed. Measure baseline, peak, outstanding counts, hold duration, and cleanup lag; separate cancellation requests from exited tasks; capture final snapshots before process exit; and verify external resources after shutdown. A load test meets expectations when the system recovers not just latency, but brings resource balances back to the defined plateau—or explicitly accounts for leftovers under a forced-shutdown policy.
