# Separating Index-Dependent Terms Using Algebraic Expressions

In **dynamic programming (DP) optimization**, a transition formula may look as though computing each dp[i] requires scanning all prior states. Yet many recurrences contain components that can be **separated by the current index i and the transition-from index j**. Proper algebraic manipulation lets us replace a loop over all j with **a pre-maintained extremum value**, or turn the problem into **querying the minimum of a set of lines**.

The core of this lesson is identifying **the part depending only on i**, **the part depending only on j**, and **the interaction term between i and j**, then choosing the appropriate data structure. This is a highly practical technique in **Dynamic Programming Optimization**: complexity can drop from O(n²) to O(n), O(n log n), or another bound, **but only when the algebraic transformation preserves every candidate and selection condition on j**.

We will walk through two complete patterns: (1) cost linear in index distance, reduced to **prefix minimum** and O(n); (2) cost quadratic in coordinate difference, reduced to **linear functions** and a Li Chao tree for O(n log n). Each pattern includes a proof, hand-worked example, runnable Java 17+, and independent verification against brute-force DP.

## 1. The real bottleneck of a DP transition

Consider a family of states ordered 0,1,...,n:

~~~text
dp[0] = 0
dp[i] = min_{0 <= j < i} (dp[j] + cost(i,j)), i = 1..n.
~~~

There are n+1 states. If each dp[i] tries all i earlier indices j, the number of candidates evaluated is:

~~~text
1 + 2 + ... + n = n(n+1)/2 = Θ(n²).
~~~

When each candidate is evaluated in O(1), the direct algorithm takes **Θ(n²) time**, even though the result table needs only O(n) memory. Those are two different quantities: **number of states** and **transition cost per state**.

Before optimizing, one must determine:

- Is the valid set of j truly 0≤j<i, or are there extra conditions (window, order, weights, grouping)?
- Has dp[j] already been finalized when computing dp[i]?
- Does `cost(i,j)` separate in i and j?
- Do we need only the **optimal value**, or also the **optimal index j** for traceback?
- Is the arithmetic exact integers, modulo, or floating point, and is overflow possible?

Optimization **must not change the set of valid candidates**. If a transformation accidentally allows j=i, or uses a future state j>i, we have solved a different problem.

## 2. Algebraic separation template: one part for i and one part for j

Suppose the transition cost has the form:

~~~text
cost(i,j) = A(i) + B(j).
~~~

Then:

~~~text
dp[i]
 = min_{j<i} (dp[j] + A(i) + B(j))
 = A(i) + min_{j<i} (dp[j] + B(j)).
~~~

Because A(i) **does not depend on j**, we can factor it out of the min. Define:

~~~text
bestBefore(i) = min_{0<=j<i} (dp[j] + B(j)).
~~~

We only need to compute dp[i] = A(i) + bestBefore(i). After computing dp[i], update best for the next iteration:

~~~text
bestBefore(i+1) = min(bestBefore(i), dp[i] + B(i)).
~~~

Instead of scanning i candidates at step i, each step performs just one read of best and one min update. The total can be **O(n)** time.

This is not an unfounded "coding trick": the transformation rests on the properties of min and a term constant with respect to j. The condition to verify is that **the set of j grows by exactly one element** as i increases, and no old element must be evicted.

## 3. Linear example: cost depending on distance i−j

Given a table of transition-start penalties `startPenalty[0..n]` and a constant `rate`. Define:

~~~text
dp[0] = 0.
dp[i] = min_{0<=j<i} {
           dp[j] + startPenalty[j] + rate*(i-j)
        }, for i=1..n.
~~~

We can interpret dp[i] as the minimum cost to reach milestone i if the last transition starts from some milestone j<i; we pay the accumulated cost dp[j], a surcharge at the starting milestone startPenalty[j], and a cost linear in jump length rate*(i−j).

In this lesson, `rate` and `penalty` are allowed to be negative to clarify that **algebraic separation does not depend on nonnegative costs**. Because all transitions go from smaller to larger indices, the dependency graph is acyclic; the number of steps is finite. If one wants to model real-world nonnegative costs, separate bounds can be imposed.

The array `startPenalty` has n+1 elements, yet `startPenalty[n]` **is not used to compute dp[n]**, because no transition leaves n toward a larger state in the domain considered. The optimized implementation will not compute a new candidate from n after obtaining the final answer.

The direct version has n states to compute; for each i it tries j from 0 to i−1. Time Θ(n²), memory O(n).

## 4. Separating the linear expression and defining the maintained quantity

Expand the distance term:

~~~text
dp[j] + startPenalty[j] + rate*(i-j)

= rate*i + (dp[j] + startPenalty[j] - rate*j).
~~~

Define:

~~~text
key[j] = dp[j] + startPenalty[j] - rate*j.

bestBefore(i) = min_{0<=j<i} key[j].
~~~

Hence:

~~~text
dp[i] = rate*i + bestBefore(i).
~~~

With dp[0]=0, initially:

~~~text
bestBefore(1) = key[0] = startPenalty[0].
~~~

