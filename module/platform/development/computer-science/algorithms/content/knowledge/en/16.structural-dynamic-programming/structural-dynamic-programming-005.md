# Matrix Chain Multiplication with Minimum Cost

**Matrix Chain Multiplication** (*Matrix Chain Order*) is a classic problem in **structural dynamic programming**. Given matrices \(A_1,A_2,\ldots,A_n\) with compatible dimensions, we must find a **parenthesization** for multiplying them in their original order such that the **total number of scalar multiplications** is minimized.

A common point of confusion: matrix multiplication **is algebraically associative**, i.e., \((AB)C=A(BC)\) whenever dimensions are compatible, yet **the computational cost of different parenthesizations can differ enormously**. The algorithm may not reorder the matrices. It only chooses the **grouping order**, and in the standard version does not even multiply actual matrices: only the **sequence of dimensions** is needed.

This lesson covers data representation, the split-point recurrence, DP table evaluation order, correctness proof, reconstructing optimal parenthesization, complexity, common pitfalls, and a Java 17+ program verified against brute force.

## 1. Problem Statement and Cost Model

There are \(n\ge 1\) matrices:

\[
A_1,A_2,\ldots,A_n.
\]

Each \(A_i\) has dimensions:

\[
A_i:\ p_{i-1}\times p_i
\]

specified by a sequence of **\(n+1\) positive integers**:

\[
p=(p_0,p_1,\ldots,p_n).
\]

For example, the dimension array `p=[10,30,5,60]` describes **three matrices**:

| Matrix | Rows | Columns |
| --- | ---: | ---: |
| \(A_1\) | 10 | 30 |
| \(A_2\) | 30 | 5 |
| \(A_3\) | 5 | 60 |

Because the column count of \(A_i\) equals the row count of \(A_{i+1}\), multiplying in the order \(A_1A_2\cdots A_n\) is valid.

### Cost of Multiplying Two Matrices

Under classical matrix multiplication, if \(X\) is \(a\times b\) and \(Y\) is \(b\times c\), their product \(XY\) is \(a\times c\). Computing this product requires the following number of **scalar multiplications**:

\[
cost(XY)=a\cdot b\cdot c.
\]

For example, multiplying a \(10\times30\) matrix by a \(30\times5\) matrix takes `10×30×5=1500` scalar multiplications.

The **objective function** minimizes the sum of \(a\cdot b\cdot c\) across all multiplication nodes in a parenthesization tree. The standard model assumes classical multiplication and counts only **multiplications**; it does not separately account for additions, memory allocation, caching, disk access, or linear-algebra library optimizations.

Regardless of the parenthesization tree, the final product always has dimensions \(p_0\times p_n\). The problem's output is **not the product matrix**; it is the **minimum cost** and, if requested, **a parenthesization achieving that cost**.

### Permitted and Forbidden Operations

Permitted:
- Changing grouping with parentheses: \(((A_1A_2)A_3)\) or \(A_1(A_2A_3)\).
- Choosing any full binary tree whose leaves from left to right remain \(A_1,A_2,\ldots,A_n\).

Forbidden:
- Reordering \(A_1A_2A_3\) to \(A_2A_1A_3\): matrix multiplication is **not commutative** in general.
- Adding, removing, or duplicating a matrix.
- Picking a grouping with incompatible dimensions.
- Changing the **two-matrix multiplication algorithm** when the problem specifies the \(abc\) cost model.

**Numerical note:** with floating-point numbers, multiplication order can affect rounding errors and occasionally produce tiny differences in output entries. This problem relies on **algebraic** associativity and minimizes operation count under the standard model, without guaranteeing bitwise-identical floating-point results across execution orders.

## 2. Three-Matrix Example: Same Result, Different Cost

With `p=[10,30,5,60]`:

~~~text
A1: 10 x 30
A2: 30 x 5
A3:  5 x 60
~~~

There are only **two** valid parenthesizations for three matrices in order.

### Option 1: \((A_1A_2)A_3\)

- Multiply \(A_1A_2\): `10×30×5 = 1500` multiplications, yielding a \(10\times5\) matrix.
- Multiply that result by \(A_3\): `10×5×60 = 3000` multiplications, yielding a \(10\times60\) matrix.

Total:

\[
1500+3000=\boxed{4500}.
\]

### Option 2: \(A_1(A_2A_3)\)

- Multiply \(A_2A_3\): `30×5×60 = 9000` multiplications, yielding a \(30\times60\) matrix.
- Multiply \(A_1\) by that result: `10×30×60 = 18000` multiplications.

Total:

\[
9000+18000=\boxed{27000}.
\]

Both produce a \(10\times60\) matrix, yet the second takes **six times** as many scalar multiplications as the first.

**Answer:** optimal cost **4500**, parenthesization **\(((A_1A_2)A_3)\)**.

This shows we cannot casually multiply left-to-right or right-to-left while ignoring cost. As `n` grows, the number of parenthesizations explodes, calling for a systematic method.

