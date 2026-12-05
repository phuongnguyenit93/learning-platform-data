# Never treating library calls as constant time merely because they are a single call

## Learning objectives

After this lesson, you can:

- Explain why the number of function calls does not equal the number of operations an algorithm executes.
- Read API contracts to identify the data structure, input size, and conditions affecting cost.
- Analyze common operations on dynamic arrays, linked lists, hash tables, search trees, heaps, and strings.
- Distinguish worst-case time, average-case time, expected time, and amortized time.
- Recognize hidden costs due to searching, element shifting, copying, comparison, hashing, allocation, and memory deallocation.
- Compute total cost when library operations are called inside loops or nested.
- Estimate memory and I/O costs alongside CPU operation counts.
- Build an appropriate cost model before concluding an API call is \(O(1)\), \(O(\log n)\), or \(O(n)\).

## 1. A function call is not always a single operation

In source code, a library operation often appears as a short single call:

~~~text
items.contains(x)
items.remove(x)
items.sort()
text = text + suffix
queue.enqueue(job)
~~~

Each line appears to perform a single action. However, inside the library there may be loops, searching, comparisons, hashing, data shifting, memory allocation, or operating system calls.

Therefore, one cannot analyze an algorithm merely by counting lines of code or API call counts. One must determine the amount of work each call performs relative to data size.

For example:

- **array[i]** usually accesses a slot by index and takes \(O(1)\) time.
- **array.contains(x)** usually must check up to \(n\) elements and takes \(O(n)\) time.
- **sortedArray.binarySearch(x)** can need \(O(\log n)\) comparisons if data is sorted and the structure supports random access.
- **list.remove(x)** on a linked list usually must find the element before deleting, so total time is \(O(n)\), even though unlinking a known node from the list can be \(O(1)\).
- **vector.push_back(x)** usually has \(O(1)\) amortized cost, yet a single isolated expansion can copy \(O(n)\) elements.

A good API hides implementation details so users can work conveniently. When analyzing complexity, we must expand our mental model to account for that hidden work.

## 2. Start with the API contract and input model

Before assigning complexity to a library operation, determine:

1. **Underlying data structure:** contiguous array, linked list, hash table, balanced tree, heap, or another structure.
2. **Relevant sizes:** element count \(n\), byte count \(B\), key length \(k\), vertex count \(V\), edge count \(E\), or copied element count.
3. **Preconditions:** is data sorted, does the hash table have enough capacity, is the iterator valid, do keys have fixed length?
4. **Result to produce:** does the operation just read a value, modify one link, shift many elements, or create a copy?
5. **Analysis case:** worst-case, average-case, expected, or amortized?
6. **Auxiliary costs:** comparator, hash function, allocation, destructor, object copying, I/O, or thread synchronization.

An API contract usually describes semantics, preconditions, and sometimes complexity. If documentation omits cost bounds, look at the data structure type and guaranteed behavior. Do not infer bounds from the function name.

### Example: same name contains, different costs

Suppose we need to check whether element \(x\) belongs to a dataset:

| Structure | Typical search method | Search cost |
|---|---|---:|
| Unsorted array | Sequential traversal | \(O(n)\) |
| Sorted array | Binary search | \(O(\log n)\) |
| Linked list | Node traversal | \(O(n)\) |
| Balanced search tree | Follow comparison branches | \(O(\log n)\) |
| Hash table | Compute hash and search in bucket | Expected \(O(1)\), worst-case \(O(n)\) |

The operation name is identical, yet the data structure and assumptions determine the cost.

## 3. Distinguishing call count, processed elements, and data size

A useful analysis separates three quantities:

- \(q\): number of API calls.
- \(c(n)\): cost of a single call when the structure has size \(n\).
- \(T(n)\): total cost of the entire algorithm.

If every call has the same bound \(c(n)\), we can write:

\[
T(n)=O(q\cdot c(n)).
\]

If structure size changes across calls, actual costs must be summed:

\[
T=\sum_{i=1}^{q}c(n_i).
\]

For example, a loop calls **removeAt(0)** on an array of \(n\) elements. Size decreases after each call, so total cost is:

\[
(n-1)+(n-2)+\cdots+1
=\Theta(n^2).
\]

One cannot mechanically multiply the initial \(O(n)\) cost by \(n\) if a more exact sum is desired; however, multiplying \(n\cdot O(n)\) still yields the \(O(n^2)\) upper bound.

