# Scheduling to Minimize Maximum Lateness

In a system with multiple jobs to execute on a **single machine**, each job has a processing duration and a due date. If a job executes too late, it may miss its deadline. The question is: **in what order should the jobs be scheduled so that the maximum lateness across the entire schedule is minimized?**

This is a classic **greedy algorithm** problem. In the basic model, the optimal rule is very short: **order jobs by due date ascending — Earliest Due Date (EDD)**. What matters most is not merely memorizing EDD, but understanding the exact model where it applies, distinguishing signed lateness from tardiness, and proving why swapping two misordered jobs never worsens the objective.

This lesson belongs to the **Greedy Algorithms** topic of Computer Science Algorithms; it covers the specification, examples, pseudocode, adjacent-swap proof, Java 17+ implementation, brute-force testing, models where EDD no longer automatically holds, and practice exercises.

## 1. Single-Machine Specification, All Jobs Ready at Time 0

Given n jobs J1, J2, ..., Jn. Each job i has:

- **p_i:** processing time, p_i ≥ 0.
- **d_i:** desired due date / deadline, which can be a negative, zero, or positive integer on the same timeline.
- **id_i:** job identifier to preserve and report identity from the original data.

Basic assumptions:

1. There is **one machine**, and at most one job executes at any time.
2. All jobs are **ready at time 0**; there are no differing release times r_i.
3. Once started, a job runs continuously until finished; **no preemption** is allowed.
4. No sequence-dependent setup/switching times, and no precedence constraints between jobs.
5. Every job must be processed; jobs with tight deadlines cannot be dropped.
6. The goal is to **minimize the maximum signed completion lateness** over the entire schedule.

Under these assumptions, an idle-free schedule suffices for optimality: since all jobs are ready, removing an idle gap can only make subsequent jobs finish earlier or at the same time, never increasing any job's lateness.

This is the single-machine scheduling class minimizing **maximum lateness**, commonly denoted **1||L_max** in scheduling notation. If assumptions change, the rule must be re-proved rather than applying EDD blindly.

## 2. Lateness L_i Differs from Tardiness T_i

For a fixed schedule, job i starts at S_i and finishes at C_i = S_i + p_i. Define:

~~~text
L_i = C_i - d_i                 (lateness: signed lateness)
T_i = max(0, C_i - d_i)         (tardiness: overdue portion, always nonnegative)
L_max = max_i L_i
T_max = max_i T_i = max(0, L_max), for n > 0.
~~~

**Lateness can be negative.** L_i = −7 means the job finishes 7 time units early; L_i = 0 means right on time; L_i = 4 means 4 units late. Tardiness has no negative part: finishing early gives T_i = 0.

They are two distinct metrics, yet when optimizing the **maximum** over the same schedule set, EDD also optimizes T_max because x → max(0,x) is non-decreasing. That does **not** mean EDD always optimizes total tardiness, total completion time, number of late jobs, or weighted objectives.

**Empty job set:** mathematically, the maximum of an empty set of lateness values has no standard numeric value. The program in this lesson adopts the convention of **returning 0** for L_max of an empty schedule for API convenience; this is an explicit convention, not a theorem that max(∅) = 0.

## 3. Computing Lateness of a Specific Ordering

Assume the machine starts at time 0 with no idle time. For a job ordering π = [π1, π2, ..., πn]:

~~~text
C(π1) = p(π1)
C(π2) = p(π1) + p(π2)
...
C(πk) = sum of p(πj) for j from 1 to k

L(πk) = C(πk) - d(πk)
L_max(π) = max of all L(πk).
~~~

The goal is to find a permutation π such that **L_max(π) is minimized**. Note that the optimal value can be negative: if all jobs finish early, the maximum lateness is still a negative number.

A direct approach enumerates all n! permutations, computes L_max for each schedule, and takes the minimum. That builds a test *oracle* for small n, but n! grows far too fast for large inputs.

In analysis, distinguish the **result value** (a number) from the **optimal schedule** (the ordering of IDs). Since the problem asks for scheduling, a useful implementation should supply both the order and L_max, not merely print the minimum value.

