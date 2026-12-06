# Standardizing notation before comparing two algorithms

Two algorithms can be compared fairly only when we are measuring the same problem, the same input kind, the same notion of size, and the same cost model. If one analysis uses \(n\) as the number of elements while another uses \(n\) as the number of data bits, two Big-O expressions may look identical yet describe different quantities. If one algorithm is analyzed on sparse graphs while the other is analyzed on arbitrary graphs, conclusions can also be misleading.

**Standardizing notation** is the step of defining and unifying variable names, input size, encoding, data assumptions, analysis case, and measured resource before formulating or comparing cost functions. This step tells us whether two complexity expressions truly stand on the same footing.

This lesson belongs to the **Input Size and Encoding** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O costs, and experimental measurement. To evaluate a solution by input scale, we must describe data size and representation consistently before counting operations.

## Learning objectives

After this lesson, you can:

- Choose appropriate size variables for each type of input.
- Distinguish element count, data value, and data representation length.
- Standardize notation for arrays, graphs, matrices, strings, large integers, and query sets.
- Keep multiple parameters when a single size does not adequately describe the input.
- Compare two cost functions only when they use the same assumptions, model, and resource.
- Recognize false conclusions caused by changing notation, changing encoding, or omitting input cases.

## 1. Why standardize before analyzing?

Algorithm analysis usually ends with an expression like \(O(n)\), \(O(n\log n)\), or \(O(n^2)\). Yet the letter \(n\) does not carry a fixed meaning on its own. It can be:

- Number of elements in an array.
- Number of vertices of a graph.
- Number of characters in a string.
- Number of bytes of a file.
- Number of bits used to represent an integer.
- Number of queries to process.

Without defining \(n\), the statement "the algorithm runs in \(O(n)\)" lacks sufficient information for comparison.

Consider two ways of processing a positive integer \(x\):

- Algorithm A loops from 1 to \(x\), thus performing \(\Theta(x)\) steps.
- Algorithm B iterates over each bit of the binary representation of \(x\), thus performing \(\Theta(\log x)\) steps.

If we set \(n=x\), we describe A as \(\Theta(n)\) and B as \(\Theta(\log n)\). If we let \(b\) be the number of bits representing \(x\), then \(b=\Theta(\log x)\), so A costs \(\Theta(2^b)\) while B costs \(\Theta(b)\) on \(b\)-bit values. The two variable choices do not contradict each other; they describe the same algorithms in terms of two different input quantities.

Before comparing, answer:

1. Do the two algorithms solve the same specification?
2. Do they accept the same input format and the same validity conditions?
3. What quantity does the size variable in each expression represent?
4. How is the data encoded and stored?
5. Are we measuring time, memory, I/O, number of comparisons, or another resource?
6. Are we examining worst-case, best-case, average-case, expected, or amortized cost?

Only when the answers are compatible does comparing complexity expressions carry meaning.

## 2. Defining input size via amount of information

A general way to describe input size is to use the representation length of the data. Let \(\operatorname{enc}(x)\) be the bit string encoding input \(x\); we can define:

\[
N(x)=|\operatorname{enc}(x)|
\]

Representation length is usually an appropriate metric in bit-level analysis and complexity theory. In standard algorithm analysis, we also use more intuitive structural quantities such as element count \(n\), vertex count \(V\), or edge count \(E\).

Using only general encoding length is not always convenient. For example, for graphs, keeping \(V\) and \(E\) separate lets us see the effect of edge density. For a set of queries, keeping data size \(n\) and query count \(q\) separate helps account for preparation and query-processing costs.

The principle is to choose variables meaningful to the algorithm, state definitions clearly, and not change variable meanings midway through steps.

## 3. Notation conventions for common input forms

A consistent notation table makes calculations and conclusions easier to verify:

| Input form | Suggested symbol | Meaning |
| --- | --- | --- |
| Array, list | \(n\) | Number of elements |
| String | \(L\) or \(n\) | Number of characters, code points, or bytes; unit must be stated |
| Graph | \(V,E\) | Number of vertices and number of edges |
| Matrix | \(r,c\) | Number of rows and number of columns |
| Large integer | \(b\) | Number of bits in representation |
| Key set with bounded domain | \(k\) or \(U\) | Size of value domain or key universe |
| Query set | \(q\) | Number of queries |
| Threads or processors | \(p\) | Number of parallel processing units |
| Block-transferred data | \(B\) | Number of elements or bytes in one I/O block |
| Internal memory | \(M\) | Memory capacity in stated unit |

