# Process State, Thread State, and Work Progress

## 1. Why Distinguish Three Types of State?

When observing a running program, we often ask: is the process alive, is the thread running or waiting, and how far has the work progressed? These three questions are related, yet they do not refer to the same entity.

- **Process state:** describes the lifecycle and status of a process at the operating system level.
- **Thread state:** describes whether an execution thread is scheduled, waiting on a resource, or terminated.
- **Work progress:** describes which step a request, task, job, transaction, or workflow has reached and how much work remains.

A process can be in a "running" state in the sense that the process exists and has not exited, while all of its threads are waiting on I/O. A thread can be in a waiting state while the work it initiated continues on another worker. A job can be processing thousands of records even after the thread that originally observed it has returned.

If all three layers are collapsed into a single status such as "running," a system can easily draw wrong conclusions: a process is alive yet deadlocked; a thread waiting normally is flagged as failing; a job past its deadline is still treated as making progress; or a request has completed while a worker still holds resources.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the runtime of **programs and software in general**, not belonging to a single programming language. Therefore, this lesson applies to processes, threads, workers, event loops, asynchronous tasks, background services, and workflows across many kinds of software.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish process lifecycle, thread state, and work progress.
2. Explain the states created, ready/runnable, running, blocked/waiting, suspended, and terminated.
3. Understand why state names and representations depend on the operating system.
4. Distinguish kernel threads, runtime-managed threads, and asynchronous tasks.
5. Recognize normal waiting, starvation, deadlock, and lack of forward progress.
6. Track progress using counters, checkpoints, heartbeats, and timestamps.
7. Combine process/thread metrics with work-level metrics for diagnosis.
8. Distinguish liveness, readiness, and work-completion capability.

## 2. Three Layers of Observation

A system can be observed across three layers:

~~~text
Process lifecycle
    |
    +-- Process exists / starts / exits
            |
            v
Thread scheduling state
    |
    +-- Runnable / running / waiting / blocked
            |
            v
Application work progress
    |
    +-- Queued / active / checkpointed / completed
~~~

The layers are related, but they do not map one-to-one.

### 2.1. A Process Is the Operating System's Management Unit

A process typically has its own address space, resources, and identifier according to the operating system model. It may contain one or more threads, handles, sockets, file descriptors, and memory regions.

### 2.2. A Thread Is the Scheduled Execution Unit

A thread has an execution context such as a program counter, stack, and register state. A kernel scheduler or runtime scheduler decides when a thread runs, depending on the implementation model.

### 2.3. A Work Item Is the Business or Application Unit

A work item can be a request, task, message, batch, transaction, scheduled job, or workflow. It has its own state, can outlive a single thread, and can even outlive the process that received it.

### 2.4. One Process Can Handle Many Work Items

A server process can use a thread pool or event loop to process thousands of requests. Process state does not reveal whether individual requests have finished or are waiting.

### 2.5. One Work Item Can Traverse Multiple Processes

A workflow may be received by a gateway, processed by service A, stored by a message broker, continued by service B, and completed by worker C. Overall workflow progress cannot be inferred from the state of a single process.

## 3. Process Lifecycle

A process typically passes through several conceptual stages:

~~~text
CREATED
   |
   v
STARTING
   |
   v
RUNNING
   |
   +----> STOPPING
   |          |
   |          v
   |       EXITED
   |
   +----> FAILED / CRASHED
~~~

Actual state names and stage counts depend on the operating system, service manager, and runtime. The diagram above depicts an application-level lifecycle, not a standardized kernel state list across all kernels.

### 3.1. Created

A request to create a process has been issued. The OS may have allocated some management structures, but the program has not yet begun actual execution.

### 3.2. Starting

The OS loads the executable, sets up the address space, loader, libraries, environment, and initial thread. The runtime may continue initializing configuration, logging, worker pools, and dependencies.

### 3.3. Running

The process has been created and has not terminated. The word "running" on a dashboard might merely mean the process still exists; it does not prove threads are receiving CPU time or work is progressing.

### 3.4. Stopping

The process is performing shutdown. The application may stop accepting new work, drain queues, finish in-flight requests, flush data, and close resources.

### 3.5. Exited

The process has finished and the OS records an exit status or termination info per platform mechanisms. A process supervisor may collect the result and decide whether to restart.

### 3.6. Failed/Crashed

This is an operational classification describing abnormal termination. Some operating systems only expose an exit code, signal, or exception status; monitoring systems infer the failure category from those facts.

## 4. OS Process States Have No Single Universal Name Table

Each operating system has its own process/thread model and state presentation. Names in one observation tool should not be treated as a universal standard across all platforms.

### 4.1. Example on Linux

Tools like `ps` or `procfs` may display task state symbols such as:

