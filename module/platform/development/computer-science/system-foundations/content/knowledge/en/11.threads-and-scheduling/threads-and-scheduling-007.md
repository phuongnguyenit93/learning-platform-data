# Multilevel Feedback Queues and Priority Adjustment

## 1. Why Are Multilevel Feedback Queues Needed?

A CPU scheduler must decide which runnable thread or process uses the CPU next. An interactive system needs quick responses when users press keys, send requests, or interact with the UI. Meanwhile, long computational tasks also need fair enough CPU time to finish.

If only a single Round Robin queue with a fixed quantum is used, every task is treated identically despite differing behaviors. A task that frequently waits for I/O may only need a brief CPU burst before yielding; a compute task may continuously exhaust its quantum. These two types have different needs.

**Multilevel Feedback Queue (MLFQ)** is a scheduling algorithm using multiple runnable queues with different priority levels. The scheduler adjusts a task's priority over time based on its observed CPU usage behavior. Tasks that frequently yield the CPU early can remain in high-priority queues; tasks that continually exhaust their allocated CPU share are moved to lower-priority queues.

MLFQ pursues three goals:

- Fast responsiveness for interactive and I/O-bound tasks.
- Still granting CPU time to CPU-bound tasks so they make progress.
- Dynamically adjusting priority without requiring applications to declare their workload type in advance.

In Computer Science System Foundations, this topic connects thread scheduling, preemption, context switching, CPU bursts, I/O waits, and resource fairness. MLFQ is an essential model for understanding how operating systems balance responsiveness against throughput and starvation.

## 2. Structure of MLFQ

MLFQ maintains multiple runnable queues. Each queue corresponds to a priority level; higher-priority queues are selected before lower-priority queues.

An illustrative configuration:

~~~text
Highest priority
    Q0  -> Round Robin, quantum 4 ms
    Q1  -> Round Robin, quantum 8 ms
    Q2  -> Round Robin, quantum 16 ms
    Q3  -> Round Robin, quantum 32 ms
Lowest priority
~~~

When selecting a task:

1. The scheduler finds the highest-priority queue that currently has runnable tasks.
2. It picks the task at the head of that queue according to the queue's internal policy.
3. It grants the CPU within the quantum, or until the task blocks, finishes, or is preempted.
4. It updates the priority level based on CPU consumed and the MLFQ policy.

Within each queue, Round Robin is a common choice. Some designs use other policies, such as FIFO in the lowest queue. The number of queues, quanta, and priority adjustment rules are algorithm parameters, not universal constants across all operating systems.

~~~mermaid
flowchart TD
    A["Runnable task"] --> B{"Highest-priority non-empty queue"}
    B --> C["Select task from queue"]
    C --> D["Run for up to quantum"]
    D --> E{"Task blocks, finishes, or exhausts quantum?"}
    E -->|Blocks| F["Move to event wait queue"]
    E -->|Finishes| K["Mark completed"]
    E -->|Quantum expired| G["Update CPU allotment"]
    E -->|Preempted| J
    G --> H{"Allotment at this level exhausted?"}
    H -->|Yes| I["Demote to lower queue"]
    H -->|No| J["Keep current priority level"]
    I --> A
    J --> A
    F -->|Event completed| A
~~~

## 3. Foundational Rules

An MLFQ must clearly specify at least five policies:

1. How many priority queues exist?
2. Which algorithm does each queue use to select tasks?
3. How long is the quantum at each level?
4. When is a task demoted to or promoted from a queue?
5. How are low-priority tasks prevented from starving?

### 3.1. Higher Priority Runs First

If Q0 has a runnable task and Q2 also has a runnable task, the scheduler selects Q0. When a task in a higher-priority queue becomes runnable, the scheduler can preempt a currently running task from a lower queue at an appropriate scheduling point.

This keeps an interactive task waking up from I/O from waiting behind an entire CPU-bound job in a lower queue.

### 3.2. Round Robin Within the Same Level

Tasks at the same priority level typically share the CPU via Round Robin. Each task receives a quantum; if the quantum expires while it remains runnable, it is placed at the tail of that same-level queue or handled according to the scheduler's specific policy.

