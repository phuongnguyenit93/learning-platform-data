# Analyzing an algorithm with hidden library, copying, and allocation costs

When analyzing an algorithm implemented using libraries, costs do not reside solely in the loops visible to the author. An API call can traverse an entire data structure, copy a memory region, convert types, create temporary objects, resize a container, or invoke a comparator repeatedly. These operations can alter both running time and peak memory.

To evaluate properly, view the algorithm as a sequence of operations across multiple layers: application code, library APIs, data structures, runtime, and allocator. Each layer can add fixed costs or data-size-dependent costs. Analysis must identify the actual size processed at each call, the API's ownership and copying semantics, temporary object lifetimes, and the complexity guarantees published by the library.

This lesson belongs to the **Capstone Practice** chapter of the course on analyzing algorithm correctness, time, and space. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Decompose an algorithm's cost into application, library, runtime, and allocator costs.
- Read API contracts to determine whether an operation copies, creates a view, or merely passes a reference.
- Identify implicit copying caused by pass-by-value, slicing, type conversion, serialization, and string concatenation.
- Analyze container growth costs and distinguish amortized cost from single-call cost.
- Compute total cost when a library operation is called inside a loop or recursion.
- Estimate total allocation volume, peak live memory, and auxiliary space.
- Use profilers, allocation traces, and control benchmarks to verify the model.

## 1. Why can short code incur high cost?

A single line of code can conceal a loop or a large allocation. For example:

~~~text
result = sort(records)
~~~

To analyze this line, one needs to know:

- Does sort sort in place or create a copy?
- What time guarantee does the sorting algorithm have?
- Is auxiliary memory needed?
- How many times is the comparator invoked?
- Does one comparison cost constant time or depend on key length?
- Is data converted or normalized before comparing?

Similarly, a call:

~~~text
part = data[left:right]
process(part)
~~~

may pass a lightweight view or create a copy of the entire slice. Both approaches can yield the same logical result while having different time and memory costs.

Line count, operator count, or function-call count are not reliable measures of complexity. One must trace the actual work each operation performs.

## 2. Multi-layer cost model

A run can be analyzed by dividing costs into groups:

\[
T(n)=T_{\mathrm{app}}(n)
+T_{\mathrm{library}}(n)
+T_{\mathrm{runtime}}(n)
+T_{\mathrm{memory}}(n)
+T_{\mathrm{I/O}}(n)
\]

Where:

- \(T_{\mathrm{app}}\): loops, branches, arithmetic, and orchestration executed by application code.
- \(T_{\mathrm{library}}\): traversal, comparison, copying, or transformation executed by libraries.
- \(T_{\mathrm{runtime}}\): dispatch, boxing, object management, garbage collection, or other runtime mechanisms.
- \(T_{\mathrm{memory}}\): allocation, deallocation, initialization, data movement, and cache effects.
- \(T_{\mathrm{I/O}}\): reading, writing, serialization, and data transfer.

This is a taxonomy for modeling. In real programs, some costs overlap; for instance, the CPU may compute while an I/O device operates. When measuring wall time, independent components cannot always simply be summed directly.

An API can have small fixed cost yet large data-dependent cost:

\[
T_{\mathrm{call}}(m)=c_0+c_1m
\]

where \(m\) is the number of elements or bytes processed by the API. If the API is called \(n\) times with \(m=\Theta(n)\), total cost can be \(\Theta(n^2)\), even though each individual call looks like one line.

## 3. Reading API contracts before analyzing

API documentation and library contracts must answer these questions:

1. Is the input received by reference, by value, or via a handle?
2. Does the function create a copy or only hold a reference?
3. Is the result new data, a view, or an iterator?
4. Does the function mutate its input?
5. Can it reallocate or resize containers?
6. Is the guaranteed complexity worst-case, expected, or amortized?
7. Are there conditions that cause the algorithm to switch branches or implementations?
8. Can the function invoke callbacks, comparators, or user-defined conversions?

Do not infer semantics from function names alone. Names like **subarray**, **slice**, **copy**, **span**, **view**, or **toList** can mean different things across libraries. Read documentation for the exact version and data type in use.

### 3.1. View vs. copy

A view represents an existing region or slice of data without necessarily duplicating the payload. Creating a view usually has constant cost or depends on dimensions/metadata, yet accessing through a view may still incur bounds-check or address-calculation overhead.

A copy allocates new storage and duplicates elements. If the slice has \(m\) elements, cost is typically at least:

\[
T_{\mathrm{copy}}(m)=\Theta(m)
\]

