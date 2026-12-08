# Real-Time Priorities, Deadlines, and Guarantee Limits

## 1. What Is a Real-Time System?

In an ordinary system, a correct result that arrives late may still be useful. In a real-time system, correctness also depends on the time at which the result is produced. A brake controller must react before the vehicle travels a dangerous distance; an industrial controller must update outputs within its specified cycle; an audio decoder must process samples before the playback buffer runs dry.

**Real-time does not mean running as fast as possible.** It means the system must meet specified timing requirements under modeled load and fault conditions. An algorithm taking a consistent 2 ms can be far more suitable than one taking 0.2 ms on average yet occasionally taking 100 ms.

A real-time design must answer:

- Which work must be completed?
- When is the work released?
- What is the maximum CPU time the work requires?
- What is the deadline?
- Which work can preempt or delay other work?
- What does the system guarantee, and under which assumptions?

In **Computer Science System Foundations**, this topic connects threads, processes, schedulers, interrupts, clocks, synchronization, memory, and CPU architecture with the requirements of control systems and time-bounded services.

## 2. What Is a Deadline?

A **deadline** is the latest point in time by which a job must complete for its result to remain valid.

Distinguish three milestones:

- **Release time:** point when the job becomes ready to execute.
- **Start time:** point when the CPU begins executing the job.
- **Completion time:** point when the job finishes.

If a job is released at time \(r_i\) with relative deadline \(D_i\), its absolute deadline is:

\[
d_i = r_i + D_i
\]

Response time is the duration from release to completion:

\[
R_i = f_i - r_i
\]

Where \(f_i\) is completion time. The job meets its deadline if:

\[
R_i \le D_i
\]

A job can start on time yet still miss its deadline if it is preempted for too long or waits on a lock. Measuring only CPU execution time is therefore insufficient; waiting time and preemption time must also be measured.

## 3. Hard, Firm, and Soft Real-Time

Not all deadlines carry the same consequence when missed.

| Type | Consequence of Missing Deadline | Examples |
|---|---|---|
| Hard real-time | Missing a deadline is treated as a system failure with potentially severe consequences | Flight control, industrial safety protection, airbag deployment |
| Firm real-time | Results arriving after the deadline have zero value; occasional misses may be tolerated in the system model | Sensor message for a control cycle, round-based auction bid |
| Soft real-time | Missing a deadline degrades quality, yet results remain usable | Video playback, video conferencing, interactive UI |

Boundaries depend on the application and hazard analysis. A video system may have strict per-frame deadlines to avoid stutter, yet dropping one frame rarely causes the same harm as delaying a machine control command.

Do not call a system hard real-time merely because it uses high-priority threads or achieves low average response times. Hard real-time requires reasoning about timing bounds under defined conditions.

## 4. Latency, Jitter, and Predictability

Common metrics:

- **Latency:** time from input event to response.
- **Execution time:** time the CPU actively spends executing a job.
- **Response time:** time from release to completion, including wait time.
- **Jitter:** variation in release, start, or completion timing across cycles.
- **Deadline miss:** job finishing after its deadline.
- **Throughput:** number of jobs completed per unit time.

For example, a sensor task runs every 10 ms. If runs start at 0, 10, 20, 30 ms, release jitter is near 0. If runs start at 0, 11, 19, 32 ms, start times fluctuate even if each run finishes quickly.

Jitter can stem from timers, interrupts, the scheduler, bus contention, cache misses, locks, garbage collection, or device activity. A system that must control jitter has to examine the entire path from event to response.

## 5. Real-Time Task Model

A task is commonly described using these parameters:

| Symbol | Meaning |
|---|---|
| \(C_i\) | Maximum assumed or proven CPU execution time for task i |
| \(T_i\) | Period or minimum separation between releases |
| \(D_i\) | Relative deadline |
| \(r_i\) | Release time of a job |
| \(d_i\) | Absolute deadline of a job |
| \(J_i\) | Release jitter or release variation, if modeled |
| \(B_i\) | Maximum blocking time caused by shared resources |
| \(R_i\) | Response time to analyze |

