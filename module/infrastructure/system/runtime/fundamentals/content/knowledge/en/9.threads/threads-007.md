# Background Threads and Impact on Program Lifecycle

A program often has many jobs to perform alongside its main work: writing logs, persisting data, receiving events, running periodic tasks, refreshing caches, sending telemetry, monitoring connections, or cleaning up resources. These tasks can run on a **background thread** or another background execution mechanism.

Background threads let a program stay responsive to main work while secondary tasks are handled elsewhere. However, they also directly affect the **program lifecycle**: an active thread can hold resources, continue accessing data, delay shutdown, or be terminated when the process exits. Therefore, spawning a new background thread is only one part; the program must also define who owns the thread, when it stops, which data it is permitted to use, and what happens if it fails.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtime Independent of Programming Languages**. Here, "runtime" refers to the runtime of programs and software in general, not belonging to a specific language. The principles apply to native applications, VM-based runtimes, server services, desktop apps, workers, browsers, and embedded systems.

## 1. What Is a Background Thread?

A **thread** is a flow of control that can be scheduled for execution. In common OS models, threads belonging to the same process share most of the address space and process resources, yet each thread has private execution state such as program counter, registers, and stack.

A **background thread** is a thread used to carry out work not directly on the primary interactive path that the program prioritizes. Examples:

- Writing logs or flushing buffered data to storage.
- Monitoring heartbeats and connection health.
- Refreshing caches or updating background data.
- Processing work queues.
- Performing periodic tasks or bounded retries.
- Cleaning up resources and freeing objects.
- Sending metrics, traces, or telemetry.

The word "background" describes **the role of the work in the design**, not an identical attribute defined across every operating system. A background thread can still consume CPU, hold locks, access the network, and slow down the main thread. It does not inherently have low priority, nor is it inherently safe to leave unfinished.

## 2. Distinguishing Process, Thread, Task, and Background Service

| Concept | Unit or scope | Relationship to background work |
| --- | --- | --- |
| **Process** | Program entity managed by the OS, with an identity and resource boundary. | Process lifecycle is typically the outer boundary deciding whether internal threads still exist. |
| **OS thread** | Flow of control scheduled by the OS on a CPU. | Can execute either primary or background work. |
| **Runtime task / job** | Unit of work managed by the runtime or scheduler. | Can run on a thread pool, event loop, or executor. |
| **Coroutine / fiber** | Execution unit that can pause and resume per runtime mechanisms. | Can run in the background without needing a dedicated OS thread per unit. |
| **Background service / worker process** | Separate component or process serving background work. | Can have an independent lifecycle, managed by a supervisor. |

A background task is not necessarily a background thread. Many tasks can alternate on an event loop thread or across a pool of worker threads. Conversely, a single background OS thread can run many sequential jobs.

~~~mermaid
flowchart TD
    P["Process"]
    P --> M["Main thread"]
    P --> W["Worker thread"]
    P --> S["Scheduler / thread pool"]
    S --> T1["Background task A"]
    S --> T2["Background task B"]
    S --> T3["Background task C"]
    P -.->|"Can be split into a separate process"| X["Worker process"]
~~~

The diagram only illustrates architectural options. A runtime might not have its own scheduler; an application might use an auxiliary process instead of threads; or a host might provide an executor for the runtime to submit tasks into.

## 3. "Background" Has Multiple Different Meanings

At least three usages of the term should be distinguished:

1. **Background work by role:** secondary work performed off the main interactive path, such as logging or queue processing.
2. **Background/daemon thread per runtime rules:** some runtimes have an attribute indicating whether that thread keeps the process alive once primary threads have exited.
3. **Background priority or scheduling policy:** the OS or runtime may provide lower priority, QoS, or resource policies for a thread or task.

These three meanings are not synonymous. A thread doing secondary work may still be a normal thread that keeps the process alive. A thread marked daemon/background in a runtime may not keep the runtime waiting when foreground threads exit, yet it can still consume CPU while the process remains active. A low-priority thread may still be a critical component.

**There is no universal background attribute identical across all OSes.** Many systems only have threads and scheduling policies; the daemon/background thread concept is semantics defined by certain runtimes or frameworks. On one platform, "background" may relate only to lifecycle; on another, it may relate only to QoS or behavior when an app is backgrounded.

