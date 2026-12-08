# Verifying Optimization Hypotheses Using Counterexamples and Baseline Solutions

## 1. Dynamic programming optimization: faster only when still correct

When solving a **Dynamic Programming (DP)** problem, we often have a slow yet correct baseline recurrence, such as:

\[
dp[i]=\min_{0\le j<i}\{dp[j]+w(j,i)\}.
\]

If we must check every `j<i` for each `i`, the total number of transition evaluations is roughly `n(n-1)/2`, or **`O(n²)`**. To speed it up, we might be tempted to:

- Search only within a narrower index range.
- Believe the best index `j` increases with `i`.
- Use a monotonic deque, segment tree, or Convex Hull Trick to find the min faster.
- Apply divide and conquer over optimal decision positions.
- Keep only one DP row instead of the full table.
- Discard candidates that look no longer needed.

Yet **every optimization changes how computation happens or what information is retained**. If applicability conditions are unproven, the "faster" approach can skip the right solution and return a plausible-looking wrong answer.

This lesson presents a rigorous verification workflow:

1. Write a **baseline/reference solution** whose states and transitions match the problem specification directly.
2. State the optimization hypothesis as a **testable and falsifiable** property.
3. Find a **small counterexample**, consisting of an input and two conflicting outputs.
4. Cross-check against the baseline, inspecting intermediate states, decision indices, and boundary conditions.
5. Deploy an optimization only after **proving applicability conditions**, followed by differential testing across multiple data classes.

**Principle:** a million passing test cases do not replace a general proof; yet **one valid counterexample suffices to refute a hypothesis**.

## 2. Foundational example: DP on a directed acyclic graph

Consider states `0,1,\ldots,n-1`, starting at state `0` with cost `0`. Transitions are allowed from **every `j<i`** to `i`, and edge `j→i` has integer weight `w[j][i]`. Find the minimum path cost from `0` to each `i`.

The graph has edges only in **increasing index order**, so it is acyclic. Edge weights can be negative; because there are no cycles, index-ordered DP remains valid as long as sums stay within numeric bounds.

Definition:

> `dp[i]` = minimum total cost of a path from `0` to exact `i`.

**Base case:**

\[
dp[0]=0.
\]

**Transition:**

\[
dp[i]=\min_{0\le j<i}\{dp[j]+w[j][i]\},\qquad i\ge1.
\]

For reconstruction, store:

\[
parent[i]=\arg\min_{0\le j<i}\{dp[j]+w[j][i]\}.
\]

When multiple `j` tie for the best cost, this example picks the **smallest index `j`** for deterministic results. This is a tie-breaking policy, not a necessary condition for optimal cost correctness.

### Baseline solution `O(n²)`

```text
dp[0] = 0
parent[0] = -1

for i = 1..n-1:
    no best candidate yet
    for j = 0..i-1:
        candidate = dp[j] + w[j][i]
        if no candidate yet or candidate < best:
            best = candidate
            bestJ = j
    dp[i] = best
    parent[i] = bestJ
```

Total edge evaluations:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}2.
\]

Thus DP computation takes **`O(n²)`**. If storing the whole input matrix `w`, input size is **`O(n²)`**; arrays `dp` and `parent` alone take **`O(n)`** memory.

**Why is this a trustworthy baseline?** Every path to `i` has a last edge `j→i` with `j<i`. Assuming the best cost to `j` is already correct, adding the final edge and taking the min over **all** `j` cannot miss any valid candidate through an unproven assumption.

This serves as the reference standard to check a faster method. Still, the baseline itself must also be **proven and tested**; never assume it is infallible merely because it is slow.

## 3. A plausible-sounding but false hypothesis

Suppose after solving `dp[i-1]`, we know `parent[i-1]`. Someone might propose the hypothesis:

> **Hypothesis H:** As `i` increases, the optimal predecessor index is nondecreasing, i.e., `parent[i]\ge parent[i-1]`. Hence when computing `dp[i]` we only need to check `j\ge parent[i-1]`.

If H held, one might try optimizations built on **optimal-position monotonicity**. Yet **H is false for arbitrary cost matrices `w[j][i]`**.

### A 4-state counterexample

Let `n=4`. Valid edge costs for `j<i` are:

| Edge | Cost |
|---|---:|
| `0→1` | 0 |
| `0→2` | 10 |
| `1→2` | 0 |
| `0→3` | 0 |
| `1→3` | 10 |
| `2→3` | 10 |

All costs are **nonnegative**. No negative weights or overflow are needed to trigger the failure.

Computing with the baseline:

- `dp[0]=0`.
- `dp[1]=dp[0]+0=0`, so `parent[1]=0`.
- `dp[2]=min(dp[0]+10,dp[1]+0)=min(10,0)=0`, so `parent[2]=1`.
- `dp[3]=min(dp[0]+0,dp[1]+10,dp[2]+10)=min(0,10,10)=0`, so `parent[3]=0`.

Result table:

