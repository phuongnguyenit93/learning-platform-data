# Static arrays, dynamic arrays, and linked lists per operation

Static arrays, dynamic arrays, and linked lists can all store a sequence of elements, but their operation costs differ because their memory organization differs.

An array places elements contiguously, so access by index is fast. A dynamic array still keeps contiguous storage but can allocate a larger region when needed. A linked list stores each node separately and connects them with pointers, so inserting or deleting at a known node can be fast, while accessing an element by index must traverse the preceding nodes.

No structure is fastest for every operation. To choose properly, one must ask whether the program usually accesses by index or traverses sequentially, adds/removes at the front or back, inserts in the middle of the sequence or only updates values, and whether the position or pointer to the element is already available. A conclusion like “linked lists insert faster than arrays” is only true under a specific condition: the node position has already been found and the cost of allocation and pointer management is acceptable.

This lesson belongs to the **Data Structure Costs** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, we use per-operation analysis to compare the time, memory, and access characteristics of these three fundamental data structures.

## Learning objectives

After this lesson, you can:

- Describe how static arrays, dynamic arrays, and linked lists organize elements.
- Compare access by index, search, update, and sequential traversal.
- Analyze insertion/deletion at the front, back, and middle of a sequence.
- Distinguish the worst-case cost of a single append from the amortized cost of multiple appends to a dynamic array.
- Explain the role of capacity, resizing, pointers, and memory locality.
- Compute data memory and overhead for each structure.
- Choose an appropriate structure based on the actual operation pattern.

## 1. Three ways to organize the same data sequence

### Static arrays

An array stores elements in a contiguous region of memory. The size or capacity is determined when the array is created and does not change automatically throughout the array's lifetime under the model being considered.

If each element occupies \(w\) bytes and the array has \(n\) slots, the data region requires roughly:

\[
S_{\mathrm{array}}=\Theta(nw)
\]

The address of the \(i\)-th element can be computed directly from the base address:

\[
\operatorname{addr}(A[i])
=\operatorname{base}(A)+i\cdot w
\]

Therefore, accessing an element by index does not require traversing the preceding elements.

A static array can contain fewer elements in use than the number of allocated slots. Unused slots still occupy the array's memory region. If the size truly cannot change, storing more data requires creating another array or using a different structure.

### Dynamic arrays

A dynamic array also stores elements contiguously, but manages two quantities:

- **length (size):** the number of elements currently in use.
- **capacity:** the maximum number of elements that can fit in the currently allocated region.

We always have \(0\leq n\leq C\), where \(n\) is length and \(C\) is capacity. When \(n<C\), appending an element to the end usually only needs to write to the next slot. When \(n=C\), the structure must allocate a larger region, copy or move the elements to the new region, and then free the old region.

If capacity is proportional to the number of elements, memory is \(O(n)\), though it can be larger than the data currently in use due to reserved capacity.

### Linked lists

A linked list stores each element in a **node**. A node contains data and one or more pointers to other nodes.

Singly linked list:

~~~text
head
 |
 v
[data | next] -> [data | next] -> [data | null]
~~~

Doubly linked list:

~~~text
null <- [prev | data | next] <-> [prev | data | next] <-> [prev | data | next] -> null
~~~

A singly linked list usually only has a next pointer. A doubly linked list has both prev and next, making moving backward and deleting a known node more convenient, at the cost of extra memory per node for the pointer.

Nodes usually do not lie contiguously in memory. To reach the \(i\)-th node, we must follow the links from the head of the list or from an appropriate end.

## 2. Complexity overview table

The following table assumes:

- Arrays have enough capacity when appending an element at the end; the resize operation is considered separately.
- Linked lists have a head pointer; doubly linked lists may also have a tail pointer.
- “Insert/delete at a known node” means a direct pointer to the node is already available and, for a singly linked list, information about the preceding node is already available when needed.
- Searching is finding an arbitrary value, without assuming the data is sorted.

