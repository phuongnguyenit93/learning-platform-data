# Reflexive, symmetric, and transitive closures

A relation on a set \(A\) may be missing some pairs needed to satisfy reflexivity, symmetry, or transitivity. The **closure** of a relation is the smallest relation that contains the original relation and additionally has the required property. We construct the closure by adding the missing ordered pairs while retaining every original pair.

Three common types of closures are:

- **Reflexive closure:** adds every pair \((a,a)\) so that each element is related to itself.
- **Symmetric closure:** adds the reverse pair \((b,a)\) whenever \((a,b)\) is already present.
- **Transitive closure:** adds \((a,c)\) whenever it is possible to go from \(a\) to \(c\) through one or more relation steps.

These constructions have direct significance in computer science. They help model reachability in graphs, dependency relations, bidirectional connections, and groups of equivalent objects.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After this lesson, learners can:

- Recognize reflexivity, symmetry, and transitivity of a relation.
- Construct the smallest closure for each property.
- Explain why a closure formula contains the original relation, satisfies the property, and is the smallest such relation.
- Compute the transitive closure using relation composition or an algorithm on adjacency matrices.
- Distinguish the transitive closure \(R^+\) from the reflexive transitive closure \(R^*\).
- Combine closures to build equivalence relations and apply them to graph problems.

## 1. Relations and the three properties needing closure

In this lesson, \(A\) is a set and \(R\) is a binary relation on \(A\), meaning:

\[
R\subseteq A\times A.
\]

If \((a,b)\in R\), we also write \(aRb\), read as “\(a\) is related to \(b\) by \(R\)”.

The three properties considered:

### 1.1. Reflexivity

A relation \(R\) is **reflexive** if every element is related to itself:

\[
\forall a\in A,\quad (a,a)\in R.
\]

For example, the “equals” relation on the set of integers is reflexive because \(a=a\) for every integer \(a\).

The “less than” relation on integers is not reflexive, because no integer is less than itself.

### 1.2. Symmetry

A relation \(R\) is **symmetric** if:

\[
\forall a,b\in A,\quad
(a,b)\in R\Rightarrow(b,a)\in R.
\]

For example, the “has the same birthday as” relation is symmetric: if person \(a\) has the same birthday as person \(b\), then \(b\) also has the same birthday as \(a\).

The “is a parent of” relation is not symmetric: if \(a\) is a parent of \(b\), \(b\) is not thereby a parent of \(a\).

### 1.3. Transitivity

A relation \(R\) is **transitive** if:

\[
\forall a,b,c\in A,\quad
(a,b)\in R\land(b,c)\in R
\Rightarrow(a,c)\in R.
\]

For example, the “less than” relation on integers is transitive: if \(a<b\) and \(b<c\), then \(a<c\).

The “is a direct friend of” relation in a social network is not necessarily transitive. If \(a\) is a friend of \(b\) and \(b\) is a friend of \(c\), it is not certain that \(a\) is a friend of \(c\).

### 1.4. What is a closure?

For a property \(P\), the **closure of \(R\) with respect to property \(P\)** is a relation \(S\) satisfying:

1. \(R\subseteq S\): retains all original pairs.
2. \(S\) has property \(P\).
3. For every relation \(T\) that contains \(R\) and has property \(P\), we have \(S\subseteq T\).

The third condition expresses being **smallest with respect to set inclusion**. We add only the pairs forced in order to achieve the property, without arbitrarily adding unnecessary pairs.

## 2. Reflexive closure

The reflexive closure of \(R\) is the relation obtained by adding all missing pairs \((a,a)\) on the set \(A\).

Let:

\[
I_A=\{(a,a)\mid a\in A\}
\]

be the **identity relation** on \(A\). Then:

\[
\boxed{R_{\mathrm{ref}}=R\cup I_A}
\]

### 2.1. Example

Given:

\[
A=\{a,b,c,d\}
\]

and:

