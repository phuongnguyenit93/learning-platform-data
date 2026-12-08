# FCFS, SJF, Round-Robin, and the Assumptions Behind Each Policy

When multiple processes or threads are ready at the same time, the CPU needs a policy to choose the next task to run. The component making this decision is the **CPU scheduler**. Each scheduling policy reflects a different goal and set of assumptions: prioritizing arrival order, prioritizing short CPU bursts, or dividing CPU time into small slices.

Three foundational policies commonly used to learn scheduling are **FCFS (First-Come, First-Served)**, **SJF (Shortest Job First)**, and **Round-Robin (RR)**. FCFS is simple to implement but can force short tasks to wait behind long ones. SJF minimizes average waiting time in an ideal model but requires knowing or estimating CPU bursts. Round-robin divides CPU time by a time quantum, fitting time-sharing systems while being directly affected by quantum length and context-switch overhead.

## 1. Who Does the CPU Scheduler Pick to Run?

A process can alternate between CPU bursts and I/O bursts. A CPU burst is the period when the process actively needs the CPU before waiting on I/O or yielding; an I/O burst is the period waiting on a device or an external event. The CPU scheduler primarily chooses among **ready** processes/threads—those able to run if given a CPU.

In a multithreaded operating system, the scheduled unit may be a kernel thread or another execution entity depending on the model. Examples in this lesson use the word "process" for clarity, though the same principles apply to runnable kernel threads.

```mermaid
flowchart TD
    A[New] --> B[Ready queue]
    B --> C[Running on CPU]
    C -->|CPU burst ends / wait for I/O| D[Waiting / Blocked]
    D -->|I/O completed| B
    C -->|Preempted| B
    C -->|Finished| E[Terminated]
```

The scheduler picks a task from the ready queue. The dispatcher transfers control to that task, including performing a context switch when needed. If the running task finishes, blocks waiting for I/O, or is preempted, the scheduler gets another chance to select a different task.

## 2. Metrics Used to Evaluate Scheduling Policies

To compare policies, we must agree on standard timestamps:

- **Arrival time:** time when the task enters the system or becomes a candidate for scheduling.
- **CPU burst:** total CPU time the task requires in the simplified model.
- **First start time:** time when the task is first granted the CPU.
- **Completion time:** time when the task finishes.

From these, we compute the metrics:

\[
\text{Turnaround time} = \text{Completion time} - \text{Arrival time}
\]

\[
\text{Waiting time} = \text{Turnaround time} - \text{CPU burst}
\]

\[
\text{Response time} = \text{First start time} - \text{Arrival time}
\]

These formulas assume each task has a single CPU burst and exclude I/O time. For tasks with multiple CPU bursts interleaved with I/O, waiting time is the total time spent in the ready queue; running and waiting intervals must be separated to calculate accurately.

Common goals:

| Metric | Meaning | Typically Desired Goal |
| --- | --- | --- |
| CPU utilization | Fraction of time the CPU is busy | High, though not at all costs |
| Throughput | Number of tasks completed per unit time | High |
| Turnaround time | From arrival to completion | Low |
| Waiting time | Total time spent waiting in ready queue | Low |
| Response time | From arrival to first execution | Low, especially for interactive systems |
| Fairness | Fairness in resource sharing | Avoid starving any task |

No simple policy optimizes all metrics simultaneously. For example, increasing the quantum can reduce context switches while forcing interactive tasks to wait longer before running again.

## 3. Preemptive and Non-Preemptive Scheduling

**Non-preemptive scheduling:** once a task is granted the CPU, it continues running until its CPU burst finishes, it blocks waiting for an event, or it voluntarily yields the CPU. The scheduler does not reclaim the CPU simply because another task just became ready.

**Preemptive scheduling:** the operating system can pause the running task to allocate the CPU to another task, such as when a time quantum expires or a higher-priority task arrives.

Preemption improves responsiveness and CPU sharing, but requires saving/restoring execution state and synchronizing shared data. Switching from one task to another normally incurs **context switch** overhead: saving the old task's state, loading the new task's state, and potentially reducing cache/TLB efficiency.

Basic FCFS and SJF are typically taught in non-preemptive form. The preemptive variant of SJF is usually called **SRTF (Shortest Remaining Time First)**. Round-robin is a preemptive policy.

## 4. FCFS — First-Come, First-Served

FCFS selects tasks in the order they enter the ready queue: the task that arrives first runs first. This can be thought of as a FIFO queue.

### How It Works

