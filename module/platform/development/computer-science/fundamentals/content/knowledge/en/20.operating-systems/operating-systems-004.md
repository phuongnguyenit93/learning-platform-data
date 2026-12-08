# Scheduling, Context Switching, and CPU Sharing

On a computer, you can listen to music, type source code, download files over the network, and run a background data-sync app at the same time. If a CPU has only one execution core, how do multiple tasks still seem to progress simultaneously? What decides which task runs first, which must wait, and what happens when the operating system pauses one program to hand the CPU to another?

The answer lies in **CPU scheduling** and **context switching**. The operating system manages execution units, chooses who gets to use the CPU at each moment, saves necessary state for the paused unit, and restores state for the next one. Across multiple cores, it also distributes tasks to harness parallel capacity without causing excessive migration and resource contention costs.

Scheduling is not merely "dividing the CPU evenly." An interactive application needs quick responsiveness; a long compute job wants throughput; a real-time system cares about **deadlines**; tasks waiting on disk or network must wake up when data is ready. Goals conflict, so every policy involves **tradeoffs**.

This lesson belongs to the **Operating Systems** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. Its concepts connect to program models, states, algorithms, queues, complexity, memory management, I/O devices, networking, and databases to explain the observable behavior of a real system.

## Learning Objectives

After this lesson, you can:

1. Distinguish **programs**, **processes**, **threads**, and **schedulable units**.
2. Describe **running, ready, blocked/waiting, and terminated** states and transition causes.
3. Explain the difference between **cooperative multitasking** and **preemptive multitasking**.
4. Describe the **scheduler, dispatcher, run queue, quantum, timer interrupts**, and the kernel's role.
5. List what is saved/restored during a context switch and why it carries cost.
6. Compute **waiting time, turnaround time, and response time**, and identify **throughput** and **CPU utilization** under explicit assumptions.
7. Trace and compare **FCFS, SJF, SRTF, Round Robin, and priority scheduling** using Gantt charts.
8. Explain **starvation, aging, fairness, convoy effect, priority inversion**, along with MLFQ tradeoffs.
9. Distinguish **concurrency** from **parallelism**, and clarify the impact of I/O, multiple cores, affinity, caches, and NUMA.
10. Connect scheduling to **API latency, background jobs, deadlines, container quotas, synchronization**, and performance observation methods.
11. Write a small simulation to test scheduling policies without **confusing a simulation with a real OS scheduler**.

## 1. Program, Process, Thread: What Actually Uses the CPU?

A **program** is code and data describing work, typically stored as a file or software artifact. A **process** is an execution entity managed by the operating system, owning resources and state such as an address space, file handles, security attributes, and one or more threads.

A **thread** is an execution control flow capable of executing instructions: it maintains its register state, instruction pointer, and execution stack according to the system model.

| Object | Typical Contents | Role in CPU Scheduling |
| --- | --- | --- |
| **Program file** | Machine code/bytecode, metadata, and data | Does not consume CPU while simply sitting on disk |
| **Process** | Address space, resources, management info | Common boundary for resources and protection |
| **Kernel thread** | Execution state, stack, scheduling metadata | Typically the unit selected by the OS scheduler |
| **Coroutine / user-space task** | Task state managed by runtime/library | Runs atop one or more OS threads; not necessarily scheduled individually by the kernel |
| **CPU core / hardware thread** | Hardware instruction-execution capacity | Physical resource that execution units compete to use |

In many modern operating systems, the scheduler selects **kernel-level threads or tasks**, rather than simply picking "an entire process" as one monolithic block. One process can contain many threads, and several threads can run in parallel across different cores.

### 1.1. One Process with Multiple Threads

Consider an image-editing application:

~~~text
Process: image-editor
    |
    +-- Thread A: handle UI input
    +-- Thread B: decode image
    +-- Thread C: apply filter
    +-- Thread D: write data to disk
~~~

Threads can share data inside the process address space, yet **each thread has its own execution context**. Sharing is convenient, but demands synchronization when mutating shared state.

### 1.2. Not All Software Threads Run in Parallel

If only one logical core is permitted to run them, threads are **time-interleaved**, meaning two instructions from two threads are not executing simultaneously on two physical cores. When multiple cores/hardware threads are available, the OS can advance multiple threads concurrently according to capacity and resource states.

**Never equate** the number of spawned threads with the number of threads actively executing on CPUs at a given moment.

## 2. Why Is CPU Scheduling Needed?

A core has finite execution capacity. Many tasks want that core at the same time, while:

- Task A is **computing**.
- Task B waits for a user **keystroke**.
- Task C waits for **network data**.
- Task D just woke up because **disk I/O finished**.
- Task E must run before a **deadline**.

The CPU core should not sit idle merely because Task B is waiting on a keyboard. The operating system must select another **runnable** task.

### 2.1. Time-Sharing the CPU

Suppose one core, three tasks A, B, and C, each slot below representing an interval produced by a scheduling policy:

~~~text
Time:       0    1    2    3    4    5    6
CPU:        | A  | B  | C  | A  | B  | A  |
~~~

At any given slice **one** task holds the core; across the whole window all three make progress. Users perceive "running together" if the OS switches frequently enough and tasks respond promptly.

### 2.2. Concurrency Differs from Parallelism

**Concurrency** means managing multiple tasks making progress together at the system level, interleaving and coordinating when one waits. **Parallelism** means executing operations genuinely simultaneously across multiple processing units.

~~~text
One core:
    A A | B B | A | C C
    (interleaved, not simultaneous on two cores)

Two cores:
Core 0: A A A A
Core 1: B B B B
    (A and B can execute in parallel)
~~~

On CPUs with **SMT / hardware multithreading**, two hardware threads share significant physical execution resources inside one core. Thus "two logical CPUs" does not equal two independent physical cores with double the throughput.

## 3. Task Execution States

A foundational textbook model has four states:

- **Ready**: eligible to execute, waiting to be assigned a CPU.
- **Running**: actively executing on a CPU.
- **Blocked/Waiting**: unable to proceed until some event/condition occurs.
- **Terminated**: finished or killed.

OSes may add **New**, **Suspended**, or specialized sub-states.

~~~mermaid
flowchart LR
    N["New"] --> R["Ready"]
    R -->|"Dispatch"| U["Running"]
    U -->|"Quantum expired / preempted"| R
    U -->|"Wait for I/O, lock, event"| W["Blocked"]
    W -->|"Event completed"| R
    U -->|"Finished / exit"| T["Terminated"]
~~~

This diagram shows **conceptual states**, not verbatim state names in every kernel.

### 3.1. Ready Is Not Blocked

A **ready** thread has everything it needs to execute except a CPU; it competes inside a run queue or equivalent structure.

A **blocked** thread awaits an external condition—socket bytes, disk completion, or a mutex; giving it a CPU immediately **does not magically produce that data**. The OS normally skips it until the awaited condition is satisfied or another wakeup triggers.

### 3.2. An I/O Example

~~~text
t = 0: Process A is running, calls read() when no data is ready
t = 1: A becomes blocked, scheduler picks B
t = 5: Device/connection signals data ready, A wakes up
t = 5: A moves to ready, NOT automatically running immediately
t = 7: Scheduler picks A, A resumes processing read() result
~~~

Waking A at `t=5` **does not guarantee it runs instantly at `t=5`**, because scheduling policy, priorities, competing tasks, and available cores still apply.

### 3.3. Transitions Have Multiple Causes

- **Running → Ready**: quantum expired, higher-priority task arrived, or another preemption rule.
- **Running → Blocked**: waiting on condition, file, network, lock.
- **Blocked → Ready**: awaited condition met, timeout, or signal per rules.
- **Running → Terminated**: normal exit or termination.

A program can also **voluntarily yield the CPU** rather than waiting to be preempted.

## 4. Scheduler, Dispatcher, and Run Queue

Three distinct concepts:

| Component | Responsibility |
| --- | --- |
| **Scheduler** | Decides which ready task receives the CPU according to policy |
| **Dispatcher** | Performs the mechanics of switching execution to the chosen task |
| **Run queue** | Structure tracking tasks eligible to run per the scheduler's design |

An operating system may maintain **multiple scheduling classes/policies** or per-core queues; there is not always one single machine-wide FIFO queue.

### 4.1. Why Not Pick at Random?

Random selection could starve interactive tasks while background jobs hog CPU turns. A scheduling algorithm reflects system objectives:

- **Fast responsiveness** for interactive work.
- **High throughput** for batch jobs.
- **Fairness** when tasks compete for CPU.
- **Deadline guarantees** when required and feasible.
- **Resource limits and priorities** per system policy.

### 4.2. The Scheduler Must Be Lightweight

Every time it picks a task, the OS spends CPU cycles updating queues, evaluating priorities, and switching execution. A mathematically optimal scheduler that burns excessive decision time **steals CPU away from useful work**.

Therefore run-queue data structures—queues, priority heaps, balanced trees, or specialized bitmaps—are central to OS design.

## 5. Cooperative vs. Preemptive Multitasking

### 5.1. Cooperative Scheduling

Under **cooperative** scheduling, a task keeps the CPU until it **voluntarily yields**, blocks on I/O, or finishes.

Potential advantages:

- Fewer unexpected preemption points in a simple runtime model.
- Lower switching overhead in tightly controlled environments.

Disadvantages:

- If one task fails to yield and runs a long loop, other tasks can **stop making progress**.
- Hard to guarantee responsiveness when running untrusted code or independent programs.

### 5.2. Preemptive Scheduling

Under **preemptive** scheduling, the OS can forcibly pause a running task even without an explicit yield, handing the CPU to another task.

