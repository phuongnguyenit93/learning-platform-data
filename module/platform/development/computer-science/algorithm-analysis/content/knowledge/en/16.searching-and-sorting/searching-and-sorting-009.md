# Heapsort and total cost of heap construction plus extractions

Heapsort is a sorting algorithm based on the heap (binary heap) data structure. The main idea is to turn the input array into a max-heap, then repeatedly extract the maximum element and place it at the end of the unsorted region. When the heap is built using the bottom-up algorithm, the heap construction cost is \(O(n)\), not \(O(n\log n)\). However, extracting the maximum element \(n-1\) times, where each extraction needs to restore the heap in \(O(\log n)\), makes the total cost of the extraction phase \(O(n\log n)\).

Therefore, the total running time of heapsort is:

\[
T(n)=O(n)+O(n\log n)=O(n\log n).
\]

To understand this result properly, one must distinguish the cost of building the heap from the cost of each extraction, as well as distinguish bottom-up heap construction from inserting elements one by one into the heap. This lesson presents the array representation of a heap, the correctness of the heapsort procedure, the summation of costs across phases, auxiliary memory, and common variants.

This lesson belongs to the **Searching and Sorting** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on heapsort and how to sum the cost of building the heap followed by extracting elements.

## 1. What is a binary heap?

A binary heap is a complete binary tree that satisfies the heap property. "Complete" means every level, except possibly the last, is completely filled; nodes in the last level are placed consecutively from left to right.

There are two common types of heaps:

- **Max-heap:** the key at each node is greater than or equal to the keys at its child nodes. The root contains the maximum element.
- **Min-heap:** the key at each node is less than or equal to the keys at its child nodes. The root contains the minimum element.

A heap is not a binary search tree. In a max-heap, we know the parent is not smaller than its children, but there is no rule that every key on the left is smaller than every key on the right. Therefore, a heap is suitable for quickly obtaining the maximum or minimum, not for searching for an arbitrary key as fast as a hash table or a balanced search tree.

### 1.1. Max-heap example

A max-heap may look like:

~~~text
              16
            /    \
           14     10
          /  \   /  \
         8    7  9    3
        / \
       2   4
~~~

Each parent node has a value not smaller than its direct child nodes. The root is 16, the maximum element in the heap.

A heap has height \(O(\log n)\), because the number of nodes in a complete binary tree grows exponentially with height. Thus, an operation that traverses a path from the root to a leaf only takes \(O(\log n)\) steps.

## 2. Array representation of a heap

Because a heap is a complete binary tree, its nodes can be stored level by level in a contiguous array. This approach avoids storing left/right pointers for each node.

With a 0-indexed array, the node at position \(i\) has:

\[
\operatorname{parent}(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad (i>0),
\]

\[
\operatorname{left}(i)=2i+1,
\qquad
\operatorname{right}(i)=2i+2.
\]

If 1-based indexing is used, the corresponding formulas are parent \(\lfloor i/2\rfloor\), left child \(2i\), and right child \(2i+1\). One indexing convention should be used consistently throughout the code and analysis.

For example, the array:

~~~text
A = [16, 14, 10, 8, 7, 9, 3, 2, 4]
~~~

represents the tree in the previous section. For \(i=1\), the value 14 has its left child at index 3 (value 8) and its right child at index 4 (value 7).

### 2.1. Heap-size and array length

In heapsort, we usually maintain two quantities:

- \(n\): the initial number of elements.
- heap-size: the number of elements currently belonging to the heap.

After moving the maximum element to the end of the unsorted region, heap-size decreases by 1. The array still has \(n\) elements, but the sorted suffix no longer belongs to the heap.

If heap-size equals \(h\), the elements of the heap lie in the range:

\[
A[0],A[1],\ldots,A[h-1].
\]

Every left/right child calculation must check whether the child index is less than heap-size, not merely less than the original array length.

## 3. Two foundational operations

Heapsort relies on two main operations:

1. **Sift-down:** restores the heap property at a node when its subtrees are already heaps.
2. **Build-heap:** turns an arbitrary array into a max-heap or min-heap.

Once a max-heap is built, extracting the maximum element is performed by swapping the root with the last element of the heap, reducing the heap size, and then sifting down from the root.

### 3.1. Sift-down in a max-heap

Suppose the root node may violate the max-heap property, while its subtrees are already max-heaps. We:

1. Find the largest element among the root node and its existing children.
2. If the root node is already the largest, stop.
3. If a child is larger, swap the root with the largest child.
4. Continue sifting down at the new position of the element that was just pushed down.

Iterative pseudocode:

~~~text
SIFT_DOWN_MAX(A, root, heap_size):
    while left(root) < heap_size:
        largest = root
        l = left(root)
        r = right(root)

        if A[l] > A[largest]:
            largest = l

        if r < heap_size and A[r] > A[largest]:
            largest = r

        if largest == root:
            break

        swap(A[root], A[largest])
        root = largest
~~~

Each iteration moves down at most one level of the tree. Since the height of the heap is \(O(\log n)\), we have:

\[
T_{\text{sift-down}}(n)=O(\log n).
\]

In cases where the node already satisfies the heap property, the loop can stop immediately, so the actual cost of a single call may be lower. The bound \(O(\log n)\) is the worst-case upper bound.

### 3.2. Why is sift-down correct?

Suppose both subtrees of `root` are max-heaps. If `root` is not smaller than both children, the entire subtree rooted at `root` is already a max-heap and we can stop.

If a child is larger than `root`, swapping `root` with the largest child ensures:

- The new node at the root position is greater than or equal to the remaining child.
- The subtree that belonged to the largest child still preserves the heap property below, except at the position where the old value of `root` was just moved down.
- Only that new position can continue to violate the heap property.

Therefore, continuing sift-down at the new position restores the heap property. Each swap moves the position to be checked down by one level; the algorithm terminates when no violation remains or a leaf is reached.

## 4. Bottom-up max-heap construction

One way to build a heap is to insert elements one by one into an existing heap. However, if all elements are already in an array, a more efficient approach is to build it from the bottom up.

In a 0-based array with \(n\) elements:

- Nodes from \(\lfloor n/2\rfloor\) to \(n-1\) are leaves.
- A leaf is trivially a heap of one node.
- The last internal node is at \(\lfloor n/2\rfloor-1\).
- Iterate through the internal nodes in decreasing order of index, calling sift-down at each node.

Pseudocode:

~~~text
BUILD_MAX_HEAP(A):
    heap_size = length(A)

    for i = floor(heap_size / 2) - 1 downto 0:
        SIFT_DOWN_MAX(A, i, heap_size)

    return heap_size
~~~

When processing node \(i\), its child nodes have indices greater than \(i\), so they have already been processed. Thus, the subtrees of \(i\) are already max-heaps; the precondition for applying sift-down is satisfied.

### 4.1. Heap construction example

Given the array:

~~~text
A = [4, 10, 3, 5, 1]
~~~

With \(n=5\), the last internal node is:

\[
\left\lfloor\frac{5}{2}\right\rfloor-1=1.
\]

We process \(i=1\) then \(i=0\).

- At \(i=1\), value 10 has two children 5 and 1. The node already satisfies max-heap.
- At \(i=0\), value 4 has two children 10 and 3. Swap 4 with 10.
- Continue at index 1: value 4 has two children 5 and 1. Swap 4 with 5.

Result:

~~~text
A = [10, 5, 3, 4, 1]
~~~

The root is the maximum element and every parent node is not smaller than its children.

## 5. Why does bottom-up Build-Heap only take O(n)?

A common misconception is: there are \(n\) nodes, each sift-down takes \(O(\log n)\), so building the heap must take \(O(n\log n)\). This argument uses the same worst-case bound for every node and ignores the fact that most nodes lie near the leaves.

In fact:

- Nearly half of the nodes are leaves and require no sift-down.
- About one-quarter of the nodes have height at most 1.
- About one-eighth of the nodes have height at most 2.
- The number of nodes that can move down \(h\) levels decreases exponentially as \(h\) increases.

Let \(h(v)\) be the height of node \(v\), meaning the maximum number of edges from \(v\) to a leaf in its subtree. The cost of sift-down at node \(v\) is \(O(h(v))\). The total cost of building the heap is bounded by:

\[
T_{\text{build}}(n)
=
O\left(\sum_{v}h(v)\right).
\]

In a complete binary tree, the number of nodes of height \(h\) does not exceed a constant times \(n/2^{h+1}\). Therefore:

\[
\begin{aligned}
T_{\text{build}}(n)
&=O\left(
\sum_{h=0}^{\lfloor\log n\rfloor}
\frac{n}{2^{h+1}}\cdot h
\right)\\
&=O\left(
n\sum_{h=0}^{\infty}\frac{h}{2^{h+1}}
\right)\\
&=O(n).
\end{aligned}
\]

The infinite series \(\sum_{h=0}^{\infty}h/2^{h+1}\) converges to a constant. Therefore, the total bottom-up cost is linear.

On the other hand, a heap-building algorithm must examine the input elements to organize them; in the general heap-building model, the cost is \(\Omega(n)\). Combining both bounds:

\[
\boxed{T_{\text{build}}(n)=\Theta(n).}
\]

### 5.1. A view by total height

For a complete binary tree, one can visualize the total number of levels that nodes must move down:

| Maximum height \(h\) | Nodes in that group (approx.) | Total group work (approx.) |
|---:|---:|---:|
| 0 | \(n/2\) | \(0\) |
| 1 | \(n/4\) | \(n/4\) |
| 2 | \(n/8\) | \(n/4\) |
| 3 | \(n/16\) | \(3n/16\) |
| 4 | \(n/32\) | \(n/8\) |

Groups at small heights contain many nodes, but each node only needs very few steps. Groups at large heights may need more steps, but the number of nodes is small. The sum across all groups remains \(O(n)\).

## 6. How does building a heap by inserting one by one differ?

Another way to build a heap is to start with an empty heap and insert \(n\) elements one after another. Each insertion places the element at the end of the array and sifts up to restore the heap.

The worst-case cost of one insertion is \(O(\log n)\). Therefore, a general upper bound for \(n\) insertions is:

\[
T_{\text{insert-build}}(n)=O(n\log n).
\]

This can be written in detail as:

\[
T_{\text{insert-build}}(n)
=
\sum_{i=1}^{n}O(\log i)
=
O(n\log n).
\]

This does not contradict the \(O(n)\) bound of bottom-up Build-Heap. The two construction methods perform different sequences of operations:

| Construction method | Main work | Total time |
|---|---|---:|
| Bottom-up | Sift-down from internal nodes in decreasing order | \(\Theta(n)\) |
| Repeated insertion | Each new element is appended and sifted up | \(O(n\log n)\) |

When the entire array is already available and the goal is simply to turn it into a heap, bottom-up is usually the more efficient choice. When data arrives online one element at a time and a valid heap is needed after each arrival, inserting one by one may be more suitable.

## 7. Extracting the maximum element from a max-heap

In a max-heap, the maximum element is at the root \(A[0]\). To extract this element:

1. Save the value at the root as the result.
2. Swap the root with the last element of the heap.
3. Decrease heap-size by 1; the extracted element is outside the heap.
4. Sift-down from the root to restore the max-heap.
5. Return the extracted maximum value.

Pseudocode:

~~~text
EXTRACT_MAX(A, heap_size):
    if heap_size == 0:
        error "heap is empty"

    maximum = A[0]
    swap(A[0], A[heap_size - 1])
    heap_size = heap_size - 1

    if heap_size > 0:
        SIFT_DOWN_MAX(A, 0, heap_size)

    return maximum, heap_size
~~~

Swapping the root with the last element takes only \(O(1)\). Sift-down takes at most \(O(\log h)\) when the heap currently has \(h\) elements. Thus:

\[
T_{\text{extract-max}}(h)=O(\log h).
\]

Accessing the maximum element without removing it takes only \(O(1)\), whereas extracting it and maintaining the heap has cost \(O(\log h)\).

## 8. Heapsort: build heap then extract elements

To sort in ascending order, heapsort uses a max-heap:

1. Build a max-heap from the entire array.
2. The maximum element is at the root.
3. Swap the root with the last element in the heap region.
4. Shrink the heap by 1; the element just moved to the end is now in its final position in the ascending array.
5. Sift-down to restore the max-heap on the unsorted part.
6. Repeat until the heap has only one element left.

Complete pseudocode:

~~~text
HEAPSORT(A):
    n = length(A)
    BUILD_MAX_HEAP(A)

    heap_size = n

    for end = n - 1 downto 1:
        swap(A[0], A[end])
        heap_size = heap_size - 1
        SIFT_DOWN_MAX(A, 0, heap_size)

    return A
~~~

After the loop, the array is sorted in ascending order. Each iteration fixes one more largest element at the end of the unsorted region.

### 8.1. Visual example

With the array:

~~~text
[4, 10, 3, 5, 1]
~~~

After building the max-heap:

~~~text
[10, 5, 3, 4, 1]
~~~

Extract 10: swap root with end of heap, decrease heap-size, and sift-down:

~~~text
[5, 4, 3, 1 | 10]
~~~

Extract 5:

~~~text
[4, 1, 3 | 5, 10]
~~~

Extract 4:

~~~text
[3, 1 | 4, 5, 10]
~~~

Extract 3:

~~~text
[1 | 3, 4, 5, 10]
~~~

Final array:

~~~text
[1, 3, 4, 5, 10]
~~~

The vertical bar separates the region still forming the heap on the left from the sorted region on the right.

## 9. Correctness of heapsort

Correctness can be proved using a loop invariant.

Before each iteration:

1. The region \(A[0\ldots heap\_size-1]\) is a max-heap.
2. The region \(A[heap\_size\ldots n-1]\) is already sorted in ascending order.
3. Every element in the heap is no greater than every element in the sorted region.

**Initialization:** After Build-Max-Heap, the entire array is a max-heap. The sorted region is empty, so the invariant holds.

**Maintenance:** The root of the max-heap is the largest element in the unsorted region. Swapping the root with the last element of the heap places this largest value at the start of the sorted region. Since this value is no smaller than the remaining elements in the heap, it can precede the values already fixed at the end in ascending order. After decreasing heap-size, sift-down restores the max-heap for the remaining region. The invariant continues to hold.

**Termination:** When heap-size reaches 1, the remaining part has only one element. The trailing region is sorted and the remaining element is no greater than the elements after it. Therefore, the entire array is sorted in ascending order.

## 10. Summing total cost: Build-Heap + n-1 Extract-Max calls

This is the core of the lesson. One must not merely state the cost of a single extraction and forget the number of operations.

### 10.1. Heap construction cost

Bottom-up Build-Max-Heap has:

\[
T_{\text{build}}(n)=\Theta(n).
\]

This is a one-time cost at the beginning of the algorithm.

### 10.2. Cost of each extraction

When the heap currently has \(h\) elements, one Extract-Max call requires sifting down on a heap of \(h-1\) elements. Worst-case cost:

\[
T_{\text{extract}}(h)=O(\log h).
\]

In heapsort, the number of elements in the heap decreases sequentially from \(n\) down to 1. We perform \(n-1\) extractions.

### 10.3. Total cost of the extraction phase

The total time is upper-bounded by:

\[
\begin{aligned}
T_{\text{extract-all}}(n)
&=\sum_{h=2}^{n}O(\log h)\\
&=O\left(\sum_{h=2}^{n}\log h\right)\\
&=O(n\log n).
\end{aligned}
\]

A simpler upper bound gives the same result: each extraction takes at most \(O(\log n)\), and there are \(n-1\) extractions, so the total is at most \(O(n\log n)\).

### 10.4. Total running time of heapsort

Adding the two phases:

\[
\begin{aligned}
T_{\text{heapsort}}(n)
&=T_{\text{build}}(n)+T_{\text{extract-all}}(n)\\
&=O(n)+O(n\log n)\\
&=O(n\log n).
\end{aligned}
\]

Heapsort is a comparison-based sorting algorithm; in the worst case, the lower bound for general sorting is \(\Omega(n\log n)\). Heapsort achieves the upper bound \(O(n\log n)\), so its worst-case running time is:

\[
\boxed{T_{\text{worst}}(n)=\Theta(n\log n).}
\]

The linear heap construction cost does not change the overall order because the extraction phase takes \(O(n\log n)\).

## 11. What if we only extract the k largest elements?

Not every application needs to sort the entire array. Sometimes only the \(k\) largest elements are needed.

If we build a max-heap bottom-up and then extract at most \(k\) elements, with \(0\le k\le n\), the total cost is:

\[
T(n,k)=O(n+k\log n).
\]

Where:

- \(O(n)\) to build the heap.
- Each extraction takes at most \(O(\log n)\).
- There are at most \(k\) extractions.

If \(k\) is much smaller than \(n\), this approach can avoid the \(O(n\log n)\) cost of sorting the entire array. If all elements are needed in order, nearly the entire heap must be extracted and the result returns to \(O(n\log n)\).

Another option is to maintain a min-heap of size \(k\) while scanning the array to keep the top-k; the cost of that approach is usually analyzed separately as \(O(n\log k)\), with \(O(k)\) space. This should not be confused with building a max-heap on the entire array and extracting \(k\) elements.

## 12. Time and space complexity

| Component | Time | Notes |
|---|---:|---|
| Index-based parent/child calculation | \(O(1)\) | Integer arithmetic |
| Reading max-heap root | \(O(1)\) | Without removing the element |
| Sift-down | \(O(\log n)\) | Worst-case bound |
| Extract-Max | \(O(\log n)\) | Includes swap and sift-down |
| Bottom-up Build-Heap | \(\Theta(n)\) | Processes internal nodes bottom-up |
| \(n-1\) Extract-Max calls | \(O(n\log n)\) | Sum of heap heights |
| Heapsort | \(\Theta(n\log n)\) worst case | Sorts the entire array |

### 12.1. Auxiliary space

Heapsort can sort directly on the input array. If iterative sift-down is used, the algorithm only needs a few temporary variables and an index variable:

\[
S_{\text{aux}}(n)=O(1).
\]

Therefore, heapsort is often called an in-place sorting algorithm.

If sift-down is implemented recursively, the stack depth can be \(O(\log n)\). When constant auxiliary space is required, the iterative version can be used.

Because the heap is represented directly inside the array, there is no need to allocate a separate node tree.

## 13. Is heapsort stable?

A stable sorting algorithm preserves the relative order of elements with equal keys.

Standard heapsort is **not stable**. Swaps between the root and the last element, or between parent and child nodes during sift-down, can reverse the relative order of two elements with equal keys.

For example, if two records have the same score but different initial positions, after multiple swaps they may appear in reverse order in the result.

If stability is required, one can attach the original index to the comparison key or choose another stable algorithm. However, attaching an index changes the memory cost and comparison logic; unmodified heapsort should not be called stable.

## 14. Max-heap or min-heap?

To sort in ascending order using in-place heapsort, use a max-heap:

- The root holds the maximum element.
- Each step moves the root to the end of the unsorted region.
- The result grows from the end of the array toward the front.

If a min-heap is used and the minimum element is moved to the end following the same procedure, the resulting order will not be ascending. A min-heap can be used to produce descending order when placing the minimum element at the end of each pass, or by changing how the result is written.

The key is to keep the heap relation consistent with the sorting direction and where extracted elements are stored.

## 15. Common implementation mistakes

- **Using wrong child indices.** For a 0-based array, the left child is \(2i+1\) and the right child is \(2i+2\).
- **Forgetting to check the right child.** The last node of a level may only have a left child.
- **Using array length instead of heap-size.** The sorted suffix no longer belongs to the heap.
- **Building the heap top-down.** Bottom-up must process internal nodes in decreasing order of index.
- **Mistaking Build-Heap for \(O(n\log n)\).** That bound applies to repeated insertion; bottom-up is \(O(n)\).
- **Counting only one Extract-Max call.** Heapsort extracts \(n-1\) times; the cost of the entire sequence must be summed.
- **Failing to decrease heap-size after swapping the root.** An element placed in its final position must stay outside the heap.
- **Sifting down with the wrong chosen child.** In a max-heap, one must swap with the larger child, not an arbitrary child.
- **Not continuing sift-down after a swap.** The violation may be pushed down to a lower level.
- **Using the wrong loop condition.** When heap-size equals 1, no further extractions need to be performed.
- **Assuming a heap is a search tree.** A heap only guarantees parent–child order, not order across branches.
- **Assuming heapsort is stable.** Swaps can reverse the order of elements with equal keys.

## 16. When should heapsort be used?

Heapsort is useful when:

- A worst-case time bound of \(O(n\log n)\) is required.
- In-place sorting with \(O(1)\) auxiliary space via iterative implementation is needed.
- Stability is not required.
- Understanding the connection between heaps, priority queues, and sorting is desired.

Heapsort may be less favorable than quicksort or mergesort in some environments due to memory locality and array access patterns. Sift-down jumps across tree levels inside the array, which can cause worse cache locality than some sequential sorting algorithms. This is a remark about practical performance; it does not change asymptotic bounds.

If stability is needed, mergesort or another suitable stable algorithm may be a better choice. If worst-case guarantees and low auxiliary memory are needed, heapsort is a strong option to consider.

## 17. Empirical measurement by phase

When benchmarking heapsort, it is helpful to measure separately:

1. Build-Heap time.
2. Time of the entire extract phase.
3. Total heapsort time.
4. Number of comparisons.
5. Number of swaps.
6. Number of sift-down calls and levels descended.
7. Auxiliary memory and allocation cost.

Increasing input sizes can be used:

| \(n\) | Build-Heap | Extract-all | Total |
|---:|---:|---:|---:|
| \(n_1\) | ... | ... | ... |
| \(n_2\) | ... | ... | ... |
| \(n_3\) | ... | ... | ... |

When \(n\) doubles, Build-Heap time tends to grow nearly linearly, whereas the extract phase grows as \(n\log n\). Measuring the two parts separately helps verify the analytical model rather than only observing a single total number.

Benchmarks should be repeated, run in the same environment, separate allocation/data reading time from algorithm time when appropriate, and test multiple input types: random, already ascending, already descending, and many duplicate keys. Measured times can be affected by cache, allocators, compilers, and hardware.

## 18. Self-check exercises

1. For a 0-based array, what are the left child and right child of the node at index \(i\)?
2. Why are nodes from \(\lfloor n/2\rfloor\) to \(n-1\) leaves?
3. Why does bottom-up Build-Heap take \(O(n)\) time, even though a single sift-down can take \(O(\log n)\)?
4. If a heap is built by inserting elements one by one, what is the upper bound on total time?
5. What is the worst-case cost of one Extract-Max on a heap with \(h\) elements?
6. How many times does heapsort move the root to the end of the array?
7. Why is the total cost of extract-all \(O(n\log n)\)?
8. Write the formula for total heapsort time from the build and extract costs.
9. Is heapsort stable? Why or why not?
10. If only the \(k\) largest elements are needed, what upper bound does building a Max-Heap and extracting \(k\) times have?

**Suggested answers**

1. Left child \(2i+1\), right child \(2i+2\).
2. For indices greater than \(\lfloor n/2\rfloor-1\), the child index formulas fall outside the array; therefore they have no children.
3. Most nodes are near the leaves, so the height to sift down is small; the sum \(\sum_v h(v)\) over a complete binary tree is \(O(n)\).
4. \(O(n\log n)\), because there are \(n\) insertions, each with an upper bound of \(O(\log n)\).
5. \(O(\log h)\).
6. \(n-1\) times, because when the heap has one element left, no root swap is needed.
7. There are \(n-1\) extractions, each taking at most \(O(\log n)\), so the total is at most \(O(n\log n)\).
8. \(T(n)=\Theta(n)+O(n\log n)=O(n\log n)\); the worst case is \(\Theta(n\log n)\).
9. No. Swaps can reverse the relative order of elements with equal keys.
10. \(O(n+k\log n)\), consisting of \(O(n)\) to build the heap and at most \(k\) extractions of \(O(\log n)\).

## 19. Key takeaways

Heapsort begins by building a max-heap bottom-up in \(\Theta(n)\). Then, the algorithm extracts the maximum element \(n-1\) times; each time it swaps the root with the last element of the heap, decreases heap-size, and sifts down in \(O(\log n)\). Therefore:

\[
T(n)=\Theta(n)+O(n\log n)=O(n\log n).
\]

In the worst case, heapsort runs in \(\Theta(n\log n)\) time. With iterative sift-down, the algorithm uses \(O(1)\) auxiliary space and sorts in-place, but is not stable. When analyzing it, always separate the bottom-up heap construction cost from the total extraction cost, do not confuse bottom-up \(O(n)\) with repeated-insertion heap construction \(O(n\log n)\), and do not forget to multiply the cost of a single extraction by the number of extractions performed.
