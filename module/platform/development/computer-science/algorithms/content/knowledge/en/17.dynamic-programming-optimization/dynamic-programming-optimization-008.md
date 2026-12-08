# Convex Hull Trick for Linear Transitions

**Convex Hull Trick (CHT)** is a dynamic programming optimization technique when a state transition can be written as **querying the minimum or maximum value of multiple linear functions**. Each prior choice `j` creates a line `y=m_jx+b_j`; at current state `i`, we want the line yielding the smallest/largest value at coordinate `x_i`. Instead of scanning all `j<i` in `O(n²)` time, we maintain a data structure of lines to answer quickly.

CHT is not a "trick for every formula containing multiplication." One must **transform algebraically correctly**, prove which lines are inserted before querying, verify the ordering of **slopes** and **query coordinates (query x)**, handle lines with equal slope, and prevent **overflow errors when comparing intersections**.

In **Dynamic Programming Optimization**, this is a key example of recognizing geometry hidden behind a DP recurrence. The lesson presents three implementation levels:

1. **`O(n²)` DP** as the baseline solution for verification;
2. **Monotone Convex Hull Trick** using a deque, `O(n)` operations when slopes and query coordinates have suitable order;
3. **Li Chao tree over discrete coordinates**, `O(log K)` per line addition/query when `K` query coordinates are known upfront, usable when slopes and queries are **not** ordered.

At the end is complete Java 17+ code, stdout examples, and testing against an independent slow algorithm.

## 1. Recognizing the problem form: min/max of lines

Suppose:

```text
dp[i] = base(i) + min_{0 <= j < i} {
    m(j) * x(i) + b(j)
}
```

Where:

- `i`: current state being computed.
- `j<i`: previously solved states.
- `x(i)`: coordinate value used to **query** the line structure.
- `m(j)`: slope of the line generated from state `j`.
- `b(j)`: intercept, which may include `dp[j]`.
- `base(i)`: part independent of `j`, added after obtaining the min value.

At the time `dp[i]` is computed, the valid lines are those corresponding to **exact `j<i`**. Denote:

```text
line_j(x) = m(j) * x + b(j)

best(i) = min_{0 <= j < i} line_j(x(i))

dp[i] = base(i) + best(i)
```

**CHT optimizes the `best(i)` part, without altering the DP definition itself.** When using Li Chao/CHT, we must ensure we never query a line generated from `dp[i]` or future states. Inserting line `i` **before** computing `dp[i]` breaks the dependency order and can fabricate invalid solutions.

### From candidates to a "lower envelope"

Each `j` yields a line `y=m_jx+b_j`. The target function:

```text
F(x) = min_j (m_j*x + b_j)
```

is the **lower envelope** of the lines. Some lines never attain the min at any `x` in the domain considered; they can be discarded given a valid proof. For **max** queries, use the upper envelope or negate signs:

```text
max_j(m_j*x + b_j)
= - min_j((-m_j)*x + (-b_j))
```

Signs and slope order direction must be handled consistently. This lesson directly implements **min**; never copy min comparison formulas straight into max without adjusting signs.

### When is CHT not yet usable?

Formulas where `j` lies inside a nonlinear expression **inseparable into `m_jx_i+b_j`** cannot use CHT directly. For instance, a transition depending on both `i,j` inseparably, or a cost with a window constraint `j∈[L_i,R_i]` varying with `i`, needs additional candidate-lifetime management or another DP optimization.

Another requirement is a **valid DP evaluation order**: when forming a line from state `j`, `dp[j]` must already be computed. CHT cannot fix wrong dependency relations or states missing variables.

## 2. Running example: sum of squared segment sums

Given an integer array `a[0..n−1]`, define prefix sums:

```text
S[0] = 0
S[i] = a[0] + a[1] + ... + a[i-1]  (1 <= i <= n)
```

We want to partition `n` elements into nonempty contiguous segments. Each segment `[j,i)` costs:

```text
cost(j,i) = (S[i] - S[j])^2 + C
```

Where `C` is a fixed fee **per segment** (can be positive, 0, or negative; total segments remain finite). Let `dp[i]` be the **minimum total cost to partition the first `i` elements**:

```text
dp[0] = 0

dp[i] = min_{0 <= j < i} {
    dp[j] + (S[i] - S[j])^2 + C
}
```

The DP step is valid because in an optimal partition of prefix `[0,i)`, the last segment is `[j,i)` for some `j<i`. The preceding prefix `[0,j)` must have optimal cost `dp[j]`; otherwise, substituting a better partition would improve the global plan.

### Expanding the square to reveal lines

```text
dp[j] + (S[i] - S[j])^2 + C

= dp[j] + S[i]^2 - 2*S[i]*S[j] + S[j]^2 + C

= S[i]^2 + C
  + [(-2*S[j]) * S[i] + (dp[j] + S[j]^2)]
```

Set:

```text
x_i = S[i]
m_j = -2*S[j]
b_j = dp[j] + S[j]^2

line_j(x) = m_j*x + b_j
```

This yields exact:

```text
dp[i] = S[i]^2 + C + min_{0 <= j < i} line_j(S[i])
```

Execution steps:

```text
1. dp[0] = 0; insert line_0(x) = 0*x + 0 into structure.
2. For i = 1..n:
     x = S[i]
     best = queryMin(x)              // only line_j with j<i present
     dp[i] = S[i]^2 + C + best
     addLine(-2*S[i], dp[i] + S[i]^2)
3. Return dp[n].
```

**Relationship between increasing/decreasing directions:**

- If **all `a[i]≥0`**, then `S[i]` is **nondecreasing**, so query coordinates `x_i=S[i]` are **nondecreasing**.
- When `S[j]` is nondecreasing, slopes `m_j=−2S[j]` are **nonincreasing** (decreasing or equal).
- Both conditions match **deque-based CHT** for min queries in this lesson.
- If negative numbers exist, `S[i]` can rise and fall erratically, and added slopes lack order. Then **never** use the monotone deque version ignoring its assumptions; use Li Chao, or another suitable structure.

### Nonnegative example

```text
a = [2, 1, 3, 0, 2]
C = 4
S = [0, 2, 3, 6, 6, 8]
```