At iteration i, use the best of j<i to compute dp[i]. Then **if more iterations remain**, compute key[i] and update best. If key[i] were updated before computing dp[i], j=i would be allowed; with rate=0 and negative penalty, that fake transition could alter the result.

After separation, the formula contains exact **one term depending on i** and **one accumulated extremum depending on completed j**. This is the simplest and strongest case of optimization by algebraic expression.

## 5. Loop invariant: why is prefix minimum correct?

At the **start of iteration i**, maintain the invariant:

~~~text
best = min_{0<=j<i} (dp[j] + startPenalty[j] - rate*j).
~~~

**Initialization:** at iteration i=1 only j=0 exists; best=startPenalty[0] because dp[0]=0.

**Maintenance:** assume the invariant holds. Using the transformed formula:

~~~text
dp[i] = rate*i + best
~~~

yields the exact min over all j<i. Afterward, if i<n, add key[i] to the candidate set for iteration i+1:

~~~text
best = min(best, dp[i] + startPenalty[i] - rate*i).
~~~

Thus the new best equals the min over 0≤j≤i, which is the invariant for the next iteration.

**Termination:** after iteration n, dp[n] is exact; no need to add key[n]. Thus before–after indexing is tightly controlled, with no need to store individual key[j] values if only costs are desired.

This proof consists of **the equality of the transition formula** and **the invariant over the candidate set**. Having only one of the two is insufficient to prove the optimized algorithm correct.

## 6. Hand-working a linear-cost example

Choose:

~~~text
rate = 3
startPenalty = [8, -4, 7, -5, 3, 0]
n = 5
dp[0] = 0
~~~

We have key[0] = 8. Progression:

| i | best before step | rate×i | dp[i] = rate×i + best | key[i] (if more steps) | best after update |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 8 | 3 | 11 | 11−4−3 = 4 | 4 |
| 2 | 4 | 6 | 10 | 10+7−6 = 11 | 4 |
| 3 | 4 | 9 | 13 | 13−5−9 = −1 | −1 |
| 4 | −1 | 12 | 11 | 11+3−12 = 2 | −1 |
| 5 | −1 | 15 | 14 | Not needed | −1 |

Therefore:

~~~text
dp = [0, 11, 10, 13, 11, 14].
~~~

To check dp[4] directly, consider j=0..3. The candidate from j=3 costs dp[3]+startPenalty[3]+3*(4−3)=13−5+3=11. Other candidates are no smaller than 11, so the exact result is dp[4]=11.

**Interesting note:** dp[i] need not increase as i increases; in this example dp[4]=11 is smaller than dp[3]=13. Using a prefix extremum **does not require dp to be monotonic**, only that the set of valid j is a growing prefix.

## 7. Complexity of the fully separable pattern

Direct version:

- n+1 dp states.
- Θ(n²) candidate evaluations over j.
- O(n) memory for the dp result.

Optimized version:

- n steps computing dp[i], each O(1) integer operations.
- O(n) time to return the entire dp[0..n].
- O(n) memory for the result array.
- If only dp[n] is needed, one can keep the last state and best in O(1) **working memory**, provided the problem does not require outputting the full table or traceback.

If returning the **chosen milestone j** for each i is required, also store the argmin corresponding to best. When a new key is smaller than best, update both the min value and index j. Tie-breaking policy (keeping earlier or newer index) must follow the specification; if any optimal solution is acceptable, either may be valid.

Do not blindly apply the new formula to every problem containing i−j: if `cost` still has a nonlinear part or depends on both i and j inseparably, a single scalar best may not suffice.

## 8. When the set of j is no longer the full prefix

Suppose a formula only allows j in [i−K, i−1]. After separating:

~~~text
dp[i] = A(i) + min_{max(0,i-K)<=j<i} B'(j),
with B'(j) = dp[j] + B(j).
~~~

Now an old candidate **expires** as i increases, so a simple prefix minimum cannot be maintained: the minimum over the entire past might belong to a j that is no longer valid.

The suitable structure is usually a **monotonic deque** to hold the extremum over a sliding window, provided candidates are inserted in index order and evicted from the window front. Each index is typically added/removed at most once, giving O(n) time.

If valid j form multiple non-contiguous intervals or undergo arbitrary insertions/deletions, a **segment tree, balanced tree, or other structure** may be needed. **The algebraic separation step remains valid**, yet maintaining the candidate set must reflect the original constraint.

Do not equate "already separated A(i)+B(j)" with "definitely O(n)" when the domain of j is complex. The speedup comes from combining **the algebraic identity and the structure of the valid index set**.

## 9. When a term is the product of an i-part and a j-part

A broader class of expressions is:

~~~text
dp[i] = A(i) + min_{j<i} {
           U(i)*V(j) + W(j)
        }.
~~~

Treating U(i) as a variable x, each j defines a **line** in x:

~~~text
line_j(x) = V(j)*x + W(j).
dp[i] = A(i) + min_{j<i} line_j(U(i)).
~~~

