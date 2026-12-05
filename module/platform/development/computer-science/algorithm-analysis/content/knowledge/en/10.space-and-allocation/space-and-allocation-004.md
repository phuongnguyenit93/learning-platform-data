# Call stack and maximum recursion depth

When a function calls itself, each incomplete call must retain information so that the program can resume after the child call returns. That information is usually stored in the **call stack**. Therefore, a recursive algorithm can use auxiliary memory even when each call only performs a few operations.

The key quantity for analyzing stack memory is the **maximum recursion depth**: the largest number of simultaneously active calls during a single execution. This quantity differs from the total number of calls that the algorithm generates. An algorithm can call a function millions of times sequentially while keeping only a small number of calls on the stack at the same time; conversely, a long chain of nested calls can cause the stack to grow linearly.

This lesson belongs to the **Computer Science Algorithm Analysis** course, focusing on analyzing the correctness, time, and memory of algorithms with respect to input size. We will learn how the call stack works, how to compute depth from recurrence relations, distinguish depth from the number of nodes in a recursion tree, and apply this to binary search, merge sort, Fibonacci, quicksort, and DFS.

After this lesson, you will be able to:

- Explain the information stored in a stack frame of a function call.
- Determine the maximum recursion depth from the longest nested call path.
- Set up and solve recurrence relations for recursion depth.
- Distinguish between the number of calls, recursion depth, and total auxiliary memory.
- Analyze the stack memory of recursive algorithms on differently structured data.
- Recognize the effects of tail-call optimization, parameter copying, and large local variables.
- Assess stack overflow risks and choose an appropriate implementation.

## 1. What information does the call stack store?

When a program calls a function, the execution system needs to remember where to return after the function finishes and the private state of that call. The information is usually organized into a **stack frame** (or activation record).

A frame may contain:

- The instruction address to resume at after the function returns.
- Parameters and local variables of the call.
- Certain registers or state that must be restored.
- Exception management information, local objects, or temporary data depending on the execution environment.

The exact structure depends on the language, compiler, architecture, and calling convention. In algorithm analysis models, we usually treat each call as having a fixed-size frame if the number and size of local data do not depend on the input.

### Example: nested calls

~~~text
function A():
    B()

function B():
    C()

function C():
    return

A()
~~~

When A calls B, A's frame must still remain so that A can continue after B returns. When B calls C, both A and B are still active. At the moment C is running, the stack has three frames:

~~~text
Top
+------------------+
| Khung của C      |
+------------------+
| Khung của B      |
+------------------+
| Khung của A      |
+------------------+
Bottom
~~~

When C returns, frame C is popped; then B continues. When B returns, frame B is popped; finally, A continues and finishes.

In a recursive program, the same function can appear multiple times on the stack, but each frame belongs to a separate invocation and has its own state.

## 2. What is maximum recursion depth?

A function call is said to be **active** if it has started but has not yet returned. The depth at a given point in time is the number of active call frames on the current call path, including the initial call.

The maximum recursion depth is the largest value of depth throughout a single run:

\[
D(x)=\max_{\text{time }t}
\{\text{number of active calls at }t\}.
\]

If we consider all valid inputs of size \(n\), the worst-case depth is:

\[
D_{\mathrm{worst}}(n)
=
\max_{|x|=n}D(x).
\]

If inputs are drawn from a distribution or the algorithm makes randomized choices, we can also analyze the average depth or expected depth. The source of randomness and the type of guarantee being considered must be stated clearly.

### Depth is not the total number of calls

Consider the linear recursive function:

~~~text
function countdown(n):
    if n == 0:
        return
    countdown(n - 1)
~~~

For input \(n\), the function generates the calls:

\[
countdown(n), countdown(n-1),\ldots,countdown(0).
\]

There are \(n+1\) calls in total. At the moment the base call is running, all \(n+1\) calls have still not returned. Therefore:

\[
D(n)=n+1=\Theta(n).
\]

Now consider a loop that calls a helper function many times in sequence:

~~~text
function repeat(n):
    for i = 1 to n:
        helper()
~~~

If helper does not make recursive calls and returns before the next call, the total number of calls to helper is \(n\), but the stack depth does not grow with \(n\). Only repeat and one call to helper are active simultaneously. The depth is \(\Theta(1)\).