| i | True `dp[i]` | True `parent[i]` |
|---:|---:|---:|
| 0 | 0 | -1 |
| 1 | 0 | 0 |
| 2 | 0 | 1 |
| 3 | 0 | 0 |

Notice `parent[2]=1` yet `parent[3]=0`: **the optimal index drops from `1` back to `0`**. This is a direct counterexample to H.

If using the **unproven search restriction**, when computing `i=3` we only check `j\ge parent[2]=1`:

```text
Skipped candidate:
  j=0: dp[0] + w[0][3] = 0 + 0 = 0  (OPTIMAL)

Remaining candidates checked:
  j=1: dp[1] + w[1][3] = 0 + 10 = 10
  j=2: dp[2] + w[2][3] = 0 + 10 = 10

Wrong result: dp[3] = 10 instead of 0.
```

The danger is that **up to `i=2`, everything is correct**. If testing only cases smaller than `4`, or randomly generating inputs where optimal indices happen not to decrease, the bug stays hidden.

### Where did the reasoning go wrong?

That `j=1` was best for `i=2` **does not imply** `j=0` will stay worse for all subsequent `i`. Edge cost `w[j][i]` varies with both `j` and `i`. A once-bad candidate can become optimal when the destination changes.

**Increasing index `i`** does not imply **increasing optimal index `parent[i]`**. Never generalize a pattern observed on examples into a universal law.

Note: the shortcut "check only `j\ge parent[i-1]`" here is an **unproven heuristic shortcut**, not a valid Divide-and-Conquer DP optimization. Just because a loop checks fewer candidates on some inputs neither guarantees better than `O(n²)` worst-case time nor guarantees correctness.

## 4. Stating a hypothesis in falsifiable form

Good verification starts with **a precise statement**. Never write "results probably grow smoothly" or "a deque should probably work."

Instead, write:

\[
H:\quad \forall i\in\{2,\ldots,n-1\},\quad opt[i-1]\le opt[i].
\]

Where `opt[i]` is **the index `j` chosen under a fixed tie-breaking policy** when optimizing `dp[i]`.

For H to be meaningful, lock down:

1. **Input domain:** is `w` arbitrary or constrained by a specific formula/property?
2. **Indices and search domain:** `j<i`, `j\le i`, or `j` in another segment?
3. **Objective:** `min` or `max`; any secondary constraints?
4. **Tie-breaking policy:** if multiple `j` achieve the same min, pick smallest index, largest index, or another convention?
5. **Property to prove:** monotonicity within **one DP row**, across **states in the same layer**, or across multiple layers?
6. **Consequence if H fails:** which candidate is dropped, which answer turns wrong?

### What makes a counterexample valuable?

A counterexample should be independently reproducible:

```text
Input:
  n = 4
  w[0][1]=0, w[0][2]=10, w[1][2]=0
  w[0][3]=0, w[1][3]=10, w[2][3]=10

Baseline:
  dp = [0,0,0,0]
  parent = [-1,0,1,0]

Shortcut assuming nondecreasing opt:
  dp = [0,0,0,10]
  parent = [-1,0,1,1]

First mismatch:
  i = 3; candidate j=0 is skipped, losing cost 0.
```

Do not just write "the algorithm is wrong." State clearly **which hypothesized condition breaks**, **the first iteration producing a discrepancy**, **the true answer**, and **the wrong output**.

Also avoid **invalid counterexamples**: if a problem enforces that `w` satisfies the Monge property or a specific inequality, never use an arbitrary matrix violating those constraints to refute an algorithm designed strictly under those constraints. A counterexample must **lie inside the input domain of the hypothesis under test**.

## 5. Baseline, differential testing, and brute force

**The baseline** is the clearest computation still fast enough for small data. For DP over increasing-index DAGs, the nested loop checks **all** `j<i`. It needs no advance knowledge of monotonicity, convexity, slope order, or candidate pruning.

A solid verification pipeline has three layers:

- **Layer 1: prove or derive from definitions.** Why is the baseline DP recurrence right? Are any predecessors missing? Are base cases right?
- **Layer 2: independent verification at tiny scale.** Enumerate all increasing-index paths from `0`, sum costs, and take the min. This is **structurally different** from table-filling DP, reducing the risk of shared bugs.
- **Layer 3: differential testing.** Run both **baseline** and **optimized** on the same input; compare `dp`, decision indices, and final answers, especially the first diverging state.

### Brute-forcing paths as a second oracle

For very small `n`, we can enumerate every index sequence:

\[
0=i_0<i_1<\cdots<i_t=i
\]

and compute:

\[
w[i_0][i_1]+w[i_1][i_2]+\cdots+w[i_{t-1}][i_t].
\]

Take the minimum across all paths to `i`. This grows exponentially and is not for large `n`, yet is very helpful for verifying the **baseline itself**.

Never check only `dp[n-1]`. One version might miscompute intermediate states while coincidentally matching at the final answer. Comparing all `dp[0..n-1]` finds the **first point of divergence**, making it easy to shrink counterexamples and diagnose root causes.

### Recommended testing sequence

