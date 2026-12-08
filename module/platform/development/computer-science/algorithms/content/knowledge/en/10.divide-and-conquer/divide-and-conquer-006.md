# Maximum Subarray via Divide and Conquer

The **maximum subarray sum** problem asks for a **contiguous** slice of a sequence whose elements have the largest possible sum. **Divide and conquer** solves it by splitting the sequence into two halves, solving each half independently, and then examining the optimal slice **crossing the boundary** between the two halves. This combine step highlights a crucial idea: the global optimum may not lie completely inside any single subproblem.

This lesson uses **non-empty subarrays** for arrays with at least one element, 0-based Java indexing, and defines a deterministic tie-breaking rule when multiple subarrays share the same sum. The goal is not merely memorizing `O(n log n)`, but deriving the three cases yourself, writing the boundary-crossing scan, proving correctness, analyzing space, and recognizing when to switch to a linear algorithm such as Kadane's.

**After this lesson, you will be able to:** state the input/output contract accurately; distinguish contiguous subarrays from non-contiguous subsequences; explain the recurrence relation; handle negatives, single-element arrays, and tied optima; implement a Java 17+ solution returning both sum and endpoints; compare against an `O(n)` solution; and list common pitfalls.

## 1. Problem Statement and Output Conventions

Given an integer array `a[0..n−1]` with `n ≥ 1`, find two indices `L, R` satisfying `0 ≤ L ≤ R < n` to maximize:

**`S(L, R) = a[L] + a[L + 1] + ... + a[R]`.**

This slice is a **subarray**: every position from `L` to `R` must be contiguous. It differs from a **subsequence**, which allows skipping elements in between.

Example:

`a = [-2, 1, -3, 4, -1, 2, 1, -5, 4]`.

The slice `[4, -1, 2, 1]` at indices **`[3, 6]`** sums to `4 + (-1) + 2 + 1 = 6`. That is the maximum contiguous subarray sum of the array. Arbitrarily picking non-contiguous positive elements changes the problem and can yield a different answer.

### Multiple Subarrays with the Same Maximum Sum

Multiple solutions may tie. To make examples and code produce a **deterministic result**, define:

1. Prefer the **largest sum**.
2. On equal sums, prefer the **smallest `L`**.
3. If `L` also ties, prefer the **smallest `R`**.

This is lexicographic order on `(L, R)` after maximizing sum. For example, `a = [2, -2, 2]` has `[0, 0]`, `[0, 2]`, and `[2, 2]` all summing to `2`; this rule selects `[0, 0]` because it shares `L = 0` with `[0, 2]` yet has smaller `R`, and `L = 0` is smaller than `2`.

If a problem asks only for the **arithmetic sum**, tie-breaking is unnecessary; once indices are returned or exact outputs are tested, state the tie-breaking rule clearly so implementations stay consistent.

### All-Negative Arrays and Empty Arrays

Under the **non-empty subarray** definition, `[-8, -3, -6, -2, -5, -4]` has maximum sum **`-2`** at `[3, 3]`. Returning `0` by "selecting no elements" is **wrong** under this contract.

Mathematically, the problem here is defined for `n ≥ 1`. To keep the Java API safe and testable on empty arrays, the example below **adopts an explicit API contract for empty arrays**: returning `(sum = 0, left = -1, right = -1)` as a sentinel for **no valid subarray**. Do not interpret `(-1, -1)` as a non-empty subarray of sum `0`. Other problem specs might throw an exception or allow empty subarrays; always follow the problem's contract.

## 2. Divide-and-Conquer Idea: Three Cases Covering All Solutions

Consider the subproblem of finding the best slice within `a[lo..hi]`, inclusive at both ends, with `lo ≤ hi`.

- **Base case:** if `lo == hi`, the only non-empty slice is `[lo, lo]`; its sum is `a[lo]`.
- **Divide:** choose `mid = lo + (hi - lo) / 2`, splitting into left half `[lo, mid]` and right half `[mid + 1, hi]`. Whenever `lo < hi`, both halves are non-empty.
- **Conquer:** recursively find the best slice lying completely in the left half and completely in the right half.
- **Combine:** compute the best slice **crossing the boundary**—meaning it includes the element at `mid` **and** the element at `mid + 1`—then pick the best among all three candidates.

