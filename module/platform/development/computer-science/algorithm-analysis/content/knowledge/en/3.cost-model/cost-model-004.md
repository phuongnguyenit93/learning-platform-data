# Unit cost and when the constant-time assumption breaks down

*Chapter: Cost Models*

When analyzing an algorithm, we often say that an addition, a comparison, or an array access has cost \(O(1)\). This simplification is very useful: it lets us count operations instead of simulating every processor cycle. However, an operation can be treated as constant only when the computational model and data size guarantee that its cost does not grow with the input.

If an operation processes an integer with millions of bits, compares two long strings, reads a block of data from disk, or sends a large message over a network, the cost of the operation depends on the amount of data involved. In that case, treating each operation as a constant unit can distort conclusions about the algorithm's growth rate.

This lesson belongs to module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module evaluates correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortization, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Understanding unit cost clearly helps choose a suitable model before counting operations and comparing solutions by input scale.

## 1. What is unit cost?

**Unit cost** is the convention of assigning one cost unit to each primitive operation that the model treats as constant time. For example, in a basic model, the following operations can be counted as one unit:

- Assigning a value to a variable.
- Adding, subtracting, or comparing two integers that fit in one machine word.
- Reading or writing an array element via a valid index.
- Performing a simple conditional check.
- Computing the address of an element in an array with fixed-size elements.

If the algorithm executes \(k(n)\) primitive operations and each operation is counted as one unit, the total cost is:

\[
T(n)=k(n)
\]

If each operation type has a different fixed weight, we have a weighted cost model:

\[
T(n)=\sum_{i=1}^{m} c_i\,k_i(n)
\]

Where \(k_i(n)\) is the number of times operation type \(i\) is executed and \(c_i\) is the fixed cost of that operation type. When the \(c_i\) do not depend on \(n\), asymptotic simplification still generally relies on the fastest-growing operation count.

For example, a loop executes \(n\) times, each time with one array read, one addition, and one counter increment. If all three operations have constant cost, total time has the form:

\[
T(n)=c_0+n(c_1+c_2+c_3)=\Theta(n)
\]

The constants \(c_i\) may differ on real hardware. Asymptotic notation ignores fixed coefficients to describe the growth trend when \(n\) is large.

## 2. The computational model determines which operations are constant

There is no list of constant-cost operations true for all models. An operation can be \(O(1)\) in one model yet require \(O(n)\) in another because the models use different measurement units or assumptions.

### 2.1. RAM model with fixed machine word

In the RAM (Random Access Machine) model commonly used when studying algorithm analysis, the machine has a set of memory words. A word holds an integer or address within the range under consideration. Basic operations on a fixed number of machine words are assumed to have constant cost.

Suppose a machine word has \(w\) bits. If all processed values and addresses lie within the range representable by a fixed number of words, the model can treat addition, comparison, assignment, and array access as \(O(1)\). An array of \(n\) fixed-size elements can therefore be randomly accessed in constant time under this model.

This model fits many algorithms processing 32-bit or 64-bit integers, array indices, and data structures with fixed-size elements.

### 2.2. Bit-cost model

If the input can contain integers whose bit count grows with problem size, we must count cost in bits. In this model, reading, comparing, or adding a \(b\)-bit number may require time depending on \(b\).

For example:

- Adding two \(b\)-bit integers with the standard algorithm takes \(O(b)\) time.
- Comparing two \(b\)-bit integers in the worst case takes \(O(b)\) time, because many bits may need to be examined before determining which number is larger.
- Multiplying two \(b\)-bit numbers using schoolbook multiplication takes \(O(b^2)\) bit operations; fast multiplication algorithms can achieve better bounds.

Therefore, if data size is measured in bits, one cannot assume by default that an arithmetic operation on an arbitrary integer is \(O(1)\).

### 2.3. External memory and I/O model

When data is larger than RAM, the cost of reading and writing data blocks can dominate running time. The external-memory model typically uses:

- \(N\): number of elements or amount of data to process.
- \(M\): usable internal memory capacity.
- \(B\): number of elements or bytes transferred in one I/O block.

