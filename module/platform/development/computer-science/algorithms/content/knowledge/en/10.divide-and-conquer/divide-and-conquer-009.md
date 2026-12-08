# Expressing Cost with Recurrence Relations

> **Topic:** Computer Science Algorithms → Divide and Conquer.  
> **Goal:** Translate a recursive algorithm's structure into a **cost recurrence relation**, explain each component of the recurrence, derive asymptotics using recursion trees, substitution, or the Master theorem under valid conditions, handle odd sizes and uneven splits, and distinguish time from peak memory. Includes standalone Java 17 examples, operation counting, and practice exercises.

## 1. What Does a Recurrence Relation Measure?

In **divide-and-conquer** design, an algorithm typically:

1. **Divides** an input of size `n` into subproblems.
2. **Conquers** each subproblem, often via recursive calls.
3. **Combines** the subproblem results.
4. **Terminates** when reaching a base case small enough to solve directly.

A **recurrence relation** expresses the cost of a problem of size `n` in terms of the costs of smaller subproblems.

Classic example:

`T(n) = 2T(n/2) + c·n`, with `T(1) = d`, when `n` is a power of 2.

Meaning:

- `T(n)`: **total** cost of solving an input of size `n` once.
- `2T(n/2)`: the algorithm solves **two** subproblems, each of size `n/2`.
- `c·n`: cost **outside** the recursive calls, such as splitting, scanning, merging, or copying.
- `T(1) = d`: direct cost of the **base case**; you cannot write only the recursive part and omit termination.

The quantity `T` usually denotes **time**, though it can represent comparisons, additions, element accesses, recursive nodes, or another unit of work. State the **unit being counted** before writing the formula; "cost" does not automatically mean "number of comparisons".

A recurrence relation is a **model derived from the algorithm**; `O(n log n)`, `Θ(n)`, or `O(n²)` are the **analysis results** obtained after solving or bounding the recurrence. Never copy a memorized formula onto code that has different branch counts, child sizes, or combine work.

## 2. General Form and How to Read It

If a call of size `n` spawns `r(n)` subproblems of sizes `n_1, ..., n_r` executed sequentially, total work is typically written as:

`T(n) = T(n_1) + T(n_2) + ... + T(n_r) + f(n)`.

Here `f(n)` is the cost **not already included in the recursive calls**. If you already summed `T(n_i)` and then add work done inside the children again, you **double-count**.

Common patterns:

| Structure | Time Recurrence | Typical Solution |
|---|---|---|
| One call of size `n - 1`, constant work | `T(n) = T(n - 1) + Θ(1)` | `Θ(n)` |
| One call of size `n / 2`, constant work | `T(n) = T(floor(n / 2)) + Θ(1)` | `Θ(log n)` |
| One call of size `n / 2`, scanning `n` elements | `T(n) = T(floor(n / 2)) + Θ(n)` | `Θ(n)` |
| Two calls of size `n / 2`, linear combine | `T(n) = 2T(n / 2) + Θ(n)` | `Θ(n log n)` |
| Two calls of size `n / 2`, constant combine | `T(n) = 2T(n / 2) + Θ(1)` | `Θ(n)` |
| Three calls of size `n / 2`, linear work | `T(n) = 3T(n / 2) + Θ(n)` | `Θ(n^(log₂3))` |
| Two calls of size `n / 2`, `n²` work | `T(n) = 2T(n / 2) + Θ(n²)` | `Θ(n²)` |

These formulas assume constant base-case cost and valid integer sizes; for exact proofs, write `floor`, `ceil`, or restrict `n` to appropriate powers. The `Θ` in the non-recursive term states **both an upper and a lower bound** on that cost; having only an upper bound `O(f(n))` does not automatically justify a tight `Θ` bound for the overall recurrence.

### 2.1. Four Questions to Ask When Reading Code

1. **Which parameter represents input size?** It could be `hi - lo`, tree node count, or levels left to process—not necessarily a variable named `n`.
2. **Which base case terminates recursion?** `n <= 1`, empty range, null tree, or depth 0? A call that fails to reduce size can prevent termination.
3. **How many subcalls execute and what are their exact sizes?** Two sequential calls **both count**, even if they share the same size. Count only one if the code **actually** executes only one call.
4. **What work happens outside recursion?** Array allocation, copying, partitioning, finding midpoints, merging, edge processing... Each must be added to `f(n)` the exact number of times it runs.

**Important:** `T(n)` models the **implemented algorithm**, not merely an abstract mathematical formula. Two implementations solving the same problem—one copying subarrays on every call, the other passing indices—can have very different `f(n)`.

## 3. Deriving a Recurrence Step by Step from Code

Consider the following recursive functions on integer size `n`. They illustrate *synthetic work* rather than directly sorting an array.

### 3.1. Halving and Descending Only One Branch

```text
solve(n):
    if n <= 1: return
    do O(1) work
    solve(floor(n/2))
```

With base cases `T(0) = T(1) = Θ(1)`:

`T(n) = T(floor(n / 2)) + Θ(1)` for `n > 1`.

There are roughly `log₂ n` halvings before reaching `1`, so `T(n) = Θ(log n)`. **Do not** write `2T(n / 2)` just because "we split the input in two"; the code **only recurses on one part**. Binary search is the classic example: check the middle, then pick only the half that can still hold the target.

### 3.2. Halving Yet Scanning the Whole Range at Every Level

```text
solve(n):
    if n <= 1: return
    scan n elements
    solve(floor(n/2))
```

`T(n) = T(floor(n / 2)) + Θ(n)`.

Levels cost roughly `n, n/2, n/4, ...`; this geometric series sums to less than `2n`, giving `T(n) = Θ(n)`. **Having few levels does not make total time logarithmic**: you must sum the cost across every level.

### 3.3. Two Sub-Branches and a Linear Combine Step

