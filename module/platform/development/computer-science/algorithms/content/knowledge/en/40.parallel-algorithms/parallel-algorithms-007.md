# Load Balancing When Subproblems Have Uneven Sizes

In **parallel algorithms**, a large problem is often split into many **subproblems** to execute across multiple CPU cores or workers. When subproblem sizes or workloads are **uneven**, splitting **task counts** evenly does not necessarily equalize **execution times**. One worker may end up handling an oversized task while all other workers have already finished and sit idle. Total completion time is then governed by the **last worker to finish**, not the average worker time.

This Knowledge article belongs to **Parallel Algorithms** in **Computer Science Algorithms**. It explains how to diagnose load imbalance and select assignment strategies when task durations vary: **static block partitioning**, **round-robin**, **list scheduling with a shared queue**, **LPT — Longest Processing Time first**, **task splitting**, **work stealing**, and resource constraints beyond ideal models. We study the **makespan** model, lower bounds via total work and largest task, the approximation proof for list scheduling, LPT's limits, granularity rules, measuring speedup/efficiency, and verifying schedules against an **exhaustive exact-optimum oracle**.

The hands-on section provides a self-contained **Java 17 program**: simulating four assignment policies on the same duration sequence, computing exact makespans and lower bounds, finding optimal schedules on small inputs via branch-and-bound, testing against an independent brute-force oracle, and running independent computations with **`ExecutorService`** without **assuming deterministic thread execution order**. The lesson clearly distinguishes **known or estimated durations** from **actual runtime**, since overhead, memory contention, GC, I/O, and estimation errors can cause reality to diverge from the model.

## 1. Why Equal Task Counts Are Not Enough

Suppose we have three workers and nine tasks with durations:

~~~text
[20, 1, 1, 1, 1, 1, 1, 1, 1]
~~~

If we assign **three contiguous tasks per worker**:

~~~text
worker 0: 20 + 1 + 1 = 22
worker 1:  1 + 1 + 1 =  3
worker 2:  1 + 1 + 1 =  3

Total work W = 28
Makespan (completion time of all tasks) = 22
~~~

Two workers finish early; remaining tasks cannot migrate once assignment is locked in statically. Using a **shared queue**, idle workers pull the remaining 1-unit tasks; final loads become:

~~~text
worker 0: 20
worker 1:  4
worker 2:  4
makespan = 20
~~~

A lower bound for any schedule is **20**, because the 20-unit task cannot be split or run across two workers simultaneously. In this model, the shared queue achieves the optimum, yet increasing workers to 4 or 100 **cannot finish faster than 20** if that large task remains indivisible.

The core lesson: **load balancing eliminates avoidable idle time, but cannot beat bounds imposed by indivisible subproblems**.

## 2. Mathematical Formulation: The Makespan Objective

Consider \(n\) **independent** tasks with positive processing times:

\[
p_0,p_1,\ldots,p_{n-1}>0.
\]

There are \(P\) **identical** workers (each runs one task at a time at equal speed), all ready at time 0. Tasks are **non-preemptive**, and each task executes on a single worker.

An assignment \(a(i)\in\{0,\ldots,P-1\}\) yields worker \(w\)'s load:

\[
L_w=\sum_{i:a(i)=w}p_i.
\]

**Makespan**, the total completion time in the ideal model, is:

\[
\boxed{C_{\max}=\max_{0\le w<P}L_w.}
\]

The optimization goal is to minimize \(C_{\max}\), denoted \(OPT\). In scheduling theory this is the classic **P||Cmax** problem: identical parallel machines, independent jobs with no precedence constraints, minimizing makespan.

**Essential lower bound:**

\[
W=\sum_i p_i,\qquad
\boxed{OPT\ge LB=\max\left(\max_i p_i,\ \frac WP\right).}
\]

Because an indivisible task must run all \(p_i\) units on one worker, and in time \(T\) all \(P\) workers complete at most \(P T\) work units. For integer \(p_i\), use \(\lceil W/P\rceil\) as the integer lower bound.

Any schedule achieving makespan equal to **LB** is guaranteed **optimal**. Achieving a makespan strictly greater than LB does not automatically mean suboptimal: LB can be unattainable when monolithic tasks cannot pack evenly across workers.

**Assumptions you must not overlook:** tasks must be independent and ready at t=0; workers have identical speed; there are no deadlines, release times, or affinity constraints; zero overhead and zero resource contention; and durations \(p_i\) are deterministic constants. When real systems violate these conditions, theoretical guarantees must be adjusted.

## 3. Metrics Worth Measuring

| Metric | Formula / Interpretation |
| --- | --- |
| Total work \(W\) | Sum of all task durations |
| Makespan \(C_{\max}\) | Maximum worker load / finish time |
| Lower bound \(LB\) | `max(largest task, ceil(W/P))` in integer model |
| Load skew | E.g., `max(load) − min(load)`, variance, or CV; **does not replace** makespan |
| Ideal speedup | \(S_P=T_1/T_P=W/C_{\max}\) when one worker takes W sequentially |
| Efficiency | \(E_P=S_P/P=W/(P C_{\max})\) |
| Ideal idle fraction | \(1-W/(P C_{\max})\) |
| Load balance ratio | \(C_{\max}/(W/P)\) — note denominator is average load, not OPT |
| Approximation ratio | \(C_{\max}/OPT\) when exact OPT is known; do not substitute LB for OPT |

For example, with W=36, P=3, and \(C_{\max}=12\), ideal speedup is 3 and efficiency is 100%. With \(C_{\max}=15\), speedup=2.4 and efficiency=80%, meaning 20% idle time from imbalance.

