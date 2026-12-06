# Data sharing, slices, and subarray copying

*Chapter: Space and Allocation*

When an algorithm only needs to process a segment of an array, we can pass the entire array along with two boundary indices, create a slice, or copy that segment into a new memory region. The three ways of writing it may look quite similar, but the time cost, memory cost, and behavior when modifying data can be very different.

A slice can be a **view**: a small object describing the data region being viewed and sharing storage with the original array. It can also be a **copy**: a newly allocated container that receives the elements from the source segment. One cannot conclude from the name "slice" alone; one must know the language, data type, and API being used.

Distinguishing sharing from copying is an important part of space and allocation analysis. It helps reveal hidden costs in function calls, avoid unnecessary copying of large data, control aliasing and memory lifetime, and explain why two algorithms with the same number of operations can still use very different amounts of memory.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## 1. Original array, subsegment, and slice

Suppose array \(A\) has \(n\) elements, indexed from 0 to \(n-1\). A contiguous segment is usually described by two boundaries:

\[
A[l:r]=A[l],A[l+1],\ldots,A[r-1],
\]

with \(0\le l\le r\le n\). This is the half-open interval convention: taking the element at position \(l\), but not taking position \(r\). The segment length is:

\[
k=r-l.
\]

If \(l=r\), the segment is empty. If \(l=0,r=n\), the segment is the entire array.

A slice is a way of representing or accessing such a segment. Depending on the language and data type, a slice may:

- Store only reference information, start position, length, and possibly stride.
- Create a new container and copy the elements in the segment.
- Create a view object that still incurs cost to locate the start position or check bounds.

Therefore, before assigning a complexity to a slice operation, determine whether it copies data or only creates a descriptor of the data.

## 2. Sharing data by reference

Suppose a variable \(A\) references a memory region containing an array. When assigning another reference \(B=A\), many languages only copy the reference, not all the elements:

~~~python
A = [10, 20, 30, 40]
B = A
B[1] = 99
~~~

After the operations above, the content observed through \(A\) is:

~~~text
[10, 99, 30, 40]
~~~

Both names access the same object. Creating an additional reference usually costs \(O(1)\), and modifying one element costs \(O(1)\) in the standard array model.

Sharing avoids copying a large structure. However, it also creates an aliasing relationship: two or more variables can reference the same data region. Modifying data in one place can change the result observed in another.

### 2.1. A reference is not synonymous with a copy

In some languages, assigning an array or list variable copies the reference. In other languages, assigning a value object may copy the contents or transfer ownership. One should not infer from general assignment syntax; one must understand the rules of the data type.

Even when a reference is copied in \(O(1)\), an operation that uses data through the reference can still take time proportional to the number of elements traversed. Simply creating a cheap reference does not mean every operation on that data region is cheap.

## 3. View: a slice that does not copy elements

A view is an object describing a subregion of existing data. For a contiguous array, a view can be described by:

- A reference to the original storage.
- Start position.
- Number of elements.
- Stride, if elements are taken at regular intervals.

For example, a view of the segment from \(l\) to \(r-1\) can be conceptually represented as:

\[
V=(A,l,r-l).
\]

If creating a view only requires writing a fixed number of descriptor fields, the initialization cost is \(O(1)\) and the descriptor's own memory is also \(O(1)\). The element data remains in the memory region of \(A\).

When traversing the entire view of \(k=r-l\) elements, the time is still \(O(k)\). A view reduces the cost of creating the subregion and avoids allocating a new array; it does not eliminate the work of processing each element.

### 3.1. A view may allow modifying the original data

If a view is writable, changing an element through the view changes the corresponding element in the original array:

~~~text
Mảng gốc:  [4, 8, 12, 16, 20]
View [1:4]:     [8, 12, 16]
Sửa view[1] = 99
Mảng gốc:  [4, 8, 99, 16, 20]
~~~

This is a consequence of sharing storage. If the algorithm needs an independent snapshot to modify without affecting the source data, a view may not be suitable.

### 3.2. A view is not necessarily contiguous