```text
solve(lo, hi):
    if hi - lo <= 1: return
    mid = lo + (hi - lo)/2
    solve(lo, mid)
    solve(mid, hi)
    combine two ranges in Θ(hi - lo)
```

Letting `n = hi - lo`:

`T(n) = T(floor(n / 2)) + T(ceil(n / 2)) + Θ(n)` when `n > 1`.

Assuming `n = 2^h` for convenience, both branches have equal size:

`T(n) = 2T(n / 2) + Θ(n)`.

Because each level has **total subrange size `n`** and there are `Θ(log n)` levels, total cost is `Θ(n log n)` when the combine step genuinely performs `Θ(n)` work per internal node. Merge sort with a buffer and two pointers is the standard example.

### 3.4. Two Branches with Non-Constant Pre/Post Work

If every call allocates or copies `n` elements, the non-recursive work can be `Θ(n)` even when "picking `mid`" is `O(1)`. The recurrence must include **preparing child inputs**, **combining outputs**, copying, or scanning—not just the single line before `return`.

Conversely, passing index pairs `[lo, hi)` without copying makes "creating two subranges" cost `O(1)`; do not invent `Θ(n)` unless the code actually scans or copies.

## 4. Java 17 Example: Measuring a Recurrence in Defined Work Units

A recurrence does not have to be measured in milliseconds. You can **assign one unit of work** to a base call, and `n` units to a linear operation at each internal node. The resulting counts are exact and easy to check against the recursion tree.

Save as **`RecurrenceWorkDemo.java`**:

```java
public class RecurrenceWorkDemo {
    // One call of size n/2, each node contributes 1 unit.
    static long oneBranchCalls(int n) {
        if (n <= 1) {
            return 1L;
        }
        return 1L + oneBranchCalls(n / 2);
    }

    // One call of size n/2, each internal node contributes n units.
    static long oneBranchWithScan(int n) {
        if (n <= 1) {
            return 1L;
        }
        return n + oneBranchWithScan(n / 2);
    }

    // Two calls of size floor/ceil(n/2), each internal node contributes n.
    static long balancedMergeWork(int n) {
        if (n <= 1) {
            return 1L;
        }
        int left = n / 2;
        int right = n - left;
        return n + balancedMergeWork(left) + balancedMergeWork(right);
    }

    public static void main(String[] args) {
        int n = 8;
        System.out.println("One branch calls: " + oneBranchCalls(n));
        System.out.println("Half plus scan: " + oneBranchWithScan(n));
        System.out.println("Two branches plus merge: " + balancedMergeWork(n));
    }
}
```

Run:

```bash
javac -encoding UTF-8 RecurrenceWorkDemo.java
java RecurrenceWorkDemo
```

Output:

```text
One branch calls: 4
Half plus scan: 15
Two branches plus merge: 32
```

Explanation:

- `oneBranchCalls(8)` visits sizes `8 → 4 → 2 → 1`: four calls, each contributing `1` → `4`.
- `oneBranchWithScan(8)` totals `8 + 4 + 2 + 1 = 15`.
- `balancedMergeWork(8)` has three internal levels, each totaling `8`: `8 + 8 + 8`, plus `8` base leaves of `1` each → `32`.

**Do not infer actual microseconds/milliseconds from these counts.** They represent **work units under our chosen model**, not wall-clock measurements. The Java code executes real recursive calls to sum them, yet the math simply counts work units without measuring JVM runtime.

`long` also has a finite limit. For huge sizes, the counter can overflow `long`, and recursion can exhaust the stack before counting finishes. The example uses `n = 8`.

## 5. Solving Recurrences with a Recursion Tree

A recursion tree reveals the **number of subproblems per level** and **total cost per level**.

Consider:

`T(n) = 2T(n / 2) + c n`, `T(1) = d`, with `n = 2^h`.

At level `i`:

- There are `2^i` calls.
- Each call handles a problem of size `n / 2^i`.
- Non-recursive cost per internal call is `c · n / 2^i`.
- Total cost of level `i` is `2^i · c · n / 2^i = c n`.

Internal levels are `i = 0, ..., h - 1`: there are `h = log₂ n` levels. There are `n` leaves of size `1`, giving base cost `d n`.

Thus, under this exact model:

`T(n) = c n log₂ n + d n = Θ(n log n)`.

Diagram for `n = 8`:

```text
T(8)             combine cost: 8c
├── T(4)         combine cost: 4c
│   ├── T(2)     combine cost: 2c
│   │   ├── T(1): d
│   │   └── T(1): d
│   └── T(2)     combine cost: 2c
│       ├── T(1): d
│       └── T(1): d
└── T(4)         combine cost: 4c
    ├── T(2)     combine cost: 2c
    │   ├── T(1): d
    │   └── T(1): d
    └── T(2)     combine cost: 2c
        ├── T(1): d
        └── T(1): d
```

Remember to **sum total cost per level**, not merely count depth. A tree of depth `log n` can still have `n` or more leaves.

### 5.1. Example: Single Branch with Linear Scan

`T(n) = T(n / 2) + c n`, `T(1) = d`.

The tree has **one node per level**:

`T(n) = c n + c n/2 + c n/4 + ... + d`.

The scan costs form a geometric series: `cn (1 + 1/2 + 1/4 + ...) < 2cn`, while the root alone costs `cn`, so `T(n) = Θ(n)`. It is not `Θ(n log n)` because **cost per level shrinks**.

### 5.2. When Leaf Cost Dominates

`T(n) = 2T(n / 2) + c`, with `T(1) = d`.

Level `i` has `2^i` nodes, each internal node costing `c`; cost grows down the levels. A full binary tree has `2n - 1` nodes total—`n` leaves and `n - 1` internal nodes—so:

`T(n) = c(n - 1) + d n = Θ(n)`.

Depth is still `Θ(log n)`, yet total work is `Θ(n)` because there are `Θ(n)` nodes.

### 5.3. When Root Cost Dominates

`T(n) = 2T(n / 2) + c n²`.