\[
R=\{(a,b),(b,c),(c,d)\}.
\]

The relation \(R\) is not yet reflexive because it is missing the pairs \((a,a)\), \((b,b)\), \((c,c)\), \((d,d)\).

We have:

\[
I_A=\{(a,a),(b,b),(c,c),(d,d)\}.
\]

Therefore:

\[
\begin{aligned}
R_{\mathrm{ref}}=\{&
(a,b),(b,c),(c,d),\\
&(a,a),(b,b),(c,c),(d,d)\}.
\end{aligned}
\]

Every element in \(A\) has a self-pair, so \(R_{\mathrm{ref}}\) is reflexive.

### 2.2. Why is this the smallest closure?

- \(R_{\mathrm{ref}}\) contains \(R\), because union does not remove original pairs.
- \(R_{\mathrm{ref}}\) is reflexive, because all pairs in \(I_A\) have been added.
- If \(T\) is a reflexive relation containing \(R\), then \(T\) must contain every pair \((a,a)\) for \(a\in A\). Thus \(T\) contains \(R\cup I_A\).

It follows that \(R_{\mathrm{ref}}\subseteq T\) for every reflexive relation \(T\) containing \(R\). This is precisely minimality.

### 2.3. When is reflexive closure needed?

The reflexive closure is appropriate when the model requires each object to be related to itself:

- A “reachable” relation when staying in place without traversing any edge is allowed.
- An equivalence relation needing to include every element in its own class.
- An order relation needing to satisfy the condition that every element is less than or equal to itself.
- A state model needing to represent a no-op that leaves the state unchanged.

One should distinguish adding pairs \((a,a)\) by mathematical requirement from an initial graph having a self-loop at vertex \(a\). The reflexive closure proactively adds a self-loop for every vertex, even when the graph does not yet have self-edges.

## 3. Symmetric closure

The symmetric closure of \(R\) is constructed by adding the reverse pair for every pair already present.

The inverse relation (reverse relation) of \(R\) is defined by:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}.
\]

Then:

\[
\boxed{R_{\mathrm{sym}}=R\cup R^{-1}}
\]

### 3.1. Example

With:

\[
R=\{(a,b),(b,c),(c,d)\},
\]

we have:

\[
R^{-1}=\{(b,a),(c,b),(d,c)\}.
\]

Therefore:

\[
\begin{aligned}
R_{\mathrm{sym}}=\{&
(a,b),(b,a),\\
&(b,c),(c,b),\\
&(c,d),(d,c)\}.
\end{aligned}
\]

Every pair in the relation has its corresponding reverse pair. Hence the new relation is symmetric.

### 3.2. Why is this the smallest closure?

- \(R_{\mathrm{sym}}\) contains \(R\).
- If \((a,b)\in R_{\mathrm{sym}}\), then the pair \((b,a)\) also belongs to \(R_{\mathrm{sym}}\): if the original pair comes from \(R\), its reverse lies in \(R^{-1}\); if the pair comes from \(R^{-1}\), its reverse lies in \(R\).
- If \(T\) is symmetric and contains \(R\), then for every \((a,b)\in R\), symmetry forces \((b,a)\in T\). Thus \(T\) contains \(R^{-1}\) and contains \(R\cup R^{-1}\).

Therefore \(R_{\mathrm{sym}}\) is the smallest symmetric relation containing \(R\).

### 3.3. Graph representation

A binary relation can be represented by a directed graph: each element is a vertex and \((a,b)\) is a directed edge from \(a\) to \(b\).

The symmetric closure adds a reverse edge for each existing edge. In the example above, the edges:

\[
a\to b,\quad b\to c,\quad c\to d
\]

are augmented to:

\[
a\leftrightarrow b,\quad
b\leftrightarrow c,\quad
c\leftrightarrow d.
\]

Bidirectional edges indicate that the relation can be traversed in both directions. However, the symmetric closure does not yet guarantee transitivity: from \(aRb\) and \(bRc\), we are still not forced to have \(aRc\).

