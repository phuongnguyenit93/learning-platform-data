# Recursion trees and evaluation order affecting peak memory usage

A recursive algorithm can generate a huge number of calls, yet not all calls need to exist in memory at the same time. While a call is waiting for a child call to finish, its stack frame remains active. When the child call returns, its frame is usually freed, even though the returned result may continue to be kept for processing.

Therefore, when analyzing the memory of a recursive algorithm, one must distinguish the **total number of calls** from the **number of simultaneously active calls**, while also examining the memory regions that each call retains while waiting. The recursion tree describes the relationships between calls; the evaluation order of branches determines which frames and results coexist at a single point in time. The quantity of interest is typically **peak live memory**, namely the largest amount of memory allocated and not yet reclaimable over the entire execution.

This lesson belongs to the **Space and Allocation** chapter of the course on analyzing algorithm correctness, time, and memory. After this lesson, learners can:

- Distinguish a recursion tree, recursion depth, total call count, and the number of active call frames.
- Estimate stack memory according to the active path in a recursion tree.
- Compute peak memory when a parent call retains data while a child call executes.
- Compare sequential depth-first execution, breadth-first traversal, and parallel branch execution.
- Analyze examples of binary trees, Fibonacci, subset generation, and divide-and-conquer.
- Set up recurrence relations for memory, separating stack memory from auxiliary and output memory.
- Explain why branch evaluation order can alter peak memory even when the operation count is unchanged.

## 1. Three quantities not to confuse

A recursion tree has one node for each function call. An edge from a parent node to a child node represents a call made while executing the parent node. From this tree, we can measure three different quantities:

1. **Total number of nodes:** the number of calls executed during the entire run. This quantity usually relates to running time.
2. **Tree height:** the maximum number of edges on a path from root to leaf. This quantity usually determines the maximum recursion depth.
3. **Number of active nodes at a given time:** the number of calls that have not returned, i.e., stack frames currently remaining alive. This quantity depends on evaluation order and degree of parallelism.

With standard sequential recursive execution, the program descends deep into one branch before returning to process the next branch. Active calls form a path from the root to the current node. Thus, the number of simultaneous call frames does not exceed tree height plus one.

This does not mean total memory always equals tree height. Each frame can retain local variables, temporary arrays, or results of already-completed branches. Those memory regions remain live while the program continues descending another branch. Peak memory must account for this retained data as well.

## 2. Peak live memory

Let \(M(t)\) be the total size of all memory regions that have been allocated and are still needed at time \(t\). Peak memory during the run is:

\[
M_{\text{peak}}=\max_t M(t)
\]

In an algorithm analysis model, we can decompose:

\[
M_{\text{peak}}=
M_{\text{input}}+
M_{\text{stack}}(t)+
M_{\text{heap-live}}(t)+
M_{\text{output-live}}(t)
\]

and take the maximum over time. This is a conceptual classification; in an actual system, a memory region may belong to multiple categories or be allocated from a shared memory pool.

- **Input memory:** data already present before the algorithm starts. Some conventions count all input, while others count only auxiliary memory.
- **Call stack:** function frames, return addresses, parameters, and local variables of unfinished calls.
- **Live heap memory:** dynamically allocated arrays, nodes, buffers, and objects that cannot yet be freed.
- **Retained output:** generated results that still must be stored to return or to use in a later step.

One should not sum all memory regions ever allocated throughout the run. A memory region freed before another region is allocated does not raise the peak simultaneously. Conversely, if the program retains the result of a previous branch while executing the next branch, both memory regions must be counted simultaneously.

### 2.1. Total allocated memory differs from peak memory

Suppose an algorithm creates and then frees a buffer of size \(n\) on each iteration, repeating for \(n\) iterations. Total allocations over the whole run may be \(\Theta(n^2)\), but if each buffer is freed before allocating the next buffer, peak memory is only \(\Theta(n)\).

Conversely, if all \(n\) buffers of size \(n\) are retained, peak memory can reach \(\Theta(n^2)\). Therefore, space analysis must track the start and end lifetimes of memory regions, rather than merely counting allocations.

## 3. The call stack follows one path of the tree

Consider a recursive function making exactly one child call of smaller size:

~~~text
Solve(n):
    if n <= 1:
        return base_result
    return Solve(n - 1)
~~~