Total cost at level `i` is:

`2^i · c(n / 2^i)² = c n² / 2^i`.

Level sums form a decreasing geometric series bounded by `2c n²`, while the root itself costs `c n²`. Hence `T(n) = Θ(n²)`.

**Rule of thumb:** compare total cost across levels—growing toward the leaves, roughly constant across levels, or shrinking from the root. That is also the intuition behind the three cases of the Master theorem.

## 6. Solving by Expansion/Iteration and Proof by Induction

For recurrences not requiring the Master theorem, **expanding** repeatedly is often the most direct approach.

### 6.1. One Branch Decreasing by One

`T(n) = T(n - 1) + c`, `T(1) = d`.

Expanding:

`T(n) = T(n - 2) + 2c = ... = T(1) + (n - 1)c = d + (n - 1)c`.

Thus `T(n) = Θ(n)` for positive constants `c, d`.

### 6.2. One Branch Halving

`T(n) = T(n / 2) + c`, `T(1) = d`, `n = 2^h`.

Expanding `h` steps:

`T(n) = T(1) + h c = d + c log₂ n = Θ(log n)`.

With `floor(n / 2)`, step count remains `Θ(log n)` for `n >= 2`; handle base `T(0)` if the code can reach `0`.

### 6.3. Guess-and-Verify (Substitution Method)

For `T(n) = 2T(n / 2) + c n`, to prove `T(n) = O(n log n)`, never write "assume `T(n) = O(n log n)`, so it holds". Write a **concrete inequality** and prove it by induction.

For `n` a power of 2 with `n >= 2`, assume constants `A, B` exist such that:

`T(n / 2) <= A (n / 2) log₂(n / 2) + B (n / 2)`.

Then:

`T(n) <= 2[A (n / 2)(log₂ n - 1) + B n / 2] + c n`  
`= A n log₂ n + B n + (c - A) n`.

Choosing `A >= c` makes the last term non-positive. Together with an appropriate base case, this gives an upper bound of `A n log₂ n + B n`.

To establish `Θ(n log n)`, you also need a lower bound. If combining performs **at least** `c' n` work across each internal level with `c' > 0`, the tree has `log₂ n` internal levels costing at least `c' n` each, yielding `T(n) = Ω(n log n)`.

**Avoid this trap:** proving only `T(n) = O(n log n)` does not imply `Θ(n log n)`. You need a matching lower bound or an exact cost equation.

### 6.4. Managing Bounding Constants at the Base Case

Assuming `T(n) <= A n log₂ n` at `n = 1` gives `0` on the right-hand side, which cannot bound `T(1) > 0`. You can:

- Start the induction at `n >= 2` and verify the base cases separately.
- Use `A n log₂ n + B n`.
- Or use `A n log₂(n + 1)` if convenient and prove suitable constants.

An inductive proof must satisfy both the **base case** and the **inductive step**, not merely asymptotic intuition.

## 7. Master Theorem: When Does It Apply?

Standard form:

`T(n) = a T(n / b) + f(n)`,

where:

- `a >= 1` is the **number of subcalls** (constant),
- `b > 1` is the **size reduction factor** (constant),
- `f(n)` is the non-negative, sufficiently regular cost outside subcalls,
- base cases cost `Θ(1)`.

Set `p = log_b a`. The quantity `n^p` reflects the scale of **leaves** and pure recursive work. Compare `f(n)` against `n^p`.

### Case 1: Leaf Work Dominates

If there exists `ε > 0` such that:

`f(n) = O(n^(p - ε))`,

then under standard Master conditions:

`T(n) = Θ(n^p)`.

Example: `T(n) = 4T(n / 2) + Θ(n)` ⇒ `a = 4`, `b = 2`, `p = log₂ 4 = 2`; `n = O(n^(2 - 1))` ⇒ `T(n) = Θ(n²)`.

### Case 2: All Levels Share the Same Order

If:

`f(n) = Θ(n^p (log n)^q)` for some constant `q >= 0`,

then the extended form of Case 2 gives:

`T(n) = Θ(n^p (log n)^(q + 1))`.

In particular, when `q = 0`:

`f(n) = Θ(n^p)` ⇒ `T(n) = Θ(n^p log n)`.

Example: `T(n) = 2T(n / 2) + Θ(n)` ⇒ `p = 1`, `f(n) = Θ(n)`, yielding `Θ(n log n)`.

### Case 3: Work Near the Root Dominates

If there exists `ε > 0` such that:

`f(n) = Ω(n^(p + ε))`,

**and** the *regularity* condition holds:

`a f(n / b) <= c f(n)` for some constant `c < 1` and sufficiently large `n`,

then:

`T(n) = Θ(f(n))`.

Example: `T(n) = 2T(n / 2) + Θ(n²)` with regular quadratic work outside recursion. With `f(n) = n²`, `2 f(n / 2) = n² / 2`, so picking `c = 1/2` gives `T(n) = Θ(n²)`.

**Never omit the regularity condition in Case 3** when `f(n)` oscillates or behaves irregularly. Knowing only `f(n) = Ω(n^(p + ε))` is insufficient to apply this form of the theorem.

### 7.1. Quick Reference Table

| Recurrence | `a` | `b` | `p = log_b a` | `f(n)` | Result |
|---|---:|---:|---:|---|---|
| `2T(n/2) + n` | 2 | 2 | 1 | `n` | `Θ(n log n)` |
| `2T(n/2) + 1` | 2 | 2 | 1 | `1` | `Θ(n)` |
| `T(n/2) + n` | 1 | 2 | 0 | `n` | `Θ(n)` |
| `4T(n/2) + n` | 4 | 2 | 2 | `n` | `Θ(n²)` |
| `2T(n/2) + n²` | 2 | 2 | 1 | `n²` | `Θ(n²)` |
| `3T(n/2) + n` | 3 | 2 | `log₂3` | `n` | `Θ(n^(log₂3))` |
| `T(n/2) + 1` | 1 | 2 | 0 | `1` | `Θ(log n)` |
| `2T(n/2) + n log n` | 2 | 2 | 1 | `n log n` | `Θ(n log² n)` |

