# Computing both time and space complexity for recursive algorithms

Analyzing a recursive algorithm requires answering two questions simultaneously: how much work the algorithm performs, and how much live data it must hold in memory at one time. These two quantities are related, yet neither can be inferred directly from the other.

Time is typically modeled using a recurrence relation summing the costs of child calls. Memory must be separated into at least three parts: stack memory for active calls, heap memory allocated and still retained, and total memory allocated over the entire execution. Cumulative allocation can be huge even when peak memory is small; conversely, an algorithm with few operations can still hold many intermediate arrays at the same time.

For instance, naive recursive Fibonacci has exponentially growing call counts, yet its stack depth grows only linearly with \(n\). Merge Sort takes \(\Theta(n\log n)\) time, \(\Theta(\log n)\) stack depth, and also requires auxiliary memory depending on how buffers are configured and child results are managed. Therefore, stating “recursion depth \(O(\log n)\)” alone is not enough to conclude total memory is \(O(\log n)\).

This lesson builds a method for jointly analyzing time and space: determining the call tree, deriving the time recurrence, finding the deepest path for stack depth, tracking live data for peak memory, distinguishing cumulative allocation from peak memory, and examining the effects of memoization, divide and conquer, tail recursion, and parallel recursion. The examples and exercises show how to explicitly state assumptions on execution order, frame size, heap allocation, and memory reuse.

This lesson belongs to the **Capstone Practice** chapter of module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When analyzing recursion, one must combine call counts, per-call cost, stack depth, live data, and practical measurement methods. There are no additional notes for this lesson.

## 1. Distinguishing the quantities to analyze

When a function calls itself, each invocation has its own state: parameters, local variables, return address, and execution-management metadata. These states are typically stored on the call stack or an equivalent runtime-managed structure.

In addition, a function may allocate arrays, nodes, objects, or buffers on the heap. Some data is freed immediately when the call returns; some is returned to the caller and continues to exist.

| Quantity | Meaning | Question |
|---|---|---|
| Time \(T(n)\) | Total work performed | How many operations/calls? |
| Work \(W(n)\) | Total work across all branches | What is the total node count in the call tree? |
| Depth \(D(n)\) | Simultaneous calls on the deepest path | How deep can the stack go? |
| Stack memory | Memory of active frames | How many frames coexist simultaneously? |
| Heap live memory | Heap data still referenced at a point in time | How much data is alive simultaneously? |
| Peak memory \(P(n)\) | Maximum simultaneous memory during execution | What is the peak memory usage? |
| Cumulative allocation \(A(n)\) | Total bytes allocated across the entire run | How many bytes did the allocator allocate? |

### 1.1. Total work is not depth

A recursion tree can have a huge number of nodes while having only a modest path length.

For instance, naive Fibonacci spawns two branches at most levels. The call count grows exponentially, yet at any point only one branch executes if the program runs sequentially. The remaining branches wait for the current call to finish.

Therefore:

- Total work counts all calls.
- Depth counts simultaneous calls along a single path.
- Stack memory is typically proportional to depth if frame size is bounded.
- Peak heap memory depends on which objects are alive at the same time.

### 1.2. Total allocation is not peak memory

Suppose each call creates a 1 KB buffer and frees it before returning. One million calls can produce around 1 GB of total allocations, yet if the buffers do not overlap in lifetime, peak heap can be close to 1 KB plus overhead.

Conversely, if each parent call retains its buffer while calling children, multiple buffers can stay alive simultaneously. Then peak memory can grow with depth or with the total size of active branches.

### 1.3. Memory scope

When reporting, state clearly whether you are counting:

- Only the algorithm's stack.
- Stack plus auxiliary heap created by the algorithm.
- The entire process, including runtime and libraries.
- Resident physical memory (RSS).
- Peak memory of the whole system or per worker.

These scopes are not interchangeable.

## 2. The call tree model

A call tree (recursion tree) represents each function invocation as a node. An edge from parent to child represents a recursive call made by the parent.

~~~text
             F(n)
           /      \
       F(n-1)    F(n-2)
       /   \        |
   ...     ...     ...
~~~

Each node can carry problem size, cost outside child calls, frame byte size, allocated objects, start/end timestamps, and execution order of child calls.

### 2.1. Counting nodes for time analysis

If each node has \(\Theta(1)\) cost, total time can share the order of the tree's node count. If a node of size \(m\) costs \(g(m)\), sum costs across all nodes:

\[
T(n)=\sum_{v\in\text{call tree}}g(size(v)).
\]

This is a general description; recurrence relations usually make computing the sum more efficient.

### 2.2. Finding the deepest path for stack analysis

Depth is the maximum number of nodes along a root-to-leaf path:

\[
D(n)=\max_{\text{root-to-leaf path}}\text{number of frames on path}.
\]

If each frame occupies at most \(c_f\) bytes and the runtime uses stack linear in active frames, we approximate:

\[
S_{\mathrm{stack}}(n)=\Theta(c_fD(n)).
\]