Why only these three cases? Any contiguous slice `[L, R]` inside `[lo, hi]` satisfies exactly one of:

1. `R ≤ mid`: lies wholly on the left.
2. `L ≥ mid + 1`: lies wholly on the right.
3. `L ≤ mid < R`: spans both halves.

These three cases are mutually exclusive and cover every valid subarray. Omitting the third case can miss the optimal solution.

Classic sequence example:

~~~text
Index:     0   1   2   3   4 |  5   6   7   8
Value:    -2   1  -3   4  -1 |  2   1  -5   4
                               boundary 4 | 5
~~~

At the top split, the left half `[0, 4]` has best slice `[3, 3]` with sum `4`; the right half `[5, 8]` has best slice `[8, 8]` with sum `4`. Yet the boundary-crossing slice `[3, 6]` sums to `6`, **beating both sub-solutions**. Taking only `max(left, right)` is therefore insufficient.

## 3. Computing the Best Boundary-Crossing Slice

Every boundary-crossing slice has the form:

`[L, R] = [L, mid] ∪ [mid + 1, R]`, with `lo ≤ L ≤ mid` and `mid + 1 ≤ R ≤ hi`.

Its sum is:

`sum(L, R) = sum(L, mid) + sum(mid + 1, R)`.

The two parts use **non-overlapping** elements in the two halves, so we can optimize them independently:

- Find the **maximum-sum suffix of the left half**, forced to end at `mid`.
- Find the **maximum-sum prefix of the right half**, forced to start at `mid + 1`.
- Join the two segments to form the maximum-sum crossing subarray.

Never replace "left suffix" with "best slice anywhere in the left half": that slice might end before `mid` and fail to touch the boundary. Likewise, you must use a **right prefix**, not an arbitrary slice inside the right half.

### 3.1. Scanning the Left Half Suffix

Start with `running = 0` and walk from `mid` down to `lo`. After adding `a[i]`, `running` equals `a[i] + ... + a[mid]`. Track the highest sum and its starting index `i`.

For the left half `[-2, 1, -3, 4, -1]` with `mid = 4`:

| Start Index `i` | Suffix `a[i..4]` | Sum |
|---:|---|---:|
| 4 | `[-1]` | -1 |
| 3 | `[4, -1]` | 3 |
| 2 | `[-3, 4, -1]` | 0 |
| 1 | `[1, -3, 4, -1]` | 1 |
| 0 | `[-2, 1, -3, 4, -1]` | -1 |

The best suffix is `[3, 4]` with sum `3`. Initialize the best sum to **`Long.MIN_VALUE`** instead of `0` so the result is always a non-empty slice, even when all elements are negative.

### 3.2. Scanning the Right Half Prefix

Reset `running = 0` and walk from `mid + 1` up to `hi`. After adding `a[j]`, `running` equals `a[mid + 1] + ... + a[j]`. Track the highest sum and its ending index `j`.

For the right half `[2, 1, -5, 4]` starting at index `5`:

| End Index `j` | Prefix `a[5..j]` | Sum |
|---:|---|---:|
| 5 | `[2]` | 2 |
| 6 | `[2, 1]` | 3 |
| 7 | `[2, 1, -5]` | -2 |
| 8 | `[2, 1, -5, 4]` | 2 |

The best prefix is `[5, 6]` with sum `3`. Joining left suffix `[3, 4]` and right prefix `[5, 6]` gives `[3, 6]` with sum **`6`**.

### 3.3. Applying Tie-Breaking Directly During the Join

If two left suffixes tie for highest sum, choose the one with the **smaller start index**. If two right prefixes tie for highest sum, choose the one with the **smaller end index**. That guarantees the crossing slice obeys the rule: largest sum, then smallest `L`, then smallest `R`.

This matters especially with zeros. For instance, if a suffix ending at `mid` sums to `0` and extending leftward across zeros keeps sum `0`, choosing smaller `L` selects the earlier start.

Because each side is scanned once, the boundary-crossing combine step for length `s = hi - lo + 1` takes **`Θ(s)`** time and **`O(1)`** temporary state beyond the returned result.

