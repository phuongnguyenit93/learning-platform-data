# Post-Fatal-Error Behavior and Conditions for a Controlled Restart

A serious error in a Java application does not always mean the entire JVM is broken. One request may throw an exception while the process stays healthy; a worker thread may terminate due to an Error while other threads keep running; OutOfMemoryError may prevent allocations in part of the application; and a severe native error may crash the JVM immediately. The decision to continue serving, drain an instance from traffic, or restart must be grounded in error type, runtime state, and application recoverability.

Crucially, distinguish **business errors**, **Java runtime-level errors**, **JVM process-wide failures**, and **failures external to the process**. Each has different signals, post-error state trustworthiness, and handling strategies. Catching every Throwable and continuing can leave the application in an inconsistent state. Automatically restarting after every exception can trigger a restart storm and spread the incident.

A controlled restart is an operational procedure: stop accepting new traffic, drain in-flight requests, persist required state, close resources, gather evidence, exit the process within a deadline, and let a supervisor launch a fresh instance under a backoff policy. When the JVM has already crashed or can no longer execute a safe shutdown, the procedure shifts to preserving remaining artifacts and restarting according to recovery policies.

This lesson belongs to the **JVM Errors and Incidents** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize the runtime.

After this lesson, you will be able to:

- Distinguish business exceptions, Java Errors, OutOfMemoryError, fatal VM crashes, and OS-terminated processes.
- Assess application trustworthiness after a severe error.
- Recognize forms of OutOfMemoryError and which evidence sources to collect.
- Distinguish Java heap exhaustion from native memory, direct buffer, metaspace, and thread exhaustion.
- Interpret hs_err_pid logs, core dumps, heap dumps, GC logs, thread dumps, and JFR.
- Determine when to continue, isolate an instance, or require a restart.
- Design graceful shutdown with readiness, draining, timeouts, and cleanup.
- Understand limitations of shutdown hooks and process termination signals.
- Configure restart policies, liveness/readiness/startup probes, and backoff.
- Ensure safe recovery via idempotency, checkpoints, and externalized state.
- Build checklists for before, during, and after restarting a production JVM.

## 1. Distinguishing Errors Across Layers

Before deciding to restart, determine which layer failed. The word "fatal" in application logs does not necessarily share the same meaning as a HotSpot fatal error.

| Layer | Examples | Is the JVM process still running? | Initial handling direction |
|---|---|---|---|
| Request / business | ValidationException, dependency timeout | Usually yes | Handle request, bounded retry, or return error |
| Application logic | IllegalStateException, AssertionError | Usually yes | Check invariants and blast radius |
| Java runtime/resource | OutOfMemoryError, StackOverflowError, LinkageError | Possibly | Isolate workload, evaluate recoverability |
| JVM/native fatal error | SIGSEGV in native code, VM guarantee failure | Process usually crashes | Collect error log/core dump and restart |
| OS/container | OOM killer, SIGKILL, node failure | Process terminated | Check kernel/container events and supervisor |
| External dependency | Database outage, DNS, storage failure | JVM usually alive | Degrade or fail readiness based on scope |

### Exceptions Do Not Equal JVM Incidents

An IOException during a request may simply mean the client closed the connection. A database timeout may affect only one request or one dependency. Do not restart the entire JVM for failures handleable at the request boundary.

### Errors Do Not Always Require Restarting

Java defines Error for issues generally more severe than ordinary exceptions, yet Error spans diverse situations. AssertionError may reflect an application assertion; NoClassDefFoundError may break a single feature; OutOfMemoryError may disrupt allocation more broadly. Inspect the Error type and process state.

### Fatal VM Errors Are a Separate Group

HotSpot can detect severe internal or native errors, write an error file, and terminate the process. Examples include SIGSEGV in native code or internal VM errors. In these cases, you cannot rely on application shutdown hooks to complete cleanup.

## 2. Assessing State After a Severe Error

An error might fail only a single task, or it might leave the entire process untrustworthy. Evaluate with these questions:

