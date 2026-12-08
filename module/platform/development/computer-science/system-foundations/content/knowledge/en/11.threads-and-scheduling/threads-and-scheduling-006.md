# Fairness, Response Time, Throughput, and Waiting Time

A computer may run dozens of processes and hundreds of threads, while each CPU core executes only one thread at a time. The operating system must decide which thread runs next, which threads wait, and when to switch the CPU to another thread. Scheduling directly affects how fast or sluggish applications feel, how many tasks complete per second, and whether any process is left waiting too long.

No scheduling algorithm is optimal for every goal. An algorithm may minimize average waiting time while delaying a long job; an algorithm that shares the CPU fairly may increase context switches; an algorithm prioritizing interactive tasks may reduce background throughput. To evaluate a scheduler, one must clearly understand the metrics and trade-offs:

- **Fairness:** processes or groups receive resource shares according to their defined entitlement.
- **Response time:** time from when work becomes ready until it is first served by the CPU.
- **Throughput:** number of jobs completed per unit of time.
- **Waiting time:** total time work spends in the ready queue waiting for the CPU.
- **Turnaround time:** time from when work enters the system until completion.

These metrics describe different aspects. An interactive system usually cares about response time and tail latency; a batch system usually cares about throughput and turnaround; a multi-user system needs fairness to prevent one user or group from monopolizing the CPU.

## 1. What Is the Scheduler Deciding?

When a process or thread needs the CPU, it may be in the **ready** state. The short-term scheduler selects one entity from the ready queue to run on a CPU core. While running, a thread may:

- Finish or exit on its own.
- Block waiting for I/O, a lock, or an event.
- Be preempted by the scheduler to yield the CPU.
- Continue running if no yield is needed and no higher-priority event intervenes.

~~~mermaid
stateDiagram-v2
    [*] --> READY: created / unblocked
    READY --> RUNNING: dispatched to CPU
    RUNNING --> READY: preempted / quantum expired
    RUNNING --> BLOCKED: waiting for I/O or event
    BLOCKED --> READY: event completed
    RUNNING --> TERMINATED: finished
    TERMINATED --> [*]
~~~

The **ready queue** holds threads that can run immediately but are waiting for a CPU. The **blocked queue** or event wait queue holds threads that cannot run yet because they are waiting for I/O, locks, or other conditions. These two kinds of wait time are not the same.

### Preemptive vs. Non-Preemptive

- **Non-preemptive scheduling:** once granted the CPU, a thread keeps running until it voluntarily yields, blocks, or terminates. The scheduler does not proactively reclaim the CPU just because another thread arrived.
- **Preemptive scheduling:** the operating system can pause the running thread and switch the CPU to another thread, such as when a time quantum expires or a higher-priority thread becomes ready.

Preemption improves responsiveness and CPU sharing across multiple tasks. It also increases synchronization needs, context switches, and complexity when handling shared data.

## 2. Timestamps of a Job

To compute metrics, consider a process or thread with:

- \(A\): arrival time, when the job enters the system or ready queue.
- \(S\): first run time on the CPU.
- \(C\): completion time.
- \(B\): total CPU service time required, i.e., total CPU bursts.
- \(W\): total waiting time in the ready queue.
- \(R\): response time.
- \(T\): turnaround time.

~~~text
arrival A        first run S                  completion C
    |                 |                              |
    v                 v                              v
----+---- ready wait--+------ CPU / I/O / ready -----+---->
    <---------------- response ---------------->
    <---------------- turnaround -------------------->
~~~

### Response Time

In CPU scheduling, response time is typically measured from when the job enters the system until it is first granted the CPU:

\[
R = S - A
\]

This metric measures how long a job must wait before service begins. For interactive applications, starting early generally helps the application feel responsive, even before the job completes.

In service measurement, "response time" is sometimes used to mean the time from receiving a request to sending the response. When discussing CPU scheduling in this lesson, we use the definition up to first CPU allocation. Always clarify start and end points before comparing numbers.

### Turnaround Time

Turnaround time is the time from when a job arrives in the system until it completes:

\[
T = C - A
\]

This metric includes CPU waiting time, CPU execution time, and time spent blocked waiting for I/O or events. For batch jobs, turnaround indicates how long a user must wait to receive the final result.

### Waiting Time

Waiting time is the total time a job spends in the ready queue waiting for CPU allocation. If a process has multiple CPU bursts interleaved with I/O, sum all ready-queue wait intervals:

\[
W = \sum_k \text{ready-wait interval}_k
\]

In the simplified model with a single CPU burst, no I/O, and zero overhead:

\[
W = T - B
\]

Do not compute waiting time by subtracting CPU burst from turnaround for processes that perform I/O. Time blocked on I/O is not CPU waiting time in the ready queue.

### Throughput

Throughput is the number of jobs completed within a time interval:

\[
\text{Throughput} =
\frac{\text{completed jobs}}{\text{observation period}}
\]

For example, if a system completes 240 tasks in 60 seconds, average throughput is 4 tasks/second. Always specify job type, measurement window, and load conditions; throughputs of requests with vastly different costs cannot be compared by count alone without considering work size.

### CPU Utilization

CPU utilization is the fraction of time the CPU is busy executing work or handling system tasks under the chosen measurement method:

\[
\text{CPU utilization} =
\frac{\text{CPU busy time}}{\text{total observation time}}
\times 100\%
\]

High utilization does not automatically mean an efficient system. The CPU may be busy doing useful work, or it may be spending significant time on context switches, spin loops, or overload handling. Conversely, low utilization can be normal if the workload frequently waits on I/O.

On multi-core machines, specify whether utilization is per-core or system-wide. When computing system-wide utilization, the denominator must be the total capacity across all cores in the measurement window; do not divide summed multi-core busy time by elapsed wall-clock time and call it a single-core percentage.

## 3. Distinguishing Metrics Through an Example

Suppose a single CPU has three processes all arriving at time 0. Each process has only one CPU burst and no I/O:

| Process | Arrival time | CPU burst |
|---|---:|---:|
| P1 | 0 | 6 |
| P2 | 0 | 2 |
| P3 | 0 | 4 |

If run under FCFS in order P1, P2, P3:

~~~text
Time:      0       6   8       12
           |-- P1 --| P2 |-- P3 --|
~~~

| Process | First start | Completion | Response | Turnaround | Waiting |
|---|---:|---:|---:|---:|---:|
| P1 | 0 | 6 | 0 | 6 | 0 |
| P2 | 6 | 8 | 6 | 8 | 6 |
| P3 | 8 | 12 | 8 | 12 | 8 |
| Average | — | — | 4.67 | 8.67 | 4.67 |

Because all arrive at 0 and there is no I/O, response time equals waiting time. Turnaround time is greater than or equal to CPU service time because it also includes wait time.

If the order is changed to P2, P3, P1:

~~~text
Time:      0   2       6           12
           | P2 |-- P3 --|--- P1 ---|
~~~

This order reduces average waiting time:

| Process | First start | Completion | Response | Turnaround | Waiting |
|---|---:|---:|---:|---:|---:|
| P1 | 6 | 12 | 6 | 12 | 6 |
| P2 | 0 | 2 | 0 | 2 | 0 |
| P3 | 2 | 6 | 2 | 6 | 2 |
| Average | — | — | 2.67 | 6.67 | 2.67 |

The CPU stays continuously busy from 0 to 12, so throughput in both schedules is 3/12 = 0.25 processes per time unit and single-core utilization is 100% (ignoring overhead). Yet average waiting and turnaround times differ substantially. This is why you must measure the actual target metrics rather than looking only at CPU utilization.

## 4. Fairness — Fair CPU Allocation

Fairness describes how fairly CPU time is distributed across processes, threads, users, or groups. Fair does not necessarily mean every process receives the exact same number of CPU milliseconds.

Examples:

- Two processes with equal weight that are always runnable should receive roughly equal CPU shares over a sufficiently long window.
- A process in a group assigned double the weight of another group should receive roughly twice the CPU when both groups always have demand.
- A process blocked waiting on disk does not need CPU time like a runnable process does.
- A task with a hard deadline may be prioritized for real-time requirements instead of splitting the CPU evenly.