If \(c_f\) is constant, stack memory is \(\Theta(D(n))\). If frames hold local regions whose size depends on \(n\), one must sum the actual sizes of every frame along the path.

### 2.3. Unbalanced trees

If a call spawns subproblems of differing sizes \(n_1,\ldots,n_k\), depth is not the sum of branch depths. With sequential execution:

\[
D(n)=1+\max_iD(n_i).
\]

The max appears because branches run one after another; at any instant, only the active branch lies below the parent frame.

### 2.4. Branch count vs. concurrent calls

Branch count indicates work. Concurrent active branches determine how many frames and data objects are alive simultaneously.

With parallel recursion, multiple branches can be active at the same time. Then stack, heap, and active worker counts can be significantly larger than in the sequential version.

## 3. Formulating the time recurrence

For each recursive function, identify the cost outside child calls, number of child calls, size of each subproblem, stopping conditions, and post-call result-processing cost.

A general recurrence has the form:

\[
T(n)=g(n)+\sum_{i=1}^{k}T(n_i),
\]

where \(g(n)\) is the cost at the current call and \(n_i\) is each subproblem's size.

### 3.1. One child call

Binary search example:

\[
T(n)=T(n/2)+\Theta(1).
\]

The number of levels shrinking size from \(n\) down to 1 is \(\Theta(\log n)\), hence:

\[
T(n)=\Theta(\log n).
\]

### 3.2. Two equal child calls

Merge Sort example:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Each level has \(\Theta(n)\) total work, and there are \(\Theta(\log n)\) levels:

\[
T(n)=\Theta(n\log n).
\]

### 3.3. Two child calls decreasing by one

Naive Fibonacci:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

Call count grows exponentially, with solution of order \(\Theta(\varphi^n)\), where \(\varphi=(1+\sqrt5)/2\). A common simple bound is \(O(2^n)\).

### 3.4. Do not forget work outside calls

A function can make a single recursive call and still spend significant time inside each frame.

~~~text
PROCESS(A, n):
    if n <= 1:
        return

    scan all n elements of A
    PROCESS(A, n / 2)
~~~

Recurrence:

\[
T(n)=T(n/2)+\Theta(n)=\Theta(n).
\]

Counting only the \(\Theta(\log n)\) depth would underestimate running time.

## 4. Stack depth recurrence

Depth counts active calls, not total calls.

With a single child branch of size \(n/b\):

\[
D(n)=D(n/b)+1,\qquad D(1)=1.
\]

Therefore:

\[
D(n)=\Theta(\log_b n).
\]

With two branches executed sequentially:

~~~text
F(n):
    if n <= 1:
        return

    F(n / 2)
    F(n / 2)
~~~

We have:

\[
D(n)=1+D(n/2)=\Theta(\log n),
\]

not \(2D(n/2)\). After the first branch finishes, its frames are popped from the stack before the second branch starts.

### 4.1. One linear branch

~~~text
COUNTDOWN(n):
    if n == 0:
        return

    COUNTDOWN(n - 1)
~~~

\[
D(n)=D(n-1)+1=\Theta(n).
\]

If each frame has constant size, stack memory is \(\Theta(n)\).

### 4.2. Tail recursion

~~~text
COUNTDOWN(n):
    if n == 0:
        return

    COUNTDOWN(n - 1)
~~~

The recursive call is the function's final operation, so structurally this is tail recursion. Some compilers/runtimes can transform it into a loop and keep \(O(1)\) stack, yet tail-call optimization is not guaranteed in every language or configuration.

Without tail-call optimization, depth remains \(\Theta(n)\). Analysis must match the specified execution environment rather than assuming the runtime optimizes it away.

### 4.3. Multiple sequential branches

With:

~~~text
TREE(n):
    if n <= 1:
        return

    TREE(n / 2)
    TREE(n / 3)
~~~

Depth:

\[
D(n)=1+\max(D(n/2),D(n/3)).
\]

The \(n/2\) branch creates the deepest path, so \(D(n)=\Theta(\log n)\).

## 5. Stack memory and frame size

A frame can hold parameters, local variables, pointers or references, return address, saved registers, runtime metadata, padding, and data for debugging or exceptions.

Let \(F(n)\) be the frame size of a call handling a problem of size \(n\). Stack memory along the deepest call path is roughly:

\[
S_{\mathrm{stack}}(n)
=
\max_{\text{path}}
\sum_{v\in\text{path}}F(size(v)).
\]

If every frame has size \(\Theta(1)\), the formula simplifies to:

\[
S_{\mathrm{stack}}(n)=\Theta(D(n)).
\]

### 5.1. Frame containing a local array

~~~text
RECURSIVE_COPY(A, n):
    local B[n]

    if n <= 1:
        return

    RECURSIVE_COPY(A, n / 2)
~~~

If each frame keeps array \(B[n]\) throughout its child call, total stack/local storage along the path is:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

Even though depth is only \(\Theta(\log n)\), frame memory is not \(O(\log n)\).