A **task** can release many **jobs**. For example, a sensor-reading task running every 10 ms is a task; each individual read-and-process invocation is a job.

Task types:

- **Periodic:** released at fixed intervals.
- **Sporadic:** released irregularly, with a guaranteed minimum inter-arrival time between releases.
- **Aperiodic:** released irregularly without necessarily having a minimum separation bound.

The sporadic model is useful for analyzing irregular events that still have a bounded arrival rate, such as network packets or sensor alerts.

## 6. Deadline and Period Are Not Always Equal

Three important cases:

- **Implicit deadline:** \(D_i = T_i\). Each job's deadline coincides with the release of the next job.
- **Constrained deadline:** \(D_i \le T_i\). Deadline does not exceed the period.
- **Arbitrary deadline:** \(D_i\) can exceed \(T_i\). Multiple jobs of the same task may coexist before an earlier job finishes.

Do not assume a task running every 20 ms always has a 20 ms deadline. A control loop may release every 20 ms yet need to finish within 8 ms to leave time for communication and actuator updates.

Conversely, a background task may have a deadline longer than its release period if the application allows overlapping jobs. Always use the true deadline in analysis rather than inferring it from a task's name or frequency.

## 7. WCET: Worst-Case Execution Time

**Worst-Case Execution Time (WCET)** is an upper bound on the CPU time a job requires within a defined hardware, software, and environmental model.

WCET differs from:

- Average execution time.
- Measured runtime of a single run.
- p99 latency percentile.
- Runtime in a development environment.

A program measuring 1 ms over 10,000 trials does not prove WCET is 1 ms. Rare branches, cache misses, memory contention, interrupts, or specific inputs may make a future run take longer.

Approaches to estimating and analyzing WCET:

- Static analysis of machine code and control-flow paths.
- Measurements on target hardware using representative inputs and adverse conditions.
- Analysis of caches, pipelines, branch prediction, and memory.
- Accounting for interrupt, context-switch, and kernel overhead.
- Combining static analysis with controlled measurement.

On modern CPUs, WCET is difficult to pin down because many microarchitectural optimizations cause timing variation. Systems must clearly define the hardware model, cache configuration, DMA, buses, and permitted interference.

## 8. Why Averages Do Not Create Guarantees

Suppose a job typically runs in 2 ms and has a 5 ms deadline. If the job occasionally takes 8 ms due to a page fault or a long-held lock, the system still suffers deadline misses despite a very low average.

A percentile such as p99 describes the observed distribution in a sample set. It is not a hard bound: 1% of cases can be slower than p99, and future workloads may differ from measured data.

For soft real-time, percentiles and deadline-miss rates can serve as useful SLO metrics. For hard real-time, WCET, blocking, jitter, and interference must be bounded to prove response time does not exceed the deadline under the chosen model.

## 9. Fixed-Priority and Dynamic-Priority Schedulers

Two common algorithm families:

- **Fixed-priority scheduling:** each task has a fixed priority. The scheduler selects the ready task with the highest priority.
- **Dynamic-priority scheduling:** a job's priority can change based on its deadline or current state.

With preemptive scheduling, a higher-priority task can interrupt a running lower-priority task. This enables fast response to urgent work, though it can starve lower-priority tasks.

Priority only decides who runs first among ready tasks. It does not automatically guarantee deadlines: a high-priority task can still miss its deadline if its WCET is too large, releases burst, blocking occurs, or the system is overloaded.

## 10. Rate Monotonic (RM)

**Rate Monotonic (RM)** is a widely used fixed-priority algorithm for periodic tasks. Tasks with shorter periods are assigned higher priorities.

Example:

| Task | Period | WCET | RM Priority |
|---|---:|---:|---|
| A | 5 ms | 1 ms | Highest |
| B | 10 ms | 2 ms | Medium |
| C | 20 ms | 3 ms | Lowest |