Therefore, fairness must be evaluated relative to **entitlement** and **runnable demand**, not just raw total CPU time.

### Fairness Over Time

Suppose two groups A and B have equal weight and both always have runnable work. Over a long measurement interval, if A receives 80% of the CPU while B receives only 20%, the schedule may be unfair under an equal-share policy.

However, if A only has runnable demand 20% of the time while B is continuously runnable, splitting CPU over total wall time does not accurately reflect fairness. One must measure when each group actually has demand and normalize by weight.

### Weighted Fairness

For groups with weights \(w_i\), the target CPU share when all groups are runnable can be modeled as:

\[
\text{share}_i =
\frac{w_i}{\sum_j w_j}
\]

For example, group A has weight 2 and group B has weight 1. When both are continuously runnable with no other constraints, the long-term target is roughly two-thirds of the CPU for A and one-third for B.

Weights represent relative entitlement; they do not guarantee that every very short interval divides strictly in proportion. The scheduler must balance quantum granularity, context-switch overhead, and fairness over time.

### Jain's Fairness Index

A common metric describing balance across resource allocations is Jain's fairness index:

\[
J(x_1,\ldots,x_n) =
\frac{(\sum_i x_i)^2}{n\sum_i x_i^2}
\]

Where \(x_i\) is the normalized resource share received by entity i over the same measurement window. Values range from \(1/n\) to 1; 1 indicates equal values.

For example, two groups receiving CPU shares of 50 and 50 have an index of 1. Receiving 90 and 10 yields a lower index. For groups with different weights, normalize by entitlement before computing; otherwise, a correct weighted-sharing policy could be misjudged as unfair.

Jain's index does not replace all fairness assessments. It does not indicate how long one process has been starved, does not reflect deadlines, and can mask per-request latency. Combine it with waiting time, response time, and maximum wait time.

## 5. Starvation

Starvation occurs when a runnable process continually fails to receive needed resources despite having demand. In CPU scheduling, a process may sit in the ready queue for a very long time because other processes are always picked ahead of it.

For example, a strict-priority scheduler favors high-priority tasks. If new high-priority tasks keep arriving, low-priority tasks may never get to run.

~~~mermaid
flowchart TD
    A["P_low waits in ready queue"] --> B{"High-priority task present?"}
    B -->|Yes| C["Pick high-priority task"]
    C --> D["P_low keeps waiting"]
    D --> B
    B -->|No| E["P_low gets CPU"]
~~~

Starvation differs from a process waiting a long time yet eventually running. To evaluate it, check maximum waiting time, high percentiles such as p95/p99, and counts of processes exceeding wait thresholds.

### Aging — Increasing Priority Over Wait Time

Aging is a technique that gradually raises a process's priority as it waits longer. A process initially given low priority will gradually be elevated so it eventually gets a chance to run.

Aging reduces starvation risk, though the increment rate must be tuned carefully. If increased too quickly, a process may seize priority too early; if too slowly, the anti-starvation effect is insufficient.

### Fairness and Starvation Are Not Identical

A schedule can be fair on average yet still leave one process waiting a long time during a short window. Conversely, every process might eventually run, yet one group still receives less CPU than its entitlement over the long term.

Therefore:

- Fairness examines resource distribution across entities.
- Starvation examines whether an entity is delayed indefinitely or excessively.
- Bounded waiting places an upper limit on the time or number of turns an entity must wait under a given model.

## 6. FCFS — First Come, First Served

FCFS picks processes in order of arrival at the ready queue. The process that arrives first runs first. The basic implementation is non-preemptive.

### Example

With P1=6, P2=2, P3=4 all arriving at time 0, FCFS runs:

~~~text
0       6   8       12
|-- P1 --| P2 |-- P3 --|
~~~

Waiting times are 0, 6, and 8; average 4.67 time units.

### Advantages

