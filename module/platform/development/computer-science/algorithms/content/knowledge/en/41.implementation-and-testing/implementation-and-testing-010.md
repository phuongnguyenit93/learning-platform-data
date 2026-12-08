# Checking Optimal Solutions Against Brute Force on Small Data

## Learning Objectives

In **Implementation and Testing**, having a good asymptotic complexity like O(n), O(n log n), or O(log n) **does not prove a program returns the right answer**. An optimized implementation can still suffer from off-by-one bugs, missed edge cases, wrong equality signs, invalid greedy rules, or broken handling of duplicates.

A highly effective verification technique is **checking an optimized solution against a slow but provably right brute-force solution on small inputs**. Workflow:

1. Write a simple solution prioritizing **easy correctness proofs** over speed.
2. Write the optimized solution using an independent approach.
3. Generate many inputs small enough for the brute-force solution to run.
4. Run both and **compare against the exact same specification**.
5. On mismatch, save the seed, input, and outputs; shrink the counterexample.
6. Diagnose the cause, fix the bug, and add that case to regression tests.

This method is also called **differential testing** when comparing independent implementations; when one implementation serves as the ground-truth checker on small inputs, it is commonly called a **brute-force oracle**.

By the end of this lesson, you will be able to:

- Clearly define the problem, input domain, and valid output criteria.
- Build an independent oracle by enumerating all small candidate solutions.
- Distinguish **optimal value**, **optimal witness**, and **tie-breaking rules**.
- Build both exhaustive small-input suites and seed-reproducible pseudo-random suites.
- Catch bugs by checking O(n) Kadane against O(n²) maximum subarray search.
- Verify greedy maximum non-overlapping interval selection against subset enumeration in O(2^n n²).
- Understand why thousands of passing random cases do not prove universal correctness.
- Shrink counterexamples and apply invariants, metamorphic testing, boundary checks, and regressions.
- Structure a **standalone Java 17+ program** with compile/run commands, stdout, and explained edge cases.

---

## 1. Why Do We Need an Oracle When We Already Have an Optimal Algorithm?

Suppose you are solving:

> Given a nonempty integer array, find the maximum sum of a nonempty contiguous subarray.

**Kadane's algorithm** solves this in O(n) time. Yet running fast does not guarantee running right.

Common bugs:

- Initializing result to 0, breaking **all-negative** inputs.
- Allowing empty subarrays when the problem requires nonempty ones.
- Comparing `>` instead of `>=`, altering tie-breaking when multiple solutions share the best sum.
- Using `int` for sums that can overflow `int`.
- Updating the start index after computing the candidate, shifting bounds by 1.
- Optimizing the sum accurately while outputting the wrong subarray indices.

For small n, we can **enumerate every subarray [l,r]** and pick the maximum. Though slower, its logic is transparent:

> Every nonempty contiguous subarray corresponds uniquely to a pair l,r with 0≤l≤r<n. Enumerating all pairs and keeping the best cannot miss the optimum.

That is an oracle.

### 1.1. "Slow but Right" Does Not Mean "Any Slow Code Is Right"

A trustworthy oracle must have:

1. Clear input and output specifications.
2. No missed valid candidates.
3. No accepted invalid candidates.
4. Exact scoring of every candidate.
5. Comparison rules matching the specification.
6. Minimal micro-optimizations or error-prone tricks.
7. No copied bugs from the optimized solution.

Many testing failures stem from **bugs inside the oracle itself** or both implementations sharing a buggy index helper.

### 1.2. Correctness and Performance Are Separate Questions

At n=8, brute force runs instantaneously; at n=100,000, it is impractical. Never run exponential or quadratic oracles on huge production inputs.

- **The oracle** serves small inputs, prioritizing transparency and independence.
- **The optimized algorithm** serves large inputs, prioritizing efficiency while staying correct.
- **Benchmarks** measure time and memory separately rather than substituting for correctness testing.

---

## 2. Designing the Comparison Before Writing Code

The workflow looks like:

```text
               +----------------------+
               | Generated small input|
               +-----------+----------+
                           |
                +----------+----------+
                |                     |
                v                     v
       +----------------+   +--------------------+
       | Brute oracle   |   | Optimized solution |
       +-------+--------+   +----------+---------+
               |                       |
               v                       v
       +---------------+       +---------------+
       | Expected      |       | Actual        |
       +-------+-------+       +-------+-------+
               |                       |
               +-----------+-----------+
                           |
                    Compare per
                   spec / tie-break
                           |
                +----------+-----------+
                |                      |
              Match                 Mismatch
                |                      |
            Case PASS        Print seed, input, outputs
                                       |
                                Shrink counterexample
                                       |
                                 Fix & regression
```

### 2.1. Inputs

Specify upfront:

- Can n equal 0?
- 0-based or 1-based indexing?
- Closed [l,r] or half-open [l,r) intervals?
- Can elements be negative, 0, or duplicated?
- Are there overflow constraints?
- Does the problem ask for **the optimal value** or **an optimal configuration**?
- When multiple optima exist, which must be chosen?

If two algorithms target **two different specifications**, differing outputs are not necessarily a bug.

### 2.2. Outputs

Three comparison levels:

| Level | Example | What to Compare |
| --- | --- | --- |
| Boolean | Does a qualifying subset exist? | true/false |
| Optimal value | Maximum sum / maximum interval count | Numeric value |
| Specific witness | Subarray bounds, list of intervals | Value + feasibility + tie-break rule |

Two interval selections may pick different items yet achieve the **exact same optimal count**. Unless the problem specifies a deterministic tie-break rule, comparing raw lists directly is a broken test.

Conversely, if the problem requires the optimal subarray with smallest left index then smallest right index, comparing only the sum is **insufficient**.

### 2.3. Comparing Outputs Semantically

- For **sets**, normalize and compare membership rather than print order when order is irrelevant.
- For **graphs**, when any shortest path is allowed, verify valid edges, start/end vertices, and length; two shortest paths can differ.
- For **floating-point** numbers, apply justified absolute/relative tolerances rather than bit equality unless bitwise reproducibility is specified.
- For **optimization problems**, verify both **feasibility of the witness** and **optimality of its objective score**.

---

## 3. Main Example 1: Maximum Contiguous Subarray Sum

### 3.1. Full Specification

Input: signed integer array `a[0..n-1]`, `n≥1`.

Find a **nonempty**, contiguous subarray, written closed `[l,r]`, maximizing:

\[
\boxed{
sum(l,r)=\sum_{i=l}^{r}a[i]
}
\]

To make the result unique under ties, require:

1. Prefer **larger sum**.
2. On equal sum, prefer **smaller l**.
3. On equal l as well, prefer **smaller r**.

This is lexicographical ordering on:

\[
(-sum,l,r).
\]

**Do not** prefer shorter lengths, and **do not** allow empty subarrays.

### 3.2. Example

```text
Index:  0  1   2  3   4  5  6   7  8
a:     -2  1  -3  4  -1  2  1  -5  4
```

Subarray [3,6]:

\[
4+(-1)+2+1=\boxed6.
\]

That is the maximum sum under the spec.

Result:

```text
sum=6
left=3
right=6
```

### 3.3. O(n²) Brute Force with Running Sums

Enumerate every left endpoint l; for each l, extend right endpoint r:

```text
best = none

for l = 0..n-1:
    running = 0

    for r = l..n-1:
        running += a[r]

        if (running,l,r) beats best:
            best = (running,l,r)

return best
```

Key independence: the oracle **relies on neither minimum prefix nor Kadane**. It evaluates every subarray directly, updating the running sum as r advances.

### 3.4. Why Is Enumeration Correct?