for fixed-size elements. New memory is also \(\Theta(m)\), excluding allocator overhead.

A view can retain a reference to an object larger than needed. For instance, a small view pointing into a huge array can keep the entire original array alive. Thus views reduce copying but do not always reduce peak live memory.

## 4. Parameter passing and copy semantics

Parameter-passing mechanics depend on the language and data type:

- **Pass by reference:** the function receives access to the existing object; does not necessarily copy the payload.
- **Pass by value:** the parameter value is created separately. If the value is a data-owning container, this can copy many elements.
- **Ownership transfer or move:** can transfer a handle/buffer without copying payload, though cost depends on type and contract.
- **Clone/deep copy:** creates a shallow or deep copy as defined by the API.

One cannot infer cost solely from the phrase “pass by value.” For instance, in Java, an object reference is passed by value, yet the object itself is not automatically copied. In C++, passing a vector by value typically copies elements unless moved or otherwise optimized. In Python, variable assignment usually creates an extra reference, while slicing a list creates a new list holding element references.

### 4.1. Example of passing a container by value

~~~text
function summarize(items):
    total = 0
    for x in items:
        total += x
    return total

summarize(large_vector)
~~~

If the call performs a deep copy or container copy of \(n\) elements:

\[
T(n)=\Theta(n)\text{ for copy}+\Theta(n)\text{ for scan}
=\Theta(n)
\]

The time order remains linear, yet constant factors and allocation volume rise substantially. If the function is called \(n\) times on a size-\(n\) container, copying can make total cost \(\Theta(n^2)\).

### 4.2. Shallow copy vs. deep copy

Shallow copy usually creates a new container while keeping references to existing elements or sub-objects. Deep copy recursively duplicates sub-objects according to library rules.

If a container has \(n\) elements, shallow copy usually takes \(\Theta(n)\) to copy slots or references. Deep copy can cost more:

\[
T_{\mathrm{deep}}=
\Theta(\text{number of objects and total data size traversed})
\]

If the object graph has sharing or cycles, cost also depends on how the implementation tracks identity and visited references.

## 5. Slicing and copying data ranges

A slicing operation can create either a view or a copy:

~~~text
for i = 0 to n - 1:
    process(data[i:n])
~~~

Suppose each slice copies \(m=n-i\) elements:

\[
\sum_{i=0}^{n-1}(n-i)
=n+(n-1)+\cdots+1
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Even if process does only constant work per slice, the total cost of creating copies is still \(\Theta(n^2)\).

If slicing creates a view, view creation itself may be \(\Theta(n)\) across the whole loop. However, if process traverses each slice, traversal cost can still be \(\Theta(n^2)\). Both slice creation and slice consumption must be analyzed.

## 6. Type conversions and data representations

A conversion call may merely reinterpret data, or allocate new storage.

Examples:

- Converting integers to floating-point numbers.
- Converting UTF-8 strings to UTF-16 strings.
- Converting an integer array to an object list.
- Serializing a data structure to JSON.
- Transferring data between CPU and GPU.
- Converting between library types and FFI types.

If \(n\) elements must be traversed and a new representation built for each, cost is typically \(\Theta(n)\). If representation size depends on content, use total actual bytes:

\[
T_{\mathrm{convert}}=\Theta\left(\sum_{i=1}^{n}s_i\right)
\]

where \(s_i\) is the data size to read/write or convert for the \(i\)-th element.

Not every cast copies. A type cast may alter only the compile-time view; a format conversion may have to scan and rewrite all data. Inspect the specific contract and implementation.

## 7. String concatenation and immutable objects

With immutable string types, concatenation can create a new string. If each concatenation copies all prior content plus the new part, repeated concatenation:

~~~text
s = ""
for piece in pieces:
    s = s + piece
~~~

can copy a total number of characters:

\[
1+2+\cdots+n=\Theta(n^2)
\]

when each piece has constant length.

A builder or buffer can accumulate parts first and construct the final string once. When total output length is \(N\), cost can be close to:

\[
T(N)=\Theta(N)
\]

and temporary memory is typically \(\Theta(N)\) as well. Details depend on the API: builders may grow capacity exponentially, and finalizing into a string may require one more copy.

## 8. Growing containers and amortized cost

Dynamic-array containers usually track:

- size: number of elements currently stored.
- capacity: number of elements storable before resizing storage.

When adding an element and capacity is full, the container may allocate a larger buffer, move or copy old elements, and free the old buffer.

If capacity grows exponentially, e.g., multiplied by a factor \(\gamma>1\), a typical append has amortized cost \(O(1)\), even though an individual resize can cost \(\Theta(n)\).

For \(n\) appends:

\[
T_{\mathrm{append\ sequence}}(n)=\Theta(n)
\]

under the geometric growth model with constant per-element move cost.

### 8.1. Peak during resizing

Suppose the old buffer has capacity \(c\) and the new buffer has capacity \(2c\). While allocating the new buffer and moving elements, both buffers can coexist:

\[
M_{\mathrm{temporary}}\approx c+2c=3c
\]

After freeing the old buffer, remaining storage has capacity \(2c\). Hence temporary peak can exceed the container's memory after append completes.

Exact numbers depend on the allocator, element types, in-place reallocation capability, and how the container performs move/copy. When analyzing peak, do not count only final capacity.

### 8.2. Reserve and preallocation

If approximate element count is known in advance, reserve or preallocate can reduce resizes and data movement.

Trade-offs:

- Reduces allocation events and reallocation costs.
- May hold a memory region larger than actual usage.
- If misestimated, over-reserving raises peak or wastes memory.

## 9. Iterators, generators, and materialization

An iterator or generator typically produces values lazily as consumed. It can avoid storing all intermediate results:

~~~text
values = map(transform, source)
for value in values:
    consume(value)
~~~

If map is lazy, elements are produced as requested by the loop. Auxiliary space may consist only of iterator state and the current element, aside from source and consumer memory.

Conversely, materialization turns all results into a container:

~~~text
values = list(map(transform, source))
~~~

If there are \(n\) results, the new container usually takes \(\Theta(n)\) memory and construction performs \(\Theta(n)\) work.

Lazy evaluation is not guaranteed to always be faster. It can:

- Add per-element dispatch overhead.
- Hinder vectorization or sequential memory access.
- Keep source data alive longer.
- Recompute transformations if the iterator is consumed multiple times or the pipeline is rebuilt.

Check whether the pipeline is consumed once or multiple times, and whether transformations are cached or re-evaluated.

## 10. Serialization and cross-boundary copying

When sending data over a network, writing files, or calling another process, data usually must be serialized:

1. Traverse the object structure.
2. Encode fields and types.
3. Build a buffer or byte stream.
4. Transmit or write the buffer.
5. On the receiving end, parse and reconstruct the object structure.

If total encoded size is \(S\) bytes, encoding and decoding costs are usually at least proportional to the amount of data read/written:

\[
T_{\mathrm{serialize}}=\Theta(S)
\]

In practice, buffer allocation, metadata, compression, schema checks, and I/O transfer also add cost.

If the system holds the original object, encoded buffer, and decoded object simultaneously, peak memory can approach the sum of all live representations. Zero-copy or streaming can eliminate some copies yet requires suitable lifecycle management and formats.

## 11. Callbacks, comparators, and user functions

A library API can call back into application-supplied functions. For instance, sort invokes comparator repeatedly:

~~~text
sort(items, compare)
~~~

If sort makes \(O(n\log n)\) comparisons and each compare costs \(C(n)\), total cost has the form:

\[
T(n)=O(n\log n\cdot C(n))
\]

If the comparator merely compares two fixed-size integers, \(C(n)=O(1)\). If it normalizes two strings of average length \(m\), cost can be \(O(m)\) per call unless cached.

Similarly:

- Hash maps call hash functions and equality comparators.
- Filters call predicates for each element.
- Serializers call getters or converters for each field.
- Parsers invoke callbacks for each token.

When a library specifies callback count, multiply by the callback's cost. Do not assume user-supplied functions are constant time.

## 12. Recursion and parameter copies

A recursive function can copy data at every level:

~~~text
function solve(items):
    if size(items) <= 1:
        return items
    left = copy(first_half(items))
    right = copy(second_half(items))
    return combine(solve(left), solve(right))
~~~

If each level copies a total of \(\Theta(n)\) elements across branches, the recurrence can be:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n)
\]

If halving only creates views or passes boundary indices, splitting cost may drop, yet the algorithm still has its own combine cost.

Space must be analyzed by branch lifetimes. If both halves are held while child calls execute, total live data at one level can be \(\Theta(n)\). The recursion stack adds \(\Theta(\log n)\) frames if depth is logarithmic. If each call makes copies that the caller holds until both children complete, peak can differ from passing views.

## 13. Summing costs of library calls in a loop

Suppose a loop runs \(n\) times, calling an API with input size \(m_i\) on each iteration. If the API costs:

\[
T_{\mathrm{API}}(m)=\Theta(m)
\]

then total cost is:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}m_i\right)
\]

One cannot automatically conclude \(\Theta(n^2)\) without knowing the \(m_i\).

Three examples:

### Case A: constant size

\[
m_i=\Theta(1)
\quad\Rightarrow\quad
T(n)=\Theta(n)
\]

### Case B: size growing with i

\[
m_i=i
\quad\Rightarrow\quad
T(n)=\sum_{i=1}^{n}i=\Theta(n^2)
\]

### Case C: decreasing size

\[
m_i=n-i+1
\quad\Rightarrow\quad
T(n)=\Theta(n^2)
\]

Calling a linear function \(n\) times does not by itself specify total cost; the data size of each call must be known.

## 14. Checklist table of operations that can hide costs

| Operation | Typical cost | Questions to verify |
|---|---|---|
| Pass container by value | Copy \(\Theta(n)\) | Is payload copied? |
| Slicing | Copy \(\Theta(m)\) or view \(O(1)\) | Does the result have separate storage? |
| Deep clone | Proportional to object graph size | Are sub-objects recursively traversed? |
| Format conversion | Proportional to bytes/elements | Is a new buffer allocated? |
| Repeated immutable string concat | Can be \(\Theta(n^2)\) | Is old content copied each time? |
| Dynamic array append | \(O(1)\) amortized, occasional \(\Theta(n)\) | What is the capacity growth policy? |
| Materialize iterator | Usually \(\Theta(n)\) time and space | Must the entire result be retained? |
| Serialization | Proportional to encoded size | Are there intermediate copies or compression? |
| Sort with comparator | \(O(n\log n)\) calls in common models | How much does the comparator cost? |
| Hash map | Depends on hash, equality, distribution | Is hash constant-time, are there collisions? |
| Array-splitting recursion | Depends on copy vs. view | How long do copies live? |
| CPU/GPU transfer | Proportional to transferred bytes and sync | Are there bus copies and kernel waits? |

Orders in the table are common models, not substitutes for a specific API's contract. Worst-case, expected, and amortized can differ.

## 15. Analyzing time and space separately

An operation copying \(m\) elements typically has:

\[
T_{\mathrm{copy}}(m)=\Theta(m)
\]

and creates a new region:

\[
M_{\mathrm{new}}(m)=\Theta(m)
\]

Yet one should not conclude peak memory increases by exactly \(m\) in all cases. Check:

- Is the old region still alive?
- Does the copy overwrite in place?
- Can the allocator reuse the old region?
- Do multiple copies coexist?
- Is the object retained by caches, closures, iterators, or callers?

Cumulative allocation can be summed over events:

\[
A(n)=\sum_i s_i
\]

Peak live memory is:

\[
L_{\max}(n)=\max_t\sum_{i\text{ alive at }t}s_i
\]

These two quantities differ. An algorithm can allocate \(\Theta(n^2)\) bytes in total yet hold only \(\Theta(n)\) bytes simultaneously if each buffer is freed before the next allocation.

## 16. Synthesis example: processing a list of records

Consider the pseudocode:

~~~text
function report(records):
    output = []
    for record in records:
        normalized = normalize(copy(record))
        output.append(format(normalized))
    return sort(output, compare_by_key)
~~~

Suppose there are \(n\) records, each with average payload size \(s\), and each formatted result has average size \(r\).

### 16.1. Analyzing each operation

1. Create output list: initially may allocate only metadata and small capacity.
2. Iterate records: \(n\) iterations.
3. copy(record): if deep copying the full record, total cost may be proportional to total object size.
4. normalize: may traverse and create a new string or structure.
5. format: usually creates a new representation totaling roughly \(nr\) bytes.
6. append: \(O(1)\) amortized cost per element, with occasional capacity expansions.
7. sort: comparison count typically \(O(n\log n)\); comparator may read keys or normalize strings.

If copying and normalizing each record costs \(\Theta(s)\), and formatting produces \(r\) bytes:

\[
T_{\mathrm{map}}(n)=\Theta(n(s+r))
\]

If the comparator costs \(\Theta(r)\) and sort uses \(O(n\log n)\) comparisons:

\[
T_{\mathrm{sort}}(n)=O(nr\log n)
\]

Total time under this model:

\[
T(n)=O(ns+nr+nr\log n)
=O(nr\log n+ns)
\]

If \(s,r\) are constants independent of \(n\), the result is \(O(n\log n)\). If record or string sizes grow with \(n\), keep those parameters in the expression.

