# Priority, Fairness, and Starvation Risk

## 1. Why Must a Scheduler Balance Priority and Fairness?

A system typically has multiple threads, processes, or tasks wanting to use the CPU at the same time. At any given moment, the number of execution units ready to run may exceed the number of logical CPUs available to serve them concurrently. The scheduler must decide which job runs first, which jobs must wait, and how much processing time each job receives.

**Priority** expresses the relative importance of an execution unit under system policy. **Fairness** describes how opportunities or resources are shared among eligible units. **Starvation** occurs when a unit continually fails to receive the resources it needs over an extended period because other units are always served ahead of it.

These three concepts are closely related yet not synonymous. A strict priority policy may serve critical tasks very well while starving low-priority tasks. A fair CPU-sharing policy can improve progress across all tasks yet fail to meet strict deadlines for a real-time control loop.

This lesson belongs to the **Scheduling** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtimes** module. Within this module, a runtime refers to the runtime of programs and software in general, not belonging to any single programming language. Scheduling can be performed by an operating system, hypervisor, runtime, task controller, or RTOS; specific priority levels and policies depend on the platform.

After this lesson, learners will be able to:

- Explain priority, fairness, and starvation.
- Distinguish static priority, dynamic priority, preemptive, and cooperative scheduling.
- Understand criteria for measuring fairness and scheduling quality.
- Recognize starvation and mitigation techniques such as aging.
- Analyze priority inversion and inheritance/ceiling mechanisms.
- Distinguish general-purpose scheduling goals from real-time requirements.
- Understand the effects of multi-core CPUs, affinity, resource groups, and CPU limits.

## 2. Schedulable Units and Ready State

The unit selected by a scheduler can be a thread, process, task, fiber, or a runtime-managed execution unit. Not every system schedules the exact same kind of object directly:

- An operating system may schedule kernel threads.
- A runtime may schedule coroutines or lightweight tasks onto a set of worker threads.
- An RTOS may schedule tasks by priority level and wait state.
- A hypervisor may allocate CPU to virtual machines or virtual CPUs, while the guest OS runs its own scheduler inside.

A unit only competes for the CPU when it is **runnable/ready**. A unit blocked waiting on I/O, a lock, or an event usually does not sit in the run queue until its wait condition is satisfied. Therefore, when evaluating whether a task is served fairly, you must verify whether it was actually ready to run during the measured interval.

~~~mermaid
stateDiagram-v2
    [*] --> Ready: eligible to run
    Ready --> Running: scheduler picks
    Running --> Ready: preempt / yield CPU
    Running --> Waiting: wait on I/O / lock / event
    Waiting --> Ready: wait condition satisfied
    Running --> Finished: complete
    Finished --> [*]
~~~

A task waiting on the network for 5 seconds is not necessarily being treated unfairly by the scheduler if it was not runnable during that time. Conversely, a task that stays continuously runnable yet receives no CPU for a long time is a sign worth investigating.

## 3. What Is Priority?

Priority is an attribute or value used by a scheduling policy to decide service order. Systems may represent priority using numbers, groups, classes, or custom policies. There is no universal numeric convention across platforms: in some systems a smaller number means higher priority, while others use larger numbers.

Priority can apply at multiple levels:

- Thread or task priority level.
- Process scheduling class.
- CPU weight of a group or container.
- Priority of an interrupt or real-time task.
- Request priority within an application queue.

A high-priority task is usually selected ahead of a low-priority task when both are runnable and policy permits. However, high priority does not guarantee immediate execution: it can still be blocked by locks, I/O, CPU quotas, affinity, group limits, or even higher-priority tasks.

### 3.1. Priority Is Not Simply Business Importance

A task important to users does not automatically need the highest CPU priority. If every operation is assigned high priority, the priority hierarchy loses meaning and background tasks can starve.

When designing priorities, identify which tasks genuinely require fast responses, which need steady throughput, which have deadlines, and which can wait. Priority should reflect concrete operational requirements, not just a subjective sense of "importance."

## 4. Static Priority and Dynamic Priority

### 4.1. Static Priority

Static priority is assigned upfront or changes very little during execution. For instance, a critical control task might always sit at a higher level than a logging task.

