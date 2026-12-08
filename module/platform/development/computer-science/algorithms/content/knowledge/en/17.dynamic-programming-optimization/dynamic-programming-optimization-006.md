# Divide and Conquer DP Optimization When Optimal Indices Are Monotonic

**Divide and Conquer DP Optimization** is a technique for accelerating a class of DP computations where each state must try many **split or transition points**. The idea is not to solve two independent subproblems as in traditional divide and conquer, but rather to **split the interval of states to compute in half**, find the best transition point at the middle column, and then narrow the search range for the columns to the left and right.

This technique is correct only when the **optimal transition positions are monotonic** in the column index. That is a proposition requiring **a proof or guaranteed assumption**. A recurrence containing `min` does not automatically make optimal positions monotonic.

This lesson belongs to **Dynamic Programming Optimization** in Computer Science Algorithms. It progresses from a slow yet undeniably correct DP recurrence, to proving monotonicity via the Monge inequality, implementing O(Kn log n), examining a counterexample when dropping assumptions, and providing a Java 17 program with brute-force verification.

## 1. Illustrative problem: partitioning an array into exact K segments

Given an array of **n nonnegative integers**:

\[
a_1,a_2,\ldots,a_n,\qquad a_i\ge 0,
\]

and an integer K, `1 ≤ K ≤ n`. We need to partition the entire sequence into **exact K nonempty contiguous segments**, each element belonging to exact one segment, preserving order.

The cost of segment \([l,r]\) is:

\[
C(l,r)=\left(\sum_{t=l}^{r}a_t\right)^2.
\]

The goal is to minimize the **sum of squared segment sums over the K segments**.

Example with `a=[2,1,3,2,1,2]`:

~~~text
K=1: [2,1,3,2,1,2]
     Segment sum = 11, cost = 11² = 121

K=2: [2,1,3] | [2,1,2]
     Segment sums = 6, 5; cost = 36+25 = 61

K=3: [2,1] | [3] | [2,1,2]
     Segment sums = 3, 3, 5; cost = 9+9+25 = 43
~~~

This is a **partition into contiguous segments**, not picking K arbitrary subsets of elements. Reordering elements, skipping elements, or creating empty groups is forbidden. The data is assumed **nonnegative** not to make standard DP valid—standard DP can handle negative numbers—but to prove the **divide-and-conquer optimality condition**.

### Valid cases

- `n≥1`, `1≤K≤n`.
- Each element `a[i]≥0` and values are small enough that sums of squares can be computed exactly in the numeric type used.
- Every segment must have at least one element.
- Segment costs need to be evaluated quickly via **prefix sums**.

If `K>n`, forming K nonempty segments is impossible; that is **invalid input** under this contract. If `K=1`, there are no split positions; if `K=n`, each element forms its own segment.

## 2. DP states and standard transition formula

Define:

\[
dp[g][j]=\text{minimum cost to partition the first j elements into exact g nonempty segments.}
\]

Here `g` is the **number of segments**, and `j` is the **prefix length considered**.

Valid states:
- `dp[0][0]=0`: zero elements, zero segments, cost 0.
- `dp[g][j]` with `1≤g≤j≤n`: possible to split j elements into g nonempty segments.
- `dp[0][j>0]` is **invalid**, since positive j elements cannot be partitioned into 0 segments.
- `dp[g][j<g]` is **invalid**, since each segment needs at least one element.

**Invalid cells must never be treated as value 0** when optimizing; 0 can fabricate a fake solution and make the result too small.

### Choosing the split point k of the last segment

Suppose the last segment of a solution at state `dp[g][j]` starts at element `k+1`:

~~~text
a1 ... ak | a(k+1) ... aj
 g-1 segs |  g-th segment
~~~

The left portion must have at least `g−1` elements to form `g−1` segments; the last segment must be nonempty. Hence:

\[
g-1\le k<j.
\]

DP recurrence:

\[
\boxed{
dp[g][j]=\min_{g-1\le k<j}
\left(dp[g-1][k]+C(k+1,j)\right).
}
\]

Each choice k consists of two parts:
1. `dp[g-1][k]`: optimal partition of the **first k elements into g−1 segments**.
2. `C(k+1,j)`: cost of the **last segment** from k+1 to j.

We must read the already finished row `g−1`, **never reading the unfinished row g**. For partitioning into exact g segments, replacing `dp[g-1][k]` with `dp[g][k]` loses track of segment count and yields a wrong recurrence.

### Special case g=1

Only one segment covers the entire prefix, so:

\[
dp[1][j]=C(1,j).
\]

This also follows from the formula above, since only **k=0** with base state `dp[0][0]=0` exists. **Never try k>0 when g=1**: those are invalid states `dp[0][k>0]`.

The Java code below computes row g=1 directly using prefix sums. Rows g≥2 use divide and conquer. This is both clearer and avoids mistaking Java's default array zeros for valid states.

