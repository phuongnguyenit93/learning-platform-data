# OutOfMemoryError and Post-Error Process Behavior

## Lesson Objectives

`OutOfMemoryError` (OOME) is a JVM error indicating that a memory allocation request cannot be satisfied under current conditions. The error can occur when the heap is full, metaspace is exhausted, a native thread cannot be created, direct buffers exceed their limit, or the JVM cannot obtain additional native memory. Each cause has different symptoms and impacts.

One thread receiving an OOME does not automatically prove the entire JVM has stopped. One thread may terminate while other threads keep running; the process may stay alive yet no longer be able to serve requests safely. In some situations, the JVM or runtime environment may terminate the process, such as when exit-on-OOME policies are enabled or when a severe native allocation failure occurs.

Reliability testing must verify the state of threads, the process, and business operations after the error. You need to know which requests committed, which have unknown outcomes, whether pools can replace workers, whether readiness accurately reflects state, whether diagnostic evidence was written, and whether recovery restores the service to a safe state.

After this lesson, you will be able to:

- Distinguish the types of `OutOfMemoryError` and their associated memory regions.
- Explain why OOME can terminate a single thread, cause process exit, or leave the process alive in a degraded state.
- Test the behavior of uncaught exception handlers, thread pools, and shutdown hooks.
- Analyze the risk of partial side effects when OOME occurs mid-operation.
- Design bounded fault injection in an isolated test JVM.
- Collect heap dumps, GC logs, JFR, error logs, and native memory evidence.
- Define readiness, restart policies, RTO, and recovery criteria after OOME.

## 1. What Is OutOfMemoryError?

`OutOfMemoryError` is a subclass of `java.lang.Error`. The JVM throws this error when it cannot satisfy an allocation or related memory resource request. It is not a normal business exception.

Several causes:

- The heap lacks enough free space to allocate an object.
- The garbage collector tried to reclaim memory but could not free enough capacity.
- Metaspace or compressed class space reached its limit.
- Direct byte buffers exceeded the direct memory limit.
- The JVM cannot create more native threads due to OS or resource limits.
- An array allocation request exceeds implementation limits.
- A native allocation or VM internal operation failed.

OOME is a symptom of a resource limit. It does not by itself identify the root cause. You must correlate the error message with heap usage, GC behavior, native memory, thread count, container limits, and workload.

### 1.1. Distinguishing Heap and Native Memory

The heap is the memory region where most Java objects are allocated and managed by the garbage collector. The JVM also needs native memory for many other activities:

- Metaspace storing class metadata.
- Thread stacks for each thread.
- Direct buffers and certain off-heap regions.
- JIT compiler, code cache, and VM internal structures.
- JNI or native libraries.
- GC data structures and runtime management regions.

Therefore, free heap space does not prove the process has enough memory. A process can hit OOME when creating threads or direct buffers even when the heap has not touched `-Xmx`.

### 1.2. Heap Limit and Container Limit Are Two Different Limits

The `-Xmx` flag caps the maximum heap size per JVM configuration. The container or operating system caps the total memory a process can consume, including heap, native memory, thread stacks, mapped files, and libraries.

If total memory exceeds the cgroup/container limit, the OS may kill the process without a Java `OutOfMemoryError` or a heap dump. Consequently, tests must distinguish:

- JVM throws OOME and writes evidence.
- Process is terminated by the OS/container OOM killer.
- JVM fails to allocate native memory and reports an error.

These are distinct failure modes and may require different monitoring mechanisms.

## 2. Common Types of OutOfMemoryError

The OOME message typically hints at the exhausted resource region. Exact wording depends on the JDK, collector, and implementation.