| Common Symbol | General Meaning |
| --- | --- |
| R | Runnable or running |
| S | Interruptible sleep |
| D | Uninterruptible sleep, often seen while waiting on certain kernel/I/O operations |
| T | Stopped or halted by a job-control signal |
| t | Traced/stopped in certain debug contexts |
| Z | Zombie: terminated, yet exit status has not been reaped by parent |
| I | Idle kernel thread in certain kernel versions/contexts |

This is Linux's presentation, not a universal taxonomy. A symbol may also reflect task/thread state rather than a process as users commonly think of it.

### 4.2. Windows

Windows manages processes and threads with distinct kernel structures. Threads may be in states like ready, running, waiting, or transition depending on tool interpretation. Processes are commonly observed via existence, handles, exit status, and relationships with job objects/service managers.

### 4.3. Other Operating Systems

Unix-like systems, Windows, RTOSes, and embedded platforms can differ in states, granularity, and semantics. A runtime should use platform APIs and normalize them in its own observability layer if cross-platform comparison is needed.

### 4.4. State Labels Can Be Snapshots

A tool may sample state at a single instant. A thread can transition from runnable to running to waiting within microseconds. A single snapshot does not fully describe history or root cause.

## 5. Thread States

A thread typically passes through conceptual scheduling states:

- **New/created:** created but not yet participating in execution.
- **Ready/runnable:** able to run but waiting for a CPU.
- **Running:** actively executing on a CPU.
- **Blocked/waiting:** waiting on a condition such as a lock, I/O, event, timer, or another work result.
- **Suspended:** paused by a runtime or OS management mechanism.
- **Terminated:** finished and will no longer execute.

Not every platform exposes all of these names or shares identical transition rules.

### 5.1. Ready Differs from Running

A ready thread has work to execute but has not been assigned a CPU by the scheduler. If more threads are runnable than effective CPUs, some threads must wait.

### 5.2. Running Is an Instantaneous State

On multi-CPU systems, multiple threads can be running simultaneously. On a single logical CPU, only one thread executes on that CPU at any instant, even though the system may switch threads very quickly.

### 5.3. Waiting Does Not Mean Error

A thread can wait on a socket, disk, timer, condition variable, semaphore, or asynchronous task. Waiting is normal when there is a wake-up condition and an appropriate wait duration.

### 5.4. Blocked on a Lock

A thread can wait on a mutex or lock held by another thread. If wait duration grows, examine whether the lock holder is making progress, or whether there is abnormal contention or deadlock.

### 5.5. Suspended Differs from Waiting

Suspended typically indicates a thread was paused by a command or management mechanism. Waiting typically indicates a thread voluntarily yielded the CPU for a condition. Exact meanings depend on the API/runtime.

## 6. Runnable, Running, and Waiting in the Scheduler

The scheduler decides which thread runs on the CPU. The three states—runnable, running, and waiting—help distinguish CPU scarcity from waiting on another resource.

~~~text
             +----------------------+
             |                      |
             v                      |
READY ----> RUNNING ----> WAITING ---+
  ^             |
  |             +----> TERMINATED
  |
  +---- event / I/O / lock becomes available
~~~

This conceptual diagram simplifies many real-world state transitions.

### 6.1. Ready Queue

Runnable threads are placed by the scheduler into one or more run queues. Long queues can indicate CPU contention or overly narrow affinity.

### 6.2. Preemption

The scheduler may pause a running thread to give CPU to another thread, e.g., when a time slice expires or a higher-priority thread arrives. A preempted thread normally returns to the runnable state rather than blocked.

### 6.3. Blocking

When a thread waits on blocking I/O or a lock, it cannot proceed until the condition changes. The CPU can then be assigned to another thread.

### 6.4. Wake-Up

When I/O completes, a timer expires, or a lock is released, the thread can return to runnable. Being woken up does not mean running immediately; it still must wait for the scheduler.

### 6.5. Scheduler Wait Time

A thread may be woken up yet still wait for a CPU. Therefore, the time from event completion until the thread actually resumes execution is a part of latency worth observing.

## 7. Kernel Threads, User-Level Threads, and Tasks

Not every execution unit an application calls a "thread" corresponds one-to-one with a kernel thread.

### 7.1. Kernel Threads

Kernel threads are scheduled by the OS. They have kernel-managed execution contexts and are normally visible in system tools.

### 7.2. User-Level Threads

User-level threads or fibers can be managed by the runtime and multiplexed over a pool of kernel threads. Switching between user-level threads can be performed by the runtime without a kernel context switch each time.

### 7.3. Tasks/Coroutines

Tasks or coroutines typically represent a unit of work that can pause and resume. They can migrate across worker threads and are not necessarily bound permanently to one thread.

### 7.4. One Kernel Thread Can Run Multiple Tasks Over Time

