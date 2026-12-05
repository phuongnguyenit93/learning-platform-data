# Table memory and call stack overhead

Dynamic programming (DP) solves problems by identifying subproblem states, computing the result of each state, and reusing those results. Common implementations are recursion with memoization (top-down memoization) or iteration in dependency order (bottom-up tabulation). Both can compute the same set of states, but they use memory differently.

In top-down DP, the program stores state results in a memoization table or map while creating call frames on the stack as it recurses deeper. In bottom-up DP, the program typically stores a result table but uses loops instead of recursive calls, so no deep call stack is needed. If we look only at the size of the DP table, we can miss a significant portion of memory used by the recursive approach. Conversely, if we count only recursion depth, we can underestimate the memory needed to store already computed states.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, focusing on analyzing correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The learning scope also integrates lower bounds, computational hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. This lesson explains how to distinguish result table memory from call stack memory, how to compute peak memory, and how to reduce memory when keeping all states is unnecessary.

## 1. Two distinct memory sources in DP

A DP program can require multiple memory regions simultaneously. The two most important components are:

**Result table (DP table or memo table):** stores computed values for states to avoid recomputation. The table can be a one-dimensional array, matrix, multidimensional array, hash table, or a sparse structure.

**Call stack:** stores information for functions currently executing and not yet returned. Each call typically has a frame containing parameters, local variables, a return address, and other execution information.

Besides these two components, the program may also need:

- Input data.
- Auxiliary arrays or structures used for state transitions.
- Memory storing paths or decisions to reconstruct the solution.
- Output results.
- Memory managed by the runtime, interpreter, or allocator.

A simple model:

\[
S_{\text{peak}}
\approx
S_{\text{input}}
+S_{\text{DP}}
+S_{\text{stack}}
+S_{\text{aux}}
+S_{\text{output}}.
\]

This is a decomposition for analysis; in practice, some regions may be freed or reused before other regions reach their maximum size. To estimate peak memory more accurately, we need to examine when regions coexist.

## 2. Counting DP table memory

Suppose a DP has \(N\) states and each state stores a value of fixed size. Then:

\[
S_{\text{DP}}=\Theta(N).
\]

If the table has \(r\) dimensions with sizes \(n_1,n_2,\ldots,n_r\) respectively, the number of cells is:

\[
N=\prod_{i=1}^{r}n_i.
\]

For example:

- A one-dimensional table with \(n+1\) cells: \(O(n)\) memory.
- A two-dimensional table \((n+1)\times(m+1)\): \(O(nm)\) memory.
- A three-dimensional table \((n+1)(m+1)(k+1)\): \(O(nmk)\) memory.

Indices often need an extra row or column for base states, but adding 1 does not change the asymptotic order when sizes are large.

### 2.1. Number of states may differ from number of computed states

A problem may define \(O(nm)\) states, yet top-down only visits a fraction of them. If a hash table is used and entries are created only when a state is requested, actual memory can be proportional to the number of reachable states \(R\):

\[
S_{\text{memo}}=O(R),\qquad R\le(n+1)(m+1).
\]

Conversely, bottom-up typically allocates the table across the entire state domain before filling results, so it may use \(O(nm)\) memory even when some states are unnecessary.

A sparse table can save memory when only a small fraction of states is accessed, but each entry usually carries extra overhead for keys, pointers, metadata, and hash structure. A dense array may use fewer bytes per state and have better memory locality.

### 2.2. Size of each cell

An \(O(N)\) analysis typically assumes each cell occupies a fixed amount of memory, such as a fixed-width integer. If the value is an arbitrary-precision integer, the number of bits needed can grow with input size.

In that case, we should separate:

\[
S_{\text{DP}}
=
\text{number of states}
\times
\text{average bits per value}.
\]

For example, if there are \(N\) values and each value can require \(B\) bits, data memory is \(O(NB)\) bits. The word-RAM model typically counts a machine word as one unit, but for big integers or long strings, the actual number of bits must be considered.

## 3. Counting call stack memory

If each recursive call needs a frame of size \(O(1)\), and the maximum recursion depth is \(D(n)\), then:

\[
S_{\text{stack}}=O(D(n)).
\]

