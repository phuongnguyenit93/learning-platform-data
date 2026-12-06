# Cost of copying and constructing subproblem inputs in each call

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we analyze the correctness, time, and space of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Recursion and Recurrences** chapter. When a recursive function splits a problem into subproblems, it may simply pass indices or references to the original data; or it may allocate new arrays, copy strings, build sublists, or serialize data for each call. The two organizations can produce the exact same call tree yet differ substantially in running time, allocation volume, and peak memory.

To analyze accurately, one must include the cost of **constructing subproblem inputs** in each call. The number of recursive calls is not enough to deduce running time. A call may perform only constant work, or it may copy a large portion of data before calling further.

## 1. A recursive call has multiple types of cost

Consider a function receiving an input of size n and recursing on sub-pieces of data. Costs at a single call may include:

- Checking the stopping condition and computing several variables.
- Determining the boundaries of subproblems.
- Creating new objects or memory regions.
- Copying elements from parent data to child data.
- Converting formats, filtering, or normalizing data.
- Invoking child functions and combining results.

Let \(C(n)\) be the non-recursive cost of a call of size n. If the call creates k subproblems of sizes \(n_1,n_2,\ldots,n_k\), the general time relation is:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+C(n)
\]

where \(C(n)\) must account for all work at the current call, including the cost of constructing and copying child data.

If copying each element takes constant time and a total of m(n) elements are copied, the copying cost is \(\Theta(m(n))\). If creating an n-element structure requires initializing each element, construction cost is also typically \(\Theta(n)\).

Do not automatically treat creating an n-element array as \(O(1)\). Identify the actual operations: allocating memory, initializing slots, copying data, or merely creating a descriptor object for a data segment.

### 1.1. Subproblem size versus subproblem input size

These two concepts are related but not always identical.

- **Subproblem size** measures the amount of work the child call must solve.
- **Subproblem input size** measures the amount of data constructed, copied, or retained for the child call to use.

For example, a subproblem might only need to process the segment from index l to r in the original array. Problem size is \(r-l+1\), yet if two indices l and r are passed then newly created data consists only of a constant number of variables. If a new array containing that entire segment is created, the number of copied elements is proportional to \(r-l+1\).

Therefore, the same subproblem size can come with different data-passing costs depending on the implementation.

### 1.2. Separating the quantities to track

When analyzing a recursive algorithm with allocations, distinguish:

| Quantity | Question |
|---|---|
| Call count | How many times is the function called in total? |
| Processing cost per node | How many operations outside child calls does each call perform? |
| Total elements copied | Summed over the entire recursion tree, how many elements are copied? |
| Total bytes allocated | Across the entire run, how many bytes were requested for allocation? |
| Peak live space | At the highest point, how many bytes are alive simultaneously? |
| Stack depth | How many call frames are active simultaneously on a recursion path? |

These quantities can have different asymptotic orders. For example, an algorithm may have \(\Theta(n)\) leaf calls, \(\Theta(n\log n)\) total elements copied, and need only \(O(n)\) peak auxiliary memory under sequential execution.

## 2. Passing data segments by indices versus copying into new arrays

Consider the problem of summing the elements of array A. We divide the array into two halves and sum each half.

### 2.1. Passing indices

~~~text
SUM-RANGE(A, left, right):
    if left == right:
        return A[left]

    mid = floor((left + right) / 2)
    x = SUM-RANGE(A, left, mid)
    y = SUM-RANGE(A, mid + 1, right)
    return x + y
~~~

Each child call receives a reference to the same array A and two indices specifying the segment to process. Creating the two calls only requires passing a constant number of values; there are no new subarrays.

For n a power of two, the time recurrence has the form:

\[
T(n)=2T(n/2)+\Theta(1)
\]

There are n leaves, each handling one element, and the total number of nodes in the recursion tree is \(2n-1\). Therefore:

\[
T(n)=\Theta(n)
\]

Recursion depth is \(\Theta(\log n)\). If each call frame only stores a few variables and a reference, stack memory is \(O(\log n)\), excluding the input array A.

### 2.2. Creating copies for each half

We can write another version: create two new arrays, copy data into each array, and pass them to the child calls.