These are suggested conventions, not mandatory rules. One source may use \(n\) for vertex count or \(m\) for element count, as long as definitions are consistent. When comparing two sources, match definitions rather than assuming letters share the same meaning.

### Arrays and lists

For an array \(A\) with \(n\) elements:

\[
|A|=n
\]

If each element has fixed size \(w\) bytes, the data storage region has size approximately \(wn\) bytes, excluding management overhead or auxiliary buffers. If elements have variable lengths, element count \(n\) may not reflect total data volume; then total bytes or total element length must be added.

### Graphs

For a graph \(G=(V,E)\), keep separate:

- \(V\): number of vertices.
- \(E\): number of edges.

In a simple undirected graph, \(E\leq V(V-1)/2\), so \(E=O(V^2)\). Sparse graphs usually have edge counts on the same order as vertex counts, such as \(E=O(V)\). Dense graphs can have \(E=\Theta(V^2)\).

An algorithm traversing an adjacency list usually takes \(O(V+E)\) time. If we only write \(O(n)\), we obscure the impact of edge count. Simplifying to \(O(V)\) is valid only when stating an appropriate assumption, such as \(E=O(V)\).

### Matrices

For a matrix with \(r\) rows and \(c\) columns, the number of cells is:

\[
N=rc
\]

If the matrix is square of size \(n\times n\), the number of cells is \(n^2\). One should not call both row count and total cell count \(n\) in the same analysis if doing so makes expressions ambiguous.

### Strings and text

String length can be measured in bytes, code units, code points, or user-visible characters. These quantities are not necessarily equal in Unicode encodings.

For example, a non-ASCII character may require multiple bytes in UTF-8. If an algorithm traverses byte by byte, cost should be described in byte count \(B_s\). If an algorithm processes code points, code point count \(L\) must be used, while also counting decoding cost if applicable.

When comparing two text-processing algorithms, unify the length unit and handling of multi-byte characters, Unicode normalization, or variable-length strings.

## 4. Distinguishing numeric value from encoding length

This is one of the most important distinctions in numerical algorithm analysis.

For a positive integer \(x\), the number of bits in unsigned binary representation is:

\[
b=\lfloor\log_2 x\rfloor+1
\]

Therefore:

\[
b=\Theta(\log x)
\]

An algorithm taking \(O(x)\) steps is not a linear-time algorithm in input length \(b\). Because \(x\) can be on the order of \(2^b\), an \(O(x)\) cost can be \(O(2^b)\) in bit count.

### Example: loop by value and loop by bit count

~~~text
PROCESS-VALUE(x):
    i = 0
    while i < x:
        do_constant_work()
        i = i + 1
~~~

The loop executes \(x\) times. If the input is represented in binary and has \(b\) bits, time in \(b\) is \(\Theta(2^b)\) in cases where \(x\) has length \(b\) bits and a value near the maximum representable.

Meanwhile:

~~~text
PROCESS-BITS(x):
    for each bit in binary_representation(x):
        do_constant_work()
~~~

The loop executes \(b\) times, so it takes \(\Theta(b)\) time.

### Binary encoding and unary encoding

The same value \(x\) can be represented using different encodings:

- **Binary:** requires \(\Theta(\log x)\) bits.
- **Unary:** requires \(\Theta(x)\) symbols.

An algorithm running in \(O(x)\) can be linear in input length if the input is unary encoded, yet exponential in input length if binary encoded. Therefore, when saying a problem has a polynomial-time algorithm in input size, the input encoding is part of the definition.

### Bit length in arithmetic operations

In the simple RAM model, adding two numbers fitting in one machine word can be treated as \(O(1)\). For \(b\)-bit integers:

- Adding two numbers can require \(O(b)\) bit operations.
- Comparing two numbers can require \(O(b)\) bit operations in the basic model.
- Multiplying large integers incurs cost depending on the multiplication algorithm used; it should not be assumed \(O(1)\) by default.

If an algorithm processes numbers whose length grows with \(n\), omitting bit-level costs can substantially underestimate running time.

## 5. When one variable is insufficient: keeping multiple parameters

A common mistake is forcing every input into one variable \(n\) too early. If cost depends on multiple independent quantities, keep those quantities in the function.

### Graphs: \(V\) and \(E\)

Consider two graph traversal methods:

- Using an adjacency list: \(O(V+E)\).
- Using an adjacency matrix to check all pairs of vertices: \(O(V^2)\).

If the graph is sparse with \(E=O(V)\), the adjacency-list algorithm runs in \(O(V)\) time, whereas scanning the matrix still takes \(O(V^2)\). If the graph is dense with \(E=\Theta(V^2)\), both expressions are of order \(O(V^2)\).

Keeping \(V,E\) lets us see the difference by graph density. Writing only \(n\) can lose vital information.

### Data and query count: \(n\) and \(q\)

Suppose we need to answer \(q\) queries on a dataset of \(n\) elements:

- Linear scan per query: total time \(O(qn)\).
- Sort data once then binary search: \(O(n\log n+q\log n)\).
- Build a hash table then query: preparation time is usually expected linear, and each query is expected near constant under appropriate assumptions.

One cannot compare merely by writing "linear search \(O(n)\), binary search \(O(\log n)\)" if the actual goal is processing all \(q\) queries. Preparation cost and usage count must both be accounted for.

### Size and value domain: \(n\) and \(k\)

Counting sort can sort \(n\) integers belonging to a value domain of \(k\) possibilities in \(O(n+k)\) time and usually requires \(O(n+k)\) auxiliary memory under common implementations.

Merge sort takes \(O(n\log n)\) time in the comparison model.

If \(k=O(n)\), counting sort runs in \(O(n)\) time. If \(k\) is much larger than \(n\), the counting array can consume much time and memory. Writing only \(O(n)\) for counting sort while omitting \(k\) leaves out an assumption.

## 6. Standardizing encoding and data structures

Two algorithms can receive the same logical information yet use different storage methods. Representation affects data size, access cost, and conversion cost.

### Adjacency list and adjacency matrix

For a graph with \(V\) vertices and \(E\) edges:

- An adjacency list stores adjacent vertices, typically using \(O(V+E)\) memory.
- An adjacency matrix stores one cell per pair of vertices, using \(O(V^2)\) memory.

If the input data is already an adjacency matrix, reading the entire representation can take \(O(V^2)\) time even when the graph is sparse. If the input is an edge list, input data volume is usually proportional to \(V+E\).

When comparing two algorithms, determine:

- Do they receive the same representation or is there a conversion step?
- Is conversion cost counted?
- Is memory measured in elements, bytes, or machine words?
- Does the algorithm traverse the entire representation or only access a part?

### Strings and encoding

A string of \(L\) code points can occupy more than \(L\) bytes. If one algorithm runs linearly in bytes and the other runs linearly in code points, the two expressions can be compared directly only when the relationship between byte count and code point count is known in the data domain under consideration.

If data has already been decoded beforehand, decoding time may belong to the preparation phase. If the algorithm must decode on each processing pass, that cost must be included in the total function.

## 7. Unifying cases and averaging methods

Even when two algorithms use the same variable \(n\), we can still compare wrongly if one result is worst-case while the other is average-case.

Common analysis types:

- **Best case:** smallest cost among valid inputs of a given size.
- **Worst case:** largest cost among valid inputs of a given size.
- **Average case over inputs:** expectation over a defined input distribution.
- **Expected cost of a randomized algorithm:** fix the input, take expectation over random choices of the algorithm.
- **Amortized:** bound the total cost of a sequence of operations, then allocate cost across the sequence.

For example, quicksort can have expected \(O(n\log n)\) time with random pivot selection, yet worst-case time remains \(O(n^2)\). Merge sort has worst-case \(O(n\log n)\) time. If comparing worst-case guarantees, put two worst-case bounds side by side. If comparing expected times, state the corresponding distribution or randomization mechanism.

Amortized \(O(1)\) cost for appending to a dynamic array also cannot be placed directly alongside worst-case \(O(n)\) time of a single append without stating whether a single operation or a sequence of operations is being compared.

## 8. Standardizing resources and measurement units

A complexity expression always describes a specific type of resource. Before comparing, unify the resource:

- Time or number of operations.
- Auxiliary memory or peak memory.
- Number of comparisons.
- Number of I/O block transfers.
- Work and span in the parallel model.
- Throughput or latency in experimental measurements.

For instance, algorithm A takes \(O(n\log n)\) time yet needs \(O(n)\) auxiliary memory. Algorithm B takes \(O(n^2)\) time yet needs only \(O(1)\) auxiliary memory. One cannot conclude which algorithm is better for all cases from a single resource. The decision depends on the system's time limits, memory limits, and input scale.

