# Ready Queues, Wait Queues, and Work Selection

In a system with multiple threads or tasks, not every unit can run immediately at all times. Some units are waiting for a CPU or worker to be assigned; some are waiting for I/O, a timer, a lock, or another event; others have completed or been cancelled. The runtime needs to track those states and decide **which piece of work executes next**.

Two common structures are the **ready queue** and the **wait queue**. A ready queue holds units that are eligible to run but have not yet been selected. A wait queue holds units that temporarily cannot make progress because they are waiting for a condition. When the condition occurs, the unit is woken up and moved back to the ready state.

In the **RUNTIME_FUNDAMENTALS** module, this topic covers the runtime of programs and software in general, independent of any specific programming language. Ready queues and wait queues can appear in operating system schedulers, thread pools, task runtimes, event loops, or event-processing systems. Names and implementations differ, but the principles of state tracking and work selection are general.

## 1. Basic States of an Execution Unit

### 1.1. Why Are States Needed?

A scheduler cannot merely know whether an execution unit exists. It needs to know whether that unit:

- Is ready to run yet?
- Is currently occupying a CPU or worker?
- Is waiting on which condition?
- Can be woken up by which event?
- Has completed, been cancelled, or encountered an error?

A simple state model:

~~~text
                 create / submit
                       │
                       ▼
                     READY
                       │ selected
                       ▼
                    RUNNING
                   /   │    \
     wait on event /    │     \ finished
                 ▼      │      ▼
              WAITING   │   TERMINATED
                 │      │
       event occurs     │ preempted / yields CPU
                 │      │
                 └──────┴──────► READY
~~~

This diagram is a conceptual model. A runtime may add states such as Created, Suspended, CancelRequested, Blocked, TimedOut, or Failed. Some systems also distinguish between a unit waiting for a CPU and a unit waiting for a worker in a pool.

### 1.2. READY: Eligible to Run

A unit in the **READY** state has the data and conditions required to continue execution, but has not currently been allocated processing resources. For an OS thread, it may be waiting to be granted CPU time. For a runtime task, it may be waiting for a worker or an event loop to pick it up for execution.

READY does not mean the unit is running, nor does it mean it will run immediately. Wait time in the ready queue can increase if CPUs/workers are busy, if there is higher-priority work, or if the scheduling policy is unfair.

### 1.3. RUNNING: Currently Executing

A unit in the **RUNNING** state is being executed by a CPU or worker. On a single CPU core at a single point in time, typically only one OS thread can execute, whereas multi-core systems can run multiple threads in parallel. A worker thread can also run a task for a period of time and then switch to another task.

While running, a unit can:

- Finish its work.
- Voluntarily yield control or wait on an event.
- Be paused by the scheduler so another unit can run.
- Be requested to cancel or terminate due to an error.

### 1.4. WAITING/BLOCKED: Unable to Continue Yet

A unit in the **WAITING** or **BLOCKED** state is waiting for a condition that it cannot make happen immediately on its own. Examples:

- I/O completes or a socket becomes ready.
- A mutex is released.
- Data appears in a queue.
- A timer expires.
- A child task completes.
- A message or signal is delivered.

A waiting unit should not be repeatedly selected to run like a READY unit, because it does not yet have the conditions to make progress. When the appropriate event occurs, the runtime wakes it up and places it back into the ready queue.

### 1.5. TERMINATED: Finished

A unit that has completed, been cancelled, or ended due to an error is never placed back into the ready queue. The runtime must reclaim state and resources according to system rules, deliver the result or error to interested parties, and remove wait registrations that are no longer needed.

## 2. The Ready Queue

### 2.1. Role

The **ready queue** holds execution units that are ready but have not yet been picked by the scheduler. It is where the scheduler draws candidates for the next execution turn.

~~~text
Task A ──┐
Task B ──┼──► Ready queue ───► Scheduler selects ───► CPU / Worker
Task C ──┤
Task D ──┘
~~~

A ready queue can hold threads, tasks, processes, or work items depending on the scheduling layer. You should not assume all runtimes have a single queue. A system may use multiple queues per CPU, priority level, work type, or resource group.

### 2.2. When Is a Unit Placed into the Ready Queue?

Common cases:

- The unit is newly created or submitted and already eligible to run.
- A waiting unit is woken up by I/O, a timer, a message, or a condition.
- A unit is preempted after its quantum expires or is displaced by a higher-priority unit.
- A unit voluntarily yields the CPU while still having remaining work that can continue.
- A child task or dependency finishes, making the waiting task runnable.

