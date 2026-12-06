# Inverse relations and relation composition

Relations describe how elements of one set connect to elements of another set. In computer science, relations appear in graphs, databases, access control, task dependencies, and the modeling of state transition steps. Two important operations for constructing and analyzing those connections are **inverse relations** and **relation composition**.

An inverse relation reverses the direction of a connection. Composition joins two relations through an intermediate element to produce a new relation. This lesson presents their definitions, how to compute them using sets of ordered pairs, their algebraic properties, and how to use them in graphs, Boolean matrices, and data queries.

## 1. Review of relations between two sets

Given two sets \(A\) and \(B\). A **binary relation from \(A\) to \(B\)** is a subset of the Cartesian product:

\[
R\subseteq A\times B
\]

Each element of \(R\) is an ordered pair \((a,b)\), where \(a\in A\) and \(b\in B\). We write:

\[
aRb\quad\Longleftrightarrow\quad(a,b)\in R
\]

If \(R\subseteq A\times A\), we call \(R\) a relation on \(A\).

For example, let:

\[
A=\{1,2,3\},\qquad B=\{x,y\}
\]

and:

\[
R=\{(1,x),(1,y),(3,y)\}
\]

We have \(1Rx\), \(1Ry\), \(3Ry\). There is no pair \((2,x)\) or \((2,y)\), so element 2 is not related to any element of \(B\) under the relation \(R\).

A relation is not necessarily a function. For \(R\) above, element 1 is related to both \(x\) and \(y\), while element 2 has no image. Therefore, \(R\) cannot be viewed as a total function from \(A\) to \(B\).

## 2. Inverse relations

Given a relation \(R\subseteq A\times B\). The **inverse relation** of \(R\), denoted \(R^{-1}\), is defined as:

\[
R^{-1}=\{(b,a)\in B\times A\mid(a,b)\in R\}
\]

In other words, we swap the positions of the two components in each pair:

\[
(a,b)\in R\quad\Longleftrightarrow\quad(b,a)\in R^{-1}
\]

Therefore \(R^{-1}\subseteq B\times A\). The inverse relation has its domain and codomain swapped.

### Example of computing an inverse relation

With:

\[
R=\{(1,x),(1,y),(3,y)\}
\]

we have:

\[
R^{-1}=\{(x,1),(y,1),(y,3)\}
\]

If \(R\) represents “employee \(e\) works in department \(d\)”, then \(R^{-1}\) represents “department \(d\) has employee \(e\) working in it”. The connections remain the same connections, but viewed from the perspective of the object at the other end.

### Basic properties

For \(R\subseteq A\times B\), we have:

**Taking the inverse twice recovers the original relation**

\[
(R^{-1})^{-1}=R
\]

**Empty relation and complete relation**

\[
\varnothing^{-1}=\varnothing
\]

\[
(A\times B)^{-1}=B\times A
\]

**Inverse distributes over union and intersection**

If \(R,S\subseteq A\times B\), then:

\[
(R\cup S)^{-1}=R^{-1}\cup S^{-1}
\]

\[
(R\cap S)^{-1}=R^{-1}\cap S^{-1}
\]

These identities can be checked directly from the definition: a pair belongs to the left-hand side if and only if its reversed pair belongs to the corresponding relation on the right-hand side.

### Inverse relations and properties of a relation on a set

When \(R\) is a relation on \(A\), the relation \(R^{-1}\) is also a relation on \(A\). Several properties are preserved when reversing direction:

- If \(R\) is reflexive, then \(R^{-1}\) is reflexive.
- If \(R\) is symmetric, then \(R^{-1}=R\).
- If \(R\) is antisymmetric, then \(R^{-1}\) is also antisymmetric.
- If \(R\) is transitive, then \(R^{-1}\) is also transitive.

For example, the relation \(\le\) on the integers has inverse relation \(\ge\). Both are reflexive, antisymmetric, and transitive. The relation \(\le\) is not symmetric, so its inverse relation is not equal to itself.

### An inverse relation is not always an inverse function

If \(f:A\to B\) is a function, we can view it as a relation:

\[
R_f=\{(a,f(a))\mid a\in A\}
\]

The inverse relation:

\[
R_f^{-1}=\{(f(a),a)\mid a\in A\}
\]

always exists. However, \(R_f^{-1}\) is the graph of a total function from \(B\) to \(A\) only when \(f\) is a bijection:

