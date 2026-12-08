# Interval Dynamic Programming and Split-Point Selection

In **structural dynamic programming**, many problems do not pick individual elements independently; instead, they seek **how to organize an interval**: where to place parentheses, where to cut an object, which two parts to merge first, or which element to pick as root. When an initial choice splits the current interval into two smaller intervals, **interval dynamic programming (interval DP)** avoids solving overlapping subproblems repeatedly.

Typical model: define `dp[l][r]` as the optimal value for solving the interval from `l` to `r`. Try all valid split points `k`, combine the optimal results of the two subintervals, and pick the best choice. The hardest part is not writing three nested loops, but precisely defining **state semantics, base cases, valid split ranges, combination cost, and evaluation order**.

This lesson belongs to **Structural Dynamic Programming** in Computer Science Algorithms, focusing on **"Interval Dynamic Programming and Split-Point Selection"**. Two running examples are **Matrix Chain Multiplication** and **Minimum-Cost Stick Cutting**. They have similar-looking recurrences, yet **their split points carry different meanings**; understanding that distinction prevents mechanically applying one code template to every problem.

## 1. When Does a Problem Have Interval Structure?

Helpful indicators:

- The input is a **sequence with a fixed order**, such as a chain of matrices A1, A2, ..., An or a list of cut positions along a stick.
- You need to optimize **parenthesization, interval partitioning, cut ordering, or root selection**.
- After fixing one split choice, the remaining work decomposes into two subproblems over **smaller intervals**.
- Solutions to many larger subproblems reuse the optimal cost of the same subinterval.
- The parent interval's optimal value can be computed from **the two child values plus a merge/split cost**.

Merely having a sequence and two indices does not imply interval DP. If the result depends only on a few preceding elements, 1D DP may suffice. If choosing a split leaves the two halves interacting through untracked information, `dp[l][r]` **is insufficient**, requiring extra parameters or a different model.

**Design check:** after fixing a choice `k`, ask "are the two subintervals truly independent given only `l`, `r`, and `k`?" If yes, optimal substructure makes it a good DP candidate; if not, do not rush into writing a 2D `dp` table.

## 2. Closed and Half-Open Interval Conventions

Common notations:

| Convention | Elements included | Length | Typical base case |
| --- | --- | --- | --- |
| **Closed** interval `[l,r]` | l, l+1, ..., r | r−l+1 | l=r: single element |
| **Half-open** interval `[l,r)` | l, l+1, ..., r−1 | r−l | r−l equals 0 or 1 depending on problem |
| Interval between **boundary markers** `(l,r)` | Split markers at indices l+1..r−1 | r−l−1 interior markers | r=l+1: no splits left |

The **Matrix Chain Multiplication** problem below uses `[l,r]` where `l` and `r` are **matrix indices** from 0 to n−1. A split `k` divides into `[l,k]` and `[k+1,r]` with `l ≤ k < r`.

The **stick-cutting** problem uses boundary indices `l, r` **into a sorted coordinate array**; only markers `k` strictly between `l` and `r` are valid cuts. Both problems use a 2D table, yet **differ in state definition and `k` bounds**.

This is one of the most frequent sources of off-by-one bugs: closed and half-open intervals cannot be swapped while keeping the same split formula. Always state explicitly in words "which elements this interval represents" and verify on intervals of size 1 or 2.

## 3. Basic Skeleton of Interval DP

For minimizing split cost on closed intervals, an illustrative recurrence is:

~~~text
dp[l][r] = min over valid k of:
           dp[l][k] + dp[k+1][r] + combineCost(l,k,r).
~~~

How to read it:

1. **State:** `dp[l][r]` is the optimal value for the subproblem covering elements `l..r`.
2. **Base case:** a single-element interval has a direct solution, e.g., 0 multiplications to "multiply" one matrix.
3. **Candidates:** each `k` in `[l,r−1]` forms two subintervals `[l,k]` and `[k+1,r]`.
4. **Combination:** add the costs of both subintervals and the cost incurred when combining them.
5. **Optimization:** `min` when minimizing cost, `max` when maximizing value.
6. **Reconstruction:** store the optimal `k` in `choice[l][r]` if the actual structure must be printed.

**Why take only the optimal solutions of the two children?** Once `k` is fixed, if one child used a costlier solution than another valid solution on **the exact same subinterval** without affecting the combination cost, we could swap in the cheaper solution. Hence we may assume both children are optimal.

That last condition is vital: some problems have a combination cost depending on internal details of the children rather than solely on `l, k, r`. In that case, storing only a scalar `dp[l][r]` loses information; optimal substructure must be established first.

## 4. Why Must We Iterate by Increasing Interval Length?

A state `dp[l][r]` reads two subintervals of **strictly smaller length** than the parent interval. Thus, in bottom-up computation, all shorter intervals must be computed first.

Example with n matrices indexed `0..n−1`:

~~~text
for len = 2 .. n:
    for l = 0 .. n-len:
        r = l + len - 1
        dp[l][r] = +infinity
        for k = l .. r-1:
            consider dp[l][k] and dp[k+1][r]
~~~

Before `len=2`, every `dp[i][i]` is initialized to 0. At `len=2`, both children have length 1. At `len=3`, the longest child has length 2, already computed. By induction on `len`, all required states are ready.

**Never assume increasing `l` then increasing `r` suffices:** a state can depend on `dp[l+1][r]`, where `l+1` has not yet been computed under naive row-by-row order. Iterating by interval length is easy to explain and prove when both endpoints vary.

With **top-down memoization**, evaluation order is handled by recursion; you still need base cases, smaller recursive calls, and a memo table. Although top-down and bottom-up share the same O(n³) bound, top-down also uses call-stack space up to the recursion depth.