Advantages:

- Easier to analyze and predict when the task set and execution times are known.
- Suitable for embedded/real-time systems with clear layering.
- Behavior is relatively stable and easy to explain.

Trade-offs:

- Low-priority tasks can wait a very long time if high-priority load is continuous.
- A misassigned priority can affect the entire system.
- Difficult to adapt when workload characteristics shift.

### 4.2. Dynamic Priority

Dynamic priority can change over time or based on state. The scheduler may adjust it based on wait time, recent CPU usage, interactivity, deadlines, or group policies.

For example, a task that has waited a long time may receive a temporary priority boost; a task that recently consumed heavy CPU may be adjusted to give other tasks a turn. Some systems use multiple priority classes with boost/decay mechanisms.

The advantage is better adaptation to changing loads and potential reduction in starvation. In return, behavior is harder to predict if adjustment rules are complex; priority oscillation or priority gaming must be avoided.

| Criterion | Static Priority | Dynamic Priority |
| --- | --- | --- |
| Assignment | Fixed or rarely changed. | Adjusted by state/policy. |
| Ease of analysis | Often easier when load is known ahead of time. | Requires analyzing adjustment rules. |
| Adaptability | More limited. | Can adapt to load and wait times. |
| Starvation | Can occur if high-priority tasks stay busy. | Can be reduced with aging/boosting, though not automatically guaranteed. |

## 5. Preemptive and Cooperative Scheduling

Priority determines relative preference between tasks; preemption determines whether the scheduler can take the CPU away from a running task.

### 5.1. Preemptive Scheduling

In **preemptive scheduling**, the system can pause a running task to switch the CPU to another task. This can happen when a quantum expires, a higher-priority task appears, or a policy-driven scheduling event occurs.

Advantages:

- High-responsiveness tasks can run sooner.
- An uncooperative or long-running task does not necessarily hold the CPU forever.
- CPU time can be divided using time slices and priority policies.

Trade-offs:

- Increases context-switch counts and coordination overhead.
- Concurrent code must tolerate being paused at many points.
- Can increase lock contention or priority inversion.

### 5.2. Cooperative Scheduling

In **cooperative scheduling**, a task generally continues running until it voluntarily yields control, waits on an event, or finishes. The runtime can switch to another task when the current task yields or awaits a non-blocking operation.

The advantage is that switch points can be easier to control in certain runtimes and coordination overhead can be low. The disadvantage is that one task failing to yield can delay all other tasks on the same worker.

### 5.3. Priority and Preemption Are Two Separate Axes

A scheduler can use priorities while switching tasks only at yield points; another scheduler can preempt by quantum and select tasks by fairness/weight rather than strict priority.

Do not equate "high priority" with "preemptive," or "cooperative" with "no priority." They are distinct design choices.

## 6. Fairness in Scheduling

Fairness is how CPU execution opportunities are distributed across eligible tasks. "Fair" does not necessarily mean every task receives the exact same number of CPU cycles. Tasks with different weights, deadlines, or needs may receive different allocations by policy.

Several interpretations exist:

- **Equal-share fairness:** units in the same group/condition receive roughly equal CPU shares.
- **Weighted fairness:** higher-weight units receive larger CPU shares proportional to policy.
- **Proportional fairness:** balances individual unit utility against overall sharing.
- **Group fairness:** ensures a process group or tenant receives its allocated share, then subdivides within the group.

### 6.1. Example of Weighted CPU Sharing

Suppose one CPU has 100 time units to divide among three runnable groups with weights 1, 2, and 1. If a weighted share policy allocates strictly proportionally within the observation window, the target splits are:

| Group | Weight | Target Share | CPU in 100 Units |
| --- | ---: | ---: | ---: |
| A | 1 | 25% | 25 |
| B | 2 | 50% | 50 |
| C | 1 | 25% | 25 |

This is an idealized example. Real schedulers may allocate in small slices and adjust for runnable duration, quotas, affinity, load levels, and other constraints. Ratios do not imply exact precision over every short time window.

### 6.2. Task Fairness vs. Group Fairness