## 4. Transitive closure

The transitive closure adds the pairs necessary so that any path consisting of multiple steps is collapsed into a direct relation between the start point and the end point.

For a relation \(R\), define relation powers:

\[
R^1=R
\]

and:

\[
R^{n+1}=R^n\circ R.
\]

Here, relation composition is understood as:

\[
(a,c)\in P\circ Q
\iff
\exists b\in A:
(a,b)\in P\land(b,c)\in Q.
\]

In other words, \((a,c)\in R^2\) if there is an element \(b\) such that \(aRb\) and \(bRc\).

The transitive closure is:

\[
\boxed{
R^+=\bigcup_{n\geq1}R^n
=R\cup R^2\cup R^3\cup\cdots
}
\]

It contains every pair \((a,c)\) for which there is a path from \(a\) to \(c\) consisting of at least one relation step.

### 4.1. Example of computing the transitive closure

Given:

\[
A=\{a,b,c,d\}
\]

and:

\[
R=\{(a,b),(b,c),(c,d)\}.
\]

The original pairs represent three steps:

\[
a\to b,\qquad b\to c,\qquad c\to d.
\]

From two-step paths, we add:

\[
(a,c),\qquad(b,d).
\]

From the three-step path, we add:

\[
(a,d).
\]

Therefore:

\[
\boxed{
R^+=\{
(a,b),(b,c),(c,d),
(a,c),(b,d),(a,d)
\}
}
\]

This relation is transitive. For example, we have \((a,b)\) and \((b,c)\), and \((a,c)\) is already present; we have \((a,c)\) and \((c,d)\), and \((a,d)\) is already present.

### 4.2. Why is this the smallest closure?

We need to prove three conditions.

**First, \(R^+\) contains \(R\).**

Because \(R^1=R\) is one term of the union:

\[
R\subseteq R^+.
\]

**Second, \(R^+\) is transitive.**

Suppose \((a,b)\in R^+\) and \((b,c)\in R^+\). Then there exist \(i,j\geq1\) such that:

\[
(a,b)\in R^i,\qquad(b,c)\in R^j.
\]

By the definition of composition:

\[
(a,c)\in R^{i+j}.
\]

Since \(i+j\geq1\), we have \((a,c)\in R^+\). Therefore \(R^+\) is transitive.

**Third, \(R^+\) is the smallest.**

Suppose \(T\) is a transitive relation containing \(R\). Because \(R\subseteq T\), we have \(R^1\subseteq T\).

Using transitivity, if \(R^k\subseteq T\), then \(R^{k+1}=R^k\circ R\subseteq T\). By induction, every \(R^k\) lies in \(T\).

Thus:

\[
R^+=\bigcup_{k\geq1}R^k\subseteq T.
\]

Hence \(R^+\) is the smallest transitive closure containing \(R\).

### 4.3. Transitive closure is not necessarily reflexive

In the path example \(a\to b\to c\to d\), there is no path returning to a previously visited vertex. Thus \(R^+\) does not contain the pairs:

\[
(a,a),(b,b),(c,c),(d,d).
\]

Therefore \(R^+\) is not reflexive.

If a vertex lies on a cycle of positive length, the transitive closure will contain that vertex's self-pair. For instance, if \(aRb\) and \(bRa\), then \((a,a)\in R^2\).

This shows that the transitive closure only adds pairs with paths of positive length; it does not automatically add self-pairs for every element.

## 5. Distinguishing \(R^+\) and \(R^*\)

In many texts, we encounter two notations:

- \(R^+\): transitive closure, corresponding to paths with at least one step.
- \(R^*\): reflexive transitive closure, corresponding to paths that may have zero steps.

The reflexive transitive closure is defined by:

\[
\boxed{R^*=I_A\cup R^+}
\]

In graph theory, \(R^+\) typically corresponds to being able to travel from one vertex to another via one or more edges; \(R^*\) also allows paths of length 0, so every vertex always reaches itself.