Each valid subarray corresponds to one pair (l,r) satisfying:

\[
0\le l\le r<n.
\]

The number of pairs is:

\[
1+2+\cdots+n=\boxed{\frac{n(n+1)}2}.
\]

The nested `l`/`r` loops visit every pair once. Inside the inner loop, `running` equals the sum from `a[l]` to `a[r]` by loop invariant. Updating `best` strictly per tie-break order yields the exact optimum and tie-breaker at the end.

### 3.5. Complexity

- O(n²) pairs (l,r).
- Extending r adds one element.
- Time: **O(n²)**.
- Auxiliary memory: O(1) beyond output.

Rescanning from l to r inside each pair would take O(n³). That would still be valid brute force at tiny n, while O(n²) is both cleaner and faster.

**Brute force does not need to be the slowest imaginable algorithm; it must be transparent and clearly right.**

---

## 4. Optimized Solution via Minimum Prefix Sum

Maximum subarray sum can be found in O(n) time by maintaining **the minimum prefix sum seen so far**.

Define:

\[
P[0]=0,\qquad P[i+1]=P[i]+a[i].
\]

Sum of [l,r]:

\[
\boxed{sum(l,r)=P[r+1]-P[l].}
\]

For fixed r, maximizing the sum requires choosing:

\[
\boxed{P[l]=\min_{0\le l\le r}P[l].}
\]

Scanning left to right:

- `prefix`: P[r+1] of the read prefix.
- `minPrefix`: smallest value among `P[0..r]`.
- `minIndex`: earliest index attaining `minPrefix`.
- Current candidate:
  \[
  (prefix-minPrefix,\ minIndex,\ r).
  \]
- Update `best` if the candidate is better.
- Only afterward consider whether the new prefix becomes `minPrefix` for future steps.

### 4.1. Why Update `minPrefix` **After** Evaluating the Candidate?

The subarray must be **nonempty**: if left is l and right is r, then:

\[
l\le r.
\]

`P[r+1]` must never subtract itself to form an empty `[r+1,r]` subarray. Thus at step r, `minPrefix` comes strictly from `P[0..r]`, and only afterward does `P[r+1]` enter the candidate prefix pool for subsequent steps.

Order:

```text
prefix += a[r]
candidate = prefix - minPrefix
compare candidate with best

if prefix < minPrefix:
    minPrefix = prefix
    minIndex = r + 1
```

is exact.

### 4.2. Why Not Update `minIndex` When `prefix == minPrefix`?

By the tie-break rule, smaller `l` wins. If two distinct prefix indices share the **same minimum value**, both produce the same sum, while the smaller index gives a smaller `l`. Therefore:

```java
if (prefix < minPrefix) { ... }
```

and **never** `<=`.

Changing `<` to `<=` picks a larger left index on ties, violating the tie-break contract.

### 4.3. Scan Loop Invariant

Right before processing element r:

1. `prefix=P[r]`.
2. `minPrefix=min(P[0],...,P[r])`.
3. `minIndex` is the smallest index achieving `minPrefix`.
4. `best` is the optimal subarray among all subarrays ending at ≤r−1.

After adding `a[r]`, the best subarray ending at r is formed using `minPrefix`. Comparing against `best` and then updating `minPrefix` for r+1 preserves the invariant.

Hence when r=n−1 finishes, `best` is the optimal subarray across the entire array per spec.

### 4.4. Complexity

- One `for` loop across n elements.
- O(1) additions, subtractions, and comparisons per step.
- Time **O(n)**, auxiliary memory **O(1)**.

This prefix-min formulation captures Kadane's idea while tracking exact boundaries with minimal state.

### 4.5. Boundary Cases

**All negative:**

```text
a = [-4,-1,-7]
best = -1, range=[1,1]
```

Initializing `best=0` and implicitly allowing empty subarrays fails here.

**All zeros:**

```text
a = [0,0,0]
best = 0, range=[0,0]
```

Other subarrays also sum to 0, yet tie-breaking selects l=0 and then smallest r, i.e., r=0.

**Multiple subarrays sharing best sum:**

```text
a = [2,-2,2]
best = 2, range=[0,0]
```

Subarrays [0,2] and [2,2] also sum to 2, yet tie-breaking prefers [0,0].

**Single element:**

```text
a = [-7]
best = -7, range=[0,0]
```

**Empty array:** invalid under this problem's specification, so reject explicitly instead of returning an empty subarray or fake negative indices.

---

## 5. Comparing Two Algorithms: What Is Truly Independent?

For maximum subarray:

| Factor | Oracle | Optimized Solution |
| --- | --- | --- |
| Search strategy | All pairs (l,r) | Single right-endpoint scan |
| Computation | Direct sum from l extending r | Prefix sum minus minimum prefix |
| Candidates evaluated | n(n+1)/2 | One optimal candidate per r |
| Time | O(n²) | O(n) |
| Auxiliary space | O(1) | O(1) |
| Role | Expected ground truth | Subject under test |

Both algorithms enforce **the exact same tie-break specification**, without copying each other's search mechanics. In the Java code at the end, the oracle writes its comparison logic directly to avoid sharing the fast solution's helper method.

### 5.1. What Shared Risks Still Need Checking?

Both use `long` and assume no overflow. If inputs exceed `long`, both can fail or wrap identically. Thus:

- Define clear numeric-range contracts.
- Use `Math.addExact`/`Math.subtractExact` to catch overflow where needed.
- Add a `BigInteger` mathematical oracle for huge boundary values if required.
- Never treat agreement between two `long` solutions as proof against overflow.

### 5.2. Separating Logic Bugs from Output Printing

If the oracle returns sum 6 and fast returns sum 6 with different indices, two main explanations exist:

- The spec asks only for the sum: both answers are valid.
- The spec mandates the tie-break rule above: one or both implementations have a tie-break bug.

Therefore tests should compare **the exact output semantics specified**.

---

## 6. Exhaustive Testing Over a Small Domain

Beyond random generation, we can **enumerate every small array**.

Pick:

\[
n\in\{1,2,3,4,5,6\},
\]

with each element from:

\[
a[i]\in\{-2,-1,0,1,2\}.
\]

For fixed n, array count is:

\[
5^n.
\]

Total arrays for n=1..6:

\[
5+25+125+625+3125+15625=\boxed{19530}.
\]

Each array decodes from an integer `code` in `[0,5^n)` by reading base-5 digits and subtracting 2, giving a bijection between codes and arrays.

### 6.1. Value of Full Enumeration

Every combination in **the chosen small domain** is checked, including:

- All negative.
- All zeros.
- Multiple subarrays tying for best sum.
- Heavy duplicates.
- Optimal subarrays at the start, middle, or end.
- Alternating signs.
- Long subarrays and singletons.

Passing all 19,530 cases gives strong evidence **within that domain**, without proving arbitrary n or values near `Long.MAX_VALUE`.

### 6.2. Test Structure

```text
for n = 1..6:
    for code = 0 .. 5^n-1:
        a = decodeBase5(code, n) - 2

        expected = bruteMaxSubarray(a)
        actual = fastMaxSubarray(a)

        assert actual == expected
```

On mismatch, log:

- Value of n.
- Exact array.
- Expected.
- Actual.
- Active tie-break rule.

---

## 7. Reproducible Random Testing

Full enumeration is practical only for tiny n and value domains. To cover broader combinations, generate pseudo-random inputs with a **fixed seed**.

Example:

```java
SplittableRandom random =
        new SplittableRandom(20261110L);
```

Each iteration:

1. Pick n from 1 to 12.
2. Draw n elements in `[−20,20]`.
3. Run O(n²) oracle.
4. Run O(n) algorithm.
5. Compare sum and both indices.
6. On mismatch, print seed, iteration, array, expected, and actual; halt.