~~~text
SUM-COPIED(A):
    if length(A) == 1:
        return A[0]

    mid = floor(length(A) / 2)
    leftArray = copy A[0 .. mid - 1]
    rightArray = copy A[mid .. end]

    x = SUM-COPIED(leftArray)
    y = SUM-COPIED(rightArray)
    return x + y
~~~

Each call of size n copies n elements in total: the left half has about n/2 elements and the right half has about n/2 elements. Local cost is therefore \(\Theta(n)\).

The recurrence becomes:

\[
T(n)=2T(n/2)+\Theta(n)
\]

By the Master theorem or recursion tree, we have:

\[
T(n)=\Theta(n\log n)
\]

The difference arises because the same element is copied at multiple levels. At the root level, n elements are copied. At the next level, the two child calls copy a total of roughly n elements. That continues at every level until subproblem size reaches one.

There are \(\Theta(\log n)\) levels, each with total copy volume \(\Theta(n)\), so the total is \(\Theta(n\log n)\).

### 2.3. Two approaches with the same call tree yet different costs

| Characteristic | Passing indices/references | Creating copies at every call |
|---|---|---|
| Child input data | Segment inside original array | New array containing child data |
| Cost to construct child data | \(O(1)\) for a few indices/references | \(\Theta(n)\) elements at a call of size n |
| Time recurrence | \(2T(n/2)+\Theta(1)\) | \(2T(n/2)+\Theta(n)\) |
| Total time | \(\Theta(n)\) | \(\Theta(n\log n)\) |
| Original data | Shared | Copied across levels |

The table assumes element access and reference passing take constant time, elements have fixed size, and copies are created by copying elements individually.

## 3. Summing copying costs using a recursion tree

A recursion tree helps visualize the total cost of constructing subproblem inputs across all calls.

With the recurrence:

\[
T(n)=2T(n/2)+cn
\]

where cn is the copying cost at a call of size n:

- Level 0 has one call, copying cn elements.
- Level 1 has two calls of size n/2, total cost is \(2c(n/2)=cn\).
- Level 2 has four calls of size n/4, total cost is \(4c(n/4)=cn\).
- Every subsequent level continues having total cost cn.

After roughly \(\log_2 n\) levels, the base problems are reached. Total copying cost is:

\[
cn\log_2 n=\Theta(n\log n)
\]

Cost at the leaves is usually \(\Theta(n)\) if each leaf does constant work and there are n leaves. This term is smaller than the sum of the copying levels, so the result remains \(\Theta(n\log n)\).

### 3.1. General formula for a level

If at level j there are \(2^j\) calls, each processing around \(n/2^j\) elements and copying all of its data, the total number of elements copied at that level is:

\[
2^j\cdot\frac{n}{2^j}=n
\]

This is why cost per level does not shrink even as individual calls get smaller: the number of calls grows to exactly offset the shrinking size of each call.

### 3.2. When copying cost is not proportional to n

Not every call copies all child data. If at a call of size n only a copy of size \(n^\alpha\) is created, where \(\alpha\) is a positive constant, the recurrence can be:

\[
T(n)=aT(n/b)+\Theta(n^\alpha)
\]

The result depends on the subproblem count a, shrink factor b, and exponent \(\alpha\). One must solve the recurrence with the exact local cost rather than assuming every construction of child data costs \(\Theta(n)\).

If subproblem inputs have differing sizes, use the general form:

\[
T(n)=\sum_i T(n_i)+C_{\mathrm{create}}(n)+C_{\mathrm{other}}(n)
\]

where \(C_{\mathrm{create}}\) can include allocation, copying, filtering, and data conversion.

## 4. Example: merge sort and temporary arrays

Merge sort divides the array into two halves, sorts each half, and merges the two sorted results.

One implementation may create two subarrays at every call, then create an additional result array when merging. If each call copies \(\Theta(n)\) elements in total into the two subarrays and the merge step also takes \(\Theta(n)\), we have:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Thus:

\[
T(n)=\Theta(n\log n)
\]

If at each call we allocate two separate subarrays and keep them until the child call completes, allocations happen across multiple levels. Total space requested for allocation across the entire run can be \(\Theta(n\log n)\) elements for the child copies alone, because each level creates \(\Theta(n)\) elements in total.

If a separate result array is also created at each node, the capacity of those arrays must be added as well. Total allocation volume can still be \(\Theta(n\log n)\), though details of allocation count and sizes depend on implementation.