This distinction is crucial: **the total number of calls measures the amount of work; maximum depth measures the number of frames that must be kept simultaneously**.

## 3. Recurrence relations for recursion depth

We can set up a dedicated recurrence relation for depth. Let \(D(n)\) be the maximum depth of the algorithm on an input of size \(n\).

- If \(n\) belongs to the base case, one call is active, so \(D(n)=1\) under the convention that includes the current frame.
- If the current call recursively invokes subproblems sequentially, the maximum depth is one plus the largest depth among the child calls:

\[
\boxed{
D(n)=1+\max_i D(n_i)
}
\]

where \(n_i\) are the sizes of the subproblems that may be called.

This formula describes the deepest nested call. It does not sum the depths of child calls that run one after another, because one child call has already returned before the next call begins.

### Example 1: Decreasing size by one

If each call processes a problem of size \(n-1\):

\[
D(n)=1+D(n-1),
\qquad D(0)=1.
\]

Expanding:

\[
D(n)=n+1.
\]

Therefore:

\[
D(n)=\Theta(n).
\]

### Example 2: Dividing size by two

If each call only recurses into one subproblem of size approximately \(n/2\):

\[
D(n)=1+D(\lceil n/2\rceil),
\qquad D(1)=1.
\]

After \(k\) levels, the size does not exceed about \(n/2^k\). To reach the base case, we need:

\[
\frac{n}{2^k}\leq 1
\quad\Longrightarrow\quad
k\geq\log_2 n.
\]

Therefore:

\[
D(n)=\Theta(\log n).
\]

### Example 3: Dividing by a constant greater than one

If each call reduces the size according to:

\[
n_{k+1}\leq \frac{n_k}{b}
\]

for a fixed \(b>1\), the depth is still:

\[
D(n)=\Theta(\log_b n)=\Theta(\log n).
\]

A fixed logarithm base only affects a constant factor, not the asymptotic order.

## 4. Sequential recursive calls and multi-branch recursion trees

A function can make multiple child calls. However, the branching factor of the recursion tree is not directly equal to the number of simultaneous frames.

### Example: Naive recursive Fibonacci

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

The call tree has two branches at every non-base-case node. The total number of calls grows exponentially, bounded by \(\Theta(\varphi^n)\) for a standard counting convention, where \(\varphi=(1+\sqrt5)/2\).

However, the two child calls in the addition expression are executed sequentially in the standard execution model:

1. The program calls fib(n - 1).
2. This call completes and returns a result.
3. Only then does the program call fib(n - 2).
4. The two results are added together.

While fib(n - 1) is running, the call fib(n) remains on the stack. The branch fib(n - 2) has not started yet. The maximum depth satisfies:

\[
D(n)=1+\max(D(n-1),D(n-2)).
\]

With \(D(0)=D(1)=1\), we have:

\[
D(n)=\Theta(n).
\]

Thus, naive recursive Fibonacci has an exponential number of calls, yet its stack memory grows only linearly.

### Partial call tree diagram

~~~text
                 fib(n)
                /      \
          fib(n-1)     fib(n-2)
           /    \
      fib(n-2) fib(n-3)
         ...
~~~

The branches represent the total number of calls that must be executed. In sequential execution, at any single moment there is only one path from the root to a running node; calls in branches that have not yet been processed do not occupy stack frames.

### When can branches occupy memory simultaneously?

If an algorithm runs child calls concurrently using threads, parallel tasks, or unfinished coroutines, multiple branches can coexist. In that case, the memory of the tasks can depend on the number of active branches and how the runtime stores state. Sequential call stack analysis is not enough to describe the full memory usage of a parallel model.

## 5. Stack memory from depth and frame size

Let \(s_k\) be the frame size of the call at level \(k\) along the deepest call path. The stack memory at the peak point is approximately:

\[
S_{\mathrm{stack}}
=
\sum_{k=0}^{D(n)-1}s_k.
\]

If each frame has size \(\Theta(1)\), we obtain:

\[
\boxed{
S_{\mathrm{stack}}(n)=\Theta(D(n)).
}
\]