Because U(i) varies with i, we cannot use one fixed best value; **which line is smallest depends on the query point x=U(i)**. For example, two lines can intersect: the line winning at small x can lose at large x.

When V(j) has special order and U(i) is monotonic, **Convex Hull Trick (CHT)** with a deque can be considered. For non-monotonic queries x or lines added without convenient slope order, a **Li Chao tree** is often easier to apply, taking O(log M) per insertion/query on a domain of M discrete coordinates.

This is the key significance of separating variables: **turning a loop over all j into a known data-structure problem** — querying the minimum value of a set of lines.

## 10. Quadratic example: dp[i] based on coordinate difference

Given an array of coordinates x[0..n], not necessarily increasing, and a fixed fee per transition. Define:

~~~text
dp[0] = 0.

dp[i] = min_{0<=j<i} {
           dp[j] + (x[i] - x[j])^2 + fee
        }, i = 1..n.
~~~

Each transition from a milestone j<i to i pays the accumulated cost, the squared coordinate difference, and `fee`. `fee` can be negative; since only edges j<i exist, the formula retains a valid dependency order with no cycles among states.

The direct version evaluates n(n+1)/2 candidates, taking Θ(n²) time. In many prefix-sum partitioning problems, coordinate x[i] is the prefix sum S[i]. If original elements can be negative, S[i] is **not necessarily increasing**. Therefore, choosing a technique that requires monotonic x without checking assumptions can yield wrong results.

The goal of optimization is to reduce the time to find the min over j, **without changing the meaning of dp[i]** or replacing the j<i condition.

## 11. Expanding the square to reveal lines

Apply the algebraic identity:

~~~text
(x[i] - x[j])^2 = x[i]^2 - 2*x[i]*x[j] + x[j]^2.
~~~

Substitute into the formula:

~~~text
dp[i]
= min_{j<i} {
      dp[j] + x[i]^2 - 2*x[i]*x[j] + x[j]^2 + fee
  }

= x[i]^2 + fee
  + min_{j<i} {
      (-2*x[j])*x[i] + (dp[j] + x[j]^2)
    }.
~~~

Define for each completed state j:

~~~text
m_j = -2*x[j]                        (slope)
b_j = dp[j] + x[j]^2                 (intercept)
line_j(t) = m_j*t + b_j.
~~~

When computing dp[i], set t=x[i] and query:

~~~text
bestLine = min_{0<=j<i} line_j(x[i]).
dp[i] = x[i]^2 + fee + bestLine.
~~~

Thus the DP problem is converted from scanning O(i) states j into **querying the minimum of linear functions**. This is an **exact** algebraic transformation over mathematical integers, not a quadratic approximation.

Mandatory requirement: **only insert line_j after dp[j] is known**, and when computing dp[i] only query lines inserted from j<i. Inserting line_i before querying could pick the current state itself and create a nonsensical self-dependency.

## 12. Hand-working the quadratic and line example

Choose:

~~~text
x = [0, 3, 1, 4]
fee = 2
dp[0] = 0
~~~

Step i=1, x[1]=3:

- Only j=0 exists: dp[1]=0+(3−0)²+2=11.
- Line for j=0 has m=0, b=0, i.e., line_0(t)=0.
- After computing dp[1], add line_1(t)=−6t+20 since m_1=−2×3=−6, b_1=11+3²=20.

Step i=2, x[2]=1:

- line_0(1)=0, line_1(1)=14 → bestLine=0.
- dp[2]=1²+2+0=3.
- Add line_2(t)=−2t+4.

Step i=3, x[3]=4:

- line_0(4)=0.
- line_1(4)=−24+20=−4.
- line_2(4)=−8+4=−4.
- bestLine=−4; dp[3]=4²+2−4=14.

Result:

~~~text
dp = [0, 11, 3, 14].
~~~

At the last step there are **two starting points j=1 or j=2 giving the same cost 14**. If only the cost is asked, distinguishing them is unnecessary. If reconstructing the transition sequence is required, the data structure must also store each line's ID to know which j was picked, and a tie-breaking rule must be defined clearly.

The example x is not increasing: x goes 0→3→1→4. Thus it also serves as a test against accidentally assuming queries to the hull always have increasing x.

## 13. Abstracting the problem into adding lines and querying min

After transformation, the optimized algorithm takes the form:

~~~text
insert line_0(t) = -2*x[0]*t + dp[0] + x[0]^2

for i = 1..n:
    best = min_line_value_at(x[i])
    dp[i] = x[i]^2 + fee + best
    if i < n:
        insert line_i(t) = -2*x[i]*t + dp[i] + x[i]^2
~~~

This algorithm has a very clear **state invariant**:

> Immediately before querying at i, the structure contains exact lines line_j for j=0,1,...,i−1, and their lowest value at x[i] equals the min of the j-dependent part in the DP formula.

**Base case:** before i=1, only line_0 is present, matching j<1.  
**Inductive step:** querying over j<i returns the exact minimum. From that dp[i] is computed; if another step follows, adding line_i makes the set j≤i, matching step i+1.

