# In-place algorithms and conventions for stack space

## In-place algorithms and conventions for stack space

An algorithm can run fast and still require too much auxiliary memory to handle large inputs. When analyzing memory, we must distinguish input data, output results, and the memory region that the algorithm uses temporarily during execution. An **in-place** algorithm usually operates directly on the input data region and uses only a very small amount of auxiliary memory.

However, the fact that an algorithm declares only a few temporary variables is not enough to conclude that it uses O(1) auxiliary memory. If the algorithm makes recursive calls, each active call may require its own stack frame. Recursion depth can cause total stack memory to grow with the input size. Therefore, when evaluating an in-place algorithm, one must clearly state the convention on whether stack space is counted in auxiliary memory.

This lesson belongs to the **Space and Allocation** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

After this lesson, learners can:

- Distinguish input memory, output memory, and auxiliary memory.
- Explain the usages of the term "in-place algorithm" and the conditions for an algorithm to be considered in-place.
- Analyze auxiliary memory in terms of temporary variables, allocated regions, and simultaneously live data.
- Describe the role of the call stack and stack frames in the abstract model.
- Compute stack memory from recursion depth and the frame size of each call.
- Compare a recursive implementation with an iterative implementation or one using an explicit stack.
- Identify cases where recursion increases memory even though each call uses only a few local variables.
- Clearly state memory conventions when reporting space complexity.

## 1. Types of memory in algorithm analysis

When an algorithm receives an input of size n, the total memory used can consist of several components. A useful classification is:

1. **Input memory:** where the data the algorithm needs to process is stored, such as an array of n elements.
2. **Output memory:** where the produced result is stored, such as a new array or a list of answers.
3. **Auxiliary memory:** additional memory that the algorithm uses during processing, excluding the input storage under standard conventions.
4. **Stack memory:** the region serving function calls, local variables, return information, and execution state; this is usually a component of auxiliary memory.
5. **Dynamically allocated memory:** regions requested at runtime, usually managed via the heap or the runtime environment's allocator.

These categories are an analytical conceptualization. On a specific system, the compiler, virtual machine, and operating system may organize memory differently. The goal of algorithm analysis is to count the required amount of memory in terms of input size, independent of any specific physical address or layout.

### 1.1. Total memory and auxiliary memory

Suppose an algorithm receives an array A of n elements and creates a result array B also having n elements.

- A occupies Θ(n) input memory.
- B occupies Θ(n) output memory.
- Index and temporary variables may occupy only Θ(1) auxiliary memory.

If reporting only auxiliary memory, we can say the algorithm uses Θ(1) auxiliary memory, even though the total amount of memory the program holds may be Θ(n) due to A and B.

Therefore, the statement "the algorithm uses O(1) memory" needs to state its convention. It can mean:

- O(1) auxiliary memory, excluding input storage and possibly excluding output; or
- O(1) total memory, a stronger requirement that rarely holds for algorithms that must store an input of size n.

In algorithm analysis, the term "auxiliary space" usually refers to extra memory beyond the input data. Some problems also separate output memory. Always state the accounting convention clearly before comparing two algorithms.

### 1.2. Auxiliary memory is not just the number of declared variables

An integer variable usually occupies a fixed number of words in standard machine models. However, a reference variable can point to a large array or data structure allocated elsewhere.

Example:

    temp = new Array(n)

The source code declares only one variable temp, yet the allocated array region has n elements and occupies Θ(n) memory.

Conversely:

    temp = A

may only create a reference to the same data region A, without copying the entire array. However, if subsequent operations create copies, slices, or new structures, memory can increase.

When analyzing, count the data regions actually created or retained, not merely the number of variable names in source code.

## 2. What is an in-place algorithm?

An in-place algorithm processes data directly on the input storage region and uses only a small amount of auxiliary memory relative to the data size.

A commonly used definition in basic analysis is:

\[
S_{\mathrm{aux}}(n)=O(1)
\]

