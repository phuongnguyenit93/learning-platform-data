# Observing Open Resources and Comparing Before and After Work Completion

An operation may open files, create sockets, borrow connections from a pool, register timers, spawn threads, subscribe to event streams, or create temporary files. These resources must be released when the work finishes, unless ownership is transferred or they are intentionally retained. If an error path skips cleanup, open resource counts can creep upward on each run, exhausting file descriptors, connections, threads, or storage space.

This lab uses the **before-and-after resource snapshot comparison** method. You record a baseline, run a well-scoped job, ask the job to complete or cancel, wait for cleanup steps to finish, and take another snapshot. Then compare counts and identities across each resource type. A positive delta is a signal to investigate rather than automatic proof of a leak: pools, caches, runtime initialization, or transferred-ownership resources may be legitimately retained.

This lesson belongs to the **Foundational Exercises** chapter of **RUNTIME_FUNDAMENTALS**. Here, "runtime" refers to the runtime of programs and software in general, not tied to any single programming language. The steps apply to processes, services, workers, background jobs, event loops, thread pools, containers, and VMs; specific observation tools depend on the OS and runtime.

## 1. Lab Objectives

After this lesson, learners can:

- Identify the types of resources an operation may open or hold.
- Capture a baseline after process initialization stabilizes.
- Complete or cancel a workload and wait until the operation reaches a terminal state.
- Capture a post-cleanup snapshot and calculate deltas per resource type.
- Distinguish released resources, intentionally retained resources, and suspected leaks.
- Repeat workloads to detect upward trends.
- Record sufficient evidence so others can reproduce and verify conclusions.

The expected outcome is not merely a "before" and "after" number. You must know which resources changed, which owner they belong to, in what scope they changed, and whether a valid reason exists for them to persist after the operation.

## 2. Which Resources Need Observation?

An open resource is a handle, object, or registration enabling a process to use an external capability or managed component. Common types include:

| Resource type | Examples | Signals to observe |
| --- | --- | --- |
| File handle / file descriptor | Input/output files, log files, pipes | Handle count, paths, owners |
| Socket | TCP, UDP, Unix domain sockets | Connection state, local/remote endpoints |
| Connection | Database, broker, cache, HTTP pools | Active/idle/pending, pool owner |
| Thread / worker | OS threads, worker threads | Count, state, held tasks |
| Process / child process | Child processes, helper tools | PID, parent PID, exit state |
| Timer / scheduled callback | Timers, periodic tasks | Registration count, callback owner |
| Subscription / listener | Event subscriptions, message consumers | Subscription ID, source, dispose state |
| Queue item / pending task | Queued jobs, incomplete futures | Queue depth, task age, owner |
| Temporary file | Upload staging, scratch outputs | Path, size, cleanup status |
| Memory mapping | Mapped files, shared memory | Mapping count, address/range if available |
| Lock / synchronization object | Mutexes, semaphores, events | Owner, waiter count, lifetime |

Not every type can be counted with a single tool. The OS can see file descriptors and sockets; the runtime may report timer or task counts; the application itself may need to track subscriptions and connection pool ownership.

### 2.1. Open, Active, and Allocated Are Distinct States

- **Open:** the resource has been created and not yet closed.
- **Active/in use:** the resource is actively being used at measurement time.
- **Idle/pooled:** the resource is retained for reuse and currently idle.
- **Pending:** an operation is registered and awaiting completion.
- **Allocated/reserved:** capacity or space has been provisioned, possibly unused yet.

For example, a connection pool may hold 20 open connections, with only 3 active and 17 idle. Looking solely at open connection count does not reveal whether the pool is busy or whether connections are held unexpectedly.

### 2.2. Do Not Equate Every Resource with Memory

Memory usage may rise due to caches or the heap while file descriptor counts stay flat. Conversely, a process can run out of sockets even with plenty of free RAM. Measure the resource type corresponding to the symptom.

## 3. Principles of Before-and-After Comparison

We care about the delta per category:

\[
\Delta R = R_{after} - R_{before}
\]

Where:

- \(R_{before}\): resource count or state before the workload.
- \(R_{after}\): resource count or state after the workload has finished and cleanup completed.
- \(\Delta R\): change needing explanation.

For example, a process has 18 file descriptors before running and 18 after cleanup: delta is 0. If there are 21 after cleanup, delta is +3. Those 3 remaining handles might be legitimately cached resources or forgotten unclosed handles; inspect their identities and owners.

### 3.1. Compare Within the Same Scope

Before and after snapshots must share the same scope:

- Same process or set of processes.
- Same container/VM if measured at that level.
- Same resource group.
- Same filters and counting method.
- Same background workload conditions where possible.

Do not compare socket counts of one process against host-wide socket counts and interpret the delta as the same entity.

### 3.2. Keep Measurement Methods Identical

If the before snapshot uses OS handle count and the after snapshot uses an application pool count, the numbers are not comparable. Record sources, units, filters, timestamps, and collection methods.

### 3.3. A Positive Delta Alone Does Not Prove a Leak

One run may populate a cache, open a log file for the first time, spin up workers, or initialize shared connections. If those resources are retained by design and do not grow without bound, that can be normal behavior.

Look for resources lacking a valid owner, failing to release per lifecycle, or growing unboundedly across runs without caps/eviction.

### 3.4. General Practice Flow

~~~mermaid
flowchart TD
    A["Start up and warm up"] --> B["Capture baseline"]
    B --> C["Run workload"]
    C --> D["Capture during / peak snapshot"]
    D --> E["Stop admitting new work"]
    E --> F["Drain or send cancellation"]
    F --> G["Wait for terminal tasks, I/O, and cleanup"]
    G --> H["Capture after snapshot"]
    H --> I["Compare counts and identities"]
    I --> J{"Remaining resources?"}
    J -->|"No"| K["Repeat success / failure / cancel"]
    J -->|"Yes"| L["Inspect owners and retention policies"]
    L --> M{"Valid owner and bound?"}
    M -->|"Yes"| N["Verify stability across multiple runs"]
    M -->|"No"| O["Investigate lifecycle and cleanup"]
    N --> K
~~~

## 4. Preparing a Clearly Bounded Workload

Choose a unit of work small enough to have clear start and end points. Examples:

- Read a file and close it.
- Send a request to a test endpoint.
- Acquire a connection, execute a query, and return it to the pool.
- Create a subscription, receive a message, and unsubscribe.
- Spawn a worker task and await completion.
- Create a temporary file, write data, and delete it.

The workload should carry an operation ID or marker to correlate logs, traces, and snapshots for the same run.

### 4.1. Specifying Expected Resources

Before running, list which resources the workload will use and their expected post-completion state:

| Resource | During execution | After completion |
| --- | --- | --- |
| Input file handle | Open | Closed |
| Database connection | Active or borrowed | Returned to pool |
| Temporary file | Present | Deleted or ownership transferred |
| Worker task | Active | Terminal |
| Event subscription | Registered | Unregistered |
| Operation-scoped timer | Active | Cancelled/disposed |

If a resource is permitted to outlive the operation, record its new owner and retention reason.

### 4.2. Avoid Workloads with Uncontrolled Side Effects

Use test data and controllable dependencies. If an operation writes data, publishes messages, or creates external resources, define cleanup ahead of time and avoid retries causing duplicate side effects.

## 5. Step 1 — Start Up and Warm Up the Environment

Launch the process or service using the configuration intended for the exercise. Wait for necessary initialization steps:

- Runtime initializes.
- Log and telemetry providers open.
- Worker pools are created.
- Connection pools may pre-create initial connections.
- Caches or modules load.
- Health/readiness checks complete.

Measuring baseline right at startup risks mistaking lazy-initialized resources for workload-created resources.

### 5.1. Selecting an Appropriate Baseline

Two baselines can be used:

- **Startup baseline:** immediately after process start; useful for seeing initialization cost.
- **Steady-state baseline:** after warmup and once background load settles; suited for comparing an isolated operation.

For this lab, prefer the steady-state baseline. Note explicitly if using another baseline.

### 5.2. Verifying Process Identity