## 3. Preprocessing to evaluate segment cost in O(1)

Define prefix sums:

\[
P[0]=0,\qquad P[j]=\sum_{t=1}^{j}a_t.
\]

The sum of elements from k+1 to j is `P[j]-P[k]`, so:

\[
C(k+1,j)=(P[j]-P[k])^2.
\]

After building P in O(n), each candidate k can be evaluated in **O(1) fixed arithmetic operations**:

~~~text
candidate = previous[k] + (P[j] - P[k])²
~~~

If computing C re-scanned the entire segment every time, total DP time could exceed the commonly stated O(Kn²) and O(Kn log n) bounds. Thus, when applying any DP optimization, one must check the **evaluation time of the cost function**.

### Standard DP: baseline for comparison

~~~text
dp[1][j] = (P[j] - P[0])², j from 1 to n

for g = 2 .. K:
    for j = g .. n:
        dp[g][j] = +INF
        for k = g-1 .. j-1:
            dp[g][j] = min(
                dp[g][j],
                dp[g-1][k] + (P[j] - P[k])²
            )

answer = dp[K][n]
~~~

There are O(Kn) valid states; each state tries up to O(n) split points, taking **O(Kn²)** time. If only the value is needed, two arrays `previous[]` and `current[]` take O(n) memory. If all split boundaries must be reconstructed, decisions per stage usually must be stored.

This solution **needs no monotonicity assumption** and serves as an important **oracle** for testing the accelerated version.

## 4. Optimal position and tie-breaking rule

Let:

\[
F_g(k,j)=dp[g-1][k]+C(k+1,j).
\]

At each valid state, multiple k may achieve the same minimum cost. Define the **optimal position**:

\[
opt[g][j]=\min\{\,k\mid g-1\le k<j,\ F_g(k,j)=dp[g][j]\,\}.
\]

That is, **pick the smallest k when multiple solutions tie**.

For example, if both k=2 and k=3 give cost 45, record `opt=2`. The tie-breaking rule is maintained consistently across the proof, the slow DP, and the divide-and-conquer algorithm.

**Key condition for optimization:**

\[
\boxed{opt[g][j]\le opt[g][j+1]}
\]

for all valid j **within the same row g**. As j increases, the optimal split position k can stay the same or move right, but **never move left**.

The following statements are **not equivalent** to this condition:
- The optimal cost `dp[g][j]` increases with j.
- The optimal position increases as **g** increases.
- C is convex in one variable without proving the relevant cross-condition.
- On a few tests, observed k values happened to be nondecreasing.

**A sufficient condition must be proven** or guaranteed by the problem statement; without it, one must not restrict the search range of k.

## 5. Computing one row via divide and conquer

Suppose row `previous[j]=dp[g−1][j]` has been computed accurately. We are computing `current[j]=dp[g][j]` for all `j=g..n`.

At a call:

~~~text
solveRow(left, right, optL, optR)
~~~

we know the optimal positions for columns j in **[left,right]** all lie within **[optL,optR]**.

1. Set `mid=(left+right)/2`.
2. Loop k from `max(g−1,optL)` to `min(mid−1,optR)`, finding the best cost at column mid.
3. Record `current[mid]` and position `bestK` achieving the min; on ties keep the smallest k.
4. By monotonicity, columns **to the left** of mid have optimal positions **≤bestK**. Recurse left with range `[optL,bestK]`.
5. Columns **to the right** of mid have optimal positions **≥bestK**. Recurse right with range `[bestK,optR]`.

Pseudocode:

~~~text
solveRow(left, right, optL, optR):
    if left > right:
        return

    mid  = (left + right) // 2
    from = max(g - 1, optL)
    to   = min(mid - 1, optR)

    bestCost = +INF
    bestK = -1

    for k from from to to:
        candidate = previous[k] + C(k + 1, mid)
        if candidate < bestCost:
            bestCost = candidate
            bestK = k

    current[mid] = bestCost
    choice[g][mid] = bestK

    solveRow(left, mid - 1, optL, bestK)
    solveRow(mid + 1, right, bestK, optR)
~~~

The top-level call for each row g≥2 is:

~~~text
solveRow(g, n, g - 1, n - 1)
~~~

**Crucial index detail:** `mid` is **column j**, whereas `bestK` is **split point k**; never pass `mid` in place of `bestK` when narrowing child bounds. The upper bound on k must be `mid−1`, because k=mid would create an empty last group. The lower bound must be ≥g−1, so the prefix has enough elements for g−1 nonempty segments.

### Invariant guaranteeing correctness

For each call `solveRow(left,right,optL,optR)`:

> The smallest optimal position of every column in [left,right] lies in [optL,optR].

