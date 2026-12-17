# Distinguishing Startup Failures, Hangs, Slowness, Resource Leaks, and Abnormal Terminations

## 1. Why Are These Symptoms Easily Confused?

An unresponsive program might still be finishing startup, hanging while waiting on a resource, processing too slowly, exhausting resources due to a leak, or crashing repeatedly while a supervisor restarts it. These situations can produce identical external symptoms: users receive no result, requests time out, or the application window disappears.

However, their causes and remedies differ significantly. Increasing timeouts will not fix a deadlock. Repeated restarts will not resolve a memory leak. Adding workers may worsen an overload. Reinstalling packages will not fix an unreachable external dependency. To fix the issue properly, you must first determine **what happened, at which layer it happened, and when it started**.

This lesson distinguishes five common problem categories:

1. **Startup failure:** the program cannot start or fails to complete initialization.
2. **Hang:** the program or part of its work makes no progress while still remaining alive.
3. **Slowness:** the program still makes progress, but latency is high or throughput is low.
4. **Resource leak:** resources are retained or accumulated without being released according to their lifecycle.
5. **Crash/abnormal termination:** a process or execution component terminates abnormally.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the runtime of **programs and software in general**, independent of any specific programming language. The concepts below apply to processes, services, workers, engines, VMs, desktop applications, embedded systems, and distributed software.

### Learning Objectives

After this lesson, learners can:

1. Distinguish the five symptom groups and determine the scope of impact.
2. Use timelines to pinpoint when a failure began.
3. Properly collect logs, metrics, traces, stack dumps, and crash dumps.
4. Distinguish a hang from slowness and from a slow dependency.
5. Identify signs of a resource leak versus normal workload growth.
6. Analyze crashes through exit status, signals, exceptions, and dumps.
7. Formulate hypotheses, test each one, and narrow down the root cause.
8. Choose appropriate recovery measures without losing critical evidence.

## 2. Start from Symptoms, Not Guesses

Users usually describe what they observe:

- "The app won't open."
- "The screen just keeps spinning."
- "Requests are sometimes fast and sometimes slow."
- "It runs out of memory after running for a while."
- "The process disappears and restarts on its own."

These are symptoms, not conclusions about root causes.

### 2.1. Describe What Was Observed

Clearly record the action taken, the expected result, and the actual result. "Won't open" could mean the process was never created, the process started and immediately exited, the window did not render, or the UI is waiting on a service.

### 2.2. Determine the Scope

Does the failure affect one request, one worker, one process, one machine, or the entire system? One hung worker does not necessarily mean the whole process is hung.

### 2.3. Determine the Timing

Did the failure occur right at launch, after initialization, during load spikes, after running for a period, or immediately after a change? Timing often helps eliminate many hypotheses.

### 2.4. Record Reproduction Conditions

Save artifact versions, configurations, OS, architecture, workload, input data, execution permissions, and dependencies. A bug that appears only in production may depend on resource limits, data, or network policies that differ from development machines.

### 2.5. Separate Facts from Interpretations

"Process exit code 137" is a fact; "definitely OOM-killed" is an interpretation requiring further evidence. "100% CPU" is an observation; "infinite loop" is a hypothesis to test.

## 3. Quick Comparison Table of the Five Problem Groups

| Group | Key Signs | First Evidence to Look For |
| --- | --- | --- |
| Startup failure | Fails to reach ready state or exits right after launch | Exit status, startup logs, loader/config/dependency errors |
| Hang | An activity makes no progress while the process may remain alive | Thread/task states, stack samples, wait reasons, queue age |
| Slowness | Makes progress, but slower than expected | Latency percentiles, throughput, CPU/I/O wait, traces |
| Resource leak | Resource usage grows over time and does not drop accordingly | Usage trends, allocation/ownership, handle/thread/connection counts |
| Crash | Process or component terminates abnormally | Exit reason, signal/exception, crash dump, last logs |

### 3.1. They Can Occur Simultaneously

A memory leak can eventually cause a crash. A slow dependency can make requests appear hung. A startup failure can result from a resource leak in a previous run if external resources were not released.

### 3.2. Classify by Current Symptom and Root Cause

For example, the symptom is "request timeout"; the root cause could be thread deadlock, excessive queue depth, a slow database, CPU throttling, or continuous process restarts. Do not stop investigating at the symptom name.

### 3.3. Define Observation Boundaries

"Application is alive" may refer to the process, while "service is unavailable" refers to its ability to accept requests. Clearly state which boundary is being checked.

## 4. Using a Timeline to Reconstruct an Incident

A timeline connects events chronologically to identify relationships between changes and symptoms.

