# Parameter k separated from input size n

When analyzing an algorithm, the input size \(n\) is usually the primary quantity for describing the growth rate of time and memory. However, many problems also have a special quantity \(k\) describing the structure of an instance or a bound on the solution. For example, \(k\) can be the number of vertices to select, the number of allowed exceptions, the number of colors, the number of components to delete, or the width of a graph structure.

One should not lump \(k\) into \(n\) and ignore its distinct role. Two instances with the same input size \(n\) but different values of \(k\) can have very different practical difficulty. Conversely, an algorithm can handle very large inputs if the parameter \(k\) is small.

Parameterized analysis describes cost in terms of both quantities. An important form is:

\[
T(n,k)=f(k)\,n^c,
\]

where \(f(k)\) depends on the parameter, while the exponent \(c\) is a constant independent of \(k\). If an algorithm with this form exists, the problem is called **fixed-parameter tractable** (abbreviated FPT) with respect to the parameter \(k\).

One must distinguish the form above from an algorithm with running time:

\[
T(n,k)=n^{g(k)}.
\]

For each fixed value of \(k\), the second expression is still polynomial in \(n\), yet the exponent grows with \(k\). It belongs to XP, not automatically to FPT. The distinction between a factor depending only on \(k\) and an exponent depending on \(k\) is the core focus of this lesson.

This lesson belongs to the course **Computer Science Algorithm Analysis**, which studies the correctness, time, and memory of algorithms using asymptotic analysis, lower bounds, probabilistic analysis, and hardness models. We will define input size, separate the structural parameter, analyze combined complexity, compare FPT with XP, and then apply these to the Vertex Cover problem and other parameterized examples.

After this lesson, you can:

- Distinguish input size \(n\) from parameter \(k\).
- Explain why \(k\) remains part of the input yet is analyzed separately.
- Write complexity as a function of both \(n\) and \(k\).
- Distinguish algorithms polynomial for each fixed \(k\), XP, and FPT.
- Recognize when the exponent of \(n\) depends on \(k\).
- Analyze the branching algorithm for Vertex Cover in \(O(2^k n)\) time.
- Understand why \(n^k\) brute force belongs to XP without proving FPT.
- Identify a suitable parameter for a problem and data.
- Check the impact of parameter encoding on complexity.
- Analyze multi-parameter problems and avoid confusing a parameter with encoding size.

## 1. What is input size n?

Input size is the amount of information needed to describe an instance of the problem. In complexity theory, the standard notation is:

\[
n=|x|,
\]

where \(x\) is the input encoding string. If the input is an array, \(n\) is usually proportional to the number of elements plus the encoding size of the elements. If the input is a graph, the size depends on the number of vertices, the number of edges, and the representation.

Input size is not necessarily equal to the largest numerical value appearing in the data. An integer \(M\) written in binary requires \(\Theta(\log M)\) bits. If an algorithm runs in \(O(M)\), that cost can be exponential in the encoding length of \(M\).

### Example with graphs

Given a graph \(G=(V,E)\), we can use:

- \(V\): number of vertices.
- \(E\): number of edges.
- \(n\): encoding length of the entire graph and accompanying parameters.

With an adjacency list, \(n\) is typically polynomially related to \(V+E\). With an adjacency matrix, the graph representation has size \(\Theta(V^2)\). Therefore, when writing bounds in \(n\), one must state the representation model used or apply an appropriate equivalence relation.

### Example with strings

For a character string of length \(n\), if \(k\) is the number of positions allowed to change, then:

- \(n\) describes the entire input string.
- \(k\) describes the modification limit.
- Two strings of the same length \(n\) can have different limits \(k\).

\(k\) does not replace \(n\). It is additional information that helps analyze instances with special structure.

## 2. What does the parameter k describe?

A parameter is a nonnegative integer associated with a problem instance, used to measure a feature we want to exploit in analysis or algorithms.

Examples:

| Problem | Input size | Possible parameter |
|---|---|---|
| Vertex Cover | Graph \(G\) | Maximum number of vertices \(k\) in vertex cover |
| CLIQUE | Graph \(G\) | Size of clique to find \(k\) |
| Simple path finding | Graph \(G\) | Maximum number of edges in path \(k\) |
| String edit | Two input strings | Allowed number of edits \(k\) |
| Subset sum | List of numbers | Number of selected elements \(k\) |
| Vertex deletion to achieve a property | Graph \(G\) | Allowed number of vertices to delete \(k\) |

