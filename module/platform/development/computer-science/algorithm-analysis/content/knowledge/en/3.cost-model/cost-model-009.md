# Library call costs depending on data and implementation

## Learning objectives

After this lesson, you can:

- Explain why a library function call does not automatically have constant cost.
- Determine the data size that a library function must process.
- Read and interpret complexity guarantees in API documentation.
- Analyze the cost of common operations on arrays, linked lists, sets, maps, strings, and regular expressions.
- Compute total cost when a function is called inside a loop or nested within other calls.
- Distinguish best-case, worst-case, expected, and amortized costs of library operations.
- Assess the impact of language, runtime, library version, and memory model on analysis results.

## 1. A function call is not always a single operation

In programs, we often use built-in functions instead of implementing every operation ourselves. For example: finding an element in a list, sorting an array, concatenating strings, looking up a key in a map, reading a file, or parsing JSON data.

Source code may contain only a single line calling a function, yet that function may execute thousands or millions of operations internally. Therefore, one cannot conclude that a function call always takes constant time simply because the call syntax is short.

Compare two calls:

~~~text
x = abs(-7)
found = list.contains(target)
~~~

The absolute-value function usually performs only a fixed number of operations on a machine integer. Meanwhile, checking whether a list contains an element may have to compare many elements one by one. If the list has \(n\) elements, the worst-case cost usually grows linearly with \(n\).

What needs to be distinguished is:

- **Call overhead:** the fixed cost of transferring control, passing arguments, receiving the return value, and handling the call context.
- **Work inside the function:** the number of operations the function executes on data.
- **Overall cost:** the sum of call overhead and data-processing cost, measured in the resource model under consideration.

In many asymptotic analyses, call overhead can be absorbed into a constant. Yet data-processing cost can depend on input size and become the dominant component.

For example, if a function costs \(T_f(n)=\Theta(n)\), adding a call overhead \(c\) gives \(c+\Theta(n)=\Theta(n)\). However, if that function is called one million times, call overhead can also be noticeable in actual running time. Asymptotic analysis and performance measurement answer two related but distinct questions.

## 2. Starting with the API contract

An API (application programming interface) describes how to use a function or data structure. Good API documentation typically states:

- Data types and meanings of parameters.
- Input preconditions and return values.
- Side effects, such as mutating original data or reading/writing files.
- Exceptions or error states that may occur.
- Time and memory guarantees, if any.
- Special conditions affecting performance.

When analyzing a library function, look for answers to these questions:

1. How many elements, characters, bytes, nodes, or keys does the function process?
2. Does the function access only one location or must it traverse many elements?
3. Does the function create copies or allocate new memory?
4. Does the function invoke another function for each element?
5. Under what case is the cost guaranteed: worst-case, average, expected, or amortized?
6. Does that guarantee depend on the implementation or library version?

If documentation only describes behavior without committing to a complexity bound, we should not treat behavior observed in one version as a permanent guarantee. One can inspect the implementation source code or measure empirically to understand the version in use, while stating the scope of the conclusion clearly.

### Choosing the right size variable

Not every function depends on the same variable \(n\). Depending on the operation, the appropriate size may be:

- Number of elements in a list.
- Number of keys stored in a map.
- String length in characters or in bytes.
- Number of bytes to read from a file.
- Number of nodes in a tree or edges in a graph.
- Number of digits or bits in a large integer.
- Number of function calls and data size at each call.

For example, the cost of concatenating two strings usually depends on the total number of characters or bytes that must be copied. The cost of reading a file depends on the number of bytes read and characteristics of the storage device. The cost of multiplying large integers depends on the binary representation length of the operands.

Choosing the wrong size variable can make a complexity expression misleading even if the internal counting seems reasonable.

## 3. Costs of operations on data structures

The same conceptual operation, such as checking whether an element exists, can have different costs depending on the data structure used.

### Dynamic arrays and linked lists

With a dynamic array, elements are stored in contiguous memory. Indexed element access usually takes \(O(1)\) time, because the address is computed directly from the base address and offset.