1. Does the process still exist and does the JVM respond?
2. Are critical threads still able to make progress?
3. Do in-memory data invariants still hold?
4. Can new requests be processed safely?
5. Are critical resources still sufficient?
6. Can state be saved or recovered from durable storage?
7. Is there evidence the error is repeating or spreading?

### Blast Radius

- **Single request:** error is isolated to the request without corrupting shared state.
- **Single task/worker:** task fails independently; executor and service stay healthy.
- **Single subsystem:** a pool, cache, or consumer stops working; the subsystem can be isolated.
- **Entire instance:** many requests fail, JVM cannot allocate, thread pools are exhausted, or state is no longer trustworthy.
- **Entire process:** JVM crashed or process was killed by the OS.

Do not assume a live PID means a healthy application. A JVM can stay alive while unable to serve requests due to thread starvation, deadlocks, native resource exhaustion, or prolonged GC pressure.

### Continuing After an Error Can Be Dangerous

Some Errors occur in isolatable scopes, but many severe errors render continued execution unreliable. For example, if an operation updating a shared structure aborts mid-way due to OutOfMemoryError, state may be partially mutated.

Do not catch Throwable at a high layer and swallow it:

~~~java
try {
    processCriticalState();
} catch (Throwable error) {
    log.error("operation failed", error);
    // Continuing as if nothing happened is unsafe.
}
~~~

If you need to log an error and propagate it, preserve semantics:

~~~java
try {
    processCriticalState();
} catch (RuntimeException error) {
    recordFailure(error);
    throw error;
}
~~~

No generic catch block can guarantee that the JVM or all application invariants recovered after an arbitrary Error.

## 3. OutOfMemoryError Does Not Have Only One Cause

OutOfMemoryError (OOME) is an Error indicating the JVM could not satisfy a specific allocation or memory resource requirement. The message usually holds clues about which resource region ran out.

| Common message | Possible related source | What to check |
|---|---|---|
| Java heap space | Java heap insufficient for allocation | Heap dump, retained objects, allocation rate, Xmx |
| GC overhead limit exceeded | GC consumes most time while reclaiming very little | GC log, live set, leaks, heap sizing |
| Metaspace | Class metadata lacks space or hit limit | Class loading/unloading, class loader retention, MaxMetaspaceSize |
| Direct buffer memory | Direct/mapped buffers or native buffer budget | Buffer pool metrics, NMT, buffer lifecycles |
| Unable to create new native thread | OS/JVM cannot create more threads | Thread count, stack memory, PID/thread limits, native memory |
| Requested array size exceeds VM limit | Array size exceeds implementation limit | Input size, integer overflow, batching |
| Native memory allocation (malloc) failed | Native allocation failed | OS memory, address space, native libraries, container limits |

Exact wording and occurrence depend on JDK, JVM implementation, and allocation source.

### Java Heap Space

Heap can be exhausted due to a genuinely large live set, allocation bursts, unbounded caches, or memory leaks. Increasing Xmx can help if the heap is undersized and the host has headroom, but it does not fix retention leaks.

### GC Overhead Limit Exceeded

HotSpot detects situations where GC spends most of its time while recovering very little heap. This indicates severe memory pressure; do not simply disable the limit to hide symptoms without investigating live set and allocations.

### Metaspace

Metaspace holds class metadata. Increasing loaded class counts, retained class loaders, or repeated redeploys can grow metadata. Inspect class loading/unloading and class loader retention paths before raising limits.

### Direct Buffer Memory

DirectByteBuffer can use native memory outside the Java heap. Heap histograms may not reflect full backing memory. Inspect BufferPoolMXBean, direct memory limits, NMT, and buffer lifecycles.

### Unable to Create New Native Thread

Each platform thread requires native resources, typically including a stack and OS structures. Thread leaks, unbounded thread pools, PID limits, or container limits can cause thread creation to fail even while the Java heap still has space.

### Requested Array Size Exceeds VM Limit