A good parameter is usually small on the instances we want to solve efficiently, or has clear structural meaning. For instance, a graph with millions of vertices that requires deleting only a few vertices to become a forest can have a small parameter despite a large input.

### A parameter is not necessarily a separate element

Sometimes \(k\) is written directly in the input, such as “find a clique of size at least \(k\).” Sometimes \(k\) is computed from input structure, such as the number of vertices in a given cover or the width of a decomposition. In both cases, we must clearly define the parameter function:

\[
\kappa(x)=k.
\]

A parameterized problem consists of instances \(x\) together with parameter values \(\kappa(x)\). The same underlying problem can have many different parameterizations.

### A problem can have multiple reasonable parameters

For graph problems, we can choose the number of vertices, number of edges, solution size, treewidth, number of vertices to delete, or number of connected components as the parameter. Each choice can lead to a different algorithm and a different complexity classification.

There is no single “one true” parameter for all purposes. We choose a parameter based on problem structure, data source, and the kind of guarantee required.

## 3. Analyzing in terms of n and k simultaneously

When \(k\) is separated, running time should be expressed as a two-variable function:

\[
T=T(n,k).
\]

An analysis that writes only \(O(n^k)\) or only \(O(n^3)\) can obscure the relationship between size and parameter.

For example:

\[
T(n,k)=O(n^2+k^3)
\]

shows that cost has two components, one depending on size and one depending on the parameter.

Another form:

\[
T(n,k)=O(2^k n)
\]

shows that for fixed \(k\), the algorithm grows linearly in \(n\), while the coefficient grows exponentially in \(k\).

### Do not merge two quantities into one variable if it loses information

Suppose we set \(N=n+k\) and write a bound only in \(N\). This way of writing may be true, yet it does not show how the algorithm behaves when \(n\) is very large and \(k\) is small.

For example, \(O(2^k n)\) can be very useful with \(n=10^7\) and \(k=10\), whereas a coarse bound in \(N\) does not clearly reveal that advantage.

### Two ways to investigate

We can examine:

1. **Holding k fixed, increasing n:** studying the algorithm on large inputs with bounded structure.
2. **Increasing both n and k:** studying how cost changes as structure becomes harder.

Parameterized analysis does not ignore the case of large \(k\). It clarifies how cost grows with \(k\) so users can judge whether practical parameters are small enough.

## 4. Polynomial for fixed k is not enough for FPT

Suppose an algorithm has running time:

\[
T(n,k)=O(n^k).
\]

If a fixed value \(k=3\) is chosen, time is \(O(n^3)\). If \(k=5\) is fixed, time is \(O(n^5)\). For every fixed value of \(k\), the algorithm runs in polynomial time in \(n\).

However, the exponent of \(n\) varies with \(k\). As \(k\) increases, the polynomial degree also increases. Therefore, there exists no single common exponent \(c\) independent of \(k\) in this expression.

This is the difference between:

\[
n^{g(k)}
\]

and:

\[
f(k)n^c.
\]

In the first expression, the parameter controls the exponent. In the second expression, the parameter affects only the multiplicative factor.

### Numerical example

Consider \(n=1000\):

- For \(k=2\), \(n^k=10^6\).
- For \(k=4\), \(n^k=10^{12}\).
- For \(k=6\), \(n^k=10^{18}\).

A small change in \(k\) makes cost increase very rapidly. Meanwhile, a \(2^k n^2\) algorithm with the same \(n\) can have much lower cost when \(k\) is small.

### Conclusion to keep exact

An algorithm that runs in polynomial time in \(n\) for each fixed \(k\) is not necessarily FPT. We need a bound where the exponent of \(n\) is independent of \(k\).

## 5. Class FPT: fixed-parameter tractable

A parameterized problem belongs to **FPT** with respect to parameter \(k\) if there exists an algorithm running in time:

\[
\boxed{
T(n,k)=f(k)\,n^c
}
\]

with:

- \(f\) being a function depending only on \(k\).
- \(c\) being a constant independent of \(k\).
- \(n\) being the input size.

The function \(f(k)\) can be polynomial, exponential, factorial, or faster-growing. The core condition is that all complex dependence on \(k\) is isolated into \(f(k)\), while the exponent of \(n\) remains fixed.