## 3. Why Does This Problem Have Tree Structure?

A full parenthesization corresponds to a **full binary tree**:
- Each **leaf** is an original matrix \(A_i\).
- Each **internal node** represents multiplying two child matrix products.
- Reading leaves from left to right always gives \(A_1,A_2,\ldots,A_n\).

Example for three matrices:

~~~text
       (A1 A2) A3                  A1 (A2 A3)
           (*)                         (*)
          /   \                       /   \
        (*)    A3                    A1   (*)
       /   \                              / \
      A1   A2                            A2 A3
~~~

For `n` matrices, the number of valid parenthesizations is the **Catalan number \(C_{n-1}\)**:

\[
C_{n-1}=\frac{1}{n}\binom{2n-2}{n-1}.
\]

A few values:

| n matrices | Number of parenthesizations |
| ---: | ---: |
| 1 | 1 |
| 2 | 1 |
| 3 | 2 |
| 4 | 5 |
| 5 | 14 |
| 6 | 42 |
| 7 | 132 |
| 10 | 4862 |

The count grows rapidly. Enumerating every tree and summing its cost is correct in principle, but impractical for large `n`. The key to dynamic programming is that many different trees share the exact same **contiguous subsegments** \(A_i\cdots A_j\), allowing us to compute each segment's optimal cost **once** and reuse it.

### Why Is the State a Contiguous Interval?

Any node in a leaf-order-preserving tree covers a contiguous subsegment of the matrix chain. The root of subsegment \(A_i\cdots A_j\) must split into:

\[
(A_i\cdots A_k)\ (A_{k+1}\cdots A_j)
\]

at **some split point \(k\)** satisfying \(i\le k<j\).

There is no case where "\(A_i\) is paired with \(A_j\) while saving the middle for later" when leaf order must be preserved. This **contiguous-subsegment** property creates **interval DP** structure.

## 4. DP State and Product-Dimension Invariant

Using **1-based** matrix indices in mathematical formulas:

\[
m[i][j]=\text{minimum scalar multiplications needed to compute }A_iA_{i+1}\cdots A_j.
\]

Condition: `1 <= i <= j <= n`.

We also store:

\[
split[i][j]=\text{split position }k\text{ achieving optimal cost for interval }[i,j].
\]

A crucial dimension invariant is:

> Regardless of how \(A_i\cdots A_j\) is parenthesized, its resulting product always has dimensions \(p_{i-1}\times p_j\).

This follows from dimension compatibility alone, independent of matrix entries. Consequently, **the cost of the root multiplication** depends only on **the interval endpoints and the split index**, not on how the two halves are parenthesized internally.

### Base Cases

A single matrix needs no matrix multiplication:

\[
m[i][i]=0.
\]

When an interval has two matrices, there is no choice of split:

\[
m[i][i+1]=p_{i-1}\,p_i\,p_{i+1}.
\]

This cost counts **scalar** multiplications to multiply two matrices, not the high-level count of matrix multiplications (always 1 for two matrices).

## 5. Recurrence: Trying Every Split Point k

Consider an interval \([i,j]\) with at least two matrices. The final multiplication of any valid parenthesization must split at some index \(k\) between `i` and `j−1`:

\[
(A_i\cdots A_k)(A_{k+1}\cdots A_j).
\]

By the dimension invariant:
- Left product has size \(p_{i-1}\times p_k\).
- Right product has size \(p_k\times p_j\).
- Multiplying those two products takes \(p_{i-1}p_kp_j\) scalar multiplications.

If both left and right halves use their own optimal parenthesizations, the total cost is:

\[
candidate(i,k,j)
=m[i][k]+m[k+1][j]+p_{i-1}p_kp_j.
\]

Since we do not know upfront which split is best, try **all \(k=i,i+1,\ldots,j-1\)**:

\[
\boxed{
m[i][j]=\min_{i\le k<j}
\left(m[i][k]+m[k+1][j]+p_{i-1}p_kp_j\right).
}
\]

At the same time:

\[
split[i][j]=\arg\min_{i\le k<j} candidate(i,k,j).
\]

Multiple `k` may tie for the optimum. For reproducible results, specify a tie-breaking policy. The Java program below scans `k` in ascending order and **updates only on a strictly smaller cost**, thereby picking the **smallest `k`** among tied optimal splits.

### Why Don't We Need to Enumerate All Parenthesizations?

For a fixed split `k`, if the left half were not using an optimal parenthesization for \([i,k]\), replacing it with an optimal one **cannot increase** total cost, because the left product's size remains \(p_{i-1}\times p_k\). The same holds for the right half.

Hence we never need to track all parenthesizations of subintervals: keeping only each subinterval's **optimal cost** and trying every `k` suffices. This is **optimal substructure**, the foundation of the DP recurrence.

## 6. Filling the Table by Increasing Chain Length

Because `m[i][j]` depends on `[i,k]` and `[k+1,j]`, both of which are **strictly shorter** than `[i,j]`, a valid evaluation order is increasing **chain length**:

1. Initialize `m[i][i]=0` for all `i`.
2. For `length=2,3,...,n`:
   - For every interval \([i,j]\) with `j=i+length-1`:
   - Try all `k` from `i` to `j−1`.
   - Compute `candidate`, update `m[i][j]` and `split[i][j]`.
3. Return `m[1][n]`, and reconstruct from `split[1][n]` if parentheses are needed.

Pseudocode using 1-based matrix indices:

~~~text
for i = 1 .. n:
    m[i][i] = 0

for length = 2 .. n:
    for i = 1 .. n-length+1:
        j = i + length - 1
        m[i][j] = +INF

        for k = i .. j-1:
            cost = m[i][k] + m[k+1][j]
                   + p[i-1]*p[k]*p[j]

            if cost < m[i][j]:
                m[i][j] = cost
                split[i][j] = k

answer = m[1][n]
~~~

**Why not iterate `i` increasing then `j` increasing arbitrarily?** Without guaranteeing shorter subintervals are computed first, the recurrence can read a **default 0** from an uncomputed cell and produce bogus costs. Iterating by **increasing length** enforces a valid topological order over the subinterval dependency DAG.

An alternative is **top-down + memoization**: call `solve(i,j)`, returning 0 if `i=j`, returning the memoized value if computed, otherwise testing all `k` and recursing on both subintervals. Because every recursive call reduces interval length, termination is guaranteed. Top-down shares the same O(n³) time and O(n²) table space when all states are computed, plus O(n) call stack for skewed splits. Bottom-up makes dependency order explicit and avoids call-stack overhead.

## 7. Tracing the DP Table for Three Matrices

Returning to `p=[10,30,5,60]`, where `n=3`.

### Length 1

No multiplication for a single matrix:

~~~text
m[1][1] = 0
m[2][2] = 0
m[3][3] = 0
~~~

### Length 2

Each two-matrix interval has only one way:
- `m[1][2] = 10×30×5 = 1500`.
- `m[2][3] = 30×5×60 = 9000`.

### Length 3

Consider `[1,3]`, trying both splits:

| k | Structure | Left cost | Right cost | Final multiply cost | Total |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | \(A_1(A_2A_3)\) | 0 | 9000 | `10×30×60 = 18000` | **27000** |
| 2 | \((A_1A_2)A_3\) | 1500 | 0 | `10×5×60 = 3000` | **4500** |

Choose `k=2`:

\[
m[1][3]=4500,\qquad split[1][3]=2.
\]

Upper-triangular cost table (entries with `i>j` are unused):

| i \ j | 1 | 2 | 3 |
| ---: | ---: | ---: | ---: |
| 1 | 0 | 1500 | **4500** |
| 2 | — | 0 | 9000 |
| 3 | — | — | 0 |

Key point of tabulation: before computing `m[1][3]`, both `m[1][2]` and `m[2][3]` were already computed during `length=2`. No entry ever reads an incomplete subproblem.

## 8. Six-Matrix Example: Classic Result 15125

Consider the classic dimension sequence:

~~~text
p = [30, 35, 15, 5, 10, 20, 25]
~~~

It describes six matrices:

| Matrix | Dimensions |
| --- | --- |
| A1 | 30×35 |
| A2 | 35×15 |
| A3 | 15×5 |
| A4 | 5×10 |
| A5 | 10×20 |
| A6 | 20×25 |

After filling the table, the `m[i][j]` values are:

| i \ j | 1 | 2 | 3 | 4 | 5 | 6 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 15750 | 7875 | 9375 | 11875 | **15125** |
| 2 | — | 0 | 2625 | 4375 | 7125 | 10500 |
| 3 | — | — | 0 | 750 | 2500 | 5375 |
| 4 | — | — | — | 0 | 1000 | 3500 |
| 5 | — | — | — | — | 0 | 5000 |
| 6 | — | — | — | — | — | 0 |

For `[1,6]`, the optimal split is **k=3**, dividing into \((A_1A_2A_3)\) and \((A_4A_5A_6)\):

- Left half has cost `m[1][3]=7875` with grouping \(A_1(A_2A_3)\).
- Right half has cost `m[4][6]=3500` with grouping \((A_4A_5)A_6\).
- Left product is \(30\times5\), right product is \(5\times25\), so the final multiplication costs `30×5×25=3750`.

Summing:

\[
7875+3500+3750=\boxed{15125}.
\]

An optimal parenthesization is:

~~~text
((A1(A2A3))((A4A5)A6))
~~~

Detailed check:
- \(A_2A_3\) costs `35×15×5 = 2625`.
- \(A_1(A_2A_3)\) adds `30×35×5 = 5250`, giving left cost `7875`.
- \(A_4A_5\) costs `5×10×20 = 1000`.
- \((A_4A_5)A_6\) adds `5×20×25 = 2500`, giving right cost `3500`.
- Multiplying the two halves costs `30×5×25 = 3750`.