## 4. The EDD (Earliest Due Date) Greedy Rule

**Strategy:** sort all jobs by d_i ascending, then process sequentially from time 0 without intentional waiting.

Pseudocode:

~~~text
EDD(jobs):
    validate input and preconditions
    sort jobs by (deadline ascending, ID ascending on equal deadline)
    completion = 0
    maximumLateness = -infinity

    for each job in sorted order:
        completion = completion + job.processing
        lateness = completion - job.deadline
        maximumLateness = max(maximumLateness, lateness)

    return (job ordering, maximumLateness)
~~~

Sorting by ID when d_i ties **only makes output deterministic**, not a requirement for optimality. For jobs sharing the same deadline d, the group's total processing time is constant, so the group's max lateness depends on the completion time of the **last job in the group**, regardless of internal order (assuming p ≥ 0).

**Key point:** EDD is based on due date d_i, **not on p_i**. Shorter jobs do not always come first. Prioritizing shortest processing time (SPT) is a different rule, typically linked to minimizing total completion time rather than guaranteeing minimum L_max.

## 5. Example: EDD vs. Shortest Job First

Consider four jobs:

| ID | Duration p | Deadline d |
| --- | ---: | ---: |
| 1 | 4 | 4 |
| 2 | 1 | 100 |
| 3 | 3 | 6 |
| 4 | 2 | 7 |

EDD orders by due date **[1, 3, 4, 2]**. Without idle time:

| EDD order | p | d | Completion C | L = C−d |
| --- | ---: | ---: | ---: | ---: |
| 1 | 4 | 4 | 4 | 0 |
| 3 | 3 | 6 | 7 | 1 |
| 4 | 2 | 7 | 9 | 2 |
| 2 | 1 | 100 | 10 | −90 |

Thus **L_max(EDD) = 2**. Job 4 is latest by 2 units; job 2 finishes 90 units ahead of its deadline.

If using SPT, the order is **[2, 4, 3, 1]**:

| SPT order | p | d | C | L = C−d |
| --- | ---: | ---: | ---: | ---: |
| 2 | 1 | 100 | 1 | −99 |
| 4 | 2 | 7 | 3 | −4 |
| 3 | 3 | 6 | 6 | 0 |
| 1 | 4 | 4 | 10 | 6 |

**L_max(SPT) = 6**, larger than 2. This is a direct counterexample to the claim "shortest job first always minimizes maximum lateness."

If all jobs finish early, e.g., jobs p=2 and p=1 both with deadline 10, EDD finishes at 2 and 3, giving L equal to −8 and −7, so **L_max = −7**, whereas **T_max = 0**. There is no contradiction: the two metrics have different definitions.

## 6. Invariant of the EDD Schedule After Sorting

After sorting the jobs, we have:

~~~text
d(π1) <= d(π2) <= ... <= d(πn).
~~~

In the schedule-building loop:

- `completion` is the sum of processing times of all jobs processed so far.
- `maximumLateness` is the maximum of C_i − d_i across **all processed jobs**.
- The processed jobs form a prefix of the non-decreasing deadline order.
- Before any job is processed, `completion = 0`; `maximumLateness` is initialized to `Long.MIN_VALUE` and used only for non-empty schedules.

Each iteration adds p_i to `completion`, computes the exact completion time of the current job, and updates `maximumLateness`. After n iterations, the variable holds the max of all n values L_i. This is the **computational invariant of the program**, proving that the reported value of the constructed schedule is calculated accurately.

However, knowing the program accurately computes L_max of the EDD schedule is **not enough** to claim EDD is optimal over all permutations. We still need the greedy proof via swapping.

## 7. Proving Optimality by Swapping Two Adjacent Jobs

Consider an idle-free schedule with two adjacent jobs **i then j** that are **out of deadline order**: d_i > d_j. Let t be the start time of job i, with durations p_i, p_j ≥ 0.

**Before swapping** i and j:

~~~text
C_i = t + p_i
L_i = t + p_i - d_i

C_j = t + p_i + p_j
L_j = t + p_i + p_j - d_j
~~~

Because p_j ≥ 0 and d_i > d_j, we have **L_j ≥ L_i**. Thus the maximum lateness of the **old pair** equals L_j.

**After swapping** to j, i:

~~~text
C'_j = t + p_j
L'_j = t + p_j - d_j
     <= t + p_i + p_j - d_j = L_j

C'_i = t + p_j + p_i
L'_i = t + p_i + p_j - d_i
     <= t + p_i + p_j - d_j = L_j
~~~

Both lateness values after the swap **do not exceed the lateness L_j of the pre-swap pair**. Jobs **before** the pair are unchanged, and jobs **after** the pair start at the exact same time as before because total p_i + p_j is unchanged. Therefore, **L_max of the entire schedule does not increase** when swapping an adjacent pair with inverted deadlines.

Any job ordering can be transformed into non-decreasing deadline order by a finite sequence of adjacent swaps of inverted pairs (just like bubble sort). Each swap does not increase L_max. Hence, **starting from any optimal schedule, we can construct an EDD schedule with L_max no greater than optimal; thus EDD is also optimal.**

This is a classic **exchange argument** in greedy algorithms: proving a choice following the greedy rule can be moved into an optimal solution without worsening it, and repeating.

## 8. Why Can All Intentional Idle Time Be Eliminated?

The swap argument above examines continuous processing with no idle gaps. This is valid thanks to the assumption that **all jobs are ready at time 0**.

Suppose a schedule has an idle gap before one or more jobs. Shift those subsequent jobs earlier while keeping their order intact, removing the idle gap. Since there are no release times or precedence constraints, all shifted jobs remain valid. Their completion times C_i **do not increase**, so each L_i = C_i−d_i does not increase either; their maximum does not increase.

Repeating for every idle gap yields an idle-free schedule with L_max no greater than the original schedule. Thus **at least one optimal schedule exists with no intentional idle time**, justifying the swap proof.

**When release times exist:** shifting a job earlier than its release time can make the schedule invalid. That breaks this step, and EDD is no longer universally optimal for the extended problem.

## 9. Applicability Constraints, Ties, and Unusual Inputs

Real-world problems require verifying every assumption before applying EDD:

| Factor | Standard EDD problem here | If changed |
| --- | --- | --- |
| Number of machines | One | Multiple machines require separate models |
| Ready times | All from t = 0 | Release times may force waiting, breaking EDD optimality |
| Preemption | Non-preemptive | Preemption changes the schedule space |
| Processing length | p ≥ 0 | Negative p is meaningless in duration models |
| Job deadlines | Deadline d, may tie or be negative | Data must share a single time reference |
| Precedence constraints | None | Precedence forbids arbitrary reordering |
| Setup costs | None | Sequence-dependent setup changes total time upon swapping |
| Objective | Min L_max, or equivalently min T_max | Min total tardiness, late count, weighted cost are different problems |

**Tied deadlines:** if two jobs share the same d, any order between them leaves the pair's max lateness unchanged when p ≥ 0 and the two jobs are consecutive. The program sorts by ascending ID for testability and reproducibility.

**Negative deadlines:** a job whose due date precedes time 0 may always be late; the EDD formula and proof still hold if arithmetic represents it. Never assume negative deadlines are invalid input unless the problem statement specifies so.

**p = 0:** a zero-duration job does not advance completion time yet still has a lateness; the swap proof uses p ≥ 0 and therefore accepts 0. If a real application dislikes zero-duration jobs, input validation can tighten to p > 0.

## 10. Counterexample When Release Times Exist

Consider two jobs on one machine:

- A: ready at **r_A=0**, p_A=5, d_A=100.
- B: ready at **r_B=1**, p_B=1, d_B=2.

If at t=0 we immediately start job A (since B is not ready yet), A finishes at 5, B runs from 5 to 6 and is late by **6−2=4**. L_max of this schedule is 4.

