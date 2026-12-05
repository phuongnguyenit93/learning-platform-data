# Swapping summation order and double counting

*Chapter: Mathematical Tools*

When analyzing algorithms, we often encounter sums with multiple indices, such as the total number of operations in a nested loop or the total number of elements stored across multiple groups. One way to compute it is to fix the outer index and sum the inner cases. Another way is to view those same cases by the inner index first. If the index domain is described accurately, both ways of computing must give the same result.

This idea has two closely related expressions:

- **Swapping summation order:** for a finite sum, we can sum by row first or by column first, as long as the set of terms is preserved.
- **Double counting:** we count the same set of objects using two different ways of classifying them. Each way must count every object exactly once.

This is a useful mathematical tool in analyzing time, memory, graphs, matrices, combinatorics, and data processing algorithms. This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners evaluate correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also considering lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Knowing how to swap summation order and double count makes reasoning about operation counts clearer, more accurate, and easier to verify.

## 1. Core idea: counting the same set from two perspectives

Suppose a finite set \(S\) has \(N\) elements. We want to compute \(N\). If \(S\) can be partitioned into disjoint groups \(S_1,S_2,\ldots,S_p\) such that every element belongs to exactly one group, then:

\[
|S|=\sum_{i=1}^{p}|S_i|
\]

This is the addition rule: the size of a disjoint union equals the sum of the sizes of its parts.

Double counting begins when there are two ways to partition the same set into groups. If the first way forms groups by rows and the second way forms groups by columns, we have two sums of different forms that both equal \(|S|\).

For example, consider the cells in a table with \(n\) rows and \(m\) columns:

- Counting by rows: each row has \(m\) cells, and there are \(n\) rows, so there are \(nm\) cells.
- Counting by columns: each column has \(n\) cells, and there are \(m\) columns, so there are also \(mn\) cells.

Therefore:

\[
nm=mn
\]

This simple example is the foundation for more complex arguments. We are not merely manipulating algebraic notation; we are proving that two counts describe the same set of objects.

## 2. Swapping the order of a finite sum

Given a table of values \(a_{ij}\), the sum by rows and then by columns can be written as:

\[
\sum_{i=1}^{n}\sum_{j=1}^{m}a_{ij}
\]

Because this is a finite sum, we can swap the order:

\[
\sum_{i=1}^{n}\sum_{j=1}^{m}a_{ij}
=
\sum_{j=1}^{m}\sum_{i=1}^{n}a_{ij}
\]

Each term \(a_{ij}\) appears exactly once on both sides. The order of summation changes, but the set of terms does not change.

### 2.1. Example with a matrix

Given the matrix:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\]

The sum of elements by rows is:

\[
(1+2+3)+(4+5+6)=6+15=21
\]

The sum by columns is:

\[
(1+4)+(2+5)+(3+6)=5+7+9=21
\]

Both calculations add the exact six elements of the matrix.

### 2.2. Weighted sums

Swapping order does not only apply to counting quantities. If each pair of indices has a weight \(a_{ij}\), we still have:

\[
\sum_i\sum_j a_{ij}=\sum_j\sum_i a_{ij}
\]

provided that the finite summation domains are the same. For example, if \(a_{ij}\) is the amount of data that task \(i\) sends to task \(j\), we can compute the total traffic by summing over sending tasks or over receiving tasks.

### 2.3. Swapping order when index ranges depend on each other

A more interesting case arises when the bounds of the inner index depend on the outer index. For example:

\[
S=\sum_{i=1}^{n}\sum_{j=i}^{n}1
\]

The index domain is all pairs \((i,j)\) satisfying:

\[
1\le i\le j\le n
\]

If we fix \(i\), we have \(j=i,i+1,\ldots,n\), so there are \(n-i+1\) choices:

\[
S=\sum_{i=1}^{n}(n-i+1)
\]

If we fix \(j\), the equivalent condition is \(i=1,2,\ldots,j\), so there are \(j\) choices:

\[
S=\sum_{j=1}^{n}j
\]

Therefore:

\[
\sum_{i=1}^{n}(n-i+1)
=
\sum_{j=1}^{n}j
=
\frac{n(n+1)}{2}
\]