This is a common assumption in recursive algorithm analysis: each call keeps a constant number of fixed-size variables and passes references to the input data.

If a frame's size depends on the subproblem size, we must sum across levels. We cannot simply multiply the depth by a constant.

### Example: frame containing a local array

Suppose a call at size \(n\) allocates a local array of \(n\) elements, then makes a recursive call of size \(n-1\):

~~~text
function solve(n):
    if n == 0:
        return
    local = array_of_size(n)
    solve(n - 1)
~~~

If the local array is kept alive until the child call returns, the arrays of multiple frames coexist. The total memory is:

\[
S(n)=n+(n-1)+\cdots+1.
\]

Therefore:

\[
S(n)=\Theta(n^2).
\]

Meanwhile, if each frame only keeps a fixed number of scalar variables, the same depth \(n\) requires only \(\Theta(n)\) stack memory.

### Pass by copy versus pass by reference

If a parameter is a large array:

- Passing by reference usually stores only an address or reference in the frame.
- Copying the entire array on every call can cause the frame size or temporary memory to grow with the array size.
- Some languages have pass-by-value semantics, but the compiler may optimize copies; detailed analysis must rely on the language model and implementation.

Therefore, when reporting recursive memory, state clearly whether data is assumed to be passed by reference or copied.

## 6. Depth analysis of familiar algorithms

### 6.1. Recursive binary search

~~~text
function binary_search(A, left, right, target):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == target:
        return mid
    if target < A[mid]:
        return binary_search(A, left, mid - 1, target)
    return binary_search(A, mid + 1, right, target)
~~~

Each call reduces the search interval by at least half. The depth satisfies:

\[
D(n)=1+D(\lceil n/2\rceil)
\]

until the interval is empty or has one element left. Therefore:

\[
D(n)=\Theta(\log n).
\]

If each frame has constant size, the stack memory is \(\Theta(\log n)\). If implemented iteratively with a loop, only \(\Theta(1)\) auxiliary memory may be needed for the indices.

### 6.2. Merge sort

~~~text
function merge_sort(A):
    if size(A) <= 1:
        return A

    split A into left and right
    sorted_left = merge_sort(left)
    sorted_right = merge_sort(right)
    return merge(sorted_left, sorted_right)
~~~

Each call splits the problem into two halves and recurses sequentially: the left call returns before the right call starts. The depth is:

\[
D(n)=1+D(\lceil n/2\rceil)=\Theta(\log n).
\]

Stack memory is \(\Theta(\log n)\) if each frame has constant size. However, merge sort typically needs an additional temporary array for merging, which can take \(\Theta(n)\) memory. Thus, total auxiliary memory is usually dominated by the temporary array:

\[
S_{\mathrm{aux}}(n)=\Theta(n),
\]

while the call stack alone is \(\Theta(\log n)\).

Do not report merge sort's memory as only \(\Theta(\log n)\) while ignoring the temporary array.

### 6.3. Quicksort

Quicksort partitions the array around a pivot and then recurses on the smaller parts. The depth depends on how balanced the partitioning is.

- If partitioning is balanced, the depth is \(\Theta(\log n)\).
- If every time one side has \(n-1\) elements and the other side is empty, the depth is \(\Theta(n)\).
- With a randomized pivot, the expected depth is typically \(O(\log n)\), while the worst-case depth remains \(O(n)\).

Thus, quicksort's stack memory depends on pivot selection and input structure. An implementation can always recurse on the smaller partition and handle the larger partition with a loop to bound the stack depth to \(O(\log n)\), while still needing to analyze time separately.

### 6.4. Recursive DFS on graphs

~~~text
function DFS(u):
    mark u as visited
    for each neighbor v of u:
        if v is not visited:
            DFS(v)
~~~

If a vertex is marked before making the recursive call, a vertex is not called again during the same traversal. A recursive path cannot contain more than \(V\) vertices, where \(V\) is the number of vertices in the graph.

Therefore, the maximum depth is:

\[
D(V)=O(V).
\]

This bound can be achieved on a path graph of length \(V\), so the worst case is:

\[
D(V)=\Theta(V).
\]

