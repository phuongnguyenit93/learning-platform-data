# Determining input size from its representation

When analyzing an algorithm, we often write the running time as \(O(n)\), \(O(n\log n)\), or \(O(n^2)\). Those notations are meaningful only when we state clearly what quantity \(n\) measures. For an array, \(n\) may be the number of elements. For a graph, we often need both the number of vertices \(V\) and the number of edges \(E\). For a very large integer, the number of digits or the number of bits used to represent it is the quantity that directly reflects the amount of data the algorithm receives.

Therefore, input size must be determined from **how the input is encoded and supplied to the algorithm**. An object with a very large value can still have a short representation; conversely, an object with a simple structure can require a lot of data to describe. Choosing the right input size helps us accurately evaluate an algorithm's time, memory, lower bounds, and scalability.

## 1. Input size is the length of the representation

Let \(x\) be the input object and \(\operatorname{enc}(x)\) be the string of symbols used to represent that object. In the bit-level computation model, the input size is:

\[
m(x)=|\operatorname{enc}(x)| \quad \text{(measured in bits).}
\]

If data is measured in bytes, we can use the number of bytes \(b\). Because one byte has 8 bits, \(m=8b\). The factor of 8 does not change the asymptotic order, but the unit of measurement still needs to be stated clearly when comparing experimental figures or I/O costs.

With an alphabet of a fixed number of symbols, each symbol requires a constant number of bits to encode. Thus, the string length in symbols and in bits differs only by a constant factor. With practical formats such as UTF-8, a Unicode character may occupy multiple bytes; when an algorithm reads a file, the number of bytes is usually the appropriate quantity to describe the amount of data passed in.

We need to distinguish the following quantities:

- **Value of the data**: for example, the integer \(x=10^9\).
- **Number of objects**: for example, an array with \(n\) elements.
- **Representation length**: the number of bits, bytes, or symbols actually needed to encode the data.

These three quantities may be related to one another, but they cannot be assumed by default to be the same. In a problem, \(n\) may denote the number of elements, while \(m\) denotes the total number of input bits. Always define each symbol before writing a complexity function.

## 2. The same value with different encodings produces different sizes

Consider a non-negative integer \(x\).

- In binary, the number of bits needed to represent \(x>0\) is \(\lfloor\log_2 x\rfloor+1\). The number 0 requires at least one bit by standard convention. Thus, the binary representation length is \(\Theta(\log(x+1))\), with separate handling for \(x=0\).
- In decimal, the number of digits of \(x>0\) is \(\lfloor\log_{10}x\rfloor+1\), which is also in \(\Theta(\log(x+1))\).
- In unary (unary encoding), we use one symbol repeated \(x\) times, possibly accompanied by a terminating symbol. The length is \(\Theta(x)\).

For example, the number \(1\,000\,000\,000\) requires about 30 bits in binary, but requires one billion symbols if encoded in unary. The two representations describe the same numeric value but differ drastically in length.

Suppose an algorithm executes a loop \(x\) times. Its running time is \(O(x)\) iterations. If the input encodes \(x\) in binary and \(m=\Theta(\log x)\), then \(x\) can be as large as \(2^{\Theta(m)}\). In that case, \(O(x)\) is exponential time in the input length \(m\). If the input is encoded in unary, we have \(m=\Theta(x)\), so the same algorithm runs in \(O(m)\) time.

This is why we cannot conclude that an algorithm is polynomial merely by looking at a formula in terms of a numeric value. We must convert the formula into terms of the input encoding length.

### Connection to pseudo-polynomial algorithms

A dynamic programming algorithm for the subset sum problem may run in \(O(nS)\), where \(n\) is the number of integers and \(S\) is the target value. If \(S\) is given in binary, representing \(S\) alone requires only \(\Theta(\log S)\) bits. Therefore, the running time \(O(nS)\) can grow exponentially in the number of bits used to write \(S\), even though the formula looks polynomial in \(n\) and \(S\).