An event loop or task scheduler can run task A, pause A while waiting on I/O, and run task B on the same kernel thread. While A waits, the thread can continue executing other work.

### 7.5. Task Waiting Does Not Mean Thread Waiting

A task waiting on a future or network response may be stored inside the runtime scheduler. The kernel thread that ran it is returned to the pool to run another task. Dashboards inspecting only threads can miss per-task states.

## 8. Work State in the Application

Work items have their own lifecycle, commonly containing these states:

~~~text
CREATED
   |
   v
QUEUED
   |
   v
ACCEPTED / DISPATCHED
   |
   v
RUNNING
   |
   +----> WAITING / RETRYING
   |           |
   |           +----> RUNNING
   |
   +----> COMPLETED
   |
   +----> FAILED
   |
   +----> CANCELLED / EXPIRED
~~~

State names depend on the application model. A queue might distinguish accepted from queued; a workflow might have more intermediate states.

### 8.1. Created

The work item has been constructed in the application or received from a caller, but not yet placed into a queue.

### 8.2. Queued

Work is waiting for a consumer or worker. It may not occupy a thread yet, though it still consumes memory, a message lease, or other resources.

### 8.3. Dispatched/Running

Work has been assigned to a worker or started executing. This does not necessarily mean the CPU is continuously executing it; the worker may be waiting on I/O.

### 8.4. Waiting

Work is waiting on a dependency, timer, lock, approval, or another event. The runtime may save a continuation and release the worker thread.

### 8.5. Retrying

Work failed transiently and is scheduled to retry. Distinguish retries waiting in backoff from retries actively executing, and bound total attempts.

### 8.6. Completed

Work finished according to contract. A request may return a response before associated background tasks finish; clearly define completion boundaries.

### 8.7. Failed

Work ended with an error that cannot or must not continue per policy. Store error category, attempt, and last checkpoint where appropriate.

### 8.8. Cancelled/Expired

Work was cancelled upon request or exceeded its deadline. Cancellation can take time to propagate to child operations; expiration does not automatically mean the worker halted immediately.

## 9. A Live Process Does Not Prove a Healthy System

Process supervisors often check whether a process still exists or responds. Yet a process can exist while being unable to serve work.

Situations:

- All workers are blocked on a dependency.
- An event loop is blocked by a synchronous callback.
- The main thread is deadlocked.
- Queues grow while consumers complete no work.
- The process receives no requests due to a socket or listener failure.
- The runtime is shutting down while the process has not yet exited.

### 9.1. Liveness

Liveness answers whether the process/runtime is alive and able to continue operating. If liveness fails, a management system may restart it per policy.

### 9.2. Readiness

Readiness answers whether an instance is ready to accept new work. A process can be live yet not ready because required dependencies are unavailable, it is draining, or initialization is unfinished.

### 9.3. Progress Health

A system can be live and ready yet a specific job makes no progress. Monitor per-work progress/heartbeats, queue age, and time since last checkpoint.

### 9.4. Do Not Use One Health Check for Every Question

Health checks should have clear purposes. If liveness directly depends on a temporarily slow database, an orchestrator might restart all processes simultaneously and worsen the outage. If readiness checks only process existence, traffic can continue hitting an instance unable to process it.

## 10. Lack of Progress: Starvation and Deadlock

A thread or work item can fail to progress for different reasons.

### 10.1. Starvation

Starvation occurs when a thread or task repeatedly fails to receive needed resources because other work is consistently prioritized ahead of it. It may still be runnable or queued yet remain underserved.

### 10.2. Deadlock

Deadlock occurs when operations wait on one another in a cycle and cannot progress on their own. For instance, thread A holds lock 1 and waits on lock 2, while thread B holds lock 2 and waits on lock 1.

### 10.3. Livelock

In livelock, threads remain active and continually react, yet produce no useful progress. For example, two components endlessly yield or retry in lockstep.

### 10.4. Hung/Stuck Work

A task can get stuck due to an unresponsive dependency, a lost wake-up event, a state bug, or a condition that never occurs. It does not necessarily form a thread deadlock.

### 10.5. Diagnosis Requires Multiple Signals

Stack traces, lock owners, wait reasons, queue age, heartbeats, and state history distinguish normal waiting from starvation, deadlock, or stuck work.

## 11. Process/Thread State Is a Snapshot; Progress Is History

State describes condition at one instant. Progress describes change over time.

For example, a worker in the `running` state at 10:00 does not indicate how many records it processed. A job showing 80% progress at 10:00 indicates partial completion, but does not prove a worker is currently active.

### 11.1. State Snapshots

A snapshot may contain current state, thread count, CPU usage, queue depth, wait reason, and sampling timestamp.

### 11.2. Progress Events

Progress events record milestones such as batch start, checkpoint completion, N additional items processed, or workflow step transitions. A sequence of events forms a progress history.