### 5.2. Frame containing pointers to the heap

A frame holding an 8-byte pointer does not mean all pointed-to data costs only 8 bytes. Heap regions must be accounted for separately, determining whether those regions stay alive while child calls run.

### 5.3. Recursion and stack overflow risk

If depth grows linearly with \(n\), the stack can hit the runtime limit before the algorithm finishes. The practical threshold depends on frame size, stack limit, runtime, and operating system.

Asymptotic analysis only indicates trend. Predicting exact thresholds requires measuring or calculating frame size in the target environment.

## 6. Heap memory, live data, and peak memory

The heap holds dynamically allocated regions. An allocated region may be freed before the call finishes, held by the current frame, returned to the caller, shared across calls, or stored in a cache/memoization table.

Peak memory is the maximum memory held simultaneously at any moment. Computing it requires modeling allocation and deallocation timing.

### 6.1. Lifetime rules

An object allocated in a parent call and still referenced when the parent calls a child coexists with data of the child branch.

An object created only after the child call completes does not overlap in lifetime with temporary objects of that branch if they have already been freed.

### 6.2. Peak heap of sequential branches

If a function processes two sequential branches and each branch uses at most \(H(n/2)\) auxiliary memory, the auxiliary heaps of the two branches do not necessarily add up. If the first branch is fully freed before the second starts, peak can be near:

\[
H(n)=H(n/2)+O(1)
\]

plus any objects still held by the parent.

If the first branch's result must be retained while running the second branch, add the live result's memory to the second branch's peak.

### 6.3. Allocating before child calls

~~~text
SOLVE(n):
    if n <= 1:
        return

    temp = allocate(n)

    SOLVE(n / 2)
    SOLVE(n / 2)

    free(temp)
~~~

Parent frames' buffers stay alive across both child calls. Along the deepest path, buffer sizes can be:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

If allocations are not retained but freed before child calls, peak can be lower. Where allocation and deallocation happen therefore matters greatly.

### 6.4. Allocating after child calls

~~~text
SOLVE(n):
    if n <= 1:
        return

    SOLVE(n / 2)
    SOLVE(n / 2)

    temp = allocate(n)
    combine(temp)
    free(temp)
~~~

The \(n\)-sized buffer appears only after both branches finish. If buffers inside branches are freed when their branches end, they do not necessarily overlap with the parent's buffer.

## 7. Cumulative allocation vs. peak memory via example

Consider an algorithm creating a buffer of size \(n\) at each node of a balanced binary tree, then freeing the buffer before returning. Suppose all nodes at level \(i\) have problem size \(n/2^i\).

Total bytes allocated:

\[
A(n)
=
\sum_{i=0}^{\log n}
2^i\cdot\Theta(n/2^i)
=
\Theta(n\log n).
\]

However, if child calls run sequentially and each parent's buffer stays alive during child calls, peak along a deepest path is:

\[
P(n)
=
\Theta\left(
n+\frac n2+\frac n4+\cdots
\right)
=
\Theta(n).
\]

Hence:

- Cumulative allocation: \(\Theta(n\log n)\).
- Peak live buffer memory: \(\Theta(n)\).
- Stack depth: \(\Theta(\log n)\), if frames are constant-sized.

Three different results describe three distinct aspects.

### 7.1. When child results are retained

If each node retains the results of both branches to combine them, total live result data can depend on representation and memory ownership.

For example, if each branch returns an array proportional to subproblem size and the parent holds both arrays until creating a new result, peak may still be \(\Theta(n)\) at a single level, yet constants and allocation count increase.

If intermediate results are copied and held across multiple levels, peak can be higher. One must map out each buffer's lifetime before concluding.

## 8. Example 1: recursive factorial

~~~text
FACTORIAL(n):
    if n <= 1:
        return 1

    return n * FACTORIAL(n - 1)
~~~

### 8.1. Time

Each call performs one multiplication and one child call:

\[
T(n)=T(n-1)+\Theta(1).
\]

Therefore:

\[
T(n)=\Theta(n).
\]

### 8.2. Stack depth

Each call pushes one more frame until \(n=1\):

\[
D(n)=D(n-1)+1=\Theta(n).
\]

### 8.3. Space

If each frame has constant size and there is no heap allocation:

\[
S_{\mathrm{stack}}(n)=\Theta(n),
\qquad
H(n)=O(1).
\]

Peak auxiliary memory of the algorithm is \(\Theta(n)\) due to the stack.

### 8.4. Comparison with iteration

~~~text
FACTORIAL_ITERATIVE(n):
    result = 1

    for i from 2 to n:
        result = result * i

    return result
~~~

Time remains \(\Theta(n)\), yet auxiliary space is \(\Theta(1)\) with fixed-word arithmetic. If the result is a big integer, one must also account for the integer's byte length growing with \(n\).

Lesson: the same time order does not imply the same space order.

## 9. Example 2: naive recursive Fibonacci

~~~text
FIB(n):
    if n <= 1:
        return n

    return FIB(n - 1) + FIB(n - 2)