If one application spawns 100 threads while another spawns 1 thread, per-thread fair sharing can cause the application with more threads to receive a larger overall CPU share. A system aiming for fairness across applications can allocate CPU by process, user, cgroup, container, or group, and then subdivide internally.

Therefore, you must define the unit of fairness: thread, process, user, service, container, or tenant. Choosing the wrong unit can incentivize spawning extra threads to grab more CPU.

## 7. Measuring Fairness and Scheduling Quality

No single metric captures every aspect. A scheduler can be fair in CPU share yet still impose high response latency on certain tasks.

| Metric | Meaning |
| --- | --- |
| **CPU share** | Fraction of CPU time each task/group receives while runnable. |
| **Waiting time** | Time an execution unit spends ready yet not running. |
| **Response time** | Time from request arrival until response begins. |
| **Turnaround time** | Time from when work is received until completion. |
| **Throughput** | Number of jobs completed per unit of time. |
| **Deadline miss** | Count or rate of jobs failing to finish before their deadlines. |
| **Jitter** | Variance in response time or execution timing. |
| **Maximum wait** | Longest wait time of a runnable unit within the observation window. |

A fairness measurement needs to specify the time window, input load, permitted CPU count, and runnable state. If a task spends most of its time blocked, low CPU share alone does not prove it is being starved.

### 7.1. Jain's Fairness Index

In certain resource allocation analyses, Jain's fairness index can be used:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_{i=1}^{n}x_i)^2}{n\sum_{i=1}^{n}x_i^2}
\]

Here \(x_i\) is the amount of resource unit \(i\) receives over the same measurement window, assuming appropriately selected values and unit sets. The index ranges from \(1/n\) to \(1\) when \(x_i\) are non-negative and not all zero. Values closer to 1 indicate a more uniform distribution under this metric.

This index has no knowledge of desired weights, deadlines, or differing task needs. Consequently, it should not be used alone to evaluate whether a scheduler satisfies system requirements.

## 8. Starvation: Tasks Denied Resources

**Starvation** occurs when a runnable unit continually fails to receive enough resources to make progress because policy or contention consistently favors other units ahead of it.

For instance, a scheduler uses strict priority. A low-priority task stays ready to run, yet higher-priority tasks continually arrive and occupy the CPU. If the high-priority load never subsides, the low-priority task can wait indefinitely.

~~~mermaid
flowchart TD
    A["Low-priority task is runnable"]
    B["High-priority tasks arrive continuously"]
    C["Scheduler always picks high-priority tasks"]
    D["Low-priority task keeps waiting"]
    E["Extended wait time / starvation"]
    A --> B --> C --> D --> E
    D --> B
~~~

Starvation does not occur only on the CPU:

- A thread continually fails to acquire a mutex because other threads are granted the lock first.
- Queued requests are repeatedly bypassed by high-priority requests.
- A low-weight tenant is starved of resources by other groups.
- Background tasks do not receive enough I/O bandwidth or pool slots.

### 8.1. Starvation vs. Deadlock

| Characteristic | Starvation | Deadlock |
| --- | --- | --- |
| System progress | Other tasks can still make progress. | A group of tasks is stuck due to a circular dependency or unresolvable wait condition. |
| Root cause | Priority/allocation policy or prolonged contention. | Resource wait chain forms a cycle or unrecoverable state. |
| Self-resolution | May resolve when load or service order changes. | Usually requires state change, task cancellation, or external intervention. |
| Example | Low task continually bypassed by high tasks. | A holds lock 1 waiting for lock 2; B holds lock 2 waiting for lock 1. |

A system can have zero deadlocks yet still be unresponsive because a critical task is suffering starvation.

## 9. Aging: Boosting Priority Over Wait Time

**Aging** is a technique that adjusts priority based on wait time. The longer a task waits, the more its priority is gradually increased so it eventually gets a chance to surpass newer or less-delayed tasks.

Conceptual example:

~~~text
effective_priority =
    base_priority + aging_bonus(wait_time)

aging_bonus increases as wait_time grows,
subject to scheduler bounds and rules.
~~~

If the system uses larger numbers for higher priority, the formula above applies; if the convention is reversed, the calculation must be inverted accordingly.