where S_aux is auxiliary memory, excluding input storage. Under this strict convention, an in-place algorithm uses a fixed number of words for temporary variables, indices, and references, without creating additional structures that grow with n.

However, some texts use the term "in-place" in a broader sense, allowing a small amount of auxiliary memory such as O(log n), especially when ignoring the recursion stack or treating it as a separate cost. Because usage is not completely uniform, a good report should explicitly state:

- Whether input memory is counted.
- Whether output memory is counted.
- Whether the call stack is counted in auxiliary memory.
- Whether auxiliary memory is O(1), O(log n), or another function.

### 2.1. Example of reversing an array in-place

An array can be reversed by swapping elements at the two ends, then moving inward toward the middle.

    reverse(A):
        left = 0
        right = length(A) - 1

        while left < right:
            temp = A[left]
            A[left] = A[right]
            A[right] = temp

            left = left + 1
            right = right - 1

The algorithm uses only three auxiliary variables of fixed size: left, right, and temp. Each iteration swaps two elements directly inside A. No second array is created.

- Time: Θ(n), since there are roughly n/2 swaps.
- Auxiliary memory: Θ(1).
- Input memory: Θ(n), kept at the same size while its contents change.

Under the convention excluding input, this is an in-place algorithm with constant auxiliary memory.

### 2.2. Example of swapping two elements

A swap can use a temporary variable:

    temp = A[i]
    A[i] = A[j]
    A[j] = temp

Three variables or values are used in a fixed amount of memory. If elements have fixed size in the model under consideration, the swap needs O(1) auxiliary memory.

Some languages have a direct swap operation or support swapping by reference. Regardless of syntax differences, the analytical question remains whether an additional copy of size depending on n is created.

### 2.3. In-place algorithms can modify the input

Being in-place usually comes with modifying the input data. This can save memory, but it also changes the function's contract.

If the caller needs to preserve the original array, they may have to copy the array before calling the algorithm:

    copy = clone(A)
    reverse(copy)

In that case, reverse itself can still use O(1) auxiliary memory on the array copy, but the entire workflow incurs an extra Θ(n) memory for the copy.

One must distinguish the complexity of the analyzed function from the complexity of the surrounding workflow.

## 3. Things that are not synonymous with in-place

### 3.1. Not creating a new array does not guarantee O(1) auxiliary memory

An algorithm may not create an auxiliary array yet still use a deep recursion stack or another data structure that grows with n.

Example:

    function visit(i):
        if i == n:
            return
        visit(i + 1)

The function creates no new array and each call uses only one index variable. Yet there are n + 1 active calls before hitting the base case. If each stack frame occupies O(1) memory, total stack memory is Θ(n).

Therefore, if stack space is counted in auxiliary memory, this algorithm does not use O(1) auxiliary memory.

### 3.2. Modifying input data does not automatically prove an algorithm is in-place

An algorithm can modify A while simultaneously creating a hash table of size n. It still modifies data in place, yet the auxiliary memory of the hash table is Θ(n).

Being in-place does not merely mean the input is mutated. It refers to the amount of additional memory required.

### 3.3. Output can occupy a lot of memory

An algorithm can use O(1) working memory yet have to return n results. If output is counted in total memory, the algorithm still requires Θ(n) memory for the results.

For example, creating a list containing all numbers from 1 to n requires Θ(n) output memory, even if each number is computed using a constant number of temporary variables.

When saying "O(1) auxiliary memory", one must clarify whether output is excluded from the count.

## 4. Stack memory and stack frames

When a function is called, the program must save enough state to continue execution after the function finishes. The common function-call model uses a memory region organized on the stack principle: new calls are pushed onto the top, and finished calls are popped from the top.

Each active call is usually modeled by a **stack frame**. A frame can contain:

- Parameters or information needed to access parameters.
- Local variables that must be stored in memory.
- Return address or information to return to the caller.
- Registers that need to be saved and restored.
- Temporary values or spill areas when registers are insufficient.
- Runtime environment management information.