| Common Message | Related Region/Resource | Investigation Direction |
|---|---|---|
| `Java heap space` | Java heap | Heap histogram, dominator tree, retained size, allocation, and GC |
| `GC overhead limit exceeded` | GC spends most of its time reclaiming very little | GC logs, allocation rate, live set, and leaks |
| `Metaspace` | Class metadata | Classloader retention, dynamic class generation, metaspace limit |
| `Compressed class space` | Class metadata in compressed class space | Class loading/unloading and class space limit |
| `Direct buffer memory` | Direct/off-heap buffers | Buffer pool usage, release lifecycle, and direct memory limit |
| `Unable to create new native thread` | Native threads/resource limits | Thread count, stack size, process limits, container PID limit |
| `Requested array size exceeds VM limit` | Array size exceeds VM limit | Input size, integer overflow, allocation requests |
| `Native memory allocation (malloc) failed` | Native allocation | Native Memory Tracking, RSS, cgroups, and native libraries |

Do not classify root causes solely by string-matching the message. An OOME can be thrown at an unexpected site if the allocation failure happens inside error-handling code or a library.

### 2.1. Java Heap Space

Long-lived objects can push the heap to its limit. Common causes:

- Collections or caches without eviction.
- Queues accumulating when consumers are slow.
- Retaining references beyond their intended lifecycle.
- Loading entire large files or responses into memory.
- Unbounded data buffering.
- Excessive request concurrency.
- Object graphs held by static fields, listeners, or thread locals.

Heap dumps help identify objects retaining large amounts of memory and the reference paths keeping them alive. A heap dump is a point-in-time snapshot; compare it against workload, GC logs, and other dumps when investigating leaks.

### 2.2. GC Overhead Limit Exceeded

This message typically appears when the JVM spends the vast majority of its time on garbage collection while reclaiming very little heap. It signals that the live set is near the limit or allocation pressure is extremely high.

Not every collector or configuration uses the same thresholds or emits this message. During tests, record JDK version, collector, and JVM flags.

### 2.3. Metaspace

Metaspace holds class metadata and typically resides in native memory. Unreleased classloaders can retain metadata longer than expected. Dynamic proxies, plugins, hot reloads, or continuous class generation can grow metaspace.

Investigate class loading/unloading, classloader retention, and the `MaxMetaspaceSize` limit. Raising the limit only delays the error if the root cause is a classloader leak.

### 2.4. Direct Buffer Memory

`DirectByteBuffer` uses memory outside the heap. Network applications or I/O libraries may use direct buffers to reduce copies. Buffers must be released according to an appropriate lifecycle; retaining references or using unbounded pools can exhaust direct memory.

Monitor direct buffer pool count, memory used, capacity, and configured limits. Heap dumps may show wrapper objects, but do not necessarily capture all native allocations.

### 2.5. Unable to Create New Native Thread

The JVM needs OS resources to create threads. This error can stem from:

- Too many threads or a thread leak.
- Container PID/thread limits.
- OS process/user limits.
- Insufficient native memory for thread stacks.
- Stack size configured too large relative to thread count.

The heap may still have plenty of free space when this error happens. Check thread counts, thread states, stack sizes, process limits, and cgroup PID limits.

### 2.6. Native Memory Allocation Failure

JNI libraries, the JVM, or the runtime may need to allocate native memory. Native errors may include allocation size and reason details. Some severe failures prevent the VM from continuing safely.

Native Memory Tracking (NMT), if enabled and supported by the JDK in use, helps categorize JVM-managed native memory. NMT does not observe every allocation made by libraries external to the JVM.

## 3. What Happens to a Thread When OOME Is Thrown?

OOME is an `Error` thrown at the point of the failed allocation. If uncaught, it follows that thread's uncaught exception mechanism.

### 3.1. Thread Termination Does Not Mean Process Termination

In Java, an uncaught exception on a thread typically terminates that thread after the uncaught exception handler is invoked. The JVM process can keep running if other non-daemon threads remain active and no process-exit condition applies.

Examples:

- OOME in a worker thread may terminate only that worker.
- OOME in the `main` thread may terminate `main`, while other non-daemon threads keep the JVM alive.
- OOME in a management or essential thread can render the service unable to process work even though the process still exists.
- Severe OOME or an exit-on-OOME configuration can cause the entire process to terminate.

Do not infer process status solely from seeing an `OutOfMemoryError` line in logs. Observe PID, process exit code, thread list, and readiness.