The key point is to transform the index domain accurately. One cannot swap the positions of the two summation signs while keeping the bounds \(j=i,\ldots,n\) unchanged, because after swapping the order, the bounds of \(i\) must be written in terms of \(j\).

### 2.4. Note on infinite sums

Sums in algorithm analysis on finite inputs usually have finitely many terms, so their order can be swapped after describing the index domain accurately. For infinite series, this rule must not be applied automatically: reordering the terms of a conditionally convergent series can change the sum or cause the series to no longer converge as expected. Conditions such as all terms being non-negative or the series being absolutely convergent allow using appropriate reordering theorems. When a problem only considers finite data, we do not need that extra assumption.

## 3. Double counting via a relation between two sets

A general template helps write double-counting proofs.

Given two finite sets \(X\) and \(Y\), and a relation \(R\subseteq X\times Y\). A pair \((x,y)\) belongs to \(R\) when \(x\) is related to \(y\).

Let:

- \(d_X(x)\) be the number of elements \(y\in Y\) such that \((x,y)\in R\).
- \(d_Y(y)\) be the number of elements \(x\in X\) such that \((x,y)\in R\).

We count the number of pairs in \(R\) by fixing the first element:

\[
|R|=\sum_{x\in X}d_X(x)
\]

We can also fix the second element:

\[
|R|=\sum_{y\in Y}d_Y(y)
\]

This yields the double-counting identity:

\[
\boxed{
\sum_{x\in X}d_X(x)=|R|=\sum_{y\in Y}d_Y(y)
}
\]

Each pair \((x,y)\) is counted once in the first sum over \(x\), and is also counted once in the second sum over \(y\). The two sums are equal because they both count the set \(R\).

### 3.1. Using an indicator function

We can represent the relation using an indicator function:

\[
I_R(x,y)=
\begin{cases}
1,&(x,y)\in R\\
0,&(x,y)\notin R
\end{cases}
\]

Then:

\[
|R|=\sum_{x\in X}\sum_{y\in Y}I_R(x,y)
=\sum_{y\in Y}\sum_{x\in X}I_R(x,y)
\]

The indicator function converts a true/false condition into a 1/0 number, helping reduce counting problems to sums. This notation is especially useful when a pair is counted only if it satisfies multiple conditions.

### 3.2. Example: students and courses

Suppose \(X\) is the set of students, \(Y\) is the set of courses, and \((x,y)\in R\) when student \(x\) enrolls in course \(y\).

- Counting by students: add up the number of courses each student enrolls in.
- Counting by courses: add up the number of students enrolled in each course.

Both sums equal the total number of enrollments. If each student enrolls in multiple courses and each course has multiple students, the two views help cross-check the data from both sides.

If a student enrolls in the same course multiple times but the relation \(R\) only stores unique pairs, the count is the number of distinct student-course pairs, not the number of enrollment attempts. To count attempts, we must model each attempt as a separate object or use weights. The definition of the set to be counted must match the quantity being asked for.

## 4. Classic example: sum of degrees of a graph

Consider a finite undirected graph \(G=(V,E)\), with no self-loops. The degree \(\deg(v)\) of vertex \(v\) is the number of edges incident to that vertex.

We want to compute the sum of degrees of all vertices:

\[
\sum_{v\in V}\deg(v)
\]

Counting by vertices means counting an edge each time it is incident to the vertex being examined. But each undirected edge has two distinct endpoints, so it is counted exactly twice in the degree sum: once at each endpoint.

If we count by edges, each edge contributes 2. Therefore:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|}
\]

This is the **handshaking lemma**.

### 4.1. Concrete example

Consider a graph with four vertices \(A,B,C,D\) and edges:

\[
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\}
\]

The degrees of the vertices are:

| Vertex | Degree |
|---|---:|
| \(A\) | 2 |
| \(B\) | 2 |
| \(C\) | 3 |
| \(D\) | 1 |

The sum of degrees is \(2+2+3+1=8\). The graph has 4 edges, and \(2|E|=8\). The two counts match.

### 4.2. Corollaries

Because the sum of degrees equals twice the number of edges, the sum of degrees is always an even number. From this it follows that the number of vertices of odd degree must be even: the sum of even degrees does not affect parity, while a sum of odd numbers is even only when there is an even number of odd terms.