| Operation | Static array | Dynamic array | Linked list |
| --- | --- | --- | --- |
| Access by index | \(O(1)\) | \(O(1)\) | \(O(n)\) |
| Update at known index | \(O(1)\) | \(O(1)\) | \(O(n)\) to find the node; \(O(1)\) once the node is available |
| Unordered search | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Full traversal | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Insert at front | \(O(n)\) if elements must be shifted | \(O(n)\) if elements must be shifted | \(O(1)\) |
| Delete at front | \(O(n)\) if elements must be shifted | \(O(n)\) if elements must be shifted | \(O(1)\) |
| Insert at back | \(O(1)\) if an empty slot remains; impossible if full | \(O(1)\) amortized, \(O(n)\) worst-case when resizing | \(O(1)\) if tail exists; without tail can be \(O(n)\) |
| Delete at back | \(O(1)\) if only decreasing logical element count | \(O(1)\) amortized in a structure with an appropriate shrink policy | \(O(n)\) for singly linked list; \(O(1)\) for doubly linked list with tail |
| Insert/delete in middle | \(O(n)\) due to shifting | \(O(n)\) due to shifting | \(O(1)\) when the exact position and required links are available; \(O(n)\) if position must be found |

The upper bounds describe the number of operations in terms of sequence size, not absolute time on every machine. Constants, locality, the allocator, and data types can make empirical results differ.

## 3. Access and update by index

### Static arrays and dynamic arrays

Because elements lie contiguously, the address of the \(i\)-th element is computed by adding an offset. Accessing an element at index i therefore takes \(O(1)\) time, independent of i or the number of elements n.

Assigning a new value to a known slot is also \(O(1)\), if element assignment has constant cost under the model in use.

Dynamic arrays have the same index-access advantage as static arrays. Being resizable does not slow down index access in the normal case.

### Linked lists

Linked lists do not have a direct address formula for the i-th node. To access index i, one must start from head and traverse i links:

~~~text
node = head
repeat i times:
    node = node.next
return node.data
~~~

The time is \(O(i)\), and in the worst case \(O(n)\). If a doubly linked list has tail, one can start from the closer end, but random access still has an \(O(n)\) bound.

If a direct pointer to a node is already available, reading or updating that node's data is \(O(1)\). This is an important difference between “updating a known node” and “updating the element at index i”.

## 4. Searching and sequential traversal

### Linear search

If the data is unsorted, all three structures usually must check elements one by one:

~~~text
for each element x:
    if x == target:
        return found
return not_found
~~~

In the worst case, n elements must be examined, so the time is \(O(n)\). Arrays and linked lists both have this bound for linear search.

### Searching on a sorted array

Arrays support \(O(1)\) index access, so binary search can be used in \(O(\log n)\) time.

Linked lists do not have random access. Even if the data is sorted, finding the middle element of a segment still requires following pointers. Therefore, binary search cannot be applied at \(O(\log n)\) cost as on an array. Finding a position in an ordinary linked list can still require \(O(n)\) steps of traversal.

### Full traversal

Traversing an array usually steps sequentially through contiguous addresses. Traversing a linked list follows next. Both require \(O(n)\) steps, but actual speed can differ due to memory access patterns:

- Arrays have good spatial locality; nearby elements often reside on the same or adjacent cache lines.
- Linked nodes may be scattered; each pointer dereference can cause a cache miss.
- Lists have additional pointer reads and end-of-list checks.

Thus, two structures that are both \(O(n)\) do not necessarily have close execution times.

## 5. Inserting and deleting at the front

### Arrays

To insert a new element at the front, all existing elements must shift right by one position to create an empty slot:

~~~text
for i = n down to 1:
    A[i] = A[i - 1]
A[0] = value
~~~

Up to n elements may need to be moved, so the time is \(O(n)\). For a static array, the operation can only be performed if an empty slot remains or a reserved memory region exists; if full, insertion is impossible without changing the container.

Deleting the first element also requires shifting the remaining elements left to fill the gap, usually \(O(n)\).

### Linked lists