For input \(n\), the call tree is a path of length \(n\). Total calls are \(\Theta(n)\), and recursion depth is \(\Theta(n)\). If each call frame uses \(O(1)\) memory and allocates no other large data, the stack needs:

\[
M_{\text{stack}}(n)=\Theta(n)
\]

Another example:

~~~text
Halve(n):
    if n <= 1:
        return
    Halve(floor(n / 2))
~~~

Each call reduces the size by roughly half. Recursion depth is \(\Theta(\log n)\). If each frame uses \(O(1)\) memory:

\[
M_{\text{stack}}(n)=\Theta(\log n)
\]

In both examples, total calls and maximum frames scale proportionally to depth because each node creates only one child call. With branching trees, the total number of nodes can be much larger than the depth.

## 4. Branching trees: total calls is not peak stack

Consider the direct recursive Fibonacci function:

~~~text
Fib(n):
    if n <= 1:
        return n
    return Fib(n - 1) + Fib(n - 2)
~~~

Each call with \(n>1\) makes two child calls. The total number of nodes in the recursion tree grows exponentially, and running time also grows exponentially in this direct implementation.

However, the two child calls are evaluated sequentially in normal execution. The program descends into Fib(n - 1), returns, and only then executes Fib(n - 2). The deepest path decrements the argument by one from \(n\) down to 1, so stack depth is \(\Theta(n)\). If each frame holds only a constant number of variables:

\[
M_{\text{stack}}(n)=\Theta(n)
\]

Thus, the tree has exponentially many nodes, yet peak stack memory grows only linearly. If implemented to execute both branches concurrently, active calls and memory can grow much more steeply; in that case, the parallel scheduling model must be analyzed.

The Fibonacci example illustrates:

- Total calls is a metric related to total work.
- Tree height is a metric related to stack depth under sequential execution.
- Peak memory also depends on data retained by calls and how branches are evaluated.

## 5. Depth-first and breadth-first tree traversal

A tree has \(N\) nodes, height \(h\), and maximum width \(w\). Two common traversals keep different sets of nodes in memory.

### 5.1. Depth-first traversal

DFS goes deep down one branch first, then backtracks. If implemented recursively and each call frame uses \(O(1)\) auxiliary memory, the number of simultaneous frames is \(O(h)\):

\[
M_{\text{DFS-stack}}=O(h)
\]

For a balanced tree with \(N\) nodes, height \(h=\Theta(\log N)\), so the recursion stack is \(O(\log N)\). For a tree degenerating into a path, \(h=\Theta(N)\), so the stack can be \(O(N)\).

### 5.2. Breadth-first traversal

BFS processes the tree level by level. Nodes in the next level are placed into a queue before they are dequeued and processed. Queue memory can be proportional to the maximum width:

\[
M_{\text{BFS-queue}}=O(w)
\]

For a balanced binary tree, the last level can contain \(\Theta(N)\) nodes, so the BFS queue can need \(\Theta(N)\) memory. For a very narrow tree, BFS can use less.

### 5.3. Comparison

| Characteristic | Recursive DFS | BFS |
|---|---|---|
| State storage structure | Call stack | Queue |
| Quantity governing memory | Height \(h\) | Width \(w\) |
| Balanced binary tree | \(O(\log N)\) frames | Possibly \(O(N)\) nodes in queue |
| Path-like tree | \(O(N)\) frames | Queue is usually small |
| Visit order | Go deep then backtrack | Level by level |

These are two different traversal algorithms, not merely two call orders of the same recursive function. They illustrate a general principle: auxiliary memory depends on the set of states needed to continue work, and that set changes with processing order.

## 6. Parent frame remains live while child call runs

When a function invokes a child function, the parent function's frame has not disappeared. It must retain the information needed to resume after the child returns, such as the return address, local variables, loop variables, or already-computed data.

Let \(F(v)\) be the size of the frame and local data for the call at node \(v\), excluding memory belonging to child calls. If executed sequentially depth-first and no large results are retained outside the active path, stack memory at a given time is the sum of \(F(v)\) along the path from the root to the current node:

\[
M_{\text{path}}=
\sum_{v\in P}F(v)
\]

Peak stack is the maximum of this sum over all paths actually traversed.

If each frame uses at most \(c\) bytes and maximum depth is \(h\), we have:

\[
M_{\text{stack}}\leq c(h+1)=O(h)
\]

