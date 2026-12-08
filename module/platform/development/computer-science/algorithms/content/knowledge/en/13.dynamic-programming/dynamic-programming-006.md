# Choosing Evaluation Order by Dependency Graph

**Dynamic programming (DP)** is not just writing a recurrence and dropping it into a loop. Each state typically requires the results of **other states**. Computing a new state before the data it depends on is ready can make the program read default values, mix old and new array layers, or return wrong results even when the recurrence itself is completely correct.

**Choosing evaluation order by dependency graph** means finding a processing order such that **every state needed by a state has already been computed before that state**. You can picture states forming a **directed dependency graph**: each edge points from a state being used to a state that uses it. If this graph is acyclic, a **topological order** enables accurate bottom-up evaluation.

This lesson progresses from identifying dependency edges, base states, and loop choices to key examples: 1D DP, grid paths, 0/1 knapsack with capacity scan direction, DP on a DAG, interval DP, and subset DP. The core takeaway is **ordering by data dependencies, not by gut feeling about index numbering**.

## 1. States, Recurrences, and Dependency Relations

A DP model typically consists of:

1. **State:** denoted \(dp[s]\), holding the answer to a subproblem identified by \(s\).
2. **Base states:** values known directly without depending on unsolved subproblems.
3. **State transition:** formula combining smaller or already-solved states to compute a new state.
4. **Evaluation order:** ensures every right-hand-side value is already accurate before computing the left-hand side.
5. **Output:** one or more states read after completion.

In general form:

\[
dp[s]=G_s\bigl(dp[p_1],dp[p_2],\ldots,dp[p_t],input\bigr).
\]

We call \(p_1,\ldots,p_t\) the **dependencies** (predecessors) of \(s\). Whenever an edge \(p\to s\) exists, the evaluation order must place \(p\) **before** \(s\).

Fibonacci example:

\[
F(0)=0,\quad F(1)=1,\quad F(i)=F(i-1)+F(i-2)\quad (i\ge2).
\]

To compute \(F(5)\), \(F(3)\) and \(F(4)\) must already be right; to compute \(F(4)\), \(F(2)\) and \(F(3)\) are needed. A simple order is:

~~~text
F[0], F[1], F[2], F[3], F[4], F[5]
~~~

Iterating \(i\) upward from `2` to `n` respects the dependency relation. Iterating \(i\) **downward from `n` to `2`** on an uncomputed array is wrong: values on the right-hand side do not yet exist.

**Dependencies dictate order**, not variable names or which state has a "larger index." With \(dp[i]=dp[i+1]+cost[i]\), dependencies point from larger indices to smaller ones, so **decreasing `i`** is the right traversal.

## 2. Dependency Graphs and Topological Order

Create one vertex per DP state and add a directed edge:

\[
u\rightarrow v
\]

whenever computing \(dp[v]\) requires \(dp[u]\).

If the dependency graph is a **DAG** (*directed acyclic graph*), there is always at least one topological order: a vertex ordering where **every edge \(u\to v\) places `u` before `v`**.

Example dependency graph for Fibonacci states `F[0]` through `F[4]`:

~~~text
F[0] -> F[2]
F[1] -> F[2], F[3]
F[2] -> F[3], F[4]
F[3] -> F[4]
~~~

One valid topological order is `F[0], F[1], F[2], F[3], F[4]`. In other graphs, multiple valid orders may exist; states with **no dependency between them** can be reordered.

A very practical rule of thumb:

> Before writing a loop, ask: **To compute this cell, which exact cells must already be accurate?** Then choose a traversal direction that ensures all of them are ready.

Topological order need not be computed by an explicit graph algorithm. For index, grid, or interval DP, it is usually **encoded directly in the loop order**. Only when dependencies are irregular or supplied as an edge list is a general topological sort needed.

### Quick Reference Table: Recurrence to Evaluation Order

| Recurrence | States Needed Earlier | Usually Appropriate Order |
|---|---|---|
| \(dp[i]\leftarrow dp[i-1],dp[i-2]\) | Smaller indices | `i` **increasing** |
| \(dp[i]\leftarrow dp[i+1]\) | Larger indices | `i` **decreasing** |
| \(dp[i][j]\leftarrow dp[i-1][j],dp[i][j-1]\) | Cell above and cell to the left | Rows increasing, columns increasing |
| \(dp[l][r]\leftarrow dp[l][m],dp[m+1][r]\) | Shorter sub-intervals | **Interval length increasing** |
| \(dp[mask]\leftarrow dp[mask\setminus\{b\}]\) | Proper subsets | Popcount or integer `mask` increasing, under suitable indexing |
| \(dp[v]\leftarrow dp[u]\) for DAG edges \(u\to v\) | Predecessor vertices | **Topological order** |
| Space-compressed 0/1 knapsack | Layer of the **previous item** | Capacity **decreasing** per item |

