# Dimension reduction, rolling arrays, and preserving needed data

Dynamic programming is often presented using a multidimensional table. Each cell stores the result of a state, while the state transition formula determines that cell from a number of previously computed cells. The full table helps clearly see dependency relations and facilitates solution traceback, but it can take up more memory than necessary to compute the final value.

**Dimension reduction** is a memory-reduction technique that keeps only the state layers that may still be used in the future. **Rolling arrays** are a common implementation: instead of storing all rows or layers, we alternate and reuse a small number of arrays. In some problems, it can be compressed even further down to a single array or a few scalar variables.

The crucial condition is not to overwrite a value before every state that still needs it has finished using it. Therefore, the traversal order during in-place updates is part of the correctness proof. The same dynamic programming formula may require decreasing traversal in the 0/1 knapsack problem but increasing traversal in the unbounded knapsack problem.

This lesson belongs to the **Computer Science Algorithm Analysis** course, studying correctness, time, and memory of algorithms with respect to input scale. We will model dependencies among states, determine live data regions, build rolling arrays, prove update orders, and apply them to grid paths, knapsack, subset sum, LCS, and edit distance problems.

After this lesson, you can:

- Explain why a full DP table sometimes stores many states that are no longer needed.
- Identify which previous state layer the current layer depends on.
- Compress a two-dimensional table into two rows or one row.
- Choose the right traversal direction to avoid accidentally using an already updated value.
- Distinguish 0/1 updates from updates allowing an element to be used multiple times.
- Compress dimensions of multi-layer DP using a circular buffer.
- Analyze memory when solution traceback is required.
- Prove that compression does not change the optimal value or counting results.

## 1. Why can a dynamic programming table be compressed?

A DP table may store every computed state, yet not every state needs to remain until the end of the algorithm.

Consider prefix dynamic programming:

\[
dp[i]=\text{result of the problem on the first }i\text{ elements}.
\]

If the formula only needs \(dp[i-1]\), to compute \(dp[i]\), we do not need to keep all values \(dp[0],\ldots,dp[i-2]\). Once \(dp[i]\) is computed, old values can be discarded if they are no longer used for any other purpose.

Fibonacci example:

\[
F_i=F_{i-1}+F_{i-2}.
\]

A table storing all \(F_0,\ldots,F_n\) requires \(O(n)\) cells. However, when computing \(F_i\), we only need the two immediately preceding values. Three variables can be used:

~~~text
prev2 = 0
prev1 = 1

for i = 2 to n:
    current = prev1 + prev2
    prev2 = prev1
    prev1 = current

return F_n
~~~

Auxiliary memory drops to \(O(1)\), while time remains \(O(n)\).

### Table memory and required memory

When analyzing a DP algorithm, separate:

- **Number of states:** total number of cells that need to be computed.
- **Number of live states:** number of cells that must be kept simultaneously to compute subsequent states.
- **Traceback memory:** data needed to reconstruct a specific solution.
- **Input and output memory:** whether counted toward auxiliary memory depends on convention.

Dimension reduction typically reduces the number of states kept simultaneously without reducing the number of states that must be computed. Thus, time can remain unchanged while memory decreases.

## 2. Dependency relations determine which data regions must be kept

Each DP state depends on a number of other states. We can represent these dependencies as a directed acyclic graph (DAG): edges go from a state being used to a state that needs it.

A valid computation order must ensure every predecessor state already has its value before the current state is computed.

To compress memory, we care about states that have already been computed yet still have an edge going to an uncomputed state. These are live values.

### Row-by-row dependency example

Suppose:

\[
dp[i][j]
=
\max(dp[i-1][j],dp[i][j-1])+w(i,j).
\]

The current cell needs:

- The cell directly above in row \(i-1\).
- The cell to the left in row \(i\).

If we compute from left to right within a row, the cells of the previous row still need to be kept to read the value above, while the cells to the left in the current row have already been updated.

Therefore, we only need:

- One array storing the previous row.
- One array storing the current row.

After finishing the current row, the two arrays can swap roles.

### Live-region principle

An old value can only be deleted or overwritten when:

