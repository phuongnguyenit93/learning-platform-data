# Single recursive branch versus multiple active branches

A recursive function can call itself exactly once during each execution, or spawn multiple child recursive calls. This difference changes the structure of the call tree and often changes the total amount of work. However, the number of branches created does not automatically tell us the number of coexisting stack frames, because child calls may be processed sequentially or in parallel. To analyze accurately, we must separate three questions: how many child calls each call spawns, how many calls occur in total, and how many calls are active at any one time.

This lesson belongs to the **Recursion and Recurrences** chapter of the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies how to analyze algorithm correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The evaluation also incorporates lower bounds, problem hardness, parallel algorithms, I/O costs, and empirical measurement. This lesson focuses on comparing single-branch recursion with multi-branch recursion, how to set up recurrences for each case, and how execution order impacts both time and memory.

## 1. One recursive call versus multiple recursive calls

A recursive function solves a problem by calling itself on one or more smaller problems.

- **Single-branch recursion:** each non-base call creates exactly one subsequent recursive call.
- **Multi-branch recursion:** each call can create two or more child recursive calls.

Single-branch example:

~~~text
count_down(n):
    if n == 0:
        return
    count_down(n - 1)
~~~

Each call creates only one child call. The calls form a chain:

~~~text
count_down(4)
  count_down(3)
    count_down(2)
      count_down(1)
        count_down(0)
~~~

Multi-branch example:

~~~text
fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Each non-base call creates two child calls. Branching call structure:

~~~text
fib(4)
  fib(3)
    fib(2)
      fib(1)
      fib(0)
    fib(1)
  fib(2)
    fib(1)
    fib(0)
~~~

Single-branch recursion forms a single call path. Multi-branch recursion forms a tree that can have many paths. The number of calls in the entire tree usually determines total work, whereas the deepest path usually determines stack depth in sequential execution.

## 2. Call tree and branching factor

We represent the recursive process with a call tree:

- The root is the initial call.
- Each node represents one function invocation.
- The children of a node are the calls directly created by that invocation.
- Leaves are calls that make no further recursive calls, usually base cases.

The number of child calls a node creates is called the **branching factor** at that node. If every non-base call creates exactly \(b\) child calls, we have a uniform \(b\)-ary tree. In real algorithms, the number of child calls can vary with size or data.

### 2.1. Single branch: tree degenerates into a path

If every node has at most one child, the call tree is just a path. If the depth has \(d\) edges, the number of nodes on the path is \(d+1\). When each call reduces size by a fixed amount, such as \(n\to n-1\), both total call count and depth can be \(\Theta(n)\).

### 2.2. Multiple branches: node count can grow rapidly

If each node has \(b\) children and a full tree has \(d\) edge levels, the number of nodes is:

\[
1+b+b^2+\cdots+b^d
=\frac{b^{d+1}-1}{b-1}\quad(b>1).
\]

Node count can grow exponentially in \(d\), while the height is only \(d+1\) levels. For \(b=2\), the tree can have \(\Theta(2^d)\) nodes yet only \(\Theta(d)\) nodes on a path from root to leaf.

This is why an algorithm can make very many calls over the entire process without necessarily needing that many stack frames simultaneously.

## 3. Single-branch recursion: setting up the recurrence

Suppose a call of size \(n\):

1. Performs \(f(n)\) units of work outside the recursive call.
2. Creates exactly one child call of size \(g(n)\).

Running time satisfies:

\[
T(n)=T(g(n))+f(n),
\]

with base conditions specified separately.

Because there is only one child call, the time recurrence follows a single chain. Call count usually equals the number of levels in the chain plus the base call.

### 3.1. Reducing size by one unit

Consider:

~~~text
sum_to(n):
    if n == 0:
        return 0
    return n + sum_to(n - 1)
~~~

Each call does a constant amount of work and calls a problem of size \(n-1\):

\[
T(n)=T(n-1)+\Theta(1),\qquad T(0)=\Theta(1).
\]

Unrolling:

\[
T(n)=T(0)+\Theta(1)+\cdots+\Theta(1)
=\Theta(n).
\]

There are \(\Theta(n)\) calls and \(\Theta(n)\) stack depth, if each call uses a constant-size frame and there is no tail-call optimization.

### 3.2. Reducing size by a ratio

Consider recursive binary search:

~~~text
binary_search(A, left, right, x):
    if left > right:
        return NOT_FOUND
    mid = floor((left + right) / 2)
    if A[mid] == x:
        return mid
    if x < A[mid]:
        return binary_search(A, left, mid - 1, x)
    return binary_search(A, mid + 1, right, x)