### 4.1. Optimizing with a shared buffer

Another implementation uses a single auxiliary array of size n and passes segment indices. Each call works on a segment of the original array; the merge step writes into the corresponding region of the auxiliary array.

Then there is no need to create two new subarrays at each recursive node. The auxiliary array is allocated once and reused. Running time remains:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n)
\]

yet total auxiliary data allocation drops from many arrays per call to one auxiliary region of size \(\Theta(n)\), plus small structures.

This is an important example: reducing allocations and copying does not necessarily change the asymptotic time order of the algorithm if merging already costs \(\Theta(n)\) at each level. However, it can reduce constant factors, allocator pressure, GC overhead, and temporary space.

### 4.2. Do not double-count elements moved in one operation

When analyzing merge sort, accurately identify which parts are:

- Copying to create the two subarrays.
- Reading elements from the two halves.
- Writing elements into the result array.
- Copying the result back to the original array.

An element may be read and written multiple times during a merge pass, yet that operation count can still be constant per level. When counting total bytes, sum reads/writes according to the model being measured; when counting RAM time, count element operations; when counting allocations, count only new allocation requests. Do not lump them all into an ill-defined metric.

## 5. Example: quicksort and slice creation cost

Quicksort partitions a sequence around a pivot and then recurses on both sides. There are two common implementation styles.

### 5.1. Passing segment indices

~~~text
QUICKSORT(A, left, right):
    if left >= right:
        return

    p = partition_in_place(A, left, right)
    QUICKSORT(A, left, p - 1)
    QUICKSORT(A, p + 1, right)
~~~

This approach passes the original array along with two indices. If partition is done in place, there is no need to create two new arrays for the two sides. The overhead of a call of size n is \(\Theta(n)\) to partition, excluding child calls.

With balanced partitioning:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n)
\]

With maximally skewed partitioning:

\[
T(n)=T(n-1)+\Theta(n)
=\Theta(n^2)
\]

Auxiliary space beyond the original array is mainly the recursion stack: \(O(\log n)\) when partitioning is balanced and \(O(n)\) in the deeply skewed case, with standard recursive implementation.

### 5.2. Creating two new slices

A concise style in some languages creates two slices or subarrays before recursing:

~~~text
QUICKSORT-COPIED(A):
    if length(A) <= 1:
        return A

    pivot = choosePivot(A)
    leftPart = elements smaller than pivot
    rightPart = elements greater than or equal to pivot

    leftSorted = QUICKSORT-COPIED(copy(leftPart))
    rightSorted = QUICKSORT-COPIED(copy(rightPart))

    return concatenate(leftSorted, pivot, rightSorted)
~~~

If each call creates copies containing \(\Theta(n)\) elements in total, and partitioning plus concatenating results also takes \(\Theta(n)\), the balanced time recurrence still has the form:

\[
T(n)=2T(n/2)+\Theta(n)
\]

so time is \(\Theta(n\log n)\). However, the copies increase total allocated bytes and can increase peak live space.

In the worst case, if one side has n - 1 elements, the recurrence can be:

\[
T(n)=T(n-1)+\Theta(n)
=\Theta(n^2)
\]

Creating slices also allocates and copies a total of:

\[
n+(n-1)+(n-2)+\cdots+1=\Theta(n^2)
\]

elements along the skewed recursion path. With balanced partitioning, total copy volume across levels is typically \(\Theta(n\log n)\).

## 6. Total allocation volume and peak live space in recursion

Total allocation volume and peak live space are two distinct quantities even for the same recursive algorithm.

Let \(A(n)\) be the total number of bytes requested for allocation throughout processing a problem of size n. If the current call allocates \(B(n)\) bytes for child data, and child calls make further allocations, we have:

\[
A(n)=B(n)+\sum_i A(n_i)
\]

This is the recurrence for cumulative total allocation. Freed regions are still counted in A(n), because the allocation request occurred.

To compute peak live space, one must examine simultaneous lifetimes. Let \(S(n)\) be the peak auxiliary memory of a call of size n. The formula depends on the order of child calls and the lifetimes of copies.

### 6.1. Sequential recursive calls releasing child data

Suppose a call of size n creates two copies, each of size about n/2. The call retains both copies while processing the first child, then frees the first copy before processing the second child. Then, while processing the first child, memory may consist of the waiting second copy plus the peak memory of the first child call.

