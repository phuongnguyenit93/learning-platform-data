# Asymptotic notation with multiple parameters

In many problems, the input size cannot be described by a single number. A graph has a number of vertices \(V\) and a number of edges \(E\); a matrix multiplication has dimensions \(r\), \(s\), \(t\); a text processing algorithm has text length \(n\) and pattern length \(m\); a list of strings has element count \(n\) and total content length \(S\). If all of these are collapsed into one variable without stating the relationship between them, we may obscure the main source of cost or make a conclusion that holds only in certain cases.

Asymptotic notation with multiple parameters helps express time and memory along each dimension of the input. It also forces the analyst to state clearly whether the parameters are independent or constrained, which parameters are treated as fixed, and over which input domain the bound is required to hold uniformly.

This lesson belongs to the **Asymptotic Notation** chapter of the course on analyzing correctness, time, and memory of algorithms. After this lesson, learners will be able to:

- Identify independent parameters describing input scale.
- State \(O\), \(\Omega\), \(\Theta\) bounds for multivariable functions.
- Explain the role of the input domain, constraint relations, and parameter growth regimes.
- Simplify asymptotic expressions when there is justification regarding the relationship between parameters.
- Analyze algorithms on graphs, matrices, text, and data structures with multiple sizes.
- Distinguish fixed parameters from parameters that grow with the input and avoid false conclusions about polynomial time.

## 1. Why are multiple parameters needed?

The notation \(T(n)\) is very convenient when the input has one natural measure, such as the number of elements in an array. However, many data structures have more than one dimension:

| Problem | Parameters | Work can depend on |
|---|---|---|
| Graph traversal | \(V\): number of vertices, \(E\): number of edges | Both number of vertices and number of edges |
| Multiplying an \(r\times s\) matrix by an \(s\times t\) matrix | \(r,s,t\) | Number of multiplications and additions across three dimensions |
| Pattern matching in text | \(n\): text length, \(m\): pattern length | Both text and pattern |
| Processing an array of strings | \(n\): number of strings, \(S\): total length | Number of elements and number of characters |
| Grid/table algorithms | \(r\): number of rows, \(c\): number of columns | Number of cells \(rc\), sometimes each dimension separately |

For example, two graphs having the same \(V=1,000\) vertices, yet one graph having 1,200 edges and the other having nearly half a million edges, will produce different amounts of work for an adjacency-list traversal algorithm. Writing only \(T(V)\) can cause us to overlook the effect of edge density.

When an algorithm has two nested loops, the outer loop running \(n\) times and the inner loop running \(m\) times, the number of times the loop body executes is \(nm\). The expression \(T(n,m)=\Theta(nm)\) preserves information about both parameters. It can only be simplified to \(\Theta(n^2)\) if there is justification that \(m=\Theta(n)\).

## 2. Multivariable cost functions and input domains

A multivariable function has the form:

\[
T:\mathcal{D}\rightarrow\mathbb{R}_{\geq0},
\qquad
T(x_1,x_2,\ldots,x_d)
\]

where \(\mathcal{D}\) is the domain of valid parameter tuples. This domain is very important because parameters often have constraints. For a simple undirected graph:

\[
V\geq1,\qquad
0\leq E\leq\frac{V(V-1)}{2}
\]

Therefore \(V\) and \(E\) are not two completely arbitrary natural numbers. For matrix multiplication, the three dimensions \(r,s,t\) must be positive integers and the input matrix sizes are \(rs\) and \(st\), respectively.

When stating an asymptotic bound, it is necessary to specify how the parameters grow. There are two commonly encountered situations:

1. **Parameters grow together:** for instance \(n\rightarrow\infty\) and \(m\rightarrow\infty\). The bound must hold when each parameter exceeds its corresponding threshold.
2. **One parameter grows while the remaining parameters lie in the allowed domain:** for instance \(V\rightarrow\infty\), while \(E\) can take any valid value from 0 to \(V(V-1)/2\). Then, the bound is considered uniformly over the valid values of \(E\).

A general approach is to clearly specify the domain or regime \(R\) under consideration. For two non-negative functions \(f\) and \(g\), we write:

\[
f=O_R(g)
\]

if there exist a constant \(c>0\) and a sufficiently large threshold such that on all parameter tuples belonging to regime \(R\) past that threshold:

\[
f(\mathbf{x})\leq c\,g(\mathbf{x})
\]

Similarly, \(f=\Omega_R(g)\) if there exists \(c>0\) such that \(f(\mathbf{x})\geq c\,g(\mathbf{x})\), and \(f=\Theta_R(g)\) if both such an upper bound and lower bound hold simultaneously. The constant \(c\) must not depend on the growing parameters; it may depend on the computation model and fixed constants stated in regime \(R\).