When a unit transitions from WAITING to READY, it does not necessarily run right away. It simply becomes a candidate for the next selection.

### 2.3. Ready Queue and Worker Pools

In a thread pool, the ready queue usually holds work items or tasks waiting for a worker. An idle worker picks up a piece of work to execute. At the operating system layer, that worker thread itself may sit in the CPU scheduler's ready queue.

~~~text
Application runtime layer:
Work items ──► Task ready queue ──► Worker pool
                                      │
                                      ▼
Operating system layer:
                              Worker threads
                                      │
                                      ▼
                                CPU ready queue
                                      │
                                      ▼
                                     CPU
~~~

Thus, multiple scheduling layers can exist. If a task has been picked up by a worker but the worker thread has not been scheduled onto a CPU, the task does not actually make progress. When analyzing latency, you need to know which queue the unit is waiting in.

## 3. The Wait Queue

### 3.1. Role

A **wait queue** stores units waiting for a specific condition or event. Instead of continuously checking the condition in a busy loop (*busy waiting*), a unit can pause and be woken up when the condition changes.

~~~text
Execution unit
      │
      ▼
Condition satisfied?
   /          \
 Yes           No
 │              │
 ▼              ▼
READY/RUNNING  WAIT QUEUE
                  │
                  ▼
            Event occurs
                  │
                  ▼
             Wake unit
                  │
                  ▼
                READY
~~~

A wait queue is usually attached to a specific object or condition: a mutex, condition variable, semaphore, socket, timer, event, data queue, or child task.

### 3.2. Multiple Wait Queues May Exist

A program may have many different kinds of waiting conditions:

| Wait Queue | What Is the Unit Waiting For? | Wake-Up Event |
|---|---|---|
| I/O wait queue | Read/write completion or socket reaching an appropriate state | Completion or readiness notification |
| Mutex wait queue | A lock currently held by another thread | Owner releases the lock |
| Condition wait queue | A logical condition becoming true | Another thread sends a signal/broadcast |
| Timer queue | Scheduled timer time arriving | Clock reaches the deadline |
| Message/event queue | New message or event arriving | Producer sends data |
| Join/task wait queue | Another unit completing | Awaited task/thread finishes |

A unit can wait on multiple conditions using wait-any or wait-all mechanisms. The runtime must manage wake-ups, unregistration, and prevent a unit from being enqueued into the ready queue multiple times for the same wait.

### 3.3. Waiting Does Not Necessarily Occupy a Worker

With a synchronously blocked thread, that thread still exists and retains its execution state, but is not scheduled by the CPU to continue until the wait condition is resolved. If a thread pool has few workers and all of them block while waiting, other tasks may have no workers left to run.

With an asynchronous task or coroutine, the runtime can save the task state and return the worker to the pool. When I/O or an event completes, the task is placed into the ready queue to resume on any suitable worker.

This is a key difference between **blocking a thread** and **suspending a task**. Both approaches can represent a waiting state, yet their resource impacts differ.

## 4. From WAITING Back to READY: Wake-Up and State Transitions

### 4.1. The Wake-Up Event

When a wait condition occurs, the component managing the event or resource notifies the scheduler/runtime. The waiting unit is transitioned back to READY if it is still valid and has not been cancelled.

Example with I/O:

~~~text
Task reads data
      │
      ▼
Register wait on socket
      │
      ▼
WAITING ───────────────────────┐
                               │
Socket has data / I/O completes
                               │
                               ▼
                         Wake-up event
                               │
                               ▼
                             READY
                               │
                         Scheduler selects
                               │
                               ▼
                            RUNNING
~~~

Being woken up does not guarantee that the business condition is still true. For example, multiple threads may wait on the same mutex; when the mutex is released, one thread acquires the lock first, while the others may have to keep waiting.

### 4.2. Wake-Up and Re-Checking the Condition

A wake-up signal usually only means "re-check the condition." It does not necessarily transfer resource ownership or guarantee that the predicate remains true.

With condition variables, the safe pattern is usually to check the predicate in a loop under the same mutex:

~~~text
lock(mutex)
while condition_not_met:
    wait(condition, mutex)

perform_work
unlock(mutex)
~~~

The loop is necessary because **spurious wakeups** can occur, or another thread might acquire the resource before the newly woken thread resumes running.