If each call processes a different piece of data, state clearly the total size traversed or copied. For instance, concatenating strings of lengths \(l_1,l_2,\ldots,l_q\) can take total time proportional to total intermediate size, not just concatenation count.

## 4. Dynamic arrays: access, append, insert, and delete

A dynamic array stores elements contiguously and has two quantities:

- **size:** number of elements currently present.
- **capacity:** number of allocated slots.

Operations on the same structure have different costs:

| Operation | Hidden work | Typical cost |
|---|---|---:|
| Access a[i] | Compute address and read slot | \(O(1)\) |
| Assign a[i] = x | Write one slot | \(O(1)\) |
| Search contains(x) | Compare sequentially | \(O(n)\) |
| Append at back | Write empty slot; occasionally expand | \(O(1)\) amortized |
| Insert at position i | Shift trailing elements | \(O(n)\) |
| Delete at position i | Shift trailing elements forward | \(O(n)\) |
| Copy whole array | Read and write every element | \(O(n)\) |
| Sort | Compare and move elements | Usually \(O(n\log n)\) |

### Inserting into the middle of an array

Suppose an array has \(n\) elements and inserts \(x\) at position \(i\). Elements from \(i\) to \(n-1\) must shift right by one slot to make room.

The number of shifted elements is:

\[
n-i.
\]

Therefore:

\[
T(n,i)=\Theta(n-i+1)=O(n).
\]

Inserting at the back when capacity remains needs no element shifting, so it costs \(O(1)\). Inserting at the front must shift nearly the entire array, so it costs \(\Theta(n)\).

### Deleting from an array

When deleting the element at position \(i\), trailing elements must shift left:

\[
n-i-1
\]

elements need to move. Back deletion usually just decrements size, whereas front or middle deletion has linear cost.

Therefore, two operations **removeLast()** and **removeAt(0)** cannot be treated as equivalent merely because both have a short function name.

## 5. Appending at the back of a dynamic array and amortized cost

A dynamic array usually grows capacity geometrically when full. If initial capacity is 1 and doubles whenever full, the capacity sequence is:

\[
1,2,4,8,\ldots,2^k.
\]

An append when space remains writes only one element, costing \(O(1)\). An append when full may have to:

1. Allocate a new array.
2. Copy the \(n\) old elements.
3. Write the new element.
4. Switch the reference from the old region to the new region.

The cost of that append is \(O(n)\).

However, across \(n\) appends, the total number of copied elements is bounded by a geometric series:

\[
1+2+4+\cdots+2^{k-1}=2^k-1=O(n).
\]

Adding \(n\) element writes, total cost is \(O(n)\). Therefore, the amortized cost of each back append is:

\[
O(n)/n=O(1).
\]

This does not mean every append call is \(O(1)\) worst-case. It means the total cost of a sequence of append operations is amortized to \(O(1)\) per operation.

### Is calling reserve free?

A call such as **reserve(m)** may request allocating memory large enough for \(m\) elements. If data must be moved to a new region, that operation can cost \(O(n)\). After reserve succeeds, subsequent appends can avoid expanding until capacity is exhausted.

Reserve shifts when allocation and copying costs are paid; it does not make those costs vanish.

## 6. Linked lists: deleting a known node versus finding the node to delete

A singly linked list consists of nodes connected by next pointers. A doubly linked list also has prev pointers.

If a reference to the node to detach from a doubly linked list is already available, updating the two adjacent links takes a constant number of operations:

~~~text
remove(node):
    node.prev.next = node.next
    node.next.prev = node.prev
~~~

Ignoring head/tail handling and memory reclamation, the link-updating part is \(O(1)\).

Yet the API **remove(value)** usually must find the node containing the value first:

~~~text
remove(value):
    node = find(value)
    if node exists:
        unlink(node)
~~~

**find** can traverse up to \(n\) nodes, so total time is \(O(n)+O(1)=O(n)\).

This is an important example of hidden cost: deleting a known node can be \(O(1)\), yet finding and deleting by value is usually \(O(n)\).

### Iterators and known positions

An API taking an iterator or pointer to a node can avoid the search step. However, check:

- Is the iterator valid and belonging to the right container?
- Does deletion invalidate other iterators?
- Does the structure need to update extra metadata or size?
- Must the predecessor be found in a singly linked list?

