# Time Slices, Yielding, and Context Switching

## 1. Why Must the CPU Be Time-Shared?

A computer can run many programs and many execution threads while the number of CPU cores is finite. If one thread monopolizes a CPU continuously until it finishes on its own, other threads may have to wait a very long time—even when they need to respond quickly to a user or handle a critical event. Consequently, the operating system needs a **scheduler** to decide which thread runs, for how long, and when CPU control switches to another thread.

A common way to share the CPU is to grant the running thread an interval called a **time slice** or **quantum**. When the allocated interval expires, the scheduler can pause that thread and choose another thread. Besides quantum expiration, a thread can also voluntarily give up the CPU using `yield`, or be preempted when a higher-priority thread becomes ready.

This lesson belongs to the **Scheduling** chapter of the **RUNTIME_FUNDAMENTALS** module, examining the runtime of programs and software in general, independent of programming language. The focus is time slicing, voluntary yielding, preemption, when context switches occur, and trade-offs among fairness, responsiveness, throughput, and scheduler overhead.

| Term | Meaning |
|---|---|
| **Scheduler** | Component that decides which thread is granted the CPU |
| **Time slice / quantum** | Amount of CPU time allocated to a thread under a scheduling policy |
| **Yield** | A thread voluntarily giving up its execution turn to the scheduler |
| **Preemption** | The OS pausing a running thread to grant the CPU to another thread |
| **Run queue** | Structure holding threads ready to run on a CPU or group of CPUs |
| **Context switch** | Switching the CPU from one thread to another, saving and restoring required state |
| **Scheduling latency** | Time a thread waits from becoming ready until actually running |
| **Starvation** | A thread continually failing to receive enough CPU time to make progress |
| **Priority inversion** | A high-priority thread delayed by a low-priority thread via a shared resource/lock |

In many modern operating systems, the kernel schedules **OS threads**. A runtime may have its own scheduler for tasks/coroutines, yet the runtime's worker OS threads are still scheduled by the kernel. This lesson primarily describes the operating system scheduler and connects it to runtime-managed tasks later on.

## 2. Which Thread States Can Be Selected by the Scheduler?

Schedulers typically distinguish basic states:

- **Running:** currently using a CPU on a core.
- **Ready/Runnable:** ready to run, not waiting on I/O or events, but not yet granted a CPU.
- **Waiting/Blocked:** waiting on I/O, a lock, timer, event, or other condition.
- **Terminated:** finished and no longer scheduled.

~~~mermaid
stateDiagram-v2
    [*] --> Ready: Thread created / woken up
    Ready --> Running: Scheduler dispatch
    Running --> Ready: Quantum expired / preempted / yield
    Running --> Waiting: Block on I/O / lock / event
    Waiting --> Ready: Wait condition satisfied
    Running --> Terminated: Thread finishes
    Terminated --> [*]
~~~

This diagram is a conceptual model. Exact state names, intermediate states, and how the kernel manages run queues differ across operating systems. The key point is that **a waiting thread does not compete for the CPU like a runnable thread**. When I/O completes, the thread can transition from waiting to ready and await scheduler selection.

## 3. What Is a Time Slice (Quantum)?

### 3.1. Concept

A **time slice** is the amount of CPU time the scheduler intends to grant a thread before re-evaluating CPU distribution. In a simple Round Robin model, runnable threads take turns receiving a quantum. When a thread uses up its quantum without finishing, it is placed at the back of the ready queue and the next thread runs.

For example, assuming a hypothetical 10 ms quantum:

~~~text
Core 0:
0 ms       10 ms      20 ms      30 ms      40 ms
| Thread A | Thread B | Thread C | Thread A |
~~~

This illustrates Round Robin on a single core with threads that stay runnable. Real operating systems may vary quanta by priority, workload type, scheduler policy, or thread state; not every thread receives the same fixed slice.

### 3.2. A Quantum Is Not a Thread Lifetime Limit