Depth is the number of calls active simultaneously along one execution branch. It differs from the total number of calls made by the algorithm.

For example, an algorithm may make millions of sequential calls where each call returns before the next starts; then the stack depth can be small. Conversely, a linear recursion chain with \(n\) nested calls will need \(O(n)\) frames on the stack.

We must also check the size of each frame. If a call creates an \(O(n)\) array copy, holds a large buffer, or stores an auxiliary structure, stack memory can exceed \(O(D(n))\) under the constant-frame assumption.

## 4. Fibonacci example: memo table and stack

The Fibonacci sequence is defined as:

\[
F(0)=0,\qquad F(1)=1,
\]

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge2.
\]

### 4.1. Direct recursion without memoization

~~~text
FIB-NAIVE(n):
    if n <= 1:
        return n

    return FIB-NAIVE(n - 1) + FIB-NAIVE(n - 2)
~~~

This approach repeatedly calls many states. Time grows exponentially, typically bounded by \(O(\varphi^n)\), where \(\varphi\) is the golden ratio.

However, stack memory is not \(O(\varphi^n)\). The maximum depth of a call chain is \(n\), so the stack needs \(O(n)\) memory if each frame has constant size. The total number of calls is exponential, but they do not reside on the stack at the same time.

### 4.2. Top-down with memoization

~~~text
memo = array of n + 1 entries, initially UNKNOWN

FIB(n):
    if n <= 1:
        return n

    if memo[n] is known:
        return memo[n]

    memo[n] = FIB(n - 1) + FIB(n - 2)
    return memo[n]
~~~

Each state \(F(i)\) is computed at most once. There are \(n+1\) states, so:

- Time: \(O(n)\).
- Memo table: \(O(n)\).
- Call stack: \(O(n)\), because the first branch can go from \(n\) down to 1.
- Total auxiliary memory: \(O(n)\).

The memo table and stack coexist while the algorithm recurses deeper into calls. Since both are \(O(n)\), the sum is still \(O(n)\), but the memory factor can be nearly doubled or larger depending on implementation.

### 4.3. Bottom-up using a table

~~~text
FIB-TABLE(n):
    dp = array of n + 1 entries
    dp[0] = 0

    if n >= 1:
        dp[1] = 1

    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

This approach has:

- Time: \(O(n)\).
- DP table: \(O(n)\).
- Call stack: \(O(1)\) because no recursion is used.
- Total auxiliary memory: \(O(n)\).

Switching from top-down to bottom-up eliminates the recursion stack while still keeping the entire result table.

### 4.4. Bottom-up keeping only two values

If only \(F(n)\) is needed, each step depends only on the two previous values:

~~~text
FIB-ROLLING(n):
    if n == 0:
        return 0

    previous = 0
    current = 1

    for i = 2 to n:
        next_value = previous + current
        previous = current
        current = next_value

    return current
~~~

This approach has \(O(n)\) time and \(O(1)\) auxiliary memory, because it keeps only the two most recent states and one temporary variable.

The full table is unnecessary if old results are not queried again and are not needed to reconstruct the solution.

## 5. Top-down: memo table and recursion depth are not the same

In top-down, the number of memoized states and the call depth measure two different things:

- The memo table depends on the number of states that have been computed and retained.
- The stack depends on the number of active calls along the deepest path.

Let \(R(n)\) be the number of computed states and \(D(n)\) be the maximum call depth. With each cell having fixed size:

\[
S_{\text{top-down}}=O(R(n)+D(n)).
\]

One should not assume \(R(n)=D(n)\). A state may have multiple substates, yet after one branch returns, the next branch is processed. The memo table accumulates results across many branches, whereas the stack only holds the current path.

### 5.1. Grid path example

Given a grid with \(n\) rows and \(m\) columns. From cell \((i,j)\), one can only move down or right. Count the number of paths from the top-left corner to cell \((n-1,m-1)\).

Define:

\[
D(i,j)=D(i-1,j)+D(i,j-1)
\]

with appropriate boundary conditions.

Top-down with memoization can be written as:

~~~text
COUNT(i, j):
    if i < 0 or j < 0:
        return 0

    if i == 0 and j == 0:
        return 1

    if memo[i][j] is known:
        return memo[i][j]

    memo[i][j] = COUNT(i - 1, j) + COUNT(i, j - 1)
    return memo[i][j]
~~~

If all states are visited:

- The memo table has \(O(nm)\) cells.
- Maximum depth does not exceed \(O(n+m)\), because each step decreases one coordinate by one.
- Total auxiliary memory is \(O(nm+n+m)=O(nm)\) for \(n,m\ge1\).

If only a small region of the grid is reachable, a memo hash table may store only visited states. However, the stack still depends on the deepest recursive path.

### 5.2. Bounding depth via the longest path

For top-down DP on a state graph without dependency cycles, recursive calls follow edges from a state to its substates. Stack depth does not exceed the number of states on a longest dependency path.

If every edge decreases a non-negative integer quantity \(r\) by at least one unit, and \(r\) initially does not exceed \(L\), depth is typically bounded by \(O(L)\).

For example, in the grid problem, the quantity \(i+j\) decreases by one at each backward step, so depth is \(O(n+m)\).

## 6. Bottom-up: removes the stack but does not necessarily shrink the table

Bottom-up computes states in an order where dependent states already have results. It usually replaces recursion with loops.

Benefits:

- No deep call stack is needed.
- Avoids the cost of creating and destroying many function frames.
- Memory access order can be contiguous and cache-friendly.
- Memory regions can be easily reused.

However, bottom-up does not automatically reduce the number of cells in the table. If the program still stores all states, memory remains \(O(N)\), where \(N\) is the number of states.

To reduce memory, one must prove that only a subset of old states is needed for subsequent steps. Only then can a rolling array, two rows, a deque, or a smaller structure be used.

## 7. Rolling array: keeping only the needed state layers

Suppose states in row \(i\) depend only on row \(i-1\). When computing the new row, there is no need to keep all previous rows.

For example, counting paths on a grid using two rows:

~~~text
previous = array of m entries, initialized to 0

for i = 0 to n - 1:
    current = array of m entries

    for j = 0 to m - 1:
        if i == 0 and j == 0:
            current[j] = 1
        else:
            from_top = previous[j] if i > 0 else 0
            from_left = current[j - 1] if j > 0 else 0
            current[j] = from_top + from_left

    previous = current

return previous[m - 1]
~~~

The full table requires \(O(nm)\) memory. Two rows require \(O(m)\) memory, while time remains \(O(nm)\).

A single row can be used if updated in the appropriate order:

~~~text
dp = array of m entries, initialized to 0

for i = 0 to n - 1:
    for j = 0 to m - 1:
        if i == 0 and j == 0:
            dp[j] = 1
        else:
            from_top = dp[j]
            from_left = dp[j - 1] if j > 0 else 0
            dp[j] = from_top + from_left

return dp[m - 1]
~~~

Here, before writing **dp[j]**, its old value is the state from the row above; **dp[j-1]** has already been updated in the current row. Because the inner loop goes from left to right, both dependency sources are preserved properly.

Memory drops to \(O(m)\). In exchange, the table no longer holds the results of every cell, so old states cannot be arbitrarily queried after completion.

## 8. Update order determines correctness when compressing tables

Compressing a DP table can make the algorithm incorrect if a value is overwritten before it is used.

For example, the 0/1 knapsack problem has \(n\) items, weights \(w_i\), values \(v_i\), and capacity \(W\). Set:

\[
dp[c]=\text{maximum value achievable with capacity at most }c.
\]

When processing item \(i\), the formula is:

\[
dp_{\text{new}}[c]
=\max(dp_{\text{old}}[c],
dp_{\text{old}}[c-w_i]+v_i).
\]

If using a one-dimensional array, capacity must be iterated in decreasing order:

~~~text
dp = array of W + 1 zeros

for each item (weight, value):
    for c = W down to weight:
        dp[c] = max(dp[c], dp[c - weight] + value)

return dp[W]
~~~

Iterating downward guarantees **dp[c - weight]** is still the value before processing the current item. Thereby, each item is used at most once.

If iterated upward, **dp[c - weight]** may have already been updated using the current item itself, causing an item to be used multiple times. Ascending order fits another variant, the unbounded knapsack where each item can be used unlimited times.