### Examples of FPT forms

The following running times all have FPT form in \(k\):

\[
O(2^k n),\quad
O(k^3 n^2),\quad
O(k!n),\quad
O(2^{2^k}n^4).
\]

Some functions \(f(k)\) in these examples grow very rapidly. Hence, FPT is a theoretical classification; an FPT algorithm is not necessarily practical for large values of \(k\).

### Why must the exponent be independent of k?

If the exponent grows with \(k\), a large parameter can make the input-size-dependent cost grow too fast. FPT guarantees that when \(k\) is kept small, the growth in \(n\) is always bounded by the same polynomial.

For example, \(O(2^k n^3)\) has a constant exponent \(3\). For every fixed \(k\), cost grows as \(n^3\), and the variation across values of \(k\) lies solely in the factor \(2^k\).

### FPT does not mean general polynomial time

If \(k\) can grow with \(n\), \(f(k)\) can be exponential in \(n\). Therefore, an FPT algorithm is not necessarily polynomial time in the full input when the parameter is unbounded.

FPT says that hardness in size is controlled by a polynomial of fixed degree, while parameter dependence is expressed separately.

## 6. Class XP: slice-wise polynomial

A problem belongs to **XP** with respect to parameter \(k\) if there exists an algorithm running in time:

\[
\boxed{
T(n,k)=n^{g(k)}\cdot f(k)
}
\]

with \(g\) and \(f\) being functions depending only on the parameter. A common simplified form can be written as \(n^{O(g(k))}\).

For each fixed \(k\), the exponent is constant, so running time is polynomial in \(n\). Yet the exponent can grow as \(k\) grows.

FPT is a stronger class than XP:

\[
\boxed{FPT\subseteq XP.}
\]

Reason: if time is \(f(k)n^c\) with fixed \(c\), this is also an XP form with an exponent independent of the parameter.

### Example of an XP algorithm

An algorithm trying all subsets of exact size \(k\) in an \(n\)-element set has candidate count:

\[
\binom nk\leq n^k.
\]

If checking each subset takes polynomial time, total time has the form \(n^{O(k)}\). This is XP in \(k\).

### Do not conclude the problem is not in FPT

An \(n^k\) algorithm only proves that we have an XP algorithm. It does not prove that the problem has no other algorithm of the form \(f(k)n^c\). Proving a problem is not in FPT usually requires deeper parameterized complexity tools and an appropriate classification assumption.

## 7. FPT example: Vertex Cover

Given an undirected graph \(G=(V,E)\) and an integer \(k\). The Vertex Cover problem asks whether there exists a vertex set \(C\subseteq V\) such that:

\[
|C|\leq k
\]

and every edge has at least one endpoint in \(C\).

Parameter \(k\) is the maximum vertex cover size sought. The input also contains the entire graph; let \(n\) be the encoding size of the graph.

### Structural observation

If an edge \((u,v)\) is not yet covered, every valid vertex cover must pick at least one of the two vertices \(u\) or \(v\). Both cannot be skipped because the edge would remain uncovered.

We can branch:

- Branch 1: pick \(u\) into the cover, reducing the budget to \(k-1\).
- Branch 2: pick \(v\) into the cover, reducing the budget to \(k-1\).

Each step reduces the parameter by one unit.

### Algorithm

~~~text
VERTEX-COVER(G, k):
    if E is empty:
        return YES

    if k == 0:
        return NO

    choose any edge (u, v) in E

    G1 = G after deleting u and all incident edges
    G2 = G after deleting v and all incident edges

    return VERTEX-COVER(G1, k - 1)
           OR VERTEX-COVER(G2, k - 1)
~~~

In an implementation, we can maintain the remaining graph using an edge list or a suitable data structure to avoid copying the entire graph at every node.

### Correctness proof

We prove by induction on \(k\).

**Base cases:**

- If no edges remain, the chosen vertex set covers every edge, so returning YES is correct.
- If edges remain yet \(k=0\), no further vertex can be chosen to cover that edge, so returning NO is correct.

**Inductive step:**

Pick an uncovered edge \((u,v)\). Every valid vertex cover must contain \(u\) or \(v\).