Quantum expiration does not mean the thread terminates. The thread usually only loses its running turn temporarily, retaining its state so it can resume when chosen again by the scheduler. A thread can run across many quanta before finishing.

### 3.3. Quantum and CPU Time

A quantum generally refers to allocated time on the CPU, not wall-clock time that the thread has existed. If a thread blocks before its quantum expires, it yields the CPU early; time spent waiting on I/O is not counted as CPU time executed by the thread.

## 4. Round Robin: Rotating CPU Shares

### 4.1. Principle

Round Robin (RR) is a simple scheduling model:

1. Runnable threads sit in a queue.
2. The scheduler selects the thread at the front of the queue.
3. The thread runs for at most one quantum.
4. If the thread has not finished and remains runnable, it is placed at the back of the queue.
5. The scheduler selects the next thread.

~~~mermaid
flowchart TD
    A["Run queue: A, B, C"] --> B["Run A for at most one quantum"]
    B --> C{"Did A finish or block?"}
    C -->|"Yes"| D["Do not append A to back of queue"]
    C -->|"No"| E["Append A to back of queue"]
    D --> F["Select next runnable thread"]
    E --> F
    F --> G["Repeat"]
~~~

RR is easy to understand and can provide relatively even CPU opportunities for threads of the same priority. However, it does not automatically address every requirement: high-priority threads, deadlines, affinity, multiple cores, and blocking I/O require additional policies.

### 4.2. Three-Thread Example

Suppose there are three CPU-bound threads A, B, and C, and a 4 ms quantum. None of the threads block or finish during the illustrated interval:

| Time Interval | Running Thread |
|---|---|
| 0–4 ms | A |
| 4–8 ms | B |
| 8–12 ms | C |
| 12–16 ms | A |
| 16–20 ms | B |
| 20–24 ms | C |

Each thread returns to the CPU after the other threads have had their turns. As the number of runnable threads grows, wait time until the next turn also increases.

### 4.3. RR Does Not Mean Real Schedulers Have Only One Queue

Modern schedulers can maintain multiple run queues per core, priority class, or workload group, along with load balancing and affinity mechanisms. Round Robin is typically used to explain time-sharing principles rather than as a complete description of every kernel.

## 5. Choosing a Quantum: Both Too Short and Too Long Have Trade-Offs

### 5.1. Quantum Too Short

If the quantum is very short:

- Threads get opportunities to run again more frequently.
- Responsiveness of certain interactive workloads may improve.
- The scheduler has more opportunities to redistribute CPU time when new threads become ready.
- However, preemptions/context switches can increase.
- The kernel spends more time updating state and running the scheduler.
- Cache locality can degrade as threads take rapid turns on a core.

### 5.2. Quantum Too Long

If the quantum is very long:

- Fewer switches occur for continuously runnable threads.
- Scheduler/context-switch overhead can decrease.
- CPU-bound threads can run for a long time before releasing the CPU.
- Interactive or newly awakened threads may have to wait longer.
- Response latency and tail latency can increase.

### 5.3. Trade-Off Table

| Quantum | Typical Benefits | Typical Risks |
|---|---|---|
| Very short | Frequent run opportunities, potentially faster response | Frequent preemptions, overhead, and cache disruption |
| Moderate | Balances responsiveness and scheduling cost | Must fit workload and scheduler |
| Very long | Fewer switches, suited for some batch workloads | Other threads wait longer, poor interactivity |

No single quantum is optimal for every machine and workload. Schedulers can use dynamic policies instead of a fixed constant.

## 6. Yield: A Thread Voluntarily Relinquishes the CPU

### 6.1. What Is Yield?

**Yield** is the action of a thread voluntarily signaling that it is willing to give up its execution turn. The thread remains runnable, yet the scheduler is given the opportunity to pick another thread.

~~~text
Thread A:
    process part of the work
    yield()
    resume when selected again by the scheduler
~~~