If all parameters grow independently in a coordinate-wise sense, one can write explicitly:

\[
f(n,m)=O(g(n,m))
\]

if there exist \(c,n_0,m_0>0\) such that for all valid pairs \(n\geq n_0\), \(m\geq m_0\):

\[
0\leq f(n,m)\leq c\,g(n,m)
\]

Similar definitions apply to \(\Omega\) and \(\Theta\). However, if \(m\) does not necessarily grow, one should not implicitly use the definition "both \(n\) and \(m\) approach infinity". State the bound uniformly in \(n\) and all valid \(m\), or restrict the domain according to a known relationship.

## 3. Meaning of O, Ω, and Θ with multiple parameters

The three asymptotic notations still retain their familiar meanings:

- \(O(g)\): asymptotic upper bound, the cost function does not grow faster than \(g\) beyond a constant factor in the stated regime.
- \(\Omega(g)\): asymptotic lower bound, the cost function is at least of the same order as \(g\).
- \(\Theta(g)\): tight bound, having both an upper bound and a lower bound of the same order.

A point to note is that the function \(g\) can also contain multiple parameters. Example:

\[
T(n,m)=\Theta(nm+n+m)
\]

If \(n,m\geq1\), the product \(nm\) is no smaller than \(n\) or \(m\), so:

\[
T(n,m)=\Theta(nm)
\]

However, if a parameter can equal 0, the simplification above no longer holds at boundary cases. For instance, an outer loop running \(n\) times and an inner loop running \(m\) times can execute 0 inner iterations if \(m=0\), while initialization or checking cost can still be proportional to \(n\). In that case, a full expression such as \(\Theta(n+nm)\) reflects the control cost more accurately.

### 3.1. Upper bound and lower bound are not automatically the same

If we have proved \(T(n,m)=O(nm)\), we only know this is an upper bound. To write \(\Theta(nm)\), we need to prove that the algorithm actually performs at least a number of operations proportional to \(nm\) in the input regime under consideration.

For example, an algorithm has two loops, yet the inner loop can terminate early. The upper bound may be \(O(nm)\), but if the inner loop only runs once for all inputs, then the actual time may be \(\Theta(n)\). The maximum loop iteration count is not enough to prove a lower bound.

## 4. Keep parameters separate or combine into one size?

One can define a combined measure, such as \(N=n+m\), and express time in terms of \(N\). This approach is suitable when the goal is to analyze in terms of total input size. However, it can lose information about the structure of the problem.

For \(n,m\geq1\):

\[
\max(n,m)\leq n+m\leq2\max(n,m)
\]

Therefore:

\[
\Theta(n+m)=\Theta(\max(n,m))
\]

These two ways of writing are equivalent in growth order. But \(nm\) cannot be replaced by an expression solely in terms of \(n+m\) without specifying the relationship between \(n\) and \(m\). With the same sum \(n+m\), the product \(nm\) can be very different:

- \(n=1,m=N-1\) gives \(nm=N-1\).
- \(n\) and \(m\) near \(N/2\) give \(nm\) near \(N^2/4\).

Therefore, an algorithm with \(\Theta(nm)\) time can be just linear in \(N=n+m\) when one dimension is fixed, yet can be quadratic in \(N\) when both dimensions are of comparable size.

A good reporting practice is to keep the multiparameter expression first, then provide simplified cases when the relationship between them is known.

## 5. Example 1: graph traversal by number of vertices and edges

Consider a graph represented by an adjacency list. An algorithm traversing the entire graph needs to:

- Initialize or check the state of \(V\) vertices.
- Traverse the adjacency lists, in which the total number of adjacency entries is proportional to \(E\) for a directed graph and proportional to \(2E\) for an undirected graph.

Therefore, the time to traverse the entire graph is:

\[
T(V,E)=\Theta(V+E)
\]

For BFS or DFS starting from a source vertex, the algorithm only visits vertices reachable from the source. If \(V_r,E_r\) denote the number of vertices and edges in the visited part, a tighter cost is \(O(V_r+E_r)\). The \(\Theta(V+E)\) bound is appropriate for traversing the entire graph or cases where the entire structure must be examined.

### 5.1. Sparse graphs

A sparse graph has a number of edges proportional to the number of vertices, for example:

\[
E=O(V)
\]

Then:

\[
V+E=O(V)
\]

Since \(V\) vertices must always be processed in a full traversal, we have \(T(V,E)=\Theta(V)\) in the sparse graph regime.