~~~text
T-10m  Deploy artifact/configuration
T-05m  Process starts
T-04m  Initialization begins
T-03m  Readiness succeeds
T+00m  Traffic or workload increases
T+02m  Queue age and latency rise
T+04m  Memory/connection usage grows
T+06m  Timeout or crash occurs
T+07m  Supervisor restarts process
~~~

This is an illustrative example. Actual timelines must be built from logs, OS events, deployment systems, and telemetry.

### 4.1. Record Key Milestones

Record timestamps of deployments, configuration changes, process start, readiness, first error, latency increase, resource limit events, restarts, and recovery.

### 4.2. Synchronize Time

Logs from multiple machines may suffer from clock skew. Use timestamps with timezones, synchronize system clocks, and store monotonic durations where appropriate. Do not infer causal order solely from unsynchronized wall-clock timestamps.

### 4.3. Compare Before and After

Compare pre-incident metrics with onset and post-recovery metrics. A change appearing before a symptom is a clue, not automatic proof of causation.

### 4.4. Distinguish Onset Time from Detection Time

An alert may fire several minutes after the problem started. Record first observed, estimated onset, and detection time if possible.

## 5. Startup Failure: Process Fails to Start or Become Ready

Startup failure occurs when a program cannot spawn a process, fails to load its executable/runtime, or fails to complete initialization to reach a serving state.

Stages where failures can occur:

1. Launcher or service manager cannot find the command.
2. OS cannot load the executable or loader.
3. Missing shared library or runtime engine.
4. Invalid configuration, secret, or required resource.
5. Insufficient permissions or wrong identity.
6. Required dependency is unavailable.
7. Internal initialization fails or exceeds the startup deadline.

### 5.1. Process Is Not Created

If no process instance exists, check the executable path, permissions, format, architecture, command line, service definition, and OS policies.

### 5.2. Process Is Created Then Exits Immediately

Collect exit code, signal, standard error, startup logs, and supervisor events. The error may occur before the application's logging framework initializes.

### 5.3. Process Is Alive But Not Ready

The process may stay alive while loading data, migrating schemas, or waiting for dependencies. Distinguish startup in progress from startup failure using deadlines and initialization progress.

### 5.4. Readiness Failure Is Not Necessarily a Startup Crash

An instance may run normally yet be unable to serve traffic because a required database or service is not ready. Keeping the process alive, retrying with limits, or marking it not ready may be better than continuous restarts.

### 5.5. Track Startup Stage by Stage

Log milestones such as process created, executable loaded, runtime initialized, config validated, dependencies checked, listeners bound, and readiness achieved. Avoid logging just a single "starting" line with nothing after.

## 6. Common Causes of Startup Failure

| Category | Example | How to Check |
| --- | --- | --- |
| Package/platform | Wrong architecture, unsupported executable format | Check artifact and target platform |
| Loader/library | Missing shared library, symbol, or runtime engine | Check dependency closure and loader output |
| Configuration | Missing key, wrong type, invalid value | Validate config and report failing key |
| Permission | Cannot read file or bind resource | Check identity, ownership, and policy |
| Resource | Out of memory, file descriptors, disk, or ports | Check quotas and resource usage |
| Dependency | Database, DNS, or identity provider unavailable | Check endpoints, timeouts, and service health |
| Data/schema | Corrupted data file, incompatible schema | Validate data and migration state |
| Initialization | Internal error creating pool or loading module | Collect stacks/logs during initialization |

### 6.1. Port Already In Use

A listener may fail to bind because another process is using the port or policy forbids it. Check the socket owner and actual port configuration.

### 6.2. Working Directory and Relative Paths

A service manager may launch a process from a different directory than a developer's terminal. Relative files may therefore not be found.

### 6.3. Different Environments

Environment variables, locale, timezone, proxy, certificate stores, and `PATH` can differ across shells, services, and containers.

### 6.4. Failed Migrations

An application might start without becoming ready because a migration failed or left the schema in an intermediate state. Do not automatically repeat non-idempotent migrations without verifying data state.

## 7. Hang: The Program Makes No Progress

A hang is a condition where a process, thread, task, or operation makes no expected progress over a period considered abnormal.

### 7.1. Process Hang

The process exists but does not respond to input, accept requests, or complete shutdown. All threads may be waiting, a critical thread may be blocked, or the event loop may not be running.

### 7.2. Thread Hang

A thread can be stuck on a lock, I/O, condition, or loop. Other threads may still continue, so the process does not necessarily stop completely.

### 7.3. Task/Job Hang

A job may fail to create checkpoints or update its status for a long time even though the process and workers remain active. Progress must be observed at the job level.

### 7.4. A Hang Can Be Legitimate Waiting

A task waiting for user confirmation or a long timer may be working by design. Call it a hang only when it violates an SLA/deadline or has no valid path to progress.

### 7.5. Identify the Hung Target