If frame size varies with subproblem size, \(O(h)\) cannot be applied mechanically. One must sum the capacities of active frames across levels.

## 7. Previous branch result may be retained while running the next branch

Consider a recursive function executing two subproblems sequentially:

~~~text
Solve(n):
    if base_case(n):
        return small_result

    left = Solve(left_size(n))
    right = Solve(right_size(n))
    return Combine(left, right)
~~~

When Solve(left_size) returns, the left child call's frame is freed. However, if the variable left is still needed for the Combine step, the left result data remains live. When the program invokes the right branch, this memory overlaps with the stack and temporary regions of the right branch.

Let:

- \(L(v)\): local memory of the parent call remaining live while calling children.
- \(S(c_i)\): peak memory incurred while executing the \(i\)-th child branch, measured from the branch's initial state.
- \(R_i\): size of branch \(i\)'s result retained by the parent after that branch returns.

If branches are executed sequentially in the order \(1,2,\ldots,k\), while running branch \(j\), the memory of the parent and already-retained results is:

\[
L(v)+\sum_{i<j}R_i
\]

Therefore, a bound for peak memory during the child-calling phase is:

\[
M(v)\leq
\max_{1\leq j\leq k}
\left(
L(v)+\sum_{i<j}R_i+S(c_j)
\right)
\]

And once all branches have returned, result data may coexist during combination. Then we must also account for:

\[
L(v)+\sum_{i=1}^{k}R_i+W(v)
\]

where \(W(v)\) is the temporary memory of the combine step. The parent call's peak is the maximum across these phases.

The formula shows that branch order can affect peak memory: the result of an earlier branch may have to be held while the next branch is using memory.

### 7.1. Example of two-branch ordering

Suppose each branch has a peak memory of 8 units, in which its return result is included. After finishing:

- Branch A returns a result of 1 unit.
- Branch B returns a result of 7 units.

Assume the combine step needs no additional temporary region. If A runs first, while B is running only A's result must be held, so the relevant peak is \(1+8=9\) units. If B runs first, while A is running B's result must be held, so the peak is \(7+8=15\) units. After both branches finish, the two results occupy 8 units in total, lower than both peaks above. The computational costs and results of the two branches do not change, yet peak memory differs.

This model illustrates the situation where a prior branch's result remains live while the next branch runs. If results can be freed, written out, or reused before calling the next branch, the overlap can be reduced.

## 8. Sequential execution and parallel execution

For a node with two child branches, sequential execution normally has only one branch running at a time. Then peak memory depends on the currently running branch and the result data of the completed branch retained by the parent.

If both branches are spawned and executed in parallel, both subtrees can have simultaneously active calls. A simple bound without sharing or early release is:

\[
M_{\text{parallel}}(v)
\leq L(v)+S(c_1)+S(c_2)+M_{\text{results}}
\]

where \(M_{\text{results}}\) includes data retained for combining. This bound may be loose, yet it shows that parallel execution can increase peak memory because multiple branches stay live together.

For a balanced binary recursion tree of depth \(\Theta(\log n)\):

- Executed sequentially, each branch uses the stack depth-first; simultaneous frames can be \(O(\log n)\) if frames have constant size and do not retain large data.
- Executed with all branches in parallel, the number of live tasks and frames can grow with the node count of the tree, depending on task creation and the scheduler.

In practice, parallel systems usually limit the number of simultaneously active threads or tasks. Peak memory then depends on processor count, task queues, shared data, and result-retention policies. Parallel memory cannot be deduced solely from tree height.

## 9. Example: generating all subsets

Given a set of \(n\) elements. A recursive algorithm decides for each element whether to include it in the current subset:

~~~text
Generate(i, current):
    if i == n:
        output(current)
        return

    Generate(i + 1, current)
    add item[i] to current
    Generate(i + 1, current)
    remove item[i] from current
~~~

Each level processes one element and creates two branches. The recursion tree has \(2^n\) leaves and the total number of nodes is:

\[
1+2+4+\cdots+2^n=2^{n+1}-1
=\Theta(2^n)
\]

However, when running sequentially depth-first, maximum depth is only \(n+1\). If current is updated in place via add/remove operations and each frame holds only a constant amount of information, the stack and current subset require \(O(n)\) auxiliary memory.

If the program stores all subsets, the output has \(2^n\) subsets. Each subset can contain up to \(n\) elements, so output memory when stored explicitly can be:

\[
M_{\text{output}}=O(n2^n)
\]

The two conclusions do not contradict each other: the auxiliary memory of the depth-first generation process can be \(O(n)\), whereas memory to hold all results is \(O(n2^n)\). If subsets are merely streamed out one by one and discarded, there is no need to keep the entire output in RAM.

If each call creates a new copy of the current list and retains that copy in its frame during child calls, the copies along a path have lengths \(1,2,\ldots,n\) respectively. Total space along the path is then:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Updating in place and undoing via add/remove operations reduces duplicated data along the recursive path.

## 10. Example: divide-and-conquer and temporary memory

A divide-and-conquer algorithm typically splits a problem into subproblems, solves each subproblem, and combines results. The recursion tree may have many nodes, yet peak memory depends on how data is stored at each call and how branches are processed.

### 10.1. One child branch at each step

If each call invokes only one subproblem of size \(n/2\), and each frame holds \(O(1)\) memory:

\[
S(n)=S(n/2)+O(1)
\]

Expanding:

\[
S(n)=O(1)+O(1)+\cdots+O(1)
\]

across \(O(\log n)\) levels, so:

\[
S(n)=O(\log n)
\]

This is stack memory, assuming no large memory regions are retained at each level.

### 10.2. Two branches executed sequentially without holding large results

If two subproblems of size \(n/2\) are called sequentially, and the first call leaves no large data behind while calling the second call, the memory bound takes the form:

\[
S(n)=S(n/2)+O(1)=O(\log n)
\]

The total number of calls may be \(\Theta(n)\), yet at any time only one recursive path is active.

### 10.3. Two branches executed sequentially while retaining the first result

If the first branch's result has size \(O(n/2)\) and must be held while running the second branch, we have the form:

\[
S(n)=S(n/2)+O(n)
\]

Expanding:

\[
S(n)=O(n)+O(n/2)+O(n/4)+\cdots=O(n)
\]

Peak memory is now linear, even though the branches still run sequentially.

### 10.4. Two branches running concurrently

If both child branches are active together and each branch needs memory \(S(n/2)\), a simple model is:

\[
S(n)=2S(n/2)+O(1)
\]

With a base case using \(O(1)\) memory, the solution is \(S(n)=O(n)\). This is a bound for a model where two subtrees are active simultaneously without sharing memory. A scheduler limiting task counts can lower the peak compared to full parallel execution, but must be analyzed under the actual scheduling policy.

The relations above are merely models for the stated assumptions. When a call retains multiple arrays, results, or temporary buffers, the \(O(1)\) or \(O(n)\) term must be replaced by actual sizes.

## 11. Classic case: Merge Sort

Merge Sort divides the array into two halves, sorts each half, and merges the two results:

~~~text
MergeSort(A, left, right):
    if left >= right:
        return

    mid = floor((left + right) / 2)
    MergeSort(A, left, mid)
    MergeSort(A, mid + 1, right)
    Merge(A, left, mid, right)
~~~

For an array of \(n\) elements, the recursion tree depth is \(O(\log n)\). Each call frame can use \(O(1)\) index variables, so the recursion stack alone is \(O(\log n)\).

The merge operation needs a temporary memory region proportional to the number of elements in the segment being merged. If a single auxiliary buffer of size \(n\) is allocated once and reused across all levels, auxiliary memory is \(O(n)\), while stack is \(O(\log n)\). Total auxiliary memory remains:

\[
M(n)=O(n+\log n)=O(n)
\]

If each call allocates its own buffer matching the segment size and only allocates it when the merge step begins after both child calls have returned, merge buffers across levels do not necessarily coexist. However, if the parent call allocates temporary space before invoking children and retains it across both calls, the parent's temporary space will overlap with the children's temporary spaces. Allocation and deallocation timing in the implementation must be examined accurately.

Another implementation creates new subarrays via array slicing. Then copies can coexist with parent frames and child results. Even though sizes along one path often form a geometric sum \(n+n/2+n/4+\cdots=O(n)\), allocating many copies or retaining many results can raise the memory constant factor substantially. One must analyze the actual implementation model rather than merely looking at the time formula \(T(n)=2T(n/2)+O(n)\).

## 12. Recurrence relations for peak memory

Time recurrences usually sum the costs of all child calls because all must be executed. Memory recurrences need to account for how child calls overlap in time.