We call this **pseudo-polynomial** time: polynomial in the numeric value of one or more parameters, but not necessarily polynomial in the total encoding length. Such an algorithm can be very useful when the numeric values are small, but when evaluating theoretical complexity one must account for how they are represented.

## 3. How to determine the size for an input format

When encountering a new problem, perform the following steps in order:

1. **Identify the object being described.** Is the input a string, array, set of numbers, graph, matrix, rational number, or another structure?
2. **Read the encoding rules.** Are the fields written in binary, decimal, characters, fixed-length numbers, or variable-length encoding? Is the data compressed?
3. **Name the structural parameters.** For example: number of elements \(n\), number of vertices \(V\), number of edges \(E\), dimensions \(r,c\), number of non-zero coefficients \(k\).
4. **Count the data part and the descriptive part.** Account for the lengths of values, indices, element counts, delimiters, headers, and length metadata when they have an impact.
5. **Write the size in terms of the parameters.** If there are multiple independent quantities, keep them separate in the expression instead of arbitrarily collapsing them into one variable.
6. **State the model of computation.** Analyzing by bits, by machine words, by comparisons, or by data block transfers can yield different results.

In asymptotic analysis, some constant-size formatting parts can be ignored. However, a number of delimiters that grows with \(n\), or index lengths that grow with \(\log n\), can form a significant component and must be counted.

## 4. Common data types

### 4.1. Strings and arrays

A string consisting of \(n\) symbols from a fixed alphabet has length \(\Theta(n)\) symbols. If each symbol uses a fixed number of bits, the size in bits is also \(\Theta(n)\).

For an array of \(n\) numbers with a fixed width of \(w\) bits, the data part occupies:

\[
m=\Theta(nw)\text{ bits}.
\]

If \(w\) is a constant of the format, we usually simplify this to \(\Theta(n)\). For example, an array of 1,000 32-bit integers has 32,000 bits of data, equivalent to 4,000 bytes, excluding file headers and formatting overhead.

If the numbers have variable length, let \(b_i\) be the number of bits representing the \(i\)-th element. Then:

\[
m=\Theta\left(\sum_{i=1}^{n} b_i + h + d\right),
\]

where \(h\) is the number of bits used for headers or element-count information, and \(d\) is the cost of separating and identifying boundaries between elements. If each element has at most \(L\) bits and the separation cost is constant per element, we get the upper bound \(O(nL+n+\log n)\).

For Unicode strings, one must distinguish the number of code points, the number of characters visible to the user, and the number of bytes in the file. An accented character or a symbol may be composed of multiple code points; UTF-8 also uses a variable number of bytes. If the algorithm reads the file byte by byte, use the number of bytes. If the algorithm processes code points after decoding, state the number of code points and the decoding cost clearly.

### 4.2. Large integers and signed numbers

For an integer \(x\), the binary representation length grows as \(\log(|x|+1)\), not linearly with the value \(|x|\). For signed numbers, the sign or sign bit adds only a constant amount of information; hence the asymptotic order remains \(\Theta(\log(|x|+1))\).

If the input consists of \(n\) integers \(a_1,\ldots,a_n\), let \(b_i\) be the number of bits needed for \(a_i\). The size of the numeric data part is approximately:

\[
m=\Theta\left(\sum_{i=1}^{n} b_i\right),
\]

excluding headers and delimiters. If all numbers have at most \(L\) bits, \(O(nL+n)\) can be used as a simple upper bound.

This also affects operations. Adding two \(L\)-bit integers takes time proportional to \(L\) in the basic bit model. Comparing two large integers may also require inspecting up to \(L\) bits. When analyzing an algorithm that sorts \(n\) numbers, merge sort performs \(O(n\log n)\) comparisons; when each comparison costs at most \(O(L)\) bits, we have an upper bound of \(O(nL\log n)\) bit operations. If each number fits in a single machine word and the model allows comparing a word in constant time, the cost is usually written as \(O(n\log n)\) word operations.