The initial call holds because the range of k covers all valid choices. When processing mid, we scan the full range guaranteed to contain the solution, so we find the exact bestK. Monotonicity tells us:
- For columns j<mid, opt[g][j]≤bestK.
- For columns j>mid, opt[g][j]≥bestK.

Hence both recursive calls preserve the invariant. Ultimately every column is computed exact once; the algorithm returns the **exact same values** as the loop over all k, provided monotonicity truly holds.

### How does this differ from standard divide and conquer?

In many divide-and-conquer algorithms, we solve left and right subproblems and **merge the two results**. Here, each column is already a DP subproblem with a transition formula; we bisect **the index set of columns to compute** to leverage the middle column's bestK, rather than splitting the original input array into two independent subproblems.

Every candidate reads from the finished **previous** row; column `current[mid]` does not depend on other columns in the same row. If the recurrence read `dp[g][k]` from the same row, recursing on the middle column could read uncomputed states. Never copy this template verbatim without analyzing dependencies.

## 6. Time analysis O(Kn log n)

Each row has at most n valid columns. The recursion tree bisecting column intervals has depth **O(log n)**.

At each tree level, the candidate k-ranges of nodes at the same depth overlap only at a few **bestK boundaries**; the sum of candidate range lengths scanned across one level is **O(n)**. Thus one row requires **O(n log n)** evaluations of `F_g(k,j)`. Across K rows:

\[
\boxed{O(Kn\log n)}
\]

when each candidate is evaluated in O(1) via prefix sums.

| Approach | Time | Value memory | Reconstruction memory |
| --- | --- | --- | --- |
| Standard DP trying all k | O(Kn²) | O(n) using two rows | Can be O(Kn) |
| D&C optimizing each row | O(Kn log n) | O(n) using two rows, O(log n) stack | O(Kn) if storing all choices |

**Do not drop K:** O(n log n) is the bound for **one row**, not all K rows. If `cost` takes O(T) per candidate, total time carries factor T in standard analysis.

The Java code retains table `choice[g][j]` to output the list of cut boundaries, so the actual memory of that API is **O(Kn)** rather than O(n).

Some cost classes have specialized algorithms faster than D&C; O(Kn log n) is not automatically the best possible bound for every problem. Yet to use this D&C optimization itself, monotonicity and index bounds must be right.

## 7. Sufficient condition: the Monge inequality

Suppose a row transition has the form:

\[
F_g(k,j)=dp[g-1][k]+C(k,j).
\]

With split point k and column index j, a common **sufficient** condition for monotonicity of argmin is the **Monge property**:

\[
C(k_1,j_1)+C(k_2,j_2)
\le C(k_1,j_2)+C(k_2,j_1),
\]

for `k1<k2<j1<j2` in the valid domain.

The term `dp[g−1][k]` depends only on row k, so when considering both sides involving rows k1,k2, those terms **cancel out**. Thus F also satisfies Monge if C has this property.

### Why does Monge keep argmin from moving backward?

Consider two columns j1<j2 in the same row g. Let k1 be the **smallest argmin** at j1, and k2 be the **smallest argmin** at j2.

Suppose to the contrary that **k2<k1**. Since k1<j1 and k2<k1, both choices are valid at **both columns**.

By optimality:

\[
F(k_1,j_1)\le F(k_2,j_1),\qquad
F(k_2,j_2)\le F(k_1,j_2).
\]

Add these two inequalities:

\[
F(k_1,j_1)+F(k_2,j_2)
\le F(k_2,j_1)+F(k_1,j_2).
\]

Yet the Monge property with `k2<k1`, `j1<j2` gives the opposite direction:

\[
F(k_2,j_1)+F(k_1,j_2)
\le F(k_2,j_2)+F(k_1,j_1).
\]

Combining both directions forces all inequalities to **equality**. In particular, `F(k1,j1)=F(k2,j1)` while `k2<k1`. This contradicts k1 being the **smallest argmin** at j1.

Therefore `k2<k1` cannot happen; **the smallest argmin is nondecreasing in j**.

This is a **general proof** of the D&C search-range pruning condition, not a guess from a few examples. Monge is a sufficient condition, **not a necessary condition in every problem**: recurrences can exist where opt is monotonic for other reasons.

## 8. Proving the model problem satisfies Monge when numbers are nonnegative

In partitioning an array into K segments:

\[
C(k,j)=(P[j]-P[k])^2.
\]

Take `k1<k2<j1<j2` and set:

\[
A=P[k_2]-P[k_1],\quad
B=P[j_1]-P[k_2],\quad
D=P[j_2]-P[j_1].
\]

Because every `a[i]≥0`, the prefix sums P are **nondecreasing**, implying **A,B,D≥0**.

Then:

\[
\begin{aligned}
C(k_1,j_1)&=(A+B)^2,\\
C(k_2,j_2)&=(B+D)^2,\\
C(k_1,j_2)&=(A+B+D)^2,\\
C(k_2,j_1)&=B^2.
\end{aligned}
\]