If each DFS frame has constant size, the call stack is \(\Theta(V)\) in the worst case. For very large graphs, recursive DFS can cause a stack overflow even though the total traversal time is still \(O(V+E)\).

## 7. Depth of linear, divide-and-conquer, and multi-branch recursion

Depth can be classified by how much the deepest subproblem decreases in size.

| Deepest subproblem size | Typical depth relation | Depth |
|---|---|---|
| \(n-1\) | \(D(n)=1+D(n-1)\) | \(\Theta(n)\) |
| \(n-c\), fixed \(c>0\) | Decreases by a fixed amount each step | \(\Theta(n)\) |
| \(n/b\), fixed \(b>1\) | \(D(n)=1+D(n/b)\) | \(\Theta(\log n)\) |
| \(\sqrt n\) | \(D(n)=1+D(\sqrt n)\) | \(\Theta(\log\log n)\) |
| Size decreases via power tower | Repeated logarithm multiple times | Can be \(\Theta(\log^* n)\) |

The table describes the deepest call path. For algorithms with multiple subproblems, the total number of calls can be much larger than the depth.

### Example: two-branch recursion with sizes halved

Consider:

\[
T(n)=2T(n/2)+\Theta(1).
\]

If the two child calls are executed sequentially, the depth is:

\[
D(n)=1+D(n/2)=\Theta(\log n),
\]

not \(\Theta(n)\) and not the number of nodes in the recursion tree.

If the two calls are run concurrently, we must model the number of active tasks and runtime memory. In that case, memory can differ from the sequential case.

## 8. Tail-call optimization

A recursive call is a **tail call** if it is the very last operation of the function: after the child call returns, the current function has no further work to do other than returning that result.

Example:

~~~text
function sum_tail(n, acc):
    if n == 0:
        return acc
    return sum_tail(n - 1, acc + n)
~~~

The recursive call is the last operation. Some compilers or runtimes can perform **tail-call optimization** (TCO), reusing the current frame instead of creating a new one. If the optimization is applied, stack memory can be \(\Theta(1)\) even though the logical number of calls is \(\Theta(n)\).

Conversely:

~~~text
function sum_non_tail(n):
    if n == 0:
        return 0
    return n + sum_non_tail(n - 1)
~~~

After the child call returns, the current function still has to add \(n\). This is not a tail call under the structure above, so each call usually has to keep its frame to wait for the result.

### Do not assume the runtime has TCO by default

TCO depends on the language, compiler, compilation mode, and call form. Some languages guarantee tail-call optimization under specific conditions; some environments do not guarantee it or only optimize certain cases.

When analyzing from source code, state your assumptions explicitly:

- If not assuming TCO, count the nested call frames.
- If the environment guarantees TCO and the call meets the conditions, stack memory can be calculated under the optimized model.
- If consistent memory across environments is required, tail recursion can be converted into an explicit loop.

## 9. Recursion and overall auxiliary memory

An algorithm's memory typically consists of several parts:

\[
S_{\mathrm{total}}
=
S_{\mathrm{input}}
+
S_{\mathrm{output}}
+
S_{\mathrm{stack}}
+
S_{\mathrm{aux}}.
\]

Depending on convention, "auxiliary memory" analysis may exclude input or output. The accounting convention should be stated clearly.

Examples:

| Algorithm | Recursion depth | Stack memory | Other auxiliary memory |
|---|---:|---:|---:|
| Recursive binary search | \(\Theta(\log n)\) | \(\Theta(\log n)\) | \(\Theta(1)\) if the array is not copied |
| Merge sort | \(\Theta(\log n)\) | \(\Theta(\log n)\) | Typically \(\Theta(n)\) for the merge array |
| Naive recursive Fibonacci | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(1)\) beyond the stack if only a few variables are kept |
| Recursive DFS | Up to \(\Theta(V)\) | Up to \(\Theta(V)\) | Visited array \(\Theta(V)\), adjacency list depending on convention |
| Recursive countdown | \(\Theta(n)\) | \(\Theta(n)\) without TCO | \(\Theta(1)\) beyond the stack |

The table assumes each frame has constant size and large data is passed by reference. If each call creates a copy of the data or a local array, memory usage can increase further.

