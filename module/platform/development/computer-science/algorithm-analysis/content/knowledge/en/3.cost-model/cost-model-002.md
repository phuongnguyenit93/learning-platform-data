# Random Access Machine (RAM) model and memory assumptions

When we say an algorithm runs in \(O(n)\), we are counting some quantity: the number of operations, memory accesses, bits processed, or actual time. To make analysis results comparable, we need to agree on a computational model and cost-calculation rules. The Random Access Machine (RAM) model is an abstract model commonly used to analyze the time and memory of sequential algorithms.

RAM helps us focus on algorithm structure rather than depending on a specific processor, operating system, or programming language. However, every conclusion based on RAM depends on assumptions about primitive operations, machine word size, arithmetic, and memory access patterns. If those assumptions do not match the data or system under consideration, the RAM operation count may not accurately reflect actual cost.

## 1. Learning objectives

After this lesson, you can:

- Explain RAM as an abstract computational model and state its basic components.
- Understand the random-access assumption and constant cost of primitive operations.
- Distinguish the unit-cost model, operand-length cost model, and word-RAM model.
- Determine when an arithmetic operation can be treated as \(O(1)\), and when it must be measured by bit count.
- Distinguish running time, auxiliary space, peak space, and memory access count.
- Recognize the limitations of RAM when analyzing cache, I/O, large data, and parallel systems.
- Clearly state model assumptions before presenting complexity conclusions.

## 2. Why do we need a computational model?

A program executing on a real machine involves many components: processor, registers, main memory, cache, storage devices, operating system, and compiler. The same algorithm can have different running times when changing the processor, cache size, memory speed, data layout, or compilation settings.

If we only measure time in seconds, it is very difficult to draw a general conclusion about the growth rate with respect to input size. Instead, algorithm analysis typically builds a computational model that specifies which operations are allowed and how many cost units each operation takes.

A good model needs to be simple enough to reason with, while retaining the important characteristics of the problem. The RAM model is usually suitable when analyzing sequential algorithms processing data in main memory and when operations on a machine word can be treated as primitive operations.

For example, when analyzing the traversal of an \(n\)-element array, we usually want to know that the number of element reads grows linearly with \(n\). We do not need to know the specific processor type to recognize that the algorithm must access each element. RAM provides a consistent way of counting for that kind of analysis.

## 3. What is RAM?

RAM in algorithm theory is an abstract computer with a processor executing a sequence of instructions and a memory consisting of addressable cells. The model can be pictured as containing:

- **Processor:** executes instructions, controls program flow, and maintains computation state.
- **Registers:** hold a small number of temporary values such as variables, indices, addresses, or intermediate results.
- **Addressable memory:** stores data at memory cells; the algorithm can request to read or write a cell by its address.
- **Basic instruction set:** specifies the operations performed and their costs.

The name "random access" refers to the ability to access a memory cell directly by address. In the basic model, reading the cell at address \(i\) has the same cost as reading the cell at address \(j\), provided both addresses are valid. Cost does not increase with the distance between two addresses.

This differs from sequential storage devices, where reading a region of data may require passing through data located before it. RAM abstracts memory into an address space that can be accessed directly.

### 3.1. One computation step

In the simple RAM model, each basic instruction is counted as one step. An instruction can be:

- Reading a memory cell into a register.
- Writing a value from a register to a memory cell.
- Adding, subtracting, or comparing two values within the range allowed by the model.
- Computing an address or index.
- Performing a conditional check and transferring control flow.
- Incrementing or decrementing a counter variable.

A program is viewed as a sequence of such steps. If the program executes \(k(n)\) steps on an input of size \(n\), its RAM time is \(T(n)=\Theta(k(n))\), under the convention that each basic step has unit cost.

In some sources, instructions are described at different levels of detail. For instance, assignment and addition may be counted separately, or one machine instruction may encompass multiple micro-operations. What matters is using a consistent convention when comparing algorithms.

### 3.2. Direct memory access

An important feature of RAM is that access by address has \(O(1)\) cost. For an array \(A\), the expression \(A[i]\) is modeled by computing the corresponding memory cell address and reading that cell. Both address calculation and the read operation are treated as constant in the basic model.

For example:

\[
x=A[17]
\]