This is an example showing that saving memory must go hand in hand with proving dependencies and update order.

## 9. When do we need to keep the entire table?

Not every problem can compress memory down to a few rows. We may need the entire table when:

- Multiple states need to be queried after computation finishes.
- The optimal path or choices need to be reconstructed.
- A future state depends on many preceding layers.
- States are requested in an order that cannot be recreated once deleted.
- Intermediate results need to be inspected, cross-checked, or logged.

For example, the LCS (Longest Common Subsequence) table for two strings of lengths \(n\) and \(m\) typically requires \(O(nm)\) cells to store prefix lengths:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,& x_i=y_j,\\
\max(dp[i-1][j],dp[i][j-1]),& x_i\ne y_j.
\end{cases}
\]

If only the LCS length is needed, two rows can be used and memory reduced to \(O(\min(n,m))\) by setting the shorter dimension as the number of columns.

If a specific subsequence needs to be reconstructed, we must store additional information or use an appropriate reconstruction algorithm. One cannot delete the table and still assume every decision can be traced back as before.

## 10. Memory for solution reconstruction

A DP can return the optimal value without storing the path, but requiring solution reconstruction increases memory demand.

There are several options:

**Storing parent or direction tables:** each state additionally stores the choice leading from the previous state. Auxiliary memory is usually of the same order as the number of states, such as \(O(nm)\).

**Storing the entire value table:** after computation finishes, trace backward from the final state by comparing neighboring cells. A separate parent table is unnecessary in some problems, but the \(O(nm)\) table is still retained.

**Recomputing during traceback:** does not keep every decision, but may have to recompute parts of the DP, increasing time.

**Divide-and-conquer during reconstruction:** some algorithms can reconstruct the solution with lower memory by computing intermediate split points. For example, Hirschberg's variant reconstructs LCS in \(O(nm)\) time and \(O(\min(n,m))\) auxiliary memory instead of keeping the full table. This trades extra computation work to reduce memory.

When analyzing, one must state clearly whether the problem asks for "the optimal value" or "a specific optimal solution." The two requirements can have different memory complexities.

## 11. Recursion without memoization: stack versus total calls

A common mistake is inferring stack memory from the total number of recursive calls.

Consider direct recursive Fibonacci:

~~~text
FIB(n):
    if n <= 1:
        return n

    return FIB(n - 1) + FIB(n - 2)
~~~

The number of calls grows exponentially, yet the program executes depth-first: the **FIB(n - 1)** call must return before the **FIB(n - 2)** call of the current frame is executed. Maximum depth is only \(O(n)\).

Therefore:

- Time: exponential.
- Stack: \(O(n)\).
- Memo table: none.

When memoization is added:

- Time: \(O(n)\).
- Memo table: \(O(n)\).
- Stack: \(O(n)\).

The difference in time comes from not recomputing states, whereas the stack still depends on the structure of the deepest recursive path.

## 12. Recursion depth and stack overflow risk

Stack memory is not merely a quantity in Big-O notation. Operating systems and runtimes typically impose a limit on stack size. An algorithm with \(O(n)\) depth can hit stack overflow when \(n\) is large enough, even if the DP table still fits in RAM.

Consider:

- The size of each call frame.
- The process or runtime stack limit.
- The cost of passing parameters by value versus by reference.
- Whether local variables contain large arrays.
- Whether tail-call optimization is present.

One should not assume the compiler or runtime always eliminates tail-call frames. This optimization depends on the language, compiler, and execution mode. If depth can be very large, bottom-up is usually easier to control.

## 13. Dependency graph and execution schedule

DP can be modeled by a directed graph:

- Each vertex is a state.
- An edge \(u\to v\) represents that state \(u\) needs the result of state \(v\).
- A valid computation order must ensure dependent states already have results before the current state is computed.

Top-down uses recursion to follow dependency edges and a memo table to record completed states. Bottom-up chooses a topological order or a suitable loop order beforehand.

This graph helps separate two questions:

1. **How many states need to be stored?** This is a question about the DP table.
2. **How long is the deepest execution path?** This is a question about the stack in top-down.

