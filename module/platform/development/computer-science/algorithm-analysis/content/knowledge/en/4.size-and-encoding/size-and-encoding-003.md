# Parameters n, m, and k and why they cannot always be collapsed into one variable

*Chapter: Input Size and Encoding*

When analyzing algorithms, we often use \(n\) to represent input size. This notation is convenient when a problem has a single main scale quantity, such as an array of \(n\) elements. However, many problems have multiple independent size dimensions: two arrays of lengths \(n\) and \(m\), a matrix with \(n\) rows and \(m\) columns, a graph with \(V\) vertices and \(E\) edges, or a text of length \(n\) searched with a pattern of length \(m\).

In such cases, replacing every quantity with a single letter \(n\) can obscure the structure of the problem. An algorithm may be linear in one parameter yet quadratic in another; one parameter may be the number of elements, while another is the value range, the number of queries, or the output size. Keeping parameters separate helps describe costs accurately, identify which assumptions are being used, and compare algorithms across many forms of input.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O costs, and experimental measurement. Within that scope, properly identifying the parameters \(n\), \(m\), \(k\) and the relationships between them is the first step toward building a reliable cost model.

## 1. The symbols n, m, k do not have fixed meanings

\(n\), \(m\), \(k\) are merely mathematical variable names. There is no universal rule stating that \(n\) is always the number of elements, \(m\) is always the number of edges, or \(k\) is always the number of groups. The meaning of each symbol must be defined according to the problem.

Some common usages:

| Symbol | Can represent | Example |
|---|---|---|
| \(n\) | Number of elements, number of vertices, text length, number of records | An array of \(n\) elements |
| \(m\) | Number of elements of a second input, number of edges, number of columns, pattern length | A matrix with \(m\) columns |
| \(k\) | Number of groups, number of queries, number of distinct values, alphabet size, number of choices | There are \(k\) keys or \(k\) queries |

These are examples of roles, not mandatory conventions. One source may use \(V,E\) for graphs, \(N,M\) for matrix dimensions, or \(q\) for query counts. What matters is defining each symbol before using it and keeping its meaning consistent throughout the analysis.

### 1.1. Describing the input using multiple quantities

Suppose an algorithm takes two lists:

- The first list has \(n\) elements.
- The second list has \(m\) elements.

We can express the running time as \(T(n,m)\). This notation explicitly states that the algorithm depends on both lengths.

If we only write \(T(n)\), the reader does not know whether \(m\) is fixed, equal to \(n\), bounded by \(n\), or able to grow independently. An asymptotic conclusion is meaningful only when the parameters and the relationships between them are clear.

### 1.2. A parameter may not be the number of elements

For a frequency counting problem, \(n\) may be the number of input values while \(k\) is the number of distinct values that can appear. For string processing algorithms, \(n\) and \(m\) may be the text and pattern lengths; \(k\) may be the alphabet size. For graph problems, \(V\) and \(E\) are the number of vertices and edges, respectively.

Distinguishing these roles is very important because different parameters often govern different parts of an algorithm. A loop may run \(n\) times, while each iteration must scan \(k\) groups; a data structure may need memory proportional to \(k\), even though the input has \(n\) elements.

## 2. Multivariable cost functions

With one parameter, we usually write \(T(n)\). With multiple independent parameters, keep them in the function:

\[
T(n,m,k)
\]

This is a cost function in three quantities. An example:

\[
T(n,m,k)=3n+2m+5k+nm
\]

If \(n,m,k\) can vary independently, one cannot arbitrarily replace \(m\) and \(k\) with \(n\). A simple upper bound for the expression above is \(O(n+m+k+nm)\), though it can be simplified further when specific relationships between parameters are known.

### 2.1. Multivariable asymptotic notation

When writing:

\[
T(n,m)=O(f(n,m))
\]

we mean that there exists a constant \(c>0\) and a sufficiently large domain of the parameters such that:

\[
T(n,m)\le c\,f(n,m)
\]

within the domain under consideration. The constant \(c\) must not depend on \(n\) or \(m\). Similarly, \(\Omega(f(n,m))\) is a lower bound and \(\Theta(f(n,m))\) is a tight bound when both the upper and lower bounds hold on the stated domain.