Round Robin within a level ensures progress for peers of equal priority. It does not guarantee every task completes at the same time, since tasks may have different CPU bursts, block durations, and wakeup frequencies.

### 3.3. Quanta Are Usually Longer at Lower Priorities

Short quanta in upper queues allow interactive tasks to run promptly and yield the CPU quickly. Longer quanta in lower queues reduce context-switch overhead for long computational tasks.

For instance, a CPU-bound task in Q3 might run in 32 ms slices, whereas a task in Q0 runs for at most 4 ms before the scheduler re-evaluates. This is a design choice: overly short quanta add overhead, while overly long quanta increase response time.

## 4. Quantum and CPU Allotment Are Different

Two parameters are often confused:

- **Quantum (time slice):** maximum CPU time for a single continuous run before the scheduler considers switching tasks.
- **CPU allotment:** total CPU budget a task is allowed to consume at a priority level before being demoted.

For example, Q0 has a 4 ms quantum and an 8 ms allotment. A task can get two 4 ms turns in Q0. Once total CPU used at this level reaches 8 ms, it is moved down to Q1.

Allotment can be tracked across multiple quanta and multiple block/wakeup cycles. If only single-turn runtime were counted, a task could repeatedly yield right before its quantum expired to avoid demotion.

### 4.1. Why Is Allotment Needed?

Suppose a CPU-bound task always consumes its full quantum. It needs to be gradually moved down to lower queues so newly arriving interactive tasks can be served promptly.

If the scheduler only demotes when a task runs through one continuous quantum, a task could game the rule by yielding or doing tiny I/O right before the quantum finishes. Cumulative allotment lets the scheduler detect total CPU consumed at that level.

### 4.2. When a Task Blocks Before Exhausting Its Quantum

An I/O-bound task typically runs briefly and then waits for disk, network, or an event. It may leave the CPU before using up its quantum. MLFQ usually treats this behavior as a sign that the task needs fast responsiveness and can keep its current priority level.

Specific rules vary across variants. One design keeps priority unchanged while still deducting consumed CPU from allotment; another adjusts based on I/O wait time or events. The crucial point is preventing repeated brief blocks from becoming a free bypass around demotion.

## 5. Priority Promotion and Demotion

### 5.1. Demotion: Moving to a Lower Queue

When a task exhausts its CPU allotment in the current queue, the scheduler moves it to a lower-priority queue.

This is how MLFQ approximates identifying CPU-bound tasks: tasks that continually demand CPU and rarely yield before allotment runs out gradually descend to lower levels.

Demotion does not mean a task stops or loses the right to run. When higher queues are empty, it still receives CPU according to its current level's policy.

### 5.2. Promotion: Moving to a Higher-Priority Queue

Some variants promote a task when it waits too long, experiences an interactive event, or under a feedback policy. Promotion prevents tasks from getting permanently stuck in low queues.

Promotion needs clear rules:

- When is a task eligible for promotion?
- Should it rise by one level or return to the highest queue?
- Is CPU allotment at the new level reset or retained?
- How do we prevent a task from generating fake events to stay at high priority?

There is no single promotion rule for all MLFQs. Some designs rely primarily on periodic priority boosts rather than per-task promotion.

### 5.3. Aging: Increasing Priority by Waiting Time

**Aging** is a technique that adjusts priority based on how long a task has waited. If a task in a low queue waits too long, the scheduler can raise its priority.

Aging reduces starvation risk when high-priority queues are continuously busy. The increment size and check interval must be chosen so long-waiting tasks get a chance to run without erasing the benefits of priority layering.

## 6. Periodic Priority Boost

A simple way to prevent starvation is to periodically move unfinished tasks back to the highest priority level. Blocked tasks retain their waiting state; when their event finishes, they enter the highest queue per the boost policy. This mechanism is usually called a **priority boost**.

Example:

~~~text
Every T seconds:
    move eligible tasks to Q0
    reset allotment counters per policy
~~~