### 11.3. State Can Change Without Progress Changing

Threads can repeatedly switch between runnable, running, and waiting while a job completes zero additional records. This may indicate a retry loop or contention.

### 11.4. Progress Can Change While Process State Does Not

A process may remain in the `running` state for hours while a job advances across many checkpoints. Process state does not reflect those changes.

## 12. Measuring Progress with Counters and Checkpoints

Work can report progress using appropriate measurement units:

- Items processed and total items.
- Bytes read/written.
- Workflow steps completed.
- Messages acknowledged.
- Partitions or shards processed.
- Checkpoints committed.
- Remaining subtasks.

### 12.1. Counters

Counters indicate how much work has finished or remains. Counters must clearly define whether they increment at start, upon processing completion, or upon successful commit.

### 12.2. Checkpoints

Checkpoints record a safe resumption point after a restart or retry. They must stay consistent with committed data to avoid skipping or duplicating work.

### 12.3. Percentages Can Mislead

A job reporting 90% might have an exceedingly heavy remaining 10%. If total work is not precisely known, percentages are only estimates. Include units, denominators, and calculation methods.

### 12.4. Monotonic Progress

For jobs that do not roll back, completed counters should increase monotonically. If retries or rollbacks decrease counts, clarify whether the metric tracks committed progress, attempted progress, or an estimate.

### 12.5. Per-Stage Progress

Multi-step workflows can report the current stage and progress within that stage instead of a falsely precise total percentage.

## 13. Heartbeats and Detecting Stuck Work

A heartbeat is a periodic signal indicating that a process, worker, or job is still emitting signs of activity.

### 13.1. Process Heartbeat

A process heartbeat can show that part of the runtime is still running and able to emit signals. It does not necessarily prove every worker or dependency is healthy.

### 13.2. Worker Heartbeat

A worker heartbeat records that a worker is alive, yet a worker stuck in a useless loop can still emit steady heartbeats. Combine heartbeats with completed work counts or checkpoints.

### 13.3. Job Heartbeat

A job heartbeat should attach job ID, attempt, and timestamp. If a long job has valid waiting phases, the heartbeat can report the stage and wait reason.

### 13.4. Heartbeat Timeouts

If no heartbeat arrives within an interval, the system may mark the target suspect/stale. Do not immediately conclude the process died; network partitions, scheduler delays, or host pauses can also delay heartbeats.

### 13.5. Heartbeats Do Not Replace Deadlines

A job can emit steady heartbeats yet fail to finish before its deadline. Deadlines bound allowed duration; heartbeats only signal activity or progress.

## 14. Wait Reason: What Is It Waiting On?

Knowing a thread is waiting is not enough to diagnose an issue. Identify the wait cause if the platform provides it.

Wait reason categories:

- **I/O wait:** waiting on disk, network, or device.
- **Lock wait:** waiting on mutex, monitor, or spinlock.
- **Condition/event wait:** waiting on a condition or signal.
- **Timer wait:** waiting for a scheduled time.
- **Join/future wait:** waiting for another thread or task to finish.
- **Resource wait:** waiting for a connection, semaphore, buffer, or permit.
- **Scheduler wait:** runnable but not yet granted CPU.
- **External approval:** work waiting on a user or external system.

### 14.1. Wait Duration

Wait duration distinguishes brief normal waits from abnormal waits. Measure by resource type and operation.

### 14.2. Wait Owner

For locks or futures, knowing who holds the lock or which task provides the result identifies the wait dependency.

### 14.3. Not Every Wait Has a Thread Owner

A task may wait on a message, timer, or external service. The owner may be a queue, scheduler, or dependency rather than a specific thread.

### 14.4. Waiting Can Be Resource-Efficient Behavior

A thread yielding CPU while waiting for I/O is normally far better than continuous busy-waiting. Evaluate waits in context rather than treating all wait time as waste.

## 15. CPU Time, Wall-Clock Time, and Progress

CPU time measures CPU execution time actually spent on a thread/process; wall-clock time measures real elapsed time.

### 15.1. High CPU Time

Rapidly rising CPU time can indicate compute-heavy workloads or CPU-intensive loops. Inspect throughput and progress counters to see whether the CPU is producing useful work or merely spinning.

### 15.2. High Wall Time with Low CPU Time

This commonly suggests work is waiting on I/O, locks, timers, the scheduler, or dependencies. It does not by itself prove the specific cause.

### 15.3. CPU Time and Wall Time Are Not Always 1:1

A multithreaded process can accumulate more CPU time than wall time because multiple threads execute concurrently. A descheduled or I/O-waiting thread can see wall time grow while CPU time barely changes.

### 15.4. Combining Throughput with Time