1. All states that need that value have already been computed.
2. No traceback or output step still needs that value.
3. The new value written to that position does not corrupt an unprocessed dependency.

This is the core condition of dimension reduction. A table having many rows does not automatically mean old rows can be discarded; one must read the state transition formula to determine this precisely.

## 3. Two-row compression using rolling arrays

Consider the formula:

\[
dp[i][j]=F(dp[i-1][j_1],dp[i-1][j_2],\ldots).
\]

If every state in row \(i\) depends only on row \(i-1\), we can use two rows:

- prev stores row \(i-1\).
- cur stores row \(i\).

After finishing cur, swap the roles of the two arrays.

~~~text
prev = initial_row

for i = 1 to n:
    for j = 0 to m:
        cur[j] = transition(prev, j)

    swap(prev, cur)

return prev
~~~

If values in the current row are needed in the formula, we use cur[j] or cur[j-1] according to the chosen order. If the formula only uses the previous row, each cell cur[j] can be computed independently once prev is complete.

### Why is it unnecessary to store all rows?

After row \(i\) is computed, if all future rows only reference the most recent row, rows \(0,\ldots,i-1\) are no longer needed. The prev array already contains enough information to continue.

If there are dependencies on two previous rows, two arrays are not enough. If there are dependencies on three previous rows, we must keep three old layers or a circular buffer with the appropriate number of layers.

### Circular buffer

Suppose layer \(i\) states need layers:

\[
i-1,\ i-2,\ldots,i-r.
\]

We can use \(r+1\) arrays and map layer \(i\) to position:

\[
slot(i)=i\bmod(r+1).
\]

When writing a new layer, that slot corresponds to layer \(i-r-1\), which is older than all still-needed layers. However, we must ensure we do not overwrite the old layer before computing all cells of the current layer if transitions within the same layer still reference it.

For example:

~~~text
buffer = r + 1 arrays

for i = 0 to n:
    current_slot = i mod (r + 1)
    compute layer i using layers i-1 ... i-r
    store result in buffer[current_slot]
~~~

Base layers and negative indices must be handled separately. A circular buffer is a memory management scheme and does not automatically guarantee correctness; index mapping and write timing must match the dependencies.

## 4. Single-row compression: in-place updates

If two-dimensional states depend only on the previous row and some already computed cells in the current row, a single array can be used. However, the same array cell will successively represent two different values:

- The old value belonging to the previous row.
- The new value belonging to the current row.

The traversal order determines which value is in the cell when we read it.

### General example

Suppose:

\[
dp[i][j]=F(dp[i-1][j],dp[i][j-1]).
\]

When computing row \(i\), we need:

- Old dp[j] to represent \(dp[i-1][j]\).
- New dp[j-1] to represent \(dp[i][j-1]\).

If we iterate \(j\) in increasing order:

- dp[j-1] has already been updated to the current row's value.
- dp[j] has not been updated yet, and is still the previous row's value.

Therefore, we can update directly:

~~~text
for i = 1 to n:
    for j = 1 to m:
        dp[j] = F(dp[j], dp[j - 1])
~~~

This way of writing is only correct when the formula and traversal order genuinely have the dependency relation above. If the formula needs the old value of dp[j-1], increasing traversal will be wrong.

### Rules for reading old and new values

| Cell needed | Meaning in the single-row array | How to ensure |
|---|---|---|
| dp[j] before update | Previous row, same column | Read before writing dp[j] |
| dp[j-1] after update | Current row, previous column | Iterate columns in increasing order |
| dp[j-1] before update | Previous row, previous column | Save previous diagonal variable |
| dp[j+1] not yet updated | Current row, next column | May require decreasing traversal |

State the old and new states clearly in the proof. One should not simply say "just use one array" without stating the order.

## 5. Example: number of paths on a grid

Given a grid with \(R\) rows and \(C\) columns. From the top-left cell, one can only move right or down. Some cells may be blocked. Count the number of paths to the bottom-right cell.

Set:

\[
dp[i][j]=\text{number of paths to cell }(i,j).
\]

If the cell is not blocked and is not the starting cell:

\[
dp[i][j]=dp[i-1][j]+dp[i][j-1].
\]

The first cell has one empty path to itself if not blocked. Blocked cells have value \(0\).