The final program runs **10,000 random cases** for max-subarray and **2,500 random cases** for interval scheduling.

### 7.1. Why Save Both Seed and Input?

A bug report saying only "failed at test 237" fails when:

- The generator changes.
- Earlier RNG draws shifted.
- Data was seeded from wall-clock time.
- Input boundary conditions were unrecorded.

Log:

```text
seed=20261110
trial=237
input=[...]
expected=...
actual=...
```

This lets anyone replay the exact failing input.

### 7.2. Fixed Seeds Do Not Replace Saving Concrete Inputs

Generator code itself evolves. When a real bug appears, saving the **standalone failing input** alongside the seed is safer than keeping the seed alone.

### 7.3. Fixed Seed vs. Multiple Seeds

In CI, a fixed seed keeps regression suites deterministic. For deeper bug hunting, run rotating seeds and archive any failing seed.

Practical workflow:

- Fast fixed-seed suite on every commit.
- Multi-seed exploration in deeper scheduled jobs.
- Archive minimized failing inputs into permanent regression tests.

---

## 8. Main Example 2: Maximum Non-Overlapping Intervals

Given n **half-open** intervals:

\[
[start_i,end_i),
\]

with:

\[
\boxed{start_i<end_i}.
\]

Two intervals `[s1,e1)` and `[s2,e2)` are disjoint iff:

\[
\boxed{e_1\le s_2\quad\text{or}\quad e_2\le s_1}.
\]

**Important:** if one interval ends at t and the next starts at t, they are **compatible** in the half-open model. Under closed `[l,r]` intervals, that condition differs.

Goal: select the **maximum number of intervals** such that every chosen pair is disjoint.

### 8.1. Optimal Greedy Solution

Sort intervals by:

1. Ascending `end`.
2. On equal `end`, ascending `start` for deterministic output order.

Scan:

```text
lastEnd = -infinity
chosen = []

for interval in sortedByEnd:
    if interval.start >= lastEnd:
        chosen.add(interval)
        lastEnd = interval.end

return chosen
```

Complexity: O(n log n) for sorting; O(n) for the scan.

### 8.2. Exchange Argument Proof

Let g be an interval with the earliest end time. Take any optimal solution O whose earliest-ending interval is o.

Since:

\[
end(g)\le end(o),
\]

we can swap g for o while every remaining interval in O still starts no earlier than `end(o)`, hence no earlier than `end(g)`. Total count stays unchanged.

Thus an optimal solution starting with g exists. After picking g, the subproblem reduces to choosing maximally among intervals starting at or after `end(g)`. By induction, greedy is optimal.

**Crucial condition:** this maximizes **interval count**. When intervals carry varying weights and the goal is **maximum total weight**, earliest-finish greedy fails; weighted interval scheduling typically uses dynamic programming.

### 8.3. Independent Subset Brute Force

For small n, represent each subset as a bitmask:

\[
mask\in[0,2^n).
\]

For each mask:

1. Count 1-bits = number of selected intervals.
2. If count cannot exceed current `best`, skip.
3. Check **every pair** of selected intervals:
   \[
   end_i\le start_j
   \quad\lor\quad
   end_j\le start_i.
   \]
4. If all pairs are disjoint, the mask is feasible.
5. Update maximum count.

The oracle **neither sorts by end time nor uses greedy arguments**, keeping it clearly independent of greedy.

### 8.4. Cost

- `2^n` subsets.
- Checking a subset can inspect O(n²) pairs.
- Oracle time:
  \[
  \boxed{O(2^n n^2)}.
  \]
- Auxiliary memory: O(1) when testing masks in-place without materializing subsets.

The example caps n≤20 so subset count and bit shifts stay within `1<<n`. Even at n=20, masks total 1,048,576 and run slowly; random tests use n≤10 (at most 1,024 masks per test).

### 8.5. Interval Scheduling Example

```text
[1,4)
[3,5)
[0,6)
[5,7)
[8,9)
[5,9)
```

Greedy by earliest end can choose:

```text
[1,4), [5,7), [8,9)
```

Count:

\[
\boxed3.
\]

Subset brute force also yields optimum 3.

### 8.6. Why Can "Earliest Start" Fail?

Consider:

```text
[0,10)
[1,2)
[2,3)
[3,4)
```

Choosing earliest start `[0,10)` allows only **1** interval.

Earliest-finish greedy chooses:

```text
[1,2), [2,3), [3,4)
```

achieving **3** intervals, matching the oracle optimum.

A tiny n=4 counterexample exposes a flawed greedy rule **before writing a line of production code**.

### 8.7. Compare Count or List?

An input can admit multiple valid schedules of the same maximum size. If the specification asks only for **count**, then:

```text
greedyCount == bruteBestCount
```

is the exact check.

If the specification asks for the schedule list itself:

- Verify every selected interval exists in the input.
- Verify no element is picked more times than it appears.
- Verify all selected pairs are disjoint.
- Verify count equals the oracle optimum.
- Require exact list equality only if the spec defines a unique list tie-break.

Never reject a valid optimal witness merely because it differs in order or selection from another optimal schedule.

---

## 9. Checking Optimal Value Does Not Replace Checking the Witness

Suppose an algorithm returns:

```text
value=3
chosen=[I0,I1,I2]
```

The oracle returns optimum=3. That is **not enough** if `chosen` contains two overlapping intervals. An algorithm can print the right count alongside an invalid schedule.

Check both:

\[
\operatorname{feasible}(chosen)=true,
\]

\[
|chosen|=\operatorname{optimum}.
\]

The same principle applies widely:

- Shortest path: path must use real edges with matching total weight.
- 0/1 knapsack: total weight within capacity, total value equals optimum.
- Matching: no shared vertices across edges, cardinality equals maximum.
- Spanning tree: must be acyclic, span all vertices, and achieve minimum weight.
- Graph coloring: adjacent vertices have distinct colors, color count meets spec.

**Matching the optimal score does not prove the returned witness is feasible.**

---

## 10. Verifying Greedy, DP, and Data Structures

Brute force is a **specification-based** oracle, applicable across many algorithm families.

### 10.1. Greedy

Examples: interval scheduling, non-canonical coin change, constrained scheduling.

The oracle explores candidates and scores the objective, making it ideal for finding **counterexamples that break greedy hypotheses**.

**Note:** greedy does not work for all problems; prove the greedy-choice property before optimizing.

### 10.2. Dynamic Programming

Examples: subset sum, 0/1 knapsack, LCS, small TSP.

Oracles:

- Enumerate subsets for subset sum/knapsack.
- Enumerate permutations for small TSP.
- Enumerate subsequences for LCS.

DP must match the optimal value.

If a DP table omits a state dimension or updates in the wrong direction, small brute-force tests catch it quickly.

### 10.3. Data Structures

Examples: Fenwick trees, lazy segment trees, heaps, Union-Find:

- The oracle is typically a **direct array or list**.
- Generate random sequences of updates and queries.
- At each query, verify answers match at that exact moment.
- Check structural invariants after updates.

Avoid sharing complex index-update helpers between the oracle and data structure to preserve independence.

### 10.4. Graph Algorithms

For small n:

- BFS shortest paths vs. simple-path enumeration or Bellman–Ford under valid weights.
- Kruskal/Prim MST vs. enumerating (n−1)-edge subsets that are connected and acyclic.
- Bipartite matching vs. testing all vertex-disjoint edge subsets.
- Small max-flow vs. enumerating s–t cuts and verifying max-flow/min-cut.