These formulas assume \(W\) is **constant CPU work unaffected by parallelization**. In real programs, caching, memory contention, GC, task management, and algorithmic changes can alter total CPU work relative to sequential code. Never divide estimated \(W\) by measured parallel time and report it as "actual speedup."

Low load skew does not guarantee high performance if workers are **contending on I/O, memory, or locks**. Alongside makespan, measure throughput, CPU utilization, tail latency, queue wait time, memory bandwidth, and synchronization costs according to system goals.

## 4. Static Block Partitioning

A simple strategy slices the task array into \(P\) contiguous blocks with **roughly equal task counts**. Worker \(w\) processes the tasks in its assigned block.

Pros:
- No shared queue; minimal dispatch and synchronization overhead.
- Preserves locality if neighboring tasks share contiguous memory, cache, or I/O.
- Deterministic, reproducible assignment when workloads are uniform.

Cons:
- If one block happens to collect heavy tasks, that worker becomes a **straggler**.
- Workers finishing early cannot steal or pull extra tasks.
- "Equal number of tasks per worker" does not mean "equal total duration per worker."

In the Java demo, block size is \(\lceil n/P\rceil\): worker 0 gets the first block, worker 1 the next, etc. This balances **task count per block by a simple rule**, not total duration.

For `[9,8,7,6,5,4,3,2,1]` and P=3:

~~~text
worker 0: [9,8,7] -> 24
worker 1: [6,5,4] -> 15
worker 2: [3,2,1] ->  6
makespan = 24
~~~

An optimal schedule finishes in 15. Static block reaches makespan 24, wasting substantial capacity even though every worker got three tasks.

## 5. Round-Robin Task Assignment

Round-robin assigns task i to worker \(i \bmod P\):

~~~text
jobs = [9,8,7,6,5,4,3,2,1], P=3
worker 0: 9+6+3 = 18
worker 1: 8+5+2 = 15
worker 2: 7+4+1 = 12
makespan = 18
~~~

Round-robin avoids clustering heavy tasks from one **contiguous range**, yet cannot prevent heavy tasks from colliding in the same **modulo class**. For example, heavy jobs at indices 0, 3, 6 all land on worker 0 when P=3.

**When is it suitable?** When input order is well mixed or task costs are nearly uniform, low overhead is desired, and assignment must be pre-determined. Never label round-robin "duration-balanced" without checking the weight distribution.

**Do not confuse** static index-modulo **round-robin** with preemptive CPU time-slicing round-robin. Here we **never** pause and split a running task midway.

## 6. Shared Queue and List Scheduling

A more adaptive design holds pending tasks in a **shared queue**. Whenever a worker finishes, it pulls the next task. With **independent tasks all ready at t=0 and runtimes \(p_i\)**, this idealization matches the rule:

> Scan tasks in input order; assign each task to the worker with the **smallest current assigned load**.

This policy is called **list scheduling**. When inputs keep FIFO order, the demo labels it `FIFO_LIST`. Ties among equal-load workers break by **smallest worker index** for deterministic simulation.

Example:

~~~text
jobs = [5,1,9,2,10,3,6], P=3

FIFO_LIST:
w0: 5 + 3 + 6 = 14
w1: 1 + 2 +10 = 13
w2: 9          =  9

makespan = 14
~~~

In a zero-overhead model, no worker sits idle while work remains queued. When task durations are **unpredictable**, a dynamic queue handles skew far better than fixed blocks.

**Caveat:** simulation uses **known** durations `load` to predict when a worker becomes free. In real systems, you only observe which worker **actually finishes first**. An `ExecutorService` with a real queue cannot predict GC pauses, OS preemption, I/O stalls, or contention ahead of time.

### 6.1. Approximation Guarantee Proof for List Scheduling

With P identical workers, independent tasks, and all ready at t=0, non-preemptive list scheduling guarantees:

\[
\boxed{C_{\max}\le(2-1/P)\,OPT.}
\]

**Proof:** let j be a task finishing last, with duration \(p_j\) and start time \(s\). When list scheduling assigned j to the least-loaded worker, every other worker already had at least s units of assigned work. Hence total work **excluding task j** is at least \(P s\):

\[
P s\le W-p_j
\quad\Longrightarrow\quad
s\le\frac{W-p_j}{P}.
\]

Since \(C_{\max}=s+p_j\):

\[
C_{\max}\le W/P+(1-1/P)p_j
\le OPT+(1-1/P)OPT
=(2-1/P)OPT.
\]

The final step uses **both lower bounds**, \(W/P\le OPT\) and \(p_j\le OPT\). This holds for **every valid positive duration sequence** under the stated assumptions, not merely tested benchmarks.

**Note:** this bound applies to **work-conserving** list scheduling on identical machines; it does not cover static block partitioning, static round-robin, systems with release dates, or heterogeneous worker speeds.

## 7. LPT: Longest Processing Time First

When task durations are **known or reliably estimated** beforehand, sort tasks in **descending order of duration**, then assign each task to the least-loaded worker. This is **Longest Processing Time first (LPT)**.

~~~text
sort jobs by estimated duration descending
for job in sorted jobs:
    worker = argmin(current assigned load)
    assign(job, worker)
~~~

Example showing LPT's effectiveness:

~~~text
jobs = [5,1,9,2,10,3,6], P=3
W = 36
LB = max(10,ceil(36/3)) = 12

BLOCK         loads=[15,15, 6]  makespan=15
ROUND_ROBIN   loads=[13,11,12]  makespan=13
FIFO_LIST     loads=[14,13, 9]  makespan=14
LPT           loads=[12,12,12]  makespan=12

OPT=12, since LPT hits the lower bound LB.
~~~

The LPT schedule is:

~~~text
worker 0: 10 + 2     = 12
worker 1:  9 + 3     = 12
worker 2:  6 + 5 + 1 = 12
~~~

