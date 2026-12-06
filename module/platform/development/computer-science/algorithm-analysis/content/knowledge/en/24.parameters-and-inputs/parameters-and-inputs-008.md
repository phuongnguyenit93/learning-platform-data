# XP where the exponent of n may depend on the parameter

## XP where the exponent of n may depend on the parameter

In parameterized algorithm analysis, we measure running time not only in terms of the input size \(N\), but also in terms of a parameter \(k\) describing the structure or difficulty of the instance. An algorithm belongs to class **XP** if its running time has the form:

\[
\boxed{T(N,k)=N^{g(k)}}
\]

where \(N\) is the size of the entire input and \(g\) is a computable function depending only on the parameter. For each fixed value of k, the exponent \(g(k)\) is a constant, so the algorithm runs in polynomial time in N on that parameter slice. However, the exponent can grow as k grows.

The point to recognize is that “polynomial for each fixed k” does not mean “a single polynomial applying uniformly for all k.” If k is part of the input and can grow along with N, the expression \(N^{g(k)}\) can grow very rapidly. This is why XP is distinguished from class FPT, where running time has the form \(f(k)N^c\), with exponent c independent of k.

This lesson belongs to the **Parameters and Data Properties** chapter of the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. The XP perspective helps evaluate algorithms when a feature of the input is kept small or fixed, yet the exponent of data size still depends on that feature.

After this lesson, the learner can:

- Describe a parameterized problem \((\Pi,k)\) and distinguish input size N from parameter k.
- Define class XP via running time \(N^{g(k)}\).
- Explain why each fixed-k slice has polynomial time.
- Distinguish XP from FPT by where k appears in the time expression.
- Analyze the \(N^k\) brute-force algorithm and recognize that it belongs to XP.
- Construct the k-Clique example by enumerating vertex sets.
- Explain why an XP algorithm can become very slow as k grows.
- Read the cases of constant k, k growing as log N, and k growing as N correctly.
- Recognize the impact of input encoding and parameter selection.
- Avoid confusing XP with uniform polynomial algorithms or practically efficient algorithms.

## 1. Why is parameterized analysis needed?

Conventional complexity analysis expresses time in terms of input size N. However, two inputs with the same N can differ significantly in an important characteristic.

For example, a graph with n vertices can be queried for whether it contains a clique of size k. When n is fixed, the case k=3 and the case k=40 can be very different. Similarly:

- A scheduling problem with number of machines k.
- A graph problem with minimum vertex cover size k.
- A string problem with number of distinct symbols k.
- An optimization problem with budget or allowed choices k.
- A network problem having a tree decomposition of width k.

Parameter k represents an aspect we want to track separately. Parameterized analysis asks: how does the algorithm behave when N is large while k is small?

### 1.1. Input size and parameter are two different quantities

Notation:

- N: encoding length of the entire input.
- k: parameter value of the instance.
- \(\Pi\): underlying problem.
- \((\Pi,k)\): problem \(\Pi\) considered with parameter k.

For a graph with n vertices and m edges, input size can be \(N=\Theta(n+m)\) in an appropriate edge-list or adjacency-list representation. If the parameter is the clique size sought, then k is an integer given alongside the input.

One should not assume by default that N is simply the number of vertices n. When analyzing precisely, use the actual encoding length, especially when the input contains large integers, weights, or constraint lists.

### 1.2. A parameter is not necessarily a constant

Parameter k can:

- Be held fixed in a problem family.
- Be much smaller than N yet still grow with N.
- Be a fraction of N.
- Be determined from input structure, such as treewidth or the number of vertices to delete.

When k is fixed, we can analyze the corresponding slice. When k varies with N, that relation must be substituted into the time formula to evaluate the growth rate.

### 1.3. Same problem, multiple ways to choose a parameter

A problem can have many reasonable parameters. For instance, for graph problems, we can choose:

- Number of vertices to select.
- Number of vertices to delete to achieve a property.
- Treewidth.
- Number of connected components.
- Maximum degree.