1. Check minimal cases: `n=1`, `n=2`, all costs `0`, many tied candidates.
2. Add alternating large/small costs, negative costs if allowed by contract, and optimal paths that jump directly.
3. Run brute force and baseline on small `n`.
4. Run baseline and optimized on medium `n`.
5. Generate random cases **with a fixed seed** for reproducibility.
6. Upon finding a discrepancy, record the input, both outputs, the first differing state, and the skipped candidates.
7. Shrink the counterexample: remove states, simplify weights, replace large numbers with small ones while preserving the discrepancy.
8. After fixing, keep the old counterexample as a **regression test** so the bug never returns.

**Differential testing is powerful, yet is not a proof.** If all random cases pass, we only know "no counterexample was found in the tested set." In particular, optimization properties like Monge, quadrangle inequality, or monotone opt are structural properties of an entire **data family**; they cannot be concluded from a handful of passing samples.

## 6. A genuinely valid optimization: exploiting separable costs

To see the difference between "guessing monotonicity" and "deriving algebraically," consider a **narrower input contract**:

\[
w[j][i]=fee[j]+base[i]\qquad (j<i).
\]

Where:

- `fee[j]` is a surcharge **depending only on predecessor `j`**.
- `base[i]` is a cost **depending only on target `i`**.
- Every edge `j→i` with `j<i` exists.
- Added values may be negative; numeric overflow must be checked.

Then:

\[
\begin{aligned}
dp[i]
&=\min_{0\le j<i}\{dp[j]+fee[j]+base[i]\}\\
&=base[i]+\min_{0\le j<i}\{dp[j]+fee[j]\}.
\end{aligned}
\]

Define:

\[
bestPrefix[i]=\min_{0\le j<i}\{dp[j]+fee[j]\}.
\]

We can maintain the **prefix minimum value** and achieving index while scanning `i` left to right. After computing `dp[i]`, add candidate `dp[i]+fee[i]` to the prefix min **for future states**.

Pseudocode:

```text
dp[0] = 0
bestValue = dp[0] + fee[0]
bestIndex = 0

for i = 1..n-1:
    dp[i] = base[i] + bestValue
    parent[i] = bestIndex

    newKey = dp[i] + fee[i]
    if newKey < bestValue:
        bestValue = newKey
        bestIndex = i
```

Here:

- **No assumption that `parent[i]` increases** is needed to drop candidates.
- Only the invariant `bestValue=min_{j<i}(dp[j]+fee[j])` is required.
- On ties, strict `<` keeps the **earlier index**, matching the baseline scanning `j` ascending.
- Total time for `n` states is **`O(n)`**, memory `O(n)` to store `dp,parent`, or even less if only the final value is needed.

**Very important note:** the optimized version is valid **only for separable costs**, not for an arbitrary matrix `w`. If input supplies only `long[][] w` without proving `w[j][i]=fee[j]+base[i]`, never apply this formula.

### Example where the best state changes

Using:

```text
base = [0, 5, 2, 7, 1]
fee  = [8, -10, 4, -3, 0]

dp[0] = 0
initial best = dp[0] + fee[0] = 8, index=0

i=1: dp[1] = 5 + 8 = 13
     key(1) = 13 - 10 = 3  -> best=3, index=1

i=2: dp[2] = 2 + 3 = 5
     key(2) = 5 + 4 = 9   -> keep best=3

i=3: dp[3] = 7 + 3 = 10
     key(3) = 10 - 3 = 7  -> keep best=3

i=4: dp[4] = 1 + 3 = 4
```

Result `dp=[0,13,5,10,4]` and `parent=[-1,0,1,1,1]`, matching the `O(n²)` baseline on the matrix constructed from `fee[j]+base[i]`.

The validity of this optimization **does not come from coincidental test passes**. Algebraic equivalence proves every candidate differs solely by a **fixed key `dp[j]+fee[j]`**, so a prefix min suffices. Testing merely checks whether the implementation obeys the proof.

## 7. Complete Java 17+: counterexample, baseline, and conditionally valid optimization

The program below has four parts:

1. `baseline(long[][] w)`: solves the exact original DP on a full cost matrix.
2. `unprovedShortcut(long[][] w)`: **deliberately wrong**; checks only `j>=parent[i-1]`. Used solely to **demonstrate the counterexample**, never as a production solution.
3. `separableWeights(base,fee)`: generates a matrix genuinely having the form `fee[j]+base[i]`.
4. `optimizedSeparable(base,fee)`: solves via **`O(n)` prefix min** and cross-checks against baseline.

The code also generates **400 fixed-seed cases** inside the separable-cost family, comparing both `dp` and `parent`. Generated values are small to avoid overflow in tests.

**Example contract:** at least one state; every edge `j<i` exists; `dp[0]=0`; `long` costs; if addition exceeds `long`, `Math.addExact` throws instead of returning wrong results. Baseline checks for a square matrix, ignoring entries on or below the diagonal.

Save as **`DpOptimizationAssumptionDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class DpOptimizationAssumptionDemo {
    private DpOptimizationAssumptionDemo() {
    }

    public record Result(long[] dp, int[] parent) {
    }

    private static void checkMatrix(long[][] weight) {
        Objects.requireNonNull(weight, "weight");
        if (weight.length == 0) {
            throw new IllegalArgumentException("empty graph");
        }
        int n = weight.length;
        for (long[] row : weight) {
            if (row == null || row.length != n) {
                throw new IllegalArgumentException(
                    "weight matrix must be square"
                );
            }
        }
    }

    private static void checkSeparate(long[] base, long[] fee) {
        Objects.requireNonNull(base, "base");
        Objects.requireNonNull(fee, "fee");
        if (base.length == 0 || base.length != fee.length) {
            throw new IllegalArgumentException(
                "base and fee must have equal positive length"
            );
        }
    }

    // O(n^2): checks all predecessors j < i, no monotone-opt assumption.
    public static Result baseline(long[][] weight) {
        checkMatrix(weight);
        int n = weight.length;
        long[] dp = new long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        dp[0] = 0L;

        for (int i = 1; i < n; i++) {
            boolean found = false;
            long best = 0L;
            int bestJ = -1;

            for (int j = 0; j < i; j++) {
                long candidate = Math.addExact(
                    dp[j], weight[j][i]
                );

                if (!found || candidate < best) {
                    found = true;
                    best = candidate;
                    bestJ = j;
                }
            }

            dp[i] = best;
            parent[i] = bestJ;
        }

        return new Result(dp, parent);
    }

    // DELIBERATELY WRONG on arbitrary matrices.
    // Only demonstrates that nondecreasing-opt hypothesis can fail.
    public static Result unprovedShortcut(long[][] weight) {
        checkMatrix(weight);
        int n = weight.length;
        long[] dp = new long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        int lastBestIndex = 0;
        for (int i = 1; i < n; i++) {
            boolean found = false;
            long best = 0L;
            int bestJ = -1;

            // Unproven assumption: skips j < lastBestIndex.
            for (int j = lastBestIndex; j < i; j++) {
                long candidate = Math.addExact(
                    dp[j], weight[j][i]
                );

                if (!found || candidate < best) {
                    found = true;
                    best = candidate;
                    bestJ = j;
                }
            }

            dp[i] = best;
            parent[i] = bestJ;
            lastBestIndex = bestJ;
        }

        return new Result(dp, parent);
    }

    // Builds a matrix of the exact separable-cost family:
    // weight[j][i] = fee[j] + base[i], for j < i.
    public static long[][] separableWeights(
            long[] base, long[] fee) {
        checkSeparate(base, fee);
        int n = base.length;
        long[][] weight = new long[n][n];

        for (int j = 0; j < n; j++) {
            for (int i = j + 1; i < n; i++) {
                weight[j][i] = Math.addExact(
                    fee[j], base[i]
                );
            }
        }
        return weight;
    }

    // O(n) for the separable-cost family, without building a matrix.
    public static Result optimizedSeparable(
            long[] base, long[] fee) {
        checkSeparate(base, fee);
        int n = base.length;
        long[] dp = new long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        dp[0] = 0L;
        long bestKey = Math.addExact(dp[0], fee[0]);
        int bestIndex = 0;

        for (int i = 1; i < n; i++) {
            dp[i] = Math.addExact(base[i], bestKey);
            parent[i] = bestIndex;

            long key = Math.addExact(dp[i], fee[i]);
            if (key < bestKey) {
                bestKey = key;
                bestIndex = i;
            }
        }

        return new Result(dp, parent);
    }

    private static boolean nondecreasingOptimalIndices(
            int[] parent) {
        for (int i = 2; i < parent.length; i++) {
            if (parent[i] < parent[i - 1]) {
                return false;
            }
        }
        return true;
    }

    private static boolean sameResult(Result a, Result b) {
        return Arrays.equals(a.dp(), b.dp())
            && Arrays.equals(a.parent(), b.parent());
    }

    public static void main(String[] args) {
        long[][] counterexample = {
            {0, 0, 10, 0},
            {0, 0, 0, 10},
            {0, 0, 0, 10},
            {0, 0, 0, 0}
        };

        Result original = baseline(counterexample);
        Result shortcut = unprovedShortcut(counterexample);

        System.out.println("Counterexample baseline dp: "
            + Arrays.toString(original.dp()));
        System.out.println("Counterexample baseline parent: "
            + Arrays.toString(original.parent()));
        System.out.println("Counterexample shortcut dp: "
            + Arrays.toString(shortcut.dp()));
        System.out.println("Counterexample shortcut parent: "
            + Arrays.toString(shortcut.parent()));
        System.out.println("Monotone-opt hypothesis holds: "
            + nondecreasingOptimalIndices(original.parent()));

        long[] base = {0, 5, 2, 7, 1};
        long[] fee = {8, -10, 4, -3, 0};

        Result slow = baseline(separableWeights(base, fee));
        Result fast = optimizedSeparable(base, fee);

        System.out.println("Separable baseline dp: "
            + Arrays.toString(slow.dp()));
        System.out.println("Separable optimized dp: "
            + Arrays.toString(fast.dp()));
        System.out.println("Separable optimized parent: "
            + Arrays.toString(fast.parent()));
        System.out.println("Separable same dp and parent: "
            + sameResult(slow, fast));

        Random random = new Random(232L);
        int checked = 0;

        for (int trial = 0; trial < 400; trial++) {
            int n = 1 + random.nextInt(10);
            long[] randomBase = new long[n];
            long[] randomFee = new long[n];

            for (int i = 0; i < n; i++) {
                randomBase[i] = random.nextInt(21) - 10;
                randomFee[i] = random.nextInt(21) - 10;
            }

            Result expected = baseline(
                separableWeights(randomBase, randomFee)
            );
            Result actual = optimizedSeparable(
                randomBase, randomFee
            );

            if (!sameResult(expected, actual)) {
                throw new AssertionError(
                    "Mismatch at trial " + trial
                );
            }
            checked++;
        }

        System.out.println("Random separable checks: " + checked);

        boolean rejected = false;
        try {
            baseline(new long[0][0]);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Empty graph rejected: " + rejected);
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 DpOptimizationAssumptionDemo.java
java DpOptimizationAssumptionDemo
```