Idea: tasks with shorter periods need service more frequently. RM is optimal among fixed-priority preemptive schedulers for independent tasks with implicit deadlines under standard assumptions.

RM is not automatically optimal for every model. When relative deadlines differ from periods, or when blocking, release jitter, shared resources, or significant overhead exist, proper analysis is needed instead of simply sorting by period.

## 11. Deadline Monotonic (DM)

**Deadline Monotonic (DM)** is fixed-priority scheduling that assigns higher priority to tasks with shorter relative deadlines.

If every task has \(D_i = T_i\), DM ordering coincides with RM. When deadlines are shorter than periods, DM generally reflects urgency better than RM.

In a preemptive model with independent tasks and constrained deadlines, DM is optimal within the fixed-priority class under classical assumptions. That does not mean DM always yields a feasible schedule if load is excessive or blocking is unbounded.

## 12. Earliest Deadline First (EDF)

**Earliest Deadline First (EDF)** is a dynamic-priority algorithm: the ready job with the closest absolute deadline is prioritized to run first.

~~~mermaid
flowchart TD
    A["Ready jobs"]
    B["Compare absolute deadlines"]
    C["Pick job with earliest deadline"]
    D["Run selected job"]
    E["New job arrived or job finished?"]
    A --> B --> C --> D --> E
    E -->|Change occurred| A
    E -->|No| D
~~~

EDF can utilize a single processor more effectively than RM in ideal models. For independent, preemptive tasks with implicit deadlines on one CPU and zero overhead, total utilization not exceeding 1 is a necessary and sufficient condition for EDF schedulability.

When blocking, interrupts, kernel overhead, non-preemptive sections, or multiple CPUs are present, that simple condition is not enough to prove deadlines are met.

## 13. Utilization and the Liu-Layland Bound

For a set of periodic tasks, utilization is the fraction of CPU capacity required over time:

\[
U = \sum_{i=1}^{n}\frac{C_i}{T_i}
\]

For example, a task needing 1 ms every 5 ms uses 20% of the CPU in the ideal model.

For EDF on a single CPU with independent, preemptive tasks and implicit deadlines, the condition:

\[
U \le 1
\]

is the feasibility condition in the standard model.

For RM on a single CPU with independent periodic preemptive tasks and implicit deadlines, a famous sufficient condition is the Liu-Layland bound:

\[
U \le n(2^{1/n}-1)
\]

As the number of tasks grows, this sufficient bound approaches:

\[
\ln 2 \approx 0.693
\]

This is a sufficient condition, not a necessary condition. If utilization exceeds the bound, you cannot immediately conclude the tasks are unschedulable; response-time analysis or an exact test is needed. Conversely, if utilization is below the bound in a model that ignores real overhead, deadlines are still not proven in the actual implementation.

## 14. Utilization Calculation Example

Consider three independent tasks:

| Task | \(C_i\) | \(T_i\) | \(C_i/T_i\) |
|---|---:|---:|---:|
| A | 1 ms | 4 ms | 0.25 |
| B | 2 ms | 5 ms | 0.40 |
| C | 2 ms | 10 ms | 0.20 |
| Total | | | **0.85** |

Under EDF with implicit deadlines, \(U=0.85 \le 1\), so the task set satisfies the utilization condition in the ideal single-CPU model.

Under RM, the Liu-Layland bound for three tasks is roughly 0.78. Because 0.85 exceeds this sufficient bound, the simple test is inconclusive. We need response-time analysis for each task. The next section performs that check.

## 15. Response-Time Analysis for Fixed Priority

With one CPU, independent preemptive fixed-priority tasks, periodic or sporadic with minimum inter-arrival time, constrained deadlines (\(D_i \le T_i\)), no release jitter, and no self-suspension, the response time of task i can be computed iteratively. The basic formula below assumes zero blocking:

\[
R_i^{(k+1)} = C_i +
\sum_{j \in hp(i)}
\left\lceil \frac{R_i^{(k)}}{T_j}\right\rceil C_j
\]