## 5. Matrix Chain Multiplication: Structure and Objective

Given n matrices A1,...,An, all must be multiplied in their **original order**:

~~~text
A1 x A2 x ... x An
~~~

Matrix multiplication is associative, meaning `(A1×A2)×A3` and `A1×(A2×A3)` yield the same mathematical product when dimensions match, yet the number of scalar multiplications required **can vary dramatically**.

Let array `dims` have n+1 positive integers:

~~~text
A1 has dimensions dims[0] x dims[1]
A2 has dimensions dims[1] x dims[2]
...
An has dimensions dims[n-1] x dims[n].
~~~

Multiplying an `a×b` matrix by a `b×c` matrix using the standard algorithm takes **`a×b×c` scalar multiplications**, producing an `a×c` result matrix.

**Objective:** choose a **parenthesization** minimizing total scalar multiplications. Reordering the matrices is forbidden. The problem **optimizes the computation tree**, without actually multiplying matrices.

For `n=1`, there is a single matrix so the multiplication cost is **0** and the expression is `A1`. The `dims` array must contain at least two positive integers; zero or negative dimensions are outside the contract.

## 6. States and Recurrence for Matrix Chain Multiplication

Number matrices `0` to `n−1` in Java code. Define:

~~~text
dp[l][r] = minimum scalar multiplications to compute
           product Al ... Ar (0-based matrix indices in code).

dp[l][l] = 0.

If l < r:
dp[l][r] = min_{l <= k < r} {
              dp[l][k]
            + dp[k+1][r]
            + dims[l] * dims[k+1] * dims[r+1]
           }.
~~~

Why is the final multiplication term `dims[l] × dims[k+1] × dims[r+1]`?

- The **left** group product from `l` to `k` has dimensions `dims[l] × dims[k+1]`.
- The **right** group product from `k+1` to `r` has dimensions `dims[k+1] × dims[r+1]`.
- Multiplying those two results takes `dims[l] × dims[k+1] × dims[r+1]` scalar multiplications.

Matrices inside each group may be parenthesized in various ways, yet **the resulting dimensions of each group are fixed**, depending only on the group's endpoints. That makes the combination cost depend solely on `l, k, r`, with no need to store child tree shapes when computing costs.

**Space:** one `dp[n][n]` table for costs, and one `split[n][n]` table for optimal `k` if parenthesization output is required. Each table has O(n²) entries.

## 7. Three-Matrix Example: How the Split Decides Cost

Let `dims = [10,30,5,60]`, corresponding to:

- A1 of size 10×30.
- A2 of size 30×5.
- A3 of size 5×60.

There are two parenthesizations:

~~~text
Option 1: (A1 x A2) x A3
  A1 x A2: 10 × 30 × 5 = 1,500
  (A1 x A2) x A3: 10 × 5 × 60 = 3,000
  Total = 4,500.

Option 2: A1 x (A2 x A3)
  A2 x A3: 30 × 5 × 60 = 9,000
  A1 x (A2 x A3): 10 × 30 × 60 = 18,000
  Total = 27,000.
~~~

**The optimal cost is 4,500**, six times smaller than 27,000. The matrix order **A1, A2, A3 is unchanged**; only the grouping order changes via parentheses.

State table (0-based):

| State | Optimal value | Interpretation |
| --- | ---: | --- |
| dp[0][0], dp[1][1], dp[2][2] | 0 | Single matrix needs no multiplication |
| dp[0][1] | 1,500 | Multiply A1 and A2 |
| dp[1][2] | 9,000 | Multiply A2 and A3 |
| dp[0][2] | 4,500 | Pick k=1, after testing both k=0 and k=1 |

In the Java code, `k=1` means the left interval `[0,1]` contains A1, A2 and the right interval `[2,2]` contains A3; `k=0` pairs A1 with `(A2×A3)`.

## 8. Proving MCM Correctness by Induction on Length

**Base case:** for a single matrix, no multiplications are needed, so `dp[l][l]=0` is exact.

**Inductive hypothesis:** for all intervals shorter than `len` matrices, `dp` already holds the minimum cost.

**Inductive step:** consider `[l,r]` of length `len≥2`. Any valid parenthesization has a **final multiplication** combining two contiguous groups `[l,k]` and `[k+1,r]` for some `k` with `l≤k<r`. This holds because matrix order cannot change.

The cost of any parenthesization whose final multiplication splits at `k` equals:

~~~text
left group cost + right group cost
+ dims[l] * dims[k+1] * dims[r+1].
~~~

By the inductive hypothesis, neither group can be cheaper than its corresponding `dp` value. Conversely, taking optimal solutions for both children and multiplying their products yields **a valid parenthesization** achieving that exact candidate cost. Hence the best cost for fixed `k` equals that candidate expression.

Every valid expression has some final split `k`; taking the minimum over all `k` gives the interval's optimal cost. Thus `dp[l][r]` is exact for every `len`, in particular `dp[0][n−1]`.

**This is not a "greedy" proof:** we do not immediately pick the split with the lowest current multiplication cost. We test **all valid `k`** and combine using optimal subinterval solutions.

## 9. Storing Split Points to Reconstruct Multiplication Order

If only the minimum cost is needed, the `dp` table suffices. To output the **parenthesization structure**, record the split point:

~~~text
split[l][r] = index k yielding minimum cost for [l,r].
~~~

When multiple `k` tie in cost, we can pick the first `k` encountered left-to-right; there is no default requirement to return a particular "nicest" parenthesization.

To print the parenthesization, use a recursive function:

~~~text
print(l,r):
    if l=r: print matrix name Al
    else:
        k = split[l][r]
        print "("
        print(l,k)
        print " x "
        print(k+1,r)
        print ")"
~~~

For example, `split[0][2]=1` and `split[0][1]=0` produces **`((A1 x A2) x A3)`**. Matrix count is preserved, and each matrix appears once in its original order.

The string builder in the sample below uses `String` concatenation for brevity. A resulting parenthesized string has O(n) characters if matrix labels are treated as constant length, or O(n log n) counting digit lengths of indices. Use `StringBuilder` if you want to avoid intermediate string allocations for large n; the O(n³) DP step still dominates in the example.

## 10. Second Problem: Cutting a Stick with Minimum Total Cost

Given a stick of length **L > 0** and `m` distinct cut positions, each an integer coordinate `c` satisfying `0<c<L`. We must perform **all** cuts. When cutting a current stick segment of length `x`, the cost of that cut is **`x`**, regardless of where inside the segment the cut lies.

The decision is the **order of performing the cuts**. Cutting the whole stick at an initial point produces two smaller segments; subsequent cuts on the two segments proceed independently.

Example `L=7, cuts={1,3,4,5}`. Choose cut order:

~~~text
Cut at 3 on segment (0,7): cost 7.
Cut at 1 on segment (0,3): cost 3.
Cut at 5 on segment (3,7): cost 4.
Cut at 4 on segment (3,5): cost 2.

Total cost = 7 + 3 + 4 + 2 = 16.
~~~

The goal is the **minimum total cost** over all possible cut orderings. Simply sorting cuts in ascending or descending order is not enough; every choice changes **the lengths of segments cut later**.

**Crucial difference from MCM:** in matrix chain multiplication, split `k` represents the **last multiplication**; in stick cutting, split `k` represents the **first cut** on the current segment. The two-child formulas look alike in shape, yet their interpretation and reconstruction order differ.

## 11. Normalizing Coordinates: Adding Endpoints 0 and L

Stick cutting works on **positions along the length axis**, not directly on unsorted input indices. First:

1. Clone the `cuts` array so the caller's array is never mutated.
2. Sort the cut coordinates in ascending order.
3. Validate no duplicate cuts and no coordinates `≤0` or `≥L`.
4. Build `position = [0, sorted cuts, L]`, containing `m+2` coordinates.

Example:

~~~text
L = 7
input cuts  = [5,1,4,3]
sorted cuts = [1,3,4,5]
position    = [0,1,3,4,5,7]
indices     =  0 1 2 3 4 5
~~~

Define `dp[l][r]` as the **minimum cost to perform all cuts strictly between `position[l]` and `position[r]`**, given a stick segment bounded by those two endpoints.

Indices `l, r` are the **existing boundaries** of the segment under consideration; the next cut must have an index `k` with **`l<k<r`**.

If `r=l+1`, there are no cuts left between them, so **`dp[l][r]=0`**. This is the stick-cutting base case, unlike `dp[i][i]=0` in matrix chain multiplication.

## 12. Recurrence for Choosing the First Cut

When `r≥l+2`, the segment has at least one interior cut. Choose a first cut `position[k]`, `l<k<r`. This first cut on the segment of length `position[r]−position[l]` costs exactly that length.

After cutting, the two resulting segments contain the remaining cuts independently:

- Left segment: from `position[l]` to `position[k]`.
- Right segment: from `position[k]` to `position[r]`.

Hence:

~~~text
dp[l][r] = 0, if r=l+1.

If r>=l+2:
dp[l][r] = min_{l < k < r} {
      (position[r] - position[l])
    + dp[l][k]
    + dp[k][r]
}.
~~~

**Why not `dp[l][k−1]` and `dp[k+1][r]`?** Here `l, k, r` represent **boundary coordinates of segments after cutting**. The cut at `k` becomes a boundary for **both new segments**, so the two child states use `[l,k]` and `[k,r]` in boundary-index coordinates. It is no longer an interior cut in either child.

**Choosing `k` as the first cut, not the "last cut"**: the cost `position[r]−position[l]` is paid right when splitting the parent segment, before processing the two halves. This allows reconstructing a valid cut order via preorder traversal (`k` first, then left, then right).

## 13. DP Evaluation Order for Stick Cutting

With `m` cuts, `position` has `m+2` points. A state `[l,r]` depends only on `[l,k]` and `[k,r]`, which have **strictly smaller index spans than `r−l`**. Thus we can iterate by increasing `gap=r−l`.

~~~text
for gap = 2 .. m+1:
    for l such that l+gap <= m+1:
        r = l+gap
        dp[l][r] = +infinity
        for k = l+1 .. r-1:
            update cost for choosing k first
~~~

States with `gap=1` (adjacent boundaries, no interior cuts) start at 0. At `gap=2`, there is exactly one interior cut and two base subproblems. For larger gaps, all subproblems have already been computed at smaller gaps.

The answer is `dp[0][m+1]`, since the outermost boundaries are 0 and L. If `m=0`, `position` is just `[0,L]`, `dp[0][1]=0`, and the result is 0: **no cuts cost nothing**.

## 14. Reconstructing Cut Order and Validating Solutions

Store `choice[l][r]` as the optimal index `k` for segment `[l,r]`. To produce an actual cut order:

~~~text
reconstruct(l,r):
    if no k exists between l and r: return
    k = choice[l][r]
    append position[k] to result list
    reconstruct(l,k)
    reconstruct(k,r)
~~~

A parent cut must happen **before** all cuts in its two child segments. Another sequence might also be optimal, but preorder construction follows directly from the "first cut `k`" semantics.