### Full table

For a grid without obstacles, the table starts as follows:

\[
\begin{array}{c|cccc}
 &0&1&2&3\\ \hline
0&1&1&1&1\\
1&1&2&3&4\\
2&1&3&6&10
\end{array}
\]

Each cell is the sum of the cell above and the cell to the left. The full table requires \(O(RC)\) memory.

### Compressing to one row

We use dp[j]:

- Before updating column j, dp[j] is the number of paths from the previous row.
- dp[j-1] has already been updated in the current row.
- Thus, update dp[j] with dp[j] + dp[j-1].

~~~text
dp = array(C, 0)

if start is not blocked:
    dp[0] = 1

for i = 0 to R - 1:
    for j = 0 to C - 1:
        if cell(i, j) is blocked:
            dp[j] = 0
        else if j > 0:
            dp[j] = dp[j] + dp[j - 1]

return dp[C - 1]
~~~

At column \(0\), nothing is added because there is no cell to the left. The value dp[0] keeps the number of paths from above, unless the cell is blocked. If the starting cell is blocked, dp[0] is initialized to \(0\) and the entire result is \(0\).

Memory drops from:

\[
O(RC)\quad\text{to}\quad O(C).
\]

Time remains \(O(RC)\).

### Invariant proof

Before processing row \(i\), dp[j] stores \(dp[i-1][j]\). While processing column \(j\):

- dp[j] is still the value from the previous row.
- dp[j-1] is already the new value of the current row.
- Their sum equals the number of paths to the current cell if the cell is unblocked.

After updating, dp[j] stores \(dp[i][j]\). The invariant is maintained from left to right. When the row finishes, the entire dp stores the current row, ready for the next row.

## 6. Example: 0/1 knapsack problem

There are \(n\) items. The \(i\)-th item has weight \(w_i\) and value \(v_i\). Each item can be chosen at most once. The knapsack has capacity \(W\). The goal is to maximize total value without exceeding capacity.

Set:

\[
dp[i][c]
=
\text{maximum value using items }1,\ldots,i
\text{ with capacity }c.
\]

For the \(i\)-th item:

\[
dp[i][c]
=
\max\left(
dp[i-1][c],
dp[i-1][c-w_i]+v_i
\right)
\]

if \(c\geq w_i\). If \(c<w_i\), we cannot choose the item:

\[
dp[i][c]=dp[i-1][c].
\]

The two-dimensional table requires \(O(nW)\) memory. However, the current row only needs the previous row, so a single array can be used.

### Decreasing update

~~~text
dp = array(W + 1, 0)

for each item (weight, value):
    for c = W down to weight:
        dp[c] = max(dp[c], dp[c - weight] + value)

return dp[W]
~~~

We must iterate capacity in decreasing order.

While updating c from large to small, the position c-weight smaller than c has not yet been updated in the current item's pass. Therefore, dp[c-weight] is still the value of the previous row, corresponding to not using the current item. This preserves the constraint that each item is used at most once.

### What happens if we iterate in increasing order?

If we iterate c from small to large, dp[c-weight] may have already been updated using the current item itself. When using it to update dp[c], we may choose the same item multiple times.

For example, with an item of weight \(2\), value \(3\), capacity \(4\):

- With increasing traversal, dp[2] can become \(3\).
- Then dp[4] reads the new dp[2] and becomes \(6\).
- The algorithm has used that item twice, contradicting the 0/1 problem.

Therefore, traversal direction is not a performance optimization detail; it preserves the meaning of the state.

### Complexity

- Time: \(O(nW)\).
- Full table: \(O(nW)\) memory.
- Single array: \(O(W)\) auxiliary memory.

This is pseudo-polynomial complexity in the integer capacity \(W\), because \(W\) may require \(\Theta(\log W)\) bits to represent.

## 7. Comparison: unbounded knapsack

In the unbounded knapsack problem, each item can be chosen multiple times. The formula still has the form:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i).
\]

However, this time we want dp[c-w_i] to already include the possibility of using item i in the current solution. Therefore, capacity must be iterated in increasing order.

~~~text
dp = array(W + 1, 0)