An algorithm may belong to XP under one parameter yet behave differently under another. Therefore, the statement “the problem belongs to XP” must be understood together with the chosen parameterization.

## 2. Definition of class XP

A parameterized problem \((\Pi,k)\) belongs to XP if there exists an algorithm and a computable function g such that running time is bounded by:

\[
\boxed{T(N,k)=O(N^{g(k)})}
\]

There may also be a factor depending only on k, e.g. \(f(k)N^{g(k)}\). Under the standard definition and sufficiently large N, this factor can be absorbed into the exponent by adjusting g. The important point is that the exponent of N is allowed to depend on k.

An equivalent formulation is: for each fixed value of k, instances with parameter equal to k can be solved in polynomial time in N, and there is a single uniform algorithm that does so for all k.

### 2.1. Why is it called “slice-wise polynomial”?

For each fixed k, \(g(k)\) becomes a constant. Then:

\[
T(N,k)=O(N^{c_k})
\]

with \(c_k=g(k)\).

We call the set of instances with fixed parameter k the k-slice. On each slice, the algorithm runs in polynomial time. However, the polynomial degree \(c_k\) can differ across slices.

Example:

\[
T(N,k)=N^{k+2}
\]

- For k=1: \(O(N^3)\) time.
- For k=2: \(O(N^4)\) time.
- For k=5: \(O(N^7)\) time.
- For k=10: \(O(N^{12})\) time.

Each fixed-k case is a polynomial, yet there is no single fixed exponent applying to all k.

### 2.2. The exponent function must be computable

In the XP definition, function g must be a computable function. This requires the exponent to be determined by a finite computational rule from the parameter; it does not require g to be computable in polynomial time in k.

The definition does not require g to be polynomial, linear, or monotonic. It can grow fast, such as:

\[
g(k)=k,\qquad g(k)=k^2,\qquad g(k)=2^k
\]

When g grows rapidly, the algorithm can be very expensive even for relatively small values of k.

### 2.3. One uniform algorithm for all k

XP does not mean writing a separate program for each constant k and stopping there. A unified algorithm is needed that takes the input and parameter and has time bounded by \(N^{g(k)}\).

Fixing k in analysis only helps determine the polynomial degree on the corresponding slice. The algorithm must still handle every valid value of k.

## 3. Comparing XP and FPT

Class FPT (Fixed-Parameter Tractable) requires running time:

\[
\boxed{T(N,k)=f(k)\cdot N^c}
\]

where f is a function depending only on k, and c is a constant independent of k.

The difference lies in where the parameter sits:

- XP allows k to appear in the exponent of N.
- FPT allows k to appear in the factor f(k), yet the exponent of N must be fixed.

| Characteristic | XP | FPT |
|---|---|---|
| Typical time form | \(N^{g(k)}\) | \(f(k)N^c\) |
| Exponent of N | May depend on k | Independent of k |
| For fixed k | Polynomial in N | Polynomial in N |
| As k grows | Exponent may grow | Parameter factor grows |
| Class relation | Contains FPT | Contained in XP |

We have the inclusion:

\[
\boxed{FPT\subseteq XP}
\]

Indeed, if running time is \(f(k)N^c\), we can pick a sufficiently large function g(k) so that for sufficiently large N, this expression is bounded by \(N^{g(k)}\).

In parameterized complexity theory, FPT is believed to be strictly smaller than XP, though proving the two classes distinct is an open problem within standard hypotheses. One should not present the difference between the two definitions as a proof that the two classes are definitely unequal.

### 3.1. Comparison example

Consider two algorithms:

\[
T_1(N,k)=N^k
\]

and:

\[
T_2(N,k)=2^kN^3
\]

The first algorithm belongs to XP because the exponent is k. The second algorithm belongs to FPT because the factor \(2^k\) depends only on k and the exponent 3 is fixed.

When k=2, both have low-degree polynomial form. When k is large, \(N^k\) can grow far faster than \(2^kN^3\).