With multiple variables, the parameter domain must be stated clearly. For example, an algorithm that only accepts inputs satisfying \(1\le m\le n\) can have a bound stated on that domain. One should not take a conclusion that holds when \(m\le n\) and apply it to all independent pairs \(n,m\).

### 2.2. Sums, products, and maxima

Some common expressions:

| Expression | Typical interpretation |
|---|---|
| \(O(n+m)\) | Linear processing of two parts of data |
| \(O(nm)\) | For each element of the first part, examine the entire second part |
| \(O(n+m+k)\) | Processing three separate datasets |
| \(O(nmk)\) | Three nested loops or a three-dimensional computation |
| \(O(\max(n,m))\) | Cost proportional to the larger dimension |
| \(O(\log n+\log m)\) | Halving processes along each parameter |

For \(n,m\ge0\), we have:

\[
n+m\le 2\max(n,m)
\]

and:

\[
\max(n,m)\le n+m
\]

Therefore, \(O(n+m)\) and \(O(\max(n,m))\) are equivalent ways of writing the same asymptotic order on this domain. However, \(O(nm)\) is not equivalent to \(O(n+m)\); the product can grow much faster when both parameters grow together.

### 2.3. An upper bound is not automatically a tight bound

If an algorithm performs \(n+m\) operations, we can say \(O(n+m)\). To say \(\Theta(n+m)\), we must prove that the algorithm actually performs at least an amount of operations proportional to \(n+m\) on the input domain under consideration.

Similarly, an algorithm with \(O(nm)\) time does not necessarily take \(\Theta(nm)\). That upper bound might not be tight, or a conditional branch might cause many cases to terminate early. Distinguish upper bounds, lower bounds, and tight bounds.

## 3. Why should we not collapse all sizes into one variable?

Collapsing parameters can make an expression shorter, but it often loses information about input structure and applicability conditions.

### 3.1. Two sizes can grow independently

Suppose \(n\) is the number of records in file A and \(m\) is the number of records in file B. What can happen is:

- \(n=10\), \(m=1\,000\,000\).
- \(n=1\,000\,000\), \(m=10\).
- \(n=m=100\,000\).

If the algorithm runs in \(O(nm)\) time, these three cases have significantly different costs. Changing both into a single variable without stating the mapping loses the ability to distinguish them.

### 3.2. Collapsing by sum can lose precision

Let \(N=n+m\). Then:

\[
nm\le \frac{(n+m)^2}{4}=\frac{N^2}{4}
\]

Therefore \(O(nm)\) can be bounded above by \(O(N^2)\). However, \(O(N^2)\) can be much looser: if \(n=1\) and \(m=N-1\), the product is only of order \(O(N)\), whereas the \(O(N^2)\) bound fails to show this.

Conversely, if an algorithm scans both lists once, \(O(n+m)\) describes the work more accurately than writing \(O(N)\), even though the two have the same order when \(N=n+m\). Keeping the original parameter names helps the reader see where the work comes from.

### 3.3. One parameter can dominate another part

For example, an algorithm builds a counting table from \(n\) values lying in the range \(0,\ldots,k-1\):

- Reading and processing the values: \(O(n)\).
- Initializing the counting table of \(k\) cells: \(O(k)\).
- Memory of the table: \(O(k)\).

Total time is \(O(n+k)\), and auxiliary memory is \(O(k)\). If we collapse \(n\) and \(k\), it becomes hard to see that a short input can still require a large table when the value range \(k\) is wide.

## 4. Collapse parameters only when a relationship is proven

A multivariable expression can be simplified if the problem or specification provides a relationship between the parameters. That relationship must be stated clearly, not guessed from examples.

### 4.1. Case \(m=n\)

If two arrays always have the same length, we can set \(m=n\). Then:

\[
O(n+m)=O(2n)=O(n)
\]

and:

\[
O(nm)=O(n^2)
\]

The substitution is valid because \(m=n\) is a condition of the problem.

### 4.2. Case \(m\le n\)

If \(m\le n\), we have:

\[
n+m\le 2n
\]

so \(O(n+m)\) can be simplified to \(O(n)\). However, from \(m\le n\) one cannot conclude \(nm=\Theta(n^2)\). We only have \(nm\le n^2\), meaning \(O(nm)\) can be bounded above by \(O(n^2)\). If \(m\) is much smaller than \(n\), the two expressions differ considerably.

### 4.3. Case where \(k\) is constant

If \(k\) is bounded by a constant independent of the input, \(O(n+k)\) simplifies to \(O(n)\). If \(k\) is merely "usually small" in test data without a fixed bound in the specification, \(k\) must not be dropped from the asymptotic analysis.

### 4.4. Relationships due to problem structure

For a simple undirected graph with \(V\) vertices:

\[
0\le E\le \frac{V(V-1)}{2}
\]

Therefore \(E=O(V^2)\). If the graph is assumed to be sparse with \(E=O(V)\), we can simplify \(O(V+E)\) to \(O(V)\). But without a sparsity assumption, the adjacency list space must still be described as \(O(V+E)\).

Another common relationship in string matching is \(m\le n\), if we only consider cases where the pattern is no longer than the text. This condition allows some simplifications, but does not mean \(m\) equals \(n\).

## 5. Example 1: two non-square matrices

Consider matrix multiplication:

- Matrix \(A\) has \(n\) rows and \(m\) columns.
- Matrix \(B\) has \(m\) rows and \(k\) columns.
- Result \(C=A\times B\) has \(n\) rows and \(k\) columns.

The multiplication is valid because the number of columns of \(A\) equals the number of rows of \(B\).

With standard matrix multiplication:

~~~python
def nhan_ma_tran(A, B, n, m, k):
    C = [[0 for _ in range(k)] for _ in range(n)]
    for i in range(n):
        for j in range(k):
            for t in range(m):
                C[i][j] += A[i][t] * B[t][j]
    return C
~~~

The three loops have iteration counts \(n\), \(k\), and \(m\), respectively. Each triple \((i,j,t)\) performs a fixed number of arithmetic operations in the floating-point or fixed-size integer model. Therefore:

\[
T(n,m,k)=\Theta(nmk)
\]

Data sizes:

| Component | Number of elements |
|---|---:|
| Matrix \(A\) | \(nm\) |
| Matrix \(B\) | \(mk\) |
| Result matrix \(C\) | \(nk\) |

If both inputs and the result matrix are stored, the total number of cells is \(\Theta(nm+mk+nk)\). If only auxiliary memory beyond the output is considered, the implementation above requires loop and temporary variables, while matrix \(C\) is the output.

Only when the matrices are square and all three dimensions are equal, i.e., \(n=m=k\), do we write the time as \(\Theta(n^3)\). If \(n=100\), \(m=10\,000\), \(k=20\), replacing all with a single \(n\) obscures the actual size of the computation.

## 6. Example 2: graphs with vertex count and edge count

Graphs are usually described by:

- \(V\): number of vertices.
- \(E\): number of edges.

These two parameters cannot always substitute for each other. A graph with many vertices but few edges is very different from a graph with a similar number of vertices but nearly all possible edges.

### 6.1. Graph representations

With an adjacency list, each vertex has a list of adjacent vertices:

\[
S_{\text{adjacency list}}=O(V+E)
\]

With an adjacency matrix, we store one cell for each pair of vertices:

\[
S_{\text{adjacency matrix}}=O(V^2)
\]

On sparse graphs, an adjacency list usually saves more memory. On dense graphs, the two representations can be close in order, or a matrix can offer advantages for edge-lookup operations.

### 6.2. Graph traversal

BFS on an adjacency list processes each vertex and each edge a constant number of times, so the running time is:

\[
T(V,E)=O(V+E)
\]

If an adjacency matrix is used and for each visited vertex we must scan an entire row of \(V\) cells to find neighbors, the time can be \(O(V^2)\).

If the graph is sparse with \(E=O(V)\), BFS on an adjacency list takes \(O(V)\) time. If the graph is dense with \(E=\Theta(V^2)\), the \(O(V+E)\) bound becomes \(O(V^2)\). Keeping both \(V\) and \(E\) in the expression allows us to see these two regimes.