- If there is a vertex cover containing \(u\), after picking \(u\), the remainder is a vertex cover of the graph with \(u\) deleted, with budget \(k-1\).
- Similarly, if there is a vertex cover containing \(v\), the remainder is a vertex cover of the graph with \(v\) deleted, with budget \(k-1\).

Since the algorithm examines both possibilities and each branch solves the corresponding subproblem, the algorithm returns YES if and only if a vertex cover of size at most \(k\) exists.

### Time analysis

At each step, the parameter decreases by one. The recursion tree has at most:

\[
1+2+2^2+\cdots+2^k=O(2^k)
\]

nodes.

If each node performs polynomial work in input size, such as \(O(n)\) with an appropriate data structure, total time is:

\[
\boxed{T(n,k)=O(2^k n).}
\]

The exponent of \(n\) is \(1\), independent of \(k\). Thus Vertex Cover is in FPT with respect to the vertex cover size parameter \(k\).

### Practical significance

The graph can be very large, yet if only a small vertex cover is needed, the algorithm can be useful. As \(k\) grows, the branching tree grows exponentially; therefore one must track actual values of \(k\) and implementation constants.

## 8. XP example: finding a clique of size k by brute force

The CLIQUE problem takes a graph \(G=(V,E)\) and an integer \(k\), and asks whether there is a set of \(k\) vertices where every pair is adjacent.

A direct approach is to enumerate every subset of size \(k\) and check each set.

The number of subsets is:

\[
\binom nk.
\]

For each set, we check at most:

\[
\binom k2=O(k^2)
\]

vertex pairs. Total time has the form:

\[
O\left(\binom nk k^2\right)
\subseteq O(n^k k^2).
\]

For fixed \(k\), this is polynomial in \(n\). Yet the exponent of \(n\) depends on \(k\), so this bound belongs to XP.

### Numerical example

If \(n=1000\):

- \(k=2\): the number of pairs to examine is roughly half a million.
- \(k=5\): the number of subsets grows to trillions at large scale.
- \(k=10\): the number of candidates grows even more sharply.

This is only brute force. It does not prove CLIQUE is not in FPT; it only gives us a simple XP algorithm in parameter \(k\).

### Comparison with Vertex Cover

Both problems use graphs and solution-size parameters, yet their branching structures differ. For Vertex Cover, an uncovered edge forces the solution to pick one of two endpoints, creating a branching tree of depth \(k\) and branching factor \(2\). For CLIQUE, enumerating all subsets of size \(k\) creates around \(n^k\) candidates.

The lesson is that not every graph problem has a simple FPT algorithm. One must find a structure that forces choices to move the \(k\)-dependence out of the exponent of \(n\).

## 9. Parameterizing a problem: how to choose k?

For parameterized analysis, one must choose a quantity reflecting the special hard part of the problem.

Common choices:

- **Solution size:** number of vertices in a vertex cover, number of edges in a path, number of selected elements.
- **Number of exceptions:** number of allowed errors, maximum number of edits, number of vertices to delete.
- **Structural width:** treewidth, pathwidth, or another decomposition width.
- **Number of groups or colors:** number of colors, number of resource types, or number of partition classes.
- **Number of dimensions:** number of attributes or dimensions in a geometric problem.
- **Number of queries or budget:** number of allowed queries, number of edit operations, or number of search steps.

### A useful parameter has two properties

First, it is small on important instances. Second, the algorithm can exploit that small value to reduce choices or simplify structure.

A parameter may be easy to compute yet unhelpful if it always grows with the input size. For example, setting \(k=n\) in every instance does not isolate any special class of cases.

### Structural parameters and target parameters

- Target parameters are usually stated in the question, such as “is there a solution of size at most \(k\)?”
- Structural parameters are derived from the input, such as the treewidth of a graph.

An algorithm may be FPT in a structural parameter yet not obviously FPT in a target parameter, or vice versa. One must state precisely which parameter the algorithm is analyzed with respect to.

## 10. Parameter k and integer encoding

An easy point of confusion is that the value of \(k\) and the number of bits used to encode \(k\) are two different quantities.

If \(k\) is binary-encoded, its encoding length is:

\[
\Theta(\log(k+1)).
\]

A loop running \(k\) times takes \(O(k)\) time, not \(O(\log k)\). When \(k\) can be very large relative to its encoding length, an algorithm linear in the value \(k\) can be pseudo-polynomial in the input parameter.