## 4. How Do Foreground and Background Affect Lifecycle?

In some runtimes, threads are classified into foreground and background/daemon. Under those semantics, the runtime may keep the process running while foreground threads remain; once no foreground threads remain, the runtime may exit without waiting for background threads to finish.

This is **a rule of a specific runtime**, not a universal OS law. In standard native process models, process exit usually terminates all threads belonging to the process; the OS does not necessarily have a "daemon thread" concept like a managed runtime.

| Situation | What can happen | What to check |
| --- | --- | --- |
| Main thread exits, regular worker still runs. | Process may remain alive if the worker or another mechanism keeps the process alive. | Lifecycle rules of the OS/runtime and remaining active threads. |
| Main/foreground threads exit, daemon/background threads still run. | Some runtimes may terminate the process without waiting for these threads. | Foreground/background semantics of the specific runtime. |
| Process is terminated. | Threads inside the process typically stop with the process. | External resources, unflushed data writes, and side effects may be left incomplete. |
| App is suspended or background-throttled by the OS. | Background work may be paused, delayed, or terminated per policy. | Platform policies, permissions, quotas, and app category. |
| Worker runs in a separate process. | Worker may outlive the process that launched it if the supervisor permits. | Parent-child policy, supervisor, IPC, and cleanup. |

Therefore, when designing, explicitly state **whether a background thread is allowed to keep the process alive** and **what is guaranteed if the process exits before background work completes**.

## 5. Why Offload Work to Background Threads?

Separating background work can improve responsiveness, though benefits depend on work type and resources.

### 5.1. Reducing Wait Time on the Interactive Path

A UI can offload large file reads to a worker so the main thread keeps handling events. An API service can move secondary work like sending emails or generating reports to a queue worker to return responses faster.

### 5.2. Isolating Periodic Tasks

Heartbeats, token refreshes, health checks, and cleanup can run periodically without mixing into every request. However, periodic tasks still need timeouts, execution time limits, and a policy when one run hasn't finished before the next tick arrives.

### 5.3. Controlled Resource Utilization

Multiple independent tasks can execute concurrently across multiple CPU cores. Yet adding threads does not guarantee higher throughput: lock contention, context switching, cache contention, and I/O limits can degrade performance.

### 5.4. Isolating Work Lifecycles

A separate worker process can be restarted or resource-capped independently of the main application. In return, IPC communication, serialization, deployment, and monitoring are more complex.

## 6. Background Work Does Not Equal Low-Priority Work

A logging task may be background work yet critical for incident investigation. A data sync task may not directly serve the UI yet must finish before a business deadline. A thumbnail-generating worker may consume heavy CPU and compete with live requests.

When designing, classify by **criticality, deadlines, and data-loss tolerance**, not just the "background" label.

| Work category | Example | Potentially suitable policy |
| --- | --- | --- |
| **Best-effort** | Non-essential telemetry, secondary stats updates. | Can drop or sample under overload. |
| **Deferrable** | Cache refresh, preview generation, non-urgent data sync. | Bounded queue, retry, and backoff. |
| **Must complete with control** | Writing critical data, confirming jobs, updating business state. | Persistent queue or delivery guarantees; drain on shutdown. |
| **Essential monitoring** | Heartbeats, worker health tracking, watchdogs. | Clear cadence and timeouts; don't let the monitor worker itself stall undetected. |
| **Cleanup** | Closing connections, flushing buffers, freeing resources. | Bounded time and ordering; support safe stopping. |

Do not let best-effort work block shutdown for long. Conversely, do not treat critical data like droppable telemetry when the process is about to exit.

## 7. Creating and Registering Background Threads

A background thread must be created in a context where the runtime has initialized required services: allocator, synchronization primitives, scheduler, or OS thread APIs. General sequence:

1. Define the work and resource permissions the worker needs.
2. Create shared state, queues, or stop signals.
3. Create the thread or register the task with an executor.
4. Pass initialization data and cancellation mechanisms.
5. Register the worker with a supervisor/registry for tracking.
6. Ensure the worker enters its waiting or ready state before advertising service readiness.
7. On shutdown, stop feeding new work and collect exit outcomes.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime / executor
    participant W as Background worker
    participant Q as Work queue
    A->>R: Create worker and configuration
    R->>W: Launch thread/task
    W->>Q: Wait for work
    A->>R: Register worker ready
    loop While work exists
        A->>Q: Push job to queue
        Q-->>W: Worker receives job
        W->>W: Process and record result
    end
    A->>R: Request stop
    R->>W: Emit cancellation signal
    W-->>R: Confirm stopped