The above invariant is independent of how the structure is implemented: Li Chao, line segment tree, or CHT are just ways to support **the same two operations** addLine and queryMin.

We must distinguish **the chronological order of adding lines** (by i) from **the order of coordinates x** (which can be arbitrary). The Java version pre-compresses query coordinates to organize the tree, yet line insertions still follow order i so future states are never used.

## 14. How does a discrete Li Chao tree work?

When all query coordinates x[i] are known upfront, we can:

1. Copy all x[0..n], sort, and deduplicate; obtaining m distinct coordinates in increasing order.
2. Build a **discrete Li Chao tree** over positions 0..m−1. Original coordinates can be negative, duplicated, or out of chronological order; the tree only needs **the ordering of x values**.
3. For each new line f(t)=mt+b, compare with the incumbent line at the **left endpoint** and **midpoint** of a tree segment; keep the better line at the midpoint, and push the other down into the single child branch where it might still be better.
4. For a query at coordinate t in the compressed set, inspect lines stored at nodes along the path from root to the corresponding leaf and take the min.

Basis for correctness: **the difference of two lines is linear**, so it changes sign at most once on the number line. After keeping the better line at the midpoint, the remaining line can only need further consideration in **one half** of the segment. That is why insertion does not visit every leaf.

At each insertion, tree depth is O(log m); at each coordinate query, nodes from root to leaf are also O(log m). Over a domain of m≤n+1 distinct coordinates, the process takes **O(n log n) time** including coordinate compression, line insertions, and queries, and **O(n) memory** for coordinates, DP, and tree.

**Equal/tied lines:** replacing only when the new value is strictly smaller (not forcing replacement on ties) still preserves the **minimum value**, though it can select a different line ID. The code in this lesson returns only the cost array and does not claim to reconstruct the optimal starting point on ties.

## 15. Why does coordinate compression not corrupt state order?

Coordinate compression here **does not reorder DP states**. The original array x is preserved; i still runs from 1 to n and j must still be less than i.

For example, x = [4,4,4] has three time states but only **one query coordinate** after compression. Even though the three x values are equal, dp[1] and dp[2] remain two distinct states; DP states must not be merged simply for sharing a coordinate. The tree can receive lines inserted from multiple indices sharing x, and queries return the minimum value.

The difference:

- **Coordinate compression:** collapses identical x values into one position for data-structure lookup, without deleting time steps.
- **Merging DP states:** asserts two parameter tuples give the same subproblem solution, which requires a separate proof; it cannot rest solely on equal x[i].

With fee=0 and x=[4,4,4], every transition between equal coordinates has squared cost 0, so dp=[0,0,0]. This is a great edge case to verify the algorithm does not miscount states or fail queries on duplicated compressed coordinates.

## 16. Comparing CHT, Li Chao, and maintaining a scalar extremum

| Expression form | Suitable structure | Assumptions worth checking | Typical time |
| --- | --- | --- | --- |
| A(i) + min B(j), j<i | One running minimum | No old candidates evicted; each j added once | O(n) |
| A(i) + min B(j), j in window | Monotonic deque | Sliding window and ordered candidates | O(n) |
| A(i) + min [U(i)V(j)+W(j)] | Convex Hull Trick | Slope/query order, duplicate slopes, and comparisons | Often O(n) or O(n log n) by variant |
| Same linear form, arbitrary query x | Li Chao tree | Functions are lines, query domain is defined | O(n log M) |
| Complex candidate add/remove | Other dynamic data structure | Eviction constraints, ordering, query domain | Problem-dependent |

Do not automatically run Li Chao whenever seeing x². One must truly expand the formula into **a term constant in j + a linear function in x[i] per j**. If `cost` still has coefficients depending simultaneously on i and j inseparably, lines defined from j may not stay fixed across all i.

Some DP problems can use **divide-and-conquer optimization, Knuth optimization, or Monge**, rather than a line hull, but only under specific mathematical conditions. The label "DP optimization" is not a license to impose an O(n log n) bound on every recurrence with min.

## 17. Complete Java 17+, with two optimized versions and two reference versions

The program **AlgebraicDpOptimization.java** presents four methods:

- **linearBrute:** scans j<i directly via the linear-cost recurrence, Θ(n²).
- **linearFast:** factors out rate×i and maintains the minimum of the j-part, O(n).
- **quadraticBrute:** scans j<i with squared cost, Θ(n²).
- **quadraticFast:** expands the square and uses discrete Li Chao, O(n log n).

All four return the **full `long[]` array of dp[0..n]**, without mutating the input array. Input must be non-null and contain at least one element for state 0; a single-element array is the n=0 case, returning [0].

Both fast variants use **the exact same mathematical formula** as brute and differ only in how the extremum over j is found. Java uses `Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact` to reject cases where intermediate calculations exceed `long` instead of returning wrong answers from overflow. For huge data values, if mathematical integer exactness is required in all cases, use `BigInteger` or another arithmetic strategy; the educational program is limited to cases where **every intermediate operation it executes** fits in `long`.