Consider the difference between the right-hand side and left-hand side of the Monge inequality:

\[
\begin{aligned}
& C(k_1,j_2)+C(k_2,j_1)
 -C(k_1,j_1)-C(k_2,j_2)\\
&=(A+B+D)^2+B^2-(A+B)^2-(B+D)^2\\
&=\boxed{2AD}\ge0.
\end{aligned}
\]

Hence C satisfies Monge. From section 7, if we always pick the **smallest k on ties**, `opt[g][j]` is nondecreasing in j. This is the proof that the model problem **is permitted to use** D&C optimization.

**Why does equality matter?** When A=0 or D=0, the Monge inequality can become equality, and multiple k can tie for optimal cost. The convention of picking the smallest k is used consistently in the proof, example table, and Java code.

Do not conclude "every squared-cost function is Monge": the proof relies directly on **P being nondecreasing**. With negative data, A or D can be negative, so 2AD is not necessarily ≥0.

## 9. Simulating the DP table and optimal split points

With sequence:

~~~text
a = [2, 1, 3, 2, 1, 2]
P = [0, 2, 3, 6, 8, 9, 11]
~~~

Table `dp[g][j]` (invalid cells marked —):

| g \ j | 1 | 2 | 3 | 4 | 5 | 6 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 4 | 9 | 36 | 64 | 81 | 121 |
| 2 | — | 5 | 18 | 34 | 45 | 61 |
| 3 | — | — | 14 | 22 | 27 | **43** |

Table of **smallest split position k** for each state:

| g \ j | 1 | 2 | 3 | 4 | 5 | 6 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2 | — | 1 | 2 | 2 | 2 | 3 |
| 3 | — | — | 2 | 3 | 3 | 3 |

One can observe opt in row g=2 is `1,2,2,2,3`, and in g=3 is `2,3,3,3`; they are **nondecreasing**, consistent with the Monge proof.

### Hand-computing dp[2][5]

With the first 5 elements `[2,1,3,2,1]`, k can range over 1..4:

| k | Left group | Right group | Total cost |
| ---: | --- | --- | ---: |
| 1 | [2] | [1,3,2,1] | \(2^2+7^2=53\) |
| 2 | [2,1] | [3,2,1] | \(3^2+6^2=45\) |
| 3 | [2,1,3] | [2,1] | \(6^2+3^2=45\) |
| 4 | [2,1,3,2] | [1] | \(8^2+1^2=65\) |

Both k=2 and k=3 yield the minimum value 45. By the tie-breaking policy, choose **k=2**, so `opt[2][5]=2`.

### Reconstructing the exact K=3 partition

From `dp[3][6]=43`:
- `opt[3][6]=3`, third group is `[2,1,2]`, cost 25.
- Subproblem is `dp[2][3]=18`, having `opt[2][3]=2`; second group is `[3]`, cost 9.
- First group is `[2,1]`, cost 9.

Result:

~~~text
cuts = [2, 3]  (cut after the 2nd and 3rd elements, 1-based)
[2,1] | [3] | [2,1,2]
9     + 9   + 25 = 43
~~~

Java arrays use 0-based indexing; however `cut=2` is the **number of elements in the prefix**, meaning cutting **between a[1] and a[2]**, not after a[2] in Java indices.

For the same array, K=2 achieves **61** with cut=[3], while K=6 achieves **23** with each element its own segment, cuts=[1,2,3,4,5].

## 10. Counterexample when applied to negative numbers

The nonnegative condition is not a decorative detail. If the input contains negative numbers, prefix sums can decrease and the Monge property of squared segment sums can **break**.

Consider:

~~~text
a = [-1, -2, -2, 2]
P = [0, -1, -3, -5, -3]
K = 2
~~~

Computing with standard DP:
- Row g=1 at j=1..4 gives `1,9,25,9` respectively.
- For `g=2, j=3`: k=1 costs `1+(-4)^2=17`, k=2 costs `9+(-2)^2=13`. Optimal **k=2**, value 13.
- For `g=2, j=4`: k=1 costs `1+(-2)^2=5`, k=2 costs `9+0^2=9`, k=3 costs `25+2^2=29`. Optimal **k=1**, value 5.

Hence:

\[
opt[2][3]=2>1=opt[2][4].
\]

The optimal split position **moves backward**.

In D&C, computing middle column j=3 first and obtaining bestK=2 restricts columns on the right to only try k≥2. When computing j=4, the algorithm discards **k=1**, the true optimal solution; it can return **9 instead of 5**.

This counterexample proves D&C must not be used carelessly on this problem with negative numbers. **Standard DP stays correct** because it takes min over all k; what fails is **pruning the search domain of k** without a monotonicity guarantee.