This is usually a sizing or input logic bug rather than proof of a full heap. Inspect length calculations, overflows, input data, and JVM array limits.

## 4. StackOverflowError and Recursion Bugs

StackOverflowError typically happens when a thread exhausts its stack due to overly deep recursion or abnormal call chains.

~~~java
int recurse(int value) {
    return recurse(value + 1);
}
~~~

This code lacks a base condition. Each call adds another frame until the stack runs out of room.

### Should You Restart the Whole JVM?

StackOverflowError is typically thrown on the thread overflowing its stack. In some cases the thread terminates while the process continues. However, if the error hits critical paths or repeats across many requests, the instance may stop responding properly.

Check:

- Stack trace and recursion location.
- Whether recursion lacks a base case.
- Whether input constructs an overly deep tree.
- Whether cycles in data structures cause infinite recursion.
- Whether the failure occurs on a request thread, worker, or internal thread.

### Do Not Increase Xss as the First Fix

Increasing -Xss gives each platform thread a larger stack, but also raises native memory consumption per thread and can reduce maximum thread counts. Fix the algorithm or bound depth first; adjust stack size only with measurements and an understanding of total impact.

## 5. Fatal JVM Crashes and hs_err_pid Logs

When HotSpot hits a severe native or internal error, the JVM may write an error file typically named like:

~~~text
hs_err_pid12345.log
~~~

Filename and path depend on process, ErrorFile configuration, and write permissions.

This file typically includes:

- Fatal error type and signal.
- JVM version, vendor, and build.
- Failing thread details.
- Native and Java stack frames.
- Process/thread information.
- Loaded libraries and native frames.
- Heap, memory mappings, and runtime flags.
- Core dump location if created.

### Fatal Error Log Is Not a Heap Dump

An hs_err_pid log is a JVM crash report. It does not contain the entire heap object graph like an HPROF heap dump.

A core dump is an OS-level process memory snapshot used with matching debuggers to analyze native crashes. A heap dump is a format for analyzing Java object graphs. These three artifacts answer different questions.

### Sections to Read First

1. Header: error type, signal, PC, and JVM version.
2. Current thread: failing thread.
3. Native/Java frames: stack at crash time.
4. Problematic frame: involved library or native code if identified.
5. VM state and thread list.
6. Heap/memory information.
7. Dynamic libraries and command line.
8. Trailing information on core dump and runtime configuration.

Do not conclude immediately that the library named in the problematic frame is definitely the root cause. The fault could originate from earlier memory corruption or another native component.

## 6. Processes Terminated by the Operating System

Not every JVM termination produces an hs_err_pid log. If a process receives SIGKILL, is killed by the container runtime, or the machine shuts down abruptly, the JVM may have no chance to run shutdown hooks or write an error report.

### Linux OOM Killer

If the OS or container memory controller decides a process exceeded its limit, the process can be killed. The application can vanish without a Java OutOfMemoryError.

Check:

- Kernel logs or journal.
- Container runtime events.
- Kubernetes pod/container termination reason.
- Exit code and signal.
- Cgroup memory limit and usage.
- Host memory pressure.

### SIGTERM and SIGKILL

- SIGTERM typically requests the process to exit; on supported platforms the JVM can translate the signal into a shutdown request.
- SIGINT typically corresponds to a terminal interrupt; shutdown behavior depends on platform.
- SIGKILL cannot be caught or delayed by the process; shutdown hooks do not run.
- Power loss or node failure likewise leaves the application no chance to clean up.

Do not use SIGKILL as a first step when graceful shutdown is still possible. However, enforce an explicit timeout to prevent a process from hanging indefinitely during draining.

## 7. When to Continue, Isolate, or Restart?

The decision to restart should rest on recoverability and blast radius, not merely on an exception name.