### 5.2. Dense graphs

For a simple undirected graph, the maximum number of edges is \(V(V-1)/2\). A dense graph has:

\[
E=\Theta(V^2)
\]

Therefore:

\[
T(V,E)=\Theta(V+E)=\Theta(V^2)
\]

The two cases show that the expression \(V+E\) is more useful than a single conclusion \(O(V^2)\): it preserves the linear cost on sparse graphs and the quadratic cost on dense graphs.

### 5.3. Impact of representation

If an adjacency matrix is used, to traverse the neighbors of a vertex, the algorithm may have to scan an entire row of \(V\) entries. Traversing all vertices this way usually takes \(\Theta(V^2)\), regardless of whether the graph is sparse or dense. For the same problem, different data models lead to different cost expressions.

## 6. Example 2: multiplying two rectangular matrices

Given matrix \(A\) of size \(r\times s\) and matrix \(B\) of size \(s\times t\). The product \(C=AB\) has size \(r\times t\). Each entry:

\[
C_{ij}=\sum_{k=1}^{s}A_{ik}B_{kj}
\]

To compute one entry, the standard algorithm uses \(s\) multiplications and \(s-1\) additions. There are \(rt\) output entries. Therefore, the number of multiplications is \(rst\), the number of additions is \(rt(s-1)\), and the arithmetic time in the simple RAM model is:

\[
T(r,s,t)=\Theta(rst)
\]

with \(r,s,t\geq1\). If we only wrote \(T(n)=\Theta(n^3)\), we would have implicitly assumed all three dimensions equal \(n\). For rectangular matrices, that assumption can be wrong.

Input capacity consists of \(rs+st\) elements, while the result has \(rt\) elements. If all three matrices need to be stored, memory has order:

\[
M(r,s,t)=\Theta(rs+st+rt)
\]

If computed in place or output in blocks, auxiliary memory requirements may differ; the memory-counting convention must be stated clearly.

## 7. Example 3: two lengths in text processing

Suppose the text has \(n\) characters and the search pattern has \(m\) characters. The naive pattern matching algorithm tries the pattern at every possible position:

~~~text
NaiveSearch(text, pattern):
    n = length(text)
    m = length(pattern)
    for start = 0 to n - m:
        j = 0
        while j < m and text[start + j] == pattern[j]:
            j = j + 1
        if j == m:
            report(start)
~~~

Assume \(1\leq m\leq n\). There are \(n-m+1\) starting positions. At each position, the inner loop checks at most \(m\) characters. Therefore, an upper bound is:

\[
T(n,m)=O((n-m+1)m)
\]

and can also be written \(O(nm)\). In the worst case, such as when the text and pattern share long matching prefixes yet mismatch at the last character, the algorithm may check nearly \(m\) characters at every position, so the worst-case bound is:

\[
T(n,m)=\Theta((n-m+1)m)
\]

If \(m>n\), there are no positions to try and the algorithm can finish after the length-check cost, instead of applying the formula above.

Different regimes give different results:

- If \(m\) is a constant, the worst-case time is \(\Theta(n)\).
- If \(m=\Theta(n)\), the worst-case time is \(\Theta(n^2)\).
- If \(m=O(\log n)\), an upper bound is \(O(n\log n)\).

A two-parameter expression accurately represents the effect of pattern length; simplification should only be performed after stating the relationship between \(m\) and \(n\).

## 8. Relationships between parameters and simplification

Common relationships can help simplify expressions:

| Known relationship | Original expression | Can simplify to |
|---|---|---|
| \(m=\Theta(n)\) | \(\Theta(nm)\) | \(\Theta(n^2)\) |
| \(m=O(n)\), \(n\geq1\) | \(O(n^2+nm)\) | \(O(n^2)\) |
| \(m\leq n^2\), \(n\geq1\) | \(O(n^2+m)\) | \(O(n^2)\) |
| \(m=O(1)\) | \(O(nm+n)\) | \(O(n)\) |
| \(m=O(\log n)\) | \(O(nm+n)\) | \(O(n\log n)\) |
| \(n,m\geq1\) | \(\Theta(n+m)\) | \(\Theta(\max(n,m))\) |

Note that the relation \(m=O(n)\) only gives an upper bound. To replace \(\Theta(nm)\) with \(\Theta(n^2)\), \(m=\Theta(n)\) is needed, meaning both linear upper and lower bounds.

### 8.1. Example of conditional simplification

Suppose:

\[
T(n,m)=n^2+nm+m^2
\]