- Easy to implement and explain.
- Earlier jobs are not overtaken by later jobs.
- Low scheduling overhead.
- Suitable for some simple batch workloads.

### Limitation: Convoy Effect

A long process at the head of the queue can force many short processes to wait behind it. This phenomenon is called the **convoy effect**.

For example, a CPU-bound job needing 100 ms sits ahead of many I/O-bound jobs needing only 2 ms of CPU each. Short jobs are delayed even though they need very little CPU time.

FCFS does not guarantee low response time for interactive tasks and can degrade I/O device utilization if short jobs must wait a long time.

## 7. SJF — Shortest Job First

SJF selects the process with the shortest next CPU burst. The basic version is non-preemptive: once a process is chosen, it runs until its CPU burst completes or it voluntarily yields the CPU.

With the previous example, SJF picks P2=2, then P3=4, and finally P1=6:

~~~text
0   2       6           12
| P2 |-- P3 --|--- P1 ---|
~~~

Average waiting time is:

\[
\frac{0+2+6}{3} = 2.67
\]

When all jobs have arrived, each job has one CPU burst, and burst lengths are known accurately, SJF yields the minimum average waiting time among non-preemptive schedules. This condition is crucial: operating systems usually do not know future CPU bursts precisely in advance.

### Predicting CPU Bursts

An operating system can estimate the next burst from history. A conceptual method is exponential averaging:

\[
\tau_{n+1} = \alpha t_n + (1-\alpha)\tau_n
\]

Where:

- \(\tau_{n+1}\) is the estimate for the next burst.
- \(t_n\) is the length of the most recently observed burst.
- \(\tau_n\) is the previous estimate.
- \(0 \leq \alpha \leq 1\) determines the weight of the newest observation.

A large \(\alpha\) reacts quickly to the latest burst; a small value preserves the influence of older history longer.

### Limitations

- Hard to know future bursts accurately.
- Long jobs can be delayed if short jobs keep arriving.
- Optimizing average waiting time does not mean optimizing fairness or response time for all jobs.

## 8. SRTF — Shortest Remaining Time First

SRTF is the preemptive version of SJF. The scheduler always favors the process with the shortest remaining CPU time. If a new process arrives with less remaining time than the running process, the CPU can be preempted.

Example:

- P1 arrives at 0, needs 10 CPU units.
- P2 arrives at 1, needs 1 CPU unit.

With FCFS:

~~~text
0                   10  11
|------- P1 --------| P2 |
~~~

P2 has a response time of 9 because it waits from arrival at t=1 until execution at t=10.

With SRTF:

~~~text
0   1   2                   11
|P1|P2|-------- P1 ---------|
~~~

When P2 arrives at t=1, P1 has 9 units left; P2 needs only 1 unit so it runs first. P2 has a response time of 0. P1 is preempted and waits an extra 1 unit before resuming.

### Advantages and Limitations

- Can reduce waiting time and turnaround for workloads with many short bursts.
- Short tasks arriving later can be served quickly.
- Requires estimating remaining time.
- Can starve long jobs if short jobs keep arriving.
- Frequent preemptions and scheduling decisions increase overhead.

SRTF works better when the system knows or estimates remaining time well enough. On real workloads with fluctuating bursts, inaccurate estimates can make the schedule inefficient.

## 9. Priority Scheduling

Priority scheduling selects processes by priority level. Priority can be assigned statically or adjusted dynamically based on wait time, job type, deadlines, or system policy.

It can be implemented as:

- **Non-preemptive:** a newly arrived higher-priority process still waits for the running process to yield the CPU.
- **Preemptive:** a higher-priority process can preempt the currently running process.

Whether a larger or smaller priority number represents higher priority depends on the operating system; always check the convention before interpreting numbers.

### Advantages

- Enables the system to enforce priority policies.
- Can dedicate CPU to critical or interactive tasks.
- Flexible when combined with aging or quotas.

### Limitations: Starvation and Priority Inversion

Low-priority processes can starve if high-priority processes are always ready.

**Priority inversion** happens when a high-priority task must wait for a resource held by a low-priority task, while a medium-priority task continually occupies the CPU so the low-priority task cannot run to release the resource.