1. When a task becomes ready, append it to the tail of the queue.
2. If the CPU is idle, pick the task at the head of the queue to run.
3. In non-preemptive FCFS, the task keeps the CPU until its CPU burst completes or it blocks.
4. When the CPU becomes idle again, select the next task at the head of the queue.

For example, three tasks all arrive at time 0:

| Task | Arrival time | CPU burst |
| --- | ---: | ---: |
| P1 | 0 | 8 |
| P2 | 0 | 4 |
| P3 | 0 | 2 |

Assume the arrival tie-break order is P1, P2, P3. Gantt chart:

```text
0          8      12  14
|    P1    |  P2  | P3 |
```

P1 runs first because it is at the head of the queue, even though it has the longest CPU burst.

### Computing FCFS Metrics

| Task | Start | Completion | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 8 | 0 | 8 | 0 |
| P2 | 8 | 12 | 8 | 12 | 8 |
| P3 | 12 | 14 | 12 | 14 | 12 |
| **Average** | — | — | **6.67** | **11.33** | **6.67** |

In non-preemptive FCFS for a single-CPU-burst example, response time equals waiting time because a task starts running immediately after its first wait ends and is never preempted.

### Advantages and Limitations

Advantages:

- Simple and easy to implement using a FIFO queue.
- Predictable service order; tasks already in the queue are not bypassed by newly arriving tasks.
- Low scheduling overhead and no need to estimate CPU bursts.

Limitations:

- Short tasks may have to wait behind a long task.
- Response time can be poor in interactive systems.
- A long CPU-bound task at the head of the queue can delay many short I/O-bound tasks.

The phenomenon where many short tasks wait behind one long task is called the **convoy effect**. FCFS remains useful in some batch processing queues, though it is generally inadequate for interactive multitasking systems.

### Assumptions of FCFS

- The queue has a well-defined arrival order; simultaneous arrivals require a tie-break rule.
- The basic version is non-preemptive.
- CPU bursts do not need to be known in advance.
- Tasks are served FIFO; new tasks do not jump ahead of waiting tasks.
- Simple analyses usually assume one CPU and ignore context-switch overhead.

## 5. SJF — Shortest Job First

SJF selects the task with the **shortest next CPU burst** among currently ready tasks. Tasks with short bursts run first to reduce the average waiting time of the overall task set.

In CPU scheduling, "job" generally refers to the next CPU burst rather than the entire lifetime of a process. A process can have multiple CPU bursts interleaved with I/O; the scheduler only needs to estimate the upcoming burst.

### How It Works

1. When the CPU is idle, inspect the tasks currently in the ready queue.
2. Select the task with the shortest next CPU burst.
3. In non-preemptive SJF, run the task until its CPU burst completes or it blocks.
4. When the CPU becomes idle, select again among ready tasks.

Using the same dataset P1=8, P2=4, P3=2 all arriving at time 0, SJF selects P3, then P2, and finally P1:

```text
0  2      6          14
|P3|  P2  |    P1    |
```

| Task | Start | Completion | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 6 | 14 | 6 | 14 | 6 |
| P2 | 2 | 6 | 2 | 6 | 2 |
| P3 | 0 | 2 | 0 | 2 | 0 |
| **Average** | — | — | **2.67** | **7.33** | **2.67** |

In this example, SJF reduces average waiting time from 6.67 to 2.67 compared to FCFS.

### Why Can SJF Optimize Average Waiting Time?

Suppose all tasks are already in the queue, there is a single CPU, each task needs one precisely known CPU burst, there is no I/O, no preemption, and context-switch overhead is ignored. If a long task runs before a short task, the short task must wait for the entire long burst. Swapping them so the short task runs first reduces the short task's wait time by more than it increases the long task's wait time. Repeating this argument yields ascending order of CPU burst.

Thus, in the idealized batch model above, non-preemptive SJF minimizes total and average waiting time. This result depends on the assumptions; it does not mean SJF is always best for every real-world workload.

### The Problem: Future CPU Bursts Are Unknown

Operating systems generally do not know exactly how long a task will need the CPU before it blocks or terminates. One approach is to predict the next burst from past bursts using exponential averaging:

\[
\tau_{n+1} = \alpha t_n + (1-\alpha)\tau_n
\]

Where:

- `t_n` is the length of the most recently observed burst.
- `τ_n` is the previous prediction.
- `τ_{n+1}` is the prediction for the next burst.
- `α` lies between 0 and 1, controlling how strongly the new observation affects the estimate.

If `α` is close to 1, the prediction reacts strongly to the most recent burst. If `α` is close to 0, the prediction changes slowly and relies heavily on older history.

### Starvation and Aging

If short-burst tasks arrive continuously, a long-burst task can be delayed indefinitely. This is the risk of **starvation**.