A common trigger is a **timer interrupt**, though preemption can arise from wakeups and priority rules too. The kernel ensures transitions occur at safe points under its internal synchronization model.

### 5.3. Time Slice / Quantum

A **time quantum** is the CPU interval a policy like Round Robin allocates to a task before considering switching turns.

Example:

~~~text
Quantum q = 2 ms
A runs up to one turn q unless it blocks or finishes early
After the turn: if unfinished, A can return to the ready queue
~~~

Never assume **every** real scheduler gives every process exactly 2 ms or that every timer interrupt triggers a context switch. A quantum is a parameter of a **specific policy model**, not a universal CPU execution tick.

## 6. What Is a Context Switch Actually?

A context switch transfers execution from one task/thread to another while preserving enough **architectural and management state** so the paused task resumes cleanly right where it stopped.

Components that may be saved/restored include:

- **Program counter / instruction pointer**.
- **Stack pointer** and general-purpose registers.
- **Status/flags registers** per CPU architecture, plus floating-point/SIMD state when needed.
- Scheduler metadata, thread state, and kernel stack.
- **Address space / MMU context** if switching to a process with a different address space.
- Architecture-specific security or coprocessor state.

### 6.1. Switching Between Two Threads

~~~mermaid
flowchart TB
    A["Thread A executing"] --> S["Kernel saves A's required state"]
    S --> Q["Update A's state and run queue"]
    Q --> D["Scheduler selects Thread B"]
    D --> R["Restore B's context"]
    R --> B["B resumes at saved instruction"]
~~~

**Note:** this is a logical flow. Internal kernel sequences, scheduler invocation points, and switch assembly vary across OSes and CPU architectures.

### 6.2. Context Switching Does Not Copy All RAM

Switching **does not normally copy all memory pages of Process A out and copy Process B's pages in**. Each process's memory remains managed in place by the OS; the CPU simply updates relevant control state to **reference the right address space** when needed.

Changing address spaces can affect the **TLB** and CPU caches, depending on hardware features and optimizations such as ASIDs/PCIDs. Not every switch flushes the entire TLB.

### 6.3. Thread Stacks

Each thread typically owns a **private stack** storing call frames. When switching to another thread, the CPU switches the stack pointer; the old stack **is not erased merely because the thread paused**.

Hence an interrupted function resumes cleanly after arbitrary preemptions with local variables, return addresses, and control flow preserved per language/ABI rules.

## 7. Interrupts, Syscalls, Mode Switches, and Context Switches Are Not Synonyms

These mechanisms interact yet remain distinct:

| Event | Nature | Guaranteed Switch to Another Task? |
| --- | --- | --- |
| **Timer interrupt** | Hardware signals a timing tick | **No**; kernel may resume the same task |
| **System call** | Task requests a kernel service | **No**; syscall may return to the same task |
| **Page fault** | Memory mapping/permission event | **No**; may resolve and resume or error |
| **Yield** | Task voluntarily gives up CPU | Not guaranteed; same task might be re-picked |
| **Task/context switch** | CPU swaps active execution unit | **Yes**, by definition switching to another task |
| **User ↔ kernel mode** | Changing CPU privilege level | Does not necessarily switch tasks |

### 7.1. Syscall Without a Task Switch

~~~text
Thread A in user mode
    -> invokes short syscall
    -> kernel handles and returns result
    -> Thread A continues in user mode
~~~

Here **privilege level changes**, yet the kernel never switches away from Thread A to Thread B.

### 7.2. Syscall That Blocks

~~~text
Thread A calls read() on an empty source
    -> kernel marks A waiting
    -> scheduler selects ready Thread B
    -> B runs on CPU
~~~

Here a **context switch** occurs because A cannot proceed.

### 7.3. Same-Process vs. Cross-Process Thread Switching

Two threads in the same process share an address space, so switching between them **need not swap full page-table contexts**. Two threads in separate processes may require an address-space context change.

Still, **never state fixed cost ratios** without knowing the OS, ISA, cache/TLB behavior, sharing patterns, and live load.

## 8. The Cost of Context Switching

Context switching delivers **fairness and responsiveness**, yet spends resources:

1. Kernel handles timer/trap entry if applicable.
2. Scheduler updates queues and picks the next thread.
3. Saving/restoring CPU registers and related state.
4. Possible eviction/cooling of hot cache lines and instructions.
5. Potential TLB, branch predictor, and locality penalties.

### 8.1. Direct vs. Indirect Overhead

- **Direct**: kernel instructions spent saving/restoring and scheduling.
- **Indirect**: cache misses and working-set warm-up after switching.

Overhead is not a **universal constant** across CPUs or switches. Only measurements in specific benchmarks reflect real cost.

### 8.2. Quantum Too Small vs. Too Large

| Quantum | Potential Benefit | Risk |
| --- | --- | --- |
| **Very small** | Ready tasks wait less in ideal RR | Frequent switches, high overhead |
| **Very large** | Fewer switches, better cache warmth | Interactive tasks wait longer |
| **Balanced** | Balances responsiveness and overhead | Still depends on workload, priorities, and policy |

If `q = 1 ms` while each switch plus cache refill costs meaningfully, management overhead steals significant CPU share. Yet never derive a "universal OS quantum" from assumed numbers.

## 9. Metrics for Evaluating Scheduling Algorithms

Consider a **single-CPU model** with no I/O and zero context-switch overhead, with per-process metrics for process \(i\):

- \(a_i\): **arrival time** — when the process enters the ready queue.
- \(b_i\): **CPU burst** — total CPU execution needed.
- \(s_i\): **first start time** — when it first receives the CPU.
- \(c_i\): **completion time** — when it finishes.

We define:

\[
\begin{aligned}
\text{Turnaround}_i &= c_i-a_i,\\
\text{Response}_i &= s_i-a_i,\\
\text{Waiting}_i &= c_i-a_i-b_i
\end{aligned}
\]

where **Waiting** is total time spent ready without running in this pure CPU-burst model. If I/O blocking time exists, never apply the last formula blindly without subtracting non-run-queue blocked time.

### 9.1. Meaning of Each Metric

| Metric | Question | Typical Goal |
| --- | --- | --- |
| **Turnaround** | How long from arrival to completion? | Low for batch/jobs |
| **Response** | How long from arrival to first execution? | Low for interactive work |
| **Waiting** | Total ready time spent waiting for CPU? | Low, without starving tasks |
| **Throughput** | How many jobs complete per unit time? | High, normalized by equivalent work |
| **CPU utilization** | Fraction of window CPU is busy? | High when loaded, never an end in itself |
| **Fairness** | Do competing tasks receive CPU per policy? | Avoid starving eligible work |
| **Deadline miss rate** | How many jobs miss deadlines? | Zero/bounded per real-time spec |

### 9.2. Response Differs from Turnaround

A job starting immediately upon arrival has **response time = 0**, yet if it needs 30 seconds of CPU its **turnaround** stays at least 30 seconds. Conversely, a tiny job queued behind long jobs suffers high response time despite its tiny burst.

### 9.3. Throughput and CPU Utilization

Over an observation window of duration \(T\):

\[
\text{Throughput}=\frac{\text{completed jobs}}{T},
\quad
\text{Utilization}=\frac{\text{busy CPU time per metric definition}}{T}.
\]

On multicore systems, always clarify whether utilization measures **one core, total core-time, or percentage normalized across all cores**. High CPU utilization never proves fast user response: a machine at 100% CPU running low-priority batch jobs can make the UI stutter.

## 10. A Shared Dataset to Compare Algorithms

Consider **one CPU**, each process having **one CPU burst**, no I/O, zero switch cost, equal base priority, and no additional arrivals outside the table:

| Process | Arrival Time \(a\) | CPU Burst \(b\) |
| --- | ---: | ---: |
| **P1** | 0 | 8 |
| **P2** | 1 | 4 |
| **P3** | 2 | 2 |

Total CPU burst:

\[
8+4+2=14.
\]

Since the CPU always has ready work once P1 arrives, final completion is at `t=14`. Let us compare **who runs when, waiting times, and completion times**.

### 10.1. Reading a Gantt Chart

~~~text
0      8     12    14
|  P1  | P2  | P3  |
~~~

Numbers mark **timestamps**, not array indices. Character widths on screen are **purely visual**, so compute using the numeric labels on the chart.

### 10.2. Tie-Breaking Rules

For reproducibility, we specify:

- When multiple eligible tasks tie on primary criteria, prefer **earlier arrival time**, then **process ID** if still tied.
- For Round Robin, at a **quantum boundary**, processes arriving **at or before that timestamp** enter the ready queue **before** the currently preempted process is appended to the tail.
- Timestamps use arbitrary units (you may think of them as ms in the model); draw no conclusions about real OS timer precision.

Tie-breaking rules are **not universal**: changing queue insertion order alters schedules and metrics even under the same algorithm name.

## 11. FCFS — First-Come, First-Served

**First-Come, First-Served (FCFS)** runs jobs in ready-queue arrival order without preemption during a CPU burst.

Using the dataset:

~~~text
t=0         t=8       t=12    t=14
|    P1      |   P2     |  P3   |
~~~

P1 arrives first and runs 0 to 8. P2 arrived at 1 so runs 8 to 12; P3 runs 12 to 14.

### 11.1. Computing Metrics

| Job | Start | Complete | Waiting = complete − arrival − burst | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 8 | 0 | 8 | 0 |
| P2 | 8 | 12 | 7 | 11 | 7 |
| P3 | 12 | 14 | 10 | 12 | 10 |

\[
\overline W_{\mathrm{FCFS}}=\frac{0+7+10}{3}=\frac{17}{3}\approx5.67.
\]

