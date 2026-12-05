# Representing relations with tables, matrices, and directed graphs

In computer science, much data describes relationships between objects: users following other users, courses having prerequisites, cities connected by routes, or one state being able to transition to another state. These relationships can be modeled using **relations**. When the set of objects is finite, we can represent the same relation as a list of pairs, a table, a Boolean matrix, or a graph. Each representation highlights a different aspect and supports different checks and algorithms.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, and discrete mathematics. Knowing how to convert between representations helps model data structures, analyze properties of relations, and choose an appropriate storage method for algorithms.

## 1. A relation as a set of ordered pairs

Given two sets \(A\) and \(B\). Their Cartesian product is:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

A **binary relation from \(A\) to \(B\)** is a subset of the Cartesian product:

\[
R\subseteq A\times B.
\]

If \((a,b)\in R\), we say \(a\) is related by \(R\) to \(b\), and can write \(aRb\). Because pairs are ordered, in general \((a,b)\neq(b,a)\). A relation \(R\) may contain some pairs, all pairs, or no pairs at all.

For example, \(A=\{1,2,3\}\), \(B=\{a,b,c\}\), and:

\[
R=\{(1,a),(1,c),(2,b),(3,a)\}.
\]

We have \(1Ra\), \(1Rc\), \(2Rb\), \(3Ra\), whereas \(2Ra\) does not hold because \((2,a)\notin R\).

When \(A=B\), \(R\subseteq A\times A\) is called a relation on \(A\). Concepts such as reflexive, symmetric, antisymmetric, and transitive are commonly used to describe this type of relation.

## 2. Representation using a list of pairs and a table

The most direct method is to list all pairs belonging to the relation. For the example above:

| Element in \(A\) | Related element in \(B\) |
|---|---|
| \(1\) | \(a\) |
| \(1\) | \(c\) |
| \(2\) | \(b\) |
| \(3\) | \(a\) |

Each row represents an ordered pair. An element in the first column can appear multiple times if it relates to multiple elements in the second set. Similarly, an element in the second column can be related to by multiple other elements.

Another presentation is a two-dimensional table, in which rows represent elements of \(A\), columns represent elements of \(B\), and the intersecting cells mark whether the relation holds:

| \(A\backslash B\) | \(a\) | \(b\) | \(c\) |
|---|---:|---:|---:|
| \(1\) | Yes | No | Yes |
| \(2\) | No | Yes | No |
| \(3\) | Yes | No | No |

This table is convenient when one wants to look up a specific pair or explain data to a reader. However, if the number of elements in the two sets is large, the table may have very many empty cells. In that case, a list of pairs or a sparse storage structure can be more economical.

## 3. Representation using a Boolean matrix

Suppose two finite sets are listed in order:

\[
A=\{a_1,a_2,\ldots,a_m\},\qquad
B=\{b_1,b_2,\ldots,b_n\}.
\]

The **relation matrix** \(M_R\) is an \(m\times n\) Boolean matrix, defined as:

\[
(M_R)_{ij}=
\begin{cases}
1,&(a_i,b_j)\in R,\\
0,&(a_i,b_j)\notin R.
\end{cases}
\]

By convention, rows correspond to elements of \(A\) and columns correspond to elements of \(B\). A value of \(1\) indicates that the relation holds; a value of \(0\) indicates that the relation does not hold.

With:

\[
A=\{1,2,3\},\quad B=\{a,b,c\},
\]

\[
R=\{(1,a),(1,c),(2,b),(3,a)\},
\]

the relation matrix is:

\[
M_R=
\begin{bmatrix}
1&0&1\\
0&1&0\\
1&0&0
\end{bmatrix}.
\]

For example, the entry in row 1, column 3 is \(1\), because \((1,c)\in R\). The entry in row 2, column 1 is \(0\), because \((2,a)\notin R\).

### Relation on the same set

If \(R\) is a relation on the set \(A=\{1,2,3\}\), the relation matrix is a \(3\times3\) square matrix. Consider the “less than or equal to” relation:

\[
R=\{(1,1),(1,2),(1,3),(2,2),(2,3),(3,3)\}.
\]

The corresponding matrix is:

\[
M_R=
\begin{bmatrix}
1&1&1\\
0&1&1\\
0&0&1
\end{bmatrix}.
\]