LPT achieves perfect balance here, yet **does not always find OPT**.

### 7.1. Approximation Guarantee of LPT

On **identical machines** with independent tasks all ready at t=0, known exact positive durations, and non-preemptive execution, Graham's classical theorem proves:

\[
\boxed{C_{\max}^{LPT}\le(4/3-1/(3P))\,OPT}
\]

for P≥2 (P=1 is trivially optimal). This is strictly **tighter** than the \(2-1/P\) bound of arbitrary list scheduling.

**Intuition:** scheduling large tasks early prevents huge tasks from landing near the end of one worker. A full proof analyzes the "final" task on the slowest worker and bounds remaining small tasks. Here we prove the general list-scheduling bound in full and cite LPT's bound as a **known theorem in P||Cmax**; thousands of tests illustrate it rather than serving as a mathematical proof.

**Tiny counterexample for LPT:**

~~~text
jobs = [2,2,2,3,3], P=2
LPT sorting: [3,3,2,2,2]

worker 0: 3+2+2 = 7
worker 1: 3+2   = 5
LPT makespan=7

OPT: worker 0 = 3+3 = 6
     worker 1 = 2+2+2 = 6
OPT=6

LPT/OPT = 7/6 = 1.166666...
~~~

For P=2, the LPT bound is \(4/3-1/6=7/6\); this example **hits the bound tightly**, proving LPT is not guaranteed optimal.

If only noisy **estimates** are known instead of exact durations, real schedule quality can be worse than predicted. If workers have differing speeds, the classical bound above **does not apply directly**; use related/unrelated machine models and specialized schedulers.

## 8. When One Huge Task Dominates Everything

Consider nine tasks:

~~~text
[20,1,1,1,1,1,1,1,1], P=3

W=28, LB=max(20,ceil(28/3))=20
BLOCK        loads=[22,3,3], makespan=22
ROUND_ROBIN  loads=[22,3,3], makespan=22
FIFO_LIST    loads=[20,4,4], makespan=20
LPT          loads=[20,4,4], makespan=20
OPT=20
~~~

Both `FIFO_LIST` and `LPT` reach the bound 20, yet ideal speedup is capped:

\[
S_P\le W/\max_i p_i=28/20=1.4.
\]

Even with infinite P, **the 20-unit task remains the bottleneck unless it can be split**. At P=3 and makespan 20, efficiency is \(28/(3\cdot20)\approx46.7\%\): this efficiency loss stems from **limited inherent parallelism**, not a flawed scheduler.

**Real remedy:** if the heavy subproblem can be decomposed **independently and semantically cleanly**, split it into smaller tasks. If it is an inherently sequential stage, no assignment heuristic can beat its duration bound.

## 9. Task Granularity

Finer splitting creates more balancing flexibility, yet **every task carries overhead**:
- Queue insertion, object allocation/reclamation, synchronization, wake-up;
- Copying/serializing data and network transfer across nodes;
- Context initialization, buffers, and allocations;
- Contention on shared queues, locks, and CPU caches;
- Result merging/reduction and garbage collection.

If W is useful work, split into K tasks with per-task overhead h in a simple model, total work rises toward \(W+Kh\). Splitting too fine lets **overhead dominate**. Splitting too coarse leaves **stragglers** that cannot migrate mid-run.

Practical rules of thumb:
1. Each task must carry enough useful work to **significantly outweigh** dispatch/synchronization overhead.
2. When durations vary, create more tasks than workers so idle workers have remaining tasks to pick up.
3. If one task is huge, split **that task**, rather than merely adding more workers.
4. Use splitting thresholds or **adaptive chunking** guided by measured samples, cost distributions, and memory budgets.
5. Validate with real throughput, makespan, and tail latency rather than big-O alone.

**Nested recursion example:** splitting a branch into two sub-branches does not always create balanced work; if unchecked recursion spawns millions of tiny tasks, task overhead overwhelms the CPU. Use a cutoff threshold: solve sequentially inline below the threshold, and fork only above it.

## 10. Work Stealing for Unpredictable Subproblem Trees

In **divide-and-conquer, backtracking, and irregular search trees**, one worker may spawn far more subtasks than another. **Work stealing** allows an idle worker to steal queued tasks from a busy worker's deque:

~~~text
worker A: local deque [subtask, subtask, subtask]
worker B: local deque [subtask]
worker C: local deque []

worker C idle -> tries to steal an unstarted task
from A's deque, if policy allows.
~~~

Frameworks like **Java's `ForkJoinPool`** provide work stealing for fork/join tasks. It fits recursive computations that can **decompose into independent subtasks**.

**Core limitation:** work stealing only migrates **unstarted tasks or explicitly split tasks**. It cannot pause a monolithic 20-second task mid-execution on worker A and move half of it to worker C. Doing that requires explicit **cooperative splitting or preemption**.

**Java cautions:** use `ForkJoinTask` with a sensible cutoff; avoid long blocking I/O inside the common pool without isolation; avoid tiny tasks; avoid unsynchronized shared mutable state; and never `fork()` millions of tasks where a short sequential loop would run faster.

For independent jobs, `ThreadPoolExecutor` or `ForkJoinPool` can handle dynamic queues effectively; however, tasks needing specialized resources like GPUs, database connections, or data/cache affinity need a resource-aware scheduler.

## 11. Total Work and Critical Path When Tasks Have Dependencies

The P||Cmax model assumes **independent** tasks. If subproblems form a **DAG** of dependencies, you must include the **critical path / span** S.

With total work W and P workers:

\[
T_P\ge\max(W/P,\ S).
\]

A problem whose dependency depth S approaches W cannot achieve large speedups regardless of how many tiny nodes it is split into. Thus "having 100,000 tasks" does not mean "100,000 tasks run concurrently."