~~~

### 9.1. Time

Call-count recurrence:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

The solution grows exponentially:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

A simple upper bound is \(O(2^n)\).

### 9.2. Stack depth

The longest branch is the chain \(FIB(n-1),FIB(n-2),\ldots\). Thus:

\[
D(n)=D(n-1)+1=\Theta(n).
\]

### 9.3. Space

If each frame has constant size:

\[
S_{\mathrm{stack}}(n)=\Theta(n).
\]

Without creating large heap objects, peak auxiliary memory is \(\Theta(n)\), even though time is exponential.

### 9.4. Why is the stack not exponential?

The two child calls execute sequentially. Branch \(FIB(n-1)\) finishes before branch \(FIB(n-2)\) of the same parent frame is called. The tree has exponentially many nodes, yet not all tree frames sit on the stack simultaneously.

## 10. Example 3: Fibonacci with memoization

~~~text
FIB_MEMO(n, memo):
    if n <= 1:
        return n

    if memo[n] is known:
        return memo[n]

    memo[n] = FIB_MEMO(n - 1, memo)
             + FIB_MEMO(n - 2, memo)

    return memo[n]
~~~

### 10.1. Time

Each state \(0,\ldots,n\) is computed at most once. Once computed, repeat calls just look up the table.

\[
T(n)=\Theta(n).
\]

### 10.2. Memo memory

The table stores \(n+1\) values:

\[
M_{\mathrm{memo}}(n)=\Theta(n).
\]

### 10.3. Stack

Computing states for the first time still follows a deep branch down to \(n=0\):

\[
D(n)=\Theta(n).
\]

Thus total auxiliary space covering memo and stack is:

\[
P(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

Memoization reduces time from exponential to linear at the cost of linear extra space.

### 10.4. Bottom-up

~~~text
FIB_BOTTOM_UP(n):
    if n <= 1:
        return n

    prev2 = 0
    prev1 = 1

    for i from 2 to n:
        current = prev1 + prev2
        prev2 = prev1
        prev1 = current

    return prev1
~~~

With fixed-word arithmetic:

\[
T(n)=\Theta(n),\qquad M(n)=\Theta(1).
\]

If accounting for the bit size of Fibonacci numbers, each addition is no longer \(O(1)\). The bit length of \(F_n\) is \(\Theta(n)\), so large-integer arithmetic cost must be modeled separately.

## 11. Example 4: recursive binary search

~~~text
BINARY_SEARCH(A, left, right, key):
    if left > right:
        return NOT_FOUND

    mid = left + (right - left) / 2

    if A[mid] == key:
        return mid

    if key < A[mid]:
        return BINARY_SEARCH(A, left, mid - 1, key)

    return BINARY_SEARCH(A, mid + 1, right, key)
~~~

### 11.1. Time

Each call continues on only one half:

\[
T(n)=T(n/2)+\Theta(1)=\Theta(\log n).
\]

### 11.2. Stack

Depth:

\[
D(n)=D(n/2)+1=\Theta(\log n).
\]

Each frame holds a constant-sized set of variables and indices:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n).
\]

### 11.3. Heap

If array \(A\) is passed by reference and not copied, the algorithm needs no significant auxiliary heap:

\[
H(n)=O(1).
\]

If each call copies half the array, time and space will differ. One must read the exact semantics of array slicing in the language used.

## 12. Example 5: Merge Sort

~~~text
MERGE_SORT(A):
    n = length(A)

    if n <= 1:
        return A

    mid = n / 2
    left = MERGE_SORT(copy(A[0..mid)))
    right = MERGE_SORT(copy(A[mid..n)))

    return MERGE(left, right)
~~~

### 12.1. Time

Two branches have sizes around \(n/2\), and the merge step takes \(\Theta(n)\):

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

### 12.2. Stack depth

The two branches are called sequentially. Depth is:

\[
D(n)=1+D(n/2)=\Theta(\log n).
\]

With constant frames:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n).
\]

### 12.3. Auxiliary array memory

Merge needs an output buffer. In standard implementations, simultaneous auxiliary memory is \(\Theta(n)\) if a reusable buffer is used.

If each call copies subarrays, copies can coexist along the recursion path. Total copy size along a deepest path has the form:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

If the implementation keeps both branches' result arrays before merging, sum the sizes of live results; at each level the total size of subarrays remains proportional to \(n\).

### 12.4. Total allocation

If each node allocates a new array proportional to node size, total allocation across the whole tree can be:

\[
\Theta(n\log n).
\]

A reused buffer can reduce allocations and allocator pressure, though peak auxiliary space remains \(\Theta(n)\).

### 12.5. Conclusion for Merge Sort

For a standard implementation:

- Time: \(\Theta(n\log n)\).
- Stack: \(\Theta(\log n)\).
- Peak auxiliary space: \(\Theta(n)\).
- Total allocation: depends on buffer strategy; can be \(\Theta(n\log n)\) if allocating at many nodes.