### 4.3. Lost Wake-Up

A **lost wake-up** occurs when a signal is sent at a time that does not align properly with wait registration, causing the receiver to miss the event and potentially wait indefinitely.

A conceptual example:

1. Thread A checks the condition and sees no data is available.
2. Thread B adds data and sends a signal.
3. Thread A registers its wait only after the signal has already been sent.
4. If the protocol does not store the condition or signal state, A may sleep even though data is already present.

To avoid this, checking the predicate and transitioning to waiting must be coordinated atomically using a mutex/condition variable, a stateful event, a semaphore, or a wait API with an appropriate contract. You should not build a custom protocol relying solely on a stateless signal.

### 4.4. Thundering Herd

A **thundering herd** is a situation where a single event wakes up too many waiting units, yet only a few can make progress. The awakened units compete for a lock/resource and then most of them have to go back to sleep.

Mitigations can include:

- Waking only the number of workers needed.
- Using signal instead of broadcast when only one unit is needed.
- Distributing events per worker or per queue.
- Limiting the number of concurrent operations.
- Using accept/IO completion mechanisms designed for selective wake-up.

Broadcast is still necessary when every waiter must observe a change, such as when a shared condition has terminated. The wake-up policy must match the event semantics.

## 5. Scheduler and Dispatcher

### 5.1. Scheduler Selects, Dispatcher Transfers Control

The **scheduler** decides which unit should run next based on the ready queue and scheduling policy. The **dispatcher** carries out the transfer of execution control to the chosen unit, which may include:

- Saving the state of the running unit.
- Restoring the state of the chosen unit.
- Switching the stack or execution context.
- Updating state and time counters.
- Handing the CPU/worker over to the new unit.

A runtime may combine the scheduler and dispatcher into a single component, but conceptually they solve two different problems.

### 5.2. When Does the Scheduler Make a Selection?

**Scheduling points** can occur when:

- The current unit terminates.
- The current unit blocks or waits on an event.
- The current unit voluntarily yields control.
- The quantum expires.
- A higher-priority unit becomes READY.
- Load changes or a CPU becomes idle.

Not every runtime preempts at every point. Some runtimes use cooperative scheduling, where tasks must yield control at well-defined points.

### 5.3. Preemptive and Cooperative Scheduling

| Mechanism | How It Works | Trade-offs |
|---|---|---|
| **Preemptive** | The scheduler can pause a running unit to pick another | Better responsiveness to priority or quantum; requires concurrency management and context switches |
| **Cooperative** | The running unit voluntarily yields control or waits at cooperative points | Easier to control certain states; a task that fails to yield can slow down the entire runtime |

A system can combine both: the operating system preempts threads, while the runtime schedules tasks cooperatively on each worker.

## 6. Work Selection Policies

### 6.1. FIFO (First In, First Out)

FIFO picks the unit that entered the ready queue first. This policy is simple and predictable in ordering, but does not consider processing time or importance.

If a long job sits at the front, short jobs behind it may have to wait a long time. This is head-of-line blocking at the queue level.

### 6.2. Round-Robin

Round-robin gives each unit a slice of execution time (*time quantum*). When the quantum expires without the unit finishing or blocking, it is placed at the back of the queue so other units get a chance.

~~~text
Ready queue: [A, B, C]

Pick A ── quantum expires ──► [B, C, A]
Pick B ── quantum expires ──► [C, A, B]
Pick C ── finishes ─────────► [A, B]
~~~

A quantum that is too short increases context switches; one that is too long slows responsiveness for other units. Round-robin does not guarantee absolute fairness if jobs differ in priority, CPU affinity, or blocking behavior.

### 6.3. Priority Scheduling

The scheduler picks units with higher priority. Multiple ready queues can be used, one per priority level; the scheduler chooses from the highest-priority queue that still has work.

The advantage is that important work gets fast responses. The risk is **starvation** for low-priority work if high-priority work arrives continuously.

Systems may use priority aging, quotas, or time limits to ensure low-priority groups still get opportunities.

### 6.4. Shortest-Job-First and Shortest-Remaining-Time

These policies prioritize work with shorter expected processing times:

- **Shortest-job-first (SJF):** picks the job with the shortest estimated processing time among ready jobs.
- **Shortest-remaining-time-first (SRTF):** can preempt the running job if a newly arrived job has a shorter remaining time.