Lacking Monge does not automatically mean every negative input fails; some negative inputs may still happen to have nondecreasing opt. Yet to guarantee correctness **for an entire input class**, a valid proof is required—not just a few tests.

## 11. Java 17: standard DP and D&C with solution reconstruction

The standalone program below:
1. Accepts only **nonnegative** sequences, K in [1,n].
2. Uses prefix sums to compute `(segment sum)^2` in O(1).
3. Computes row `g=1` directly via `dp[1][j]=C(1,j)`, avoiding reading invalid `dp[0][k>0]`.
4. Computes rows g≥2 via D&C over columns; stores `choice[g][j]`.
5. Reconstructs the **K−1 cut boundaries**.
6. Includes a slow solution trying all k to check values, plus a function recomputing the cost of the reconstructed plan.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class DivideConquerDpOptimizationDemo {
    record Plan(long minCost, List<Integer> cutAfter) {}

    static void validate(int[] a, int groups) {
        if (a == null || a.length == 0
                || groups < 1 || groups > a.length) {
            throw new IllegalArgumentException("Invalid n or groups");
        }
        for (int value : a) {
            if (value < 0) {
                throw new IllegalArgumentException(
                        "Nonnegative values required");
            }
        }
    }

    static long[] prefixSums(int[] a) {
        long[] prefix = new long[a.length + 1];
        for (int i = 0; i < a.length; i++) {
            prefix[i + 1] = Math.addExact(prefix[i], a[i]);
        }
        return prefix;
    }

    // Cost of half-open Java segment [from, to).
    static long segmentCost(long[] prefix, int from, int to) {
        long sum = Math.subtractExact(prefix[to], prefix[from]);
        return Math.multiplyExact(sum, sum);
    }

    // Standard DP O(K*n*n), no split-position optimization.
    static long solveSlow(int[] a, int groups) {
        validate(a, groups);
        int n = a.length;
        long[] prefix = prefixSums(a);
        long[] previous = new long[n + 1];

        // g=1: only k=0 is valid; must not read dp[0][k>0].
        for (int j = 1; j <= n; j++) {
            previous[j] = segmentCost(prefix, 0, j);
        }

        for (int g = 2; g <= groups; g++) {
            long[] current = new long[n + 1];
            for (int j = g; j <= n; j++) {
                boolean found = false;
                long best = 0;
                for (int k = g - 1; k < j; k++) {
                    long candidate = Math.addExact(
                            previous[k], segmentCost(prefix, k, j));
                    if (!found || candidate < best) {
                        found = true;
                        best = candidate;
                    }
                }
                current[j] = best;
            }
            previous = current;
        }
        return previous[n];
    }

    // Compute row g on columns [left,right].
    // Optimal split k lies in [optL,optR].
    static void computeRow(
            int g, int left, int right, int optL, int optR,
            long[] prefix, long[] previous, long[] current,
            int[] choice) {
        if (left > right) {
            return;
        }

        int mid = left + (right - left) / 2;
        int from = Math.max(g - 1, optL);
        int to = Math.min(mid - 1, optR);

        boolean found = false;
        long best = 0;
        int bestK = -1;

        for (int k = from; k <= to; k++) {
            long candidate = Math.addExact(
                    previous[k], segmentCost(prefix, k, mid));
            // k increases; on ties, keep the smallest k.
            if (!found || candidate < best) {
                found = true;
                best = candidate;
                bestK = k;
            }
        }
        if (!found) {
            throw new IllegalStateException("Empty candidate range");
        }

        current[mid] = best;
        choice[mid] = bestK;
        computeRow(g, left, mid - 1, optL, bestK,
                prefix, previous, current, choice);
        computeRow(g, mid + 1, right, bestK, optR,
                prefix, previous, current, choice);
    }

    // O(K*n*log n) time, O(K*n) space including choice.
    static Plan solveFast(int[] a, int groups) {
        validate(a, groups);
        int n = a.length;
        long[] prefix = prefixSums(a);
        long[] previous = new long[n + 1];
        int[][] choice = new int[groups + 1][n + 1];

        for (int[] row : choice) {
            Arrays.fill(row, -1);
        }

        // Row g=1 has a unique answer: whole prefix is one segment.
        for (int j = 1; j <= n; j++) {
            previous[j] = segmentCost(prefix, 0, j);
            choice[1][j] = 0;
        }

        for (int g = 2; g <= groups; g++) {
            long[] current = new long[n + 1];
            computeRow(g, g, n, g - 1, n - 1,
                    prefix, previous, current, choice[g]);
            previous = current;
        }

        List<Integer> reversed = new ArrayList<>();
        int j = n;
        for (int g = groups; g > 1; g--) {
            int k = choice[g][j];
            reversed.add(k);
            j = k;
        }
        Collections.reverse(reversed);
        return new Plan(previous[n], reversed);
    }

    static long costOfPlan(int[] a, List<Integer> cuts) {
        long[] prefix = prefixSums(a);
        long total = 0;
        int previousCut = 0;

        for (int k : cuts) {
            if (k <= previousCut || k >= a.length) {
                throw new AssertionError("Invalid cut " + k);
            }
            total = Math.addExact(
                    total, segmentCost(prefix, previousCut, k));
            previousCut = k;
        }
        return Math.addExact(
                total, segmentCost(prefix, previousCut, a.length));
    }

    // Exhaustive check n=1..6, values 0/1/2, all K=1..n.
    static int verifySmall() {
        int checked = 0;
        for (int n = 1; n <= 6; n++) {
            int patterns = 1;
            for (int i = 0; i < n; i++) {
                patterns *= 3;
            }
            for (int code = 0; code < patterns; code++) {
                int remaining = code;
                int[] a = new int[n];
                for (int i = 0; i < n; i++) {
                    a[i] = remaining % 3;
                    remaining /= 3;
                }
                for (int g = 1; g <= n; g++) {
                    long expected = solveSlow(a, g);
                    Plan fast = solveFast(a, g);
                    if (fast.minCost() != expected
                            || fast.cutAfter().size() != g - 1
                            || costOfPlan(a, fast.cutAfter())
                                    != expected) {
                        throw new AssertionError(
                                "a=" + Arrays.toString(a)
                                + ", K=" + g
                                + ", expected=" + expected
                                + ", result=" + fast);
                    }
                    checked++;
                }
            }
        }
        return checked;
    }

    public static void main(String[] args) {
        int[] a = {2, 1, 3, 2, 1, 2};
        for (int g : new int[]{1, 2, 3, 6}) {
            Plan result = solveFast(a, g);
            System.out.println("groups=" + g
                    + " cost=" + result.minCost()
                    + " cuts=" + result.cutAfter());
        }

        Plan tie = solveFast(new int[]{0, 0, 0}, 2);
        System.out.println("tie=" + tie.minCost()
                + " cuts=" + tie.cutAfter());
        System.out.println("verified=" + verifySmall());
    }
}
~~~