One cannot look only at one small pair of N and k values and conclude the complexity class. One must examine the asymptotic form and where the parameter appears in the expression.

### 3.2. Why cannot \(N^k\) be absorbed into \(f(k)N^c\)?

Suppose one wants to write:

\[
N^k=f(k)N^c
\]

with c fixed and f depending only on k. Dividing both sides by \(N^c\):

\[
N^{k-c}=f(k)
\]

If k>c, the left-hand side still depends on N. It is impossible to choose a factor depending only on k to equate the expressions for all N.

Therefore, a parameter-dependent exponent is an essential difference, not just an alternate way of writing a parameter factor.

## 4. Basic example: brute-forcing subsets of size k

Given a set of n elements. The problem asks to check whether there exists a subset of size k satisfying a certain condition.

A simple algorithm can enumerate all subsets of size k:

1. Generate a subset S with k elements.
2. Check the condition on S.
3. If satisfied, answer Yes.
4. If all have been checked without finding one, answer No.

The number of subsets to examine is:

\[
\binom nk\le n^k
\]

If checking each subset takes polynomial time in N and k, total time has the form:

\[
O(n^k\cdot \operatorname{poly}(N,k))
\]

Because k sits in the exponent of n, this is an XP algorithm with respect to parameter k.

### 4.1. Why is this XP?

For fixed k, the subset count \(\binom nk\) is a polynomial in n of degree k. For example:

- k=1: n sets.
- k=2: \(O(n^2)\) sets.
- k=3: \(O(n^3)\) sets.
- k=4: \(O(n^4)\) sets.

Each fixed-k slice has polynomial time. Yet as k increases, the polynomial degree increases accordingly.

### 4.2. Not every enumeration is XP

If an algorithm enumerates all \(2^n\) subsets of an n-element set, running time is \(O(2^n)\). If parameter k does not reduce the number of sets to inspect, one cannot conclude the algorithm belongs to XP in k merely because the problem has a parameter.

To prove XP, one must derive a bound of the form \(N^{g(k)}\), with g depending only on k.

## 5. Standard example: the k-Clique problem

**k-Clique problem:** Given an undirected graph \(G=(V,E)\) and an integer k. Does G have a clique of at least k vertices?

A clique is a set of vertices in which every pair of distinct vertices in the set is connected by an edge.

The parameter here is k, the size of the clique sought.

### 5.1. Brute-force algorithm

Assume the graph has n vertices. We inspect all sets S consisting of exact size k vertices:

    k-Clique-XP(G, k):
        for each subset S of V with |S| = k:
            if every pair of distinct vertices in S is an edge:
                return YES
        return NO

A set S is a clique when every pair of vertices in S has an edge. There are \(\binom nk\) such sets, and checking one set takes \(O(k^2)\) edge lookups using an appropriate structure.

Total time:

\[
T(n,k)=O\left(\binom nk k^2\right)
\]

Using the bound \(\binom nk\le n^k\):

\[
\boxed{T(n,k)=O(n^k k^2)}
\]

If N is the graph encoding size, this expression is bounded by \(N^{g(k)}\) for a suitable function g. Therefore k-Clique belongs to XP with respect to parameter k.

### 5.2. Example of candidate counts

For n=100:

| k | Maximum sets to check by \(\binom{100}{k}\) |
|---:|---:|
| 1 | 100 |
| 2 | 4,950 |
| 3 | 161,700 |
| 4 | 3,921,225 |
| 5 | 75,287,520 |

Candidate count grows rapidly as k increases. This table illustrates why an algorithm with fixed polynomial degree for each k can still be impractical when k is not small.

### 5.3. Case where k is greater than n

If k>n, the graph cannot have a clique of size k, so the algorithm can immediately answer No. Cases k=0 or k=1 can be handled separately according to problem conventions.

These edge cases do not change the XP analysis, yet must be handled for the algorithm to be correct on all inputs.

### 5.4. What this algorithm proves and does not prove