**Example:** a pipeline `A→B→C` with three mandatory sequential stages of 10 seconds each has W=30, S=30, so T_P≥30 for any P; adding workers helps only if multiple independent items can be pipelined concurrently across stages. Conversely, in a fork-join tree with many independent branches, work stealing cuts idle wait on heavy branches.

The LPT and list-scheduling bounds earlier apply to identical **independent jobs**; precedence constraints and release times require different theorems—do not carry those bounds over verbatim.

## 12. When Durations Are Only Estimates

In practice, input size may be known while **exact p_i is unknown**:
- Element count in a chunk may not scale linearly with runtime if per-element cost varies;
- A shallow backtracking branch can expand into a huge search subtree;
- Database queries fluctuate with selectivity, indexes, and cache warmth;
- I/O tasks fluctuate with network and remote-service latency;
- CPU tasks fluctuate with locality, allocations, GC, and resource contention.

LPT relies on predicted durations; severe misestimates can yield poor real schedules. Options include:
- Better **cost models**: node counts, depth, data size, historical runtimes, sampling;
- Scheduling by **estimated remaining work** when reliable predictors exist;
- Combining **LPT for large known jobs** with a **dynamic queue** for small/uncertain jobs;
- **Work stealing** when subtasks are migratable;
- Adding **budgets, timeouts, or chunk splitting** for anomalously long tasks if safe to split/resume.

**Load balance vs. data movement:** migrating a task between workers can sacrifice cache locality, NUMA locality, or incur network transfer. A scheduler that equalizes theoretical CPU seconds while shipping gigabytes across nodes can run **slower** than a static local schedule.

## 13. Java: What Can and Cannot Be Inferred from Simulation?

Real software engineering separates:
- **Ideal simulation:** deterministic durations, instant start when a worker is free, zero overhead; used to analyze makespans and scheduling algorithms.
- **Actual execution:** OS preemption, contention, locks, GC, and I/O can stretch task durations unpredictably.

When running an `ExecutorService` fixed thread pool:
- Fixed thread count sets a **concurrency limit**, not necessarily the number of dedicated physical cores.
- Queues accept tasks in submission order (depending on executor), yet **completion order is nondeterministic**.
- `invokeAll` returns `Future`s **in the order of the input task collection**, which **does not mean** tasks ran in that order.
- Tasks with side effects need proper synchronization or pure/immutable designs; avoid racing on shared accumulators.
- `Executors.newFixedThreadPool` uses an unbounded queue by default; high-throughput production services should consider **bounded queues, backpressure, and rejection policies** via `ThreadPoolExecutor`.

**Real benchmarking:** record JDK version, P, core count, task sizes, warm-up, GC, I/O, and multiple runs; measure **actual makespan** with a monotonic clock outside the full task batch, never inferring speedup from a single `System.nanoTime()` call on a tiny task. Use JMH where appropriate for Java microbenchmarks.

## 14. Java 17 Program: Four Schedulers and Optimal Solution

**UnevenParallelTasksDemo.java** uses `long` and `Math.addExact` to prevent silent duration overflow. It requires all durations to be **positive** and worker count ≥1. It implements four strategies:

- `BLOCK`: contiguous index blocks with roughly equal task counts.
- `ROUND_ROBIN`: task `i` → worker `i % P`.
- `FIFO_LIST`: tasks in original order assigned to the worker with lowest current load.
- `LPT`: sort jobs descending by duration (breaking ties by **smaller original job index**), assigning each to the least-loaded worker.

Two oracles:
- `exactOptimum`: branch-and-bound with symmetry pruning for small inputs (`n≤11, P≤4`), seeded with the LPT makespan as an initial upper bound.
- `bruteOptimum`: enumerates **all P^n assignments** on small inputs, completely independent of branch-and-bound, to cross-check `exactOptimum`.

**Self-test:** all **ordered** sequences of length 1..7 with durations from `{1,2,3}` and `P=1..3` yield **9,837 cases**. Across the entire domain, brute and branch-and-bound optima match; `FIFO_LIST` satisfies \(2-1/P\); `LPT` satisfies \(4/3-1/(3P)\). There are **136 cases where LPT is suboptimal** and **2,368 cases where `FIFO_LIST` has a worse makespan than LPT**. These counts describe the **exhausted finite domain**, not statistical frequencies on real workloads.