Do not report memory as \(O(\log n)\) merely because the recursion tree has logarithmic depth.

## 13. Example 6: binary tree traversal

~~~text
TREE_SUM(node):
    if node == null:
        return 0

    left_sum = TREE_SUM(node.left)
    right_sum = TREE_SUM(node.right)

    return node.value + left_sum + right_sum
~~~

Let \(N\) be the node count and \(h\) be tree height.

### 13.1. Time

Each node is visited once:

\[
T(N)=\Theta(N).
\]

### 13.2. Stack

Each root-to-leaf path has one call per node along that path:

\[
S_{\mathrm{stack}}=\Theta(h).
\]

- Balanced tree: \(h=\Theta(\log N)\).
- Skewed tree (list): \(h=\Theta(N)\).

### 13.3. Total memory

If the input tree already exists and is only referenced, the algorithm needs no node copying. Auxiliary memory is mainly the \(\Theta(h)\) stack, aside from a few local variables.

If the algorithm builds a list of nodes or stores intermediate results for the entire tree, add that heap portion.

### 13.4. Why must tree shape be stated?

Two trees with the same \(N\) nodes can have vastly different heights. Time remains \(\Theta(N)\) because every node is visited once, yet stack space can range from \(\Theta(\log N)\) to \(\Theta(N)\).

## 14. Example 7: DFS on a graph

~~~text
DFS(v):
    visited[v] = true

    for each u in adjacency[v]:
        if not visited[u]:
            DFS(u)
~~~

With an adjacency list, each vertex and edge is traversed a constant number of times:

\[
T(V,E)=\Theta(V+E).
\]

### 14.1. Recursion stack

In a graph with a path passing through \(V\) vertices:

\[
D(V)=O(V).
\]

Hence worst-case recursion stack is:

\[
S_{\mathrm{stack}}(V)=O(V)
\]

if each frame has constant size.

### 14.2. Visited memory

The visited array or set needs:

\[
M_{\mathrm{visited}}=\Theta(V).
\]

The graph's adjacency list needs \(\Theta(V+E)\), though if it is pre-existing input, separate input storage from DFS's auxiliary space.

### 14.3. Total auxiliary space

Excluding the input graph:

\[
M_{\mathrm{aux}}(V,E)=\Theta(V)
\]

for visited plus stack in the worst case.

### 14.4. Iterative DFS

Recursion can be replaced with an explicit stack. This does not automatically reduce the asymptotic space order, yet gives control over stack structure and avoids runtime call-stack limits.

## 15. Simultaneous analysis via a system of equations

For a recursive function, write multiple equations instead of cramming time and space into a single recurrence.

A practical model:

\[
\begin{aligned}
T(n)&=\text{total cost of all calls},\\
D(n)&=\text{maximum stack depth},\\
S(n)&=\text{total frames on deepest path},\\
H(n)&=\text{peak live heap},\\
A(n)&=\text{total bytes allocated}.
\end{aligned}
\]

For example, with sequential halving recursion where each node allocates a buffer of size \(n\) before calling children:

\[
\begin{aligned}
T(n)&=2T(n/2)+\Theta(n),\\
D(n)&=D(n/2)+1,\\
S(n)&=S(n/2)+\Theta(1),\\
H(n)&=H(n/2)+\Theta(n),\\
A(n)&=2A(n/2)+\Theta(n).
\end{aligned}
\]

It follows that:

\[
T(n)=\Theta(n\log n),\quad
D(n)=\Theta(\log n),\quad
S(n)=\Theta(\log n),
\]

\[
H(n)=\Theta(n),\qquad
A(n)=\Theta(n\log n).
\]

The equations for \(H,A\) here assume the parent's buffer is retained during child calls, each node creates its own \(\Theta(n)\) buffer, and buffers are freed when the call ends. If lifetimes differ, replace the memory recurrences accordingly.

### 15.1. Why does \(H(n)\) use one branch?

With two sequentially executed branches, the second branch's peak occurs after the first branch finishes. If the first branch's result is no longer retained, peak is not the sum of both branches' peaks.

### 15.2. Why does \(A(n)\) sum both branches?

Cumulative allocation counts every allocation across both branches, regardless of whether their lifetimes overlap. Therefore it sums allocation work of both branches.

### 15.3. When the first branch's result must be retained

If the first branch returns a structure of size \(R(n/2)\) and the parent holds that structure while running the second branch, peak must add the live result to the second branch's peak and parent frame. One descriptive form is:

\[
H(n)=R(n/2)+H(n/2)+O(1),
\]

after which one must still account for creating the final result and when the two child results are freed.

## 16. Parallel recursion and memory

If two branches run concurrently, both can hold stack and heap simultaneously.

~~~text
PARALLEL_SOLVE(n):
    if n <= 1:
        return

    spawn PARALLEL_SOLVE(n / 2)
    PARALLEL_SOLVE(n / 2)
    sync
~~~

Work may follow:

\[
W(n)=2W(n/2)+\Theta(1).
\]