Slow DP table:

| `i` | `S[i]` | Candidate values `dp[j]+(S[i]-S[j])²+C` | `dp[i]` |
| ---: | ---: | --- | ---: |
| 0 | 0 | Base | 0 |
| 1 | 2 | `j=0: 0+4+4=8` | **8** |
| 2 | 3 | `j=0: 13; j=1: 8+1+4=13` | **13** |
| 3 | 6 | `j=0: 40; j=1: 28; j=2: 26` | **26** |
| 4 | 6 | `j=0:40; j=1:28; j=2:26; j=3:30` | **26** |
| 5 | 8 | `j=0:68; j=1:48; j=2:42; j=3:34; j=4:34` | **34** |

Result:

```text
dp = [0, 8, 13, 26, 26, 34]
```

Element `a[3]=0` creates `S[3]=S[4]`, meaning **two lines have the same slope**. A correct implementation must handle this case without dividing by a slope difference of 0.

### Example with negative numbers

```text
a = [2, -5, 1, 4]
C = 3
S = [0, 2, -3, -2, 2]

dp[0] = 0
dp[1] = 7
dp[2] = 12
dp[3] = 7
dp[4] = 7
```

Here `S` does not increase monotonically, so new slopes `−2S[j]` do not decrease monotonically either. The **Li Chao** version in section 7 computes exact:

```text
dp = [0, 7, 12, 7, 7]
```

## 3. Baseline O(n²) solution: oracle to verify optimization

Direct solution from the formula:

```java
// Illustrative method: prefix[] is already long prefix sums.
static long[] quadraticDP(long[] prefix, long penalty) {
    int n = prefix.length - 1;
    long[] dp = new long[n + 1];
    for (int i = 1; i <= n; i++) {
        long best = Long.MAX_VALUE;
        for (int j = 0; j < i; j++) {
            long delta = Math.subtractExact(prefix[i], prefix[j]);
            long square = Math.multiplyExact(delta, delta);
            long candidate = Math.addExact(
                Math.addExact(dp[j], square), penalty);
            best = Math.min(best, candidate);
        }
        dp[i] = best;
    }
    return dp;
}
```

The snippet above is **not a standalone program**, missing imports/class. For `n` elements, the total number of `(j,i)` pairs is:

```text
1 + 2 + ... + n = n(n+1)/2 = Θ(n²)
```

Space for `dp[]` is `O(n)`; plus `O(n)` for prefix. When `n` is very small, the `O(n²)` solution may be the **best choice for simplicity**.

The slow version plays a vital role in QA: it directly expresses the mathematical specification, **without** using hull geometry or Li Chao. Comparing CHT results against this baseline on small inputs catches sign bugs, line-insertion order bugs, and duplicate-slope bugs.

**For very large integers:** `Math.multiplyExact`, `Math.addExact`, and `Math.subtractExact` throw `ArithmeticException` if intermediate results exceed `long`. The main Java example uses them to **avoid silently returning wrong results from overflow**. This is a value-bounded contract; if a problem supplies data whose squares/sums exceed `long`, `BigInteger` or another safe numeric type/procedure must be used for the entire computation.

## 4. Deque CHT when adding decreasing slopes and querying increasing x

For **min**, suppose we add lines sequentially with:

```text
m_1 >= m_2 >= m_3 >= ...
```

and queries with:

```text
x_1 <= x_2 <= x_3 <= ...
```

We maintain a deque of lines still potentially optimal for current/future queries. Lines popped from the **front** or **back** of the deque will never be needed again, under the proven ordering conditions.

**Do not flip conventions carelessly:** This setup is specifically for **min, nonincreasing slopes, nondecreasing x**. Symmetric variants exist for max/other slope directions, yet pop conditions and comparisons must be adapted properly. Taking min code and running it on a `max` problem without adjusting signs can introduce severe errors.

### 4.1. Querying min from the front of the deque

Suppose the first two lines `L₁` and `L₂` have slopes `m₁>m₂`. As `x` increases, the smaller-slope line `L₂` eventually becomes no worse than `L₁` for all sufficiently large `x`. If at the current query:

```text
L₂(x) <= L₁(x)
```

then from here onward (for `x'≥x`), `L₂(x')≤L₁(x')`. Hence we can **pop front `L₁`** without affecting any future query.

Pseudocode:

```text
query(x):
    require x >= previous_query_x
    while deque has at least 2 lines
          and value(deque[1],x) <= value(deque[0],x):
        pop_front()
    return value(deque.front,x)
```

Equal-slope lines should be handled beforehand in `addLine`; then the deque holds **strictly decreasing** slopes, making the future-dominance argument cleaner.

**When values tie:** Use `<=` to pop the front line. At the current `x` both lines give the same min; for subsequent queries, the smaller-slope line will be better or equal, so popping remains valid **if only the min value is needed**. If the problem also asks for a specific index `j` under a special tie-break rule, handle tie-breaking separately rather than assuming the returned index matches the `O(n²)` version.

### 4.2. Adding a line and popping from the back

Suppose three consecutive lines `A,B,C` have strictly decreasing slopes:

```text
m_A > m_B > m_C
```

Looking at the lower envelope, line `B` can only be the optimal choice on an `x`-interval between the point where `B` overtakes `A` and the point where `C` overtakes `B`.

Intersection x-coordinates:

```text
x_AB = (b_B - b_A) / (m_A - m_B)
x_BC = (b_C - b_B) / (m_B - m_C)
```

Both denominators are **positive** under the assumed slope order. If:

```text
x_AB >= x_BC
```

then `B` has no interval where it is **strictly better than both A and C**, so `B` can be removed from the lower envelope. When intersections coincide, at the shared intersection we still retain at least one line achieving the min; removing `B` does not affect the value.

No floating-point division is needed. Cross-multiply with two positive denominators:

```text
(b_B - b_A) * (m_B - m_C)
    >=
(b_C - b_B) * (m_A - m_B)
```

That is the **redundancy condition** used to pop the second-to-last line in the deque when inserting `C`.

### 4.3. Avoiding floating point and cross-multiplication overflow