Save as **`DivideConquerDpOptimizationDemo.java`** and run with **JDK 17 or higher**:

~~~bash
javac DivideConquerDpOptimizationDemo.java
java DivideConquerDpOptimizationDemo
~~~

**Exact output:**

~~~text
groups=1 cost=121 cuts=[]
groups=2 cost=61 cuts=[3]
groups=3 cost=43 cuts=[2, 3]
groups=6 cost=23 cuts=[1, 2, 3, 4, 5]
tie=0 cuts=[1]
verified=6015
~~~

### Why does the program avoid reading invalid states?

In row g=1, the only valid transition uses `dp[0][0]`, so the code **computes directly** `previous[j]=segmentCost(prefix,0,j)` for all j≥1. It never tries `dp[0][k>0]` which defaults to 0.

When g≥2, k starts from **g−1**. Those `previous[k]` entries lie in the valid domain of row g−1, so they hold valid values. Cells `previous[j<g−1]` may still hold Java's default 0, yet are **never read**. This is a simple optimization setup that preserves exact state semantics.

### Reconstructing split boundaries

`choice[g][j]` stores the number of prefix elements k lying to the left of the last group. Starting at `(g=K,j=n)`, read k, save it as a cut boundary, and transition to `(g−1,j=k)`. After reaching g=1, reverse the recorded cuts. Each k lies between 1 and n−1 in a valid plan, and cuts strictly increase.

`costOfPlan` does not use the DP result to compute the value; it recomputes the squared sum of each segment directly from the cuts, helping detect reconstruction bugs.

### Testing 6,015 cases

For each n from 1 to 6, the program generates **all \(3^n\) arrays** over values {0,1,2} and tests all `K=1..n`.

\[
\sum_{n=1}^{6}n3^n
=3+18+81+324+1215+4374
=\boxed{6015}.
\]

In every case, the D&C solution is cross-checked against **standard DP trying all k**, verifying exact K−1 cuts and checking the total cost of the segments defined by those cuts. The test suite covers all-zero arrays (many tied splits), single-element arrays, K=1, K=n, and various nonnegative distributions.

Testing is strong evidence for **the implementation over the tested domain**, yet **does not replace the Monge and divide-and-conquer invariant proof** for the general nonnegative input class.

### Arithmetic limits

Costs use `long`; `Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact` throw on `long` overflow. For large input sizes or costs exceeding 64 bits, `BigInteger` or an appropriate numeric strategy is needed.

The demo **can throw immediately if even one candidate overflows `long`**, even if another split point has a representable cost. Thus if a problem allows a wide numeric range, ensure **every candidate computation** fits in `long` or switch all arithmetic to a sufficiently wide type; never silently skip overflowing candidates.