Do not transfer the \(O(1)\) bound of an unlink operation onto an API that searches and deletes by value if the contract does not guarantee the position is already known.

## 7. Hash tables: constant expectation is not an absolute guarantee

A hash table maps keys into buckets via a hash function. When hash distribution is good and load factor is controlled, search, insert, and delete operations usually take expected \(O(1)\) time.

However, if many keys land in the same bucket, operations may have to check many elements. In the worst case, search can be \(O(n)\).

| Operation on hash table | Typical expected cost | Typical worst-case |
|---|---|---:|
| find(key) | \(O(1)\) | \(O(n)\) |
| insert(key, value) | \(O(1)\) amortized/expected | \(O(n)\) |
| erase(key) | \(O(1)\) expected | \(O(n)\) |
| rehash() | Proportional to element count | \(O(n)\) or higher depending on model |

Two sources of guarantees must be distinguished:

- **Expected time:** based on assumptions about key distribution, hash function, or randomization.
- **Amortized time:** average over an operation sequence, thanks to costly restructurings occurring infrequently.

A hash table can have expected and amortized \(O(1)\) insertion when including resizing, yet still have a single isolated \(O(n)\) insertion due to rehashing or collisions.

### Cost of hashing and key comparison

If keys are strings of length \(k\), computing the hash can cost \(O(k)\), and comparing two keys when many characters must be examined can also cost \(O(k)\).

Therefore, saying **map.find(key)** is \(O(1)\) is only reasonable when hashing and equality costs are treated as constant or key length is bounded. When measured in key length, cost can be expected \(O(k)\), plus bucket handling work.

## 8. Balanced search trees and ordered containers

Structures like red-black or AVL trees maintain \(O(\log n)\) height. Thus finding, inserting, and deleting a key usually require traversing \(O(\log n)\) nodes and cost \(O(\log n)\).

| Operation | Balanced search tree |
|---|---:|
| find(key) | \(O(\log n)\) |
| insert(key, value) | \(O(\log n)\) |
| erase(key) | \(O(\log n)\) |
| minimum() or maximum() | \(O(\log n)\), or \(O(1)\) if extremum pointer is stored |
| Full tree traversal | \(O(n)\) |

Ordered structures typically support range queries, predecessor, successor, or ascending key traversal. These capabilities are valuable yet come with different costs than hash tables.

If the comparator performs a complex comparison, each step's cost is no longer constant. For example, comparing two strings may require reading many characters. Then cost can be described as \(O(k\log n)\) if each comparison costs \(O(k)\) under a maximum key length \(k\) model.

## 9. Heaps and priority queues

A binary heap is usually implemented with an array. The largest or smallest element sits at the root depending on heap type.

Operations:

- **peek()** reads the root, costing \(O(1)\).
- **push(x)** inserts an element and sifts up along parent-child relations, costing \(O(\log n)\).
- **pop()** removes the root, moves the last element up, and sifts down, costing \(O(\log n)\).
- **buildHeap(array)** can build a heap from \(n\) elements in \(O(n)\).

One should not conclude building a heap is \(O(n\log n)\) merely because inserting each element costs \(O(\log n)\). Bottom-up heap construction can be faster than inserting elements one by one.

### Inserting one by one versus building a heap

If inserting \(n\) elements individually:

\[
T(n)=\sum_{i=1}^{n}O(\log i)=O(n\log n).
\]

If using bottom-up build-heap, total sift-down steps across levels form a geometric sum and have an \(O(n)\) bound.

Thus, two APIs that both produce a heap can have different complexities depending on how they are used.

## 10. Sorting: one call can process the entire dataset

The **sort()** API is usually not \(O(1)\). For general comparison sorting algorithms, the typical time bound is \(O(n\log n)\), yet the exact bound depends on the algorithm, input data, stability requirement, and library contract.

Points to check:

- Does the algorithm guarantee worst-case \(O(n\log n)\)?
- Can it exploit nearly sorted data?
- Is it stable?
- Does it sort in place or need \(O(n)\) auxiliary memory?
- Is the comparator constant time or dependent on object length?
- Does the API copy data before sorting?

For example, if a comparator compares two records by reading a string of length \(k\), the \(O(n\log n)\) comparisons can produce \(O(kn\log n)\) cost when each comparison must read \(O(k)\) characters.

### Repeated sorting inside a loop