### 3.2. Thread Pools May Spawn Replacement Workers

Some executors detect abnormal worker termination and create replacement workers to maintain target thread counts. However, creating new threads also requires native memory and OS resources. After an OOME, worker replacement itself may fail.

Tests must verify:

- Which workers terminated.
- Whether the executor spawned new workers.
- Whether new workers can actually execute tasks.
- Whether queued tasks grow or get stuck.
- Whether the pool keeps reporting active despite zero throughput.

Do not assume a thread pool self-recovers merely because `corePoolSize` or `maximumPoolSize` is configured.

### 3.3. UncaughtExceptionHandler

An `UncaughtExceptionHandler` can log messages, emit metrics, or record diagnostics when a thread terminates from an uncaught error. The handler must be minimal because it too may need to allocate memory, format strings, or call a logging pipeline that is starved of resources.

The handler is not a recovery mechanism. It cannot guarantee the application continues safely after an OOME.

### 3.4. Shutdown Hooks

Shutdown hooks run when the JVM initiates a normal shutdown sequence per supported mechanisms. They are not guaranteed to run when a process is forcibly killed, terminated by a container OOM killer, or experiences host power loss.

Do not place all critical evidence collection solely inside shutdown hooks. Heap dumps, GC logs, and error files must be configured before an error occurs.

## 4. Can the JVM Continue Running Safely After OOME?

There is no single answer for every OOME. The outcome depends on error location, resource type, JDK, configuration, heap state, and how the application handles it.

### 4.1. Catching OutOfMemoryError Does Not Guarantee Recovery

At the language level, code can catch `Error`, including `OutOfMemoryError`. Yet after an OOME:

- The application may be unable to allocate new objects.
- The error may have occurred midway through an incomplete operation.
- Cleanup may require allocations or logging and fail again.
- Thread pools or queues may have lost workers or accumulated backlogs.
- Some business state may have been partially mutated.
- Native memory or OS resources may still remain exhausted.

Do not catch OOME at every layer and continue returning success. Only handle it at deliberate boundaries with minimal actions, tested behavior, and clear fail-fast/restart policies.

### 4.2. Operations May Be Left in an Indeterminate State

Example request flow:

1. Receive payload.
2. Write transaction to database.
3. Update cache.
4. Build response object.
5. Return response to client.

If OOME happens after step 2, the transaction may have committed while the client receives no response. The client may retry and create duplicates if the operation is not idempotent.

If the error happens before commit, the transaction may roll back or the connection may close; verify via database state. Do not assume rollback merely because the thread caught or threw OOME.

### 4.3. Process Alive but Service No Longer Ready

A process may still have a PID and pass a liveness probe, yet:

- The worker pool is short on threads.
- The heap is nearly full and GC pauses are prolonged.
- The request queue grows continuously.
- Critical operations achieve zero goodput.
- A dependency or connection pool cannot recover.

Readiness must reflect the ability to serve safely. An alive process should not necessarily continue receiving traffic.

### 4.4. When Is a Restart Needed?

Restarting can be a sound recovery strategy if the process is no longer reliable or cannot re-establish capacity. However, a restart does not fix the root cause. If a memory leak or workload overload persists, the new process may OOM again.

A restart policy must combine:

- Restart limits and backoff.
- Readiness gates before accepting traffic.
- Sufficient capacity for new instances.
- Idempotency and reconciliation for in-flight requests.
- Preservation of heap dumps, logs, and crash evidence.
- Root-cause investigation before scaling load back up.

## 5. JVM Policies Related to OOME

The JVM provides options to capture evidence or dictate process behavior. Flag names, support, and exact semantics can vary by JDK vendor/version. Always check the documentation for the actual runtime and test in a test environment.

### 5.1. Heap Dump on OOME

Commonly used options:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/my-service/heapdump.hprof
~~~

Heap dumps aid investigation of object graphs, retained sizes, and reference chains. Ensure:

- Sufficient disk space.
- Write permissions for the process.
- Persistent volume if containers may be replaced.
- Restricted access rights since dumps may contain sensitive data.
- Safe storage, retention, and deletion procedures.

Heap dumps can lengthen stop times or fail to write if the disk is full, the filesystem errors, or the process is killed abruptly. Do not treat enabling the flag as proof that a dump will always exist.

### 5.2. ExitOnOutOfMemoryError and CrashOnOutOfMemoryError

Some JDKs support:

~~~bash
-XX:+ExitOnOutOfMemoryError
-XX:+CrashOnOutOfMemoryError
~~~

These options express a policy of terminating the process upon OOME according to runtime behavior. They help orchestrators spin up a fresh instance instead of leaving a degraded process taking traffic.

Before using:

- Verify the flag is supported in your JDK/vendor/version.
- Understand the difference between exit and crash in your operational environment.
- Verify that heap dumps and error logs are written in the desired order before process exit.
- Ensure restart loops do not worsen outages.
- Verify sufficient capacity for new instances to start and warm up.

Do not enable these flags merely to mask memory leaks or replace readiness/reconciliation.

### 5.3. OnOutOfMemoryError

Some runtimes support running a hook command on OOME. The command must be tiny, have a clear timeout, and not depend on the failing process's memory. A complex hook may fail to run or delay termination.

Do not put secrets on the command line, do not ship dumps to uncontrolled locations, and do not let the hook trigger a cascade of service calls that add load.

### 5.4. JVM Error Files

For fatal VM errors, the error file option can save an incident report:

~~~bash
-XX:ErrorFile=/var/log/my-service/hs_err_pid%p.log
~~~

This file is useful for VM crashes or JVM-recorded native failures. It differs from heap dumps and GC logs. Verify write permissions, space, and how it is collected from containers.

### 5.5. GC Logging

On modern JDKs, unified logging syntax is commonly used for GC logs, for example:

~~~bash
-Xlog:gc*,safepoint:file=/var/log/my-service/gc.log:time,uptime,level,tags
~~~

Logging syntax may differ on older JDKs. GC logs help identify allocation pressure, pause times, heap occupancy, and reclaimability before the error.

## 6. Root-Cause Diagnosis

Do not conclude a memory leak just because heap grows. Distinguish large live sets from workload, reference-retention leaks, allocation bursts, native memory growth, and container limits.

### 6.1. Heap Dumps

In a heap dump, inspect:

- Histogram by class.
- Dominator tree.
- Retained heap size.
- Reference chains to GC roots.
- Collections/caches/queues growing abnormally.
- `ThreadLocal`, static fields, listeners, or classloaders holding objects.

Compare dumps across different timestamps after full GCs if the collection method allows. A single dump cannot always distinguish a valid cache from a leak.

### 6.2. GC Logs and Allocation Rate

Observe:

- Heap before/after GC.
- Old-generation occupancy.
- Allocation rate.
- Promotion rate.
- Pause duration and frequency.
- Concurrent cycles and failures.
- Repeated Full GCs.

If post-GC heap rises continuously across equivalent cycles, investigate retained objects. If heap drops cleanly yet allocation rate is very high, workload or object churn may be the cause.

### 6.3. Java Flight Recorder

JFR can expose allocations, GC, threads, locks, sockets, and runtime events depending on configuration. JFR is generally lighter than some other profiling methods, yet overhead and event retention must still be measured in the target environment.

Record when the recording started and its event configuration. JFR does not replace heap dumps when object-graph analysis is required.

### 6.4. Native Memory Tracking

If NMT is enabled at startup and supported by the JDK, native memory summary/detail output can show JVM-managed memory categories. NMT does not cover all native libraries and carries overhead, so decide whether to enable it based on observability goals.

### 6.5. OS and Container Evidence

Collect:

- RSS and virtual memory.
- Cgroup memory current/limit and OOM events.
- PID/thread counts and limits.
- Container restart count and exit reason.
- Free disk space for heap dumps/logs.
- Native library allocations if appropriate tools exist.