However, checking whether a value appears in the array usually requires scanning elements one by one:

\[
T_{\mathrm{contains}}(n)=O(n).
\]

Inserting an element into the middle of an array may require shifting subsequent elements. If inserting at the front, the number of elements to shift can be \(n\), so the cost is \(O(n)\).

A linked list stores elements in linked nodes. Accessing the \(i\)-th element usually requires walking through preceding nodes, costing \(O(n)\). However, if a reference to the node is already held and insertion/deletion does not require searching for the position, updating links can take \(O(1)\).

| Operation | Dynamic array | Linked list |
|---|---:|---:|
| Access by index | \(O(1)\) | \(O(n)\) |
| Search for unordered value | \(O(n)\) | \(O(n)\) |
| Insert at front | \(O(n)\) due to shifting | \(O(1)\) if head pointer is held |
| Insert after known node | \(O(n)\) due to shifting following elements | \(O(1)\) |
| Full traversal | \(O(n)\) | \(O(n)\) |

This table describes typical structures and assumes the operation has sufficient positional information. A specific API may incur extra costs for validation, allocation, or synchronization.

### Appending to a dynamic array: amortized cost

A dynamic array usually reserves capacity greater than the current number of elements. When space remains, appending an element to the end only writes to the next slot, costing \(O(1)\).

When space runs out, the structure must allocate a larger memory region and copy old elements. Such an append can cost \(O(n)\). Therefore, it is inaccurate to say every append has worst-case time \(O(1)\).

If capacity grows by a fixed factor greater than 1, such as doubling, the total number of elements copied during the first \(m\) appends is bounded by a reversed geometric series:

\[
1+2+4+\cdots+2^k < 2^{k+1}.
\]

When the final element count is \(m\), total copying cost is \(O(m)\). Adding \(m\) element writes, total cost of \(m\) appends is \(O(m)\). Therefore, the amortized cost per append is \(O(1)\).

Three statements must be distinguished:

- The worst-case cost of an individual append can be \(O(n)\).
- The amortized cost of an append in a sequence of operations is \(O(1)\).
- The actual cost of a specific append depends on whether the array has spare capacity or had to resize.

This is an important example showing that analyzing a single operation can differ from analyzing a sequence of operations.

### Hash sets and hash maps

Sets and maps are commonly implemented using hash tables or balanced trees.

With a hash table, lookup, insertion, and deletion usually have expected or average time \(O(1)\) when the hash function distributes keys well and the load factor is controlled. Yet if many keys collide into the same region or the structure degrades, the time of one operation can grow to \(O(n)\) in simple collision-chaining implementations.

With a balanced search tree, lookup, insertion, and deletion usually have worst-case time \(O(\log n)\), because tree height is kept on a logarithmic order.

| Structure | Lookup | Insert/delete | Typical guarantee |
|---|---|---|---|
| Hash table | \(O(1)\) expected | \(O(1)\) expected | Can be \(O(n)\) in bad cases |
| Balanced tree | \(O(\log n)\) | \(O(\log n)\) | Worst-case \(O(\log n)\) |
| Unsorted array | \(O(n)\) | Append at end can be \(O(1)\) | Linear search |
| Sorted array | \(O(\log n)\) | Insertion usually \(O(n)\) | Binary search |

Having the same method name does not guarantee the same cost. A `contains` method on a hash set can have constant expectation, whereas `contains` on a list must scan linearly. One must know the actual data type of the object receiving the call.

## 4. String-processing functions usually depend on data length

Strings are an easily overlooked source of cost because processing syntax is often short. Many languages represent strings as immutable, meaning concatenation or modification produces a new string.

### String concatenation

Suppose two strings have lengths \(a\) and \(b\). If the implementation must create a new string, it usually needs to copy the contents of both strings. The cost is therefore:

\[
T_{\mathrm{concat}}(a,b)=\Theta(a+b).
\]

If concatenating many pieces by creating a new string on each loop iteration, previously built characters can be copied repeatedly.