In the example `L=7, position=[0,1,3,4,5,7]`, one solution returned by the code is **`[3,1,5,4]`**. Checking by simulating current segment costs:

| Step | Cut | Boundaries of cut segment | Cost |
| ---: | ---: | --- | ---: |
| 1 | 3 | 0 and 7 | 7 |
| 2 | 1 | 0 and 3 | 3 |
| 3 | 5 | 3 and 7 | 4 |
| 4 | 4 | 3 and 5 | 2 |
| **Total** | | | **16** |

When validating a `cutOrder`, checking array length alone is insufficient. You must verify every input cut appears **exactly once**, lies between current segment boundaries, and that the simulated total cost equals `dp[0][m+1]`.

The Java code includes `validateCutOrder` to perform exactly this simulation. It is used in the test harness and is not needed to compute the optimal value in production.

## 15. Proof of Correctness for Stick Cutting

We induct on **the number of cuts strictly between the two boundaries**:

**Base case:** no interior cuts, so optimal cost is 0.

**Inductive step:** consider a segment containing at least one cut. In any valid cut ordering, there is a **first cut** at some marker `k` between the two boundaries. Because this segment has not been cut yet, that first step costs **`position[r]−position[l]`**.

After that first step, remaining cuts fall into one of the two child segments, and the cost of executing cuts in one half **does not depend on the order of operations in the other half**. By the inductive hypothesis, the minimum remaining costs for the two halves are `dp[l][k]` and `dp[k][r]`.

Hence any ordering starting with cut `k` costs at least:

~~~text
position[r]-position[l] + dp[l][k] + dp[k][r].
~~~

Conversely, picking `k` first and then executing optimal orderings on both halves is a valid cut schedule achieving that exact cost. Every valid solution has some first cut `k`, so taking the minimum over all `k` is optimal. Thus `dp[0][m+1]` is exact.

The proof resembles MCM in **optimal substructure**, yet differs in "first vs. last operation" and boundary partitioning. The problem's cost model determines the recurrence, not the 2D shape of the table.

## 16. Comparing the Two Interval DP Patterns

| Aspect | Matrix Chain Multiplication | Minimum Stick Cutting |
| --- | --- | --- |
| State `dp[l][r]` | Cost to multiply matrices `l..r` | Cost for cuts between boundaries `l,r` |
| Indices `l,r` | Matrix indices | Marker indices in `position` |
| Base case | l=r → 0 | r=l+1 → 0 |
| Split point `k` | l≤k<r | l<k<r |
| Left child | `[l,k]` | `(l,k)` by boundary markers |
| Right child | `[k+1,r]` | `(k,r)` by boundary markers |
| Meaning of `k` | **Last** multiplication | **First** cut |
| Combination cost | `dims[l]×dims[k+1]×dims[r+1]` | `position[r]−position[l]` |
| Stored choice | `split[l][r]` | `choice[l][r]` |
| Output | Parenthesization / cost | Cut order / cost |
| Time | O(n³) for n matrices | O(m³) for m cuts, plus O(m log m) sort |
| Auxiliary space | O(n²) for tables | O(m²) for tables |

The similarity is that each parent interval optimizes over valid splits into two smaller subintervals and uses memoization. The difference is **state semantics**. Never blindly copy `k+1` into stick cutting, because that drops the shared boundary marker needed by both halves.

## 17. Time Complexity via Total Split Candidates

With n matrices, each interval of length `len≥2` has `n−len+1` start positions, and each tests `len−1` splits:

~~~text
T(n) in candidate count:
sum_{len=2..n} (n-len+1) × (len-1).

Substitute t=len-1:
sum_{t=1..n-1} (n-t) × t
= n(n-1)(n+1) / 6
= (n^3 - n) / 6.
~~~

Since each candidate uses O(1) arithmetic operations (in the unit-cost model for fixed-width integers), DP time is **Θ(n³)** for `n≥2` and space is **Θ(n²)** for the two tables as `n` grows. Validating `dims` takes O(n), and reconstruction visits n leaves and n−1 multiplication nodes.

With `m` cuts, `position` has `m+2` markers; each boundary pair separated by `gap≥2` tests `gap−1` interior cuts. Total candidates:

~~~text
sum_{gap=2..m+1} (m+2-gap) × (gap-1)
= m(m+1)(m+2)/6
= Θ(m^3).
~~~

Summary:

- **Matrix chain:** O(n³) time, O(n²) space.
- **Stick cutting:** O(m log m) sort + O(m³) DP, O(m²) space.
- **Reconstruction:** O(n) tree nodes in MCM (excluding string concatenation) or O(m) cuts for the result array.
- **Top-down:** same worst-case intervals and candidates, plus O(n) or O(m) call-stack depth.

Note that O(n²) space is the **auxiliary table space**, not necessarily the number of allocated entries in a sparse `HashMap` memo. With square arrays, entries outside `l≤r` are also allocated, keeping the same O(n²) bound.

## 18. Why Isn't the Best Split Simply the Midpoint?

Common greedy guesses: "split at the midpoint for balance", "multiply the group with fewest rows first", or "pick `k` minimizing the immediate merge cost". None of these rules **guarantees global optimality** in general.

In MCM, the split determines **multiplication costs inside both groups**; a multiplication that looks cheap now can produce awkward intermediate dimensions later. Example `dims=[10,30,5,60]` shows two `k` choices differing by 4,500 vs. 27,000; inspecting only the last multiplication cost while ignoring child `dp` values fails to find the optimum.

In stick cutting, cutting near the middle often helps in symmetric inputs, yet total cost depends on the **distribution of all remaining cuts** in both halves, not merely the segment lengths right after the cut. Hence all `k` must be checked unless an additional structural theorem has been proven.