A common mistake is computing `x_AB` and `x_BC` in `double` and comparing. With very large integer coefficients, rounding error can flip the comparison when intersections are close. Using **exact integer cross-multiplication** is mathematically safe.

However, multiplying two `long` differences can **overflow 64 bits**. In the Java program, the four differences are converted to `BigInteger` before multiplying, then compared with `compareTo`. This is a transparent choice prioritizing correctness; it incurs object allocation and multi-word arithmetic overhead compared to extreme optimizations using 128-bit arithmetic or smaller coefficient bounds.

Approach:

```java
// Illustrative: a,b,c are Lines; slope a>b>c.
BigInteger left =
    BigInteger.valueOf(b.intercept())
        .subtract(BigInteger.valueOf(a.intercept()))
        .multiply(
            BigInteger.valueOf(b.slope())
                .subtract(BigInteger.valueOf(c.slope())));

BigInteger right =
    BigInteger.valueOf(c.intercept())
        .subtract(BigInteger.valueOf(b.intercept()))
        .multiply(
            BigInteger.valueOf(a.slope())
                .subtract(BigInteger.valueOf(b.slope())));

boolean redundant = left.compareTo(right) >= 0;
```

The snippet above illustrates cross-multiplication, not a standalone class. The full code in section 9 uses a `Line` record and concise accessor methods.

### 4.4. Equal-slope lines: keep the best intercept

Two lines `L₁(x)=mx+b₁` and `L₂(x)=mx+b₂` share the same slope. For **min**:

- If `b₁<b₂`: `L₁` is better at **every `x`**; discard `L₂`.
- If `b₂<b₁`: discard `L₁`.
- If `b₁=b₂`: the two lines are identical; keep just one.

**Never compute an intersection by dividing by `m₁−m₂=0`.** The deque version handles equality immediately upon insertion and applies cross-multiplication only to **strictly decreasing** slopes.

In the example with `a[i]=0`, prefix sums repeat and produce equal-slope lines; handling this is a mandatory requirement, not just a "rare" case.

### 4.5. Why is total time O(n) amortized?

Each line is **pushed exactly once**. Afterward it may:

- Be popped at the **back of the deque** for becoming redundant;
- Or be popped at the **front of the deque** because the next line is better for all future queries x;
- Or remain in the deque.

A line never re-enters once popped. Therefore total pushes/pops across **all n lines** are `O(n)`, even though a single add/query call might pop many lines. This is **amortized** analysis, not an `O(1)` worst-case guarantee per individual call.

Treating each fixed-width integer comparison as `O(1)`, total work is **`O(n)` structure operations** and **`O(n)` worst-case space** for the deque. In the program using `BigInteger` for intersection comparisons, there is bit-length and object allocation overhead; with `long` input coefficients, the bit-width of the cross-product is bounded by a relatively small constant, though JVM overhead is still worth measuring when high performance is critical.

## 5. Geometric example: a line can be eliminated

Consider three lines:

```text
A(x) = 5*x + 0
B(x) = 3*x + 1
C(x) = 1*x + 0
```

Slopes decrease: `5>3>1`. Intersections:

```text
x_AB = (1-0)/(5-3) = 0.5
x_BC = (0-1)/(3-1) = -0.5
```

Because `0.5≥−0.5`, line `B` is **never better than both A and C** on the lower envelope, and can be dropped.

Querying at nondecreasing points:

| `x` | `A(x)` | `B(x)` | `C(x)` | Min |
| ---: | ---: | ---: | ---: | ---: |
| `−2` | −10 | −5 | −2 | **−10** |
| `0` | 0 | 1 | 0 | **0** |
| `2` | 10 | 7 | 2 | **2** |

At each query, if the front line is matched or beaten by the next line, we can permanently drop it since subsequent `x` never decrease. The Java code prints:

```text
Hull lines after redundant removal: 2
Hull queries [-2,0,2]: [-10, 0, 2]
```

Another example:

```text
L1(x)=2*x+5
L2(x)=2*x+3
```

Both lines share slope 2, with `L₂` better everywhere. Keep `L₂`. This also avoids division by 0 in intersection formulas.

## 6. Applicability boundaries of deque CHT: two kinds of monotonicity

Sufficient conditions for the **deque version in this lesson** are:

1. **Slope insertion order:** each new line has slope **no greater than the previous slope**. When two lines share slope, keep the smaller intercept.
2. **Query order:** each new `x` is **no smaller than the previous query `x`**.
3. **Objective is the min value**, with no complex index tie-breaking rules.
4. Lines are formed from completed states, with no need to delete a line due to independent expiration constraints.

If **condition 1 is missing**, inserting lines with arbitrary slopes breaks the lower-envelope order in the deque. If **condition 2 is missing**, a line popped from the front for not being best at the current x can become optimal again at a **smaller** x in the future. Once popped, it cannot be recovered.

**Case where only slopes are monotonic, queries are not:** One can maintain lines on the hull ordered by intersection points and binary search the optimal line for `x`, rather than popping the front permanently. Query time is typically `O(log n)` when intersections are properly represented; this requires a different algorithm from the front-consuming deque in the example.

**Case where neither is ordered:** Use a **Li Chao tree** when query domain/coordinates are known, or a general dynamic hull structure in suitable settings.

**Maximization problems:** One can map every line `(m,b)` to `(−m,−b)`, query min, and negate the answer, though negating also reverses slope order. Rebuild the structure for the new direction or pick the matching variant.

### Counterexample for popping the front then querying a smaller x

With `A(x)=5x` and `C(x)=x`:

- At `x=2`, `C(2)=2` beats `A(2)=10`. The monotone deque can pop `A`.
- If the next query is `x=−2`, `A(−2)=−10` beats `C(−2)=−2`.
- Because `A` was discarded, the result can be wrong.

Thus nondecreasing query x is a **mandatory precondition**, not an optional optimization detail.

## 7. Li Chao tree when slopes and x are non-monotonic

A **Li Chao tree** stores a set of lines over a coordinate domain `x`. The idea is that each node manages a coordinate segment and holds a line performing well at the **midpoint coordinate**; when inserting a new line, comparing at a couple of points decides which line stays at the node and which might still win in **one half of the segment**.