### 16.2. Peak memory analysis

While the loop runs, the following may coexist:

- Input records list.
- The copy and normalized version of the current record.
- Formatted strings inside output.
- Sort's auxiliary buffer.

If output holds all \(n\) strings, that portion is \(\Theta(nr)\). If sort needs an auxiliary buffer linear in element count or total bytes, peak can rise by a similar order. If the deep copy lives only for one iteration, it may add only \(\Theta(s)\) at a time; if copies are retained in output or a cache, total live memory can be larger.

Thus, trace object lifetimes or capture heap snapshots to determine which regions overlap, rather than summing all allocation volume into peak.

## 17. Reading library docs and distinguishing guarantee types

Library documentation may describe:

- **Worst-case:** bound holding for all valid inputs.
- **Expected:** expected bound under probability or distribution assumptions.
- **Amortized:** average bound over a sequence of operations, not necessarily cheap per individual operation.
- **Implementation-specific:** cost depending on version or implementation, not a general API guarantee.

For example, dynamic array append may be \(O(1)\) amortized while a capacity-expanding append costs \(O(n)\). A hash table can have near-\(O(1)\) average operations under suitable hash-distribution assumptions, while worst-case can be much larger.

Do not turn an expected guarantee into a worst-case guarantee, or turn an amortized result into a per-operation bound.

## 18. Checking whether a library makes copies

Multiple approaches can be combined:

1. Read API docs and sections describing ownership/view/copy.
2. Inspect type signatures and return contracts.
3. Inspect library source code if permitted and available.
4. Use an allocation profiler to locate allocation call stacks.
5. Compare allocation count/bytes as input size varies.
6. Craft inputs where predicted copied byte counts differ starkly.
7. Measure peak live memory to confirm whether regions overlap.

Do not conclude “no copy” merely because benchmark time is small. Copies can be optimized, data may sit in cache, or test sizes may be too small to reveal differences.

### 18.1. Distinguishing copy from view experimentally

Suppose an API takes a slice of length \(m\):

- If it copies, allocation volume may grow roughly linearly with \(m\).
- If it creates a view, allocation volume may stay nearly constant in \(m\), consisting only of metadata.

One can measure multiple \(m\) values, use a profiler, and compare trends. However, verify whether the API performs lazy materialization; a view might allocate data only upon consumption.

## 19. Tools and measurement methods

Useful tools:

- **CPU profiler:** identifies library functions and callbacks consuming CPU.
- **Allocation profiler:** records allocation counts, total bytes, and call stacks.
- **Heap profiler:** tracks live objects, retained size, and retaining reference paths.
- **Runtime trace:** observes GC, JIT, thread scheduling, and runtime events.
- **I/O profiler:** measures bytes, read/write counts, and wait time.
- **Benchmark harness:** controls inputs, warm-up, iteration counts, and statistics.

Each tool has its own overhead and metric definitions. When comparing two versions, use the same tool, configuration, and measurement scope.

## 20. Designing benchmarks to uncover hidden costs

A useful benchmark should:

1. Identify the suspected operation: copy, conversion, allocation, sort, serialization, or growth.
2. Generate inputs with known sizes and distributions.
3. Keep compiler, runtime, hardware, and configuration fixed.
4. Measure a baseline without calling the suspected API if possible.
5. Measure the version with the API and record both time and allocation bytes.
6. Scale input sizes systematically.
7. Repeat sufficiently many times and randomize execution order.
8. Use a profiler to locate allocating call stacks.
9. Compare cumulative allocation with peak live memory.
10. Cross-check measured trends against model predictions.

For example, to test whether slicing copies:

- Run a version creating slices and discarding them.
- Run an equivalent view-creating version if supported by the API.
- Vary slice length \(m\).
- Measure allocation volume and time.
- Verify the result is not eliminated by the compiler or runtime.

If the copy version has allocation growing linearly in \(m\) while the view stays roughly flat, the data aligns with the hypothesis. Further check whether consuming the view triggers deferred copying.

## 21. Workflow for analyzing a library-backed algorithm

Proceed in order:

1. Rewrite the processing flow in logical steps, not relying on line counts.
2. Identify the size of data entering each API.
3. Read API contracts to distinguish copy, view, move, lazy, and eager.
4. Record the complexity of each library operation along with its guarantee type.
5. Analyze application-provided callbacks, comparators, hashes, and conversions.
6. Compute total cost from call counts and per-call sizes.
7. Analyze container growth, temporary buffers, and serialization.
8. Map region lifetimes to determine peak live memory.
9. Separate cumulative allocation volume from peak live memory.
10. Incorporate I/O, cache, and communication costs when relevant.
11. Use a profiler to verify high-impact assumptions.
12. Rewrite the time and space model with explicit parameters.