The brute-force algorithm proves k-Clique belongs to XP. It does not prove that k-Clique does not belong to FPT. To prove a problem is not in FPT, an appropriate parameterized hardness argument is required; the fact that a known algorithm has a k-dependent exponent is not enough.

## 6. A problem can have both XP and FPT algorithms

Consider k-Vertex-Cover: given a graph G and an integer k, ask whether at most k vertices can be chosen so that every edge is covered. A vertex cover is a vertex set containing at least one endpoint of every edge.

### 6.1. Enumeration algorithm is XP

We can enumerate every set S of at most k vertices, then check whether every edge has at least one endpoint in S.

The number of sets to check does not exceed:

\[
\sum_{i=0}^{k}\binom ni
\le (k+1)n^k
\]

One check takes polynomial time in graph size. Thus the algorithm takes \(N^{O(k)}\) time, belonging to XP.

### 6.2. Branching algorithm is FPT

There is a simple algorithm that is better in terms of parameter dependence:

1. If the graph has no edges left, answer Yes.
2. If k<0 while edges remain, answer No.
3. Pick an uncovered edge uv.
4. Every vertex cover must contain u or v.
5. Create two branches: pick u and decrease k by 1; or pick v and decrease k by 1.

Each branch reduces budget k, so the search-tree depth is at most k. The tree has at most \(2^k\) leaves. Each node does polynomial work, such as finding an edge and updating the graph.

Therefore time has the form:

\[
O(2^k\cdot \operatorname{poly}(N))
\]

This is FPT.

### 6.3. Lesson

A brute-force algorithm may prove only XP, whereas a better-structured algorithm places the problem in FPT. Parameterized analysis does not stop at counting cases; it also seeks to confine parameter dependence to the leading factor.

## 7. Reading the growth rate when k varies with N

The phrase “fixed k” must be understood carefully. In one slice, we keep k unchanged and let N grow. In applications, k may vary along with N. Time must then be evaluated under the relation k(N).

Consider:

\[
T(N,k)=N^k
\]

### 7.1. k is constant

If k=4 for all inputs in the family under consideration:

\[
T(N,4)=N^4
\]

This is degree-4 polynomial time.

### 7.2. k grows logarithmically

If \(k=\log N\), then:

\[
N^k=N^{\log N}
=2^{(\log_2N)^2}
\]

This is quasi-polynomial time, larger than any fixed polynomial yet smaller than \(2^{N^\epsilon}\) for every constant \(\epsilon>0\) when N is sufficiently large.

### 7.3. k grows as square root

If \(k=\sqrt N\), then:

\[
N^k=2^{\sqrt N\log_2N}
\]

This is super-polynomial time and still smaller than \(2^{N}\) for sufficiently large N, yet can be very large in practice.

### 7.4. k grows linearly with N

If \(k=\Theta(N)\), then:

\[
N^k=2^{\Theta(N\log N)}
\]

This is larger than exponential form \(2^{cN}\) for constant c.

### 7.5. Meaning of the cases

| Relation of k | Time \(N^k\) | Interpretation |
|---|---|---|
| k=O(1) | Fixed-degree polynomial | Can be treated as a polynomial algorithm on this family |
| k=O(log N) | \(2^{O((\log N)^2)}\) | Quasi-polynomial |
| k=\(\sqrt N\) | \(2^{\Theta(\sqrt N\log N)}\) | Super-polynomial |
| k=\(\Theta(N)\) | \(2^{\Theta(N\log N)}\) | Very large, exponential in \(N\log N\) |

This is an analysis of the form \(N^k\). For general XP \(N^{g(k)}\), the specific function g must be substituted before concluding the growth rate.

## 8. XP and polynomiality on each slice

XP can be pictured as a family of subproblems formed by fixing the parameter.

Set:

\[
\Pi_k=\{x\mid \kappa(x)=k\}
\]

where \(\kappa(x)\) is the parameter value of input x.