This theorem is used to validate graph data, prove structural properties, and analyze edge-traversal algorithms. When traversing the adjacency lists of an undirected graph, each edge usually appears in the adjacency lists of both endpoints, so the total number of entries across all adjacency lists is \(2E\).

If the graph has self-loops, we must agree on a convention for the degree of a vertex containing a self-loop. Under the common convention, a self-loop contributes 2 to the degree; then the identity still holds if we count the two ends of the self-loop. In this foundational lesson, we assume the graph has no self-loops to avoid ambiguity.

## 5. Counting the iterations of a nested loop

Double counting is a direct way to compute the number of times a loop body is executed. Consider:

~~~python
for i in range(n):
    for j in range(i, n):
        xu_ly(i, j)
~~~

Suppose \(n\) is a non-negative integer and each call to **xu_ly** has constant cost.

### 5.1. Counting by the outer index

When \(i\) is fixed, \(j\) takes the values \(i,i+1,\ldots,n-1\). There are \(n-i\) values. The total number of executions is:

\[
C(n)=\sum_{i=0}^{n-1}(n-i)
\]

Substituting \(r=n-i\), we obtain:

\[
C(n)=\sum_{r=1}^{n}r=\frac{n(n+1)}{2}
\]

Therefore, the number of calls to **xu_ly** is \(\Theta(n^2)\).

### 5.2. Counting by the inner index

We consider the same set of index pairs:

\[
S=\{(i,j)\mid 0\le i\le j<n\}
\]

If \(j\) is fixed, the index \(i\) can take \(0,1,\ldots,j\), i.e., \(j+1\) values. Therefore:

\[
C(n)=\sum_{j=0}^{n-1}(j+1)
=\frac{n(n+1)}{2}
\]

Both calculations count each pair \((i,j)\) in \(S\) exactly once. The first method groups by row \(i\), and the second method groups by column \(j\).

### 5.3. Why must the index domain be determined accurately?

If we swap the order and accidentally use \(i=0,\ldots,j-1\), we drop the pairs with \(i=j\). If we use \(i=0,\ldots,n-1\) for every \(j\), we also count pairs that do not satisfy \(i\le j\). Getting a bound off by one can make both the coefficient and the exact conclusion wrong.

In asymptotic analysis, small bound errors sometimes do not change the final order, yet still make the exact formula wrong and can affect things when the iteration count is an input to another analysis.

## 6. Counting pairs and distinguishing ordered vs. unordered

Many pair-counting problems can cause confusion between ordered pairs and unordered pairs.

With \(n\) distinct elements:

- The number of ordered pairs \((i,j)\) with \(i\ne j\) is \(n(n-1)\).
- The number of unordered pairs \(\{i,j\}\) with \(i\ne j\) is \(n(n-1)/2\).
- The number of ordered pairs allowing \(i=j\) is \(n^2\).
- The number of unordered pairs allowing two identical elements is \(n(n+1)/2\).

The reason division by 2 appears for unordered pairs is that each pair \(\{i,j\}\) with \(i\ne j\) has two ordered ways to write it: \((i,j)\) and \((j,i)\).

### Example: index pairs in a loop

The loop:

~~~python
for i in range(n):
    for j in range(i + 1, n):
        xu_ly_cap(i, j)
~~~

only considers \(i<j\), so each unordered pair is processed exactly once. The number of calls is:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
\]

If the inner loop runs from 0 to \(n-1\), skipping the case \(i=j\) but not excluding the case \(i>j\), each unordered pair will appear twice. In that case, we need to distinguish whether the algorithm's goal is to process ordered pairs or unordered pairs.

## 7. Swapping summation order in a triangular domain

An intuitive way to swap summation order is to draw the domain of index pairs on the integer plane.

Consider:

\[
S=\{(i,j)\mid 1\le i\le j\le n\}
\]

For \(n=4\), the pairs are:

~~~text
(1,1) (1,2) (1,3) (1,4)
       (2,2) (2,3) (2,4)
              (3,3) (3,4)
                     (4,4)
~~~

If grouped by \(i\), the \(i\)-th row has \(n-i+1\) pairs. If grouped by \(j\), the \(j\)-th column has \(j\) pairs.

\[
\sum_{i=1}^{n}\sum_{j=i}^{n}1
=\sum_{i=1}^{n}(n-i+1)
\]