has \(O(1)\) cost when considering a single memory cell access and a valid address. This does not mean the entire operation of searching for an element with value \(x\) in the array is also \(O(1)\). If the element's index is not yet known, the algorithm may have to inspect many cells.

Random access also does not mean actual accesses are always equally fast. On a real machine, accessing data already in cache is usually faster than fetching it from main memory. Basic RAM ignores this difference.

## 4. Unit-cost model

The unit-cost model (unit-cost RAM) assigns constant cost to each basic operation. Some operations commonly counted as \(O(1)\) in this model are:

| Operation | Basic model cost |
|---|---:|
| Reading or writing a memory cell | \(O(1)\) |
| Assigning a value to a variable | \(O(1)\) |
| Adding or subtracting two valid operands | \(O(1)\) |
| Comparing two valid values | \(O(1)\) |
| Checking a condition and branching | \(O(1)\) |
| Accessing an array element by index | \(O(1)\) |
| Incrementing a counter variable | \(O(1)\) |

From this table, a loop running \(n\) times with a constant number of operations per iteration will take \(O(n)\) time. Two nested loops, each running \(n\) times, typically take \(O(n^2)\) time, if the body of each iteration has constant cost.

### 4.1. Example: summing an array

Consider an algorithm summing the elements of an array \(A\) with \(n\) elements:

~~~text
SUM(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
~~~

In the basic RAM model:

- Initializing the sum variable and index requires a constant number of operations.
- Each loop iteration reads an element, adds to the sum variable, updates the index, and checks the condition; the number of operations per iteration is constant.
- The loop runs \(n\) times.
- Returning the result requires a constant number of operations.

Therefore:

\[
T(n)=c_0+c_1n=\Theta(n)
\]

with constants \(c_0,c_1>0\) depending on the instruction-counting convention.

The algorithm uses a fixed number of auxiliary variables independent of \(n\), so auxiliary memory is \(O(1)\) words if the input array is excluded. If the region holding the input is included, total memory allocated for the array and auxiliary variables is \(O(n)\) words.

### 4.2. Example: accessing vs. searching

The following two tasks have different costs:

- Reading an element whose index \(i\) is known: \(A[i]\), cost \(O(1)\).
- Finding an element with value \(x\) when its position is unknown: may need to scan \(n\) elements, worst-case cost \(O(n)\).

One should not conclude that "arrays have random access so searching in an array is \(O(1)\)". Random access only tells you the cost of reading a specified location. It does not tell you how to find the location containing the target value.

## 5. Operand size and limits of the unit-cost assumption

An important question is: what kind of values can each memory cell store? If a cell holds an integer with millions of bits, does adding two such numbers still take only one step?

In a pure unit-cost model, one might assume every basic operation on valid operands takes \(O(1)\), regardless of how large the values are. This view is mathematically convenient, but it may not reflect the cost of arbitrary-length integers on a real machine.

In hardware, registers have finite size. An integer exceeding the machine word size must be represented using multiple words. Adding, multiplying, comparing, or shifting multi-word numbers generally requires more operations.

### 5.1. Length-based cost model (logarithmic-cost)

The operand-length cost model accounts for the number of bits needed to represent the data. If an integer has \(b\) bits, operations on that number may have costs depending on \(b\).

For example, adding two non-negative integers of at most \(b\) bits requires processing bits from low to high and may propagate a carry across the entire length. The basic binary addition algorithm takes \(O(b)\) bit time. Therefore, adding two arbitrary-length integers cannot always be treated as \(O(1)\).

For integer multiplication, the cost also depends on the multiplication algorithm used. Schoolbook multiplication of two \(b\)-bit numbers typically requires \(O(b^2)\) bit operations; faster algorithms can reduce this order. The key takeaway is to specify the cost unit: one multiplication on a machine word or the number of bit operations to multiply two long integers.

### 5.2. Why does the choice of model change the result?

Suppose an algorithm sums \(n\) integers, each having at most \(b\) bits.

- If each number fits in one machine word and word addition is counted as \(O(1)\), the time is \(O(n)\) word operations.
- If bits must be processed individually and numbers have length \(b\), reading and adding may require \(O(b)\) bit operations per element, giving a simple bound of \(O(nb)\) bit operations.
- If the intermediate result grows in length with \(n\), the bit count of the sum must also be considered; one should not assume the result always fits in a single word.

An algorithm can be linear in the number of elements yet nonlinear in the total number of input bits. This is especially important when data contains large integers, rational numbers, exact arithmetic, or long encoded strings.

## 6. Word RAM and machine word size

Word RAM is a model commonly used to analyze algorithms on modern computer data. Memory is divided into words, each containing \(w\) bits. Basic operations on one or a fixed number of machine words are counted as \(O(1)\).

A \(w\)-bit word can represent \(2^w\) distinct bit patterns. Therefore, if \(M\) memory cells need to be addressed, the word size must be sufficient to represent addresses, namely:

\[
w\ge\lceil\log_2 M\rceil.
\]

In many analyses, we assume \(w=\Theta(\log n)\) where \(n\) is the data scale or the bound on addressable memory cells. If data values lie in the range \([0,U)\), the additional condition is needed that a word is wide enough to represent values, usually \(w\ge\lceil\log_2 U\rceil\), or data is stored across multiple words.

### 6.1. Which operations are counted as constant?

In word RAM, operations commonly counted as \(O(1)\) include:

- Reading and writing a word at a valid address.
- Adding, subtracting, and comparing integers that fit in one word.
- Bitwise operations such as AND, OR, XOR, bit shifts, and bit tests.
- Certain word-level multiplication or division operations, depending on the model's instruction set.

A word-RAM definition needs to state the supported operation set clearly. For instance, if integer division is not included in the basic instruction set, it cannot automatically be counted as \(O(1)\). Different algorithms may use different variants of word RAM.

Operations on numbers longer than one word must be analyzed in terms of the number of words processed. If a number has \(b\) bits and there are \(w\) bits per word, its representation requires \(\lceil b/w\rceil\) words. An operation scanning the entire representation typically takes at least a number of steps proportional to that word count.

### 6.2. Overflow and integer representation

A \(w\)-bit integer can be interpreted as unsigned or signed. When a result exceeds the representable range, addition may overflow and wrap around modulo \(2^w\), or the program may raise an error depending on the language and data type.

In algorithm proofs, intermediate values must be guaranteed to stay within the representable range if machine-word operations are used. If the algorithm requires exact integers of arbitrary size, a multi-word representation must be used and cost must be measured by length.

For example, incrementing an index by one is usually treated as \(O(1)\) in word RAM. However, computing \(2^n\) as an exact \((n+1)\)-bit integer cannot be fully evaluated by a single bit shift if the result must be written out across multiple words or bits.

## 7. Memory assumptions and space accounting

The RAM model must also specify how memory is counted. Typically, each memory cell or machine word occupies one unit of space. How many memory cells an algorithm uses simultaneously is one way to measure required capacity.

Several concepts need to be distinguished:

- **Input space:** the region storing the data provided to the algorithm.
- **Auxiliary space:** additional memory used by the algorithm beyond the input, according to the problem convention.
- **Peak space:** the maximum memory used simultaneously during execution.
- **Cumulative allocated space:** the total size of memory regions ever allocated throughout the entire process; this quantity differs from peak space if old regions are freed.

Saying an algorithm uses \(O(1)\) auxiliary space usually means it needs only a constant number of words beyond the input data. If the algorithm creates an auxiliary array of length \(n\), auxiliary space is \(O(n)\) words.

### 7.1. Space of recursive calls

Each recursive call typically needs a stack frame to store parameters, local variables, and the continuation point after the child call returns. If the recursion depth is \(d(n)\) and each frame has a constant number of words, stack memory is \(O(d(n))\) words.

For example, recursive binary search has depth \(O(\log n)\), so the stack requires \(O(\log n)\) words. The iterative version can use \(O(1)\) auxiliary words if it only keeps a few indices and temporary variables.

One must distinguish the total number of calls created from the number of stack frames existing simultaneously. A recursion tree can contain many nodes, yet a sequential program only keeps one active call path at a time if branches are processed one after another.

### 7.2. Example: space of two summation approaches

Iterative summation:

~~~text
SUM-ITERATIVE(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
~~~

Recursive approach:

~~~text
SUM-RECURSIVE(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM-RECURSIVE(A, n - 1)
~~~

The iterative approach needs a fixed number of auxiliary variables, so it uses \(O(1)\) auxiliary words.

The recursive approach creates depth \(n\). If each call frame has constant size, stack space is \(O(n)\) words. The two approaches can perform the same \(O(n)\) work yet have different auxiliary memory requirements.

## 8. What basic RAM does not model

Basic RAM is a useful model, but it does not fully reflect every cost of a modern computer.

### 8.1. Cache and locality

Processors typically have multiple levels of cache memory. Data accessed close together in time or address may be retained in cache, making subsequent accesses faster. Conversely, accessing data not in cache may require waiting to fetch it from main memory.

Basic RAM treats every access to a valid memory cell as having equal cost, so it cannot directly represent:

- Cache hits and cache misses.
- Cache line size.
- Data transfer costs between memory levels.
- Effects of contiguous vs. scattered data layout.
- Effectiveness of data prefetching.

Two algorithms with the same RAM operation count can have different actual running times because one accesses memory sequentially while the other accesses memory non-contiguously.

### 8.2. I/O model and external-memory data

When data is larger than main memory, the algorithm must exchange data with disk or storage devices. In the I/O model, cost is typically measured by the number of data block transfers between external memory and internal memory.

A common model uses:

- \(M\): number of elements or words that fit in internal memory.
- \(B\): number of elements in a transfer block.
- Reading or writing a block is counted as one I/O operation.

In this model, sequentially reading \(n\) elements may take \(\Theta(n/B)\) block transfers when data is laid out contiguously and internal memory is sufficient to process each block. An algorithm with few CPU operations but many random disk accesses can be significantly slower.

Therefore, when data is large and I/O cost dominates, the I/O model or external-memory model should be used instead of counting only RAM steps.

### 8.3. Parallelism and concurrency

Basic RAM describes a single processor executing a sequential instruction stream. It does not directly model multiple cores working together, synchronization, memory contention, or communication between processors.

For parallel algorithms, one must distinguish:

- **Work:** the total number of operations performed by all processors.
- **Span (critical-path length):** the length of the longest dependency path, i.e., the minimum number of steps along a sequential dependency chain.
- **Parallel time:** depends on work, span, number of processors, and communication model.

An algorithm with low work does not necessarily have low span. Therefore, sequential RAM results are insufficient to conclude parallel performance.

## 9. Choosing a model that fits the question

No cost model is best for every situation. Choose a model based on the dominant resource and the kind of data being processed.

| Question to answer | Appropriate model or measurement |
|---|---|
| Counting basic operations on machine-word data | RAM or word RAM |
| Processing integers of arbitrary length | Bit-cost or operand-length cost model |
| Evaluating cache accesses and data layout | Cache model or controlled empirical analysis |
| Processing data larger than main memory | I/O or external-memory model |
| Evaluating multiple processors | Parallel computation model, work, and span |
| Comparing actual time on a specific device | Benchmarking, together with environment description |

In practice, multiple models can be used for the same algorithm. For example, for sorting, one can analyze the number of comparisons in RAM, the number of block accesses in the I/O model, and the measured time on a real machine. Each result answers a different question.

## 10. RAM cost-analysis procedure

When analyzing an algorithm, the following steps can be used:

1. **Identify input size.** Is \(n\) the number of elements, characters, bits, vertices, or another quantity? If there are multiple parameters, list each separately.
2. **Choose the model.** Use unit-cost RAM, word RAM, bit cost, I/O, or a parallel model?
3. **List primitive operations.** State clearly which reads, writes, comparisons, arithmetic, and control operations are counted as constant.
4. **Check operand sizes.** Do numbers fit in one word? Can overflow occur? Must operations process a number of bits growing with the input?
5. **Count executions.** Analyze loops, branches, recursive calls, and data structure operations.
6. **Account for memory.** Separately record input space, auxiliary space, and peak space in words or bits.
7. **State model limitations.** If cache, I/O, or parallelism may dominate, explain why the RAM result does not capture the full cost.

A clear conclusion can be written as:

> In word RAM with \(w=\Theta(\log n)\)-bit words, assuming each array element fits in one word and word reads, writes, additions, and comparisons have constant cost, the array-summation algorithm takes \(\Theta(n)\) time and \(O(1)\) words of auxiliary space.

This statement specifies the model, word size, operation assumptions, measured resources, and result. If elements are multi-word integers, the analysis must be adjusted.

## 11. Common errors

- **Treating RAM as a specific physical computer.** RAM in algorithm analysis is an abstract model and does not fully capture cache, operating system, or hardware speed.
- **Assuming every arithmetic operation always takes \(O(1)\).** This holds only under the assumption that operands fall within the primitive operation range, typically a machine word.
- **Confusing \(O(1)\) array access with \(O(1)\) array search.** Reading a known location has constant cost; finding a location containing a value may require many reads.
- **Ignoring word size.** Without stating the number of bits per word and the value domain, one may inadvertently assume addresses or large integers fit in one word.
- **Equating element count with bit size.** An array of \(n\) numbers, each \(b\) bits, has total input data of size roughly \(nb\) bits.
- **Confusing total call count with stack memory.** Stack memory depends on the number of simultaneously active calls, usually tied to recursion depth.
- **Mixing input space and auxiliary space.** When reporting \(O(1)\) auxiliary space, one must state that the input storage region is excluded.
- **Ignoring I/O and cache.** An algorithm with few RAM operations can still be slow if it must transfer many data blocks or causes many cache misses.
- **Using sequential results to conclude about parallelism.** Work, span, processor count, and communication overhead must be analyzed.
- **Not stating assumptions when comparing algorithms.** Two results are directly comparable only when using compatible models, inputs, and cost units.

## 12. Self-check exercises

### Exercise 1: Reading an element or finding a value?

Given an array \(A\) with \(n\) elements. What is the RAM cost of the following two operations?

1. Reading \(A[25]\), assuming the index is valid.
2. Checking whether value \(x\) appears in the array by scanning from the start.

**Solution.** The first operation accesses a known address and thus has \(O(1)\) cost. The second operation may have to check all \(n\) elements, so worst-case time is \(O(n)\).

### Exercise 2: Summing long integers

An array has \(n\) integers, each with at most \(b\) bits. Why does an \(O(n)\) time conclusion require stating the model?

**Solution.** In word RAM, if each number fits in one word and adding two words has constant cost, the time can be \(O(n)\) word operations. If cost must be measured in bits, reading and adding \(b\)-bit numbers may require \(O(b)\) bit operations per element, leading to a simple bound of \(O(nb)\). The size of the intermediate sum must also be considered.

### Exercise 3: Binary search

Binary search on a sorted array of \(n\) elements. Each loop iteration performs a constant number of RAM operations and shrinks the search interval by roughly half. Determine the time and auxiliary memory of the iterative version.

**Solution.** After \(k\) iterations, the search interval size does not exceed \(n/2^k\). It takes \(O(\log n)\) iterations for the interval to have at most one element, so time is \(O(\log n)\). The iterative version only maintains a few indices and temporary variables, so it uses \(O(1)\) auxiliary words.

### Exercise 4: Recursion depth and memory

A recursive algorithm has maximum depth \(n\), with each stack frame holding a constant number of words. What is the order of stack memory?

**Solution.** At most \(n\) frames exist simultaneously along the deepest call path. Each frame uses \(O(1)\) words, so stack memory is \(O(n)\) words.

### Exercise 5: When is RAM not enough?

An algorithm processes a data file larger than main memory and performs many reads of blocks at scattered locations. Why might counting only RAM operations be insufficient?

**Solution.** Basic RAM treats memory cell access as constant cost and does not distinguish cache hits, cache misses, or disk accesses. For out-of-memory data, the number of block transfers between internal memory and external memory can dominate time. One should use the I/O model or external-memory model to count block reads and writes.

## 13. Conclusion

The RAM model provides an abstract computer to count basic operations and analyze the time and memory of sequential algorithms. The key assumption of basic RAM is that accessing a memory cell directly and executing a basic operation have constant cost.

Results are reliable only when assumptions match the data. If integers have arbitrary length, cost must be measured in bits or words. If cache, I/O, or multiple processors dominate performance, the corresponding model must be used. When presenting complexity, state the input size, computational model, set of basic operations, and memory counting method clearly so readers understand exactly what has been guaranteed.