Properties for **min**:

- Lines can be inserted with **arbitrary slopes**.
- Queries `x` can arrive in **arbitrary order**.
- Over a discrete domain of `K` known points, adding a line or querying a point takes **`O(log K)`** on a suitable segment tree.
- Tree space is **`O(K)`** nodes/slots on the discrete domain, excluding external line lists.

### 7.1. Using n known query coordinates in DP

In the partitioning problem, all query coordinates are:

```text
x_i = S[i], i=1..n
```

Although `dp[i]` is unknown beforehand, **`S[i]` can be computed from the input array**. Thus we can:

1. Collect `S[1],...,S[n]`.
2. **Sort and deduplicate** to get strictly increasing `xs[0..K−1]`.
3. Build the Li Chao tree over indices `0..K−1`, each position having real coordinate `xs[index]`.
4. For each `i`, query at `S[i]` (guaranteed to lie in `xs`), compute `dp[i]`, then add the line for `j=i`.

This is called **discrete-coordinate Li Chao**. It requires no assumptions on query order or slope order. However, it **requires knowing all valid query coordinates upfront**. If an application needs to query an arbitrary `x` not in the list, use a Li Chao variant over the full integer range (or another structure) instead of blindly querying a tree built only for discrete points.

### 7.2. Inserting a line: left point and midpoint

A node managing coordinates `xs[l..r]` holds current line `old`. When inserting `incoming`:

- Compare `incoming` with `old` at left coordinate `xs[l]` and midpoint `xs[mid]`.
- The better line at the **midpoint** is kept at the node.
- The other line can improve the min value in at most **one** child branch because the difference of two lines is also linear, changing sign at most once.
- Pick the left branch if the better/worse comparison differs between left and midpoint; otherwise pick the right branch.
- Continue until reaching a leaf or an empty node.

The code uses **strict `<`** comparisons; on ties, one line is retained by the implementation rule; because only the min value is needed, tie ordering between two lines does not affect the answer.

Why `O(log K)` holds: each insertion descends along **one branch** at each level; tree depth is balanced in the number of coordinates `K`.

### 7.3. Querying a coordinate

Locate index `index` of `x` in the sorted array `xs`. Walk from the root down to that leaf, taking the min of:

```text
value(line_at_node, x)
```

across all populated nodes along the path. The Li Chao invariant guarantees the obtained min equals the minimum of **all inserted lines** at `x`. A line kept at a higher node is still evaluated when querying down toward a child.

**No need to store all lines at a node.** A line replaced at a node is pushed down to the appropriate branch to preserve its ability to contribute to the min.

### 7.4. Complexity in DP

There are at most `n` coordinates `S[1..n]`; duplicates can make `K<n`:

- Building prefix sums: `O(n)`.
- Sorting/deduplicating coordinates: `O(n log n)`.
- Roughly `n+1` line insertions, `n` queries: `O(n log K)`.
- Total **`O(n log n)` time**, `O(n)` auxiliary memory for prefix, coordinates, dp, and tree.
- No assumption that `a[i]≥0`.

Li Chao can be **slower than deque** on monotonic inputs due to tree overhead and coordinate sorting. Choose the more general structure only when the problem actually needs it.

## 8. Numerical precision errors and large values

### 8.1. Precision error when computing intersections with double

Suppose slopes and intercepts have magnitudes near integer limits. Two intersection x-coordinates might differ by very little relative to their scale. `double` has only ~53 bits of significand precision, so comparing via division can round two intersections to the same value or invert their order.

With integer data, it is better to **cross-multiply in exact integers**. If cross-multiplication risks overflowing `long`, use `BigInteger` for the comparison.

### 8.2. Overflow when evaluating a line

In Java:

```java
long y = slope * x + intercept;
```

can **overflow before adding** without throwing an error. A bogus negative result can become the "min" and corrupt the entire DP.

The program uses:

```java
long y = Math.addExact(
    Math.multiplyExact(slope, x),
    intercept);
```

If mathematics exceeds `long` in an intermediate step, the API throws `ArithmeticException` instead of returning a wrong value. This is a **fail-fast** design, not arbitrary-precision arithmetic.

### 8.3. Overflow when squaring and computing slope

`S[i]^2` and `−2*S[j]` can also overflow. The code uses `Math.multiplyExact`, `Math.addExact`, and `Math.subtractExact` at the corresponding steps. For very large inputs, switch the **entire** computation chain (`dp`, slope, intercept, query value) to `BigInteger` or enforce strict arithmetic bounds, rather than fixing only one multiplication.

### 8.4. Intersections only need exact ordering, not exact x values

In deque CHT, we do not need to know intersection locations to some number of decimal places. We only need whether `x_AB≥x_BC`. Comparing fractions via cross-multiplication preserves order accurately. With strictly decreasing slopes, denominators are positive; if slopes are unordered, the cross-multiplication formula **no longer preserves the same inequality direction**.

### 8.5. Tie cases

If two lines yield the same min at `x`, either line returns the **correct value**. Yet if the problem requires reconstructing the optimal partition prioritizing smallest or largest `j`, store `id=j` in each line and apply a separately proven tie-breaker. The sample code below **returns DP values**, without guaranteeing which transition index `j` is picked among multiple optimal solutions.

## 9. Java 17+ — slow DP, deque CHT, and discrete Li Chao

The program **ConvexHullDPDemo.java** contains:

- `quadraticDP(a,C)`: original `O(n²)` formula, serving as an oracle.
- `monotoneCHT(a,C)`: accepts only `a[i]≥0`, using a deque of lines with nonincreasing slopes and nondecreasing queries `x_i`.
- `liChaoDP(a,C)`: accepts negative/positive numbers, arbitrary line additions, arbitrary query x from the compressed prefix-sum list.
- `MonotoneHull`: adds lines, eliminates duplicate slopes, prunes redundant lines via `BigInteger`, pops front on nondecreasing queries x.
- `DiscreteLiChao`: tree over known query coordinates; each node stores at most one line.
- `verifySmallCases()`: tests all short inputs with small values, cross-checking **both** optimizations against the `O(n²)` solution and covering negative numbers, zeros, and duplicate slopes.