Some common forms:

| Evaluation style | Modeling memory relation | Typical result |
|---|---|---|
| One child call of size \(n/2\), parent frame \(O(1)\) | \(S(n)=S(n/2)+O(1)\) | \(O(\log n)\) |
| Two sequential child calls, no large retained result | \(S(n)=S(n/2)+O(1)\) | \(O(\log n)\) |
| Two sequential calls, retaining first result of size \(n/2\) | \(S(n)=S(n/2)+O(n)\) | \(O(n)\) |
| Two calls active simultaneously in parallel | \(S(n)=2S(n/2)+O(1)\) | \(O(n)\) |

When setting up a recurrence relation, ask:

- How much memory does the parent call still retain while a child runs?
- Is the child call's result retained?
- Do child calls run sequentially or concurrently?
- Is temporary memory allocated before or after child calls?
- Can memory regions be reused or freed immediately?

Do not take a time recurrence formula and mechanically replace \(T\) with \(S\). For example:

\[
T(n)=2T(n/2)+O(n)
\]

typically describes the total work of Merge Sort. Yet the stack of two sequential child calls does not equal the sum of memory of both subtrees. Memory recurrences must be constructed from the execution schedule and data lifetimes.

## 13. Choosing branch order to reduce peak memory

When branches are executed sequentially and the result of an earlier branch must be retained, call order can affect peak memory. If there is a choice of order, consider:

- Which branch has a large peak memory usage while running?
- How large is that branch's result after returning?
- Does the previous branch's result need to remain alive throughout the next branch?
- Can the result be processed or written out and freed before invoking the next branch?

A strategy that can reduce peak is to run the branch that has high working peak memory yet returns a small result first, and then run the branch needing less memory. However, there is no universal optimal order if branches have varying characteristics or data dependencies. Specific live phases must be calculated.

Reordering is valid only when branches are independent or when swapping order does not change the result under the specification. If one branch depends on the result of an earlier branch, one cannot arbitrarily change the order just to save memory.

## 14. Techniques to reduce peak memory

Several implementation techniques can reduce the amount of simultaneously live data:

1. **Early release:** drop references to temporary data as soon as it is no longer needed.
2. **Buffer reuse:** share memory regions across non-overlapping phases.
3. **In-place updates:** modify existing structures and undo when backtracking, instead of copying the entire state on every call.
4. **Streaming processing:** emit results incrementally instead of retaining the entire output.
5. **Sequential execution:** avoid spawning too many branches concurrently when memory limits matter.
6. **Shrink data held in parent frames:** store only values needed to continue after child calls return.
7. **Convert tail recursion to a loop when appropriate:** can eliminate stack growth if the language or compiler does not automatically optimize tail calls.

These techniques can affect time, readability, or error handling. For instance, buffer reuse requires ensuring old data is no longer referenced; in-place updates require accurately restoring state upon backtracking.

## 15. Tail recursion and limits of stack optimization

A recursive call is tail-recursive if the child call's result is returned directly without performing additional work in the parent frame. Example:

~~~text
SumTo(n, acc):
    if n == 0:
        return acc
    return SumTo(n - 1, acc + n)
~~~

If the execution environment supports tail-call optimization, the current frame can be reused and stack memory can be \(O(1)\). Without such a guarantee, each call may still create a new frame, making stack depth \(O(n)\).

One should not assume every language or compiler performs tail-call optimization. When analyzing under a specific language model, state assumptions clearly. Converting tail recursion into a loop is an explicit way to guarantee no stack growth from recursive calls.

## 16. Auxiliary memory, output, and system memory

In algorithm analysis, the term "space complexity" can be used under different conventions. A clear report should indicate whether it counts:

- All memory, including input and output.
- Auxiliary memory, excluding input storage.
- Recursion stack only.
- Peak live auxiliary memory, including heap and buffers.

For example, the subset generation algorithm can use \(O(n)\) auxiliary memory when streaming each result out. If all results are kept in a list, output memory can be \(O(n2^n)\). The same core algorithm under different result-storage conventions leads to different memory figures.

In real systems, the allocator may retain freed memory pages for reuse instead of returning them immediately to the operating system. Thus, observed process memory can be larger than the peak live data under the algorithmic model. Asymptotic analysis typically models data still needed; empirical measurement should clearly note the metric being measured, such as heap in use, resident memory, or peak process memory.

