# Scheduling and Resource Allocation Under Different Constraints

**Topic:** Computer Science Algorithms · Integrated Practice

## 1. What Is a Scheduling Problem?

**Scheduling** decides which jobs run, when they start, when they finish, and on which resources they run. **Resource allocation** decides which machine, worker, equipment, budget, or processing capacity each job receives.

A practical problem typically involves:
- Multiple jobs with varying durations and priorities.
- One or more machines/workers/resources.
- Ready times, deadlines, breaks, or maintenance windows.
- Dependencies between jobs.
- Limits on how many resources can be used simultaneously.
- Optimization goals such as early completion, high profit, minimal lateness, or balanced utilization.

For example, an operations team has 8 technicians, each with different skills. Each maintenance request requires a duration, a skill set, and a deadline. You cannot simply sort by deadline and assign arbitrarily: one technician cannot handle two jobs simultaneously, one job may have to wait for a predecessor, and certain equipment has limited quantity.

Distinguish between:
- **Scheduling:** choosing execution order and timing.
- **Assignment:** mapping jobs to resources.
- **Allocation:** granting a bounded amount of resource to each job.
- **Routing:** choosing the path or sequence of machines/stations a job passes through.

Many problems combine all four. Choosing the right algorithm starts by clearly specifying **jobs, resources, constraints, and objectives**.

## 2. Modeling Jobs and Resources

Let J be the set of jobs. Each job j may have:

| Symbol | Meaning |
|---|---|
| p_j | Processing duration |
| s_j | Start time |
| c_j | Completion time, usually c_j=s_j+p_j |
| r_j | Release time: earliest allowed start |
| d_j | Deadline or due date |
| w_j | Weight/value/profit |
| q_jr | Amount of resource type r required by job j |
| M_j | Set of eligible machines/resources for job j |
| pred(j) | Jobs that must complete before j |

Each resource r may have:
- Fixed capacity C_r.
- Time-varying capacity C_r(t).
- Availability and maintenance schedules.
- Eligible skills or job types.
- Usage cost.

When jobs occupy contiguous time intervals, use the half-open convention **[s_j,c_j)**: start time is included, end time no longer occupies the resource. Thus two jobs [1,3) and [3,5) can run back-to-back on the same machine.

### 2.1. Time Constraints

**Release time:**

\[
s_j\ge r_j.
\]

A job cannot start before its resources or data are ready.

**Hard deadline:**

\[
c_j\le d_j.
\]

If unmet, the schedule is invalid.

**Soft due date:** a job may finish late, incurring a penalty. For example, tardiness:

\[
T_j=\max(0,c_j-d_j).
\]

**Precedence:**

\[
s_j\ge c_i\quad\text{if }i\to j.
\]

Job j can start only after job i completes.

### 2.2. Resource Constraints

For resource r with capacity C_r(t), at all times t:

\[
\boxed{
\sum_{j:\ s_j\le t<c_j}q_{jr}\le C_r(t).
}
\]

Total demand of running jobs must not exceed available capacity.

For example, with 4 CPU cores, one job uses 2 cores, one uses 1 core, and one uses 2 cores. Running all three simultaneously requires 5 cores, exceeding the limit of 4; at least one job must wait.

For a single machine, each machine runs at most one job at a time. For multi-unit resources, multiple jobs can share the resource as long as total demand stays within capacity.

### 2.3. Machine Assignment Constraints

If job j can run only on machine set M_j, only assignments m∈M_j are valid. Different machines may have different processing speeds, so actual duration may be p_jm rather than a uniform p_j.

In workforce assignment:
- Jobs may require specific skills.
- Workers have skill sets and shift schedules.
- Some workers may not be eligible for certain jobs.
- Duration or cost may depend on the assigned worker.

Checking only the total number of idle workers is not enough; you must verify **eligibility**.

## 3. Defining the Objective Before Choosing an Algorithm

The same set of jobs can have many valid schedules, but "best" depends on the objective.

| Objective | Interpretation |
|---|---|
| Maximize job count | Complete as many jobs as possible |
| Maximize total value | Maximize total profit/priority score |
| Minimize makespan | Reduce the completion time of the last job |
| Minimize total completion time | Reduce the sum of completion times |
| Minimize weighted completion | Prioritize high-weight jobs |
| Minimize tardiness | Reduce total or maximum lateness beyond deadlines |
| Maximize utilization | Increase the fraction of productive resource time |
| Fairness | Avoid always assigning heavy jobs to one person/resource |
| Minimize cost | Reduce labor, machine, or energy cost |

No single schedule is simultaneously optimal for all objectives. For example:
- Picking short jobs can increase completed count.
- Picking high-value jobs can raise profit but reduce job count.
- Packing jobs onto one machine can cut setup time but cause imbalance.
- Keeping spare capacity lowers utilization yet protects against failures and variance.

### 3.1. Feasibility and Optimality Are Different Questions

**Feasibility:** does the schedule satisfy all constraints?

**Optimality:** among valid schedules, does this schedule optimize the objective?

A heuristic may always produce a valid schedule without guaranteeing optimality. Conversely, an optimization model can prove optimality if the solver finishes with a valid certificate, though solve times can be very long.

In real systems, validate schedules with an **independent validator** before dispatching execution commands.

## 4. Base Problem: Interval Scheduling on One Resource

Suppose there are n jobs, each occupying `[start,end)`, all sharing **one machine**, with no precedence, equal value for all jobs, and no preemption.

Goal: select the maximum number of non-overlapping jobs.

### 4.1. Earliest-Finish Greedy

Algorithm:
1. Sort jobs by `end` ascending.
2. Track `lastEnd` as the end time of the most recently selected job.
3. Scan in sorted order.
4. Pick j if `start_j >= lastEnd`.
5. Update `lastEnd = end_j`.

Complexity is O(n log n) due to sorting, O(n) for scanning.