An upper-bound model is:

\[
S(n)\leq cn+S(n/2)
\]

where cn includes the two child copies and local data. Unrolling:

\[
S(n)\leq cn+c\frac n2+c\frac n4+\cdots=O(n)
\]

Therefore, even though total allocation volume across the whole tree is \(\Theta(n\log n)\), peak live space under sequential execution can be only \(O(n)\).

This bound assumes unneeded child data is freed or loses all references before recursing deeper, and each level only retains pending data proportional to the parent problem.

### 6.2. Retaining all child data until the end

If the program stores every copy in a global structure or retains intermediate results of all calls, regions from completed branches remain alive. Then peak live space can approach total allocation volume:

\[
S_{\mathrm{peak}}(n)=\Theta(n\log n)
\]

in the balanced example with \(\Theta(n\log n)\) total copy volume.

Not every program behaves this way. Examine which references remain held and when actual deallocation occurs.

### 6.3. Parallel execution of child calls

If two child calls run concurrently, peak memory can be the sum of peak memory of both branches, plus the parent's local data:

\[
S_{\mathrm{parallel}}(n)
\leq B(n)+S(n_1)+S(n_2)
\]

With multiple levels of parallelism, the number of active tasks and each task's private data can raise the peak. A scheduler limiting concurrent tasks or sharing buffers can reduce this increase.

Hence, when analyzing parallel recursion, one cannot directly apply the peak formula of sequential execution. Sum the memory of branches that actually overlap in time.

## 7. Constructing child objects is not necessarily full copying

A recursive call can construct child inputs in several ways:

1. **Deep copy:** creates a new object and copies internal data recursively according to the structure's rules.
2. **Shallow copy:** creates a new outer shell object while some fields still reference old data.
3. **Zero-copy view or slice:** creates a descriptor of a data segment using pointer, offset, and length.
4. **Immutable sharing:** child calls read the same unmodified structure together.
5. **Copy-on-write:** shares initially, copying only when a write operation needs to separate data.

These approaches have different time and space costs.

### 7.1. A view does not mean zero memory cost

A view usually needs only a few references and indices, so creation cost can be \(O(1)\). However, a view can hold a reference to the entire original array. If only a small segment is needed while the view keeps a large data region from being freed, live memory may remain large.

A view must also guarantee that the underlying data stays valid throughout its usage lifetime. If the original data is freed or mutated unsafely, the view can become a dangling reference or yield wrong results.

### 7.2. Shallow copy versus deep copy

Suppose a list has n elements, each referencing a large object. A shallow copy may copy only the n references, taking \(\Theta(n)\) operations and space for the new references, without duplicating every large object.

A deep copy may have to traverse and copy the entire reachable object graph. Cost depends on total nodes and edges in the object graph, which can be much larger than n.

When analyzing, determine the exact meaning of the copy operation in the language or library being used.

## 8. Constructing child inputs can multiply object count

Not every cost is measured in array elements. A call can create many small objects.

For example, a recursive function processing a tree might build a new child list for every node:

~~~text
VISIT(node):
    if node is null:
        return

    leftItems = makeChildList(node.left)
    rightItems = makeChildList(node.right)

    VISIT(leftItems)
    VISIT(rightItems)
~~~

If each node has a constant-bounded number of children and the child list holds only references, total object count can be \(O(n)\) for n nodes. However, if each call re-traverses and copies the entire subtree, a node can be copied at multiple ancestors.

In a balanced tree, total size of subtrees copied at each level can be \(\Theta(n)\), and there are \(\Theta(\log n)\) levels, leading to \(\Theta(n\log n)\) data copied. In a skewed tree, total subtree size can be:

\[
1+2+\cdots+n=\Theta(n^2)
\]

This is a common reason why a tree algorithm that looks linear in node count runs slower due to repeatedly building copies of subtrees.

### 8.1. Passing node references instead of rebuilding subtrees

If the tree structure is immutable or the algorithm only needs to read, one can pass a reference to the subtree's root node. Each call only needs to receive one reference and access child nodes when needed.

This avoids copying the entire subtree again. If each node is visited once and work per node is constant, running time can be \(\Theta(n)\).

If the algorithm needs to modify the structure, define ownership and sharing clearly. One can use immutable structures, copy-on-write, or in-place operations as required. Optimizing copying must not alter data semantics.