If a container is killed by the OOM killer, the JVM may not have an opportunity to log OOME or write a heap dump. Evidence from the orchestrator and kernel becomes critical.

## 7. Impact on Requests and Transactions

OOME is a runtime error, yet its consequences typically surface in business operations.

### 7.1. OOME Before Side Effects Begin

If the error happens before writing data or calling downstreams, the operation may not have produced side effects. Still, verify using transaction logs or querying by operation ID.

### 7.2. OOME Mid-Processing

If the error occurs after partial data has been written or an external API called, state may be ambiguous. Transaction boundaries determine what rolls back.

### 7.3. OOME After Commit but Before Response

The database may have committed while the caller never received a response. Retries without idempotency can create duplicates.

Design should incorporate:

- Operation IDs or idempotency keys.
- Durable transaction records.
- Status lookups.
- Outbox for asynchronous side effects.
- Reconciliation after process restart.

### 7.4. OOME During Logging or Cleanup

Logging, metric label construction, and cleanup code may require allocations. Once OOME occurs, those operations may also fail.

Keep emergency paths simple. Rely on pre-configured evidence such as GC logs, heap dumps, and process exit events rather than expecting complex error-handling code to succeed.

## 8. Thread Pools, Queues, and Post-OOME Process State

### 8.1. Lost Workers

If a worker terminates, the executor may shrink active threads or spawn new workers depending on executor type and pool state. Tests should observe actual pool size and completed task counts rather than only inspecting configuration.

### 8.2. Queues Continuing to Accept Tasks

If ingress stays open while the worker pool lacks capacity, queues can grow. Unbounded queues can further exhaust the heap. Readiness and admission control must block new load exceeding processing capacity.

### 8.3. Thread Starvation

Some workers may remain alive yet stay stuck in blocking calls or cleanup. The process has a PID and high thread count while goodput is zero. Thread dumps and JFR help analyze this state.

### 8.4. Process Alive but Unsafe

The service should be marked not-ready when critical operations cannot be guaranteed. Liveness should not force restarts simply because an external dependency is temporarily slow, whereas OOME on a critical path may be a policy trigger to fail fast.

### 8.5. Process Exit

If the JVM exits or the container is killed, the orchestrator may restart it. Verify:

- Restart delays and restart limits.
- New instances have sufficient memory headroom.
- Readiness turns healthy only after warm-up and dependency checks.
- In-flight requests are safely retried.
- Queues and transactions recover.
- Prior heap dumps/logs are preserved.

## 9. Designing Safe OOME Fault Injection

Never attempt to exhaust memory on production or shared hosts. OOME can impact the JVM, container, node, and co-located workloads.

### 9.1. Test Environment

- Use an isolated test JVM or disposable container.
- Set clear memory limits well isolated from the host.
- Use synthetic datasets.
- Bound run duration and restart counts.
- Prepare an external kill switch outside the JVM.
- Provision evidence volumes with adequate space and quotas.
- Never use production credentials.

### 9.2. Injection Methods

You may choose among:

1. Running a test JVM with a small heap and controlled allocation workload.
2. Using a test hook only in build/test profiles to throw OOME at a specific boundary.
3. Creating direct buffer or class-loading pressure in a bounded test process.
4. Spawning many threads in a container with a dedicated PID limit to test native thread exhaustion.
5. Using cgroup/container memory limits to separately test OS-level OOM kills.

These methods exercise different failure modes. A test hook throwing OOME simulates the exception path, but does not fully reproduce actual heap/native memory exhaustion state.

### 9.3. Do Not Use One Test for Every OOME Type

Heap exhaustion does not prove direct memory handling is sound. Direct buffer exhaustion does not prove thread limits are handled. A container OOM kill does not prove heap dump on OOME works.

Create separate tests for each resource type you need to verify.

### 9.4. Choosing Fault Points

To understand business impact, place failpoints at boundaries:

- Before request processing.
- While parsing or building the object graph.
- Before transaction commit.
- After commit but before response.
- In background queue workers.
- During cache refresh or batch jobs.

Only inject at boundaries that the test harness can confirm have been reached. Log run ID and operation ID before triggering the error.