Ideal dependency-path depth is \(\Theta(\log n)\), yet task count and concurrent memory depend on the scheduler, grain size, and worker count.

### 16.1. Worker stacks

Each worker has its own stack. With \(P\) workers, total stack can depend on worker count and per-worker depth. One cannot simply multiply every case by \(P\) if the scheduler reuses workers or stores task stacks differently.

### 16.2. Shared heap

Parallel branches can hold buffers simultaneously. If each branch creates a \(\Theta(n/2)\) buffer, both buffers can live together. With many tasks, peak heap can grow with the total data of active tasks.

### 16.3. Task overhead

Each task has metadata, closures, queue entries, and scheduler state. Splitting too finely can make total task overhead and memory exceed useful work.

### 16.4. Parallel cutoff

A practical strategy usually spawns tasks only when size exceeds a threshold \(g\). For \(n\le g\), solve sequentially to limit overhead.

Measure total work, span, wall time, spawned task count, active workers, peak memory, communication cost, and synchronization separately.

## 17. Memoization and time–space trade-offs

Memoization caches results of computed states to avoid recomputation.

If there are \(N_s\) states, each computed once, and each state needs \(O(1)\) work beyond dependencies, time is typically \(O(N_s+E_s)\), where \(E_s\) is the number of traversed dependencies.

Table memory is typically \(O(N_s)\), plus stack of the deepest recursion path.

### 17.1. States are not synonymous with input

A problem of size \(n\) can have many subproblem states. Determine the actual state count instead of assuming only \(n\).

For example, dynamic programming over two indices can have \(O(nm)\) states.

### 17.2. Bounded cache retention

If memoization uses a bounded cache with eviction, a state may be recomputed. Time can rise while memory stays bounded.

### 17.3. Memoization and stack depth

Memoization reduces recomputation, yet does not necessarily shrink the deepest recursion path. Memoized Fibonacci still has \(O(n)\) depth when recursing from \(n\) down to 0.

### 17.4. Bottom-up and space optimization

If each state depends only on a few previous states, only the required rows or variables need to be kept. For instance, 1D DP can drop space from \(O(n)\) to \(O(1)\) or from \(O(nm)\) to \(O(m)\), depending on dependencies.

## 18. Tail recursion and conversion to iteration

Tail recursion occurs when the recursive call is the very last action before returning.

~~~text
SUM_TAIL(n, acc):
    if n == 0:
        return acc

    return SUM_TAIL(n - 1, acc + n)
~~~

If the runtime supports tail-call optimization and applies it to this call, the current frame can be reused. Stack can then be \(O(1)\).

If not, frame count remains \(\Theta(n)\).

### 18.1. Converting to a loop

~~~text
SUM_ITERATIVE(n):
    acc = 0

    while n > 0:
        acc = acc + n
        n = n - 1

    return acc
~~~

The loop has:

\[
T(n)=\Theta(n),\qquad S(n)=\Theta(1).
\]

### 18.2. Tail recursion does not automatically reduce time

Tail-call optimization can shrink stack space yet does not reduce computation steps. A tail-recursive algorithm can still take \(\Theta(n)\) time.

### 18.3. Conversions must preserve semantics

When replacing recursion with a loop or explicit stack, preserve traversal order, post-child result processing order, error/exception behavior, local state per frame, stopping rules, and boundary conditions.

## 19. Memory counts for common recursion patterns

| Pattern | Typical time | Stack depth | Typical auxiliary space |
|---|---:|---:|---:|
| One branch decreasing by 1 | \(\Theta(n)\) if each frame \(O(1)\) | \(\Theta(n)\) | \(\Theta(n)\) stack |
| One branch shrinking by ratio | \(\Theta(\log n)\) if each frame \(O(1)\) | \(\Theta(\log n)\) | \(\Theta(\log n)\) stack |
| Two sequential halving branches, \(O(n)\) work/node | \(\Theta(n\log n)\) | \(\Theta(\log n)\) | log stack; heap depends on buffers |
| Naive Fibonacci | \(\Theta(\varphi^n)\) | \(\Theta(n)\) | \(\Theta(n)\) stack |
| Memoized Fibonacci | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) memo + stack |
| Binary tree traversal | \(\Theta(N)\) | \(\Theta(h)\) | \(\Theta(h)\) stack |
| Recursive DFS | \(\Theta(V+E)\) | \(O(V)\) | \(O(V)\) stack + visited |
| Parallel recursion | depends on work/span | depends on scheduler | concurrent stack/task/heap |

This table assumes constant-sized frames unless noted otherwise. Pre-existing input storage is excluded from auxiliary space.

## 20. Workflow for analyzing both time and space

Apply the following workflow to any recursive function.