### 4.3. Graphs

A graph with \(V\) vertices and \(E\) edges can be stored using different structures.

| Representation | Main data | Typical size |
|---|---|---|
| Adjacency matrix | One cell for each pair of vertices | \(\Theta(V^2)\) bits for an unweighted graph |
| Adjacency list | List of adjacent vertices for each vertex | \(\Theta(V+E\log V)\) bits with binary index encoding and simple delimiters |
| Edge list | Two vertex indices for each edge | \(\Theta(E\log V)\) bits, plus header and information needed to describe isolated vertices |

In an adjacency list, each vertex needs a list boundary and each edge endpoint needs an index of \(\Theta(\log V)\) bits. For an undirected graph, each edge usually appears twice in the adjacency list; the factor of 2 does not change the asymptotic order. The exact formula also depends on whether the format explicitly records isolated vertices, weights, and labels.

An adjacency matrix uses \(\Theta(V^2)\) cells, even when the graph is very sparse. An adjacency list uses an amount of data proportional to the number of vertices and edges, so it is usually more economical for sparse graphs.

When analyzing BFS or DFS on an adjacency list, we usually write \(O(V+E)\) operations on machine words: each vertex and each edge list is traversed a constant number of times. If measured in bits, a vertex index has \(\Theta(\log V)\) bits and reading the data may carry an extra factor related to the index length. The two ways of writing do not contradict each other; they are using different cost units.

### 4.4. Numeric matrices and sparse data

A matrix with \(r\) rows and \(c\) columns, with each entry using \(w\) bits, has data size \(\Theta(rcw)\) bits. If \(w\) is fixed, the size is \(\Theta(rc)\).

If a sparse matrix has only \(k\) non-zero entries, we can store triples consisting of row index, column index, and value. With binary indices, the index part needs about \(\Theta(\log r+\log c)\) bits per non-zero entry. If the value needs \(w\) bits, the size of the sparse representation has the form:

\[
\Theta\big(k(\log r+\log c+w)\big)
\]

plus header cost. When \(k\) is much smaller than \(rc\), the sparse representation can save significant memory and I/O. If the algorithm converts sparse data into a full matrix before processing, the post-conversion memory cost again depends on \(rc\).

### 4.5. Rational numbers and polynomials

A rational number is represented by a numerator \(p\) and a denominator \(q\) (with \(q\ne0\)). The encoding length depends on the number of bits of both numbers:

\[
m=\Theta\big(\log(|p|+1)+\log(|q|+1)\big),
\]

with the same convention for handling 0 and signs as above. Two fractions with the same mathematical value can have different representation lengths; for example, \(1/2\) and \(1000/2000\) represent the same value but use different numbers of bits. If fractions are normalized by reducing them, the length can decrease, but the cost of finding the greatest common divisor must also be counted in the algorithm analysis.

For a polynomial of degree \(d\), the **dense** representation records all coefficients from degree 0 to degree \(d\), including zero coefficients. If each coefficient uses at most \(L\) bits, the size of the coefficient part is \(O((d+1)L)\). The **sparse** representation records only the \(k\) pairs of exponents and non-zero coefficients. In that case, besides coefficient length, each exponent requires about \(\Theta(\log(d+1))\) bits. Therefore, the size of a polynomial depends on how it is stored and the number of non-zero coefficients, not solely on its degree.

## 5. Concrete size calculation examples

### Example 1: An array of variable-length integers

Suppose the input consists of four non-negative integers: \(3,7,1024,5\), written in binary, with delimiters between the numbers.

- \(3\) requires 2 bits.
- \(7\) requires 3 bits.
- \(1024\) requires 11 bits.
- \(5\) requires 3 bits.