## 17. Procedure for analyzing recursion trees and peak memory

When analyzing a recursive algorithm, carry out the following:

1. Draw or describe the call tree: branching factor, subproblem sizes, and base condition.
2. Compute total node count and tree height to distinguish work from depth.
3. Identify the execution schedule: sequential depth-first, breadth-first, or parallel.
4. List the data each frame retains while waiting for child calls.
5. Determine which results remain live after child calls return.
6. Identify when buffers are allocated, freed, and reused.
7. Sum memory along the active path or across concurrently running branches.
8. Compute peak across child-calling, result-holding, and combining phases.
9. State clearly whether input and output are included or only auxiliary memory is counted.
10. Check balanced trees, skewed trees, and inputs that maximize depth.

A conclusion like "recursion uses \(O(\log n)\) memory" holds only when depth is \(O(\log n)\), each frame has constant size, and no large data regions are retained along the call path. If any of these assumptions is missing, the model must be adjusted.

## 18. Common mistakes

- **Equating total node count with peak stack.** A tree may have exponentially many nodes, yet sequential execution holds only one active call path.
- **Counting only frames while ignoring data inside frames.** Each frame can hold large arrays or results.
- **Forgetting prior branch results.** Returned results still occupy memory if the parent retains a reference.
- **Treating two sequential calls as two simultaneous calls.** Under sequential execution, the memory of two subtrees does not automatically add up.
- **Treating two parallel calls like sequential execution.** Concurrently active branches can raise peak memory.
- **Using a time recurrence as a space recurrence.** Time sums the work of branches; memory depends on overlap.
- **Ignoring allocation and deallocation order.** Two programs creating the same amount of data but at different times can have different peaks.
- **Confusing auxiliary memory with output memory.** Storing all results can dominate space even if the generation process needs little memory.
- **Assuming tail-call optimization always exists.** One must base this on the language and execution environment.
- **Ignoring skewed recursion trees.** Balanced trees have logarithmic height, whereas degenerate trees can have linear height.

## 19. Self-practice exercises

**Exercise 1.** A recursive function makes two child calls of size \(n-1\) and executes them sequentially. Each call frame holds \(O(1)\) variables and retains no large results. If the maximum depth is \(n\), give the stack memory bound and explain why the tree's total node count is not taken as that bound.

**Answer hint:** The stack has at most \(O(n)\) frames on a path, each \(O(1)\), so stack memory is \(O(n)\). The total node count can be much larger, but branches are processed sequentially; calls from the earlier branch have returned before the next branch is executed.

**Exercise 2.** A binary tree has \(N\) nodes. For a balanced tree, what are typical auxiliary memory bounds for recursive DFS and BFS?

**Answer hint:** A balanced tree has height \(h=\Theta(\log N)\), so the DFS stack is \(O(\log N)\) if each frame uses constant memory. The width of the last level can be \(\Theta(N)\), so the BFS queue may require \(O(N)\) memory.

**Exercise 3.** A parent call executes branch A, retains A's result of size \(r_A\), and then executes branch B. While running B, branch B needs a peak of \(S_B\). Write a bound for the memory associated with this phase.

**Answer hint:** If the parent frame uses \(L\) memory, while B runs at least the overlapping part \(L+r_A+S_B\) must be counted. If there are additional live inputs, buffers, or other data, those components must be added. Swapping order can change which result is held while the other branch runs.

**Exercise 4.** The recursion tree for generating all subsets of an \(n\)-element set has \(2^n\) leaves. If the algorithm uses an in-place updated current list and only streams results out, distinguish auxiliary memory from the memory needed to store all results.

**Answer hint:** Tree depth is \(O(n)\), so the stack and current list require \(O(n)\) auxiliary memory. If all subsets are stored, there are \(2^n\) results and each result can contain up to \(n\) elements, so output memory can be \(O(n2^n)\).

## Conclusion

The recursion tree describes the overall set of calls, yet peak memory depends on which calls and data are simultaneously live at a given moment. Under sequential depth-first execution, the stack typically corresponds to a path from the root to the current node; when retaining prior branch results or running branches in parallel, multiple memory regions can overlap. To analyze accurately, track frame sizes, temporary data, retained results, branch call order, and release times. Distinguishing total work from peak memory helps choose an appropriate implementation when an algorithm has a large recursion tree.