### Solution memory

The `solveFast` version stores `choice` of size (K+1)×(n+1) to return the cut list, thus needing O(Kn) entries. If only the minimum cost is needed, the entire `choice` table can be dropped, keeping two DP rows and O(log n) stack, i.e., O(n) auxiliary space in this representation.

## 12. When to avoid applying it?

### 12.1. Lacking a proof of monotonicity

If C is an arbitrary function, the recurrence:

\[
dp[g][j]=\min_{k<j}(dp[g-1][k]+C(k,j))
\]

**does not automatically ensure** opt[g][j] is nondecreasing. Do not take passing a few tests as proof. Without this property, keep standard DP or investigate another optimization with matching assumptions.

### 12.2. Negative numbers in the squared-segment-sum problem

With negative numbers, P can decrease. The Monge difference `2AD` can become negative; the counterexample in section 10 shows opt actually moving backward. The Java program **rejects negative data** to avoid overstating its guarantee scope.

### 12.3. Additional constraints on segment lengths

If a segment must have length **at least L and at most R**, the range of k becomes:

\[
j-R\le k\le j-L
\]

combined with `k≥g−1` and other bounds. Range narrowing and the monotonicity proof may need re-evaluation. Never keep `g−1≤k<j` if it produces invalid segments.

### 12.4. Same-row dependency recurrence

If `dp[g][j]` requires `dp[g][k]` with k<j, splitting columns middle-left-right does not guarantee `dp[g][k]` is already computed. First establish a valid evaluation order or change the model; never copy `computeRow` verbatim.

### 12.5. Maximization problems

The Monge proof above uses **argmin**. If the problem uses **argmax**, a sufficient condition may be **anti-Monge** (reversed inequality direction) or another argument. Swapping `min` for `max` while keeping the same proof can fail.

### 12.6. Cost not computable in O(1)

If `C(k,j)` takes more than O(1) to compute, total time is no longer simply O(Kn log n). Use prefix sums, interval preprocessing, or a suitable structure to clarify per-candidate complexity.

### 12.7. Confusing with other DP optimizations

**Knuth optimization** typically applies to an interval DP `dp[i][j]` with an optimal-position relation like `opt[i][j−1]≤opt[i][j]≤opt[i+1][j]`, under separate assumptions. **Convex Hull Trick** exploits linear/line forms in transitions; **SMAWK** uses general monotone matrix properties. These techniques are not interchangeable merely because all are called "DP optimization."

A problem with Monge can sometimes be solved faster than O(Kn log n) by another optimization. That does not make D&C wrong; it simply shows one should compare options suited to the input sizes and cost structure.

## 13. Common implementation bugs

| Bug | Consequence | Prevention |
| --- | --- | --- |
| Ignoring the nondecreasing opt condition | Can miss the true optimal k | Prove Monge or give a dedicated proof |
| Treating `dp[0][k>0]=0` as valid | Skips initial elements at g=1 | Row g=1 allows only k=0; compute directly |
| Starting k from 0 for every g | Creates g−1 empty groups or reads invalid cells | Enforce k≥g−1 |
| Allowing k=j | Empty last group | Enforce k≤j−1 |
| Confusing mid with bestK | Narrows transition range wrongly | Left child uses bestK as upper bound |
| Not clamping `to` by mid−1 | Produces empty group or wrong read | `to=min(optR,mid−1)` |
| Writing into `previous` before finishing row g | Mixes states g and g−1 | Separate `previous`/`current` |
| Using arbitrary tie-breaking | Recorded opt may violate the proof | Keep smallest k |
| Ignoring cost evaluation time | Misjudges Big-O | Use prefix sums so C is O(1) |
| Tracing cut bounds as 0-based Java indices of left elements | Off-by-one error | k is prefix element count, not index a[k−1] |
| Storing only two rows while wanting cut boundaries | Missing reconstruction data | Store `choice` or valid reconstruction |
| Passing negative inputs into nonnegative-constrained examples | Monotonicity can break | Validate inputs or use standard DP |
| Addition/squaring overflow | Negative or wrong costs | Check arithmetic, use wide enough types |
| Saying O(n log n) for all K rows | Missing factor K | O(Kn log n) when cost is O(1) |

**Especially subtle bug:** the program still runs and outputs a plausible number even after skipping the optimal k due to wrong recursion bounds. Thus compare against slow DP on small n and keep counterexamples to ensure the code rejects unproven domains.

## 14. Workflow for applying to a new DP problem