### Example

An input containing the number \(K=2^{40}\) in binary needs only about 41 bits. An algorithm looping \(K\) times may need over a trillion steps even though the encoding of \(K\) is very short.

Therefore, when analyzing:

- Use \(n\) for the encoding length of the entire input.
- Use \(k\) for the parameter value as defined by the problem.
- State clearly what structure bounds \(k\), if any.
- Do not replace \(k\) with \(\log k\) if the algorithm performs \(k\) operations.

### Case where k is bounded by n

In many graph problems, \(k\leq |V|\), and vertex count is encoded in the input. Then \(k\) cannot be arbitrarily large relative to input size. However, parameterized analysis remains useful because the algorithm can be very fast when \(k\) is small compared to \(n\).

## 11. Multiple parameters at once

A problem can have multiple structural quantities:

\[
k_1,k_2,\ldots,k_r.
\]

We can analyze:

\[
T(n,k_1,\ldots,k_r)
=
f(k_1,\ldots,k_r)n^c.
\]

For example, an algorithm might depend on both solution size \(k\) and number of colors \(q\), or treewidth \(w\) and number of special vertices \(r\).

### Combining parameters

If the number of parameters is fixed, we can define a combined parameter:

\[
K=k_1+k_2+\cdots+k_r
\]

or another suitable function. However, combining can lose information about which parameter actually drives the cost.

### Analyzing by individual parameters

An algorithm may run in:

\[
O(2^{k_1}n^3)
\]

without depending on \(k_2\), or:

\[
O(2^{k_1k_2}n)
\]

with interaction between the two parameters. Keep the exact dependence function to evaluate real data.

### A combined parameter is not always good

If \(k_1\) is small while \(k_2\) is large, the sum \(K\) can be large and obscure the advantage of \(k_1\). Sometimes multi-parameter analysis gives a more accurate picture than a single parameter.

## 12. Memory must also be analyzed by parameter

Time is not the only resource. An algorithm can run in FPT time yet use memory that depends heavily on \(k\).

For example:

\[
T(n,k)=O(2^k n),
\qquad
S(n,k)=O(2^k+k n).
\]

Then the algorithm has FPT time in \(k\), yet memory also grows as \(2^k\). If memory is a practical limit, the value of \(k\) can become a bottleneck before time does.

For the recursive Vertex Cover branching algorithm, if implemented with depth-first traversal, we only need to store one current path and graph state can be updated/undone. Auxiliary memory can be kept polynomial in \(n\) and \(k\), instead of storing the entire recursion tree.

### Distinguishing search-tree memory from recursion depth

- Breadth-first traversal of the entire tree may have to store many nodes.
- Depth-first traversal keeps only the current path and undo states.
- Both examine the same number of nodes in the time bound yet have different memory usage.

When reporting an FPT algorithm, report time and memory separately in terms of \(n,k\).

## 13. Kernelization: reducing the input by parameter

An important technique in parameterized analysis is **kernelization**. The idea is to transform an instance \((x,k)\) into a smaller equivalent instance \((x',k')\), such that:

- The YES/NO answer is preserved.
- Reduction time is polynomial in input size.
- The new instance size is bounded by a function depending only on the initial parameter.

If a kernel of size \(g(k)\) exists, we can solve the small instance after reduction. A kernel of size polynomial in \(k\) is called a polynomial kernel.

### Intuition with Vertex Cover

If a vertex has degree greater than \(k\), every vertex cover of size at most \(k\) must contain that vertex. If this vertex is not chosen, all of its neighbors must be chosen, which exceeds the budget \(k\).

We can apply the rule:

1. Find a vertex \(v\) with \(\deg(v)>k\).
2. Pick \(v\) into the cover.
3. Delete \(v\) and its incident edges.
4. Decrease \(k\) by one.
5. Repeat until no such vertex exists or the budget becomes negative.

This is a sound reduction rule for Vertex Cover. It illustrates how the parameter creates structural bounds. Full kernelization for Vertex Cover also has other rules and can yield a kernel whose vertex count is bounded by a linear function of \(k\).

### A kernel does not mean a general polynomial algorithm

If a kernel has size \(O(k^2)\), we still have to solve the problem on the kernel. If the algorithm solving the kernel takes exponential time in \(k\), total time can still be FPT, yet not necessarily polynomial when \(k\) grows with \(n\).