Advantages:

- Reduces the risk of low-priority tasks waiting indefinitely.
- Improves maximum wait under certain policies.
- Allows high-priority work to go first in the short term while ensuring long-waiting tasks are eventually promoted.

Trade-offs:

- Long-waiting tasks can alter expected service ordering.
- Requires bounding the boost and handling tasks that alternate rapidly between blocked and runnable.
- Aging does not solve every case, such as an indefinitely held resource or a task unable to run due to deadlock.

## 10. Fair Queueing, Round-Robin, and Weighted Round-Robin

Some policies share CPU time by granting time slices to units in rotation or by weight.

### 10.1. Round-Robin

Round-robin places runnable units in a queue and grants each unit one quantum in turn. When the quantum expires, the task is moved to the back of the queue if still runnable.

The advantage is simplicity and relatively bounded wait times when the number of units and quantum are finite. The trade-off is that too small a quantum increases context switches; too large a quantum increases response time for newly arriving tasks.

### 10.2. Weighted Round-Robin

Weighted round-robin allocates turns or time amounts proportional to weights. A group with weight 2 may receive roughly twice as many turns or CPU time as a group with weight 1 within an appropriate cycle.

### 10.3. Fair Queueing and Virtual Runtime

Some schedulers track CPU received, weights, and virtual runtime to pick the unit that is furthest behind its target share. The idea is to keep allocation skew small over time rather than picking strictly by a rigid priority level.

Exact algorithms vary across operating systems and runtimes. Names like fair scheduler do not mean every thread always receives equal time; fairness is typically defined by weights and group scopes.

## 11. Priority Inversion: High Priority Waiting on Low Priority

**Priority inversion** occurs when a high-priority task is blocked on a resource currently held by a low-priority task. In some situations, a medium-priority task can occupy the CPU, preventing the low-priority task from running to release the resource; consequently, the high-priority task keeps waiting.

Example:

1. Task L (low priority) acquires mutex M.
2. Task H (high priority) needs M and blocks.
3. Task M (medium priority) becomes runnable and occupies the CPU.
4. L cannot run to release M.
5. H remains blocked despite having the highest priority of the three.

~~~mermaid
sequenceDiagram
    participant L as Task L (low)
    participant M as Task M (medium)
    participant H as Task H (high)
    L->>L: Lock mutex M
    H->>L: Needs mutex, blocked
    M->>M: Granted CPU by scheduler
    Note over L,H: L cannot run to release lock; H must wait
    M->>M: Finishes its slice of work
    L->>L: Resumes and releases mutex
    L-->>H: Mutex ready
    H->>H: Resumes work
~~~

Priority inversion is not necessarily a bug in the mutex implementation; it is a consequence of how priorities interact with synchronization primitives. In systems with deadlines, lock wait times can delay critical tasks.

## 12. Priority Inheritance

**Priority inheritance** is a mechanism that temporarily elevates the priority of a task holding a mutex to the level needed to serve a high-priority task waiting on that mutex. Upon releasing the lock, the lock holder can revert to its original priority or a priority computed from any other locks it still holds.

In the L/H/M example:

1. L holds the mutex.
2. High-priority H blocks needing the mutex.
3. The system temporarily elevates L's priority to H's level.
4. L is selected to run ahead of M, finishes its critical section, and releases the mutex.
5. H acquires the mutex and continues.
6. L returns to its appropriate priority once inheritance is no longer needed.

~~~mermaid
flowchart TD
    A["L holds mutex"]
    B["High-priority H waits on mutex"]
    C["L inherits H's priority"]
    D["L runs to finish critical section"]
    E["L releases mutex"]
    F["H continues"]
    G["L returns to appropriate priority"]
    A --> B --> C --> D --> E --> F
    E --> G
~~~

Priority inheritance mitigates certain forms of inversion, but does not automatically eliminate deadlocks, long lock-hold durations, or other wait sources. If a task holds multiple mutexes, inheritance rules can be complex and depend on the RTOS/OS.

## 13. Priority Ceiling

The **priority ceiling protocol** assigns a ceiling priority to a resource or mutex based on the set of tasks that can use it. When a task locks the resource, the system can elevate its priority to the ceiling according to protocol rules.