**Code specification:** Input `int[]` is not mutated; fee `C` is `long`; output `long[]` includes `dp[0]..dp[n]` so learners can inspect the whole table. `Math.*Exact` throws if operations exceed `long` limits. An empty array is valid and returns `[0]`.

### Full code: ConvexHullDPDemo.java

```java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;

public class ConvexHullDPDemo {
    record Line(long slope, long intercept) {
        long at(long x) {
            return Math.addExact(
                Math.multiplyExact(slope, x), intercept);
        }
    }

    static long square(long x) {
        return Math.multiplyExact(x, x);
    }

    static long[] prefix(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("null input");
        }
        long[] s = new long[a.length + 1];
        for (int i = 0; i < a.length; i++) {
            s[i + 1] = Math.addExact(s[i], a[i]);
        }
        return s;
    }

    // From j: line_j(x) = -2*S[j]*x + dp[j] + S[j]^2.
    static Line makeLine(long sj, long dpj) {
        return new Line(
            Math.multiplyExact(-2L, sj),
            Math.addExact(dpj, square(sj)));
    }

    // Original O(n^2) solution, used for verification.
    static long[] quadraticDP(int[] a, long fee) {
        long[] s = prefix(a);
        int n = a.length;
        long[] dp = new long[n + 1];

        for (int i = 1; i <= n; i++) {
            long best = Long.MAX_VALUE;
            for (int j = 0; j < i; j++) {
                long delta = Math.subtractExact(s[i], s[j]);
                long candidate = Math.addExact(
                    Math.addExact(dp[j], square(delta)), fee);
                best = Math.min(best, candidate);
            }
            dp[i] = best;
        }
        return dp;
    }

    static final class MonotoneHull {
        // Requires nonincreasing added slopes, nondecreasing query x.
        private final Deque<Line> lines = new ArrayDeque<>();
        private long lastQuery = Long.MIN_VALUE;

        // With ma > mb > mc, b is redundant if x_ab >= x_bc.
        private static boolean redundant(Line a, Line b, Line c) {
            BigInteger left =
                BigInteger.valueOf(b.intercept())
                    .subtract(BigInteger.valueOf(a.intercept()))
                    .multiply(
                        BigInteger.valueOf(b.slope())
                            .subtract(BigInteger.valueOf(c.slope())));
            BigInteger right =
                BigInteger.valueOf(c.intercept())
                    .subtract(BigInteger.valueOf(b.intercept()))
                    .multiply(
                        BigInteger.valueOf(a.slope())
                            .subtract(BigInteger.valueOf(b.slope())));
            return left.compareTo(right) >= 0;
        }

        void add(Line incoming) {
            if (!lines.isEmpty()
                    && incoming.slope() > lines.peekLast().slope()) {
                throw new IllegalArgumentException(
                    "slopes must be nonincreasing");
            }

            // Same slope: keep only the smallest intercept.
            if (!lines.isEmpty()
                    && incoming.slope() == lines.peekLast().slope()) {
                if (incoming.intercept()
                        >= lines.peekLast().intercept()) {
                    return;
                }
                lines.removeLast();
            }

            // Check if second-to-last line is still needed.
            while (lines.size() >= 2) {
                Line b = lines.removeLast();
                Line a = lines.peekLast();
                if (!redundant(a, b, incoming)) {
                    lines.addLast(b);
                    break;
                }
            }
            lines.addLast(incoming);
        }

        long query(long x) {
            if (lines.isEmpty()) {
                throw new IllegalStateException("no lines");
            }
            if (x < lastQuery) {
                throw new IllegalArgumentException(
                    "queries must be nondecreasing");
            }
            lastQuery = x;

            while (lines.size() >= 2) {
                Line first = lines.removeFirst();
                Line second = lines.peekFirst();
                if (second.at(x) <= first.at(x)) {
                    // first will never be better at future x.
                    continue;
                }
                lines.addFirst(first);
                break;
            }
            return lines.peekFirst().at(x);
        }

        int size() {
            return lines.size();
        }
    }

    // Used when a[i] >= 0 so S[i] and query x are nondecreasing.
    static long[] monotoneCHT(int[] a, long fee) {
        long[] s = prefix(a);
        for (int value : a) {
            if (value < 0) {
                throw new IllegalArgumentException(
                    "monotone CHT needs nonnegative increments");
            }
        }

        int n = a.length;
        long[] dp = new long[n + 1];
        MonotoneHull hull = new MonotoneHull();
        hull.add(makeLine(s[0], dp[0]));

        for (int i = 1; i <= n; i++) {
            long x = s[i];
            long best = hull.query(x);
            dp[i] = Math.addExact(
                Math.addExact(square(x), fee), best);

            // Only insert line_i AFTER dp[i] is finalized.
            hull.add(makeLine(x, dp[i]));
        }
        return dp;
    }

    static final class DiscreteLiChao {
        private final long[] xs;  // Strictly increasing.
        private final Line[] tree;

        DiscreteLiChao(long[] queryCoordinates) {
            if (queryCoordinates == null
                    || queryCoordinates.length == 0) {
                throw new IllegalArgumentException(
                    "need at least one query coordinate");
            }
            long[] sorted = queryCoordinates.clone();
            Arrays.sort(sorted);
            int count = 0;
            for (long x : sorted) {
                if (count == 0 || sorted[count - 1] != x) {
                    sorted[count++] = x;
                }
            }
            this.xs = Arrays.copyOf(sorted, count);
            if (count > (Integer.MAX_VALUE - 5) / 4) {
                throw new IllegalArgumentException("too many x values");
            }
            this.tree = new Line[4 * count + 5];
        }

        void add(Line line) {
            addAt(1, 0, xs.length - 1, line);
        }

        // Keep at node the line best at midpoint coordinate.
        private void addAt(int node, int left, int right,
                           Line incoming) {
            if (tree[node] == null) {
                tree[node] = incoming;
                return;
            }

            int mid = left + (right - left) / 2;
            Line incumbent = tree[node];
            boolean betterLeft =
                incoming.at(xs[left]) < incumbent.at(xs[left]);
            boolean betterMid =
                incoming.at(xs[mid]) < incumbent.at(xs[mid]);

            if (betterMid) {
                tree[node] = incoming;
                incoming = incumbent;
            }
            if (left == right) {
                return;
            }

            if (betterLeft != betterMid) {
                addAt(2 * node, left, mid, incoming);
            } else {
                addAt(2 * node + 1, mid + 1, right, incoming);
            }
        }

        long query(long x) {
            int index = Arrays.binarySearch(xs, x);
            if (index < 0) {
                throw new IllegalArgumentException(
                    "x not in known coordinates");
            }
            if (tree[1] == null) {
                throw new IllegalStateException("no lines");
            }
            return queryAt(1, 0, xs.length - 1, index, x);
        }

        private long queryAt(int node, int left, int right,
                             int index, long x) {
            long best = tree[node] == null
                    ? Long.MAX_VALUE : tree[node].at(x);
            if (left == right) {
                return best;
            }
            int mid = left + (right - left) / 2;
            long child = index <= mid
                    ? queryAt(2 * node, left, mid, index, x)
                    : queryAt(2 * node + 1, mid + 1, right, index, x);
            return Math.min(best, child);
        }
    }

    // Elements a[i] may be negative, positive, or zero.
    static long[] liChaoDP(int[] a, long fee) {
        long[] s = prefix(a);
        int n = a.length;
        long[] dp = new long[n + 1];
        if (n == 0) {
            return dp;
        }

        long[] queries = Arrays.copyOfRange(s, 1, n + 1);
        DiscreteLiChao hull = new DiscreteLiChao(queries);
        hull.add(makeLine(s[0], dp[0]));

        for (int i = 1; i <= n; i++) {
            long x = s[i];
            long best = hull.query(x);
            dp[i] = Math.addExact(
                Math.addExact(square(x), fee), best);
            hull.add(makeLine(x, dp[i]));
        }
        return dp;
    }

    record Verification(int arbitraryCases, int monotoneCases) {}

    static Verification verifySmallCases() {
        int arbitrary = 0;
        int monotone = 0;

        // All arrays of length 0..5 over {-2,-1,0,1,2}:
        // 1+5+25+125+625+3125 = 3906 arrays.
        int variants = 1;
        for (int n = 0; n <= 5; n++) {
            for (int encoded = 0; encoded < variants; encoded++) {
                int[] a = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    a[i] = code % 5 - 2;
                    code /= 5;
                }

                for (long fee : new long[]{-2L, 0L, 3L}) {
                    long[] expected = quadraticDP(a, fee);
                    long[] actual = liChaoDP(a, fee);
                    if (!Arrays.equals(expected, actual)) {
                        throw new AssertionError(
                            "Li Chao mismatch: " + Arrays.toString(a));
                    }
                    arbitrary++;
                }
            }
            variants *= 5;
        }

        // All arrays of length 0..6 over {0,1,2}:
        // 1+3+9+27+81+243+729 = 1093 arrays.
        variants = 1;
        for (int n = 0; n <= 6; n++) {
            for (int encoded = 0; encoded < variants; encoded++) {
                int[] a = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    a[i] = code % 3;
                    code /= 3;
                }

                for (long fee : new long[]{-2L, 0L, 3L}) {
                    long[] expected = quadraticDP(a, fee);
                    long[] actual = monotoneCHT(a, fee);
                    if (!Arrays.equals(expected, actual)
                            || !Arrays.equals(expected, liChaoDP(a, fee))) {
                        throw new AssertionError(
                            "monotone mismatch: " + Arrays.toString(a));
                    }
                    monotone++;
                }
            }
            variants *= 3;
        }
        return new Verification(arbitrary, monotone);
    }

    public static void main(String[] args) {
        int[] nonnegative = {2, 1, 3, 0, 2};
        System.out.println("Prefix nonnegative: "
                           + Arrays.toString(prefix(nonnegative)));
        System.out.println("Quadratic: "
                           + Arrays.toString(quadraticDP(nonnegative, 4)));
        System.out.println("Deque CHT: "
                           + Arrays.toString(monotoneCHT(nonnegative, 4)));
        System.out.println("Li Chao: "
                           + Arrays.toString(liChaoDP(nonnegative, 4)));

        int[] signed = {2, -5, 1, 4};
        System.out.println("Prefix signed: "
                           + Arrays.toString(prefix(signed)));
        System.out.println("Quadratic signed: "
                           + Arrays.toString(quadraticDP(signed, 3)));
        System.out.println("Li Chao signed: "
                           + Arrays.toString(liChaoDP(signed, 3)));

        MonotoneHull simple = new MonotoneHull();
        simple.add(new Line(5, 0));
        simple.add(new Line(3, 1));
        simple.add(new Line(1, 0));
        System.out.println("Hull lines after redundant removal: "
                           + simple.size());
        long[] queries = {
            simple.query(-2), simple.query(0), simple.query(2)
        };
        System.out.println("Hull queries [-2,0,2]: "
                           + Arrays.toString(queries));

        MonotoneHull equalSlope = new MonotoneHull();
        equalSlope.add(new Line(2, 5));
        equalSlope.add(new Line(2, 3));
        equalSlope.add(new Line(1, 5));
        System.out.println("Equal slopes: "
                           + Arrays.toString(
                               new long[]{
                                   equalSlope.query(0),
                                   equalSlope.query(5)}));

        System.out.println("Empty DP: "
                           + Arrays.toString(liChaoDP(new int[0], 4)));

        Verification v = verifySmallCases();
        System.out.println(
            "Verified: " + v.arbitraryCases()
            + " arbitrary DP cases, " + v.monotoneCases()
            + " monotone DP cases");
    }
}
```

