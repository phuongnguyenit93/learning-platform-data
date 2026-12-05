# Output-sensitive, data-characteristic, and parameterized analysis

## Learning Objectives

After this lesson, you can:

- Explain why input size \(n\) is sometimes insufficient to describe algorithm cost.
- Analyze running time in terms of output size \(k\).
- Recognize quantities describing data structure, such as number of inversions or number of edges.
- Distinguish per-input sensitive analysis from average-case analysis under a probability distribution.
- Describe cost in terms of parameter \(k\) and distinguish FPT algorithms from XP algorithms.
- Separately evaluate time, memory, and output emission cost.
- Choose a bound form suited to the requirements and data characteristics of an application.

## 1. Why Is Using Only Input Size Sometimes Not Enough?

A common way of analyzing represents running time as a function \(T(n)\), where \(n\) is the input size. This approach is useful when inputs of the same size behave similarly or when we need a worst-case guarantee depending only on \(n\).

However, two inputs of the same size can differ significantly in structure and lead to different amounts of work:

- Two arrays both have \(n\) elements, yet one array is already nearly sorted while the other is completely reversed.
- Two graphs have the same number of vertices \(V\), yet one graph has very few edges while the other is nearly complete.
- Two queries on the same database have the same number of input records, yet one query returns 2 results while the other returns thousands of results.
- Two problem instances have equally large overall size, yet one has a small structural parameter, such as optimal solution size or treewidth.

If we only write \(O(n^2)\), we may miss important information explaining why some cases run faster or how to improve the algorithm. Output-sensitive, data-sensitive, and parameterized analyses add variables meaningful to the problem.

Three common directions are:

1. **Output-sensitive:** cost depends on both input size and the amount of output that must be produced.
2. **Data-sensitive or instance-sensitive (input-sensitive, instance-sensitive):** cost depends on a measurable structural characteristic of the specific input.
3. **Parameterized:** cost is expressed in terms of a dedicated parameter, often much smaller than the overall size.

These directions can be combined with one another. They describe cost structure in greater detail, yet do not automatically replace worst-case, average-case, or probabilistic guarantees.

## 2. Output-Sensitive Analysis

An algorithm is called output-sensitive when running time is expressed in terms of input size and the size of the result the algorithm must generate.

Suppose \(n\) is the input size and \(k\) is the number of output elements or reported results. A bound may have the form:

\[
T(n,k)=O(f(n)+k)
\]

or:

\[
T(n,k)=O(f(n)+k\log n).
\]

The \(f(n)\) component typically describes the cost of preparation or locating the result region; the component containing \(k\) describes the work of processing or emitting each result.

### Why Must Output Emission Cost Be Counted?

If an algorithm must write out \(k\) distinct elements, producing the output alone requires at least \(\Omega(k)\) operations in a model where each element must be written at least once.

Therefore, an \(O(\log n)\) bound for a problem reporting \(k\) results is usually not an overall time bound if \(k\) can be large. That bound may describe only the time to find the starting position; the time to list the results must be added.

This is why output-sensitive analysis fits enumeration problems, range searching, computational geometry, and database queries.

### Example: Reporting Elements Satisfying a Condition

Suppose a sorted array has \(n\) elements. We need to report all elements lying in the value range \([L,R]\). Let \(k\) be the number of elements in the range.

Binary search can be used to find the first position not less than \(L\), then the first position greater than \(R\). Two searches take \(O(\log n)\). Afterward we traverse and output the \(k\) elements.

Total time is:

\[
T(n,k)=O(\log n+k).
\]

If no elements match, \(k=0\), the algorithm needs only \(O(\log n)\) to identify the empty interval. If almost the entire array matches, \(k=\Theta(n)\), output emission cost dominates and total time is \(O(n)\).

~~~text
REPORT-RANGE(A, L, R):
    left = lower_bound(A, L)
    right = upper_bound(A, R)

    for i = left to right - 1:
        output A[i]
~~~

Assuming the array is already sorted and both boundary-finding operations run in \(O(\log n)\). If sorting the array before querying is needed, preprocessing cost must be added to the total lifecycle cost of using the data.

## 3. Geometry Example: Convex Hull and Output Vertex Count

Given \(n\) points in the plane, the convex hull problem asks for the smallest convex polygon containing all the points. Let \(h\) be the number of points returned on the convex hull boundary, i.e., the output size under the algorithm's convention.

Some convex hull algorithms have the bound:

\[
O(n\log h).
\]

This bound is sensitive to the number of output vertices \(h\), rather than always expressing cost as \(O(n\log n)\).

Under appropriate conventions for handling duplicate points and degenerate cases, \(h\) does not exceed \(n\). When few points lie on the boundary, \(h\) is small and the \(O(n\log h)\) bound can be lower than \(O(n\log n)\). When all or nearly all points lie on the boundary, \(h\) can be close to \(n\), and the advantage diminishes.

Attention must be paid to the output definition in degenerate cases: multiple points may be collinear, coincide, or lie on the same boundary segment. The algorithm must specify whether it returns all boundary points or only extreme vertices. The value of \(h\) and cost bound depend on that convention.

The \(O(n\log n)\) bound remains a general upper bound since \(h\leq n\). Yet \(O(n\log h)\) better explains the benefit when output is small. If \(h=n\), both expressions have the same order. The value of output-sensitive analysis is retaining a quantity meaningful to problem structure.

## 4. Lower Bounds Depending on Output Size

In result-reporting problems, the cost of outputting data imposes a natural lower bound.

If the output consists of \(k\) separate elements and each element must be written out, the algorithm needs at least \(\Omega(k)\) output operations. Hence, an algorithm with time \(O(f(n)+k)\) can be nearly optimal if the search part \(f(n)\) also achieves a suitable lower bound.

One must distinguish:

- **Cost of finding results:** determining which results satisfy the condition.
- **Cost of constructing results:** computing the content of each result.
- **Cost of emitting results:** transferring results to the destination, such as a buffer, file, or network.

In some systems, outputting one element does not have constant cost because the representation size of elements can differ. In that case, total output bytes \(B\) should be used instead of only element count \(k\). In a sequential output model, the lower bound can be \(\Omega(B)\) byte-write operations.

## 5. Data-Structure-Sensitive Analysis

Two inputs of the same size can differ in a structural quantity. If an algorithm exploits that quantity, running time can be described by:

\[
T(x)=O(f(n,s(x))),
\]

where \(x\) is the specific input, \(n\) is size, and \(s(x)\) is a structural measure.

Unlike average-case analysis, \(s(x)\) is a value measured directly on the input under consideration. We do not need to assume the input is drawn randomly from a distribution.

### Example: Insertion Sort and Inversion Count

For a sequence \(A\) of \(n\) elements, the number of inversions is:

\[
I(A)=
\left|\{(i,j):i<j,\ A[i]>A[j]\}\right|.
\]

Each inversion is a pair of elements standing in the wrong relative order. Insertion sort shifts elements larger than the current key to place the key in the right position. In standard implementations, the number of shifts relates directly to the number of inversions.

Running time has the form:

\[
T(A)=\Theta(n+I(A)).
\]

- If the sequence is already increasing, \(I(A)=0\), time is \(\Theta(n)\).
- If the sequence is decreasing and elements are distinct, \(I(A)=n(n-1)/2\), time is \(\Theta(n^2)\).
- If the sequence is nearly increasing, \(I(A)\) is much smaller than \(n^2\), so the algorithm can run fast.

For example, the sequence [1, 2, 4, 3, 5] has only one inversion, the pair (4, 3). The sequence [5, 4, 3, 2, 1] has 10 inversions. Both have 5 elements, yet the required amount of shifting differs.

Inversion count is a measure of input disorder. It more accurately describes the behavior of algorithms that adapt to nearly ordered data.

### Example: Sparse and Dense Graphs

A graph has \(V\) vertices and \(E\) edges. If stored using an adjacency list, BFS or DFS traversal takes time:

\[
O(V+E).
\]

Writing only \(O(V^2)\) ignores the difference between sparse graphs and dense graphs.

- A sparse graph has \(E=O(V)\), so traversal takes \(O(V)\) time.
- A dense graph has \(E=\Theta(V^2)\), so time is \(O(V^2)\).

Here \(E\) is a structural quantity of the data. The \(O(V+E)\) bound is sensitive to edge density and describes the amount of data the algorithm must traverse.

If an adjacency matrix is used, scanning neighbors of a vertex may need to inspect \(V\) positions, leading to \(O(V^2)\) total time. Thus, the bound also depends on data representation, not only graph structure.

## 6. Parameterized Analysis

In parameterized analysis, we express time in terms of overall size \(n\) and a parameter \(k\) reflecting a specific feature of the problem.

For example:

- \(k\) is the number of elements to select.
- \(k\) is the number of vertices to delete to satisfy a property.
- \(k\) is the number of colors to use.
- \(k\) is treewidth or a graph structural measure.
- \(k\) is the number of allowed errors or exceptions.

The goal is to determine whether the problem can be solved efficiently when \(k\) is small, even when \(n\) is large.

### FPT Algorithms

A fixed-parameter tractable (FPT) algorithm has running time:

\[
T(n,k)=f(k)\,n^c,
\]

where \(f\) is a function depending only on \(k\), and \(c\) is a constant independent of \(k\).

For example:

\[
T(n,k)=2^k n^3.
\]

For small \(k\), the \(2^k\) part may be acceptable and dependence on \(n\) remains a polynomial of fixed degree.

FPT does not mean the algorithm is fast for all values of \(k\). If \(k\) grows with \(n\), \(2^k\) can still be huge. The FPT guarantee says that when the parameter is small, complexity has a favorable structure.

### XP Algorithms

An algorithm belongs to class XP if for every fixed value of \(k\), running time is polynomial in \(n\), yet the exponent may depend on \(k\):

\[
T(n,k)=n^{f(k)}.
\]

For example:

\[
T(n,k)=n^{k+2}.
\]

For fixed \(k\), this is polynomial in \(n\). Yet as \(k\) grows, the exponent grows with \(k\), so the algorithm is not of FPT form in general.

| Class | Typical time form | Meaning |
|---|---|---|
| FPT | \(f(k)n^c\) | Exponent of \(n\) is fixed |
| XP | \(n^{f(k)}\) | Exponent of \(n\) depends on \(k\) |

FPT is a stronger guarantee than XP. Every FPT algorithm belongs to XP, yet not every XP algorithm is FPT.

### Intuitive Example on Small Parameters

Suppose we need to find a vertex set of at most \(k\) vertices such that deleting that set makes the graph satisfy a property. An exhaustive-search algorithm trying every set of at most \(k\) vertices may examine roughly:

\[
\sum_{i=0}^{k}\binom{V}{i}
\]

candidates. For small \(k\), the number of candidates can be bounded by a polynomial expression of degree depending on \(k\), yet direct exhaustive search typically has XP form. An FPT algorithm requires additional structure or techniques to separate dependence on \(k\) into \(f(k)\) and keep the exponent of \(V\) fixed.

An important point is to specify what the parameter measures. An FPT result in \(k\) is not automatically FPT in another parameter.

## 7. Distinguishing Input-Sensitive Analysis from Average-Case Analysis

An algorithm can run fast on certain inputs because their structure is simple. This differs from an algorithm having low average time under a probability distribution.

### Per-Input Sensitive Analysis

We express cost using a characteristic \(s(x)\) of the input itself:

\[
T(x)=O(f(n,s(x))).
\]

For example, insertion sort time is \(\Theta(n+I(x))\), where \(I(x)\) is the number of inversions of the sequence being processed.

No probability assumption is needed for the sequence. For each concrete sequence, one can compute or bound the number of inversions and deduce the corresponding bound.

### Average-Case Analysis

Average-case analysis requires a probability distribution \(D_n\) over inputs of size \(n\):

\[
T_{\mathrm{avg}}(n)
=
\mathbb E_{x\sim D_n}[T(x)].
\]

The average value depends on how inputs are chosen. If the distribution changes, the expected result may change.

For example, if all permutations of \(n\) elements are assumed equally likely, the expected number of inversions is:

\[
\mathbb E[I(A)]=\frac{n(n-1)}{4}.
\]

Then, from the bound \(T(A)=\Theta(n+I(A))\), the average time of insertion sort on a random permutation is \(\Theta(n^2)\).

Yet for nearly increasing inputs with few inversions, input-sensitive analysis gives a lower bound. The two results do not contradict: one describes individual cases by structure, while the other takes expectation under a distribution.

### Comparison Table

| Type of analysis | Additional quantity | Question answered |
|---|---|---|
| Worst-case in \(n\) | Size \(n\) only | Which bound does no input exceed? |
| Input-sensitive | Characteristic \(s(x)\) | How much does a case with this structure cost? |
| Average case | Distribution \(D_n\) | What is the expected cost under the stated input selection? |
| High probability | Randomness and probability threshold | With what probability does cost not exceed the threshold? |
| Parameterized | Parameter \(k\) | When \(k\) is small, how does cost depend on \(n,k\)? |