The test suite generates negative, duplicate, non-monotonic inputs and multiple values of rate/fee, comparing the **entire DP array** between direct and optimized versions.

~~~java
import java.util.Arrays;

public final class AlgebraicDpOptimization {
    private AlgebraicDpOptimization() {
    }

    private static void check(long[] a) {
        if (a == null || a.length == 0) {
            throw new IllegalArgumentException("nonempty array required");
        }
    }

    public static long[] linearBrute(long[] startPenalty, long rate) {
        check(startPenalty);
        int n = startPenalty.length - 1;
        long[] dp = new long[n + 1];
        for (int i = 1; i <= n; i++) {
            long best = Long.MAX_VALUE;
            for (int j = 0; j < i; j++) {
                long distanceCost = Math.multiplyExact(rate, i - j);
                long candidate = Math.addExact(
                        Math.addExact(dp[j], startPenalty[j]),
                        distanceCost);
                best = Math.min(best, candidate);
            }
            dp[i] = best;
        }
        return dp;
    }

    public static long[] linearFast(long[] startPenalty, long rate) {
        check(startPenalty);
        int n = startPenalty.length - 1;
        long[] dp = new long[n + 1];
        long minimumBase = startPenalty[0];

        for (int i = 1; i <= n; i++) {
            long iTerm = Math.multiplyExact(rate, i);
            dp[i] = Math.addExact(iTerm, minimumBase);
            if (i < n) {
                long candidateBase = Math.subtractExact(
                        Math.addExact(dp[i], startPenalty[i]), iTerm);
                minimumBase = Math.min(minimumBase, candidateBase);
            }
        }
        return dp;
    }

    private record Line(long slope, long intercept) {
        long valueAt(long x) {
            return Math.addExact(
                    Math.multiplyExact(slope, x), intercept);
        }
    }

    private static final class DiscreteLiChao {
        private final long[] coordinates;
        private final Line[] tree;

        DiscreteLiChao(long[] queryPoints) {
            long[] sorted = queryPoints.clone();
            Arrays.sort(sorted);
            int distinct = 0;
            for (long x : sorted) {
                if (distinct == 0 || sorted[distinct - 1] != x) {
                    sorted[distinct++] = x;
                }
            }
            coordinates = Arrays.copyOf(sorted, distinct);
            tree = new Line[4 * distinct];
        }

        void addLine(Line line) {
            insert(line, 1, 0, coordinates.length - 1);
        }

        private void insert(Line incoming, int node, int left, int right) {
            Line current = tree[node];
            if (current == null) {
                tree[node] = incoming;
                return;
            }

            int middle = left + (right - left) / 2;
            boolean betterLeft =
                    incoming.valueAt(coordinates[left])
                    < current.valueAt(coordinates[left]);
            boolean betterMiddle =
                    incoming.valueAt(coordinates[middle])
                    < current.valueAt(coordinates[middle]);

            if (betterMiddle) {
                tree[node] = incoming;
                incoming = current;
            }
            if (left == right) {
                return;
            }
            if (betterLeft != betterMiddle) {
                insert(incoming, node * 2, left, middle);
            } else {
                insert(incoming, node * 2 + 1, middle + 1, right);
            }
        }

        long minimumAt(long x) {
            int index = Arrays.binarySearch(coordinates, x);
            if (index < 0) {
                throw new IllegalArgumentException("unregistered x");
            }
            return query(1, 0, coordinates.length - 1, index, x);
        }

        private long query(int node, int left, int right,
                           int index, long x) {
            long answer = tree[node] == null
                    ? Long.MAX_VALUE : tree[node].valueAt(x);
            if (left == right) {
                return answer;
            }
            int middle = left + (right - left) / 2;
            long other = index <= middle
                    ? query(node * 2, left, middle, index, x)
                    : query(node * 2 + 1, middle + 1, right, index, x);
            return Math.min(answer, other);
        }
    }

    public static long[] quadraticBrute(long[] x, long fee) {
        check(x);
        long[] dp = new long[x.length];
        for (int i = 1; i < x.length; i++) {
            long best = Long.MAX_VALUE;
            for (int j = 0; j < i; j++) {
                long difference = Math.subtractExact(x[i], x[j]);
                long square = Math.multiplyExact(difference, difference);
                long candidate = Math.addExact(
                        Math.addExact(dp[j], square), fee);
                best = Math.min(best, candidate);
            }
            dp[i] = best;
        }
        return dp;
    }

    private static Line makeLine(long x, long dpValue) {
        long slope = Math.multiplyExact(-2L, x);
        long intercept = Math.addExact(
                dpValue, Math.multiplyExact(x, x));
        return new Line(slope, intercept);
    }

    public static long[] quadraticFast(long[] x, long fee) {
        check(x);
        long[] dp = new long[x.length];
        DiscreteLiChao hull = new DiscreteLiChao(x);
        hull.addLine(makeLine(x[0], 0L));

        for (int i = 1; i < x.length; i++) {
            long square = Math.multiplyExact(x[i], x[i]);
            long minimumLineValue = hull.minimumAt(x[i]);
            dp[i] = Math.addExact(
                    Math.addExact(square, fee), minimumLineValue);
            if (i + 1 < x.length) {
                hull.addLine(makeLine(x[i], dp[i]));
            }
        }
        return dp;
    }