~~~text
result = ""
for part in parts:
    result = result + part
~~~

Suppose there are \(m\) pieces, each of length \(k\). At the \(j\)-th concatenation, the old result string has length roughly \((j-1)k\), and the new piece has length \(k\). Total data copied has the form:

\[
k+2k+3k+\cdots+mk
=k\frac{m(m+1)}{2}
=\Theta(km^2).
\]

In this case, total cost can grow quadratically with the number of pieces.

A string builder or buffer usually reserves capacity and writes pieces into a buffer. Resizing can then be handled via a capacity-growth strategy, making total append cost nearly linear in the total output length:

\[
T_{\mathrm{build}}=\Theta(L),
\]

where \(L\) is the total number of characters or bytes in the result, under a linear-copying model.

Not every language has identical string concatenation semantics. Some compilers can optimize concatenation expressions in certain situations; some runtimes use different representations or buffers. During analysis, rely on documentation and actual implementation.

### Slicing strings and creating substrings

A substring call may:

- Create a copy of the selected characters, typically costing \(O(k)\) where \(k\) is the result length.
- Create a view or slice referencing the original data region, which can have \(O(1)\) creation cost, yet keeps the original data retained in memory.

The two approaches have different memory characteristics. A short view can retain a very large original data region; a copy spends time and memory immediately upon creation yet may allow freeing the source string.

Therefore, one should not assert that every string slicing operation is \(O(1)\) or always \(O(k)\) without knowing the specific language and API.

### Case conversion and normalization

Case conversion or Unicode normalization usually must inspect each character or code point. Some characters can expand into multiple characters, so output length does not necessarily equal input length.

A simple model can express cost in terms of input length \(n\) and output length \(m\), typically \(O(n+m)\) when each character is processed with bounded work. If the function performs Unicode table lookups, combining-character normalization, or locale handling, implementation details can alter constants and actual cost.

## 5. Sorting functions may call comparators many times

A `sort` call may look like a single operation, yet the internal sorting algorithm typically performs many comparisons and element moves.

With an efficient comparison sort, the typical number of comparisons is of order \(O(n\log n)\). However, if each comparison is supplied by a user-written function, total cost also depends on the cost of that function.

Suppose:

- Sort performs \(C(n)\) comparisons.
- Each comparator call takes \(K(n)\) time.

Then the comparison cost component can be estimated as:

\[
T_{\mathrm{compare}}(n)=C(n)\cdot K(n).
\]

If the comparator only compares two machine integers, \(K(n)=O(1)\), and total comparison cost is usually \(O(n\log n)\).

If the comparator normalizes two strings of length \(L\) every time before comparing, per-call cost can be \(O(L)\) or more depending on operations. Total cost can then reach \(O(n\log n\cdot L)\), excluding element-movement cost.

One improvement is preprocessing the comparison key once per element:

~~~text
for each item:
    item.key = normalize(item.name)

sort items by item.key
~~~

If normalizing each name of maximum length \(L\) costs \(O(L)\), preprocessing costs \(O(nL)\). Afterward, each key comparison can be cheaper, bringing total cost close to \(O(nL+n\log n)\) in an appropriate model.

This approach uses extra memory for computed keys. It is a time/memory trade-off and is particularly helpful when the comparator would otherwise repeat the same expensive calculation many times.

### Sort may exploit data structure

Some library sorting algorithms can take advantage of already-ordered runs or input structure. Thus, actual cost on a nearly ordered sequence can be lower than on a random or completely reversed sequence.

However, if API documentation guarantees only a specific bound, use that bound when a guarantee is needed. Do not rely on an unguaranteed implementation optimization if system correctness or time limits depend on it.

## 6. Regular expressions and pattern-dependent functions

Regular expressions are commonly used to search or validate patterns in strings. Some patterns and implementations can process strings in near-linear time. Yet some engines using a backtracking mechanism can retry many different ways of splitting the match.

With patterns having nested quantifiers or ambiguous branches, the engine can generate a rapidly growing number of trial states when a string does not match. This is catastrophic backtracking, where time can grow exponentially for a family of inputs.