**Total = 15125**. Having both the cost and the parenthesization tree enables independent verification: the reconstructed tree's evaluated cost must equal the DP value, not merely have balanced syntax.

## 9. Proof of Optimality by Induction on Length

We prove the claim:

> For every interval \([i,j]\), `m[i][j]` equals the minimum number of scalar multiplications achievable by any valid parenthesization of \(A_i\cdots A_j\).

### Base Case: Length 1

A single matrix \(A_i\) needs no multiplications, so the optimal cost is 0. `m[i][i]=0` is exact.

### Inductive Hypothesis

Assume every interval of length **strictly less than L** has been computed optimally by the DP recurrence.

### Inductive Step for Length L

Consider **any optimal parenthesization** of \(A_i\cdots A_j\) of length `L`. Its final multiplication must split at some `k` with \(i\le k<j\) into:
- A tree for \([i,k]\).
- A tree for \([k+1,j]\).
- A root multiplication of the two resulting products.

If the left subtree were not optimal for `[i,k]`, replacing it with an optimal tree for `[i,k]` preserves product dimensions \(p_{i-1}\times p_k\) and keeps the root multiplication valid while **not increasing total cost**. The same applies to the right subtree. By the inductive hypothesis, those two optimal subtrees cost `m[i][k]` and `m[k+1][j]`, and the final multiplication always costs \(p_{i-1}p_kp_j\).

Therefore, every tree with root split `k` costs **at least**:

\[
m[i][k]+m[k+1][j]+p_{i-1}p_kp_j.
\]

Conversely, combining the two optimal subtrees at `k` **actually produces** a valid parenthesization achieving that exact cost. Thus the minimum over all `k` is the exact optimal cost for `[i,j]`.

By induction, `m[1][n]` is the **minimum cost for the whole chain**.

**Two key parts of the proof:** every valid solution has some split `k`, so the recurrence **never misses** a solution; and every candidate evaluated corresponds to a valid tree, so it **never invents fake costs**.

## 10. Reconstructing Optimal Parenthesization via `split`

Table `m` gives the cost, but if the problem asks for the multiplication order, we must store **optimal split points**.

Given `split[i][j]=k`, reconstruction runs recursively:

~~~text
printOrder(i, j):
    if i == j:
        print "A" + i
        return

    k = split[i][j]
    print "("
    printOrder(i, k)
    printOrder(k+1, j)
    print ")"
~~~

This function performs no matrix multiplications; it builds the **syntax representing a binary tree**. Each matrix appears once, left to right in its original order.

For three matrices, `split[1][3]=2`, so the outer grouping splits `[1,2]` and `[3,3]`. Interval `[1,2]` splits at `k=1`, producing:

~~~text
((A1A2)A3)
~~~

For the six-matrix chain, `split` produces:

~~~text
((A1(A2A3))((A4A5)A6))
~~~

When **multiple parenthesizations achieve the same minimum cost**, `split` stores one of them. Tie-breaking determines which string is printed without affecting the optimal cost. If a problem asks to **count all optimal parenthesizations** or **list all of them**, that is a different variant; storing one split per interval is not enough.

### Distinguishing 1-Based and 0-Based Indexing

In textbook formulas: matrices `A1..An`, dimensions `p[0..n]`, interval `[i,j]` with `i` starting at 1:

\[
p_{i-1}\cdot p_k\cdot p_j.
\]

In **0-based** Java code where `A1` has index `i=0`, interval `[i,j]` (with `i,j` from 0) has:
- Left product dimensions: `p[i] × p[k+1]`.
- Right product dimensions: `p[k+1] × p[j+1]`.
- Root node cost: `p[i] * p[k+1] * p[j+1]`.

This is one of the easiest places to introduce **off-by-one** bugs. Before coding, annotate the index convention right beside the recurrence.

## 11. Java 17: Order Optimization and Brute-Force Verification

The program below:
1. Validates the dimension sequence.
2. Computes `cost[i][j]` in increasing interval-length order.
3. Saves `split[i][j]` to build an optimal parenthesization string.
4. Compares results against a brute-force oracle **enumerating all split trees** on small chains.
5. Prints deterministic results for illustrative test cases.

In code, `i, j, k` are **0-based matrix indices**, while printed labels are **A1, A2, ...** for readability. Costs use `long` with `Math.multiplyExact`/`Math.addExact` to avoid silent wrap-around on overflow.

~~~java
import java.util.Arrays;

public class MatrixChainOrderDemo {
    record Plan(long minMultiplications, String parentheses) {}

    static void validate(int[] dimensions) {
        if (dimensions == null || dimensions.length < 2) {
            throw new IllegalArgumentException(
                    "Need at least one matrix");
        }
        for (int d : dimensions) {
            if (d <= 0) {
                throw new IllegalArgumentException(
                        "Matrix dimensions must be positive");
            }
        }
    }