Specify whether it is a process, thread, task, request, or dependency. If only one request is stuck, restarting the entire process can disrupt other work and destroy evidence.

## 8. Distinguishing Hang, Deadlock, Livelock, and Starvation

These concepts describe different ways progress stalls.

### 8.1. Deadlock

Deadlock occurs when operations wait on each other in a cycle. For example, thread A holds lock X and waits for Y; thread B holds Y and waits for X.

### 8.2. Livelock

Components remain active, continuously yielding, retrying, or changing state without making useful progress. CPU may still be heavily utilized.

### 8.3. Starvation

A thread or job is continually denied resources because other work always takes priority. It may still be runnable or queued.

### 8.4. Infinite Loop

A thread may consume CPU in a loop that never exits or whose exit condition never becomes true. Stack samples repeating in the same code region with increasing CPU time are clues.

### 8.5. Dependency Hang

The application may wait on an unresponsive service. Stacks show threads in network read or future wait; check timeouts, connections, and dependency status.

### 8.6. Distinguishing via Wait Graph

For locks/futures, constructing a "who waits on whom" relationship can detect deadlock cycles. For external dependencies, record the operation, endpoint, and wait duration.

## 9. Diagnosing Hangs with Stacks and Thread States

Stack traces show where a thread is executing or waiting at the moment of sampling.

### 9.1. Capture Multiple Snapshots

A single snapshot might catch a normal brief wait. Multiple snapshots spaced over time reveal unchanging stacks, repeating loops, or threads transitioning states.

### 9.2. Inspect Scheduler States

Distinguish runnable (waiting for CPU allocation) from blocked/waiting on a lock or I/O. The two cases require different investigations.

### 9.3. Identify the Lock Owner

If a thread waits on a mutex, find the thread holding the lock, its stack, and other locks it is waiting on. Do not conclude deadlock solely from the count of blocked threads.

### 9.4. Inspect the Event Loop

If an event loop stops processing callbacks, check the currently running callback, blocking calls, queue backlog, and time between event loop ticks.

### 9.5. Asynchronous Tasks

Kernel stacks might show only the scheduler or worker. You need logical stacks, task IDs, future states, and continuation chains provided by the runtime.

### 9.6. Dumps May Contain Sensitive Data

Memory dumps can include tokens, passwords, payloads, and user data. Store, share, and access dumps according to security policies; never send them publicly.

## 10. Slowness: Making Progress Without Meeting Expected Performance

Slowness differs from a hang in that work still completes, but latency is high, throughput is low, or variance is large.

### 10.1. Latency

Latency measures the time an operation takes from start to completion within defined boundaries. Separate queue time, execution time, and dependency time if available.

### 10.2. Throughput

Throughput measures completed work per unit of time. A system can have high latency yet steady throughput if many requests execute in parallel; or low throughput despite small per-request latency when incoming load is low.

### 10.3. Percentiles

p50 describes the median; p95/p99 reveal the slow tail. Averages can hide a small group of severely slow requests.

### 10.4. Queueing Delay

A request may spend most of its time waiting for a worker, connection, or CPU. Optimizing execution code will not solve the issue if queue time dominates latency.

### 10.5. Compare Within Equivalent Workloads

Compare identical request types, data sizes, concurrency, and dependencies. An endpoint processing large files should not be compared directly to one returning small payloads.

## 11. Common Causes of Slowness

| Group | Signs | Investigation Direction |
| --- | --- | --- |
| CPU saturation | High CPU, long runnable queues | Profile CPU, quotas, scheduling, and hot paths |
| I/O bottleneck | Threads waiting on disk/network | I/O latency, throughput, and device queues |
| Lock contention | Many threads waiting on the same lock | Lock owner, critical sections, and contention |
| Dependency latency | Traces show a slow service | Dependency metrics, network, and timeouts |
| Queue buildup | Increasing queue age/depth | Arrival/completion rates and worker capacity |
| Memory pressure | Reclaim, paging, GC, or allocation delays | Memory footprint, heap/native memory, and limits |
| Excessive work | Fan-out, serialization, or heavy retries | Operation counts, payloads, and algorithms |
| Resource throttling | CPU/IO quota limited | Cgroup/job/host throttling metrics |

### 11.1. CPU-Bound

If CPU time rises alongside work completion, the workload may be compute-heavy. If CPU is high while progress stalls, investigate spinning, retry loops, lock contention, or non-terminating algorithms.

### 11.2. I/O-Bound

Low CPU does not mean the system is idle. Workers may be waiting on databases, disks, or networks; measure wait time and dependency latency.

### 11.3. Lock Contention

An overly long critical section or shared lock can serialize work. Increasing workers sometimes increases waiting threads without improving throughput.

### 11.4. Retry Amplification