| Observation | Usually appropriate action |
|---|---|
| Validation error or error scoped to a single request | Return request error, keep instance |
| Transient dependency failure, circuit breaker working | Degrade or bounded retry |
| One worker fails while pool and shared state stay healthy | Replace worker/task, monitor |
| One subsystem fails yet can be isolated | Disable subsystem or mark feature unavailable |
| Repeated OOME, failed allocations, service unresponsive | Drain instance from traffic and perform controlled restart if recovery is untrustworthy |
| Thread exhaustion or native resource exhaustion | Stop accepting load, gather evidence, fix resource leak, restart when needed |
| Fatal JVM crash | Fresh process must be started by supervisor |
| OS/container kill due to memory limit | Identify cause and adjust resources/workload before repeated restarts |
| Data corruption or untrustworthy shared invariants | Isolate instance, recover from durable state, and restart per runbook |

### Signals Favoring Restart

- JVM has crashed or process has exited.
- OOME causes essential operations to fail continuously.
- Instance cannot achieve readiness or process requests within thresholds.
- Thread pool, native threads, or connection resources are exhausted with no in-place recovery.
- Deadlock or unrecoverable internal state is confirmed.
- Signs indicate in-memory state is inconsistent after an error.
- Runtime is in a state incapable of collecting evidence or executing a safe shutdown.

### Signals Insufficient for Restart

- One request throws an exception.
- One young GC pause.
- Heap used is high yet headroom remains and latency is normal.
- One worker thread terminates and the executor replaces it.
- One unconfirmed single alert.
- An external dependency error while the service degrades safely.

Restarts carry costs: loss of warm caches, JIT warm-up, connections, local state, and potential load shift onto remaining instances. Factor these costs into the decision.

## 8. Initial Incident Response Workflow

During an incident, prioritize protecting users and data, then preserve enough evidence to find root cause.

### Phase 1: Stabilize Service

- Identify affected instances/processes.
- If an instance is no longer trustworthy, flip readiness to false to stop new traffic.
- Verify remaining instances have sufficient capacity.
- Avoid simultaneous mass restarts that could overload dependencies.
- Curb retry storms from clients or upstream callers.

### Phase 2: Capture Evidence

If the JVM is still responsive, collect relevant data:

- JDK version, VM flags, and command line.
- GC logs and heap metrics.
- Thread dumps.
- JFR recording or dump of an active recording.
- Class histogram or heap dump if disk space and time allow.
- Application logs, request/correlation IDs, and deployment version.

If the JVM has already crashed, collect:

- hs_err_pid log.
- Core dump if created by the OS.
- Container/pod events and exit code.
- Kernel/OOM killer logs.
- GC logs and JFR files written prior to crash.
- Startup configuration and artifact version.

### Phase 3: Decide on Recovery

Determine whether the failure is transient, isolatable, or leaves the instance untrustworthy. Choose continue, degrade, drain/restart, or process replacement per runbook.

### Phase 4: Verify After Recovery

Do not treat a new process having a PID as recovered. Verify readiness, dependency connectivity, error rate, GC behavior, thread count, queue depth, and business data consistency.

## 9. Graceful Restart Is an Ordered Procedure

A controlled restart gives the application an opportunity to finish in-flight work and close resources.

~~~text
Incident detected
       |
       v
Mark instance Not Ready
       |
       v
Stop accepting new work
       |
       v
Drain in-flight requests / tasks
       |
       v
Persist checkpoint and flush required state
       |
       v
Close pools, clients and resources
       |
       v
Exit process within shutdown deadline
       |
       v
Supervisor starts replacement instance
       |
       v
Warm up and verify readiness
       |
       v
Return instance to service
~~~

### 1. Mark Not Ready

The load balancer or orchestrator stops routing new requests to the instance. This step is critical to prevent new tasks from arriving during draining.

### 2. Stop Accepting New Work

Close listeners, stop polling messages, or pause schedulers. Accept no additional tasks while shutting down.

### 3. Drain In-Flight Work

Wait for currently executing requests and tasks to finish within a deadline. Overdue tasks may require cancellation per application semantics.

Do not wait indefinitely. One hung request can prevent the process from ever exiting.

### 4. Save Required State

Persist checkpoints, offsets, leases, or task states to durable systems. Do not rely on shutdown hooks to save all state that exists only in heap.