For a singly linked list, inserting at the front only requires creating a new node, setting new.next = head, and updating head. Deleting at the front only requires advancing head to the next node and freeing the old node.

~~~text
push_front(x):
    node = new Node(x)
    node.next = head
    head = node

pop_front():
    if head == null:
        report_empty
    old = head
    head = head.next
    release(old)
~~~

These two operations take \(O(1)\) time without traversing the list. Doubly linked lists also perform them in \(O(1)\), while also updating the prev link of the next node if it exists.

## 6. Inserting and deleting at the back

### Static arrays

If an empty slot remains, appending at the back only writes to the next slot and increments the logical element count, so it is \(O(1)\). If the array is full, the structure cannot expand itself; it must report full or create a new container according to an external policy.

Deleting at the back usually only decrements length. No elements need to be shifted, so it is \(O(1)\). Old data may still remain in the memory slot but is no longer within the range of elements in use.

### Dynamic arrays

When capacity still has room, appending at the back is \(O(1)\). When full, a dynamic array typically:

1. Allocates a larger contiguous region.
2. Copies or moves the n old elements.
3. Writes the new element.
4. Updates the data region pointer and capacity.
5. Frees the old region when it is no longer needed.

A single append that triggers a resize costs \(O(n)\). However, if capacity grows geometrically, many consecutive appends have an amortized cost of \(O(1)\) per append. This is analyzed in detail in section 13.

Deleting at the back only decrements length, so it is usually \(O(1)\). Some libraries may shrink capacity when the array becomes too sparse; in that case a deletion that triggers shrinking can cost \(O(n)\), though an appropriate threshold policy can keep amortized cost low.

### Singly linked lists

If only head is available, appending at the back requires walking to the last node, so it is \(O(n)\). If a tail pointer is also maintained, we can link the new node directly and update tail in \(O(1)\).

Deleting at the back is more complicated. With a singly linked list that has tail, we know the last node, but still need to find the preceding node to update its next pointer and make it the new tail. Finding the preceding node requires traversing from head, so it is \(O(n)\).

### Doubly linked lists

Doubly linked lists have prev and next. If both head and tail are maintained, inserting or deleting at the back can be done in \(O(1)\):

- Insert: link the new node after the old tail, update tail.
- Delete: move tail to tail.prev, update tail.next or head if the list becomes empty.

In return, each node must store an extra pointer and every linking/unlinking operation must maintain consistency in both link directions.

## 7. Queues, stacks, and deques from an operation-cost perspective

Abstract structures such as stack, queue, and deque can be implemented with dynamic arrays, circular arrays, or linked lists. When choosing an implementation, one must examine the operations that the abstract structure requires.

### Stack

A stack supports push and pop at the same end. A dynamic array can use the end of the array as the top:

- Push: append, \(O(1)\) amortized and \(O(n)\) when resizing.
- Pop: decrement length at the end, usually \(O(1)\).
- Peek top element: access the last index, \(O(1)\).

A linked list can use head as the top:

- Push: insert at front, \(O(1)\).
- Pop: delete at front, \(O(1)\).
- Peek top: read head, \(O(1)\).

Both support stack operations in amortized constant or constant time depending on the implementation. Arrays usually have better locality; linked lists do not need resizing but allocate each node individually.

### Queue

A queue inserts at the back and removes at the front. If an ordinary array is used and every front deletion shifts elements, dequeue costs \(O(n)\). This can be avoided by:

- **Circular array:** uses two indices head/tail and wraps around within the allocated region; enqueue/dequeue are usually \(O(1)\), or \(O(1)\) amortized if the circular array expands automatically.
- **Linked list with head and tail:** enqueue at tail and dequeue at head are both \(O(1)\).

If memory bounds are needed, a fixed circular array can report full when capacity is exhausted. If flexible growth is needed, a dynamic circular array or linked list can be used.

### Deque

A deque supports insertion/deletion at both ends. A doubly linked list with head/tail performs these operations in \(O(1)\). A circular array can also support both ends in \(O(1)\), with amortized resizing if needed.