As an illustration, a pattern structured like:

~~~text
^(a+)+$
~~~

can cause a backtracking engine to try many ways of grouping `a` characters before discovering the last character does not match. A string of many `a` characters followed by another character can cause processing time to grow sharply as string length increases.

One should not conclude that every regex engine behaves identically. Some engines use automata or algorithms with linear guarantees for a specific feature set; other engines support backreferences or complex constructs and can have different characteristics.

When using regex on large data or untrusted data:

- Check the engine type and complexity documentation.
- Avoid nested repetition groups or unnecessary ambiguous branches.
- Limit input length if compatible with the specification.
- Use timeouts or resource-limiting mechanisms if the runtime supports them.
- Test strings that nearly match yet fail at the end.

Here, a single match call can have a cost depending on both string length and pattern structure. Counting only function calls is insufficient.

## 7. File reading, data parsing, and I/O operations

Library functions for reading files, writing files, compressing, decompressing, or parsing JSON also have data-dependent costs.

If reading an entire file of \(B\) bytes into memory, the amount of data to transfer is at least proportional to \(B\), so data-processing time usually has a linear bound in file size in a simple model.

However, actual time also depends on:

- Storage device and data transfer speed.
- Sequential vs. random access.
- Operating system and runtime buffering.
- Read/write block size.
- Character decoding cost.
- Parsing and object-creation cost.
- Whether data resides in cache.

A function reading one byte at a time can generate very many calls and small operations. Block reading can reduce coordination overhead and use buffers more effectively. Even when total byte count is unchanged, how I/O is organized can still make actual running times differ substantially.

### JSON parsing

Suppose a JSON document has \(B\) bytes and contains \(N\) values or nodes. A typical parser must read the input data and construct the result structure. Therefore, minimum time has a linear bound in \(B\), while memory can be proportional to the size of the created structure.

If a program needs only one small field yet calls a function to parse the entire document, it may create many unnecessary objects. A streaming parser can process parts sequentially and keep memory lower, in exchange for the program having to manage reading state.

When comparing parse functions, also examine:

- Whether an entire object tree is built.
- Whether original strings are kept or data is copied.
- Whether numbers, dates, or custom types are decoded.
- Whether full document validity is checked.
- Whether streaming reading is supported.

## 8. Combining costs when calling functions in loops

When a library function is called multiple times, total cost is the sum of each call's cost, plus loop control overhead and surrounding operations.

If a loop calls a function on fixed data size \(n\), \(m\) times, and each call costs \(T_f(n)\), we have:

\[
T(m,n)=\Theta(m\cdot T_f(n)+m).
\]

The \(m\) term represents loop control overhead in a simple model. If \(T_f(n)\) is already at least constant, we can usually write \(T(m,n)=\Theta(mT_f(n))\).

### Example: calling contains inside a loop

Suppose we have a list \(A\) of \(n\) elements and a list \(Q\) of \(m\) values to check:

~~~text
for each q in Q:
    if A.contains(q):
        report q
~~~

If `contains` on a list performs linear search, each call has worst-case cost \(O(n)\). Total worst-case cost is:

\[
T(m,n)=O(mn).
\]

One `contains` call is not too expensive on a small list, yet placing it inside a loop over \(m\) queries multiplies total cost.

If \(A\) is converted once into a hash set and each query is checked against it, the expected model has the form:

\[
T(m,n)=O(n+m),
\]

including \(O(n)\) to build the set and \(O(1)\) expected per query. One must also account for set memory and note that hash guarantees are typically expected, not necessarily worst-case bounds.

This example shows that optimizing a function inside a loop can reduce the total cost of the whole program.

### Example: recomputing string length inside a loop

A call to get string length may be \(O(1)\) in many common string representations because length is pre-stored. Yet if an API must count characters each time, the call can be \(O(n)\).

~~~text
i = 0
while i < text.length():
    process(text[i])
    i = i + 1
~~~