    private static void verify() {
        long[] alphabet = {-2L, 0L, 3L};
        long[] rates = {-2L, 0L, 4L};
        long[] fees = {-1L, 0L, 2L};
        int checkedLinear = 0;
        int checkedQuadratic = 0;

        for (int n = 0; n <= 6; n++) {
            int combinations = 1;
            for (int i = 0; i <= n; i++) {
                combinations *= alphabet.length;
            }
            for (int code = 0; code < combinations; code++) {
                int rest = code;
                long[] values = new long[n + 1];
                for (int i = 0; i <= n; i++) {
                    values[i] = alphabet[rest % alphabet.length];
                    rest /= alphabet.length;
                }
                long[] original = values.clone();
                for (long rate : rates) {
                    if (!Arrays.equals(linearBrute(values, rate),
                            linearFast(values, rate))) {
                        throw new AssertionError("linear mismatch: "
                                + Arrays.toString(values) + ", rate=" + rate);
                    }
                    checkedLinear++;
                }
                for (long fee : fees) {
                    if (!Arrays.equals(quadraticBrute(values, fee),
                            quadraticFast(values, fee))) {
                        throw new AssertionError("quadratic mismatch: "
                                + Arrays.toString(values) + ", fee=" + fee);
                    }
                    checkedQuadratic++;
                }
                if (!Arrays.equals(values, original)) {
                    throw new AssertionError("input was modified");
                }
            }
        }

        long[] largeLinear = {2_000_000_000L, -5L, 7L};
        if (!Arrays.equals(linearBrute(largeLinear, 3L),
                linearFast(largeLinear, 3L))) {
            throw new AssertionError("large penalty mismatch");
        }
        long[] largeQuadratic = {0, 1_000_000L, -1_000_000L};
        if (!Arrays.equals(quadraticBrute(largeQuadratic, 5L),
                quadraticFast(largeQuadratic, 5L))) {
            throw new AssertionError("large coordinate mismatch");
        }
        try {
            quadraticFast(new long[] {Long.MAX_VALUE, 0}, 0);
            throw new AssertionError("overflow should be rejected");
        } catch (ArithmeticException expected) {
        }
        try {
            linearFast(new long[] {Long.MAX_VALUE, 0}, 1);
            throw new AssertionError("overflow should be rejected");
        } catch (ArithmeticException expected) {
        }

        System.out.println("Verified " + checkedLinear
                + " linear cases: PASS");
        System.out.println("Verified " + checkedQuadratic
                + " quadratic cases: PASS");
        System.out.println("Large-value and overflow checks: PASS");
    }

    public static void main(String[] args) {
        long[] penalties = {8, -4, 7, -5, 3, 0};
        System.out.println("Linear brute: "
                + Arrays.toString(linearBrute(penalties, 3)));
        System.out.println("Linear fast: "
                + Arrays.toString(linearFast(penalties, 3)));

        long[] positions = {0, 3, 1, 4};
        System.out.println("Quadratic brute: "
                + Arrays.toString(quadraticBrute(positions, 2)));
        System.out.println("Quadratic fast: "
                + Arrays.toString(quadraticFast(positions, 2)));
        System.out.println("Repeated coordinates: "
                + Arrays.toString(quadraticFast(
                        new long[] {4, 4, 4}, 0)));
        System.out.println("Zero transitions: "
                + Arrays.toString(linearFast(new long[] {8}, 3)));

        verify();
    }
}
~~~

Save the file under its public class name, then run:

~~~bash
javac AlgebraicDpOptimization.java
java AlgebraicDpOptimization
~~~

Exact stdout output of the program:

~~~text
Linear brute: [0, 11, 10, 13, 11, 14]
Linear fast: [0, 11, 10, 13, 11, 14]
Quadratic brute: [0, 11, 3, 14]
Quadratic fast: [0, 11, 3, 14]
Repeated coordinates: [0, 0, 0]
Zero transitions: [0]
Verified 9837 linear cases: PASS
Verified 9837 quadratic cases: PASS
Large-value and overflow checks: PASS
~~~

**Interpretation:** both linear methods return [0,11,10,13,11,14]; both quadratic methods return [0,11,3,14]. Repeated coordinates and single-state dp[0] also return results matching the contract. The PASS lines come from the independent cross-checking described in the next section.

## 18. Exhaustive testing on a small domain and arithmetic safety checks

The `verify` suite generates all sequences of length n+1 with n from 0 to 6, drawing each element from {-2,0,3}. The total number of sequences is:

~~~text
3^1 + 3^2 + 3^3 + 3^4 + 3^5 + 3^6 + 3^7
= 3 + 9 + 27 + 81 + 243 + 729 + 2187
= 3279 sequences.
~~~