If \((\Pi,\kappa)\in XP\), then for each fixed k, there exists a polynomial \(p_k(N)\) such that the algorithm solves inputs in \(\Pi_k\) in time not exceeding \(p_k(N)\).

The degree of \(p_k\) can depend on k.

### 8.1. Examples of slices

For the brute-force k-Clique algorithm, when fixing k:

- Slice k=2: check all pairs of vertices.
- Slice k=3: check all triples of vertices.
- Slice k=4: check all quadruples of vertices.

Each slice is a problem with polynomial time in the number of vertices. Yet the polynomial degree is not bounded by a common constant as k increases.

### 8.2. Uniformity of the algorithm

Two statements must be distinguished:

- For each k, there exists a separate polynomial algorithm solving slice k.
- There exists a single general algorithm, taking k as input, with time bound \(N^{g(k)}\).

The XP definition uses the second statement. Merely proving that each slice has some algorithm without describing a uniform way to execute it is not enough to construct an XP algorithm.

### 8.3. Function g can grow very fast

If \(g(k)=2^k\), time is:

\[
N^{2^k}
\]

For each fixed k, this is still polynomial in N. Yet as k increases, the exponent can grow far beyond what is feasible.

Therefore, knowing a problem is in XP is only a result about the form of parameter dependence; it does not guarantee the algorithm is useful for large parameters.

## 9. Which parameters put an algorithm in XP?

A problem does not have a unique parameter. Choosing a parameter is part of problem modeling.

### 9.1. Solution-size parameters

For example, k is the number of vertices to select in clique, vertex cover, or independent set. Brute-forcing sets of size k typically yields an \(N^{O(k)}\) bound, thus giving a natural XP algorithm.

### 9.2. Structural parameters

Parameters such as treewidth, pathwidth, feedback vertex set size, or number of vertices to delete can describe the structural complexity of a graph.

A dynamic programming algorithm over a tree decomposition can have a state count of the form \(N^{O(k)}\). Then the algorithm belongs to XP with respect to the structural parameter k.

### 9.3. Special-object count parameters

A problem can use k as the number of machines, number of resource types, number of colors, number of special constraints, or number of variables allowed to change.

If the algorithm enumerates assignments to the k objects and processes the rest polynomially, an XP bound can be obtained.

### 9.4. Same algorithm, different parameters

Suppose an algorithm's running time is \(N^{k+2}\). If we choose k as the number of special objects, the algorithm may belong to XP. Yet if k is defined as another quantity that does not control the exponent, this expression does not prove XP in the new parameter.

The parameter must appear properly in the time bound.

## 10. From an XP algorithm to a clear bound description

When proving XP, one should not write only “for fixed k, the algorithm runs in polynomial time.” State specifically:

1. Input size N.
2. Parameter k.
3. Number of states, candidates, or branches to inspect.
4. Cost of processing each state.
5. Total time.
6. Exponent function g(k).
7. Reason g is a computable function.

For example, if there are \(N^{2k}\) states and each state is processed in \(O(N^3)\) time, total time is:

\[
O(N^{2k+3})
\]

We can choose:

\[
g(k)=2k+3
\]

and conclude the algorithm belongs to XP.

### 10.1. Adding and multiplying costs

If an algorithm executes two phases with times \(N^{g_1(k)}\) and \(N^{g_2(k)}\), total time is:

\[
N^{g_1(k)}+N^{g_2(k)}
=O(N^{\max(g_1(k),g_2(k))})
\]

If two nested loops create \(N^{g_1(k)}\) cases and each case performs \(N^{g_2(k)}\) operations, total time is:

\[
N^{g_1(k)+g_2(k)}
\]

It remains XP if the exponents depend only on k.

### 10.2. Parameter-dependent factor

Suppose running time is:

\[
T(N,k)=k!\cdot N^{k+2}
\]

The factor \(k!\) depends only on k. This expression still has XP form. In practice, the factor k! can make the algorithm hard to run even for small N.