The goal is to constrain priority inversion, and in certain real-time models it enables bounded blocking analysis. Multiple ceiling protocol variants exist; locking rules, priority elevation, and blocking conditions differ across RTOSes.

Priority ceiling requires knowing or estimating the set of tasks using a resource and their priorities. Misconfiguration can assign an inappropriate priority to a task or cause unnecessary blocking.

### 13.1. How Do Inheritance and Ceiling Differ?

| Mechanism | How It Works | Points to Note |
| --- | --- | --- |
| Priority inheritance | The lock holder is elevated to the priority of the waiting task. | Elevation depends on waiters and lock chains. |
| Priority ceiling | The resource has a ceiling; a locking task can be elevated to the configured ceiling. | Requires configuring the ceiling accurately for all tasks that may use the resource. |

Both mechanisms aim to control inversion in locking contexts, but exact semantics must follow platform documentation.

## 14. Priority and Real-Time Systems

In real-time systems, correct results must arrive within time bounds. A control task may need to finish before its deadline; executing accurately yet too late is still a failure.

Key concepts:

- **Deadline:** the latest point by which the job must complete.
- **Period:** the recurrence interval between activations of a periodic task.
- **Execution time:** CPU time needed to complete one execution, often analyzed via WCET (worst-case execution time).
- **Release time:** when the task becomes ready to execute.
- **Response time:** time from when the task is triggered until completion.
- **Jitter:** variation in activation or response timing.

High priority helps deadline-critical tasks run early, yet setting high priority alone does not prove the system meets deadlines. You must analyze total load, worst-case execution time, blocking times due to locks, interrupts, and higher-priority tasks.

### 14.1. Hard, Firm, and Soft Real-Time

| Category | General Meaning |
| --- | --- |
| **Hard real-time** | Missing a deadline is considered a catastrophic or critical failure per system requirements. |
| **Firm real-time** | Results delivered after the deadline have zero value, though occasional misses may not be catastrophic. |
| **Soft real-time** | Deadlines matter, yet occasional misses remain acceptable with degraded service quality. |

A multimedia system may tolerate a few late frames; a safety controller may tolerate zero deadline misses. Priority policies must align with actual consequences.

### 14.2. Rate-Monotonic and Earliest-Deadline-First

Two policies commonly used in real-time analysis:

- **Rate-monotonic scheduling (RMS):** under certain assumptions, tasks with shorter periods are assigned higher static priorities.
- **Earliest-deadline-first (EDF):** the task with the nearest deadline is prioritized first; priority is dynamic.

These algorithms rely on assumptions about tasks, execution times, and resources. You cannot apply schedulability conclusions if you ignore blocking, overhead, asynchronous deadlines, multi-core effects, or shared resources.

## 15. Priorities in Multi-Core Systems

On multi-core machines, multiple tasks can run concurrently. The scheduler must decide not only which task runs first, but also on which core.

Influencing factors:

- **CPU affinity:** restricting or preferring a task to run on a subset of cores.
- **Load balancing:** distributing runnable tasks across cores.
- **Cache locality:** keeping tasks near the data/caches they frequently use.
- **NUMA locality:** preferring cores near the memory region accessed by the task.
- **Core specialization:** dedicating specific cores to certain tasks or load types.
- **SMT/hyper-threading:** multiple logical CPUs sharing resources of a single physical core.

A high-priority task can still wait if all cores permitted to run it are busy or constrained by affinity or CPU quotas. Conversely, a task might run on an idle core even though another task has higher priority yet is ineligible for that core under policy.

### 15.1. Fairness Across Core Groups

If one group is allowed to run on all cores while another group is restricted to one core, CPU share ratios cannot be interpreted as equal division across all tasks. The permitted CPU scope is part of the fairness condition.

When measuring, record available logical CPUs, affinity, quotas, and runnable time. Comparing absolute CPU time without considering resource scope can lead to false conclusions.

## 16. Group Priorities, Containers, and Resource Limits

An OS or orchestration platform can enforce CPU policies at the group level:

- Process groups or users.
- Containers, cgroups, or jobs.
- Virtual machines and virtual CPUs.
- Tenants or workloads on a service platform.

A group may have a **weight/share** dividing CPU proportionally relative to other groups, or a **quota/budget** capping CPU consumption over a time interval. Weight and quota are distinct concepts: weight determines relative ratios under contention; quota sets a maximum consumption limit per window/policy.

A high-priority process inside a container can still be constrained by the container's quota. When the quota runs out, the process can be throttled until the next budget replenishment. Therefore, diagnosing latency requires examining both thread priority and group-layer limits.

## 17. Ways to Reduce Starvation

No single technique fits every workload. Options include:

1. **Aging:** increasing priority as wait time grows.
2. **Bounded priority:** limiting the spread between priority levels or restricting extreme priorities.
3. **Time slicing:** granting quanta to tasks in the same class to prevent one task from holding the CPU too long.
4. **Fair share/weighted scheduling:** ensuring runnable groups receive CPU shares according to weights.
5. **Admission control:** refusing additional load beyond service capacity or time budgets.
6. **Queue discipline:** preventing low-priority requests from being bypassed indefinitely; using FIFO, deadlines, or per-group quotas.
7. **Shortening lock hold times:** helping blocking tasks release resources quickly.
8. **Priority inheritance/ceiling:** controlling inversion when high-priority tasks wait on locks held by low-priority tasks.
9. **Workload isolation:** preventing background tasks or slow I/O from exhausting workers of critical groups.

These techniques can conflict. For instance, overly aggressive aging can boost background tasks to compete with deadline tasks; fair share may not fit hard real-time if deadlines are ignored. Choose according to system goals.

## 18. Designing and Diagnosing Priority Policies

When a task responds slowly or shows signs of starvation, determine:

1. Is the scheduled unit a thread, process, task, or runtime worker?
2. Was it actually runnable during the slow interval?
3. At which level is priority assigned and what is the high/low convention?
4. Is the scheduler preemptive, cooperative, or hybrid?
5. Are high-priority tasks continuously monopolizing the CPU?
6. Is a lock or resource being held by a low-priority task?
7. Are aging, time slicing, or fair share in effect?
8. Do CPU affinity, quotas, containers, or group limits reduce available CPU?
9. Does the task have a known deadline, period, or WCET?
10. Does the latency come from waiting on CPU, I/O, locks, or queues?

### Symptoms and Investigation Directions

| Symptom | Possibilities to Check |
| --- | --- |
| Task runnable for long yet CPU time near zero | Starvation, strict priority, affinity, or quota. |
| High-priority task yet still blocked | Priority inversion, lock, or I/O dependency. |
| Background tasks run only at low load | Weak fairness or high-priority tasks continuously consuming CPU. |
| Latency spikes aligned with quota intervals | Group/container-level CPU throttling. |
| One core overloaded while others sit idle | Affinity, load balancing, or core-set limits. |
| Real-time task misses deadlines | WCET, blocking, jitter, interrupt load, or insufficient schedulability analysis. |
| Task gets fair CPU share yet poor response time | Quantum, queueing, I/O, locks, or mismatched latency requirements. |

Measure waiting time, CPU time, runnable duration, lock wait, deadline misses, and latency distributions rather than looking only at aggregate CPU usage.

## 19. End-to-End Example: Service with Interactive and Background Tasks

Suppose a service has three kinds of work:

- Handling interactive requests requiring fast responses.
- Background data-processing workers.
- Deferrable logging and analytics tasks.

A policy might:

1. Cap concurrency for interactive requests to prevent them from consuming all workers.
2. Reserve a minimum CPU share or worker count for background processing.
3. Run logging tasks at low priority while using aging or fair share so they still progress.
4. Prevent workers from holding locks across long I/O waits.
5. Separate queues by work type and apply backpressure when queues fill.
6. Monitor p95/p99 of interactive requests alongside maximum wait of background tasks.

~~~mermaid
flowchart TD
    A["Incoming request"]
    B{"Classify work"}
    C["Interactive<br/>target latency"]
    D["Background processing<br/>fair share / limits"]
    E["Logs and stats<br/>low priority + aging"]
    F["Scheduler / worker pools"]
    G["CPU and resources"]
    A --> B
    B --> C --> F
    B --> D --> F
    B --> E --> F
    F --> G