Timeouts and retries can add load onto an already slow dependency. Monitor retry rates, attempt counts, backoff, and deadlines.

### 11.5. Throttling

A container can suffer CPU throttling even when the host is not saturated. Compare quotas, throttled time, runnable counts, and latency.

## 12. Breaking Down Latency by Stage

A request may pass through multiple stages:

~~~text
Client
  |
  v
Network / Gateway
  |
  v
Application queue
  |
  v
Worker scheduling
  |
  v
Application execution
  |
  v
Dependency call
  |
  v
Serialization / Response
~~~

### 12.1. Queue Time

Time from receiving the request until a worker begins processing. High queue time suggests insufficient workers, scheduler delays, or admission policies.

### 12.2. Execution Time

Time spent executing application logic, including CPU and internal operations. Profiling helps pinpoint time-consuming functions or operations.

### 12.3. Dependency Time

Time waiting on databases, network services, storage, or brokers. Distributed tracing reveals which stage dominates latency.

### 12.4. Response Time

Time to serialize, write to sockets, and transmit the response can also be significant, especially with large payloads or slow-reading clients.

### 12.5. Measure Consistently Across Boundaries

Total latency must align with start/end timestamps. Do not sum overlapping spans as if they ran sequentially; parallel calls require critical-path analysis.

## 13. Resource Leak: Resources Grow Without Timely Reclamation

A resource leak occurs when a program continues holding resources after they are no longer needed or loses the path to release them.

Resources that can leak:

- Heap objects or native memory.
- File descriptors, handles, and sockets.
- Threads, workers, or timers.
- Connections and transactions.
- Locks, semaphores, or permits.
- Unbounded buffers, mappings, and caches.
- Subscriptions, callbacks, or event listeners.

### 13.1. Leaks Differ from Intentional Cache Growth

A cache grows up to capacity and then evicts; a leak typically keeps accumulating or fails to drop after the workload ends. Check ownership, retention, and bounds.

### 13.2. Leaks May Not Grow Smoothly

A leak may appear only on rare request types, when an error path skips cleanup, or during repeated reconnects. The growth curve may look stepped rather than linear.

### 13.3. Leaks Can Occur Outside the Heap

Process RSS can rise due to native allocations, `mmap`, socket buffers, or library handles even when heap metrics stay flat. Cross-check multiple accounting layers.

### 13.4. Leaks Can Cause Secondary Symptoms

File descriptor leaks can make startup or accepting connections fail. Thread leaks can raise scheduler contention. Memory leaks can lead to OOM or crashes.

## 14. Distinguishing Leaks from Normal Workload Growth and Caches

A single snapshot of memory usage is insufficient to conclude a leak.

### 14.1. Measure After Workload Completes

Run a defined workload, wait for tasks to complete, and observe whether resources return to baseline or the expected plateau.

### 14.2. Repeat the Same Workload

If every cycle leaves additional unfreed objects, handles, or connections behind, usage will climb with cycle count.

### 14.3. Inspect Object/Handle Counts

Track object types, allocation sites, owners, reference paths, or resource open/close counts. Continuously rising counts indicate where retention occurs.

### 14.4. Compare Heap and Process Memory

Growing heap suggests managed object retention; growing RSS with stable heap suggests native memory, mappings, or other resources. This is a clue, not a final conclusion.

### 14.5. Check Cache Policies

Caches with clear capacity, TTL, eviction, and hit rates may represent normal behavior. Unbounded caches or unbounded key cardinality can become operational memory leaks.

## 15. Leak Types and How to Detect Them

| Leak Type | Signs | Evidence |
| --- | --- | --- |
| Memory leak | Heap/RSS grows across cycles | Heap snapshots, allocation profiles, native memory maps |
| File/handle leak | Handle count grows, errors opening files/sockets | Handle inventory, open/close tracing |
| Thread leak | Thread count rises over time | Thread creation stacks, pool metrics |
| Connection leak | Active pool connections rise, idle drop | Connection lease/return metrics |
| Timer/listener leak | Callbacks remain retained | Registration/unregistration counts |
| Lock/permit leak | Permits not returned, work waits forever | Ownership, acquisition/release events |

### 15.1. Memory Leaks

Find allocation sites and reference paths keeping objects alive. For native memory, use allocator statistics, memory maps, or suitable profilers.

### 15.2. File Descriptor/Handle Leaks

Record where files/sockets/handles are opened and closed. Verify that error paths, cancellation paths, and exception paths execute cleanup.

### 15.3. Thread Leaks

Find where threads are spawned, thread names, stacks, and why threads do not exit. Verify whether pools are bounded and shut down properly.

### 15.4. Connection Leaks

Track connection borrow duration, acquire/release locations, and unfinished transactions. A caller timeout does not automatically return a connection if cleanup does not run.