### Stack memory and heap memory

The call stack is usually managed automatically according to function lifetimes. Heap memory is typically used for objects or data regions whose lifetimes are not tied directly to a single function call.

A recursive algorithm can use:

- Stack for active call state.
- Heap for dynamically allocated arrays, tree nodes, or objects.
- Static or global memory for shared data.

One should not equate "recursion uses the stack" with "all memory of the algorithm resides on the stack."

## 10. How can a recursive stack overflow?

Every execution environment has a stack memory limit. If the number of nested frames exceeds the limit, the program may encounter a stack overflow error or an equivalent failure.

The risk increases when:

- Recursion depth is large, such as \(\Theta(n)\) for very large \(n\).
- Each frame contains many local variables or large data.
- A function calls itself recursively without a proper base condition.
- Data has a skewed structure, making the call path deeper than expected.
- Recursion is nested inside many layers of other functions.

For example, recursive DFS on a path-like graph can create a call chain nearly \(V\) deep. For a graph with millions of vertices, a recursive implementation can exceed the environment's stack limit even though the algorithm has linear time complexity in graph size.

### Converting recursion to an explicit stack

We can use a program-managed stack structure:

~~~text
stack = [start]
while stack is not empty:
    u = stack.pop()
    if not visited[u]:
        visited[u] = true
        for each unvisited neighbor v of u:
            stack.push(v)
~~~

This turns the runtime's implicit calls into an explicit data structure. It does not automatically reduce asymptotic memory: if the algorithm needs to store \(O(V)\) vertices, the explicit stack can still take \(O(V)\). However, the memory is typically allocated on the heap and can be managed or bounded more flexibly.

## 11. Procedure for analyzing recursion depth and memory

When analyzing a recursive function, follow these steps in order:

1. **Identify the base case:** what condition stops calls from continuing?
2. **Identify the child calls:** what sizes do the child calls have, and are they executed sequentially or concurrently?
3. **Trace the deepest call path:** find the longest chain of nested calls that can occur.
4. **Set up the depth recurrence:** usually of the form \(D(n)=1+\max_iD(n_i)\).
5. **Solve the recurrence:** determine the number of levels down to the base case.
6. **Estimate the size of each frame:** parameters, local variables, data copies, and state that must be retained.
7. **Sum memory along the call path:** compute the total size of simultaneous frames.
8. **Add other auxiliary memory:** temporary arrays, hash tables, visited, heap, or other data structures.
9. **Check optimizations:** TCO, inlining, stack limits, and runtime behavior.
10. **Report the cases:** best, worst, average, or expected if depth depends on input or random choices.

### Reporting template

"For an input of size \(n\), each call makes at most one child call of size \(n/2\), and each frame holds a constant amount of data. The maximum depth satisfies \(D(n)=1+D(\lceil n/2\rceil)=\Theta(\log n)\). Therefore, stack memory is \(\Theta(\log n)\). This conclusion assumes calls are not executed in parallel and there are no optimizations changing stack usage."

If each frame has size \(s(n_k)\), report:

\[
S_{\mathrm{stack}}(n)
=
\sum_{k=0}^{D(n)-1}s(n_k)
\]

instead of assuming it equals \(D(n)\) by default.

## 12. Common mistakes

**Equating the number of calls with depth.** Recursive Fibonacci has an exponential number of calls, yet its sequential depth is only linear. Examine the deepest nested call path.

**Summing the depths of sequential child calls.** Once the first child call returns, its frame is released before the second child call starts. Depth takes the maximum across branches, not the sum of all branches.

**Assuming every call always costs a fixed amount of memory.** Frames may contain local arrays, parameter copies, or temporary objects. Each frame's size must be accounted for.

**Ignoring memory outside the stack.** Merge sort has an \(O(\log n)\) recursive stack but typically has an \(O(n)\) auxiliary array. Total memory is not just the stack.

**Assuming every tail call is optimized.** TCO is not guaranteed by all languages or runtimes. State assumptions clearly or use a loop if memory control is needed.

**Ignoring data shape.** Quicksort and DFS can have drastically different depths depending on partitioning or graph structure. The worst case must be considered.