## 14. Reading parameterized time bounds correctly

When encountering an expression, identify where the parameter appears.

| Time form | Interpretation | Classification in k |
|---|---|---|
| \(O(n^3+k^4)\) | Sum of two separate polynomials | FPT |
| \(O(2^k n^2)\) | Exponential in k, fixed polynomial in n | FPT |
| \(O(k!n)\) | Factorial in k, fixed polynomial in n | FPT |
| \(O(n^k)\) | Exponent of n depends on k | XP |
| \(O(n^{k}+2^k n)\) | Contains an \(n^k\) term | XP by given bound |
| \(O(2^n)\) | Cannot infer FPT in k without another relation | Needs further analysis |

An expression can be written in multiple equivalent ways. For example, \(O(n^2+k^3)\) is bounded by \(O((k^3+1)n^2)\) for \(n\geq1\), so it has FPT form. However, not every sum or product can be converted to FPT; an \(n^k\) term keeps an exponent depending on the parameter.

### A bound is an upper bound of a specific algorithm

If we find an algorithm running in \(O(n^k)\), that does not prove the problem lacks an FPT algorithm. It only describes the constructed algorithm. Classifying a problem's complexity typically requires the existence or nonexistence of an algorithm in a class, not looking at a single algorithm alone.

## 15. Workflow for analyzing a parameterized problem

When designing or evaluating an algorithm, follow this sequence:

1. **Identify the input:** fully describe the instance and encoding.
2. **Define n:** use encoding length or a clearly stated equivalent size measure.
3. **Define k:** state precisely the parameter measured from the input or requirement.
4. **Check the domain:** determine whether \(k\) is bounded by \(n\).
5. **Describe the algorithm:** state processing steps and where the algorithm exploits the parameter.
6. **Formulate recurrence or count states:** determine the number of branches, states, or choices in terms of \(k\).
7. **Count work per state:** express cost in terms of \(n\) and \(k\).
8. **Simplify the expression:** put it into \(f(k)n^c\), \(n^{g(k)}\), or another form.
9. **Classify:** determine whether the proven bound is FPT, XP, or another form.
10. **Analyze memory:** compute memory separately in terms of \(n,k\).
11. **Check encoding:** ensure operations by numeric value are not confused with bit-level cost.
12. **Interpret practically:** assess the values of \(k\) commonly encountered in application data.

### Presentation template

“Let \(n\) be the encoding length of the instance and \(k\) be the solution-size parameter. The algorithm generates at most \(2^k\) states. Each state processes data in \(O(n)\) time. Therefore:

\[
T(n,k)=O(2^k n).
\]

The exponent of \(n\) is a constant independent of \(k\), so the algorithm is FPT with respect to parameter \(k\).”

## 16. Common pitfalls

**Lumping k into n.** Writing a single bound can hide the advantage of small-parameter cases. Express \(T(n,k)\) when the parameter has a distinct role.

**Calling every algorithm polynomial for fixed k FPT.** An \(n^k\) bound is XP; the exponent still depends on \(k\).

**Assuming FPT means polynomial time for all k.** Function \(f(k)\) can grow exponentially or faster. FPT separates parameter dependence from the size exponent.

**Ignoring encoding length of k.** The value \(k\) can be much larger than the number of bits representing it. A \(k\)-step loop is not polynomial in \(\log k\).

**Failing to define the parameter.** State clearly whether \(k\) is solution size, number of exceptions, treewidth, or another quantity.

**Using a parameter that does not reflect the hard structure.** If the parameter is always nearly as large as \(n\), analyzing by it may bring no practical benefit.

**Analyzing only time.** An algorithm can have memory growing as \(2^k\) even if time is written compactly. Report both separately.

**Concluding a problem is not FPT from an XP algorithm.** An \(n^k\) algorithm does not rule out the existence of another algorithm of form \(f(k)n^c\).

**Omitting per-state cost.** Counting search-tree nodes is not enough; multiply by the processing cost at each node.

**Failing to track edge cases.** When \(k=0\), \(k>n\), the graph is empty, or the budget is exceeded, the algorithm must handle them properly.

**Confusing input parameters with structural parameters.** A value written in the input and a quantity derived from structure can have different computation and cost.

## 17. Self-check exercises