If `length` is \(O(1)\), the loop takes linear total time. If `length` must scan the whole string each time and is called every iteration, cost can become \(O(n^2)\).

A clearer way to write this when length does not change is storing it beforehand:

~~~text
limit = text.length()
i = 0
while i < limit:
    process(text[i])
    i = i + 1
~~~

Caching the result only helps if `length` is genuinely expensive or the string representation does not pre-store length. Do not add optimizations based on an unverified assumption about an API.

## 9. Summing costs of nested functions

A library function may call another function, or the program may pass a callback into a library function. Then callback cost must also be counted.

Suppose the library function traverses \(n\) elements and invokes the callback exactly once per element. If the callback costs \(K(n)\), total cost has the form:

\[
T(n)=T_{\mathrm{library}}(n)+nK(n).
\]

If the callback is a constant-time operation, this part is \(O(n)\). If the callback searches linearly in another list of \(m\) elements, the callback part can be \(O(nm)\).

### Example: map with an expensive callback

~~~text
result = items.map(item => lookupInList(reference, item.key))
~~~

If `items` has \(n\) elements, `reference` has \(m\) elements, and `lookupInList` searches linearly, total worst-case time is \(O(nm)\), not counting the cost of creating the result array.

One can build a lookup index beforehand, such as a hash table, and then use a callback with expected \(O(1)\) lookup. Expected cost can then drop to \(O(n+m)\), in exchange for extra memory and index-construction cost.

A helpful principle is **outside-in analysis**:

1. Count how many times the library function calls the callback.
2. Determine the cost of one callback call.
3. Multiply call count by callback cost if corresponding sizes are the same.
4. If size varies per element, use the sum:
   
\[
T=\sum_{i=1}^{n}K_i.
\]

5. Add traversal, allocation, copying, and result-creation costs of the library function.

## 10. The same API can have different costs by implementation

Function names and observed outputs do not necessarily describe the full internal algorithm. The same API can be implemented differently across:

- Programming languages.
- Runtimes or virtual machines.
- Standard libraries and third-party libraries.
- Library versions.
- Operating systems or hardware architectures.
- Actual data types passed in.

For example, a sorting API may use different algorithms across runtimes. A string slice operation may copy data or create a view. A map may use a hash table or a tree. String concatenation may be optimized by the compiler in one context yet unoptimized in another.

When needing a long-term guarantee, distinguish:

- **Public contract:** what the API documentation promises to users.
- **Implementation detail:** how the current version performs the work.
- **Measured result:** performance observed in a specific environment.

Do not rely on an implementation detail if the library does not commit to preserving it. When upgrading runtime versions, re-verify critical performance assumptions if the system depends on them.

## 11. Arbitrary-length arithmetic also changes function cost

In the simple RAM model, adding two machine integers is usually treated as an \(O(1)\) operation. Yet many languages support arbitrary-precision integers.

If an integer has \(b\) bits, addition usually takes \(O(b)\) bit operations; multiplication may take more, depending on the multiplication algorithm implemented. Therefore, an arithmetic function does not necessarily have constant cost when operand magnitude grows.

For example, a loop performing \(n\) additions on integers of growing length can take more than \(O(n)\) bit operations, even though the number of calls to the addition operator is exactly \(n\).

Similarly, a function converting a large number to a string must process the output digits; a function parsing a numeric string must read and convert characters. Cost depends on the number of bits or digits, not just the number of function calls.

When analyzing arithmetic algorithms, clearly state whether you are using a machine-integer model or a bit-cost model.

## 12. How to determine a library function's cost in practice

The following procedure can be applied to a function whose complexity is unclear:

1. **Read API documentation.** Look for performance descriptions, side effects, input conditions, and limits.
2. **Identify the actual data type.** A method of the same name can be called on an array, list, hash set, or tree structure with different costs.
3. **Choose the size variable.** Is it element count, string length, byte count, bit count, or query count?
4. **Break down internal work.** Does the function traverse, search, sort, copy, allocate, invoke callbacks, or do I/O?
5. **Identify the guarantee type.** Worst-case, expected, average, or amortized bound?
6. **Sum costs at the program level.** Account for call count and placement in loops, recursion, or callbacks.
7. **Check memory and side effects.** Does the function create copies, mutate original data, or retain references?
8. **Measure if needed.** Use representative data, multiple sizes, multiple runs, and record runtime, version, and hardware.