The program also runs pure computations on three workers via `ExecutorService` and **verifies only that each task's result matches sequential computation**, without printing schedule-dependent order or latency.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class UnevenParallelTasksDemo {
    enum Strategy { BLOCK, ROUND_ROBIN, FIFO_LIST, LPT }

    record Schedule(long[] loads, int[] owner, long makespan) {}

    static void validate(long[] jobs, int workers) {
        if (jobs == null || jobs.length == 0 || workers < 1)
            throw new IllegalArgumentException(
                "Need >=1 positive-duration job and >=1 worker");
        for (long p : jobs) {
            if (p <= 0)
                throw new IllegalArgumentException(
                    "Every duration must be positive");
        }
    }

    static Integer[] descendingOrder(long[] jobs) {
        Integer[] ids = new Integer[jobs.length];
        for (int i = 0; i < jobs.length; i++) ids[i] = i;
        Arrays.sort(ids, (a, b) -> {
            int cmp = Long.compare(jobs[b], jobs[a]);
            return cmp != 0 ? cmp : Integer.compare(a, b);
        });
        return ids;
    }

    static long totalWork(long[] jobs) {
        long sum = 0;
        for (long p : jobs) sum = Math.addExact(sum, p);
        return sum;
    }

    static long lowerBound(long[] jobs, int workers) {
        validate(jobs, workers);
        long total = totalWork(jobs);
        long max = 0;
        for (long p : jobs) max = Math.max(max, p);
        long quotient = total / workers;
        long ceilAverage = quotient
                + (total % workers == 0 ? 0 : 1);
        return Math.max(max, ceilAverage);
    }

    static Schedule plan(long[] jobs, int workers,
                         Strategy strategy) {
        validate(jobs, workers);
        if (strategy == null)
            throw new IllegalArgumentException("Null strategy");

        long[] load = new long[workers];
        int[] owner = new int[jobs.length];
        Integer[] ids = strategy == Strategy.LPT
                ? descendingOrder(jobs)
                : new Integer[jobs.length];
        if (strategy != Strategy.LPT) {
            for (int i = 0; i < jobs.length; i++) ids[i] = i;
        }

        int blockSize = (int) (
                ((long) jobs.length + workers - 1) / workers);

        for (int i : ids) {
            int w;
            if (strategy == Strategy.BLOCK) {
                w = Math.min(workers - 1, i / blockSize);
            } else if (strategy == Strategy.ROUND_ROBIN) {
                w = i % workers;
            } else {
                w = 0;
                for (int j = 1; j < workers; j++) {
                    if (load[j] < load[w]) w = j;
                }
            }
            owner[i] = w;
            load[w] = Math.addExact(load[w], jobs[i]);
        }

        long finish = 0;
        for (long x : load) finish = Math.max(finish, x);
        return new Schedule(load, owner, finish);
    }

    // Exact optimum for SMALL cases by branch and bound.
    // Symmetric workers with identical loads need not be retried.
    static long exactOptimum(long[] jobs, int workers) {
        validate(jobs, workers);
        if (jobs.length > 11 || workers > 4)
            throw new IllegalArgumentException(
                "Exact oracle limited to n<=11, P<=4");

        long[] loads = new long[workers];
        long[] best = {
            plan(jobs, workers, Strategy.LPT).makespan()
        };
        searchExact(jobs, descendingOrder(jobs),
                    0, loads, best);
        return best[0];
    }

    static void searchExact(
            long[] jobs, Integer[] order, int at,
            long[] loads, long[] best) {
        if (at == order.length) {
            long finish = 0;
            for (long x : loads) finish = Math.max(finish, x);
            best[0] = Math.min(best[0], finish);
            return;
        }
        long p = jobs[order[at]];
        for (int w = 0; w < loads.length; w++) {
            long before = loads[w];
            boolean sameAsEarlier = false;
            for (int j = 0; j < w; j++) {
                if (loads[j] == before) {
                    sameAsEarlier = true;
                    break;
                }
            }
            if (sameAsEarlier) continue;
            long candidate = Math.addExact(before, p);
            if (candidate >= best[0]) continue;
            loads[w] = candidate;
            searchExact(jobs, order, at + 1, loads, best);
            loads[w] = before;
            if (before == 0) break;
        }
    }

    // Separate brute-force oracle: no scheduling heuristic,
    // no symmetry pruning, enumerates every worker choice.
    static long bruteOptimum(long[] jobs, int workers) {
        validate(jobs, workers);
        long[] best = { Long.MAX_VALUE };
        bruteRec(jobs, 0, new long[workers], best);
        return best[0];
    }

    static void bruteRec(long[] jobs, int at,
                         long[] loads, long[] best) {
        if (at == jobs.length) {
            long finish = 0;
            for (long x : loads) finish = Math.max(finish, x);
            best[0] = Math.min(best[0], finish);
            return;
        }
        for (int w = 0; w < loads.length; w++) {
            long before = loads[w];
            loads[w] = Math.addExact(before, jobs[at]);
            bruteRec(jobs, at + 1, loads, best);
            loads[w] = before;
        }
    }

    static void show(String name, Schedule s) {
        System.out.println(name + " loads="
                + Arrays.toString(s.loads())
                + ", makespan=" + s.makespan());
    }

    static final class Counts {
        int cases, lptSuboptimal, fifoWorseThanLpt;
        int boundViolations;
    }

    static void enumerateTests(long[] jobs, int at, Counts s) {
        if (at == jobs.length) {
            for (int workers = 1; workers <= 3; workers++) {
                long exact = exactOptimum(jobs, workers);
                long brute = bruteOptimum(jobs, workers);
                Schedule lpt = plan(jobs, workers, Strategy.LPT);
                Schedule fifo = plan(
                    jobs, workers, Strategy.FIFO_LIST);
                Schedule block = plan(
                    jobs, workers, Strategy.BLOCK);
                Schedule round = plan(
                    jobs, workers, Strategy.ROUND_ROBIN);

                if (exact != brute || exact < lowerBound(jobs,workers)
                    || lpt.makespan() < exact
                    || fifo.makespan() < exact
                    || block.makespan() < exact
                    || round.makespan() < exact)
                    s.boundViolations++;

                // Graham list scheduling:
                // P*C <= (2P-1)*OPT
                if ((long) workers * fifo.makespan()
                    > (2L * workers - 1) * exact)
                    s.boundViolations++;

                // Classical LPT bound:
                // 3P*C <= (4P-1)*OPT
                if (3L * workers * lpt.makespan()
                    > (4L * workers - 1) * exact)
                    s.boundViolations++;

                if (lpt.makespan() > exact) s.lptSuboptimal++;
                if (fifo.makespan() > lpt.makespan())
                    s.fifoWorseThanLpt++;
                s.cases++;
            }
            return;
        }
        for (long p = 1; p <= 3; p++) {
            jobs[at] = p;
            enumerateTests(jobs, at + 1, s);
        }
    }

    static Counts verify() {
        Counts s = new Counts();
        for (int n = 1; n <= 7; n++)
            enumerateTests(new long[n], 0, s);

        if (s.cases != 9837
            || s.lptSuboptimal != 136
            || s.fifoWorseThanLpt != 2368
            || s.boundViolations != 0)
            throw new AssertionError(
                "Unexpected exhaustive test statistics");
        return s;
    }

    // Pure deterministic workload; NOT a reliable benchmark.
    static long checksum(long weight) {
        long iterations = Math.multiplyExact(weight, 1000L);
        long acc = 0;
        for (long i = 0; i < iterations; i++)
            acc += i % 17;
        return acc;
    }

    // Executes concurrently, but gathers Future results in input
    // order and compares each with a sequential computation.
    static boolean parallelMatchesSequential(
            long[] jobs, int workers) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        try {
            List<Callable<Long>> tasks = new ArrayList<>();
            for (long p : jobs) {
                final long weight = p;
                tasks.add(() -> checksum(weight));
            }
            List<Future<Long>> futures = pool.invokeAll(tasks);
            for (int i = 0; i < jobs.length; i++) {
                if (futures.get(i).get() != checksum(jobs[i]))
                    return false;
            }
            return true;
        } finally {
            pool.shutdown();
        }
    }

    public static void main(String[] args) throws Exception {
        long[] jobs = {5,1,9,2,10,3,6};
        int p = 3;
        System.out.println("jobs=" + Arrays.toString(jobs)
                + ", workers=" + p);
        System.out.println("W=" + totalWork(jobs)
                + ", lowerBound=" + lowerBound(jobs,p));
        show("BLOCK", plan(jobs,p,Strategy.BLOCK));
        show("ROUND_ROBIN",
             plan(jobs,p,Strategy.ROUND_ROBIN));
        show("FIFO_LIST",
             plan(jobs,p,Strategy.FIFO_LIST));
        Schedule lpt = plan(jobs,p,Strategy.LPT);
        show("LPT", lpt);
        long opt = exactOptimum(jobs,p);
        System.out.println("OPT=" + opt);
        System.out.println("LPT.ownerByJob="
                + Arrays.toString(lpt.owner()));
        System.out.println("LPT.optimal=" + (lpt.makespan() == opt));

        long[] skew = {20,1,1,1,1,1,1,1,1};
        System.out.println("SKEW jobs="
            + Arrays.toString(skew) + ", workers=3");
        System.out.println("SKEW.W=" + totalWork(skew)
            + ", lowerBound=" + lowerBound(skew,3));
        show("SKEW.BLOCK", plan(skew,3,Strategy.BLOCK));
        show("SKEW.FIFO_LIST",
             plan(skew,3,Strategy.FIFO_LIST));
        show("SKEW.LPT", plan(skew,3,Strategy.LPT));
        System.out.println("SKEW.OPT="
            + exactOptimum(skew,3));

        long[] tight = {2,2,2,3,3};
        Schedule tightLpt = plan(tight,2,Strategy.LPT);
        long tightOpt = exactOptimum(tight,2);
        System.out.println("TIGHT jobs="
            + Arrays.toString(tight) + ", workers=2");
        show("TIGHT.LPT", tightLpt);
        System.out.println("TIGHT.OPT=" + tightOpt);
        System.out.println("TIGHT.ratio="
            + String.format(Locale.ROOT, "%.3f",
                (double) tightLpt.makespan() / tightOpt));

        System.out.println("parallel.sameAsSequential="
            + parallelMatchesSequential(jobs,p));

        Counts checked = verify();
        System.out.println("verified.cases=" + checked.cases);
        System.out.println("verified.lptSuboptimal="
            + checked.lptSuboptimal);
        System.out.println("verified.fifoWorseThanLpt="
            + checked.fifoWorseThanLpt);
        System.out.println("verified.boundViolations="
            + checked.boundViolations);
        System.out.println("verification=PASS");
    }
}
~~~