When reporting complexity, retain this factor so readers see the practical parameter cost, even though the class definition can absorb it into the exponent function.

### 10.3. Memory cost

XP is a time classification, yet memory must also be analyzed separately. If the algorithm stores \(N^{g(k)}\) states, memory can have XP form. If it traverses sequentially and stores only a polynomial-size state, memory can be much lower.

One must not infer XP memory solely from XP time or vice versa.

## 11. XP in dynamic programming

Some dynamic programming algorithms have table dimensionality depending on the parameter.

Suppose a state has k coordinates, each taking at most N values. Then the number of states can be:

\[
N^k
\]

If each state is computed in polynomial time, total time has the form:

\[
N^{k+c}
\]

with fixed c. This is XP in k.

### 11.1. Example of a k-dimensional table

Suppose a problem has state:

\[
DP[i_1,i_2,\ldots,i_k]
\]

with each \(i_j\in\{0,\ldots,N\}\). The table has at most \((N+1)^k\) cells.

If each cell is updated in O(k) time:

\[
T(N,k)=O(k(N+1)^k)
\]

This is XP. When k is fixed, the table has polynomial size; as k grows, the number of cells grows very rapidly.

### 11.2. Optimizing memory does not necessarily change the time class

We can store only a few layers of the table to reduce memory. If the number of states to compute remains \(N^k\), time can still be XP.

Similarly, state compression or better data structures can reduce constant factors yet do not remove k from the exponent.

### 11.3. When should we look for a different algorithm?

If the parameter often takes large values, an \(N^k\) table may be impractical. We should look for:

- A smaller state structure.
- Branching with depth depending on k.
- Kernelization to reduce data size.
- Dynamic programming with \(f(k)\operatorname{poly}(N)\) states.
- Another parameter reflecting structure better.

These techniques can move an algorithm from XP to FPT if the exponent of N becomes a constant independent of k.

## 12. XP and algorithm selection in practice

Belonging to XP does not mean an algorithm is runnable for all parameter values. An XP algorithm can be very useful if k is always small in real data, yet insufficient when k often grows.

### 12.1. When k is small

If k typically lies in a small set such as 1, 2, 3, or 4, an \(N^k\) algorithm may have acceptable performance. Empirical measurement on representative input sizes is needed to confirm.

### 12.2. When k grows

If k grows with input size, time can shift from polynomial to super-polynomial or exponential. One should not use the phrase “polynomial” while dropping the fixed-k condition.

### 12.3. Parameter cost in systems

A real system needs to consider:

- Distribution of k values on real data.
- Maximum value of k.
- Memory for states or candidates.
- Cost of generating combinations.
- Data access and I/O costs.
- Preprocessing time.
- Ability to stop early when a solution is found.

Empirical measurement helps identify the regime of k where an XP algorithm remains suitable. It does not replace asymptotic proofs yet adds information about constants and real data.

### 12.4. Multithreading does not eliminate the exponent

Checking subsets can be parallelized. That can reduce wall-clock time if enough processors are available, yet the total number of candidates remains \(\binom nk\).

One must distinguish total work, span, and number of processors. A sequential XP algorithm does not automatically become FPT merely because many candidates are checked concurrently.

## 13. How to prove a problem belongs to XP

A proof can follow this template:

**Step 1 — State the parameter.** Identify what k measures and let N be input size.

**Step 2 — Describe the algorithm.** State the processing steps for every valid input.

**Step 3 — Count cases.** Prove that the number of subsets, states, branches, or configurations to examine does not exceed \(N^{g_1(k)}\).

**Step 4 — Compute per-case cost.** Prove one case is processed in \(N^{g_2(k)}\) or a fixed polynomial.

**Step 5 — Multiply costs.** Deduce total time does not exceed \(N^{g(k)}\), with g depending only on k.

**Step 6 — Check computability.** Show that g is a computable function.

**Step 7 — Conclude with proper scope.** State that the problem belongs to XP with respect to parameter k. Do not automatically conclude FPT.