Record process ID, instance/container ID, runtime version, build ID, and timestamp. If a service runs multiple replicas, pick one replica or specify grouping so resources from different processes are not mixed.

## 6. Step 2 — Capture Pre-Workload Snapshot

Record the state of each chosen resource type. Example baseline table:

| Type | Before | Notes |
| --- | ---: | --- |
| File descriptor/handle | 24 | Same single process |
| Socket | 5 | Includes listener and outbound |
| Database connection | 8 | 2 active, 6 idle |
| Thread | 14 | Warmed-up worker pool |
| Operation timer/subscription | 0 | Workload not yet started |
| Operation temporary file | 0 | Staging directory clean |

These are illustrative numbers, not standard thresholds for every runtime.

### 6.1. Capture Identities When Possible

Alongside totals, record:

- File paths or handle identities.
- Socket endpoints and states.
- Connection pool and connection states.
- Thread IDs/names and stacks if needed.
- Timer/subscription IDs.
- Temporary file paths.
- Owners or operation IDs.

Identities reveal which specific resource persists after cleanup. Counting totals alone can mask a leaked old handle while a new handle is opened and closed.

### 6.2. Take Multiple Samples If Background Activity Fluctuates

If the service runs periodic health checks, telemetry flushes, or background refreshes, take a few baseline snapshots spaced briefly apart. Establish the normal fluctuation range before running the workload.

## 7. Step 3 — Run Workload and Observe Open Resources

Record start time and operation ID. While the workload runs, observe:

- Which resources are created.
- Which resources transition to active.
- Which resources are borrowed from pools.
- Which tasks/threads own or use resources.
- Whether queues or pending operations build up.

Mid-workload snapshots help understand peak usage, but never use them as the "after" snapshot in lifecycle comparisons.

### 7.1. Mid-Run Snapshot

Example:

| Type | Before | During | Interpretation |
| --- | ---: | ---: | --- |
| File handle | 24 | 25 | One input file opened |
| Socket | 5 | 5 | Reused existing connection |
| Active database connection | 2 | 3 | One connection borrowed |
| Thread | 14 | 14 | Existing worker picked up task |
| Temporary file | 0 | 1 | Staging file created |

A mid-run snapshot shows whether resources are used as expected. It does not show whether they will be released afterward.

### 7.2. Track Peak Usage Separately

A resource may be opened and closed before the final snapshot. Thus before/after does not capture peaks. For capacity planning, track peak counts or create/close events throughout the operation.

## 8. Step 4 — Properly Complete or Cancel the Workload

First complete the workload along the normal execution path:

1. Stop submitting new inputs.
2. Wait for the operation to finish accepted work.
3. Wait for child tasks to complete.
4. Wait for I/O completion or cancellation acknowledgment.
5. Run cleanup and resource release.
6. Verify the operation has reached a terminal state.

When testing cancellation, issue cancellation via the API and confirm the operation actually finishes. A caller timing out or receiving a "cancel request accepted" response does not prove the worker has stopped.

### 8.1. Wait for Quiescence

Quiescence is the state where no workload activity continues creating or using resources. Depending on the system, wait for:

- Operation queues to drain.
- Worker tasks to reach terminal states.
- Async I/O to complete/cancel.
- Cleanup callbacks to finish running.
- Transactions to commit/roll back.
- Subscriptions and timers to be disposed.
- File flushes/closes to finish.

Set a deadline for waiting. If activity persists when the deadline expires, record that state as an investigative finding rather than assuming cleanup finished.

### 8.2. Do Not Prematurely Close Shared Resources

If connections or workers are shared, an operation should only return resources to their owner/pool per contract. Never close an entire shared pool or listener solely to force counts back to baseline.

## 9. Step 5 — Capture Post-Cleanup Snapshot

Once the workload is terminal and quiescence is achieved, capture the same set of metrics, within the same scope, using the same method.

Example:

| Type | Before | During | After | Delta (After - Before) |
| --- | ---: | ---: | ---: | ---: |
| File handle | 24 | 25 | 24 | 0 |
| Socket | 5 | 5 | 5 | 0 |
| Open database connection | 8 | 8 | 8 | 0 |
| Active database connection | 2 | 3 | 2 | 0 |
| Thread | 14 | 14 | 14 | 0 |
| Scoped timer/subscription | 0 | 1 | 0 | 0 |
| Scoped temporary file | 0 | 1 | 0 | 0 |

In this example, tracked resources returned to baseline. That is good evidence for this single run, though it does not prove all error paths clean up properly.

### 9.1. Compare by Identity

If total file handles remain 24 because one new handle stayed open while one old handle closed, a delta of 0 can still hide a leak. Compare identities/paths/owners where tools allow.

### 9.2. Document Legitimately Retained Resources

For example, a connection pool opens one extra connection and keeps it idle for reuse. Record:

- Which pool owns the connection.
- Whether the pool has a maximum limit.
- Whether idle timeout or eviction policies exist.
- Whether the count stabilizes across subsequent runs.

Do not declare a leak solely because after exceeds before.

## 10. Reading Deltas and Classifying Results

A helpful classification table:

| Outcome | Initial interpretation | Next step |
| --- | --- | --- |
| Delta = 0, stable identities | Resources released or none created | Repeat workload and test error paths |
| Positive delta, stabilizes after first run | Possible lazy initialization/cache/pool warmup | Verify owner, bounds, and eviction |
| Positive delta growing every run | Sign of leak or accumulating backlog | Track identities and lifecycles across rounds |
| Negative delta | Background resources closed or pool shrank | Verify change was intentional and harmless |
| Count unchanged yet identities shift | Replacement open/close or masked leak | Compare individual resource identities |
| Unstable snapshots | Background workload or misaligned capture timing | Control background load and repeat captures |

### 10.1. Legitimately Retained Resources

Some resources outlive a single operation:

- Connection pools retaining idle connections.
- Worker pools retaining threads for upcoming tasks.
- Runtimes retaining caches, modules, or code metadata.
- Loggers holding log file handles.
- DNS/TLS/session caches holding state.
- Listener sockets persisting for service lifetime.

These are not leaks when lifetime, ownership, capacity, and reclamation policies are clear.

### 10.2. Signs of a Leak

A resource is suspicious when:

- No operation/owner still needs it.
- No retention or reuse policy applies.
- No corresponding cleanup path exists.
- Counts grow proportionally with workload runs.
- Resources fail to drop after a reasonable quiescence interval.
- Resources eventually approach system limits or degrade service.

## 11. Repeating the Workload to Spot Trends

A single before/after check is one sample. Run the same workload repeatedly with identical inputs and conditions:

1. Capture baseline \(R_0\).
2. Run workload once, clean up, capture \(R_1\).
3. Repeat and capture \(R_2, R_3, ...\).
4. Plot or tabulate counts by run count.
5. Check which resources rise steadily, rise once then plateau, or fluctuate.

Example:

| Completed runs | File handle | Socket | Subscription |
| ---: | ---: | ---: | ---: |
| 0 | 24 | 5 | 2 |
| 1 | 24 | 5 | 2 |
| 2 | 24 | 5 | 2 |
| 3 | 24 | 5 | 2 |
| 4 | 24 | 5 | 2 |

Steady counts suggest lifecycles are managed properly for this workload.

Another example:

| Completed runs | File handle | Socket | Subscription |
| ---: | ---: | ---: | ---: |
| 0 | 24 | 5 | 2 |
| 1 | 25 | 5 | 3 |
| 2 | 26 | 5 | 4 |
| 3 | 27 | 5 | 5 |
| 4 | 28 | 5 | 6 |

Subscriptions and file handles increasing on every run warrant investigation. Still verify they are not being stored in a bounded registry/cache or owned by another valid component.

### 11.1. Rising Once Then Stabilizing

If threads jump from 10 to 14 on the first run and stay at 14, the runtime may have initialized a worker pool. If 4 threads are added after every run, inspect which threads are spawned and why they do not exit.

### 11.2. Rising Then Falling Slowly