### 15.5. Listener/Subscription Leaks

A component registered multiple times without unregistering can continue receiving callbacks and keep entire object graphs alive.

## 16. Crashes and Abnormal Terminations

A crash is the abnormal termination of a process or execution component, typically due to unhandled errors, memory faults, signals, fatal exceptions, or management-system actions.

### 16.1. Normal Process Exit

A process may exit upon request, upon finishing a command, or after receiving a shutdown signal. Contract-defined exit codes can indicate success.

### 16.2. Abnormal Termination

A process may terminate via a fatal exception, access violation, illegal instruction, abort, signal, or runtime fatal error.

### 16.3. External Termination

A supervisor, administrator, job manager, or OOM handler may terminate a process. Not every disappearing process is a crash caused by an application bug.

### 16.4. Worker/Component Crash

A process may stay alive while a worker thread, plugin, or child process fails. Determine the termination scope and how the runtime isolates faults.

### 16.5. Crash Loop

A process starts, fails, and is repeatedly restarted by a supervisor. Inspect restart counts, short uptimes, exit reasons, and recurring startup phases to find the root cause.

## 17. Common Causes of Crashes

| Category | Example | Evidence |
| --- | --- | --- |
| Memory safety | Invalid access, use-after-free, buffer overrun | Crash dumps, sanitizers, memory diagnostics |
| Resource exhaustion | OOM, stack exhaustion, handle limit | OS events, memory/handle metrics, exit reasons |
| Runtime fatal error | Internal invariant violation, corrupted state | Runtime diagnostic logs, dumps |
| CPU/platform | Illegal instruction, unsupported feature | Fault address/instruction, CPU capabilities |
| Dependency | Native library crash, incompatible plugin | Module lists, stacks, symbols/versions |
| External action | Kill signal, service stop, host eviction | Supervisor/OS audit events |
| Data/configuration | Invalid state triggers fatal path | Inputs, config versions, reproductions |

### 17.1. Memory Corruption

Writing to invalid memory may cause a crash only later, at a seemingly unrelated location. Preserve dumps and use diagnostic tooling to pinpoint when corruption happened.

### 17.2. Stack Exhaustion

Excessive recursion or large stack allocations can exhaust the stack. Crash dumps and stack traces usually reveal abnormally deep call chains.

### 17.3. Native Dependencies

A native library or plugin can crash the host process. Inspect modules, versions, symbols, and call stacks around the fault.

### 17.4. OOM Termination

The OS may kill a process for exceeding memory limits. Verify via cgroup/job/host events and memory usage; an exit code alone is not sufficient on all platforms.

## 18. Exit Codes, Signals, and Exceptions

Termination outcomes are crucial evidence, but they must be interpreted per platform.

### 18.1. Exit Code

An exit code is the value returned by a process or recorded by the OS/supervisor. Specific code meanings are typically defined by the application, runtime, or service manager.

### 18.2. Signals

On Unix-like systems, processes can be terminated by signals. Distinguish intentional stop signals from signals raised by faults or the system.

### 18.3. Exceptions/Faults

An exception may be caught and not terminate the process. Fatal or unhandled exceptions can lead to process exit. Inspect exception types, handlers, and runtime policies.

### 18.4. Exit Status Can Be Altered by Wrappers

Shell scripts or launchers might return only the last command's exit code, encode errors, or fail to forward child process statuses intact. Check both the child process and wrapper.

### 18.5. Recording Termination Reasons

Save process instance ID, PID, start time, exit code, signal/exception, timestamp, host/container identity, and the actor requesting termination if any.

## 19. Crash Dumps and Core Dumps

Dumps save part or all of a process's state at the time of failure for later investigation.

### 19.1. Core/Crash Dumps

Dumps may contain registers, thread stacks, memory regions, modules, and process state. Analysis tools require matching binaries, symbols, and build identifiers.

### 19.2. Dumps May Be Missing

Dumps may not be generated due to policies, disk quotas, permissions, sandboxes, broken crash handlers, or forced kills. Absence of a dump does not prove absence of a crash.

### 19.3. Symbols and Build Identity

A dump mismatched with binaries/symbols can produce inaccurate stack traces or missing function names. Store artifacts, debug symbols, and build IDs for every release.

### 19.4. Dumps Contain Sensitive Data

Dumps can contain credentials, personal data, and payloads. Enforce access controls, encryption, retention, and sharing procedures.

### 19.5. Crash Handlers

Crash handlers should do as little work as possible and avoid calling components that may be corrupted or holding locks. Log minimally and let reliable dump mechanisms handle the capture.

## 20. Collecting Evidence: Logs, Metrics, Traces, and Dumps

Each telemetry type answers a different question.