Reading one block can be counted as one block transfer, even though that block contains many elements. Then, the cost is not only the number of CPU operations but also the number of block transfers between internal memory and external memory.

The RAM model, bit model, and I/O model answer different questions. When stating complexity, one must specify which operations are being counted and how input size is measured.

## 3. Counting operations in the unit-cost model

To analyze time, first determine which operations are counted as primitive in the chosen model. Then count the execution counts in terms of input size.

### 3.1. Example: summing an array of fixed integers

~~~python
def tinh_tong(a):
    tong = 0
    for i in range(len(a)):
        tong = tong + a[i]
    return tong
~~~

Assume the array has \(n\) machine integers and the model treats element reads, addition, assignment, index comparison, and index increment as constant cost.

- Initializing the sum variable: a fixed number of operations.
- Initializing the index: a fixed number of operations.
- Loop body: executed \(n\) times.
- Loop condition check: executed \(n+1\) times.
- Returning the result: a fixed number of operations.

Therefore, we can express:

\[
T(n)=c_0+c_1n+c_2(n+1)=\Theta(n)
\]

If we switch to an arbitrary-integer model, the addition cost may grow with the bit length of the sum variable. In that case, the addition operation must be re-analyzed instead of retaining the conclusion from the machine-word model.

### 3.2. Example: two nested loops

~~~python
def cap_nhat_ma_tran(n):
    for i in range(n):
        for j in range(n):
            xu_ly_o(i, j)
~~~

If each call to the cell-processing function has constant cost and both loops run the full \(n\) times, the cell-processing operation is executed \(n^2\) times. The cost is:

\[
T(n)=c_0+c_1n+c_2n^2=\Theta(n^2)
\]

This conclusion depends on the assumption that **xu_ly_o** has \(O(1)\) cost. If that function compares two strings of length \(L\), or searches linearly in a list of \(n\) elements, the loop body cost is no longer constant. In that case, total time must be multiplied by the cost of the inner operation.

### 3.3. Example: a loop calling variable-size processing

~~~python
def dem_ky_tu(chuoi):
    dem = 0
    for ky_tu in chuoi:
        if ky_tu == "a":
            dem += 1
    return dem
~~~

If the string has \(n\) characters and reading one character, comparing a character, and incrementing the counter are all treated as constant, the time is \(\Theta(n)\). If each iteration instead evaluates an expression that copies the entire string, the cost can become \(\Theta(n^2)\). When analyzing real code, one must know the semantics of each operation in the language and library being used.

## 4. When arithmetic operations are no longer constant

A common assumption is that addition, subtraction, multiplication, and division all cost \(O(1)\). This assumption fits when operands have fixed size in a machine-word model. It does not fit arbitrary-precision integers or numbers whose length grows with the input.

### 4.1. Adding and comparing large integers

A \(b\)-bit integer needs roughly \(b\) bits to represent. Adding two numbers of length at most \(b\) bits requires processing from least significant bit to most significant bit and propagating carries, so the standard addition algorithm takes \(O(b)\) time.

Comparing two large integers can stop early if lengths or high bits differ. However, in the worst case, the two numbers share many leading bits and up to \(O(b)\) bits must be examined. Thus the worst-case bound is \(O(b)\).

If adding \(n\) integers, each at most \(b\) bits, the intermediate sum can require up to \(b+\lceil\log_2 n\rceil\) bits. With standard addition, a simple bound for the entire process is:

\[
O\bigl(n(b+\log n)\bigr)
\]

This is a bit-level bound, assuming the integer representation has the corresponding length and there is no machine-type overflow limit.

### 4.2. Multiplying large integers

For two \(b\)-bit numbers:

- Schoolbook multiplication requires \(O(b^2)\) bit operations.
- Divide-and-conquer or fast multiplication methods can reduce the number of operations when \(b\) is very large.

Therefore, a loop performing \(n\) multiplications does not necessarily take \(\Theta(n)\) time. If each multiplication processes numbers of length \(b(n)\), the time has the form \(O(n\cdot M(b(n)))\), where \(M(b)\) represents the cost of multiplying two \(b\)-bit numbers under the arithmetic algorithm used.

### 4.3. Exponentiation and division