This table is a guide. For any specific problem, you must **prove the loop-order invariant**, especially when updating **in-place** across shared arrays.

## 3. Choosing Bottom-Up Order: Starting from Base Cases

In **bottom-up DP**, we compute from directly known states toward the output state.

Design steps:

1. **Define `dp[s]`:** explain clearly what result it represents.
2. **List dependent states:** read the recurrence and identify every state on the right-hand side.
3. **Set base cases:** any state not derived from smaller states must be initialized explicitly.
4. **Pick an order honoring dependencies:** increasing/decreasing `i`, index sum, interval length, bit count, or topological sort.
5. **Prove via loop invariant:** before computing `s`, every required `dp[p]` is already right.
6. **Read the result:** once all needed states are processed.

Example 1D maximum-sum subarray recurrence:

\[
dp[0]=a[0],\qquad dp[i]=\max(a[i],dp[i-1]+a[i]).
\]

State `dp[i]` needs only `dp[i-1]`, so iterating \(i=1,\ldots,n-1\) is valid. To save memory, `dp[i-1]` can be replaced by a `previous` variable because once `i` is processed, older states beyond `i+1` never read it.

However, not every DP compresses easily: if a recurrence depends on many older states that cannot be reconstructed, discarding them breaks later computations.

## 4. Grid Example: Row and Column Order

Given an integer grid \(cost[i][j]\). Starting at top-left `(0,0)`, move only **down** or **right** to reach bottom-right. Compute the minimum total cost, including both start and end cells.

Define:

\[
dp[i][j]=\text{minimum total cost to reach cell }(i,j).
\]

Base case:

\[
dp[0][0]=cost[0][0].
\]

For cells not in the first row or column:

\[
dp[i][j]=cost[i][j]+\min(dp[i-1][j],dp[i][j-1]).
\]

In row 0, we can arrive only from the left; in column 0, only from above.

**Two dependency edges enter the current cell from above and left.** A valid order is:

~~~text
for i = 0 .. rows-1:
    for j = 0 .. cols-1:
        compute dp[i][j] from already-processed top and left cells
~~~

Consider the grid:

~~~text
cost =  1  3  1
        1  5  1
        4  2  1
~~~

The accurate DP table is:

| Row \ Col | 0 | 1 | 2 |
|---|---:|---:|---:|
| 0 | 1 | 4 | 5 |
| 1 | 2 | 7 | 6 |
| 2 | 6 | 8 | **7** |

An optimal path is \((0,0)\to(0,1)\to(0,2)\to(1,2)\to(2,2)\), with sum \(1+3+1+1+1=7\).

Using the same formula while starting at `(2,2)` before `(1,2)` and `(2,1)` reads uncomputed values. **The traversal order is wrong even though every `min` and addition is syntactically valid.**

### Can Columns Be Iterated Before Rows?

Yes, provided **both row and column indices increase**:

~~~text
for j = 0 .. cols-1:
    for i = 0 .. rows-1:
        compute dp[i][j]
~~~

Then the top cell `(i-1,j)` was already processed in the same column, and the left cell `(i,j-1)` was already processed in the prior column. Thus both **row-outer/col-inner** and **col-outer/row-inner** are valid, since both are topological orders of the dependency grid.

This shows **there is no single unique order**. Correctness depends on respecting dependencies, not on habit about outer loop variables.

## 5. Compressing a Grid Table: Order Also Controls Data Version

The grid has \(rows\times cols\) states, yet `dp[i][j]` reads only:

- `dp[i-1][j]`: **same column, previous row**;
- `dp[i][j-1]`: **previous column, current row**.

We can use **a single array `dp[j]`** of length `cols`:

- **Before updating `j`** in row `i`, `dp[j]` still holds the **previous row's** result at column `j`.
- **After updating `j-1`**, `dp[j-1]` already holds the **current row's** result at the previous column.