Some types of views support strides. For example, a view taking elements at indices 0, 2, 4, 6 can be described by a start position and a stride of 2. It still shares the original data, but the elements do not lie adjacent to each other in memory.

Traversing a view with a large stride can have different cache performance than traversing a contiguous array. The basic RAM model may count each access as \(O(1)\), but empirical measurement can show significant differences due to memory locality.

## 4. Copy: creating a new container for a subsegment

Copying a subsegment creates a new storage region and places the elements of the source segment into it. If the segment has \(k\) elements, the operation must process \(k\) elements:

\[
T_{\mathrm{copy}}(k)=\Theta(k),\qquad
S_{\mathrm{copy}}(k)=\Theta(k).
\]

Here \(S_{\mathrm{copy}}\) is the memory of the new container. If elements have fixed size and copying one element has constant cost, the total cost is proportional to \(k\).

Example:

~~~python
A = [10, 20, 30, 40, 50]
B = A[1:4]
~~~

With a Python list, this slicing creates a new list containing three references to the selected elements. The outer list is a separate object; creating it requires \(O(k)\) time and \(O(k)\) space to store the references.

If one only needs to read a small segment exactly once, the copying cost may be acceptable. If many large slices are created in a loop, the total amount of copied data can become the dominant component of time and memory.

## 5. Shallow copy and deep copy

When array elements are mutable objects, two types of copies must be distinguished.

### 5.1. Shallow copy

A shallow copy creates a new outer container, but the inner elements can still be references to the same objects.

~~~python
A = [[1, 2], [3, 4]]
B = A[0:2]

B[0][0] = 99
B[0] = [7, 8]
~~~

After the two operations:

- Changing an element inside the inner object via B[0][0] is also seen via A[0][0], because both outer lists hold references to the same inner list.
- Reassigning B[0] changes the first slot of list B, not the first slot of list A, because the two outer lists are different.

A shallow copy usually takes \(O(k)\) to copy \(k\) references or element values. It does not recursively clone the entire referenced object structure.

### 5.2. Deep copy

A deep copy attempts to create independent copies of the inner objects as well, according to the rules of the library or data type. The cost depends on the number of objects and links traversed, not just the number of elements in the outer layer.

If a nested structure has a total of \(N\) objects to be copied, the time and memory costs are usually at least proportional to \(N\), not counting special handling for reference cycles, shared objects, or uncopyable types.

One should not call every slice a deep copy. In Python, list slicing is a shallow copy: the new list contains references to the element objects.

## 6. Same name "slice", different semantics across languages

There is no single rule for all languages. The following table describes some common cases; when analyzing real code, one must check the specific data type and API documentation.

| Language or library | Typical operation | Common behavior |
|---|---|---|
| Python list | A[l:r] | Creates a new list, shallow-copying \(r-l\) references |
| NumPy ndarray | A[l:r] with basic slicing | Usually creates a view sharing the data region |
| NumPy ndarray | Advanced indexing with index arrays or Boolean masks | Creates a data copy |
| Java array | Arrays.copyOfRange | Creates a new array and copies elements |
| Java List | subList(l, r) | Creates a view backed by the original list |
| C++ | std::span over an array/vector region | Non-owning view of data |
| C++ | Creating a vector from an iterator range | Creates a new vector and copies elements |
| Rust | &slice[l..r] | Borrows a slice, does not copy elements |

APIs may have conditions on element types, mutability, memory layout, and access time. A function named `slice` does not by itself tell whether it is a view or a copy.

### 6.1. Python list

With a Python list:

~~~python
B = A[l:r]
~~~

A new list B is created. The number of element references placed into B is proportional to \(k=r-l\), so the time and memory cost is \(O(k)\). This is a cost to account for when slicing appears in a loop or recursive call.

If one only wants to pass a segment to a processing function, one can pass the list along with two boundary indices:

~~~python
def tong_doan(a, left, right):
    tong = 0
    for i in range(left, right):
        tong += a[i]
    return tong
~~~

The function above does not create a sublist. It traverses the segment directly in the original array and uses \(O(1)\) auxiliary memory.

### 6.2. NumPy