**Expected output:**

```text
Counterexample baseline dp: [0, 0, 0, 0]
Counterexample baseline parent: [-1, 0, 1, 0]
Counterexample shortcut dp: [0, 0, 0, 10]
Counterexample shortcut parent: [-1, 0, 1, 1]
Monotone-opt hypothesis holds: false
Separable baseline dp: [0, 13, 5, 10, 4]
Separable optimized dp: [0, 13, 5, 10, 4]
Separable optimized parent: [-1, 0, 1, 1, 1]
Separable same dp and parent: true
Random separable checks: 400
Empty graph rejected: true
```

### How to interpret the results

**The counterexample group** demonstrates true `dp[3]` equals `0`, while the function applying the false hypothesis returns `10`. The true `parent` sequence contains `1→0`, so it is not monotonic. **Never use `unprovedShortcut` on real problems**; its sole purpose is illustrating the failure.

**The separable-cost group** shows baseline and valid optimization produce the exact same `dp` and `parent`. The two arrays differ in how they compute yet are equivalent because algebra removed the `i`-dependence from the min.

**The 400 random cases** are generated from `base,fee` to construct matrix `w[j][i]=fee[j]+base[i]`. That properly tests **the optimization's input domain**. Generating arbitrary random matrices and expecting `optimizedSeparable` to solve them would violate the function's contract.

The code uses `long` and `Math.addExact` to catch overflow. Never use `Long.MAX_VALUE` as "no candidate" and add directly to it; the example uses a `found` flag in baseline so valid values are never confused with a sentinel. Every `i>=1` has at least predecessor `j=0`, so `found` ends up true.

## 8. Proving valid optimizations and why matching outputs is not enough

### 8.1. Proof of the baseline solution

We prove by induction on `i`.

**Base case:** state `0` is the start with cost `0`, so `dp[0]=0`.

**Inductive step:** assume every `dp[j]` for `j<i` is the minimum path cost to `j`. Any path to `i` has a last edge from some `j<i`. The best cost among paths ending with that edge is `dp[j]+w[j][i]`. Checking **all** valid predecessors and taking the min yields the exact optimal value to `i`.

No cycles exist because every edge goes from smaller index to larger index. Negative costs do not break this inductive proof. Hence the baseline is correct on the defined input domain.

### 8.2. Invariant of the prefix-min optimization

Assume separable costs. Immediately before computing `dp[i]`, maintain:

\[
bestKey=\min_{0\le j<i}(dp[j]+fee[j]).
\]

Simultaneously `bestIndex` is the smallest index `j` achieving the min under the tie-breaking rule.

**Base case `i=1`:** only `j=0` exists, so `bestKey=dp[0]+fee[0]` and `bestIndex=0`.

**Step:** by the separable-cost formula:

\[
dp[i]=base[i]+bestKey.
\]

Then the new candidate `j=i` appears with key `dp[i]+fee[i]`. If strictly smaller than `bestKey`, update value and index; if equal, keep the old index to match baseline's tie-breaking policy. Thus the invariant holds before computing `dp[i+1]`.

Hence full `dp` and `parent` match baseline. Each state uses only one prefix-min comparison, so runtime is `O(n)`.

**Note:** this proof does not rely on "data looking monotonic." It relies on an **algebraic identity holding for all pairs `j<i`** in the separable input family.

### 8.3. What does testing actually prove?

If the program above passes 400 cases, the true conclusion is:

> The optimized implementation matched baseline on the 400 generated separable inputs.

An **invalid** conclusion is:

> Because all 400 cases passed, arbitrary inputs can use the optimized method.

Applicability comes from the **separable-cost condition**, enforced by contract and proof. Testing helps catch coding mistakes like off-by-one indices, tie handling, premature updates, or wrong addition order.

## 9. Common hypotheses appearing in DP optimization