For the example \(R=\{(a,b),(b,c),(c,d)\}\):

\[
R^+=\{
(a,b),(b,c),(c,d),(a,c),(b,d),(a,d)
\}
\]

and:

\[
R^*=R^+\cup
\{(a,a),(b,b),(c,c),(d,d)\}.
\]

These two notations should not be used interchangeably if the problem distinguishes paths of positive length from paths that can have length 0.

## 6. Computing closures on finite sets

When \(A\) has \(n\) elements, we can compute the transitive closure by enumerating paths or using matrices.

### 6.1. Bound on the number of steps to consider

If \(A\) is finite with \(n\) vertices, any pair with a path between two distinct vertices can be connected by a simple path, without repeated vertices, of length at most \(n-1\).

For a pair \((a,a)\), if we need to determine whether there is a positive-length path returning to \(a\), we only need to consider a simple cycle of length at most \(n\).

Therefore, we can compute:

\[
R^+=R\cup R^2\cup\cdots\cup R^n.
\]

This bound applies to relations on finite sets. For infinite sets, one cannot assume such a uniform finite exponent exists.

### 6.2. Iterative approach via relation composition

One can build successively:

\[
T_1=R,
\]

\[
T_{k+1}=T_k\cup(T_k\circ R).
\]

Then:

\[
T_k=R\cup R^2\cup\cdots\cup R^k.
\]

We continue up to \(k=n\) for a finite set of \(n\) elements. The result is \(T_n=R^+\).

This method is intuitive from the definition: each iteration adds pairs reachable by extending an already known path by one more relation step.

## 7. Warshall's algorithm on matrices

For a finite set \(A=\{v_1,\ldots,v_n\}\), represent the relation \(R\) by a Boolean matrix \(M\):

\[
M[i,j]=
\begin{cases}
1 & \text{if }(v_i,v_j)\in R,\\
0 & \text{otherwise.}
\end{cases}
\]

Warshall's algorithm updates reachability from \(v_i\) to \(v_j\) through intermediate vertices.

When allowing vertex \(v_k\) as an intermediate vertex, the update rule is:

\[
\boxed{
M[i,j]\leftarrow
M[i,j]\lor(M[i,k]\land M[k,j])
}
\]

If a path from \(v_i\) to \(v_j\) already exists, keep the value 1. If not, yet there is a path from \(v_i\) to \(v_k\) and from \(v_k\) to \(v_j\), add the new path.

### 7.1. Pseudocode

~~~text
Warshall(M, n):
    for k = 1 to n:
        for i = 1 to n:
            for j = 1 to n:
                M[i][j] = M[i][j] OR
                          (M[i][k] AND M[k][j])
    return M
~~~

- If \(M\) is initialized to the adjacency matrix of \(R\) and the original diagonal is kept, the result represents the transitive closure \(R^+\).
- If \(M[i,i]=1\) is set for all \(i\) before running, the result represents the reflexive transitive closure \(R^*\).

The algorithm uses three nested loops, so the running time is:

\[
O(n^3).
\]

The matrix requires memory:

\[
O(n^2).
\]

### 7.2. Matrix example

With vertex order \(a,b,c,d\) and:

\[
R=\{(a,b),(b,c),(c,d)\},
\]

the initial matrix is:

\[
M_R=
\begin{bmatrix}
0&1&0&0\\
0&0&1&0\\
0&0&0&1\\
0&0&0&0
\end{bmatrix}.
\]

After running Warshall's algorithm, the transitive closure matrix is:

\[
M_{R^+}=
\begin{bmatrix}
0&1&1&1\\
0&0&1&1\\
0&0&0&1\\
0&0&0&0
\end{bmatrix}.
\]

The new 1s correspond to:

\[
(a,c),\qquad(b,d),\qquad(a,d).
\]

If computing \(R^*\), we additionally set 1s on the main diagonal:

\[
M_{R^*}=
\begin{bmatrix}
1&1&1&1\\
0&1&1&1\\
0&0&1&1\\
0&0&0&1
\end{bmatrix}.
\]

### 7.3. Alternative using graph search

If the graph is stored as an adjacency list, one can run BFS or DFS from each source vertex:

1. Pick a vertex \(s\).
2. Traverse all vertices reachable from \(s\).
3. For each visited vertex \(t\), add \((s,t)\) to the closure.
4. Repeat for every source vertex.

With \(n\) vertices and \(m\) edges, this approach has approximate complexity:

\[
O(n(n+m)).
\]

The matrix approach is convenient when the graph is dense or many pair queries are needed. BFS/DFS from each vertex is usually better suited when the graph is sparse and stored as an adjacency list.

## 8. Combining closures

A relation may need to satisfy multiple properties at the same time. In that case, taking just a single individual closure may not be enough.

### 8.1. Reflexive and symmetric closure

To build a relation that is both reflexive and symmetric, one can use:

\[
S=R\cup I_A\cup R^{-1}.
\]

This relation contains \(R\), has all self-pairs, and has all reverse pairs.

However, \(S\) is not guaranteed to be transitive. If transitivity is also needed, one must further take the transitive closure.

### 8.2. Equivalence closure

An equivalence relation is a relation that is simultaneously:

- Reflexive.
- Symmetric.
- Transitive.

The smallest equivalence closure containing \(R\) can be constructed by first adding the reflexive and symmetric pairs, and then taking the transitive closure:

\[
\boxed{
R_{\mathrm{eq}}=
(R\cup I_A\cup R^{-1})^+
}
\]

Because the inner relation is already reflexive and symmetric, its transitive closure remains reflexive and symmetric while also gaining transitivity. This is the smallest equivalence relation containing \(R\).

### 8.3. Example of equivalence closure

Given:

\[
A=\{a,b,c,d\},\qquad R=\{(a,b),(b,c)\}.
\]

Adding the self-pairs and reverse pairs gives bidirectional relations between \(a,b\) and between \(b,c\). Taking the transitive closure adds the relation between \(a,c\) and its reverse direction.

The elements \(a,b,c\) become one equivalence class; \(d\) is a separate class because no pair connects \(d\) to the remaining elements.

The resulting equivalence relation has the pairs in:

\[
\{a,b,c\}\times\{a,b,c\}
\]

and the pair \((d,d)\).

This construction arises when grouping objects along a chain of equivalence conditions, for example elements connected by initial relations where we want to treat the entire group as one class.

## 9. Applications in computer science

### 9.1. Reachability in directed graphs

In a directed graph, the direct-edge relation \(R\) is typically not transitive. If there are edges \(a\to b\) and \(b\to c\), the graph might not contain the direct edge \(a\to c\).

The transitive closure adds all pairs of vertices that have a path between them. As a result, we can answer questions such as:

- Which states can be reached from a given state?
- Which vertices does a vertex indirectly depend on?
- Which services can a service call through multiple hops?
- Is there a path between two components?

In a graph with cycles, the transitive closure can contain the pair \((v,v)\) if there exists a positive-length cycle starting and returning to \(v\).

### 9.2. Dependency relations and task ordering

Suppose \(aRb\) indicates that task \(a\) must finish before task \(b\). If:

\[
aRb,\qquad bRc,
\]

then \(a\) is also an indirect prerequisite of \(c\). The transitive closure helps query the complete indirect dependency relation.

If the dependency relation has a cycle, that can signal a dependency loop making the execution schedule impossible to sort topologically. The transitive closure helps detect pairs \((a,a)\) created by positive-length cycles.

### 9.3. Bidirectional relations and undirected graphs

If a relation represents a direct bidirectional connection, symmetry is a natural requirement. The symmetric closure adds reverse edges to represent every connection in both directions.