\[
\overline T_{\mathrm{FCFS}}=\frac{8+11+12}{3}=\frac{31}{3}\approx10.33.
\]

### 11.2. Pros and Cons

**Pros:** simple, low queue overhead, preserves arrival order in the model.

**Cons:** one long job upfront blocks short jobs behind it, causing the **convoy effect** and poor interactive responsiveness.

**Note:** FCFS is not a complete description of modern OS schedulers. It is a baseline model for analyzing tradeoffs.

## 12. SJF — Shortest Ready CPU Burst First

Non-preemptive **Shortest Job First (SJF)** selects the ready job with the smallest CPU burst among jobs **already arrived** whenever the CPU becomes idle.

At `t=0`, only P1 has arrived, so the scheduler **cannot pick P3 yet**. Result:

~~~text
t=0           t=8    t=10       t=14
|      P1      | P3  |    P2     |
~~~

At `t=8`, P2 needs 4 units while P3 needs 2 units, so P3 runs next.

### 12.1. Computing Metrics

| Job | Start | Complete | Waiting | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 8 | 0 | 8 | 0 |
| P2 | 10 | 14 | 9 | 13 | 9 |
| P3 | 8 | 10 | 6 | 8 | 6 |

\[
\overline W_{\mathrm{SJF}}=\frac{0+9+6}{3}=5.
\]

\[
\overline T_{\mathrm{SJF}}=\frac{8+13+8}{3}=\frac{29}{3}\approx9.67.
\]

### 12.2. Practical Difficulties with SJF

An OS rarely **knows exact future CPU bursts** before a task runs. Historical burst estimation can help, yet mispredictions degrade behavior.

If short jobs arrive continuously, long jobs risk **starvation** unless protected. SJF is optimal only under **specific modeling assumptions**, never across all real workloads.

## 13. SRTF — Shortest Remaining Time First

**Shortest Remaining Time First (SRTF)** is the **preemptive** counterpart: upon arrival of a new job, if its remaining burst is strictly shorter than the running job's remaining time (or per tie rule), the scheduler preempts.

Tracing the dataset:

1. **0–1:** P1 runs 1 unit; 7 remain.
2. **1–2:** P2 arrives with burst 4 < 7, so P2 runs; 3 remain.
3. **2–4:** P3 arrives with burst 2 < 3, so P3 runs to completion.
4. **4–7:** P2 has 3 left < P1's 7, so P2 finishes.
5. **7–14:** P1 completes its remaining 7 units.

~~~text
0    1    2       4        7             14
| P1 | P2 |  P3   |   P2   |      P1      |
~~~

### 13.1. Computing Metrics

| Job | First start | Complete | Waiting | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 14 | 6 | 14 | 0 |
| P2 | 1 | 7 | 2 | 6 | 0 |
| P3 | 2 | 4 | 0 | 2 | 0 |

\[
\overline W_{\mathrm{SRTF}}=\frac{6+2+0}{3}=\frac83\approx2.67.
\]

\[
\overline T_{\mathrm{SRTF}}=\frac{14+6+2}{3}=\frac{22}{3}\approx7.33.
\]

### 13.2. Why SRTF Lowers Averages

Short jobs finish right away, lowering average turnaround/waiting in this example. Yet P1 gets pushed to the end; continuous streams of short jobs can delay a long job severely.

Furthermore, SRTF increases **preemptions** and assumes exact remaining-time knowledge. Once real switch overhead enters, ideal shortest-remaining ordering may no longer yield best latency.

## 14. Round Robin — Time-Sliced Turns

**Round Robin (RR)** cycles through a circular ready queue: each task runs up to **quantum \(q\)**; if unfinished and unblocked, it returns to the queue tail.

Choosing **`q = 2`** with our tie-breaking rule from Section 10:

~~~text
0    2    4    6    8   10   12   14
| P1 | P2 | P3 | P1 | P2 | P1 | P1 |
~~~

Step-by-step:

- P1 runs 0–2, 6 left; P2 arrived at `t=1`, P3 at `t=2`. At `t=2`, queue has P2, P3, then P1.
- P2 runs 2–4, 2 left; re-enqueued.
- P3 runs 4–6 and completes.
- P1 runs 6–8, 4 left.
- P2 runs 8–10 and completes.
- P1 runs 10–12, 2 left, then runs 12–14 with no other ready job.

**The final two P1 slices** are drawn as two conceptual quanta. In reality, with no competing ready tasks, implementations continue running P1 **without switching out and back in**.

### 14.1. Computing Metrics

| Job | First start | Complete | Waiting | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 14 | 6 | 14 | 0 |
| P2 | 2 | 10 | 5 | 9 | 1 |
| P3 | 4 | 6 | 2 | 4 | 2 |

\[
\overline W_{\mathrm{RR}}=\frac{6+5+2}{3}=\frac{13}{3}\approx4.33.
\]

\[
\overline T_{\mathrm{RR}}=\frac{14+9+4}{3}=9.
\]

\[
\overline R_{\mathrm{RR}}=\frac{0+1+2}{3}=1.
\]

### 14.2. Why RR Aids Responsiveness

When many jobs stay ready, a newly arrived job does not wait for a preceding long job's **entire burst** before getting its first turn. RR improves response time over FCFS in interactive scenarios.

RR **does not know business deadlines or priorities**. Nor does RR minimize average waiting/turnaround: here SRTF achieved lower averages.

### 14.3. Quantum Choice Shapes Behavior Strongly

If `q` exceeds every burst, RR behaves like FCFS. If `q` is tiny, frequent turns amplify **context-switch overhead**.

**Choosing `q` is a tradeoff**, with no single ideal `q` across all hardware and workloads.

## 15. Comparing Algorithms Side by Side

Inside this **idealized model with no I/O and zero overhead**:

| Algorithm | Schedule / Order | Avg Waiting | Avg Turnaround | Avg Response |
| --- | --- | ---: | ---: | ---: |
| **FCFS** | P1 → P2 → P3 | 5.67 | 10.33 | 5.67 |
| **SJF, nonpreemptive** | P1 → P3 → P2 | 5.00 | 9.67 | 5.00 |
| **SRTF** | P1 → P2 → P3 → P2 → P1 | **2.67** | **7.33** | **0.00** |
| **RR, q=2** | P1 → P2 → P3 → P1 → P2 → P1 | 4.33 | 9.00 | 1.00 |

Values are rounded to two decimal places. Here:

- The CPU stays busy until all three finish at `t=14`.
- **Total CPU compute** is 14 in every case.
- Zero time is charged for context switches, interrupts, or scheduling.
- SRTF assumes exact remaining CPU times, unavailable in real life.
- RR's last row combines two consecutive P1 quanta into the order summary.

**Never conclude "SRTF always beats RR in every system."** This table compares only averages on three jobs under strict assumptions. Fairness, deadlines, dynamic load, unknown bursts, and context-switch overhead change real-world choices.

## 16. Priority Scheduling

A scheduler can assign a **priority** to each task; higher-priority ready tasks take precedence for CPU time. Priorities can be:

- Assigned statically by policy.
- Adjusted dynamically based on CPU usage, task type, wait time, or fairness rules.
- Combined with deadlines or separate scheduling classes.

**Never assume** larger numeric values mean higher priority: priority encoding conventions vary across APIs and OSes.

### 16.1. Preemptive vs. Nonpreemptive Priority

When a higher-priority task arrives while a lower-priority task runs:

- **Preemptive** policy can preempt immediately and switch to the higher-priority task.
- **Nonpreemptive** policy waits until the current task finishes its burst or yields.

### 16.2. Starvation

If high-priority tasks keep arriving ready, low-priority tasks may never run, suffering **starvation**.

A mitigation is **aging**: gradually boosting the effective priority of tasks waiting too long. Exact boost rates and formulas must be specified by the algorithm rather than treated as universal rules.

### 16.3. Priority Does Not Override Permissions

Priority governs **CPU scheduling order**, never letting a high-priority task read another process's RAM, bypass auth, or mutate unauthorized DB rows. Resource scheduling and **security boundaries** are distinct OS layers.

## 17. MLFQ — Multilevel Feedback Queue

**Multilevel Feedback Queue (MLFQ)** is a family of policies using **multiple priority queues**, adapting priority from observed CPU usage and waiting history.

An illustrative MLFQ design:

- Queue Q0 has high priority and a small quantum.
- Queue Q1 has medium priority and a larger quantum.
- Queue Q2 has low priority and a longer quantum.
- New jobs start in Q0.
- Exhausting a quantum demotes the job to a lower queue.
- Waiting too long periodically promotes/boosts jobs back up.

~~~mermaid
flowchart TB
    N["New job"] --> Q0["Q0: high priority, short quantum"]
    Q0 -->|"Quantum exhausted per policy"| Q1["Q1: medium priority"]
    Q1 -->|"Remains CPU-bound"| Q2["Q2: low priority"]
    Q2 -->|"Periodic aging/boost"| Q0
    Q1 -->|"Rule-based boost"| Q0
~~~

This diagram illustrates **one example MLFQ**, not the exact scheduler spec of every OS.

### 17.1. Why MLFQ Is Influential

Interactive tasks typically run **short CPU bursts** before blocking on keys, network, or disk. Batch CPU-bound tasks repeatedly **burn full quanta**. MLFQ infers behavior from past slices to favor interactive responsiveness **without needing future burst lengths upfront**.

### 17.2. Risks and Hard Tradeoffs

- Gaming behavior if processes repeatedly yield right before quantum expiry under naive rules.
- Starving long jobs if CPU-bound tasks drop down with no aging boost.
- Tuning many parameters and queue levels behaves unpredictably compared to plain RR.
- I/O-bound tasks can also have heavy CPU phases; classification is never perfect.