Save as **UnevenParallelTasksDemo.java** and run:

~~~bash
javac UnevenParallelTasksDemo.java
java UnevenParallelTasksDemo
~~~

**Expected stdout:**

~~~text
jobs=[5, 1, 9, 2, 10, 3, 6], workers=3
W=36, lowerBound=12
BLOCK loads=[15, 15, 6], makespan=15
ROUND_ROBIN loads=[13, 11, 12], makespan=13
FIFO_LIST loads=[14, 13, 9], makespan=14
LPT loads=[12, 12, 12], makespan=12
OPT=12
LPT.ownerByJob=[2, 2, 1, 0, 0, 1, 2]
LPT.optimal=true
SKEW jobs=[20, 1, 1, 1, 1, 1, 1, 1, 1], workers=3
SKEW.W=28, lowerBound=20
SKEW.BLOCK loads=[22, 3, 3], makespan=22
SKEW.FIFO_LIST loads=[20, 4, 4], makespan=20
SKEW.LPT loads=[20, 4, 4], makespan=20
SKEW.OPT=20
TIGHT jobs=[2, 2, 2, 3, 3], workers=2
TIGHT.LPT loads=[7, 5], makespan=7
TIGHT.OPT=6
TIGHT.ratio=1.167
parallel.sameAsSequential=true
verified.cases=9837
verified.lptSuboptimal=136
verified.fifoWorseThanLpt=2368
verified.boundViolations=0
verification=PASS
~~~

**Why are these numbers trustworthy?**

- All schedules use identical inputs, worker counts, and deterministic tie-breaking rules.
- Lower bounds compute from sum \(W\) and max task; two distinct exact oracles find OPT on small n.
- Exhaustive testing across 9,837 cases cross-checks two **structurally different** exact oracles and verifies bounds with exact integer arithmetic: `P*C <= (2P−1)*OPT` and `3P*C <= (4P−1)*OPT`, avoiding floating-point precision issues.
- The 136 suboptimal LPT cases demonstrate **LPT is not an exact solver**.
- The 2,368 cases where `FIFO_LIST` trails LPT on this small suite illustrate how sorting can help, **without** claiming LPT beats FIFO across all real workloads or distributions.
- `parallel.sameAsSequential=true` checks only **each task's computed output**, **not** completion order, speedup, or runtime optimality.