Where \(hp(i)\) is the set of tasks with higher priority than task i. The ceiling term represents how many times higher-priority tasks can release and claim the CPU within the response-time window.

Starting from \(R_i^{(0)}=C_i\), iterate until:

- The value converges: the response-time fixed point is reached.
- The value exceeds the deadline: the task fails the test.
- The value grows unboundedly or exceeds the analysis limit: feasibility cannot be proven with this model.

With maximum blocking \(B_i\), the basic formula becomes:

\[
R_i = C_i + B_i +
\sum_{j \in hp(i)}
\left\lceil \frac{R_i}{T_j}\right\rceil C_j
\]

This formula is an analytical model with assumptions. When release jitter, self-suspension, non-preemptive regions, or complex overhead are present, an appropriate extended model is required.

## 16. Response-Time Analysis Example for Three Tasks

Use the task set above with RM priorities: A highest, B next, C lowest. Ignore blocking and overhead for illustration.

- Task A: \(C_A=1\), no higher-priority tasks so \(R_A=1\) ms. Deadline 4 ms: passes.
- Task B: \(C_B=2\), interfered with by A.

\[
R_B = 2 + \left\lceil \frac{R_B}{4}\right\rceil 1
\]

Starting at 2: next value is 3; repeating yields 3. Thus \(R_B=3\) ms, less than its 5 ms deadline.

- Task C: interfered with by A and B.

\[
R_C = 2 +
\left\lceil \frac{R_C}{4}\right\rceil 1 +
\left\lceil \frac{R_C}{5}\right\rceil 2
\]

Iterations:

| Iteration | Previous value | New value |
|---|---:|---:|
| 1 | 2 | 5 |
| 2 | 5 | 6 |
| 3 | 6 | 8 |
| 4 | 8 | 8 |

This converges to \(R_C=8\) ms, less than its 10 ms deadline. The task set passes the response-time check under the model used.

In a real system, blocking, interrupts, and scheduler overhead must be added; WCET values must also be well-founded. Illustrative results do not constitute a guarantee for an arbitrary program.

## 17. What Is Priority Inversion?

**Priority inversion** occurs when a high-priority task must wait for a resource currently held by a low-priority task.

Example:

1. Task L (low priority) locks mutex M.
2. Task H (high priority) needs M and blocks.
3. Task M (medium priority) becomes runnable and preempts L.
4. L cannot run to release M; H keeps waiting for M.

A medium-priority task that does not even use the mutex can lengthen the high-priority task's wait. If task M continuously occupies the CPU, H's waiting time may have no useful bound.

~~~mermaid
sequenceDiagram
    participant L as Task L (low)
    participant M as Task M (medium)
    participant H as Task H (high)
    L->>L: Lock mutex M
    H->>L: Need mutex M
    Note over H: H is blocked
    M->>M: Preempt L and run
    Note over L,H: L cannot release mutex yet
    M-->>L: Finishes or is interrupted
    L->>L: Unlock mutex M
    L-->>H: Mutex released
    H->>H: Resume work
~~~

Priority inversion can break deadline analysis even when total utilization is low. Keep critical sections bounded and use appropriate priority management protocols.

## 18. Priority Inheritance and Priority Ceiling

Two protocols commonly used to mitigate priority inversion:

- **Priority Inheritance Protocol (PIP):** when a high-priority task blocks on a mutex held by a low-priority task, the lock-holding task is temporarily elevated to the priority of the highest-priority waiting task. Upon unlocking, original priority is restored according to rules.
- **Priority Ceiling Protocol (PCP):** resources have priority ceilings; the protocol regulates locking to bound blocking and prevent certain forms of deadlock/chain blocking under the model.

Priority inheritance does not eliminate critical sections; it helps the lock holder run so it can release the lock. If the lock holder itself waits indefinitely on I/O or hangs, inheritance cannot guarantee deadlines.

Design practices should:

- Keep critical sections short.
- Avoid unbounded I/O while holding a mutex.
- Avoid nested locks or enforce a lock ordering.
- Choose mutexes supporting priority inheritance/ceiling when the platform provides them and requirements demand them.
- Include blocking in response-time analysis.