- If \(f\) is not injective, an element of \(B\) may be related to multiple elements of \(A\) via \(R_f^{-1}\).
- If \(f\) is not surjective, there is an element of \(B\) not related to any element of \(A\) via \(R_f^{-1}\).

Therefore, one should not equate an inverse relation with an inverse function. Every function has an inverse relation, but only a bijective function has a total inverse function.

## 3. Relation composition

Given three sets \(A,B,C\), with:

\[
R\subseteq A\times B,\qquad S\subseteq B\times C
\]

The **composition** of \(R\) followed by \(S\), denoted \(S\circ R\), is the relation from \(A\) to \(C\):

\[
S\circ R=
\{(a,c)\in A\times C\mid
\exists b\in B,\ (a,b)\in R\land(b,c)\in S\}
\]

We can write concisely:

\[
a(S\circ R)c
\Longleftrightarrow
\exists b\in B,\ aRb\land bSc
\]

For \(a\) to be related to \(c\) in the composite relation, there must exist at least one intermediate element \(b\) such that \(a\) is related to \(b\) under \(R\), and simultaneously \(b\) is related to \(c\) under \(S\).

**Order of notation:** \(S\circ R\) means applying \(R\) first, and then \(S\). This is analogous to function composition \(g\circ f\): perform \(f\) first and then perform \(g\).

### Pair-by-pair computation example

Given:

\[
A=\{1,2\},\quad B=\{a,b\},\quad C=\{X,Y\}
\]

\[
R=\{(1,a),(1,b),(2,b)\}
\]

\[
S=\{(a,X),(b,Y)\}
\]

We examine each connection in \(R\):

- From \(1\) to \(a\), then from \(a\) to \(X\), giving \((1,X)\in S\circ R\).
- From \(1\) to \(b\), then from \(b\) to \(Y\), giving \((1,Y)\in S\circ R\).
- From \(2\) to \(b\), then from \(b\) to \(Y\), giving \((2,Y)\in S\circ R\).

Thus:

\[
S\circ R=\{(1,X),(1,Y),(2,Y)\}
\]

The pair \((2,X)\) is absent because there is no intermediate element \(b\in B\) connecting 2 to \(X\) through both relations.

### Interpretation using paths in a graph

Each relation can be viewed as a set of directed edges:

- \(R\) contains edges from vertices in \(A\) to vertices in \(B\).
- \(S\) contains edges from vertices in \(B\) to vertices in \(C\).
- \(S\circ R\) contains an edge from \(a\) to \(c\) if there is at least one two-edge path \(a\to b\to c\).

For example:

~~~text
1 --R--> a --S--> X
1 --R--> b --S--> Y
2 --R--> b --S--> Y
~~~

Composition omits the intermediate element and retains the relation between the start point and the end point of the path.

## 4. Algebraic properties of composition

Composition has several important properties that help simplify relational expressions.

### Associativity

Given an additional relation \(T\subseteq C\times D\). When the domains and codomains match:

\[
T\circ(S\circ R)=(T\circ S)\circ R
\]

The two ways of grouping composition yield the same relation. Both sides contain the pair \((a,d)\) if and only if there exist \(b\in B,c\in C\) such that:

\[
aRb,\qquad bSc,\qquad cTd
\]

Therefore, when composing multiple relations in sequence, we can change the placement of parentheses without changing the result.

### Not commutative in general

In general:

\[
S\circ R\ne R\circ S
\]

Not only can the results differ, the two compositions may also not both be defined if the domains and codomains do not match. For example, \(R\subseteq A\times B\) and \(S\subseteq B\times C\) allow forming \(S\circ R\); however, \(R\circ S\) requires the codomain of \(S\) to match the domain of \(R\), which is not guaranteed.

### Distributivity over union

For relations with compatible domains:

\[
S\circ(R_1\cup R_2)
=(S\circ R_1)\cup(S\circ R_2)
\]

\[
(S_1\cup S_2)\circ R
=(S_1\circ R)\cup(S_2\circ R)
\]

Composition also distributes over intersection:

\[
S\circ(R_1\cap R_2)
\subseteq(S\circ R_1)\cap(S\circ R_2)
\]

In general there is only inclusion, not necessarily equality. The two composite relations on the right-hand side may use two different intermediate elements, whereas the left-hand side requires the same intermediate pair to satisfy both relations simultaneously.