**Correctness limits:** `long` can overflow if total duration exceeds its range; the code uses `Math.addExact` to fail explicitly instead of wrapping silently. `exactOptimum` is capped at `n≤11` and `P≤4` because exact makespan optimization is combinatorial; never apply that oracle to millions of production tasks.

## 15. Why Even a Good Schedule Can Still Run Slowly

An LPT schedule with simulated makespan 12 does not imply a Java fixed pool will finish in 12 time units. Beyond pure CPU work, real systems face:

1. **Dispatch/queue overhead:** 1 ms tasks suffer heavy overhead if millions of `Future`s are created.
2. **Memory contention:** three workers reading large arrays simultaneously can saturate RAM bandwidth, increasing total runtime.
3. **False sharing:** workers writing distinct variables on the same cache line trigger invalidations.
4. **GC/allocation:** allocating many task objects causes GC pauses; useful CPU does not scale linearly with P.
5. **I/O wait:** tasks blocked on network, disk, or connection pools behave differently from CPU-bound tasks.
6. **Data locality:** migrating a task to another worker loses cache/NUMA locality or adds data-transfer cost.
7. **Synchronization:** global locks, counters, or shared queues can turn into bottlenecks.
8. **Unobserved skew:** a task predicted to cost 1 actually takes 20 due to anomalous input data.
9. **Dependencies:** one long task lies on the critical path despite large total work.
10. **Worker heterogeneity:** heterogeneous cores or nodes run at different speeds; equal task counts do not mean equal completion times.

For fair benchmarking, measure **wall-clock time** after waiting for **all** `Future`s to finish, repeat across trials with warm-up and percentiles, and monitor CPU time, wall-clock time, queue wait, GC, and data movement. Never time "how long it takes to submit tasks" and report it as makespan, when most `Future`s are still running.

## 16. Identical Workers vs. Heterogeneous-Speed Workers

This lesson focuses on **uneven subproblem sizes**; the earlier bounds assume **identical-speed** workers. On hybrid CPU/GPU systems or heterogeneous cluster nodes, each worker w may have speed \(s_w\), making job i take \(p_i/s_w\) in the related-machines model; if job cost varies arbitrarily per machine, use a cost matrix \(p_{i,w}\) (unrelated machines).

In such models, assigning to "the worker with lowest nominal duration sum" fails because it ignores speeds, affinity, and data locality. Schedulers must predict **actual completion time per worker**, not just job count or nominal input size.

**Do not blindly transfer LPT's \(4/3-1/(3P)\) theorem** to heterogeneous/unrelated machines, release dates, preemption, DAGs, or memory-constrained placement. Specify the exact model and apply matching algorithms and bounds.

## 17. Project Application Checklist

- [ ] Are tasks independent or linked by DAG dependencies? If dependent, compute critical path/span.
- [ ] Can a heavy task be split or migrated? If not, the largest task bounds runtime.
- [ ] Are task costs predictable via history or sampling?
- [ ] Are workers truly identical and equal-speed for this workload?
- [ ] Start from **W, max(p), W/P** before tuning the scheduler.
- [ ] Use **block** partitioning when locality is high and durations are uniform; never assume block is always optimal.
- [ ] Use **round-robin** to spread counts evenly without cost estimates, then measure skew.
- [ ] Use a **FIFO/dynamic queue** when costs are unknown and tasks are ready and independent.
- [ ] Use **LPT** when accurate estimates exist and tasks can be sorted ahead of time.
- [ ] Use **work stealing** when tasks spawn irregular/dynamic migratable subtasks.
- [ ] Choose granularity large enough to beat overhead, small enough to keep workers busy.
- [ ] Do not mistake work stealing for preemption of a running task.
- [ ] Enforce bounded queues, backpressure, and memory limits under heavy traffic.
- [ ] Separate ideal simulations from live benchmarks affected by JIT/GC/OS scheduling.
- [ ] Measure makespan, speedup, efficiency, CPU utilization, queue wait, and P95/P99 latency as needed.
- [ ] Use exact oracles only on small inputs; never label a heuristic result OPT.
- [ ] Test P=1, P>n, all-equal jobs, one huge job, and many tiny jobs.
- [ ] Guard against overflow in W, durations, lower bounds, and worker loads.
- [ ] Cross-check against a differently structured brute-force model before deep optimization.

## 18. Exercises with Answers

**Exercise 1.** Does balancing task counts guarantee balanced execution time?

*Answer:* No. Uneven task durations give workers with equal task counts very different total loads.

**Exercise 2.** What is the makespan of a non-preemptive schedule across P workers?

*Answer:* The maximum total load (finish time) across all workers.

**Exercise 3.** What are the two basic lower bounds on OPT?

*Answer:* The longest task duration and total work divided by worker count.

**Exercise 4.** With W=36, P=3, max task 10, what is the integer lower bound?

*Answer:* `max(10, ceil(36/3)) = 12`.

**Exercise 5.** Is a schedule whose makespan equals the lower bound guaranteed optimal?

*Answer:* Yes, because no schedule can finish below the lower bound.

**Exercise 6.** For jobs `[9,8,7,6,5,4,3,2,1]`, P=3, what loads does 3-task block partitioning give?

*Answer:* `[24,15,6]`, makespan 24.

**Exercise 7.** For the same sequence, what loads does round-robin give?

*Answer:* `[18,15,12]`, makespan 18.

**Exercise 8.** Which worker does `FIFO_LIST` pick for the next task?