and:

\[
\sum_{j=1}^{n}\sum_{i=1}^{j}1
=\sum_{j=1}^{n}j
\]

Both equal \(n(n+1)/2\).

### 7.1. Domain with a bounded sum

Consider the domain:

\[
S=\{(i,j)\mid i\ge1,\ j\ge1,\ i+j\le n\}
\]

With \(i\) fixed, \(j\) runs from 1 to \(n-i\). Therefore:

\[
\sum_{i=1}^{n-1}\sum_{j=1}^{n-i}1
=\sum_{i=1}^{n-1}(n-i)
=\frac{n(n-1)}{2}
\]

If \(j\) is fixed, \(i\) runs from 1 to \(n-j\), so:

\[
\sum_{j=1}^{n-1}\sum_{i=1}^{n-j}1
=\sum_{j=1}^{n-1}(n-j)
=\frac{n(n-1)}{2}
\]

This domain is symmetric in \(i\) and \(j\), so the two sums have the same form. For asymmetric domains, the bounds after swapping order can change significantly; describe the domain with inequalities first and then derive the new bounds.

## 8. Application to total algorithm cost

Suppose the outer loop selects a task \(i\), and the inner loop performs an amount of work \(c_i\) depending on \(i\). The total time has the form:

\[
T(n)=\sum_{i=1}^{n}c_i
\]

If \(c_i=n-i+1\), we have:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Sometimes, computing \(c_i\) in terms of the outer index is quite difficult. We can change perspective and count the number of times each element or each position is accessed. If the same set of operations is counted once, the sum does not change.

### 8.1. Example: each element is compared with subsequent elements

An algorithm compares every pair of positions:

~~~python
for i in range(n):
    for j in range(i + 1, n):
        so_sanh(a[i], a[j])
~~~

Counting by \(i\): the element at position \(i\) is compared with \(n-i-1\) subsequent elements.

\[
C(n)=\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
\]

Counting by \(j\): the element at position \(j\) is compared with \(j\) preceding elements.

\[
C(n)=\sum_{j=0}^{n-1}j
=\frac{n(n-1)}{2}
\]

Both counts give the same number of comparisons. The second way is useful if we want to analyze the work associated with each element at the target position.

### 8.2. Counting the number of times an element is accessed

Suppose an algorithm has loops that generate a set of operations \(S\). We can count the total number of operations by:

- The number of operations generated by each outer loop iteration.
- The number of operations involving each data element.
- The number of operations involving each group, edge, pair, or data block.

Choose the perspective that makes the quantity per group easiest to compute. Double counting does not make the algorithm run faster; it helps us find an accurate and sometimes simpler cost expression.

## 9. Counting by rows and columns in a matrix

Given a binary matrix \(A\) of size \(n\times m\), where \(A_{ij}=1\) if row \(i\) is related to column \(j\), and 0 otherwise.

The total number of 1s can be computed by summing each row:

\[
R=\sum_{i=1}^{n}\sum_{j=1}^{m}A_{ij}
\]

Or computed by summing each column:

\[
C=\sum_{j=1}^{m}\sum_{i=1}^{n}A_{ij}
\]

Because both add every cell exactly once:

\[
R=C
\]

If \(A\) is the adjacency matrix of a bipartite graph, the row sum counts the number of edges by vertices on the first side, while the column sum counts the number of edges by vertices on the second side. Both sums equal the number of edges.

### 9.1. Using it to validate data

When inputting bipartite relation data, we can build two count arrays:

- The number of links for each object on side X.
- The number of links for each object on side Y.

The sums of the two arrays must be equal if both are built from the same set of links without missing or double-counting any. This is a useful consistency check in data processing.

If the two sums differ, one must check:

- Did one side omit any links?
- Was a link recorded twice on one side?
- Are the two sides using the same definition of a link?
- Was the data updated synchronously?

## 10. Weighted double counting

Not every object contributes 1. Suppose each pair \((x,y)\in R\) has weight \(w(x,y)\). The total weight is:

\[
W=\sum_{(x,y)\in R}w(x,y)
\]

We can group by \(x\):

\[
W=\sum_{x\in X}\sum_{y:(x,y)\in R}w(x,y)
\]

Or group by \(y\):