**Confusing the recursion tree with the execution stack.** The tree represents all calls that will be executed; a sequential stack only holds the active path at a single point in time.

**Not checking the base condition.** If subproblems do not approach the base case or states can repeat, the depth may not be finite.

## 13. Self-check exercises

### Exercise 1 — Countdown

~~~text
function f(n):
    if n == 0:
        return
    f(n - 1)
~~~

For \(n\geq0\), determine the total number of calls and the maximum depth.

**Answer:** There are \(n+1\) calls including the base call; the maximum depth is \(n+1=\Theta(n)\).

### Exercise 2 — Halving

~~~text
function g(n):
    if n <= 1:
        return
    g(floor(n / 2))
~~~

Set up the depth recurrence and deduce the stack memory if each frame has constant size.

**Answer:** \(D(n)=1+D(\lfloor n/2\rfloor)\), so \(D(n)=\Theta(\log n)\) and stack memory is \(\Theta(\log n)\).

### Exercise 3 — Fibonacci

Why does naive recursive Fibonacci have an exponential number of calls while its stack depth is only \(\Theta(n)\)?

**Hint:** The two child calls are executed sequentially. Depth follows \(D(n)=1+\max(D(n-1),D(n-2))\).

### Exercise 4 — Varying frame size

A function recurses with size \(n-1\), and each frame holds a local array of \(n\) elements. If the array remains alive while the child call runs, determine the total stack memory in terms of \(n\).

**Answer:** The sum is \(n+(n-1)+\cdots+1=\Theta(n^2)\).

### Exercise 5 — Merge sort

Merge sort splits the array into two halves and recurses sequentially. Distinguish stack depth from overall auxiliary memory.

**Answer:** Depth and stack are \(\Theta(\log n)\); the merge array usually needs \(\Theta(n)\), so total auxiliary memory is \(\Theta(n)\).

### Exercise 6 — DFS on graphs

A graph has \(V\) vertices. Prove that recursive DFS depth does not exceed \(V\) if a vertex is marked before recursing to unvisited neighbors. Give a graph structure that achieves this bound.

**Answer:** Each vertex is placed onto the call path only once, so at most \(V\) calls are active simultaneously. A path graph can reach \(\Theta(V)\) depth.

### Exercise 7 — Tail calls

Why can a recursive sum function with an accumulator be optimized into a loop, while an addition expression after a recursive call usually needs to keep its frame?

**Hint:** Determine whether the current function still has any operation to perform after the child call returns. TCO depends on the execution environment.

### Exercise 8 — Total calls and stack

~~~text
function repeat(n):
    if n == 0:
        return
    helper()
    helper()
    repeat(n - 1)
~~~

Assume helper is non-recursive and returns before the next call. Determine the number of calls to helper and the maximum depth of the call stack.

**Answer:** There are \(2n\) calls to helper. The maximum depth is \(\Theta(n)\) due to the nested chain of repeat calls; the two calls to helper do not coexist on the stack.

## 14. Lesson completion criteria

You have mastered how to analyze the call stack and maximum recursion depth when you can:

- Explain the role of a stack frame in a function call.
- Define depth as the maximum number of simultaneously active calls.
- Distinguish the total number of calls from the depth of the deepest call path.
- Set up the recurrence \(D(n)=1+\max_iD(n_i)\) for sequential child calls.
- Compute linear depth for decrement-by-one recursion and logarithmic depth for halving recursion.
- Explain why recursive Fibonacci has exponentially many calls but a linear stack.
- Analyze the stack of binary search, merge sort, quicksort, and DFS.
- Compute memory when frame size varies with recursion level.
- Distinguish the stack from auxiliary arrays, the heap, and input/output memory.
- Correctly state the conditions and limitations of tail-call optimization.
- Identify stack overflow risks and choose an iterative or explicit-stack implementation when needed.

Maximum recursion depth measures the amount of call state that must be kept simultaneously. To compute it, trace the deepest nested call path and solve the depth recurrence; to compute stack memory, sum the sizes of the frames along that path. The total number of calls can be much larger without necessarily making the stack correspondingly deep. Distinguishing these three quantities — total calls, maximum depth, and frame size — enables accurate evaluation of a recursive algorithm's memory usage.