One mitigation is **priority inheritance**: temporarily raising the lock-holding task's priority to the needed level so it can run and release the lock. Once the lock is released, priority is restored according to policy.

Priority inheritance mitigates one form of priority inversion, but does not replace good lock design, timeouts, or deadline analysis.

## 10. Round Robin — Time Slicing

Round Robin (RR) is a preemptive algorithm commonly used in time-sharing systems. Each runnable process is given the CPU for at most one **time quantum** \(q\). If it has not finished or blocked when the quantum expires, it is moved to the tail of the ready queue.

Example with P1=6, P2=2, P3=4 and quantum \(q=2\):

~~~text
0   2   4   6   8   10  12
|P1 |P2 |P3 |P1 |P3 |P1 |
~~~

Results:

| Process | First start | Completion | Response | Turnaround | Waiting |
|---|---:|---:|---:|---:|---:|
| P1 | 0 | 12 | 0 | 12 | 6 |
| P2 | 2 | 4 | 2 | 4 | 2 |
| P3 | 4 | 10 | 4 | 10 | 6 |
| Average | — | — | 2.00 | 8.67 | 4.67 |

In this example, all processes arrive at 0, each has one CPU burst, and overhead is ignored. RR produces a lower average response time than FCFS, though average turnaround is not lower than SJF.

### Choosing the Quantum

- Quantum too large: RR behaves like FCFS; short jobs arriving later may wait a long time.
- Quantum too small: many preemptions and context switches, increasing overhead.
- Appropriate quantum: balances responsiveness against context-switch cost.

If a context switch takes a significant fraction of the quantum, a large portion of CPU capacity goes to management instead of useful work.

RR generally provides bounded waiting in a finite ready queue assuming processes remain runnable and each turn is bounded. That does not mean every process finishes in the same amount of time; long bursts still take multiple rounds.

## 11. Multilevel Queue and Multilevel Feedback Queue

### Multilevel Queue (MLQ)

MLQ partitions the ready queue into multiple queues by job type or class, for example:

- System tasks.
- Interactive tasks.
- Batch tasks.
- Low-priority background tasks.

Each queue can use its own algorithm. A higher-level scheduler decides how CPU is divided across queues, such as strict priority or proportional sharing.

A limitation of MLQ is that processes are typically permanently assigned to one queue. If inter-queue priority policies are poorly tuned, lower-priority queues can suffer starvation.

### Multilevel Feedback Queue (MLFQ)

MLFQ allows processes to move between queues based on observed behavior:

- Processes that repeatedly use up their quantum can be demoted to a lower-priority queue.
- Processes that frequently yield the CPU to wait on I/O can retain or receive higher priority to improve response time.
- Periodic priority boosts can move long-waiting processes back up to higher queues.

~~~mermaid
flowchart TD
    A["Q0: high priority, short quantum"] -->|Exhausts quantum| B["Q1: medium priority"]
    B -->|Continues exhausting quantum| C["Q2: low priority, long quantum"]
    A -->|Waits for I/O / yields CPU| A
    B -->|Waits for I/O / yields CPU| B
    C -->|Waits for I/O / yields CPU| C
    C -->|Periodic priority boost| A
~~~

MLFQ tries to adapt without knowing in advance whether work is interactive or CPU-bound. It uses recent history to infer behavior.

### Trade-Offs of MLFQ

- Multiple queues and migration rules add policy complexity.
- Workloads can deliberately yield right before quantum expiration to avoid demotion; operating systems must design rules to counter this if it poses a risk.
- Priority boosts reduce starvation but can temporarily reduce the relative priority of other tasks.
- Quanta, queue counts, and migration thresholds must be tuned to the workload.

## 12. Fair-Share Scheduling and Group Scheduling

If CPU is shared strictly per thread, one user could spawn hundreds of threads to claim a much larger CPU share than a user with one thread. Thus, many systems share resources by **group**, such as user, process group, container, or cgroup.

Example:

- Group A has 100 threads.
- Group B has 1 thread.
- If shared equally per thread, A could take nearly the entire CPU.
- If shared by group with equal weights, A and B receive comparable CPU shares when both have demand.

Fair-share scheduling allocates CPU according to group entitlement, then divides the group's share among its processes or threads.

### Weight and Quota

Weights normally adjust relative proportions when multiple groups contend for the CPU. Quotas cap the total CPU a group may use within a time period. The two concepts differ:

- **Weight:** divides relative shares under contention.
- **Quota/cap:** limits maximum usage within a measurement window.

A high-weight group can still be throttled by a quota. Conversely, a high-quota group does not receive CPU if it has no runnable demand.

### Fair Scheduling in Linux

Linux has different scheduling mechanisms for different task classes. Traditional CFS fair scheduling uses the concept of virtual runtime to track the relative CPU a task has received, scaled by weight. Modern kernel releases continue evolving scheduling policies, so a single implementation detail of CFS should not be treated as immutable across all Linux versions.

The system-level takeaway is that a fair scheduler strives to balance received CPU shares according to weight and runnable time, rather than running strictly by arrival order or fixed priority.

## 13. Real-Time Scheduling

Real-time systems care about completing work before deadlines. The goal is not merely fast averages or fair CPU division.

Key concepts:

- **Deadline:** the latest point by which work must complete.
- **Period:** the interval between releases of periodic work.
- **Worst-case execution time (WCET):** upper bound on CPU execution time under analysis assumptions.
- **Deadline miss:** work finishes after its deadline or fails to finish on time.

Earliest Deadline First (EDF) prioritizes the ready job with the closest deadline. Rate Monotonic (RM) generally assigns higher priority to tasks with shorter periods in an appropriate periodic task model.

EDF and RM are analyzed under assumptions about deadlines, periods, execution times, and context-switch overhead. One cannot simply select EDF and conclude the system will meet every deadline.

In hard real-time systems, a single deadline miss can have severe consequences. In soft real-time systems, occasional deadline misses may be acceptable, though rates and lateness must be bounded. Fairness can still matter, but must be balanced against real-time requirements.

## 14. Impact of I/O and Workload Type

CPU-bound processes typically have long CPU bursts; I/O-bound processes typically run brief CPU bursts before waiting on devices or networks. Real workloads usually mix both.

### CPU-Bound

- Have substantial runnable time.
- Often exhaust their quantum if the scheduler permits.
- Sensitive to throughput, CPU utilization, and CPU share percentage.
- Can delay interactive tasks if preemption is poorly configured.

### I/O-Bound

- Typically run a short CPU burst and then transition to blocked.
- May need low response time to handle events and initiate I/O.
- Return to the ready queue when I/O completes.
- Blocked time must not be confused with waiting time in the ready queue.

A scheduler may give relative preference to interactive or I/O-bound tasks so the system feels snappy. However, elevating priority too aggressively can starve CPU-bound or batch jobs.

## 15. Context Switch and Scheduling Overhead

When switching the CPU from one thread to another, the OS must save the old thread's execution state and restore the new thread's state. This process is a **context switch**.

Information involved can include:

- Program counter and registers.
- Stack pointer.
- Thread and scheduler management state.
- Memory mapping information or required state depending on architecture.
- FPU/vector state if needed.

Context switching does not directly advance application work. It is necessary to share the CPU, yet incurs time, cache locality, and sometimes TLB costs.

### Quantum and Overhead

Suppose each context switch takes \(c\) time units and the quantum is \(q\). In a simplified model, the fraction of time spent on context switches when every quantum triggers a switch can be approximated as:

\[
\text{overhead fraction} = \frac{c}{q+c}
\]

This is an illustrative model, not an exact formula for every OS. In practice, processes may finish or block before their quantum expires; real cost also depends on caches, architecture, and kernel code paths.

Smaller quanta generally improve the chance of running sooner but increase switches. Larger quanta reduce overhead but make other tasks wait longer.

### Cache Locality

A recently running thread leaves hot data in CPU caches. If the scheduler switches to another thread or migrates the thread to another core, the cache may no longer hold relevant data. Cache misses and TLB misses increase execution time, even if direct context-switch time stays the same.