### Identity relation

On a set \(A\), the **identity relation** is:

\[
I_A=\{(a,a)\mid a\in A\}
\]

For \(R\subseteq A\times B\), we have:

\[
R\circ I_A=R,\qquad I_B\circ R=R
\]

The identity relation acts as the identity element for composition: it preserves the endpoints when chaining relations.

### Inverse of a composition

For \(R\subseteq A\times B\) and \(S\subseteq B\times C\):

\[
(S\circ R)^{-1}=R^{-1}\circ S^{-1}
\]

When reversing a path \(a\to b\to c\), we obtain the reversed path \(c\to b\to a\). Therefore, the order of the relations in the composition is also reversed.

## 5. Composition of relations on the same set

If \(R\) is a relation on \(A\), we can compose \(R\) with itself:

\[
R^2=R\circ R
\]

A pair \((a,c)\) belongs to \(R^2\) when there exists \(b\in A\) such that \(aRb\) and \(bRc\). This is the relation “there is a path of length two edges” in the graph of \(R\).

In general:

\[
R^1=R,\qquad R^{n+1}=R^n\circ R
\]

When \(n\ge1\), \(R^n\) represents the ability to travel from one vertex to another via a path consisting of exactly \(n\) edges under the relation \(R\).

If we include the identity relation:

\[
R^*=I_A\cup R\cup R^2\cup R^3\cup\cdots
\]

then \(R^*\) represents the ability to travel from one vertex to another via a path of zero or more edges. This is the reflexive and transitive closure of \(R\), commonly used to describe reachability.

## 6. Representing composition with Boolean matrices

For finite sets, a relation can be represented using a 0–1 matrix. Suppose:

\[
A=\{a_1,\ldots,a_m\},\qquad B=\{b_1,\ldots,b_n\}
\]

The matrix \(M_R\) of the relation \(R\subseteq A\times B\) is defined by:

\[
(M_R)_{ij}=
\begin{cases}
1,&(a_i,b_j)\in R\\
0,&(a_i,b_j)\notin R
\end{cases}
\]

The matrix of the inverse relation is the transpose matrix:

\[
M_{R^{-1}}=M_R^T
\]

If \(S\subseteq B\times C\), the matrix of \(S\circ R\) is computed using the **Boolean product**:

\[
M_{S\circ R}=M_R\odot M_S
\]

Where:

\[
(M_R\odot M_S)_{ik}
=\bigvee_{j=1}^{n}
((M_R)_{ij}\land(M_S)_{jk})
\]

We replace multiplication with AND and addition with OR. A resulting entry equals 1 when there exists at least one intermediate index \(j\) forming a path through both \(R\) and \(S\).

### Matrix example

With the two relations from the previous example:

\[
M_R=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix},
\qquad
M_S=
\begin{bmatrix}
1&0\\
0&1
\end{bmatrix}
\]

We have:

\[
M_R\odot M_S=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix}
\]

With rows ordered \(1,2\) and columns ordered \(X,Y\), this matrix represents:

\[
S\circ R=\{(1,X),(1,Y),(2,Y)\}
\]

Boolean multiplication is particularly useful when computing reachability across multiple edges in a graph or when processing relations on finite sets algorithmically.

## 7. Applications in computer science

### Joining relations in databases

Suppose there are two relations:

- \(Enroll\subseteq Student\times Course\): students enroll in courses.
- \(Teach\subseteq Course\times Teacher\): teachers are in charge of courses.

Then:

\[
Teach\circ Enroll
\subseteq Student\times Teacher
\]

represents the relation “student takes a course taught by this teacher”. Each student–teacher pair is produced when there exists at least one intermediate course connecting the two objects.

In SQL, the corresponding idea is a JOIN on the Course key:

~~~sql
SELECT DISTINCT e.student_id, t.teacher_id
FROM Enroll AS e
JOIN Teach AS t
  ON t.course_id = e.course_id;
~~~

DISTINCT eliminates duplicate pairs if a student takes multiple courses taught by the same teacher. In relation theory, a relation is a set of pairs so each pair appears only once; in SQL, query results normally retain duplicate rows unless DISTINCT is used.

### Graphs and reachability