Computing exponentiation can produce increasingly long results. Even when an algorithm uses fast exponentiation with \(O(\log e)\) multiplications to compute \(a^e\), each multiplication has a cost depending on the bit length of the operands. Counting only multiplications is not enough to know the total time in the bit model.

Similarly, large-integer division has a cost depending on the bit lengths of the dividend and divisor. An arithmetic model matching the operand sizes must be used instead of treating all divisions as the same single operation.

## 5. Strings and variable-length data

Strings are often viewed as single objects, yet many string operations must read or produce a number of characters depending on length.

| Operation | Typical cost | Conditions or assumptions |
|---|---:|---|
| Getting string length | \(O(1)\) | Length is pre-stored in the object |
| Accessing character by index | \(O(1)\) | Representation supports random access and characters have fixed storage units |
| Traversing an entire string of length \(L\) | \(O(L)\) | Each character is processed in constant time |
| Copying a string of length \(L\) | \(O(L)\) | \(L\) characters must be written to a new region |
| Comparing two strings of length at most \(L\) | \(O(L)\) | Worst-case bound when nearly all characters must be checked |
| Computing hash code from entire string | \(O(L)\) | No cached hash code is stored |

For example, checking whether one string equals another can stop at the first differing character. However, if the two strings are identical or differ only at the end, the algorithm must check nearly the entire content. Therefore, the worst-case bound depends on \(L\).

If an algorithm sorts \(n\) strings of maximum length \(L\) using lexicographical comparison, the number of comparisons may be \(O(n\log n)\), while each comparison may cost \(O(L)\). A simple bound is \(O(nL\log n)\). In some problems, a finer analysis can be done based on the total number of characters examined, yet string comparison cost must not be ignored.

## 6. Accessing arrays, lists, and data structures

Not every operation that looks similar at the source-code level has the same cost.

### 6.1. Array access

In the RAM model, if elements have fixed size and addresses are computed directly from indices, accessing \(a[i]\) has \(O(1)\) cost. For a contiguous array, an element's address is typically computed from the base address, element size, and index.

However, if an element is a variable-length object, obtaining a reference to the object may be \(O(1)\), whereas reading, decoding, or copying the entire object content may take time proportional to its size.

### 6.2. Linked lists

For a singly linked list, to fetch the element at position \(i\), we must traverse the preceding nodes. Indexed access can cost \(O(i)\), and the worst-case bound is \(O(n)\). Fetching the head element of the list is usually \(O(1)\).

Thus, an indexed loop over an array and a loop simulating the same access pattern on a linked list can have different costs. The actual data structure must be identified.

### 6.3. Hash tables and search trees

Hash table lookup is typically described as \(O(1)\) expected or average under assumptions of a suitable hash distribution and controlled table load. However:

- Computing the hash code for a key can take time proportional to key length.
- Comparing two keys can take time proportional to key size in the worst case.
- Many collisions can slow down lookup, even to \(O(n)\) in bad cases for some implementations.

For balanced search trees, the number of steps traversing the tree is usually \(O(\log n)\), while each key comparison can still depend on key size. If keys are strings of length \(L\), a simple bound for search is \(O(L\log n)\).

## 7. Allocation, copying, and library operations

A library function call may look like a single operation in source code, yet internally it may perform a lot of work.

For example:

- Concatenating two strings may have to allocate a new region and copy contents, so cost depends on total string length.
- Copying an array of \(n\) elements takes \(O(n)\) time if each element must be written.
- Appending to a dynamic array usually costs \(O(1)\) amortized over a sequence of operations, yet a capacity expansion may require \(O(n)\) to allocate and copy.
- Library sorting may use \(O(n\log n)\) comparisons, and the cost of each comparison depends on the data type.
- Parsing a file of \(N\) bytes typically requires at least \(O(N)\) time to read all data; the resulting syntax structure also needs corresponding memory.

When reading code, do not just count lines or function calls. Look up the contract and complexity of library operations, data structures, data types, and memory management used by the program.

## 8. When memory access is no longer a uniform operation

The basic RAM model treats accessing a memory cell as constant cost. On a real machine, memory has multiple levels:

- Registers and cache memory close to processor cores have low latency.
- Larger cache levels can be slower.
- Main RAM has higher latency than cache.
- SSDs and hard disks have access costs far different from RAM.

Two algorithms performing the same \(O(n)\) reads can have very different actual running times. An algorithm scanning an array sequentially typically leverages spatial locality and cache well. An algorithm jumping randomly across many locations can cause many cache misses.

In the RAM model, both may still be described as \(O(n)\) accesses. To explain real-world performance, a cache model or I/O model can be used to count block transfers, cache misses, or external-device accesses.

Do not change models mid-analysis without stating so clearly. If an analysis counts each RAM access as one unit, keep that assumption throughout the argument. To model cache cost, additionally define block size, cache capacity, and access policy.

## 9. I/O and data transfer costs

For large data, reading or writing data can take more time than simple arithmetic operations. Reading a block has a cost depending on device, data location, block size, and system state.

### 9.1. Block transfer model

In the I/O model, assume internal memory can hold \(M\) elements and each transfer moves \(B\) elements. Sequentially reading \(N\) elements takes approximately:

\[
\Theta\left(\frac{N}{B}\right)
\]

block transfers, if data is laid out contiguously and blocks are read sequentially.

If the algorithm reads elements one by one at random locations and each access triggers loading a different block, the number of transfers can be much larger. Therefore, element accesses and block I/Os are two different quantities.

### 9.2. Latency and bandwidth model

For network data transfer, a simple commonly used model is:

\[
T(m)=\alpha+\beta m
\]

Where:

- \(m\) is the amount of data transferred.
- \(\alpha\) is the fixed latency cost of initiating a transfer.
- \(\beta\) is the cost per unit of data, related to bandwidth.

If sending a very small message, latency \(\alpha\) can dominate. If sending large data, the \(\beta m\) component becomes significant. Thus, batching data into fewer messages can reduce how often latency cost is paid, though it may increase buffer memory or batching wait time.

This is an approximate model for reasoning about distributed algorithms; real network time is also affected by congestion, routing, retransmissions, and system load.

## 10. Synchronization cost and parallel algorithms

In parallel algorithms, creating tasks, locking, waiting, or exchanging results cannot always be treated as zero-cost.

A synchronization operation may include:

- Creating and scheduling a task.
- Waiting for another thread to finish.
- Acquiring or releasing a lock.
- Exchanging data between workers.
- Synchronizing at a barrier.

If an algorithm creates \(p\) tasks where each task does only a very small amount of work, scheduling and synchronization costs can exceed the useful computation. A parallel time model must account for work \(W\), dependency depth \(D\), number of processors \(P\), and appropriate coordination costs. An idealized formula like \(W/P\) is only a reference bound when ignoring many execution overheads.

Similarly, a primitive addition may be viewed as \(O(1)\), yet summing results across multiple workers may require data transfer and synchronization. In analysis, separate local computation cost from communication cost.

## 11. Expected, amortized, and worst-case cost

Some operations do not have constant cost in every case, yet can still have constant cost under another measure.

### 11.1. Expected cost

Hash table lookup can be \(O(1)\) expected when the hash function distributes keys well enough, the load factor is controlled, and keys have fixed size. Assumptions on distribution or hash function behavior must be stated explicitly. If a key has length \(L\), computing the hash code may take \(O(L)\) time, even though the average number of probes in the table is constant.

### 11.2. Amortized cost

Appending an element to a dynamic array usually has \(O(1)\) amortized cost over a sequence of operations. One append may trigger resizing and copying \(O(n)\) elements, yet resizes become increasingly infrequent under a geometric capacity-growth strategy.

Amortized cost is a bound on the total cost of a sequence of operations divided by the number of operations. It does not say that every individual operation takes constant time.

### 11.3. Worst case

When a system may receive adversarial input or data with special structure, an expected bound may be insufficient. For example, a hash table can suffer many collisions; a sorting algorithm can encounter input causing unbalanced partitions; a string comparison can have to read nearly the entire string.

When reporting, distinguish clearly:

- Worst-case bound: maximum cost over valid inputs of a given size.
- Average-case bound: average cost according to a specified input distribution.
- Expected bound: expectation over random choices of the algorithm or a stated distribution.
- Amortized bound: average cost over a sequence of operations, via an amortized analysis method.

Do not use the term "average" loosely without specifying what is being averaged over.

## 12. From operation cost to asymptotic complexity

After choosing a model and determining the cost of each operation, we build a time expression. For example, an algorithm performs:

- \(n\) array accesses.
- \(n\) machine-integer additions.
- \(n\) conditional comparisons.
- A fixed number of initialization operations.

In the machine-word model:

\[
T(n)=c_0+c_1n+c_2n+c_3n
=\Theta(n)
\]

If each element is replaced by a \(b\)-bit integer and addition costs \(O(b)\), the expression can change to:

\[
T(n,b)=O(nb)
\]

If data resides on disk and the algorithm reads sequentially, in addition to CPU cost there is the number of block transfers:

\[
I/O(N)=\Theta(N/B)
\]

These three expressions do not compete with each other; they describe the same program under different models and quantities.

### Fixed coefficients and order of growth

Within the same model, if:

\[
T_1(n)=3n+20,\qquad T_2(n)=100n+5
\]

then both have complexity \(\Theta(n)\). However, \(T_2\) may be slower at many practical sizes due to the large coefficient. Asymptotic notation describes growth rate, not exact running time at every size.

When comparing real implementations, coefficients, constant costs, cache, compiler, and input data can matter. When proving asymptotic trends, we care about the order of growth and the model's assumptions.

## 13. How to decide whether an operation can be treated as constant

When encountering an operation in code or pseudocode, ask these questions in order:

1. **Is operand size bounded?** If numbers, strings, or keys can grow arbitrarily with input, cost may depend on length.
2. **Does the operation have to process the entire data item?** Copying, hashing, encoding, decoding, or comparing an entire object usually depends on object size.
3. **Does the data structure guarantee that operation?** Array access is usually \(O(1)\), whereas indexed access on a linked list is \(O(n)\).
4. **Are there probabilistic or amortized assumptions?** If so, state clearly that it is an expected, average, or amortized bound; do not call it a worst-case bound.
5. **Does the data reside in RAM?** If reading disk, transferring over network, or exchanging between workers is needed, add I/O or communication cost.
6. **Is a copy or reallocation created?** A single statement can copy many elements or expand a memory region.
7. **What does the model being used measure?** CPU operations, bits, memory accesses, block transfers, or actual time?

If the answers show that operation size grows with the input, replace the \(O(1)\) assumption with a suitable cost function. If the operation genuinely processes a quantity of data bounded by a constant independent of the input, the constant-cost assumption may be reasonable.

## 14. Comprehensive example: sorting strings

Suppose there are \(n\) strings, each of length at most \(L\), and we need to sort them in lexicographical order.

A preliminary analysis for a comparison-based sorting algorithm:

1. There are \(O(n\log n)\) string comparisons.
2. One comparison has worst-case bound \(O(L)\), if nearly the whole string must be examined.
3. Therefore, a simple upper bound for time is \(O(nL\log n)\).

If all strings have length bounded by a fixed constant \(L_0\), comparison can be treated as \(O(1)\) with respect to \(n\), yielding \(O(n\log n)\). However, if \(L\) grows with \(n\), \(L\) cannot be dropped from the expression.

Suppose afterward the algorithm must copy the strings into a result array. Copying the entire content may require \(O(nL)\) time and \(O(nL)\) output memory. If only references to strings are sorted, swapping references may be \(O(1)\) each time, yet comparing string contents still depends on \(L\).

This example illustrates three types of cost to separate: number of comparisons, cost per comparison, and data copying cost.

## 15. Empirical measurement and model limits

Theoretical models help explain trends; empirical measurement shows how a specific implementation behaves on a specific machine and dataset.

A measurement procedure can include:

1. Identify the theoretical model and the operations treated as units.
2. Generate datasets with increasing sizes; if there are strings or large integers, vary both element count and element length separately.
3. Measure time or operation counts with suitable tools. Distinguish CPU time, wall-clock time, I/O time, and wait time.
4. Repeat measurements under stable conditions, recording machine configuration, runtime, library versions, and data generation method.
5. Compare trends against asymptotic predictions; check for hidden costs such as allocation, copying, cache misses, or I/O.
6. Report the model, assumptions, and measurement scope, avoiding conclusions beyond the observed data.

For example, if an algorithm has nearly linear time as element count increases yet time grows sharply as string length increases, string comparison or hashing cost may be a significant component. If time changes greatly between sequential and random access, the RAM model may not fully explain cache and memory behavior.

Empirical measurement does not replace a complexity proof. A few runs do not prove an asymptotic bound for all inputs. Conversely, theoretical models do not predict every constant and hardware effect accurately. Both approaches must be used to answer the question at hand properly.

## 16. Quick reference table

| Situation | Constant cost can be used when... | A more detailed model is needed when... |
|---|---|---|
| Integer addition | Integers fit in a fixed number of machine words | Integers have bit length growing with input |
| Array access | Elements have fixed size, valid index | Variable-size objects must be decoded or copied |
| Key comparison | Keys have fixed size | Keys are strings or large structures |
| Hash table lookup | Expected analysis, fixed keys, and stated hash assumptions | Long keys, bad collisions, or worst-case bound needed |
| String concatenation | Lengths of both strings are bounded by a constant | Length grows with input and contents must be copied |
| Dynamic array append | Amortized analysis over a sequence of operations | Examining worst-case time of a single resize |
| Reading data | Data is already in RAM and operations act on one word | Reading files, disk blocks, or network streams |
| Parallel communication | Counting only local operations in an ideal model | Scheduling, synchronization, or data transfer among workers occurs |
| Object allocation | Abstract model specifies fixed cost | Size, copying, garbage collection, or memory pressure must be accounted for |

## 17. Self-check exercises

### Exercise 1

An algorithm traverses \(n\) 64-bit integers and adds them into a 64-bit sum variable. Under the machine-word RAM model, can addition be treated as constant? If replaced with arbitrary-precision integers, what changes?

**Answer:** Under the assumption that each number and the sum fit in one 64-bit word, addition is treated as \(O(1)\), so one pass takes \(\Theta(n)\) time. With arbitrary-precision integers, addition cost depends on the number of bits in the intermediate sum; the bit model must be used and operand length included.

### Exercise 2

A loop runs \(n\) times. Each iteration compares two strings of maximum length \(L\). What is a simple upper bound for the time?

**Answer:** \(O(nL)\), because there are \(n\) comparisons and each comparison can take \(O(L)\) time in the worst case.

### Exercise 3

An algorithm performs \(n\) hash table lookups. Can we conclude the time is \(O(n)\) in all cases?

**Answer:** No. One can conclude \(O(n)\) expected if hash assumptions are suitable, the load factor is controlled, and keys have fixed size. Bad collision cases can make a single lookup cost \(O(n)\), making the total worst-case bound larger.

### Exercise 4

A program sequentially reads a file of \(N\) elements, each block holding \(B\) elements. Under the I/O model, what is the order of block transfers?

**Answer:** \(\Theta(N/B)\), if elements are laid out sequentially and each read transfers one block.

### Exercise 5

A library function call takes one line in source code. Why can it not automatically be counted as \(O(1)\)?

**Answer:** The function may traverse, copy, sort, hash, or allocate data whose size depends on the input. One must check the function's contract and complexity, the data types, and the structures it operates on.

## 18. Conclusion

Unit cost is an assumption of a computational model, not a default property of every statement. In the RAM model with fixed machine words, many operations on fixed-size values can be counted as \(O(1)\). When the size of integers, strings, keys, or objects grows with the input, the cost of processing them can grow with bit count or element count. When data passes through cache, disk, network, or multiple workers, appropriate access, transfer, and synchronization costs must be added.

A reliable analysis always states the measurement unit, model, input size, and assumptions for each operation. Only then does it count operation executions, multiply by their costs, and simplify using asymptotic notation. Thereby, the conclusion is not only true within a clearly chosen model, but also helps recognize when a more detailed model is needed to evaluate the algorithm on real data.