### 5. Close Resources

Close database pools, HTTP clients, message consumers, schedulers, files, and native handles per API lifecycles.

### 6. Exit the Process

Past the deadline, if the process has not exited, the supervisor may force termination per configured policy. Force kills do not run cleanup hooks.

### 7. Warm-Up and Readiness

The new instance should receive traffic only after loading configuration, verifying required dependencies, initializing resources, and passing readiness checks.

## 10. Shutdown Hooks: Useful but Limited

Java allows registering shutdown hooks:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    stopAcceptingRequests();
    closeResources();
}));
~~~

Hooks run during normal shutdown triggered by causes like System.exit() or termination signals handled by the JVM per platform.

### Important Limitations

- Hooks are not guaranteed to run when a process receives SIGKILL.
- Hooks are not guaranteed to run on host power loss or kernel crashes.
- Fatal JVM crashes may prevent hooks from running.
- Multiple hooks can run concurrently; do not assume ordering among them.
- Hooks can hang if waiting indefinitely on resources or threads.
- Hooks should not start new work or wait on services already shut down.
- System.exit() initiates the shutdown sequence; Runtime.halt() terminates the JVM immediately and skips shutdown hooks.

### Keep Hooks Brief and Bounded by Deadlines

Hooks should coordinate essential cleanup, enforce explicit timeouts, and avoid circular dependencies between subsystems.

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    server.stopAccepting();
    executor.shutdown();

    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

    databasePool.close();
}));
~~~

This is an illustrative example. The actual deadline must be shorter than the orchestrator's termination grace period so the hook can finish before force kill.

## 11. Diagnostic Configuration for OutOfMemoryError

HotSpot provides options to preserve evidence on OOME. Verify syntax and support on the target JDK/vendor.

### Heap Dump on OOME

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/java/heap
~~~

Heap dumps help analyze object graphs, retained heap, and paths to GC roots. Ensure:

- The directory exists and the JVM has write permissions.
- The volume has sufficient disk space.
- Files are not unintentionally overwritten.
- Policies protect sensitive data.
- Pause impact and artifact size have been tested.

Heap dumps can be huge. If sharing a volume with logs or application data, writing a dump can fill the disk and trigger a secondary incident.

### Fatal Error Log

~~~bash
-XX:ErrorFile=/var/log/java/hs_err_pid%p.log
~~~

This option sets the location of the HotSpot error file on fatal errors. If the path is unwritable, the JVM may use a fallback location per runtime/platform.

### Behavior When OOME Occurs

HotSpot provides commonly used options:

~~~bash
-XX:+ExitOnOutOfMemoryError
-XX:+CrashOnOutOfMemoryError
~~~

ExitOnOutOfMemoryError instructs the JVM to exit when OOME occurs. CrashOnOutOfMemoryError requests a fatal crash path on OOME. Exact behavior and support can vary by JDK; check documentation and test on the exact runtime before deploying.

Neither option fixes the cause of OOME. They turn an error state into an explicit termination so a supervisor can replace the process, at the cost of losing any ability to keep processing in the current process.

### Do Not Assume Heap Dumps Always Succeed

Under low memory or disk pressure, writing a dump can fail or remain incomplete. Design incident response so GC logs, JFR, OS metrics, and error logs still serve as complementary evidence.

## 12. Collecting Evidence While the JVM Is Alive

If the JVM still responds, collect snapshots before restarting.

### Thread Dumps

~~~bash
jcmd <pid> Thread.print
~~~

Thread dumps help inspect:

- Threads in RUNNABLE, BLOCKED, WAITING, or TIMED_WAITING states.
- Deadlocks and lock contention.
- Exhausted thread pools or stuck workers.
- Stacks of critical requests/workers.
- Abnormal thread count growth.

Capture several snapshots spaced briefly apart to see whether threads make progress or remain stuck. Avoid generating excessive large dumps during an incident.