## 7. Example 3: text, pattern, and alphabet

Consider the problem of finding a pattern in a text:

- \(n\): text length.
- \(m\): pattern length.
- \(k\): number of characters that can appear in the alphabet.

With naive search, we try placing the pattern at each valid position in the text and compare at most \(m\) characters:

\[
T(n,m)=O((n-m+1)m)
\]

in the case \(1\le m\le n\). A simple upper bound is \(O(nm)\).

The KMP algorithm preprocesses the pattern and scans the text, achieving \(O(n+m)\) time with character comparisons counted as constant. KMP does not need a state transition table of size \(k\), because it uses the prefix structure of the pattern itself.

Another matching algorithm might build a state machine for every character in the alphabet. In that case, preprocessing time or memory can depend on \(m\) and \(k\), such as a transition table with \(O(mk)\) cells. If \(k\) is omitted, we will fail to see the cost growing with the alphabet size.

This example shows that the same problem can have different parameters: number of characters in the text, number of characters in the pattern, and number of possible characters. They affect the number of positions tried, comparison cost, and preprocessing structure size.

## 8. Example 4: number of elements, value range, and number of groups

Suppose there are \(n\) integers, each in the range \(0,\ldots,k-1\). We want to count the frequency of occurrence of each value.

~~~python
def dem_tan_suat(a, k):
    dem = [0] * k
    for x in a:
        dem[x] += 1
    return dem
~~~

In the array-access and machine-integer model:

- Initializing the counting table: \(\Theta(k)\).
- Iterating through \(n\) elements: \(\Theta(n)\).
- Counting table memory: \(\Theta(k)\).

Therefore:

\[
T(n,k)=\Theta(n+k),\qquad S(n,k)=\Theta(k)
\]

If \(k=O(n)\), the time simplifies to \(O(n)\). If \(k\) is much larger than \(n\), initializing the table can dominate. For instance, if there are only 100 input values but the value range has billions of positions, a dense counting table will be unsuitable in memory.

If only \(d\) distinct values actually appear, a hash table can store \(O(d)\) keys and counters instead of allocating \(k\) cells. In that case, we must distinguish \(d\) (the number of distinct observed values) from \(k\) (the size of the value range). Lookup time also depends on assumptions about the hash table and key size.

## 9. Number of queries and preprocessing cost

An algorithm may receive data once and then answer many queries. In that case we should separate:

- \(n\): original data size.
- \(k\): number of queries.
- \(P(n)\): preprocessing time.
- \(Q(n)\): time to answer one query.

Total time for \(k\) queries has the form:

\[
T(n,k)=P(n)+kQ(n)
\]

For example, if preprocessing an array to build prefix sums takes \(O(n)\), and each range-sum query takes \(O(1)\), then:

\[
T(n,k)=O(n+k)
\]

If there is no preprocessing and each query must scan up to \(n\) elements, total time can be:

\[
T(n,k)=O(nk)
\]

For a single query, preprocessing may not be worthwhile. For very many queries, preprocessing cost can be amortized away. Keeping \(n\) and \(k\) separate helps identify the trade-off point based on the number of queries.

## 10. Data size and encoding size

An easy point of confusion is that a parameter's value does not necessarily equal the number of bits needed to represent that parameter.

For example, a positive integer \(N\) written in binary requires:

\[
\Theta(\log N)
\]

bits. If an algorithm executes \(N\) loop iterations, its time is \(O(N)\) in the value \(N\), but can be exponential in the encoding length \(\ell=\Theta(\log N)\):

\[
O(N)=O(2^{\Theta(\ell)})
\]

This leads to the concept of a **pseudo-polynomial** algorithm: polynomial time in the numeric value of the input, but not necessarily polynomial in the binary encoding length of the input.

### Example: algorithm depending on knapsack capacity

A dynamic programming algorithm for the knapsack problem may take \(O(nW)\) time, where \(n\) is the number of items and \(W\) is the integer capacity of the knapsack. If \(W\) is encoded with \(\ell\) bits, the value \(W\) can be close to \(2^\ell\). Therefore \(O(nW)\) is not necessarily polynomial in the total input encoding length.