**Interval DP does not mean "halving".** Optimal splits can be heavily skewed; the only requirement is that both subproblems be smaller than the parent so dependencies form a valid order. Optimizing `k` relies on proven substructure, not geometric intuition.

## 19. Generalizing to Other Problems

Related patterns:

1. **Minimum cost polygon triangulation:** pick an intermediate vertex `k` splitting a sub-polygon into two parts and add the connecting triangle's cost. States and base cases depend on vertex indexing.
2. **Optimal binary search tree:** pick a key as root for a key interval; two subintervals become left and right subtrees, with extra cost depending on search frequencies and depth. Do not copy MCM's cost directly.
3. **Palindrome partitioning:** split a string into palindromic substrings; if only minimum partition count is needed and `palindrome[l][r]` is precomputed, 1D prefix DP suffices without 2D split loops.
4. **Burst balloons:** pick the **last balloon to burst** in an interval so the two halves become independent; add two sentinel boundary elements and multiply remaining boundary values. Picking the "first to burst" couples the two halves.
5. **Minimum score triangulation:** combine subintervals through vertex `k`, with cost determined by three vertices `l, k, r`.
6. **Context-free grammar parsing:** states typically pair interval `[l,r]` with a grammar symbol and try splits `k`; because of the symbol dimension, a single `dp[l][r]` number is not enough.

Across these problems, the two constants are **state semantics** and **post-split independence**. Not every problem reduces to simply adding two child costs; combinations can involve weighted min/max or higher-dimensional tables.

## 20. Reducing O(n³) to O(n²): Special Conditions Required

Certain interval DPs can exploit special properties of their cost function to shrink the range of split points checked:

- **Knuth optimization** leverages quadrangle-inequality conditions and monotonicity of optimal split indices, bounding an interval's `k` range by the optimal splits of neighboring intervals.
- **Divide-and-conquer optimization** applies to recurrences with monotonic optimal split positions; it does not apply automatically just because a recurrence uses `min`.
- **Monge/convexity** and related assumptions can yield faster algorithms, but require proof for the **specific cost function**.

Never infer that **every** MCM or stick-cutting variant reduces from O(n³) to O(n²) via "Knuth" merely because it is interval DP. Those optimization conditions do not hold in general for MCM's `dims[l]×dims[k+1]×dims[r+1]` cost.

Start with a correct O(n³) DP, state the definitions and transitions clearly, validate against a small brute-force oracle, and only then apply split pruning based on **proven properties**. A false optimization can pass small tests while failing on subtler cost structures.

## 21. Java 17+: Both Problems with Solution Reconstruction

The program below provides two complete solvers:

- **`matrixChain(dims)`:** returns minimum scalar multiplications and parenthesization. Validates non-null `dims` with at least two positive integers; computes `dp`, `split`, and string expression.
- **`minCostToCut(length,cuts)`:** returns minimum cut cost and a valid cut order. Validates `length>0`, non-null `cuts`, and distinct interior coordinates; clones/sorts input before filling tables.
- **`verify()`:** cross-checks against small brute-force solutions and simulates the returned cut order to catch mismatches between the DP table and actual cut costs.

To avoid silent integer overflow in matrix costs, the Java code uses **`long`** with `Math.multiplyExact`/`Math.addExact`. If any intermediate product or sum overflows `long`, the method throws `ArithmeticException` instead of wrapping negative. Note that this also means **an unrepresentable candidate split can make the method reject an input**, even if some other ordering stays within `long`. If arbitrarily large dimensions/costs must be handled in all cases, consider `BigInteger` or wider numeric handling rather than treating an exception as an optimal answer.

The record accessor in the example returns the `int[]` array for cut order. Because a record accessor exposes the array reference, callers can mutate the returned array; a production API should defensively copy or use an immutable list if required by contract. The demo never mutates the caller's `dims` or `cuts` arrays.

Save as **`IntervalSplitDp.java`**:

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

public final class IntervalSplitDp {
    public record MatrixPlan(long cost, String parentheses) { }
    public record CutPlan(long cost, int[] cutOrder) { }

    private IntervalSplitDp() { }

    public static MatrixPlan matrixChain(int[] dims) {
        if (dims == null || dims.length < 2) {
            throw new IllegalArgumentException("at least one matrix required");
        }
        for (int d : dims) {
            if (d <= 0) {
                throw new IllegalArgumentException("positive dimensions required");
            }
        }

        int n = dims.length - 1;
        long[][] dp = new long[n][n];
        int[][] split = new int[n][n];
        for (int i = 0; i < n; i++) {
            Arrays.fill(split[i], -1);
        }

        for (int len = 2; len <= n; len++) {
            for (int left = 0; left + len <= n; left++) {
                int right = left + len - 1;
                long best = Long.MAX_VALUE;
                int bestSplit = -1;
                for (int k = left; k < right; k++) {
                    long product = Math.multiplyExact(
                        Math.multiplyExact((long) dims[left], dims[k + 1]),
                        dims[right + 1]);
                    long candidate = Math.addExact(
                        Math.addExact(dp[left][k], dp[k + 1][right]),
                        product);
                    if (bestSplit == -1 || candidate < best) {
                        best = candidate;
                        bestSplit = k;
                    }
                }
                dp[left][right] = best;
                split[left][right] = bestSplit;
            }
        }
        return new MatrixPlan(dp[0][n - 1],
                matrixExpression(0, n - 1, split));
    }