~~~

Successfully creating a thread does not mean the worker is ready to handle work. It might not yet be scheduled by the OS, may still be initializing thread-local state, or might not yet be connected to dependencies. If readiness depends on the worker, an explicit readiness signal is needed.

## 8. Worker Threads, Thread Pools, and Task Schedulers

There are three common ways to organize:

### 8.1. Dedicated Thread

A dedicated worker runs a loop waiting on a queue or events. This fits a long-lived, sequential stream of work or work with private state. Avoid letting the worker block indefinitely without wake-up and stop mechanisms.

### 8.2. Thread Pool

A thread pool pre-creates a number of workers and distributes many jobs across them. Benefits include reducing repeated thread creation/destruction overhead and capping thread counts. Pools need queue bounds, worker counts, wait timeouts, and failure handling for jobs.

### 8.3. Task Scheduler or Event Loop

The runtime can use one or a few threads to multiplex many tasks. Tasks yield when waiting on I/O or timers. This avoids one OS thread per task, though a long blocking operation on an event loop can delay other tasks.

| Mechanism | Fit | Key risk |
| --- | --- | --- |
| Dedicated thread | Worker with private lifecycle/state, needing continuous event waits. | Stack/resource usage; shutdown needs wakeup and join. |
| Thread pool | Many short or medium jobs executable in parallel. | Unbounded queue growth, starvation, contention. |
| Event loop/task scheduler | Many I/O tasks or tasks able to yield. | Blocking calls stall the loop; task errors must be observed. |
| Worker process | Need crash, privilege, or resource isolation. | Complex IPC, serialization, and lifecycle supervision. |

Do not choose a thread pool merely because "more threads are faster." Measure CPU/I/O ratios, job durations, concurrency levels, and actual resources.

## 9. Resources and Data Shared with Background Threads

Threads in the same process typically access the same heap and process resources. This is convenient yet creates synchronization and lifetime problems.

Resources needing management:

- **Shared data:** structs, caches, configuration state, and objects.
- **Queues and buffers:** element ownership, size limits, backpressure strategies.
- **Handles and connections:** who closes them, who is permitted to use them, whether concurrent use is allowed.
- **Thread-local state:** allocator caches, context, tracing spans, and worker-private state.
- **Locks and conditions:** lock order, timeouts, signals, and exit conditions.
- **External resources:** files, database transactions, message brokers, and remote side effects.

A common bug is the main thread freeing an object while a worker still holds a reference. The worker may then access invalid memory or operate on replaced state.

### 9.1. Clear Ownership

Each job should have conventions:

- Who creates the data?
- Who owns the data while the job is queued?
- When the worker picks up the job, does ownership transfer to the worker?
- If the job is cancelled, who frees buffers?
- If the worker fails midway, how are partial results handled?
- On shutdown, who ensures no references remain to resources about to be reclaimed?

Immutable data, message passing, ownership transfer, reference counting, or locks can be used. No single method fits every runtime; what matters is that rules are clear and consistently enforced.

## 10. Cancellation: Requesting Stop Does Not Make a Thread Disappear

A worker generally needs a controlled stop mechanism. **Cancellation** can be a cooperative request: a supervisor sets a flag, emits a signal, cancels a token, or wakes the worker so it terminates cleanly at a safe point.

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running: worker ready
    Running --> StopRequested: receive stop request
    StopRequested --> Draining: stop accepting new jobs
    Draining --> Cleaning: finish or cancel in-flight jobs
    Cleaning --> Stopped: release resources
    Running --> Failed: unhandled error
    Failed --> Stopped: supervisor reclaims
    Stopped --> [*]
~~~

Some principles:

1. **Stop accepting new work:** avoid queues growing while the worker prepares to exit.
2. **Wake waiting workers:** if a worker is blocked on a queue or condition, send an appropriate signal so it checks cancellation.
3. **Define policy for in-flight jobs:** finish, checkpoint, cancel, or allow timeout.
4. **Clean up resources:** close handles, flush required data, free buffers, and unregister.
5. **Confirm termination:** supervisor waits for workers to stop within a defined deadline.