Hence MLFQ is an **adaptive design family**, not one fixed algorithm with a single universal parameter table.

## 18. Fairness: What Does Sharing the CPU Fairly Mean?

"Fairness" carries multiple definitions:

1. **Equal share**: two eligible tasks receive roughly equal CPU time over a sufficiently long window.
2. **Weighted share**: higher-weight tasks receive proportionally larger CPU shares.
3. **No starvation**: legitimate runnable tasks are never stalled indefinitely by competing tasks.
4. **Isolation**: one user group or container cannot monopolize CPU away from another group.
5. **Deadline fairness**: time-constrained real-time work follows deadline rules rather than equal slicing.

### 18.1. Weighted Shares

Suppose tasks A and B are both CPU-bound and always ready with weights:

\[
w_A=3,\quad w_B=1.
\]

Under ideal proportional CPU sharing:

\[
\text{share}_A=\frac{3}{3+1}=\frac34,\qquad
\text{share}_B=\frac{1}{3+1}=\frac14.
\]

This does not demand exact 3 ms for A and 1 ms for B inside every tiny 4 ms tick. Fairness holds over an **appropriate time window** subject to readiness, group caps, and arrivals.

### 18.2. Virtual CPU Time

Fair-share schedulers often track normalized **virtual runtime**: a task consuming more CPU relative to its weight drops in relative eligibility so lagging tasks catch up.

This is an illustrative concept. **Never equate one textbook formula with the exact internal scheduler across every Linux kernel version**: algorithms, data structures, and selection rules evolve across kernel releases.

### 18.3. Average Fairness vs. Tail Latency

Two tasks might split CPU 50/50 over one minute yet one task waits **20 seconds straight** before getting its half. Total-time fairness does not automatically guarantee **low response latency**. Always inspect max wait, p95/p99 latencies, and service targets.

## 19. CPU-Bound, I/O-Bound, and Execution Bursts

**CPU-bound**: time is dominated by CPU computation—sorting, compression, encryption with minimal external waiting.

**I/O-bound**: progress is paced by disk, network, database, or device waits rather than CPU arithmetic speed.

Many programs **alternate** between CPU bursts and I/O waits:

~~~text
Task A:
    CPU 2 ms -> Network wait 10 ms -> CPU 1 ms
                (blocked)             (ready/running after wakeup)

Task B:
    CPU 12 ms continuously (CPU-bound in this example)
~~~

### 19.1. Why the Scheduler Distinguishes Ready vs. Blocked

While A waits 10 ms on the network, keeping A on CPU will not make packets arrive sooner. The scheduler picks **another ready task**, such as B, keeping CPU busy productively.

When networking completes, A returns to ready. The delay between wakeup and resuming on CPU is often called **scheduler / run-queue latency**, though exact tool definitions vary.

### 19.2. Waiting Time with I/O

Suppose A arrives at `t=0`, runs CPU `0–2`, blocks on I/O `2–7`, runs CPU `7–8`, and completes. Assuming no competing task delayed A on CPU:

- Total turnaround = 8.
- Total CPU time = 3.
- Total blocked I/O time = 5.
- **Ready waiting time = 0**.

Mechanically applying Section 9's `turnaround − CPU burst` gives `8 − 3 = 5`, yet **5 here is I/O block time**, not run-queue wait time. Multi-phase CPU/I/O models must account for blocked time separately.

### 19.3. High CPU Utilization Is Not Always Good

A DB-bound API can consume tiny CPU yet respond slowly. Spawning threads until CPU hits 100% can inflate **lock contention, memory footprint, and latency** without raising throughput.

**Metrics must track the real bottleneck and user goal**: monitor latency, requests/second, waiting connections, DB time, queue depth, and CPU utilization together.

## 20. Blocking, Wakeup, and Event Waiting

A task lacking compute work may:

- **Block on I/O**: waiting for a file, socket, or device.
- **Block on synchronization**: waiting on a mutex, condition variable, or semaphore.
- **Sleep on a timer**: eligible again only after a time point.
- **Wait on another thread/process**: `join`, `wait`, message receive.

The OS connects **completion events** with **wakeup** operations.

### 20.1. Socket Wait Flow

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant K as Kernel
    participant B as Thread B
    A->>K: recv(socket)
    Note over A: Blocked if empty and blocking mode
    K-->>B: Dispatcher selects ready B
    Note over B: Uses CPU for other work
    K-->>A: Socket readable, wakes A
    Note over A: Ready, waits until scheduler selects A
    K-->>A: A resumes execution
~~~

This depicts a **blocking socket** when empty. With **nonblocking sockets** or async APIs, the syscall returns "not ready yet" immediately and an event loop handles waiting.

### 20.2. Spinning vs. Blocking

A thread could poll in a loop:

~~~python
# Anti-pattern: DO NOT use for long event waits.
# while not condition_ready():
#     pass
~~~

This is **busy waiting**: burning CPU while waiting. A **blocking wait** letting the kernel remove the thread from ready/running saves CPU whenever waits are non-trivial.

Even so, **spinlocks** can make sense in very short kernel critical paths where sleeping costs more or is forbidden. Never declare all spin loops wrong unconditionally; context, wait duration, and preemption rules matter.

### 20.3. Wakeup Does Not Guarantee Immediate Execution

Upon I/O completion, a thread only becomes ready. If higher-priority work holds the CPU or quota throttles the group, the woken thread still waits. Thus **I/O latency** and **CPU scheduling latency** are separate contributors.

## 21. Event Loops, Async, and Coroutines Do Not Replace the Kernel Scheduler

An application can run thousands of async tasks on one or a few **OS threads**. For instance, an async web handler:

~~~python
import asyncio


