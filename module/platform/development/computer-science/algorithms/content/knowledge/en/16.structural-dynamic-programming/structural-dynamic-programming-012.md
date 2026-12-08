# Path Reconstruction When a Transition Combines Multiple Subproblems

## 1. Core Idea: Answers Built from Multiple Branches

In **structural dynamic programming**, a larger state is often constructed by **combining results from two or more subproblems**. If a problem asks only for the optimal value, the DP table alone may suffice. Yet when the **actual solution structure** is required (trees, parenthesizations, partitions, vertex subsets per subtree), we must **record the merge decisions** and reconstruct **all contributing child branches**.

Examples:
- Matrix chain multiplication: choose `k` splitting the chain into **left interval `[i,k]` and right interval `[k+1,j]`**, then combine both optimal groupings with parentheses.
- Optimal binary search tree: pick a root key, then reconstruct both **left and right subtrees**.
- Budgeted tree DP: allocate budget across **multiple child subtrees**, then reconstruct decisions inside each child subtree.
- Interval DP: a step selects a split point or middle root, and both remaining segments participate in the solution.

This differs fundamentally from reconstructing a **single predecessor** along a linear path or single-parent chain. Following one branch cannot build the whole parent structure when the parent's transition genuinely depends on multiple children.

**Rule to remember:** whenever a transition combines results from multiple child states, reconstruction must identify the **chosen optimal decision** and recursively reconstruct **all of those child states**, without skipping or duplicating any branch.

## 2. General Model for DP with Multi-Child Merges

Suppose state `s` has valid decisions `d`. Choosing `d` decomposes the problem into child states \(s_1,s_2,\ldots,s_t\). When minimizing total cost, the recurrence takes the form:

\[
DP[s]=\min_{d\in Decisions(s)}
\left(localCost(s,d)+\sum_{r=1}^{t}DP[s_r]\right).
\]

For maximization, replace `min` with `max`. For counting or other aggregation operators, combination need not be addition; thus the formula above is a **common pattern**, not universal for all structural DPs.

To reconstruct a solution, store **`decision[s]`** as a choice `d` achieving the optimum for `DP[s]`. That decision must provide enough information to determine:
1. Which child states are used.
2. Parameters passed to each child (index ranges, allocated budgets, parent–child flags).
3. How child solutions combine into the solution at `s`.

General pseudocode:

~~~text
reconstruct(state):
    if state is a base case:
        return baseSolution(state)

    decision = chosenDecision[state]
    children = childrenOf(state, decision)

    pieces = []
    for child in children:
        pieces.add(reconstruct(child))

    return combine(state, decision, pieces)
~~~

Here **`children` can contain two, three, or more states**, not just a single predecessor. Correct recursion requires base cases and ensuring every child state is **strictly smaller than the parent** or dependencies are acyclic.

**Limitation of summing child solutions:** once `d` is fixed, the child subproblems must be genuinely independent regarding remaining interactions. If they share resources or interact across boundaries, any shared constraint must be captured inside the state/decision. You cannot blindly sum isolated subproblem optima and assume the combined solution stays valid.

## 3. Worked Problem: Optimal Parenthesization for Matrix Chain Multiplication

### 3.1. Problem Statement

Given `n` matrices \(A_1,A_2,\ldots,A_n\) to multiply in their **given order**. Matrix \(A_i\) has dimensions \(p_{i-1}\times p_i\). Associativity allows changing **parenthesization**:

\[
(A_1A_2)A_3=A_1(A_2A_3),
\]

without reordering matrices. Parenthesization strongly affects total scalar multiplications.

Under standard matrix multiplication, multiplying an `a×b` matrix by a `b×c` matrix takes **`a·b·c` scalar multiplications**. Find a parenthesization with **minimum total cost**; actually multiplying matrix entries is not required.

Example:

| Matrix | Dimensions |
|---|---|
| A1 | 10 × 30 |
| A2 | 30 × 5 |
| A3 | 5 × 60 |

- Grouping \((A_1A_2)A_3\): `A1×A2` takes `10·30·5=1,500`; multiplying that `10×5` product by `A3` takes `10·5·60=3,000`; total **4,500**.
- Grouping \(A_1(A_2A_3)\): `A2×A3` takes `30·5·60=9,000`; multiplying `A1` by that `30×60` product takes `10·30·60=18,000`; total **27,000**.