The table assumes exact powers/even splits or standard rounding conventions provably preserving asymptotic order; `+ n` or `+ 1` denotes positive cost of the stated order.

**Key reminder:** the Master theorem does **not** automatically apply to every recursive recurrence. Before plugging in `a, b`, verify that branch count, child sizes, and `f(n)` match the theorem's hypotheses.

### 7.2. Recurrences That Do Not Fit the Three Simple Cases

For instance, `T(n) = 2T(n / 2) + n / log n` (for large `n`) has `f(n)` **slower than `n`**, yet not polynomially slower than `n^(1 - ε)` for any fixed `ε > 0`, nor of Case 2's form with `q >= 0`. Do not force it into Case 1 and conclude `Θ(n)`.

Use a recursion tree, level-by-level summation, or a generalized Master/Akra–Bazzi theorem. Here, level sums take the form `n Σ_{j=1}^{log₂ n} (1 / j)` for powers of 2, yielding `Θ(n log log n)`, not `Θ(n)`.

Variants where `f(n)` has negative log powers, strong oscillations, multiple split ratios, or uneven sizes require other tools rather than a single basic Master table.

## 8. Odd Sizes, `floor`/`ceil`, and Unequal Branches

In Java, `n / 2` on non-negative `int`s is **truncating integer division**. For `n = 7`, `[lo, mid)` and `[mid, hi)` have sizes `3` and `4`, never `3.5`.

The exact recurrence for halving with linear combine is:

`T(n) = T(floor(n / 2)) + T(ceil(n / 2)) + Θ(n)`.

We often write `2T(n / 2) + Θ(n)` when seeking asymptotic bounds after confirming rounding does not affect the order. In merge sort, both branches have size at most `ceil(n / 2)`, giving depth `Θ(log n)`; each level has subrange lengths summing to at most `n`, and merging across most levels totals linear work per level. Hence total time remains `Θ(n log n)` when merging processes all elements.

**Do not round carelessly** if boundaries alter base-case termination, if a branch can get size `0` and recurse endlessly, or if the algorithm behaves specially on non-powers-of-two.

### 8.1. Unequal Fixed-Ratio Splits

Example:

`T(n) = T(n / 3) + T(2n / 3) + Θ(n)`.

Here the two subproblems have **different** sizes, so they do not fit `aT(n / b)` with a **single** uniform child size.

Recursion tree argument:

- At any level, subrange sizes sum to at most `n` since `n/3 + 2n/3 = n`.
- The longest branch shrinks by at most roughly `2n/3` per step, so maximum height is `O(log n)`.
- While internal branches retain many elements, scanning/merging across levels builds a matching lower bound, giving `Θ(n log n)` under standard splitting, linear combine, and constant base cases.

Never substitute `2T(n / 2)` as an **exact equation**. Their asymptotic orders may match, yet that must be **proved**, not treated as the same algorithm.

### 8.2. Quicksort: Data-Dependent Skew

Quicksort partitions a slice of length `n` around a pivot, returning a split position:

`T(n) = T(q) + T(n - q - 1) + Θ(n)`,

where `q` is the number of elements placed left of the pivot. Distinguish:

- **Balanced pivot:** `q ≈ (n - 1) / 2` ⇒ nearly equal branches ⇒ `Θ(n log n)`.
- **Maximally skewed pivot:** `q = 0` or `q = n - 1` ⇒ `T(n) = T(n - 1) + Θ(n)` ⇒ `Θ(n²)`.
- **Random pivot:** `q` is a random variable, requiring an **expectation** recurrence rather than plugging in a fixed `q` and claiming expected time.

When pivots are chosen uniformly at random among positions in a slice of **distinct keys** (standard quicksort model), the expected comparison recurrence is:

`E[C(n)] = (n - 1) + (1 / n) Σ_{q=0}^{n-1} (E[C(q)] + E[C(n - 1 - q)])`.

Under those assumptions, solving yields `E[C(n)] = Θ(n log n)`. **Expectation is not a per-input or per-run guarantee**; any single run can still hit bad partitions.

### 8.3. When Partitioning Has Data-Dependent Cost

If `partition` scans `n` elements once, that is `Θ(n)`. If a specialized structure makes partitioning perform extra work—like re-sorting the slice with another algorithm—include that exact cost in `f(n)`.

When keys have many duplicates, **two-way** partitioning can create severely skewed branches. Three-way quicksort (`<`, `=`, `>`) has a different recurrence on duplicate-heavy inputs. Never transfer one variant's guarantees to another without analyzing it.

## 9. Java 17: Measuring Comparisons in Skewed Quicksort

To expose the worst case clearly, this example intentionally picks the **last element as pivot** with two-way Lomuto partitioning. On an ascending array, the last element is always the maximum of the slice, reducing size by only one element per call.

Save as **`QuickSortCostDemo.java`**:

```java
import java.util.Arrays;

public class QuickSortCostDemo {
    private static long comparisons;

    static void sort(int[] a, int lo, int hi) {
        // Process half-open range [lo, hi).
        if (hi - lo <= 1) {
            return;
        }

        int pivot = a[hi - 1];
        int store = lo;

        for (int j = lo; j < hi - 1; j++) {
            comparisons++;
            if (a[j] <= pivot) {
                swap(a, store, j);
                store++;
            }
        }
        swap(a, store, hi - 1);

        sort(a, lo, store);
        sort(a, store + 1, hi);
    }

    static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5};
        comparisons = 0L;
        sort(a, 0, a.length);
        System.out.println("Sorted: " + Arrays.toString(a));
        System.out.println("Comparisons: " + comparisons);
    }
}
```

Run:

```bash
javac -encoding UTF-8 QuickSortCostDemo.java
java QuickSortCostDemo
```