For example, initial data might record that \(a\) connects to \(b\) but miss the reverse record. If the semantics of the problem require bidirectional connectivity, the symmetric closure normalizes the relation.

One should not apply the symmetric closure to semantically directed relations such as “sends a request to”, “is a prerequisite of”, or “depends on”, because adding reverse edges can alter the meaning of the data.

### 9.4. Data normalization and grouping

In data processing, equivalence relations are used to determine which objects are treated as belonging to the same group. For example:

- Two identifiers are treated as equivalent after normalization.
- Two states are grouped into the same class according to a business rule.
- Elements are linked together through a chain of relations and we need to determine the connected components.

Reflexive, symmetric, and transitive closures help turn an initial set of links into an equivalence relation when the problem semantics require it.

### 9.5. Program analysis and control flow

A program can be represented by a control-flow graph. The transitive closure indicates which basic blocks can be reached from another block through one or more branches.

This information supports:

- Analyzing reachability of a piece of code.
- Finding blocks that can affect another block across multiple steps.
- Checking paths to a terminal state.
- Identifying reachable regions during static analysis.

These conclusions depend on the modeled graph. If the graph omits branches, exceptions, or asynchronous flows, the closure cannot recover the missing information on its own.

## 10. Common misconceptions

**Assuming a closure replaces the original relation.** A closure must contain all original pairs; it is only allowed to add pairs.

**Confusing reflexive closure with transitive closure.** Reflexive adds all self-pairs; transitive adds pairs connecting the start and end of multi-step paths.

**Assuming the symmetric closure is automatically transitive.** Adding reverse edges does not create all edges connected through two steps. Transitivity must be computed separately if the problem requires it.

**Assuming \(R^+\) is always reflexive.** An element only has a self-pair in \(R^+\) if there exists a positive-length path returning to itself. To ensure every element has a self-pair, use \(R^*=I_A\cup R^+\).

**Confusing zero-length paths with positive-length paths.** \(R^*\) includes the possibility of staying in place; \(R^+\) requires at least one relation step.

**Adding pairs outside the base set.** The closure of a relation on \(A\) only consists of pairs in \(A\times A\). One must not invent new elements.

**Ignoring minimality.** An arbitrary relation that has the required property and contains \(R\) is not necessarily the closure. One must prove that no smaller relation still contains \(R\) and satisfies that property.

**Applying symmetry to directed relations.** Only add reverse pairs when the problem semantics require a bidirectional relation.

## 11. Procedure for solving closure problems

When asked to find the closure of a relation, you can follow this sequence:

1. **Identify the base set:** specify \(A\) clearly and ensure all pairs belong to \(A\times A\).
2. **Write the initial relation:** list the ordered pairs or build the Boolean matrix.
3. **Identify the target property:** reflexive, symmetric, transitive, or a combination of properties.
4. **Apply the appropriate formula:**
   - Reflexive: \(R\cup I_A\).
   - Symmetric: \(R\cup R^{-1}\).
   - Transitive: \(R^+=\bigcup_{k\geq1}R^k\).
5. **Check the property:** verify that the required pairs are present.
6. **Check minimality:** explain that every added pair is forced by the required property.
7. **If the set is finite:** use composition, Warshall's matrix algorithm, or graph search to compute efficiently.
8. **If multiple properties are needed:** choose a suitable construction order and re-verify all properties at the end.

When using matrices, fix the ordering of elements before filling in rows and columns. A matrix can be formally valid yet represent the wrong relation if the vertex ordering is inconsistent.

## 12. Self-check exercises

**Exercise 1 — Reflexive closure.** Given \(A=\{1,2,3\}\) and \(R=\{(1,2),(2,3)\}\). Find the reflexive closure of \(R\).

**Exercise 2 — Symmetric closure.** For the relation \(R\) in Exercise 1, find \(R_{\mathrm{sym}}\).

**Exercise 3 — Transitive closure.** For the relation \(R\) in Exercise 1, find \(R^+\).