| Evidence | Question Answered | Limitations |
| --- | --- | --- |
| Logs | Which events were recorded and in what order? | Can be missing due to crash before flush or insufficient context |
| Metrics | How do resources and behavior change over time? | Often aggregated; do not fully explain a single request |
| Traces | Which components did an operation pass through and where was time spent? | Require proper propagation and sampling |
| Thread/stack dumps | Where are threads running or waiting? | Snapshot at capture time only |
| Heap snapshots | Which objects are retained and by whom? | Have overhead and may miss native memory |
| Core/crash dumps | What was process state at crash time? | Large, sensitive, and require matching symbols |
| OS/supervisor events | Who created or terminated the process; was there OOM/throttling? | Require permissions and recording configuration |

### 20.1. Logs

Logs should include timestamps, severity, process instance, component, operation ID, and error category. Do not log secrets or full sensitive payloads.

### 20.2. Metrics

Monitor restart counts, startup duration, request latency, throughput, queue age, CPU, memory, handle counts, GC/reclaim, connection pools, and error rates.

### 20.3. Traces

Traces connect timing across gateways, queues, workers, and dependencies. Spans need operation names, status, duration, and correlation context.

### 20.4. Dumps

Choose dump types based on hypotheses: thread dumps for hangs, heap snapshots for managed memory retention, native memory profiles for growing RSS, core dumps for crashes.

### 20.5. Preserve Evidence Before Restarting

If possible and safe, collect process state, stacks, metrics, logs, and dumps before restarting. Restarting wipes transient state needed for investigation.

## 21. Systematic Debugging Workflow

An iterative workflow helps avoid changing multiple factors at once:

1. **Describe the symptom:** record actions, expected results, and scope of impact.
2. **Build a timeline:** identify deploy/config/workload changes and onset time.
3. **Preliminary classification:** startup, hang, slowness, leak, or crash; allow multiple categories to coexist.
4. **Collect evidence:** logs, metrics, traces, process/thread state, dumps, and OS events.
5. **Formulate hypotheses:** each hypothesis must explain the primary observations.
6. **Pick discriminating tests:** change or measure one factor that can confirm/refute the hypothesis.
7. **Controlled reproduction:** use minimal required inputs, workload, and environment.
8. **Isolate:** pinpoint the failing component, resource, or dependency.
9. **Fix the root cause:** address the underlying issue, add guards/limits/cleanup, or fix contracts.
10. **Verify:** test the failure scenario, normal workloads, and recovery.
11. **Monitor post-fix:** confirm metrics return to baseline without regressions.
12. **Document lessons learned:** root cause, evidence, remediation, and early detection methods.

## 22. Formulating Hypotheses and Selecting Tests

A good hypothesis explains symptoms and makes testable predictions.

### 22.1. Startup Failure Example

Hypothesis: the process fails to start due to a missing shared library. Prediction: the loader reports the missing library name and the error occurs before application initialization. Test: inspect dependencies on a clean target and cross-check the package manifest.

### 22.2. Hang Example

Hypothesis: two threads are deadlocked on two locks. Prediction: multiple thread dumps show the same lock owners and wait cycle. Test: capture repeated dumps, build a wait graph, or use lock diagnostics.

### 22.3. Slowness Example

Hypothesis: requests are slow due to queue time. Prediction: queue age rises while execution time remains relatively steady. Test: separate enqueue/dispatch timestamps and compare across load levels.

### 22.4. Leak Example

Hypothesis: every request leaves one connection unreturned. Prediction: active connections increase with request count and do not drop after workload ends. Test: track acquire/release and connection lease durations.

### 22.5. Crash Example

Hypothesis: the process was OOM-killed. Prediction: memory usage hits the limit and an OS/cgroup/supervisor event appears near exit time. Test: correlate resource events with dump/exit reasons.

## 23. Reproducing and Isolating Bugs

A bug is hard to fix if it cannot be reproduced or its trigger conditions are unknown.

### 23.1. Minimal Reproduction

Reduce the program, data, and steps to the smallest case that still triggers the bug. This cuts down variables and pinpoints the relevant component.

### 23.2. Keep Environments Equivalent

Compare OS, architecture, runtime version, dependencies, resource limits, permissions, configs, and network. "Works on my machine" may be due to a hidden dependency.

### 23.3. Step Load in a Controlled Manner

For load-dependent bugs, adjust concurrency or request rate incrementally and record the threshold where it appears. Do not alter workers, timeouts, memory, and retries simultaneously, as it obscures which factor caused the effect.

### 23.4. Fault Injection

You can simulate slow dependencies, network loss, full disks, or stopped workers in test environments to verify timeouts, cancellation, and recovery. Do not inject destructive faults in production without proper safeguards.

### 23.5. Determine Frequency and Probability