After a boost, the scheduler re-observes CPU behavior:

- Interactive tasks continue blocking early and stay at high levels.
- CPU-bound tasks continue exhausting allotment and get demoted.

Priority boosts give low-level tasks periodic opportunities, though if the interval is too short, CPU-bound tasks keep returning to Q0 and degrade responsiveness. If the interval is too long, worst-case waiting time for low-priority tasks increases.

### 6.1. Aging vs. Priority Boost

| Mechanism | How It Works | Considerations |
|---|---|---|
| Aging | Raises priority of tasks that wait long | Requires tracking wait time and choosing thresholds |
| Priority boost | Periodically moves a group or all eligible tasks to high level | Easy to implement, but can create contention bursts in Q0 |
| Event-based promotion | Elevates when task has interactive events or I/O completion | Can be exploited if CPU allotment is not tracked |

Mechanisms can be combined. The objective is setting a reasonable bound on wait times while preserving responsiveness for tasks needing quick service.

## 7. MLFQ Example with CPU-Bound and I/O-Bound Tasks

Suppose there are three queues:

| Queue | Priority | Quantum | CPU allotment |
|---|---:|---:|---:|
| Q0 | Highest | 4 ms | 8 ms |
| Q1 | Medium | 8 ms | 16 ms |
| Q2 | Lowest | 16 ms | 32 ms |

Assume Q0 and Q1 use Round Robin; Q2 also uses Round Robin in this example. A CPU-bound task `Pcpu` continuously needs the CPU. An interactive task `Pio` repeatedly wakes up, runs briefly, and blocks for I/O.

### 7.1. CPU-Bound Task Gradually Descends

| Time | Task | Queue | Event |
|---|---|---|---|
| 0–4 ms | Pcpu | Q0 | Exhausts first quantum |
| 4–8 ms | Pcpu | Q0 | Total Q0 allotment reaches 8 ms; demoted to Q1 |
| 8–16 ms | Pcpu | Q1 | Uses 8 ms quantum; 8 ms allotment left in Q1 |
| 16–17 ms | Pio | Q0 | Pio wakes up; higher priority preempts Pcpu, runs 1 ms, then blocks on I/O |
| 17–25 ms | Pcpu | Q1 | Resumes; Q1 allotment reaches 16 ms and demotes to Q2 |

This example shows MLFQ identifying `Pcpu` via cumulative CPU usage. `Pio` is served promptly when it becomes runnable at high priority.

### 7.2. Interactive Tasks Can Retain High Priority

Suppose `Pio` runs 1–2 ms and then waits for keyboard, disk, or network reply. When it blocks, the CPU is given to another task. When the event finishes, `Pio` returns to the runnable queue.

If the policy keeps priority unchanged when blocking early and allotment is not exhausted, `Pio` continues being served in Q0. Consequently, it does not have to wait for CPU-bound tasks already in Q2 to finish all their work.

MLFQ does not know for certain whether a task is "interactive." It merely observes CPU usage and blocking behavior, using that behavior as a signal to adjust priority.

## 8. Preventing Starvation and Ensuring Progress

**Starvation** happens when a runnable task waits indefinitely because other tasks are continually prioritized ahead of it.

MLFQ has an inherent starvation risk: if Q0 always has tasks, Q2 might never be chosen. Aging or priority boosts give low-level tasks a path back to higher levels.

### 8.1. Waiting Time and Fairness

Do not measure only average CPU time. Observe:

- Waiting time: total time a task is runnable without receiving CPU.
- Response time: time from when a task enters the system until first CPU allocation. For interactive tasks that ran previously, wake-up latency from becoming runnable after I/O to next execution can be measured separately.
- Turnaround time: time from entering the system to completion.
- CPU share: fraction of CPU received by a task or task group.
- Number of preemptions and queue transitions.

A scheduler with great response time for interactive tasks can still be unfair to batch tasks without aging or wait-time bounds.

### 8.2. Fairness Does Not Mean Equal CPU for Every Task