Wait—look at line 159 in VI `scheduling-004.md`: it's `~~~` at start and `~~~` at end, no nested backticks! Let's make sure we NEVER accidentally put ``` inside `~~~`. Let's continue cleanly.

Yield can be helpful when a thread performs chunked work, wants to give other threads a chance to run, or operates under cooperative scheduling. However, yielding does not guarantee that any specific thread will run next.

### 6.2. Yield vs. Block

| Action | State After Action | Meaning |
|---|---|---|
| **Yield** | Usually still ready/runnable | Voluntarily gives up CPU opportunity |
| **Sleep** | Waiting for a duration | Not ready to run until timer expires or woken per API |
| **Wait/block** | Waiting | Waiting on a condition such as I/O, lock, or event |
| **Return/exit** | Terminated | Thread terminates |

Yielding does not mean the thread is waiting on an event. The thread may be selected again immediately by the scheduler if no other suitable runnable thread exists.

### 6.3. Yield Is Not a Replacement for Synchronization

Inserting `yield()` between two operations does not guarantee another thread sees the data, does not establish a happens-before relationship, and does not make operations atomic. When synchronization is needed, you must use locks, atomic operations, condition variables, or appropriate primitives.

## 7. Preemption: The OS Actively Reclaims the CPU

### 7.1. What Is Preemption?

**Preemption** occurs when the kernel pauses a running thread even though that thread has not voluntarily yielded or blocked. The scheduler may pick another thread because:

- The current thread's quantum has expired.
- A higher-priority thread just became runnable.
- The scheduling policy requires switching to another thread.
- The kernel needs to rebalance work across cores.
- A deadline or real-time condition requires adjusting the run schedule.

Preemption prevents a CPU-bound thread from monopolizing a core indefinitely under typical preemptive scheduling models.

### 7.2. Timer Interrupts and Scheduler Evaluation Points

A common mechanism for the kernel to track elapsed time is a timer interrupt or clock event. When a timer event fires, the CPU enters the kernel; the kernel can update timekeeping, check the quantum, and decide whether rescheduling is required.

Do not picture every OS interrupting the CPU at an identical fixed heartbeat. Many systems use **tickless scheduling**, high-resolution timers, or reschedule only when events require it. Preemption can also be triggered by a newly woken high-priority thread, not solely by a periodic timer tick.

### 7.3. Preemption Does Not Always Produce a Context Switch

The kernel can check the scheduler and decide to keep running the current thread if no more suitable thread is available. Conversely, when a thread is preempted and a different thread is selected, the system must switch execution context.

Therefore:

- **Preemption** is the decision to revoke execution control from the current thread.
- **Rescheduling** is the decision to select the next thread.
- **Context switch** is the operation of switching from one thread to another when that decision is carried out.

These three concepts frequently occur together, yet they are not synonymous.

## 8. Voluntary and Involuntary Context Switches

A context switch can occur after a thread voluntarily releases the CPU or is preempted by the kernel:

| Type | Typical Causes | Previous Thread State |
|---|---|---|
| **Voluntary switch** | Yield, blocking on I/O, waiting on lock/event | May remain ready after yield, or waiting after block |
| **Involuntary switch** | Quantum expiration, higher-priority thread, scheduler preemption | Usually returns to ready if still runnable |

A system call or interrupt does not automatically mean a context switch. The kernel may finish handling it and return to the same thread. Only when the scheduler picks a different thread does a context switch between threads take place.

### 8.1. Cost of a Context Switch

When switching threads, the system may have to:

- Save and restore PC/IP, SP, registers, and architectural state.
- Update scheduler state and run queues.
- Switch address-space context if the new thread belongs to a different process.
- Suffer cache/TLB locality effects when the new thread runs.

Costs vary by architecture, kernel, switch type, and workload. Switching between two threads of the same process usually does not require switching address spaces; switching between two processes may require additional mapping management.

## 9. How Does the Scheduler Decide Which Thread Runs?

Schedulers typically weigh multiple factors:

- **Priority:** relative priority level.
- **Fairness:** sharing CPU time according to policy across threads/groups.
- **Runnable state:** whether the thread is genuinely ready.
- **CPU affinity:** which cores the thread is permitted to run on.
- **Scheduling class/policy:** normal, batch, interactive, real-time, or custom policies.
- **Deadline/period:** for time-constrained workloads.
- **Load balancing:** distributing threads across cores.

There is no single simple algorithm for all threads. An OS can employ multiple scheduler classes; real-time threads and normal threads can be governed by very different rules.

### 9.1. Priority Scheduling

In priority scheduling, higher-priority threads can be picked ahead of lower-priority threads. This is useful when certain work needs fast responses or has explicit timing requirements.

However, if high-priority threads stay continuously runnable, low-priority threads can suffer starvation. Some schedulers use aging, dynamic priority, or fairness policies to mitigate this risk.

### 9.2. Dynamic Priority and Fairness

A scheduler can adjust effective priority based on behavior:

- Threads that frequently wait on I/O may be favored to respond quickly upon waking.
- CPU-bound threads may be adjusted to share the CPU fairly.
- Workload groups may receive dedicated quotas or weights.
- Long-running threads may have their selection order adjusted.

These policies are OS-dependent; you should not assume a thread always keeps the same effective priority at all times.

## 10. Fairness, Starvation, and Response Time

### 10.1. Fairness

**Fairness** is how well the scheduler distributes CPU opportunities according to its defined policy. Fairness does not necessarily mean every thread gets the exact same number of milliseconds. The scheduler can consider weights, priorities, quotas, deadlines, or user groups.

For instance, if two groups are configured with a 2:1 weight ratio, the first group may receive a larger CPU share than the second when both stay runnable. That can be fair by policy, even though not split equally.

### 10.2. Starvation

**Starvation** occurs when a thread continually fails to receive enough CPU time to make progress. Possible causes:

- Low-priority threads are perpetually preempted by high-priority threads.
- A workload group exhausts its quota.
- The scheduler or application creates unfair queues.
- A thread is stuck behind a dependency/lock chain preventing it from returning to runnable.

Starvation differs from a blocked thread: a blocked thread is waiting on a condition; a starved thread can be runnable yet denied CPU time for too long.

### 10.3. Response Time and Scheduling Latency

- **Response time:** time from when a request/job arrives until a response is produced per workload definition.
- **Scheduling latency:** time from when a thread becomes runnable until it actually runs.
- **Waiting time:** total time a thread spends waiting for the CPU within a measurement window or over a job's lifetime, per statistical definition.
- **Turnaround time:** time from when work is received until completion.

An application can have good CPU throughput yet poor response time if interactive threads wait in long run queues. Therefore, do not look solely at CPU utilization or context switch counts.

## 11. Priority Inversion: When a High-Priority Thread Waits on a Low-Priority Thread

### 11.1. Scenario

Suppose:

- Thread L has low priority and holds a mutex.
- Thread H has high priority, needs that mutex, and blocks.
- Thread M has medium priority, does not need the mutex, and remains runnable.

If the scheduler keeps running M, L never gets a chance to run and release the mutex; H continues waiting despite having the highest priority. This is **priority inversion**.

~~~mermaid
sequenceDiagram
    participant L as Low priority
    participant M as Medium priority
    participant H as High priority
    L->>L: Lock mutex
    H->>H: Needs mutex, blocked
    M->>M: Runnable, gets CPU
    Note over L,H: H waits for L to release mutex, but L cannot run
    L->>L: Runs again, unlocks
    H->>H: Woken up and continues
~~~

### 11.2. Priority Inheritance

One mitigation is **priority inheritance**: when H blocks on a mutex held by L, the system temporarily raises L's effective priority enough for it to run and release the mutex. After releasing the lock, L's priority is restored according to scheduler rules.

Another technique is **priority ceiling**, which associates a ceiling priority with a resource to prevent certain inversion scenarios. These mechanisms are common in real-time systems or mutexes with suitable protocols; not every lock/API supports them.

### 11.3. Reducing Inversion Risk

- Keep critical sections short.
- Avoid performing I/O or slow operations while holding a mutex.
- Use priority-inheritance mutexes if the workload requires it and the OS supports it.
- Design a clear lock ordering.
- Measure lock wait times and scheduling delays.

## 12. How CPU-Bound and I/O-Bound Threads Affect Scheduling

### 12.1. CPU-Bound Threads

CPU-bound threads typically perform continuous computation and rarely block. If there are more CPU-bound threads than available cores, they must rotate or share CPU time via the scheduler. Quanta and preemption determine how frequently they swap turns.

### 12.2. I/O-Bound Threads

I/O-bound threads typically alternate short execution bursts with waiting periods. When invoking blocking I/O, they transition to waiting, yielding the CPU before their quantum expires. When I/O completes, they return to ready.

Schedulers may prioritize newly awakened threads to reduce response time, though exact policies depend on the OS.

### 12.3. Comparison

| Characteristic | CPU-Bound | I/O-Bound |
|---|---|---|
| Execution pattern | Uses CPU continuously | Runs briefly, then waits on I/O/events |
| Releasing CPU | Usually via quantum/preemption or completion | Usually via block/yield |
| Quantum impact | Governs CPU turn-sharing granularity | May block before quantum expires |
| Common bottlenecks | CPU/cores, cache, computation | Storage, network, locks, or event waits |
| Typical optimizations | Worker count, parallelism, locality | Async I/O, pools, queueing, and latency |

A real-world workload can be CPU-bound in some stages and I/O-bound in others. Do not pick quanta or thread counts based purely on a broad label for the application.

## 13. Multi-Core Scheduling

On multi-core systems, multiple threads can run genuinely simultaneously. The scheduler must decide not only **which thread runs next**, but also **which thread runs on which core**.

### 13.1. Per-CPU Run Queues

Some schedulers maintain a separate run queue per CPU/core. This reduces contention when multiple cores update queues simultaneously, though load can become unevenly distributed. The kernel can perform load balancing or work migration.

### 13.2. CPU Affinity

**CPU affinity** restricts a thread to a subset of cores. It can improve cache locality or meet hardware constraints, yet if affinity is too tight, one core can be overloaded while another sits idle.

### 13.3. Migration and Locality

When a thread moves from one core to another, some cache locality may be lost. Data cached on the old core may no longer be close to the new core; the thread may also incur NUMA costs if memory resides on a different node.

A load-balancing scheduler must trade off between:

- Moving threads to idle cores to raise utilization.
- Keeping threads near warm caches and previously used data.
- Respecting affinity and NUMA topology.
- Avoiding overly frequent migrations.

## 14. Runtime Schedulers and Kernel Schedulers

In some runtimes, applications create tasks/coroutines/fibers that are lighter than OS threads. The runtime may have its own scheduler to pick tasks to run on a pool of worker OS threads.

~~~mermaid
flowchart TD
    A["Task / coroutine ready"] --> B["Runtime scheduler"]
    B --> C["Worker OS thread"]
    C --> D["Kernel scheduler"]
    D --> E["CPU core"]
    E --> D
    D --> C
    C --> B
~~~

The two scheduler layers have distinct responsibilities:

- **Runtime scheduler:** decides which task runs on which worker, and handles await/yield, timers, and events per the runtime model.
- **Kernel scheduler:** decides which OS thread runs on which core.

A task may be ready in a runtime queue while its worker thread has not yet been granted a CPU by the kernel. Conversely, a worker thread may be running yet have no ready tasks and have to wait for an event.

### 14.1. Cooperative Scheduling in the Runtime

Some runtimes only switch tasks at yield/await points or when a task calls a suspendable API. If a task runs CPU-bound work too long without yielding, other tasks on the same worker can be delayed.

### 14.2. OS Preemption Does Not Automatically Preempt Tasks

The kernel can preempt a worker OS thread, but if the worker is executing a task, that task simply pauses along with the worker and resumes later. The kernel does not necessarily know task boundaries or switch to another task inside the runtime. To preempt at the task level, the runtime needs its own mechanism.

This explains why a cooperative runtime can still be preempted by the kernel at the OS thread level, yet a long task can continue occupying a worker each time that worker gets the CPU back.

## 15. Example Timeline Combining Quantum, Yield, and Preemption

Suppose a single core has three threads:

- A: CPU-bound, normal priority.
- B: request handler, normal priority.
- H: high-priority thread, initially waiting on I/O.

Illustrative quantum is 5 ms:

~~~text
0 ms       5 ms       8 ms       10 ms      15 ms
|    A     |    B     |    A     |    H     |    B     |
             ^                     ^
             |                     |
          B yields            H becomes ready,
                              preempting current thread
~~~

Interpretation:

1. A is granted the CPU.
2. Quantum expires; the scheduler selects B.
3. B finishes a short segment and calls yield; the scheduler can select A.
4. Sometime later, an I/O event makes H ready with higher priority.
5. The kernel preempts the running thread and grants the CPU to H.
6. When H blocks or finishes, the scheduler selects the next suitable thread.

This is a hypothetical example to illustrate interactions. Actual schedulers may decide differently based on priority, fairness, CPU affinity, event timing, and specific policies.

## 16. Measuring and Diagnosing Scheduling

When a program is slow or responds erratically, you need to separate execution time from CPU wait time and resource wait time.

| Metric | Question Answered |
|---|---|
| **CPU utilization** | Are cores busy or idle? |
| **Runnable queue length** | How many threads are waiting for a CPU? |
| **Scheduling latency** | How long does a ready thread wait before running? |
| **Context switches** | Is the thread-switching frequency unusually high? |
| **Voluntary/involuntary switches** | Are threads blocking/yielding voluntarily or being preempted heavily? |
| **CPU time per thread** | Which threads are actually consuming CPU? |
| **Lock wait time** | How long do threads wait on locks? |
| **Wake-up latency** | How long from event completion until the thread actually runs? |
| **p95/p99 response time** | Are tail-latency slow requests increasing? |

### 16.1. Observation Tools

On Linux, commonly used tools include:

~~~bash
vmstat 1
pidstat -w -p <PID> 1
pidstat -u -t -p <PID> 1
perf sched record -- <command>
perf sched timehist
~~~

These commands are Linux examples. Depending on kernel, permissions, and tool versions, data fields and analysis capabilities may vary. On Windows, Performance Monitor or Windows Performance Recorder/Analyzer can be used to observe CPU scheduling, thread states, and context switches.

### 16.2. Symptoms and Possible Causes

| Symptom | Possible Cause |
|---|---|
| CPU near 100%, long run queue | Many CPU-bound threads competing for CPUs |
| Low CPU yet high response time | Threads blocked on I/O/locks or waiting on events |
| Sharp rise in involuntary switches | Heavy preemption, oversubscription, or CPU contention |
| Rise in voluntary switches | Frequent blocking/yielding, lock waits, or I/O |
| High-priority thread still slow | Priority inversion, affinity, or dependencies |
| One core busy, other cores idle | Affinity or unsuitable load balancing |
| Good throughput yet poor p99 | Certain threads/requests wait long or face pauses/lock contention |

Do not optimize solely to reduce context switch counts. Define your goal: throughput, response time, deadlines, or fairness across work groups.

## 17. Choosing and Tuning Scheduling Policies

### 17.1. Interactive Workloads

Interactive applications usually need fast responses when input or events arrive. Schedulers can favor newly awakened threads or use policies to reduce wait time. However, excessive favoritism toward one group can starve other workloads.

### 17.2. Batch Workloads

Batch workloads typically prioritize overall throughput over immediate responsiveness. Longer quanta or less-frequent preemption can reduce overhead, though you must still prevent one job from hogging the CPU indefinitely or stalling other work.

### 17.3. Real-Time Workloads

Real-time workloads care about deadlines and response-time predictability. **Hard real-time** treats missing a deadline as a system failure; **soft real-time** tolerates occasional misses with degraded quality.

Real-time schedulers may use fixed priorities, deadline-based scheduling, or specialized policies. Meeting deadlines also depends on worst-case execution time, blocking, interrupt latency, priority inversion, and system resources; merely raising priority is not enough to guarantee real-time behavior.

### 17.4. Do Not Adjust Priority or Affinity Arbitrarily

Setting priority too high can prevent other threads from making progress; pinning threads to a core can cause load imbalance. Before changing anything:

1. Determine whether threads are waiting for CPU or waiting on resources.
2. Measure run queues, scheduling latency, and lock wait times.
3. Clarify actual requirements for fairness, latency, or deadlines.
4. Change one factor at a time in a test environment.
5. Check throughput, tail latency, and starvation of other workloads.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “A time slice is a thread's lifetime.” | Quantum expiration only forfeits the CPU turn; the thread can run again many times. |
| “All threads always receive equal quanta.” | Schedulers can vary quanta by priority, class, weight, and workload. |
| “Yield guarantees another thread gets to run.” | Yield only surrenders the turn; the scheduler still picks according to policy. |
| “Yield is the same as sleep.” | Yield usually keeps the thread runnable; sleep transitions to waiting for a duration. |
| “Quantum expiration always triggers a context switch.” | The kernel can continue running the current thread if no other suitable candidate exists. |
| “Every interrupt preempts the thread.” | The handler may finish and return to the same thread; the scheduler decides whether to switch. |
| “Preemption and context switch are the same.” | Preemption revokes running control; a context switch switches to another thread. |
| “Shorter quanta are always better.” | Short quanta increase responsiveness opportunities yet can raise overhead and cache disruption. |
| “Longer quanta are always faster.” | Long quanta reduce switches yet can increase response time for other threads. |
| “High CPU utilization means a good scheduler.” | You must consider throughput, latency, fairness, run queues, and deadlines. |
| “A blocked thread is a starved thread.” | Blocked means waiting on a condition; starvation means being denied sufficient CPU/resources to progress. |
| “OS preempting a worker preempts the task.” | The kernel preempts the OS thread; the runtime might not switch tasks until a scheduling point. |
| “Raising priority always fixes slowdowns.” | It can cause starvation or priority inversion if dependencies are not addressed. |

## 19. Summary: Time Slices, Yielding, and Preemption

~~~mermaid
flowchart TD
    A["Running thread"] --> B{"What happens?"}
    B -->|"Quantum expires"| C["Kernel evaluates reschedule"]
    B -->|"Thread calls yield"| D["Voluntarily yields CPU"]
    B -->|"Blocks on I/O / lock"| E["Transitions to waiting"]
    B -->|"High-priority thread ready"| F["May preempt"]
    C --> G{"Select another thread?"}
    D --> G
    F --> G
    G -->|"Yes"| H["Context switch"]
    G -->|"No"| I["Continue current thread"]
    E --> J["Wait for event"]
    J --> K["Ready queue"]
    H --> L["New thread runs"]
    K --> G
~~~

**Time slices** define the CPU interval granted before the scheduler re-evaluates; **yield** is how a thread voluntarily surrenders its turn; **preemption** is when the kernel revokes execution control to distribute CPU according to policy. When another thread is chosen, the system performs a context switch; if no suitable thread exists, the current thread can continue.

When analyzing scheduling, separate **actual CPU execution time**, **run-queue wait time**, **resource blocking time**, and **context-switch overhead**. Selecting quanta, priorities, affinity, or runtime models to match specific goals for fairness, throughput, response time, and deadlines keeps multitasking systems responsive without creating unnecessary coordination overhead, independent of programming language.