Hence when iterating `j` **upward**, we have:

\[
dp[j]\leftarrow cost[i][j]+\min(
\underbrace{dp[j]}_{\text{previous row}},
\underbrace{dp[j-1]}_{\text{current row}}
).
\]

Reversing `j` to iterate downward with the same expression leaves `dp[j-1]` holding the **previous row**, not the left cell of the current row. The program uses the **wrong state version**.

Memory compression is more than replacing a 2D array with 1D. You must state **which state layer each cell holds before and after updating**, then choose a loop order that avoids overwriting needed dependencies.

## 6. The Most Error-Prone Case: 0/1 Knapsack and Capacity Loop Direction

Given items with weights \(w_i>0\), values \(v_i\ge0\), and capacity `C`. Each item may be picked **at most once**.

Define:

\[
F_i(c)=\text{maximum value with weight }\le c
\text{ using only the first }i\text{ items}.
\]

For item `i` with weight `w` and value `v`:

\[
F_i(c)=
\begin{cases}
F_{i-1}(c),&c<w,\\
\max(F_{i-1}(c),F_{i-1}(c-w)+v),&c\ge w.
\end{cases}
\]

**Both right-hand-side states belong to layer \(i-1\)**, meaning the current item has not yet been used.

### Compressing from 2D to 1D

Use `dp[c]` to store item layers sequentially, scanning capacity **downward from `C` to `w`**:

~~~text
for each item (w, v):
    for c = C .. w:
        dp[c] = max(dp[c], dp[c-w] + v)
~~~

When processing capacity `c`:

- `dp[c]` before assignment is the **old layer**, not yet using the current item;
- because `c-w < c` and we scan **downward**, `dp[c-w]` **has not yet been updated** during the current item's pass;
- therefore `dp[c-w]+v` uses the current item **exactly once**.

Iterating capacity **upward** from `w` to `C` allows `dp[c-w]` to already include the **current item**. Adding `v` again can pick an item multiple times—wrong for 0/1.

### Bug-Detection Example

Items:

| Item | Weight | Value |
|---|---:|---:|
| A | 2 | 4 |
| B | 3 | 5 |
| C | 4 | 7 |

Capacity **C=6**.

- **0/1 knapsack:** take `A+C`, total weight 6, value **11**. Cannot take three copies of A.
- **Unbounded knapsack:** allows unlimited copies per item type; take A three times, weight 6, value **12**.

These two problems have **different dependency models** even though `max(dp[c],dp[c-w]+v)` looks identical.

For **unbounded knapsack**, the current layer **is allowed** to reuse item `i`, so scanning `c` **upward** is correct:

~~~text
for each item type (w, v):
    for c = w .. C:
        dp[c] = max(dp[c], dp[c-w] + v)
~~~

Here `dp[c-w]` **may already reflect updates in the current layer**, which is exactly what enables multiple copies.

**Rule to remember:** for a 1D update from `c-w` to `c`, **0/1 → scan `c` downward** to forbid reusing an item; **unbounded → scan `c` upward** to permit reuse. This follows directly from **layer dependencies**, not a trick to memorize blindly.

## 7. Top-Down Memoization Finds an Order Automatically When Needed

In **top-down DP with memoization**, we do not pick a global `for`-loop order upfront. Instead, when `solve(s)` is requested:

1. If `s` is a base case, return the base value.
2. If `s` is cached, return immediately.
3. Recursively call `solve(p)` for every dependency `p`.
4. Once all dependency calls return, compute `dp[s]`, cache it, and return.

This induces a **depth-first postorder** evaluation. It honors the same dependency relation: every state `p` finishes **before** `s` completes.

Memoization is useful when:

- Only a small fraction of the state space is reachable from the target answer.
- Dependencies are irregular and awkward to enumerate in loops.
- Recursive formulation is clearer than listing every state upfront.

Watch out for pitfalls:

- Omitting the cache recomputes the same subproblem repeatedly.
- Deep recursion can cause **StackOverflowError** in Java, even with linearly many states.
- If a **true cycle** exists without cycle-handling logic, recursion loops indefinitely. Track **UNVISITED / VISITING / DONE** to detect cycles.
- Memoization **cannot turn an arbitrary cyclic recurrence into valid DP**; you may need to redefine states, add time steps, or use a different equation solver/graph algorithm.

Bottom-up and top-down are not separate theories. They are two ways of **scheduling state evaluation over the same dependency edges**.