Some resources have idle timeouts or asynchronous cleanup. Capturing immediately upon completion may show elevated counts; wait until the cleanup policy window elapses and re-measure. Record wait duration so intentional delayed cleanup is not mistaken for a leak.

### 11.3. Do Not Wait Forever for Counts to Drop

If there is no timeout policy and no active owner remains, waiting longer will not fix a leak. Set a wait window grounded in the system's contract and log remaining resources when it expires.

## 12. Tracking File Descriptors and File Handles

File descriptors/handles can represent:

- Regular files.
- Sockets.
- Pipes.
- Devices.
- OS events or objects.
- Other resource types depending on platform.

A process exhausting handles may fail to open new files or sockets even with ample free memory.

### 12.1. Details to Record

- Total handle count.
- Handles by type if provided by the tool.
- File paths or object names.
- Creation timestamps if available.
- Related owners/operations.
- Handles remaining after the workload.

### 12.2. Handle Count Does Not Always Equal File Count

Sockets or pipes can also consume descriptors/handles. One file can be opened multiple times, creating multiple handles. Understand tool semantics before naming columns or making comparisons.

### 12.3. Checking Error Paths

Ensure handles are closed when:

- Reads/writes succeed.
- Parsing or validation fails.
- Timeouts or cancellations occur.
- Callbacks throw errors.
- Child operations fail.
- Shutdown occurs mid-flight.

## 13. Tracking Sockets and Network Connections

Sockets can exist in multiple states:

- Listening.
- Established.
- Connecting.
- Closing.
- Time-wait or OS-equivalent states.

Not every socket visible in system tables represents a process socket leak. For example, certain TCP states persist after the process closes the socket per protocol lifecycle and are managed by the kernel.

### 13.1. Distinguishing Process-Owned Sockets from Kernel State

Host-wide socket counts include other processes' sockets and kernel-retained states. When investigating a service leak, filter appropriately by process/namespace/endpoint.

### 13.2. Connection Pools

Connection pools intentionally keep idle connections open. Compare:

- Open connections.
- Active/borrowed connections.
- Idle connections.
- Pending acquire waiters.
- Connection creation/close rates.
- Pool maximum and idle eviction.

If active connections fail to drop after a terminal operation, check whether callers returned connections to the pool. If open count stays steady while active count returns to baseline, that is typically normal pool behavior.

## 14. Tracking Threads, Workers, and Processes

Thread pools commonly keep worker threads alive after tasks finish. Hence thread counts do not necessarily drop back to startup values after every operation.

Observe:

- Thread count per process.
- Thread IDs/names.
- Thread states and stacks.
- Active/idle workers.
- Running or queued tasks.
- Thread creation and exit counts.
- Child processes spawned by the workload.

### 14.1. Long-Lived Workers Are Not Automatically Leaks

Worker pools retain threads for reuse. Warning signs are worker counts growing continuously past pool maximums, ownerless threads, or threads stuck holding resources.

### 14.2. Child Processes

If a workload spawns child processes, verify:

- Are child processes waited/joined?
- Are exit codes collected?
- Are pipes/`stdin`/`stdout`/`stderr` closed?
- Can child processes spawn grandchildren?
- Does parent shutdown stop children per policy?

Child processes alive after parent completion may be a leak or may have transferred ownership to another supervisor; check the contract.

## 15. Tracking Timers, Subscriptions, and Listeners

Timers and subscriptions rarely show up cleanly in OS handle counts. They require application/runtime diagnostics:

- Registered timer count.
- Active/cancelled/disposed timers.
- Listener/subscriber count per source.
- Subscription IDs and owners.
- Running or pending callbacks.
- Event handlers attached to long-lived objects.

### 15.1. Why Forgotten Subscriptions Retain Objects

An event source can retain a reference to its subscriber. Even if the caller stops using an object, an undisposed subscription can prevent reclamation of the object and its attached resources.

### 15.2. Timers and Late-Running Callbacks

Cancelling a timer does not always abort an already-running callback. When measuring post-operation, wait for active callbacks to finish or verify they no longer touch resources.

### 15.3. Shared Listeners