With ndarray, basic slicing such as A[l:r] usually returns a view. The view can share data and maintain stride information. Conversely, advanced indexing with an index list or Boolean mask usually creates a copy.

Two expressions may both appear to select a group of elements, but their cost and aliasing differ. If independent data is definitely needed, create an explicit copy; if avoiding allocation is desired, confirm that the operation creates a view and check the memory layout conditions.

### 6.3. Java

Java arrays do not have built-in slice syntax similar to Python. Arrays.copyOfRange creates a new array and copies elements in the range.

With List, subList returns a view backed by the original list. Changing elements through the view is reflected in the backing list. Structurally modifying the backing list outside the view can make the view's behavior no longer guaranteed by the API contract. One should not keep a view longer than the lifetime or stable state of the backing list.

### 6.4. C++ and Rust

std::span in C++ is a non-owning view of a data region. Creating a span usually only creates a pointer-and-length descriptor, but the data region it points to must remain alive for the entire duration the span is used.

In Rust, a slice such as &a[l..r] is a borrow to an element region of the original structure. Borrowing rules help control many concurrent access cases, but the programmer must still understand lifetimes and the fact that the view does not own the memory.

## 7. Time cost: creating a view, copying, and traversing

Suppose a segment has \(k\) elements in a contiguous array:

| Operation | Typical time | New memory |
|---|---:|---:|
| Creating a view with bounds and stride descriptor | \(O(1)\) | \(O(1)\) |
| Shallow copying \(k\) elements | \(O(k)\) | \(O(k)\) |
| Deep copying a structure with \(N\) objects | Depends on \(N\), usually \(O(N)\) if each object takes constant work | \(O(N)\) |
| Traversing a view of \(k\) elements | \(O(k)\) | Usually \(O(1)\) auxiliary |
| Traversing a copy of \(k\) elements | \(O(k)\) | The copy already requires \(O(k)\) |

These are bounds under common models, not guarantees for every structure. For a linked list, finding the start position may require traversing \(O(l)\) nodes; for a strided array, accessing each element still requires work and may have different cache performance.

### 7.1. Cheap view creation does not make processing cheaper

If a view is created in \(O(1)\) and then \(k\) elements are traversed, the total time is still:

\[
O(1)+O(k)=O(k).
\]

The benefit is not having to copy \(k\) extra elements and not needing a new container. If the algorithm only needs to read or update the segment once, avoiding a copy can significantly reduce the amount of allocation.

### 7.2. Multiple copies

Suppose in each loop iteration \(i=1,\ldots,n\), the program copies a segment of length \(i\). The total number of copied elements is:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}=\Theta(n^2).
\]

Each individual copy may be reasonable, but the total cost of the sequence of operations is quadratic. This is why it is necessary to count the total amount of allocated and copied data, not just the number of times slice syntax is invoked.

## 8. Memory cost: container, elements, and references

When saying a slice requires \(O(k)\) memory, one must specify what kind of data is being counted.

- **Value array copy:** if each element has fixed size, \(k\) elements require \(O(k)\) slots or bytes proportional to \(k\).
- **Reference list copy:** the new container requires \(O(k)\) reference slots; the objects pointed to by the references may still be shared data.
- **View:** the view descriptor usually requires \(O(1)\) of its own memory, but the original data region still exists and is kept alive.
- **Deep copy:** requires memory according to the total size of the cloned structure.

One should not add the memory of shared data to the new memory of each view as if each view had its own data copy. However, when measuring the total memory of a process, the original data region still occupies space and can be retained by views.

### 8.1. Auxiliary memory and output memory

If a function returns a copy of a subsegment, the new container is the output. In space analysis, one must clearly state whether one is counting:

- Total memory of the algorithm, including input and output.
- Auxiliary memory excluding input.
- Temporary memory during processing.

For example, a function that creates a result array of length \(k\) can use \(O(k)\) output memory, even if it only uses \(O(1)\) auxiliary variables besides the result.

## 9. Aliasing and the impact of modifying data

Aliasing occurs when multiple variables or view objects access the same storage region. It can cause logic bugs if the programmer thinks the data has been independently copied.