This is an abstract model for analysis. Compilers can keep some values in registers, eliminate unnecessary variables, merge frames, or optimize calls. Languages and platforms also have different calling conventions. One should not assume a frame always has one exact layout or fixed size across all systems.

### 4.1. Stack depth

Stack depth is the number of calls active simultaneously.

If a function recursively calls itself before the current call finishes, the new call is added to the active state. When the deepest call finishes, the earlier calls resume and finish one by one.

Example:

    function countdown(n):
        if n == 0:
            return
        countdown(n - 1)

When calling countdown(n), there are calls with arguments n, n - 1, ..., 0. The number of simultaneous calls is n + 1, so the depth is Θ(n).

If each frame occupies O(1) memory, total stack memory is:

\[
S_{\mathrm{stack}}(n)=\Theta(n)
\]

### 4.2. Size of each frame

If every call has a frame size bounded by a constant C, and the maximum depth is d(n), then:

\[
S_{\mathrm{stack}}(n)=O(d(n))
\]

If frame size varies with recursion level i, one must sum the sizes of all active frames:

\[
S_{\mathrm{stack}}(n)
=
\sum_{i\in\text{active calls}}s_i
\]

For example, if the frame at level i contains a local region of size Θ(i), the sum across d levels can be:

\[
\sum_{i=1}^{d}\Theta(i)=\Theta(d^2)
\]

Therefore, the formula O(d) only applies when each frame's size is O(1). One must not infer stack memory solely from depth while ignoring each call's local data.

### 4.3. Stack memory is simultaneous memory

When a call returns, its frame can be reclaimed or reused. Therefore, stack memory is usually analyzed by the amount of state simultaneously alive at peak time, not by summing every frame ever created over the entire execution.

For example, a function calls a helper function and waits for the helper to return. While the helper runs, the caller's frame remains active. After the helper finishes, its frame is no longer needed.

Conversely, if a function makes a recursive call before finishing, the earlier call's frame stays alive while the subsequent call executes. Recursion depth determines the number of simultaneous frames.

## 5. Computing memory for linear recursion

Consider recursive factorial:

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Each call waits for the result from the call factorial(n - 1). Therefore, frames cannot be freed until the deepest call returns.

Recursion depth is Θ(n). Each frame contains a constant amount of information in the simple model. Thus:

\[
S_{\mathrm{stack}}(n)=\Theta(n)
\]

Running time is also Θ(n), but the two results come from two different counts:

- Time: there are n calls and each call performs O(1) work outside the child call.
- Memory: there are Θ(n) simultaneously active frames at maximum depth.

If written iteratively:

    function factorial_iterative(n):
        result = 1
        for i = 2 to n:
            result = result * i
        return result

The iterative version uses one result variable and index i. Under the fixed-word-size integer model, auxiliary memory is Θ(1). If the result is a big integer whose bit count grows with n, one must add the memory for representing the result; the fixed-word model is no longer sufficient.

### 5.1. Two-branch recursion and simultaneous calls

A recursion tree can generate a huge total number of calls without necessarily keeping all those calls on the stack at the same time.

Example:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

The total number of calls grows exponentially, but the longest call-path depth is only Θ(n). When recursion executes sequentially as in the code above, calls in the first branch complete before the second branch of the parent call executes. Therefore, stack memory is Θ(n), not equal to the total number of nodes in the recursion tree.

This illustrates the difference between:

- Total number of calls created across the entire process.
- Number of simultaneously active calls at the peak moment.

Time usually depends on total work; stack memory depends on depth and the sizes of live frames.

## 6. Tail recursion and tail-call optimization

A recursive call is tail-recursive if the result of that call is returned directly, with no remaining computation to perform in the current call after the child call finishes.

Example:

    function factorial_tail(n, acc):
        if n <= 1:
            return acc
        return factorial_tail(n - 1, n * acc)

The recursive call is the final operation of the branch. Some languages or compilers can optimize tail calls by reusing the current frame, turning the process into an iterative form in terms of stack usage.