    private static String matrixExpression(int left, int right, int[][] split) {
        if (left == right) {
            return "A" + (left + 1);
        }
        int k = split[left][right];
        return "(" + matrixExpression(left, k, split) + " x "
                + matrixExpression(k + 1, right, split) + ")";
    }

    public static CutPlan minCostToCut(int length, int[] cuts) {
        if (length <= 0 || cuts == null) {
            throw new IllegalArgumentException("positive stick and cuts required");
        }

        int[] sorted = cuts.clone();
        Arrays.sort(sorted);
        for (int i = 0; i < sorted.length; i++) {
            if (sorted[i] <= 0 || sorted[i] >= length
                    || (i > 0 && sorted[i] == sorted[i - 1])) {
                throw new IllegalArgumentException("distinct interior cuts required");
            }
        }

        int m = sorted.length;
        int[] position = new int[m + 2];
        position[0] = 0;
        System.arraycopy(sorted, 0, position, 1, m);
        position[m + 1] = length;

        long[][] dp = new long[m + 2][m + 2];
        int[][] choice = new int[m + 2][m + 2];
        for (int gap = 2; gap < m + 2; gap++) {
            for (int left = 0; left + gap < m + 2; left++) {
                int right = left + gap;
                long best = Long.MAX_VALUE;
                int bestCut = -1;
                for (int k = left + 1; k < right; k++) {
                    long sum = Math.addExact(dp[left][k], dp[k][right]);
                    long candidate = Math.addExact(sum,
                            (long) position[right] - position[left]);
                    if (bestCut == -1 || candidate < best) {
                        best = candidate;
                        bestCut = k;
                    }
                }
                dp[left][right] = bestCut == -1 ? 0L : best;
                choice[left][right] = bestCut;
            }
        }

        int[] order = new int[m];
        int[] cursor = {0};
        reconstructCuts(0, m + 1, position, choice, order, cursor);
        return new CutPlan(dp[0][m + 1], order);
    }

    private static void reconstructCuts(int left, int right,
                                        int[] position, int[][] choice,
                                        int[] result, int[] cursor) {
        int k = choice[left][right];
        if (k <= left || k >= right) {
            return;
        }
        result[cursor[0]++] = position[k];
        reconstructCuts(left, k, position, choice, result, cursor);
        reconstructCuts(k, right, position, choice, result, cursor);
    }

    private static long bruteMatrix(int[] dims, int left, int right) {
        if (left == right) {
            return 0L;
        }
        long best = Long.MAX_VALUE;
        for (int k = left; k < right; k++) {
            long cost = bruteMatrix(dims, left, k)
                    + bruteMatrix(dims, k + 1, right)
                    + (long) dims[left] * dims[k + 1] * dims[right + 1];
            best = Math.min(best, cost);
        }
        return best;
    }

    private static long bruteCutOrders(int length, int[] cuts) {
        return enumerateOrders(length, cuts, new boolean[cuts.length], 0);
    }

    private static long enumerateOrders(int length, int[] cuts,
                                        boolean[] used, int done) {
        if (done == cuts.length) {
            return 0L;
        }

        long best = Long.MAX_VALUE;
        for (int i = 0; i < cuts.length; i++) {
            if (used[i]) {
                continue;
            }
            int left = 0;
            int right = length;
            for (int j = 0; j < cuts.length; j++) {
                if (used[j] && cuts[j] < cuts[i]) {
                    left = Math.max(left, cuts[j]);
                } else if (used[j] && cuts[j] > cuts[i]) {
                    right = Math.min(right, cuts[j]);
                }
            }
            used[i] = true;
            long candidate = (long) right - left
                    + enumerateOrders(length, cuts, used, done + 1);
            used[i] = false;
            best = Math.min(best, candidate);
        }
        return best;
    }

    private static void validateCutOrder(int length, int[] cuts, CutPlan plan) {
        if (plan.cutOrder().length != cuts.length) {
            throw new AssertionError("wrong number of cuts");
        }
        Set<Integer> expected = new HashSet<>();
        for (int cut : cuts) {
            expected.add(cut);
        }
        Set<Integer> performed = new HashSet<>();
        long total = 0L;
        for (int cut : plan.cutOrder()) {
            if (!expected.contains(cut) || !performed.add(cut)) {
                throw new AssertionError("invalid or duplicate cut");
            }
            int left = 0;
            int right = length;
            for (int previous : performed) {
                if (previous == cut) {
                    continue;
                }
                if (previous < cut) {
                    left = Math.max(left, previous);
                } else {
                    right = Math.min(right, previous);
                }
            }
            total += (long) right - left;
        }
        if (performed.size() != cuts.length || total != plan.cost()) {
            throw new AssertionError("cut order and cost disagree");
        }
    }