Example:

~~~python
A = [1, 2, 3, 4]
V = A[1:3]
V[0] = 99
~~~

With a Python list, V is a shallow copy, so A remains [1, 2, 3, 4]. If the same operation is performed on a true view of a NumPy array, the corresponding element in the original array can be changed. Similar slice syntax does not guarantee the same semantics between two data types.

When designing a function, clearly state the contract:

- The function only reads data.
- The function is allowed to modify the original data.
- The function creates and returns independent data.
- The function returns a view and the caller must manage the lifetime of the source data.

A clear contract helps callers avoid accidentally modifying data, while allowing an appropriate allocation strategy to be chosen.

## 10. A small view can retain a large array

A view usually holds a reference to the original storage. If the original array is very large but only a small view is kept, the large memory region may still not be freed because the view still references it.

Conceptual example:

~~~text
Mảng gốc: [-------------------------------- 1 GB --------------------------------]
View nhỏ:                          [ 100 phần tử ]
                                  |
                                  +---- vẫn tham chiếu vùng lưu trữ gốc
~~~

Suppose a program only needs to keep the last 100 elements of an array with millions of elements. If a view is created and the direct reference to the original array is dropped, the view may still keep the entire large storage region alive. If a separate copy of the 100 elements is created and then the view and original array are dropped, the large region can be reclaimed when no other references remain.

Therefore:

- A view usually saves allocation and copying at creation time.
- A copy may cost \(O(k)\) but allows small data to have an independent lifetime.
- Keeping a view for a long time can increase live memory by retaining the entire original region.

This is a memory lifetime trade-off, not just an initialization cost trade-off.

## 11. Algorithm example: passing bounds instead of slicing a subarray

A common recursive way of writing is passing a slice:

~~~python
def tong_de_quy(a):
    if len(a) == 0:
        return 0
    return a[0] + tong_de_quy(a[1:])
~~~

With a Python list, a[1:] creates a new list whose length is nearly equal to the input length at each call. If the remaining sizes are \(n,n-1,\ldots,1\) respectively, the total number of copied references is:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

In addition, a recursion \(n\) levels deep also uses \(O(n)\) call stack. An algorithm that appears to perform only one addition per call has incurred quadratic copying cost.

Copying can be avoided by passing indices:

~~~python
def tong_doan(a, i, r):
    if i == r:
        return 0
    return a[i] + tong_doan(a, i + 1, r)
~~~

This version does not create sublists. It makes \(n\) calls and \(n\) reads, so time is \(O(n)\) and stack memory is \(O(n)\). If converted to a loop, stack memory can be reduced to \(O(1)\):

~~~python
def tong_doan_lap(a, l, r):
    tong = 0
    for i in range(l, r):
        tong += a[i]
    return tong
~~~

The iterative version has \(O(r-l)\) time and \(O(1)\) auxiliary memory.

## 12. Algorithm example: divide and conquer and slice allocation

A divide-and-conquer algorithm may split an array into two halves. If each call creates two copies of the left half and right half, the total amount of elements copied at each recursion level is \(O(n)\). With roughly \(\log n\) levels in balanced splitting, the total amount of allocation or copying over the entire process can be:

\[
O(n\log n).
\]

This is the cumulative amount of copied data, not necessarily the peak memory. Simultaneously live memory depends on when slices and intermediate results are freed and how recursive calls are implemented.

If indices \(l,r\) are used to represent each segment, we can avoid copying the input during splitting steps. However, the algorithm may still need temporary space to merge results. For example, standard merge sort typically requires \(O(n)\) auxiliary memory for the merge array, even without copying the two halves on every call.

When analyzing a divide-and-conquer algorithm, separate:

- Cost of splitting segments and creating views.
- Cost of copying input.
- Cost of processing each element.
- Cost of creating or merging results.
- Memory of simultaneously active calls.

## 13. When to use a view, and when to copy?

There is no single best choice for all cases. Base the decision on how the data is used and its lifetime.