    static long rootCost(int[] p, int i, int k, int j) {
        // A_i..A_k: p[i] x p[k+1]
        // A_(k+1)..A_j: p[k+1] x p[j+1]
        long first = Math.multiplyExact(
                (long) p[i], (long) p[k + 1]);
        return Math.multiplyExact(first, (long) p[j + 1]);
    }

    static String parentheses(int[][] split, int i, int j) {
        if (i == j) {
            return "A" + (i + 1);
        }
        int k = split[i][j];
        return "(" + parentheses(split, i, k)
                + parentheses(split, k + 1, j) + ")";
    }

    static Plan optimize(int[] dimensions) {
        validate(dimensions);
        int n = dimensions.length - 1;
        long[][] cost = new long[n][n];
        int[][] split = new int[n][n];

        for (int[] row : split) {
            Arrays.fill(row, -1);
        }

        // A single matrix needs no multiplication: cost[i][i]=0.
        for (int length = 2; length <= n; length++) {
            for (int i = 0; i + length <= n; i++) {
                int j = i + length - 1;
                boolean found = false;
                long best = 0;
                int bestSplit = -1;

                for (int k = i; k < j; k++) {
                    long children = Math.addExact(
                            cost[i][k], cost[k + 1][j]);
                    long candidate = Math.addExact(
                            children, rootCost(dimensions, i, k, j));

                    // Strict < only; on ties, keep smallest k.
                    if (!found || candidate < best) {
                        best = candidate;
                        bestSplit = k;
                        found = true;
                    }
                }
                cost[i][j] = best;
                split[i][j] = bestSplit;
            }
        }

        return new Plan(cost[0][n - 1],
                parentheses(split, 0, n - 1));
    }

    // Oracle: recursively tries all splits WITHOUT memoization.
    // Use only for very short chains as tree counts grow fast.
    static long brute(int[] p, int i, int j) {
        if (i == j) {
            return 0;
        }

        long best = Long.MAX_VALUE;
        for (int k = i; k < j; k++) {
            long left = brute(p, i, k);
            long right = brute(p, k + 1, j);
            long children = Math.addExact(left, right);
            long candidate = Math.addExact(
                    children, rootCost(p, i, k, j));
            best = Math.min(best, candidate);
        }
        return best;
    }

    static int verifySmall() {
        int checked = 0;

        // For n=1..5, generate all dimension arrays of length n+1
        // with each entry in {1, 2, 3}.
        for (int n = 1; n <= 5; n++) {
            int combinations = 1;
            for (int t = 0; t <= n; t++) {
                combinations *= 3;
            }

            for (int code = 0; code < combinations; code++) {
                int remain = code;
                int[] p = new int[n + 1];
                for (int t = 0; t < p.length; t++) {
                    p[t] = 1 + remain % 3;
                    remain /= 3;
                }

                long expected = brute(p, 0, n - 1);
                Plan actual = optimize(p);
                if (actual.minMultiplications() != expected) {
                    throw new AssertionError(
                            "dimensions=" + Arrays.toString(p)
                            + ", expected=" + expected
                            + ", actual=" + actual.minMultiplications());
                }
                checked++;
            }
        }
        return checked;
    }

    static void printCase(String name, int[] dimensions) {
        Plan result = optimize(dimensions);
        System.out.println(name + "=" + result.minMultiplications()
                + " order=" + result.parentheses());
    }

    public static void main(String[] args) {
        printCase("simple", new int[]{10, 30, 5, 60});
        printCase("classic",
                new int[]{30, 35, 15, 5, 10, 20, 25});
        printCase("one", new int[]{7, 11});
        printCase("tie", new int[]{10, 10, 10, 10});
        System.out.println("verified=" + verifySmall());
    }
}
~~~

Save as **`MatrixChainOrderDemo.java`** and run with **JDK 17 or later**:

~~~bash
javac MatrixChainOrderDemo.java
java MatrixChainOrderDemo
~~~

**Expected output:**

~~~text
simple=4500 order=((A1A2)A3)
classic=15125 order=((A1(A2A3))((A4A5)A6))
one=0 order=A1
tie=2000 order=(A1(A2A3))
verified=1089
~~~

### Explaining the Printed Cases

- **simple:** `[10,30,5,60]` has two parenthesizations; chooses `((A1A2)A3)` with cost 4500 instead of 27000.
- **classic:** six-matrix chain with optimal cost 15125 and parenthesization matching Section 8.
- **one:** single \(7\times11\) matrix A1; zero matrix multiplications needed, cost 0, expression `A1`.
- **tie:** three \(10\times10\) matrices. Both `((A1A2)A3)` and `(A1(A2A3))` cost 2000. Because `k` is tried in ascending order and ties are not replaced, the implementation prints `(A1(A2A3))` under the **smallest `k`** policy.
- **verified:** total tested dimension sequences equal `3²+3³+3⁴+3⁵+3⁶=9+27+81+243+729=1089`. Each is solved by DP and brute force over **all valid splits**, requiring identical costs.