An algorithm can simultaneously have a worst-case bound, an input-sensitive bound, and an average-case bound. One must state clearly what each bound describes.

## 8. Combining Multiple Quantities in One Bound

In real applications, running time can depend simultaneously on input size, output, structure, and parameters:

\[
T(n,k,h,s).
\]

For example, a query on a graph may depend on:

- \(V\): number of vertices.
- \(E\): number of edges.
- \(k\): number of reported results.
- \(s\): a structural parameter such as treewidth.

A general bound might be:

\[
T(V,E,k)=O(V+E+k).
\]

Or in another algorithm:

\[
T(n,k)=O(2^k n^3).
\]

One should not collapse parameters into a single variable if doing so loses useful information. For example, writing \(O(n^2)\) for a graph algorithm can obscure the fact that a sparse graph has only \(O(V)\) edges.

### Identifying Which Quantities Are Truly Independent

Parameters sometimes have constraining relationships. For a simple undirected graph:

\[
0\leq E\leq \frac{V(V-1)}{2}.
\]

Therefore, \(V\) and \(E\) are not completely independent. Nevertheless, \(E\) can still vary from 0 up to order \(V^2\), so keeping \(E\) in the expression \(O(V+E)\) still conveys important information.

For output consisting of \(k\) elements drawn from \(n\) input elements, we usually have \(0\leq k\leq n\). However, if each output element is a pair or a configuration, \(k\) can be larger than \(n\); for instance, the number of pairs can be \(\Theta(n^2)\). Thus, one must specify precisely what output is being counted.

### Do Not Double-Count the Same Work

If an algorithm scans the input once and immediately emits each selected element during the scan, the bound may be \(O(n+k)\). Since \(k\leq n\), this bound is also \(O(n)\), yet the form \(O(n+k)\) makes the result-emission portion explicit.

If emitting output already lies inside a loop scanning \(n\) elements, one should not mechanically add \(k\) if the output operation does not create an extra separate pass. Construct the expression from actual execution steps.

## 9. Time and Memory Guarantees Can Be Sensitive to Different Quantities

An algorithm can have output-sensitive running time while its auxiliary memory does not depend on the entire output if it streams results out.

For example, an algorithm traversing a structure and writing each result to a file may use:

\[
T(n,k)=O(f(n)+k)
\]

and auxiliary memory:

\[
S(n)=O(1)
\]

or \(O(d)\) for a small state, depending on algorithm structure.

Conversely, if the algorithm holds all \(k\) results in a list before returning, output memory or auxiliary memory may be \(O(k)\).

One must distinguish:

- **Auxiliary memory:** memory the algorithm uses outside input and output data, under the stated measurement convention.
- **Output memory:** memory needed to store the results.
- **Peak memory:** maximum amount of memory simultaneously live during execution.

A time bound of \(O(n+k)\) does not automatically tell the memory bound. Each resource needs to be analyzed separately, and if output is large it must be stated clearly whether output memory is counted.

## 10. How to Construct a Proper Sensitive Analysis

When wanting to describe an algorithm using multiple quantities, follow this workflow:

1. **Identify the input:** how is overall size measured?
2. **Identify the output:** how many results, bytes, or configurations must be produced?
3. **Choose structural measures:** inversion count, edge count, number of distinct values, depth, width, or other quantities.
4. **Choose parameters:** which parameter can be small in practice and theoretically meaningful?
5. **Count each phase:** preprocessing, searching, processing, constructing results, and emitting results.
6. **Identify the guarantee type:** worst-case, average-case, high-probability, amortized, or per-input bound?
7. **Analyze resources separately:** time, memory, I/O, and communication.
8. **Check relationships among variables:** is any variable bounded by another?
9. **State assumptions:** data structures, input ordering, probability distributions, or special conditions.
10. **Compare with worst-case bounds:** identify which data structure property yields the improvement and when the advantage disappears.

### Synthesis Example: Graph Query

Suppose a graph is stored using an adjacency list, and we need to traverse from a source vertex and output the list of visited vertices. Let:

- \(V_r\) be the number of vertices actually visited.
- \(E_r\) be the number of edges inspected in the reachable portion of the graph.
- \(k\) be the number of vertices output.

Running time can be described as:

\[
T=O(V_r+E_r+k).
\]

If each vertex is visited once and output once, \(k=V_r\), so:

\[
T=O(V_r+E_r).
\]