### 13.1. Example proof for k-Clique

- Parameter: k, size of the clique sought.
- Data size: N, graph encoding.
- Number of vertex sets of size k: \(\binom nk\le n^k\le N^k\).
- Cost of checking each set: \(O(k^2)\).
- Total time: \(O(N^k k^2)\).
- Choose \(g(k)=k+2\) after absorbing polynomial factors in k into an appropriate exponent.

Therefore, k-Clique belongs to XP in k.

### 13.2. Do not over-conclude

From the algorithm above, we have only proven that an XP algorithm exists. One cannot deduce:

- The problem is not in FPT.
- Every algorithm requires \(N^{\Omega(k)}\).
- No algorithm can beat brute force.
- The algorithm will be slow on all inputs.
- The problem is hard under every parameterization.

These conclusions require separate proofs.

## 14. Common pitfalls

1. **Confusing XP with FPT.** \(N^k\) is XP form; \(2^kN^3\) is FPT form.
2. **Calling \(N^k\) uniformly polynomial.** It is polynomial only when k is fixed; the exponent varies with k.
3. **Failing to state the parameter.** A bound with a k-dependent exponent is meaningful only when k is clearly defined.
4. **Using n ambiguously.** Distinguish vertex count, element count, and total encoding length N.
5. **Proving only individual slices separately.** A uniform algorithm and computable exponent function are required.
6. **Omitting per-candidate checking cost.** Candidate count is not total time if each check takes work.
7. **Omitting parameter-dependent factors in k.** Factors can be large and strongly affect practical feasibility.
8. **Assuming XP means easy.** XP guarantees polynomial time only on each fixed-parameter slice.
9. **Assuming an XP algorithm cannot be improved to FPT.** Another algorithm may move k out of the exponent.
10. **Inferring a problem is not in FPT from a brute-force algorithm.** Existing algorithms do not prove lower bounds for all algorithms.
11. **Ignoring parameter encoding.** Integer encoding size and integer value can differ greatly.
12. **Confusing parallelization with FPT.** Running many branches concurrently does not automatically change total work or the form of parameter dependence.
13. **Using a bound in k yet concluding for another parameter.** Each parameterization requires its own analysis.
14. **Ignoring edge cases.** Cases like k=0, k>n, or empty data must be handled properly.
15. **Concluding practical runtime solely from notation.** Constants, k distribution, memory, and I/O must be examined.

## 15. Self-check exercises

### Exercise 1: Identifying XP

An algorithm has running time \(N^{k+3}\). Does it belong to XP in k?

**Answer:**

Yes. Choose \(g(k)=k+3\), which is a computable function depending only on k.

### Exercise 2: Identifying FPT

An algorithm has running time \(3^kN^4\). Which of the two classes XP and FPT does it belong to?

**Answer:**

It belongs to FPT because the exponent of N is 4, independent of k. Since FPT is contained in XP, it also belongs to XP.

### Exercise 3: Comparing two forms

Why can \(N^k\) not be written as \(f(k)N^3\) with f depending only on k for all N and k?

**Answer:**

Dividing by \(N^3\), we need \(f(k)=N^{k-3}\), yet the right-hand side still depends on N if k>3. Thus f cannot be chosen depending only on k.

### Exercise 4: Number of candidates

There are n=20 elements and we need to enumerate subsets of size k=2. How many sets are there?

**Answer:**

\[
\binom{20}{2}=\frac{20\cdot19}{2}=190
\]

### Exercise 5: Checking a clique

How many vertex pairs must a set of k vertices check to confirm it is a clique?

**Answer:**

\[
\binom{k}{2}=O(k^2)
\]

### Exercise 6: XP conclusion for k-Clique

If there are \(\binom nk\) sets to examine and each set is checked in \(O(k^2)\), what is total time?

**Answer:**

\[
O\left(\binom nk k^2\right)
\subseteq O(n^k k^2)
\]

This is an XP bound in k.

### Exercise 7: Fixed slice