Stdout:

```text
Sorted: [1, 2, 3, 4, 5]
Comparisons: 10
```

**Why `10`?** Successive partitions compare `4, 3, 2, 1` elements against the pivot. Sum `4 + 3 + 2 + 1 = 10`, matching `n(n - 1) / 2` for `n = 5`.

Comparison recurrence on this input:

`C(n) = C(n - 1) + (n - 1)`, with `C(0) = C(1) = 0`.

Therefore:

`C(n) = (n - 1) + (n - 2) + ... + 1 = n(n - 1) / 2 = Θ(n²)`.

This example **intentionally** pairs a bad pivot policy with a sorted array. Do not infer "quicksort is always `Θ(n²)`"; the result holds for this specific input, pivot rule, and partition scheme. Implementations using random pivots, median-of-three, or three-way partitioning behave differently.

## 10. True Cost in Merge Sort: Counting Operations, Not Just Memorizing Formulas

Merge sort is the classic case with **two recursive calls** and a linear merge. Yet the number of **value comparisons** during a merge can vary with data values; to prove `Θ(n log n)` time cleanly, it is often easier to count **buffer writes**.

When merging two halves of combined length `n`:

- Every element is written to the buffer **exactly once** ⇒ buffer writes equal `n`.
- If both halves are non-empty, comparisons are **at most `n - 1`**, and possibly fewer depending on data.
- Copying the buffer back via `System.arraycopy` or similar also takes `O(n)` work.

Let `W(n)` be the **number of buffer writes** across a full merge sort call on length `n`. With base cases `W(0) = W(1) = 0`:

`W(n) = W(floor(n / 2)) + W(ceil(n / 2)) + n`, for `n >= 2`.

When `n = 2^h`: `W(n) = n log₂ n`. This is an **exact** equation for buffer writes when every merge writes all `n` elements.

### 10.1. Java 17: Operation Counting in Merge Sort

Save as **`MergeSortCostDemo.java`**:

```java
import java.util.Arrays;

public class MergeSortCostDemo {
    private static long comparisons = 0L;
    private static long bufferWrites = 0L;

    static void mergeSort(int[] a) {
        int[] buffer = new int[a.length];
        sort(a, buffer, 0, a.length);
    }

    static void sort(int[] a, int[] buffer, int lo, int hi) {
        if (hi - lo <= 1) {
            return;
        }

        int mid = lo + (hi - lo) / 2;
        sort(a, buffer, lo, mid);
        sort(a, buffer, mid, hi);

        int i = lo;
        int j = mid;
        int k = lo;

        while (i < mid && j < hi) {
            comparisons++;
            if (a[i] <= a[j]) {
                buffer[k++] = a[i++];
            } else {
                buffer[k++] = a[j++];
            }
            bufferWrites++;
        }

        while (i < mid) {
            buffer[k++] = a[i++];
            bufferWrites++;
        }

        while (j < hi) {
            buffer[k++] = a[j++];
            bufferWrites++;
        }

        System.arraycopy(buffer, lo, a, lo, hi - lo);
    }

    public static void main(String[] args) {
        int[] a = {8, 7, 6, 5, 4, 3, 2, 1};
        mergeSort(a);

        System.out.println("Sorted: " + Arrays.toString(a));
        System.out.println("Comparisons: " + comparisons);
        System.out.println("Buffer writes: " + bufferWrites);
    }
}
```

Run:

```bash
javac -encoding UTF-8 MergeSortCostDemo.java
java MergeSortCostDemo
```

Stdout:

```text
Sorted: [1, 2, 3, 4, 5, 6, 7, 8]
Comparisons: 12
Buffer writes: 24
```

**Explaining the numbers:** for eight elements, the tree has three merge levels; each level writes eight elements to the buffer, giving `8 × 3 = 24` writes. On this strictly decreasing array, every merge sees all right-half values smaller than all left-half values; comparison counts across the three levels are `4 + 4 + 4 = 12`. Comparisons **do not necessarily equal buffer writes**.

**Do not equate buffer writes with total runtime:** the code also performs comparisons, pointer updates, call overhead, and array copies back; together those share the same `Θ(n log n)` order. Counters simply illustrate a **precisely countable metric** tying the recurrence to real work.

**Correctness:** a runtime formula is useful only if the algorithm **actually sorts properly**. Merge sort still requires proving both halves sort correctly and merging outputs a sorted, multiset-preserving sequence. Cost analysis never replaces correctness proof.

## 11. Counting Time vs. Counting Peak Memory

This is one of the most important distinctions when inspecting a recursion tree.

### 11.1. Time: Sum Work Across All Branches

If two subcalls execute **sequentially**, total time includes both:

`T(n) = T(left) + T(right) + f(n)`.

Even when `left` and `right` have identical sizes, both calls must run. Summing `T` across the **entire tree** is right for single-threaded execution under appropriate operation costs.

### 11.2. Call Stack: Inspect Only the Active Call Path

If a function runs the **left branch, waits for completion, and only then runs the right branch**, child stack frames **do not coexist**. Stack depth equals the longest root-to-leaf path:

`D(n) = 1 + max(D(left), D(right))`, with `D(1) = 1`.

With balanced halves, `D(n) = Θ(log n)`. Never add `D(left) + D(right)` for sequential branches when analyzing stack space.

If each frame holds `O(1)` local variables, **call stack memory** is `O(D(n))`. Naive two-way quicksort with bad pivots can have `D(n) = Θ(n)`; balanced merge sort has `D(n) = Θ(log n)`.

### 11.3. Space Depends on Allocations and Object Lifetimes

Let `S(n)` be **peak auxiliary memory** while a call executes. If a frame holds a buffer of size `g(n)` **across its recursive calls**, peak memory can follow:

`S(n) = g(n) + max(S(left), S(right))`.

If `g(n) = Θ(n)` (proportional to the current slice) with balanced branches, buffers along one active call path sum to:

`n + n/2 + n/4 + ... = Θ(n)`,

not `Θ(n log n)` merely because the tree has `log n` levels. Conversely, if every frame holds a `Θ(n)` buffer **of full original length `n`** at every depth, peak space can reach `Θ(n log n)`.

If the buffer is allocated **once at the top level** like `mergeSort` above, auxiliary space is `Θ(n)` for the buffer plus `Θ(log n)` for the stack, totaling `Θ(n)`.

**Distinguish clearly:**

- **Total bytes allocated over the entire run:** may sum across the whole tree.
- **Peak live memory:** depends on buffer lifetimes and active call paths.
- **Input/output storage:** specify explicitly whether it counts toward "auxiliary space".
- **Parallel recursion:** when two branches truly run **concurrently**, child memory can be live simultaneously; the sequential `max` formula does not apply directly.

### 11.4. Example: Naive Recursive Fibonacci

For:

```text
fib(n):
    if n <= 1: return n
    return fib(n-1) + fib(n-2)
```

Time satisfies `T(n) = T(n - 1) + T(n - 2) + Θ(1)`, growing exponentially as `Θ(φ^n)` under constant-cost `int` additions for valid `n`.

Yet maximum stack depth is only `Θ(n)`, since every path decreases `n` by at least `1`. Adding **memoization** to avoid recomputing identical states leaves only `n + 1` states, turning time into `Θ(n)` and space into `Θ(n)` for the memo table (plus recursion stack). This shows that the **work tree** and the **active stack path** are distinct concepts.

## 12. Work, Span, and Parallel Algorithms

For parallel divide and conquer, two additional metrics are standard:

- **Work `W(n)`:** total operations summed across all nodes/subcalls.
- **Span `S(n)` (critical-path length):** operations along the longest dependency chain when independent branches run concurrently, ignoring scheduling overhead.

With two subcalls that can execute in **ideal parallelism**:

`W(n) = W(left) + W(right) + f_work(n)`.

Meanwhile, span can be:

`S(n) = max(S(left), S(right)) + f_span(n)`,

not the sum of both branches, **provided** the branches are genuinely independent and post-branch dependencies are modeled properly.

For example, parallel merge sort with independent recursive sorts yet a **still-sequential `Θ(n)` merge step** has:

`S(n) = S(n / 2) + Θ(n) = Θ(n)`,

even though total work remains `Θ(n log n)`. You cannot claim `Θ(log n)` span merely because two branches run in parallel; a large sequential merge creates a long critical path.

If the merge step is also parallelized using another algorithm, recompute `f_span(n)`. Moreover, real systems incur task creation, synchronization, contention, and core-count limits; the "infinite processors" model is a theoretical bound, not a guaranteed real-machine speedup.

## 13. Recurrences That Should Not Be Forced into Master

Not every problem matches `a T(n / b) + f(n)`.

### 13.1. Two Different Subproblem Sizes

`T(n) = T(n / 3) + T(2n / 3) + Θ(n)` must be analyzed via recursion trees, substitution, or a theorem supporting unequal branch ratios. Do not pick `a = 2, b = 2` just because "there are two branches".

### 13.2. Subtractive Reduction

`T(n) = T(n - 1) + Θ(n)` has depth `n` and sum `1 + 2 + ... + n = Θ(n²)`; it is not a constant-fraction `n / b` recurrence.

### 13.3. Data-Dependent Branches

Quicksort's `T(n) = T(q) + T(n - q - 1) + Θ(n)` requires a model for `q` (worst, best, or expected). Knowing one branch is "usually small" is insufficient for a tight Big-O proof.

### 13.4. Multiple Parameters

An algorithm may depend on length `n` and group count `k`, or vertices `V` and edges `E`. That may require:

`T(n, k) = T(n / 2, k) + T(n / 2, k) + Θ(n k)`,

or another multi-parameter recurrence. **Never hide a growing parameter inside a constant** if it varies with the input.

### 13.5. No Guaranteed Size Reduction

Example:

```text
bad(n):
    if n == 1: return
    bad(n)
```

You cannot write `T(n) = T(n) + Θ(1)` and "solve" for a finite runtime: the program **does not terminate**. For a cost recurrence to be meaningful, verify every branch progresses toward a base case.

### 13.6. Massive Call Counts with Overlapping Subproblems

Naive Fibonacci has `T(n) = T(n - 1) + T(n - 2) + Θ(1)`, yet calls repeatedly recompute identical states. Adding memoization changes the work to "each state solved once", so **the time recurrence is no longer the naive call tree**. Never keep the uncached recurrence after introducing caching.

### 13.7. Non-Constant Operation Cost Factors

If operations act on big integers of bit length `L`, addition/multiplication cost can depend on `L`; if reading files, I/O cost depends on block size. State the **cost model**: unit-cost machine word operations, bit complexity, or I/O count. A `Θ(n)` result in one model does not automatically transfer to another.

## 14. Common Recurrences in Divide-and-Conquer Algorithms

| Algorithm / Implementation | Typical Time Recurrence | Result | What to Verify |
|---|---|---|---|
| Recursive binary search | `T(n) = T(n/2) + Θ(1)` | `Θ(log n)` | Follows only one half |
| Array merge sort | `T(n) = 2T(n/2) + Θ(n)` | `Θ(n log n)` | Merge reads/writes all elements |
| Balanced quicksort | `T(n) = 2T(n/2) + Θ(n)` | `Θ(n log n)` | Balanced pivot condition |
| Worst-case quicksort | `T(n) = T(n-1) + Θ(n)` | `Θ(n²)` | Pivot produces one empty branch |
| Karatsuba (big-integer multiplication, digit ops) | `T(n) = 3T(n/2) + Θ(n)` | `Θ(n^(log₂3))` | 3 sub-multiplications, linear digit add/sub |
| Strassen (matrix multiplication) | `T(n) = 7T(n/2) + Θ(n²)` | `Θ(n^(log₂7))` | 7 sub-matrix products, quadratic add/sub |
| Linear scan then recurse on one half | `T(n) = T(n/2) + Θ(n)` | `Θ(n)` | Do not ignore scan cost |
| Traverse all binary tree nodes | `T(n) = T(n_left) + T(n_right) + Θ(1)` | `Θ(n)` | `n_left + n_right = n - 1`, balance unnecessary |