Measuring items completed per second alongside CPU time and wall time evaluates efficiency. Rising CPU with flat completed counts may indicate retries, contention, or unproductive loops.

## 16. Thread Counts and Worker Structure

Thread count is a useful snapshot, but insufficient for evaluating capacity.

### 16.1. More Threads Does Not Mean More Throughput

Excessive threads can increase context switches, stack memory, lock contention, and scheduler overhead.

### 16.2. Few Threads Is Not Necessarily a Bug

Event-driven runtimes can use very few kernel threads to handle many asynchronous tasks. What matters are queues, latency, and progress.

### 16.3. Thread Pools

Thread pools retain a group of workers to avoid continually creating/destroying threads. Monitor active/idle workers, queue depth, queue age, and task duration.

### 16.4. Worker Starvation

If every worker runs a task waiting on a subtask queued onto the same pool, the pool can starve. Separate pools, use asynchronous waits, or reserve capacity for continuations.

### 16.5. Thread Leaks

Threads created without terminating or returning to a pool can cause thread counts to grow steadily. Monitor thread lifecycles, creation rates, and stacks/owners.

## 17. Process Identity and Parent-Child Relationships

To track a process over time, PID alone may not suffice.

### 17.1. PIDs Can Be Reused

After a process exits and the OS reclaims its identifier, the PID can be reassigned to another process. Metrics/logs tagged only with PID can accidentally merge data from two distinct processes.

### 17.2. Process Start Time

Combining PID with start time or a process instance identifier distinguishes separate runs. In container/orchestrator environments, container ID, pod/task ID, and host identity may also be required.

### 17.3. Parent-Child Relationships

A process may spawn child processes to run helpers, workers, or commands. When the parent exits, child behavior depends on the OS and supervisor; children may continue, be terminated, or be reparented.

### 17.4. Zombie Processes

On Unix-like systems, a zombie is a terminated process whose status entry remains so its parent can collect the exit status. Zombies no longer execute like live processes, yet still occupy a process table entry.

### 17.5. Orphan Processes

An orphan is a process still running after its parent exits. The OS or service manager may assign a new parent. Orphans do not automatically indicate a bug, though they may show unintended child lifecycle management.

## 18. Thread Stacks and Call Stacks in Diagnostics

Stack traces show where a thread is in its execution path at sampling time.

### 18.1. Running Threads

The stack of a running thread can show which function consumes CPU. Multiple consecutive snapshots determine whether the thread is advancing through code or stuck in a loop.

### 18.2. Waiting Threads

Stacks can indicate that a thread is waiting on a lock, socket, file, condition, or future. Combine with wait duration and owner/dependency info.

### 18.3. A Stack Trace Is a Snapshot, Not History

A single stack trace shows only the position at capture time. Multiple threads sharing the same stack are not necessarily deadlocked; they may simply be waiting on the same normal event.

### 18.4. Sampling and Overhead

Capturing stacks too frequently can create overhead and large data volumes. Choose appropriate sampling intervals and use profilers/tracing safely.

### 18.5. Stacks of User-Level Tasks

Runtimes may need to maintain separate logical stacks for coroutines/fibers. The worker thread's kernel stack may show only the scheduler or event loop rather than the task's full call chain.

## 19. State Transitions and Timestamps

To understand how a task or thread changed state, record transition events with timestamps.

Example for a work item:

~~~text
10:00:00.000  CREATED
10:00:00.005  QUEUED
10:00:00.020  DISPATCHED
10:00:00.030  RUNNING
10:00:00.080  WAITING_FOR_STORAGE
10:00:00.140  RUNNING
10:00:00.210  CHECKPOINT_COMMITTED
10:00:00.260  COMPLETED
~~~

### 19.1. Use Monotonic Clocks for Durations

To measure elapsed time, queue age, or wait duration within the same process/host, prefer a monotonic clock. Wall clocks can be adjusted and jump forward or backward.

### 19.2. Wall Clocks for Log Correlation

Wall-clock timestamps help correlate across systems, though clock skew and time synchronization must be accounted for. Do not use unsynchronized wall clocks to conclude exact ordering between events on different hosts.

### 19.3. Event Ordering

Within a process, sequence numbers or logical counters help establish event order. In distributed systems, use correlation IDs and causal ordering rules when order matters.

### 19.4. Timestamps Must Bind to Clear Boundaries

Recording "started" might mean request received, enqueued, dispatched, or started executing on CPU. Define boundaries consistently so latencies are computed accurately.

## 20. State Machines and Invariants

A state machine describes valid transitions and conditions for transitioning.

### 20.1. Transition Validation

For instance, a `COMPLETED` job should not revert to `RUNNING` within the same attempt. If a rerun is required, create a new attempt or generation to distinguish it.

### 20.2. Terminal States

Completed, failed, cancelled, and expired are usually terminal states for an attempt. However, an overarching workflow may create a new attempt or move into recovery.