Example:

~~~text
A: [0,3)
B: [1,4)
C: [3,5)
D: [4,7)
E: [5,8)
F: [7,9)
~~~

Sorted by `end` ascending:
- Pick A [0,3).
- B starts 1<3, skip.
- Pick C [3,5).
- D starts 4<5, skip.
- Pick E [5,8).
- F starts 7<8, skip.

Result `[A,C,E]`, total 3 jobs.

### 4.2. Why Is This Greedy Optimal?

Let g be the earliest-finishing job among remaining jobs. Consider any optimal schedule; let its first job be o.

Since g finishes no later than o, replacing o with g:
- Does not reduce the number of selected jobs.
- All jobs after o still start at or after `end_o`.
- Since `end_g <= end_o`, they also start at or after `end_g`.

Hence an optimal schedule exists starting with g. After picking g, the remainder is the same problem on jobs with `start >= end_g`. By induction, greedy chooses optimally.

**Critical conditions:** objective is job count, one resource, equal weights, no extra constraints. Earliest-finish greedy does not automatically solve problems with profits, precedence, or multiple resource types.

## 5. When Jobs Have Different Values: Weighted Interval Scheduling

If each job has profit w_j, maximizing count is no longer equivalent to maximizing profit.

Example:
- A [0,3), value 5.
- B [1,4), value 6.
- C [3,5), value 5.
- D [4,7), value 8.
- E [5,8), value 4.
- F [7,9), value 3.

Earliest-finish greedy picks A,C,E for total value 14. Schedule B,D,F is valid and has total 17, which is better.

### 5.1. Dynamic Programming

Sort by `end` ascending. Number jobs 1 to n. Let p(i) be the largest index j<i such that:

\[
end_j\le start_i.
\]

If no compatible job precedes i, set p(i)=0.

Define OPT(i) as the maximum value from the first i jobs:

\[
\boxed{
OPT(i)=\max\left(
OPT(i-1),
w_i+OPT(p(i))
\right)
}
\]

with OPT(0)=0 if choosing zero jobs is allowed.

Two choices:
- Skip job i, taking OPT(i−1).
- Take job i, combining only with jobs finishing at or before `start_i`; value is w_i+OPT(p(i)).

Compute p(i) via binary search because the list is sorted by `end`. Total DP runs in O(n log n) time and O(n) memory. Decisions can be traced back to recover chosen jobs.

If all w_j are negative and an empty schedule is allowed, the answer is 0 with an empty schedule. If the specification requires at least one job, the base case and result handling must change.

### 5.2. Why Not Greedy by Largest Value?

Picking the highest-value job first can block two other jobs whose combined value is larger. Example:
- X [0,10), value 12.
- Y [0,5), value 8.
- Z [5,10), value 8.

Greedy picks X for 12, while Y+Z yields 16. DP is needed because the current decision affects the set of later compatible choices.

## 6. Multiple Identical Resources: Capacity k

Suppose there are k identical machines. Each job needs one machine for its entire interval `[start,end)`, non-preemptively, all jobs have equal value, and the goal is to **maximize job count**.

A valid schedule must ensure at most k chosen jobs are running at any point in time.

### 6.1. Selecting a Job Set with Maximum Overlap at Most k

Greedy algorithm:
1. Sort jobs by `start` ascending.
2. Maintain an `active` set of selected jobs not yet finished at the current `start`.
3. Remove from `active` any jobs with `end <= current start`.
4. Add the new job.
5. If `active` has more than k jobs, drop the job with the **largest end** in `active`.

Because all active jobs have started and not yet ended at the current time, they all overlap at that instant. If there are k+1 jobs, at least one must be dropped. Dropping the latest-finishing job keeps the earlier-finishing intervals, leaving maximum room for future jobs.

`active` can be implemented with a `TreeSet` ordered by `end` ascending:
- `first()` is the earliest-finishing job, used to evict expired jobs.
- `last()` is the latest-finishing job, used when dropping one job due to capacity overflow.

This algorithm maximizes interval count when resources are **identical**, each job uses one unit, values/priorities do not differ, and there are no side constraints.

### 6.2. Assigning Chosen Jobs to Individual Machines

Once the chosen set has overlap at most k, sort them by `start`. Maintain a min-heap of machines ordered by availability time:
- If the earliest-available machine has `availableAt <= start_j`, reuse that machine.
- If no machine is free yet fewer than k machines have been opened, open a new machine.
- If none remain and all machines are busy, either the chosen set exceeded capacity or the assignment step has a bug.

This is **interval partitioning**: when maximum overlap is at most k, the intervals can be partitioned across at most k machines so each machine receives disjoint intervals.

### 6.3. Two-Machine Example

~~~text
R1 [0,4)
R2 [1,3)
R3 [2,5)
R4 [3,6)
R5 [4,7)
R6 [5,8)
R7 [6,9)
R8 [7,10)
~~~

With k=2, an optimal selected set can be:

~~~text
R1, R2, R4, R5, R7, R8
~~~

Machine assignment:
- M1: R1 [0,4), R5 [4,7), R8 [7,10).
- M2: R2 [1,3), R4 [3,6), R7 [6,9).

There are 6 jobs, no two jobs on the same machine overlap, and at all times total running jobs do not exceed 2. R3 and R6 are dropped because adding them makes `active` exceed capacity; dropping the latest-finishing interval preserves earlier-finishing intervals.

**Do not apply this verbatim** to problems with unequal weights, multiple resource types, machine-dependent durations, or precedence. Those changes create different problems.

## 7. Precedence and Project Scheduling

In projects, jobs may depend on each other in a directed graph. An edge i→j means i must finish before j.

If the precedence graph is a DAG:
- Topological sort gives a valid ordering.
- Earliest start/finish can be computed via longest paths in the DAG.
- The critical path is the dependency chain with the largest total duration.
- Minimum project duration ignoring resource contention equals critical path length.