1. **Identify input size.** State clearly whether \(n\) represents element count, node count, depth, bit count, or another quantity. Keep multiple parameters separate.
2. **Identify child calls.** Record branch count and each branch's size. If branches depend on data, analyze worst-case, best-case, or expected-case as required.
3. **Write the time recurrence.** Sum current-frame cost and all branches' times: \(T(n)=g(n)+\sum_iT(n_i)\).
4. **Find the deepest call path.** For sequential branches, use \(D(n)=1+\max_iD(n_i)\).
5. **Measure frame size.** Identify local variables, local arrays, pass-by-value or pass-by-reference parameters, and runtime data.
6. **List heap allocations.** For each allocated region, record size, creating call, creation time, reference holders, deallocation time, and cross-branch sharing.
7. **Compute peak live memory.** Determine which regions coexist at the worst moment. For sequential branches, do not add peaks of non-overlapping branches; keep parent data and live child results.
8. **Compute cumulative allocation separately.** Sum all bytes allocated across the whole tree. Do not use this in place of peak memory.
9. **Account for parallelism and runtime.** If spawn, threads, tasks, GC, JIT, or tail-call optimization are involved, state the execution model explicitly.
10. **Present results by scope.** Report time/work, stack, peak heap, total auxiliary peak, cumulative allocation, and input storage if needed.
11. **Verify via empirical measurement.** Use profilers or runtime tools to inspect trends in \(n\). Empirical measurements validate a specific implementation's behavior; they do not replace asymptotic proof.

## 21. Synthesis example: comparing three ways to sum integers

Compute:

\[
S(n)=1+2+\cdots+n.
\]

### 21.1. Linear recursion

~~~text
SUM_RECURSIVE(n):
    if n <= 0:
        return 0

    return n + SUM_RECURSIVE(n - 1)
~~~

- Time recurrence: \(T(n)=T(n-1)+\Theta(1)\).
- Time: \(\Theta(n)\).
- Depth: \(\Theta(n)\).
- Stack: \(\Theta(n)\).
- Auxiliary heap: \(O(1)\), if no extra allocations occur.

### 21.2. Direct formula

~~~text
SUM_FORMULA(n):
    return n * (n + 1) / 2
~~~

With fixed-word arithmetic, operation count is constant:

- Time: \(\Theta(1)\).
- Auxiliary space: \(\Theta(1)\).

If \(n\) has many bits, multiplication cost depends on bit count; fixed-word RAM no longer fully captures the cost.

### 21.3. Loop

~~~text
SUM_LOOP(n):
    total = 0

    for i from 1 to n:
        total = total + i

    return total
~~~

- Time: \(\Theta(n)\).
- Auxiliary space: \(\Theta(1)\).

### 21.4. Comparison

| Method | Time | Auxiliary stack | Auxiliary heap |
|---|---:|---:|---:|
| Linear recursion | \(\Theta(n)\) | \(\Theta(n)\) | \(O(1)\) |
| Formula | \(\Theta(1)\) | \(O(1)\) | \(O(1)\) |
| Loop | \(\Theta(n)\) | \(O(1)\) | \(O(1)\) |

The table assumes fixed-word arithmetic. With big integers, cost must be measured by bit length.

## 22. Empirical measurement to cross-check analysis

Good measurement must clearly specify memory metrics.

### 22.1. Useful metrics

- Peak stack or stack limit if provided by the runtime.
- Peak RSS.
- Heap peak.
- Allocation bytes.
- Allocation count.
- GC count and pauses.
- Function call count.
- Wall time and CPU time.

### 22.2. Varying input size

Run across multiple \(n\), e.g., growing geometrically. Observe:

- Does time grow roughly linearly, \(n\log n\), or exponentially?
- Does stack peak grow as \(n\) or \(\log n\)?
- Does heap peak grow with input size or state count?
- Do allocation bytes grow faster than peak memory?

Do not infer asymptotic order from only two or three data points. Sufficient size range and workload variety are needed.

### 22.3. Controlling conditions

- Use the same machine and runtime.
- Record compiler flags.
- Warm up if JIT is present.
- Run multiple iterations.
- Measure cold-start separately when needed.
- Ensure profiler overhead does not distort one implementation more than another.
- Verify output correctness before comparing speed.

### 22.4. Tools and limitations

Profilers may report allocation bytes without necessarily reporting exact peak live memory. RSS includes runtime, stack, heap, libraries, and page cache in OS-dependent ways. Understand each tool's metric definition before comparing.

## 23. Common mistakes