One should not use an ordinary array and shift all elements at the front for a queue or deque with many operations, because the cost of each front deletion is \(O(n)\).

## 8. Example of computing total cost over an operation sequence

Analyzing a single isolated operation is insufficient when a structure has amortized cost. We need to examine the sequence of operations the program executes.

### Example A: appending n elements to the back of a dynamic array

Suppose capacity doubles:

- Each non-resizing append writes one element, costing \(O(1)\).
- Resizes copy approximately \(1,2,4,\ldots\) elements respectively.
- The total number of copied elements is \(O(n)\).
- The total number of new element writes is also \(O(n)\).

Thus n appends take \(O(n)\) total time, an amortized average of \(O(1)\) each. An individual append that happens right at a resize can still cost \(O(n)\).

### Example B: inserting n elements at the front of an array

Each insertion at the front must shift all existing elements:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Therefore, n front insertions into an array take \(\Theta(n^2)\) total time. This is not a case rescued by the amortized analysis of appending at the back.

### Example C: inserting n elements at the front of a linked list

Each front insertion only updates a few pointers, \(O(1)\). n insertions take \(O(n)\) total, which is \(O(1)\) on average per insertion. A linked list is more suitable if front insertions occur frequently and random access is not needed.

## 9. Empirical measurement and interpreting results

Big-O describes the growth rate with input size in a model. When comparing real implementations, one should measure under the same operation pattern and the same conditions.

### Quantities to measure

- Time for each operation type and for the entire operation sequence.
- Number of resizes and total number of elements copied.
- Capacity versus length of the dynamic array.
- Peak memory, allocation count, and metadata size.
- Cache misses or memory performance metrics if tools support them.
- Median latency and high percentiles when stable response time is required.

### How to design a benchmark

1. Choose increasing sizes n, covering both small and large cases.
2. Use the same data and the same operation sequence for the structures being compared.
3. Separate index access, search, traversal, front insertion, back insertion, and deletion.
4. For dynamic arrays, measure a long append sequence to observe amortized cost; do not measure only a single append.
5. For linked lists, distinguish the time to find a node from the time to update links once a pointer is available.
6. Warm up the program and repeat measurements to reduce startup, JIT, or system noise effects.
7. Record the language, runtime, allocator, element type, capacity policy, and machine configuration.

If one append takes unusually long, that may be a resize. When measuring a full append sequence, these expensive calls are spread across many operations and reflect amortized cost. If benchmarking a linked list by searching for the node before each insertion, the result must account for the position-finding time, not just the pointer-update time.

## 10. Common mistakes when comparing

- **Saying linked lists always insert faster than arrays:** only true when a pointer to the appropriate position is already available; finding a position by index is still \(O(n)\).
- **Calling dynamic array append \(O(1)\) worst-case:** a single resize can cost \(O(n)\); \(O(1)\) is the amortized bound for an operation sequence with an appropriate capacity growth policy.
- **Forgetting the tail condition:** appending at the back of a singly linked list is \(O(1)\) if tail is present, but can be \(O(n)\) if only head is present.
- **Assuming tail makes deleting the back of a singly linked list \(O(1)\):** one still must find the node preceding tail.
- **Not distinguishing an index from a node pointer:** access by index in a linked list is \(O(n)\); operating on a known node can be \(O(1)\).
- **Ignoring element shifting:** inserting/deleting in the middle of an array usually requires shifting a long segment.
- **Comparing Big-O as if it were actual runtime:** cache, locality, allocation, and constants can determine performance at moderate sizes.
- **Ignoring memory overhead:** linked lists store extra pointers and per-node allocator metadata.
- **Benchmarking the wrong operation sequence:** measuring a single append does not reflect amortized cost; measuring insertion at a known position does not reflect the cost of finding the position.
- **Ignoring peak memory during resize:** old and new regions can coexist while copying.

## 11. Procedure for choosing a data structure

When choosing between a static array, a dynamic array, and a linked list, follow this order:

1. Determine the maximum number of elements or the rate of size change.
2. List the frequent operations and their relative frequencies.
3. Specify whether operations require an index, value, iterator, or node pointer.
4. Estimate access, search, traversal, insertion, and deletion costs under the exact conditions.
5. For dynamic arrays, consider both worst-case resize and amortized cost.
6. For linked lists, specify whether head, tail, singly or doubly linked are present.
7. Calculate data memory, spare capacity, and pointer overhead.
8. Consider locality, cache, and allocation cost.
9. If real-world performance matters, benchmark on a representative operation sequence.
10. Choose the structure whose total cost best fits the workload, rather than relying on a single isolated operation.

## 12. Inserting and deleting in the middle of a sequence

This is where the difference between arrays and linked lists becomes clear, yet one must distinguish the cost of **finding the position** from the cost of **modifying the structure at a known position**.

### Static and dynamic arrays

Inserting at index i requires shifting elements from i to the end to the right. Deleting at index i requires shifting the trailing elements to the left. In the worst case, the number of shifted elements is \(O(n)\), so both operations are \(O(n)\).

A dynamic array may also need to resize if inserting when capacity is full, but shifting in the middle of the array remains the \(O(n)\) component. Resizing does not change the asymptotic order of middle insertion.

### Linked lists

If a pointer to the node preceding the insertion point is already available, a singly linked list can link the new node with a few pointer assignments:

~~~text
insert_after(node, x):
    new = Node(x)
    new.next = node.next
    node.next = new
~~~

The time is \(O(1)\). Deleting the node after a known node can also update links in \(O(1)\).

With a doubly linked list, if a direct pointer to the node to be deleted is already available, we can link the previous node to the next node in \(O(1)\), without searching for the predecessor.

However, if the requirement is “insert at index i” and we only have head, the linked list must traverse i nodes to find the position. Total time is still \(O(n)\). Similarly, deleting at index i also costs \(O(n)\) to find the preceding node or the node to delete.

### Comparing under exact conditions

| Requirement | Array | Linked list |
| --- | --- | --- |
| Insert after an index i | \(O(n)\) due to shifting | \(O(n)\) to find the node, then \(O(1)\) to link |
| Insert after a node with a pointer | \(O(n)\) due to shifting | \(O(1)\) |
| Delete at index i | \(O(n)\) due to shifting | \(O(n)\) to find the node/position |
| Delete a known doubly linked node | \(O(n)\) due to shifting | \(O(1)\) if a node pointer is already available |

When evaluating an API or problem, state explicitly whether the input to the operation is an index, iterator, node pointer, or an already-located position. This is the factor that determines the time bound.

## 13. Dynamic arrays and amortized analysis for append

A dynamic array usually increases capacity by a fixed factor \(g>1\), for example doubling, when the current region is full. Suppose the initial capacity is a constant and each resize must copy all existing elements.

### Cost of a single append

If space remains, append only writes a new element: cost \(O(1)\). If full, it must copy n elements to the new region: cost \(O(n)\).

Therefore, the worst-case bound of **a single isolated append** is \(O(n)\). One should not say every append is always \(O(1)\) in the worst-case sense.

### Total cost of n appends

Suppose capacity doubles. Resizes occur when the number of elements reaches approximately:

\[
1,2,4,8,\ldots,2^k
\]

The total number of elements copied across all resizes until there are n elements is bounded by a geometric series:

\[
1+2+4+\cdots+2^{k-1}<2^k=O(n)
\]

Besides copying, there are n writes of new elements, totaling \(O(n)\). Therefore, the total cost of n appends is \(O(n)\), and the average cost per append is:

\[
\frac{O(n)}{n}=O(1)
\]

This is **amortized cost**: some individual appends are expensive, but over a sequence of operations, the average cost per operation is bounded by a constant.

### Example capacity table

