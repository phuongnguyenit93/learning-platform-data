# Modeling a call by current problem size

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we learn how to evaluate the correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. We also use lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to understand how a solution scales as the input size grows.

This lesson belongs to the **Recursion and Recurrences** chapter. The goal is to turn the structure of a recursive call into a clear size model: how large a problem the call is processing, what subproblems it creates, and how much work the call itself does before or after making further calls. When modeled properly, we can set up a recurrence relation to analyze running time while also deriving recursion depth and stack memory.

## 1. How large a problem is a recursive call solving?

A recursive function typically receives an input or a state representing the current problem. Call that state *x*. We choose a size-measuring function:

~~~text
n = size(x)
~~~

In many problems, *n* is the number of elements to process. However, size can also be the number of bits of an integer, the number of vertices of a graph, the number of nodes in a subtree, or the length of a data segment.

When the function calls itself with state *x'*, the size of the new call is:

~~~text
n' = size(x')
~~~

What matters is that *n'* describes **the subproblem actually passed into the new call**. It does not necessarily equal the number of recursive calls made so far, the current depth, or the value of an arbitrary variable in the program.

For example, a function searching on an index range from *l* to *r* has problem size:

~~~text
n = max(0, r - l + 1)
~~~

If the function only continues on the left half or the right half, the size of the next call is approximately *n/2*. On the other hand, for a function that processes each element one by one at the front of a list, the next call has size *n-1*.

### Choosing the right measure

Choose a quantity that reflects the amount of data the call must solve:

| Problem type | An appropriate size measure |
|---|---|
| Array searching, sorting | Number of elements in the segment under consideration |
| String processing | Number of remaining characters or bytes |
| Large integer arithmetic | Number of bits representing the operands |
| Tree traversal | Number of nodes in the subtree, or tree height if the algorithm depends on height |
| Graph algorithms | Number of vertices and number of edges, often written *T(V, E)* |
| Matrix processing | Number of rows and number of columns, or total number of cells |

A single number *n* is not always sufficient. If running time depends significantly on both the number of vertices *V* and the number of edges *E*, keep both parameters in the model, such as *T(V, E)*. Collapsing them into one variable without reason can obscure the cost structure.

We must also distinguish **input value** from **input representation size**. A very large integer value may require many bits to represent; for operations on large integers, the number of bits is usually the appropriate quantity for cost analysis. Use the numeric value itself only when the algorithm and cost model genuinely depend on that value.

If multiple inputs have the same size but behave differently, we must specify clearly whether we are considering the best, worst, or average case. The notation *T(n)* is often used for the cost at size *n*; its specific meaning must be defined before setting up the recurrence.

## 2. Separating the cost of the current call from the cost of child calls

A recursive call has two cost components:

1. **Cost at the current call**: checking the stopping condition, computing indices, splitting data, executing loops, allocating memory, or combining results.
2. **Cost of child calls**: the time spent by the recursive calls that are spawned.

Let *c(n)* be the cost at a call of size *n*, excluding the time of child calls. Suppose that call creates *k* subproblems of sizes *n₁, n₂, ..., nₖ*. If the program executes all child calls, the total time has the form:

~~~text
T(n) = c(n) + Σ(i = 1..k) T(n_i)
~~~

This is the fundamental template for setting up a recurrence relation. Each *nᵢ* must be derived from the actual arguments of the child call.

For a base case, the function does not recurse further. If the smallest size is *n₀*, we must state the base condition, for example:

~~~text
T(0) = Θ(1)
~~~

or:

~~~text
T(1) = Θ(1)
~~~

The base cost can be constant, but we should not assume so by default if the base case still has to process a significant amount of data.

### When to add, when to take the maximum?

If a call executes multiple child calls sequentially, their times are added together. For example, merge sort must sort both the left half and the right half, so there are two recursive time terms.

If the program chooses only **one** recursive branch depending on the data, each run follows only one branch. When analyzing the worst case, we usually take the branch with the largest cost:

~~~text
T(n) = c(n) + max { T(n_i) : i thuộc B(n) }
~~~

where *B(n)* is the set of branches that can be chosen at size *n*. For average-case analysis, we must consider the probability of choosing each branch and the input distribution; we cannot automatically replace taking the maximum with addition.