Run with JDK 17 or higher:

```bash
javac -encoding UTF-8 ConvexHullDPDemo.java
java ConvexHullDPDemo
```

**Expected stdout**:

```text
Prefix nonnegative: [0, 2, 3, 6, 6, 8]
Quadratic: [0, 8, 13, 26, 26, 34]
Deque CHT: [0, 8, 13, 26, 26, 34]
Li Chao: [0, 8, 13, 26, 26, 34]
Prefix signed: [0, 2, -3, -2, 2]
Quadratic signed: [0, 7, 12, 7, 7]
Li Chao signed: [0, 7, 12, 7, 7]
Hull lines after redundant removal: 2
Hull queries [-2,0,2]: [-10, 0, 2]
Equal slopes: [3, 10]
Empty DP: [0]
Verified: 11718 arbitrary DP cases, 3279 monotone DP cases
```

### Why are the above results meaningful?

- With **nonnegative** data, prefix `S` is nondecreasing. Deque CHT and Li Chao return **the exact same full `dp[]`** as the slow recurrence, including positions where `a[i]=0` causes **duplicate slopes**.
- With **signed** data, prefixes and slopes are no longer monotonic. Li Chao still returns exact `[0,7,12,7,7]`; the monotone deque is not run because the contract is violated.
- Line `B(x)=3x+1` in the geometric example is pruned among `5x,3x+1,x`, leaving 2 lines in the deque. Queries `x=-2,0,2` are increasing and return `[-10,0,2]`.
- For two lines with slope 2 and intercepts 5 and 3: keeps intercept 3; queries at `x=0` and `x=5` give min values `3` and `10`.
- Empty array `n=0` has `dp[0]=0` by definition "partitioning zero elements"; the code avoids building Li Chao on an empty coordinate list.
- Tested 3 values `C∈{-2,0,3}` on **3906 arbitrary arrays** of length 0..5 from `{-2,-1,0,1,2}`, totaling **11,718 Li Chao cases** against slow DP.
- Tested an additional **1093 nonnegative arrays** of length 0..6 from `{0,1,2}`, each with 3 values of `C`, totaling **3,279 cases**, comparing **both deque and Li Chao** against slow DP.
- Testing uses the original dynamic programming formula as oracle, never using the hull structure itself to validate the hull. That catches errors in front/back pop conditions and duplicate-slope handling.