### 20.3. State Transitions Require Atomicity

If two workers process the same message, state updates must ensure only one worker holds a valid claim via leasing/ownership mechanisms. Otherwise, double execution or overwritten state can occur.

### 20.4. Leases and Heartbeats

Queues/distributed workers can use time-bounded leases. Workers must renew leases while still processing; if a lease expires, the system may reassign the work. Idempotency is needed because the old worker might still be running when the new one begins.

### 20.5. Status Columns Are Not the Sole Source of Truth

A status column can become stale if a worker crashes between updating status and committing data. Define whether transaction boundaries, event logs, or checkpoints serve as the authoritative source of truth for each job type.

## 21. Progress in Asynchronous and Distributed Work

In asynchronous systems, the thread initiating work may finish before the work completes.

### 21.1. Futures/Promises

A future or promise represents a result that will arrive in the future. Pending/fulfilled/rejected states describe the async result, not thread state.

### 21.2. Event Loops

An event loop can manage many operations waiting on I/O. When an operation finishes, a callback or continuation is queued. The event loop thread may stay running while numerous other operations remain pending.

### 21.3. Message Queues

Messages can be available, leased/in-flight, acknowledged, or dead-lettered. A living consumer process does not prove messages are being processed; monitor age, delivery count, and acknowledgments.

### 21.4. Distributed Workflows

Workflows can maintain durable state machines, checkpoints, and event histories. Stopping one service instance does not necessarily lose the workflow; a new worker can resume from a checkpoint.

### 21.5. Exactly-Once Cannot Be Inferred from State

A message showing `completed` or `acknowledged` does not by itself prove side effects occurred exactly once. Idempotency, transactional outboxes, or appropriate system protocols are needed.

## 22. Liveness, Readiness, and Progress Health

Three operational questions should be tracked separately:

| Check Type | Question | Example Signals |
| --- | --- | --- |
| **Liveness** | Is the process/runtime still operating? | Event loop heartbeat, process health |
| **Readiness** | Can the instance accept new work? | Required dependencies, startup complete, not draining |
| **Progress health** | Is work advancing within acceptable bounds? | Checkpoint age, completed count, queue age, deadline |

### 22.1. Liveness Failure

If a process dies or the runtime stops responding per liveness criteria, a supervisor can restart it. Thresholds must avoid false positives from pauses, overloads, or long GCs.

### 22.2. Readiness Failure

An instance can be live yet unready due to startup, missing required dependencies, or shutdown draining. Load balancers should stop routing new work to that instance.

### 22.3. Progress Failure

A job may produce no new checkpoints for a prolonged period. The system can mark it stale, trigger investigation, or apply recovery policies—without necessarily restarting the whole process.

### 22.4. Health Endpoints Must Be Lightweight

Health checks should not place heavy load on dependencies or execute destructive operations. If every probe runs expensive queries, health checks themselves can contribute to system overload.

## 23. Metrics for Processes and Threads

A useful metric set can include:

| Metric | Meaning |
| --- | --- |
| Process uptime | How long the process has existed |
| Process start/exit count | Frequency of starts and exits |
| Exit code/reason | Termination result |
| CPU time | CPU time consumed |
| Wall-clock elapsed | Real elapsed time |
| Thread count | Current number of threads |
| Thread creation/termination rate | Rate of thread creation and exit |
| Runnable count/run queue | Threads ready yet waiting for CPU |
| Blocked/waiting count | Threads currently waiting |
| Context switches | Number of context switches |
| Lock wait/contention | Duration and count of lock waits |
| Stack samples | Sampled execution locations |
| Handle/fd/socket count | Resources held by the process |

### 23.1. Uptime Is Not Progress

Process uptime grows even when zero work is processed. Pair uptime with throughput, checkpoints, or completed counts.

### 23.2. Thread Count Is Not Capacity

High thread count may reflect heavy workload, oversized pools, or thread leaks. Compare against CPU capacity, queues, and wait reasons.

### 23.3. Waiting Counts Need Classification

Many threads waiting on timers may be normal; many threads blocked on the same lock or connection pool may signal a bottleneck.

## 24. Metrics for Work Progress

Work-level metrics should attach to work identifiers and lifecycles.

Common metrics:

- Jobs created/accepted/completed/failed/cancelled.
- Queue depth and oldest queue age.
- Active/in-flight jobs.
- Attempts and retry counts.
- Completed items/bytes/checkpoints.
- Time since last progress event.
- Stage duration and total elapsed time.
- Remaining deadline and expired counts.
- Lease age/renewals/failures.
- Work results and error categories.

### 24.1. Cardinality

Do not create separate metric time series for every job ID if job volume is large. Aggregate metrics by job type/tenant/queue; keep per-job details in logs, traces, or controlled status tables.