However, tail-call optimization is not guaranteed in every language and every compilation mode. If the environment does not guarantee this optimization, we must still count Θ(n) stack depth for the recursive implementation above.

One should not conclude a function uses O(1) memory merely because the recursive call is in the tail position. Rely on guarantees of the language or runtime environment, or convert to a loop when an explicit guarantee is needed.

### 6.1. Converting tail recursion into a loop

We can rewrite factorial_tail as:

    function factorial_loop(n):
        acc = 1
        while n > 1:
            acc = acc * n
            n = n - 1
        return acc

The iterative version keeps state in a fixed number of variables. If each variable occupies a fixed amount of memory, control auxiliary memory is Θ(1).

This conversion not only reduces the risk of stack overflow but also makes the memory convention clearer. However, for algorithms where each call must return to perform multiple tasks after the child call, converting to a loop may require an explicit stack to store state.

## 7. Divide-and-conquer recursion and stack memory

Recursion depth depends on how the problem is split, not just on the total number of calls.

### 7.1. Halving the problem

An algorithm that splits a problem of size n into subproblems of size roughly n/2 usually has Θ(log n) recursion depth, if each branch descends along a sequence of sizes decreasing by half.

If at each level only one child call is active along a branch, with each frame O(1), then:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n)
\]

For example, recursive binary search can recurse on half of the array. The depth is Θ(log n), and stack memory is also Θ(log n) under the constant-frame model.

### 7.2. Recursive and iterative binary search

Recursive version:

    function binary_search(A, low, high, target):
        if low > high:
            return -1

        mid = floor((low + high) / 2)

        if A[mid] == target:
            return mid
        if target < A[mid]:
            return binary_search(A, low, mid - 1, target)
        return binary_search(A, mid + 1, high, target)

Each call reduces the search range size by roughly half. Depth is O(log n), hence stack memory is O(log n).

Iterative version:

    function binary_search_iterative(A, target):
        low = 0
        high = length(A) - 1

        while low <= high:
            mid = floor((low + high) / 2)

            if A[mid] == target:
                return mid
            if target < A[mid]:
                high = mid - 1
            else:
                low = mid + 1

        return -1

The iterative version keeps only low, high, and mid, so it uses O(1) auxiliary memory. Both take O(log n) time, yet they differ in stack memory.

### 7.3. Multiple child calls with only one branch running

A function can make two child calls in sequence:

    left_result = solve(left_part)
    right_result = solve(right_part)
    return combine(left_result, right_result)

While solve(left_part) is running, the current frame and the left-side frames are alive. After the left branch finishes, it returns; when solve(right_part) runs, the frames of the left branch have usually been reclaimed. Maximum depth is determined by the deepest path, plus waiting parent frames.

If two branches are executed sequentially, do not add the memory of both subtrees as if they coexisted. If two branches are executed in parallel, peak memory can increase because multiple branches are active simultaneously.

## 8. Explicit stack instead of recursion

A recursive algorithm can be simulated using a program-managed stack structure. Instead of letting the function-call mechanism save state, we store state in a data structure.

For example, depth-first tree traversal can be written recursively:

    function preorder(node):
        if node == null:
            return
        visit(node)
        preorder(node.left)
        preorder(node.right)

Or using an explicit stack:

    function preorder_iterative(root):
        if root == null:
            return

        stack = [root]

        while stack is not empty:
            node = stack.pop()
            visit(node)

            if node.right != null:
                stack.push(node.right)
            if node.left != null:
                stack.push(node.left)

Both approaches need to store the state of nodes awaiting processing. The recursive version uses the call stack; the iterative version uses an explicit stack structure in auxiliary memory.

If the tree has height h, the DFS traversal stack may require O(h) elements in a suitable implementation. For a skewed tree, h can be Θ(n); for a balanced tree, h is Θ(log n).

Converting recursion to an explicit stack does not automatically reduce memory. It provides control over the state-storage structure, size limits, processing order, and out-of-memory handling.

## 9. Quicksort: time and stack space are two different analyses