Not every runtime supports safely forcing a thread to stop. Stopping a thread at an arbitrary instruction can leave locks held, data half-written, or invariants broken. Cooperative cancellation is therefore usually easier to control.

## 11. Graceful Shutdown: Stop Order Matters

A shutdown procedure typically comprises:

1. Transitioning the application to stop accepting new work.
2. Stopping timers, schedulers, or new-job producers.
3. Signaling cancellation to workers.
4. Draining queues or applying drop/defer policies.
5. Waiting for workers to finish within time limits.
6. Closing shared resources after workers no longer access them.
7. Flushing required data, writing final status, and exiting the process.

~~~mermaid
flowchart TD
    A["Shutdown requested"]
    B["Stop accepting new requests/jobs"]
    C["Stop timers and producers"]
    D["Emit cancellation"]
    E["Drain or cancel jobs per policy"]
    F["Join / wait workers with timeout"]
    G["Close queues, pools, and handles"]
    H["Flush required data"]
    I["Process exit"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

Order can differ if a service must stay active for workers to complete. For example, loggers must remain ready while workers write final logs; database connections must stay open until transactions commit or roll back. Shutdown should therefore follow the **reverse dependency graph** of services, not just call stop functions arbitrarily.

### 11.1. Drain or Cancel?

| Policy | Behavior | When suitable |
| --- | --- | --- |
| **Drain** | Accept no new jobs; continue processing accepted/queued jobs until empty or deadline expires. | Critical work that must finish and has bounded time. |
| **Cancel pending** | Cancel unstarted jobs; handle running jobs per specific rules. | Large queues where old jobs lose value or can be regenerated. |
| **Cancel all cooperatively** | Ask even running jobs to stop at safe points. | Fast shutdown needed and jobs can checkpoint/roll back. |
| **Persist and resume** | Save job state so another worker resumes after restart. | Long, valuable jobs needing process fault tolerance. |
| **Best-effort stop** | Stop fast, accepting loss of secondary work. | Telemetry or non-essential tasks explicitly allowed to drop. |

Do not drain indefinitely. If queue intake exceeds processing speed, or a job hangs, shutdown may never finish. Deadlines, queue caps, and reporting remaining job counts are needed.

## 12. How Can Background Threads Keep a Process Alive?

Process lifecycle is governed by rules of the OS, runtime, and host. Some runtimes have foreground/background thread concepts; some do not. A native process typically stays alive until thread/process termination per OS mechanisms or the application calls exit/terminate.

Distinguish these questions:

- **Is the thread still running?** That is thread state.
- **Does the process still exist?** That is OS process state.
- **Does the runtime wait for that thread on exit?** That is a runtime/host rule.
- **Does the application actively wait for the worker?** That is shutdown logic.
- **Can the worker continue after the parent process exits?** Only if it is a separate process and system policy permits.

### 12.1. Illustrative Scenario

Suppose the main thread finishes its work and returns, yet a worker thread is flushing a buffer:

- In a runtime with foreground/background semantics, if the worker is marked background, the runtime might not wait for it; unflushed data can be lost.
- If the worker is a normal thread in a native application, the process may remain alive while that thread runs, depending on how the program exits.
- If the application calls an immediate process exit function, threads in the process may be stopped and worker cleanup won't run.
- If the worker runs in a separate supervisor-managed process, the worker may continue or be stopped per supervisor policy.

Therefore, **do not rely on a background flag as a mechanism to guarantee data persistence or shutdown**. If work must complete, there must be an explicit wait, flush, or persistence protocol.

## 13. Worker Failures and Monitoring

A background thread can fail while the main thread stays active. Without monitoring, an application may appear healthy even though an essential service has stopped.

A worker needs to define:

- Which errors are handled directly within the job?
- Which errors cause the worker to stop?
- Should the worker be restarted?
- Should failed jobs retry, and with what limits/backoff?
- Should jobs go to a dead-letter queue?
- Should the supervisor report DEGRADED status or stop the process?
- Is there a risk of multiple workers crash-looping continuously?

### 13.1. Worker Supervisor

A supervisor can monitor worker status and decide whether to restart:

~~~mermaid
flowchart TD
    S["Supervisor"]
    W["Worker"]
    Q["Job queue"]
    S -->|"start / monitor"| W
    Q --> W
    W -->|"healthy / heartbeat"| S
    W -->|"failure / exit"| S
    S --> D{"Restart policy allows?"}
    D -->|"Yes"| R["Backoff then spawn new worker"]
    R --> W
    D -->|"No"| X["Report degraded or stop service"]
~~~

Restarting a worker does not automatically recover an in-flight job. You must determine whether the job should retry, whether it is idempotent, whether transactions committed, and how far external side effects progressed. Without identifiers and deduplication, retries can create duplicate transactions.

### 13.2. Heartbeats Do Not Prove a Worker Is Working Correctly

A heartbeat only proves the worker can still emit a signal at some level. It does not guarantee the queue is progressing, jobs aren't hung, or results are accurate. Combine heartbeats with:

- Timestamp of the most recently completed job.
- Queue depth and age of the oldest queued job.
- Job success/failure rate.
- Processing durations and timeouts.
- Counts of active, idle, blocked, or restarting workers.

## 14. Synchronization, Race Conditions, and Deadlocks

Because background threads can run concurrently with the main thread, sharing data requires synchronization rules.

### 14.1. Race Conditions

Two threads reading/writing state without appropriate synchronization can produce timing-dependent results. For instance, the main thread sets a shutdown flag while a worker checks the flag and picks up a new job. If operations are not synchronized per the runtime/OS memory model, the worker may miss the update in time or read torn state.

### 14.2. Deadlocks

A worker holds lock A and waits for lock B, while the main thread holds B and waits for A. Neither can progress. Shutdown can also deadlock if the main thread holds a lock and joins the worker, while the worker needs that lock to finish.

**Do not join a worker while holding a lock the worker needs to finish.** Establish consistent lock ordering and avoid invoking uncontrolled callbacks while holding locks.

### 14.3. Short-Lived Data

The main thread may free a queue or context before the worker finishes using it. Ownership transfer, reference counting, immutable snapshots, or joining before freeing are applicable techniques.

### 14.4. Callbacks After Shutdown

A timer or I/O callback may arrive after the application begins shutdown. Unregister callbacks, use generations/tokens to discard stale callbacks, or ensure target objects remain alive until callbacks are drained.

## 15. Performance Impact of Background Threads

Background threads are not free. They can increase:

- **CPU usage:** compute workers competing with live requests or the main UI.
- **Memory footprint:** each OS thread typically needs a stack and state; tasks/queues also hold data.
- **Context switching:** too many threads cause switching overhead and cache disruption.
- **Lock contention:** many workers contending on shared data or allocators.
- **I/O pressure:** background reads/writes slowing interactive work.
- **Latency tail:** workers hogging CPU or locks just when requests need resources.
- **Power usage:** overly frequent periodic tasks preventing the system from entering low-power states.

Measure the entire system rather than just background job duration. A worker finishing faster while causing live request p99 to spike sharply can be a poor design.

| Metric | Question |
| --- | --- |
| Per-thread/process CPU | Are workers competing with main threads for CPU? |
| Queue depth and queue age | Is work piling up faster than processing capacity? |
| Job duration / throughput | How much work do workers handle and how long does it take? |
| Lock wait / blocked time | Are workers suffering contention or long blocks? |
| Memory / stack / buffers | Are worker counts and queues exceeding budgets? |
| Shutdown duration | Are workers delaying process exit? |
| Error/retry/restart rate | Are workers failing repeatedly or generating retry storms? |

## 16. Application Context Examples

### 16.1. Server Service

An API service uses a worker pool to send emails and generate reports after a request is confirmed. The main request writes a job to a durable queue and returns; workers pull and execute jobs. On shutdown, the service stops accepting new requests, stops producers, drains the queue within a deadline, and then stops workers.

Point to watch: if the queue resides solely in RAM, a process crash can lose jobs. If jobs are persisted, workers can resume after restart but must handle at-least-once delivery and idempotency.

### 16.2. Desktop Application

The main/UI thread handles input and draws the interface. A worker thread reads large files or builds indexes. Results are sent back to the UI via a message queue; workers should not directly mutate widgets if the framework requires UI operations on the main thread.

When the user closes the app, the UI sends cancellation, the worker stops or checkpoints, and the app waits within a reasonable bound. If the worker cannot stop, the UI needs a clear policy instead of hanging indefinitely.

### 16.3. Command-Line Tool

A CLI has a background worker for writing logs or uploading telemetry. When the main command finishes, if logs must be preserved, the program must flush and wait for the worker. If logs are strictly best-effort, partial drops during fast shutdown may be acceptable, provided that decision is explicit.

### 16.4. Browser or Embedded Runtime

A host may have separate threads for rendering, I/O, garbage collection, compilation, or task dispatch. Plugins/extensions submit tasks to the host executor instead of spawning unbounded threads themselves. The host controls permissions and lifecycles; when a tab, document, or plugin is destroyed, tasks must be cancelled or results discarded if the context is no longer valid.

### 16.5. Embedded Systems

A device may have background tasks reading sensors, logging data, and feeding a watchdog. Not every task has to be an OS thread; they may be RTOS tasks or event-loop tasks. On shutdown or power-mode transitions, producers must stop, critical storage operations finish, and hardware be placed into a safe state.

## 17. Worker Design Pattern with Clear Lifecycle

The following pseudocode describes a background worker with a queue, stop signal, and cleanup rules:

~~~text
function worker_loop(context):
    register_worker(context)
    signal_worker_ready()

    while true:
        item = wait_for_item_or_stop(context.queue, context.stop_signal)

        if item indicates stop:
            break

        try:
            result = process_item(item)
            record_success(item, result)
        catch error:
            record_failure(item, error)
            apply_retry_or_dead_letter_policy(item, error)

    stop_accepting_worker_local_tasks()
    flush_required_output(context)
    release_worker_resources(context)
    signal_worker_stopped()
~~~

Corresponding supervisor:

~~~text
function shutdown_worker_system(system, deadline):
    system.stop_accepting_new_jobs()
    system.stop_periodic_producers()
    system.request_worker_cancellation()

    while system.has_pending_required_work():
        if deadline_expired(deadline):
            persist_remaining_work_if_supported()
            break
        wait_for_progress()

    for worker in system.workers:
        wait_until_stopped(worker, deadline)

    close_shared_resources_after_workers_stop()
    publish_shutdown_result()
~~~

This is language- and OS-neutral pseudocode. In real implementations, ensure waits can be woken, errors do not lose stop signals, deadlines use a monotonic clock, and cleanup never frees resources workers still use.

## 18. Anti-Patterns to Avoid

- **Fire-and-forget for critical work:** spawning tasks and dropping references without tracking errors or outcomes.
- **Ownerless threads:** nobody knows who stops, joins, or frees data used by the worker.
- **Unbounded queues:** when producers outpace consumers, memory grows until the process crashes.
- **Using sleep for coordination:** waiting a fixed duration instead of using events, conditions, or completion signals.
- **Killing threads arbitrarily:** stopping at any instruction breaks invariants or leaves locks held.
- **Shutting down by exiting the process immediately:** skips required flushes, transactions, and cleanup.
- **Unbounded retries:** creates load amplification loops when downstream is failing.
- **Workers holding locks while waiting on I/O:** unnecessarily blocks other threads.
- **One thread per job without bounds:** easily exhausts stacks, handles, and scheduler capacity.
- **Confusing background with low priority:** lowering priority does not solve ownership, cancellation, or resource limits.

## 19. Key Takeaways

Background threads let programs perform secondary or long-running work without forcing the main interactive path to wait. Yet a worker remains a component with a lifecycle, state, and resources. It can keep a process alive, compete for CPU, hold locks, access data after the main thread starts shutdown, or be abruptly terminated on process exit.

When designing background threads, explicitly answer:

1. **Who owns the worker?** Thread, task, or separate process; who creates and monitors it?
2. **What keeps the program alive?** Runtime foreground/background semantics, active threads, or a supervisor?
3. **Which resources can the worker use?** Queues, buffers, handles, connections, locks, and shared data.
4. **How does it stop?** Stop accepting work, cancellation, drain, timeout, join, and cleanup.
5. **What if the worker fails?** Retry, restart, dead-letter, degraded state, or process exit?
6. **Where do we measure impact?** Queues, latency, CPU, RAM, lock wait, errors, and shutdown duration.

The core principle is **background work must have an explicit lifecycle policy**. The "background" label is no substitute for ownership, synchronization, monitoring, and safe shutdown. These principles apply to program and software runtimes in general, independent of programming language.