In a directed graph, the edge relation \(E\) is the set of directly connected vertex pairs. The composition \(E^2\) indicates pairs of vertices connected by a path of length two edges; \(E^3\) indicates paths of length three edges.

The closure \(E^*\) indicates all pairs of vertices where the start vertex can reach the end vertex, including paths of length 0. Applications include:

- Checking whether there is a path between two states.
- Finding indirect dependencies between tasks.
- Analyzing reachability between network nodes.
- Determining objects that can inherit permissions across multiple levels.

### Access control

Suppose \(R\) represents “role \(x\) inherits role \(y\)” and \(S\) represents “role \(y\) has permission \(p\)”. The composition \(S\circ R\) tells us which permissions can reach role \(x\) through an intermediate role \(y\). When effective permissions need to be checked across multiple levels, powers of a relation or transitive closure can be used.

### State transitions

A system has a set of states \(A\) and a transition relation \(T\subseteq A\times A\). The relation \(T^2\) describes transitions in exactly two steps; \(T^*\) describes states reachable after zero or more steps. This is a foundational modeling approach for state analysis and reachability checking.

## 8. Procedure for computing inverse relations and composition

When solving exercises or processing a relation in a data model, follow these steps:

1. **State the domain and codomain clearly.** Identify \(R\subseteq A\times B\), \(S\subseteq B\times C\).
2. **For the inverse relation, reverse each pair.** From \((a,b)\) form \((b,a)\); simultaneously change the space \(A\times B\) to \(B\times A\).
3. **For composition, find intermediate elements.** Keep \((a,c)\) only if there exists \(b\in B\) satisfying both \(aRb\) and \(bSc\).
4. **Check the order of notation.** \(S\circ R\) applies \(R\) first and then \(S\).
5. **Remove duplicate pairs.** A relation is a set, so each pair only needs to appear once.
6. **Check properties.** Boolean matrices, graphs, or algebraic laws can be used to verify the result.

## 9. Common mistakes

- **Reversing pair order incorrectly:** the inverse of \((a,b)\) is \((b,a)\), not an arbitrary new pair.
- **Forgetting to swap the domain and codomain:** \(R^{-1}\subseteq B\times A\).
- **Reversing the order of composition:** \(S\circ R\) applies \(R\) first and then \(S\).
- **Failing to check the intermediate set:** composition requires the intermediate element to belong to the exact set \(B\).
- **Assuming any two relations can always be composed:** the codomain of the first relation must match the domain of the second relation.
- **Assuming composition is commutative:** in general \(S\circ R\) differs from \(R\circ S\).
- **Confusing an inverse relation with an inverse function:** an inverse relation can relate one input to multiple outputs or to no output.
- **Using ordinary matrix multiplication:** relation matrices require the Boolean product with AND and OR.
- **Ignoring duplicate pairs when translating to SQL:** the set semantics of relations differ from SQL results, which can contain duplicate rows.

## 10. Self-check

**Exercise 1.** Given \(R=\{(1,a),(2,a),(2,b)\}\). Find \(R^{-1}\).

Reversing each pair, we obtain:

\[
R^{-1}=\{(a,1),(a,2),(b,2)\}
\]

**Exercise 2.** Given:

\[
R=\{(1,a),(1,b),(2,b)\},\quad
S=\{(a,X),(b,Y)\}
\]

Compute \(S\circ R\).

From the intermediate elements \(a,b\), we obtain:

\[
S\circ R=\{(1,X),(1,Y),(2,Y)\}
\]

**Exercise 3.** Why is \(S\circ R\) not necessarily equal to \(R\circ S\)?

Because the order of connections and the intermediate set differ; the two compositions may yield different sets of pairs, or one composition may be undefined if the domains and codomains do not match.

**Exercise 4.** Is the inverse relation of a function always a function?

No. The inverse relation is the graph of a total function only when the original function is a bijection.

**Exercise 5.** In a directed graph, what does \(E^2\) represent?

\(E^2=E\circ E\) contains the pair \((u,v)\) when there exists an intermediate vertex \(w\) with edges \(u\to w\) and \(w\to v\). In other words, there is a path of length exactly two edges from \(u\) to \(v\).

The inverse relation helps reverse the perspective of a connection, while composition helps join connections through an intermediate object. Together, these two operations make it possible to build complex relational models from simple relations, supporting data querying, graph analysis, and reasoning about reachable states in computer systems.
