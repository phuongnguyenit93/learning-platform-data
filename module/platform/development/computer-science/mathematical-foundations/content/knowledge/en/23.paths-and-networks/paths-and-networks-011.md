# Bipartite matching and Hall's marriage condition

## 1. The matching problem

Many assignment problems involve two groups of objects. For instance, a group of students needs to be matched with thesis topics, employees need to be assigned to work shifts, or tasks need to be assigned to machines capable of processing them. Not every pairing is valid: a student is only suited for certain topics, an employee can only work certain shifts, and a machine can only handle certain types of tasks.

We model this situation using a **bipartite graph**. One side contains the objects to be matched, and the other side contains the objects they are matched with. An edge represents a feasible pairing. The goal is usually to select as many edges as possible such that no two selected edges share a vertex.

Such a selected set of edges is called a **matching**. The condition for matching all objects on one side is characterized exactly by **Hall's theorem**.

## 2. Bipartite graphs and matchings

### 2.1. Bipartite graphs

An undirected graph \(G=(X\cup Y,E)\) is a **bipartite graph** if its vertex set is partitioned into two disjoint sets \(X\) and \(Y\), and every edge connects a vertex in \(X\) to a vertex in \(Y\). There is no edge connecting two vertices both in \(X\), nor any edge connecting two vertices both in \(Y\).

We can write the edge set as pairs:

\[
E\subseteq X\times Y.
\]

For example, if \(X=\{a,b,c\}\) are three students and \(Y=\{1,2,3\}\) are three topics, edge \(a1\) means student \(a\) can take topic 1.

### 2.2. Matchings

An edge set \(M\subseteq E\) is called a **matching** if no two edges in \(M\) share an endpoint. A vertex lying on a selected edge is called a matched vertex; a vertex not lying on any edge of \(M\) is called an unmatched vertex.

The size of a matching is the number of selected edges, denoted \(|M|\). A matching of the largest size among all matchings of the graph is called a **maximum matching**. That maximum size is denoted \(\nu(G)\).

Two concepts must be distinguished:

- **Maximal matching** (*inclusion-maximal matching*): no edge can be added to the current matching while preserving the matching property.
- **Maximum matching**: has the largest number of edges among all matchings of the graph.

Every maximum matching is maximal, yet a maximal matching is not necessarily maximum. For example, on the three-edge path \(v_1-v_2-v_3-v_4\), selecting edge \(v_2v_3\) produces a maximal matching with one edge; the matching \(\{v_1v_2,v_3v_4\}\) has two edges and is therefore larger.

### 2.3. Saturating matchings and perfect matchings

A matching \(M\) is said to **saturate \(X\)** if every vertex of \(X\) is an endpoint of an edge in \(M\). Then each vertex \(x\in X\) is matched to a distinct vertex of \(Y\), so we must have \(|M|=|X|\).

If a matching saturates both \(X\) and \(Y\), it is called a **perfect matching**. A perfect matching can only exist when \(|X|=|Y|\).

A matching saturating \(X\) already suffices to solve the problem of assigning all objects on side \(X\), even when side \(Y\) has more vertices.

## 3. Neighborhood of a vertex set and Hall's condition

For a subset \(S\subseteq X\), the **neighborhood** of \(S\), denoted \(N(S)\), is the set of all vertices in \(Y\) having at least one edge connecting to a vertex in \(S\):

\[
N(S)=\{y\in Y:\ \exists x\in S,\ xy\in E\}.
\]

Hall's condition states that every group \(S\) on the side to be matched must have enough distinct options on the opposite side:

\[
\boxed{|N(S)|\ge |S|\quad\text{for all }S\subseteq X.}
\]

This is a global check condition. Having each individual vertex possess at least one neighbor is insufficient; multiple vertices may share only a single option and compete for that option.

### 3.1. Hall's theorem

**Hall's theorem.** Given a finite bipartite graph \(G=(X\cup Y,E)\). There exists a matching saturating every vertex of \(X\) if and only if

\[
\boxed{|N(S)|\ge |S|\quad\text{for all }S\subseteq X.}
\]