for each item (weight, value):
    for c = weight to W:
        dp[c] = max(dp[c], dp[c - weight] + value)

return dp[W]
~~~

As c increases, dp[c-weight] has already been updated in the current item's pass, allowing an additional copy of that item to be used.

### Traversal direction comparison table

| Problem | State transition meaning | Capacity traversal direction |
|---|---|---|
| 0/1 Knapsack | Each item used at most once | Decreasing |
| Unbounded Knapsack | An item can be used multiple times | Increasing |
| 0/1 Subset Sum | Each number used only once | Decreasing |
| Unbounded Coin Change | Each coin can be used multiple times | Usually increasing by coin type, depending on state definition |

If there is an item of weight \(0\) with positive value in the unbounded problem, the optimal value can be unbounded. The problem usually assumes positive weights. Always check the problem's constraints before applying an update pattern.

## 8. Example: subset sum problem

Given positive integers \(x_1,\ldots,x_n\) and target \(S\). Is there a subset whose sum equals \(S\)?

Set:

\[
dp[s]=\text{true}
\]

if sum s can be formed from the elements considered so far.

Initialization:

\[
dp[0]=\text{true},
\qquad
dp[s]=\text{false}\text{ for }s>0.
\]

When processing element \(x\), update:

\[
dp[s]\leftarrow dp[s]\lor dp[s-x].
\]

Iterate s in decreasing order:

~~~text
dp = array(S + 1, false)
dp[0] = true

for x in numbers:
    for s = S down to x:
        dp[s] = dp[s] or dp[s - x]

return dp[S]
~~~

Decreasing traversal ensures dp[s-x] is still the state before considering element x. If iterated in increasing order, an element can be used multiple times in the same pass, turning the problem into an unbounded variant.

Complexity:

- Time \(O(nS)\).
- Two-dimensional table memory \(O(nS)\).
- One-dimensional compressed memory \(O(S)\).

### Array invariant

After processing the first \(i\) elements, dp[s] represents whether sum s can be formed from a proper subset of those elements. When processing the next element, all updates read the state of the previous \(i\) elements, thanks to decreasing traversal. Therefore, the invariant is maintained.

## 9. Example: longest common subsequence (LCS)

Given two strings A of length n and B of length m. LCS is the longest common subsequence, not necessarily contiguous, preserving character order.

Set:

\[
L[i][j]
=
\text{length of the LCS of }A[0..i-1]\text{ and }B[0..j-1].
\]

Formula:

\[
L[i][j]=
\begin{cases}
0 & i=0\text{ or }j=0,\\
L[i-1][j-1]+1 & A[i-1]=B[j-1],\\
\max(L[i-1][j],L[i][j-1]) & \text{otherwise}.
\end{cases}
\]

The full table requires \(O(nm)\) memory and time.

### Compressing to two rows

The current row only needs:

- The previous row's value at column j.
- The previous row's value at column j-1.
- The current row's value at column j-1.

Thus, use prev and cur:

~~~text
prev = array(m + 1, 0)
cur = array(m + 1, 0)

for i = 1 to n:
    cur[0] = 0

    for j = 1 to m:
        if A[i - 1] == B[j - 1]:
            cur[j] = prev[j - 1] + 1
        else:
            cur[j] = max(prev[j], cur[j - 1])

    swap(prev, cur)

return prev[m]
~~~

After each row, prev contains the just-completed row. The cur row will be overwritten in the next pass.

Memory drops to:

\[
O(m)
\]

and time remains:

\[
O(nm).
\]

We can choose the shorter string as dimension m to reduce memory to \(O(\min(n,m))\), because the LCS length does not change when swapping the roles of the two strings.

### Further compressing to one row

A single array and a variable holding the old diagonal can be used:

~~~text
dp = array(m + 1, 0)

for i = 1 to n:
    diagonal = dp[0]

    for j = 1 to m:
        old_up = dp[j]

        if A[i - 1] == B[j - 1]:
            dp[j] = diagonal + 1
        else:
            dp[j] = max(dp[j], dp[j - 1])

        diagonal = old_up

return dp[m]
~~~

Before updating dp[j]:

- dp[j] is still the previous row's value at column j.
- dp[j-1] is already the current row's value at column j-1.
- diagonal stores the previous row's value at column j-1.

After updating, old_up is stored into diagonal for use at the next column.

This is a classic example showing that single-row compression requires preserving an old dependent value that would be lost if overwritten directly.

## 10. Example: edit distance

The Levenshtein distance between two strings is the minimum number of insertions, deletions, and replacements to transform one string into the other.

Set:

\[
D[i][j]
=
\text{distance between }A[0..i-1]\text{ and }B[0..j-1].
\]

Base conditions:

\[
D[i][0]=i,\qquad D[0][j]=j.
\]

Let:

\[
cost=
\begin{cases}
0 & A[i-1]=B[j-1],\\
1 & A[i-1]\neq B[j-1].
\end{cases}
\]

State transition:

\[
D[i][j]=
\min
\begin{cases}
D[i-1][j]+1 & \text{delete},\\
D[i][j-1]+1 & \text{insert},\\
D[i-1][j-1]+cost & \text{replace or keep}.
\end{cases}
\]

### Two rows

Each row depends only on the previous row and the cell to the left in the current row:

~~~text
prev = array(m + 1)
cur = array(m + 1)

for j = 0 to m:
    prev[j] = j

for i = 1 to n:
    cur[0] = i

    for j = 1 to m:
        cost = 0 if A[i - 1] == B[j - 1] else 1

        cur[j] = min(
            prev[j] + 1,
            cur[j - 1] + 1,
            prev[j - 1] + cost
        )

    swap(prev, cur)

return prev[m]
~~~

Memory is \(O(m)\), and time is \(O(nm)\).

Because edit distance is symmetric, we can swap the roles of the two strings so that m is the shorter length, thereby achieving:

\[
O(\min(n,m))
\]

auxiliary memory.

### One row with a diagonal variable

Memory can be reduced further by keeping the old diagonal value:

~~~text
dp = array(m + 1)
for j = 0 to m:
    dp[j] = j

for i = 1 to n:
    diagonal = dp[0]
    dp[0] = i

    for j = 1 to m:
        old_up = dp[j]
        cost = 0 if A[i - 1] == B[j - 1] else 1

        dp[j] = min(
            old_up + 1,
            dp[j - 1] + 1,
            diagonal + cost
        )

        diagonal = old_up

return dp[m]
~~~

Before writing dp[j], we save old_up for use in the next column. diagonal holds dp[i-1][j-1]. dp[j-1] is already the new value of the current row.

## 11. Choosing which dimension to compress to reduce memory

It is not always best to compress along rows. One can choose whichever dimension has smaller length or whichever dimension has fewer dependency layers.

For DP on two strings of lengths n and m:

- If n is very large and m is small, use m as the array dimension.
- If the algorithm is symmetric in the two strings, the roles of the inputs can be swapped.
- If the formula is not symmetric, one must check whether swapping alters the meaning of the state transition.

For DP on an R x C grid, one can store one row of length C or one column of length R. Choosing the shorter dimension can reduce memory from \(O(\max(R,C))\) to \(O(\min(R,C))\), but dependency directions and boundary conditions must be adjusted accordingly.

### Do not swap arbitrarily

For example, a problem has state dp[i][j] where i represents the number of items considered and j represents capacity. Swapping the two dimensions can alter the state transition formula or the meaning of the item consideration order. Clarify the meaning of each dimension before optimizing.

## 12. Compressing multidimensional DP

Some problems have three-dimensional states:

\[
dp[i][j][k].
\]

If the formula depends only on the current layer i and a few preceding i layers, we can compress dimension i.

For example:

\[
dp[i][j][k]
=
F(dp[i-1][j][k],dp[i-2][j][k],dp[i][j-1][k]).
\]

Because the formula needs two previous layers along i, we must keep at least two old layers along with the layer being written, or a sufficiently large circular buffer. If there are also dependencies on cells within the current layer, the traversal order of j,k must also be suitable.

### General rule

If layer i depends on at most r previous layers along dimension i, and old layers are no longer needed after the new layer is computed, \(r+1\) storage layers can be used.

Full memory can be:

\[
O(NJK),
\]

while the rolling buffer needs:

\[
O((r+1)JK).
\]

If r is constant, memory drops from \(O(NJK)\) to \(O(JK)\).

### Example: second-order recurrence across layers

\[
dp[i][j]
=
dp[i-1][j]+dp[i-2][j]+w(i,j).
\]

Use two arrays prev1 and prev2:

~~~text
prev2 = base_layer_before_previous
prev1 = first_layer

for i = 2 to n:
    current = array(m + 1)

    for j = 0 to m:
        current[j] = prev1[j] + prev2[j] + w(i, j)

    prev2 = prev1
    prev1 = current

return prev1
~~~

If there are intra-layer dependencies, an appropriate update order must be added. This example only illustrates the case where each cell in the new layer uses two old layers at the same column.

## 13. Dimension reduction and solution traceback

A full DP table usually allows traceback to find the choices that produced the optimal result. When only one or two rows are kept, previous states may have been overwritten.

Therefore, two requirements must be distinguished:

1. **Only the optimal value is needed:** dimension reduction is usually sufficient.
2. **A specific optimal solution must be reconstructed:** additional information must be stored or a different traceback technique used.

### Example: 0/1 knapsack

The one-dimensional array dp[c] gives the optimal value at capacity c, but does not directly record which items were chosen. One can:

- Store a choose/skip decision table for each item and capacity.
- Store a bit or predecessor index for states that need traceback.
- Use divide-and-conquer to reconstruct the solution by recomputing parts of the DP, like the idea in Hirschberg's algorithm for LCS.
- Accept recomputing some states to reduce memory.

Each approach has different trade-offs among time, memory, and implementation complexity.

### Storing decisions may still take significant memory

If one decision bit is stored per state of the knapsack problem, traceback memory can still be \(O(nW)\) bits, even though DP values use only \(O(W)\) integers. This can still be a significant improvement if each integer takes many bits, yet it is no longer \(O(W)\) bits overall.

Memory for DP values and memory used to reconstruct the solution should be reported separately.

## 14. Does dimension reduction reduce time?

Dimension reduction is primarily a memory optimization. In the examples above, each state is still computed once, so time usually stays the same.

| Problem | Full table | Compressed memory | Time |
|---|---:|---:|---:|
| R x C grid paths | \(O(RC)\) | \(O(C)\) | \(O(RC)\) |
| 0/1 Knapsack | \(O(nW)\) | \(O(W)\) | \(O(nW)\) |
| Subset Sum | \(O(nS)\) | \(O(S)\) | \(O(nS)\) |
| LCS | \(O(nm)\) | \(O(\min(n,m))\) for value | \(O(nm)\) |
| Edit Distance | \(O(nm)\) | \(O(\min(n,m))\) for value | \(O(nm)\) |

Compression can improve practical performance because:

- Smaller data is more likely to fit in cache.
- Fewer array allocations and initializations.
- Reduced memory pressure and paging risk.
- Less data needs to be written out to main memory.

However, there can also be extra overhead from array swapping, copying, or modulo operations in a circular buffer. Empirical measurement is needed to draw conclusions about speed on a specific system.

## 15. Cases that cannot be directly compressed

Not every DP needs only a few rows.

### 15.1. Future states need many old layers

If dp[i] depends on dp[i-1], dp[i-3], and dp[i-7], enough layers that are still needed must be retained. A larger circular buffer can be used, but keeping only the single most recent row is not possible.

### 15.2. State transition depends on the entire prefix

If dp[i] needs the sum or extremum of all previous states, one may have to store an aggregation structure such as prefix sums, a Fenwick tree, or a segment tree. Dimension reduction does not mean deleting all old data; it can be replaced by a summary structure sufficient to answer queries.

### 15.3. The entire path must be reconstructed

If the entire sequence of choices or path must be output, predecessor information may need to be stored. Recomputation, divide-and-conquer, or more compact decision storage can be used, but one must not delete needed information and assume traceback still works.

### 15.4. States are reused in a non-simple order

Some DPs on graphs or subsets have complex state orders. If an old state can be referenced much later, a rolling array along one linear dimension may be insufficient. One must analyze the dependency graph and last-use time.

## 16. Proving correctness after compression