### Safety properties of the sample code

**Input:** `prefix(int[])` reads array `a[]` without modifying it. `DiscreteLiChao` sorts on a **cloned copy** of the coordinate set. Arrays `dp`, tree, and deque are freshly allocated; nothing writes into caller data.

**Value bounds:** Every squaring, slope-coordinate product, and integer addition that might overflow `long` uses `Math.*Exact`. When exceeding `long`, methods throw instead of silently returning a wrong min.

**Intersection comparison:** `BigInteger` is used only in the monotone hull's redundancy check to avoid cross-multiplication overflow. `dp` values and line evaluations still use `long`, so if a problem has extrema exceeding `long`, all numeric types must be widened.

**Li Chao queries only registered coordinates:** `query(x)` uses `Arrays.binarySearch(xs,x)`; if `x` is missing from the compressed array, the code throws `IllegalArgumentException`. This is a valid rule of the **discrete structure**, not a mathematical limitation of general CHT.

**Correct timing of initialization:** Before `dp[1]` only `line_0` exists. At each step `i`, the code queries first, updates `dp[i]`, and only then adds `line_i`. Thus `j=i` is never accidentally used for `j<i`.

## 10. Time/space analysis and choosing an approach

| Solution | Condition | Time | Auxiliary space beyond input |
| --- | --- | --- | --- |
| Slow DP | No monotonicity needed | `O(n²)` | `O(n)` for prefix and dp |
| Monotone deque CHT | Added slopes nonincreasing, query x nondecreasing, min | `O(n)` deque operations/amortized | `O(n)` for prefix, dp, and hull |
| Discrete-coordinate Li Chao | `K` query coordinates known upfront, arbitrary slope/x order | `O(n log n)` including sort/compress, `O(log K)` per add/query | `O(n+K)` |
| Monotone hull + binary search on intersections | Ordered slopes, arbitrary queries | Build-dependent; often `O(log n)`/query on properly maintained hull | `O(n)` |
| Li Chao over fixed integer domain | Coordinate range known, individual x not necessarily known | `O(log R)`/op on range width `R`, depending on variant | Depends on allocated nodes |

For **`dp[mask][last]` tables or problems inexpressible as min of lines**, CHT does not apply directly. For **inputs/answers exceeding `long`**, multi-precision operation time must be factored in, and sample code types adjusted.

**Clarifying `O(n)` of the deque:** This counts total pushes/pops across n additions/queries, plus prefix, dp, and squaring in fixed-width arithmetic. In the Java demo, computing `BigInteger` at each intersection comparison adds overhead even though the number of checks stays `O(n)`; do not take a small benchmark to claim deque always beats Li Chao on all data.

**No single optimization always wins.** When `n` is around a few dozen, concise `O(n²)` code can outperform complex CHT structures. When `n` is large yet input is non-monotonic, a wrong deque cannot be saved by speed; Li Chao or another technique is what makes it correct.

## 11. Common mistakes when optimizing DP with CHT

**1. Sign errors in algebraic expansion.** Expanding `(S_i−S_j)²` gives `S_i²−2S_iS_j+S_j²`. Missing the minus sign in slope `m_j=−2S_j` breaks all queries.

**2. Forgetting to add `base(i)`.** CHT returns only `min_j(m_jx_i+b_j)`. In partitioning, `S[i]²+C` must still be added after querying.

**3. Inserting `line_i` before computing `dp[i]`.** Violates `j<i`, allowing the current state to use itself and form invalid solutions.

**4. Applying a deque when slopes are non-monotonic.** Arrays with negative values cause prefix sums to rise and fall; re-prove slope insertion order rather than guessing from the formula.

**5. Applying a deque when query x decreases.** A line popped from the front may become optimal again at smaller x. Use binary search on a non-consuming hull, Li Chao, or another suitable method.

**6. Failing to deduplicate equal slopes.** Parallel lines have no finite intersection. Keep the smaller intercept for min, larger intercept for max.

**7. Wrong inequality direction in `redundant`.** The condition shown here is for **min and decreasing slopes**. Flipping signs/slopes/queries while keeping `>=` can drop needed lines.