If \(|X|=|Y|\), this condition is equivalent to the graph having a perfect matching.

### 3.2. Why is the condition necessary?

Suppose a matching saturating \(X\) exists. Take any subset \(S\subseteq X\). Each vertex in \(S\) is matched with a vertex of \(N(S)\). Because a matching has no two edges sharing an endpoint, vertices in \(S\) must be matched with distinct vertices in \(N(S)\).

Therefore \(N(S)\) must have at least \(|S|\) vertices:

\[
|N(S)|\ge |S|.
\]

The argument holds for every set \(S\), so Hall's condition is necessary.

### 3.3. Why is the condition also sufficient?

We prove this by considering a maximum matching \(M\). Suppose Hall's condition holds yet \(M\) does not saturate \(X\). Then there is an unmatched vertex \(x_0\in X\).

Starting from \(x_0\), follow alternating paths: from side \(X\) to side \(Y\) via edges not in \(M\), then from side \(Y\) back to \(X\) via edges in \(M\). Let \(S\) be the set of vertices in \(X\) reachable and \(T\) be the set of vertices in \(Y\) reachable by this rule.

Because \(M\) is a maximum matching, there cannot be any unmatched vertex in \(T\). If there were, the alternating path from \(x_0\) to that vertex would be an *augmenting path*; flipping the membership of edges along the path would increase the size of the matching, contradicting the maximality of \(M\).

Every neighbor of a vertex in \(S\) belongs to \(T\). Indeed, an edge not in \(M\) can be used to go from \(S\) to \(T\); if the edge is in \(M\), its endpoint in \(Y\) is precisely the vertex that brought that vertex in \(X\) into \(S\). Hence \(N(S)=T\).

Each vertex in \(T\) is matched and its matched edge leads to a unique vertex in \(S\). Conversely, every vertex in \(S\) except \(x_0\) was reached from a vertex in \(T\) via a matched edge. Since \(x_0\) is unmatched, we have

\[
|S|=|T|+1=|N(S)|+1.
\]

This contradicts Hall's condition \(|N(S)|\ge |S|\). The contradiction proves that a maximum matching must saturate \(X\). Thus Hall's condition is sufficient.

## 4. Examples of checking Hall's condition

### 4.1. Case where all can be matched

Suppose \(X=\{a,b,c\}\), \(Y=\{1,2,3\}\), with neighborhoods:

\[
N(\{a\})=\{1,2\},\quad
N(\{b\})=\{2\},\quad
N(\{c\})=\{2,3\}.
\]

We can choose the matching

\[
M=\{a1,b2,c3\}.
\]

This matching saturates both sides. Checking via Hall's condition: one-vertex sets have at least one neighbor; two-vertex sets have at least two neighbors; set \(X\) has \(N(X)=\{1,2,3\}\), so \(|N(X)|=|X|=3\). Hall's condition is satisfied.

### 4.2. Case where not all can be matched

Suppose \(X=\{a,b,c\}\), \(Y=\{1,2,3\}\), and

\[
N(\{a\})=\{1\},\quad
N(\{b\})=\{1\},\quad
N(\{c\})=\{2,3\}.
\]

Every vertex in \(X\) has at least one neighbor, yet consider set \(S=\{a,b\}\):

\[
N(S)=\{1\},\qquad |N(S)|=1<2=|S|.
\]

The two vertices \(a,b\) share only one option, vertex 1. Thus both cannot be matched to distinct vertices, and no matching saturating \(X\) exists. Hall's condition correctly detects this bottleneck.

## 5. Augmenting paths and maximum matching algorithms

### 5.1. Augmenting paths

With respect to a matching \(M\), a path is called an **augmenting path** if:

1. Edges along the path alternate between not in \(M\) and in \(M\).
2. Both endpoints of the path are unmatched.
3. The first edge and last edge are not in \(M\).

An augmenting path has an odd number of edges. If we remove from \(M\) the edges in \(M\) along the augmenting path and add to \(M\) the edges not in \(M\), vertices on the path are still matched at most once, while the number of edges in the matching increases by exactly one.