    private static void verify() {
        int[] options = {1, 2, 4};
        int matrixCases = 0;
        for (int n = 1; n <= 5; n++) {
            int combinations = 1;
            for (int i = 0; i <= n; i++) {
                combinations *= options.length;
            }
            for (int code = 0; code < combinations; code++) {
                int[] dims = new int[n + 1];
                int rest = code;
                for (int i = 0; i <= n; i++) {
                    dims[i] = options[rest % options.length];
                    rest /= options.length;
                }
                int[] original = dims.clone();
                MatrixPlan actual = matrixChain(dims);
                long expected = bruteMatrix(dims, 0, n - 1);
                if (actual.cost() != expected
                        || !Arrays.equals(original, dims)) {
                    throw new AssertionError("matrix mismatch "
                            + Arrays.toString(dims));
                }
                matrixCases++;
            }
        }

        int stickCases = 0;
        for (int length = 1; length <= 7; length++) {
            int choices = 1 << (length - 1);
            for (int mask = 0; mask < choices; mask++) {
                int count = Integer.bitCount(mask);
                int[] cuts = new int[count];
                int at = 0;
                for (int c = length - 1; c >= 1; c--) {
                    if ((mask & (1 << (c - 1))) != 0) {
                        cuts[at++] = c;
                    }
                }
                int[] original = cuts.clone();
                CutPlan actual = minCostToCut(length, cuts);
                long expected = bruteCutOrders(length, cuts);
                validateCutOrder(length, cuts, actual);
                if (actual.cost() != expected
                        || !Arrays.equals(original, cuts)) {
                    throw new AssertionError("cut mismatch");
                }
                stickCases++;
            }
        }

        try {
            matrixChain(new int[] {
                Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MAX_VALUE
            });
            throw new AssertionError("expected arithmetic overflow");
        } catch (ArithmeticException expected) {
            // Math.multiplyExact must reject an unrepresentable product.
        }
        try {
            minCostToCut(7, new int[] {3, 3});
            throw new AssertionError("expected duplicate-cut rejection");
        } catch (IllegalArgumentException expected) {
            // Duplicate cuts are outside the input contract.
        }

        System.out.println("Verified " + matrixCases
                + " matrix chains: PASS");
        System.out.println("Verified " + stickCases
                + " stick-cut instances: PASS");
        System.out.println("Boundary and overflow checks: PASS");
    }

    public static void main(String[] args) {
        MatrixPlan matrices = matrixChain(new int[] {10, 30, 5, 60});
        System.out.println("Matrix minimum cost: " + matrices.cost());
        System.out.println("Matrix order: " + matrices.parentheses());
        MatrixPlan single = matrixChain(new int[] {7, 11});
        System.out.println("Single matrix: " + single.parentheses()
                + ", cost=" + single.cost());

        CutPlan stick = minCostToCut(7, new int[] {5, 1, 4, 3});
        System.out.println("Stick minimum cost: " + stick.cost());
        System.out.println("Stick cut order: "
                + Arrays.toString(stick.cutOrder()));
        System.out.println("No cuts cost: "
                + minCostToCut(5, new int[0]).cost());

        verify();
    }
}
~~~

Compile and run:

~~~bash
javac IntervalSplitDp.java
java IntervalSplitDp
~~~

Expected output:

~~~text
Matrix minimum cost: 4500
Matrix order: ((A1 x A2) x A3)
Single matrix: A1, cost=0
Stick minimum cost: 16
Stick cut order: [3, 1, 5, 4]
No cuts cost: 0
Verified 1089 matrix chains: PASS
Verified 127 stick-cut instances: PASS
Boundary and overflow checks: PASS
~~~

The `Matrix order` line shows the optimal parenthesization; the `Stick cut order` line shows one cut sequence reconstructed from each segment's chosen `k`. When problems have multiple tied optimal solutions, the expression or order returned may differ while remaining equally valid.

## 22. Testing Against Independent Reference Solvers

**MCM:** the test suite generates all `dims` sequences of length `n+1` for `n=1..5` matrices with each dimension in `{1,2,4}`. Total cases:

~~~text
3^2 + 3^3 + 3^4 + 3^5 + 3^6
= 9 + 27 + 81 + 243 + 729
= 1089 matrix chains.
~~~

`bruteMatrix` uses **unmemoized** recursion testing every split per interval, exhaustively evaluating all valid parenthesization trees (recomputing overlapping branches). It uses the same mathematical cost model without reading the DP table. The suite compares `bruteMatrix` against `matrixChain` and verifies the input `dims` array is untouched.

**Stick cutting:** for each `L=1..7`, the test suite enumerates every subset of interior integer coordinates. A stick of length `L` has `L−1` interior markers, giving:

~~~text
2^0 + 2^1 + 2^2 + 2^3 + 2^4 + 2^5 + 2^6
= 1 + 2 + 4 + 8 + 16 + 32 + 64
= 127 test instances.
~~~

Oracle `bruteCutOrders` **enumerates all cut permutations** via backtracking: at each step pick an unused cut, locate the current segment boundaries from cuts already performed, add segment cost, and recurse on remaining cuts. This tests a completely independent execution model from the DP table.

Beyond cost comparison, `validateCutOrder` simulates **the exact returned cut order**, verifying every cut appears once and simulated total cost matches the reported value. Tests also confirm `cuts` is never mutated. Edge cases include no cuts, single matrix, unsorted input cuts, and rejection of duplicate cuts.

**Arithmetic check:** multiplying `Integer.MAX_VALUE` three times overflows `long` and is rejected by `Math.multiplyExact`. This verifies the program does not silently wrap to wrong answers on overflow, rather than computing arbitrary-precision optima.

Exhaustive checks grow rapidly with `n` or `m` (parenthesizations grow as Catalan numbers; cut permutations grow as `m!`), so use them only for **small inputs**. Passing brute-force tests complements, rather than replaces, the induction and optimal-substructure proofs above.