## 4. Algorithm Formulation and Recurrence Relation

Let `Solve(lo, hi)` return a record containing:

- `sum`: maximum sum of a non-empty slice in `[lo, hi]`.
- `left`, `right`: endpoints of a slice achieving that sum under the tie-breaking rule.

When `lo == hi`:

`Solve(lo, hi) = (a[lo], lo, lo)`.

When `lo < hi`, set `mid = lo + (hi - lo) / 2`:

`leftAnswer = Solve(lo, mid)`

`rightAnswer = Solve(mid + 1, hi)`

`crossAnswer = BestSuffix(lo, mid) + BestPrefix(mid + 1, hi)`

`Solve(lo, hi) = Best(leftAnswer, rightAnswer, crossAnswer)`.

Here `Best` compares sum first, then `L` and `R`; `crossAnswer` must carry both the sum and endpoints of the joined slice, not just a single number.

### Language-Independent Pseudocode

~~~text
Solve(a, lo, hi):
    if lo == hi:
        return (a[lo], lo, hi)

    mid = lo + (hi - lo) / 2
    left  = Solve(a, lo, mid)
    right = Solve(a, mid+1, hi)

    bestLeftSum = -infinity
    running = 0
    for i from mid down to lo:
        running += a[i]
        if better suffix (larger sum, or same sum and smaller i):
            bestLeftSum = running
            leftStart = i

    bestRightSum = -infinity
    running = 0
    for j from mid+1 up to hi:
        running += a[j]
        if better prefix (larger sum, or same sum and smaller j):
            bestRightSum = running
            rightEnd = j

    cross = (bestLeftSum+bestRightSum, leftStart, rightEnd)
    return Best(left, right, cross)
~~~

This is **pseudocode**, not a Java file. Compilable Java code is in Section 8.

## 5. Proving Correctness of Divide and Conquer

We prove correctness by induction on the subproblem length `s = hi - lo + 1`.

### Base Case: Length One

If `s = 1`, the only non-empty slice is `[lo, lo]`. The function returns the exact sum `a[lo]` and exact coordinates. Tie-breaking makes no difference since there is only one candidate.

### Inductive Hypothesis

Assume for all input slices shorter than `s`, `Solve` returns an optimal slice and, on ties, picks the lexicographically smallest `(L, R)` under the convention.

### Inductive Step

Consider `[lo, hi]` of length `s > 1` and boundary `mid | mid + 1`. Every optimal slice falls into exactly one of three categories:

1. **Wholly in left half:** by the inductive hypothesis, `leftAnswer` is optimal in this category.
2. **Wholly in right half:** `rightAnswer` is optimal in this category.
3. **Crossing the boundary:** every slice here consists of a left suffix forced to end at `mid` and a right prefix forced to start at `mid + 1`. Since the sum is the sum of two independent parts, maximizing each side yields the maximum sum in this category. Tie-breaking during each scan ensures the best coordinate pair in this category is chosen.

Taking `Best` over the optimal representatives of all three categories returns the maximum-sum slice across `[lo, hi]`. On ties, comparing `L` then `R` chooses the minimum coordinate pair overall. Hence the function is correct for length `s`.

### Why Does the Algorithm Terminate?

Every call with `lo < hi` splits into two **shorter**, **non-empty** ranges. Eventually ranges reach length `1`, so recursion terminates. Both loops—from `mid` down to `lo` and `mid + 1` up to `hi`—are finite; indices step by `1` each iteration.

**Required condition:** sums must be computed **accurately** in the chosen numeric type without overflow corrupting comparisons. For Java `int[]` arrays of valid length using `long` for sums, this is safe for any array whose length fits in an `int` index; if extended to `long[]` with arbitrary values, you must bound sums or use arbitrary-precision integers.

## 6. Time Analysis: `T(n) = 2T(n/2) + Θ(n)`

Let `n` be the number of elements in the current range. When `n > 1`:

- Splitting in half and finding `mid`: `O(1)`.
- Recursing on both halves: `T(⌊n/2⌋) + T(⌈n/2⌉)`.
- Finding the best crossing slice: scanning both halves takes `Θ(n)` steps total.
- Comparing three results: `O(1)`.