Each technique has its own **invariant or structural property**. Seeing a `min` operation never justifies picking a tool on sight.

| Technique | Condition to verify | Typical counterexample / bug |
|---|---|---|
| **Prefix min/max** | Candidate key fixed upon creation; candidate set is a growing prefix | Key actually depends on `i`, so old candidates can improve later |
| **Monotonic deque** | Window moves only forward; candidate key fixed; only min/max needed | Expired index becomes valid again, or wrong key `dp[j]` used |
| **Divide-and-Conquer DP optimization** | Argmin index **monotonic within the same DP layer** under consistent tie-breaking | `opt[i+1]<opt[i]` and search range cuts off the answer |
| **Knuth optimization** | Interval-splitting form matches, plus conditions yielding `opt[l][r-1]\le opt[l][r]\le opt[l+1][r]` | Assuming Knuth inequalities on arbitrary costs |
| **Convex Hull Trick (CHT)** | Transition cast as min/max of lines; choose variant matching slope and query order | Using deque hull needing monotonic slopes/queries when data violates it |
| **Rolling array DP** | Depends only on a few prior rows; update order never reads newly overwritten values | 0/1 problem scanning sum ascending reuses the same element twice |
| **Two pointers / sliding window** | Feasibility or target value shifts monotonically as endpoints advance | Left endpoint needs to move backward yet algorithm only increments |
| **Binary search on answer** | Feasibility predicate `feasible(x)` is monotonic in `x` | Some `x<y<z` has feasible true/false/true, breaking binary search |

Rows in the table are **checkpoints**, not complete proofs for every algorithm. For instance, with Divide-and-Conquer DP, one must clearly state:

\[
dp[t][i]=\min_{j\in J(i)}\{dp[t-1][j]+C(j,i)\},
\]

then prove `opt[t][i]` is nondecreasing in `i` **for fixed `t`** and verify evaluation cost of each `C(j,i)`. Never take observed monotonicity of `opt[t-1]` as a substitute for `opt[t]`.

### 9.1. Monge property and quadrangle inequality

A matrix `C` is called **Monge** under a common convention if for `a<b`, `c<d`:

\[
C(a,c)+C(b,d)\le C(a,d)+C(b,c),
\]

over index combinations where the relevant entries are defined. This property gives useful structure for many row-optimization problems and can imply argmin monotonicity under proper conditions.

Yet a problem **not stating or implying** Monge is a big warning sign. One cannot prove Monge by merely checking a few `(a,b,c,d)` tuples. It must be derived from the **actual cost formula** or input constraints.

For **Knuth**, beyond the interval DP form, conditions on the cost function—typically related to Monge/quadrangle inequality and interval monotonicity—are needed. Without proving sufficient conditions, stick to the baseline first.

### 9.2. Example of a key changing with `i`

Consider two candidates for a transition costing:

\[
value(j,i)=dp[j]+(i-j)^2.
\]

Suppose `j_1=0` with `dp[0]=0` and `j_2=2` with `dp[2]=10`.

- At `i=3`: candidate `j_1` has value `9`; `j_2` has value `11`. Old candidate `j_1` is better.
- At `i=10`: `j_1` has value `100`; `j_2` has value `74`. This time `j_2` is better.

**Better–worse order flips with target `i`.** Hence we cannot keep a min monotonic deque keyed solely by `dp[j]` and permanently delete candidates with larger `dp`. With squared distance, one can transform to lines and consider CHT/Li Chao if corresponding conditions hold.

### 9.3. Rolling array: a one-number counterexample

In 0/1 Subset Sum (**each item used at most once**), using boolean `dp[s]` updated in-place: scanning `s` ascending allows the just-added item to be reused:

```text
a = [3], T = 6

Before considering 3:
  dp[0]=true, rest false.

WRONG ascending scan in s:
  s=3: dp[3] |= dp[0] -> true
  s=6: dp[6] |= dp[3] -> true (dp[3] was just updated!)

Wrong program claims 6=3+3 despite having only one 3.

RIGHT descending scan in s:
  s=6: dp[3] still false -> dp[6] stays off
  s=3: dp[0] true -> turns on dp[3]

Right result: T=6 is unreachable.
```

This is not a bug in the two-row DP formula; it is a bug from **space compression** that violates "read the old row." A space optimization needs an **update-invariant proof** just like a time optimization.

### 9.4. Min deque: never pick expired candidates

Suppose:

\[
dp[i]=cost[i]+\min_{i-k\le j<i}dp[j].
\]

Keeping index `j<i-k` in the deque lets the algorithm pick a predecessor jumping **farther than `k`**, producing an invalid solution. The right deletion condition is **`front<i-k`**; index `j=i-k` remains valid.

When applying a deque, verify **both** reasons for removal:

- Pop **front** because the candidate fell outside the window.
- Pop **back** because a newer and no-worse candidate arrived.

A test checking only value ordering without testing **index bounds** can still miss bugs.

## 10. Workflow for verifying optimizations in a Java project

A practical workflow should produce concrete artifacts, not just a claim "it passed tests."