One technique to reduce starvation is **aging**: gradually increasing a task's priority as its waiting time grows. Aging is not an inherent property of pure SJF; it is an added mechanism in priority-based schedulers or suitable variants.

### Assumptions and Limitations of SJF

- The scheduler only chooses among tasks that are already ready; it cannot select a task that has not arrived yet.
- The next CPU burst must be known or predicted.
- Basic SJF is non-preemptive; a newly arrived task with a shorter burst still must wait for the currently running task to finish or block.
- SJF minimizes average waiting time only in the ideal batch model with known bursts, zero overhead, and a single CPU.
- Long tasks can suffer starvation if short tasks keep arriving.
- A burst predicted to be short that actually runs long can degrade predictions and scheduling outcomes.

## 6. SRTF — Preemptive Variant of SJF

**Shortest Remaining Time First (SRTF)** is the preemptive variant of SJF. Instead of comparing only initial burst lengths, the scheduler compares the **remaining CPU time** of ready tasks and the currently running task.

When a new task arrives with less remaining time than the running task, the scheduler can preempt the current task and switch the CPU to the new task.

Example:

| Task | Arrival time | CPU burst |
| --- | ---: | ---: |
| P1 | 0 | 7 |
| P2 | 2 | 4 |
| P3 | 4 | 1 |

An SRTF schedule would be:

```text
0      2       4  5   7          12
|  P1  |  P2   |P3|P2|    P1    |
```

- From 0 to 2, only P1 is ready so P1 runs; 5 units remain.
- At time 2, P2 arrives with burst 4, shorter than P1's remaining 5, so P1 is preempted.
- At time 4, P3 arrives with burst 1, shorter than P2's remaining 2, so P2 is preempted.
- P3 finishes at 5; P2 has 2 remaining and runs until 7; then P1 runs its remaining 5 units until 12.

| Task | First start | Completion | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 12 | 5 | 12 | 0 |
| P2 | 2 | 7 | 1 | 5 | 0 |
| P3 | 4 | 5 | 0 | 1 | 0 |
| **Average** | — | — | **2.00** | **6.00** | **0.00** |

SRTF can reduce average waiting time compared to non-preemptive SJF when tasks arrive at different times and bursts are accurately known. In return, it requires tracking remaining time, handling preemption, and paying context-switch overhead. Long tasks also risk starvation if short tasks keep arriving.

## 7. Round-Robin (RR)

Round-robin is designed for time-sharing environments. The ready queue is organized as a circular queue; each task is granted the CPU for at most one **time quantum** (or time slice).

### How It Works

1. Take the task at the head of the ready queue and grant the CPU for at most `q` time units.
2. If the task finishes or blocks before the quantum expires, switch to the next task.
3. If the quantum expires and the task is still runnable, preempt it and append it to the tail of the ready queue.
4. Repeat until no ready tasks remain.

With P1=8, P2=4, P3=2, all arriving at time 0, and quantum `q=2`:

```text
0  2  4  6  8  10 12 14
|P1|P2|P3|P1| P2| P1|P1|
```

At time 6, P3 finishes. P1 and P2 continue alternating; P2 finishes at time 10, and P1 completes at time 14.

| Task | First start | Completion | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 14 | 6 | 14 | 0 |
| P2 | 2 | 10 | 6 | 10 | 2 |
| P3 | 4 | 6 | 4 | 6 | 4 |
| **Average** | — | — | **5.33** | **10.00** | **2.00** |

Round-robin gives P2 and P3 earlier initial responsiveness than FCFS in this example, even though total waiting time is not as low as SJF.

### Choosing the Time Quantum

The time quantum is a critical parameter:

- If `q` is too large relative to CPU bursts, most tasks complete or block before the quantum expires; RR behaves much like FCFS.
- If `q` is too small, tasks are preempted frequently, context switches increase, and the CPU spends a large fraction of time on overhead.
- If `q` is well balanced, ready tasks get periodic turns and response time is more predictable.

There is no single optimal quantum for every system. One must consider typical CPU burst lengths, timer granularity, context-switch cost, the number of runnable tasks, and interactivity requirements. A classic textbook heuristic is choosing a quantum large enough that most short CPU bursts complete within one slice, yet small enough not to lose time-sharing responsiveness.

### Advantages and Limitations

Advantages:

- Every ready task receives CPU turns, giving the system a responsive feel.
- Suitable for time-sharing systems and interactive workloads.
- Does not require knowing CPU bursts in advance.
- Can be implemented with a circular queue and timer preemption.

Limitations:

- Results depend heavily on the time quantum.
- A small quantum increases context switches and overhead.
- A large quantum lengthens response time for tasks further back in the queue.
- Basic RR does not consider task deadlines or importance.
- If tasks have different priorities, additional policies are needed to stop one group from taking too much CPU.

### Assumptions of Round-Robin

- There is a circular ready queue with a well-defined service order.
- Each task receives at most one quantum per turn.
- The scheduler has a timer or preemption mechanism to reclaim the CPU when the quantum expires.
- Tasks may finish or block before the quantum expires.
- The basic model assumes tasks share the same priority and the same quantum.
- Idealized analyses usually ignore context-switch cost, while real implementations must account for it.

## 8. Comparing FCFS, SJF, and Round-Robin

| Criterion | FCFS | Non-Preemptive SJF | Round-Robin |
| --- | --- | --- | --- |
| Selection rule | First arrived, first run | Shortest next CPU burst in ready queue | In turns, up to one quantum |
| Preemption | No in basic version | No in basic version | Yes, on quantum expiration |
| Needs CPU burst knowledge? | No | Yes, or must predict | No |
| Basic complexity | Low | Higher due to comparing bursts | Low to moderate |
| Response time | Can be very poor if a long task is ahead | Good for short tasks, can be poor for long tasks | Generally better suited for time-sharing |
| Average waiting time | Can be high due to convoy effect | Optimal in ideal batch model | Depends on quantum and load |
| Starvation | Generally avoided with finite queue and FIFO service | Can occur for long tasks | Avoids starvation in a fair single-queue model with finite quanta |
| Suitable workloads | Simple batch, FIFO order matters | Batch where bursts can be estimated | Time-sharing, interactive systems |

Do not read this table as an absolute ranking. Outcomes depend on arrival times, CPU bursts, I/O, quantum, context-switch cost, CPU count, and tie-breaking rules.

## 9. Impact of Arrival Times

The P1, P2, P3 examples above assumed all tasks arrived at time 0. If tasks arrive at different times, SJF can only choose among tasks currently in the ready queue.

Example:

| Task | Arrival time | CPU burst |
| --- | ---: | ---: |
| P1 | 0 | 7 |
| P2 | 2 | 4 |
| P3 | 4 | 1 |

With non-preemptive SJF, at time 0 only P1 is present, so P1 runs to the end of its burst at 7. By then P2 and P3 are ready; SJF chooses P3 (1) before P2 (4):

```text
0              7  8       12
|      P1      |P3|   P2   |
```

Non-preemptive SJF does not interrupt P1 at time 2 or 4 even though the newly arrived tasks have shorter bursts. Allowing new tasks to claim the CPU immediately requires the preemptive SRTF variant.

## 10. Tie-Breaking When Tasks Are Equal

If two tasks have the same arrival time or the same CPU burst, the policy needs a tie-break rule. A simple rule is FCFS among tasks of equal length. Real operating systems may use queue order, priority, CPU affinity, or custom rules.

When solving exercises, state the tie-break rule explicitly. Otherwise, two different Gantt charts might both conform to the stated policy yet produce different waiting and turnaround times.

## 11. CPU Bursts and I/O Bursts in Real Workloads

A process rarely uses the CPU continuously until termination. It typically:

1. Runs on the CPU to compute or prepare data.
2. Invokes a file read, network send, or event wait.
3. Blocks while I/O is performed.
4. Returns to the ready queue when I/O completes.
5. Continues with its next CPU burst.

A **CPU-bound** process typically has long CPU bursts and infrequent I/O blocking. An **I/O-bound** process typically has short CPU bursts followed by waiting on devices or events. A policy that optimizes only long CPU bursts can hurt the responsiveness of I/O-bound processes.

FCFS can create the convoy effect when a long CPU-bound task sits ahead of many I/O-bound tasks. SJF tends to favor short CPU bursts but requires prediction. RR gives each task a CPU turn, allowing interactive tasks periodic opportunities to run.

## 12. Context Switching and Real-World Costs

In basic Gantt-chart exercises, context switching is usually assumed to take zero time. In real systems, switching from one task to another requires saving/restoring state and can degrade cache effectiveness.

With non-preemptive FCFS, preemption counts are low, though a long task can hold the CPU for a long time. With non-preemptive SJF, switches depend on bursts finishing or blocking. With RR, a small quantum usually increases preemptions and context switches.

If each context switch costs `c` time units and the quantum is `q`, the useful fraction of time in a simple cycle can be approximated as:

\[
\text{CPU efficiency} = \frac{q}{q+c}
\]