**Exercise 4 — Distinguishing \(R^+\) and \(R^*\).** For the relation \(R\) in Exercise 1, list the pairs that are in \(R^*\) but not in \(R^+\).

**Exercise 5 — Checking properties.** Given \(A=\{a,b,c\}\) and:

\[
R=\{(a,a),(b,b),(c,c),(a,b),(b,a)\}.
\]

Is this relation reflexive, symmetric, and transitive? If any property is missing, find the corresponding closure.

**Exercise 6 — Transitive relation.** Given \(R=\{(1,2),(2,3),(3,1)\}\) on \(A=\{1,2,3\}\). Find \(R^+\). Are there any self-pairs in the result?

**Exercise 7 — Matrix.** Given the adjacency matrix in the order \(a,b,c\):

\[
M=
\begin{bmatrix}
0&1&0\\
0&0&1\\
0&0&0
\end{bmatrix}.
\]

Compute the transitive closure matrix and explain the newly added 1s.

**Exercise 8 — Combining properties.** Given \(A=\{a,b,c\}\), \(R=\{(a,b),(b,c)\}\). Describe how to construct the smallest equivalence closure containing \(R\), then list the pairs of the resulting relation.

**Exercise 9 — Graph application.** A directed graph has edges \(u\to v\), \(v\to w\), \(w\to z\). State the new pairs added to the transitive closure.

**Exercise 10 — Choosing a model.** A relation represents “service A directly calls service B”. Should we automatically take the symmetric closure? Explain according to the semantics of the relation.

**Suggested answers:**

1. Add \((1,1),(2,2),(3,3)\). The result is \(R\cup\{(1,1),(2,2),(3,3)\}\).
2. Add the reverse pairs \((2,1),(3,2)\) to \(R\).
3. Add \((1,3)\), because of the path \(1\to2\to3\). Thus \(R^+=\{(1,2),(2,3),(1,3)\}\).
4. \(R^*\) additionally has \((1,1),(2,2),(3,3)\), which are the pairs of the identity relation.
5. The relation is reflexive because all three self-pairs are present; symmetric because \((a,b)\) has reverse pair \((b,a)\); transitive because composable pairs do not require any missing pair. This is already an equivalence relation.
6. The paths form the cycle \(1\to2\to3\to1\). The closure contains every ordered pair on \(A\): \(A\times A\), including \((1,1),(2,2),(3,3)\).
7. The resulting matrix is:
   \[
   \begin{bmatrix}
   0&1&1\\
   0&0&1\\
   0&0&0
   \end{bmatrix}.
   \]
   The new pair is \((a,c)\), due to the path \(a\to b\to c\).
8. Add the self-pairs and the reverse pairs; then take the transitive closure. Because \(a,b,c\) are connected into a bidirectional chain after the symmetric step, the result is \(A\times A\), consisting of 9 pairs.
9. The new pairs are \((u,w)\), \((v,z)\), and \((u,z)\).
10. No. “Directly calls” is a directed relation; A calling B does not mean B calls A. Only take the symmetric closure if the business domain defines the relation as a bidirectional connection.

## 13. Learning conclusion

Reflexive, symmetric, and transitive closures are the minimal additions of ordered pairs so that a relation achieves a desired property. For a relation \(R\) on a set \(A\), the basic formulas are respectively:

\[
R_{\mathrm{ref}}=R\cup I_A,\qquad
R_{\mathrm{sym}}=R\cup R^{-1},\qquad
R^+=\bigcup_{n\geq1}R^n.
\]

The reflexive transitive closure \(R^*=I_A\cup R^+\) also allows paths of length 0. When an equivalence relation is needed, we combine self-pairs, reverse pairs, and the transitive closure.

In computer science, closures help solve problems of reachability, indirect dependencies, bidirectional connectivity, and data grouping. When applying them, one must identify the base set, the meaning of each pair, and the types of paths allowed by the problem; then verify both the property and the minimality of the resulting relation.