### Step 1: Freeze the problem definition

Write out completely:

- State `dp[...]` and expected return value.
- Valid choices, boundary conditions, and evaluation order.
- Initial states and unreachable states.
- Numeric types, value bounds, whether negative costs exist.
- Tie-breaking rule when returning paths/decision indices.

If the contract is ambiguous, two algorithms may both be "right" while solving **two different problems**.

### Step 2: Write an easily provable baseline

Favor clarity, even if `O(n²)` or `O(nk)`, as long as small inputs run fast enough. Never simultaneously "optimize" the baseline with complex structures; if both functions share a bug, comparison will miss it.

For unreachable states, use a feasibility flag or safe sentinel; never let `INF+value` overflow into a fake small value. Do not skip input validation just because baseline is a testing helper.

### Step 3: State hypotheses as explicit propositions

For example:

```text
H1: argmin is nondecreasing in i within the same layer.
H2: transition window moves strictly to the right.
H3: key(j) does not depend on i once created.
H4: cost relation has separable form base[i]+fee[j].
H5: all DP results needed by later steps remain intact
    after space compression.
```

For each hypothesis, ask: **what in the problem statement guarantees it?** If the answer is merely "the examples I tried all worked," investigate further before using it.

### Step 4: Actively hunt for counterexamples

Do not generate only uniform random data. Deliberately craft:

- Costs that **flip advantage** between two predecessors as `i` changes.
- **Equal** outcomes to test tie-breaking policies.
- Cases where min/max sits right at **window boundaries**.
- Negative values, `0`, numeric type extremes if permitted.
- Tiny arrays `n=1,2,3,4`.
- Inputs with many duplicate elements or all equal values.
- States whose optimal paths **skip many indices**.
- Structures right on the boundary of the optimization condition, e.g., violating exact **one** required inequality.

Upon finding a counterexample, **shrink** it before fixing the algorithm. A 4-state counterexample as in section 3 is far easier to inspect than a 1,000-state matrix.

### Step 5: Compare the whole table, not only the final answer

If `dp` or `parent` differs at index `i`, log:

```text
firstMismatch = i

candidateSetBaseline = all valid j
candidateSetOptimized = j still considered by fast algorithm
lostCandidates = candidateSetBaseline - candidateSetOptimized
bestLostValue = min value among dropped candidates
bestRetainedValue = min value among retained candidates
```

If `bestLostValue<bestRetainedValue`, we have pinned down a concrete cause: optimization dropped a needed candidate.

Do not demand `parent` always match if the contract asks only for **optimal value** and the two functions break ties differently. In this lesson's tests, both valid functions share the same tie-breaker so `parent` can also be compared. For value-only problems, it is more accurate to compare values and verify the returned path is **valid and achieves that value**.

### Step 6: Prove and benchmark separately

**Correctness** and **speed** are two independent checks:

- Prove the optimization drops only candidates that **cannot improve the answer**.
- Count total operations to prove complexity.
- Benchmark with representative data, warming up the JVM, never judging from a single tiny run.
- If the fast method is wrong, **never use benchmark numbers as justification**.

An `O(n)` implementation solving the wrong problem is worth less than a correct `O(n²)` baseline. Conversely, an "optimization" yielding no real complexity or runtime gain should be weighed against maintenance and testing costs.

## 11. Common mistakes

| Mistake | Why dangerous | Fix |
|---|---|---|
| "On sample data argmin always increases" | Small samples do not represent all inputs | Prove structure or search for counterexamples |
| Applying D&C DP on 1D merely due to min | Does not fit layered monotonicity assumption | Write explicit `opt[t][i]` and candidate domain |
| Leaving tie-breaking unspecified | Two valid methods give same cost yet different indices | Compare required output; specify ties if reconstructing |
| Using a baseline also optimized under the same guess | Both functions can share the same bug | Baseline must check **all valid choices** |
| Checking only the final result | Internal bugs can be masked coincidentally | Compare intermediate states and find first divergence |
| Testing only uniform random data | Misses structured boundary cases | Add crafted cases and small counterexamples |
| Using a counterexample that violates problem constraints | Does not refute the algorithm on its allowed domain | Verify input validity before concluding |
| Finding no counterexample and treating that as proof | Finite tests cannot cover all inputs | Separate "tests pass" from "theorem proven" |
| Optimizing before locking down states | Can silently alter the problem | Freeze contract and DP recurrence first |
| Deleting candidates permanently when deque/CHT key changes | A currently bad candidate may win later | Transform algebraically or choose another structure |
| Mixing up min and max | Candidate eviction direction flips | State comparison order explicitly and test separately |
| Off-by-one boundary `<`/`<=` | Wrongly evicts a valid candidate | Test windows hitting exact boundaries |
| Compressing 1D DP with wrong update direction | Uses current round's data as previous data | Prove dependencies and update order |
| Adding to sentinel or overflowing | Fake candidates can look optimal | Check feasibility and use wide enough numeric types |
| Claiming `O(n)` merely from one outer loop | Inner/`while` loops can cost significant work | Do amortized analysis or state counting |
| Forgetting to save seed and counterexample | Cannot reproduce the failure | Save fixed tests for regression |
| Sharing a buggy state-builder between baseline and optimized | Outputs match while input normalization is wrong | Validate input definition against an independent oracle |
| Comparing `parent` when optimization breaks ties differently | Flags false errors despite equal values | Align tie-breakers or check only contracted fields |