| Need | Usually suitable choice | Reason |
|---|---|---|
| Reading a large segment without independent modification | View or passing bounds | Avoids copying many elements |
| Traversing a segment exactly once | View or boundary indices | No new container needed |
| Needing to modify a segment while accepting source modification | Writable view | Changes are reflected in the original data |
| Needing independent modification without affecting the source | Copy | Creates a separate container |
| Needing a stable snapshot when the source may change | Copy or snapshot mechanism | Prevents results from changing due to aliasing |
| Needing to keep a small segment long-term from a very large array | Consider copying the small segment | Allows freeing the large original region |
| Passing a segment across an API requiring owned data | Copy per API contract | Clarifies ownership and lifetime |

If using a view, one must know who owns the data region, who is allowed to modify it, and how long the view lives. If using a copy, one must account for allocation and copying costs in time and memory.

## 14. Copying in loops and cumulative cost

A copy operation has cost proportional to segment length. If this operation is inside a loop, one must sum the lengths of the copied segments.

### 14.1. Copying a fixed segment

If each loop iteration copies \(k\) elements and the loop runs \(n\) times:

\[
T(n,k)=O(nk).
\]

If \(k\) is a constant independent of \(n\), the bound simplifies to \(O(n)\). If \(k=n\), the total cost can be \(O(n^2)\).

### 14.2. Copying suffixes

If at step \(i\), the program copies a suffix of length \(n-i\), the total cost is:

\[
\sum_{i=0}^{n-1}(n-i)
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

This example often appears in string or list processing code when repeatedly creating the remainder by slicing.

### 14.3. Copying disjoint segments

If the copied segments are disjoint and their total length does not exceed \(n\), the total copying cost can be \(O(n)\). What matters is the total length, not the number of individual copy calls.

## 15. Memory allocation and hidden costs

Creating a copy does not just copy elements. It may also include:

- Finding or allocating a sufficiently large memory region.
- Initializing object metadata.
- Incrementing or decrementing reference counts.
- Copying the value or reference of each element.
- Updating the memory manager or garbage collector.

In the basic analytical model, we usually fold fixed overhead into constants and count copying cost by the number of elements. In real systems, repeated allocation can cause fragmentation, pressure on the garbage collector, or increased latency.

If a structure supports buffer reuse, the number of allocations can be reduced. However, reuse also requires managing aliasing and ensuring the buffer is not overwritten while users still hold references.

## 16. Data sharing and safety in parallel execution

When multiple threads or workers access the same data region:

- Read-only sharing is usually easier to manage because there are no write conflicts.
- Writable sharing requires synchronization or clear data partitioning rules.
- Separate copies per worker reduce aliasing but can increase memory proportionally to the number of workers.
- Views do not copy data, but multiple views can point to overlapping regions.

Suppose there are \(p\) workers, each creating a copy of an \(n\)-element array. Copy memory can be \(O(pn)\). If workers use read-only views on the same array, shared data memory can be only \(O(n)\), plus \(O(p)\) or \(O(p)\) view descriptors depending on the implementation.

If views overlap and workers modify concurrently, a race condition or data race can occur. Locks, non-overlapping partitions, immutable data, or appropriate synchronization mechanisms must be used.

## 17. Empirical measurement of view and copy costs

To compare two implementations, measure separately:

1. Time to create the view or copy.
2. Time to traverse the entire segment.
3. Time to modify data if applicable.
4. Peak memory and cumulative allocation.
5. Deallocation or garbage collection time if observable.

Choose multiple segment lengths \(k\), multiple original array sizes \(n\), and test both small segments and segments nearly equal to the whole array. A view may be fast to create yet hold a large array longer; a copy may cost time upfront yet free source data earlier.

When measuring, avoid comparing an already cached or initialized version against a version that must allocate anew on every run. Record the runtime, data type, library, data generation method, and measurement units. Empirical results explain the behavior of a specific implementation; theoretical complexity still needs to be derived from the number of elements and cost per operation.

## 18. Procedure for analyzing a slice operation

When encountering an expression that takes a subsegment or passes data to a function, answer in order:

1. **What is the input type?** Contiguous array, list, string, tensor, view, or linked structure?
2. **What does the operation return?** Reference, view, shallow copy, or deep copy?
3. **How many elements are processed?** For segment \([l,r)\), set \(k=\max(0,r-l)\).
4. **What is the object creation cost?** Does it only create metadata or must it traverse and copy \(k\) elements?
5. **Is the data shared?** Does modifying through one name affect another name?
6. **Who owns the memory?** Can the view outlive the original data?
7. **Is there a stride or non-contiguous layout?** This can affect access and cache.
8. **How many times does the operation occur?** Sum the total length of the segments instead of just counting slice statements.
9. **What memory is being measured?** New memory, auxiliary memory, output, or total live data?
10. **Are multiple threads accessing it concurrently?** If so, check overlapping regions and write permissions.

After answering, replace the slice operation with the appropriate cost function in the time and memory expressions.

## 19. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Every slice is a view | Semantics depend on language, data type, and API |
| Creating a slice is always \(O(1)\) | If \(k\) elements must be copied, time and memory are \(O(k)\) |
| A shallow copy makes all sub-objects independent | It usually only creates a new outer container and copies references |
| A view uses no memory | A view still has metadata and can keep the original data region alive |
| A small view only retains a small part | A view can retain the entire large backing array |
| Copy is always better because it is independent | Copying has allocation, copying, and memory costs |
| Passing a reference makes the processing function \(O(1)\) | Traversing \(k\) elements still costs \(O(k)\) |
| Two similar slice syntaxes have the same semantics | Python list, NumPy, Java, C++, and Rust have different rules |
| Only counting slice calls is enough | One must sum the length of each copied segment |
| Linear time means constant memory | An algorithm can create linear output or linear auxiliary structures |

## 20. Self-check exercises

### Exercise 1

A list has \(n\) elements. In Python, creating a slice containing \(k\) elements via A[l:r] has what order of time cost and new memory cost?

**Answer:** \(O(k)\) time and \(O(k)\) memory for the new list containing the element references. This is a shallow copy.

### Exercise 2

A function creates a view of a segment of length \(k\) by storing a reference, start position, and length. What is the cost of creating the view? What if the entire view is traversed?

**Answer:** For an array supporting indexed access and a view with fixed metadata, creating the view is \(O(1)\) time and its own memory. Traversing \(k\) elements is still \(O(k)\).

### Exercise 3

A loop runs \(n\) times. The \(i\)-th iteration copies a suffix of length \(n-i\), for \(i=0,\ldots,n-1\). What is the total number of copied elements?

**Answer:** \(\sum_{i=0}^{n-1}(n-i)=n(n+1)/2=\Theta(n^2)\).

### Exercise 4

Why can keeping a 100-element view prevent a 1 GB original array from being freed?

**Answer:** The view may hold a reference to the backing storage of the entire array. While the view exists, the large data region is still referenced and may not yet be reclaimed.

### Exercise 5

With nested lists in Python, why can changing a sub-element through a shallow slice copy affect the original list?

**Answer:** Because the two outer lists are different, yet their slots can reference the same inner list. Modifying the inner object's contents is visible through both references.

### Exercise 6

An algorithm splits an array in a balanced way across \(\log n\) levels. At each level, the total length of copied slices is \(O(n)\). What bound does the total amount of data copied over the entire process have?

**Answer:** \(O(n\log n)\), because each level copies a total of \(O(n)\) elements and there are \(O(\log n)\) levels. This is cumulative allocation; peak memory must be analyzed separately according to the lifetimes of the data regions.

## 21. Conclusion

A slice can be a view sharing data or a copy creating new storage. Views usually reduce segment creation cost and avoid copying elements, but can introduce aliasing, allow modifying original data, and keep large memory regions alive longer than expected. Copies create more independent data but require time and memory proportional to segment size; shallow copies can still continue to share sub-objects.

When analyzing an algorithm, determine the actual semantics of the API, the number of elements copied, traversal cost, modification permissions, and data region lifetimes. Count the total length of slices across the whole program to detect cumulative costs, and separate output, auxiliary, and shared data memory. By doing so, we can choose between passing bounds, views, and copies based on requirements for performance, independence, and memory management.