| Elements after operation | Illustrative capacity | Resize? |
| ---: | ---: | --- |
| 1 | 1 | Yes |
| 2 | 2 | Yes |
| 3 | 4 | Yes |
| 4 | 4 | No |
| 5 | 8 | Yes |
| 6 | 8 | No |
| 7 | 8 | No |
| 8 | 8 | No |
| 9 | 16 | Yes |

The initial values depend on the specific initialization policy; the table only illustrates doubling. The \(O(1)\) amortized conclusion does not depend on the exact initial capacity.

### Using the aggregate method

To analyze n appends:

1. Assign a constant cost to each write of a new element.
2. Sum the number of elements copied at each resize.
3. Recognize that the copied sizes form a geometric progression.
4. Use the geometric sum to prove total copying is \(O(n)\).
5. Divide total cost by n operations to obtain \(O(1)\) amortized.

This result depends on the geometric capacity-growth policy. If capacity increases by only one slot each time, a sequence of appends can require \(1+2+\cdots+(n-1)=\Theta(n^2)\) total copies.

## 14. Shrinking a dynamic array and avoiding repeated resizing

If a dynamic array only grows capacity and never shrinks, an application that adds many elements and then deletes almost all of them can still hold a large memory region. Some structures therefore reduce capacity when the number of elements in use falls below a threshold.

However, if capacity grows and shrinks at the same threshold, an operation sequence hovering around the threshold can repeatedly copy data back and forth. This phenomenon is called **thrashing**.

A commonly used policy is:

- Grow capacity when the array is full, for instance by doubling.
- Shrink capacity when length is less than or equal to one quarter of capacity.
- When shrinking, set the new capacity to about half the old capacity, but not below a minimum capacity.

The gap between the growth threshold and the shrink threshold creates a buffer zone. After a resize, many insertions or deletions are required before a resize in the opposite direction can occur. As a result, copying cost is spread across enough operations and the amortized cost can remain \(O(1)\) for back insertion/deletion.

Exact threshold details depend on the library. When analyzing an implementation, inspect its actual growth/shrink policy rather than assuming every dynamic array uses the same factor.

## 15. Memory and overhead of each structure

### Static arrays

With n slots, each element w bytes, data memory is \(\Theta(nw)\). If only k slots are used with \(k<n\), the entire n-slot region is still reserved. The advantage is having no per-element pointers and a contiguous data region.

### Dynamic arrays

If length is n and capacity is C, the element region requires about \(Cw\) bytes, plus a small amount of metadata for the pointer, length, and capacity. When capacity grows by a fixed factor and is no smaller than n, memory is \(O(n)\), though there can be unused space.

During a resize, the new region and old region can coexist while copying. Temporary peak memory can approach the sum of both regions, which is still \(O(n)\) but with a significantly larger factor than the final capacity.

### Singly and doubly linked lists

If each node stores w bytes of data and one pointer of p bytes, a singly linked list needs approximately:

\[
S_{\mathrm{singly}}=\Theta(n(w+p))
\]

A doubly linked list has two pointers per node:

\[
S_{\mathrm{doubly}}=\Theta(n(w+2p))
\]

This is a simple model; in practice there are also allocation headers, alignment, padding, and possibly list-level head/tail pointers. For small elements, pointer and allocator overhead can account for a large fraction relative to the data.

### Qualitative comparison example

Suppose an element is only a 32-bit integer while a machine pointer is 64 bits. Each singly linked list node needs at least 4 bytes of data and 8 bytes of pointer, not counting metadata and alignment. A doubly linked list needs one more pointer. An array storing integers contiguously only needs the data region plus a small metadata block for the whole array.

Therefore, a linked list can use significantly more memory even for the same number of elements. If data is large and elements are large, the overhead ratio decreases; if elements are small, the overhead becomes substantial.

## 16. Memory locality and real-world performance

Asymptotic notation counts operations in terms of input size, yet real-world performance also depends on how the CPU and memory system serve accesses.

### Cache lines and sequential access

CPUs usually transfer data between main memory and cache in blocks called cache lines. When an array is traversed sequentially, loading one cache line typically brings in several consecutive elements. Subsequent accesses can use data already in the cache.