~~~

Each call continues on only half the array. Worst-case time recurrence:

\[
T(n)=T(n/2)+\Theta(1).
\]

After \(k\) calls, the remaining size is around \(n/2^k\). Stop when size does not exceed 1:

\[
\frac{n}{2^k}\leq1
\quad\Longrightarrow\quad
k\geq\log_2n.
\]

Therefore:

\[
T(n)=\Theta(\log n).
\]

Call count and stack depth are also \(\Theta(\log n)\) in the worst case. Even though the algorithm searches an array with many elements, each execution follows only one branch.

### 3.3. Single branch does not mean always linear

The number of branches shows the branching structure; it does not by itself determine growth rate. One branch reducing \(n\) to \(n-1\) creates \(\Theta(n)\) levels; one branch reducing \(n\) to \(n/2\) creates \(\Theta(\log n)\) levels. One must analyze the size reduction and the work at each level.

## 4. Multi-branch recursion: total work recurrence

Suppose a call of size \(n\) creates \(k\) child calls of sizes \(n_1,\ldots,n_k\), while performing \(f(n)\) local work. If all child calls are executed, total sequential time satisfies:

\[
T(n)=f(n)+\sum_{i=1}^{k}T(n_i).
\]

The term \(f(n)\) describes the work of the current call. The sum of \(T(n_i)\) describes the total work of all child calls.

If there are two child calls both of size \(n/2\):

\[
T(n)=2T(n/2)+f(n).
\]

If the two child calls have different sizes, keep them separate:

\[
T(n)=T(n_1)+T(n_2)+f(n).
\]

Do not automatically replace with \(2T(n/2)\) unless the two subproblem sizes are equal or of the same order under the assumptions being used.

## 5. Example: naive recursive Fibonacci

Consider:

~~~text
fib(n):
    if n <= 1:
        return n
    a = fib(n - 1)
    b = fib(n - 2)
    return a + b
~~~

For \(n>1\), each call creates two child calls. Time recurrence:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1),
\]

with \(T(0)=T(1)=\Theta(1)\).

This recurrence has an exponentially growing solution:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

The reason is that many calls solve the same subproblems again. For instance, both fib(4) and fib(3) can lead to a fib(2) call in different branches. Duplicate results are not saved, so the same value is computed multiple times.

### 5.1. Total number of calls

Let \(C(n)\) be the total number of function entries, including base calls:

\[
C(0)=C(1)=1,
\]

\[
C(n)=C(n-1)+C(n-2)+1.
\]

This is a recurrence with an exponential growth rate, of the same order as the Fibonacci sequence.

### 5.2. Stack depth

In the pseudocode above, fib(n - 1) is called and must return before fib(n - 2) begins. The deepest path has the form:

\[
fib(n)\to fib(n-1)\to fib(n-2)\to\cdots\to fib(1).
\]

The depth is \(\Theta(n)\), so the stack has \(\Theta(n)\) frames if each frame has constant size. Thus, total call count is exponential while simultaneous frames are only linear.

## 6. Example: divide and conquer with two balanced branches

Merge sort splits the array into two halves, sorts each half, and merges the two results:

~~~text
merge_sort(A):
    if length(A) <= 1:
        return A
    L = merge_sort(left_half(A))
    R = merge_sort(right_half(A))
    return merge(L, R)
~~~

Each non-base call creates two child calls of size near \(n/2\). Merge work is \(\Theta(n)\), so:

\[
T(n)=2T(n/2)+\Theta(n).
\]

At each level of the recursion tree, the total size of the arrays being merged is \(\Theta(n)\). The number of levels is \(\Theta(\log n)\). Hence:

\[
T(n)=\Theta(n\log n).
\]

Total call count is \(\Theta(n)\) when counting base calls of a tree divided down to size 1. However, the two child calls in standard code are executed sequentially. Once the left branch finishes, the left branch's frames are popped before the right branch goes deep. Stack depth is:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n).
\]

This example shows that multiple branches do not mean all branches occupy the stack at the same time. Total work adds the costs of both branches; sequential stack depends on the deepest call path.

## 7. Example: tree traversal with two child branches

Consider binary tree traversal:

~~~text
visit(node):
    if node == null:
        return
    process(node)
    visit(node.left)
    visit(node.right)
~~~

Each real node is processed once and each call has at most two child calls. If there are \(N\) real nodes, the total number of calls is \(\Theta(N)\), including calls to null nodes.

Stack depth depends on tree height \(h\):