## 10. OutOfMemoryError Testing Workflow

### 10.1. Baseline Preparation

1. Record JDK/vendor/version and JVM flags.
2. Record `-Xms`/`-Xmx`, collector, and container memory/PID limits.
3. Record heap, native memory, RSS, thread count, and GC baseline.
4. Run representative critical and optional workloads.
5. Record goodput, latency, queue depth, and data invariants.
6. Verify heap dump path, GC logs, error files, and disk capacity.

### 10.2. Controlled Error Injection

1. Select the right OOME type and injection mechanism.
2. Enable the fault in an isolated test JVM/container.
3. Record a marker before inducing pressure or throwing the error.
4. Run operations with correlation IDs.
5. Observe threads, process, executors, and readiness.
6. Abort the test if the fault spreads out of scope.

### 10.3. Immediate Post-Error Verification

- Were the OOME message and stack trace logged?
- Is the thread that hit the error alive or terminated?
- Do other threads keep running?
- Does the JVM PID still exist?
- Does the executor have replacement workers?
- Do readiness and liveness reflect reality?
- Do queues/backlogs grow?
- Do critical operations still achieve goodput?
- Were heap dumps/GC logs/JFR/error files saved?

### 10.4. Business Verification

Look up operation IDs to determine:

- Whether transactions committed or rolled back.
- Whether external side effects occurred.
- Whether the client received a response.
- Whether retries created duplicates.
- Whether outboxes/queues retain incomplete work.
- Whether data invariants hold.

### 10.5. Recovery

1. Take the faulty instance out of traffic if no longer safe.
2. Restart or replace the process per policy.
3. Wait for readiness gates and warm-up.
4. Restore worker/consumer concurrency gradually.
5. Replay or reconcile indeterminate operations.
6. Reconcile data and backlogs.
7. Verify goodput and latency return to SLO.

## 11. Readiness, Liveness, and Restart Policies

### 11.1. Liveness

Liveness indicates whether the process is healthy enough not to need an immediate restart. Do not tie liveness directly to every external dependency; if a dependency slows down, mass restarts can worsen the outage.

### 11.2. Readiness

Readiness governs whether an instance may receive traffic. Fail readiness when:

- Critical worker pools lose capacity.
- Heap pressure or GC pauses exceed safe thresholds persistently.
- The process is performing recovery.
- Critical dependencies fail to meet contracts.
- Data state has not yet been reconciled.

Do not rely on a single heap threshold if it causes flapping. Combine metrics and application state.

### 11.3. Restart Policy

A restart policy must balance removing degraded processes against avoiding restart loops:

- Backoff between restarts.
- Caps on consecutive restarts.
- Preservation of crash evidence before containers are replaced.
- No traffic accepted before readiness passes.
- Accounting for remaining cluster capacity.
- Circuit breakers/load shedding at ingress when multiple instances restart together.

### 11.4. Deliberate Fail-Fast

For some applications, terminating the process on OOME is safer than continuing to run in an indeterminate state. However, that decision must be tested alongside the orchestrator, transaction semantics, and recovery procedures.

## 12. SLI/SLOs for OOME and Recovery

Do not merely count OOMEs. Measure impact on logical operations and recovery time.

| SLI | Meaning |
|---|---|
| OOME count by type | Error frequency by resource region |
| Process restart count | Number of process replacements or restarts |
| Worker pool size | Effective capacity after error |
| Critical goodput | Critical logical operations completing validly |
| Request error/timeout rate | Caller-facing impact |
| p95/p99 latency | Latency under memory/GC pressure |
| GC pause and overhead | Collector impact |
| Heap after GC | Live set after reclamation |
| Native memory/RSS | Off-heap pressure |
| Queue depth and age | Accumulating work |
| Recovery time | Time until readiness and SLOs recover |
| Data integrity | Duplicates, missing operations, or partial side effects |

### 12.1. Goodput

Goodput counts only logical operations that complete validly per contract. Total request responses may include retries, errors, or duplicate operations. When OOME occurs, a process may still answer health endpoints while business goodput is zero.