## 12. Practice exercises and counterexamples

**Exercise 1 — Compute the counterexample yourself.** With edges `0→1:0`, `0→2:10`, `1→2:0`, `0→3:0`, `1→3:10`, `2→3:10`, compute `dp[]` and `parent[]`.

*Answer:* `dp=[0,0,0,0]`, `parent=[-1,0,1,0]`. The nondecreasing `parent` hypothesis fails from `i=2` to `i=3`.

**Exercise 2 — Identify the lost candidate.** If when computing `i=3` we only check `j>=parent[2]`, what wrong result occurs?

*Answer:* only `j=1,2` remain, both costing `10`; `j=0` costing `0` is lost. Wrong result is `10`.

**Exercise 3 — Inspect nonnegative values.** Does the counterexample in exercise 1 have negative edges? Why does this matter?

*Answer:* no, all edge weights are nonnegative. Therefore the monotonicity hypothesis cannot be rescued merely by adding a "nonnegative weights" assumption.

**Exercise 4 — Transform the formula.** Given `w[j][i]=fee[j]+base[i]`. Transform `dp[i]=min_j(dp[j]+w[j][i])` into prefix-min form.

*Answer:* `dp[i]=base[i]+\min_{j<i}(dp[j]+fee[j])`. Stored key is `dp[j]+fee[j]`.

**Exercise 5 — Compute prefix min.** With `base=[0,5,2,7,1]`, `fee=[8,-10,4,-3,0]`, compute `dp` and `parent`.

*Answer:* `dp=[0,13,5,10,4]`, `parent=[-1,0,1,1,1]`.

**Exercise 6 — Wrong rolling-array direction.** For 0/1 Subset Sum `a=[3]`, `T=6`, show the update order producing a wrong result.

*Answer:* scanning `s=3` then `s=6` lets `dp[6]` read `dp[3]` just turned on by the same element `3`. Must scan sum descending.

**Exercise 7 — Deque assumption.** With `value(j,i)=dp[j]+(i-j)^2`, take `dp[0]=0`, `dp[2]=10`, and compare candidates `j=0` and `j=2` at `i=3` and `i=10`.

*Answer:* at `3`: `9<11` so `j=0` is better; at `10`: `100>74` so `j=2` is better. Candidate ordering flips; cannot use a min deque directly on `dp[j]`.

**Exercise 8 — Test oracle.** Write a brute-force function listing all increasing-index paths from `0` to `n-1` for `n<=10`, and compare with `baseline`. Why is this stronger than comparing baseline only with an optimized version?

*Hint:* two DP algorithms might share a state/initialization bug; brute force built directly from the path definition provides an independent check.

**Exercise 9 — Shrinking a counterexample.** A random generator finds `n=50` with `dpFast[n-1]!=dpSlow[n-1]`. Suggest three steps to reduce it to a readable case.

*Hint:* locate the first mismatch index; delete states/edges that do not affect the mismatch; reduce magnitudes and number of distinct values while preserving the discrepancy. Then save it as a regression test.

**Exercise 10 — Right answer, different index.** A baseline and an optimized method both reach cost `5` yet pick different `parent[i]`. Can we conclude the optimization is wrong?

*Answer:* not yet. If multiple predecessors tie in cost and the problem only asks for **value**, both can be valid. Check the tie-breaking rule if specific paths/indices are required.

**Exercise 11 — When to use D&C DP?** State what must be confirmed before narrowing the domain of `j` using `opt` from an earlier result.

*Hint:* clearly state layered states, candidate domain, and prove `opt[t][i]` is monotonic in `i` under the concrete cost formula. Observation on sample data is insufficient.

## 13. Takeaways and thinking pattern

**Never optimize using a hypothesis merely because it "looks true."** With DP, the safest path is:

\[
\boxed{\text{Define state}
\rightarrow \text{Correct baseline}
\rightarrow \text{Explicit hypothesis}
\rightarrow \text{Seek counterexamples}
\rightarrow \text{Prove}
\rightarrow \text{Optimize and cross-check}}
\]

From a matrix with **four states and all nonnegative costs**, we saw the optimal predecessor index can **decrease**, causing search-range pruning by previous argmin to return wrong `10` instead of `0`.

Conversely, when costs genuinely take the form `fee[j]+base[i]`, algebraic separation allows maintaining a prefix min with a clear proof and reduces runtime **`O(n²)→O(n)`**. Valid conditions **precede** optimization; random tests and runnable examples confirm the implementation **after** the proof.

**One valid counterexample refutes a universal claim. A passing test suite only builds confidence in the implementation over the tested domain. A structural proof is what guarantees optimization safety for every qualifying input.**