The recurrence relation is:

**`T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + Θ(n)`**, with `T(1) = Θ(1)`.

Written compactly when ignoring rounding: `T(n) = 2T(n/2) + Θ(n)`.

### Solving via Recursion Tree

At the root level, crossing scan work is roughly `n`. At the next level, two subproblems have combined size `n`, so scan work remains roughly `n`. The level after has four subproblems of combined size `n`, and so on.

The number of levels down to single-element ranges is **`Θ(log n)`** for `n ≥ 2`. Each splittable level performs `Θ(n)` combine work in total (excluding the leaf level, which costs `Θ(n)` total). Hence:

**`T(n) = Θ(n log n)`** for `n ≥ 2`, or written `Θ(n log(n + 1))` when covering `n = 1` without `log 1 = 0`.

By the Master theorem for equal halves: `a = 2`, `b = 2`, `f(n) = Θ(n)`, matching `f(n) = Θ(n^{log_b a})` and yielding `Θ(n log n)`.

**Worst-case and best-case runtimes of this implementation are both `Θ(n log n)`** for large `n`: all recursive calls and both crossing scans execute regardless of element values. Finding a good subarray early does not stop the code from checking remaining cases.

### Auxiliary Space

The function **never copies array halves**: it passes only the reference `a` and two indices. Call depth is **`O(log n)`**, each frame holds a constant number of variables, so active stack memory for recursion is **`O(log n)`**.

Because Java allocates a new `Result` record at many nodes, total result objects **allocated over the entire execution** are `O(n)`, even though live result objects held simultaneously with the call stack scale only with recursion depth. Allocation, GC, and record footprint are practical costs worth noting; never equate "`O(log n)` live algorithm memory" with "only `O(log n)` objects ever allocated".

If an implementation used `Arrays.copyOfRange` to copy halves at every level, both memory and runtime behavior would differ; the sample code avoids copying.

## 7. Trace Table on the Classic Example

Using `a = [-2, 1, -3, 4, -1, 2, 1, -5, 4]` with `n = 9`, root call `Solve(0, 8)`.

| Component of Root Call | Slice | Sum | Reason |
|---|---|---:|---|
| Left half `[0, 4]` | `[3, 3]` holding `[4]` | 4 | Optimal wholly inside left half |
| Right half `[5, 8]` | `[8, 8]` holding `[4]` | 4 | Optimal wholly inside right half |
| Left suffix ending at `4` | `[3, 4]` holding `[4, -1]` | 3 | Cannot drop index `4` |
| Right prefix starting at `5` | `[5, 6]` holding `[2, 1]` | 3 | Cannot drop index `5` |
| Boundary-crossing join | `[3, 6]` holding `[4, -1, 2, 1]` | 6 | Sum of two mandatory adjacent parts |
| Final result | **`[3, 6]`** | **6** | Greater than `4` and `4` |

The left suffix scan and right prefix scan must **never skip the boundary**. Accidentally allowing an "empty suffix" of sum `0` would make all-negative inputs select invalid slices or break the definition of crossing both halves.

### All-Negative Example

For `[-8, -3, -6, -2, -5, -4]`, no slice has positive or zero sum. Every multi-element slice sums to no more than the largest negative number among them. The answer is `[-2]` at `[3, 3]`, sum **`-2`**. This is the minimal test case for catching algorithms that wrongly initialize the best sum to `0`.

### Multiple Tied Optima Example

For `[2, -2, 2]`:

- `[0, 0]` has sum `2`.
- `[0, 2]` also has sum `2`.
- `[2, 2]` also has sum `2`.

If only maximizing sum, all three are valid. Under the `L`-then-`R` tie-breaker, **`[0, 0]`** is chosen. When comparing left, right, and crossing candidates, do not use an arbitrary `>=` while ignoring the coordinate rule.

## 8. Complete Java 17+ Program

The program below provides:

- `maximumDivideAndConquer`: computes the result via divide and conquer with boundary-crossing scans.
- `maximumKadane`: linear reference solution under the exact same contract and tie-breaker.
- `Result(sum, left, right)`: record holding a `long` sum and two inclusive indices.
- `better`: centralized comparator shared by both algorithms for consistent tie-breaking.
- `show`: prints divide-and-conquer output and cross-checks against Kadane; throws on mismatch.
- Empty arrays return `sum = 0, range = [-1, -1]` per an **explicit API contract**, not as a non-empty subarray.

**Valid input:** non-`null` `int[]`. Sums use `long`. The code never mutates the input array; standard Java RAM and array-index limits apply.

Save as **`MaximumSubarrayDivideConquerDemo.java`**:

~~~java
public final class MaximumSubarrayDivideConquerDemo {
    record Result(long sum, int left, int right) {}

    private static final Result EMPTY = new Result(0, -1, -1);

    // Prefer larger sum, then smaller left index, then smaller right index.
    private static Result better(Result a, Result b) {
        if (a.sum() != b.sum()) {
            return a.sum() > b.sum() ? a : b;
        }
        if (a.left() != b.left()) {
            return a.left() < b.left() ? a : b;
        }
        return a.right() <= b.right() ? a : b;
    }

    static Result maximumDivideAndConquer(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("Null input");
        }
        if (values.length == 0) {
            return EMPTY;
        }
        return solve(values, 0, values.length - 1);
    }

    private static Result solve(int[] values, int lo, int hi) {
        if (lo == hi) {
            return new Result(values[lo], lo, lo);
        }

        int mid = lo + (hi - lo) / 2;

        Result left = solve(values, lo, mid);
        Result right = solve(values, mid + 1, hi);
        Result cross = crossing(values, lo, mid, hi);

        return better(better(left, right), cross);
    }

    private static Result crossing(
            int[] values, int lo, int mid, int hi) {

        long running = 0;
        long bestLeftSum = Long.MIN_VALUE;
        int leftStart = mid;

        // Left suffix must end at mid.
        for (int i = mid; i >= lo; i--) {
            running += values[i];
            if (running > bestLeftSum
                    || (running == bestLeftSum && i < leftStart)) {
                bestLeftSum = running;
                leftStart = i;
            }
        }

        running = 0;
        long bestRightSum = Long.MIN_VALUE;
        int rightEnd = mid + 1;

        // Right prefix must start at mid+1.
        for (int j = mid + 1; j <= hi; j++) {
            running += values[j];
            if (running > bestRightSum
                    || (running == bestRightSum && j < rightEnd)) {
                bestRightSum = running;
                rightEnd = j;
            }
        }

        return new Result(
                bestLeftSum + bestRightSum, leftStart, rightEnd);
    }

    // O(n) solution with the exact same tie-breaking rule.
    static Result maximumKadane(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("Null input");
        }
        if (values.length == 0) {
            return EMPTY;
        }

        long endingSum = values[0];
        int endingStart = 0;
        Result best = new Result(endingSum, 0, 0);

        for (int i = 1; i < values.length; i++) {
            long extend = endingSum + values[i];
            long restart = values[i];

            if (restart > extend) {
                endingSum = restart;
                endingStart = i;
            } else {
                // On a tie, keep the smaller earlier start index.
                endingSum = extend;
            }

            best = better(
                    best, new Result(endingSum, endingStart, i));
        }

        return best;
    }

    private static void show(String name, int[] values) {
        Result divide = maximumDivideAndConquer(values);
        Result linear = maximumKadane(values);

        if (!divide.equals(linear)) {
            throw new AssertionError("Mismatch for " + name);
        }

        System.out.printf(
                "%s: sum=%d, range=[%d,%d]%n",
                name, divide.sum(), divide.left(), divide.right());
    }

    public static void main(String[] args) {
        show("Classic", new int[] {
                -2, 1, -3, 4, -1, 2, 1, -5, 4
        });
        show("All negative", new int[] {
                -8, -3, -6, -2, -5, -4
        });
        show("All zero", new int[] {0, 0, 0});
        show("Ties", new int[] {2, -2, 2});
        show("Single", new int[] {7});
        show("All positive", new int[] {1, 2, 3});
        show("Empty", new int[] {});
    }
}
~~~

Compile and run in the same directory with JDK 17 or newer:

~~~bash
javac MaximumSubarrayDivideConquerDemo.java
java MaximumSubarrayDivideConquerDemo
~~~