\[
S_{\mathrm{stack}}(N)=\Theta(h)
\]

if each frame has constant size.

- For a balanced tree, \(h=\Theta(\log N)\), so stack is \(\Theta(\log N)\).
- For a skewed tree, \(h=\Theta(N)\), so stack is \(\Theta(N)\).

Total nodes processed remains \(\Theta(N)\) in both tree shapes. Balance affects depth, not the fact that each node is visited once.

## 8. Multiple child calls do not necessarily run concurrently

In a normal function:

~~~text
result1 = solve(left)
result2 = solve(right)
return combine(result1, result2)
~~~

The call solve(left) finishes before the program starts solve(right). This is sequential execution. The call tree has two branches, but at any moment only one child branch is being expanded; the parent frame remains on the stack.

If the program spawns tasks:

~~~text
task1 = spawn solve(left)
task2 = spawn solve(right)
wait(task1)
wait(task2)
return combine(task1.result, task2.result)
~~~

the two branches can be active simultaneously. Then the number of live task states or frames can exceed the depth of a single call path. Memory depends on the number of concurrent tasks, the scheduler, and how data is shared.

Therefore, we must distinguish:

- **Logical multi-branching:** a call creates multiple child calls in the recursion tree.
- **Concurrent multi-branch execution:** child calls run in parallel and have overlapping lifetimes.

An algorithm can be logically multi-branched yet still sequential. Do not infer parallelism solely from the number of child calls in the source code.

## 9. Two different recurrences: total work and depth

For a call of size \(n\) creating child calls of sizes \(n_1,\ldots,n_k\), we often need two recurrences.

### 9.1. Recurrence for total work

If the current call costs \(f(n)\) and all child calls are executed:

\[
T(n)=f(n)+\sum_{i=1}^{k}T(n_i).
\]

Addition appears because the time of every child call is counted in total sequential execution time.

### 9.2. Recurrence for sequential recursion depth

If child calls are processed sequentially, the maximum number of frames on a path satisfies:

\[
D(n)=1+\max_{1\leq i\leq k}D(n_i),
\]

where the 1 is the frame of the current call. If the call is a base case, \(D(n)=1\) under the convention of counting its own frame.

Maximum is used because after one child call returns, the next child call begins. Peak stack follows the deepest branch, rather than summing the depths of all sequential branches.

### 9.3. Halving example

With an even split into two subproblems:

\[
T(n)=2T(n/2)+\Theta(n),
\]

but:

\[
D(n)=1+D(n/2).
\]

We obtain \(T(n)=\Theta(n\log n)\) and \(D(n)=\Theta(\log n)\). The two results measure two different aspects of the same algorithm.

## 10. Multi-branch recursion and overlapping calls

Multiple branches can generate identical subproblems. Naive Fibonacci is a clear example: fib(n - 1) and fib(n - 2) can both lead to fib(n - 3), fib(n - 4), and many other values.

If overlapping subproblems are recomputed, total call count can grow very rapidly. There are two common ways to avoid this:

- **Memoization:** store the result of a subproblem by key or parameters; when encountered again, return the saved result.
- **Bottom-up tabulation:** compute each state once in dependency order, then reuse results.

With Fibonacci, memoization reduces the number of new states to compute down to \(O(n)\). However, if the implementation still recurses along the chain \(n,n-1,\ldots,1\), stack depth can still be \(\Theta(n)\). Reducing overlapping calls does not automatically reduce depth.

## 11. Time bounds by branch count and subproblem sizes

The number of child calls is one factor, but the size of each subproblem and the work at the current node also matter.

Examples:

| Recurrence | Interpretation | Time order |
|---|---|---|
| \(T(n)=T(n-1)+\Theta(1)\) | One branch, decrease by 1 | \(\Theta(n)\) |
| \(T(n)=T(n/2)+\Theta(1)\) | One branch, halving | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2)+\Theta(1)\) | Two branches, constant local work | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+\Theta(n)\) | Two branches, linear merge | \(\Theta(n\log n)\) |
| \(T(n)=2T(n-1)+\Theta(1)\) | Two branches with negligible size reduction | \(\Theta(2^n)\) |

The table assumes appropriate base cases and input sizes. It shows that complexity cannot be concluded merely by counting child calls. One halving branch can be vastly faster than two branches reducing by one unit; two halving branches with linear local work can produce \(n\log n\).

## 12. Case of unequal child calls

An algorithm can split a problem into unequal parts:

~~~text
solve(n):
    if n <= 1:
        return
    solve(floor(n / 3))
    solve(ceil(2 * n / 3))
    combine()