A cost table helps avoid omissions:

| Step | Call count | Size per call | Time cost | New memory |
|---|---|---|---|---|
| Copy record | \(n\) | \(s\) | \(\Theta(ns)\) total | Possibly \(\Theta(s)\) live at once |
| Normalize | \(n\) | \(s\) | Proportional to bytes scanned | Depends on new string vs. in-place edit |
| Format | \(n\) | \(r\) | \(\Theta(nr)\) | Output \(\Theta(nr)\) |
| Append | \(n\) | 1 element | \(O(n)\) amortized total | Capacity can exceed size |
| Sort | 1 | \(n\) elements | Per sort contract and comparator | Possible auxiliary buffer |

Table cells are templates to be verified against the actual API and data types.

## 22. Common mistakes

- **Counting application loops while ignoring loops inside libraries.** An API call may traverse the entire dataset.
- **Assuming all parameters are passed by reference.** Some types or APIs perform deep copies.
- **Treating slicing as always a view.** Many structures allocate a new container for the slice.
- **Treating shallow copy and deep copy as having the same cost.** Deep copy may traverse an entire object graph.
- **Ignoring comparators and callbacks.** Their cost multiplies by the library's call count.
- **Confusing \(O(1)\) amortized with \(O(1)\) worst-case per operation.** A capacity expansion can still take linear time.
- **Assuming iterators always save memory.** Materialization or repeated consumption can create extra data.
- **Ignoring format conversions.** UTF conversion, JSON, boxing, or FFI can traverse and allocate the entire dataset.
- **Measuring only cumulative allocation.** This metric does not reveal peak live memory.
- **Summing all allocations to estimate peak.** Regions may have non-overlapping lifetimes.
- **Ignoring temporary copies during reallocation.** Old and new buffers can coexist while moving elements.
- **Inferring zero copies from a fast benchmark.** Check with a profiler and API semantics.
- **Treating expected guarantees as worst-case.** Record the exact bound type from library docs.
- **Ignoring actual data size.** A comparator processing long strings costs differently from an integer comparator.

## 23. Practice exercises

**Exercise 1.** A linear function traverses a container of \(n\) elements. If each function call copies the container and an outer loop calls the function \(n\) times, what order is the total time from copying and scanning?

**Answer hint:** Each copy and scan costs \(\Theta(n)\). There are \(n\) calls, so:

\[
T(n)=n\cdot\Theta(n)=\Theta(n^2)
\]

**Exercise 2.** A loop creates slices of lengths \(n,n-1,\ldots,1\) successively. If each slice copies the full range, what is the asymptotic order of the total elements copied?

**Answer hint:**

\[
n+(n-1)+\cdots+1
=\frac{n(n+1)}2
=\Theta(n^2)
\]

**Exercise 3.** A dynamic array has capacity \(c\); when full, it allocates a new array of capacity \(2c\) and moves elements. During the move, what is the estimated combined capacity of both coexisting regions?

**Answer hint:** The old region has \(c\) and the new region has \(2c\), so temporary total capacity is roughly \(3c\), excluding metadata and allocator overhead. After freeing the old region, the container retains capacity \(2c\).

**Exercise 4.** A sort function makes \(O(n\log n)\) comparisons. The comparator normalizes two strings of length \(m\) on every call without caching. State the time bound from comparisons and normalization in a simple model.

**Answer hint:** Each comparison can cost \(\Theta(m)\), so total cost is:

\[
O(n\log n\cdot m)
\]

If \(m\) is constant, the bound becomes \(O(n\log n)\). If \(m\) grows with \(n\), retain \(m\) in the expression.

## Conclusion

Analyzing a library-backed algorithm requires accounting for hidden work inside APIs. Copying, slicing, conversions, string concatenation, materialization, serialization, comparators, and container growth can all introduce data-size-dependent costs. API contracts specify whether an operation yields a copy, view, or iterator and whether guarantees are worst-case, expected, or amortized. For accurate time analysis, multiply per-call cost by call count and actual data size; for accurate memory analysis, separate cumulative allocation volume from peak live memory and examine temporary buffer lifetimes. Profilers and benchmarks help test assumptions, while asymptotic conclusions must rest on the model and analysis of both the algorithm and its library operations.