Both yield the same `10×60` mathematical product, yet operation counts differ drastically. Returning only `4,500` solves just the **optimal value**; planning the execution requires returning the **parenthesization tree**.

### 3.2. Indexing Convention and State

Using **0-based indexing in DP**:
- Dimension array `dimensions`/`p` has `n+1` positive integers `p[0],...,p[n]`.
- `A1` has size `p[0]×p[1]`, `A2` is `p[1]×p[2]`, and so on.
- State `[i,j]`, with \(0\le i\le j<n\), represents the subchain **`A(i+1) ... A(j+1)`**.
- The product of `[i,j]` always has size \(p[i]\times p[j+1]\), regardless of internal parenthesization.

Define:

\[
cost[i][j]=\text{minimum scalar multiplications to compute the product of }[i,j].
\]

When `i=j`, there is a single matrix requiring no multiplication:

\[
cost[i][i]=0.
\]

### 3.3. Choosing Split `k` and Combining Both Sides

For `i<j`, every parenthesization of `[i,j]` has a **final multiplication** splitting at some index `k`:

\[
i\le k<j.
\]

The two intermediate products multiplied at the end are:
- **Left:** interval `[i,k]`, dimensions \(p[i]\times p[k+1]\).
- **Right:** interval `[k+1,j]`, dimensions \(p[k+1]\times p[j+1]\).

The final multiplication costs \(p[i]\cdot p[k+1]\cdot p[j+1]\). Since both subintervals must be computed, choosing `k` costs:

\[
candidate(i,k,j)=cost[i][k]+cost[k+1][j]
+p[i]p[k+1]p[j+1].
\]

Taking the minimum over all splits:

\[
\boxed{
cost[i][j]=\min_{i\le k<j}
\left(cost[i][k]+cost[k+1][j]+p[i]p[k+1]p[j+1]\right).
}
\]

**Never take only the min of the two children.** `k` does not discard one branch in favor of the other: it requires solving **both branches**, plus adding the final merge cost.

### 3.4. Storing Decision `split[i][j]`

While computing `cost[i][j]`, record:

\[
split[i][j]=k^*
\]

where `k^*` achieves the minimum cost. At leaves `i=j`, `split[i][i]` is never read.

If multiple `k` tie in cost, pick one via an explicit tie-breaking policy. Scanning **`k` ascending and updating only on strict decrease** keeps the **smallest `k`** on ties. Storing one decision per state suffices to reconstruct **one** optimal parenthesization.

**Meaning of `split`:** `split[i][j]` is the **boundary between two matrix groups**, not an excluded matrix index. After choosing `k`, every matrix in `[i,j]` still participates.

## 4. Proof of Correctness for Recurrence and Stored Decisions

Proof by induction on interval length `L=j−i+1`.

**Base case `L=1`:** a single matrix needs no matrix multiplication, so `cost[i][i]=0` is exact.

**Hypothesis:** all intervals shorter than `L` have exact minimum costs.

**Inductive step:** consider any parenthesization of `A(i+1)...A(j+1)`. Its final multiplication splits the chain into contiguous intervals `[i,k]` and `[k+1,j]` for some valid `k`.

If the left subtree is not optimal for `[i,k]`, replacing it with an optimal grouping for `[i,k]` **leaves the left product dimensions unchanged** because matrix order and membership stay fixed, keeping the final multiplication valid while strictly lowering total cost—contradicting optimality of the original tree. The same holds for the right interval.

Thus for any fixed `k`, an optimal parenthesization uses **optimal solutions for both subintervals** plus the final multiplication cost. Trying all `k` covers every possible final multiplication; taking the minimum yields `cost[i][j]` accurately.

Saving an achieving `k` in `split[i][j]` ensures reconstruction combines optimal subtrees, thereby returning **an optimal structure for the entire interval**.

**Valid substitution condition:** replacing a subinterval's solution never alters intermediate matrix dimensions. In other structural DP problems, applying a similar exchange argument requires proving any swapped child solution remains **compatible with the outside context**—a property that never holds automatically without checking state sufficiency.

## 5. Filling the Table in Dependency Order

At `[i,j]`, both `[i,k]` and `[k+1,j]` are **strictly shorter than `[i,j]`**. Therefore, compute intervals in **increasing length order**:

~~~text
for length = 2 .. n:
    for i = 0 .. n - length:
        j = i + length - 1
        best = infinity

        for k = i .. j - 1:
            candidate = cost[i][k] + cost[k + 1][j]
                      + p[i] * p[k + 1] * p[j + 1]

            if candidate is better than best:
                best = candidate
                split[i][j] = k

        cost[i][j] = best
~~~

Before the loops, set `cost[i][i]=0`. While computing an interval of length `L`, every referenced subinterval has length `< L` and is already finalized—the **invariant** preventing reads of uninitialized cells.

There are `O(n²)` intervals `(i,j)`, each testing up to `O(n)` splits `k`; table construction takes **`O(n³)` time** and `cost`/`split` take **`O(n²)` space**.

You cannot "backtrack from the last row" without `split`: first populate DP tables in dependency order, then reconstruct.

## 6. Three-Matrix Walkthrough and Tree Construction

With \(p=[10,30,5,60]\), `n=3` matrices.

Length-2 intervals:
- `cost[0][1]=10·30·5=1,500`, `split[0][1]=0`.
- `cost[1][2]=30·5·60=9,000`, `split[1][2]=1`.

Interval `[0,2]`:
- `k=0`: `cost[0][0]+cost[1][2]+10·30·60 = 0+9000+18000 = 27000`.
- `k=1`: `cost[0][1]+cost[2][2]+10·5·60 = 1500+0+3000 = 4500`.

Select `split[0][2]=1`, `cost[0][2]=4500`.

| Interval | `cost` | `split` |
|---|---:|---:|
| `[0,0], [1,1], [2,2]` | 0 | None |
| `[0,1]` | 1500 | 0 |
| `[1,2]` | 9000 | 1 |
| `[0,2]` | **4500** | **1** |

Reconstruct starting from `[0,2]`:
1. `split[0][2]=1`, spawning **two** branches: left `[0,1]` and right `[2,2]`.
2. Left branch `[0,1]` has `split=0`, splitting into `[0,0]` and `[1,1]`.
3. Leaves `[0,0]`, `[1,1]`, `[2,2]` emit `A1`, `A2`, `A3`.
4. Combine `[0,0]` and `[1,1]` into `(A1 * A2)`; then combine that with `A3`.

~~~text
[0,2], split=1
├── [0,1], split=0
│   ├── [0,0] -> A1
│   └── [1,1] -> A2
└── [2,2] -> A3

Parenthesization tree: ((A1 * A2) * A3)
Minimum cost: 4500
~~~

Reconstructing only `[0,1]` while dropping `[2,2]` omits `A3`. Reconstructing both branches in swapped order `A3 * (A1*A2)` **reorders the matrices**, violating the specification.

## 7. Binary Tree Reconstruction Algorithm

Function `build(i,j)` reconstructs **the entire product of `[i,j]`**:

~~~text
build(i, j):
    if i == j:
        return "A" + (i + 1)

    k = split[i][j]
    left  = build(i, k)
    right = build(k + 1, j)
    return "(" + left + " * " + right + ")"
~~~

Unlike single-predecessor backtracking, this invokes **both `build(i,k)` and `build(k+1,j)`**. It does not merely "follow `split` along a line"; it uses `split` to branch into **two subintervals**.

**Reconstruction invariant:** `build(i,j)` emits `A(i+1),...,A(j+1)`, each **once and in order**, with evaluated cost equal to `cost[i][j]`. Base `i=j` emits one leaf; for `i<j`, combining two contiguous disjoint halves spanning `[i,j]` preserves the invariant.

Every valid split satisfies `i≤k<j`, making both children strictly shorter than the parent so recursion terminates. The tree has `n` leaves and `n−1` internal nodes, making **`2n−1` calls to `build`**. Reconstruction visits `O(n)` tree nodes; string output size also depends on digit counts in `A1..An`. Call-stack depth matches tree height, up to `O(n)` for skewed trees.

If only one solution is needed, one `split` per interval suffices. To list **all** optimal parenthesizations, a single `split` is insufficient whenever multiple `k` tie for minimum cost.

## 8. Complete Java 17+ Program