1. **Clearly define dp:** what subproblem does a state represent, how many groups/stages exist, and which states are invalid?
2. **Write the standard recurrence:** what is the domain of k, which row does a candidate read from, are same-row columns used?
3. **Write a correct slow DP first**, as a testing oracle, without optimizing before the model is solid.
4. **Preprocess C** if possible, such as prefix sums or cost tables, so each candidate has a well-defined evaluation cost.
5. **Define opt and a tie-breaking policy**; confirm monotonicity along j within a fixed row g.
6. **Prove or verify a sufficient theorem**, such as Monge or quadrangle inequality within the data domain.
7. **Only once conditions hold**, implement D&C computing mid and narrowing `[optL,optR]` with bestK.
8. **Cross-check** D&C values against standard DP, especially all-zero arrays, K=1, K=n, duplicate values, and tied optima.
9. **Verify solution reconstruction**: exact K−1 boundaries, each segment nonempty, recomputed cost matching the min.
10. **Analyze true time and space** of the API, including `choice`, stack, prefix sums, cost, and overflow.
11. **State exact assumptions** about nonnegative data, cost structure, and K; if a problem differs, do not claim general guarantees.

## 15. Practice exercises and answers

**Exercise 1 — state.** Given an array of n elements and K nonempty segments, segment cost equal to squared sum. Write `dp[g][j]` and the domain of k.

*Answer:* `dp[g][j]` is the minimum cost to split the first j elements into g segments. For g≥2, k goes from g−1 to j−1; `dp[g][j]=min_k(dp[g−1][k]+(P[j]−P[k])²)`. For g=1, `dp[1][j]=(P[j])²`.

**Exercise 2 — tied split points.** With `a=[2,1,3,2,1]` and g=2, compute `dp[2][5]`.

*Answer:* Four candidates k=1,2,3,4 cost 53,45,45,65. Min value=45; choosing the smallest argmin gives `opt[2][5]=2`.

**Exercise 3 — monotonicity.** If `opt[g][mid]=7`, what bounds on k can be passed to left and right columns?

*Answer:* Left columns only need k≤7, so `[optL,7]`; right columns only need k≥7, so `[7,optR]`. Both must intersect the state's valid range; the argument holds only if opt is nondecreasing.

**Exercise 4 — Monge proof.** For `C(k,j)=(P[j]−P[k])²`, prove the difference between the two sides is 2AD.

*Answer:* Let A=P[k2]−P[k1], B=P[j1]−P[k2], D=P[j2]−P[j1]. The difference is `(A+B+D)²+B²−(A+B)²−(B+D)²=2AD≥0` when `a` is nonnegative.

**Exercise 5 — negative counterexample.** Array `[-1,-2,-2,2]`, g=2. Why can D&C return 9 instead of 5 at j=4?

*Answer:* At j=3, opt=2; at j=4, true opt=1, so optimal position moves backward. D&C computes mid j=3 first and restricts right columns to k≥2, missing k=1 of cost 5; thus it gets 9.

**Exercise 6 — complexity.** Why is slow DP O(Kn²), while D&C is O(Kn log n)?

*Answer:* Slow DP has O(Kn) states, each trying O(n) values of k. In D&C, each row splits columns into a tree of depth O(log n), each level scanning O(n) total candidates; multiply by K rows.

**Exercise 7 — all zeros.** With `a=[0,0,0]`, K=2, what are the answer and cuts?

*Answer:* Every split into two segments costs 0; with the smallest-k rule, cut=[1].

**Exercise 8 — reconstructing K=3.** With `a=[2,1,3,2,1,2]`, `choice[3][6]=3` and `choice[2][3]=2`. Write the groups and costs.

*Answer:* cuts=[2,3]; groups [2,1], [3], [2,1,2]; costs 9+9+25=43.

**Exercise 9 — invalid states.** Why must we not use `previous[k]=0` for all k in row `g=0`?

*Answer:* For g=0 only `dp[0][0]=0` is valid. Setting k>0 to 0 lets the solution pretend to discard a prefix of k elements for free, yielding wrong answers. Row g=1 must be computed directly with k=0.

**Exercise 10 — max variant.** If switched to `max_k`, can we immediately reuse the Monge proof and the same code?

*Answer:* No. One must prove monotonicity for **argmax** or use a condition like anti-Monge in the proper direction, while changing candidate selection and tie-breaking.

## Conclusion

**Divide and Conquer DP Optimization** relies on a very specific property: **the optimal transition point of columns within the same row is nondecreasing in column index**. After computing a middle column, we use its optimal position `bestK` to prune many candidates in the left/right columns without losing the optimal solution.

For partitioning a nonnegative sequence into K contiguous segments, the squared-sum segment cost satisfies **Monge** because the difference between the two sides is \(2AD\ge0\). Therefore D&C optimization computes the exact same values as standard DP and lowers the time bound from **O(Kn²)** to **O(Kn log n)** when each candidate is evaluated in O(1).

Do not use this technique merely because a problem involves "dynamic programming" or has "min" in its recurrence. **A proof of monotonicity, valid k bounds, base states, row reading order, and tie-breaking rules** are essential parts of a correct solution.