## 23. Common Mistakes and Edge Cases

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Mixing `[l,r]` and `[l,r)` | Off-by-one bugs, dropped elements | Document exact interval definition |
| MCM trying `k=r` | Subinterval not smaller than parent or out-of-range | Use `l≤k<r` |
| Stick cutting trying `k=l` or `k=r` | Splits at boundary, makes no interior cut | Use `l<k<r` |
| Mixing first vs. last `k` | Reconstructs wrong cut order | MCM `k` is last multiplication; stick `k` is first cut |
| Forgetting base cases | Infinity propagates through table | `dp[l][l]=0` or `dp[l][l+1]=0` per problem |
| Wrong evaluation order | Reads uncomputed states | Iterate by increasing length or boundary span |
| Using wrong segment cost | Solves a different problem | Derive combine formula from specification |
| Heuristically splitting at midpoint | Can miss optimal solutions | Test all `k` unless stronger theorem holds |
| Not storing `choice` | Have cost but cannot build structure | Save `k` whenever updating best |
| Using marker indices instead of coordinates | Wrong stick-cutting cost | Use `position[r]−position[l]` |
| Not sorting cut coordinates | Subsegments lose coordinate order | Clone, sort, and validate |
| Allowing duplicate/out-of-bounds cuts | Invalidates specification | Reject `0`, `L`, duplicates, out-of-range |
| Computing MCM in `int` | Costs overflow silently | Use `long` with overflow checks |
| Claiming O(n²) because table has n² cells | Forgot loop over `k` | Count total split candidates, usually O(n³) |
| Taking max instead of min | Optimizes wrong objective | Match min/max and initial sentinel |
| Checking cost only, not structure | Might emit invalid expression or order | Reconstruct and simulate solution |
| Ignoring `n=1` or `m=0` | Bad loop bounds or wrong result | Handle base cases and initialization cleanly |

Some bugs surface even on tiny inputs:

- Two matrices: only one `k`, making multiplication formula errors easy to spot.
- Three matrices: two `k` values, enough to expose wrong combination costs.
- Stick with no cuts: answer 0; never read an uninitialized `choice`.
- Stick with one cut: cost must equal `L`, since the first cut spans the whole stick.
- Stick with duplicate cuts: outside this example's contract; reject rather than double-counting.

## 24. Designing Interval DP for a New Problem

Before coding:

1. **Write the spec:** what structure is being chosen, min or max, value only or solution reconstruction too?
2. **Define the interval:** `[l,r]`, `[l,r)`, or normalized boundary pairs. Are `l` and `r` element indices or coordinate markers?
3. **State the meaning of `dp[l][r]`:** what exact unit of work inside that interval does it optimize?
4. **Identify the decision:** is `k` the final merge, first cut, subtree root, or partition point?
5. **Determine the subproblems after `k`:** `[l,k], [k+1,r]` or `[l,k], [k,r]` by boundary markers? Are they truly independent?
6. **Derive decision cost:** where does `combineCost` come from, and does it depend on internal details of the children?
7. **Specify base cases:** what is the cost/value of the smallest interval; is an empty input allowed?
8. **Verify progress:** every child must be strictly smaller than the parent so recursion terminates and bottom-up length order works.
9. **Prove correctness:** every valid solution decomposes at some `k`, and combining optimal child solutions with `k` yields a valid solution.
10. **Analyze complexity:** count intervals, total splits, per-candidate cost, preprocessing, and space.
11. **Design reconstruction:** if structure is needed, save `choice` and reconstruct in an order matching `k`'s semantics.
12. **Build an oracle:** brute-force structures/permutations on small inputs, compare costs, simulate solutions, and test boundary inputs.
13. **Optimize only after correctness:** if reducing O(n³), prove the required monotonicity or inequality conditions.

This checklist separates problems with **genuine optimal substructure** from problems that merely look like DP because they have `l, r` and nested loops.

## 25. Practice Exercises

**Exercise 1 — Four-matrix MCM:** given `dims=[40,20,30,10,30]`, fill `dp` for lengths `1..4`, record `split` for each interval, and build the optimal parenthesization. Compare against multiplying strictly left-to-right. Pay attention to the dimension formula for both groups at each `k`.

**Exercise 2 — Counting splits:** for `n=5` matrices, list every interval of length 2, 3, 4, 5 and the number of `k` choices per interval. Verify the total candidates equal `(n³−n)/6`; distinguish the O(n²) state count from the O(n³) candidate evaluations.

**Exercise 3 — Stick cutting:** given `L=9` and cuts `[2,4,6,7]`, build `position`, `dp`, and `choice`. Evaluate at least two `k` values for `[0,L]` and explain why cutting near the middle is not always optimal when cuts are unevenly spaced.

**Exercise 4 — Changing cut cost:** suppose cutting a segment of length `x` costs `x²` instead of `x`. Update `combineCost` and analyze whether the DP proof still holds. If `x²` can be large for large `x`, how should overflow be handled?

**Exercise 5 — Counting optimal structures:** extend MCM to count how many parenthesizations achieve the minimum cost alongside `cost`. When two `k` values tie in cost, how should child counts be combined? Distinguish **number of multiplication trees** from **a single representative string**.

**Exercise 6 — Comparing top-down and bottom-up:** implement MCM with memoization testing all `k`, and compare against the length-ordered table. Count states actually evaluated and recursion depth; explain why call-stack space must be accounted for separately.

**Exercise 7 — Model analysis:** consider merging files where merging two groups costs the sum of their sizes. Check whether the problem allows **reordering files** or requires preserving the original order; if free reordering is allowed, an interval DP over the initial order imposes an unintended restriction.

**Self-check questions:** Why does MCM pick the final multiplication while stick cutting picks the first cut? Why does stick cutting's `dp[l][r]` index *boundary markers* rather than element indices? Why does an O(n²) table not imply O(n²) time? When must extra parameters beyond `l, r` be added to keep subproblems independent after choosing `k`?

**Conclusion:** interval DP works best when each choice `k` **splits the parent problem into smaller, independent subproblems**, and the merge/split cost is accurately determined by the specification. Follow the sequence: **meaning of `dp[l][r]` → base cases → `k` range → combine formula → length order → reconstruction**. Formulas are only notation; proving optimal substructure and reconstructing valid solutions are what make the algorithm sound.