They can reduce average waiting time under certain assumptions, but processing time is usually only an estimate. Long jobs can be delayed indefinitely if short jobs keep arriving.

### 6.5. Deadline-Aware Scheduling

For work with completion deadlines, the scheduler can prioritize the earliest deadline or an urgency score computed from the deadline and remaining processing time.

Deadline-aware scheduling needs to know or estimate:

- Absolute deadline or remaining time.
- Expected processing time.
- Context-switch overhead and required resources.
- Consequences of missing the deadline.

Having a deadline does not guarantee the work will certainly complete on time. If total load exceeds system capacity, some deadlines can still be missed.

### 6.6. Multilevel Queue and Multilevel Feedback Queue

A scheduler can partition the ready queue into multiple groups by work type or priority level. A multilevel feedback queue also allows units to move between queues based on behavior, such as CPU time consumed or frequent blocking on I/O.

The goal is to balance fast responsiveness for interactive work with throughput for background work. Multi-level configurations must be tuned carefully to avoid starvation or priority oscillation.

### 6.7. Policy Comparison

| Policy | Selection Criterion | Strengths | Limitations |
|---|---|---|---|
| FIFO | Arrival order | Simple | Head-of-line blocking |
| Round-robin | Rotation by quantum | Shares CPU opportunity | Context switches, quantum requires tuning |
| Priority | Priority level | Fast response for important work | Starvation, priority inversion |
| SJF/SRTF | Estimated processing time | Can reduce average waiting time | Hard to estimate, long jobs can starve |
| Deadline-aware | Deadline/urgency | Suitable for time-bounded work | Deadlines may be infeasible under overload |
| Multilevel feedback | Groups and execution behavior | Adapts to diverse workloads | Complex policy, requires tuning |

There is no single best policy for every workload. Real-world systems often combine multiple criteria.

## 7. Fairness, Starvation, and Priority Inversion

### 7.1. Fairness

**Fairness** is the degree of equity in distributing execution opportunities among units or groups. Fairness does not necessarily mean every unit receives the exact same amount of CPU time; some units have different priorities or service requirements.

A scheduler needs to define how fairness is measured:

- CPU time.
- Number of jobs processed.
- Wait time in the ready queue.
- Resource share ratios between groups.
- Committed deadlines or service levels.

### 7.2. Starvation

**Starvation** occurs when a unit waits very long or indefinitely because other units are repeatedly chosen ahead of it.

For example, a priority ready queue continuously receives high-level work. If the scheduler always picks the highest level, low-priority work may never run.

Measures to reduce starvation:

- Aging: increasing priority with wait time.
- Quotas or reservations per group.
- Sharing service time across queues.
- Capping consecutive high-priority runs.
- Monitoring job age and alerting when thresholds are exceeded.

### 7.3. Priority Inversion

**Priority inversion** happens when a high-priority unit must wait for a resource held by a low-priority unit; meanwhile, a medium-priority unit can continuously occupy the CPU, preventing the low-priority unit from running to release the resource.

~~~text
Low priority: holds mutex M
High priority: needs M, so it is blocked
Medium priority: continuously selected to run

High priority is delayed by Medium
because Low never gets a chance to run and release M.
~~~

Some systems use priority inheritance or priority ceiling to temporarily adjust the resource owner's priority, giving it a chance to run and release the lock. The mechanism must fit the lock type and scheduler.

## 8. Multiple CPUs, Multiple Ready Queues, and Load Balancing

### 8.1. Global Ready Queue

A system can use a shared queue across multiple CPUs. An idle CPU takes the next unit from that queue.

The advantage is relatively flexible distribution of work to idle CPUs. The disadvantage is that multiple CPUs can contend on the same queue structure, creating synchronization costs and cache contention.

### 8.2. Per-CPU Ready Queues

Another approach is giving each CPU its own ready queue. The scheduler prefers running units from the local queue to improve locality and reduce contention.

~~~text
Ready queue CPU 0 ──► CPU 0
Ready queue CPU 1 ──► CPU 1
Ready queue CPU 2 ──► CPU 2

When load is skewed:
An idle CPU can pull work from another queue
according to a load-balancing policy.
~~~

This design requires load balancing because one CPU can become overloaded while another sits idle. Migrating units between CPUs also has costs: warm caches may be lost, and local data and affinity may be affected.

### 8.3. Work Stealing

In some task runtimes, each worker has a local queue. An idle worker can take (*steal*) work from another worker's queue.