## 19. Preemption, Non-Preemptive Sections, and Interrupts

**Preemption** allows the scheduler to pause a running task to run a higher-priority task. It reduces response time for urgent work, but incurs costs:

- Context switches.
- Saving and restoring CPU state.
- Cache and TLB effects.
- Synchronization with the kernel or devices.
- Scheduler time spent selecting the next task.

A **non-preemptive** section cannot be interrupted by another task for a period. If such a section is long, a high-priority task can be delayed even when the CPU is not busy with higher-priority tasks.

Interrupt handlers also consume CPU time and can delay tasks. Many systems split minimal interrupt handling from deferred/threaded handling to keep interrupt handlers short and make remaining work schedulable.

In deadline analysis, never treat interrupts and context switches as free.

## 20. Periodic, Sporadic, and Aperiodic Tasks

Task release patterns affect load predictability:

- **Periodic task:** released on a regular period; easily modeled with \(C_i,T_i,D_i\).
- **Sporadic task:** arrives irregularly but has a minimum inter-arrival time; can be analyzed as a bounded load source.
- **Aperiodic task:** arrives arbitrarily; without rate limits or budgets, it is hard to provide guarantees to other tasks.

A system may use a server or budget to process aperiodic work without causing unbounded interference to periodic tasks:

- **Polling server:** reserves periodic budget to serve asynchronous work.
- **Deferrable server:** preserves budget to use when requests arrive within a policy window.
- **Sporadic server:** replenishes budget according to rules to bound interference.

These servers must be analyzed according to their specific algorithms and replenishment rules. The name alone does not guarantee feasibility.

## 21. Admission Control and Overload Control

**Admission control** decides whether to accept new tasks or workloads based on remaining capacity and schedulability conditions.

General workflow:

1. Receive task specification: WCET, period/minimum inter-arrival, deadline, blocking, and resources.
2. Run a schedulability check under the active policy.
3. If the task set still meets conditions, accept the task.
4. Otherwise, reject, defer, or downgrade to another service tier.

Do not admit unbounded tasks and hope priority scheduling sorts it out. When total load exceeds CPU capacity, at least some deadlines will be missed.

With soft real-time, systems can degrade quality gracefully: reduce resolution, drop stale frames, lower update rates, or demote background work. With hard real-time, predefined overload policies and safe states are required.

## 22. Deadline Misses and Overload Behavior

When a job cannot finish on time, the system must define how to handle it:

- Discard the result if it has lost all value.
- Finish late and record degraded quality.
- Reuse an older result if policy allows.
- Transition to a degraded mode.
- Trigger an alert or enter a safe state.
- Reject new jobs to protect already-admitted jobs.

Not every late job should continue running. In firm real-time, late results consume extra CPU while yielding zero value. The system should cancel or drop expired work when safe.

Prevent unbounded backlogs: old jobs continuing to burn CPU while new jobs have closer deadlines. Queues need bounds, deadline-aware dropping, and backpressure.

## 23. End-to-End Deadlines and Per-Stage Budgets

An operation may pass through multiple stages:

~~~text
Receive event
  -> schedule
  -> process data
  -> communicate with device
  -> update output
~~~

If the end-to-end deadline is 20 ms, you cannot allocate 20 ms to each stage. Budgets must be divided:

\[
D_{\text{end-to-end}} \ge
D_1 + D_2 + \cdots + D_n + D_{\text{margin}}
\]

Where each stage has its own budget plus a margin for jitter, communication, or modeled variance.

If stages run in parallel, end-to-end time is not simply the sum of all durations; one must analyze the critical path and dependencies. In pipelines, distinguish single-item latency from overall pipeline throughput.

## 24. Clocks and Timers in Real-Time Systems

Periodic tasks typically need timer wakeups. Using a relative sleep after processing finishes can cause drift:

~~~text
sleep(period)
do_work()
sleep(period)
do_work()
~~~