## 8. DP on a DAG: Requiring General Topological Order

Not all dependencies follow a 1D index or grid. Suppose we have a **directed acyclic graph**, where each vertex is a state and each edge \(u\to v\) propagates results from `u` to `v`.

Example: **count paths from source vertex 0 to every vertex** in a DAG:

\[
ways[0]=1,\qquad
ways[v]=\sum_{u\to v} ways[u]
\quad (v\ne0),
\]

where the number of length-0 paths from the source to itself is 1. The formula requires **all predecessors `u` to finish before `v`**.

Sample graph:

~~~text
0 -> 1
0 -> 2
1 -> 3
2 -> 3
1 -> 4
3 -> 4
~~~

There are three paths from 0 to 4:

~~~text
0 -> 1 -> 4
0 -> 1 -> 3 -> 4
0 -> 2 -> 3 -> 4
~~~

One valid topological order is **0,1,2,3,4**; another swaps 1 and 2 because neither directly depends on the other.

### Kahn's Algorithm for Producing the Order

1. Count **`indegree[v]`**: number of incoming edges into `v`.
2. Enqueue all vertices with `indegree=0`.
3. Dequeue a vertex `u`; since all its predecessors are processed, **state `u` is complete**.
4. Push `u`'s contribution to each neighbor `v` (`ways[v] += ways[u]`), then decrement `indegree[v]`.
5. When `indegree[v]` hits 0, all predecessors of `v` are done, so enqueue `v`.
6. If **fewer than all vertices** are processed, a cycle exists and no global topological order exists.

In a **forward-push** implementation, `ways[v]` is **accumulated incrementally** across predecessors, yet **`v` is considered complete only after every incoming edge has been processed**. Never propagate from `v` while incoming predecessors remain unprocessed.

This generalizes earlier loops: instead of relying on arithmetic index order, Kahn relies directly on **the count of unfinished dependencies**.

## 9. Java 17+: Three Dependency Classes in One Runnable Program

The program below demonstrates three orderings:

- **Minimum grid path:** processes top/left first, comparing 2D table against 1D left-to-right rolling update.
- **0/1 and unbounded knapsack:** same data, scanning capacity downward vs. upward respectively.
- **DAG path counting:** uses topological order generated by Kahn's algorithm.