This bound is sensitive to the portion of the graph reachable from the source, rather than always using the full \(V\) and \(E\). If the graph is connected, \(V_r=V\) and \(E_r=E\), yielding the familiar bound \(O(V+E)\).

This example shows that choosing suitable quantities can accurately describe the portion of data the algorithm actually processes.

## 11. Limitations and How to Present Sensitive Bounds

An output-sensitive or data-sensitive bound is useful only when the additional quantity can be identified, computed, or bounded from available information.

There are several limitations to note:

- Computing the exact structural parameter may take time equal to or greater than the algorithm itself.
- The output quantity \(k\) may be known only after running; the bound remains analytically valuable yet cannot necessarily be used for exact prediction before execution.
- An algorithm can be sensitive in \(k\) while its worst-case bound in \(n\) remains large.
- Parameterized analysis does not remove exponential dependence if the parameter grows large.
- Data-sensitive bounds do not guarantee real data always has favorable structure.
- If the chosen parameter does not reflect actual work, the expression can be complex while offering little explanatory value.

When writing reports, state both the sensitive bound and the worst-case bound if they serve two different purposes. For example:

\[
T(A)=\Theta(n+I(A)),
\qquad
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

This notation shows that insertion sort adapts to the inversion count of each sequence, while still showing the worst-case limit in \(n\).

## 12. Common Pitfalls

- **Writing only \(O(n)\) for a problem that must output \(k\) results without explaining the relationship between \(k\) and \(n\).** A bound like \(O(f(n)+k)\) or a bound in output bytes may be needed.
- **Confusing input-sensitive bounds with average-case bounds.** A structural quantity of one instance is not a probability distribution.
- **Ignoring preprocessing.** Indexes or structures supporting fast queries may incur construction and update costs.
- **Choosing a parameter without defining it.** One must state clearly what \(k\) counts and what domain it belongs to.
- **Assuming FPT means polynomial for all \(k\).** The function \(f(k)\) can grow very rapidly.
- **Confusing XP with FPT.** XP allows the exponent of \(n\) to depend on \(k\), whereas FPT keeps the exponent of \(n\) fixed.
- **Not analyzing memory separately.** An algorithm that streams output and an algorithm that stores all results in memory have different memory usage.
- **Double-counting costs.** If emitting output already happens inside a processing loop, count actual operations accurately.
- **Not stating structural assumptions.** Bounds depending on edge count, inversion count, or treewidth are meaningful only when the quantity is clearly defined.

## 13. Self-Check

### Question 1

A sorted array has \(n\) elements. We need to report \(k\) elements lying in a value range. If two binary searches are used followed by outputting the results, what is the running time?

**Answer:** \(O(\log n+k)\). Two binary searches take \(O(\log n)\); outputting \(k\) elements takes \(O(k)\).

### Question 2

Why does the bound \(\Theta(n+I(A))\) describe insertion sort better than writing only \(O(n^2)\)?

**Answer:** \(I(A)\) is the number of inversions of the input itself. The bound shows that nearly increasing sequences have few inversions and thus process fast, whereas the \(O(n^2)\) bound describes only the worst case by size.

### Question 3

How does input-sensitive analysis differ from average-case analysis?

**Answer:** Sensitive analysis expresses cost in terms of a measurable characteristic of a specific input. Average-case analysis takes expectation under a stated probability distribution.

### Question 4

Does running time \(T(n,k)=2^k n^3\) have FPT form in \(k\)?

**Answer:** Yes. It has the form \(f(k)n^c\) with \(f(k)=2^k\) and fixed \(c=3\). The algorithm is favorable when \(k\) is small, though it can still be very slow when \(k\) is large.

### Question 5

An algorithm outputs \(k\) results yet holds all of them in memory before returning. Which quantity may its memory depend on?

**Answer:** Memory needs at least enough space to hold the representation of the retained results; if each result has constant size, the output memory component is \(O(k)\). If streamed out, auxiliary memory can be smaller.

## Conclusion

Output-sensitive, data-structure-sensitive, and parameterized analyses help describe cost more closely to actual work than a function depending solely on overall size. Output size explains the cost of reporting results; quantities such as inversion count or edge count reflect the structure of individual inputs; parameterization reveals how the algorithm behaves when a specific feature is small. These bounds should be placed alongside worst-case, average-case, or probabilistic guarantees, while separately analyzing time, memory, and I/O. When all quantities and assumptions are clearly defined, we can understand precisely when an algorithm is efficient and the limits of that advantage.