An easily verifiable proof method is using a loop invariant.

The invariant describes the meaning of each array position before and after each update. To prove it, three parts are needed:

1. **Initialization:** the initial array accurately represents the base states.
2. **Maintenance:** if the invariant holds before a step, the update order and state transition formula make it hold after that step.
3. **Termination:** when the loop stops, the returned position contains the exact target state.

### Proof template for a single-row array

Suppose dp[i][j] depends only on dp[i-1][j], dp[i][j-1], and dp[i-1][j-1]. We iterate j in increasing order and use the variable diagonal.

Before updating column j:

- dp[j] is dp[i-1][j].
- dp[j-1] is dp[i][j-1].
- diagonal is dp[i-1][j-1].

These three values are precisely the three predecessors needed by the formula. After computing, dp[j] becomes dp[i][j]. We assign old_up to diagonal to prepare for column j+1.

Thus, the invariant is maintained at every column. At the end of the row, dp[j] represents all of row i. Repeating over every row, the final result is correct.

### Proof of 0/1 knapsack traversal direction

Invariant before processing item i: dp[c] is the optimal value using items before i with capacity c.

When iterating c in decreasing order, dp[c-w_i] has not yet been updated in item i's pass because c-w_i<c and smaller positions have not yet had their turn. Therefore, it still represents the solution without using item i. The formula choosing or skipping item i is accurate. After processing all c, dp represents the optimal solution using items up to i.

If iterated in increasing order, dp[c-w_i] may already include item i, so the invariant no longer holds for the 0/1 problem.

## 17. Dimension reduction design procedure

When wanting to reduce the memory of a DP table, proceed in order:

1. **Write the full state:** specify the meaning of dp[i][j] or dp[i][j][k].
2. **Write the state transition formula:** list all predecessor states.
3. **Determine the computation order:** which states are computed first, which later?
4. **Determine last-use time:** which future states still reference an old value?
5. **Choose how many layers to keep:** one row, two rows, r layers, or a circular buffer.
6. **Choose traversal direction:** increasing or decreasing to distinguish old and new values.
7. **Save auxiliary variables if needed:** diagonal value, value before overwrite, or boundary states.
8. **Initialize accurately:** ensure base cells and invalid cells have the right values.
9. **Write the invariant:** state clearly which state each array cell represents at the current point.
10. **Test small cases:** sizes 0, 1, obstacles, weights exceeding capacity, and boundaries.
11. **Separate traceback:** if a specific solution is needed, decide to store predecessors or recompute.
12. **Analyze resources:** report time, DP memory, traceback memory, and input memory separately.

## 18. Common mistakes

**Compressing just to save memory without reading the formula.** If a future state still uses an old value, deleting or overwriting early will make the result wrong.

**Using the wrong traversal direction.** 0/1 knapsack requires decreasing traversal so an item is not used multiple times; unbounded knapsack usually requires increasing traversal to allow reuse.

**Forgetting to save the diagonal value.** LCS and edit distance need dp[i-1][j-1]. If dp[j-1] is overwritten before using its old value, it must be kept in a separate variable.

**Incorrectly initializing boundary rows or columns.** Base values often determine the entire result. Dimension reduction does not change the meaning of boundary conditions.

**Failing to clear state at blocked cells.** In path DP, a blocked cell must set dp[j]=0. If the old value is kept, paths can pass through obstacles.

**Using two rows even though the formula needs more previous layers.** The number of layers kept must be based on the maximum lag along the compressed dimension.

**Assuming dimension reduction always preserves traceback capability.** The final value array usually does not contain enough information to reconstruct the solution. One must decide clearly what output is required.

**Swapping two dimensions arbitrarily.** Swap the roles of rows and columns only when the formula, boundary conditions, and problem meaning permit.

**Equating DP memory with total memory.** Input arrays, traceback arrays, data structures, and the recursion stack can still occupy significant memory.

**Misjudging time complexity.** Compressing an \(n\times m\) table into one row does not reduce the number of states to compute from \(nm\) down to m; time usually remains \(O(nm)\).

## 19. Self-check exercises

### Exercise 1 — Fibonacci