async def fetch_example(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"{name}: done"


async def main() -> None:
    results = await asyncio.gather(
        fetch_example("A", 0.1),
        fetch_example("B", 0.2),
    )
    print(results)


if __name__ == "__main__":
    asyncio.run(main())
~~~

Here `asyncio.sleep` **yields control to the event loop** so other tasks run; it neither busy-waits on CPU nor spawns two OS threads.

### 21.1. Two Layers of Scheduling

~~~text
Kernel scheduler
    selects: OS Thread X
        |
        v
User-space event loop running on X
    selects ready coroutine A or B
~~~

The kernel does not normally see each coroutine as an individually scheduled kernel thread. It schedules **the thread hosting the event loop**, while the event loop picks which coroutine resumes at `await` points.

### 21.2. CPU-Bound Loops Starve the Event Loop

~~~python
async def bad_cpu_task() -> int:
    total = 0
    for i in range(20_000_000):
        total += i
    return total
~~~

An `async` function **never yields the CPU automatically** during loops lacking `await`. On a single-threaded event loop, it stalls all other coroutines.

Mitigations:

- Offload heavy compute to a **process pool** or dedicated worker.
- Use native extensions with appropriate release/parallel mechanisms.
- Yield periodically in short slices where semantics permit.

**Never confuse** `async` with **multicore parallelism**. Application concurrency and hardware parallelism remain distinct.

### 21.3. Threads, Processes, and Coroutines Have Different Costs

An OS thread needs stack space and kernel metadata; a process adds address-space and resource isolation; a coroutine typically maintains compact user-space state. Exact numbers vary by runtime, stack size, optimizations, and OS.

Choose your concurrency model for workload shape, isolation, and correctness—not marketing benchmarks about max task counts.

## 22. Scheduling Across Multiple CPU Cores

With multiple cores, the scheduler also decides **which task runs on which core**.

~~~text
Time:         0      2      4      6
Core 0:       |  A   |  A   |  C   |
Core 1:       |  B   |  B   |  D   |
~~~

Two cores run in parallel, yet placement is subtler than "split half the threads onto the other core."

### 22.1. Load Balancing

If Core 0 has 20 ready tasks and Core 1 sits idle, migrating tasks balances capacity. Yet migration has costs:

- Warm caches and data locality are disrupted.
- Memory may sit closer to one NUMA node than another.
- Cores may have asymmetric capacity or thermal load.
- Some tasks enforce CPU affinity constraints.

The scheduler must balance **core utilization** against **migration overhead**.

### 22.2. Global Queue vs. Per-CPU Run Queues

Two conceptual designs:

| Design | Idea | Tradeoffs |
| --- | --- | --- |
| **Global ready queue** | All cores pull tasks from one shared queue | Easy fairness model, higher lock contention |
| **Per-CPU run queue** | Each core manages its own ready queue with balancing | Better cache locality, needs load migration |

Modern operating systems combine hierarchical queues and **scheduling classes**. These are **design patterns**, not claims that any specific OS runs a single naive queue.

### 22.3. Work Stealing

In some runtimes/thread pools, idle workers **steal work** from busy workers' queues. **Work stealing** appears in runtimes and specialized schedulers, without meaning every OS kernel uses it for all OS threads.

Work stealing balances unpredictable task sizes at the cost of extra locking, locality shifts, and task reordering.

### 22.4. Logical CPUs, Physical Cores, and SMT

An 8-core CPU with 2-way SMT reports 16 logical CPUs to the OS. However, sibling hardware threads share execution units and caches inside the same physical core. Never multiply single-core throughput linearly by logical CPU count.

## 23. CPU Affinity, Cache Locality, and NUMA

**CPU affinity** restricts or biases a task to run on a specific set of CPUs per OS APIs.

### 23.1. Why Not Migrate Threads Constantly?

A thread scanning a big array keeps hot lines in its current core's cache. Bouncing across cores forces **cache misses and coherence traffic**. Keeping threads sticky often boosts speed.

However, **overly rigid affinity** can overload one core while siblings sit idle. Neither "always pin" nor "always migrate" wins every workload.

### 23.2. NUMA

On **Non-Uniform Memory Access (NUMA)** systems, memory access latency differs between memory attached to a CPU socket's local node and remote nodes.

~~~text
NUMA Node 0: CPU group A + memory A
NUMA Node 1: CPU group B + memory B

Thread on CPU group A:
    reading memory A can be faster than reading memory B
    (depending on topology and access pattern)
~~~

Schedulers and memory allocators coordinate to preserve **task/data locality**, especially for high-RAM, high-bandwidth workloads.

### 23.3. Cache Coherence and False Sharing

Two threads on separate cores mutating two unrelated variables residing on **the same cache line** trigger continuous cache-line bouncing, known as **false sharing**.

Thus high CPU utilization does not guarantee high throughput. You may need to adjust **data layout, padding, synchronization, and partitioning**, not just thread priorities.

## 24. Locks, Scheduling, and Priority Inversion

**Priority inversion** happens when a high-priority task is delayed by a resource held by a low-priority task while medium-priority tasks keep preempting the low-priority holder.

Example:

- **L**: low priority, holds mutex M.
- **H**: high priority, needs mutex M so blocks waiting on L.
- **M**: medium priority, doesn't touch M yet keeps running CPU-bound.

~~~text
L holds lock M
H wakes up, needs M -> blocks
M becomes runnable and preempts L
L never gets CPU to release M
H stalls despite highest priority
~~~

### 24.1. Why This Is Not Ordinary Starvation

H is not missing CPU simply because the scheduler prefers M over H directly: H is **blocked on a lock owned by L**. Resource dependency couples L's progress to H's deadline.

### 24.2. Priority Inheritance

A mitigation is **priority inheritance**: under supported mutex protocols, L **temporarily inherits H's higher priority** while holding M so it finishes its critical section promptly and releases M.

Priority inheritance does **not** solve:

- Deadlocks from inconsistent lock ordering.
- Arbitrary wait dependencies outside supported lock protocols.
- All contention or missed-deadline scenarios.

It targets **specific synchronization and scheduler models**.

### 24.3. Mutexes, Spinlocks, and Condition Variables

| Primitive | Idea | Watchouts |
| --- | --- | --- |
| **Mutex** | Exclusive ownership of a critical section | May sleep on contention; must unlock cleanly |
| **Spinlock** | Brief busy-wait when contended | Wastes CPU spinning; unsuitable for long waits |
| **Condition variable** | Wait for state predicate changes paired with a mutex | Re-check predicate in a loop; handle spurious wakeups |
| **Semaphore** | Synchronization via permit counts | Define resource invariants and release ownership |

A "fair" scheduler never eliminates race conditions or deadlocks. **Concurrent correctness** must be engineered explicitly.

## 25. Real-Time Scheduling: Deadlines Differ from Average Responsiveness

A **real-time system** prioritizes **meeting specified time bounds**, rather than merely achieving lowest average execution time.

Examples:

- Motor control updating every 5 ms.
- Audio playback filling hardware DMA buffers before underrun.
- Safety monitors raising alerts within strict deadlines.

### 25.1. Hard vs. Soft Real-Time

- **Hard real-time**: missing a deadline breaks system safety or core correctness critically.
- **Soft real-time**: occasional missed deadlines degrade quality/throughput while operation continues per policy.

Classify based on **application requirements**, not labels like "audio" or "embedded."

### 25.2. EDF — Earliest Deadline First

**EDF** selects the ready job with the **earliest absolute deadline**. Under preemptive EDF, a newly ready job with an earlier deadline can preempt the running job.

~~~text
Job A: deadline t=10
Job B: deadline t=7
If both ready with no other constraints:
    EDF prioritizes B
~~~

Under **ideal uniprocessor preemptive models with independent jobs and zero scheduling/lock overhead**, EDF has strong deadline-schedulability optimality. Never claim "EDF guarantees every deadline on all hardware and loads."

### 25.3. Rate-Monotonic Scheduling (RMS)

For **periodic** tasks, *fixed-priority* RMS assigns higher priority to tasks with **shorter periods** under standard assumptions.

Let:

- \(C_i\): CPU execution needed per period.
- \(T_i\): release period.

Ideal CPU utilization:

\[
U=\sum_{i=1}^{n}\frac{C_i}{T_i}.
\]

For instance, A needs 1 ms every 5 ms and B needs 2 ms every 10 ms:

\[
U=\frac15+\frac2{10}=0.4.
\]

`0.4` only shows **40% total ideal CPU utilization**. It **does not prove** all deadlines hold under blocking, interrupts, cache misses, jitter, or arbitrary deadlines.

### 25.4. Schedulability Analysis

Real-time verification requires specifying:

- Relative and absolute deadlines.
- Worst-case execution time (**WCET**) under defined conditions.
- Periods, release jitter, and arrival times.
- Maximum blocking on locks/I/O.
- Interrupt, context-switch, and OS background overhead.
- Core count, priorities, and CPU budget enforcement.

A 40% average CPU utilization **never guarantees deadlines** if a rare critical section stalls 20 ms or a wakeup arrives late.

## 26. Jitter, Wakeup Latency, and User Experience

**Jitter** is unwanted variance in event timing relative to expected cadence, such as:

- Intervals between timer callbacks.
- Delay between wakeup and actual execution.
- Variance against periodic deadlines.

In audio playback, buffers must fill before hardware drains them; one late spike causes audible glitches even when **average latency** looks low.

### 26.1. Latency Breakdown

A request experiences:

\[
\begin{aligned}
T_{\text{total}} \approx &\;T_{\text{network}}+
T_{\text{queue}}+
T_{\text{CPU}}\\
&+T_{\text{I/O/DB}}+
T_{\text{serialization}}+
T_{\text{other}}.
\end{aligned}
\]

This is a **conceptual decomposition**: components overlap in async systems, and "queue" spans app, kernel, DB, and network queues.

### 26.2. When p95/p99 Matters

An API averaging 20 ms where 1% of requests take 2 seconds feels vastly worse than one holding steady near 25 ms. Percentiles like p95/p99 reveal **tail latency**, provided sample sizes, time windows, and timeout accounting are sound.

When requests lag, never blame the kernel scheduler blindly: time often sits in **connection pools, locks, DB queries, or network stalls**.

## 27. Containers, Virtual Machines, and CPU Budgets

In cloud deployments, applications run inside **containers** or **virtual machines**, adding scheduling layers:

- **Host kernel scheduler** dispatches runnable threads onto host CPUs.
- **Cgroup/container policies** cap CPU quotas or assign weights to task groups depending on the OS.
- **Hypervisor** (when present) schedules virtual CPUs (vCPUs) onto physical cores.
- **Guest OS** inside a VM schedules guest threads across its visible vCPUs.

### 27.1. A vCPU Is Not Necessarily a Dedicated Physical Core

Depending on VM class and cloud provider policies, vCPUs may **share underlying physical cores** across VMs or map differently. Never assume "8 vCPUs = 8 dedicated physical cores" unless your infrastructure contract explicitly guarantees it.

### 27.2. CPU Quotas and Throttling

If a container has a **per-period CPU quota** and burns its budget early in that period, it gets **throttled** until the next period even while host logical CPUs sit idle overall.

~~~text
Host still has spare CPU capacity
    yet
Container A exhausted its period budget
    -> A's runnable tasks wait until next period
    -> latency spikes even though A has work ready
~~~

Exact behavior depends on cgroup version, settings, and OS. Never blame all container latency on Round Robin quanta.

### 27.3. "100% CPU" Needs a Clear Denominator

"100%" in monitoring can mean:

- One logical CPU saturated.
- Container's full CPU quota consumed.
- Normalized total across all host cores.
- Combined core-time across multiple threads per tool convention.

Never compare CPU% numbers from two tools without knowing **their denominators**.

## 28. CPU Scheduling Never Replaces Algorithm Choice

Code running an \(O(n^2)\) algorithm on large inputs burns huge CPU. The scheduler can **share CPU fairly**, yet cannot turn \(O(n^2)\) into \(O(n)\) merely by giving the program more slices.

### 28.1. An Example

~~~python
def count_matching_pairs(values: list[int]) -> int:
    count = 0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] == values[j]:
                count += 1
    return count
~~~

This performs **\(O(n^2)\)** comparisons in general. If the goal is simply counting **equal pairs**, count frequencies and sum \(\binom{c_v}{2}\):

~~~python
from collections import Counter