A square matrix helps observe certain relation properties. For example, all entries on the main diagonal are \(1\), indicating that each element is related to itself.

### Advantages and limitations

- Looking up a pair \((a_i,b_j)\) is very fast if the matrix is stored by index: only one cell needs to be read.
- A matrix has a fixed shape, convenient for Boolean algebra operations and parallel processing.
- If the relation is sparse, most entries are \(0\), so storing the entire matrix can waste memory.
- To interpret rows and columns, the listing order of elements in the two sets must be preserved. Changing the set order without updating indices will corrupt the meaning of the matrix.

## 4. Representation using a graph

A graph describes a relation using vertices and edges. How it is drawn depends on whether the relation is defined on a single set or between two sets.

### Relation on a single set: directed graph

For a relation \(R\subseteq A\times A\), we construct a directed graph:

- Each element of \(A\) is a vertex.
- There is an arc from \(a\) to \(b\) if and only if \((a,b)\in R\).
- If \((a,a)\in R\), vertex \(a\) has a loop (an edge going from the vertex to itself).

For the \(\leq\) relation on \(A=\{1,2,3\}\), the arcs include:

\[
1\to1,\ 1\to2,\ 1\to3,\ 2\to2,\ 2\to3,\ 3\to3.
\]

These arcs show the direction of the relation: \(1\leq2\) does not mean \(2\leq1\). The directed graph preserves the order information of the pairs.

### Relation between two sets: bipartite graph

For \(R\subseteq A\times B\), a **bipartite graph** can be used:

- Partition the vertices into two disjoint groups: one group for \(A\), one group for \(B\).
- Each pair \((a,b)\in R\) creates an edge connecting vertex \(a\) in group \(A\) with vertex \(b\) in group \(B\).

For a student-course enrollment relation, the vertices on the left are students and those on the right are courses. An edge connects a student to a course when the student has enrolled in that course. This graph does not need direction if it only describes enrollment; if one wants to distinguish source and target roles, arcs from students to courses can be used.

## 5. One relation across all three representations

Consider the set:

\[
A=\{1,2,3\}
\]

and the relation \(R\) defined by \(xRy\) when \(x\leq y\). We can represent the same relation in three ways.

**List of pairs:**

\[
R=\{(1,1),(1,2),(1,3),(2,2),(2,3),(3,3)\}.
\]

**Relation matrix:**

\[
M_R=
\begin{bmatrix}
1&1&1\\
0&1&1\\
0&0&1
\end{bmatrix}.
\]

**Directed graph:** three vertices \(1,2,3\), each vertex has a loop; in addition, there are arcs \(1\to2\), \(1\to3\), \(2\to3\).

From the list of pairs, we fill the matrix by placing \(1\) in the cell corresponding to each pair and \(0\) in the remaining cells. From the matrix, we draw an arc for each cell with value \(1\). Conversely, each arc in the graph gives us a pair in the relation. The three representations contain the same information; they only differ in organization and display.

## 6. Recognizing relation properties from matrices and graphs

For a relation \(R\) on a set \(A\), several properties can be observed directly on a square matrix or a directed graph.

### Reflexive

A relation \(R\) is **reflexive** if:

\[
\forall a\in A,\ (a,a)\in R.
\]

- In the matrix: every entry on the main diagonal equals \(1\).
- In the graph: every vertex has a loop.

### Irreflexive

A relation \(R\) is **irreflexive** if:

\[
\forall a\in A,\ (a,a)\notin R.
\]

- In the matrix: every entry on the main diagonal equals \(0\).
- In the graph: no vertex has a loop.

### Symmetric

A relation \(R\) is **symmetric** if:

\[
\forall a,b\in A,\ aRb\Rightarrow bRa.
\]

- In the matrix: \(M_R=M_R^T\), meaning the matrix equals its transpose.
- In the graph: every arc \(a\to b\) must have a reverse arc \(b\to a\).

### Antisymmetric

A relation \(R\) is **antisymmetric** if:

\[
\forall a,b\in A,\ (aRb\land bRa)\Rightarrow a=b.
\]

- In the matrix: for two distinct indices \(i\neq j\), it is impossible to simultaneously have \(M_{ij}=1\) and \(M_{ji}=1\).
- In the graph: between two distinct vertices, there cannot be two opposite-direction arcs simultaneously.

Antisymmetry does not mean there are no opposite-direction arcs in every case; the condition allows pairs \((a,a)\) because the two elements are equal in that case.