For example, on the path \(x_1-y_1-x_2-y_2\), suppose \(x_2y_1\) is the only edge currently in the matching. Both endpoints \(x_1,y_2\) are unmatched. Flipping the edges on the path removes \(x_2y_1\) and adds \(x_1y_1,x_2y_2\), increasing the matching size from 1 to 2.

**Berge's lemma** states that a matching is maximum if and only if there is no augmenting path with respect to that matching. The forward direction follows from the edge-flipping argument just stated. The reverse direction can be seen by taking the symmetric difference between a larger matching and the current matching: the components of the union of the two edge sets are alternating paths or cycles; if the new matching has more edges, at least one component must be an augmenting path with respect to the current matching.

### 5.2. Augmenting path algorithm

The basic idea is to start with an empty matching. For each unmatched vertex \(x\in X\), search for an augmenting path starting from \(x\). If found, flip the membership of edges along the path. Repeat until no augmenting path remains.

Pseudocode using array **matchY** to store the \(X\)-side vertex matched with each \(Y\)-side vertex:

~~~text
augment(x):
    for each y in neighbors[x]:
        if y has not been visited in this search:
            mark y as visited
            if matchY[y] is empty or augment(matchY[y]):
                matchY[y] = x
                return true
    return false

maximumMatching(G):
    matchY[y] = empty for every y in Y
    size = 0

    for each x in X:
        clear visitedY
        if augment(x):
            size = size + 1

    return matchY, size
~~~

Each call to augment(x) attempts to find an augmenting path starting from x. If vertex y is already matched with a vertex x', the algorithm tries to find another path to match x'; if successful, y is freed to match with x. Array visitedY must be cleared for each augmenting path search to avoid infinite loops within a single search pass.

With this simple DFS implementation, each search pass can traverse \(O(|E|)\) edges and there are at most \(|X|\) successful or failed passes. The general complexity is

\[
O(|X|\cdot |E|).
\]

The Hopcroft–Karp algorithm improves performance by finding multiple shortest augmenting paths simultaneously in each phase, achieving \(O(|E|\sqrt{|V|})\) complexity for bipartite graphs. For small and medium problems, the DFS augmenting path algorithm is usually easy enough to implement and explain.

### 5.3. Using matching results to check Hall's condition

Hall's theorem quantifies a condition over all subsets \(S\subseteq X\), so enumerating all subsets can take exponential time. In practice, one usually finds a maximum matching:

- If the matching size equals \(|X|\), a matching saturating \(X\) exists and Hall's condition is satisfied.
- If the matching size is less than \(|X|\), no matching saturating \(X\) exists, so by Hall's theorem there exists a subset \(S\subseteq X\) violating the condition.

The augmenting path algorithm can be extended to trace reachable vertices after termination. From an unmatched vertex on side \(X\), follow alternating edges to find sets \(S\) and \(N(S)\) witnessing the Hall violation.

## 6. Applications in assignment

### 6.1. Assigning employees to shifts

Suppose \(X\) is the set of employees and \(Y\) is the set of shifts. Connect an employee to the shifts they can work. A matching saturating \(X\) assigns every employee to a suitable shift without assigning two employees to the same shift if the model requires each shift to take at most one person.

If a group \(S\) of employees can only work within a set of shifts \(N(S)\) smaller than the number of people in the group, not all can be assigned. Hall's condition helps detect the group causing the shift shortage.

### 6.2. Matching students to topics

Give each student a vertex on side \(X\) and each topic a vertex on side \(Y\). Edges represent a student being eligible or wishing to take that topic. If every student must receive one topic and each topic is assigned to at most one student, we need a matching saturating \(X\).

If the number of topics equals the number of students, a matching saturating \(X\) is also a perfect matching. If there are more topics, some topics may remain unassigned.

### 6.3. Matching jobs to machines

In a processing system, \(X\) can be the set of tasks and \(Y\) the set of machines. An edge connects a task to a machine capable of running it. A matching saturating \(X\) means all tasks can be assigned to distinct machines under the modeled capabilities.