~~~

The time recurrence has the form:

\[
T(n)=T(n/3)+T(2n/3)+f(n).
\]

Do not replace this with \(2T(n/2)+f(n)\) without proving that the two child sizes are equivalent to \(n/2\) under the assumptions needed.

Sequential stack depth depends on the deeper branch. If each step follows the larger branch of size around \(2n/3\), the number of levels to size 1 is \(\Theta(\log n)\), since after \(k\) levels the size is approximately \(n(2/3)^k\).

Total work must be analyzed using the sum of both branches; depth follows only the deepest path. These remain two separate analysis tasks.

## 13. Case where only one of several branches executes

Not every function with multiple recursive call statements runs all of them in every execution. Example:

~~~text
search(node, target):
    if node == null:
        return NOT_FOUND
    if target == node.key:
        return node
    if target < node.key:
        return search(node.left, target)
    return search(node.right, target)
~~~

The source code has two recursive call expressions, yet each execution selects only one branch. This is single-branch recursion per execution path, not two active child calls running together.

In a binary search tree, search time depends on tree height \(h\):

\[
T(n)=O(h).
\]

If the tree is balanced, \(h=O(\log n)\); if the tree is skewed, \(h=O(n)\). Counting call statements in source code without examining branching conditions leads to wrong conclusions.

## 14. Randomized recursion and expected branch count

In some algorithms, the number of child calls or subproblem sizes depend on random outcomes. Then we must distinguish:

- Worst-case bound: the branch or partition causing the most work among possible cases.
- Expectation: the probability-weighted average over random outcomes.

For example, Quicksort choosing a random pivot. Each partition creates two subproblems, whose sizes depend on the pivot position. The expected recurrence has the form:

\[
\mathbb{E}[T(n)]
=\frac{1}{n}\sum_{k=0}^{n-1}
\left(\mathbb{E}[T(k)]+\mathbb{E}[T(n-1-k)]\right)
+\Theta(n),
\]

under a uniform pivot selection model and linear partitioning cost. The expectation is \(\Theta(n\log n)\), whereas the worst case can be \(\Theta(n^2)\).

Do not replace an expected sum with a fixed branch count if child sizes are random. One must average over partitions according to their probabilities.

## 15. Multi-branch recursion in parallel algorithms

If child calls can run concurrently, ideal running time is no longer the sum of times across all branches. Let \(W(n)\) be total work and \(S(n)\) be span, i.e., the length of the longest dependency path. With two independent branches running in parallel, we typically have the form:

\[
W(n)=W(n_1)+W(n_2)+f(n),
\]

\[
S(n)=\max(S(n_1),S(n_2))+s(n),
\]

where \(f(n)\) is local work and \(s(n)\) is the sequential dependency portion on the critical path.

With \(p\) processors, running time cannot be less than:

\[
T_p(n)\geq\max\left(\frac{W(n)}{p},S(n)\right).
\]

In practice there are also task creation, scheduling, synchronization, and communication costs. Therefore, two child calls in source code do not automatically yield a twofold speedup; they must be independent enough to run in parallel and coordination overhead must be accounted for.

## 16. Impact on memory

In sequential recursion, stack memory depends primarily on maximum depth:

\[
S_{\mathrm{stack}}(n)=\Theta(D(n))
\]

if each frame has constant size.

- One branch reducing by 1: depth is usually \(\Theta(n)\).
- One halving branch: depth is usually \(\Theta(\log n)\).
- Two sequential halving branches: total call count can be \(\Theta(n)\), yet stack remains \(\Theta(\log n)\).
- Naive Fibonacci: total call count is exponential, yet sequential stack is \(\Theta(n)\).

If branches execute in parallel, multiple states can coexist. Peak memory then depends on the execution schedule, the number of active tasks, and retained data. Distinguish stack, heap, intermediate result buffers, and shared memory.

## 17. Correctness and termination conditions

Both single-branch and multi-branch recursion require a termination argument:

1. Identify a progress measure, such as problem size or number of unprocessed elements.
2. Prove each child call receives a smaller problem under a well-founded order, or has an equivalent stopping mechanism.
3. Prove the base case returns the correct result.
4. Prove that if child calls return correctly, the current call combines results to produce the right answer.

With multiple branches, the inductive step must apply to all required child calls. Missing a branch can leave part of the result incomplete. If one branch fails to reduce size, the process may not terminate.