The program below:
- Computes minimum cost and `split` tables.
- Reconstructs parenthesization via **recursion on both branches**.
- Records a **preorder trace**: parent first, then left child, then right child.
- Exercises single matrix, tied costs, and two classic sample inputs.
- Uses `Math.addExact` and `Math.multiplyExact` to catch `long` overflow.

Save as **`MultiSubproblemTraceDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class MultiSubproblemTraceDemo {
    private MultiSubproblemTraceDemo() {
    }

    public record Result(long minCost, String order, List<String> trace) {
    }

    private static void build(int i, int j, int[][] split,
                              StringBuilder order, List<String> trace) {
        if (i == j) {
            order.append("A").append(i + 1);
            trace.add("[" + i + "," + j + "] -> A" + (i + 1));
            return;
        }

        int k = split[i][j];
        trace.add("[" + i + "," + j + "] -> split " + k);

        order.append("(");
        build(i, k, split, order, trace);
        order.append(" * ");
        build(k + 1, j, split, order, trace);
        order.append(")");
    }

    public static Result optimize(int[] dimensions) {
        if (dimensions == null || dimensions.length < 2) {
            throw new IllegalArgumentException(
                    "Need dimensions for at least one matrix");
        }
        for (int x : dimensions) {
            if (x <= 0) {
                throw new IllegalArgumentException(
                        "Matrix dimensions must be positive");
            }
        }

        int n = dimensions.length - 1;
        long[][] cost = new long[n][n];
        int[][] split = new int[n][n];

        for (int length = 2; length <= n; length++) {
            for (int i = 0; i + length <= n; i++) {
                int j = i + length - 1;
                long best = Long.MAX_VALUE;
                int bestK = -1;

                for (int k = i; k < j; k++) {
                    long multiply = Math.multiplyExact(
                            Math.multiplyExact(
                                    (long) dimensions[i],
                                    (long) dimensions[k + 1]),
                            (long) dimensions[j + 1]);

                    long candidate = Math.addExact(
                            Math.addExact(cost[i][k], cost[k + 1][j]),
                            multiply);

                    // Ascending k; on ties keep smaller k.
                    if (bestK == -1 || candidate < best) {
                        best = candidate;
                        bestK = k;
                    }
                }

                cost[i][j] = best;
                split[i][j] = bestK;
            }
        }

        StringBuilder order = new StringBuilder();
        List<String> trace = new ArrayList<>();
        build(0, n - 1, split, order, trace);

        return new Result(cost[0][n - 1],
                order.toString(), List.copyOf(trace));
    }

    public static void main(String[] args) {
        int[] dimensions = {10, 30, 5, 60};
        Result first = optimize(dimensions);

        System.out.println("Input: " + Arrays.toString(dimensions));
        System.out.println("Minimum multiplications: "
                + first.minCost());
        System.out.println("Optimal order: " + first.order());
        System.out.println("Preorder trace:");
        for (String step : first.trace()) {
            System.out.println(step);
        }

        Result classic = optimize(
                new int[] {30, 35, 15, 5, 10, 20, 25});
        System.out.println("Six matrices: cost="
                + classic.minCost() + " order=" + classic.order());

        Result tie = optimize(new int[] {2, 2, 2, 2});
        System.out.println("Tie: cost=" + tie.minCost()
                + " order=" + tie.order());

        Result single = optimize(new int[] {12, 18});
        System.out.println("One matrix: cost=" + single.minCost()
                + " order=" + single.order());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 MultiSubproblemTraceDemo.java
java MultiSubproblemTraceDemo
~~~

Stdout:

~~~text
Input: [10, 30, 5, 60]
Minimum multiplications: 4500
Optimal order: ((A1 * A2) * A3)
Preorder trace:
[0,2] -> split 1
[0,1] -> split 0
[0,0] -> A1
[1,1] -> A2
[2,2] -> A3
Six matrices: cost=15125 order=((A1 * (A2 * A3)) * ((A4 * A5) * A6))
Tie: cost=16 order=(A1 * (A2 * A3))
One matrix: cost=0 order=A1
~~~

### Explaining the Output

**Three-matrix example:** `split[0][2]=1`, so both `[0,1]` and `[2,2]` are reconstructed. Result is `((A1 * A2) * A3)` with cost **4500**.

**Six-matrix example:** `dimensions=[30,35,15,5,10,20,25]` describes six matrices with optimal cost **15125** and parenthesization `((A1 * (A2 * A3)) * ((A4 * A5) * A6))`.

**Tie:** `dimensions=[2,2,2,2]` defines three `2×2` matrices; both groupings cost 16. Because ascending `k` keeps the first choice on ties, `k=0` is picked at the root, outputting `(A1 * (A2 * A3))`.

**One matrix:** `dimensions=[12,18]` represents a single matrix `A1`, requiring no multiplication (`minCost=0`, `order=A1`).

**Limits and safety:**
- Rejects `null`, arrays with fewer than two dimensions, or non-positive dimensions.
- **Does not multiply actual matrices**, only computes the optimal plan and scalar multiplication count.
- `Math.multiplyExact` and `Math.addExact` catch `long` overflow instead of returning negative/wrong costs; on huge inputs, an overflowing non-optimal **candidate** can fail even when another plan fits in `long`, so huge ranges require `BigInteger` or tighter input bounds.
- `n×n` tables can exhaust RAM if `n` is huge. `StringBuilder` avoids repeated intermediate string copies during tree output.
- Intervals `[i,j]` and splits `k` in `trace` are **0-based**, while printed labels `A1,...,An` are **1-based**.

## 9. Reconstructing Tree DP with More Than Two Children

Matrix chain multiplication has two children per internal node. In **tree DP**, a node `u` can have any number of children \(c_1,c_2,\ldots,c_d\), and `u`'s solution combines **all relevant child subtrees**.

Simple example: root `R` has two subtrees `X, Y` and budget `B=2` to divide between them. Once `R`'s own choice is fixed, the subtrees are independent. Suppose the best reward for **at most `b`** budget units is:

| Max budget `b` | `X` | `Y` |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 6 | 5 |
| 2 | 7 | 9 |

To spend total budget 2:
- Allocate `X=0, Y=2` → `0+9=9`.
- Allocate `X=1, Y=1` → `6+5=`**11**.
- Allocate `X=2, Y=0` → `7+0=7`.

Best total is **11**, with allocation \((b_X,b_Y)=(1,1)\). Reconstruction at `R` must:
1. Read allocation `X=1, Y=1`.
2. Reconstruct **`X` with budget 1**.
3. Reconstruct **`Y` with budget 1**.
4. Combine both into `R`'s solution.

**Mistake 1:** giving full `B=2` to **every** child, exceeding total budget 2.

**Mistake 2:** reconstructing `X=1` and forgetting `Y=1`, losing half the solution.

### Merging Children Sequentially and Saving Intermediate Decisions

With `d` children, merge one child at a time via prefix DP:

\[
merge[t][b]=\text{maximum reward using the first }t\text{ children with total budget at most }b.
\]

Base `merge[0][b]=0`. For the `t`-th child (1-based):

\[
merge[t][b]=\max_{0\le x\le b}
\left(merge[t-1][b-x]+child_t[x]\right).
\]

At step `t`, **`x`** is the budget allocated to child `t`. Whenever updating `merge[t][b]`, record:

\[
allocation[t][b]=x^*
\]

as an optimal allocation choice.

Reconstruction after merging all `d` children:

~~~text
remaining = B
for t = d down to 1:
    x = allocation[t][remaining]
    reconstruct(child[t], x)
    remaining = remaining - x
~~~

If children must be emitted in `1..d` order, collect pieces and reverse or sort by child index; the returned pieces must be complete and consistent.

**Why store `allocation` for every step `t`?** Knowing `merge[d][B]` and `allocation[d][B]` reveals only the budget of the **last child**. We still need the split of remaining budget across the first `d−1` children, requiring `merge[d−1][remaining]`, and so on back to `merge[1]`.

Trying `x=0..b` per child takes `O(B²)` per merge; across `n` tree nodes, a coarse upper bound is `O(nB²)` time. Space depends on intermediate tables and saved decisions, commonly `O(nB)` when one table is stored per edge merge.

### When Parent Choices Affect Children

Not all subtrees are independent upfront. For example: "a child may be chosen only if its parent is chosen" or "no two adjacent vertices may both be chosen". Child DP states must then explicitly index the **parent's state** or boundary condition.

Reconstruction must pass down the exact child state used in the winning transition, not solely the budget. Combining locally optimal child solutions from **incompatible parent states** produces invalid solutions.

## 10. Store Decisions or Recompute Them?

**Saving decisions during DP computation** is straightforward:
- Update the optimal value.
- Simultaneously save **`k`, subtree root, budget split, or child state choices** yielding that value.
- Reconstruction simply reads saved choices and recurses into the corresponding child states.

For matrix-chain multiplication, `split` adds `O(n²)` entries; reconstruction visits `O(n)` nodes/leaves (excluding text generation).

**Recomputing without saving decisions:** given the `cost` table and inputs, you can re-test every `k` at `[i,j]` to find one matching `cost[i][j]`. That remains correct under the exact same recurrence, yet adds runtime: `n−1` internal nodes are reconstructed, each scanning up to `O(n)` splits, adding **`O(n²)`** extra checks in the worst case.

Never recompute by picking merely the cheaper left half or cheaper right half. Always compare **the sum of both halves plus the merge cost**.

### When Multiple Decisions Tie for Optimal

If only **one optimal solution** is needed, saving one winning decision suffices. If **all optimal solutions** are requested, you must collect all tied optimal decisions and take the Cartesian product of compatible reconstructions from child states.

The number of optimal structures can explode combinatorially as each split multiplies combinations across both sides. Hence **enumerating all optimal solutions** is no longer bounded by DP table time; it scales at least with output size.

Tie-breaking rules such as smallest `k` make output deterministic. If a problem demands an optimum minimized under a secondary criterion, prove the tie-breaker actually achieves that secondary criterion rather than assuming smallest `k` gives the shortest or most balanced expression.

## 11. Proof That Reconstruction Returns a Valid Optimal Solution

Correctness of DP values and correctness of **reconstructed structures** are two separate claims.

**Base case:** at a leaf state, `reconstruct` returns the exact base structure, e.g., `A(i+1)` with cost 0.

**Inductive hypothesis:** `reconstruct` on every strictly smaller child state returns a valid solution achieving that child's exact DP value.

**Inductive step:** at parent state `s`, `decision[s]` was an optimal decision recorded when computing `DP[s]`, identifying children \(s_1,\ldots,s_t\). By hypothesis, each child reconstructs accurately. By compatibility and combine rules fixed by `decision[s]`, `combine` produces a valid parent solution whose cost equals the winning expression for `DP[s]`. Because `decision[s]` was optimal, the reconstructed parent solution is optimal too.

For matrix-chain multiplication, merging two **disjoint, contiguous** intervals ensures each matrix appears once in order. For budgeted tree DP, allocated child budgets sum **at most `B`**, and each child reconstructs under its exact allocated budget.

**Termination:** every child must be strictly smaller than its parent in interval length or tree depth. If a recorded decision ever points back to the same state without progress, reconstruction loops infinitely—a bug in recurrence or decision recording.

## 12. Thorough Testing: Both Values and Structures

For matrix chain multiplication, verify:
- `dimensions` has length `n+1`, all entries positive.
- Each `A1..An` appears **exactly once**, in increasing index order left to right.
- Every merge combines two contiguous matrix subintervals.
- Total internal nodes equal `n−1`.
- Summing costs across internal nodes equals `cost[0][n−1]`.
- Optimal `cost` matches brute force (enumerating all parenthesizations) for small `n`.
- For `n=3` example, both costs 4500 and 27000 are evaluated properly, with min 4500.
- For classic 6-matrix chain, optimal cost is 15125.
- For three `2×2` matrices, both groupings cost 16 and tie-breaking returns the expected one.
- For `n=1`, zero multiplications, `cost=0`, single leaf `A1`.

For budgeted tree DP, also verify:
- Child budgets sum to at most the parent's budget.
- Every child reconstructs under the matching parent–child state/condition.
- No child subtree is dropped or reused multiple times illegally.
- Summed rewards/costs of the reconstructed tree match the parent DP value.

**Small randomized tests:** generate random small dimension arrays and compare DP against exhaustive parenthesizations, verifying both cost and reconstructed tree structure. Limit brute force to small `n` since parenthesization counts grow rapidly.

## 13. Common Mistakes

1. **Reconstructing only one branch:** when a decision splits into `[i,k]` and `[k+1,j]`, reconstruct **both**.
2. **Saving `cost` without saving decisions:** if structure is needed, save `split` or enough data to recompute `k`.
3. **Treating `k` as a deleted element:** `k` is a split boundary; do not omit matrix `A(k+1)` or `A(k+2)`.
4. **Wrong dimension formula:** with 0-based indexing, matrix-chain merge cost is `p[i]·p[k+1]·p[j+1]`.
5. **Allowing `k=j` or `k<i`:** produces empty intervals or zero progress; reconstruction can fail.
6. **Swapping left and right:** matrix multiplication is generally non-commutative; change parentheses only, never matrix order.
7. **Desynchronized `split` and `cost`:** update `split` at the exact moment `best` updates.
8. **Reading `split[i][i]` at a leaf:** a single-matrix state has no split point.
9. **Confusing uninitialized sentinel with valid decision:** `k=0` is valid; use a distinct unselected sentinel like `-1` and proper base checks.
10. **Passing full budget `B` to each child:** exceeds `B` by ignoring saved per-child allocations.
11. **Forgetting intermediate merge decisions for multi-child nodes:** knowing only the last child's allocation does not reveal how remaining budget split among earlier children.
12. **Omitting parent–child constraints from state:** independent child optima may fail to combine legally.
13. **Assuming reconstruction recursion depth is always `O(log n)`:** skewed trees have depth `O(n)`.
14. **Conflating DP table time with reconstruction time:** matrix-chain DP takes `O(n³)` while tree reconstruction visits `O(n)` nodes.
15. **Trying to enumerate all optimal solutions from one `split` value:** one saved choice defines only one optimal tree.
16. **Ignoring overflow:** costs can overflow `int` and `long`; enforce bounds or use wide numeric types.
17. **Applying a different objective during reconstruction:** follow the exact decision achieving the recorded `cost`, or prove the alternative decision ties optimally.
18. **Never validating reconstructed structure:** a right scalar cost alone does not prove the printed expression or allocation is valid.

## 14. Self-Check Questions

**Question 1.** Why does matrix-chain reconstruction differ from single-predecessor backtracking in LCS?

**Answer:** A split `k` creates **two** subproblems `[i,k]` and `[k+1,j]`. The parent's solution combines **both** child solutions plus the merge; following only one predecessor omits the other half.

**Question 2.** For `p=[10,30,5,60]`, what are the optimal parenthesization and cost?

**Answer:** `((A1*A2)*A3)`, cost `1500+3000=4500`. The alternative `A1*(A2*A3)` costs `9000+18000=27000`.

**Question 3.** What does `split[0][2]=1` mean?

**Answer:** At the final multiplication, combine the product of `[0,1]` with `[2,2]`, i.e., `(A1*A2)` with `A3`. It does not remove any matrix.

**Question 4.** Why fill the table in increasing interval length?

**Answer:** Every `cost[i][j]` reads costs of strictly shorter subintervals. Length order guarantees those values are already computed.

**Question 5.** When two `k` values tie for optimal cost, is storing a single `k` sufficient?

**Answer:** Sufficient to reconstruct **one** optimal tree. Not sufficient to list all optimal trees; that requires tracking or finding all tied optimal choices.

**Question 6.** Given `X=[0,6,7]`, `Y=[0,5,9]`, and `B=2`, how should budget be split?

**Answer:** Give 1 unit to `X` and 1 unit to `Y`, earning `6+5=`**11**, beating `0:2` (9) and `2:0` (7). Reconstruction recurses into both subtrees with budget 1 each.

**Question 7.** Why must `allocation[t][b]` usually be saved across steps `t`?

**Answer:** After knowing the `t`-th child takes `x`, we still must reconstruct how `b−x` was split among the first `t−1` children. Without saving or recomputing intermediate choices, the remaining split is lost.

**Question 8.** How much time and space does matrix-chain DP take for `n` matrices?

**Answer:** `O(n³)` time and `O(n²)` space for `cost`/`split`. Reconstruction visits `O(n)` nodes/leaves, plus output string construction time.

**Question 9.** When can two independently optimal child solutions NOT simply be combined?

**Answer:** Whenever the two children interact via shared resources or constraints not captured in the state. Interaction state must be modeled explicitly and combination validity proven.

**Takeaway:** When a DP transition **combines multiple subproblems**, the optimal value is only half the answer. You must record **optimal decisions**, **reconstruct every contributing child state**, and **combine them respecting structure, order, and constraints** to recover a complete solution.