If \(m=\Theta(n)\), all three terms have order \(n^2\), therefore:

\[
T(n,m)=\Theta(n^2)
\]

If \(m=O(1)\), the \(n^2\) term dominates and \(T(n,m)=\Theta(n^2)\).

If \(m=\Theta(n^2)\), the \(m^2\) term dominates and:

\[
T(n,m)=\Theta(n^4)
\]

If the relationship between \(n\) and \(m\) is unknown, the expression \(n^2+nm+m^2\) should be kept. One cannot pick a dominant term over all parameter tuples simply by visual inspection.

## 9. Adding, multiplying, and comparing multiparameter bounds

For non-negative functions on the same parameter domain, the basic rules still apply:

**Adding sequential costs.** If a program executes two stages costing \(O(f)\) and \(O(g)\), the total cost is:

\[
O(f)+O(g)=O(f+g)
\]

It is not always permissible to drop a term. It can only be dropped when it is proved that the term does not exceed the order of the remaining term on the domain under consideration.

**Nested loops.** If the outer loop runs \(f(n,m)\) times and each iteration performs \(g(n,m)\) work, the total cost is usually the product:

\[
O(f)\cdot O(g)=O(fg)
\]

This requires assuming the bound for the inner loop holds on every iteration; if the iteration count or length of the inner loop depends on state, a sum must be formed instead of multiplying two bounds arbitrarily.

**Comparison over a domain.** To prove \(f(n,m)=O(g(n,m))\), find a constant independent of \(n,m\) such that the inequality holds across the entire stated domain. A relationship that holds when \(m\leq n\) may fail when \(m\) is unbounded.

For example, \(n+m=O(n)\) only holds if \(m=O(n)\). If \(m\) can be arbitrarily large relative to \(n\), \(m\) cannot be dropped. Similarly, \(n^2+m=O(n^2)\) requires the assumption \(m=O(n^2)\).

## 10. Fixed parameters and input parameters

In a problem, a parameter may be held fixed as the input size grows. For example, an algorithm processes \(n\) records, each having at most \(k\) fields, where \(k\) is a constant prescribed by the format. Then, \(O(nk)\) can simplify to \(O(n)\).

However, if \(k\) is user-provided data and can grow along with \(n\), then \(k\) is not a constant. In that case \(O(nk)\) cannot automatically be called linear in \(n\).

An important point when speaking of polynomial time is that the exponent must be fixed, independent of input size. If \(k\) is fixed, \(O(n^k)\) is polynomial in \(n\). If \(k\) is also an input parameter, the expression \(n^k\) is generally not polynomial time in the total input size \(N=n+k\).

Therefore, when a problem states "for fixed \(k\)", record that assumption in the analysis. When \(k\) varies, \(k\) must be kept in the cost function or an appropriate parameterized analysis framework must be used.

## 11. Input size and data representation

Two logical parameters may not be enough if the representation size of elements also varies. For instance, a graph has \(V\) vertices and \(E\) edges, yet each vertex label can be a large integer or a long string. If the algorithm only traverses the link structure, \(V,E\) may suffice; if it compares or copies labels, the total label length \(S\) must be added.

A cost function can have the form:

\[
T(V,E,S)=O(V+E+S)
\]

where \(V+E\) describes structural operations and \(S\) describes the work of reading label contents. If labels have fixed length, \(S=O(V)\) and it can simplify to \(O(V+E)\). If label lengths vary, \(S\) must not be dropped when the algorithm actually reads all labels.

Similarly, for a matrix containing large integers, the number of multiplications in terms of matrix dimensions does not describe the entire bit cost if operand lengths also grow. In that case, an additional parameter \(b\) for the number of bits per element must be kept or a bound in terms of \(b\) must be stated.

## 12. How to read a multiparameter expression

When encountering \(T(n,m)=O(nm+n+m)\), interpret each component:

- \(nm\) may come from a pair of loops or comparing all pairs of elements.
- \(n\) may come from initializing or scanning the first list.
- \(m\) may come from reading or scanning the second list.
- The relationship between \(n\) and \(m\) determines whether the expression can be simplified.

This expression does not mean the time is always the product \(nm\). If \(n,m\geq1\), the product already dominates the remaining two terms and \(O(nm)\) can be written. However, if one dimension can be 0, initialization costs can still exist; appropriate terms must be kept or boundary cases separated.

When a bound is reported, one must know whether it is:

- An upper bound for all valid inputs.
- A lower bound in the worst case or a specific class of inputs.
- A tight bound in a specified growth regime.
- An expected bound under a stated input distribution or random choice.