When documentation does not state complexity, one can read source code or measure on the environment in use. Those findings should be recorded as knowledge about a specific implementation, not a universal API guarantee.

### Empirical measurement across multiple sizes

To investigate how a function may grow with \(n\), measure at several different sizes, such as \(n, 2n, 4n, 8n\). Compare time ratios:

- A ratio near 2 may suggest linear growth.
- A ratio near 4 may suggest quadratic growth.
- A slower growth ratio may fit \(n\log n\) or \(\log n\).

This is only an empirical clue, not a complexity proof. Cache, allocator, compiler optimizations, input data, and system noise can skew measured ratios.

A good benchmark must avoid including runtime startup, data generation, or logging time if those costs do not belong to the operation being compared. Conversely, if the real application must pay those costs, they need to be included in overall evaluation.

## 13. Common pitfalls

- **Treating a function call as \(O(1)\) based on syntax.** A function may traverse or copy the entire dataset.
- **Failing to identify the receiver data type.** `contains` on a list and `contains` on a hash set can have different costs.
- **Ignoring callback cost.** A `map` or `sort` function can invoke a user-provided function very many times.
- **Ignoring call counts.** A linear operation placed inside a linear loop can create quadratic total cost.
- **Ignoring preprocessing.** Fast lookup structures may take time and memory to build.
- **Confusing expected bounds with worst-case guarantees.** Hash table lookup is usually fast in expectation, yet does not automatically have a constant worst-case bound.
- **Assuming all runtimes implement things identically.** Implementation details can change across languages and versions.
- **Measuring one size and extrapolating a law.** Finite benchmarks do not replace analysis or API contracts.
- **Ignoring data copying and I/O.** These operations can dominate time and memory even when CPU operation count is small.

## 14. Self-check

### Question 1

A program calls `contains` on an \(n\)-element list inside a loop running \(m\) times. If each `contains` call has worst-case cost \(O(n)\), what is the total cost?

**Answer:** \(O(mn)\), because there are \(m\) calls and each can scan up to \(n\) elements.

### Question 2

Why can we not say every append to a dynamic array has worst-case cost \(O(1)\)?

**Answer:** When the array runs out of reserved capacity, it may have to allocate a new region and copy old elements, making a single append cost \(O(n)\). However, with a fixed-factor growth strategy, amortized cost per append is usually \(O(1)\).

### Question 3

A `sort` function performs \(O(n\log n)\) comparisons. The user's comparator normalizes strings of length \(L\) on every call. What can the comparison cost portion be?

**Answer:** If one normalization takes \(O(L)\), total comparator cost can be \(O(n\log n\cdot L)\). Preprocessing keys once per element can reduce repeated work.

### Question 4

Why can repeated string concatenation inside a loop create quadratic cost?

**Answer:** If each concatenation creates a new string and copies the entire old result, previously built characters are copied repeatedly. With \(m\) fixed-length pieces, total copying can be proportional to \(1+2+\cdots+m=\Theta(m^2)\).

### Question 5

API documentation does not state the complexity of a method. You measure it running in near-constant time on the current version. Can \(O(1)\) be treated as an API guarantee?

**Answer:** No. Measured results describe only the tested implementation, data, and environment. Documented guarantees, implementation source code, or additional analysis are needed; when reporting, state the version scope clearly.

## Conclusion

The cost of a library function depends on its internal work, data size and structure, call count, callbacks, allocation and copying behavior, as well as how the runtime implements the API. To analyze properly, read the function contract, choose an appropriate size variable, identify the guarantee type, and sum costs at the program level. A short call does not imply a cheap operation; only by understanding the data a function processes and how it is implemented can we accurately evaluate the time, memory, and I/O of a solution.