### Transitive

A relation \(R\) is **transitive** if:

\[
\forall a,b,c\in A,\ (aRb\land bRc)\Rightarrow aRc.
\]

- In the graph: if there are arcs \(a\to b\) and \(b\to c\), there must be an arc \(a\to c\).
- In the matrix: if \(M_{ij}=1\) and \(M_{jk}=1\), then \(M_{ik}\) must equal \(1\), for all \(i,j,k\).

For the \(\leq\) relation in the previous example, we see that if \(1\to2\) and \(2\to3\), then there is also \(1\to3\). Both the matrix and the graph exhibit this transitivity.

### Equivalence relations and partial orders

An equivalence relation is a relation that is reflexive, symmetric, and transitive. A partial order relation is a relation that is reflexive, antisymmetric, and transitive. When classifying a relation, check the above properties accurately; one cannot infer a property merely from the general shape of the graph.

## 7. Matrix operations related to relations

Boolean matrices allow translating several relation operations into operations on matrices.

### Inverse relation

The inverse relation of \(R\subseteq A\times B\) is:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}\subseteq B\times A.
\]

The matrix of the inverse relation is the transpose matrix:

\[
M_{R^{-1}}=M_R^T.
\]

Transposing swaps the roles of rows and columns, corresponding to reversing the direction of each pair.

### Union and intersection

If two relations \(R,S\) have the same source set, target set, and element listing order, the matrices of their union and intersection are computed entrywise:

\[
\begin{aligned}
M_{R\cup S}&=M_R\lor M_S,\\
M_{R\cap S}&=M_R\land M_S.
\end{aligned}
\]

Here \(\lor\) and \(\land\) are the Boolean OR and AND operations on each pair of corresponding entries.

### Composition of relations

Let \(R\subseteq A\times B\) and \(S\subseteq B\times C\). The composition \(S\circ R\) is defined as:

\[
S\circ R=
\{(a,c)\mid \exists b\in B:\ aRb\land bSc\}.
\]

If \(M_R\) has size \(m\times n\) and \(M_S\) has size \(n\times p\), the matrix of the composition is computed by the **Boolean product**:

\[
(M_{S\circ R})_{ik}
=\bigvee_{j=1}^{n}
\big((M_R)_{ij}\land(M_S)_{jk}\big).
\]

In other words, cell \((i,k)\) equals \(1\) if there exists at least one intermediate index \(j\) such that both relations connect through \(b_j\). The OR operation replaces addition and the AND operation replaces ordinary arithmetic multiplication.

For a relation \(R\) on a set, the composition \(R\circ R\) describes pairs that have a path consisting of two arcs. This is useful when studying paths, reachability, and transitive closure.

## 8. Adjacency matrix and reachability

When a relation is represented as a directed graph on a set \(A\), the relation matrix is also the **adjacency matrix** of the graph under the convention that rows are starting vertices and columns are target vertices:

\[
M_{ij}=1\iff \text{there is an arc }a_i\to a_j.
\]

The adjacency matrix supports direct checking of arcs between two vertices. The Boolean product of the matrix with itself indicates whether there is a path of length two between pairs of vertices. To determine reachability, one can take the Boolean union of the adjacency matrix, successive Boolean powers, and continue until no entry changes. The result marks pairs of vertices connected by a path of positive length.

In social network problems, an arc \(u\to v\) can represent that \(u\) follows \(v\). The following relation is usually not symmetric: \(u\) following \(v\) does not require \(v\) to follow \(u\) back. An adjacency matrix or adjacency list helps find whom an account is following, and graph algorithms can find accounts reachable across multiple steps.

For sparse graphs, an **adjacency list** usually saves more memory than an adjacency matrix. If there are \(n\) vertices and \(m\) arcs, an adjacency list typically requires space proportional to \(O(n+m)\), whereas an adjacency matrix requires \(O(n^2)\). A matrix is advantageous when the graph is dense or arc checks are needed very frequently.

## 9. Choosing an appropriate representation