If a loop calls the same recursive function multiple times, count the number of calls and the size of each argument. For instance, if there are *n* child calls, each processing size *n-1*, the recursive part may produce *nT(n-1)*. Do not confuse the number of calls with the depth of a recursive branch.

## 3. Proving that child calls are strictly smaller

A recurrence model is meaningful only when the algorithm progresses toward a base case. Typically, we choose a **decreasing measure** that is a non-negative integer and prove that this measure decreases after every recursive step.

With size *n*, common forms of decrease are:

- Decreasing by a fixed amount: *n' = n-1*.
- Decreasing by a factor: *n' = floor(n/2)* or *n' = ceil(n/2)*.
- Decreasing by data structure: the number of nodes in a subtree is smaller than the number of nodes in the current tree.
- Decreasing by another quantity: for example, the number of unprocessed elements, the number of remaining edges, or a pair of integers in lexicographical order.

If every child call has a smaller decreasing measure and that measure cannot decrease forever below 0, the recursion will terminate. This is the idea of a well-ordered quantity, often called a *variant* or *termination measure*.

Merely seeing a parameter change is not enough to conclude that recursion terminates. For example, if a function calls itself again with the same size *n* and no other state makes progress, the recurrence may not terminate. If parameter *n* does not decrease while another quantity decreases, state that quantity explicitly and prove that it decreases in every branch.

The stopping condition in the code must also match the model. If the code stops when *n ≤ 1*, use the corresponding base condition. If the code can receive an empty input, handle *n = 0* separately; avoid writing a formula *n-1* and applying it to *n=0* when that call is invalid.

## 4. Procedure for setting up a recurrence from recursive code

We can build a model in the following sequence:

1. **Identify the input state of a call.** Specify which data is passed into the function and which part of the data still needs to be processed.
2. **Choose a size-measuring function.** Set *n = size(x)*, or use multiple parameters if needed.
3. **Read the base condition.** Record the size at which the function stops recursing and the cost to handle that case.
4. **Count the child calls.** Distinguish calls executed together according to the algorithm's structure from branches where only one is chosen.
5. **Compute the size of each subproblem.** Base this on the data segment or arguments passed, not on the function name.
6. **Count the work at the current call.** Account for loops, data splitting, copying, comparisons, and combining results.
7. **Write the recurrence and state the type of analysis.** Specify whether worst-case, best-case, average-case, or expected time is being analyzed.

A useful recording template is:

| Component | Question to answer |
|---|---|
| Current size | What amount of data does *n* measure? |
| Base case | When does recursion stop? |
| Child call count | How many calls are executed in a single run? |
| Child sizes | What problem size does each new argument create? |
| Local work | Before and after child calls, what does the function do? |
| Decreasing measure | Why does every branch eventually reach a base case? |
| Cost type | Are we modeling time, memory, or another resource? |

## 5. Example: reducing the problem by one element

Consider a function that computes the sum of numbers in an array by adding the last element to the sum of the rest:

~~~text
SUM(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM(A, n - 1)
~~~

A call with parameter *n* processes *n* elements. It creates exactly one child call of size *n-1*. The work outside the child call consists only of a condition check and an addition, so its cost is Θ(1).

We have:

~~~text
T(0) = Θ(1)
T(n) = T(n-1) + Θ(1), với n > 0
~~~

Unrolling a few steps:

~~~text
T(n) = T(n-1) + c
     = T(n-2) + 2c
     = T(n-3) + 3c
     = ...
     = T(0) + nc
~~~

Therefore *T(n) = Θ(n)*. There are *n+1* calls including the base call, and stack depth grows linearly with *n*. If each call frame uses constant memory, stack memory is Θ(n).

This example shows that the number of calls and the depth can both be linear, yet they are two distinct quantities. In a branching algorithm, the total number of calls can be much larger than the maximum depth.

## 6. Example: continuing on only half of the problem

Binary search on a sorted segment compares the middle element with the target value. After the comparison, the algorithm continues only in the left half or the right half:

~~~text
BINARY-SEARCH(A, left, right, target):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == target:
        return mid
    if target < A[mid]:
        return BINARY-SEARCH(A, left, mid - 1, target)
    return BINARY-SEARCH(A, mid + 1, right, target)
~~~

The current size is the number of elements in the range [left, right]. Each unsuccessful call makes only one child call, of size at most floor(*n/2*). The local cost is Θ(1), so the worst-case model can be written as:

~~~text
T(n) = T(floor(n/2)) + Θ(1), với n > 1
T(0) = Θ(1), T(1) = Θ(1)
~~~

After *j* divisions, the remaining size is at most *n/2ʲ*. We stop when at most one element remains, so the number of divisions is proportional to log₂ *n*. It follows that:

~~~text
T(n) = Θ(log n)
~~~

Stack depth is also Θ(log *n*), since each call waits for only one child call. Note that the branch where the element is found can terminate early; the result above describes the worst-case bound by segment size.

## 7. Example: one call creating two subproblems

Merge sort divides an array into two halves, sorts both halves, and merges the two results. With *n* elements, the two subproblems have sizes approximately *n/2*. The merge step takes linear time in the total number of elements:

~~~text
T(n) = T(floor(n/2)) + T(ceil(n/2)) + Θ(n)
~~~

When ignoring rounding differences in asymptotic analysis, we often write:

~~~text
T(n) = 2T(n/2) + Θ(n)
~~~

with *T(1) = Θ(1)*. At each level of the recursion tree, the total merge work is Θ(n). There are Θ(log n) levels, so:

~~~text
T(n) = Θ(n log n)
~~~

The two child calls are executed sequentially in a standard program, yet both must finish. Hence their times are added. Stack depth remains Θ(log n): at any given time, one recursive branch goes down to the base level and unwinds before the other branch completes.

If the merge operation creates auxiliary arrays of total size *n*, auxiliary memory can be Θ(n), in addition to the Θ(log n) stack space. This example highlights that a time recurrence does not automatically tell us the total memory required.

## 8. Example: multiple calls that may repeat the same subproblem

Direct recursive definition of Fibonacci:

~~~text
FIB(n):
    if n <= 1:
        return n
    return FIB(n - 1) + FIB(n - 2)
~~~

For *n > 1*, a call creates two child calls of sizes *n-1* and *n-2*. Each call performs only constant work outside the child calls:

~~~text
T(n) = T(n-1) + T(n-2) + Θ(1)
~~~

The recursion tree has many branches and certain states, such as *FIB(n-2)*, are recomputed in multiple places. Running time grows exponentially; a commonly used bound is O(2ⁿ). The takeaway here is: **the number of distinct states** and **the number of function calls** are not necessarily equal.

If computed results are stored via memoization, each value *FIB(i)* only needs to be computed once. There are *n+1* states from 0 to *n*, each doing constant work besides looking up and calling smaller states. Time drops to Θ(n), with Θ(n) memory to store results. The time recurrence now needs to model uncomputed states rather than counting every repeated call as in naive recursion.

## 9. From call sizes to the recursion tree

Each call can be visualized as a node in a recursion tree. The root is the problem of size *n*; the children of a node are the subproblems created by that call. Each node carries a local cost *c(s)*, where *s* is the problem size at that node.

Total execution time is the sum of local costs across all visited nodes:

~~~text
T(n) = tổng c(size(v)) trên mọi nút v được thăm
~~~

This view is useful when:

- Each call creates multiple subproblems.
- Subproblem sizes are unequal.
- Work per level varies with depth.
- Multiple calls of the same size appear in different branches.

Some common shapes:

| Tree shape | Intuition about call count or depth |
|---|---|
| One child, size decreases by *n-1* | A single path of length about *n* |
| One child, size decreases to *n/b*, *b > 1* | Depth about log_b *n* |
| *a* children, each of size *n/b* | Each level can have about *aʲ* nodes at depth *j* |
| Multiple branches with overlapping states | May recompute the same subproblem many times |

For recurrences close to the form *T(n) = aT(n/b) + f(n)*, the Master theorem can help find the solution under appropriate conditions. However, before applying a recurrence-solving theorem, one must correctly set up the branch count, each branch's size, and the local cost. Do not force a recurrence with unequal child sizes or varying branch counts into the standard form without proving that the approximation is valid.

## 10. Analyzing memory separately from time

Each call typically needs a stack frame to store parameters, local variables, and the return address after the child call finishes. If a call of size *n* makes a child call of size *n'*, and each frame uses Θ(1) memory, the stack portion can be modeled by:

~~~text
S(n) = S(n') + Θ(1)
~~~

Therefore, recursion reducing *n* by one unit usually needs Θ(n) stack memory; recursion that halves and goes deep along only one branch usually needs Θ(log n).

With multiple child calls, we must consider the lifetime of data:

- If child calls run sequentially and the previous branch's results are released before the next branch needs memory, stack space typically depends on the deepest branch.
- If results or memory regions from multiple branches are kept simultaneously, memory may have to add the live parts.
- If each call creates an auxiliary array, node structure, or copy of data, that memory must be added into the model.

Hence, model time and memory separately. Recursion depth tells us the maximum number of call frames on a single path; it does not tell us the total number of calls in the entire tree, nor does it automatically account for allocated auxiliary arrays.

## 11. Common modeling mistakes

**Using the wrong size.** If a function receives an array but only processes a subarray, the size is the length of the subarray, not the length of the whole array if the two quantities differ.

**Recording only the size of the first call.** The size of every argument passed in all branches must be determined. When halving, child sizes can be floor(*n/2*) and ceil(*n/2*), not always exactly *n/2*.

**Forgetting local work.** A call may scan the entire array before recursing or after receiving results. Then *c(n)* can be Θ(n), not Θ(1).

**Adding mutually exclusive branches.** If a conditional chooses only one branch, do not add the times of all branches as if they all ran. For the worst-case bound, consider the most expensive branch that can occur.

**Confusing call count with depth.** A tree can be very wide yet shallow, or narrow yet deep. Count total nodes to analyze time; examine the longest path to analyze stack depth.

**Ignoring repeated states.** Two calls may solve the same subproblem. If the algorithm does not store results, they may still be executed many times; if memoization is used, count the states actually computed.

**Failing to prove termination.** A formula that appears to decrease in the main branch may still have another branch that makes no progress. All reachable branches must be checked and matched against the base condition in the code.

**Using the time recurrence to conclude memory.** The two resources follow different addition rules. Identify call frames, live data, and auxiliary memory before concluding.

## 12. Self-checking your model

For each recursive function, try answering the following questions before solving the recurrence:

- What dataset or state is a call processing?
- What quantity measures the size of that state?
- At what size does the base case occur?
- How many child calls are actually executed in a single run?
- From which arguments is each subproblem's size derived?
- Are all child calls executed, or is only one branch chosen?
- What operations make up the local cost?
- What quantity decreases to guarantee the algorithm terminates?
- Is the model describing worst-case time, average-case time, expected time, or memory?

### Short exercises

**Exercise 1.** A function processes *n* elements, drops the last element, and calls itself on *n-1* elements. Each call performs only a constant number of operations. Write the recurrence and state the stack depth.

**Exercise 2.** A function splits a segment into two nearly equal parts, recurses on both parts, and then scans the entire segment exactly once to combine the results. Identify the sizes of the two child calls and the local cost.

**Exercise 3.** A function recurses on only half of a segment, but beforehand scans the entire segment to find the split point. Explain why the local cost is linear and write the recurrence form.

**Exercise 4.** A function creates two calls of sizes *n-1* and *n-2*. Explain why we cannot conclude the running time just by looking at the depth of a single branch.

### Answer hints

1. *T(0) = Θ(1)*, *T(n) = T(n-1) + Θ(1)*. Stack depth is Θ(n).
2. The two child sizes are approximately floor(*n/2*) and ceil(*n/2*); the combining work is Θ(n). The recurrence is the sum of the two child costs plus Θ(n).
3. There is only one child call of size around *n/2*, but the step to find the split point scans *n* elements. Therefore *T(n) = T(floor(n/2)) + Θ(n)*.
4. A deep path does not reflect the number of nodes in other branches. Time depends on the total cost of the entire recursion tree; two branches can continue spawning many more calls and repeating states.

## Conclusion

Modeling a call begins with accurately identifying the state the call is solving and choosing a quantity to measure the size of that state. From the arguments passed to child calls, we derive the new sizes; from the remaining operations, we compute the local cost. Combining these components with the base condition produces a recurrence relation that reflects the true structure of the algorithm.

A good model must explain all three things: why recursion terminates, which calls contribute to total time, and how depth together with live data affect memory. This is the foundation for solving recurrences and comparing algorithms across input sizes.