~~~text
Worker A: [Task 1, Task 2, Task 3]
Worker B: []
Worker C: [Task 4]

Worker B is idle
    │
    └── steals a task from Worker A

Worker A: [Task 1, Task 2]
Worker B: [Task 3]
Worker C: [Task 4]
~~~

Work stealing helps balance load when work can be subdivided and is not tightly bound to a specific worker. However, it requires handling queue synchronization, migration costs, and tasks that have affinity or local resources.

### 8.4. CPU Affinity

A unit may be preferred or forced to run on a specific set of CPUs due to cache locality, devices, NUMA, or system requirements. This is **CPU affinity**.

Affinity can improve locality but restricts load-balancing freedom. If the CPUs permitted to run a unit are busy, that unit may wait a long time even when other CPUs are idle.

## 9. Scheduling in Event Loops and Asynchronous Runtimes

### 9.1. Event Loop Selects Events and Tasks

An event loop usually waits for events from I/O, timers, or message sources. When an event arrives, it places the corresponding callback or task onto a ready list and executes it according to the runtime's policy.

~~~text
              Event sources
       ┌────────┼─────────┐
       ▼        ▼         ▼
      I/O      Timer    Message
       └────────┼─────────┘
                ▼
          Event notification
                │
                ▼
          Ready task queue
                │
                ▼
             Event loop
                │
                ▼
         Run callback/task
~~~

A callback that runs for too long can block the event loop, preventing other callbacks—even though they are READY—from being executed. Therefore, long jobs usually need to be chunked or offloaded to a worker pool.

### 9.2. Readiness and Completion

Two common I/O models:

- **Readiness notification:** signals that an operation can be performed without blocking, e.g., a socket has data to read. The task wakes up and performs the I/O itself.
- **Completion notification:** the application submits an I/O operation, and is then notified when the operation completes. The runtime receives the result and transitions the continuation/task back to READY.

Readiness says the I/O condition is ready; completion says the operation has finished. Confusing the two models can lead to incorrect data handling or wait registration.

### 9.3. Task Suspension and Resumption

An asynchronous task can suspend while waiting for I/O without holding a worker thread blocked. The runtime saves the necessary state, registers the event, and returns the worker to the pool. When the event completes, the task is placed into the ready queue to resume.

The task may resume on a different worker. Therefore, you should not assume thread-local data or worker-bound state will automatically follow the task unless the runtime guarantees it.

## 10. Timer Queues, Timeouts, and Deadlines

### 10.1. Timer Queue

A unit may wait until a specific point in time. The runtime manages timers using a structure such as a min-heap, timer wheel, or deadline-ordered queue. When a timer expires, the unit is woken up and moved back to READY.

~~~text
Timer queue (earliest expiration at the front)
  T1: 10:05:01
  T2: 10:05:03
  T3: 10:05:08
          │
          ▼
      Clock reaches deadline
          │
          ▼
      Wake T1 -> READY
~~~

Timer expiration only means the unit is eligible to be woken up. If CPUs or workers are busy, actual execution time may occur later than the deadline.

### 10.2. Timeout

A timeout bounds how long a unit waits for a condition. When the duration expires, the runtime can wake the unit with a timeout result so it can decide whether to continue, retry, or cancel the operation.

A timeout does not automatically stop an I/O operation or external work if the API does not support cancellation. The system must distinguish between:

- The caller's wait time has expired.
- The background operation was actually cancelled.
- The background operation continues running, though the caller is no longer waiting for its result.

### 10.3. Deadline and Execution Start Time

A task may become READY before its deadline yet only be selected by the scheduler after the deadline. Therefore, it helps to distinguish:

- **Release time:** when the job becomes eligible/ready.
- **Ready time:** when it is placed into the ready queue.
- **Start time:** when execution actually begins.
- **Completion time:** when it finishes.
- **Deadline:** the target completion time.

These milestones help measure wait time, processing time, and deadline overrun.

## 11. Cancelling Work While Waiting or Ready

A task can be cancelled while in READY or WAITING:

- If READY, the runtime must remove it from the queue or mark it for the scheduler to skip.
- If WAITING, the runtime must unregister the event or wake the waiter with a cancelled status.
- If RUNNING, cancellation typically requires a cooperative mechanism or safe checkpoint.

Queue removal must avoid races between cancellation and wake-up. If an event fires at the same time as a cancellation request, the runtime must ensure the task is not run twice or left in an unrecoverable state.