This expression only illustrates the overhead of one context switch per quantum; real systems also incur timer, cache/TLB, synchronization, and other event costs. When `q` is not much larger than `c`, the fraction of time spent on useful work drops noticeably.

## 13. Which Policy Fits Which Situation?

**FCFS** fits when simplicity and arrival order matter, such as a batch job queue without strict responsiveness needs. It is poorly suited when a long task can block many short interactive tasks.

**SJF** is useful when CPU bursts can be estimated and the goal is to minimize average waiting time across a group of jobs. In real systems, bursts vary and cannot be known exactly in advance; prediction or hybrid policies are needed, and starvation of long tasks must be considered.

**Round-robin** fits time-sharing systems where users expect every task to receive periodic responsiveness. The quantum must balance response time against overhead. Basic RR does not replace deadline or priority policies for real-time tasks.

## 14. Why Don't Modern Operating Systems Use Just One of These Three?

These three policies are foundational models for understanding trade-offs. General-purpose OS schedulers must handle multiple CPUs, multiple priority classes, real-time tasks, affinity, NUMA, cgroups, and interactivity requirements. Consequently, they use much richer data structures and rules.

For example, Linux uses scheduling classes. Normal tasks are managed by a fair scheduler (CFS in traditional kernels; newer kernels may use EEVDF for the fair scheduling class), while real-time policies like `SCHED_FIFO` and `SCHED_RR` follow separate rules. Linux's `SCHED_RR` is a real-time round-robin policy with priorities; it is not identical to the simplified RR model in textbook exercises.

Therefore, FCFS, SJF, and RR should be viewed as analytical models to understand principles, not complete descriptions of the default scheduler in modern operating systems.

## 15. Step-by-Step Procedure for Solving Scheduling Exercises

When given an FCFS, SJF, or RR problem, follow these steps:

1. List the arrival time and CPU burst of each task.
2. Note whether the policy is preemptive or non-preemptive.
3. For RR, note the time quantum and the rule for moving an expired task to the tail of the queue.
4. For SJF/SRTF, determine whether bursts are known exactly or predicted.
5. At each moment the CPU becomes idle or a preemption event occurs, consider only tasks that are already ready.
6. Draw the Gantt chart with clear timestamps.
7. Compute completion time, turnaround time, waiting time, and response time.
8. Compute averages and verify that total CPU time allocated equals total burst time (if overhead and I/O are excluded).

### Verifying Results

- Every task must receive its full total CPU burst.
- No task runs before its arrival time.
- No two tasks use the same CPU at the same time.
- In RR, a run slice cannot exceed the quantum unless the task finishes or blocks earlier.
- In SJF, each selection must pick the shortest burst among the ready set at that moment.
- In SRTF, when a new task arrives, compare remaining times and preempt if the policy requires.
- Turnaround time must equal completion minus arrival.
- In a single-CPU-burst model, waiting time must equal turnaround minus burst.

## 16. Summary of Core Assumptions

| Policy | Information Needed to Decide | Basic Scheduling Style | Main Risks / Trade-Offs |
| --- | --- | --- | --- |
| FCFS | Arrival order | Non-preemptive | Convoy effect and poor response time for short tasks |
| SJF | Next CPU burst known or predicted | Non-preemptive | Hard prediction and starvation of long tasks |
| SRTF | Remaining CPU time known or predicted | Preemptive | Frequent preemption, starvation, and overhead |
| Round-robin | Time quantum and circular ready queue | Preemptive | Too small a quantum causes overhead; too large nears FCFS |

These models typically assume a single CPU, a single priority level, zero context-switch cost, and no I/O in the arithmetic. When a problem adds arrival times, I/O, priorities, or context-switch costs, update the Gantt chart and formulas accordingly.

## Key Takeaways

- FCFS picks by arrival order—simple, but prone to the convoy effect when a long CPU-bound task precedes short tasks.
- SJF picks the shortest next CPU burst in the ready queue; it minimizes average waiting time in the ideal batch model with known bursts and simplifying assumptions.
- SRTF is the preemptive variant of SJF, picking the task with the shortest remaining CPU time.
- Round-robin divides the CPU into time quanta and moves unfinished tasks to the tail of the ready queue upon quantum expiration.
- Too large a quantum makes RR resemble FCFS; too small a quantum increases context switches and overhead.
- Arrival time determines which tasks are ready; SJF cannot choose a task that has not arrived yet.
- Waiting time, turnaround time, and response time are three distinct metrics; use the right timestamps when computing them.
- Starvation, fairness, and context-switch cost are factors to weigh alongside average waiting time.
- Modern schedulers often combine multiple classes/policies; FCFS, SJF, and RR are foundational models for understanding the trade-offs.