\[
W=\sum_{y\in Y}\sum_{x:(x,y)\in R}w(x,y)
\]

Both ways remain equal because each weighted pair is added exactly once.

### Example: total traffic

Suppose a system has machines sending and receiving data. \(w(x,y)\) is the number of bytes machine \(x\) sends to machine \(y\).

- Summing by sending machine gives the total bytes emitted from each machine.
- Summing by receiving machine gives the total bytes entering each machine.

The system-wide total bytes computed from both sides must be equal if every sent message is recorded once on the sending side and once on the receiving side, with the same measurement scope. If data is lost, retransmitted, or headers are counted on one side but not the other, units and conventions must be aligned before comparing.

## 11. Double counting in bipartite graphs

A bipartite graph \(G=(L\cup R,E)\) has two disjoint vertex sets \(L\) and \(R\), with each edge connecting a vertex in \(L\) to a vertex in \(R\).

Each edge has exactly one endpoint in \(L\) and one endpoint in \(R\). Therefore:

\[
\sum_{u\in L}\deg(u)=|E|
\]

and:

\[
\sum_{v\in R}\deg(v)=|E|
\]

It follows that:

\[
\sum_{u\in L}\deg(u)=\sum_{v\in R}\deg(v)=|E|
\]

Unlike a general undirected graph, here each edge contributes only once to the degree sum of each side, and the sum of a single side alone equals the number of edges.

Application: in a matching problem between people and jobs, if each valid pair is an edge, the total number of choices of all people equals the total number of choices of all jobs. Counting from both sides helps verify structure and construct bounds on the number of links.

## 12. Using double counting to prove a bound

Double counting often yields inequalities when one way of counting can be easily bounded from above or below.

For example, there are \(n\) people and each person can connect to some other people. If each person has degree at most \(d\), then the sum of degrees satisfies:

\[
\sum_{v\in V}\deg(v)\le nd
\]

By the handshaking lemma:

\[
2E\le nd
\]

so:

\[
E\le \frac{nd}{2}
\]

We have turned a local limit on each vertex into an upper bound on the total number of edges. This is a common line of reasoning in analyzing data structures and graph algorithms.

Another example: if each element of set \(X\) is related to at most \(k\) elements of \(Y\), then:

\[
|R|=\sum_{x\in X}d_X(x)\le |X|k
\]

If at the same time each element of \(Y\) is related to at most \(d\) elements of \(X\), we also have:

\[
|R|\le |Y|d
\]

Combining both bounds:

\[
|R|\le \min(|X|k,\ |Y|d)
\]

Counting the same set from two sides can give two different bounds; taking the smaller bound yields a stronger result.

## 13. Swapping summation order in probabilistic analysis

With indicator variables, the number of times an event occurs can be written as a sum of 0/1 variables. If \(I_i\) equals 1 when the \(i\)-th event occurs and 0 otherwise, the number of events that occur is:

\[
X=\sum_{i=1}^{n}I_i
\]

By linearity of expectation:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[I_i]
=\sum_{i=1}^{n}\Pr(I_i=1)
\]

Independence of the events is not needed to use linearity of expectation for a finite sum. This is very useful when analyzing the number of collisions, the number of selected positions, or the number of operations occurring in a randomized algorithm.

If there are two indices:

\[
X=\sum_{i=1}^{n}\sum_{j=1}^{m}I_{ij}
\]

we can compute the expectation by summing over \(i\) first or \(j\) first:

\[
\mathbb{E}[X]
=\sum_i\sum_j\mathbb{E}[I_{ij}]
=\sum_j\sum_i\mathbb{E}[I_{ij}]
\]

For a finite sum, swapping summation order does not require an independence assumption. What to pay attention to is correctly defining the indicator variable and the probability of each event.

## 14. Procedure for solving a double-counting problem

When you need to prove two sums are equal or compute a quantity in two ways, follow these steps:

1. **Identify the set of objects.** Explicitly write what each object is: an index pair, edge, link, access, matrix cell, or event.
2. **Determine the membership condition.** Describe it precisely in words or symbols, e.g., \(S=\{(i,j):1\le i\le j\le n\}\).
3. **Choose the first grouping.** Fix an index or an endpoint and count the number of objects in the group.
4. **Sum the group sizes.** If the groups are disjoint and cover the entire set, the sum equals the size of the set.
5. **Choose the second grouping.** Group along the other dimension or by another attribute.
6. **Check that each object is counted once.** No omissions, no double counting; if there are weights, each weight must be accounted for consistently.
7. **Equate the two expressions.** Because they count the same set, the two sums are equal. Only then simplify or use inequalities to derive bounds.