**8. Comparing intersections via `double` on huge integers.** Rounding near intersections can invert order; use exact cross-multiplication.

**9. Cross-multiplying in `long` while ignoring overflow.** Products can overflow even when individual slopes/intercepts fit in `long`; use `BigInteger` or sufficiently wide types/bounds.

**10. Checking overflow only in the DP formula, ignoring line evaluation.** `m*x+b` can overflow before the query returns min. Apply checks across slope, intercept, squaring, and evaluation.

**11. Using discrete Li Chao to query uncompressed x.** A tree over `xs[]` is guaranteed only for that coordinate set. To query outside it, build a structure over another domain.

**12. Confusing Li Chao O(log K) with O(1).** Each operation traverses tree depth, and sorting/compression adds to input processing cost.

**13. Neglecting the `n=0` case.** Return `dp[0]=0` and avoid constructing Li Chao with an empty coordinate list.

**14. Deleting still-needed lines from looking at a single query.** Popping front is valid only when future query x is nondecreasing and slopes follow the right direction; popping back must follow the intersection proof, not a value at one random x.

**15. Mixing up min and max.** For max, negate signs or build an upper envelope with matching order/conditions.

**16. Reconstructing without a tie-breaking policy.** Multiple `j` can tie for the min. When only value is needed, discarding a tied line is valid; when index `j` is needed, store ids and specify tie-breaking.

**17. Ignoring total cost and resource overhead.** Li Chao has sort/compression, tree, and query overhead. Deque has `BigInteger` overhead on intersection checks. For small n, `O(n²)` can be easier to maintain and fast enough.

## 12. Practice exercises

**Exercise 1 — Expanding the square.** For `dp[i]=min_{j<i}(dp[j]+(S_i−S_j)^2+C)`, identify `x_i`, slope `m_j`, intercept `b_j`, and `base(i)`. Explain why `j=i` is forbidden.

**Exercise 2 — Baseline DP table.** Using `a=[2,1,3,0,2]` and `C=4`, compute `S`, all candidates `j<i`, and `dp[0..5]`. Compare with the sample output.

**Exercise 3 — Negatives breaking monotonicity.** With `a=[2,−5,1,4]` and `C=3`, write sequence `S` and slope sequence `−2S[j]`; point out where slope increases against the condition, then compute the result with slow DP.

**Exercise 4 — Three lines and redundancy.** Given `A=5x`, `B=3x+1`, `C=x`. Compute `x_AB`, `x_BC`, and cross-multiply to prove `B` is never needed for min.

**Exercise 5 — Parallel lines.** Three lines `2x+7`, `2x−3`, `2x+1`. Which line do we keep for min? Which for max? Why cannot standard intersection formulas be used?

**Exercise 6 — Two monotonicity directions.** Explain why for min, decreasing slopes, and increasing query x, popping the front of the deque is allowed. Give a counterexample when queries decrease to show a popped line can be needed again.

**Exercise 7 — Discrete Li Chao.** Query x values are `[5,−2,5,0]`. After sorting and deduplicating, what is the coordinate array? Why does Li Chao not require ordered queries yet still needs to know allowed query coordinates?

**Exercise 8 — Reconstructing paths in DP.** To recover optimal partition boundaries, what extra information must each line carry? When two lines yield the same min, would you prefer smaller or larger `j`? Why must this rule be decided before popping on equality?

**Exercise 9 — Complexity.** Prove total push/pop operations of a monotone deque across n insertions are `O(n)`. Compare with scanning all `j<i`, which checks `n(n+1)/2` candidates.

**Exercise 10 — Arithmetic bugs.** With slope/intercept near `Long.MAX_VALUE`, find a scenario where `slope*x+intercept` or cross-multiplication overflows. Why is using `BigInteger` only in redundancy insufficient if `dp` itself exceeds `long`?

**Exercise 11 — Adding nonlinear state.** Consider a transition containing `j` inside `j²·x_i²` and a part depending on `i·j`. Try grouping by `x_i` to test whether it can be expressed as lines or needs higher-degree functions/another structure. Never apply CHT before proving linear representation.

**Exercise 12 — Independent testing.** Generate all arrays of length 0..5 with values `−2..2` and small `C`, comparing Li Chao against `O(n²)`. Generate nonnegative arrays for deque and include zeros to create duplicate slopes. Why do these cases catch bugs rarely seen on strictly positive increasing inputs?

## 13. Checklist before using Convex Hull Trick

1. **Is the algebraic transformation exact?** The recurrence must split into `base(i)+min_j(m_jx_i+b_j)` or the corresponding max form.
2. **What is the valid set of j?** Only insert lines from solved states, ensuring `j<i` or the problem's specific condition.
3. **Min or max identified?** Use the matching lower/upper envelope; if negating, how does slope direction change?
4. **Slope order?** Is inserted slope proven nonincreasing/nondecreasing? Are equal slopes deduplicated?
5. **Query order?** Are query x values nondecreasing or nonincreasing as required by the structure?
6. **Right structure chosen?** Deque for two suitable monotonicities; hull with binary search if queries are unordered; Li Chao when slopes/x are arbitrary over a defined coordinate domain.
7. **Exact intersection comparison?** Cross-multiply in the right direction; overflow controlled or `BigInteger` used?
8. **Safe evaluation function?** Can `m*x+b`, `S²`, `−2S`, and fee addition overflow the numeric type?
9. **Tie handling?** Is only the min value needed, or also the optimal plan's id/parent?
10. **Accurate Big-O analysis?** `O(n²)` baseline, `O(n)` amortized for deque, `O(nlog n)` for discrete Li Chao including sort/memory costs.
11. **Edge cases?** `n=0`, `n=1`, all zeros, negative arrays, duplicate slopes, coincident intersections, and negative/positive fee `C`.
12. **Oracle available?** Compare against raw `O(n²)` DP on small inputs, not merely comparing two optimized versions with each other.

**Completion criteria:** You can expand a quadratic DP transition into **querying the min of lines**, prove when deque CHT is valid, apply line elimination via exact intersection comparison, recognize when a **Li Chao tree** is required, implement Java 17+ without silent overflow, and cross-check output against an independent slow DP.