Keep edge weights, directionality, multi-edges, and disconnected cases consistent. Exponential oracles are expensive, so keep n genuinely small.

---

## 11. Test Generators: Small Yet Diverse

A good generator does not simply sample "uniform random" and hope bugs appear.

### 11.1. Size Distribution

Draw n from:

```text
0, 1, 2, 3, ... 12
```

or allocate frequencies:

- Many n=0,1,2 cases to hit boundary logic.
- Many n=3..10 cases to create structural interactions.
- Some n=11..15 cases if the oracle remains fast.

For nonempty max-subarray (`n≥1`), test n=0 explicitly for **rejection**, not as a solution-returning case.

### 11.2. Value Distribution

Do not generate only positive integers. Include:

- Negative numbers.
- 0.
- Heavy duplicates.
- Ascending/descending runs.
- All-same-sign arrays.
- Alternating signs.
- Domain boundary extremes.
- Multiple tying optimal subarrays.

For subarray sums, tiny inputs like `[-1]`, `[0,0,0]`, `[2,-2,2]` catch bugs faster than long random arrays.

### 11.3. Structural Patterns

For interval scheduling:

- Intervals sharing `end`.
- Intervals sharing `start`.
- Boundary-touching intervals: `endA=startB`.
- Nested intervals.
- Identical intervals.
- Negative `start` times.
- Empty interval set.
- Single interval.
- Completely disjoint intervals.
- One long interval covering many short intervals.

### 11.4. Generating Valid Inputs Upfront

If the spec requires `start<end`, generate:

```java
int start = random.nextInt(-5, 15);
int end = start + random.nextInt(1, 8);
```

This guarantees `end>start` without post-hoc repairs. Keep invalid-input rejection in dedicated negative tests.

---

## 12. Shrinking: Minimizing Counterexamples

When a 100-element input mismatches, reading the whole array obscures the bug. **Shrinking** searches for a smaller input that **still reproduces the mismatch**.

Example:

```text
Failing input:
[4,-2,0,0,-3,5,-1,7,-8,2,...]
```

Steps:

1. Drop the first half and check if the mismatch persists.
2. If so, keep the smaller half; otherwise try dropping the second half.
3. Continue deleting smaller slices or single elements.
4. Shrink value magnitudes toward 0, ±1.
5. Repeat until no allowed reduction preserves the failure.

### 12.1. Delta Debugging

A general method is **ddmin**: partition input into chunks, try deleting each chunk or keeping only one chunk, increasing granularity as needed.

The goal is a **minimal counterexample under the tried reductions**, not necessarily the globally smallest possible input.

### 12.2. Shrinking Must Preserve Input Validity

If shrinking an interval creates `start>=end`, the input violates the specification and any mismatch loses meaning for the original problem. Constrain the shrinker:

- Do not create empty ranges when forbidden.
- Do not break required ordering or vertex counts.
- Do not produce out-of-range indices.
- Do not alter query definitions.
- Do not strip mandatory input components.

### 12.3. Preserve the Exact Failure Criterion

If the bug is wrong **tie-break indices**, the shrinker must keep comparing `(sum,left,right)` rather than `sum` alone. Comparing only the objective score can let the tie-break bug vanish during shrinking.

### 12.4. Once a Minimal Case Is Found

Convert it into a regression test with clear expected outputs. Example:

```text
a=[0,0]
expected: sum=0,left=0,right=0
```

If the algorithm picks [1,1], the bug clearly lies in tie-breaking rather than the sum.

---

## 13. Metamorphic Testing When Oracles Are Unavailable

A **metamorphic relation** connects an original input and a transformed input via required output relationships, useful when exact answers on large inputs are unavailable.

### 13.1. Max-Subarray: Positive Scaling

Multiplying every element by a constant `c>0` without overflow scales all subarray sums by `c` while preserving sum ordering. Thus:

- The optimal subarray under tie-breaking keeps the exact same indices.
- The optimal sum scales by `c`.

Example:

```text
a=[-2,3,-1,2]
b=3*a=[-6,9,-3,6]
```

If `a` answers `(sum=4,[1,3])`, `b` must answer `(sum=12,[1,3])`.

**Never generalize to c=0 or negative c.** At c=0, every subarray sums to 0 and tie-breaking shifts; at c<0, maximization inverts.

### 13.2. Scheduling: Time Translation

Adding the same constant k to every `start` and `end` without `int` overflow preserves every overlap/disjoint relationship. Hence the optimal interval count **stays unchanged**.

### 13.3. Scheduling: Input Permutation

When only maximum count is required, **reversing or shuffling the input list** preserves the optimum. However, specific returned witnesses can change if multiple optima exist and tie-breaking depends on input order.

### 13.4. Scheduling: Adding an Interval

Adding a new interval cannot **decrease** the maximum count: every previously valid schedule remains valid in the larger set.

If the optimum drops after adding an interval, a bug exists (or the specification/domain changed silently).

### 13.5. Limits of Metamorphic Testing

A buggy algorithm can still satisfy many metamorphic relations. Metamorphic tests are a **complementary layer**, not a substitute for oracles and proofs.

---

## 14. Common Oracle Pitfalls

### 14.1. Shared Buggy Logic Across Both Solutions

If both fast and brute call a buggy `calcScore` helper, both return the same wrong answer and "PASS."

Minimize shared core logic:

- Let the oracle score directly.
- Keep the fast solution's structures independent.
- Include handwritten expected results for anchor cases.
- Add independent property checks.

### 14.2. Incomplete Brute Force

Looping `r<n-1` drops subarrays ending at `n−1`. Starting subset masks at `1` omits the empty set when empty schedules are valid.

In interval scheduling, the empty set must be valid with score 0.

### 14.3. Wrong Half-Open Boundary

Intervals `[1,2)` and `[2,3)` are **disjoint**. If an oracle checks `end<start` instead of `end<=start`, the oracle itself is buggy.

### 14.4. Mismatched Tie-Breaking

If the spec asks for smallest `l` then smallest `r`, while the oracle prefers shortest length, mismatches reflect **two conflicting specs**.

### 14.5. Integer Overflow

If both fast and brute sum n terms in `int`, both can overflow identically and still agree.

The Java code uses `long` with `Math.addExact`/`Math.subtractExact` to catch overflow; oracles share numeric limits too. For inputs exceeding `long`, use `BigInteger` for exact checks.

### 14.6. Generating Only Easy Data

Generating only positives misses all-negative max-subarray bugs. Generating only non-touching intervals misses `<` vs. `<=` bugs.

### 14.7. Stopping Too Early

Seeing 100 cases pass is not a proof. Build layered tests and report coverage scope honestly.

---

## 15. Java 17+: Two Problems, Two Oracles, Reproducible Tests

Standalone file: **`BruteForceDifferentialDemo.java`**.

The program provides:

- `Best`: subarray result `(sum,left,right)`, nonempty, explicit tie-breaking.
- `fastMaxSubarray`: O(n) prefix-min, keeping earliest `l` on minimum prefix ties.
- `bruteMaxSubarray`: O(n²) nested `l`/`r` loops, independent of prefix-min.
- `Interval`: half-open interval enforcing `start<end`.
- `greedySchedule`: O(n log n) sort by finish time.
- `bruteIntervalCount`: enumerates all subsets and checks all pairs; capped at n≤20.
- `exhaustiveMaxTests`: checks all **19,530 arrays** of n=1..6 over −2..2.
- `randomMaxTests`: **10,000 arrays** generated with fixed-seed `SplittableRandom`.
- `randomIntervalTests`: **2,500 interval sets** with n=0..10, including duplicates, negatives, and touching boundaries.
- Checks for all-negative, tie-breaks, empty intervals, and out-of-domain input rejection.