~~~text
WAITING ── event ──► READY ── scheduler ──► RUNNING
   │                   ▲
   │ cancel            │ cancel before running
   ▼                   ▼
CANCELLED           CANCELLED
~~~

A cancelled task should not be placed back into the ready queue by a stale event. Generation counters, tokens, or synchronization state can be used to distinguish an old wait from a new wait.

## 12. Common Issues When Organizing Ready/Wait Queues

| Issue | Symptom | Cause or Mitigation |
|---|---|---|
| Ready queue grows continuously | Work waits long despite being ready | Arrival rate exceeds CPU/worker capacity; apply backpressure or controlled capacity increase |
| Wait queue does not drain | Many units stay blocked for a long time | Resource not released, event never arrives, or lost wake-up |
| Starvation | Some units are never selected | Unfair priority; use aging/quotas |
| Thundering herd | Many waiters wake up yet few make progress | Overly broad wake-up; use signal or selective wake-up |
| Lost wake-up | Unit waits forever even though the condition occurred | Condition check and wait registration are not coordinated atomically |
| Worker pool exhaustion | New tasks do not run despite many queued tasks | Workers synchronously blocked or holding resources too long |
| Queue contention | Enqueue/dequeue overhead rises across many CPUs | Shared queue contention; consider local queues or batching |
| Duplicate wake-up | A task is made READY multiple times | Multiple events wake the same task; enforce stateful/idempotent transitions |
| Timeout yet operation still runs | Caller stopped waiting but I/O has not stopped | Timeout does not equal cancellation; provide cancel API or handle late results |
| Deadline miss | Work starts or finishes too late | Excessive load, poor estimation, long queue wait, or unsuitable priority |

## 13. Observing and Measuring the Scheduler

To understand where work is waiting, measure these metrics:

| Metric | Meaning |
|---|---|
| Ready queue depth | Number of units ready to run but not yet selected |
| Wait queue depth | Number of units waiting broken down by event type |
| Ready wait time | Time from READY to RUNNING |
| Blocked duration | Time spent in WAITING/BLOCKED state |
| Wake-up latency | Time from the event occurring until the unit is woken up |
| Dispatch latency | Time from being selected until actually running |
| CPU/worker utilization | Utilization level of processing resources |
| Context switch rate | Frequency of switching between execution units |
| Preemption count | Number of times units were paused by the scheduler |
| Starvation/aging events | Number of units exceeding wait thresholds or receiving priority boosts |
| Deadline miss rate | Percentage of jobs missing their deadlines |

Do not look at queue depth alone. A long ready queue may signal CPU scarcity, whereas a long wait queue may signal slow I/O or lock contention. A short queue also does not prove the system is responsive if workers are stuck or events fail to wake tasks properly.

### 13.1. Latency Breakdown of a Job

The time from when a job is created until completion can be broken down as:

\[
T_{total} = T_{queue} + T_{run} + T_{wait} + T_{resume/dispatch}
\]

This is a conceptual breakdown; a job may alternate through multiple run and wait phases, so actual measurements must sum the respective intervals without double-counting.

If latency is high, determine which part dominates:

- Ready queue wait: insufficient processing capacity or work-selection policy.
- Wait duration: I/O, lock, or external event dependencies.
- Run time: algorithm or CPU-heavy work.
- Wake-up/dispatch: runtime, scheduler, or context-switch overhead.

## 14. End-to-End Example: A Service Receiving Requests and Waiting on I/O

Suppose a service uses a worker pool to receive requests, read data from an external service, process the result, and return a response.

~~~text
New request
    │
    ▼
Task created
    │
    ▼
READY queue
    │
    ▼
Worker picks task
    │
    ▼
RUNNING: send I/O request
    │
    ▼
WAITING: wait for I/O completion
    │
    ▼
I/O completes, task woken up
    │
    ▼
READY queue
    │
    ▼
Worker picks task again
    │
    ▼
RUNNING: process data
    │
    ▼
TERMINATED: return result
~~~

### 14.1. Using Synchronous Blocking Threads

A worker thread may block while waiting for I/O. During that time, it cannot process other tasks. If all workers block, the ready queue can grow even when the CPU is idle.

### 14.2. Using Asynchronous Tasks

A task can transition to WAITING and yield the worker immediately upon issuing I/O. The worker returns to the pool to handle other tasks. When the completion arrives, the original task returns to READY.

### 14.3. Scheduling Decisions Needed