Units must also be clear:

- \(B\) can be bytes per I/O block or elements per block; it must be defined.
- \(M\) can be bytes or elements fitting in memory.
- Memory can be bytes, machine words, or elements.
- Wall-clock time can be nanoseconds, milliseconds, or seconds.

Do not add or compare quantities with different units without converting or constructing a compatible model.

## 9. Procedure for standardizing before comparing two algorithms

Establish a common specification before placing two Big-O expressions on the scale:

1. **Unify the specification:** confirm both algorithms solve the same problem and must return the same type of result.
2. **Unify the input domain:** record preconditions such as sorted data, connected graph, non-negative weights, or bounded key domain.
3. **Define sizes:** choose \(n\), \(V,E\), \(r,c\), \(L,b,q\), or a suitable parameter set; write the meaning and unit of each variable.
4. **State the encoding:** specify whether data is represented as arrays, lists, matrices, byte strings, binary integers, or another form.
5. **Unify the model:** specify RAM, bit model, I/O, or parallel; state which operations count as elementary.
6. **Unify the case:** both are worst-case bounds, both are expected under corresponding assumptions, or both use another matching analysis type.
7. **Unify the resource:** compare time with time, memory with memory, or quantities properly converted.
8. **Write the full cost function:** keep independent parameters before applying assumptions like \(E=O(V)\) or \(k=O(n)\).
9. **Simplify under identical assumptions:** drop constants and lower-order terms only after functions have been placed on the same footing.
10. **Check practical scale:** if making an implementation decision, also measure wall-clock time, memory, and I/O on representative data.

## 10. Synthesis example: comparing two graph traversals

Suppose two programs both traverse from a source vertex and visit reachable vertices:

- Program A uses an adjacency list.
- Program B uses an adjacency matrix.

We standardize the input as graph \(G=(V,E)\), with the same vertex set, same edge set, and same edge-direction condition.

In an adjacency list, each vertex is enqueued at most once and each edge is examined a constant number of times. Time is \(O(V+E)\). Graph representation memory is \(O(V+E)\).

In an adjacency matrix, to find vertices adjacent to a current vertex, the program must scan a row of \(V\) cells. Across at most \(V\) vertices, time is \(O(V^2)\). Representation memory is \(O(V^2)\).

If the graph is sparse with \(E=O(V)\):

\[
T_A=O(V), \qquad T_B=O(V^2)
\]

If the graph is dense with \(E=\Theta(V^2)\):

\[
T_A=O(V^2), \qquad T_B=O(V^2)
\]

Both programs solve the same problem yet have different costs depending on edge density and data representation. If comparing only with variable \(n\) without stating what \(n\) is, it is easy to miss the condition that decides the result.

## 11. Common standardization mistakes

- **Using the same letter with different meanings:** \(n\) in the first source is element count, while in the second source it is bit count. Compare definitions, not variable names.
- **Using value instead of representation length:** an \(O(x)\) algorithm in numeric value can grow exponentially in the bit count of \(x\).
- **Dropping independent parameters:** writing \(O(V)\) for an algorithm depending on \(V+E\) without an assumption on \(E\).
- **Forgetting value domain:** counting sort depends on both \(n\) and \(k\), not just \(n\).
- **Failing to unify string units:** byte count and Unicode character count can differ.
- **Omitting conversion cost:** converting a matrix to an adjacency list or decoding strings can take time and memory.
- **Comparing across different cases:** a worst-case bound cannot be placed next to an expected time without explanation.
- **Comparing across different resources:** time and memory are two different quantities.
- **Simplifying too early:** applying \(E=O(V)\) or \(k=O(n)\) before confirming data satisfies the assumption.
- **Using benchmarks in place of definitions:** measured figures cannot by themselves define size variables or the cost model.

## Conclusion

Standardizing notation is the prerequisite for meaningful complexity comparisons. Before comparing two algorithms, unify the problem, input domain, size variables, encoding, computation model, analysis case, and measured resource. For multi-dimensional inputs, keep multiple parameters such as \(V,E\), \(n,q\), or \(n,k\) until clear assumptions justify simplification.

Once quantities have been standardized, cost functions can be compared on a solid basis. This avoids confusion between values and encoding lengths, between sparse and dense graphs, between worst-case and expected time, and between time and memory. If a solution must be chosen for a real system, combine theoretical conclusions with experimental measurements on the actual data types and expected scale.