**Exact output:**

~~~text
Classic: sum=6, range=[3,6]
All negative: sum=-2, range=[3,3]
All zero: sum=0, range=[0,0]
Ties: sum=2, range=[0,0]
Single: sum=7, range=[0,0]
All positive: sum=6, range=[0,2]
Empty: sum=0, range=[-1,-1]
~~~

### Code Walkthrough and Correctness Check

- `mid` is computed as `lo + (hi - lo) / 2` to avoid `lo + hi` overflow in general index-based algorithms.
- `solve` always splits into two non-empty ranges when `lo < hi`; no infinite recursion can happen.
- `crossing` initializes `bestLeftSum` and `bestRightSum` to `Long.MIN_VALUE`, since both sides **must include at least one element**. Using `0` breaks all-negative inputs.
- On tied left suffix sums, the smaller start index is kept; on tied right prefix sums, the smaller end index is kept.
- `better` enforces sum, then `L`, then `R`, independent of argument order unless two results are identical in all three fields.
- `maximumKadane` compares "restart" vs. "extend" using strict `restart > extend`. On equality, it chooses extend because that keeps the **earlier** start index, matching the tie-breaker.
- `Result` is a Java 17 `record` whose auto-generated `equals` compares components. `show` throws `AssertionError` if the two algorithms disagree, checking consistency across sample inputs.
- Both algorithms use `long` for sums; adding `int` to `long` promotes to `long`. For any `int[]` array, element magnitudes are at most `2³¹` and lengths fit in `int` indices, so any subarray sum magnitude is strictly under `(2³¹ − 1)·2³¹ < 2⁶²`, never overflowing `long`.

**Note:** comparing two algorithms on sample inputs is only **one level of verification**, not a substitute for invariant proofs. Both algorithms could fail identically if both misinterpret the contract. Continue testing with an exhaustive brute-force oracle on small arrays as shown next.

## 9. Independent Verification via Brute Force

To verify both sum and indices, for short arrays you can check **every index pair `L ≤ R`** and accumulate sums incrementally:

~~~java
// Java pseudocode inside a method receiving int[] a and returning Result.
Result best = null;
for (int l = 0; l < a.length; l++) {
    long running = 0;
    for (int r = l; r < a.length; r++) {
        running += a[r];
        Result candidate = new Result(running, l, r);
        best = best == null ? candidate : better(best, candidate);
    }
}
// If empty array, return EMPTY per the explicit contract.
~~~

The snippet above is **not a standalone Java class**; it only illustrates a reference test oracle. There are `n(n + 1) / 2` non-empty subarrays in an array of length `n`. Updating `running` as `r` advances enumerates and sums all slices in **`Θ(n²)`** time and `O(1)` extra state (excluding temporary result objects).

Recomputing each slice's sum from scratch with a third loop per `(L, R)` pair would worsen the oracle to `O(n³)`. Maintaining `running` keeps the test oracle `Θ(n²)`.

### Essential Test Cases

| Sequence | Maximum Sum | Range Under Tie-Breaker |
|---|---:|---|
| `[7]` | 7 | `[0,0]` |
| `[-7]` | -7 | `[0,0]` |
| `[1,2,3]` | 6 | `[0,2]` |
| `[-8,-3,-6,-2,-5,-4]` | -2 | `[3,3]` |
| `[0,0,0]` | 0 | `[0,0]` |
| `[2,-2,2]` | 2 | `[0,0]` |
| `[-1,0,-1]` | 0 | `[1,1]` |
| `[1,-1,1,-1,1]` | 1 | `[0,0]` |
| `[0,1,0]` | 1 | `[0,1]` |
| `[-2,1,-3,4,-1,2,1,-5,4]` | 6 | `[3,6]` |

Testing these cases catches bugs: mishandling single-element arrays, returning `0` on all-negatives, off-by-one indices, inconsistent tie-breaking, omitting crossing slices, or summing in `int`.

**Randomized cross-checking:** generate small arrays of length `0..12` with values `-5..5`; both recursive and Kadane results must match brute force on `sum`, `left`, and `right` under the same empty-array contract. Large arrays are unnecessary for boundary bugs, though needed for performance benchmarking.