Quicksort partitions the array around a pivot and then sorts the subsegments. The partition step can be performed in place using two indices and swaps, without needing an auxiliary array of size n.

However, the recursive version still needs to store calls processing the subsegments. Therefore, one must separate:

- Memory of the partition step.
- Stack memory of quicksort calls.
- Total peak auxiliary memory.

### 9.1. In-place partitioning

A partition step usually uses left, right, pivot indices, and a temporary variable to move elements smaller than the pivot to one side and elements larger than the pivot to the other side.

If only a fixed number of variables are used and swaps happen directly in the array, partition has O(1) auxiliary memory.

### 9.2. Recursion depth depends on the split

If the pivot splits the array into two nearly equal parts, recursion depth is O(log n). If the pivot repeatedly produces one part of size n - 1 and the other empty, depth can be Θ(n).

Thus, the standard recursive version can have:

- O(log n) stack memory in the balanced-split case.
- O(n) stack memory in the repeatedly unbalanced-split case.

Time also depends on partition quality, but time must not be equated with stack space. An expected O(n log n) time analysis does not automatically prove every run uses only O(log n) stack.

### 9.3. Bounding depth by recursing on the smaller branch

One technique is to always recurse on the smaller segment and use a loop to continue processing the larger segment.

    quicksort(A, low, high):
        while low < high:
            pivot_index = partition(A, low, high)

            left_size = pivot_index - low
            right_size = high - pivot_index

            if left_size < right_size:
                quicksort(A, low, pivot_index - 1)
                low = pivot_index + 1
            else:
                quicksort(A, pivot_index + 1, high)
                high = pivot_index - 1

Each recursive call processes a segment no larger than roughly half the current segment. Therefore, stack depth is bounded by O(log n), even when partitioning is very unbalanced. The loop continues processing the larger side without creating additional recursive frames for that side.

This technique controls stack memory. It does not change the nature of partition and does not guarantee quicksort time is always O(n log n); if the pivot is repeatedly unbalanced, worst-case time can still be Θ(n²).

## 10. Conventions for counting stack memory

There are multiple ways to report space complexity. To avoid misunderstanding, state the convention clearly.

### 10.1. Convention counting stack space in auxiliary memory

Under the full convention commonly used in resource analysis, every active call frame is auxiliary memory. Under this convention:

- Iterative function with a fixed number of variables: O(1).
- Linear recursion with depth n and O(1) frame: O(n).
- Binary-splitting recursion with depth log n and O(1) frame: O(log n).
- Recursion with a local array of size n in each frame: must sum the local regions of all active frames.

This is the appropriate approach when estimating the amount of memory the program needs to hold during execution.

### 10.2. Convention separating stack space into its own item

Some texts report "O(1) auxiliary memory" for explicit working data and report "O(log n) recursion stack" on a separate line.

This presentation can be helpful for comparing auxiliary data structures against the control overhead of recursion. However, stack space must not be ignored when evaluating total peak memory.

For example, recursive binary search can be described as:

- Working memory excluding stack: O(1).
- Recursion stack: O(log n).
- Total auxiliary memory including stack: O(log n).

### 10.3. Do not assume the compiler will eliminate frames

A compiler can optimize by:

- Eliminating unnecessary local variables.
- Keeping values in registers.
- Inlining a small function.
- Optimizing tail calls if the environment permits.
- Reusing memory regions after values' lifetimes end.

These optimizations affect actual frame size. However, algorithm analysis should be based on the guarantees of the chosen model or platform. If there is no tail-recursion optimization guarantee, count recursion depth as usual.

## 11. Recursion depth, frame size, and peak memory

A general formula for stack memory at time t is:

\[
S_{\mathrm{stack}}(t)
=
\sum_{f\in A(t)}s(f)
\]

Where A(t) is the set of active calls at time t and s(f) is the frame size of call f.

Peak stack memory is:

\[
S_{\mathrm{stack}}^{\max}
=
\max_t S_{\mathrm{stack}}(t)
\]

If every frame has size at most C and the maximum depth is d(n), we have:

\[
S_{\mathrm{stack}}^{\max}\le C\,d(n)=O(d(n))
\]

If each frame has size at least some positive constant and depth reaches d(n), we also have a lower bound Ω(d(n)); in that case, memory is Θ(d(n)).

### 11.1. Example where frames have local data growing with n

Suppose each call creates a local array of size n:

    function recurse(k):
        local = new Array(n)
        if k == 0:
            return
        recurse(k - 1)

If the depth is d, each frame keeps a Θ(n) array until the child call finishes. Stack memory plus local arrays can be:

\[
S(n,d)=\Theta(nd)
\]

If d = Θ(n), the total can be Θ(n²). This is why one must examine live data in each frame, not just count the number of frames.

In a specific language, local arrays may be allocated on the heap instead of the stack. Despite the different physical location, if each call keeps its own array simultaneously alive, total memory must still be counted.

### 11.2. Data shared by reference

If calls all receive a reference to array A instead of copying the array, each frame may store only an O(1) reference. Array A is counted only once.

Example:

    function search_range(A, low, high):
        ...
        search_range(A, new_low, new_high)

Passing A by reference or via a non-copying mechanism avoids creating an n-element copy at each call. However, languages may have different parameter-passing rules; one must check whether large data is copied.

## 12. Limited stack and overflow risk

The stack usually has a capacity limit imposed by the execution environment, operating system, thread, or runtime configuration. If recursion is too deep or frames are too large, the program can exceed the limit and encounter a stack overflow error.

Common causes:

- Recursion without a proper base case.
- Linear recursion depth on very large inputs.
- Each frame containing many variables or large data regions.
- Branching recursion creating deep call paths.
- Thread stack size being smaller than assumed.

### 12.1. Rough estimate

If each frame occupies s bytes on average and the maximum depth is d, stack memory is approximately:

\[
M_{\mathrm{stack}}\approx s\,d
\]

This is only an estimate. Actual frame size depends on compiler, ABI, optimizations, data types, registers, and runtime.

Asymptotic analysis shows the trend with respect to n; to assess practical limits, one must check environment configuration and measure or inspect machine code when truly needed.

### 12.2. Ways to reduce the risk

- Convert linear recursion into a loop when state can be represented by a fixed number of variables.
- Use an explicit stack when control over element count and allocation error handling is needed.
- Bound input depth if the problem contract allows it.
- For divide and conquer, choose the recursive call order to control which branch is held on the stack.
- Verify the base case and progression of recursive parameters.

One should not eliminate recursion merely because it exists. Recursion can make an algorithm clearer and easier to prove. Decisions should be based on depth, frame size, environment limits, and memory requirements.

## 13. Comparing in-place algorithms and algorithms using auxiliary memory

| Algorithm or implementation | Typical auxiliary memory | Notes |
|---|---|---|
| Two-pointer array reversal | O(1) | Swaps directly on the input |
| Iterative selection sort | O(1) | Uses only indices and temporary variable |
| Iterative heapsort | O(1) | Heap is represented directly inside the array |
| Standard array merge sort | O(n) | Needs auxiliary region for merging |
| Iterative binary search | O(1) | Keeps boundary indices |
| Recursive binary search | O(log n) | Stack proportional to depth |
| Recursive DFS on a tree | O(h) stack | h is tree height |
| DFS using explicit stack | O(h) to O(n) | Depends on structure and push order |
| In-place quicksort partition | O(1) for partition | Excluding quicksort's stack |
| Standard recursive quicksort | O(log n) expected, O(n) worst-case for stack | Depends on partition imbalance |

Values in the table are common models, not rules for every variant. For example, merge sort can be implemented differently with different memory requirements; DFS can hold more waiting vertices than the height in a specific variant.

### 13.1. In-place heapsort

Heapsort builds a heap directly inside the input array, then repeatedly moves the largest element to the end of the array and restores the heap on the remaining part.

If sift-down operations are implemented with loops, the algorithm only needs a few index variables and temporary variables:

- Time: O(n log n).
- Auxiliary memory: O(1).
- Input data: sorted directly in place.

If a recursive sift-down function is used, stack proportional to heap depth, usually O(log n), must be added. When wanting to guarantee strict O(1) auxiliary memory, use the iterative version or state stack space separately.

### 13.2. Merge sort and buffers

Merge sort divides the array into smaller parts and merges the sorted parts. With common array implementations, the merge step uses an auxiliary buffer of size Θ(n). There is also an O(log n) recursion stack.

Total auxiliary memory remains Θ(n), because the buffer dominates. Reducing stack from O(log n) to O(1) does not change the overall memory order if the merge region still requires Θ(n).

This example shows why one must identify the dominant component rather than looking only at recursion.

## 14. In-place, stability, and data preservation are different properties

An in-place algorithm is not necessarily stable. Stability of a sorting algorithm states that elements with equal keys preserve their relative order after sorting.

For example, in-place selection sort can often swap a distant element with the minimum element, reversing the relative order of equal-key elements. It uses O(1) auxiliary memory yet is unstable under its standard implementation.

Conversely, an algorithm can be stable yet require Θ(n) auxiliary memory, like standard array merge sort.

One must also distinguish in-place from preserving input data:

- In-place usually allows modifying the input.
- Not modifying the input usually requires creating a copy or storing other state.
- Stability is a property about the relative order of elements with equal keys.

When choosing an algorithm, consider memory, stability, ability to modify input data, and running time together.

## 15. Procedure for analyzing memory of an in-place algorithm

When evaluating an algorithm, follow these steps:

1. Identify input size and input storage region.
2. Determine whether new output is created; state clearly whether output is counted in auxiliary memory.
3. List temporary variables, auxiliary arrays, lists, hash tables, and allocated structures.
4. Check which data is simultaneously live; do not add regions already freed or reused.
5. If there is recursion, determine maximum depth and the size of each active frame.
6. If there are nested function calls, count parent frames still alive while the child function runs.
7. If there is an explicit stack, count the maximum number of elements that structure holds.
8. Sum the simultaneous auxiliary memory components and take the dominant order.
9. Clearly state the convention on whether stack space and output space are counted.
10. If evaluating an implementation, check stack limits, allocation mechanisms, and environment-guaranteed optimizations.

For example, an iterative array-reversal algorithm has two indices and a temporary variable, so it uses Θ(1) auxiliary memory. If replaced by a recursive function that processes both ends and recurses on the smaller segment, depth can be Θ(n) if each step only drops one element at each end while segment length decreases by 2; in that case stack space is Θ(n). If each call halves the segment, depth can be Θ(log n). With the same operations on data, control organization can significantly alter peak memory.

## 16. Common mistakes

1. **Counting only declared variables.** A variable can reference a large dynamically allocated array.
2. **Ignoring the recursion stack.** Each active call can hold its own frame.
3. **Equating total number of calls with simultaneous frames.** Stack memory depends on maximum depth, not always equal to total calls.
4. **Assuming tail recursion always uses O(1) stack.** Tail-call optimization depends on language and runtime.
5. **Thinking modifying the input is enough to call an algorithm in-place.** The algorithm can still create a hash table or large buffer.
6. **Failing to state conventions for input and output.** O(1) auxiliary memory does not mean total program memory is O(1).
7. **Adding memory of finished calls.** One must count data simultaneously alive at peak time.
8. **Ignoring local variable sizes in each frame.** Frames containing large arrays can make total stack space grow faster than depth.
9. **Thinking switching to an explicit stack reduces memory.** It usually just moves state storage from the call stack to a program-managed data structure.
10. **Confusing in-place with stable.** The two properties describe different aspects.
11. **Not considering environment stack limits.** Deep recursion can overflow the stack even when asymptotic complexity is computed correctly.
12. **Using the fixed-word model for large data without stating assumptions.** Big integers, strings, and objects whose sizes depend on input must be counted in bytes or words appropriately.

## 17. Self-check exercises