### 12.2. Recovery Objectives

Set explicit targets for:

- Time to detect OOME.
- Time to drain unsafe instances out of traffic.
- Restart and warm-up duration.
- Time to restore critical goodput.
- Time to drain queues and reconcile operations.
- Maximum data loss per RPO if applicable.

RTO must be measured from the defined fault timestamp until the service meets recovery criteria, not merely until a new process gets a PID.

## 13. Evidence to Collect

### 13.1. Runtime Identity

- Run ID, operation ID, and correlation ID.
- JDK vendor/version.
- Authorized JVM command line/flags.
- Collector and memory limits.
- Application build/config revision.
- Container ID, pod/instance ID, and restart count.

### 13.2. JVM Artifacts

- OOME message and stack trace.
- Heap dump if successfully written.
- GC logs before and after the error.
- JFR recording if enabled.
- Thread dumps before/after if safely obtainable.
- `hs_err` file if the VM crashed.
- NMT summary/detail if enabled and relevant.

### 13.3. Host/Container Artifacts

- RSS, cgroup memory current/limit.
- OOM events and exit reason.
- PID/thread counts and limits.
- Disk capacity and dump write outcome.
- Container restart timeline.

### 13.4. Business Evidence

- Operation ID and transaction state.
- Commit/rollback references.
- Client response/timeout timeline.
- Retry attempts and idempotency keys.
- Outbox/queue state.
- Duplicate/missing side effect counts.
- Reconciliation results.

Heap dumps can contain payloads, tokens, personal data, or sensitive data in the object graph. Restrict access, encrypt at rest, and apply proper retention.

## 14. Example Test JVM Configuration

An isolated test JVM can run with a small heap, dump path, and GC logging:

~~~bash
java \
  -Xms128m \
  -Xmx256m \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/artifacts/heapdump.hprof \
  -Xlog:gc*:file=/artifacts/gc.log:time,uptime,level,tags \
  -jar reliability-test-app.jar
~~~

This is an illustrative configuration for JDKs supporting unified logging syntax. Verify actual version and flags. The container memory limit must exceed max heap enough to accommodate native memory, thread stacks, metaspace, and overhead; otherwise, the OS may kill the process before the JVM writes the heap dump.

Do not use illustrative heap sizes for production. Choose limits based on workload, headroom, and test environment resources.

## 15. Example Checking Operations After OOME

Suppose a worker handles a reservation creation command:

1. Worker receives a message with an operation ID.
2. Writes the reservation to the database.
3. Updates the cache.
4. ACKs the message.

Inject OOME after database commit but before ACK:

- The worker may terminate.
- The broker may redeliver the message.
- The database already contains the reservation.
- Without idempotency, the retry may create a second reservation.

Assertions:

- One logical reservation per operation ID.
- Inbox/dedup record and business write share a proper transaction boundary.
- Message is ACKed only after the outcome is verified.
- Thread pool recovers or process restarts per policy.
- Critical goodput returns to target.
- Queue backlog drains after the consumer resumes.

If OOME happens before commit, verify transaction rollback or absence of durable writes before allowing replay. Do not guess solely from the stack trace location.

## 16. Test Scenario Matrix

| ID | Fault | Behavior to Observe | Business Assertion |
|---|---|---|---|
| JVM-OOM-01 | Heap pressure in worker | OOME type, worker termination/replacement | No lost or duplicated operations |
| JVM-OOM-02 | Heap pressure in request thread | Readiness and process state | Committed requests safely queryable |
| JVM-OOM-03 | OOME before transaction commit | Rollback/worker state | Replay yields exactly one outcome |
| JVM-OOM-04 | OOME after commit before response | Caller timeout/retry | Idempotency prevents duplicates |
| JVM-OOM-05 | Direct buffer limit | Direct pool and native memory | Service does not exhaust off-heap resources |
| JVM-OOM-06 | Metaspace limit | Class loading/unloading | Service does not suffer persistent class-load errors |
| JVM-OOM-07 | Native thread limit | Thread count, PID limit, pool replacement | Critical path preserves capacity or fails readiness |
| JVM-OOM-08 | Container memory limit | OS OOM event and process exit | Restart, readiness, and evidence collection work |
| JVM-OOM-09 | `ExitOnOutOfMemoryError` | Process termination/restart | In-flight operations reconciled |
| JVM-OOM-10 | OOME in background worker | Queue backlog and executor state | User-facing critical path does not lose its pool |