Save as **DpDependencyOrderDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class DpDependencyOrderDemo {
    static void validateGrid(int[][] cost) {
        Objects.requireNonNull(cost, "cost");
        if (cost.length == 0 || cost[0] == null
                || cost[0].length == 0) {
            throw new IllegalArgumentException("nonempty grid required");
        }
        int cols = cost[0].length;
        for (int[] line : cost) {
            if (line == null || line.length != cols) {
                throw new IllegalArgumentException("grid must be rectangular");
            }
        }
    }

    static long minPath2D(int[][] cost) {
        validateGrid(cost);
        int rows = cost.length;
        int cols = cost[0].length;
        long[][] dp = new long[rows][cols];

        for (int i = 0; i < rows; i++) {
            for (int j = 0; j < cols; j++) {
                if (i == 0 && j == 0) {
                    dp[i][j] = cost[i][j];
                } else if (i == 0) {
                    dp[i][j] = dp[i][j - 1] + cost[i][j];
                } else if (j == 0) {
                    dp[i][j] = dp[i - 1][j] + cost[i][j];
                } else {
                    dp[i][j] = Math.min(dp[i - 1][j],
                                        dp[i][j - 1]) + cost[i][j];
                }
            }
        }
        return dp[rows - 1][cols - 1];
    }

    static long minPathRolling(int[][] cost) {
        validateGrid(cost);
        int cols = cost[0].length;
        long[] dp = new long[cols];

        for (int i = 0; i < cost.length; i++) {
            for (int j = 0; j < cols; j++) {
                if (i == 0 && j == 0) {
                    dp[j] = cost[i][j];
                } else if (i == 0) {
                    dp[j] = dp[j - 1] + cost[i][j];
                } else if (j == 0) {
                    dp[j] = dp[j] + cost[i][j];
                } else {
                    // dp[j] = previous row; dp[j-1] = current row.
                    dp[j] = Math.min(dp[j], dp[j - 1]) + cost[i][j];
                }
            }
        }
        return dp[cols - 1];
    }

    static void validateItems(int[] weight, int[] value, int capacity) {
        Objects.requireNonNull(weight, "weight");
        Objects.requireNonNull(value, "value");
        if (weight.length != value.length || capacity < 0) {
            throw new IllegalArgumentException("invalid item arrays/capacity");
        }
        for (int i = 0; i < weight.length; i++) {
            if (weight[i] <= 0 || value[i] < 0) {
                throw new IllegalArgumentException(
                    "weights must be positive; values nonnegative"
                );
            }
        }
    }

    static long knapsack01(int[] weight, int[] value, int capacity) {
        validateItems(weight, value, capacity);
        long[] dp = new long[capacity + 1];

        for (int item = 0; item < weight.length; item++) {
            int w = weight[item];
            int v = value[item];
            // Descending: dp[c-w] still belongs to the PREVIOUS layer.
            for (int c = capacity; c >= w; c--) {
                dp[c] = Math.max(dp[c], dp[c - w] + v);
            }
        }
        return dp[capacity];
    }

    static long knapsackUnbounded(
        int[] weight, int[] value, int capacity
    ) {
        validateItems(weight, value, capacity);
        long[] dp = new long[capacity + 1];

        for (int item = 0; item < weight.length; item++) {
            int w = weight[item];
            int v = value[item];
            // Ascending: dp[c-w] may belong to the CURRENT layer.
            for (int c = w; c <= capacity; c++) {
                dp[c] = Math.max(dp[c], dp[c - w] + v);
            }
        }
        return dp[capacity];
    }

    static long countDagPaths(
        int vertices, int[][] edges, int source, int target
    ) {
        Objects.requireNonNull(edges, "edges");
        if (vertices <= 0 || source < 0 || source >= vertices
                || target < 0 || target >= vertices) {
            throw new IllegalArgumentException("invalid graph or endpoints");
        }

        List<List<Integer>> next = new ArrayList<>();
        for (int v = 0; v < vertices; v++) {
            next.add(new ArrayList<>());
        }
        int[] indegree = new int[vertices];
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2 ||
                    edge[0] < 0 || edge[0] >= vertices ||
                    edge[1] < 0 || edge[1] >= vertices) {
                throw new IllegalArgumentException("invalid directed edge");
            }
            next.get(edge[0]).add(edge[1]);
            indegree[edge[1]]++;
        }

        ArrayDeque<Integer> ready = new ArrayDeque<>();
        for (int v = 0; v < vertices; v++) {
            if (indegree[v] == 0) {
                ready.addLast(v);
            }
        }

        long[] ways = new long[vertices];
        ways[source] = 1;
        int processed = 0;

        while (!ready.isEmpty()) {
            int u = ready.removeFirst();
            processed++;

            for (int v : next.get(u)) {
                ways[v] += ways[u];
                if (--indegree[v] == 0) {
                    ready.addLast(v);
                }
            }
        }

        if (processed != vertices) {
            throw new IllegalArgumentException("dependency graph has a cycle");
        }
        return ways[target];
    }

    public static void main(String[] args) {
        int[][] grid = {
            {1, 3, 1},
            {1, 5, 1},
            {4, 2, 1}
        };
        System.out.println("Grid 2D: " + minPath2D(grid));
        System.out.println("Grid rolling: " + minPathRolling(grid));

        int[] weights = {2, 3, 4};
        int[] values = {4, 5, 7};
        System.out.println("0/1 knapsack: "
            + knapsack01(weights, values, 6));
        System.out.println("Unbounded knapsack: "
            + knapsackUnbounded(weights, values, 6));

        int[][] edges = {
            {0, 1}, {0, 2}, {1, 3},
            {2, 3}, {1, 4}, {3, 4}
        };
        System.out.println("DAG paths 0 -> 4: "
            + countDagPaths(5, edges, 0, 4));
        System.out.println("Empty knapsack capacity: "
            + knapsack01(new int[0], new int[0], 0));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac DpDependencyOrderDemo.java
java DpDependencyOrderDemo
~~~

**Exact stdout:**

~~~text
Grid 2D: 7
Grid rolling: 7
0/1 knapsack: 11
Unbounded knapsack: 12
DAG paths 0 -> 4: 3
Empty knapsack capacity: 0
~~~

### Why Does the Code Respect Dependencies?

**2D Grid:** `minPath2D` increases `i` and `j`. When computing `dp[i][j]`, the top and left cells are already done. The boundaries `i=0` and `j=0` are handled explicitly to avoid negative indices.

**1D Grid:** `minPathRolling` increases `j`. Before updating, `dp[j]` holds the cell directly above, while `dp[j-1]` already holds the left cell in the current row. Reversing `j` without changing the transition breaks correctness.

**0/1 Knapsack:** `knapsack01` decreases `c`, ensuring `dp[c-w]` belongs to the **previous item layer**; each item is counted at most once.

**Unbounded Knapsack:** `knapsackUnbounded` increases `c`, letting `dp[c-w]` reflect already using the current item so it can be chosen again.

**DAG:** `countDagPaths` queues zero-indegree vertices. A vertex propagates contributions forward only after all incoming edges have been processed. If fewer than `V` vertices are processed, a cycle exists; the method rejects the graph because no global topological order exists.

**Arithmetic cost:** the code uses `long` for grid path sums, knapsack values, and DAG path counts to widen the range beyond `int`. On a DAG with vast path counts, **`long` can still overflow**; use `BigInteger` or modular arithmetic when specified. For `capacity = Integer.MAX_VALUE`, `capacity+1` can also overflow `int` or exceed RAM; this program assumes practical allocatable capacities.

## 10. Interval DP: Iterating by Increasing Length

A dependency pattern that cannot be solved by simply increasing a single index is **interval DP**.

Suppose \(dp[l][r]\) denotes optimal cost for the contiguous range from `l` to `r`, with transition:

\[
dp[l][r]=\min_{l\le m<r}
\bigl(dp[l][m]+dp[m+1][r]+cost(l,r,m)\bigr).
\]

States \(dp[l][m]\) and \(dp[m+1][r]\) both have **strictly shorter length** than `[l,r]`. Therefore compute as:

~~~text
for length = 1 .. n:
    for l = 0 .. n-length:
        r = l + length - 1

        if length == 1:
            dp[l][r] = base value
        else:
            compute dp[l][r] from shorter sub-intervals
~~~

If you merely increase `l` then `r`, sub-intervals like \([m+1,r]\) with larger `l` might not yet be computed, causing dependency bugs. **Interval length** strictly decreases along recurrence edges, so increasing length induces a valid topological order.

Common problems using this pattern include interval merging costs, matrix-chain multiplication, and certain string parsing problems. Each problem must specify its own base cases and `cost(l,r,m)` formula; the loop above illustrates **dependency ordering**, not a complete program for every interval DP.

## 11. Subset DP: Solving Smaller Sets Before Larger Sets

When states are encoded as a **bitmask** `mask` and computing a set `S` requires sets **with one element removed**, dependencies take the form:

\[
dp[S]\leftarrow dp[S\setminus\{x\}].
\]

Because proper subsets have **fewer elements**, valid orders include:

- Increasing number of set bits (*popcount*); or
- Increasing `mask` from `0` to \(2^n-1\) when every dependency only clears a bit, since clearing a set bit lowers the integer value of `mask`.

For example, when counting permutations satisfying subset-based constraints, state `mask` receives contributions from earlier `maskWithoutX`. You must verify that **every edge truly removes a bit**; if the formula depends on larger sets or same-popcount states, this order is not automatically valid.

Bitmask representation works when `n` is relatively small, because there are \(2^n\) states and up to `n` transitions per state. This shows that having a "valid topological order" **does not eliminate the exponential size of the state space itself**.

## 12. When Dependencies Form a Cycle

A dependency graph with edges:

~~~text
A -> B
B -> C
C -> A
~~~

has no topological order: `A` before `B`, `B` before `C`, and `C` before `A` cannot hold simultaneously.

When a DP formula depends on itself directly or through a cycle, **reversing loops cannot fix it**. Re-examine the model:

1. **Is the state definition wrong?** The state may self-depend because time, step count, or processed-item count was omitted.
2. **Can layers be separated by time/step?** For instance, `dp[t][v]` depends on `dp[t-1][u]`: even if the vertex graph has cycles, the **state graph augmented with `t`** has no backward edges in time when `t` increases.
3. **Is this a general graph problem?** Shortest paths on cyclic graphs may require Dijkstra, Bellman–Ford, or another suitable technique depending on edge weights, not always single-pass topological DP.
4. **Does it require finding a fixed point of equations?** Such problems demand convergence conditions or specialized solvers.

A subtle distinction: **cycles in the input graph do not automatically mean cycles in the DP**. What matters are edges among **actual DP states**. Adding step index `t` can keep all dependency edges flowing from `t-1` to `t`, creating a DAG despite cycles in the input graph.

## 13. Complexity: Right Order Does Not Replace Counting States

With \(S\) computable states and \(T\) examined state transitions, standard bottom-up DP costs roughly:

\[
O(S+T)
\]

if each transition takes `O(1)` work and initialization/access fits the model. With explicit DAG dependencies, Kahn's topological sort takes **\(O(V+E)\)** time and \(O(V+E)\) space for adjacency lists and indegree arrays built from edges.

| Problem | Valid Order | Time | DP Space |
|---|---|---:|---:|
| Fibonacci up to `n` | `i` increasing | `O(n)` | `O(n)`, or `O(1)` keeping two states |
| Min-sum path on `r×c` grid | `i`/`j` both increasing | `O(rc)` | `O(rc)`, or `O(c)` rolling row |
| 0/1 knapsack `n` items, capacity `C` | Items increasing; `c` decreasing when compressed | `O(nC)` | `O(C)` with 1D array |
| Unbounded knapsack | Item types increasing; `c` increasing when compressed | `O(nC)` | `O(C)` |
| Counting paths on a DAG | Topological order | `O(V+E)` | `O(V+E)` including adjacency list |
| Interval DP with all split points | Interval length increasing | Usually `O(n³)` | `O(n²)` |
| Subset DP with up to `n` transitions | By popcount / `mask` as appropriate | Can be `O(n2^n)` | `O(2^n)` |

**`O(nC)`** in knapsack is **pseudo-polynomial** in the numeric value `C`: `C` takes \(\log C\) bits to encode, so runtime is not necessarily polynomial in the input representation length.

With memoization, time depends on **actually visited states** and their transitions, at the cost of cache memory and recursion depth. When bottom-up would compute many unneeded states, top-down can save work. When top-down recurses too deeply, topological bottom-up manages stack usage better.

When **compressing memory**, a smaller space bound does not guarantee correctness: you must prove that overwritten data **is no longer needed for the rest of the current DP pass**.

## 14. Workflow for Choosing Order on a New Problem

A practical checklist before coding:

1. **Write down the exact meaning of `dp[s]`.** Never write `dp[i]` without answering "which elements/items/steps does this result cover?"
2. **Write the transition and base cases.** List every `dp[p]` argument on the right-hand side.
3. **Draw a few representative dependency edges.** E.g., \((i-1,j)\to(i,j)\), \((i,j-1)\to(i,j)\).
4. **Find a quantity that strictly increases along edges.** Such as index `i`, sum `i+j`, interval length, bit count, processed items, or time `t`.
5. **Choose loops or topological sort.** Ensure that quantity/relation is respected along every edge.
6. **When compressing states, distinguish old and new layers.** Check whether an update reads a value already modified in the same pass.
7. **Prove progress and result.** After each step, all finished states must hold accurate values.
8. **Test a small counterexample.** For 0/1 knapsack, one item `(w=2,v=4)`, `C=4`: scanning `c` upward wrongly gives 8; the right 0/1 answer is 4.
9. **Check boundaries.** Empty arrays, single state, capacity 0, `1×1` grid, unreachable vertices, multiple predecessors into one vertex, and cyclic graphs.
10. **Count states, transitions, and space.** Choose an evaluation method fitting the input's time/RAM limits.

### Sample Loop Invariant

For a topological order \(s_1,\ldots,s_m\), you can state:

> Before processing state \(s_k\), all states \(s_1,\ldots,s_{k-1}\) already hold accurate values. Because every direct dependency of \(s_k\) lies among the already-processed states or base cases, the recurrence computes the accurate value for \(s_k\).

Induction on `k` proves correctness of the entire DP. For in-place updates, the invariant must explicitly specify **which layer un-overwritten values belong to**; knowing index order alone is insufficient.

## 15. Common Mistakes

1. **Having a right formula but iterating in the wrong direction**: e.g., computing Fibonacci downward and reading uncomputed states.
2. **Picking loop order from habit** instead of drawing dependency edges.
3. **Failing to initialize base states**, causing Java's default `0` to masquerade as a valid answer.
4. **Using `0` to represent unreachable**, even though `0` can be a valid cost or count; use a sentinel, boolean, or explicit state representation.
5. **Changing scan direction during DP compression** without checking old-layer vs. current-layer semantics.
6. **Scanning `c` upward in 0/1 knapsack**, accidentally reusing an item multiple times.
7. **Scanning `c` downward in unbounded knapsack**, forbidding item reuse within the same pass and breaking the problem.
8. **Computing interval DP in an index order that ignores length**, reading uncomputed sub-intervals.
9. **Confusing topological order with vertex ID order** on a DAG: vertex IDs do not guarantee edge orientation.
10. **In Kahn's algorithm, pushing results out of a vertex too early** while incoming predecessors have not yet contributed.
11. **Assuming the graph is always acyclic** without checking the processed vertex count.
12. **Recursing without a cache**, recomputing the same states repeatedly.
13. **Using memoization without cycle detection** when a formula self-depends.
14. **Copying space-compressed arrays without tracking data versions**, mixing values from the same layer.
15. **Failing to separate correctness from time optimization**: a valid order can still compute excessive unnecessary states or run costly transitions.
16. **Forgetting overflow or allocation limits**: path counts can exceed `long`, and DP over huge capacity `C` can exhaust memory.
17. **Concluding that a cyclic input graph invalidates all DP**: examine the actual state dependency graph, possibly augmented with a step count.

## 16. Self-Practice Exercises

**Exercise 1 — Choosing `i` direction.** If `dp[i] = dp[i+2] + a[i]` with known base cases `dp[n]`, `dp[n+1]`, in which direction should `i` iterate?

*Answer:* **Downward** from `n-1` to `0`. Both `dp[i+2]` and (if another transition exists) `dp[i+1]` have larger indices and must be computed first.

**Exercise 2 — Space-compressed grid.** When computing minimum grid path sum with a 1D array, right before updating `dp[j]` in row `i` while `j` increases, what do `dp[j]` and `dp[j-1]` mean?

*Answer:* `dp[j]` is the cost from the **previous row** at column `j`; `dp[j-1]` has already been updated to the cost in the **current row** at column `j-1`.

**Exercise 3 — 0/1 knapsack.** Given one item of weight 2 and value 4, `C=4`. If you iterate `c` upward for `dp[c]=max(dp[c],dp[c-2]+4)`, what wrong result can you get?

*Answer:* **8**, because `c=2` sets `dp[2]=4` before `c=4` reads `dp[2]` and adds 4 again. Under 0/1 rules the answer must be **4**; downward `c` prevents reusing the current item.

**Exercise 4 — Interval DP.** If state `[l,r]` needs sub-intervals `[l,m]` and `[m+1,r]` with `l<=m<r`, why is increasing length valid?

*Answer:* Every sub-interval on the right-hand side is **strictly shorter** than `[l,r]`, so it was already computed when processing shorter lengths earlier.

**Exercise 5 — DAG.** A graph has edges `0→2`, `1→2`, `2→3`. Can `dp[2]` be computed after `dp[0]` but before `dp[1]` if `dp[2]`'s formula needs both?

*Answer:* **No.** `dp[2]` completes only after **both `dp[0]` and `dp[1]`**. Valid orders are `0,1,2,3` or `1,0,2,3`.

**Exercise 6 — Cycles.** If `dp[A]` needs `dp[B]` and `dp[B]` needs `dp[A]`, can merely swapping the loop order of `A` and `B` fix it?

*Answer:* **No.** The dependency relation has a cycle; you must change the model, add layers/steps, or use a different specialized algorithm.

**Exercise 7 — Counting paths.** In the DAG `0→1`, `0→2`, `1→3`, `2→3`, `1→4`, `3→4`, how many paths go from 0 to 4?

*Answer:* **3**, namely `0-1-4`, `0-1-3-4`, and `0-2-3-4`. Vertex 4 finishes only after receiving contributions from both vertex 1 and vertex 3.

**Summary:** Accurate DP requires **state definitions**, **transitions**, and a **dependency-respecting evaluation schedule**. Treat every state as a vertex, every "needs prior result" relation as a directed edge, and choose a topological order. For multidimensional tables, order appears via loop nesting; for compressed arrays, track **old-layer vs. new-layer versions**; for general DAGs, use Kahn's algorithm or DFS postorder. **Computing a state only after all data it needs is accurate** is the guiding principle across every form of dynamic programming.