For \(T(N,k)=N^{2k+1}\), when k=3 what is the running time?

**Answer:**

\[
T(N,3)=N^7
\]

This is a degree-7 polynomial on slice k=3.

### Exercise 8: k growing as log N

For \(T(N,k)=N^k\) and \(k=\log_2N\), rewrite the time as a base-2 exponential.

**Answer:**

\[
N^{\log_2N}=2^{(\log_2N)^2}
\]

This is quasi-polynomial.

### Exercise 9: Does XP mean not FPT?

A brute-force algorithm runs in \(N^k\) for a problem. Can we conclude the problem is not in FPT?

**Answer:**

No. We only know this specific algorithm belongs to XP. Another algorithm running in \(f(k)N^c\) may exist.

### Exercise 10: Vertex cover branching

In the algorithm that picks an edge uv and branches on picking u or v, how many leaves does a search tree of depth at most k have?

**Answer:**

At most \(2^k\) leaves. If each node processes in time polynomial in N, time has the form \(O(2^k\operatorname{poly}(N))\), which is FPT.

### Exercise 11: Exponent function

An algorithm runs in \(N^{2^k}\). Does it belong to XP?

**Answer:**

Yes. Choose \(g(k)=2^k\), which is a computable function. However, the exponent grows very fast so the algorithm may be hard to use as k grows.

### Exercise 12: Unused parameter

An algorithm runs in \(2^N\), while the problem has a parameter k yet the time bound does not depend on k. Can we conclude it belongs to XP in k?

**Answer:**

Not from this bound. XP requires time bounded by \(N^{g(k)}\). \(2^N\) is not bounded by a polynomial in N with an exponent depending only on a fixed k.

### Exercise 13: Encoding size

An input has n vertices and m edges. Why should N not always be replaced by n in the time bound?

**Answer:**

Because encoding length also depends on the number of edges and the representation. In a dense graph, m can be \(\Theta(n^2)\), so N can be significantly larger than n.

### Exercise 14: Choosing a parameter

An algorithm has running time \(N^{k+2}\), where k is the number of special constraints. If we change the parameter to the number of graph vertices without a controlling relation to k, is this bound enough to prove XP in the new parameter?

**Answer:**

No. The exponent must be expressed by a computable function depending only on the new parameter. If k is not bounded in terms of the new parameter, the old bound does not prove that.

### Exercise 15: Parameter factor

Does running time \(k!\,N^{k+1}\) belong to XP?

**Answer:**

Yes. The factor \(k!\) depends only on k and the exponent \(k+1\) also depends only on k. The expression can be kept as is to show practical cost.

### Exercise 16: Interpreting the class

Does an XP algorithm guarantee running fast for every k smaller than N?

**Answer:**

No. XP only guarantees polynomial form when k is fixed. If k grows with N, the exponent can grow and running time can become very large.

## 16. Conclusion on XP where the exponent may depend on the parameter

XP describes algorithms with running time of the form \(N^{g(k)}\), where N is input size, k is the parameter, and g is a computable function. When k is fixed, g(k) becomes a constant, so each parameter slice has polynomial time. Yet the polynomial degree changes with k.

The brute-force k-Clique example examines at most \(\binom nk\le n^k\) vertex sets and checks each set in \(O(k^2)\), thus taking \(O(n^k k^2)\) time, belonging to XP. k-Vertex-Cover also has an enumeration algorithm in XP, yet can use branching to achieve \(O(2^k\operatorname{poly}(N))\) time, belonging to FPT.

The core difference between XP and FPT is the position of the parameter in the time expression:

\[
XP:\quad N^{g(k)}
\qquad
FPT:\quad f(k)N^c
\]

FPT is contained in XP. An XP algorithm can be useful when k is very small, yet does not guarantee efficiency when k grows alongside input size. Therefore, when analyzing a parameterized algorithm, clearly state how k is chosen, encoding size N, parameter-dependent exponent, and behavior as k varies with N.