Brute-force cross-checking is a great implementation check, especially for catching off-by-one `k` errors, `p` length bugs, length-1 intervals, and tied costs. It **does not replace** the inductive proof of optimality for all valid inputs.

### Why Use `boolean found` Instead of Only `Long.MAX_VALUE`?

For huge dimensions, a valid cost could actually equal `Long.MAX_VALUE` while still fitting in `long`. If we initialize `best=Long.MAX_VALUE` and update only on `candidate<best`, an exact `Long.MAX_VALUE` candidate would **fail to record `split`**. Using a `found` flag ensures the first candidate is always recorded, and subsequent candidates replace it only when strictly smaller.

**Arithmetic limits:** `Math.multiplyExact` or `Math.addExact` throws `ArithmeticException` when intermediate values exceed `long`, rather than silently returning corrupt numbers. For enormous dimensions, `BigInteger` can be used at higher time and memory cost.

One subtle detail: in a `long`-based implementation, a non-optimal split `k` might overflow `long` even when another split fits within `long`. The demo code **fails fast** on any overflow; it is **not a full `BigInteger` solver** that skips overflowing non-optimal candidates. Inputs with huge ranges must either move **all cost arithmetic** to a sufficiently wide numeric type or bound input sizes so every candidate fits in `long`.

## 12. Complexity Analysis

For `n` matrices:
- There are **\(n(n+1)/2 = Θ(n²)\)** nonempty intervals \([i,j]\).
- An interval of length \(L\) tests \(L-1\) split points.
- Total candidates evaluated:

\[
\sum_{L=2}^{n}(n-L+1)(L-1)
=\frac{n^3-n}{6}
=\Theta(n^3).
\]

Because each candidate uses O(1) operations on fixed-width numbers in the standard model, **DP time is Θ(n³)**. With `BigInteger`, arithmetic is no longer O(1), adding a bit-length factor.

**Space:** the two tables `cost[n][n]` and `split[n][n]` use **Θ(n²)** cells. Parenthesization reconstruction recurses over the tree up to depth O(n) in skewed cases; the output string has `n` labels and \(n-1\) pairs of parentheses. Counting multi-digit labels like `A1000`, string length is O(n log n), or O(n) in matrix-symbol count.

In Java, concatenating strings with `+` across recursive calls can take super-linear work due to intermediate copies. That **does not change the overall Θ(n³) DP bound** in this lesson, though sharing a `StringBuilder` avoids repeated string copying when optimizing output construction.

### Why Can't We Claim O(n) Time?

There are `n` matrices, yet we must choose how to group **many subintervals** across **many split points**. DP avoids checking Catalan-many trees, but the standard recurrence still inspects Θ(n³) split candidates. Do not confuse:
- **Number of matrix multiplications in any full tree:** always `n−1`.
- **Number of scalar multiplications:** varies by intermediate sizes, which is what we minimize.
- **Time to find the optimal order:** number of DP evaluations, Θ(n³) under this recurrence.

Every tree has exactly `n−1` **matrix-multiplication nodes**, yet each node can cost thousands or millions of different scalar operations; minimizing **node count** is meaningless here.

## 13. You Cannot Pick the Cheapest Immediate Pair and Expect Optimality

A tempting heuristic: "at each step, multiply the **two adjacent matrices with the smallest immediate cost** first." It works on some inputs, yet **is not optimal in general**.

Three-matrix counterexample:

~~~text
p = [4, 1, 100, 5]

A1: 4 x 1
A2: 1 x 100
A3: 100 x 5
~~~

**Initial pairwise multiplication** costs:
- \(A_1A_2\): `4×1×100 = 400`.
- \(A_2A_3\): `1×100×5 = 500`.

The "cheapest pair first" heuristic picks \(A_1A_2\) because `400 < 500`. However:
- \((A_1A_2)A_3\): first step 400; second step `4×100×5=2000` → **total 2400**.
- \(A_1(A_2A_3)\): first step 500; second step `4×1×5=20` → **total 520**.

**520 < 2400**, so picking the cheapest immediate adjacent pair is **wrong**.

Reason: a locally cheap multiplication can produce a **very wide or tall intermediate matrix**, making later multiplications far costlier. DP balances subinterval costs **together with the cost of multiplying intermediate results**, not just one adjacent pair.

This also underscores that a "plausible-looking" strategy cannot be claimed optimal without proof. One valid counterexample refutes optimality across all inputs.

## 14. Preconditions and Easily Confused Variants

### 14.1. Matrix Chain Must Be Compatible

Representing dimensions as `n+1` positive integers `p` enforces compatibility:

~~~text
A1: p0 x p1
A2: p1 x p2
...
An: p(n-1) x pn
~~~

If input is given as separate `(rows[i],cols[i])` pairs, validate `cols[i]==rows[i+1]` for all `i`. For example, \(10\times20\) and \(30\times5\) **cannot be multiplied directly**; never pack them blindly into a continuous `p` array.