If `do_work` takes variable time, actual periods grow longer than `period` and timing errors accumulate.

A generally better approach is scheduling absolute timestamps on a monotonic clock:

~~~c
struct timespec next;
clock_gettime(CLOCK_MONOTONIC, &next);

for (;;) {
    do_work();

    next = add_duration(next, period);
    clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL);
}
~~~

This is simplified C pseudocode; `add_duration` must handle nanosecond carry and error checking. If a job overruns the next target timestamp, the program needs an explicit catch-up, cycle-skip, or deadline-miss reporting policy.

`CLOCK_MONOTONIC` is appropriate for measuring intervals because it does not jump on wall-clock adjustments. Real-time wall clocks can jump due to NTP or admin changes and should not drive local deadlines directly.

## 25. Scheduling in Linux: Common Policies

Linux provides multiple scheduling policies. Specific behavior depends on kernel, configuration, and process privileges.

| Policy | High-Level Behavior | Common Use Cases |
|---|---|---|
| SCHED_OTHER | Fair scheduling for normal tasks | Typical desktop/server applications |
| SCHED_BATCH | Batch tasks needing little interactivity | Throughput-oriented background work |
| SCHED_IDLE | Very low priority | Work running only when CPU is idle |
| SCHED_FIFO | Real-time fixed priority; higher-priority runnable task holds CPU until block/yield/higher preemption | RT tasks with controlled behavior |
| SCHED_RR | Like FIFO, but equal-priority tasks share CPU by quantum | Multiple RT tasks at equal priority |
| SCHED_DEADLINE | Deadline scheduling by runtime, deadline, and period with CBS | Workloads needing declared budget/deadlines |

`SCHED_FIFO` does not preempt a task simply because it has run a long time; a high-priority loop that never blocks can starve other tasks. `SCHED_RR` adds quanta among tasks at the same priority, yet load and blocking still require careful design.

## 26. SCHED_DEADLINE and Runtime/Deadline/Period

Linux `SCHED_DEADLINE` uses three main parameters:

- **Runtime:** CPU budget granted to the task each period.
- **Deadline:** relative time within which the budget should be consumed.
- **Period:** interval between budget replenishments.

Typically, one must satisfy:

\[
0 < Runtime \le Deadline \le Period
\]

The kernel uses a Constant Bandwidth Server (CBS) to manage budgets and cap how much CPU a task consumes over time. Once runtime is exhausted, the task can be throttled until the next replenishment per CBS rules. Admission control checks whether the task can be admitted within system limits.

`SCHED_DEADLINE` does not turn a program into hard real-time automatically. WCET must fit within runtime; blocking and release behavior must be controlled; kernels, drivers, firmware, IRQs, and hardware can still introduce latency. Misconfiguration or missing privileges can cause policy assignment to fail.

## 27. Guarantee Limits on Linux and General-Purpose OSes

A general-purpose OS may provide real-time mechanisms yet still not guarantee hard bounds on every path in every configuration.

Sources of jitter and latency include:

- Interrupts and firmware/SMI.
- Non-preemptible drivers or long lock holds.
- Page faults and memory allocation.
- Cache misses, TLB misses, and RAM contention.
- Thermals, frequency scaling, and power management.
- DMA, bus contention, and slow devices.
- Scheduler ticks, timer resolution, and kernel configuration.
- Container/cgroup quotas and CPU throttling.
- Virtualization and host scheduling.

`PREEMPT_RT` reduces certain non-preemptible kernel sections and converts many interrupt handlers into schedulable threads. Even so, drivers, hardware, firmware, and actual configuration must still be verified. A system called real-time Linux does not inherently meet every hard real-time deadline.

## 28. CPU Affinity, Isolation, and Resources

Several techniques help reduce variability:

- **CPU affinity:** confines a task to run on a specific set of CPUs.
- **CPU isolation:** reduces unrelated tasks on CPUs reserved for critical workloads.
- **Memory locking:** prevents swap-related page faults for regions locked in RAM.
- **Pre-faulting:** touches required memory pages upfront to avoid unexpected faults on the critical path.
- **IRQ affinity:** routes interrupts to selected CPUs.
- **Cgroup controls:** bounds or allocates resources per group.