A graph with many vertices whose longest path is short may need a large table but a shallow stack. Conversely, a long dependency chain may need a deep stack even if the number of states is only linear.

If the dependency graph has cycles, one must determine whether it is DP under a decreasing order. Simple memoization can loop infinitely if a state calls itself before being marked in progress. One needs to detect currently visited states or use a different model to solve the problem.

## 14. Comparison of top-down and bottom-up

| Criterion | Top-down + memoization | Bottom-up |
|---|---|---|
| State traversal | Via recursive calls | Via loops |
| Result table | Stores computed states | Usually stores the required state domain |
| Call stack | Yes, depends on depth | Usually \(O(1)\) |
| Unreachable states | May not be computed | May still allocate table entries for them |
| Dependency order | Driven by calls | Must determine a valid loop order |
| Memory compression capability | Possible, but harder in many problems | Usually convenient for rolling arrays |
| Stack overflow risk | Yes if recursion is deep | No DP recursion |
| Coordination overhead | Function calls, memo lookup | Loops and table access |

Neither approach is always better. Top-down is convenient when only a fraction of states is accessed or the recursive formula is natural. Bottom-up is suitable when there is a clear computation order and we need to control memory, avoid deep recursion, or compress the table.

## 15. Computing peak memory instead of mechanically summing Big-O

Total memory in a program can change over time. For example, when building a DP table:

1. Input remains in RAM.
2. DP table is allocated.
3. Recursion stack grows when going deeper.
4. Auxiliary tables or buffers are created when reconstructing the result.
5. Some regions are freed after computation finishes.

Peak memory is the maximum value of the sum of live regions at the same point in time:

\[
S_{\text{peak}}=\max_t S_{\text{live}}(t).
\]

If input is \(O(n)\), table is \(O(nm)\), stack is \(O(n+m)\), and output buffer is \(O(\min(n,m))\), we can write:

\[
S_{\text{peak}}=O(nm+n+m).
\]

For \(n,m\ge1\), this expression simplifies to \(O(nm)\), yet writing the separate components remains useful for finding optimizations. If the table can be compressed down to \(O(m)\), the stack or a copy of the input may become the next dominating part.

### 15.1. Lifetime of memory regions

Some ways to reduce memory:

- Reuse two row arrays instead of allocating a new row each iteration.
- Free the memo table when queries are no longer needed.
- Avoid keeping both normalized input and a copy if in-place processing is possible.
- Trace back after freeing regions that are no longer needed.
- Process in blocks if data is larger than RAM.

When optimizing, make sure not to free a data region still referenced by another state or call.

## 16. Empirical memory measurement

Asymptotic analysis shows growth trends, while empirical measurement helps estimate bytes and peak memory on a specific environment.

A useful measurement procedure:

1. Choose representative input sizes and gradually increase \(n\), \(m\).
2. Measure DP table memory separately, stack if tools support it, and total process RSS or working set.
3. Run top-down and bottom-up with the same data and specification.
4. Record the number of states actually computed, not just the number of allocated cells.
5. Measure initialization, computation, and solution reconstruction phases.
6. Repeat measurements to reduce noise from background processes and allocator state.
7. Clearly record the language, runtime, data types, and stack limit.

A measurement table may record:

| Size | States computed | DP memory | Max stack depth | Peak memory |
|---|---:|---:|---:|---:|
| \(n_1\) | ... | ... | ... | ... |
| \(n_2\) | ... | ... | ... | ... |
| \(n_3\) | ... | ... | ... | ... |

One should not infer complexity from a single measurement. Increase sizes and observe the trend: a two-dimensional table usually grows roughly proportional to \(nm\), while the stack can grow with the length of the longest dependency path.

## 17. Procedure for analyzing memory of a DP problem

When evaluating a dynamic programming solution, follow these steps:

1. **List the states.** Which parameters define each state?
2. **Count the state domain.** How many valid index combinations are there?
3. **Determine storage method.** Dense array, multidimensional table, hash map, or just a few variables?
4. **Compute table memory.** Number of states times size of each value and necessary metadata.
5. **If using recursion, compute depth.** Find the longest dependency path or a quantity that decreases at each call.
6. **Compute frame size.** Check whether each frame has large local variables or data copies.
7. **Add auxiliary memory.** Include input, output, parent tables, and temporary structures.
8. **Look for compression opportunities.** Identify which old states are no longer used after computing a new layer.
9. **Check reconstruction capability.** Does compressing the table lose information needed for the final solution?
10. **Estimate peak memory.** Consider simultaneously live regions and RAM/stack limits of the environment.

## 18. Common mistakes

- **Equating call count with stack memory.** Stack depends on concurrent depth, not total calls.
- **Counting only the DP table.** Top-down also has a call stack and call frames.
- **Assuming bottom-up always uses less memory.** If the full table is kept, memory is still proportional to the number of states.
- **Assuming memoization always needs a dense table.** A sparse map can be used if only a fraction of states is visited.
- **Ignoring hash table metadata.** A sparse table can cost more bytes per entry than a dense array.
- **Compressing a table without checking dependency order.** Can overwrite old states before they are used.
- **Failing to distinguish computing the value from reconstructing the solution.** Reconstruction may require a table or extra information.
- **Assuming tail-call optimization always exists.** Not every runtime optimizes tail calls.
- **Ignoring data copies in function frames.** Passing or copying arrays can make memory grow sharply.
- **Measuring memory only after completion.** Peak memory can occur mid-computation.
- **Counting every cell as one fixed word in every model.** Big integers or dynamic objects can require variable bytes depending on value.
- **Forgetting stack limits.** An algorithm with acceptable theoretical memory complexity can still overflow the stack in a specific runtime.

## 19. Self-check exercises

1. A DP has \(n+1\) states, each storing a fixed integer. How much memory does the table need?
2. A top-down memoization has \(R\) computed states and maximum recursion depth \(D\). How can auxiliary memory be bounded if each cell and each frame has constant size?
3. Why does direct recursive Fibonacci have an exponential number of calls yet only needs \(O(n)\) stack?
4. How much memory can top-down on an \(n\times m\) grid use for the table and stack?
5. If bottom-up LCS only needs the result length, why can memory be reduced from \(O(nm)\) to \(O(\min(n,m))\)?
6. In 0/1 knapsack, why must the capacity loop iterate downward when using a single DP array?
7. When can a memo hash table use less memory than a dense array?
8. Why can table compression lose solution reconstruction capability?
9. A recursive function has depth \(O(n)\), with each frame holding an \(O(n)\) local array. How high can a simple stack memory bound be?
10. How does peak memory differ from memory after the function finishes?

**Suggested answers**

1. \(O(n)\), because there are \(n+1\) cells and each cell has fixed size.
2. \(O(R+D)\), consisting of the memo table and call stack.
3. Branches are executed sequentially; the total number of calls is large, but only one deepest call path exists on the stack simultaneously.
4. Table \(O(nm)\), stack \(O(n+m)\); total is \(O(nm+n+m)\), usually simplified to \(O(nm)\) for \(n,m\ge1\).
5. Each row depends only on the previous row and the cell to the left of the current row, so only two rows need to be kept; set the shorter dimension as the number of columns.
6. Iterate downward so the state at smaller capacity is still the value before considering the current item, avoiding using an item multiple times.
7. When only a small fraction of the state domain is accessed; the map only creates entries for states actually needing computation.
8. Because old states may be the only information to trace back decisions or recreate the path.
9. It can reach \(O(n^2)\), because each frame holds \(O(n)\) data and there are \(O(n)\) frames simultaneously.
10. Peak memory is the highest usage at any point in time; after the function finishes, many temporary regions or the stack have already been freed.

## 20. Takeaways

The DP table and the call stack are two separate memory sources. The table depends on the number of stored states; the stack depends on active call depth and the size of each frame. In top-down, the two parts usually coexist. Bottom-up eliminates the recursion stack but reduces table memory only when we prove old state layers can be discarded.

To analyze accurately, count the number of states, size of each value, dependency path depth, reconstruction memory, and regions coexisting at peak time. Rolling arrays can sharply reduce memory, but the update order must preserve dependency relations. Choosing top-down or bottom-up should be based on state structure, the number of states actually needed, stack limits, and solution reconstruction requirements.