**For linear:** each sequence runs with three rates {-2,0,4}; total 3279×3 = **9,837 cases**. The program compares **every dp[i]** of `linearBrute` with `linearFast`, not only dp[n].

**For quadratic:** each sequence runs with three fees {-1,0,2}; total is also **9,837 cases**. The program compares the full DP array of `quadraticBrute` with `quadraticFast`. Because sequences x can repeat values and are not sorted chronologically, these cases test both the Li Chao structure and coordinate compression.

The program also checks:

- Input arrays remain unmodified after calling the functions.
- Large penalties and coordinates around one million still match the direct version.
- Operations exceeding `long` throw `ArithmeticException` instead of silently wrapping.

The brute version computes directly via the j<i loop without separated extrema or Li Chao; this is an **execution oracle following a different path than the optimization**, very useful for catching indexing bugs and data-structure update errors. However, finite testing does not replace algebraic proofs and invariants over all valid inputs.

## 19. Complexity: state count stays constant, transition cost changes

| Approach | DP states | Finding min for each i | Total time | Auxiliary space |
| --- | --- | --- | --- | --- |
| Linear brute | n+1 | Scan i candidates | Θ(n²) | O(n) |
| Linear running min | n+1 | O(1) | O(n) | O(n) for DP array |
| Quadratic brute | n+1 | Scan i candidates | Θ(n²) | O(n) |
| Quadratic Li Chao | n+1 | Query O(log n), add line O(log n) | O(n log n) | O(n) for DP, coords, and tree |

The improvement **is not reducing the number of states**. There are still n+1 dp cells, but finding the min over j is encapsulated in a structure supporting fast queries. This is an important optimization paradigm: **recognize algebraic form of transitions → change how transitions are evaluated → preserve state values**.

In the discrete Li Chao version, sorting/compressing m coordinates takes O(n log n), each query/add is O(log m) with m≤n+1. When n=0, only dp[0] exists and no transition loop runs. For large n, memory allocation limits and arithmetic overflow must still be checked separately rather than assuming safety from Big-O.

## 20. Correctness of quadratic optimization: two proof layers

There are **two parts** to prove, and neither can replace the other:

**Layer 1 — Algebra and candidate set:** for every j<i, the original cost dp[j]+(x[i]−x[j])²+fee equals x[i]²+fee+line_j(x[i]). The term x[i]²+fee is independent of j and factors out of min; because the structure holds only lines from j<i, the transformed candidate set is **identical** to the original candidate set.

**Layer 2 — Data structure:** the Li Chao tree must return the exact min among the current set of lines at a query coordinate. Any two lines have at most one intersection; when inserting, keeping the better representative at the midpoint and pushing the other line down the branch where it can still win preserves the minimum across all registered discrete coordinates. Querying inspects representatives along the root-to-leaf path and takes the min.

Combining both layers: Li Chao's query equals the min of the j-dependent part in the original recurrence; adding the i-dependent constant yields the exact dp[i]. After computing dp[i], inserting line_i forms the exact line set for step i+1. This is an induction on i.

**Proving the square expansion while misimplementing the structure** still yields wrong answers. **Having a working Li Chao tree while inserting lines for uncomputed j** is also wrong. Hence each abstraction layer requires its own invariant.

## 21. Integer arithmetic and limits of algebraic optimization

Over mathematical integers, expanding (x[i]−x[j])² is an identity. Yet **`long`** arithmetic has a finite range; mathematically equivalent expressions can **differ in their susceptibility to intermediate overflow**.

For example, a product slope×x or intercept sum can overflow `long` **before** another negative term cancels it out, even when the original cost (coordinate difference)² is small. Therefore the example program proactively uses `Math.*Exact` and throws `ArithmeticException` whenever **any required intermediate operation** is unrepresentable. It does not claim a mathematical answer fitting in `long` can always be computed by every equivalent expression in `long`.

In production code, one may need to:

- Bound |x[i]|, |rate|, |penalty[i]|, and n so all intermediate operations are safe.
- Use `BigInteger` for dp, slope, intercept, and line evaluation, adjusting comparisons accordingly.
- For floating point, handle tolerances, tie comparisons, and intersection precision; never assume floating-point arithmetic is strictly associative.
- When optimizing under a modulus, **do not apply min to values already taken modulo**: ordinary integer order is not preserved under modulo.

**One more note:** do not use `Long.MAX_VALUE` arbitrarily as "infinity" if costs are added directly to the sentinel later. In the sample code, `Long.MAX_VALUE` is only an initial value for `best` when every i≥1 is guaranteed to have at least one j<i, and candidate arithmetic is checked. For problems with unreachable states, model "no solution" explicitly.

## 22. Common mistakes when trying to separate index dependencies