Example:

~~~text
A (3 days) -> C (4 days) -> E (2 days)
B (5 days) -> D (1 day) -> E (2 days)
~~~

Branch A→C finishes after 7 days, branch B→D after 6 days. E can start only when both C and D finish, so earliest day 7; the project finishes on day 9. Path A→C→E is the critical path.

### 7.1. Precedence Without Resource Limits Is Incomplete

Ignoring staff/machine limits, critical path computation may produce a precedence-valid schedule that is unexecutable because two jobs need the same technician.

Combining precedence with resource capacities produces the **Resource-Constrained Project Scheduling Problem (RCPSP)**. The general problem is hard; many variants are NP-hard. It requires coordinating:
- Precedence constraints.
- Cumulative resource constraints.
- Deadlines/due dates.
- Makespan or cost objectives.
- Timing and allocation decisions.

General RCPSP cannot be solved using only topological sort or critical path.

## 8. Assignment: Mapping Jobs to People or Machines

If each job needs one person/machine and each resource takes at most one job in a batch, it can be modeled as **bipartite matching**:
- Left side: jobs.
- Right side: people/machines.
- Edge j→m exists if m is eligible for j.
- Edge cost is time, money, energy, or penalty.

If every job must be assigned and each machine takes at most one job, assignment can be solved with the Hungarian algorithm (square cost matrix, or padded with dummy nodes). If only a subset of jobs is selected, or capacities/flows exist, **min-cost max-flow** may fit.

If one person can take multiple non-overlapping jobs over time, assignment becomes resource scheduling rather than a simple static matching.

### 8.1. Skills and Eligibility

Never assign a job merely because someone is free. Check:
- Required skills.
- Certifications/quotas.
- Location and shift.
- Equipment or access permissions.
- Current workload and rest breaks.
- Cost and priority.

You can precompute eligible sets M_j first and only allow assignments along valid edges.

## 9. Multiple Resource Types and Time-Varying Capacity

A job may simultaneously require:
- 1 machine.
- 2 technicians.
- 4 CPU cores.
- 8 GB RAM.
- A specialized tool.
- Budget or power.

If q_jr is demand for resource r, the cumulative constraint must hold for **each resource type r**. A schedule with enough machines can still be infeasible for lack of technicians or memory.

Capacity can vary over time:
- Shift changes for staff.
- Machine maintenance.
- Cloud quota scaling up/down.
- Peak-hour power limits.

Then C_r(t) is non-constant. The model must represent availability calendars or split the horizon into time segments with distinct capacities.

### 9.1. Discrete vs. Continuous Time

**Time-indexed model:** discretize time into slots and decide which slot a job starts in. Easy to express per-slot capacity, but variable count can explode and resolution depends on step size.

**Continuous-time model:** use start/finish variables and ordering/non-overlap constraints. More compact in some cases, though ordering constraints can get complex.

Do not round a 7.5-minute duration to 8 minutes without checking effects on feasibility, deadlines, and total capacity.

## 10. Preemption, Setup, and Practical Constraints

### 10.1. Preemptive vs. Non-Preemptive

**Non-preemptive:** once started, a job runs continuously until completion. The interval scheduling examples above assume this.

**Preemptive:** a job may pause and resume later, possibly on a different machine or not depending on the spec. When preemption is allowed, a single `[start,end)` interval no longer fully describes execution; you must model execution segments or total processing time.

### 10.2. Setup Time

Switching from job i to j may require setup time s_ij. Compatibility then becomes:

\[
s_j\ge c_i+s_{ij}.
\]

If setup is sequence-dependent, s_ij can differ from s_ji. Simple earliest-finish greedy cannot solve general sequence-dependent setup problems.

### 10.3. Maintenance and Unavailable Windows

A machine may be unavailable during `[u,v)`. Treat maintenance intervals as pre-occupied blocks, or include unavailable windows in the constraint model. Never check job-vs-job overlap while forgetting maintenance schedules.

### 10.4. Soft Deadlines and Penalties

An objective may be:

\[
\min\sum_j w_j\max(0,c_j-d_j).
\]

Larger w_j means missing that job's deadline incurs a higher penalty. This differs from maximizing job count or earliest finish.

### 10.5. Dynamic and Online Scheduling

In online environments, new jobs arrive continuously and actual durations can differ from estimates. The scheduler decides from current information and sometimes revises existing schedules:
- Rolling horizon: optimize a near-future window and re-update.
- Rescheduling: recompute upon new jobs, machine failures, or deadline changes.
- Freeze window: keep soon-to-start jobs fixed.
- Buffers/slack: reserve margin for variance and incidents.

A schedule optimal for one static snapshot may perform poorly a few minutes later when data shifts.

## 11. Choosing an Algorithm by Problem Structure

| Structure | Typically suitable approach | Guarantee |
|---|---|---|
| Single machine, intervals, max count | Earliest-finish greedy | Optimal for this exact model |
| Single machine, intervals with profit | Weighted interval DP | Optimal O(n log n) |
| k identical machines, intervals, max count | Capacity-k greedy + partition | Optimal for this exact model |
| DAG precedence, ignoring resource contention | Topological order + critical path | Computes earliest schedule |
| One-to-one job-machine assignment, costs & eligibility | Matching/Hungarian/min-cost flow | Optimal under model |
| Multiple cumulative resources + precedence | CP-SAT/MILP/RCPSP | Exact if solver proves optimality |
| Large problem needing fast answer | List scheduling, greedy, local search | Usually heuristic |
| Uncertain durations | Robust/stochastic optimization | Depends on probability model |

### 11.1. Exact Methods

**Dynamic programming:** exploits optimal substructure, like weighted interval scheduling.

**Min-cost flow / matching:** strong when assignment decisions form clear network/capacity structures.