## 17. Example YAML Test Plan

~~~yaml
experiment:
  id: JVM-OOME-003
  environment: disposable-jvm-test
  service: order-worker
  jdk_version: pinned-test-runtime
  memory:
    heap_max: 256m
    container_limit: 768Mi
    native_memory_tracking: summary
fault:
  type: heap_exhaustion
  target: worker_thread
  failpoint: after_database_commit_before_ack
  duration_limit_seconds: 60
operation:
  operation_id: test-reservation-0003
  idempotency_key: reservation-0003
expected:
  process_behavior: policy_defined
  readiness: not_ready_if_capacity_unsafe
  duplicate_business_effects: 0
  operation_reconcilable: true
  recovery_within_objective: true
evidence:
  - oome_stack_trace
  - heap_dump_if_written
  - gc_log
  - process_and_thread_timeline
  - container_memory_and_exit_events
  - database_operation_status
  - queue_and_goodput_metrics
~~~

Values are examples, not recommended sizing. The test harness must verify the failpoint was reached before inducing OOME and halt automatically if scope is exceeded.

## 18. Common Mistakes

- **Assuming every OOME exits the JVM:** a thread may terminate while the process stays alive.
- **Assuming a live PID means a healthy service:** worker pools or critical paths may have lost capacity.
- **Catching OOME and continuing as normal:** memory and business state may no longer be trustworthy.
- **Looking only at the heap:** native memory, direct buffers, thread stacks, and container limits can also run out.
- **Immediately increasing `-Xmx` upon seeing OOME:** can push the process past the container limit and trigger an OS kill.
- **Enabling heap dumps without checking disk space:** the dump may fail to write.
- **Using only heap dumps to diagnose every cause:** native thread or cgroup OOMs require different evidence.
- **Relying on shutdown hooks:** hooks do not run across every kind of process termination.
- **Restarting continuously without backoff:** causes restart storms and strips cluster capacity.
- **Not checking transaction boundaries:** OOME after commit can lead to duplicate retries.
- **Not checking thread pool replacement:** executors may fail to create new workers.
- **Treating an OOME-throwing test hook as equivalent to heap exhaustion:** the two tests prove different behaviors.
- **Failing to protect heap dumps:** artifacts can contain sensitive data.

## 19. Completion Checklist

- [ ] Distinguished heap, metaspace, direct memory, native threads, and container memory.
- [ ] Identified OOME type and JDK/runtime version.
- [ ] Checked thread termination, uncaught handlers, and process survival.
- [ ] Verified executor worker replacement and queue behavior.
- [ ] Distinguished liveness from readiness.
- [ ] Identified operations that may commit before OOME occurs.
- [ ] Idempotency and reconciliation protect indeterminate operations.
- [ ] Heap dumps, GC logs, JFR, or error files have appropriate storage paths and access rights.
- [ ] Fault injection runs in an isolated test JVM/container with a kill switch.
- [ ] Tested heap, direct memory, metaspace, native thread, or OS-level OOM separately per scope.
- [ ] Restart policy includes backoff, readiness gates, and capacity headroom.
- [ ] Critical goodput, queue age, data integrity, and recovery time meet targets.
- [ ] Evidence links run ID, operation ID, process, and transaction.

`OutOfMemoryError` can terminate a single thread, degrade the process, or cause the JVM/container to exit. Testing must pinpoint the exact failure mode, observe thread and process states, and reconcile committed or indeterminate operations. Combining isolated fault injection, readiness gates, controlled restarts, and JVM/OS evidence proves the service recovers safely rather than merely restarting successfully.