The following snippet can cost much more than one sort:

~~~text
for each query:
    data.sort()
    answer query
~~~

If there are \(q\) queries and each sorts \(n\) elements, sorting cost is:

\[
O(qn\log n).
\]

If data does not change between queries, one can sort once and reuse. Analysis must examine both data lifecycle and how many times the API call is executed.

## 11. Strings: concatenation, slicing, formatting, and searching

Immutable strings usually create a new object upon concatenation. If each concatenation must copy the entire old content and the new part, cost depends on total intermediate length.

Suppose we append \(n\) characters sequentially to a string:

~~~text
s = ""
for ch in characters:
    s = s + ch
~~~

At the \(i\)-th concatenation, \(i\) characters may have to be copied. Total work is:

\[
1+2+\cdots+n=\Theta(n^2).
\]

If using a string builder or dynamic buffer and converting to a string once, total work is usually proportional to total output length, i.e., \(O(n)\) or \(O(B)\) for \(B\) encoded character bytes.

### Heterogeneous string operations

| Operation | Typical cost | What to check |
|---|---|---|
| Get character by index | \(O(1)\) with random-access representation | Does encoding use fixed bytes or variable-length characters? |
| Compute length | \(O(1)\) if stored | Must code points or graphemes be counted? |
| Copy string | \(O(k)\) | \(k\) is the number of bytes or character units copied |
| Concatenate new string | \(O(k_1+k_2)\) | May allocate and copy both parts |
| Substring search | Depends on algorithm | Usually must read at least relevant data |
| Transcoding | \(O(B)\) | Must read and write input/output bytes |
| Text formatting | Depends on result size | May convert numbers, allocate, and copy |

One must not claim every language has the same substring, length, or concatenation cost. Some runtimes store strings with length; some APIs create copies; some APIs return views or slices referencing old data. Read the exact contract of the environment in use.

## 12. Copying objects, passing parameters, and returning results

A function call can copy data even when the function body is very short.

For example:

~~~text
process(collection):
    inspect(collection)
~~~

If parameters are passed by value and collection is a large container, the call may copy \(n\) elements, costing \(O(n)\) time and \(O(n)\) auxiliary memory. If passed by reference or view, parameter-passing cost can be \(O(1)\), yet the function may still traverse data inside.

Distinguish:

- **Shallow copy:** copies the reference structure, possibly \(O(n)\) to copy references.
- **Deep copy:** copies child objects as well, cost depending on total size of the object graph.
- **Move or ownership transfer:** can avoid copying payload, yet still needs metadata updates.
- **View or slice:** usually creates an object describing a data region in \(O(1)\) cost, yet underlying data must stay alive and not be modified in ways that invalidate the view.

Names like clone, copy, toList, toArray, or parameter passing do not reveal the full cost. Identify how many elements or bytes are copied.

## 13. Iterators and data-processing pipelines

An iterator usually provides an operation to fetch the next element. Yet cost depends on iterator type:

- An array iterator can increment an index in \(O(1)\).
- A linked-list iterator steps to the next node in \(O(1)\).
- A tree iterator may have to use an internal stack or walk ancestor pointers.
- An iterator reading a file or network stream can trigger I/O.

Even when **next()** is \(O(1)\), traversing all \(n\) elements remains \(O(n)\):

~~~text
for item in collection:
    process(item)
~~~

If process(item) is \(O(g(n))\), the total can be \(O(ng(n))\).

### Lazy pipelines and multiple passes

A pipeline like filter then map may not create an intermediate list; it processes each element as consumed. That saves memory, yet does not turn the whole pipeline into \(O(1)\).

If two independent pipelines both traverse the whole dataset, total work can still be \(O(n)+O(n)=O(n)\), though the work factor increases. If pipelines are nested or each element triggers another linear search, total can become \(O(n^2)\).

Also check whether an iterable can be traversed multiple times or is a single-pass stream. Calling **count()** and then calling **sum()** on a data source may cause the source to be read twice or fail to re-read.

## 14. Utility functions that usually have linear cost

Some short-named APIs typically perform work over the entire dataset:

- **copy()** or **clone()** of a container: usually \(O(n)\).
- **toArray()** or **toList()**: usually \(O(n)\) to create a new container.
- In-place **reverse()**: usually \(O(n)\) swaps.
- **containsAll(other):** may loop over every element of other and search in the current container.
- **removeAll(other):** may combine traversal, lookup, and shifting.
- **equals(other):** may compare up to \(n\) elements, or stop early upon encountering a difference.
- **hashCode()** of a container: may traverse every element if the hash is not cached.
- **toString()** or formatting: usually proportional to total output characters.

### Example: containsAll

Suppose A and B are two unsorted arrays with \(n\) and \(m\) elements respectively. A naive implementation may do:

~~~text
containsAll(A, B):
    for x in B:
        if not A.contains(x):
            return false
    return true
~~~

Each A.contains(x) costs \(O(n)\). In the case where every element of B is found, total time is:

\[
O(mn).
\]

If converting A into a hash table first, expected cost can be \(O(n+m)\), plus table-building cost. Yet that consumes \(O(n)\) extra memory and depends on hashing assumptions.

## 15. Cost depending on comparator, hash, and element size

Many complexity tables assume basic operations like comparing two keys or computing a hash cost \(O(1)\). This assumption fits fixed machine-word integers, yet may not fit long strings or arbitrary-precision integers.

If each comparison costs \(C_{\mathrm{cmp}}\) and an algorithm performs \(r\) comparisons, total cost is:

\[
T=O(rC_{\mathrm{cmp}}).
\]

Similarly, if hashing a key costs \(C_{\mathrm{hash}}\), hash table lookup has expected cost proportional to \(C_{\mathrm{hash}}\), plus bucket-handling work.

For example:

- Comparing two 32-bit integers is usually modeled as \(O(1)\).
- Comparing two strings of up to \(k\) characters can cost \(O(k)\).
- Hashing a string may have to read all \(k\) characters, i.e., \(O(k)\), unless the hash is cached.
- Comparing large integers has cost depending on limb count or bit count.

When input data types have variable size, state both \(n\) and \(k\), rather than folding all costs into one variable.

## 16. Nesting API calls: multiplying costs

A linear call placed inside a linear loop usually produces a quadratic algorithm.

~~~text
for x in items:
    if items.contains(targetFor(x)):
        count = count + 1
~~~

If items has \(n\) elements and contains is linear search, the outer loop runs \(n\) times, each possibly scanning \(n\) elements:

\[
T(n)=n\cdot O(n)=O(n^2).
\]

If switching the structure to a hash table and lookup cost is expected \(O(1)\), total can drop to expected \(O(n)\), not counting table-building cost if the table must be created beforehand.

Another pattern:

~~~text
for i = 0 .. n - 1:
    items.removeAt(0)
~~~

Each front deletion shifts remaining elements. Total shifted elements are:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

A single API call line can sit inside a loop; complexity must account for both levels.

## 17. Data mutated between calls

Not every call processes a fixed size. For example, a loop repeatedly removes elements from a container:

~~~text
while not items.isEmpty():
    items.removeLast()
~~~

If removeLast() is \(O(1)\), total time to delete \(n\) elements is \(O(n)\).

If replaced with removeAt(0) on an array, total time is \(O(n^2)\).

Conversely, if each insertion grows container size, later calls may cost more than earlier calls when expansion occurs. That is why one must model \(n_i\), the size at the \(i\)-th call, rather than assuming every call has the same cost.

An API can change capacity, order, iterators, or reference validity. These changes affect both correctness and performance of subsequent operations.

## 18. I/O cost: one read call is not just one operation

Functions like read, write, readLine, serialize, or send may appear only once in code, yet the amount of data to process can be large.

If reading \(B\) bytes, a simple model can count data transfer cost as \(O(B)\). Under a block I/O model, if each block holds \(M\) bytes and block transfer has significant cost, I/O count can be roughly:

\[
O\left(\left\lceil\frac{B}{M}\right\rceil\right).
\]

A read call can:

- Merely fetch data already in a buffer.
- Trigger a read from device or network.
- Decode bytes into characters.
- Parse syntax and allocate objects.
- Allocate a larger buffer as data grows.

Therefore, distinguish system call counts from total bytes, block counts, and data parsing cost. For algorithms processing large files, I/O cost can dominate CPU time.

## 19. Auxiliary memory and temporary copies

An operation can have acceptable time yet consume substantial memory.

For example:

- **toArray()** creates a new array holding \(n\) elements: \(O(n)\) auxiliary memory.
- **sort()** may need an \(O(n)\) auxiliary region, depending on the algorithm.
- **split()** creates multiple strings or views; auxiliary memory depends on total size of parts.
- **map()** creates a result container of \(n\) elements: \(O(n)\) memory.
- **filter()** creates a new container of at most \(n\) elements: \(O(n)\) memory.
- **join()** creates an output string of total length \(B\): \(O(B)\) memory.

If an API returns a view, view structure memory can be \(O(1)\), yet underlying data still occupies memory and must stay alive throughout the view's lifetime.

When evaluating a call, record both time and auxiliary memory:

| API | Typical time | Typical auxiliary memory |
|---|---|---:|
| Array element access | \(O(1)\) | \(O(1)\) |
| Container copy | \(O(n)\) | \(O(n)\) |
| In-place sort | Usually \(O(n\log n)\) | Algorithm dependent |
| Create filtered list | \(O(n)\) | \(O(n)\) |
| Create view on contiguous region | \(O(1)\) | \(O(1)\) metadata |
| Concatenate strings into new result | \(O(B)\) for total output bytes in efficient builder | \(O(B)\) |

## 20. Worst-case, average-case, expected, and amortized

When documentation states an operation takes \(O(1)\) time, ask which kind of bound that is.

- **Worst-case:** limit for the most unfavorable input case in the model.
- **Average-case:** average over a specified input distribution.
- **Expected:** expectation over randomization or assumed distributions of the algorithm and data.
- **Amortized:** average bound over an operation sequence, without needing probabilistic assumptions.

For example:

| Operation | Common bound | Bound type to note |
|---|---|---|
| Dynamic array back append | \(O(1)\) | Amortized; one grow is \(O(n)\) |
| Hash table lookup | \(O(1)\) | Expected; worst-case can be \(O(n)\) |
| Balanced tree search | \(O(\log n)\) | Worst-case if tree maintains balance |
| Array linear search | \(O(n)\) | Worst-case; can stop early |
| Sort | Algorithm dependent | Read worst-case and average-case guarantees |

Do not convert “expected \(O(1)\)” into “worst-case \(O(1)\)” when interpreting. Also do not call amortized cost a probabilistic average: the two concepts rest on different arguments.

## 21. Reading library documentation to uncover hidden costs

When using an API, look for the following information in the documentation:

1. Data structure used or behavioral guarantees.
2. Complexity guarantees for each operation.
3. Conditions that invalidate iterators or references.
4. Whether the API creates a copy or returns a view.
5. Whether memory is allocated or expanded.
6. Whether comparator, hash, equality, or callback costs are counted separately.
7. Whether the bound is worst-case, average, expected, or amortized.
8. Whether the API depends on data size or current container state.

If documentation only states semantics without complexity, inspect the implementation or use an appropriate data-structure model. Do not assume one concrete implementation is a guarantee across all library versions.

### Examples of contracts to distinguish

- An API **remove(iterator)** can delete an already-located element without searching.
- An API **remove(value)** may have to search for the value first.
- An API **reserve(capacity)** may allocate and move data.
- An API **clear()** may destroy \(n\) objects while retaining capacity.
- An API **size()** may return a stored counter, or have to traverse if the structure does not store size.

Function names cannot substitute for complexity contracts.

## 22. Empirical measurement to detect hidden costs

Asymptotic analysis helps predict trends as \(n\) grows. Empirical measurement helps uncover differences between implementations and real-world costs.

A useful measurement should:

- Use multiple input sizes, such as \(n,2n,4n,8n\).
- Separate data initialization time from operation time if the goal is solely measuring the API.
- Measure full operation sequences, not only a single favorable call.
- Run sufficiently many times and use appropriate statistics such as median or percentiles.
- Keep the same data types, key distribution, and cache conditions when comparing.
- Measure peak memory and allocation counts if possible.
- Avoid letting the compiler optimize away unused work.
- Record exact library version, runtime, hardware, and configuration.

If runtime roughly doubles when input size doubles, the operation may be near linear. If it roughly quadruples, there may be a quadratic component. This is an empirical signal, not a complexity proof.

In particular, a hash table can run fast on test data yet much slower under poor hash distributions. A dynamic array can show a sudden runtime spike right when capacity fills. Measure long enough operation sequences to observe amortized behavior as well.

## 23. Procedure for analyzing a code snippet using libraries

When reading a snippet, perform these steps:

1. **List API calls:** find all container, string, search, sort, copy, and I/O operations.
2. **Identify data structures:** array, vector, list, hash map, tree map, heap, string builder, or stream.
3. **Record size parameters:** \(n\), \(m\), key length \(k\), total bytes \(B\), capacity, or block count.
4. **Look up each API's bound:** worst-case, average, expected, or amortized.
5. **Account for internal costs:** searching, shifting, comparison, hashing, copying, allocation, and deallocation.
6. **Check call placement:** outside loops, inside a loop, or inside nested loops.
7. **Sum over changing sizes:** does the container grow or shrink after each call?
8. **Account for auxiliary memory:** copies, buffers, iterators, temporary objects, and expansion regions.
9. **Account for I/O:** total bytes, blocks, read/write counts, and parsing cost.
10. **State assumptions:** structure, key distribution, object length, capacity, and API version.
11. **Verify empirically:** check growth trends across appropriate input sizes.

Results should explain which operations dominate total time, rather than merely listing function call counts.

## 24. Common mistakes

- **Counting one function call as one operation.** An API can traverse, copy, or sort the entire dataset.
- **Assigning complexity based on function name.** contains differs among arrays, trees, and hash tables.
- **Ignoring the underlying data structure.** remove on an array and a linked list have different costs.
- **Confusing iterator deletion with value deletion.** One operation may already know the position; the other needs searching.
- **Calling expected \(O(1)\) worst-case \(O(1)\).** Hash tables can encounter collisions.
- **Confusing amortized with expected.** Array expansion is analyzed over an operation sequence, not based on probability.
- **Forgetting comparator and hash costs.** Long keys or large objects make comparisons/hashes non-constant.
- **Concatenating immutable strings in a loop.** Total intermediate copying can become \(O(n^2)\).
- **Repeatedly sorting the same data.** One sort call is \(O(n\log n)\); calling it \(q\) times can become \(O(qn\log n)\).
- **Ignoring temporary copies.** toArray, clone, filter, and map can create \(O(n)\) memory.
- **Treating iterators as free.** Traversing \(n\) elements still takes \(O(n)\) steps, and data sources may trigger I/O.
- **Ignoring byte size.** Processing \(B\) bytes is not necessarily \(O(1)\) merely because there is one read call.
- **Generalizing from a single benchmark.** Measuring one size is insufficient to establish an asymptotic trend.
- **Not stating API assumptions.** Bounds can depend on capacity, data order, hash distribution, and library version.

## 25. Self-check

### Question 1

Why is contains(x) on an unsorted array usually \(O(n)\), even though it is only one call?

**Answer:** The library may have to compare x against each element until found or reaching the end of the array. The worst case requires n comparisons.

### Question 2

A loop runs n times and each iteration calls removeAt(0) on an array. What is the total time?

**Answer:** \(\Theta(n^2)\), because the number of elements that must shift decreases from n-1 down to 0.

### Question 3

Why is hash table lookup usually described as expected \(O(1)\), rather than always worst-case \(O(1)\)?

**Answer:** Multiple keys can collide into the same bucket. Then the operation must check many elements and worst-case can be \(O(n)\). The constant bound relies on assumptions about hash distribution and load factor management.

### Question 4

Appending character by character to an immutable string in a loop can create what cost?

**Answer:** If each concatenation copies the entire old string, total copied characters are \(1+2+\cdots+n=\Theta(n^2)\). Using a builder or buffer can reduce total work to linear in output length.

### Question 5

Distinguish amortized \(O(1)\) cost of append on a dynamic array from expected \(O(1)\) cost of find on a hash table.

**Answer:** Amortized \(O(1)\) of append is proven over an operation sequence thanks to sparse expansions and linear total copied elements. Expected \(O(1)\) of find relies on assumptions about key distribution or hash function; an unfavorable input can still cause search time to rise to \(O(n)\).

## Conclusion

A single API call does not directly reveal the amount of work a library executes. To analyze accurately, one must know the underlying data structure, data size and state, how many elements must be searched or moved, comparison and hashing costs, allocation, copying, and I/O. One must also distinguish worst-case, expected, and amortized; they describe different kinds of guarantees. When an API sits inside a loop, sum the cost of all calls across changing sizes. Reading library contracts and constructing a clear cost model helps avoid underestimating complexity just because source code has few lines or few function calls.