Arrays are also favorable for:

- Prefetching subsequent elements.
- Vectorization or SIMD when data types and operations are suitable.
- Compact storage, fewer pointers, and fewer allocations.
- Sequential traversal with good spatial locality.

### Pointer-based access

In a linked list, the address of the next node is only known after reading the pointer of the current node. If nodes are scattered, the CPU struggles to predict the next address in advance and may have to wait on cache misses. Therefore, traversing a linked list is usually slower than traversing an array in practice, even though both are \(O(n)\).

### Do not infer actual runtime from Big-O alone

An \(O(1)\) operation on a linked list may require node allocation, updating multiple pointers, and memory management. An \(O(n)\) operation on an array can be very fast for small n because copying a contiguous region is optimized. One must combine asymptotic analysis with empirical measurement on representative sizes and data distributions.

## 17. Variants and conditions of linked lists

### Singly linked list with head

Supports \(O(1)\) front insert/delete, \(O(n)\) forward traversal. Cannot traverse backward and cannot delete at the back in \(O(1)\) with tail alone because the node before tail must be found.

### Singly linked list with head and tail

Back insertion becomes \(O(1)\), but back deletion remains \(O(n)\) due to needing the predecessor. A tail pointer cannot replace backward links.

### Doubly linked list with head and tail

Insertion/deletion at both ends are \(O(1)\). If a direct pointer to a node is available, that node can be deleted in \(O(1)\). Finding a node by value or by index is still \(O(n)\).

### Circular list

In a circular list, the last node links back to the first node. This structure is useful when cyclic iteration or maintaining a current position is needed. It does not automatically make index access \(O(1)\); reaching the i-th element still requires following links.

## 18. Choosing a structure by operation pattern

### Prefer arrays or dynamic arrays when

- Frequent random access by index is needed.
- Binary search on sorted data is needed.
- Sequential traversal is the dominant operation.
- You want to leverage locality, cache, and vectorization.
- Compact representation with low per-element overhead is needed.
- Element count varies and low amortized-cost back append is desired: use a dynamic array.

### Prefer linked lists when

- Frequently inserting/deleting at the front.
- A pointer or iterator to the insertion/deletion position is already available.
- Random access by index is not needed.
- You want to splice or split list segments using appropriate pointer operations.
- Memory overhead and per-node allocation cost are acceptable.

### Structure selection examples

| Scenario | Usually reasonable choice | Reason |
| --- | --- | --- |
| Score list, frequently read by index and traversed | Dynamic array | \(O(1)\) access, good sequential traversal, \(O(1)\) amortized append |
| Queue that only appends at back and deletes at front | Circular array or deque | Avoids shifting all elements at the front |
| Frequently inserting after an existing iterator | Linked list | \(O(1)\) link modification |
| Binary search needed on a sorted sequence | Array | \(O(1)\) middle index access |
| Small data, fixed count | Static array | Compact memory, no resizing needed |
| Sequential traversal over millions of elements | Usually an array | Good locality and low overhead |

These are guidelines by operation pattern, not absolute rules. For example, a queue can use a circular array or a linked list; the choice also depends on capacity limits, memory allocation, and latency requirements.

## Conclusion

Static and dynamic arrays provide \(O(1)\) index access, good sequential traversal, and efficient binary search when data is sorted. Dynamic arrays also support \(O(1)\) amortized append via geometric capacity growth, although an individual resize can cost \(O(n)\). Linked lists support \(O(1)\) insertion/deletion at the front and operations at a known node, yet access by index and finding a position remain \(O(n)\); doubly linked lists trade extra memory for more convenient deletion of a known node and operations at both ends.

When comparing, always separate the cost of finding the position from the cost of modifying the structure, distinguish worst-case bounds from amortized bounds, and account for auxiliary memory. Locality and allocation overhead also significantly affect real-world runtime. The right structure is the one that reduces the total cost of the operations the program actually performs.