One task may block most of the time and need only brief CPU; another task needs continuous CPU. MLFQ aims to respond based on behavior while still ensuring progress, not necessarily dividing CPU equally across all processes.

If CPU must be shared fairly among users, groups, or containers, the scheduler may need group allocation, weights, or quotas beyond basic MLFQ.

## 9. Gaming the Scheduler and Anti-Gaming Design

A classic issue is a task intentionally yielding the CPU right before its quantum expires to avoid demotion, despite having large total CPU demand.

Example:

~~~text
Q0 quantum = 4 ms
Task runs 3.9 ms
Task calls yield or performs tiny I/O
Task returns to Q0
Repeat
~~~

If the scheduler looks only at individual runs, the task can stay at high priority indefinitely.

Ways to mitigate gaming:

- Track cumulative CPU allotment per level, not just the current turn's quantum.
- Account for runtime accumulated before blocking or yielding.
- Bound promotion based on wait time and CPU usage history.
- Use controlled periodic boosts rather than unconditionally elevating priority after every I/O.
- Observe behavior over a sufficiently long time window to avoid being fooled by short bursts.

Policy must stay balanced: if every yield is penalized too harshly, genuinely interactive tasks may be demoted even though they legitimately wait on external events.

## 10. MLFQ and Preemption

MLFQ is usually paired with a preemptive scheduler. If a task in a lower queue is running and a task in a higher queue becomes runnable, the scheduler can reclaim the CPU from the lower task to run the higher task.

Preemption improves response time but incurs overhead:

- Context switching saves and restores execution state.
- CPU caches can be affected when switching between tasks.
- The scheduler must update queues and timers.
- Too many context switches reduce CPU available for useful work.

Short quanta increase how often the scheduler re-evaluates choices. Long quanta reduce overhead but force higher-priority tasks to wait longer if preemption is absent.

### 10.1. Quantum Preemption vs. Priority Preemption

Two distinct events:

- **Quantum expiration:** the task used up its time slice at the current level; the scheduler picks the next task per queue policy.
- **Priority preemption:** a higher-priority task becomes runnable; a running lower-level task can be preempted before its quantum expires.

Being preempted by higher priority does not mean the task exhausted its allotment. CPU accounting must reflect actual execution time consumed.

## 11. Comparing MLFQ with Other Algorithms

| Algorithm | Task Selection | Priority Adjustment | Strengths / Limitations |
|---|---|---|---|
| FCFS | First arrived runs first | None | Simple; long tasks can make short tasks wait long |
| Round Robin | Alternates within one queue | None | Simple CPU sharing; quantum affects response and overhead |
| Fixed-priority scheduling | Highest-priority queue runs first | Priority usually fixed | Good when priority classes are known upfront; can starve |
| Multilevel Queue | Multiple queues by task class | Usually no behavioral feedback | Clear classification; tasks rarely change class |
| MLFQ | Multiple queues with behavioral feedback | Has demotion, promotion, aging/boost | Flexible; needs parameter tuning and anti-gaming |
| Proportional-share / fair scheduling | Allocates CPU by weight or fairness | By sharing policy | Useful for fairness; does not inherently prioritize response like MLFQ |

### 11.1. Multilevel Queue vs. Multilevel Feedback Queue

**Multilevel Queue (MLQ)** classifies tasks into queues by predefined classes, such as foreground and background. Tasks generally remain in their assigned queue.

**MLFQ** lets tasks move between queues based on CPU behavior, waiting time, or events according to policy. The word "Feedback" refers to the feedback loop: the scheduler observes how a task uses CPU and adjusts its priority accordingly.

## 12. MLFQ and Schedulers in Modern Operating Systems

MLFQ is a very useful model for learning how schedulers balance responsiveness and fairness. However, do not assume every modern operating system implements textbook MLFQ verbatim.

For example:

- Linux used the Completely Fair Scheduler (CFS) across many traditional kernel versions for normal tasks; starting with Linux 6.6, the fair scheduling class integrated EEVDF, continuing and gradually replacing CFS's task selection approach. Real-time and deadline policies use separate scheduling classes.
- Windows uses dynamic priority for many normal threads, incorporating priority adjustments based on events and base levels; exact policy details differ from textbook MLFQ.
- Operating systems can combine multiple scheduling classes, resource groups, CPU affinity, and custom priority rules.