In Karatsuba, Strassen, and multi-digit algorithms, `n` is the **number of digits or matrix dimension**, not the numeric magnitude of the values. If primitive operations on large numbers deviate from word-size assumptions, state that in the analysis.

### 14.1. Why Tree Traversal Does Not Need Balance for `Θ(n)` Time

A function like:

```text
visit(node):
    if node is null: return
    do O(1) work on node
    visit(node.left)
    visit(node.right)
```

visits every node once. With `n` real nodes and `Θ(1)` work per node, total time is `Θ(n)` **even on a skewed tree**. The true recurrence is `T(n) = T(n_left) + T(n_right) + Θ(1)` with `n_left + n_right = n - 1`, without assuming either child has size `n / 2`. However, **stack depth** can still be `Θ(n)` on a skewed tree.

**Takeaway:** sometimes counting total elements or nodes directly is **simpler and more accurate** than forcing a recurrence into an even-split template.

## 15. Sanity-Checking on Small Inputs Before Generalizing

A sound recurrence should agree with hand-counting on small inputs.

### 15.1. Computing a Table

For `T(1) = 1`, `T(n) = 2T(n / 2) + n`, `n = 2^h`:

| `n` | `T(n)` | Calculation |
|---:|---:|---|
| 1 | 1 | Base case |
| 2 | 4 | `2×1 + 2` |
| 4 | 12 | `2×4 + 4` |
| 8 | 32 | `2×12 + 8` |
| 16 | 80 | `2×32 + 16` |

The exact formula is `T(n) = n(log₂ n + 1)` for powers of two `n >= 1`. The table confirms arithmetic for small cases; the **general proof** relies on the recursion tree or induction, never on a table alone.

For `T(1) = 1`, `T(n) = T(n / 2) + n`, `n = 2^h`:

| `n` | `T(n)` |
|---:|---:|
| 1 | 1 |
| 2 | 3 |
| 4 | 7 |
| 8 | 15 |
| 16 | 31 |

The formula is `T(n) = 2n - 1` on powers of two, i.e., `Θ(n)`, despite `Θ(log n)` depth.

### 15.2. Specify Exactly Which Operations Are Counted

In Java, `for (int i = 0; i < n; i++)` visits `n` elements, yet if its body performs an operation on a **string of length `L`**, one iteration is not necessarily `O(1)` in character/bit cost. State the cost model before writing `f(n) = Θ(n)`.

Similarly, a single library call like `Arrays.copyOfRange` **copies elements proportional to slice length**, even though it looks like one line of code. Line count does not reflect operation count.

### 15.3. Checking Which Branches Actually Execute

When code reads:

```text
if condition:
    solve(left)
else:
    solve(right)
```

only **one** of the two branches runs per call, not both. The worst-case time recurrence can be `max(T(left), T(right)) + f(n)` rather than the sum. Conversely, if code reads:

```text
solve(left)
solve(right)
```

**both** calls execute, so both must be summed. Distinguishing `if/else` from two sequential calls is an essential check.

## 16. Common Mistakes When Writing and Solving Recurrences

### Mistake 1. Omitting Split/Combine Cost

Writing `T(n) = 2T(n / 2) + O(1)` for merge sort when the code merges/copies `n` elements. **Fix:** include the `Θ(n)` combine step.

### Mistake 2. Miscounting Branches

Writing `2T(n / 2)` for binary search even though only one half runs. **Fix:** use `T(n / 2) + Θ(1)`.

### Mistake 3. Dropping `floor`/`ceil` Without Checking Edges

For `n = 3`, two branches have lengths `1` and `2`, not two branches of `1.5`. **Fix:** write the exact recurrence with `floor`/`ceil`; simplify only after justifying asymptotic equivalence.

### Mistake 4. Confusing Depth with Total Time

Merge sort's tree has depth `Θ(log n)` yet each level processes `Θ(n)` work total, giving `Θ(n log n)`, not `Θ(log n)`.

### Mistake 5. Confusing Time with Stack Space

For two **sequential** branches, time sums both; the call stack holds only frames along **one active call path**. Summing all nodes for stack space wildly overestimates memory.

### Mistake 6. Misapplying the Master Theorem

`T(n) = T(n / 3) + T(2n / 3) + Θ(n)` lacks a uniform `n / b` size across branches. `T(n) = T(n - 1) + Θ(n)` is not fractional division either. **Fix:** use recursion trees, substitution, or an appropriate generalized theorem.

### Mistake 7. Dropping the Regularity Condition

In Master Case 3, knowing `f(n)` exceeds `n^p` by a polynomial factor is not enough when `f(n)` is irregular. Verify `a f(n / b) <= c f(n)` for some `c < 1`.

### Mistake 8. Confusing Upper Bounds with Tight Bounds

Knowing only `f(n) = O(n)` does not let you replace it with `f(n) = Θ(n)` and claim tight bounds everywhere. **Fix:** find a matching lower bound or an operation guaranteed to run.

### Mistake 9. Omitting Base Cases and Termination

Without valid `T(1)`/`T(0)`, a recurrence is incomplete. Non-shrinking recursion may never terminate, rendering any finite Big-O meaningless for that execution.

### Mistake 10. Using the Same Symbol for Different Metrics

`T(n)` counts comparisons while `S(n)` counts peak memory; you cannot add them directly. A recurrence for call count does not automatically equal a recurrence for milliseconds.

### Mistake 11. Mis-analyzing Memoization

Naive Fibonacci repeats states; once cached, each state runs once. Analyze the state graph or DP table rather than reusing the naive call-tree recurrence.