The numeric data part has a total of \(2+3+11+3=19\) bits. The actual file may also contain delimiters, element counts, or headers. If the format uses a delimiter with constant cost per element, this overhead is \(O(n)\), in this example with \(n=4\).

If we only say "an array with 4 elements", we have accurately described the element count but have not fully described the bit size of the data.

### Example 2: Sparse and dense graphs

Consider two graphs both with \(V=10\,000\) vertices:

- The first graph has \(E=12\,000\) edges. An adjacency list needs about \(V\) list boundaries and \(2E\) vertex indices. Each index needs about \(\lceil\log_2 V\rceil\) bits, so the main data part has order \(\Theta(V+E\log V)\).
- The second graph has a number of edges close to \(V(V-1)/2\). An adjacency matrix still requires \(\Theta(V^2)\) bits; an adjacency list also has a number of adjacency entries proportional to \(E\), so the size advantage of the adjacency list diminishes.

When choosing an algorithm, we need to know \(V,E\), and the storage structure. An \(O(V+E)\) algorithm on an adjacency list may suit a sparse graph; an algorithm that scans the entire matrix has \(O(V^2)\) cost, which is more suitable when the data is already stored as a matrix or the graph is dense.

### Example 3: Compressed data

Suppose a file describes a string of \(N\) identical characters using a "character, repeat count" pair. If \(N\) is written in binary, the repeat count representation needs only \(\Theta(\log N)\) bits. The decompressed string, however, has length \(\Theta(N)\).

If the algorithm operates directly on the compressed representation, the input size is the length of the compressed file. If the algorithm decompresses first and then processes, both the decompression cost and the memory for the expanded data must be counted. An algorithm that must output all \(N\) characters also requires at least \(\Omega(N)\) time in a model where each output character takes constant time, even though the input file has only \(O(\log N)\) bits.

Therefore, for compressed data, distinguish **representation size**, **decompressed size**, and **output size**. Never conflate these three quantities.

## 6. Choosing an appropriate computation model

Input size tells us the amount of information to process, while the computation model tells us at what level we count operation costs.

### Bit model

In the bit model, operations are counted in terms of bit operations. This is the appropriate model when processing large integers, rational numbers, long strings, or when data reading and writing costs matter. Adding two \(L\)-bit numbers cannot be assumed by default to take constant time; the algorithm must process their bits.

### Word-RAM model

In the word-RAM model, memory is divided into words of \(w\) bits and certain operations on a single word are counted as constant time. This model is convenient for arrays, hash tables, and graphs when the indices or values to be processed fit in one word.

When using this model, state the assumption about \(w\). Typically, \(w\) must be large enough to hold addresses and the values the algorithm manipulates; in many analyses, we assume values lie in a range representable by a single word with \(w=\Theta(\log m)\) or a corresponding relationship over the value range. If an integer spans multiple words, operations on it no longer automatically have constant cost.

### I/O model

When data resides on disk or a storage device, the cost of reading and writing by blocks can be more important than CPU operation counts. If each block holds \(B\) bytes and the input has \(b\) bytes, sequentially reading the entire input alone requires about \(\lceil b/B\rceil\) block transfers, not counting intermediate reads and writes. Thus, the same algorithm can have low CPU time yet high I/O if it accesses data non-contiguously.

### Parallel algorithms and data volume

In parallel analysis, we often care about total work, depth or critical path (span), number of processors, and memory bandwidth. The encoding still determines how much data must be distributed to the processors. For example, a dense matrix may require transferring \(\Theta(V^2)\) elements, whereas an edge list of a sparse graph only requires transferring data proportional to \(V+E\) items. Parallel time analysis needs to account for limits imposed by reading, writing, and transferring data, not just independent arithmetic operations.

## 7. Input size and lower bounds

In a sequential processing model, if an algorithm needs to distinguish inputs that can differ at any single bit, the worst case may force it to read \(\Omega(m)\) bits. Similarly, if the requirement is to output a result of \(L\) bits and each output bit requires at least one write operation, the output time has a lower bound of \(\Omega(L)\).