These techniques carry trade-offs. Pinning tasks to one CPU reduces migration but can cause load imbalance. Isolation can leave other CPUs busier. Memory locking requires appropriate memory limits and privileges. Cgroup quotas can trigger throttling if CPU budgets run out.

Tuning must be guided by measurements and load models rather than enabling every option at once.

## 29. Multiprocessors and Limits of Single-CPU Analysis

On multiple CPUs/cores, tasks can run in parallel. Analysis becomes harder:

- **Partitioned scheduling:** assigns each task to a specific CPU and schedules locally.
- **Global scheduling:** runnable tasks are picked across the entire CPU set.
- **Clustered scheduling:** divides CPUs into clusters and schedules within each cluster.

A task set feasible on a single CPU cannot simply be distributed arbitrarily across multiple CPUs while keeping deadlines. Migration, cache affinity, shared locks, memory buses, interrupt routing, and cross-CPU contention all play a role.

In some systems, partitioning tasks simplifies analysis and improves predictability; the trade-off is that one CPU may overload while another remains idle. Global scheduling uses capacity more flexibly at the cost of higher overhead and analytical complexity.

## 30. Real-Time Tasks and Shared Resources

Tasks may need shared access to:

- Mutexes or semaphores.
- Device buses.
- DMA channels.
- Databases or buffers.
- Memory allocators.
- Drivers and I/O queues.

Blocking must be bounded and factored into analysis. A high-priority task can wait on a resource even when CPUs are idle. If a resource is held across unbounded I/O, no useful bound can be established.

Principles:

- Identify all shared resources.
- Bound lock hold durations.
- Avoid dynamic allocation on deterministic paths unless the allocator has appropriate bounds.
- Use fixed-size buffers or pre-allocated pools before entering time-critical paths.
- Design timeouts and recovery for devices.
- Define clearly which tasks have access to which resources.

## 31. Measuring and Verifying Deadlines

A verification process should combine:

1. Identifying release events and completion points.
2. Recording timestamps using an appropriate clock.
3. Measuring response time, execution time, jitter, and deadline misses.
4. Measuring under high load, heavy I/O, and anticipated fault conditions.
5. Monitoring context switches, interrupts, page faults, lock waits, and CPU migrations.
6. Comparing measurements against WCET bounds and schedulability analysis.
7. Repeating on target hardware and kernel.
8. Recording firmware, driver, CPU frequency, affinity, and policy configurations.

Instrumentation can alter timing (observer effect). Synchronous logging or console writes on the critical path can invalidate measurements. Use lock-free buffers or low-overhead tracing and evaluate tool overhead.

Stress tests help uncover bugs but do not prove WCET on their own. Evidence must match the strength of the guarantees the system claims.

## 32. Design Example: 10 ms Control Cycle

Suppose a controller must read sensors, compute, and update outputs in each 10 ms period. The job's deadline is 8 ms, leaving 2 ms for communication and reserve.

| Stage | Target WCET |
|---|---:|
| Read and validate sensors | 1.0 ms |
| Control computation | 2.0 ms |
| Safety limit checks | 0.5 ms |
| Send command to actuator | 0.5 ms |
| Allocated blocking and overhead | 1.0 ms |
| Total budget | 5.0 ms |
| Remaining margin within deadline | 3.0 ms |

Expected total WCET of 5 ms is less than the 8 ms deadline. Still, verify whether stages are truly sequential, whether higher-priority tasks cause interference, and whether page faults or long locks can occur. Margin is not self-proving if interference sources remain unbounded.

If a higher-priority monitoring task takes 4 ms within the same window, the controller's response time could exceed 8 ms. That workload must be included in response-time analysis or given a separate CPU budget.

## 33. When Is a Deadline Guaranteed vs. Merely a Target?

We can distinguish three levels of claims:

- **Observed target:** the system typically finishes within the target time in measured runs.
- **Statistical objective:** a specified fraction of requests/jobs finish within a threshold, e.g., 99.9% under 10 ms within a measurement window.
- **Analytical guarantee:** under stated assumptions and input bounds, analysis proves every relevant job finishes before its deadline.

Every guarantee has a scope. It depends on:

- Release models and arrival bounds.
- WCET and overhead accounting.
- Scheduler policy and priority assignment.
- Blocking, resource protocols, and interrupt interference.
- CPU count and migration model.
- Kernel, drivers, firmware, and hardware.
- Behavior during overload and faults.

If an assumption changes—for example, a driver is updated or WCET increases—the prior analysis must be revisited.

## 34. Common Mistakes

- **Equating real-time with high speed:** what matters is deadlines and predictability.
- **Using average instead of WCET:** averages do not bound the worst case.
- **Treating p99 as a hard guarantee:** percentiles are statistics, not absolute bounds.
- **Assuming high priority always finishes on time:** blocking and interference can still cause misses.
- **Using RM for every task:** RM fits a specific model; deadlines differing from periods may need DM or different analysis.
- **Treating Liu-Layland as a necessary condition:** exceeding the sufficient bound does not prove infeasibility.
- **Ignoring priority inversion:** mutexes can make high-priority tasks wait on low-priority tasks.
- **Forgetting interrupts and context switches:** overhead also consumes CPU time.
- **Using relative sleep for long periodic loops:** timing drift accumulates over time.
- **Retrying expired jobs:** adds load for results that are no longer useful.
- **Admitting unbounded tasks:** overload breaks guarantees.
- **Assuming `SCHED_FIFO`/`SCHED_DEADLINE` creates hard real-time automatically:** WCET, configuration, drivers, and analysis are still required.
- **Measuring only on development machines:** timing on target hardware can differ.
- **Putting synchronous logging on critical paths:** observation tools can introduce jitter.

## 35. Real-Time System Design and Verification Workflow

1. Identify input events, outputs, and consequences of lateness.
2. Classify as hard, firm, or soft real-time.
3. Define release patterns, periods/minimum inter-arrival times, and deadlines.
4. Estimate or prove WCET for each task.
5. Enumerate shared resources, blocking, interrupts, and overhead.
6. Select fixed-priority or dynamic-priority according to the task model.
7. Run utilization tests and appropriate response-time/schedulability analysis.
8. Configure admission control and overload policies.
9. Choose appropriate timers, clocks, affinity, and memory policies.
10. Measure response times, jitter, and deadline misses on target hardware.
11. Test fault scenarios, device loss, overload, and deadline misses.
12. Document assumptions, guarantee bounds, and conditions requiring re-analysis.

## 36. Key Takeaways

- Real-time is correctness tied to completion timing, not merely raw speed.
- Hard, firm, and soft real-time carry different consequences for missed deadlines.
- Release time, execution time, response time, and deadline are distinct quantities.
- Task models typically include WCET \(C_i\), period \(T_i\), deadline \(D_i\), jitter, and blocking.
- WCET is a model-based upper bound, not an average or p99 time.
- RM prioritizes short periods; DM prioritizes short relative deadlines; EDF prioritizes earliest absolute deadline.
- Utilization \(U=\sum C_i/T_i\) aids schedulability checks under specific models.
- Liu-Layland is a sufficient condition for RM in the standard model, not a necessary condition.
- Response-time analysis accounts for interference from higher-priority tasks and blocking.
- Priority inversion can make high-priority tasks wait on low-priority tasks; PIP/PCP help bound certain blocking cases.
- Interrupts, context switches, caches, page faults, and drivers all affect deadlines.
- Admission control and overload policies protect admitted work.
- Absolute timers on a monotonic clock prevent periodic drift.
- Linux provides `SCHED_FIFO`, `SCHED_RR`, and `SCHED_DEADLINE`, though policies alone do not create hard guarantees.
- Every guarantee depends on assumptions about workload, WCET, resources, kernel, and hardware.