If the machine **intentionally waits until t=1**, running B in [1,2) and then A in [2,7), we get L_B=0 and L_A=7−100=−93, so **L_max=0**, which is better.

Here we cannot run B immediately at time 0 according to the raw list's EDD order because B is not ready. Meanwhile, removing idle time from the second schedule causes B to violate its release time. Thus the standard model's EDD proof **cannot be transferred as-is** to the release-date problem.

This counterexample does not say every EDD variant is useless with release times; it says **a static, non-preemptive, idle-free EDD rule has no guarantee of minimizing L_max in the extended model**.

## 11. Algorithm Complexity and Schedule Reconstruction Cost

For n jobs:

1. Cloning `Job[]` to preserve input order: O(n) time and O(n) space for the reference array.
2. Checking nulls, p ≥ 0, and distinct IDs: O(n) average time with HashSet and O(n) extra memory.
3. Sorting by deadline then ID: O(n log n) time in general; auxiliary space depends on the library sorting implementation.
4. Scanning to compute `completion`, `lateness`, and `L_max`: O(n) time, O(1) auxiliary variables.
5. Returning the optimal order list and `L_max`: no reverse lookup is needed since each `Job` object retains its ID.

Therefore overall time is **O(n log n)** and auxiliary space of the program is **O(n)** for the array copy, HashSet, and sort space (excluding the pre-existing input `Job` objects).

If only `L_max` is needed without preserving input order, the array can be sorted directly instead of cloning, though that is **a different side-effect contract**. In real scheduling, returning the ordered job IDs is usually more important than merely printing the lateness.

The brute-force test harness in the Java section is a **separate** verification tool running in factorial time in n; it must not be counted into EDD's O(n log n) production complexity.

## 12. Complete Java 17+: EDD Schedule and Brute-Force Verification

The program uses two Java records: `Job(id, processing, deadline)` and `Result(order, maximumLateness)`. Method `schedule`:

- Rejects null input, null jobs, negative durations, and duplicate IDs.
- **Clones** the input array without modifying the caller's ordering.
- Sorts by ascending deadline, breaking ties by ascending ID.
- Computes completion times and lateness using `long`, calling `Math.addExact` and `Math.subtractExact` to **catch arithmetic overflow** rather than silently wrapping.
- Returns the `Job[]` array in EDD order and `L_max`; for an empty array returns 0 per the stated API convention.

**Arithmetic limits:** duration sums and deadline differences must fit within `long`, otherwise `Math.addExact`/`Math.subtractExact` throws `ArithmeticException`. Real data with massive timestamps requires a custom overflow policy or `BigInteger`. `Result` stores a `Job[]` array mutable via its accessor; this example assumes the caller **does not mutate the returned array**. A production API can return a defensive copy or an immutable list.

Save file **MaximumLatenessEDD.java**:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Set;

public final class MaximumLatenessEDD {
    public record Job(int id, long processing, long deadline) { }
    public record Result(Job[] order, long maximumLateness) { }

    private MaximumLatenessEDD() { }

    public static Result schedule(Job[] input) {
        if (input == null) {
            throw new IllegalArgumentException("jobs must not be null");
        }

        Job[] jobs = input.clone();
        Set<Integer> ids = new HashSet<>();
        for (Job job : jobs) {
            if (job == null || job.processing() < 0
                    || !ids.add(job.id())) {
                throw new IllegalArgumentException(
                    "non-null jobs, unique IDs and nonnegative times required"
                );
            }
        }

        Arrays.sort(jobs,
            Comparator.comparingLong(Job::deadline)
                .thenComparingInt(Job::id));

        return new Result(jobs, evaluate(jobs));
    }

    private static long evaluate(Job[] order) {
        if (order.length == 0) {
            return 0L; /* API convention: no jobs */
        }

        long completion = 0L;
        long maximum = Long.MIN_VALUE;
        for (Job job : order) {
            completion = Math.addExact(completion, job.processing());
            long lateness = Math.subtractExact(
                completion, job.deadline()
            );
            maximum = Math.max(maximum, lateness);
        }
        return maximum;
    }