These are lower-bound arguments based on the amount of information that must be read or written. Not every algorithm has to read every bit of the input in all cases: an algorithm may stop early once it finds the answer, or only access part of a structure. Therefore, when using a data-reading lower bound, clearly state the problem and why unread information could still change the result.

Representation size also helps explain why an algorithm cannot be faster than the output size in some problems. If the output size is much larger than the input, the time to generate the output can dominate the entire running time.

## 8. Common mistakes

- **Using the numeric value instead of the encoding length.** An \(O(x)\) loop is not automatically linear in the input if \(x\) is given in binary.
- **Counting only the number of elements.** With variable-length integers, one must count the bits of each element or use an upper bound based on the maximum length.
- **Forgetting the representation structure.** An adjacency matrix and an adjacency list of the same graph have different sizes.
- **Ignoring indices and headers.** In large data, count fields, indices, and delimiters can create a cost that grows with the number of elements.
- **Equating characters with bytes.** Variable-length encoding formats may use multiple bytes for one character.
- **Confusing compressed size with expanded size.** A short representation can describe a very large object.
- **Failing to state the computation model.** \(O(n)\) word operations and \(O(n)\) bit operations do not necessarily have the same actual cost.
- **Collapsing independent parameters too early.** For graphs, matrices, or sparse data, keeping \(V,E\), \(r,c\), or \(k\) separate usually yields a more accurate analysis.

## 9. Procedure for presenting an algorithm analysis

A clear analysis should state:

1. The input format and encoding.
2. The structural parameters, such as \(n\), \(V,E\), \(r,c\), or \(k\).
3. The representation length in bits or bytes, along with the assumptions used to simplify it.
4. The cost model: bit, machine word, comparison, or I/O.
5. Time and memory functions in terms of those parameters.
6. If needed, the relationship between structural parameters and total encoding length.

For example, instead of writing "BFS runs in linear time", write: "For a graph stored as an adjacency list, BFS performs \(O(V+E)\) word operations. Each vertex index requires \(O(\log V)\) bits; the bit representation size depends on how the lists and header fields are encoded." This phrasing clearly states which quantity is being counted and which assumptions make the analysis valid.

## 10. Self-check

**Question 1.** A positive integer \(x\) is input in binary. According to what quantity does its representation length grow?

**Answer:** \(\Theta(\log x)\) bits. Therefore, an algorithm running in \(O(x)\) may take exponential time in the representation length.

**Question 2.** An array has \(n\) integers, each using exactly 64 bits. What is the size of the data part?

**Answer:** \(64n\) bits, equivalent to \(8n\) bytes, excluding headers and formatting.

**Question 3.** Why can we not use only \(V\) to fully describe the size of a graph?

**Answer:** The number of edges \(E\) and the representation significantly affect the amount of data. An adjacency matrix requires \(\Theta(V^2)\) cells, while an adjacency list depends on both \(V\) and \(E\).

**Question 4.** A compressed string has length 100 bytes but decompresses into one billion characters. When analyzing an algorithm, which sizes must be recorded?

**Answer:** One must distinguish the 100 bytes of the compressed representation, the one billion characters of the decompressed data, and the output size if the algorithm generates that string. The costs of decompression, storage, and output depend on each respective size.

**Question 5.** When can comparing two integers be considered constant time?

**Answer:** When a model such as word-RAM has been chosen and it is assumed that each number fits in one machine word, while comparing a single word is counted as constant. In the bit model or with multi-word integers, the cost can grow with the representation length.

---

Input size is the foundation of all complexity analysis. Always start from the actual representation, count the amount of information that needs to be stored or transmitted, and only then choose parameters and a cost model. When you do so, conclusions about time, memory, lower bounds, and scalability will have a clear basis.