### Heap Information and Class Histograms

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap info provides heap state at measurement time. Histograms show which classes have high instance counts or large shallow bytes. Histograms can incur substantial impact depending on JDK and options; weigh carefully before running on an overloaded process.

### JFR

~~~bash
jcmd <pid> JFR.dump name=continuous filename=/var/log/java/incident.jfr
~~~

This dumps an existing recording if the corresponding recording is active. JFR can provide allocations, GC, threads, locks, and runtime events depending on recording settings.

If no recording was running before the incident, starting one after the process is already exhausted may help little and add overhead. Consider size-bounded continuous recordings ahead of time for critical production services.

## 13. Native Memory and Thread Exhaustion

When heap used is low yet the process cannot allocate native resources or create threads, do not merely raise Xmx.

### Native Memory Tracking

HotSpot can enable Native Memory Tracking at JVM startup:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Then view snapshots:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT has overhead and tracks only native allocation groups managed/instrumented by HotSpot; it is not a complete map of all third-party native library allocations or total process memory.

### Thread Exhaustion

Check:

- Current platform thread count.
- Whether thread pools have unbounded queues or workers.
- Which threads have been blocked long-term.
- OS process/thread limits.
- Container PID limit.
- Stack size and total native memory.
- Virtual thread count if using virtual threads; distinguish virtual threads from carrier/platform threads.

Virtual threads are lighter than platform threads in stack/thread mapping cost, yet they can still retain object graphs, tasks, and resources. High virtual thread counts are not immune to heap pressure or connection pool limits.

### Direct Memory

Use BufferPoolMXBean or JMX metrics to monitor direct buffer count, memory used, and capacity. Combine NMT and heap dumps to distinguish heap wrapper objects from native backing memory.

## 14. Supervisor and Orchestrator Restart Policies

The JVM should not manage its entire process lifecycle on its own. A supervisor like systemd, a container runtime, or Kubernetes can watch exit status and launch replacement processes.

### Restart Policy

The policy should specify:

- Restart on every exit code or only error exit codes?
- Is there a restart cap within a time window?
- How does backoff escalate?
- Is jitter applied to prevent simultaneous restarts across instances?
- When does it escalate to requiring manual intervention?
- Are crash counts and termination reasons recorded?

### Backoff and Restart Storms

If a JVM starts and crashes immediately, continuous restarts can form a loop:

~~~text
Start -> Crash -> Immediate restart -> Crash -> ...
~~~

Use bounded exponential backoff with jitter to avoid synchronized retries. Alert whenever crash loops exceed thresholds.

### Kubernetes: Readiness, Liveness, and Startup Probes

- **Readiness probe:** decides whether a Pod receives traffic. Readiness failure typically removes the Pod from Service endpoints without restarting the container.
- **Liveness probe:** detects when a process/container is no longer healthy per probe definition; prolonged failure can cause kubelet to restart the container.
- **Startup probe:** allows time for application startup; until it succeeds, liveness/readiness are not enforced per probe configuration.

Do not tie liveness probes to every external dependency. A temporarily slow database can fail liveness checks and trigger a restart storm even though the JVM itself is healthy. Readiness is usually more appropriate for halting traffic when essential dependencies are unavailable.

### Termination Grace Period

When Kubernetes sends a termination signal, the container receives a termination grace period. The application must flip not-ready, stop accepting work, and drain in less time than this deadline. After the timeout, the container may receive SIGKILL.

## 15. Do Not Confuse Restarting with Data Recovery

Restarting a process only creates a new JVM. It does not automatically recover lost business state or repair partially written data.

Resilient systems need:

- Clear transaction boundaries.
- Idempotency keys for retryable operations.
- Durable queues/offsets.
- Checkpoints or snapshots.
- Outbox/inbox patterns where appropriate.
- Bounded retries with backoff.
- Reconciliation after service resumes.

### Message Consumer Example

A consumer can process a message and crash before committing its offset. After restart, the message may be redelivered. The handler must be idempotent or transactionally coordinate side effects and offsets.