The notations \(O\), \(\Omega\), \(\Theta\) by themselves do not say whether it is best-case, worst-case, or average-case. Those attributes must be described separately.

## 13. Common mistakes

- **Combining parameters too early.** Replacing \(n,m\) with one composite variable can hide the case where one dimension is much larger than the other.
- **Assuming parameters are of the same size without justification.** \(m\) may only be replaced with \(n\) when the problem or input domain provides the corresponding relationship.
- **Dropping a term before proving it is dominated.** \(n+m=O(n)\) is false if \(m\) can grow larger than \(n\) without bound.
- **Confusing an upper bound with a tight bound.** Having \(O(nm)\) is not enough to conclude \(\Theta(nm)\).
- **Not stating the input domain.** Graphs, matrices, and strings all have their own size constraints; bounds must hold on the valid domain.
- **Using constants dependent on growing parameters.** Coefficients in asymptotic definitions must be independent of varying parameters.
- **Treating an input parameter as a constant.** A user-chosen \(k\) does not automatically become a constant just to make a formula concise.
- **Ignoring data representation.** Counting vertices or elements does not yet reflect the cost of reading long labels, large integers, or strings.
- **Not distinguishing growth regimes.** A bound uniform over all valid \(m\) can differ from a bound when \(m=\Theta(n)\).

## 14. Procedure for analyzing multiparameter functions

Before concluding complexity, follow this sequence:

1. List all parameters that can vary and explain the meaning of each parameter.
2. Determine the valid domain and constraints among parameters.
3. Choose the cost model: RAM operations, bits, memory, I/O, or a specific resource.
4. Count the work in terms of each parameter, keeping the multivariable expression intact.
5. Determine the growth regime: all growing together, one growing uniformly with respect to another, or some parameters held fixed.
6. Prove upper and lower bounds separately if wanting to conclude \(\Theta\).
7. Simplify the expression only when parameter relationships guarantee the dropped terms do not dominate.
8. Report both the general expression and important cases such as sparse, dense, long, or balanced-size inputs.

## 15. Practice exercises

**Exercise 1.** An algorithm executes \(n\) outer loops and \(m\) inner loops on each iteration. Write the time in terms of two parameters. If \(m=\Theta(n)\), what is the simplified expression?

**Answer hint:** There are \(nm\) executions of the loop body, so the time is \(\Theta(nm)\) if each iteration takes constant time and \(n,m\geq1\). When \(m=\Theta(n)\), the time becomes \(\Theta(n^2)\).

**Exercise 2.** An algorithm traversing an entire graph using an adjacency list takes \(\Theta(V+E)\) time. Simplify in the case of a sparse graph \(E=O(V)\) and a dense graph \(E=\Theta(V^2)\).

**Answer hint:** For a sparse graph, \(V+E=O(V)\), while the cost of examining \(V\) vertices creates a linear lower bound, so the time is \(\Theta(V)\). For a dense graph, \(E=\Theta(V^2)\) dominates \(V\), so the time is \(\Theta(V^2)\).

**Exercise 3.** A program has time \(T(n,m)=n^2+nm+m^2\). Determine the order when \(m=\Theta(n)\), when \(m=O(1)\), and when \(m=\Theta(n^2)\).

**Answer hint:**

- If \(m=\Theta(n)\), all three terms have order \(n^2\), so \(T=\Theta(n^2)\).
- If \(m=O(1)\), the \(n^2\) term dominates, so \(T=\Theta(n^2)\).
- If \(m=\Theta(n^2)\), the \(m^2\) term has order \(n^4\), so \(T=\Theta(n^4)\).

**Exercise 4.** An algorithm processes \(n\) records, each having at most \(k\) fields. When can \(O(nk)\) be written as \(O(n)\)? Why is this not allowed when \(k\) is an unbounded input data value?

**Answer hint:** If \(k\) is a constant independent of \(n\), we have \(nk=\Theta(n)\) in \(n\). If \(k\) can grow with the input, the factor \(k\) is no longer a constant; the time must keep the form \(O(nk)\) or be simplified based on a specific relationship between \(k\) and \(n\).

## Conclusion

Asymptotic notation with multiple parameters more accurately describes problems with multiple size dimensions such as graphs, matrices, text, and arrays of variable-sized elements. An asymptotic conclusion must be tied to the input domain, the relationships between parameters, and the growth regime under consideration. Keep parameters separate during counting, prove upper and lower bounds on the same domain, and only then simplify using known relationships. This approach ensures the complexity expression reflects the true sources of cost and avoids misjudgment when the scales of dimensions vary independently.