### 14.2. Single Matrix or Zero Matrices

- **n=1:** single matrix, scalar multiplication cost is 0; output `A1`.
- **n=2:** only one grouping, cost `p0*p1*p2`.
- **n=0:** no multiplication chain under this problem's definition. The Java code rejects `dimensions.length < 2` rather than accessing `cost[0][-1]`.

### 14.3. Zero, Negative, or Huge Dimensions

In this lesson, all dimensions must be **positive**. Zero or negative values lie outside the model; `validate` rejects them. Some mathematical systems define degenerate 0-dimension matrices, which use a different convention and should not be conflated with the base cases here.

If `p[i]` is large, the product of three dimensions can overflow `int`, so never multiply in `int` and assign to `long` afterward. Cast to `long` **before** multiplying and check `long` overflow. Massive inputs may require `BigInteger` or tighter constraints.

### 14.4. Multiple Optimal Orders

For `p=[10,10,10,10]`, both groupings of three matrices cost 2000. Do not assert a **single** fixed parenthesization unless the specification defines a tie-breaking rule. In testing, separate:
- **Cost check:** exact unique minimum value.
- **Tree check:** valid grouping, preserves order, evaluates to the exact minimum cost.
- **Exact string check:** apply only when tie-breaking is explicitly specified.

### 14.5. Wall-Clock Runtime Need Not Scale Strictly with Scalar Multiplications

On real CPUs/GPUs with blocking, BLAS libraries, sparse matrices, or fast matrix multiplication algorithms, two parenthesizations can differ in memory traffic, cache locality, parallelism, and additions. Standard DP optimizes only **scalar multiplications under the \(a b c\) model**.

If you instead optimize **peak memory**, **wall-clock time**, **sparse intermediates**, or **tensor shapes**, states and objectives may change. Never claim the multiplication-minimal parenthesization always uses minimum RAM or runs fastest on all hardware.

### 14.6. Parenthesization vs. Reordering Matrices

Associativity \((AB)C=A(BC)\) allows changing **parentheses**, not reordering to \((BA)C\). For matrices in general, \(AB\ne BA\), and \(BA\) might not even be defined when dimensions do not match. Contiguous-interval DP states preserving leaf order are mandatory.

## 15. Common Programming Bugs and How to Avoid Them

| Bug | Consequence | Check |
| --- | --- | --- |
| Confusing matrix count `n` with length of `p` | Wrong table size or out-of-bounds | `n=p.length-1` |
| Using `p[i]*p[k]*p[j]` in 0-based code | Wrong root cost | 0-based code uses `p[i]*p[k+1]*p[j+1]` |
| Reading `cost[i][j]` before subintervals are ready | Wrong cost from default 0s | Fill by increasing `length` |
| Forgetting `m[i][i]=0` | Broken base cases | One matrix requires zero multiplications |
| Testing only midpoint `k` | Misses skewed optimal groupings | Try all `i<=k<j` |
| Picking cheapest immediate pair | Non-optimal globally | Test counterexample `p=[4,1,100,5]` |
| Not saving `split` | Have cost but cannot print optimal order | Save `split[i][j]` on updates |
| Using `<=` when keeping smallest `k` | Breaks tie-breaking policy | Update only on strict `<` |
| Using `Long.MAX_VALUE` sentinel without tracking `found` | Drops valid candidate equal to `Long.MAX_VALUE` | Use a `found` flag |
| Multiplying in `int` | Overflows before widening to `long` | Cast to `long` first and check overflow |
| Reconstructing wrong subintervals | Duplicate/missing leaves or infinite recursion | `[i,k]` and `[k+1,j]` |
| Thinking DP computes the product matrix | Misunderstands output | DP only finds cost + order |
| Minimizing the `n−1` matrix multiplications | Constant across all trees | Minimize **scalar** multiplications |
| Claiming always fastest at runtime | Ignores memory hierarchy and libraries | State the \(abc\) cost-model assumption |

### An Overlooked Dependency Bug

People sometimes loop `i` from `0` to `n−1`, then `j` from `i` to `n−1`, assuming both subintervals of every split are already filled. That is **not guaranteed**, because `cost[k+1][j]` sits in a row greater than `i` that **has not yet been computed**. Always loop by increasing **length** or another proven topological order, rather than an arbitrary table scan.

## 16. Testing Correctness and Brute-Force Verification

A test suite should include:
- **One matrix:** cost 0, parenthesization `A1`.
- **Two matrices:** cost equals product of all three dimensions.
- **Three skewed matrices:** verifies both groupings have different costs.
- **All equal dimensions:** multiple optimal groupings, verifies tie-breaking.
- **Dimension 1:** catches indexing bugs and tiny products.
- **Longer chains:** tests multi-level subintervals, e.g., 7 dimensions for 6 matrices.
- **Invalid inputs:** null, single-element `p`, zero/negative dimensions rejected per contract.
- **Large costs:** verifies `long` overflow detection or `BigInteger`, never silent wrap-around.
- **Off-center splits:** greedy counterexamples or wildly varying dimensions.