Rare bugs require many runs or sufficiently long sampling. Record attempt counts, failure counts, and conditions to avoid mistaking a non-reproducing run for a fix.

## 24. Temporary Recovery vs. Root-Cause Resolution

Restoring service and fixing the bug are related yet distinct goals.

### 24.1. Restart

Restarting can free transient state, but it can also wipe dumps, in-memory queues, or unflushed data. Collect necessary evidence beforehand if possible.

### 24.2. Failover

Shifting traffic to healthy instances can reduce impact. Verify that fallback instances have enough capacity and will not overload shared dependencies.

### 24.3. Circuit Breakers and Load Shedding

When dependencies are slow, limiting new requests or disabling secondary capabilities can prevent cascading failures. Maintain contracts and return clear responses to callers.

### 24.4. Rollback

If an incident began after a deploy/config change, rolling back can mitigate impact. Verify schema/data compatibility before rolling back binaries.

### 24.5. Root-Cause Fix

Once stabilized, fix the offending code, configuration, resource policy, or dependency contract. Add regression tests or telemetry for early detection.

## 25. Distinguishing Leaks, Overload, and Capacity Limits

All three situations can drive resource usage up, but they behave differently over time.

| Sign | Leak | Overload | Capacity Limit |
| --- | --- | --- | --- |
| Relation to workload | May grow after each operation and never be reclaimed | Grows with arrival rate/concurrency | Hits a fixed quota/capacity |
| After load decreases | Retained level typically stays high | Queues/usage usually decline gradually | Usage may drop, but the limit stays unchanged |
| Over time | Tends to accumulate | May rise and fall with load | May plateau at the threshold |
| Evidence | Unreleased ownership/retention | Arrival > completion, queues grow | Throttling, quota events, allocation rejections |
| Remedy | Fix lifecycle/cleanup | Backpressure, admission control, scale, or shed load | Adjust limits or concurrency |

### 25.1. Leaks Can Be Masked by Restarts

If a process restarts periodically, a memory leak can form a sawtooth graph: rising steadily then dropping sharply at each restart. Inspect process age and trends within individual instances.

### 25.2. Overload Can Look Like a Leak

Growing queues and in-flight requests can increase memory usage. When load drops, memory/queues may return to baseline; this can be overload rather than a leak.

### 25.3. Capacity Limits Can Trigger Overload

Reduced CPU quotas or small connection pools can lower completion rates. Unchanged arrival rates cause queues to build up; this is an interaction between capacity and overload.

## 26. Comprehensive Example: Application Fails to Start on Target Machine

An executable runs fine on the build machine, but the service on the target machine exits right after launch.

### 26.1. Initial Evidence

- Process spawns then exits after a very short time.
- No application-ready logs.
- Service manager logs a startup failure.
- Loader or standard error reports a missing shared library.

### 26.2. Classification

This is a startup failure during dependency loading. There is no evidence of the application hanging or crashing inside business logic.

### 26.3. Verification

- Verify architecture and OS target.
- Inspect the loader and shared library closure.
- Cross-check the package manifest against installed files.
- Run in a clean environment matching the platform.

### 26.4. Remediation

Bundle valid dependencies or declare/install the proper runtime packages. Then verify startup and readiness under the actual service identity.

## 27. Comprehensive Example: Service Alive But Requests Hang

A service process remains alive and liveness probes succeed, yet a subset of requests never returns.

### 27.1. Evidence

- Process uptime rises normally.
- Several workers are blocked on the same lock.
- Repeated thread dumps show the lock owner waiting for another lock.
- Queue age grows and completed throughput drops.

### 27.2. Classification

The symptom is a hang in a group of requests/workers; the wait graph points strongly to deadlock as a hypothesis. Process-level liveness does not reflect request-level progress.

### 27.3. Remediation

Fix lock acquisition order or shorten critical sections; add lock timeouts/diagnostics if appropriate. After fixing, test concurrency and wait durations under load.

## 28. Comprehensive Example: Memory Grows and Process Is Terminated

A worker processes large batches. After each batch, RSS rises and does not return to baseline; after some time, the container is OOM-killed.

### 28.1. Classification

This could be a memory leak, an unbounded cache, or a workload retaining batches too long. OOM termination is the final consequence, not yet the root cause.

### 28.2. Evidence

- Current memory and RSS over time.
- Heap snapshots or native allocation profiles.
- Buffer/connection/handle counts per batch.
- Cgroup memory events and supervisor termination reasons.

### 28.3. Remediation

Identify the owner retaining memory, close resources per their lifecycle, bound caches/batches, and apply admission control based on a memory budget. Verify across multiple batch cycles.

## 29. Common Misconceptions

**Misconception 1 — "An unresponsive process means the process crashed."**  
The process may still be alive while hung, overloaded, or waiting on a dependency.