### 24.2. Progress Events May Need Sampling

Emitting events for every single item can generate excessive telemetry. Emit per batch, checkpoint, or stage transition depending on audit requirements.

### 24.3. Completed Counts Must Reflect Commits

If a completed counter increments before data is committed, a crash can cause metrics to report completion despite unpersisted side effects. Define the completion point according to contract.

## 25. Correlation Between Process, Thread, and Work Item

To trace a unit of work, maintain identifiers and relationships:

- Process instance ID, PID, and process start time.
- Thread ID or worker ID.
- Task/job/request/message ID.
- Trace ID and span ID.
- Attempt/generation/lease ID.
- Dependency operation ID if available.

### 25.1. Thread ID Is Not Work ID

One worker thread can process many requests over time. One request can traverse many threads. Using thread ID as a request identifier breaks correlation when tasks move across workers.

### 25.2. Context Propagation

Trace/request context must be propagated across queues, callbacks, futures, and process boundaries. Never assume thread-local context stays attached when a task switches threads.

### 25.3. Avoid Misattributing Logs After PID Reuse

Combine PID with process start time or instance ID to prevent merging logs from old and new processes.

### 25.4. Sampling and Privacy

Traces and stacks can contain paths, payloads, or sensitive info. Restrict captured data, access permissions, and retention duration.

## 26. Shutdown and Completion Progress

Controlled shutdown must handle processes, threads, and work items in order.

A conceptual flow:

~~~text
RUNNING
   |
   v
STOP ACCEPTING NEW WORK
   |
   v
MARK NOT READY
   |
   v
DRAIN QUEUES / ACTIVE WORK
   |
   +----> checkpoint or persist unfinished work
   |
   v
STOP WORKERS / CLOSE DEPENDENCIES
   |
   v
EXIT PROCESS
~~~

### 26.1. Stop Accepting

Stop accepting new work before closing dependencies so new requests do not start mid-shutdown.

### 26.2. Drain

Wait for in-flight work to finish within a bounded timeout. Work that cannot finish may need checkpointing, persisting, or returning to the queue.

### 26.3. Cancellation

Propagate cancellation to remaining work. Do not release buffers or handles while child operations still use them.

### 26.4. Shutdown Deadlines

Process supervisors typically enforce a shutdown grace period. The runtime must budget time for draining, flushing, closing, and exiting; if exceeded, the supervisor may force terminate.

### 26.5. Work State After a Crash

If a process dies mid-work, items may remain queued, leased, or running in storage. Recovery must evaluate expired leases, last checkpoints, and safe replayability.

## 27. Composite Example: Web Service with a Thread Pool

A web service has one process, one listener thread, a worker pool, and many requests.

### 27.1. Process State

The process exists and has not exited. It has uptime, a PID, memory, and handles.

### 27.2. Thread State

- The listener thread may be waiting on a socket.
- Some workers are running on CPU.
- Some workers are waiting on database connections.
- Some workers are runnable yet waiting for CPU.
- One worker may be blocked on a lock.

### 27.3. Work Progress

Each request has its own lifecycle: accepted, queued, running, waiting for database, response committed, or failed. A request may be handled by multiple workers or continuations.

### 27.4. Diagnosis

If the process is live yet request latency rises:

- Inspect readiness and dependency health.
- Inspect active/idle workers and queue age.
- Inspect runnable count and CPU ready/run queue.
- Inspect connection wait time and lock contention.
- Inspect completed throughput and request progress.

Simply restarting the process without identifying the bottleneck can lose state or drive retry storms onto remaining instances.

## 28. Composite Example: Background Job Processing Millions of Records

A job enters a queue, and a worker processes batches while saving checkpoints.

### 28.1. Process and Thread

The worker process may run for hours. Batch-processing threads may alternate between running and waiting while reading/writing storage.

### 28.2. Work Progress

The job stores:

- Job ID and attempt.
- Expected total records.
- Committed record count.
- Current checkpoint.
- Stage and last progress timestamp.
- Deadline and terminal state.

### 28.3. Detecting Stuck Jobs

If heartbeats continue while checkpoints remain unchanged for a long time, the job may be looping, retrying, or waiting on a dependency. If both heartbeats and process metrics stop, the worker may have died or paused.

### 28.4. Recovery

When a worker restarts, the system reads the checkpoint and resumes from a safe point. Idempotency or transactions are required to avoid duplicating work that committed before the checkpoint updated.

## 29. Common Misconceptions

**Misconception 1 — "Process running means the CPU is executing the program."**  
A process can exist while every thread is waiting or suspended.

**Misconception 2 — "A waiting thread is a broken thread."**  
Waiting on I/O, timers, or events is typically normal behavior.

**Misconception 3 — "Task pending means a thread is waiting."**  
A task may be stored by the runtime while the worker thread moves on to other work.