Accordingly, MLFQ should be seen as an algorithmic model for understanding priority feedback principles. When analyzing a specific OS, inspect the documentation and running scheduler version rather than inferring from algorithm names.

## 13. Multiple CPUs and Per-Core Queues

Basic MLFQ examples usually assume one CPU for simplicity. On multi-core machines, the scheduler must also decide which CPU a task runs on.

Several issues arise:

- Each CPU may have its own run queue to reduce lock contention.
- Tasks may be migrated across CPUs for load balancing.
- CPU affinity and cache locality can make task migration costly.
- Priority must be interpreted consistently when multiple CPUs select tasks.
- A high-priority task may need to preempt a task on another CPU depending on design.

Multi-core MLFQ requires additional queue synchronization and load balancing. A single global queue is easy to describe but causes contention when many cores access it concurrently.

## 14. Choosing Parameters and Evaluating MLFQ

No single parameter set is optimal for every workload. When designing or simulating MLFQ, specify:

1. Number of priority levels.
2. Quantum per level.
3. CPU allotment per level.
4. Policy when a task blocks or yields.
5. Promotion and demotion rules.
6. Priority boost period or aging threshold.
7. Lowest-queue policy.

### 14.1. Quantum Too Short

- Context switches happen frequently.
- Scheduler and cache overhead increase.
- Long computational tasks are fragmented excessively.

### 14.2. Quantum Too Long

- Interactive tasks may wait a long time.
- Response time rises when newly runnable high-priority tasks wait.
- Behavior within a level can resemble FCFS more closely.

### 14.3. Boost Too Frequent or Too Infrequent

Boosting too often keeps returning CPU-bound tasks to high levels, reducing the value of layering. Boosting too rarely leaves low-level tasks waiting long and raises starvation risk.

### 14.4. Evaluation Metrics

| Goal | Metrics to Observe |
|---|---|
| Interactive response | Response time p50/p95/p99 |
| Job completion | Turnaround time |
| Fairness | Waiting time, CPU share, maximum waiting time |
| CPU efficiency | Throughput, CPU utilization |
| Scheduling cost | Context switch rate, scheduler overhead |
| Priority stability | Promotion/demotion counts and task distribution across queues |

Test across diverse workloads: CPU-bound, I/O-bound, short bursts, mixed workloads, and adversarial workloads that yield right before quantum expiration. Measure both averages and tails to catch starved tasks.

## 15. Simulating an MLFQ Policy

A simple simulator can maintain:

- A deque for each priority level.
- Quantum and allotment for each level.
- CPU time used by each task at its current level.
- Task states: runnable, running, blocked, or finished.
- Wakeup timestamps after I/O.

Pseudocode:

~~~text
while unfinished tasks remain:
    if priority boost interval reached:
        move eligible tasks to high level per policy

    q = highest-priority non-empty queue
    task = dequeue head of q
    budget = min(quantum[q], allotment_remaining(task, q))

    run task until:
        - budget exhausted,
        - task blocks,
        - task finishes,
        - or preempted by higher-priority task

    update actual CPU time consumed

    if task finished:
        mark completed
    if task blocked:
        move to event wait queue
    if task still runnable and allotment at q exhausted:
        demote task to lower q
    if task still runnable and allotment not exhausted:
        place task at appropriate position in q
~~~

This is a simulation skeleton, not a complete specification of every MLFQ. A simulator must accurately handle arrivals, I/O completions, preemption, tie-breaking, and CPU time accounting.

### 15.1. Verifying an Execution Schedule

When checking a simulation, verify:

- Tasks in higher queues are not bypassed while runnable.
- Tasks at the same level obey queue policy.
- CPU allotment is accumulated properly across multiple runs.
- Blocked tasks are not charged CPU time while waiting for I/O.
- Woken tasks enter the proper level per chosen rules.
- Aging/boosts genuinely give long-waiting tasks opportunities to run.
- No task is demoted or promoted solely because it was preempted before using the corresponding CPU.