**MILP:** uses integer/binary variables and linear constraints; flexible, though hard at large scale.

**Constraint programming / CP-SAT:** models interval variables, precedence, optional intervals, cumulative resource constraints, and objectives; fits many combinatorial scheduling problems.

**Branch and bound:** searches the solution space, pruning branches using bounds that cannot beat the incumbent.

Exact solvers may stop at a feasible solution or time limit **without proving optimality**. Always inspect solver status, objective bound, and gap; never call a feasible solution "optimal" without solver proof.

### 11.2. Heuristics and Metaheuristics

When problems are large or need very fast schedules:
- **List scheduling:** pick ready jobs by a priority rule.
- **Shortest processing time (SPT):** prioritize short jobs for certain total completion objectives.
- **Longest processing time (LPT):** assign long jobs first to the earliest-free machine to balance load in certain makespan problems.
- **Earliest due date (EDD):** prioritize near deadlines in specific single-machine models.
- **Local search:** swap orders, reassign machines, or shift times.
- **Tabu search / simulated annealing / genetic algorithms:** search large spaces for good solutions.

Heuristics need a **validator** so they never emit constraint-violating schedules. Also record the objective value, lower bound if available, and gap rather than just saying "good schedule".

## 12. A Practical Problem-Solving Workflow

1. **Define the unit of work:** job, task, operation, or request; what units measure duration.
2. **Define resources:** machines, workers, skill types, capacities, shifts, costs.
3. **Write hard constraints:** precedence, release, hard deadlines, non-overlap, eligibility, capacity.
4. **Separate soft constraints:** soft due dates, priorities, fairness, cost, utilization.
5. **Specify clear objective:** maximize profit or minimize makespan; if multi-objective, specify priority order or weights.
6. **Identify structure:** interval scheduling, assignment, DAG, RCPSP, bin packing, flow, or hybrid.
7. **Select exact/heuristic:** balance scale, latency, and required optimality.
8. **Generate and independently validate:** all jobs valid, capacity respected, precedence/deadlines satisfied.
9. **Measure quality:** objective, utilization, tardiness, fairness, runtime, bound/gap.
10. **Monitor changes:** new jobs, actual durations, unavailable resources, rescheduling triggers.

A good system separates **schedule generator** and **schedule validator**. The validator should recheck constraints directly from raw data rather than trusting generator logic.

## 13. Java 17: Three Interval Scheduling Algorithms

Program **SchedulingResourceDemo.java** demonstrates three separate models:

1. **Earliest-finish greedy:** maximize job count on one identical resource.
2. **Weighted interval scheduling:** maximize total value on one resource using DP and binary search for predecessors.
3. **Capacity-k scheduling:** select maximum interval count on k identical resources, then assign intervals to machines using a min-heap of availability times.

All intervals use `[start,end)`, `start<end`. A job ending right when another starts is non-overlapping. Job IDs must be unique. Values can be negative; weighted DP allows an empty schedule with total value 0. Sums of candidate values in examples and tests must fit in `long`.

### 13.1. Complete Source Code

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;

public final class SchedulingResourceDemo {
    private SchedulingResourceDemo() {
    }

    public record Job(
            String id, long start, long end, long value) {
        public Job {
            Objects.requireNonNull(id, "id");
            if (start >= end) {
                throw new IllegalArgumentException(
                        "Require start < end for [start,end)");
            }
        }
    }

    public record WeightedSchedule(
            List<Job> jobs, long totalValue) {
        public WeightedSchedule {
            jobs = List.copyOf(jobs);
        }
    }

    public record Assignment(
            String jobId, int resourceId,
            long start, long end) {
    }

    private record IndexedJob(Job job, int index) {
    }

    private record MachineState(
            long availableAt, int resourceId) {
    }

    private static void validateJobs(List<Job> jobs) {
        Objects.requireNonNull(jobs, "jobs");
        Set<String> ids = new HashSet<>();

        for (Job job : jobs) {
            Objects.requireNonNull(job, "job");
            if (!ids.add(job.id())) {
                throw new IllegalArgumentException(
                        "Job IDs must be unique: " + job.id());
            }
        }
    }

    // One machine, all jobs have equal value:
    // maximize the number of non-overlapping intervals.
    public static List<Job> maxCountSingleMachine(
            List<Job> jobs) {
        validateJobs(jobs);

        List<Job> sorted = new ArrayList<>(jobs);
        sorted.sort(
                Comparator.comparingLong(Job::end)
                        .thenComparingLong(Job::start)
                        .thenComparing(Job::id));

        List<Job> chosen = new ArrayList<>();
        long lastEnd = Long.MIN_VALUE;

        for (Job job : sorted) {
            if (job.start() >= lastEnd) {
                chosen.add(job);
                lastEnd = job.end();
            }
        }
        return List.copyOf(chosen);
    }

    // Weighted interval scheduling on one machine.
    // Empty schedule is allowed; negative-value jobs can be skipped.
    public static WeightedSchedule weightedSingleMachine(
            List<Job> jobs) {
        validateJobs(jobs);

        List<Job> sorted = new ArrayList<>(jobs);
        sorted.sort(
                Comparator.comparingLong(Job::end)
                        .thenComparingLong(Job::start)
                        .thenComparing(Job::id));

        int n = sorted.size();
        int[] predecessor = new int[n];
        long[] dp = new long[n + 1];

        for (int i = 0; i < n; i++) {
            int lo = 0;
            int hi = i;

            // First earlier job whose end is greater than start_i.
            // The compatible predecessor is the index before it.
            while (lo < hi) {
                int mid = lo + ((hi - lo) >>> 1);
                if (sorted.get(mid).end()
                        <= sorted.get(i).start()) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }

            predecessor[i] = lo - 1;
            long take = Math.addExact(
                    sorted.get(i).value(),
                    dp[predecessor[i] + 1]);
            dp[i + 1] = Math.max(dp[i], take);
        }

        // Reconstruct one optimal schedule.
        List<Job> chosen = new ArrayList<>();
        int i = n;

        while (i > 0) {
            int j = i - 1;
            long take = Math.addExact(
                    sorted.get(j).value(),
                    dp[predecessor[j] + 1]);

            // On a tie, skip the current job deterministically.
            if (take > dp[i - 1]) {
                chosen.add(sorted.get(j));
                i = predecessor[j] + 1;
            } else {
                i--;
            }
        }

        Collections.reverse(chosen);
        return new WeightedSchedule(chosen, dp[n]);
    }