**Misconception 4 — "One process corresponds to one thread."**  
A process can contain many kernel threads, user-level threads, fibers, or tasks.

**Misconception 5 — "One thread handles only one request."**  
A worker can serve many requests over time; async tasks can move across workers.

**Misconception 6 — "Process uptime is progress."**  
Uptime only tells how long the process has existed, not whether work is finishing.

**Misconception 7 — "Steady heartbeats mean a job is healthy."**  
A worker can heartbeat without making progress; check checkpoints/counters and deadlines.

**Misconception 8 — "Missing heartbeat means the process is dead."**  
Host pauses, network partitions, or scheduler delays can delay heartbeats.

**Misconception 9 — "High CPU time means good progress."**  
CPU can be wasted on retries, spinning, or unproductive loops; compare against completed work.

**Misconception 10 — "One stack trace proves deadlock."**  
A stack trace is a snapshot; lock ownership, multiple snapshots, and wait graphs are needed to conclude deadlock.

**Misconception 11 — "A PID uniquely identifies one process forever."**  
PIDs can be reused; pair with start time or instance ID.

**Misconception 12 — "If the process dies, the job definitely fails."**  
Jobs can be durably persisted and resumed on another worker/process from a checkpoint.

## 30. Self-Check Knowledge Questions

### Scenario A: Process Live, Requests Unresponsive

The process still exists, yet all workers are waiting on database connections. Can liveness still pass? What should readiness reflect?

**Hint:** Liveness may still pass if the runtime remains operational; readiness should reflect the ability to accept requests per dependency and capacity policies.

### Scenario B: Task Waiting, Thread Doing Other Work

A task awaits a network response in an event loop. The kernel thread continues running other callbacks. Are the task state and thread state the same?

**Hint:** No. The task is pending/waiting in the runtime; the thread may be running or waiting on the event queue depending on the instant.

### Scenario C: Runnable Yet Not Executing

Many threads are runnable, the CPU run queue is long, and latency rises. What should be investigated?

**Hint:** CPU contention, quota/throttling, affinity, priority, and worker count; this is scheduler wait rather than necessarily I/O wait.

### Scenario D: Heartbeat Present, Progress Stalled

A job emits regular heartbeats, yet completed counts and checkpoints remain unchanged for a long time. Can we conclude the job is progressing?

**Hint:** Not yet. Heartbeats only prove activity signals; investigate wait reasons, retries, loops, and dependencies.

### Scenario E: Reappearing PID

An old log and a new log share the same PID but have different process start times. Are they the same process?

**Hint:** Not necessarily; PIDs can be reused. Use process instance identity.

### Scenario F: Background Job After a Crash

A worker process dies, yet a durable checkpoint remains. Is the job necessarily lost?

**Hint:** No. A new worker can recover from the checkpoint if commits and idempotency are properly designed.

### Scenario G: Many Threads Waiting

A server has hundreds of threads waiting on sockets. Is this necessarily an incident?

**Hint:** No. This can be normal I/O behavior. Check wait durations, queues, throughput, and deadlines.

### Scenario H: Shutdown

A process is requested to stop while a job is still writing data. Should file handles be closed immediately?

**Hint:** No. Drain/cancel per contract, wait for or persist work, and only then release resources.

## 31. Key Takeaways

**Process state, thread state, and work progress are three distinct state layers.** To know whether a runtime is healthy and work is progressing, observe all three.

- Process state describes process lifecycle; process existence does not prove useful work is being processed.
- Thread state describes scheduling: ready/runnable, running, waiting/blocked, suspended, or terminated; exact names depend on the platform.
- Kernel threads, user-level threads, fibers, coroutines, and tasks have distinct relationships; a waiting task does not necessarily tie up a thread.
- Work items have their own lifecycles such as queued, running, waiting, retrying, completed, failed, cancelled, or expired.
- Waiting can be normal; starvation, deadlock, livelock, and stuck work must be distinguished via wait reasons and progress history.
- State snapshots show point-in-time status; counters, checkpoints, and progress events show change over time.
- Heartbeats must be combined with checkpoints, throughput, and deadlines; steady heartbeats alone do not prove forward progress.
- CPU time, wall time, queue age, wait duration, stack samples, and completed throughput pinpoint where time is spent.
- Liveness, readiness, and progress health answer different operational questions.
- PIDs can be reused; use process start time or instance ID to correlate data.
- Shutdown must stop accepting work, drain/cancel, checkpoint or persist work, and then release resources.
- In asynchronous and distributed systems, work items can outlive the threads or processes that received them.

Runtime observability becomes meaningful when you can distinguish **who exists, who is scheduled, who is waiting, and how far work has actually progressed**. This is a general principle of program and software runtimes, independent of programming language.