An algorithm computes Fibonacci using the recurrence \(F_i=F_{i-1}+F_{i-2}\). How many previous values must be kept to compute the next value? What is the auxiliary memory?

**Answer:** Only two previous values and one temporary variable for updating are needed. Auxiliary memory is \(\Theta(1)\).

### Exercise 2 — Grid paths

With:

\[
dp[i][j]=dp[i-1][j]+dp[i][j-1],
\]

explain why one array can be used and in which direction columns must be traversed.

**Answer:** Iterate in increasing order. Unupdated dp[j] is the value above; already updated dp[j-1] is the value to the left.

### Exercise 3 — 0/1 Knapsack

An item has weight 3 and value 5, capacity W=6. Why can increasing traversal produce value 10 even with only one item?

**Answer:** dp[3] is updated to 5 and then dp[6] reads the new dp[3] and adds the same item once more. Decreasing traversal avoids this.

### Exercise 4 — Unbounded Knapsack

Why does the unbounded knapsack problem use increasing traversal direction?

**Answer:** So that dp[c-w] can already include the current item, allowing that item to be used multiple times.

### Exercise 5 — Subset Sum

Write one-dimensional compressed pseudocode for the 0/1 subset sum problem. Explain the traversal direction.

**Answer:** Initialize dp[0]=true, other cells false; for each x, iterate s from S down to x and update dp[s] = dp[s] OR dp[s-x]. Iterate downward so each element is used only once.

### Exercise 6 — Single-row LCS

When compressing LCS into one array, which state does the variable diagonal represent before updating dp[j]?

**Answer:** diagonal represents dp[i-1][j-1], i.e., the diagonal value from the previous row. After reading old dp[j] into old_up, assign old_up to diagonal for the next step.

### Exercise 7 — Two rows or one row?

Edit distance can be computed with two rows. State the three predecessor states of dp[i][j] and how to store them if using only one row.

**Answer:** Need top dp[i-1][j], left dp[i][j-1], and diagonal dp[i-1][j-1]. One row uses old dp[j], new dp[j-1], and the variable diagonal storing the old diagonal value.

### Exercise 8 — Three-layer DP

A state dp[i][j] depends on dp[i-1][j] and dp[i-3][j]. How many layers must be kept if using a circular buffer along dimension i?

**Answer:** Four layer slots are needed to hold lags 1 and 3 along with the current layer: \(r+1=3+1=4\). Ensure layer i-3 is not overwritten before finishing its use.

### Exercise 9 — Traceback

A problem requires not only the optimal value but also the list of chosen elements. Why might a compressed DP array be insufficient?

**Answer:** Old states have been overwritten, so it is no longer known which choices produced the optimal value. Decisions, predecessors, or a recomputation algorithm must be used to reconstruct the solution.

### Exercise 10 — Resource analysis

A DP has n rows, m columns, with each cell computed in constant time. If compressed into one row, state the time and auxiliary memory, excluding input data.

**Answer:** Still computes \(nm\) cells so time is \(O(nm)\); the compressed array has m+1 elements so auxiliary memory is \(O(m)\).

## 20. Lesson completion criteria

You have mastered dimension reduction and rolling arrays when you can:

- Read a state transition formula to identify live values.
- Choose the number of rows or layers to keep based on dependency lag.
- Use two rows and swap roles after each layer.
- Update one row with the appropriate increasing or decreasing order.
- Explain via invariants the meaning of old values and new values.
- Properly compress grid path DP.
- Distinguish traversal directions of 0/1 knapsack and unbounded knapsack.
- Compress subset sum, LCS, and edit distance problems.
- Use an auxiliary variable to preserve the diagonal value.
- Use a circular buffer when the recurrence requires multiple previous layers.
- Distinguish storing optimal values from storing traceback information.
- Report time, DP memory, traceback memory, and other memory regions separately.

Dimension reduction succeeds when every future state still receives the exact predecessor values required by the state transition formula. Rolling arrays retain a few live layers; in-place updates reuse the same cell for old and new values, so traversal direction and auxiliary variables must be proven using invariants. By clarifying dependencies, last-use times, and traceback requirements, we can substantially reduce memory while preserving the results and computation time of dynamic programming.