~~~

This policy does not guarantee all deadlines without load analysis, yet it demonstrates balancing fast response with background progress. If logs require zero data loss, durable buffering and flushing mechanisms are needed; low priority cannot substitute for durability guarantees.

## 20. Common Misconceptions

**“High priority means always running first.”** No. A task can still be blocked, quota-limited, lack an eligible core, or wait on resources.

**“Fairness means every task receives the same amount of CPU.”** No. Fairness can be based on weights, groups, demand, or deadline policies.

**“A low-CPU task is definitely starving.”** No. It may be spending most of its time blocked and not runnable.

**“Aging eliminates all starvation.”** No. Aging only helps under specific conditions and policies; deadlocks, indefinitely held resources, or system limits can still block progress.

**“Priority inversion is deadlock.”** No. Priority inversion is a high-priority task blocked by a low-priority task holding a resource; the system can still progress if the resource holder gets to run.

**“Priority inheritance boosts the priority of all waiting tasks.”** No. The mechanism usually elevates the priority of the task holding the mutex awaited by a high-priority task, per platform rules.

**“A fair scheduler guarantees deadlines.”** No. Fair share and deadline scheduling optimize different objectives.

**“With multi-core CPUs, starvation cannot happen.”** No. Affinity, quotas, contention, and priority policies can still prevent a task from running.

**“Raising priority fixes every slowdown.”** No. If the cause is I/O, locks, quotas, or queues, raising priority may worsen other tasks without resolving the bottleneck.

## 21. Self-Check Scenarios

**Scenario A — Strict priority.** A low-level task stays runnable; high-level tasks continuously arrive and occupy the CPU. Can the low task wait indefinitely? **Yes.** This is the starvation risk of strict priority policies.

**Scenario B — Aging.** The longer a task waits, the more its effective priority rises. What problem does this technique address? **Reducing starvation by increasing service opportunity for long-waiting tasks.**

**Scenario C — Per-thread fair share.** Application A creates 50 threads, Application B creates 1 thread. If CPU is divided equally per thread, can A receive a larger total CPU share? **Yes.** For fairness between applications, the sharing unit must be set at the appropriate process/group/tenant level.

**Scenario D — Priority inversion.** L holds a mutex, high-priority H waits for it, medium-priority M occupies the CPU. Why has H still not run? **Because L has not run to release the mutex; M may be delaying L.**

**Scenario E — Priority inheritance.** When H waits on a mutex held by L, the system raises L's priority. What is the goal? **To let L run, finish its critical section, and release the lock sooner.**

**Scenario F — Fairness and deadlines.** A scheduler divides CPU evenly yet a control task still misses deadlines. Is this contradictory? **No.** Dividing CPU evenly does not guarantee completion times for deadline-sensitive tasks.

**Scenario G — Container throttling.** A thread has high priority, yet its container has exhausted its CPU quota for the period. Can it still be prevented from running? **Yes.** Group limits can apply outside thread priority.

**Scenario H — Non-runnable task.** A thread waits on I/O for a long time and has low CPU time. Can we conclude the scheduler is starving it? **Not yet.** You must distinguish blocked time from time spent runnable without receiving CPU.

## 22. Key Takeaways

**Priority** defines relative preference; **fairness** describes how opportunities/resources are divided among eligible units; **starvation** is a state where a unit makes no progress because it is continually denied service. Static priority is easy to analyze yet risks starvation; dynamic priority and aging can improve progress yet require clear bounding policies.

Distinguish preemptive from cooperative scheduling, per-thread fairness from per-group fairness, and priority inversion from deadlock. When a high-priority task is blocked by a mutex held by a low-priority task, priority inheritance or ceiling protocols can help; in real-time systems, deadlines, blocking times, and worst-case loads must still be analyzed. Evaluating a scheduler requires measuring waiting time, CPU share, latency, throughput, and deadline misses within the exact resource scope. These principles apply to runtimes of programs and software in general, independent of programming language.