## 10. Kadane's Linear Algorithm and Trade-Offs

**Kadane's algorithm** applies dynamic programming keyed by the ending position of the slice. Define:

`ending[i]` = maximum sum of a non-empty subarray **ending exactly at `i`**.

For `i ≥ 1`:

**`ending[i] = max(a[i], ending[i − 1] + a[i])`**,

with `ending[0] = a[0]`. At each index, the best subarray ending at `i` either starts fresh at `i` or appends `a[i]` to the best subarray ending at `i − 1`. The global answer is the maximum across all `ending[i]`.

Each element is processed once, yielding **`Θ(n)`** time and **`Θ(1)`** auxiliary state if keeping only the running state. To recover indices, track the start index of the current ending subarray and update the global best as needed. If tie-breaking is required, keep the rule consistent; the sample code does so.

### Comparing the Two Approaches

| Criterion | Divide and Conquer with Crossing Scan | Kadane |
|---|---|---|
| Core idea | Best left, best right, best boundary-crossing | Best subarray ending at each index |
| Time | **`Θ(n log n)`** | **`Θ(n)`** |
| Active auxiliary space | **`O(log n)`** for recursion; no array copying | **`O(1)`** state |
| Can return indices? | Yes; carry sum and endpoints through recursion | Yes; track start of active run |
| Handles all-negative? | Yes if both crossing halves are non-empty and base case is sound | Yes if initialized to first element, not `0` |
| Pedagogical focus | Divide-conquer-combine, crossing proof, recurrence | Dynamic programming, single-pass optimum, state |
| Practical use | Demonstrating divide and conquer or extending to segment structures | Single-pass static max subarray, usually preferred |

**Never claim `O(n log n)` beats `O(n)`** among standard algorithms. If you only need the maximum subarray once on a sequential array, Kadane achieves a strictly better bound. The primary value of the divide-and-conquer solution lies in its design pattern and extensibility to problems that **merge half-range summaries**.

## 11. Extension: Merging Four Summary Fields to Achieve `O(n)`

Another divide-and-conquer variant **avoids scanning the crossing region at every level**. Instead, each node returns four values:

1. **Total:** sum of the entire slice.
2. **Prefix:** maximum sum of a non-empty prefix starting at the slice start.
3. **Suffix:** maximum sum of a non-empty suffix ending at the slice end.
4. **Best:** maximum sum of any non-empty subarray inside the slice.

Given left half `A` and right half `B`:

- `Total(A + B) = Total(A) + Total(B)`.
- `Prefix(A + B) = max(Prefix(A), Total(A) + Prefix(B))`.
- `Suffix(A + B) = max(Suffix(B), Total(B) + Suffix(A))`.
- `Best(A + B) = max(Best(A), Best(B), Suffix(A) + Prefix(B))`.

Each combine takes **`O(1)`** arithmetic operations once both children provide those four values. Hence the recurrence is:

`T(n) = 2T(n/2) + O(1) = Θ(n)`.

This is **a different divide-and-conquer algorithm**, not the cost of the crossing-scan version implemented above. To return **indices** and break ties by `L`/`R`, each `Prefix`/`Suffix`/`Best` field must also carry endpoints and apply a consistent merge rule. Never swap arithmetic formulas and assume indices automatically remain valid.

This four-field merge also forms the basis of a **segment tree for maximum subarray**: each node stores total, best prefix, best suffix, and best subarray; on a point update, only nodes along the leaf-to-root path need updating, typically `O(log n)` steps. Without updates and with only a single query, Kadane remains simpler.

## 12. Extension: Connection to Prefix Sums

Define `P[0] = 0` and `P[i + 1] = P[i] + a[i]`. The sum of closed slice `[L, R]` can be written:

**`S(L, R) = P[R + 1] − P[L]`**.

For each ending position `R`, we want `L ≤ R` minimizing `P[L]`. Thus we can scan left to right, tracking the **minimum prefix value seen prior to the current position**, and subtract it from `P[R + 1]` to get the maximum sum ending at `R`. Taking the best across all `R` yields the answer.