## 16. Scheduling on Multi-Core Systems

On multi-core machines, multiple threads can run concurrently. The scheduler must distribute work across CPUs while balancing load and preserving locality.

### Per-CPU Run Queues

Some systems maintain separate runnable queues per CPU. This reduces contention on a single global queue, though it can create imbalance when one CPU has plenty of work while another sits idle.

Load balancing can migrate tasks between CPUs. Migration utilizes idle cores but can disrupt cache locality.

### CPU Affinity

CPU affinity restricts a thread or process to run on a subset of CPUs. Affinity can improve cache locality and support hardware constraints, yet overly tight pinning can overload one core while others remain idle.

### Multi-Core Fairness

Sharing CPU fairly across an entire machine is more complex than time-slicing a single core. One must consider:

- Total CPU time across all cores.
- Number of runnable threads per group.
- Weights and quotas.
- CPU affinity and NUMA locality.
- Task migration timing.
- Shared resources such as caches and memory bandwidth.

A group may receive its full share of CPU time yet still run slowly due to memory bandwidth or cache contention. CPU fairness does not guarantee fairness across every system resource.

## 17. Measuring and Interpreting Scheduling Performance

When evaluating a scheduler, measure multiple metrics under consistent workload conditions.

| Metric | Question Answered | Notes |
|---|---|---|
| Average waiting time | How long does work wait for CPU on average? | Can hide individual processes waiting a very long time. |
| p95/p99 response time | Within what time do 95%/99% of tasks begin service? | Captures tail latency better than averages. |
| Average turnaround | How long until work finishes on average? | Includes blocked time. |
| Throughput | How many tasks complete per second? | Must compare identical task types and load levels. |
| CPU utilization | What percentage of time is the CPU busy? | Does not cleanly separate useful work from overhead. |
| Context switches/sec | How many context switches occur? | High spikes may indicate overly small quanta or contention. |
| Ready queue length | How many jobs are waiting for CPU? | Persistently long queues can signal CPU as a bottleneck. |
| Max waiting / starvation age | How long did the longest-waiting job wait? | Useful for detecting starvation. |
| CPU share by group | How much CPU did a group get vs. entitlement? | Must normalize by weight and runnable demand. |

### Averages Do Not Tell the Whole Story

Suppose 99 requests have a 5 ms response time and one request has a 2-second response time. The average may still look acceptable, yet the user hitting the slow request has a terrible experience. Therefore, examine p50, p95, p99, and maximum values alongside averages.

### Little's Law and Time in the System

For a stable system, Little's Law relates the average number of jobs in the system \(L\), average arrival rate \(\lambda\), and average time spent in the system \(W_{sys}\). This symbol is kept distinct from \(W\) used for ready-queue waiting time:

\[
L = \lambda W_{sys}
\]

For example, if there are 20 requests in the system on average and steady throughput is 5 requests/second, average time in the system is 4 seconds. This formula applies to stable systems when quantities are measured over the same scope. It does not isolate CPU waiting time alone; time in the system can include ready wait, CPU service, and I/O blocking.

## 18. Choosing an Algorithm by Goal

| Algorithm | Style | Strengths | Risks / Limitations |
|---|---|---|---|
| FCFS | Usually non-preemptive | Simple, arrival order | Convoy effect, poor response time for late short jobs |
| SJF | Non-preemptive | Optimal average wait when bursts known | Requires burst prediction, long jobs can starve |
| SRTF | Preemptive | Good response for late short jobs | Frequent preemptions, can starve long jobs |
| Priority | Preemptive or non-preemptive | Expresses importance | Starvation, priority inversion |
| Round Robin | Preemptive | Fair turns, relatively even response | Small quantum adds overhead; large nears FCFS |
| Multilevel Queue | Multiple fixed queues | Clear workload classification | Low queues can suffer starvation |
| MLFQ | Multiple queues with feedback | Adapts to behavior | Many parameters, gameable if poorly designed |
| Fair-share | By group/weight | Shares resources by entitlement | Requires defining sensible groups and weights |
| EDF / RM | Real-time | Supports deadline goals | Requires timing model and schedulability analysis |