### Exercise 1: In-place array reversal

An algorithm reverses an array using two indices left, right and one temporary variable. What is the auxiliary memory if each element has fixed size?

**Answer:**

The algorithm uses a fixed number of variables and creates no auxiliary array. Auxiliary memory is Θ(1). The input array still occupies Θ(n) memory and has its contents modified.

### Exercise 2: Linear recursion

A function calls itself with n - 1 until n equals 0. Each call uses an O(1) frame. What is the stack memory?

**Answer:**

There are Θ(n) active calls at maximum depth. Each frame is O(1), so:

\[
S_{\mathrm{stack}}(n)=\Theta(n)
\]

### Exercise 3: Recursive binary search

Each binary search call continues on half of the current segment. If each call's frame is O(1), what is the stack memory?

**Answer:**

Segment size decreases by half each time, so depth is Θ(log n). Because each frame is O(1):

\[
S_{\mathrm{stack}}(n)=\Theta(\log n)
\]

### Exercise 4: Input and output

A function takes an n-element array and creates an n-element result array. Besides the result array, the function uses only O(1) temporary variables. State the auxiliary memory and total memory under standard conventions.

**Answer:**

If input and output are excluded from auxiliary memory, auxiliary memory is O(1). The input and output arrays are each Θ(n), so total memory associated with the two arrays is Θ(n).

### Exercise 5: Many calls but shallow stack

An algorithm generates a recursion tree with Θ(2ⁿ) total calls, yet each call descends only one level deeper and the two branches are executed sequentially. If maximum depth is Θ(n) and each frame is O(1), what is the stack memory?

**Answer:**

Stack memory depends on the number of simultaneous frames along the deepest path, not on the total number of calls. Because depth is Θ(n), stack space is Θ(n).

### Exercise 6: Quicksort

A quicksort version partitions in place, yet uses standard recursion. Analyze stack space when partitioning is balanced and when partitioning is repeatedly maximally unbalanced.

**Answer:**

- Balanced: depth Θ(log n), stack space Θ(log n).
- Maximally unbalanced: depth Θ(n), stack space Θ(n).

Partition can use O(1) auxiliary memory in both cases; stack space is a separate component that must be added.

### Exercise 7: Tail recursion

A tail-recursive function makes n calls. Can one always conclude stack space is O(1)?

**Answer:**

No. Only when the language or runtime environment guarantees tail-call optimization can frames be reused. Without that guarantee, stack space must be counted by depth, which can be Θ(n).

### Exercise 8: Frames containing arrays

There are d active recursive calls. Each call keeps its own n-element array alive until the child call finishes. What is the memory for the local arrays?

**Answer:**

Each call keeps Θ(n) elements and there are d simultaneous calls. The total is:

\[
S(n,d)=\Theta(nd)
\]

If d = Θ(n), memory can be Θ(n²).

### Exercise 9: DFS on a tree

A tree has height h. Recursive DFS traversal, each frame O(1). What is the stack space? If a skewed tree has h = Θ(n), how does the result change?

**Answer:**

Stack space is O(h). For a balanced tree with h = Θ(log n), stack memory is O(log n). For a skewed tree with h = Θ(n), stack memory is O(n).

## 18. Conclusion on in-place algorithms and the stack

An in-place algorithm is usually understood as an algorithm requiring only a constant amount of auxiliary memory beyond the input data, though terminology usage can vary across texts. Therefore, one must explicitly state whether output memory and the recursion stack are counted in auxiliary memory.

The call stack stores the state of active functions. If each frame has constant size, stack memory is proportional to recursion depth. If frames contain large local data, one must sum the sizes of all simultaneously live frames. The total number of calls over the entire execution does not necessarily equal peak stack memory.

When evaluating an algorithm, consider both how it processes data and how it manages execution state. An algorithm can partition data in place yet still use large stack space; an iterative version can keep auxiliary memory constant while a recursive version requires O(log n) or O(n). Stating conventions clearly and computing peak memory makes comparing implementations more accurate.