### Exercise 1 — Distinguishing n and k

In the Vertex Cover problem, what do \(n\) and \(k\) represent?

**Answer:** \(n\) represents the encoding size of the graph and input data; \(k\) is the limit on the number of vertices allowed in the vertex cover.

### Exercise 2 — FPT form

An algorithm takes \(O(3^k n^4)\) time. With respect to which parameter is it in FPT form?

**Answer:** FPT in \(k\), because \(3^k\) depends only on \(k\) and the exponent \(4\) of \(n\) is constant.

### Exercise 3 — XP form

An algorithm takes \(O(n^{k+2})\) time. Why is this XP form?

**Answer:** For each fixed \(k\), time is polynomial in \(n\), yet the exponent \(k+2\) depends on the parameter.

### Exercise 4 — FPT or XP?

Is the bound \(O(k^2n^3+2^k n)\) in FPT form?

**Answer:** Yes. We can group the \(k\)-dependent coefficients into \(f(k)=k^2+2^k\) and use a fixed exponent of \(n\), such as \(c=3\).

### Exercise 5 — Vertex Cover branching tree

An algorithm has two branches at each level and depth at most \(k\). What is the maximum number of nodes asymptotically?

**Answer:** \(O(2^k)\), because the total number of nodes is \(1+2+\cdots+2^k\).

### Exercise 6 — Time analysis

If each node of the Vertex Cover branching tree is processed in \(O(n)\), what is the total time?

**Answer:** \(O(2^k n)\), which is FPT in \(k\).

### Exercise 7 — Subset brute force

Enumerating all subsets of size \(k\) out of \(n\) elements has a candidate count bounded above by which expression?

**Answer:**

\[
\binom nk\leq n^k.
\]

This is the component leading to an XP bound when the exponent depends on \(k\).

### Exercise 8 — Binary-encoded parameter

Approximately how many bits are needed to encode \(K=2^{30}\)? Can an algorithm looping \(K\) times be considered linear in encoding length?

**Answer:** About 31 bits are needed. Looping \(K\) times is linear in the value \(K\), not in the bit count \(\Theta(\log K)\).

### Exercise 9 — Multiple parameters

An algorithm runs in \(O(2^{k_1+k_2}n^2)\). If we combine \(K=k_1+k_2\), what is the time form?

**Answer:** \(O(2^K n^2)\), which is FPT in the combined parameter \(K\).

### Exercise 10 — Memory

An algorithm uses \(O(2^k n)\) time and \(O(k+n)\) auxiliary memory. Can it be called FPT in time and memory with respect to \(k\)?

**Answer:** Yes. Both bounds have the form of a function of \(k\) times a polynomial with a fixed exponent in \(n\).

### Exercise 11 — Algorithm bound is not problem bound

We have found an XP algorithm for a problem. Does that prove the problem is not in FPT?

**Answer:** No. It only proves an XP algorithm exists. Another FPT algorithm may still exist.

### Exercise 12 — Choosing a parameter

A graph is very large yet has a small vertex cover. Why can the parameter \(k\) be useful?

**Answer:** An FPT algorithm in \(k\) can isolate parameter dependence in a function \(f(k)\), while the exponent of the graph size remains fixed.

## 18. Lesson completion criteria

You have mastered how to separate parameter \(k\) from input size \(n\) when you can:

- Define \(n\) by instance encoding length.
- Clearly identify parameter \(k\) and its structural meaning.
- Express cost as a two-variable function \(T(n,k)\).
- Explain the difference between \(n^{g(k)}\) and \(f(k)n^c\).
- State classes FPT and XP.
- Prove the branching Vertex Cover algorithm takes \(O(2^k n)\) time.
- Explain why brute-force \(k\)-clique gives an XP bound.
- Avoid inferring a problem is not FPT solely from an XP algorithm.
- Distinguish numeric value \(k\) from the bit length encoding \(k\).
- Analyze multiple parameters and memory by parameter.
- Recognize the role of kernelization in reducing instances.

Parameterized analysis keeps two questions separate: how large is the input, and how is its special structure measured by \(k\)? An FPT bound has the form \(f(k)n^c\), with size exponent independent of the parameter; an XP bound allows the exponent to depend on \(k\). When reading or designing algorithms, clearly define \(n\), \(k\), encoding, and per-state cost before concluding.