    // Maximize selected interval count on k identical resources.
    // Each selected job needs one resource for its whole interval.
    public static List<Assignment> maxCountKResources(
            List<Job> jobs, int resourceCount) {
        validateJobs(jobs);

        if (resourceCount <= 0) {
            throw new IllegalArgumentException(
                    "resourceCount must be positive");
        }

        List<IndexedJob> byStart = new ArrayList<>();
        for (int i = 0; i < jobs.size(); i++) {
            byStart.add(new IndexedJob(jobs.get(i), i));
        }

        byStart.sort(
                Comparator.comparingLong(
                        (IndexedJob x) -> x.job().start())
                        .thenComparingLong(x -> x.job().end())
                        .thenComparingInt(IndexedJob::index));

        // Active selected intervals ordered by finish time.
        TreeSet<IndexedJob> active = new TreeSet<>(
                Comparator.comparingLong(
                        (IndexedJob x) -> x.job().end())
                        .thenComparingInt(IndexedJob::index));

        boolean[] selected = new boolean[jobs.size()];

        for (IndexedJob current : byStart) {
            long currentStart = current.job().start();

            // Half-open intervals: end <= start means no overlap.
            while (!active.isEmpty()
                    && active.first().job().end() <= currentStart) {
                active.pollFirst();
            }

            active.add(current);
            selected[current.index()] = true;

            if (active.size() > resourceCount) {
                // Drop the active interval that finishes latest.
                IndexedJob removed = active.pollLast();
                selected[removed.index()] = false;
            }
        }

        List<Job> chosen = new ArrayList<>();
        for (int i = 0; i < jobs.size(); i++) {
            if (selected[i]) {
                chosen.add(jobs.get(i));
            }
        }

        chosen.sort(
                Comparator.comparingLong(Job::start)
                        .thenComparingLong(Job::end)
                        .thenComparing(Job::id));

        // Interval partitioning: reuse the earliest available machine.
        PriorityQueue<MachineState> available =
                new PriorityQueue<>(
                        Comparator.comparingLong(
                                MachineState::availableAt)
                                .thenComparingInt(
                                        MachineState::resourceId));

        int createdResources = 0;
        List<Assignment> result = new ArrayList<>();

        for (Job job : chosen) {
            int resourceId;

            if (!available.isEmpty()
                    && available.peek().availableAt()
                            <= job.start()) {
                resourceId = available.poll().resourceId();
            } else if (createdResources < resourceCount) {
                resourceId = ++createdResources;
            } else {
                throw new AssertionError(
                        "Selected intervals exceed resource capacity");
            }

            available.add(
                    new MachineState(job.end(), resourceId));
            result.add(new Assignment(
                    job.id(), resourceId,
                    job.start(), job.end()));
        }

        return List.copyOf(result);
    }

    private static boolean compatibleOnOneMachine(
            List<Job> chosen) {
        for (int i = 0; i < chosen.size(); i++) {
            for (int j = i + 1; j < chosen.size(); j++) {
                Job a = chosen.get(i);
                Job b = chosen.get(j);
                boolean overlap =
                        a.start() < b.end()
                        && b.start() < a.end();
                if (overlap) {
                    return false;
                }
            }
        }
        return true;
    }

    private static long bruteWeighted(List<Job> jobs) {
        int n = jobs.size();
        long best = 0;

        for (int mask = 0; mask < (1 << n); mask++) {
            List<Job> chosen = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    chosen.add(jobs.get(i));
                }
            }