For two-index sums, a helpful tip is to write the index domain as a set of pairs first. Then describe the domain by fixing each coordinate. This reduces the risk of getting the inner sum's bounds wrong when swapping.

## 15. Common mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Swapping summation order while keeping the old bounds | The new sum may contain different terms or omit terms | Write the index domain as a set, then derive bounds in terms of the new index |
| Counting an object in both groups | The result is doubled | Ensure groups are disjoint or adjust the factor |
| Omitting boundary cases | Wrong exact formula | Check lower bound, upper bound, and empty-set cases |
| Confusing ordered pairs with unordered pairs | May be off by a factor of 2 | State clearly \((i,j)\) or \(\{i,j\}\), and whether \(i=j\) is allowed |
| Using a bipartite relation with inconsistent definitions | The two sums no longer count the same objects | Align the meaning of links, attempts, and distinct elements |
| Double counting without stating the set being counted | Argument is hard to verify | Define the object set before writing the sum |
| Assuming random variables must be independent to sum expectations | Adding unnecessary assumptions | Use linearity of expectation for finite sums |
| Using a counting identity to conclude a tight bound | May lack a lower-bound proof | Distinguish exact identity, upper bound, and lower bound |

## 16. Self-check exercises

### Exercise 1

A table has \(n\) rows and \(m\) columns. Count the number of cells by rows and by columns.

**Answer:** By rows there are \(n\) groups, each with \(m\) cells, so there are \(nm\) cells. By columns there are \(m\) groups, each with \(n\) cells, so there are \(mn\) cells. Both ways count the same set of cells.

### Exercise 2

Compute the number of integer index pairs \((i,j)\) satisfying \(1\le i\le j\le n\) by fixing \(i\), and then by fixing \(j\).

**Answer:** Fixing \(i\) gives \(n-i+1\) choices for \(j\), so the sum is \(\sum_{i=1}^{n}(n-i+1)\). Fixing \(j\) gives \(j\) choices for \(i\), so the sum is \(\sum_{j=1}^{n}j\). Both equal \(n(n+1)/2\).

### Exercise 3

An undirected graph with no self-loops has 12 edges. What is the sum of degrees of all vertices?

**Answer:** By the handshaking lemma, the sum of degrees equals \(2|E|=24\).

### Exercise 4

An algorithm has an outer loop \(i=0,\ldots,n-1\) and an inner loop \(j=i+1,\ldots,n-1\). How many pair-processing steps are there?

**Answer:** For each \(i\), there are \(n-i-1\) values of \(j\). The sum is \(\sum_{i=0}^{n-1}(n-i-1)=n(n-1)/2\).

### Exercise 5

There are \(n\) people, each having at most \(k\) links to items in set \(Y\). What upper bound can be deduced for the total number of links?

**Answer:** If \(R\) is the set of links, each person has at most \(k\) links so \(|R|=\sum_{x\in X}d_X(x)\le nk\).

### Exercise 6

Given \(X=\sum_{i=1}^{n}I_i\), where \(I_i\) is the indicator variable of the \(i\)-th event. Do the events need to be independent to write \(\mathbb{E}[X]=\sum_i\mathbb{E}[I_i]\)?

**Answer:** No. Linearity of expectation applies to finite sums without requiring an independence assumption.

## 17. Conclusion

Swapping summation order and double counting rely on one principle: two expressions are equal if they count or sum the exact same set of objects, each object with the same weight. When a sum has dependent bounds, one must describe the index domain and re-derive the bounds after swapping order. When counting a relation between two sets, one can group by elements of the first side or the second side. When analyzing algorithms, we can count iterations, processed pairs, links, or total cost from multiple perspectives.

A good double-counting proof always clearly identifies the objects, the membership condition, and why each object is counted once in each way of counting. This tool helps derive exact formulas, asymptotic bounds, graph properties, and expectation identities; while also making algorithm-analysis arguments easier to verify and less error-prone.