**Misconception 2 — "Startup failure and crash are the same."**  
Startup failures may stem from loaders, configs, or dependencies before application logic runs; crashes can occur at any stage.

**Misconception 3 — "Waiting threads prove deadlock."**  
Waiting can be normal I/O, timers, or events. You need a wait graph and progress over time.

**Misconception 4 — "High CPU means the program is doing useful work."**  
CPU can be consumed by spinning, retries, or non-progressing loops.

**Misconception 5 — "Low CPU means there is no bottleneck."**  
Workers may be waiting on I/O, locks, connections, or the scheduler.

**Misconception 6 — "Rising memory means a memory leak."**  
Caches, workloads, queues, or allocator behavior also raise memory. Look at post-load trends and ownership.

**Misconception 7 — "Stable heap means stable process memory."**  
Native allocations, stacks, mappings, and buffers can grow outside the heap.

**Misconception 8 — "Restarting means it's fixed."**  
Restarting usually only restores service temporarily and can erase evidence; the root cause remains.

**Misconception 9 — "An exit code is enough to conclude the crash cause."**  
Combine it with signals/exceptions, OS events, supervisor logs, and dumps.

**Misconception 10 — "No crash dump means no crash."**  
Dumps may be disabled, lack permissions, run out of disk space, or fail to generate when a process is killed.

**Misconception 11 — "One stack trace is enough to conclude a hang."**  
A stack trace is a snapshot; multiple snapshots and wait reasons show whether threads are making progress.

**Misconception 12 — "Increasing timeouts solves slow requests."**  
Longer timeouts may simply hold resources longer if the bottleneck is not fixed.

## 30. Knowledge Self-Check

### Scenario A: Process Spawns Then Exits

The service manager records the process exiting after 100 ms, with no ready log, and the loader reports a missing library. How should this be classified?

**Hint:** Startup failure during dependency loading. Check package closure, loader, and platform compatibility.

### Scenario B: Process Alive, Workers Make No Progress

The process stays live, and repeated thread dumps show the same lock-wait cycle. What needs checking?

**Hint:** Lock owners and wait-for graph to confirm deadlock; inspect multiple snapshots and impact on work progress.

### Scenario C: Latency Rises While Throughput Continues

Requests still complete, but p99 spikes and queue age grows. Is this a hang or slowness?

**Hint:** Slowness/overload if work is still progressing. Separate queue time, execution time, and dependency time.

### Scenario D: RSS Grows While Heap Is Stable

Where should evidence be sought?

**Hint:** Native allocations, memory mappings, thread stacks, buffers, and shared libraries; compare process/container accounting.

### Scenario E: Process Exits After an OOM Event

Should the root cause be concluded simply as "not enough RAM"?

**Hint:** OOM is the termination mechanism. Keep digging for why memory grew: leaks, caches, batches, concurrency, or misconfigured limits.

### Scenario F: High CPU, Unchanged Progress

Which hypotheses are worth testing?

**Hint:** Infinite loop, spin, livelock, retry loop, or contention; use CPU profiles and progress counters.

### Scenario G: Slow Dependency

Many workers are waiting on network reads, the process is live, and CPU is low. Is this necessarily an internal hang?

**Hint:** It could be dependency latency. Check traces, timeouts, network, and external service progress.

### Scenario H: Restart Gets the System Running Again

After a restart, the service works normally for a few hours and then fails again. What should be done?

**Hint:** Collect evidence before the next restart; inspect leaks, accumulated workloads, restart patterns, and resource trends by process age.

## 31. Core Takeaways

**Startup failures, hangs, slowness, resource leaks, and crashes are distinct symptom groups; classify them using state, progress, resources, and timelines.**

- Startup failure occurs when a process cannot be created, fails to load runtime/dependencies, or fails to reach readiness.
- A hang is a lack of progress in a process, thread, task, or operation; deadlocks, livelocks, starvation, and dependency waits must be distinguished.
- Slowness still has progress, but with high latency or low throughput; separate queue, execution, and dependency time.
- A resource leak is a resource not freed per its lifecycle; track trends, ownership, and post-workload state.
- A crash is abnormal termination; exit status, signals, exceptions, OS events, and dumps identify scope and cause.
- Logs, metrics, traces, stack dumps, heap snapshots, and core dumps answer different questions.
- Timelines, reproduction environments, and discriminating tests prevent guesswork fixes.
- Restarts, failovers, and rollbacks mitigate impact but do not replace root-cause fixes.
- Liveness, readiness, and work progress must be observed separately.
- Evidence must be protected because dumps/logs may contain sensitive data.

Effective debugging begins by identifying **what is failing, when symptoms began, whether work is still progressing, and which resources are changing**. Then use evidence to test each hypothesis and fix the true cause in the runtime of programs and software in general.