*Answer:* The worker with the smallest current assigned load; ties break by lowest ID in the demo.

**Exercise 9.** What is list scheduling's guarantee on identical machines?

*Answer:* Makespan at most \((2-1/P)OPT\).

**Exercise 10.** What is the key step in proving the list-scheduling bound?

*Answer:* For a last-finishing task j starting at time s, before assigning j all P workers had load at least s, so \(P s\le W-p_j\).

**Exercise 11.** What does LPT do before assigning tasks?

*Answer:* Sorts tasks in descending duration order, then assigns each next job to the least-loaded worker.

**Exercise 12.** For jobs `[5,1,9,2,10,3,6]`, P=3, what loads does LPT produce?

*Answer:* `[12,12,12]`, OPT=12.

**Exercise 13.** For Exercise 12, what makespan does `FIFO_LIST` produce?

*Answer:* 14.

**Exercise 14.** Does LPT always find the optimal schedule?

*Answer:* No. `[2,2,2,3,3]` with P=2 yields LPT=7 whereas OPT=6.

**Exercise 15.** What is LPT/OPT for the counterexample in Exercise 14?

*Answer:* 7/6 ≈ 1.1667.

**Exercise 16.** What is LPT's classical bound on identical machines?

*Answer:* \(C^{LPT}_{max}\le(4/3-1/(3P))OPT\) for P≥2 under independent tasks and known durations.

**Exercise 17.** For P=2, what is the LPT bound?

*Answer:* \(4/3-1/6=7/6\).

**Exercise 18.** A sequence has one job of 20 and eight jobs of 1, P=3; what is minimum OPT?

*Answer:* 20, due to the indivisible 20-unit task; both FIFO and LPT reach 20.

**Exercise 19.** What is the maximum ideal speedup for Exercise 18 relative to one worker?

*Answer:* `W/20 = 28/20 = 1.4`.

**Exercise 20.** Would adding 10 more workers overcome the 20-unit bottleneck?

*Answer:* No, unless that task can be split or the model changes.

**Exercise 21.** Why can splitting every job into millions of tiny tasks run slower?

*Answer:* Queue/dispatch, allocation, lock, and GC overhead outweigh load-balancing gains.

**Exercise 22.** Why are overly huge tasks also bad?

*Answer:* Other workers sit idle while the heavy task cannot migrate or be split.

**Exercise 23.** What kind of work does work stealing normally take?

*Answer:* Unstarted or explicitly split subtasks in another worker's deque; it does not preempt a running monolithic task.

**Exercise 24.** Which Java classes provide work stealing for fork/join?

*Answer:* `ForkJoinPool` together with `ForkJoinTask`/`RecursiveTask`.

**Exercise 25.** Does `newFixedThreadPool(P)` guarantee tasks finish in submission order?

*Answer:* No; execution and completion order depend on the scheduler and runtimes.

**Exercise 26.** In what order does `invokeAll` return the `Future` list?

*Answer:* In the order of the input task collection, even if tasks run or finish in a different order.

**Exercise 27.** Does `parallel.sameAsSequential=true` prove speedup?

*Answer:* No; it verifies only that each task's output matches sequential computation.

**Exercise 28.** If tasks have dependencies, what additional lower bound applies?

*Answer:* Critical path/span S: \(T_P\ge\max(W/P,S)\).

**Exercise 29.** If duration estimates are inaccurate, does LPT's bound on predicted times bound actual runtime?

*Answer:* Not automatically; the proof requires accurate processing times in the model.

**Exercise 30.** Does classical LPT apply verbatim to workers with differing speeds?

*Answer:* No; use related or unrelated machine models and appropriate algorithms.

**Exercise 31.** Does exhaustively testing 9,837 cases prove the LPT theorem?

*Answer:* No. It checks a finite domain; mathematical theorems rely on general proofs from explicit assumptions.

**Exercise 32.** Why should the exact oracle not be run directly on a million tasks?

*Answer:* Exact assignment grows combinatorially; the oracle is strictly for small cases.

**Exercise 33.** Do static block and round-robin always achieve list scheduling's \(2-1/P\) bound?

*Answer:* No. Static assignments can leave a worker idle while heavy tasks remain queued on another worker; the bound proof requires always picking the least-loaded worker.

**Exercise 34.** When a worker finishes early and the queue still has tasks, what should a work-conserving scheduler do?

*Answer:* Immediately assign an eligible pending task unless blocked by resource or dependency constraints.

**Exercise 35.** How does ideal speedup differ from wall-clock speedup?

*Answer:* Ideal uses total modeled work W and simulated makespan; wall-clock measures real sequential and parallel runtimes affected by overhead, GC, OS, and I/O.

**Exercise 36.** When should locality take priority even if loads are not perfectly equal?

*Answer:* When data-movement, NUMA, cache, or network transfer costs exceed the gains from evening out compute loads.

## Summary

**Load balancing** aims to minimize the finish time of the slowest worker, not merely equalize task counts. For independent tasks, identical workers, and known durations, evaluate schedules using \(C_{\max}\), \(W\), and \(LB=\max(\max p_i,W/P)\). **List scheduling** on the least-loaded worker guarantees a \(2-1/P\) bound, while **LPT** (longest first) tightens this to \(4/3-1/(3P)\) in the standard model, though suboptimal counterexamples still exist.

When durations vary unpredictably, **dynamic queues, thresholded splitting, and work stealing** help idle workers pick up extra work whenever tasks can be split or migrated. No scheduler can beat the bound set by the **longest indivisible task** or the DAG's critical path. In real systems, overhead, locality, shared resources, worker speeds, and estimation errors govern final efficiency. Combine **mathematical analysis, small-input exact oracles, property tests, and real benchmarks** before concluding which scheduling strategy fits best.