A simple oracle for tiny `n` **recursively tests every split** without memoization. Because each split spawns two subtrees, the oracle enumerates every valid parenthesization tree; taking the minimum cost gives ground truth on small inputs.

The accompanying Java program verifies **1089 dimension sequences** against this oracle. An even stronger check recomputes cost directly from the **split tree** and verifies:
1. Every matrix appears once in order.
2. Every multiplication has compatible dimensions.
3. The tree's total cost equals `minMultiplications`.

**A million passing tests do not replace a general proof**, yet together with invariants they catch implementation bugs and edge cases.

## 17. Practice Exercises and Answers

**Exercise 1 — Two parenthesizations.** Given `p=[10,30,5,60]`, compute the costs of \((A_1A_2)A_3\) and \(A_1(A_2A_3)\).

*Answer:* Left grouping costs `10×30×5 + 10×5×60 = 4500`; right grouping costs `30×5×60 + 10×30×60 = 27000`. Optimal is 4500.

**Exercise 2 — Filling length-2 entries.** Given `p=[5,10,3,12]`, compute `m[1][2]` and `m[2][3]`.

*Answer:* `m[1][2]=5×10×3=150`; `m[2][3]=10×3×12=360`.

**Exercise 3 — Choosing the split.** For `p=[5,10,3,12]`, compute `m[1][3]` over both `k` values.

*Answer:* `k=1`: `0+360+5×10×12=960`. `k=2`: `150+0+5×3×12=330`. Hence `m[1][3]=330`, order `((A1A2)A3)`.

**Exercise 4 — Understanding the base case.** With one matrix `A1` of size `7×11`, why is the optimal cost 0 rather than 77?

*Answer:* `A1` does not need to be multiplied by any other matrix. 77 is the element count of the matrix, not the scalar multiplications to compute the chain.

**Exercise 5 — Tracing `split`.** A six-matrix chain with `p=[30,35,15,5,10,20,25]` has `split[1][6]=3`, `split[1][3]=1`, `split[4][6]=5`. Write the full parenthesization.

*Answer:* `((A1(A2A3))((A4A5)A6))`. Total optimal cost 15125.

**Exercise 6 — Greedy counterexample.** For `p=[4,1,100,5]`, what does picking the cheapest immediate adjacent pair give? What is optimal?

*Answer:* Greedy picks `A1A2` costing 400, then multiplies by `A3` costing 2000, total 2400. Picking `A2A3` first costs 500, then `A1` times that result costs 20, optimal total 520.

**Exercise 7 — Complexity.** Why are there O(n²) states yet O(n³) runtime?

*Answer:* Each interval `[i,j]` tests `j−i` split points `k`. Summing candidates over all lengths gives \((n^3-n)/6\), so runtime is Θ(n³).

**Exercise 8 — 0-based Java indexing.** Given `dimensions=[10,30,5,60]`, interval `i=0, j=2`, split `k=1`, what is the root node cost under the 0-based formula?

*Answer:* `p[0]*p[2]*p[3] = 10×5×60 = 3000`. Combined with the left interval cost 1500, total is 4500.

**Exercise 9 — Tied costs.** Three `10×10` matrices have how many parenthesizations, and what are their costs?

*Answer:* Two parenthesizations, both costing \(1000+1000=2000\). When trying `k` in ascending order and updating only on strict inequality, `k=1` (1-based) is kept, printing `(A1(A2A3))`.

**Exercise 10 — Alternative objective.** If a problem asks to minimize intermediate memory instead of scalar multiplications, can you reuse `m[i][j]` and the same min-cost formula unchanged?

*Answer:* Not automatically. Intermediate buffer sizes and lifetimes depend on execution scheduling; a new state or objective—or multi-criteria trade-offs—may be needed.

## Key Takeaways

- **Problem:** find a parenthesization of \(A_1A_2\cdots A_n\) in **fixed order** minimizing scalar multiplications.
- **Input:** \(A_i\) has size \(p_{i-1}\times p_i\), so only the `n+1`-length dimension array `p` is needed.
- **State:** `m[i][j]` is the optimal cost for \(A_i\cdots A_j\); `m[i][i]=0`.
- **Transition:** test every `k` from `i` to `j−1`, taking `m[i][k]+m[k+1][j]+p[i-1]*p[k]*p[j]`.
- **Evaluation order:** increasing **chain length**, ensuring shorter subintervals are already computed.
- **Reconstruction:** store `split[i][j]` and recursively parenthesize both subtrees.
- **Standard complexity:** Θ(n³) time, Θ(n²) space for the two tables.
- **Correctness:** induction on chain length using optimal substructure of both subtrees.
- **No naive greedy:** the cheapest immediate pair can cause huge total chain costs.
- **Do not conflate models:** minimum scalar multiplications need not minimize memory, I/O, or wall-clock time; 0-based Java requires exact index offsets and overflow checks.