- Bound the number of tasks waiting on I/O to avoid accumulating excessive pending state.
- Choose FIFO, priority, or deadline policy depending on service requirements.
- Configure timeouts and cancellation rules.
- Ensure late completions do not wake already-cancelled tasks.
- Track ready wait, I/O wait, and processing time separately.

This example illustrates how a task can cycle through READY, RUNNING, and WAITING multiple times before finishing. The scheduler only selects from units currently eligible to run.

## 15. Design Principles for Queues and Work Selection

1. **Separate ready state from waiting state.** A unit waiting for an event should not occupy a spot in the ready queue as if it could run.
2. **Define wake-up conditions clearly.** Every wait queue must know which event makes its waiters READY.
3. **Re-check the predicate after wake-up.** Being woken up does not mean the resource necessarily belongs to that unit.
4. **Choose policies to match goals.** FIFO, round-robin, priority, deadline, and feedback queues have distinct trade-offs.
5. **Ensure appropriate fairness.** Use aging, quotas, or priority bounds to prevent starvation.
6. **Manage preemption and cooperative yields.** Ensure a long-running unit does not starve other units.
7. **Balance load while preserving locality.** Local queues and work stealing can help, but migration costs must be measured.
8. **Handle races between wake-up, timeout, and cancellation.** A unit must make a valid transition for a single wait exactly once.
9. **Enforce resource bounds.** Unbounded queues can cause memory usage and latency to grow uncontrollably.
10. **Measure each phase.** Separate queue wait, blocked duration, run time, and dispatch latency to pinpoint the true bottleneck.

## 16. Self-Check Questions

**Question 1.** Which units does the ready queue hold?

**Answer:** Units that are eligible to run but have not yet been selected by the scheduler or granted a CPU/worker.

**Question 2.** How does a wait queue differ from a ready queue?

**Answer:** A wait queue holds units waiting for a condition or event; a ready queue holds units that can run immediately when selected.

**Question 3.** Does a woken task run immediately?

**Answer:** No. It usually transitions to READY and waits for the scheduler to select it.

**Question 4.** Why do condition waits typically check the predicate inside a loop?

**Answer:** Because spurious wakeups can occur or another unit may acquire the resource first. A wake-up signal only asks the waiter to re-check the condition.

**Question 5.** What is a lost wake-up?

**Answer:** A situation where a receiver misses a signal because the condition check and wait registration were not properly coordinated, potentially causing it to wait even though the condition has already occurred.

**Question 6.** How do the scheduler and dispatcher differ?

**Answer:** The scheduler chooses which unit should run; the dispatcher performs the context switch and transfers execution control to that unit.

**Question 7.** How do preemptive and cooperative scheduling differ?

**Answer:** Preemptive scheduling allows the scheduler to pause a running unit; cooperative scheduling requires the unit to voluntarily yield or wait at cooperative points.

**Question 8.** How does starvation differ from priority inversion?

**Answer:** Starvation is waiting excessively because a unit is continually passed over; priority inversion is a high-priority unit being blocked on a resource held by a low-priority unit while a medium-priority unit can prevent the low-priority unit from releasing the resource.

**Question 9.** Leaving TLB or cache aside, what problem does work stealing solve in a task scheduler?

**Answer:** Idle workers pull tasks from other workers' queues to balance load when work distribution becomes skewed.

**Question 10.** Why does a timeout not necessarily mean the background operation was cancelled?

**Answer:** A timeout may only end the caller's wait. The underlying I/O or background job requires a dedicated cancellation mechanism to actually stop.

## 17. Key Mental Summary

The **ready queue** holds units ready to run; the **wait queue** holds units waiting for an event or condition. When an event occurs, the runtime wakes the waiter and moves it back to READY. The scheduler selects the next unit using policies such as FIFO, round-robin, priority, deadline, or feedback queues; the dispatcher performs the transfer of execution control.

Scheduler design must balance responsiveness, throughput, fairness, deadlines, and locality. You must avoid starvation, lost wake-ups, thundering herds, queue contention, and races between wake-up and cancellation. In an asynchronous runtime, tasks can wait without holding a worker; in a synchronous blocking model, a waiting thread still occupies an execution unit.

To diagnose latency accurately, you must know whether work is sitting in the ready queue, wait queue, or actively running, while measuring wait time, processing time, and wake-up latency. This is the foundation for understanding how runtimes for programs and software in general organize queues and select work.