This also runs in **`Θ(n)`** time and can use `O(1)` state without storing the full `P` array. To break ties by smallest `L`, whenever multiple prefixes tie for the minimum value, retain the earliest index. Scanning `R` in increasing order then handles `R` ties consistently.

**Conceptual link:** Kadane optimizes by **ending position**; prefix sums optimize by picking the **starting position with minimum prefix**; divide and conquer optimizes by classifying solutions relative to the **split boundary**. Three perspectives solve the same problem with distinct implementation traits and complexities.

## 13. Common Mistakes and How to Avoid Them

1. **Returning `0` for all-negative arrays when non-empty is required.** Must take the maximum sum among slices with at least one element; the answer can be negative.
2. **Forgetting the boundary-crossing case.** Checking only left and right misses slices like `[4, -1, 2, 1]`.
3. **Joining wrong suffix/prefix.** The crossing slice must use a suffix **ending at `mid`** and a prefix **starting at `mid + 1`**. Internal best slices in each half do not necessarily meet.
4. **Initializing best suffix/prefix sum to `0`.** That allows one side to be empty, violating the definition of crossing both halves.
5. **Copying subarrays at every recursion level.** Increases allocation overhead; pass `lo, hi` and the original array instead.
6. **Boundary index bugs:** left uses `[lo, mid]` and right uses `[mid + 1, hi]`, with no element dropped or double-counted.
7. **Mixing 0-based and 1-based indexing:** Java arrays start at `0`. If 1-based output is required, convert only after solving.
8. **Inconsistent tie-breaking:** when returning indices, two implementations returning different slices of equal sum are not necessarily "wrong" if the spec leaves ties open, yet they will fail to match this lesson's `L`-then-`R` contract.
9. **Using `int` for large sums:** `int` may hold each element, yet their sum can exceed `Integer.MAX_VALUE`. Use `long` for sums.
10. **Forgetting `n = 0` when empty arrays are allowed:** never call `solve(a, 0, -1)`; handle empty arrays via the explicit contract before recursing.
11. **Claiming the standard divide-and-conquer solution is `O(n)` just because it halves `n`:** the crossing scan takes `Θ(n)` per level, giving `Θ(n log n)` total.
12. **Claiming the algorithm always uses `O(n)` auxiliary space:** passing indices keeps active stack space `O(log n)`, though this implementation allocates `O(n)` `Result` objects over the full run.
13. **Comparing an empty-allowing Kadane against a non-empty divide-and-conquer:** they will disagree on all-negative inputs. Align the contracts.
14. **Misusing `equals` on non-record result classes:** Java `record` types compare components automatically. For custom classes without an `equals` override, never rely on `Object.equals` to compare field values.

## 14. Pre-Completion Checklist

- Does the problem ask for a **contiguous subarray** or a non-contiguous subsequence?
- Must the subarray be **non-empty**? How does the API signal an empty array?
- Should it return **indices** or only the sum? On tied sums, what is the tie-breaking rule?
- For `Solve(lo, hi)`, does the base case `lo == hi` return the single element properly?
- When `lo < hi`, do the two halves cover the entire range without overlap?
- Does the combine step take the **left suffix forced to touch `mid`** and the **right prefix forced to touch `mid + 1`**?
- Are all sums computed in **`long`** without overflow over valid inputs?
- Does the candidate selector compare **sum, `L`, `R`** in the exact order consistently across every branch?
- Have you proved the three cases cover all solutions and the recursion terminates?
- Did you account for the `Θ(n)` scan at every level, leading to `Θ(n log n)` time and `O(log n)` recursion space?
- Have you tested single-element, all-negative, all-zero, all-positive, tied optima, and boundary-crossing cases?
- When only a one-off answer on a static array is needed, should you use `Θ(n)` Kadane instead of `Θ(n log n)` divide and conquer?

**Key takeaway:** for the maximum contiguous subarray problem, divide and conquer works because every optimal slice lies wholly on the left, wholly on the right, or **necessarily crosses the split boundary**. The crossing slice combines the **left half's best suffix** and the **right half's best prefix**; scanning these at each level makes the basic solution **`Θ(n log n)`**, whereas Kadane or four-field summary merging achieves **`Θ(n)`**.