- **Using call count in place of stack depth.** A tree can have many nodes yet only moderate path depth.
- **Adding depths of sequential branches.** Stack depth takes the deepest branch, not the sum of all branches.
- **Equating stack with total auxiliary space.** Heap allocations can exceed stack usage.
- **Equating total allocation with peak memory.** Total allocation counts freed regions too.
- **Ignoring buffer lifetimes.** Parent objects retained during child calls raise peak usage.
- **Assuming every frame has constant size.** Local arrays depending on \(n\) can make stack storage grow sharply.
- **Ignoring live child results.** Parents may hold one or more results while processing another branch.
- **Assuming two-branch recursion always doubles stack.** Sequentially, depth uses max; in parallel, concurrency must be modeled.
- **Assuming memoization only reduces time.** Memo tables consume space.
- **Assuming memoization shrinks stack depth.** The initial call chain can still be linearly deep.
- **Assuming tail-call optimization always exists.** Check compiler/runtime behavior.
- **Ignoring big-integer arithmetic.** Addition/multiplication are no longer \(O(1)\) as bit count grows.
- **Mis-scoping input storage.** State explicitly whether input memory is counted.
- **Using RSS as the sole proxy for algorithm heap.** RSS includes many unrelated components.
- **Measuring a single input size.** Insufficient to confirm growth trends.
- **Reading allocated bytes as live bytes.** The two metrics mean different things.
- **Omitting task overhead in parallel recursion.** Task metadata and scheduler overhead can be significant.
- **Failing to check skewed trees.** Tree height can be linear even for fixed node counts.
- **Omitting execution assumptions.** Conclusions depend on call order, buffer sharing, deallocation, and worker count.

## 24. Self-check exercises

1. Distinguish total work and stack depth of a call tree.
2. Is the depth of a function calling two sequential branches computed by sum or max?
3. Write the time recurrence for recursive binary search.
4. Write the stack depth recurrence for binary search.
5. Why does naive Fibonacci take exponential time yet linear stack?
6. Compute time, stack, and memo memory of memoized Fibonacci.
7. What are the time, stack, and peak auxiliary space of Merge Sort in a standard implementation?
8. Why can Merge Sort's total allocation be \(\Theta(n\log n)\) while peak auxiliary memory is \(\Theta(n)\)?
9. For traversing a tree with \(N\) nodes and height \(h\), what are the time and stack?
10. How deep can recursive DFS go on a graph?
11. If each frame holds an array of size \(n/2^i\) along the deep path, what is the order of total storage?
12. Distinguish peak live memory and cumulative allocation.
13. How does a buffer allocated before child calls and freed after children finish affect peak?
14. How does a buffer allocated only after both child calls finish differ in lifetime?
15. Why can two parallel branches increase peak memory?
16. Does tail recursion always use \(O(1)\) stack? Why?
17. Why can memoization increase memory while reducing time?
18. List the system of equations to form when analyzing time, stack, heap, and allocation simultaneously.
19. Name at least four empirical metrics for checking recursive memory analysis.
20. Analyze time and space of TREE_SUM on balanced and skewed trees.

**Suggested answers**

1. Work is the total cost across all nodes; stack depth is the number of frames on the deepest root-to-leaf path.
2. Max of the branches plus one parent frame, because the first branch finishes before the second branch starts.
3. \(T(n)=T(n/2)+\Theta(1)=\Theta(\log n)\).
4. \(D(n)=D(n/2)+1=\Theta(\log n)\).
5. The Fibonacci tree has exponentially many nodes, yet branches run sequentially; the deepest path has length \(\Theta(n)\).
6. Time \(\Theta(n)\), stack \(\Theta(n)\), memo table \(\Theta(n)\), total auxiliary \(\Theta(n)\).
7. Time \(\Theta(n\log n)\), stack \(\Theta(\log n)\), peak auxiliary buffer \(\Theta(n)\) in standard implementations.
8. Allocation is summed across all nodes and levels; peak counts only regions alive simultaneously.
9. Time \(\Theta(N)\), stack \(\Theta(h)\).
10. Up to \(O(V)\) frames in a graph with a deep path through \(V\) vertices.
11. \(n+n/2+n/4+\cdots=\Theta(n)\).
12. Peak is maximum simultaneous memory; cumulative is total bytes ever allocated over the run.
13. The parent buffer remains alive during child calls, so it must be added to the deep branch's peak.
14. It does not overlap with branch execution if branch data has been freed; peak can be lower.
15. Multiple branches hold stacks and heaps simultaneously rather than sequentially.
16. No; only when the compiler/runtime supports and actually applies tail-call optimization.
17. The table storing state results requires additional memory.
18. \(T(n)\), \(D(n)\), \(S(n)\), \(H(n)\), \(A(n)\), together with lifetime assumptions.
19. Peak RSS, heap peak, allocation bytes/count, stack depth, GC pauses, wall time, CPU time.
20. Time \(\Theta(N)\) for both; stack \(\Theta(\log N)\) if balanced and \(\Theta(N)\) if skewed.

## 25. Key takeaways

Analyze recursive time by summing costs across all calls; analyze stack by the deepest call path; analyze heap by simultaneously live objects. Do not substitute tree node count for depth, and do not substitute total allocation for peak memory.

For sequential branches, depth uses max across branches. For parallel branches, multiple stacks and buffers can coexist. Frame size, buffer lifetimes, retained child results, memoization, and tail-call optimization can all alter space usage.

A complete report should separately state \(T(n)\), \(D(n)\), stack memory, peak heap, cumulative allocation, and input storage scope. Then cross-check with a profiler across multiple input sizes. This approach reveals how much work an algorithm performs, how much data it retains simultaneously, and why those two quantities can grow at different rates.