def count_matching_pairs_fast(values: list[int]) -> int:
    frequency = Counter(values)
    return sum(c * (c - 1) // 2 for c in frequency.values())


assert count_matching_pairs([1, 1, 2, 2, 2]) == 4
assert count_matching_pairs_fast([1, 1, 2, 2, 2]) == 4
~~~

With hashable elements and expected \(O(1)\) hash lookups, the second approach achieves **expected \(O(n)\) time** and \(O(u)\) extra memory for \(u\) distinct values.

### 28.2. Complexity and Scheduling Solve Different Questions

- **Algorithm**: how many operations does the problem need as \(n\) grows?
- **Scheduler**: how do competing tasks share CPU execution opportunities?
- **Microarchitecture**: how fast does each instruction/loop run?
- **System**: how much time goes to I/O, locks, networking, and memory?

When an API lags, **profile and break down time components** before tuning priorities, adding threads, or rewriting algorithms blindly.

## 29. Scheduling and Queues Across Service Architectures

In web backends and data systems, "scheduler" spans distinct layers:

| Layer | Scheduled Unit | Example |
| --- | --- | --- |
| **Kernel CPU scheduler** | Runnable OS thread/task | Web server thread receives CPU |
| **Runtime event loop** | Ready coroutine/callback | Task resumes after I/O |
| **Thread/process pool** | Queued worker job | Grading or image resizing |
| **Message broker / consumer** | Pending message | Report generation, notification job |
| **Job scheduler** | Time-triggered job | Nightly batch pipeline |
| **Database query scheduler** | Query/task inside DB engine | Worker and resource allocation per query |

### 29.1. Do Not Merge All These Queues Mentally

One HTTP request may wait sequentially in:

1. The load balancer.
2. Application worker accept queue.
3. OS run queue for a **thread's CPU**.
4. DB connection pool.
5. DB engine query execution.
6. Network transmit buffer back to client.

Only **step 3** directly represents kernel CPU scheduling, even though CPU affects work in other layers too.

### 29.2. Adding Workers Does Not Always Boost Throughput

If a DB handles at most \(M\) queries/second, adding 1,000 API workers lengthens DB wait queues, raises context-switching overhead, and wastes RAM. **Concurrency limits** and **backpressure** often stabilize latency much better.

### 29.3. Latency Root-Cause Map

~~~mermaid
flowchart TD
    A["API latency rises"] --> B{"Is app CPU saturated?"}
    B -- "Yes" --> C["Profile code, quotas, run queue, contention"]
    B -- "No" --> D["Measure I/O, network, DB, locks, app queues"]
    C --> E["Identify true bottleneck"]
    D --> E
    E --> F["Adjust algorithm / resources / limits / schedule"]
    F --> G["Re-measure on identical workload"]
~~~

This flowchart only illustrates **hypothesis framing**. Even when total host CPU looks low, one core or one event loop can still be saturated, so inspect at the right granularity.

## 30. Simulating FCFS and Round Robin in Python

To solidify scheduling mechanics, we can **simulate discrete time**. This simulation:

- Uses **integer time units**, each unit representing one CPU unit.
- Models **one CPU**, pure CPU bursts with no I/O blocking.
- Omits context-switch cost and unexpected interrupts.
- FCFS completes one job's full burst before starting the next.
- Round Robin uses positive integer `quantum`; newly arriving jobs enter the ready queue tail (ordered by arrival/ID) **before the expiring running job is re-enqueued** at quantum end.
- Outputs **execution segments** and per-job metrics.

This is an **educational model**, not a kernel scheduler implementation or a benchmark of real CPU speed.

### 30.1. Input Types and Contract Validation

~~~python
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    name: str
    arrival: int
    burst: int


JOBS = [
    Job("P1", 0, 8),
    Job("P2", 1, 4),
    Job("P3", 2, 2),
]


def validate_jobs(jobs: list[Job]) -> list[Job]:
    if not jobs:
        raise ValueError("At least one job is required")

    names = set()
    for job in jobs:
        if not isinstance(job, Job):
            raise TypeError("Every element must be a Job")
        if not job.name or job.name in names:
            raise ValueError("Job name must be non-empty and unique")
        if type(job.arrival) is not int or job.arrival < 0:
            raise ValueError("arrival must be a non-negative integer")
        if type(job.burst) is not int or job.burst <= 0:
            raise ValueError("burst must be a positive integer")
        names.add(job.name)

    return sorted(jobs, key=lambda j: (j.arrival, j.name))
~~~

**Design note:** `Job` holds mandatory attributes while `validate_jobs` rejects negative arrivals, zero bursts, and duplicate names. Checking `type(...) is int` rejects Python `bool` values acting as `int` subclasses.

### 30.2. Summarizing Metrics from a Completed Schedule

Each schedule segment has form:

~~~text
(start, end, job_name)
Example: (0, 2, "P1")
~~~

The function below computes metrics in the single-burst, no-I/O model:

~~~python
def summarize(jobs: list[Job], segments):
    by_name = {job.name: job for job in jobs}
    first_start = {}
    completion = {}
    cpu_used = {job.name: 0 for job in jobs}

    for start, end, name in segments:
        if name not in by_name or end <= start:
            raise ValueError("Invalid segment")
        if start < by_name[name].arrival:
            raise ValueError("Job ran before arrival")
        first_start.setdefault(name, start)
        completion[name] = end
        cpu_used[name] += end - start

    metrics = {}
    for job in jobs:
        if job.name not in completion:
            raise ValueError("Job did not finish")
        if cpu_used[job.name] != job.burst:
            raise ValueError("CPU time does not match burst")

        turnaround = completion[job.name] - job.arrival
        waiting = turnaround - job.burst
        response = first_start[job.name] - job.arrival
        metrics[job.name] = {
            "complete": completion[job.name],
            "turnaround": turnaround,
            "waiting": waiting,
            "response": response,
        }

    return metrics
~~~

This function assumes the **input schedule was emitted in valid chronological order**. It does not check every invariant such as overlapping segments on one CPU. A stricter validator would enforce `start >= prev_end`, non-negative timestamps, and policy rules.

### 30.3. FCFS Scheduler

~~~python
def schedule_fcfs(jobs: list[Job]):
    ordered = validate_jobs(jobs)
    time = 0
    segments = []

    for job in ordered:
        # If no job is ready yet, the CPU idles.
        time = max(time, job.arrival)
        end = time + job.burst
        segments.append((time, end, job.name))
        time = end

    return segments, summarize(ordered, segments)
~~~

On one CPU, FCFS waits if the queue empties; `time = max(time, job.arrival)` explicitly leaves **idle** gaps between jobs.

### 30.4. Round Robin Scheduler

~~~python
def schedule_rr(jobs: list[Job], quantum: int):
    ordered = validate_jobs(jobs)
    if type(quantum) is not int or quantum <= 0:
        raise ValueError("quantum must be a positive integer")

    remaining = {job.name: job.burst for job in ordered}
    ready = deque()
    segments = []
    time = 0
    next_index = 0
    completed = 0
    total = len(ordered)

    def enqueue_arrivals(now: int):
        nonlocal next_index
        while (
            next_index < total
            and ordered[next_index].arrival <= now
        ):
            ready.append(ordered[next_index].name)
            next_index += 1

    while completed < total:
        if not ready:
            # When nobody is ready, advance directly to next arrival.
            if next_index >= total:
                raise AssertionError("No jobs remaining to run")
            time = max(time, ordered[next_index].arrival)
            enqueue_arrivals(time)

        name = ready.popleft()
        used = min(quantum, remaining[name])
        end = time + used
        segments.append((time, end, name))
        remaining[name] -= used
        time = end

        # Enqueue new arrivals BEFORE the job whose quantum just expired.
        enqueue_arrivals(time)
        if remaining[name] > 0:
            ready.append(name)
        else:
            completed += 1

    return segments, summarize(ordered, segments)
~~~

`enqueue_arrivals` pushes jobs with `arrival <= time` in sorted order. At quantum end, arrivals enter before re-enqueuing the running job, matching our stated **RR tie-breaking rule**.

### 30.5. Checking Against the Gantt Tables

~~~python
fcfs_segments, fcfs_stats = schedule_fcfs(JOBS)
assert fcfs_segments == [
    (0, 8, "P1"),
    (8, 12, "P2"),
    (12, 14, "P3"),
]
assert [fcfs_stats[name]["waiting"] for name in ("P1", "P2", "P3")] == [
    0, 7, 10
]

rr_segments, rr_stats = schedule_rr(JOBS, quantum=2)
assert rr_segments == [
    (0, 2, "P1"),
    (2, 4, "P2"),
    (4, 6, "P3"),
    (6, 8, "P1"),
    (8, 10, "P2"),
    (10, 12, "P1"),
    (12, 14, "P1"),
]
assert [rr_stats[name]["waiting"] for name in ("P1", "P2", "P3")] == [
    6, 5, 2
]
assert [rr_stats[name]["response"] for name in ("P1", "P2", "P3")] == [
    0, 1, 2
]
assert sum(job.burst for job in JOBS) == 14
~~~

These `assert` checks are **code for learners to run and extend**, derived directly from the timeline and model contract.

### 30.6. Simulation Complexity

With `n` jobs and `k` total quantum slices issued:

- Sorting arrivals: **\(O(n \log n)\)**.
- FCFS after sorting: **\(O(n)\)**.
- RR after sorting: **\(O(n + k)\)** using amortized `O(1)` `deque` append/popleft.
- Job tracking memory: **\(O(n)\)** excluding output segments.
- Recording segments: **\(O(k)\)** space in RR.

If `q` is tiny, `k` grows large relative to `n`. **Simulation complexity** differs from production kernel schedulers handling priorities, multiple cores, timeouts, wakeups, and specialized data structures.

## 31. Simulation Edge Cases

Test beyond P1/P2/P3. An educational simulator should handle:

### 31.1. A Single Job

~~~python
one = [Job("A", 0, 5)]
segments, stats = schedule_rr(one, quantum=2)
assert segments == [
    (0, 2, "A"),
    (2, 4, "A"),
    (4, 5, "A"),
]
assert stats["A"]["waiting"] == 0
assert stats["A"]["response"] == 0
~~~

In a real OS, with no other ready tasks, the CPU continues without **switching to another task** at each slice boundary even though this simulation emits discrete segments.

### 31.2. Idle CPU Gaps

~~~python
late = [
    Job("A", 3, 2),
    Job("B", 10, 1),
]
segments, stats = schedule_fcfs(late)
assert segments == [(3, 5, "A"), (10, 11, "B")]
assert stats["A"]["waiting"] == 0
assert stats["B"]["waiting"] == 0
~~~

The CPU idles during `0–3` and `5–10`. Measured over `0–11`, CPU utilization is `3/11`; over `3–11` it differs. **Always state your measurement window.**

### 31.3. Invalid Quantum

~~~python
try:
    schedule_rr(JOBS, quantum=0)
except ValueError:
    pass
else:
    raise AssertionError("Quantum 0 must be rejected")
~~~

### 31.4. Arrival Exactly at Quantum Expiry

In our baseline dataset, P3 arrives at `t=2` **right when P1's quantum expires**. Re-enqueuing P1 **before** inserting P3 produces a different RR schedule. Always specify **simultaneous event ordering** in exams or simulators.

### 31.5. Half-Open Completion Intervals

In the model, a job running from `t=10` to `t=12` finishes at **`t=12`**. Duration is `2`, not `3`. Confusing half-open intervals \([10,12)\) with inclusive endpoint counting causes off-by-one burst bugs.

### 31.6. Simulator Validation Checklist

- Never run a job before its arrival time.
- At most **one** job holds a CPU at any instant.
- Each job receives total CPU equal to its burst.
- Every job finishes or deadlocks/stalls are caught explicitly.
- Zero negative or zero-length segments.
- Explicit simultaneous arrival/quantum tie-breaking.
- Idle periods handled when ready queue empties.
- Blocked I/O time excluded from ready waiting metrics.

## 32. Case Study: Slow Learning API Despite Non-Saturated CPU

A submission service runs these steps:

~~~text
HTTP receives request
  -> authenticate
  -> validate JSON
  -> query DB to check assignment open
  -> write submission
  -> return response
~~~

Suppose:

- App CPU measures only 30% under its metric.
- p99 latency spikes from 100 ms to 2 seconds.
- Requests pile up waiting on DB connections.

### 32.1. What Not to Do First

Do not immediately conclude "the scheduler is dividing CPU poorly" and crank up app priority or spawn thousands more threads. If the bottleneck is the **DB connection pool / database**, adding concurrency lengthens queues and wastes RAM without **making the database faster**.

### 32.2. What to Measure

| Location | Suggested Metric | Question |
| --- | --- | --- |
| Web server | Request queue depth, pending tasks | How long do requests wait at the app queue? |
| Kernel / CPU | Run queue delay, per-core utilization | Do ready threads get CPU promptly? |
| Runtime | Event loop lag, thread pool utilization | Is CPU-bound work blocking the loop? |
| DB pool | Acquire wait time, active connections | Are free connections exhausted? |
| Database | Query latency, lock waits, I/O waits | Which queries lag; is lock contention happening? |
| Network | RTT, retransmissions, timeouts | Is delay outside the process? |

### 32.3. Evidence-Based Remediation

If measurements show time sits in the DB:

- Optimize slow queries and add proper indexes.
- Reduce network round-trips.
- Enforce concurrency caps and backpressure.
- Size pools to true DB capacity.
- Audit transactions holding locks too long.

Re-measure on the **exact same workload** after each change. Tune OS CPU policies, quotas, or worker pinning only when run-queue wait times actually show CPU starvation.

## 33. Case Study: Real-Time Audio Stuttering Despite Low Average Latency

An audio engine fills buffers every 10 ms. Suppose:

- Average CPU time per buffer is only 1 ms.
- Occasionally the audio thread waits on a lock, wakes late, or faces CPU contention.
- A few buffers arrive late, producing audible dropouts.

### 33.1. Why "10% CPU" Is Not Enough

Low average CPU never guarantees the thread runs **on time**. One 15 ms stall breaks a 10 ms deadline even if 99 other frames run fast.

### 33.2. Design Direction

- Eliminate or minimize blocking I/O on the critical path.
- Avoid unbounded-wait locks inside audio callbacks.
- Prefer data structures and allocators with predictable latency.
- Control background load and CPU throttling.
- Measure **jitter, wakeup latency, and deadline misses** on target hardware.
- Enable real-time scheduling **only where supported and well understood**; careless high priorities can starve vital system tasks.

### 33.3. Scheduling vs. Audio Data Integrity

Even when deadlines hold, malformed audio formats or buffer underruns still break sound. Scheduling is **one piece** of correctness; data pipelines, buffering, synchronization, and drivers must fit too.

## 34. Practical Investigation Workflow for Scheduling Issues

When an app lags or stutters, follow an evidence-first workflow:

1. **Define the user-visible symptom:** high latency, batch slowdown, dropped frames, missed deadlines.
2. **Define scope:** one thread, one process, one core, one container, or whole host?
3. **Record the time window:** peak load, startup, or after long uptime?
4. **Decompose time:** CPU running, ready waiting, blocked I/O, lock waits, app queue waits.
5. **Check per-core utilization and quotas:** avoid trusting a single aggregate CPU%.
6. **Check CPU-bound execution:** profilers, algorithms, tight loops, event loop stalls.
7. **Check blocking:** DB, disk, network, locks, condition variables.
8. **Check migration/cache/NUMA** on large locality-sensitive workloads.
9. **Check priorities/deadlines** for timing-sensitive tasks.
10. **Adjust one assumption or parameter systematically**, then re-measure.
11. **Record configuration and evidence**, avoiding conclusions from a lone CPU graph.

### 34.1. Distinguishing Similar-Sounding Metrics

| Term | What It Measures | What It Should NOT Be Mistaken For |
| --- | --- | --- |
| **CPU time** | Time actually executing on CPU per tool definition | Request wall-clock latency |
| **Wall time** | Elapsed real-world time between two timestamps | Active CPU busy time alone |
| **Run-queue wait** | Time spent ready waiting for a CPU | Network or DB wait time |
| **I/O wait** | External wait time per tool/definition | Automatically a broken CPU |
| **Context switches** | Switch counts by category measured | Equal to every timer interrupt |
| **Thread count** | Total created/live threads | Cores running in parallel |
| **Load average** | OS load metric often combining runnable and uninterruptible tasks | Exact count of threads actively on CPU |
| **CPU throttling** | Execution paused by budget/quota | Physical machine exhausting hardware CPU |

### 34.2. Tools Only Make Sense in Context

Across OSes, telemetry sources include:

- System monitors / task managers and profilers.
- Kernel tracing / hardware performance counters where permitted.
- Language/runtime profilers for threads, locks, coroutines, and GC.
- Container/orchestrator metrics.
- Distributed tracing across API and DB boundaries.

You do not need to memorize one command to understand this lesson. Know **what quantity you want to measure, which layer the tool observes, and what denominator/assumptions apply**.

## 35. Common Misconceptions

| Misconception | Correction |
| --- | --- |
| "Multiple processes all run simultaneously on one core" | One core interleaves tasks; parallelism needs concurrent execution units |
| "One program equals one thread" | Processes can hold multiple threads; runtimes also multiplex coroutines |
| "Blocked tasks sit in ready waiting for CPU" | Blocked awaits an event/I/O; only ready tasks compete for CPU |
| "Every timer interrupt causes a context switch" | The kernel may resume the same running task |
| "Every syscall switches to another process" | Syscalls often enter kernel and return to the same thread |
| "A context switch copies all RAM" | It saves/restores CPU context and mapping state; RAM stays managed in place |
| "Quantum = CPU clock frequency" | Quantum is a scheduling time slice; clock frequency is hardware cycle rate |
| "RR always gives the lowest average turnaround" | Depends on workload; SRTF wins in known-burst single-CPU averages |
| "SJF can select a job that hasn't arrived yet" | Only ready, arrived jobs are eligible |
| "SRTF knows true future CPU bursts" | Real OSes rely on estimates or heuristics |
| "Every priority scheduler is fair" | Risks starvation and priority inversion |
| "Wakeup means immediate execution" | Wakeup normally moves a task to ready |
| "Async automatically creates multiple CPU cores" | Coroutines often multiplex atop one OS thread |
| "More threads always raise throughput" | Can worsen lock contention, switches, and RAM |
| "Two vCPUs equal two dedicated physical cores" | Depends on hypervisor and host allocation policy |
| "50% total CPU means every core is half idle" | One core or event loop may be 100% saturated while others idle |
| "High CPU utilization guarantees fast APIs" | Latency still depends on queues, I/O, locks, and scheduling |
| "Higher priority grants higher data access rights" | CPU scheduling and security authorization are separate layers |
| "Using atomics eliminates all races/deadlocks" | Concurrent correctness still depends on invariants and ordering |
| "EDF always guarantees deadlines if CPU < 100%" | Optimality requires strict task, WCET, no-blocking, and low-overhead assumptions |
| "Just raising priority fixes audio dropouts" | Dropouts can stem from locks, I/O, GC, quotas, or drivers |
| "High context switch count is always a bug" | Interpret alongside workload, I/O rate, policy, and actual overhead |
| "Adding workers makes the DB respond faster" | Can worsen DB queues and lock contention if the DB is the bottleneck |

## 36. Self-Practice Exercises

### Exercise 1 — Distinguish Three Concepts

Explain the difference between a program on disk, a running process, and a thread. Can one process have multiple threads? Which unit does the kernel scheduler typically pick for CPU?

### Exercise 2 — Ready vs. Blocked State

Consider a task waiting to read from a socket, a task just woken up because network data arrived, and a task multiplying matrices. Classify their states and explain which ones compete for CPU.

### Exercise 3 — Timers and Context Switches

Why doesn't every timer interrupt switch to another task? Give a situation where the kernel lets the running thread continue.

### Exercise 4 — Tracing FCFS

Given `P1(0,8)`, `P2(1,4)`, `P3(2,2)`, draw the FCFS Gantt chart and compute waiting/turnaround/response per job before checking Section 11.

### Exercise 5 — SJF and Arrival Times

Why couldn't SJF pick P3 at `t=0` even though P3 has the shortest CPU burst? If all three jobs arrived at `t=0`, how would the SJF schedule change?

### Exercise 6 — SRTF

Identify events at **`t=1, 2, 4, and 7`** in the SRTF timeline. Why was P1 preempted at `t=1` and P2 preempted at `t=2`?

### Exercise 7 — RR with Quantum 2

Trace the ready queue at `t=2, 4, 6, 8, 10, 12`. Why is P3 (arriving right at `t=2`) placed ahead of P1 whose quantum just expired under this lesson's rule?

### Exercise 8 — Comparing Two Quanta

Keep the same three jobs and trace RR with `q=1` and `q=4`. Count task transitions across adjacent slices and recompute metrics. When `q` exceeds every burst, which policy does RR approach?

### Exercise 9 — FCFS Convoy Effect

One job with CPU burst 100 arrives at `t=0`, followed closely by 10 jobs each with burst 1. Explain why FCFS gives poor response time to the short jobs.

### Exercise 10 — Counterexample to Simple Waiting Formula

Task A runs CPU `0–2`, blocks on I/O `2–7`, then runs CPU `7–8`. Compute turnaround, CPU time, blocked time, and ready waiting time. Why doesn't `turnaround − CPU time` equal ready waiting here?

### Exercise 11 — Distinct Metrics

A job starts immediately upon arrival yet finishes 30 time units later. What is its response time? What is its turnaround time? Why shouldn't you casually call both "response time"?

### Exercise 12 — Starvation and Aging

Construct an example where incoming high-priority jobs starve a low-priority job indefinitely. Describe an aging mechanism reducing that risk and one limitation of it.

### Exercise 13 — MLFQ

In an illustrative MLFQ with quanta Q0=1, Q1=2, Q2=4, how many full quanta does a pure CPU-bound job burn before reaching Q2? In what ways can an interactive task yielding early benefit?

### Exercise 14 — Weighted Fairness

Two always-ready jobs carry weights 3 and 1. Under ideal proportional sharing over 40 ms of CPU, how much CPU is expected for each? Does that guarantee every 4 ms interval splits strictly 3:1?

*Check:* Over 40 ms ideally A=30 ms and B=10 ms in the long-run proportional model; short intervals are not strictly bound to 3:1.

### Exercise 15 — Concurrency vs. Parallelism

An event loop running 1,000 coroutines on one thread—is that 1,000 OS threads? Why does one long compute loop lacking `await` slow all other coroutines?

### Exercise 16 — Multicore Scheduling

One core has 20 ready tasks while another sits idle. What are benefits and costs of moving half the tasks to the idle core? Mention **load balancing**, **affinity**, and **cache locality**.

### Exercise 17 — NUMA

Why can running a thread on a core far from the RAM node holding its data increase latency? Should you pin every thread to one core permanently to prevent migration?

### Exercise 18 — Priority Inversion

Describe the scenario where L holds a mutex, H needs it, and M runs on CPU. Why does high-priority H stall? What does priority inheritance solve, and what does it not solve?

### Exercise 19 — Periodic Deadlines

Task A needs 1 ms every 5 ms and B needs 2 ms every 10 ms. Compute \(U\). Why doesn't `0.4` alone prove real-time deadline safety if a lock can be held for 20 ms?

### Exercise 20 — Throughput vs. Latency

Two servers sustain 100 requests/second, yet Server A has `p99=100 ms` while Server B has `p99=2 s`. Why do user experiences differ? Is CPU utilization alone enough to diagnose this?

### Exercise 21 — Container Quotas

A container exhausts its period CPU quota while the host machine still has spare CPU overall. Can the app stall? Distinguish **CPU throttling** from **threads blocked on DB**.

### Exercise 22 — Optimizing the Wrong Layer

An API spends 5 ms on CPU and 300 ms waiting on DB queries. Will raising the API thread's priority slash latency? Which metrics should you inspect first?

### Exercise 23 — Algorithm Complexity vs. CPU Scheduling

Code comparing every pair in a list takes \(O(n^2)\) steps. Can RR reduce its asymptotic complexity to \(O(n)\)? Name an algorithmic way to count matching pairs faster.

### Exercise 24 — Extending the Simulator

Implement `schedule_srtf` for Section 30's Python code. At each integer time step, choose the ready job with the **smallest remaining burst**, tie-breaking by arrival/ID; merge adjacent identical-job slices when emitting segments. Check against:

~~~text
[(0,1,P1),(1,2,P2),(2,4,P3),(4,7,P2),(7,14,P1)]
~~~

and waiting `[6,2,0]` for P1/P2/P3. State the limits of unit-step integer simulation.

### Exercise 25 — Checking Idle Time

With A arriving at 3 (burst 2) and B arriving at 10 (burst 1), draw the Gantt chart including idle intervals. What fraction of `t=0..11` is CPU busy? Does measuring `t=3..11` change the utilization?

*Check:* Busy=3; utilization over `0–11` is \(3/11\approx 27.27\%\); over `3–11` is \(3/8=37.5\%\).

### Exercise 26 — Policy Selection

Propose suitable scheduling approaches for three environments: an interactive desktop, a batch cluster with predictable job bursts, and a deadline-bound controller. State **assumptions**, metrics to watch, and why no single policy fits all three.

### Exercise 27 — Operational Investigation

A dashboard shows "100% CPU" and "high latency." Formulate at least six diagnostic questions covering **CPU% denominator, run-queue wait, blocked I/O, locks, quotas, and per-core load** before suggesting more workers.

### Exercise 28 — Designing Counterexamples

Refute each claim with a concrete scenario:

1. "Waking up means executing immediately."
2. "More threads always means faster."
3. "Smaller quanta are always better."
4. "Atomic increments make multi-step transactions safe."
5. "High CPU utilization means responsive software."

## 37. Memory & Application Checklist

1. **What unit is scheduled?** Process, kernel thread, or runtime coroutine?
2. **How many cores/hardware threads exist?** Single-CPU or multicore?
3. **Is the task ready, running, or blocked?** Never count I/O wait as ready wait.
4. **Who makes scheduling decisions?** Kernel scheduler, event loop, worker pool, or job queue?
5. **Is policy preemptive?** When does a task yield or get preempted?
6. **What are quantum and tie-breaking rules?** Do arrivals land on quantum boundaries?
7. **What does context switching save?** Registers, PC, stack pointer, memory context when needed—not copying all RAM.
8. **Did you separate interrupts/syscalls/mode switches from task switches?**
9. **Which metric matters most?** Waiting, turnaround, response, throughput, fairness, or deadlines?
10. **Did you state assumptions?** Core count, pure CPU bursts, I/O, switch overhead, timing rules?
11. **Did your Gantt chart label exact numbers?** Never rely on character widths.
12. **Did you verify per-job metric formulas?** `complete − arrival − burst` only holds in pure CPU-burst models.
13. **Is there starvation risk?** Check priority, SJF/SRTF, and aging/boost safeguards.
14. **Could priority inversion or lock deadlocks arise?** Schedulers do not replace synchronization.
15. **Did you account for CPU-bound vs. I/O-bound traits?** Avoid busy-waiting, track wakeups and backpressure.
16. **Is async work blocking the event loop?** Coroutines do not synthesize multiple cores.
17. **Does multicore scale suffer locality/migration costs?** Check affinity, caches, NUMA, SMT.
18. **Were deadlines analyzed with WCET and blocking?** Never infer real-time safety from average CPU%.
19. **Are containers/VMs throttled by quotas or contention?** Always clarify the CPU% denominator.
20. **Is the real bottleneck CPU or DB/network/locks?** Profile before tweaking priorities or worker counts.
21. **Were policies tested on identical workloads?** Claims require measured evidence.
22. **Did you separate simulation lessons from real OS schedulers?** Kernel policies vary by OS and version.

## Takeaways

- **CPU scheduling** chooses which **ready** execution unit gets the CPU; **context switching** saves and restores necessary state so tasks progress cleanly. Not every interrupt or syscall switches tasks.
- **Ready differs from blocked**. Ready waits for CPU; blocked waits for events/I/O. Wakeups typically move tasks from blocked to ready, **not guaranteed instant execution**.
- **Concurrency differs from parallelism**: one core interleaves tasks; multiple cores allow parallel execution. User-space coroutines and kernel threads live at distinct scheduling layers.
- **FCFS, SJF, SRTF, RR, priority, and MLFQ** trade off competing objectives. No algorithm wins every metric; SRTF lowers averages under known bursts at the expense of fairness and real-world feasibility.
- **Waiting, turnaround, response, throughput, utilization, fairness, and deadlines** measure distinct dimensions. Specify models, I/O behavior, measurement windows, and quantum tie-breakers.
- **Small quanta** improve interactivity at higher switch overhead; **large quanta** cut switches yet hurt interactive delays. Switch costs include both direct state save/restore and indirect cache/locality loss.
- **Priority, aging, and priority inheritance** solve specific scheduling hazards; schedulers never fix application deadlocks, data races, or consistency bugs.
- Across multicore hardware and cloud containers, **load balancing, CPU affinity, NUMA, SMT, quotas, and throttling** add layers far beyond a single ready queue.
- In **real-time systems**, worst-case bounds and jitter under strict assumptions matter far more than averages or low CPU%.
- In production software, requests wait across **apps, DBs, networks, locks, and CPUs**. Measure the right layer before touching scheduling policies, thread counts, or algorithms.

**Self-check question:** An API shows 35% aggregate CPU, 2-second p99 latency, and 200 threads, while an image-processing container hits 100% of its CPU quota. What telemetry separates **ready waiting**, **blocked I/O**, **application queuing**, **CPU throttling**, and **context-switch overhead**? When should you optimize the algorithm, reduce concurrency, or adjust CPU scheduling policies?