**This is a correctness test harness**, not a performance benchmark comparing fast vs. brute runtime. Never run the exponential scheduling oracle on large inputs.

### 15.1. Full Source Code

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.SplittableRandom;

public final class BruteForceDifferentialDemo {

    private static final long SEED = 20261110L;

    public record Best(long sum, int left, int right) {
    }

    // [start,end), end point excluded.
    public record Interval(int start, int end) {
        public Interval {
            if (start >= end) {
                throw new IllegalArgumentException(
                        "Expected start < end");
            }
        }
    }

    private static void requireNonempty(long[] a) {
        if (a == null || a.length == 0) {
            throw new IllegalArgumentException(
                    "Max-subarray input must be nonempty");
        }
    }

    // Tie rule: larger sum; then smaller left; then smaller right.
    private static boolean better(Best c, Best b) {
        return b == null
                || c.sum() > b.sum()
                || (c.sum() == b.sum()
                    && (c.left() < b.left()
                        || (c.left() == b.left()
                            && c.right() < b.right())));
    }

    // O(n) time, O(1) auxiliary memory.
    public static Best fastMaxSubarray(long[] a) {
        requireNonempty(a);

        long prefix = 0L;
        long minPrefix = 0L;
        int minIndex = 0;
        Best best = null;

        for (int r = 0; r < a.length; r++) {
            prefix = Math.addExact(prefix, a[r]);

            Best candidate = new Best(
                    Math.subtractExact(prefix, minPrefix),
                    minIndex, r);

            if (better(candidate, best)) {
                best = candidate;
            }

            // Only add P[r+1] AFTER evaluating ending at r.
            // Use <, not <=, to preserve earliest min index.
            if (prefix < minPrefix) {
                minPrefix = prefix;
                minIndex = r + 1;
            }
        }

        return best;
    }

    // Independent O(n^2) oracle: enumerate every [l,r].
    // Comparison intentionally written directly, not via better().
    public static Best bruteMaxSubarray(long[] a) {
        requireNonempty(a);

        Best best = null;

        for (int l = 0; l < a.length; l++) {
            long running = 0L;

            for (int r = l; r < a.length; r++) {
                running = Math.addExact(running, a[r]);

                if (best == null
                        || running > best.sum()
                        || (running == best.sum()
                            && (l < best.left()
                                || (l == best.left()
                                    && r < best.right())))) {

                    best = new Best(running, l, r);
                }
            }
        }

        return best;
    }

    private static void validateIntervals(Interval[] a) {
        if (a == null) {
            throw new IllegalArgumentException(
                    "Intervals must not be null");
        }

        for (Interval x : a) {
            if (x == null) {
                throw new IllegalArgumentException(
                        "Null interval");
            }
        }
    }

    // O(n log n) greedy algorithm for maximum cardinality.
    public static List<Interval> greedySchedule(
            Interval[] intervals) {

        validateIntervals(intervals);

        Interval[] sorted = intervals.clone();

        Arrays.sort(sorted,
                Comparator.comparingInt(Interval::end)
                        .thenComparingInt(Interval::start));

        List<Interval> chosen = new ArrayList<>();
        int lastEnd = Integer.MIN_VALUE;

        for (Interval x : sorted) {
            if (x.start() >= lastEnd) {
                chosen.add(x);
                lastEnd = x.end();
            }
        }

        return chosen;
    }

    // Independent oracle, up to 20 intervals:
    // enumerate all masks and check ALL selected pairs.
    public static int bruteIntervalCount(Interval[] a) {
        validateIntervals(a);

        if (a.length > 20) {
            throw new IllegalArgumentException(
                    "Brute oracle accepts at most 20 intervals");
        }

        int best = 0;
        int limit = 1 << a.length;

        for (int mask = 0; mask < limit; mask++) {
            int count = Integer.bitCount(mask);

            if (count <= best) {
                continue;
            }

            boolean feasible = true;

            for (int i = 0; i < a.length && feasible; i++) {
                if ((mask & (1 << i)) == 0) {
                    continue;
                }

                for (int j = i + 1; j < a.length; j++) {
                    if ((mask & (1 << j)) == 0) {
                        continue;
                    }

                    Interval x = a[i];
                    Interval y = a[j];

                    boolean disjoint =
                            x.end() <= y.start()
                            || y.end() <= x.start();

                    if (!disjoint) {
                        feasible = false;
                        break;
                    }
                }
            }

            if (feasible) {
                best = count;
            }
        }

        return best;
    }

    private static void verifyMax(long[] a, String context) {
        Best expected = bruteMaxSubarray(a);
        Best actual = fastMaxSubarray(a);

        if (!expected.equals(actual)) {
            throw new AssertionError(
                    context + " input=" + Arrays.toString(a)
                    + " expected=" + expected
                    + " actual=" + actual);
        }
    }

    private static void verifyIntervals(
            Interval[] a, String context) {

        int expected = bruteIntervalCount(a);
        List<Interval> actual = greedySchedule(a);

        // Verify the witness as well as its cardinality.
        for (int i = 0; i < actual.size(); i++) {
            for (int j = i + 1; j < actual.size(); j++) {
                Interval x = actual.get(i);
                Interval y = actual.get(j);

                if (!(x.end() <= y.start()
                        || y.end() <= x.start())) {
                    throw new AssertionError(
                            context + ": overlapping witness "
                            + actual);
                }
            }
        }

        if (expected != actual.size()) {
            throw new AssertionError(
                    context + " input=" + Arrays.toString(a)
                    + " expectedCount=" + expected
                    + " actualCount=" + actual.size()
                    + " chosen=" + actual);
        }
    }

    // All n=1..6 arrays over {-2,-1,0,1,2}.
    private static long exhaustiveMaxTests() {
        long checked = 0L;

        for (int n = 1; n <= 6; n++) {
            long combinations = 1L;

            for (int i = 0; i < n; i++) {
                combinations *= 5L;
            }

            for (long code = 0; code < combinations; code++) {
                long[] a = new long[n];
                long remainder = code;

                for (int i = 0; i < n; i++) {
                    a[i] = (remainder % 5L) - 2L;
                    remainder /= 5L;
                }

                verifyMax(a,
                        "exhaustive n=" + n + " code=" + code);
                checked++;
            }
        }

        return checked;
    }

    private static long randomMaxTests(
            SplittableRandom rng, int trials) {

        for (int trial = 0; trial < trials; trial++) {
            int n = rng.nextInt(1, 13);
            long[] a = new long[n];

            for (int i = 0; i < n; i++) {
                a[i] = rng.nextInt(-20, 21);
            }

            verifyMax(a,
                    "seed=" + SEED + " arrayTrial=" + trial);
        }

        return trials;
    }

    private static long randomIntervalTests(
            SplittableRandom rng, int trials) {

        for (int trial = 0; trial < trials; trial++) {
            int n = rng.nextInt(0, 11);
            Interval[] a = new Interval[n];

            for (int i = 0; i < n; i++) {
                int start = rng.nextInt(-5, 15);
                int end = start + rng.nextInt(1, 8);
                a[i] = new Interval(start, end);
            }

            verifyIntervals(a,
                    "seed=" + SEED + " intervalTrial=" + trial);
        }

        return trials;
    }

    private static String describe(Best best) {
        return "sum=" + best.sum()
                + " range=[" + best.left()
                + "," + best.right() + "]";
    }