A service-wide listener may outlive individual requests. Never dispose a shared listener when a single request ends; separate request-scoped ownership from service-scoped ownership.

## 16. Tracking Temporary Files and Storage Resources

Temporary files can be left behind when:

- An operation crashes before cleanup.
- An exception skips the delete step.
- The process is forcibly terminated.
- File handles remain open, blocking deletion on some platforms.
- Cleanup jobs run late.
- Ownership transfers without updating metadata.

### 16.1. Tracking Paths and Owners

Record paths, sizes, creation times, operation IDs, and cleanup statuses. Do not merely count files in a directory if multiple processes share that directory.

### 16.2. Cleanup on Process Exit

Some files may be auto-deleted by the OS upon closing the final handle; others persist durably. Do not rely on platform-specific behavior if portability is needed. Use dedicated staging directories and reconciliation jobs with ownership metadata.

## 17. Async Operations and Snapshot Timing

An operation may return to its caller before all background work finishes, depending on API and design. Capturing a snapshot right when the caller receives a response may catch child tasks legitimately still using resources.

Before taking the "after" snapshot, confirm:

- The parent operation is terminal.
- Child tasks finished or explicitly transferred ownership.
- I/O completion/cancellation is confirmed.
- Related callbacks and continuations completed.
- Connections and handles were released or returned to pools.
- Operation-scoped timers/subscriptions were disposed.

### 17.1. Caller Complete Does Not Mean Worker Complete

An API may return "accepted" or "queued"; that acknowledges receipt, not completion. An API timeout may stop waiting while server-side execution continues.

Base snapshot timing on the terminal state of the operation under measurement.

### 17.2. Late Completion

If an operation finishes after the post-run snapshot, resources may drop later. Record late completions and take an extra snapshot after a defined delay rather than concluding prematurely.

## 18. Worked Example: File Read and Database Query Operation

Suppose a worker receives a job, opens an input file, borrows a database connection, writes results to a temporary file, and returns a result.

### 18.1. Resource Contract

| Resource | Owner | When released |
| --- | --- | --- |
| Input file handle | Job operation | After reading finishes or on error |
| Database connection | Job while borrowed | Returned to pool after query/transaction |
| Temporary file | Job operation | Deleted after publish or on failure |
| Worker task | Worker pool | Terminal after success/failure/cancel |
| Pool connection | Pool/service | May remain open in idle state |

### 18.2. Lifecycle Pseudocode

~~~text
run_job(input_path, cancellation):
    input = open_file(input_path)
    connection = null
    temp = null
    try:
        check_cancelled(cancellation)
        connection = pool.acquire(deadline, cancellation)
        temp = create_temp_file(job_id)
        rows = read_and_process(input, connection, cancellation)
        write_result(temp, rows)
        check_cancelled(cancellation)
        publish_result(temp)
        temp = null          # ownership transferred by publish
    finally:
        if temp is not null:
            delete_and_close(temp)
        if connection is not null:
            pool.release(connection)
        close(input)
~~~

This pseudocode illustrates ownership. Real APIs may use scopes, guards, `defer`, `finally`, or other resource managers. When `publish_result` transfers the file to a new owner, setting `temp = null` indicates the operation no longer owns it.

### 18.3. Illustrative Snapshot Results

| Resource | Before | During | After |
| --- | ---: | ---: | ---: |
| Input file handle | 24 | 25 | 24 |
| Open database connection | 8 | 8 | 8 |
| Active database connection | 2 | 3 | 2 |
| Job temporary file | 0 | 1 | 0 |
| Worker thread | 12 | 12 | 12 |
| Active job task | 0 | 1 | 0 |

Results show file handles and active connections returned to baseline; the pool kept total open connections steady; worker threads are reused; the task finished; and the temporary file was deleted or transferred per contract.

## 19. Platform Observation Tools

Choose tools based on resource type and OS/runtime:

| Source/tool | Observable items | Notes |
| --- | --- | --- |
| Process metrics/API | Thread count, handle count, memory | OS and permission dependent |
| OS process inspector | Files/handles, sockets, child processes | May require elevated privileges |
| Network connection table | Socket states and endpoints | Filter by process/namespace |
| Runtime diagnostics | Tasks, thread pools, timers, GC, events | Depends on runtime/provider version |
| Application resource registry | Subscriptions, pools, timers, and owners | Requires application instrumentation |
| Filesystem inventory | Temporary files, sizes, and ages | Filter by workspace/operation |
| Distributed tracing | Operation and dependency lifetimes | Requires correlation context |

Platform examples:

- Unix-like systems can use `lsof`, `ss`, process inspection tools, or `/proc` data where supported.
- Windows can use Process Explorer/Handle or process management APIs to observe handles and threads.
- Container platforms can expose process metrics, cgroup counters, and container diagnostics.

Command names, privileges, and output vary by OS/version. These examples are tool suggestions, not universally portable commands.

### 19.1. Access Permissions and Sensitive Data

Handle lists, socket endpoints, file paths, process command lines, and dumps can reveal system structure or sensitive information. Collect only within authorized scopes, protect snapshot files, and redact unnecessary details.

### 19.2. Observation Tools Have Overhead

Frequent handle scanning or dumping consumes CPU/I/O and shifts timing. Use reasonable frequencies, prefer lightweight snapshots first, and escalate detail when testing a specific hypothesis.

## 20. Designing Experiments for Reliable Conclusions

A sound experiment controls for:

- Identical build and runtime versions.
- Identical process/instance or aggregation method.
- Identical inputs and iteration counts.
- Identical concurrency and background load.
- Identical cleanup/quiescence wait times.
- Identical snapshot filters and tools.
- Identical pool/cache/idle-timeout policies.

### 20.1. Include a Control Run

Run a pass performing no workload operations to observe how background resources fluctuate on their own. If a service periodically refreshes connections or rotates logs, baselines may drift even without test workloads.

### 20.2. Test Success, Failure, and Cancellation

Cleanup must be verified across multiple paths:

- Success.
- Validation failure.
- I/O error.
- Dependency timeout.
- Cancellation.
- Process shutdown.

An operation might clean up properly on success yet leak resources when an exception strikes mid-way.

### 20.3. Separate Warm-Up from Measurement

Run several warm-up iterations so the runtime initializes pools/caches, then record the steady-state baseline. If investigating a startup leak, measure separately from process start and mark it as a distinct experiment.

## 21. Common Practice Mistakes

**Taking the after snapshot as soon as the caller gets a response.** Child tasks or I/O may still be running; wait for terminal state and quiescence first.

**Comparing counts from mismatched scopes.** Use the exact same process, container, or host and identical filters.

**Concluding a leak from one positive delta.** It may be pools, caches, or lazy initialization; check owners, bounds, and trends.

**Looking only at total handle count.** One leak can be masked by another closing resource; compare identities where possible.

**Assuming thread count must return to baseline.** Thread pools may retain workers for reuse.

**Closing the connection pool to force counts down.** This breaks shared resources; operations must return connections per contract.

**Ignoring async completion.** Caller timeout does not prove underlying work stopped.

**Skipping error paths.** Leaks often appear only on exceptions, cancellations, or shutdowns.

**Running uncontrolled background workloads.** Health checks, telemetry, and refreshes skew metrics.

**Running heavy tools too frequently.** Snapshots/dumps add overhead and disrupt services.

## 22. Lab Result Recording Table

Use the following template for each run:

| Field | Information to record |
| --- | --- |
| Build/runtime version | Artifact and runtime under test |
| Process/instance | PID, container/VM, or instance ID |
| Workload ID | Unique identifier for the run |
| Workload input | Input type, count, size |
| Start/end time | Start time and operation terminal time |
| Cleanup/quiescence | Wait conditions and duration |
| Resource type | File, socket, connection, thread, timer... |
| Before | Count and identities before workload |
| During/peak | Count or peak during workload if captured |
| After | Count and identities after cleanup |
| Delta | After minus Before |
| Expected retained | Legitimately retained resources and owners |
| Evidence | Snapshots, traces, logs, or command outputs |
| Conclusion | Stable, expected retention, suspicious, or leak confirmed |