            if (compatibleOnOneMachine(chosen)) {
                long value = 0;
                for (Job job : chosen) {
                    value = Math.addExact(value, job.value());
                }
                best = Math.max(best, value);
            }
        }
        return best;
    }

    // For interval sets, maximum overlap occurs at a job start.
    private static boolean capacityFeasible(
            List<Job> chosen, int capacity) {
        for (Job point : chosen) {
            int active = 0;
            long time = point.start();

            for (Job job : chosen) {
                if (job.start() <= time && time < job.end()) {
                    active++;
                }
            }

            if (active > capacity) {
                return false;
            }
        }
        return true;
    }

    private static int bruteMaxCount(
            List<Job> jobs, int capacity) {
        int n = jobs.size();
        int best = 0;

        for (int mask = 0; mask < (1 << n); mask++) {
            List<Job> chosen = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    chosen.add(jobs.get(i));
                }
            }

            if (capacityFeasible(chosen, capacity)) {
                best = Math.max(best, chosen.size());
            }
        }
        return best;
    }

    private static boolean assignmentsAreFeasible(
            List<Assignment> assignments, int capacity) {
        Set<String> ids = new HashSet<>();

        for (Assignment a : assignments) {
            if (a.resourceId() < 1
                    || a.resourceId() > capacity
                    || !ids.add(a.jobId())) {
                return false;
            }
        }

        for (int i = 0; i < assignments.size(); i++) {
            for (int j = i + 1; j < assignments.size(); j++) {
                Assignment a = assignments.get(i);
                Assignment b = assignments.get(j);

                if (a.resourceId() == b.resourceId()
                        && a.start() < b.end()
                        && b.start() < a.end()) {
                    return false;
                }
            }
        }
        return true;
    }

    private static String ids(List<Job> jobs) {
        return jobs.stream().map(Job::id).toList().toString();
    }

    private static String assignmentText(
            List<Assignment> assignments) {
        return assignments.stream()
                .map(a -> a.jobId() + "->M" + a.resourceId())
                .toList().toString();
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // Small exhaustive oracle tests for all three algorithms.
    private static int selfTest() {
        Random random = new Random(5542026L);

        for (int test = 0; test < 300; test++) {
            int n = random.nextInt(11);
            List<Job> jobs = new ArrayList<>();

            for (int i = 0; i < n; i++) {
                long start = random.nextInt(12);
                long end = start + 1 + random.nextInt(6);
                long value = random.nextInt(21) - 5;
                jobs.add(new Job(
                        "J" + i, start, end, value));
            }

            WeightedSchedule weighted =
                    weightedSingleMachine(jobs);
            require(
                    weighted.totalValue() == bruteWeighted(jobs),
                    "Weighted DP differs from brute-force oracle");

            int oneResourceOptimum = bruteMaxCount(jobs, 1);
            require(
                    maxCountSingleMachine(jobs).size()
                            == oneResourceOptimum,
                    "Earliest-finish greedy differs from oracle");

            int k = 1 + random.nextInt(4);
            List<Assignment> assigned =
                    maxCountKResources(jobs, k);

            require(
                    assigned.size() == bruteMaxCount(jobs, k),
                    "Capacity-k greedy differs from oracle");
            require(
                    assignmentsAreFeasible(assigned, k),
                    "Resource assignment violates capacity");
        }
        return 300;
    }

    public static void main(String[] args) {
        List<Job> singleMachine = List.of(
                new Job("A", 0, 3, 5),
                new Job("B", 1, 4, 6),
                new Job("C", 3, 5, 5),
                new Job("D", 4, 7, 8),
                new Job("E", 5, 8, 4),
                new Job("F", 7, 9, 3)
        );

        List<Job> unweighted =
                maxCountSingleMachine(singleMachine);
        WeightedSchedule weighted =
                weightedSingleMachine(singleMachine);

        System.out.println(
                "Unweighted single resource: " + ids(unweighted)
                + " (count=" + unweighted.size() + ")");
        System.out.println(
                "Weighted single resource: "
                + ids(weighted.jobs())
                + " (value=" + weighted.totalValue() + ")");

        List<Job> twoMachineJobs = List.of(
                new Job("R1", 0, 4, 1),
                new Job("R2", 1, 3, 1),
                new Job("R3", 2, 5, 1),
                new Job("R4", 3, 6, 1),
                new Job("R5", 4, 7, 1),
                new Job("R6", 5, 8, 1),
                new Job("R7", 6, 9, 1),
                new Job("R8", 7, 10, 1)
        );

        List<Assignment> twoMachines =
                maxCountKResources(twoMachineJobs, 2);

        System.out.println(
                "Two identical resources: "
                + assignmentText(twoMachines)
                + " (count=" + twoMachines.size() + ")");
        System.out.println(
                "Capacity respected: "
                + assignmentsAreFeasible(twoMachines, 2));

        System.out.println(
                "Empty schedule count: "
                + maxCountSingleMachine(List.of()).size());

        WeightedSchedule negative =
                weightedSingleMachine(List.of(
                        new Job("N1", 0, 2, -5)));
        System.out.println(
                "Negative-value optimum: "
                + ids(negative.jobs())
                + " (value=" + negative.totalValue() + ")");

        try {
            maxCountKResources(twoMachineJobs, 0);
            System.out.println(
                    "Invalid resource count rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                    "Invalid resource count rejected: true");
        }

        try {
            new Job("BAD", 2, 2, 1);
            System.out.println(
                    "Invalid interval rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                    "Invalid interval rejected: true");
        }

        System.out.println(
                "Self-test: " + selfTest() + " cases PASS");
    }
}
~~~

### 13.2. Compile and Run

Requires **JDK 17 or higher**, save as **SchedulingResourceDemo.java**:

~~~bash
javac -encoding UTF-8 SchedulingResourceDemo.java
java SchedulingResourceDemo
~~~

**Expected stdout:**

~~~text
Unweighted single resource: [A, C, E] (count=3)
Weighted single resource: [B, D, F] (value=17)
Two identical resources: [R1->M1, R2->M2, R4->M2, R5->M1, R7->M2, R8->M1] (count=6)
Capacity respected: true
Empty schedule count: 0
Negative-value optimum: [] (value=0)
Invalid resource count rejected: true
Invalid interval rejected: true
Self-test: 300 cases PASS
~~~

### 13.3. Code and Output Explanation

**maxCountSingleMachine:** sorts by `end`, then picks the first compatible job. Uses `start >= lastEnd` because intervals are half-open; a job ending right when the next starts does not overlap.

**weightedSingleMachine:** after sorting, binary searches p(i), computes DP between skipping job i and taking job i. During reconstruction, on a tie the code skips the current job so output is deterministic. If all values are negative, the empty schedule has value 0.

**maxCountKResources:** `active` TreeSet holds selected intervals overlapping the current `start`. When active count exceeds k, `pollLast` removes the latest-finishing interval. Then the algorithm partitions the selected intervals onto earliest-available machines using a `PriorityQueue`.

**Unweighted [A,C,E]:** earliest-finish greedy chooses three jobs. **Weighted [B,D,F] value=17:** DP finds a higher-profit plan than A,C,E's value of 14.

**Two resources:** six jobs are chosen and assigned in turn:
- M1 receives R1, R5, R8.
- M2 receives R2, R4, R7.

Each machine's chain is non-overlapping and machine count never exceeds two.

**Empty schedule count 0:** no jobs to schedule. **Negative-value optimum:** when doing nothing is allowed, a negative-value job is skipped.

**Self-test 300 cases PASS:** for each test, the program generates up to 10 random intervals and compares:
- Weighted DP against brute-force enumeration.
- Earliest-finish greedy against brute force for one resource.
- Capacity-k selection against brute force for k resources.
- Checks every assignment stays within k and no two intervals overlap on the same machine.

The brute-force oracle is used only on small test inputs, not as a production algorithm. The program does not print runtime because runtime depends on machine/JVM; the outputs above are deterministic logical results.

### 13.4. Complexity

| Method | Time | Auxiliary memory |
|---|---:|---:|
| Earliest-finish, one machine | O(n log n) | O(n) for copy and output |
| Weighted interval DP | O(n log n) | O(n) |
| Capacity-k interval selection | O(n log n) | O(n) |
| Partition onto k machines | O(n log k) over selected set | O(k+n output) |
| Brute-force oracle | O(2^n · n²) in checker implementation | O(n) per subset |

The first three algorithms are guaranteed optimal **only within their stated models**. Do not extrapolate those guarantees to problems with heterogeneous resources or precedence.

## 14. Testing and Schedule Validation

A scheduler should have an independent validator checking:

1. Every selected job exists and is selected at most once.
2. Start/end times are valid with positive duration.
3. No job starts before its release time.
4. No job finishes after its hard deadline.
5. Every predecessor finishes before its successor.
6. Assigned machine belongs to the job's eligible set.
7. No two jobs on the same machine overlap.
8. Total demand per resource at all times does not exceed capacity.
9. Maintenance/unavailable windows are not used.
10. Total objective is recomputed from the validated schedule.

### 14.1. Overlap Check

Two half-open intervals [s1,e1) and [s2,e2) overlap when:

\[
s_1<e_2\quad\text{and}\quad s_2<e_1.
\]

They do not overlap if e1≤s2 or e2≤s1. This is why the code uses `start >= lastEnd`.

### 14.2. Sweep-Line Capacity Check

To check capacity k:
- Emit event +q at start.
- Emit event −q at end.
- Sort by time.
- At equal timestamps, process `end` before `start` for half-open intervals.
- Accumulate active demand and verify it never exceeds capacity.

For multiple resource types, run separately for each r or maintain demand/capacity vectors. When demand exceeds one unit, counting active intervals alone is insufficient.

### 14.3. Differential and Brute-Force Tests

For small n:
- Generate all subsets.
- Filter out subsets violating overlap/capacity.
- Compute exact objective for valid subsets.
- Compare heuristic/DP against the brute-force optimum if the algorithm claims optimality.
- If only a heuristic, use brute force to measure **optimality gap** rather than expecting exact equality.

### 14.4. Randomized and Property Tests

Useful properties:
- Every assignment must stay within capacity.
- Renaming job IDs does not change the objective.
- Adding an ineligible job must not improve the optimal solution.
- Increasing capacity cannot decrease maximum job count in upper-bound-only capacity models.
- If all jobs share the same interval and k increases from 1 to 2, selected count cannot decrease.
- For weighted intervals, reversing input order does not change optimal value if ID tie-breaking is excluded from the objective.

These properties also carry preconditions: adding a new job can improve a solution, yet **cannot** worsen the optimal objective if the old choices remain feasible.

## 15. Common Mistakes

1. **Not specifying the objective first:** maximizing count and maximizing profit are different problems.
2. **Using earliest-finish greedy for weighted intervals:** can miss higher-profit schedules.
3. **Picking highest job value first:** one long job can block multiple jobs with higher combined value.
4. **Confusing [start,end] with [start,end):** mishandling adjacent jobs.
5. **Using `start > lastEnd`:** missing jobs that start right when a machine becomes free.
6. **Failing to validate `start < end`:** creating empty or reversed intervals.
7. **Ignoring release times:** starting jobs before data/resources are ready.
8. **Treating soft due dates as hard deadlines:** rejecting jobs that could finish late with a penalty.
9. **Forgetting precedence:** running successors before predecessors.
10. **Using topological sort as a full RCPSP solver:** valid order does not guarantee resource feasibility.
11. **Not checking machine eligibility:** assigning jobs to machines/workers lacking required skills.
12. **Counting free machines without checking total capacity:** multiple jobs may exceed another resource type.
13. **Counting only active intervals when jobs use multiple units:** must sum demands q_jr.
14. **Processing start before end at equal timestamps:** violates half-open interval semantics.
15. **Ignoring maintenance/unavailable windows:** schedule looks valid while machine is under maintenance.
16. **Using capacity-k greedy for jobs with unequal profits:** that algorithm only maximizes count under uniform jobs.
17. **Using capacity-k interval algorithm for multiple resource types:** fails to model distinct resource constraints.
18. **Using the wrong predecessor in weighted DP:** binary search must find `end <= start`.
19. **Wrong p(i) indexing in DP:** mixing 0-based/1-based and skipping or repeating jobs.
20. **Not reconstructing DP choices:** computing optimal value without recovering the job list.
21. **Not specifying whether an empty schedule is valid:** breaks when all profits are negative.
22. **Overflowing `long` when summing profits/durations:** objective silently corrupts without checks.
23. **Skipping an independent validator:** scheduler bugs can be mirrored in validation code.
24. **Calling a feasible solution optimal:** solver may not have proved optimality.
25. **Not measuring optimality gap:** heuristic works, but distance from optimum is unknown.
26. **Discretizing time too coarsely:** can lose feasible schedules or create deadline violations.
27. **Omitting sequence-dependent setup times:** switching between two jobs on a machine may take time.
28. **Omitting preemption semantics:** whether a job can pause/resume changes the model.
29. **Optimizing one objective while ignoring others:** high utilization can hurt deadlines/fairness.
30. **Ignoring duration variance:** schedules optimal on estimates can break when jobs run long.
31. **Not freezing imminent jobs:** constant rescheduling destabilizes execution.
32. **Assuming all scheduling problems are solved by greedy:** many general variants are NP-hard.
33. **Using brute force on production inputs:** subset count grows exponentially.
34. **Not saving seeds and counterexamples:** random bugs become hard to reproduce.
35. **Not enforcing unique IDs:** tie-breaking, reconstruction, and reporting become ambiguous.

## 16. Self-Test Questions

**Q1.** How do scheduling and assignment differ?

**Answer:** Scheduling decides timing/ordering; assignment maps jobs to people or machines. A problem may require both.

**Q2.** Do [1,3) and [3,5) overlap?

**Answer:** No; the first finishes right when the second starts.

**Q3.** Which greedy maximizes interval count on one machine?

**Answer:** Sort by `end` ascending and pick the first job with `start >= lastEnd`.

**Q4.** Why is earliest-finish greedy correct in that model?

**Answer:** You can replace the first job of an optimal schedule with the earliest-finishing job without blocking any subsequent jobs.

**Q5.** What recurrence does weighted interval DP use?

**Answer:** `OPT(i) = max(OPT(i-1), w_i + OPT(p(i)))`.

**Q6.** What is p(i)?

**Answer:** The index of the last job before i with `end <= start_i`.

**Q7.** Why does weighted interval DP run in O(n log n)?

**Answer:** O(n log n) sort, O(log n) binary search per job for predecessor, O(n) for the remaining DP.

**Q8.** If all values are negative and an empty schedule is valid, what is the optimum?

**Answer:** Pick no jobs, total value 0.

**Q9.** Which job does capacity-k interval greedy drop when `active` exceeds k?

**Answer:** The active job with the largest `end`.

**Q10.** After selecting intervals, how do you assign machines?

**Answer:** Sort by `start` and reuse the machine with earliest `availableAt` if `availableAt <= start`.

**Q11.** When is capacity-k greedy guaranteed optimal?

**Answer:** k identical resources, one unit per job, fixed intervals, maximize count objective, and no side constraints.

**Q12.** What kind of graph should a precedence graph be?

**Answer:** A DAG if an acyclic execution order must exist.

**Q13.** What does the critical path indicate?

**Answer:** Maximum dependency length and earliest project completion ignoring resource contention.

**Q14.** How does RCPSP differ from critical path?

**Answer:** RCPSP must also satisfy resource capacities while respecting precedence.

**Q15.** What kinds of problems suit matching/min-cost flow?

**Answer:** Assigning jobs to people/machines with eligibility and costs when capacity structures map to a network.

**Q16.** How do hard deadlines differ from soft due dates?

**Answer:** Violating a hard deadline makes a schedule invalid; soft due dates allow lateness with a penalty.

**Q17.** What is preemption?

**Answer:** Allowing a job to pause and resume later, subject to problem rules.

**Q18.** Why is an independent validator needed?

**Answer:** To catch capacity/precedence violations even when the scheduler has a bug.

**Q19.** When capacity increases, can maximum job count decrease?

**Answer:** No, if only the upper bound increases while other constraints stay fixed; old schedules remain feasible.

**Q20.** Does feasible mean optimal?

**Answer:** No; it only proves constraints are met, not that the objective is best.

**Q21.** Why inspect solver status and bounds?

**Answer:** To know whether the solver proved optimality, still has a gap, or hit a time limit.

**Q22.** Why can't a job demanding 2 units be checked just by counting active jobs?

**Answer:** Capacity must sum `q_jr`, not count active intervals.

**Q23.** When is rolling horizon needed?

**Answer:** When jobs, durations, or resources change continuously and schedules must be updated.

**Q24.** Is 100% utilization always good?

**Answer:** No; zero slack makes the system brittle to overruns or incidents.

## 17. Practice Exercises

**Exercise 1 — Earliest finish:** generate 20 random intervals, compare single-machine greedy against brute-force maximum cardinality.

**Exercise 2 — Weighted DP:** generate intervals with positive/negative values, compare DP and brute force, and verify reconstructed job IDs.

**Exercise 3 — Capacity k:** test k=1,2,3,4; verify overlap never exceeds k and compare against brute force for n≤12.

**Exercise 4 — Deadlines:** add release times and hard deadlines; update the validator to reject violating schedules.

**Exercise 5 — Precedence:** build a DAG, compute critical path, then construct a resource-shortage case showing critical path alone is insufficient.

**Exercise 6 — Assignment:** build a cost and eligibility matrix, solve with Hungarian/min-cost flow, and compare against brute force on small matrices.

**Exercise 7 — Multi-resource:** give each job CPU, RAM, and staff demands; write a separate sweep-line validator per resource.

**Exercise 8 — Objective:** compare a max-count schedule against a max-profit schedule; explain why one greedy rule cannot solve both.

**Exercise 9 — Rescheduling:** simulate a mid-shift machine failure, freeze already-started jobs, and reschedule the remaining work.

## 18. Key Takeaways

**Scheduling** decides timing/ordering; **resource allocation** decides which machine, worker, or capacity each job receives. A solid model clearly defines intervals, durations, release/deadlines, precedence, eligibility, resource demand, capacity, preemption, and objective.

Key structures with efficient solutions:
- Single-machine interval scheduling, maximize count: earliest-finish greedy.
- Single-machine weighted intervals: DP with binary search for predecessors.
- k identical machines, fixed intervals, maximize count: capacity-k greedy followed by interval partitioning.
- Assignment with costs: matching/Hungarian/min-cost flow.
- Precedence plus multiple cumulative resources: RCPSP/CP-SAT/MILP or suitable heuristics.

These algorithms are optimal only **under their exact stated models and assumptions**. When adding weights, multiple resource types, setups, deadlines, precedence, or dynamic data, update the model and re-verify guarantees. Always use an **independent validator** to verify no constraints are violated before deployment.