1. **Pulling a term still depending on j outside min.** Only components truly constant with respect to j may be factored out.
2. **Dropping the minus sign when expanding a square.** The interaction term is exact −2*x[i]*x[j], not +2*x[i]*x[j].
3. **Forgetting the fixed fee.** A constant term per step can come out of min, yet must still be added back once.
4. **Using a `best` that already includes j=i.** Query before adding the candidate from the newly computed state.
5. **Not handling base cases.** dp[0]=0 and j<i is non-empty for i≥1; a length-1 array simply returns [0].
6. **Mixing up index i with value x[i].** i increases in DP order, whereas x[i] may decrease, be negative, or repeat.
7. **Using prefix minimum when old candidates expire.** If j belongs only to a window, deletion or bounded queries must be supported.
8. **Using CHT deque with non-monotonic x without proving the condition.** Increasing time index does not make query coordinates increase.
9. **Merging states that share a coordinate.** Equal x does not mean dp[i] and dp[j] are the same state.
10. **Wrong slope/intercept for a line.** For squared cost, m_j=−2*x[j], b_j=dp[j]+x[j]².
11. **Inserting a line using an unfinished dp[j].** State j must be finalized before the structure uses its line.
12. **Computing only the min value when reconstruction is asked.** Must store line/argmin IDs and predecessors; one cannot guess them from cost alone.
13. **Arithmetic errors when exceeding `long`.** Two mathematically equivalent expressions do not guarantee every intermediate is safe in `long`.
14. **Ignoring sorting/coordinate-compression cost.** Total Li Chao complexity remains O(n log n), not O(n), in this implementation.
15. **Attributing O(n²) solely to having n states.** More accurately, there are n states, each checking up to O(n) candidates.
16. **Ignoring tie-breaking rules.** Multiple j may yield the same optimal cost; if output requires a specific j, specify and test a convention.
17. **Trying to optimize before having a correct baseline.** Build an O(n²) oracle for small n first and verify the whole table.

## 23. Checklist and practice exercises

When facing a transition formula with two indices i,j:

1. **Write the exact state and domain of j.** For instance, j<i, j in a window, or a constrained candidate set.
2. **Expand and group terms.** Identify A(i), B(j), U(i)V(j), and any inseparable components.
3. **Preserve the candidate set.** Specify clearly when a new j is added and when an old j is removed.
4. **Select the query mechanism.** Prefix min, deque, segment tree, CHT, Li Chao, or direct scan.
5. **Write the invariant of the maintained data.** Exactly which candidates are currently stored in the structure?
6. **Prove the equality and the structure.** Each candidate's value after transformation must equal its value before transformation; queries must find the exact min/max.
7. **Handle indexing and ties.** Base case, update after query, original index pairs if reconstructing a plan.
8. **Count all costs.** Time to build/compress data, insert candidates, query, and memory.
9. **Control overflow/precision.** Mathematical identities do not automatically guarantee machine-type safety.
10. **Differential testing.** Write a reliable $O(n^2)$ version and generate small cases including negative numbers, duplicate values, non-monotonic x, n=0, and numeric bounds.

**Exercise 1 — Linear separation:** Given $dp[i]=\min_{j<i}(dp[j]+5(i−j)+w[j])$, define `key[j]` and `best`, state the invariant, and compute `dp` on $w=[2,−1,4,0]$. Explain why `key[i]` must be updated after `dp[i]` has been computed.

**Exercise 2 — Bounded window:** Allow only $i−3\le j<i$ in the formula of Exercise 1. Show a counterexample where prefix minimum fails when an old $j$ expires; propose a monotonic deque to maintain the valid minimum.

**Exercise 3 — Squared prefix sums:** Given $a=[2,−3,4,−1]$, form $x[i]=$ prefix sum up to $i$. Use $dp[i]=\min_{j<i}(dp[j]+(x[i]−x[j])^2+2)$. Construct the lines $m_j, b_j$ and check why $x$ is non-monotonic.

**Exercise 4 — Recovering previous states:** Extend `Line` to `(slope, intercept, originIndex)` and have queries return both the value and the winning $j$. Store `parent[i]` and reconstruct the sequence of transition checkpoints from $n$ back to $0$; define tie-breaking by smallest $j$ so the result is deterministic.

**Exercise 5 — Both min and max directions:** For $dp[i]=A(i)+\min_j U(i)B(j)$, analyze separately $U(i)\ge 0$, $U(i)<0$, and $U(i)=0$. Explain when only $\min B$ is needed, when $\max B$ is needed, and why the set of $j$ must be maintained accurately over time.

**Exercise 6 — Complexity verification:** Count the exact number of candidates evaluated by the brute-force version at $n=1000$, compared to the number of insertions/queries in the $O(n)$ version and $O(n\log n)$ Li Chao version. Pay attention to the difference between initialization time, number of states, and processing time per state.

**Conclusion:** The technique of **using algebraic expressions to separate index dependencies** is the step from a nested-loop DP recurrence to a structured extremum problem. With $A(i)+B(j)$, one can often maintain a prefix minimum; with $A(i)+U(i)V(j)+W(j)$, one can convert each $j$ into a line and apply CHT/Li Chao under the proper conditions. An optimization is reliable when **the algebraic identity holds, the candidate set is preserved, the data structure returns the exact extremum, and arithmetic operations remain safe**.