    private static void swap(Job[] a, int i, int j) {
        Job temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    private static long bruteOptimal(Job[] jobs) {
        if (jobs.length == 0) {
            return 0L;
        }
        return enumerate(jobs.clone(), 0);
    }

    private static long enumerate(Job[] perm, int index) {
        if (index == perm.length) {
            return evaluate(perm);
        }
        long best = Long.MAX_VALUE;
        for (int j = index; j < perm.length; j++) {
            swap(perm, index, j);
            best = Math.min(best, enumerate(perm, index + 1));
            swap(perm, index, j);
        }
        return best;
    }

    private static int[] ids(Job[] order) {
        int[] ids = new int[order.length];
        for (int i = 0; i < order.length; i++) {
            ids[i] = order[i].id();
        }
        return ids;
    }

    private static void verify() {
        long[] dueOptions = {-1L, 1L, 3L};
        int checked = 0;
        for (int n = 0; n <= 4; n++) {
            int combinations = 1;
            for (int i = 0; i < n; i++) {
                combinations *= 6;
            }
            for (int code = 0; code < combinations; code++) {
                int remaining = code;
                Job[] instance = new Job[n];
                for (int i = 0; i < n; i++) {
                    int choice = remaining % 6;
                    remaining /= 6;
                    long processing = 1L + choice % 2;
                    long deadline = dueOptions[choice / 2];
                    instance[i] = new Job(i + 1, processing, deadline);
                }
                long edd = schedule(instance).maximumLateness();
                long optimal = bruteOptimal(instance);
                if (edd != optimal) {
                    throw new AssertionError(
                        "EDD mismatch on " + Arrays.toString(instance)
                    );
                }
                checked++;
            }
        }

        Job[] edges = {
            new Job(9, 0, -2),
            new Job(4, 3, 2),
            new Job(7, 0, 2)
        };
        if (schedule(edges).maximumLateness() != bruteOptimal(edges)) {
            throw new AssertionError("Zero-duration edge case failed");
        }
        if (!Arrays.equals(ids(schedule(new Job[] {
                new Job(8, 1, 10), new Job(3, 2, 10)
            }).order()), new int[] {3, 8})) {
            throw new AssertionError("Deadline tie order failed");
        }

        System.out.println("Verified " + checked + " small instances: PASS");
        System.out.println("Additional edge cases: PASS");
    }

    public static void main(String[] args) {
        Job[] jobs = {
            new Job(1, 4, 4),
            new Job(2, 1, 100),
            new Job(3, 3, 6),
            new Job(4, 2, 7)
        };

        Result edd = schedule(jobs);
        System.out.println("EDD IDs: " + Arrays.toString(ids(edd.order())));
        System.out.println("EDD maximum lateness: " + edd.maximumLateness());

        Job[] shortest = jobs.clone();
        Arrays.sort(shortest,
            Comparator.comparingLong(Job::processing)
                .thenComparingInt(Job::id));
        System.out.println("SPT maximum lateness: " + evaluate(shortest));

        Result early = schedule(new Job[] {
            new Job(9, 1, 10),
            new Job(3, 2, 10)
        });
        System.out.println("All early maximum lateness: "
                + early.maximumLateness());
        System.out.println("All early maximum tardiness: "
                + Math.max(0L, early.maximumLateness()));
        System.out.println("Empty maximum lateness: "
                + schedule(new Job[0]).maximumLateness());

        verify();
    }
}
~~~

Compile and run:

~~~bash
javac MaximumLatenessEDD.java
java MaximumLatenessEDD
~~~

Verified output:

~~~text
EDD IDs: [1, 3, 4, 2]
EDD maximum lateness: 2
SPT maximum lateness: 6
All early maximum lateness: -7
All early maximum tardiness: 0
Empty maximum lateness: 0
Verified 1555 small instances: PASS
Additional edge cases: PASS
~~~

In the first example, EDD returns IDs [1,3,4,2] with L_max=2; shortest-processing-time order on the same data has L_max=6. Two jobs both with deadline 10 give L_max=−7 yet T_max=0. An empty schedule returns the API value 0. The PASS lines come from the test suite described in the next section.

## 13. Self-Testing: Comparing Greedy Against Exhaustive Brute Force

For small n, we can generate **every permutation** of the jobs, compute L_max for each schedule, and take the minimum as an **oracle**. This is independent of the EDD rule: it does not assume deadline order is optimal, instead testing every ordering.

The `verify` suite in code chooses each job from 6 configurations:

- Duration p in {1,2}.
- Deadline d in {−1,1,3}.
- ID by index order to ensure unique job IDs.
- Job count n from 0 to 4.

Total number of test instances checked:

~~~text
Configurations per job = 2 × 3 = 6.
Instances for n=0..4 = 6^0 + 6^1 + 6^2 + 6^3 + 6^4
                     = 1 + 6 + 36 + 216 + 1296
                     = 1555.
~~~

For each case, the program takes L_max of the EDD schedule and compares it with the **minimum L_max across all permutations**, throwing an error on any mismatch. The self-check also tests a p=0 job, negative deadline, tied deadlines, and ID tie-breaking for deterministic results.

**Why not run brute force for large n?** The number of orderings is n!; n=10 alone has 3,628,800 permutations, growing extremely fast. The oracle serves only small-scale verification; the swap proof is what establishes EDD optimality across all valid inputs.

Good tests compare the **optimal objective value** rather than always demanding EDD match the exact ID order of a brute-force solution. When deadlines tie, multiple optimal schedules with different ID orders can exist.

## 14. Common Mistakes When Solving Maximum Lateness

1. **Confusing L_max with T_max.** If every job finishes early, L_max can be negative; do not replace negative values with 0 unless the problem asks for tardiness.
2. **Thinking EDD optimizes all schedule objectives.** EDD optimizes maximum lateness in the standard model, not total completion time, total tardiness, or number of late jobs.
3. **Confusing deadline and processing time.** EDD sorts by ascending d; SPT sorts by ascending p and can yield a larger L_max.
4. **Omitting release times.** With release times, a late-arriving job can make waiting or preemption crucial.
5. **Overlooking idle time.** In the standard model, idle time helps nothing; with release dates, idle time can be forced and even optimal.
6. **Swapping but forgetting later jobs.** You must explain that total p of the pair stays unchanged, so completion times of all later jobs remain unchanged.
7. **Proving only the worst post-swap job beats one pre-swap job.** Both **new lateness values** must be bounded by the max of the pre-swap pair.
8. **Losing job identity.** Sorting deadlines separately and returning IDs from original positions misaligns the schedule.
9. **Faulty comparator:** subtracting two `long` deadlines and casting to `int` can overflow and invert ordering; use `Long.compare` or `Comparator.comparingLong`.
10. **Summing durations in `int`.** Completion time can exceed `int` even when each p fits in `int`; use `long` and check overflow.
11. **Assuming any schedule allows preemption.** If preemption or multiple machines are permitted, the single-machine non-preemptive swap proof cannot be used directly.
12. **Mishandling empty arrays or ties.** Explicitly define n=0 output and tie-breaking for deterministic results.
13. **Counting brute-force cost into greedy.** Permutation enumeration belongs only to testing, not the production algorithm.
14. **Forgetting setup/precedence.** When swapping two jobs changes setup times or violates precedence, the constant-total-duration argument no longer suffices.

## 15. Edge-Case Test Table for an EDD Implementation

| Scenario | Sample input | Required behavior |
| --- | --- | --- |
| No jobs | [] | L_max=0 per API convention |
| Single job | p=3, d=5 | C=3, L_max=−2 |
| Two jobs inverted in deadline | (p=4,d=4), (p=1,d=100) | EDD runs deadline-4 job first, L_max=0 |
| Tied deadlines | ID 8 and 3, both d=10 | Program places ID 3 before ID 8 |
| Job with p=0 | (p=0,d=−2) | Completion unchanged yet L=2 |
| Negative deadline | (p=2,d=−1) | L=3, arithmetic remains valid |
| Negative duration | (p=−1,d=5) | IllegalArgumentException |
| Duplicate IDs | Two jobs sharing ID | IllegalArgumentException |
| Null element | Job[] containing null | IllegalArgumentException |
| Null array | input=null | IllegalArgumentException |
| Huge durations | Long sum exceeding MAX_VALUE | ArithmeticException via addExact |
| Entire schedule early | p=2, p=1, d both 10 | L_max=−7, T_max=0 |

Note: when all jobs in a test suite have large deadlines, checking only T_max may return 0 for many schedules that are suboptimal under L_max; testing **signed L_max** separately distinguishes them much better.

For duplicate IDs or null jobs, the goal of testing is not finding an optimal order, but verifying the program **cleanly rejects out-of-contract data**.

## 16. Distinguishing Other Scheduling Objectives

| Objective | Meaning | Typical rule in simple model |
| --- | --- | --- |
| **Min L_max** | Minimize max signed lateness | EDD, single machine, all jobs ready at 0 |
| **Min T_max** | Minimize max overdue amount | EDD also optimal in same model since T_max = max(0,L_max) |
| **Min total completion** | Minimize sum of completion times | SPT in single machine, all jobs ready at 0 |
| **Min total tardiness** | Minimize sum of max(0,C_i−d_i) | Do not assume EDD; harder problem |
| **Min late job count** | Minimize count of jobs with C_i > d_i | Do not assume EDD; requires different method |
| **Min makespan C_max** | Minimize finish time of whole schedule | Single machine, ready at 0, idle-free: every ordering has same total p |

Makespan example: four jobs with total p equal to 10 finish at t=10 in every idle-free schedule, even though L_max may vary wildly. This illustrates that an "optimal" strategy **only has meaning relative to the specified objective function**.

In practice, EDD is valuable for managing deadline priority, yet production scheduling may also demand fairness, resource allocation, reliability, setup times, customer tiers, and preemption policies. Those factors require re-modeling and re-proving/re-evaluating rather than relying on an algorithm's name.

## 17. Practice Exercises and Further Directions

**Exercise 1 — Swap proof:** given two adjacent jobs i then j with d_i > d_j. Rewrite the four lateness values before and after swapping, prove L'_i ≤ L_j and L'_j ≤ L_j, and explain why subsequent jobs retain the same completion times.

**Exercise 2 — Lateness vs. tardiness:** for three jobs with p=[2,3,1] and d=[10,20,30], compute L_max and T_max under EDD. Change deadlines so one job becomes late and observe the difference between the two metrics.

**Exercise 3 — Build an oracle:** write a recursive permutation routine for up to six jobs, compute L_max for each permutation, and cross-check EDD across 100 random cases with a fixed seed. Do not use EDD as the oracle for EDD itself.

**Exercise 4 — Release times:** build schedules for A(r=0,p=5,d=100), B(r=1,p=1,d=2), explaining why waiting one time unit achieves a lower L_max than running A immediately. Identify which step in the standard proof fails.

**Exercise 5 — Restoring details:** extend record `Job` to carry name and owner team; preserve IDs when sorting, and return a schedule containing start and completion times of each job. Compare results before and after adding an early-deadline job.

**Checklist before applying EDD:** Is there exactly one machine? Are all jobs ready at 0? Are there preemption, setup, or precedence requirements? Is the objective truly L_max or T_max? Do deadlines and processing times use the same unit? Does output need the ID ordering or only L_max? Can additions/subtractions overflow?

**Conclusion:** the EDD rule is simple to implement, yet its strength lies in the **exchange proof**. Whenever a pair of jobs appears out of deadline order, swapping two adjacent jobs never increases maximum lateness; repeating this yields a schedule sorted by non-decreasing deadline. That is the core mindset of greedy: **a local choice proved not to discard an optimal solution**, assembled into a global solution.