| Representation | Suitable when | Points to note |
|---|---|---|
| List of pairs | Sparse relation, need to list existing pairs accurately | Looking up a pair may require searching if unindexed |
| Two-dimensional table | Want to present, cross-check, or visually look up with small sets | Large tables have many empty cells |
| Boolean matrix | Finite sets with clear ordering, need fast pair checks or Boolean operations | Needs \(m\times n\) cells; must preserve row and column orderings |
| Directed graph | Relation on a set, need to see link flows or paths | Large graphs can be hard to observe directly |
| Bipartite graph | Relation between two different types of objects | Must distinguish two groups of vertices |

There is no single best representation for every problem. The choice depends on the number of elements, relation density, operations to be performed, and presentation needs.

## 10. Workflow for converting between representations

When given a finite relation, one can proceed in the following sequence:

1. Identify the source set \(A\), target set \(B\), and the listing order of elements in each set.
2. Write the relation as a set of ordered pairs.
3. Construct a two-dimensional table; mark the cells corresponding to each pair in the relation.
4. Convert the table into a matrix by replacing “yes” with \(1\) and “no” with \(0\).
5. If \(A=B\), draw one vertex for each element and one arc for each pair. If \(A\neq B\), consider a bipartite graph.
6. Recheck a few pairs that are and are not in the relation to make sure row/column direction and arc direction have not been reversed.
7. Based on the matrix or graph, check the properties of interest.

## 11. Common mistakes

- **Reversing an ordered pair:** from \((a,b)\in R\) one cannot automatically infer \((b,a)\in R\).
- **Switching row and column conventions midway:** if rows are source elements, columns must be target elements throughout the entire matrix.
- **Forgetting diagonal pairs:** for a relation on a set, \((a,a)\) may belong to the relation and must be represented by a diagonal entry or a loop.
- **Confusing a symmetric matrix with antisymmetry:** a symmetric matrix represents a symmetric relation; antisymmetry requires no two-way connection between two distinct elements.
- **Treating a path as an arc:** in a transitive relation, if there is a path of length two then there must be a direct arc between the two endpoints; merely having a path is not enough to assert that the endpoint pair belongs to the relation.
- **Ignoring the target set when taking complements or building a matrix:** for a relation between two different sets, the number of rows and columns may differ.

## 12. Self-check exercises

Let \(A=\{1,2,3\}\) and consider the relation:

\[
R=\{(1,1),(1,2),(2,1),(2,2),(3,3)\}.
\]

**Exercise 1.** Write the relation matrix \(M_R\) according to the element order \(1,2,3\) for both rows and columns.

**Exercise 2.** Describe the directed graph of \(R\), including loops and arcs between distinct vertices.

**Exercise 3.** Is the relation \(R\) reflexive? Is it symmetric? Is it antisymmetric?

**Exercise 4.** Is the relation \(R\) transitive? Check pairs of consecutive arcs and compare with direct arcs.

**Exercise 5.** Let \(B=\{a,b\}\) and \(S=\{(1,a),(2,a),(2,b),(3,b)\}\subseteq A\times B\). Write the matrix of \(S\) according to row order \(1,2,3\) and column order \(a,b\).

### Suggested answers

1. \[
M_R=
\begin{bmatrix}
1&1&0\\
1&1&0\\
0&0&1
\end{bmatrix}.
\]
2. There are loops at all three vertices; between vertices \(1\) and \(2\) there are two arcs \(1\to2\) and \(2\to1\); there is no arc connecting vertex \(3\) with the other two vertices.
3. Reflexive: yes, because all three pairs \((1,1),(2,2),(3,3)\) belong to \(R\). Symmetric: yes, because \((1,2)\) is accompanied by \((2,1)\), and the diagonal pairs reverse to themselves. Antisymmetric: no, because \(1\neq2\) yet both \(1R2\) and \(2R1\) hold.
4. Yes. Distinct consecutive arcs only appear within the vertex group \(1,2\); every required endpoint pair has a corresponding arc, and the loops do not create any missing pairs. Thus \(R\) is transitive.
5. \[
M_S=
\begin{bmatrix}
1&0\\
1&1\\
0&1
\end{bmatrix}.
\]

## Conclusion

A relation is a set of ordered pairs and can be represented using a list of pairs, a two-dimensional table, a Boolean matrix, or a graph. Lists and tables clarify individual links; matrices support lookup and Boolean operations; graphs reveal connection structures, direction, and paths. For a relation on a set, the matrix diagonal and arcs in the graph help recognize reflexivity, symmetry, antisymmetry, and transitivity. Choosing the right representation helps model relations accurately and implement algorithms suited to the data.