~~~java
void handle(Message message) {
    if (alreadyProcessed(message.id())) {
        return;
    }

    performBusinessChange(message);
    recordProcessed(message.id());
}
~~~

This example illustrates the concept only; duplicate checks and business state updates must be protected by appropriate transactions or atomic mechanisms.

### Do Not Store Critical State Only in Shutdown Hooks

Shutdown hooks may not run when a process is killed or crashes. Recoverable state must be persisted durably during normal processing rather than waiting until the final seconds of shutdown.

## 16. Rolling Restarts vs. Full-Service Restarts

For multi-instance services, rolling restarts generally reduce disruption compared to restarting all instances simultaneously.

### Rolling Restart

- Drain one instance from traffic.
- Drain requests/tasks.
- Terminate the instance.
- Start the new version.
- Wait for readiness.
- Proceed to the next instance.

Maintain sufficient capacity throughout the rollout and avoid exceeding dependency connection limits.

### When Is a Full Restart Needed?

Some runtime changes or shared states may require replacing all instances, though this requires planning to avoid losing quorum or exhausting capacity. For clusters, follow system ordering and availability constraints.

### Restarting Is Not a Root-Cause Fix

If a memory leak, bad input, or native crash recurs, restarting only clears process state temporarily. Track time-to-OOME/crash, heap growth slope, thread count, and error rates to find the underlying cause.

## 17. Verification After the JVM Restarts

A new process is considered recovered only after critical operational and business conditions are confirmed.

Post-restart checklist:

1. New process runs the exact expected JDK, flags, and artifact version.
2. Startup logs show no configuration or class-loading errors.
3. Readiness probe succeeds.
4. Dependency connection pools and clients are initialized.
5. Consumers/workers have started processing.
6. Queue depths and backlogs do not continue growing abnormally.
7. Error rates and timeouts return to acceptable levels.
8. Heap used/committed and allocation rates stabilize.
9. Thread counts and native memory do not climb abnormally.
10. GC pauses and CPU stay within thresholds.
11. No crash loops or repeated restarts occur.
12. Business data is reconciled if the incident could have caused partial processing.

### Post-Restart Monitoring

JIT warm-up and cold caches can make initial latency differ from steady state. Do not open full traffic immediately if instances need warm-up or the system is recovering from a backlog.

Ramp traffic gradually and monitor p95/p99, CPU, GC, and dependency saturation.

## 18. Common Anti-Patterns

| Anti-pattern | Risk | Appropriate practice |
|---|---|---|
| Catching Throwable and continuing | Masks Errors and leaves inconsistent state | Catch recoverable error types; let severe errors propagate |
| Restarting after every exception | Restart storms and lost caches/warm-up | Decide based on scope and health |
| Calling System.gc() after OOME | Does not fix retention or native exhaustion | Collect evidence and identify memory source |
| Waiting for shutdown hook to persist all state | Hooks may never run | Persist/checkpoint during processing |
| Draining indefinitely | Process never exits | Enforce deadlines, cancellation, and force-termination policy |
| Liveness probe depending on database | Dependency outage restarts entire service | Separate readiness from liveness |
| Restarting all replicas simultaneously | Loss of capacity and dependency overload | Rolling/canary restarts |
| Immediate retry without backoff | Crash loops and retry storms | Exponential backoff with jitter |
| Checking only heap on OOME | Misses native/direct/thread memory | Cross-check heap, NMT, OS, and container metrics |
| Treating a new PID as recovered | Process may not be ready or data unreconciled | Readiness and post-restart verification |

## 19. Sample Incident Procedure: Production OOME

Suppose an instance repeatedly throws Java heap space and latency climbs.

### Before Restart

1. Mark the instance not-ready and stop accepting new traffic.
2. Verify remaining replicas have sufficient capacity.
3. Collect application logs, GC logs, heap metrics, and JFR if still possible.
4. If the JVM still responds and disk space suffices, capture a heap dump.
5. Capture thread dumps if workers or request threads are stuck.
6. Determine whether OOME repeats and whether the process can still serve.
7. If state is untrustworthy or essential allocations fail, choose restart.