Never record "leak confirmed" from a delta alone. You need ownership/lifetime evidence and a trend or reproduction.

## 23. Self-Practice Exercises

### Exercise A — File Handles

1. Pick an operation that reads a test file.
2. Capture the process's baseline file handles.
3. Run the operation and observe handle counts rise.
4. Wait for completion.
5. Re-capture and check for handles belonging to the test file.
6. Repeat several times to verify handles do not climb steadily.

**Expectation:** The file handle closes after the operation. If it stays open, locate the owner and missing cleanup path.

### Exercise B — Connection Pool

1. Capture total connections and active connections.
2. Run a job requiring the database.
3. Observe active connections rise.
4. Wait for the job to reach terminal state.
5. Re-capture total and active connections.
6. Repeat and compare pool count against pool maximum.

**Expectation:** Active count returns to baseline; open count may remain steady due to pool reuse. Do not require closing idle connections if the pool is designed to retain them.

### Exercise C — Subscriptions or Timers

1. Record subscription/timer counts before the operation.
2. Create an explicitly owned subscription/timer.
3. Complete or cancel the operation.
4. Dispose/unregister via the API.
5. Capture counts and identities after cleanup.
6. Repeat several times and verify trends.

**Expectation:** Operation-scoped subscriptions/timers are removed; service-wide listeners may persist if validly owned.

### Exercise D — Cancellation While Waiting

1. Create an operation waiting on a controllable queue or I/O.
2. Capture resources while the operation is waiting.
3. Trigger cancellation.
4. Confirm the waiter wakes up and the operation reaches terminal state.
5. Capture resources after cleanup.
6. Verify no orphan tasks or held handles remain.

**Expectation:** Cancellation propagates to waiters; resources are released only once the operation stops using them.

## 24. Self-Check

**Question 1.** Why capture the baseline after warm-up?

**Answer:** Runtimes, worker pools, loggers, and connection pools may lazily initialize resources. A steady-state baseline separates background resources from workload-created resources.

**Question 2.** What is the delta formula?

**Answer:** Delta equals post-cleanup count minus pre-workload count, using the exact same scope and measurement method.

**Question 3.** Does a positive delta prove a resource leak?

**Answer:** No. Resources may be legitimately retained by pools, caches, or lazy initialization. Verify owners, policies, and trends across runs.

**Question 4.** Why capture a snapshot while the workload is running?

**Answer:** A mid-run snapshot shows peak resources or transient resources created during execution; before/after misses resources opened and closed before the final check.

**Question 5.** Why might thread count not return to baseline?

**Answer:** Thread pools can retain workers for reuse. Check active/idle states, pool maximums, and thread count trends.

**Question 6.** Why compare resource identities in addition to total counts?

**Answer:** An old resource can leak while another closes, leaving total count unchanged. Identities identify the exact persisting objects.

**Question 7.** Is caller timeout sufficient before taking the after snapshot?

**Answer:** No. Underlying operations may keep running. Confirm terminal state, I/O completion/cancellation, and cleanup.

**Question 8.** Why might a connection pool keep open connections after an operation?

**Answer:** Pools retain idle connections for reuse. Distinguish open counts from active/borrowed counts and inspect pool policies.

**Question 9.** Which termination paths should be tested?

**Answer:** Success, failure, timeout, cancellation, and shutdown, since each path may traverse different cleanup logic.

**Question 10.** When can a leak be concluded more reliably?

**Answer:** When a resource lacks a valid owner, has no retention policy, is not released per lifecycle, and accumulates in count/identity across runs after quiescence.

**Takeaway:** Capture snapshots before, during, and after workloads within the same scope; wait for operation termination and cleanup/quiescence before taking after readings. Compare both counts and identities across file handles, sockets, connections, threads, timers, subscriptions, and temporary files. A positive delta may reflect valid pooling or caching; verify owners, bounds, eviction, and trends over repeated runs. Test success, failure, timeout, cancellation, and shutdown; preserve evidence of timestamps, tools, filters, and resource owners. This method applies to the runtime of programs and software in general, independent of programming language.