If the capacity is given in unary form, the representation length is of order \(W\), and the same algorithm can be polynomial in that representation size. How the input is encoded directly affects complexity classification.

### Total size of multiple data parts

If the input consists of two arrays containing fixed-word-size integers, the amount of input data is proportional to \(n+m\). If the input consists of two matrices of sizes \(n\times m\) and \(m\times k\), the number of data elements is \(nm+mk\), excluding size encodings and delimiters.

One should not confuse the number of parameters with the input size. Three numbers \(n,m,k\) might just be three short integers in the description, whereas the structures they define contain millions of elements.

## 11. Distinguishing input parameters, output parameters, and auxiliary parameters

A clear analysis needs to specify which parameters describe the input data, which describe the output, and which are merely additional properties.

| Parameter type | Meaning | Example |
|---|---|---|
| Input size | Data the algorithm receives | \(n\) elements, \(V\) vertices, \(E\) edges |
| Output size | Amount of results to produce | \(r\) pairs listed, \(s\) qualifying elements |
| Domain parameter | Number of values that can appear | \(k\) characters or \(k\) keys |
| Query parameter | Number of times results are requested | \(q\) queries |
| Structural parameter | Properties affecting processing | Tree height \(h\), edge count \(E\) |
| Encoding parameter | Representation length | \(b\) bits of an integer, \(L\) characters of a string |

For example, an algorithm that lists all unordered pairs of two distinct elements satisfying a condition may have an \(n\)-element input but an output of \(r\) pairs, with \(0\le r\le n(n-1)/2\). If the results must be materialized, output memory is \(O(r)\). If results are only streamed, auxiliary memory can be much smaller.

Keeping the output parameter separate avoids claiming an algorithm uses linear memory in \(n\) when the specification itself requires generating a quadratic number of results.

## 12. Parameter k in parameterized analysis

In some problems, \(k\) is a special parameter expected to be significantly smaller than the total size \(n\). In that case, we can study the algorithm via **parameterized** analysis.

A form of running time often of interest is:

\[
T(n,k)=f(k)\,n^c
\]

where \(c\) is a constant independent of \(k\), and \(f(k)\) depends only on the parameter \(k\). This form is called fixed-parameter tractable (FPT) time.

For example, if:

\[
T(n,k)=2^k n^2
\]

then for small \(k\), the algorithm can be feasible even when \(n\) is large. However, if the time is \(n^k\), where the exponent depends on \(k\), this is not FPT under the definition above.

Not every problem requires parameterized analysis. However, when a quantity such as the number of exceptions, special vertices, groups, or solution size can be small, keeping it as a separate parameter can reveal that the algorithm performs well on an input regime that single-variable analysis cannot express.

## 13. How to build a parameter table before analyzing

Before writing \(T(n,m,k)\), build a short table:

| Question | What to record |
|---|---|
| What does each parameter measure? | Number of elements, edges, queries, groups, string length... |
| What is the unit of the parameter? | Elements, bits, bytes, nodes, edges, blocks, queries... |
| Are the parameters independent? | Can they grow separately or are they constrained by the specification? |
| Are there bounding relationships? | \(m\le n\), \(E=O(V^2)\), \(k\le n\)... |
| Which operation depends on which parameter? | Outer loop on \(n\), inner loop on \(m\), auxiliary table on \(k\)... |
| Does the output have its own size? | Number of results \(r\), result length \(L\)... |
| Is it measured by value or by encoding? | Numeric value \(N\) or bit length \(\log N\)? |

After answering, write the cost function with separate variables. Only substitute or simplify them when relationships have been proven. If multiple parameters are genuinely bounded by the same quantity, one may additionally define \(N\) for brevity, while keeping the definition of \(N\) and explaining what information was omitted.

## 14. Example of multivariable loop analysis

Consider two lists of lengths \(n\) and \(m\). The algorithm checks every pair of elements:

~~~python
def kiem_tra_cap(A, B):
    ket_qua = []
    for x in A:
        for y in B:
            if thoa_dieu_kien(x, y):
                ket_qua.append((x, y))
    return ket_qua
~~~

Assume **thoa_dieu_kien** takes constant time, appending a result takes \(O(1)\) amortized time (or the result buffer has been preallocated with sufficient capacity), and the number of qualifying pairs is \(r\).

- The outer loop runs \(n\) times.
- For each outer iteration, the inner loop runs \(m\) times.
- The check is performed \(nm\) times.
- Appending results occurs \(r\) times in total.

The running time is \(O(nm+r)\). Since \(r\le nm\), the upper bound simplifies to \(O(nm)\). If the results are kept in a list, the output space is \(O(r)\); if the results are discarded and only the pair count is kept, auxiliary space beyond the input can be \(O(1)\).

This example clearly distinguishes three quantities: \(n\) and \(m\) are the sizes of the two inputs, while \(r\) is the size of the output. They should not be collapsed before knowing their relationship and measurement goal.

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Every problem can use a single \(n\) | Many problems have multiple independent dimensions; keeping parameters separate captures structure accurately |
| \(n\) and \(m\) are usually close so they can replace each other | Substitute only when the specification guarantees that relationship |
| Setting \(N=n+m\) always preserves accuracy | It can produce loose upper bounds, hiding the case where one parameter is small and the other is large |
| \(m\le n\) implies \(m=\Theta(n)\) | \(m\) can be much smaller than \(n\); there is only an upper-bound relationship |
| If \(k\) is small in test data, it can be treated as constant | A bound independent of input size in the specification is required |
| \(O(nm)\) is always \(\Theta(nm)\) | An upper bound does not automatically prove a lower bound |
| Parameter count equals input encoding size | A parameter can be a numeric value; its binary representation length is only \(O(\log n)\) |
| Input size and output size always have the same order | Output can be smaller, larger, or streamed |
| Dropping a parameter does not affect the conclusion | An omitted parameter may dominate time, memory, or feasibility conditions |

## 16. Self-check exercises

### Exercise 1

An algorithm takes two arrays of lengths \(n\) and \(m\), and traverses each array exactly once. What is the time bound in terms of the two parameters?

**Answer:** \(O(n+m)\). Only when the specification states \(m=n\) does it simplify to \(O(n)\).

### Exercise 2

An algorithm has three nested loops, running \(n\), \(m\), and \(k\) times respectively. The inner body has constant cost. What is the time bound?

**Answer:** \(\Theta(nmk)\) if all three loops always run their full iteration counts. If iteration counts depend on data or there are early-exit conditions, one must count according to the actual structure.

### Exercise 3

A simple undirected graph has \(V\) vertices and \(E\) edges. Can we conclude \(E=O(V)\)?

**Answer:** Not for all simple graphs. The general bound is \(E\le V(V-1)/2=O(V^2)\). Only under a sparse-graph assumption or \(E=O(V)\) can this simplification be made.

### Exercise 4

An algorithm answers \(q\) queries, each scanning at most \(n\) elements. What is the total time without preprocessing?

**Answer:** \(O(nq)\). Keeping \(q\) separate shows how the cost grows with the number of queries.

### Exercise 5

An algorithm runs in \(O(nW)\) time, where \(W\) is an integer encoded in binary. Why can we not simply call this polynomial time in the input size?

**Answer:** The encoding length of \(W\) is \(\Theta(\log W)\), so the value \(W\) can be exponentially large in the representation length. Polynomial time in the value \(W\) can be pseudo-polynomial in encoding size.

## 17. Conclusion

The symbols \(n\), \(m\), \(k\) help describe different size dimensions of the input, output, or data structures. They do not have fixed meanings and should not be collapsed if the quantities can vary independently or govern different parts of the algorithm.

Define each parameter, its measurement unit, bounding relationships, and encoding before constructing a cost function. Keep multivariable expressions such as \(T(n,m,k)\) until there is justification to substitute or simplify. This approach produces more accurate analyses for nested loops, graphs, matrices, strings, queries, data structures, and parameterized algorithms, while avoiding confusion between value-based size and input encoding size.