Hall's condition is especially useful when checking whether a subset of tasks is restricted to too few machines. However, basic matching models only the constraint of one task per machine in one round; if machines have multiple cores, tasks have varying durations, or load requirements exist, the model must be extended.

## 7. Variants and limitations of Hall's condition

### 7.1. When the two sides have different sizes

If \(|X|<|Y|\), Hall's condition still checks whether all of \(X\) can be saturated. Not every vertex of \(Y\) needs to be matched. If \(|X|>|Y|\), no matching saturating \(X\) can exist, because a matching cannot use more than \(|Y|\) vertices on side \(Y\).

If the goal is to saturate \(Y\), apply Hall's condition with the roles of the two sides swapped: for every \(R\subseteq Y\), require \(|N(R)|\ge|R|\).

### 7.2. Weighted matching

In some problems, multiple matchings all saturate \(X\) yet have different costs or suitability scores. Then we need **weighted matching**: assign weights to edges and find a matching saturating \(X\) with minimum or maximum total weight.

Hall's condition only answers whether a saturating matching exists. It does not select an optimal-cost matching. Such optimization problems are typically solved using the Hungarian algorithm for balanced assignment problems or minimum-cost flow algorithms in general models.

### 7.3. Matching multiple objects to one object

Basic matching restricts each vertex to appearing in at most one selected edge. If a machine can accept at most \(b\) tasks, a capacity or flow network model is needed. Hall's theorem for one-to-one matching cannot be applied verbatim without transforming the model.

## 8. Procedure for solving matching problems

When encountering a matching problem, follow these steps:

1. Partition objects into two sides \(X\) and \(Y\); clearly define which pairs are permitted to match by an edge.
2. Determine the goal: maximum matching, matching saturating \(X\), perfect matching, or optimal total-weight matching.
3. If checking the feasibility of saturating \(X\), write Hall's condition \(|N(S)|\ge|S|\) for all \(S\subseteq X\).
4. For small graphs, find a subset \(S\) violating Hall's condition to prove not all can be matched.
5. For large graphs, use an augmenting path algorithm or Hopcroft–Karp to find a maximum matching.
6. Check the matching size: equaling \(|X|\) means all vertices in \(X\) can be matched; less than \(|X|\) means impossible.
7. If weights, capacities, or multi-round constraints exist, choose an appropriate optimization or flow model instead of basic matching.

## 9. Self-check exercises

**Exercise 1.** Given \(X=\{a,b,c\}\), \(Y=\{1,2,3,4\}\), with \(N(a)=\{1,2\}\), \(N(b)=\{2,3\}\), \(N(c)=\{3,4\}\). Is there a matching saturating \(X\)?

Yes. For example

\[
M=\{a1,b2,c3\}
\]

is a matching saturating \(X\). Vertex 4 on side \(Y\) can remain unmatched.

**Exercise 2.** Given \(X=\{p,q,r\}\), \(Y=\{1,2,3\}\), with \(N(p)=\{1\}\), \(N(q)=\{1\}\), \(N(r)=\{2,3\}\). Exhibit a subset violating Hall's condition.

Choose \(S=\{p,q\}\). Then \(N(S)=\{1\}\), so \(|N(S)|=1<2=|S|\). No matching saturating \(X\) exists.

**Exercise 3.** A matching has 4 edges in a bipartite graph with \(|X|=5\). What can be concluded about the possibility of saturating \(X\)?

This matching does not saturate \(X\), yet this is not enough to conclude no other saturating matching exists. One must find a maximum matching. If the maximum matching still has only 4 edges, then \(X\) cannot be saturated, and Hall's theorem guarantees a subset violating the condition exists.

**Exercise 4.** Why is checking only that each vertex of \(X\) has at least one neighbor insufficient to conclude a matching saturating \(X\) exists?

Multiple vertices may depend on too few shared choices. Hall's condition checks every subset \(S\), ensuring the group has at least \(|S|\) distinct neighbors to match with.

These exercises successively test how to construct a matching, identify a Hall-violating subset, distinguish an arbitrary matching from a maximum matching, and understand why the condition is needed for every subset.