    public static void main(String[] args) {
        long[] sample =
                {-2, 1, -3, 4, -1, 2, 1, -5, 4};

        System.out.println(
                "Max sample fast: "
                + describe(fastMaxSubarray(sample)));

        System.out.println(
                "Max sample brute: "
                + describe(bruteMaxSubarray(sample)));

        System.out.println(
                "All negative: "
                + describe(fastMaxSubarray(
                        new long[] {-4, -1, -7})));

        System.out.println(
                "Tie rule: "
                + describe(fastMaxSubarray(
                        new long[] {0, 0, 0})));

        Interval[] sampleIntervals = {
                new Interval(1, 4),
                new Interval(3, 5),
                new Interval(0, 6),
                new Interval(5, 7),
                new Interval(8, 9),
                new Interval(5, 9)
        };

        System.out.println(
                "Intervals greedy/brute: "
                + greedySchedule(sampleIntervals).size()
                + "/"
                + bruteIntervalCount(sampleIntervals));

        Interval[] badEarliestStart = {
                new Interval(0, 10),
                new Interval(1, 2),
                new Interval(2, 3),
                new Interval(3, 4)
        };

        System.out.println(
                "Earliest-finish optimum: "
                + bruteIntervalCount(badEarliestStart));

        System.out.println(
                "Exhaustive max arrays: "
                + exhaustiveMaxTests() + " PASS");

        SplittableRandom rng =
                new SplittableRandom(SEED);

        System.out.println(
                "Random max arrays: "
                + randomMaxTests(rng, 10_000) + " PASS");

        System.out.println(
                "Random interval sets: "
                + randomIntervalTests(rng, 2_500) + " PASS");

        System.out.println(
                "Empty interval optimum: "
                + bruteIntervalCount(new Interval[0]));

        boolean emptyMaxRejected = false;

        try {
            fastMaxSubarray(new long[0]);
        } catch (IllegalArgumentException ex) {
            emptyMaxRejected = true;
        }

        System.out.println(
                "Empty max rejected: " + emptyMaxRejected);

        boolean tooLargeRejected = false;

        try {
            bruteIntervalCount(new Interval[21]);
        } catch (IllegalArgumentException ex) {
            tooLargeRejected = true;
        }

        System.out.println(
                "Large oracle input rejected: "
                + tooLargeRejected);
    }
}
```

### 15.2. Compile and Run

With **JDK 17+**:

```bash
javac BruteForceDifferentialDemo.java
java BruteForceDifferentialDemo
```

**Expected stdout:**

```text
Max sample fast: sum=6 range=[3,6]
Max sample brute: sum=6 range=[3,6]
All negative: sum=-1 range=[1,1]
Tie rule: sum=0 range=[0,0]
Intervals greedy/brute: 3/3
Earliest-finish optimum: 3
Exhaustive max arrays: 19530 PASS
Random max arrays: 10000 PASS
Random interval sets: 2500 PASS
Empty interval optimum: 0
Empty max rejected: true
Large oracle input rejected: true
```

**Scope note:** the stdout above is deterministic on normal completion; if any check detects a mismatch, `AssertionError` halts execution and prints the counterexample instead of `"PASS"`.

### 15.3. Why Is the Java Code Standalone?

The public class, records, imports, and `main` reside in one file, requiring nothing outside Java 17. Both oracles take in-memory data directly with no network, input files, or OS configuration.

Additions and subtractions involving sums are guarded with `Math.addExact` and `Math.subtractExact`. Experiments use small values so `long` never overflows.

### 15.4. Max Oracle Shares No Fast-Solution Logic

`bruteMaxSubarray` enumerates pairs `l/r` and accumulates `running` sums without consulting `minPrefix` or calling `fastMaxSubarray`.

Tie-break comparisons are written inline inside the oracle rather than calling `fast`'s `better` helper, lowering the risk of both sharing a comparison bug.

### 15.5. Interval Oracle Checks Every Pair

`bruteIntervalCount` does not sort intervals by finish time. It selects subsets via bitmask and checks pairwise disjointness across every chosen pair.

Hence even if `greedySchedule`'s comparator were broken (e.g., sorted by start time), the oracle remains an independent standard.

### 15.6. Why the n≤20 Limit?

Subset count is `2^n`. At n=20:

\[
2^{20}=1\,048\,576.
\]

At n=30:

\[
2^{30}\approx1.07\ \text{billion}.
\]

Far too slow for repeated tests. Moreover, `int` bitmasks face bit-width limits for `1<<n` at large n. The n≤20 limit is **the oracle's safety guard**, not a restriction on the optimal greedy algorithm.

### 15.7. Why Compare Count in Scheduling Tests?

Section 8 maximizes **count**. Multiple optimal schedules can exist, so counts must agree, and the harness also verifies the greedy selection is **pairwise non-overlapping**.

If a real problem specifies selecting a unique witness list, add witness/tie-break assertions matching that spec.

### 15.8. Why Doesn't This Code Benchmark?

The 19,530 + 10,000 + 2,500 runs target **mismatches**, not latency. Execution times vary across machines, whereas PASS/FAIL reflects logical correctness and must never be conflated with speed from a single run.

---

## 16. Tests Needed Beyond Random Generation

### 16.1. Hand-Calculated Sample Cases

For max-subarray:

| Input | Result per Spec |
| --- | --- |
| `[-7]` | sum=−7,[0,0] |
| `[0,0,0]` | sum=0,[0,0] |
| `[-4,-1,-7]` | sum=−1,[1,1] |
| `[2,-2,2]` | sum=2,[0,0] |
| `[1,2,3]` | sum=6,[0,2] |
| `[-2,1,-3,4,-1,2,1,-5,4]` | sum=6,[3,6] |

These anchor cases do not depend on any generator.

### 16.2. Interval Boundaries

| Input | Optimum |
| --- | ---: |
| No intervals | 0 |
| One interval [1,2) | 1 |
| [1,2),[2,3) | 2 |
| [1,3),[2,4) | 1 |
| [1,2),[1,2) | 1 |
| [0,10),[1,2),[2,3),[3,4) | 3 |

### 16.3. Numeric Limit Checks

For `long`, adopt an explicit policy:

- If sums are guaranteed within `long`, use `long`.
- If sums can exceed `long`, use `BigInteger` where exactness is required.
- If inputs exceed bounds, throw a clear exception.

Never treat both fast and brute overflowing `int` identically as evidence of correctness.

### 16.4. Input Independence

Pass **copies of inputs** to fast and oracle if either can mutate data in-place:

```java
Result fast = fastSolve(input.clone());
Result brute = bruteSolve(input.clone());
```

If fast mutates the array and brute runs on the mutated array, both are no longer solving the same input.

In the sample code, both max-subarray methods only read `long[]`; greedy clones the interval array before sorting, leaving input untouched.

### 16.5. Determinism Checks

Two runs on identical input and seed must yield identical outputs for deterministic algorithms. When multiple optimal witnesses are valid, specify whether identical witnesses or merely identical scores are required.

---

## 17. Complexity Formulas and Test Budgets

### 17.1. Maximum Subarray Sum

For size n:

\[
T_{\text{brute}}(n)=\Theta(n^2),
\]

\[
T_{\text{fast}}(n)=\Theta(n).
\]

At n=12, only:

\[
12\cdot13/2=78
\]

subarrays exist — tiny for one test.

At n=100,000, subarray count is:

\[
100000\cdot100001/2=5\,000\,050\,000,
\]

far too many for repeated oracle checks.

### 17.2. Interval Scheduling

For n intervals:

\[
T_{\text{brute}}(n)=O(2^n n^2),
\]

\[
T_{\text{greedy}}(n)=O(n\log n).
\]

At n=10, `2^{10}=1024` subsets, cheap to test many times.

At n=20, `2^{20}=1048576` subsets, already heavy. At n=30, prohibitive.

### 17.3. Budgeting Tests

A practical suite splits into:

- **Handwritten unit cases:** few in number, sharp on boundaries.
- **Tiny exhaustive:** proves behavior over a finite small domain.
- **Seeded random differential:** broadens diversity.
- **Metamorphic:** checks extra invariants where oracles are unavailable.
- **Regression:** permanently retains discovered counterexamples.
- **Performance:** separate runs on large inputs without running brute force.

You do not need millions of O(2^n) oracle runs; what matters is **input distribution and an appropriate total budget**.

---

## 18. Analyzing a Mismatch Properly

Suppose logs show:

```text
seed=20261110
trial=237
input=[0,0,0]
expected=sum=0 left=0 right=0
actual=sum=0 left=2 right=2
```

Steps:

1. Check the tie-break spec: smallest l, then smallest r.
2. Check whether the oracle covers every subarray with exact tie-breaking.
3. Check whether fast preserves the earliest index on `minPrefix` ties.
4. Check for `<=` used instead of `<` when updating `minPrefix`.
5. Shrink the input; `[0,0]` likely suffices to trigger the bug.
6. Add a regression test with expected output for `[0,0]`.
7. Fix the implementation and rerun the entire suite.

Never alter expected values to match actual outputs just to turn CI green without verifying logic.

### 18.1. Bug Classification

| Symptom | Suspect |
| --- | --- |
| Fast gives wrong sum, brute is right | Wrong state, transitions, indices, or overflow |
| Sums match, indices differ | Tie-breaking bug or two valid optima |
| Infeasible witness | Missing constraint checks in algorithm |
| Mismatch only at n=0/1 | Initialization, empty subarrays, boundaries |
| Mismatch at large values | Overflow or comparison bug |
| Mismatch after sorting | Comparator or mutated original input |
| Mismatch only on duplicates | Strict vs. non-strict comparison, tie-breaking |
| Random passes, hand cases fail | Generator misses key structural shapes |

### 18.2. When Should the Oracle Be Fixed?

If mathematical analysis reveals the oracle skipped candidates or mis-scored them, fix the oracle. Keep a few hand-computed expected cases to audit the oracle itself.

Never assume **fast is always wrong** on mismatch: sometimes the oracle has the bug.

### 18.3. Mismatches from Differing Definitions

For example, interval scheduling using `[start,end)` vs. an implementation using `[start,end]` will diverge on boundary-touching intervals. Align on the specification before modifying code.

---

## 19. When Not to Use Brute-Force Oracles

### 19.1. Large Inputs

With O(n!) or O(2^n) brute force, never run it on large n. Split tests into small-n oracle coverage and large-n invariant/metamorphic/benchmark coverage.

### 19.2. Non-Unique Outputs

When multiple answers are allowed, comparing serialized strings causes false positives. Validate feasibility and optimality instead of demanding identical witnesses.

### 19.3. Hard-to-Represent Inputs

Some problems involve huge external datasets or rich real-world state that cannot be brute-forced directly. Build small abstracted models capturing the core constraints and apply oracles there.

### 19.4. Randomized Algorithms

Randomized algorithms do not return identical witnesses across runs. Test output distributions, failure probabilities, or fixed seeds per specification rather than asserting bitwise identity where multiple choices are valid.

### 19.5. Real-Time / Concurrency Problems

A sequential oracle can check **final values** without proving absence of data races, deadlocks, or linearizability violations. Add schedule testing, happens-before analysis, or bounded model checking as appropriate.

---

## 20. Complementary Techniques

### 20.1. Assertions and Invariants

Example:

```java
assert left >= 0;
assert right < n;
assert left <= right;
```

Assertions can be disabled via JVM configuration, so enforce production input contracts with explicit exceptions rather than relying solely on `assert`.

### 20.2. Property-Based Testing

Generate structured inputs and verify universal properties:

- Output is a feasible solution.
- Objective score is no worse than a baseline solution.
- Output transforms predictably under problem-preserving transformations.
- Data structures preserve invariants after every operation.

Property-based libraries can shrink automatically; still, developers must understand why each checked property is sound.

### 20.3. Small Model Checking

For finite systems with small state spaces, explore all reachable states, transitions, or valid interleavings. Unlike optimization brute force, model checking focuses on **safety and state invariants** of a system.

### 20.4. Sanitizers and Static Analyzers

In appropriate languages, static analyzers and sanitizers catch memory errors and undefined behavior. In Java, out-of-bounds accesses throw exceptions rather than silently corrupting memory, yet race conditions, logic bugs, and resource leaks still occur.

These tools **complement** rather than replace correctness proofs and oracles.

---

## 21. Common Mistakes Checklist

1. **Writing fast first and using fast itself as expected truth.**
2. **Copying core logic between fast and oracle**, hiding shared bugs.
3. **Leaving multi-optimum output rules undefined**, enforcing wrong witness comparisons.
4. **Checking only objective score while forgetting witness feasibility.**
5. **Picking large n for brute force**, stalling tests.
6. **Forgetting `2^n` / `n!` growth before setting test counts.**
7. **Omitting `mask=0` in subset enumeration**, failing when the empty set is valid.
8. **Omitting `l=r` in subarray enumeration**, skipping single-element subarrays.
9. **Omitting `r=n−1`**, skipping subarrays ending at the last element.
10. **Allowing empty subarrays in nonempty max-subarray problems.**
11. **Initializing `best=0` on all-negative arrays.**
12. **Updating `minPrefix` before scoring candidates**, creating empty subarrays.
13. **Using `<=` instead of `<` for `minPrefix`**, breaking earliest-left tie-breaking.
14. **Comparing `int` sums on large totals**, overflowing.
15. **Assuming identical `int` overflows mean two programs are right.**
16. **Writing `Comparator` returning `a.end-b.end`**, risking `int` overflow; use `comparingInt`/`Integer.compare`.
17. **Confusing `[start,end)` with `[start,end]`**, mishandling touching boundaries.
18. **Using earliest-start greedy for interval scheduling**, which has simple counterexamples.
19. **Using earliest-finish greedy for weighted intervals**, which is suboptimal.
20. **Sorting input in-place and passing the modified array to the oracle**, breaking independence.
21. **Generating only positive random values**, missing all-negative cases.
22. **Generating no duplicates**, missing tie-break bugs.
23. **Skipping n=0, 1 in generators**, missing boundary/init bugs.
24. **Not using fixed seeds**, making bugs hard to replay.
25. **Saving only seeds without concrete failing inputs**, losing reproducers when generators evolve.
26. **Printing PASS despite mismatches**, producing false passes.
27. **Shrinking counterexamples into invalid inputs**, drawing wrong conclusions.
28. **Shrinking using score only**, hiding tie-break bugs.
29. **Assuming fast is always wrong on mismatch**, when the oracle may be buggy.
30. **Adjusting expected outputs to match actual outputs without proof**, masking bugs.
31. **Comparing data-structure state only at the end of a long operation batch**, missing mid-run bugs.
32. **Comparing only shortest-path distance without validating path edges.**
33. **Comparing only matching cardinality without checking vertex disjointness.**
34. **Comparing only MST total weight without verifying tree properties.**
35. **Comparing floating-point bitwise equality across different summation orders.**
36. **Applying invalid metamorphic relations**, such as negative scaling expecting unchanged max-subarray indices.
37. **Assuming passing metamorphic tests replaces oracles and proofs.**
38. **Testing parallel code only at `P=1` and concluding race-freedom.**
39. **Timing brute force and treating it as correctness testing.**
40. **Omitting regression tests after bug fixes**, letting bugs return.
41. **Omitting null/empty and n-bound checks**, causing confusing errors.
42. **Generating out-of-contract inputs and blaming the algorithm.**
43. **Confusing test-case count with candidate count inspected by the oracle**, misjudging cost.
44. **Claiming finite tests prove universal correctness**, overstating evidence.
45. **Omitting specification versions and tie-break rules**, causing test suites to drift over time.

---

## 22. Self-Check Exercises

### Exercise 1
Why does an O(n) algorithm still need checking against an O(n²) oracle?

### Exercise 2
Define a brute-force oracle.

### Exercise 3
What can cause two implementations to agree even when both are wrong?

### Exercise 4
Distinguish optimal value from an optimal feasible witness.

### Exercise 5
For max-subarray, why must we state explicitly whether empty subarrays are permitted?

### Exercise 6
Under this lesson's specification, if two subarrays share the same sum, which wins?

### Exercise 7
For `a=[-4,-1,-7]`, what is the answer?

### Exercise 8
For `a=[0,0,0]`, what is the answer?

### Exercise 9
For `a=[2,-2,2]`, which subarray does tie-breaking select?

### Exercise 10
For n elements, how many nonempty `[l,r]` subarrays exist?

### Exercise 11
Why is the `l`/`r` loop with running sum O(n²) rather than O(n³)?

### Exercise 12
Write the subarray sum formula using prefix sums.

### Exercise 13
For fixed r, how do you find the maximum subarray sum using minimum prefix?

### Exercise 14
Why update `minPrefix` after evaluating the candidate?

### Exercise 15
Why use `<` rather than `<=` when updating `minPrefix`?

### Exercise 16
Complexity of fast max-subarray and brute max-subarray?

### Exercise 17
For n=1..6 and 5 values per element, how many total arrays exist?

### Exercise 18
Why isn't tiny exhaustive testing a proof for all n?

### Exercise 19
What is the benefit of a seed in differential fuzzing?

### Exercise 20
Why save the concrete input when a mismatch occurs?

### Exercise 21
Given `[1,2)` and `[2,3)`, are they compatible?

### Exercise 22
How should greedy sort intervals to maximize non-overlapping count?

### Exercise 23
Give a counterexample breaking "earliest start" greedy.

### Exercise 24
What does the interval-scheduling oracle enumerate?

### Exercise 25
Why is the pairwise-checking interval oracle independent of earliest-finish greedy?

### Exercise 26
At n=10, how many masks does the oracle check at most?

### Exercise 27
At n=20, how many subsets exist?

### Exercise 28
If the spec asks only for maximum count, should you compare greedy's list directly to the oracle's list?

### Exercise 29
When returning a schedule list, what must be checked beyond cardinality?

### Exercise 30
Is earliest-finish greedy optimal for weighted interval scheduling?

### Exercise 31
What is the goal of shrinking?

### Exercise 32
When shrinking an interval, what validity constraint must hold?

### Exercise 33
State a valid metamorphic relation for max-subarray under scaling by `c>0`.

### Exercise 34
State a metamorphic relation for interval scheduling under time translation.

### Exercise 35
Can adding an interval decrease the maximum count?

### Exercise 36
Why doesn't passing metamorphic tests prove an algorithm is right?

### Exercise 37
If two solutions share an `int` overflow bug, can differential testing falsely report PASS?

### Exercise 38
Why test all-negative, all-zero, and duplicate values?

### Exercise 39
For graph shortest-path algorithms, why isn't comparing distance alone enough?

### Exercise 40
Contrast oracle testing with performance benchmarking.

### Exercise 41
On mismatch, what three minimum pieces of information should be printed?

### Exercise 42
When should a failing case be added to the regression suite?

### Exercise 43
Why might an oracle require n≤20 even when greedy runs on huge n?

### Exercise 44
A problem permits multiple optima without a tie-breaker. Design an appropriate comparison.

### Exercise 45
After 10,000 passing random tests, can we conclude the algorithm works on every input?

### Suggested Answers

1. Complexity measures cost, not absence of logic, boundary, or tie-break bugs.
2. A simple implementation enumerating all small-domain candidates as expected ground truth.
3. Sharing buggy helpers or assumptions, shared numeric overflow, or shared misinterpretation of the spec.
4. Optimal value is the objective score; a witness must satisfy all constraints and achieve that score.
5. All-negative inputs differ: allowing empty gives 0, while nonempty requires selecting the largest element.
6. Larger sum first, then smallest `l`, then smallest `r`.
7. Sum −1, subarray `[1,1]`.
8. Sum 0, subarray `[0,0]`.
9. Sum 2, subarray `[0,0]`.
10. `n(n+1)/2`.
11. Extending `r` adds `a[r]` once without rescanning `[l,r]`.
12. `P[r+1]-P[l]`.
13. `P[r+1]-min(P[0..r])`.
14. To keep `P[r+1]` out of `minPrefix`, preventing empty subarray candidates.
15. Preserves the earliest `l` when multiple prefix sums tie.
16. O(n) and O(n²), both with O(1) auxiliary memory.
17. 19,530.
18. Covers only the chosen small n and value domain.
19. Replays the exact generated sequence for debugging and regression.
20. Generators may change; the concrete input is a self-contained counterexample.
21. Yes, half-open intervals touching at an endpoint do not overlap.
22. Ascending finish time.
23. `[0,10),[1,2),[2,3),[3,4)`: earliest start gets 1, optimum is 3.
24. All bitmask subsets, verifying pairwise compatibility.
25. It does not rely on greedy's comparator or selection rule to test feasibility.
26. `2^{10}=1024`.
27. `2^{20}=1048576`.
28. No; check count and pairwise feasibility since multiple optimal schedules can exist.
29. Selected intervals belong to input without invalid duplicates, are pairwise disjoint, and match optimal count.
30. No; weighted totals typically require DP.
31. Finding a shorter, clearer counterexample that still triggers the mismatch.
32. `start<end` and all other input constraints.
33. Positive `c` preserves optimal indices and scales sum by `c` when overflow-free.
34. Adding constant `k` to all starts/ends preserves the optimum count.
35. No, because all prior valid schedules remain valid in the expanded set.
36. Buggy algorithms can still preserve certain transformations.
37. Yes, both can overflow identically due to sharing the same numeric type.
38. They exercise initialization, strict comparisons, and tie-breaking branches.
39. A reported path might use invalid edges or fail to reach the target.
40. Oracles verify answer correctness; benchmarks measure time and resource usage.
41. Input, expected, actual (ideally plus seed and trial).
42. Immediately after isolating and diagnosing the root cause, especially with the shrunk input.
43. Oracle candidate count grows as `2^n`, while greedy is O(n log n).
44. Validate witness feasibility and `score=optimum` without enforcing identical witnesses.
45. No; proofs and targeted boundary tests outside the random distribution are still needed.

---

## Key Takeaways

**Checking optimized solutions against brute force** is a powerful bug-finding technique whenever small inputs can be generated.

Formula:

\[
\boxed{
\text{Small input}
\to
(\text{independent oracle},\ \text{optimized algorithm})
\to
\text{compare per spec}
}
\]

For **maximum subarray sum**:

- Oracle enumerates all `[l,r]`: O(n²).
- Prefix-min / Kadane solution: O(n).
- Compare both sum and indices per tie-breaking when required.

For **maximum non-overlapping intervals**:

- Oracle enumerates subsets and checks all pairs: O(2^n n²).
- Earliest-finish greedy: O(n log n).
- Compare optimal count and schedule feasibility; multiple optima may exist.

Combine **handwritten cases + tiny exhaustive + seeded random + shrinking + metamorphic + regression**. Never use finite tests as a universal proof, never equate speed with correctness, and never let fast and oracle share the same core logic bug.