### Mistake 12. Assuming Halving Is Always Fast

If each internal node does `Θ(n²)` work or spawns too many branches, total time can be `Θ(n²)` or worse. Divide-and-conquer efficiency depends on **branch count, branch sizes, and non-recursive work alike**.

## 17. Practice Exercises and Answers

### Exercise A: Two Branches, Constant Combine

A function splits an array in two halves, calls both branches, and does `Θ(1)` non-recursive work per node, with constant base cases. Write the recurrence and find the time order.

**Answer:** `T(n) = 2T(n / 2) + Θ(1)`, `T(1) = Θ(1)` for powers of two. The tree has `Θ(n)` nodes, so `T(n) = Θ(n)`.

### Exercise B: Halving Yet Scanning Everything

Each call scans `n` elements, then recurses only on the first half. Result?

**Answer:** `T(n) = T(floor(n / 2)) + Θ(n)` ⇒ `Θ(n)` because level costs are `n + n/2 + n/4 + ...`.

### Exercise C: Three Half-Size Branches

A function makes **three** calls on inputs of length `n / 2` and performs `Θ(n)` non-recursive work.

**Answer:** `T(n) = 3T(n / 2) + Θ(n)`; with `p = log₂ 3 ≈ 1.585`, `f(n) = O(n^(p - ε))` for some `ε > 0`, so Master Case 1 gives `Θ(n^(log₂ 3))`.

### Exercise D: Two Branches and Quadratic Combine

A function calls both halves and then runs two nested loops over `n` elements with constant work per pair.

**Answer:** `T(n) = 2T(n / 2) + Θ(n²)`. Master Case 3 applies with `f(n) = n²` (regularity: `2 f(n / 2) = f(n) / 2`), giving `Θ(n²)`.

### Exercise E: Last-Pivot Quicksort on Ascending Input

For `n = 6` distinct ascending keys, how many pivot comparisons does last-element Lomuto perform? What is the recurrence?

**Answer:** `5 + 4 + 3 + 2 + 1 = 15` comparisons; `C(n) = C(n - 1) + (n - 1)`, `C(0) = C(1) = 0`, giving `Θ(n²)`.

### Exercise F: Extended Master Case 2

Given `T(n) = 2T(n / 2) + n log n`, what is `p` and the result under extended Case 2?

**Answer:** `a = 2, b = 2, p = 1`, `f(n) = Θ(n^p log n)` with `q = 1`, so `T(n) = Θ(n log² n)`.

### Exercise G: Uneven Split

`T(n) = T(n / 3) + T(2n / 3) + Θ(n)`. Why can we not directly plug `a = 2, b = 2` into Master?

**Answer:** the two branches have **different** sizes; you cannot accurately write two calls of equal size `n / 2`. A tree analysis proves `Θ(n log n)` under the stated split ratio and linear combine cost, yet that requires its **own proof**.

### Exercise H: Time and Stack of Two Sequential Branches

Given `T(n) = 2T(n / 2) + Θ(n)` with two **sequential** calls, `O(1)` locals per frame, and a single shared buffer allocated once outside recursion:

**Answer:** time `Θ(n log n)`; stack `Θ(log n)` frames; shared buffer `Θ(n)` if sized to input; total auxiliary space `Θ(n)`. Do not sum stack frames of both branches as if they ran concurrently.

### Exercise I: Merge Sort Write Recurrence

For `n = 16 = 2⁴`, every merge writes the exact slice length to the buffer, with zero writes at leaves. How many buffer writes occur?

**Answer:** `W(n) = 2W(n / 2) + n`, `W(1) = 0`; `W(16) = 16 log₂ 16 = 16 × 4 = 64`.

### Exercise J: Distinguishing Sort and Select

One algorithm sorts the whole array with merge sort in `Θ(n log n)`; another finds only the `k`-th largest using a size-`k` min-heap in `O(n log(k + 1))`. When `k = 1`, how do they compare?

**Answer:** finding the maximum takes a single scan in `Θ(n)` time and `O(1)` space without full sorting. It is a different problem and does not contradict the `Ω(n log n)` lower bound for **full comparison sorting**.

## 18. Pre-Conclusion Complexity Checklist

1. **Identify `n`:** slice length, node count, digit count, or another size; are there extra parameters to track?
2. **Identify the metric:** time, comparisons, writes, call count, live memory, or parallel span?
3. **State base cases:** `T(0)`/`T(1)` and termination; verify every subcall strictly shrinks size.
4. **Count actual branches:** how many subcalls run per invocation? Is `if/else` choosing one branch or do two calls run sequentially?
5. **Write exact sizes:** `floor`, `ceil`, skewed branches, data-dependent `q`, and odd `n`.
6. **Count `f(n)`:** all non-recursive work—splitting, partitioning, merging, copying, allocations, and sub-structure overhead.
7. **Pick the solving method:** expansion for one branch; recursion tree for level-by-level cost; substitution to prove; Master **only when shape and conditions match**.
8. **State assumptions:** bounds on `n`, equal sizes, word-RAM model, randomized expectation, data properties.
9. **Separate time and space:** sum branches for time; inspect active path and buffer lifetimes for space.
10. **Prove the claimed order:** claiming `Θ` requires both upper and lower bounds. If only an upper bound holds, report `O` honestly.
11. **Check small inputs:** test `n = 1, 2, 4, 8` or skewed inputs to catch wrong branch counts or base costs.
12. **Match model to real code:** changing splits, buffer allocation, memoization, call order, or parallelism changes the recurrence.

**Key takeaway:** expressing cost with a recurrence relation means **accurately reading the algorithm's actual work structure**: number of subcalls, size of each subcall, and non-recursive work. Recursion trees and the Master theorem are tools for **solving**, not substitutes for **formulating** the recurrence. In divide and conquer, always check **whether you are counting total work, stack depth, or peak memory** before drawing conclusions.