For example, a tree traversal algorithm must process both the left subtree and the right subtree to visit every node. Conversely, searching in a binary search tree only needs to follow one branch because the ordering property allows discarding the other branch.

## 18. Procedure for analyzing a recursive algorithm

When reading recursive code, proceed step by step:

1. **Identify base cases:** record the stopping condition and its cost.
2. **Count child calls actually executed:** distinguish conditional call statements from calls that always run.
3. **Determine branch count:** does each call create one branch, multiple branches, or select only one of several possibilities?
4. **Record each subproblem's size:** use \(n_i\); do not assume parts are equal without basis.
5. **Set up the time recurrence:** add local work to the sum of costs of all executed child calls.
6. **Set up the depth recurrence:** for sequential execution, use the depth of the deepest branch.
7. **Determine execution order:** sequential, parallel, or a mixed execution schedule.
8. **Check for duplicate calls:** determine whether subproblems are recomputed or have saved results.
9. **Solve the recurrence:** use unrolling, recursion tree, an appropriate theorem, or expectation sums.
10. **Report time and space separately:** do not use total call count in place of stack depth.

## 19. Common mistakes

- **Counting call statements instead of actual calls:** multiple branches in code may sit inside mutually exclusive conditional branches.
- **Assuming multiple branches always run concurrently:** child calls are usually evaluated sequentially in normal programs.
- **Using summation for stack depth:** sequential depth follows the deepest branch, not the sum of all branch depths.
- **Using maximum for total sequential time:** if all child calls are executed, total time must sum the costs of all branches.
- **Counting only branches while ignoring subproblem sizes:** one branch reducing by one unit differs from one halving branch.
- **Assuming all branches have the same size:** keep individual sizes when partitions are unbalanced.
- **Ignoring overlapping subproblems:** naive recursion can recompute the same state repeatedly and generate an exponential number of calls.
- **Confusing call count with memory:** total calls measure cumulative work; stack measures coexisting frames.
- **Applying expected bounds to the worst case:** probabilistic analysis and worst-case bounds are different statements.
- **Forgetting to prove termination:** every executed branch must progress toward a base case.

## 20. Self-check

**Question 1.** How does single-branch recursion differ from multi-branch recursion?

**Answer:** In each call, single-branch recursion creates exactly one child call; multi-branch recursion creates two or more child calls. This changes the structure of the call tree.

**Question 2.** A function calls solve(n/2) once and does constant work per level. What is the running time?

**Answer:** \(\Theta(\log n)\), because size halves after each call and there are \(\Theta(\log n)\) levels.

**Question 3.** Why does naive recursive Fibonacci take exponential time?

**Answer:** Each call creates two child calls, many states are recomputed in different branches; the recurrence \(T(n)=T(n-1)+T(n-2)+\Theta(1)\) grows exponentially.

**Question 4.** Merge sort has two sequential child calls. Why is time \(\Theta(n\log n)\) while stack is \(\Theta(\log n)\)?

**Answer:** Total time adds the work of both halves at each level; the number of levels is \(\Theta(\log n)\). Sequential stack only holds the deepest active call path, not both subtrees simultaneously.

**Question 5.** A function has two recursive call statements in if and else branches, but each run executes only one branch. Are these two active child calls in the same execution?

**Answer:** No. Each call executes only one of the two calls, so along each execution path this is a single recursive branch.

**Question 6.** For sequential child calls of sizes \(n_1,n_2\), which operation does the depth recurrence usually use?

**Answer:** \(D(n)=1+\max(D(n_1),D(n_2))\), because peak stack follows the deepest branch.

**Question 7.** Does memoization always reduce stack depth?

**Answer:** No. Memoization reduces recomputation of states, yet a call path can still be linearly deep. One must inspect the call structure or convert to iteration if deep stacks must be eliminated.

**Question 8.** When can multiple recursive branches occupy execution resources simultaneously?

**Answer:** When child calls are spawned as parallel tasks or kept active with overlapping lifetimes. Then one must analyze the execution schedule, concurrent task count, and live data.

## Conclusion

Single-branch recursion creates a chain of calls; multi-branch recursion creates a call tree and can cause total work to grow rapidly. Under sequential execution, time sums the costs of all executed child calls, whereas stack depth follows the deepest branch. Thus naive Fibonacci has an exponential number of calls yet a linear stack, while Merge sort has total time \(n\log n\) and a logarithmic stack. When analyzing, count the calls actually executed, determine each subproblem's size, distinguish sequential from parallel, and set up separate recurrences for total work and depth. This separation enables accurate evaluation of time, memory, and correctness conditions for recursive algorithms.