## 9. Recurrence analysis when each call constructs child inputs

A useful procedure is writing separate recurrences for time and allocation volume.

Let:

- \(T(n)\): total running time.
- \(A(n)\): cumulative total bytes allocated.
- \(S(n)\): peak live space.
- \(n_i\): size of the i-th subproblem.
- \(C(n)\): local time, including construction and copying.
- \(B(n)\): bytes requested for allocation at the current call.

Then:

\[
T(n)=\sum_iT(n_i)+C(n)
\]

\[
A(n)=B(n)+\sum_iA(n_i)
\]

Meanwhile \(S(n)\) cannot always be computed by summing S of all child calls. It depends on whether child calls run sequentially or in parallel, which memory regions remain alive during child calls, and which data is freed.

### 9.1. Case of halving into two halves

If each call copies n elements in total to create two subproblems:

\[
T(n)=2T(n/2)+\Theta(n)
\]

\[
A(n)=2A(n/2)+\Theta(n)
\]

With constant-cost base cases, both recurrences have solution:

\[
T(n)=\Theta(n\log n)
\]

\[
A(n)=\Theta(n\log n)
\]

The result A measures total elements or bytes allocated across levels, not bytes needed simultaneously.

### 9.2. Case with only one recursive branch

If each call creates one copy of size n/2 and recurses only on that copy:

\[
T(n)=T(n/2)+\Theta(n)
\]

Total cost is:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n)
\]

Therefore:

\[
T(n)=\Theta(n)
\]

Total copied data is also \(\Theta(n)\). Call depth is \(\Theta(\log n)\). If each call retains a copy of the subproblem until the child call finishes, peak can be the geometric sum \(n/2+n/4+\cdots=O(n)\), plus variables and original data.

## 10. Several common recurrence forms

The following table shows how local cost affects the result. Assume n is a power of b and child calls have balanced sizes.

| Recurrence | Local cost | Asymptotic result |
|---|---|---|
| \(T(n)=2T(n/2)+\Theta(1)\) | Create a few references/indices | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+\Theta(n)\) | Copy total n elements per node | \(\Theta(n\log n)\) |
| \(T(n)=T(n/2)+\Theta(n)\) | One copy shrinking by half | \(\Theta(n)\) |
| \(T(n)=T(n-1)+\Theta(n)\) | Copy nearly all remaining elements | \(\Theta(n^2)\) |
| \(T(n)=3T(n/2)+\Theta(n)\) | Three subproblems of size n/2 | \(\Theta(n^{\log_2 3})\) |

Each row's result assumes base operations and size splits as stated. If constructing child data has a different cost, replace the local term accordingly.

### 10.1. Constructing child inputs and the Master theorem

For the standard recurrence:

\[
T(n)=aT(n/b)+f(n)
\]

we compare \(f(n)\) with \(n^{\log_b a}\). The term \(f(n)\) is the entire local cost, not just arithmetic before child calls.

If each call makes copies of size n, then \(f(n)\) can be \(\Theta(n)\). If only a view is passed and boundaries computed, \(f(n)\) can be \(\Theta(1)\). That single change can turn the result from \(\Theta(n)\) to \(\Theta(n\log n)\) in a two-branch halving recurrence.

### 10.2. Unbalanced child sizes

If subproblem sizes are \(n_1,n_2,\ldots,n_k\), do not force them into \(n/b\) when they are unbalanced. Write:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+C(n)
\]

then use a recursion tree, substitution, or an appropriate theorem. Copying cost must also be calculated using the actual size of each subproblem input.

## 11. Programming languages can change data construction costs

Similar-looking syntax does not guarantee identical costs across languages or libraries.

A slice-creation expression can:

- Create a view storing only reference, offset, and length.
- Allocate a new array and copy elements.
- Create a new object yet share the underlying data buffer.
- Use copy-on-write and copy only upon writing.

Similarly, string concatenation inside recursion can create a new string every time. If strings are immutable, concatenating two strings may have to copy the contents of both. A recursive chain repeatedly appending to a prefix can create quadratic total copying.

### 11.1. Repeated string concatenation example

~~~text
BUILD(n):
    if n == 0:
        return ""

    prefix = BUILD(n - 1)
    return prefix + oneCharacter