### During Restart

1. Stop consumers/pollers and listeners.
2. Drain requests/tasks within the deadline.
3. Persist checkpoints or leave unprocessed work in durable queues.
4. Close clients/pools/resources.
5. Terminate the process; if it does not exit before deadline, the supervisor applies force termination.

### After Restart

1. Start a replacement instance with verified artifact/config.
2. Wait for startup and readiness.
3. Verify dependencies, consumers, and queues.
4. Monitor heap, allocation rate, GC pauses, and error rate.
5. Compare heap dump against baseline to identify retained objects.
6. If heap grows along the same slope after each restart, fix the leak or allocation source before expanding traffic.

Restarting frees the old process's heap but does not prove the root cause is fixed. A leak will accumulate again if the reference path remains.

## 20. Self-Check Exercises

### Exercise 1: Exception or Fatal JVM Error?

One request throws IllegalArgumentException; in another case, the process writes an hs_err_pid file and exits.

**Question:** How do the two events differ? Which case requires the supervisor to launch a new process?

**Hint:** Distinguish request exceptions from fatal VM/process failures.

### Exercise 2: Classifying OutOfMemoryError

Logs show three messages: Java heap space, Direct buffer memory, and Unable to create new native thread.

**Question:** Which resource region does each error involve? What metrics or artifacts should be collected?

**Hint:** Heap dumps, buffer pool metrics, thread counts, OS/container limits, and NMT.

### Exercise 3: Shutdown Hook Did Not Run

A container receives SIGKILL after exceeding the termination grace period.

**Question:** Why could the hook not guarantee cleanup? Which state must be persisted before shutdown?

**Hint:** SIGKILL gives the process no chance to execute shutdown handling.

### Exercise 4: Choosing Readiness vs. Liveness

The database is temporarily unreachable while the JVM still responds on health endpoints and has no deadlocks.

**Question:** Which probe should fail to halt incoming traffic? Why shouldn't the container be restarted just for a database outage?

**Hint:** Readiness describes ability to serve traffic; liveness describes whether the process itself is healthy.

### Exercise 5: Restarting After OOME

An application calls System.gc() and continues running after OutOfMemoryError.

**Question:** Why is this unreliable recovery? Design a policy to collect dumps, mark not-ready, and restart.

**Hint:** OOME can break allocations and invariants; GC does not fix leaks.

### Exercise 6: Consumer Crashes Mid-Message

A consumer writes a side effect and crashes before committing its offset.

**Question:** After restart, can the message be reprocessed? How do idempotency or transactions prevent duplicate side effects?

**Hint:** Restarting does not automatically roll back external systems.

### Exercise 7: Restart Storm

A configuration error makes every instance crash right after startup; the supervisor keeps restarting.

**Question:** How should backoff, jitter, crash-loop alerts, and rollback be handled? Why doesn't a restart policy fix bad configuration?

**Hint:** Distinguish process replacement from fixing root cause.

## 21. Key Takeaways When Deciding to Restart a JVM

Before restarting, answer four questions:

1. **Which layer failed?** Request exception, Java Error, OOME, fatal VM crash, or OS/container termination?
2. **Is the instance still trustworthy?** Does the JVM respond, do invariants hold, are resources sufficient, and can new requests be served safely?
3. **Which evidence must be preserved?** hs_err_pid, heap dumps, GC logs, JFR, thread dumps, OS/container events, and runtime flags.
4. **How will recovery proceed?** Readiness false, stop accepting, drain, checkpoint, close resources, exit within deadline, supervisor restart with backoff, and verify readiness after warm-up.

Do not restart merely because of a single exception, and do not keep running merely because the process still has a PID. When runtime state or in-memory data is no longer trustworthy, isolate the instance and perform a controlled restart per runbook. Persist critical data before incidents, use shutdown hooks as an additional cleanup layer, let the supervisor manage process lifecycle, and verify recovery via health, metrics, and business consistency.