Do not choose an algorithm based on a single metric. For instance, SJF can lower average waiting time yet is unsuitable if long jobs must have guaranteed progress. RR can improve response time while adding overhead. Fair-share protects group entitlements but does not by itself guarantee deadlines.

### Evaluation Process

1. Identify workload types: interactive, batch, CPU-bound, I/O-bound, or real-time.
2. Identify goals: response, throughput, turnaround, fairness, or deadlines.
3. Measure a baseline with a representative workload.
4. Choose an appropriate algorithm or policy.
5. Measure averages, tail percentiles, starvation age, CPU shares, and overhead.
6. Test under increased load, when one group spawns many threads, and with slow I/O.
7. Adjust quantum, weights, priorities, or quotas in a controlled manner.
8. Repeat measurements under identical conditions to avoid drawing conclusions from a single run.

## 19. Common Misconceptions

- **Equating response time with turnaround time:** response ends at first run; turnaround ends at completion.
- **Counting blocked time in waiting time:** waiting time in CPU scheduling is time in the ready queue; blocked time must be measured separately.
- **Assuming high throughput means every request is fast:** a system can complete many tasks while still leaving some requests very slow.
- **Assuming 100% CPU utilization is always good:** the CPU may be spending excessive time on overhead or unproductive work.
- **Assuming fairness means equal CPU for every thread:** entitlement, weights, and runnable time matter; sharing may be by group.
- **Assuming smaller Round Robin quanta are always better:** overly small quanta increase context switches.
- **Assuming SJF is always best:** its average-waiting advantage rests on known bursts and ignores other goals.
- **Assuming low-priority tasks are guaranteed to run eventually:** this holds only with mechanisms like aging or appropriate bounded waiting.
- **Assuming single-core fairness automatically extends to multi-core:** multi-core adds load balancing, affinity, caches, and shared resources.
- **Assuming the scheduler can fix every performance bottleneck:** if an application is blocked by disk, network, or locks, changing the CPU scheduler may help very little.

## 20. Self-Check

1. Distinguish the ready queue and the blocked queue.
2. At what endpoint do response time and turnaround time differ?
3. Why does waiting time exclude time blocked on I/O?
4. Compute average waiting time for FCFS with three bursts 6, 2, 4 arriving together at 0.
5. Why does SJF reduce average waiting time in the example yet risk starvation?
6. How does SRTF react when a short job arrives while a long job is running?
7. What are the consequences of a quantum being too small or too large in Round Robin?
8. How does aging help mitigate starvation?
9. In what situation does priority inversion occur?
10. Why can sharing CPU per thread be unfair across users?
11. How does weight differ from quota?
12. Why can MLFQ favor interactive tasks?
13. When are EDF or RM more suitable than general time-sharing algorithms?
14. How do context switches affect throughput and cache locality?
15. Why must multi-core fairness consider both CPU affinity and load balancing?
16. Why should p95/p99 be tracked instead of only average response time?
17. How does Little's Law relate job count, throughput, and time in the system?

If you can accurately compute response, waiting, and turnaround times, explain quantum effects, and select policies based on workload and goals, you have mastered how to evaluate CPU scheduling systematically.

## Conclusion

The scheduler distributes the CPU among threads and processes, so its decisions affect responsiveness, waiting time, turnaround time, throughput, and fairness. Response time measures when service first begins; waiting time sums intervals spent in the ready queue; turnaround time runs from arrival to completion; throughput counts jobs completed in a period.

FCFS is simple but prone to the convoy effect; SJF/SRTF favor short bursts at the risk of starving long jobs; priority scheduling needs aging and priority-inversion handling; Round Robin balances turns with a quantum; MLFQ adapts to behavior; fair-share divides CPU by group and weight; real-time schedulers focus on deadlines. Proper evaluation requires measuring multiple metrics together, accounting for overhead and realistic workloads, rather than optimizing a single isolated number.