~~~

Assume strings are immutable and concatenation creates a new string by copying the entire prefix and appending one character. At the k-th call, concatenation copies around k characters. Total cost is:

\[
1+2+\cdots+n=\Theta(n^2)
\]

If a mutable buffer is used, writing the character at the next position and backtracking when needed, or using a character list and joining once at the end, total work can drop to \(O(n)\), depending on output requirements and implementation.

The key is not to infer cost from syntax. Understand the semantics of concatenation, slice, copy, or data conversion in the specific language.

### 11.2. Uninitialized allocation versus initialized allocation

An allocator may allocate an uninitialized region by updating metadata and returning an address. In a simple model, allocation time may be treated as \(O(1)\), yet initializing n elements to 0 is still \(\Theta(n)\).

Some runtimes or operating systems provide zero-initialized memory, or back physical pages only when accessed. Thus, bytes requested, bytes initialized, and bytes actually touched can differ.

In algorithm analysis, state the model: if an array with n valid initial values is needed, the work of writing or creating those values usually must be counted.

## 12. Optimizing the cost of constructing subproblem inputs

There are several common strategies to reduce total allocation or copying.

### 12.1. Passing indices and references

If the child call only needs to read a segment of the original data, pass a reference along with start and end indices. This avoids creating subarrays.

Ensure the original data lives long enough and is not mutated in a way that corrupts the child call's result.

### 12.2. Using views or iterators

Views allow representing a data segment without copying elements. Iterators can produce data piece by piece on demand. Both are useful when data is large or only sequential traversal is needed.

Check whether a view keeps the entire original data region in memory, and whether an iterator allocates temporary objects at each step.

### 12.3. Reusing buffers

If child calls are processed sequentially, a single buffer can be shared and overwritten after old results are no longer needed. This reduces allocation count, though it requires exact lifetime management.

If calls run in parallel, a mutable buffer cannot be shared without synchronization or partitioning into separate regions.

### 12.4. Allocating once for the whole process

An auxiliary array of size n can be allocated at the start of the algorithm, then segments of this array passed to calls. Merge sort is a classic example. Total auxiliary data allocation drops to \(O(n)\), even though total element reads/writes can still be \(O(n\log n)\).

### 12.5. Using shared immutable data structures

If multiple calls need to share an unchanged portion of data, immutable or persistent data structures can allow node sharing. Only modified portions need copies created.

However, sharing can extend node lifetimes. A branch holding a reference to an old root can keep much data alive. Evaluate both allocation volume and peak live space.

## 13. Common mistakes

**Counting only the number of recursive calls.** Two functions with the same call tree can have vastly different costs if one passes only references while the other copies data at each node.

**Treating subarray creation as \(O(1)\).** If creating a new array containing k elements and copying each element, cost is usually \(\Theta(k)\).

**Multiplying the root node's copy cost by the number of nodes.** Subproblem input size shrinks across levels; sum actual sizes at each node or each level.

**Missing that the same element is copied at multiple levels.** In balanced halving, total copied elements can be \(\Theta(n)\) per level and \(\Theta(n\log n)\) across the whole tree.

**Equating total allocation volume with peak live space.** Copies may be freed after the child call finishes. Total allocation sums every creation; peak counts only regions alive simultaneously.

**Assuming views always reduce memory.** Views avoid copying elements yet can retain references to a large original data region.

**Ignoring shallow versus deep copies.** A wrapper copy may only copy references; a deep copy may traverse and clone an entire object graph.

**Treating allocation and initialization as the same operation.** Allocating a region and writing n values can have different costs; account for them according to the actual model.

**Optimizing copying but breaking data lifetimes.** Sharing or reusing a buffer is valid only if child calls no longer need old data when that region is overwritten or freed.

**Applying sequential execution results to parallel recursion.** When calls overlap in time, branch memory must be summed across concurrent tasks.

## 14. Procedure for analyzing a recursive call that constructs subproblem inputs

When reading or designing a recursive function, proceed step by step:

1. **Identify input size:** does n measure element count, byte count, node count, or another quantity?
2. **List child calls:** how many calls are there and what is each subproblem's size?
3. **Determine data-passing method:** reference, indices, view, shallow copy, or deep copy?
4. **Compute constructed data:** how many objects, elements, or bytes does each call create?
5. **Compute copying cost:** how many elements are read and written to construct child data?
6. **Write the time recurrence:** add data construction cost to the child calls' recurrences.
7. **Write the total allocation recurrence:** add bytes allocated at the current node and all child nodes.
8. **Analyze lifetimes:** which regions are retained during child calls, and which are freed upon return?
9. **Compute peak live space:** account for child call ordering and number of concurrently running branches.
10. **Cross-check with the implementation model:** verify the semantics of copy, slice, string concatenation, and allocator in the language used.

A recording table can help avoid omissions:

| Component at a call of size n | Count or size | Cost to account for |
|---|---|---|
| Call frame | One frame | Frame size and concurrent depth |
| Subproblems | \(n_1,\ldots,n_k\) | Sum of child call costs |
| Data copy | m elements | \(\Theta(m)\) if copied element by element |
| Descriptor/view object | A constant number | Usually \(O(1)\), yet may retain original data |
| Intermediate results | r elements | Creation, write, and lifetime cost |
| Final result | Per specification | Whether output space is counted |

## 15. Self-check exercises

**Exercise 1.** A function splits an array into two halves and passes the original array along with start/end indices to each call. If each call outside recursion performs only constant operations, write the recurrence and determine running time.

**Exercise 2.** Another version copies n elements in total at each call of size n and recurses on the two halves. Write the recurrence and determine total time.

**Exercise 3.** For the recurrence \(T(n)=T(n/2)+cn\), explain why total copying cost is \(\Theta(n)\).

**Exercise 4.** An algorithm divides a balanced tree into subtrees and copies the entire subtree at every call. If the total size of subtrees copied at each level is \(\Theta(n)\) and there are \(\Theta(\log n)\) levels, what is the total copy volume?

**Exercise 5.** A recursive function on immutable strings appends one character at each level. At level k, concatenation copies k characters. Determine total characters copied.

**Exercise 6.** Why does total allocation volume \(\Theta(n\log n)\) not automatically imply peak live space is also \(\Theta(n\log n)\)?

**Exercise 7.** Distinguish the cost of creating a view of an array segment from the cost of creating a copy containing that segment's elements.

**Exercise 8.** A recursive algorithm has two child calls, each holding a B-byte buffer and running concurrently. What can the peak buffer space of the two branches be? What if they run sequentially and reuse the same buffer?

### Answer hints

1. \(T(n)=2T(n/2)+\Theta(1)\). There are \(\Theta(n)\) nodes in the call tree and constant work per node, so \(T(n)=\Theta(n)\).
2. \(T(n)=2T(n/2)+\Theta(n)\), because the two child copies together contain n elements. Each level has total cost \(\Theta(n)\) and there are \(\Theta(\log n)\) levels, so \(T(n)=\Theta(n\log n)\).
3. The levels have sizes n, n/2, n/4, ... The sum is \(cn+cn/2+cn/4+\cdots<2cn\), which is \(\Theta(n)\).
4. Each level copies \(\Theta(n)\) elements and there are \(\Theta(\log n)\) levels, so the total is \(\Theta(n\log n)\).
5. The sum is \(1+2+\cdots+n=n(n+1)/2=\Theta(n^2)\).
6. Total allocation volume counts every region ever created. If regions of a finished branch are freed before another branch proceeds, many regions do not coexist; peak depends on lifetimes and execution order.
7. A view usually creates a descriptor containing reference, offset, and length, so it can be \(O(1)\). A copy must allocate a new region and copy k elements, so it is usually \(\Theta(k)\).
8. If both branches run concurrently with independent buffers, peak buffer space can be \(2B\). If they run sequentially and reuse a single buffer after the first branch finishes, this part can be just \(B\), provided the first branch's data no longer needs to be kept.

## Conclusion

The cost of a recursive call is not limited to splitting the problem and calling children. If each call allocates new arrays, copies strings, builds lists, or clones subtrees, all of that work must be included in the local term of the recurrence.

Separate three questions: total running time, total allocation volume, and peak live space. Passing indices or views can avoid copying data, whereas deep copies can make costs grow with subproblem input size. The recursion tree shows total work across all calls; lifetimes and execution order show how many memory regions coexist simultaneously. Analyzing both aspects reveals hidden costs and guides choosing an appropriate data organization while preserving algorithm correctness.