## 16. Distinguishing Starvation, Priority Inversion, and Deadlock

These three issues can appear together in concurrent systems, yet have different root causes:

- **Starvation:** a runnable task repeatedly fails to get CPU because other tasks are prioritized ahead of it.
- **Priority inversion:** a high-priority task must wait for a resource held by a low-priority task; medium-priority tasks can prolong the delay.
- **Deadlock:** tasks wait on one another in a resource cycle and cannot proceed.

MLFQ can mitigate starvation via aging or priority boosts. It does not by itself resolve priority inversion caused by mutexes. Operating systems or runtimes can use priority inheritance or priority ceiling to handle certain priority inversion cases.

Deadlock requires analyzing resource wait relationships, lock ordering, and cycle detection or avoidance; changing priority queues does not unlock held locks.

## 17. Common Design Mistakes and Misconceptions

| Misconception or Bad Practice | Consequence | Correct Understanding |
|---|---|---|
| Treating quantum and allotment as the same | Tasks can evade demotion by yielding early | Track total CPU consumed at each level |
| Always putting tasks returning from I/O into Q0 | Tasks can abuse brief I/O to keep priority | Define clear wakeup rules and account allotment |
| No aging or boost | Tasks in low queues can starve | Put mechanisms in place to bound wait times |
| Using identical quantum across all levels without reason | Loses balance between response and overhead | Choose quanta per level's goal and measure |
| Demoting immediately upon preemption | Tasks can be demoted without consuming enough CPU | Charge only CPU time actually consumed |
| Assuming MLFQ knows exact application type | Scheduler only infers from observed behavior | Treat classification as a heuristic |
| Thinking MLFQ solves all priority problems | Priority inversion and deadlock still exist | Use proper locking and synchronization primitives |
| Assuming Linux/Windows use textbook MLFQ verbatim | Misunderstanding real schedulers | Check scheduling classes and OS version |

## 18. Self-Check

1. In what capability does MLFQ differ from Multilevel Queue?
2. Why are I/O-bound tasks typically kept in high-priority queues?
3. How do quantum and CPU allotment differ?
4. Why must allotment be accumulated across multiple runs?
5. When is a CPU-bound task demoted?
6. What problem do aging and periodic priority boosts solve?
7. How can a task game the scheduler by yielding before its quantum expires?
8. When a Q0 task becomes runnable, what can happen to a task currently running in Q2?
9. What trade-off do overly short vs. overly long quanta create?
10. Why is basic MLFQ harder to implement on multi-core machines?
11. Does MLFQ automatically solve priority inversion?
12. Which metrics should be used to evaluate response time and fairness?

**Suggested answers:** MLFQ lets tasks move across queues via feedback; I/O-bound tasks block early and need quick response; quantum is one run slice while allotment is total CPU at a level before demotion; cumulative allotment counters early yields used to evade demotion; CPU-bound tasks are demoted when they exhaust allotment; aging/boosts prevent starvation; early yields can fool rules that inspect only one quantum; a Q0 task can preempt a Q2 task; short quanta increase context switches while long quanta raise response time; multi-core requires run-queue synchronization and load balancing; MLFQ does not handle priority inversion by itself; measure response percentiles, waiting time, turnaround, CPU share, and scheduler overhead.

## 19. Conclusion

Multilevel Feedback Queue organizes runnable tasks into multiple priority queues and adjusts their positions based on observed CPU usage behavior. Quantum governs the length of a single turn, whereas CPU allotment governs total CPU used at a level before demotion. Tasks that block early can keep high priority for quick responsiveness; tasks that continuously consume CPU gradually move down to lower queues. Aging and periodic priority boosts give long-waiting tasks a chance to run, while cumulative allotment tracking curbs scheduler gaming. MLFQ is a flexible model requiring careful selection of quanta, allotments, and promotion policies; proper evaluation requires monitoring response time, fairness, throughput, and scheduling overhead together.
