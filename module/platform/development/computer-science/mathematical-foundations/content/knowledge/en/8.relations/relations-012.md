# Modeling dependencies, connectivity, and access control

In software systems, objects rarely exist in isolation. One module needs another module before it can be compiled; two servers can be connected to each other over a network; a user is granted permissions through roles. These situations can all be modeled using **relations** between sets of objects. When choosing the right source set, target set, and direction of the relation, we can use graphs, matrices, and composition to analyze dependencies, connectivity, and effective permissions.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, and discrete mathematics. Modeling relations helps describe the structure of a system, find paths, arrange execution order, and determine which permissions a user can exercise.

## 1. General modeling with relations

Given two sets \(A\) and \(B\). A binary relation from \(A\) to \(B\) is a subset of the Cartesian product:

\[
R\subseteq A\times B.
\]

Each pair \((a,b)\in R\) represents a link from object \(a\) to object \(b\). If \(A=B\), the relation is called a relation on \(A\). Depending on the problem, an ordered pair may represent "depends on", "connects to", "follows", "is granted", or "transitions to".

Before building a model, three questions need to be answered:

1. Which kinds of objects are involved? Which sets do they belong to?
2. What does a pair \((a,b)\) mean exactly?
3. How is the direction of the pair defined by convention?

Direction is very important. If \((x,y)\) means "\(x\) depends on \(y\)", then an edge may be drawn from \(x\) to \(y\). If we want the graph to follow execution order, we usually draw from the prerequisite object \(y\) to the dependent object \(x\). Both conventions can be used, but the choice must be stated and kept consistent.

## 2. Modeling dependencies with directed graphs

A dependency relation is often represented by a directed graph \(G=(V,E)\):

- \(V\) is the set of components, tasks, or modules.
- \(E\subseteq V\times V\) is the set of dependency edges.
- In this lesson, the convention \(u\to v\) means **\(u\) must be completed before \(v\)**.

For example, an application has the tasks:

- \(D\): prepare the database.
- \(A\): build the API.
- \(U\): build the user interface.
- \(T\): integration testing.

Dependency relations:

\[
E=\{(D,A),(A,U),(A,T),(D,T)\}.
\]

This means the database must be ready before the API; the API must be ready before the user interface and integration testing; the database is also a direct prerequisite for integration testing.

The edge list represents direct relations. If there is a path \(D\to A\to U\), we conclude \(D\) must also be completed before \(U\), even though \((D,U)\) is not necessarily in the direct edge set.

### Direct and indirect dependencies

- **Direct dependency:** there is an edge \((u,v)\in E\), meaning \(u\) is declared as a direct prerequisite of \(v\).
- **Indirect dependency:** there exists a path from \(u\) to \(v\) consisting of multiple edges.

The relation "there is a path from \(u\) to \(v\)" is the reachability relation (reachability). The transitive closure of \(E\) represents all pairs with a path consisting of at least one edge. If we want to include paths of length \(0\), meaning each vertex reaches itself, we use the reflexive–transitive closure.

Distinguishing these two types of dependencies helps avoid the misconception that every reachable pair is a directly declared link.

## 3. Acyclic graphs and execution order

If the dependency relation does not allow loops, the graph must be a **directed acyclic graph** (DAG – Directed Acyclic Graph). In a DAG, there is no directed path that starts and ends at the same vertex with at least one edge.

A linear ordering of the vertices is called a **topological order** if for every edge \(u\to v\), vertex \(u\) appears before \(v\). This ordering allows scheduling tasks without violating dependencies.

For the example \(D,A,U,T\), a valid topological order is:

\[
D,\ A,\ U,\ T.
\]

Another ordering can also be valid:

\[
D,\ A,\ T,\ U.
\]

Because \(U\) and \(T\) both depend on \(A\), the order between these two tasks is not constrained by the given edges.

### Kahn's topological sorting algorithm

Kahn's algorithm uses indegree, which is the number of incoming edges to each vertex:

1. Compute the indegree of every vertex.
2. Enqueue the vertices with indegree \(0\).
3. Dequeue a vertex and append it to the result order.
4. For each edge going from the dequeued vertex to an adjacent vertex, decrease the adjacent vertex's indegree by \(1\). If its indegree becomes \(0\), enqueue that vertex.
5. Repeat until the queue is empty.

~~~text
topologicalSort(V, E):
    indegree[v] := 0 for each v in V
    for each edge (u, v) in E:
        indegree[v] := indegree[v] + 1

    ready := queue of all v with indegree[v] = 0
    order := empty list

    while ready is not empty:
        u := ready.removeFront()
        order.append(u)

        for each v in outgoingNeighbors(u):
            indegree[v] := indegree[v] - 1
            if indegree[v] = 0:
                ready.addBack(v)

    if length(order) < length(V):
        report "dependency cycle"
    else:
        return order
~~~

With an adjacency list representation, the algorithm runs in \(O(|V|+|E|)\): each vertex is dequeued at most once and each edge is processed once. If the result contains fewer than \(|V|\) vertices, the remaining part has a dependency cycle and therefore a topological order cannot be constructed for the entire graph.

### Dependency cycles

Suppose there are edges:

\[
A\to B,\quad B\to C,\quad C\to A.
\]

Then \(A\) needs \(B\), \(B\) needs \(C\), and \(C\) in turn needs \(A\). No vertex can start under these constraints. A cycle usually indicates an invalid dependency specification or a group of tasks that needs to be redesigned.

In some models, a cycle can carry a valid meaning, such as bidirectional links or mutual relationships. However, for prerequisite relations requiring an execution order, cycles prevent topological scheduling.

## 4. Modeling connectivity with graphs

In computer networks, transportation networks, or collaboration networks, we care about which objects can communicate with or reach which objects. Each object is a vertex; a link between two objects is an edge or directed edge.

### Undirected connectivity

If links are bidirectional, we use an undirected graph \(G=(V,E)\), where each edge is an unordered pair \(\{u,v\}\). The adjacency relation is symmetric:

\[
\{u,v\}\in E\iff\{v,u\}\in E.
\]

Two vertices \(u,v\) are said to be connected if there exists a path joining them. A graph is connected if every pair of vertices is connected. If a graph is disconnected, it is partitioned into maximal **connected components**.

Example:

\[
V=\{A,B,C,D,E\},\quad
E=\{\{A,B\},\{B,C\},\{D,E\}\}.
\]

The graph has two connected components: \(\{A,B,C\}\) and \(\{D,E\}\). In the first component, \(A\) and \(C\) are connected via the path \(A-B-C\), even though there is no direct edge between them.

### Directed connectivity

If links have direction, such as one server sending data to another server or one account following another account, we use a directed graph. In that case, we must distinguish:

- **Weakly connected:** the graph becomes connected if edge directions are ignored.
- **Strongly connected:** for every pair of vertices \(u,v\), there is a directed path from \(u\) to \(v\) and from \(v\) to \(u\).

A directed graph can be weakly connected without being strongly connected. For example, the edges \(A\to B\) and \(B\to C\) form a weakly connected graph, but there is no directed path from \(C\) back to \(A\).

### Finding connected components using BFS or DFS

For an undirected graph, connected components can be found by traversing with BFS or DFS:

~~~text
components(G):
    mark every vertex as unvisited
    result := empty list

    for each vertex s in V:
        if s is unvisited:
            component := BFS_or_DFS(G, s)
            mark all visited vertices
            result.append(component)

    return result
~~~

Each time starting from an unvisited vertex, the algorithm finds all vertices reachable from that vertex. When the traversal finishes, we have obtained one connected component. With an adjacency list, the entire process has complexity \(O(|V|+|E|)\).

For a directed graph, BFS/DFS from a vertex only finds vertices reachable along edge directions. To find strongly connected components, specialized algorithms such as Kosaraju's or Tarjan's are needed.

## 5. Modeling access control with relations

An access-control system usually has at least three types of objects:

- \(U\): the set of users.
- \(R\): the set of roles.
- \(P\): the set of permissions or allowed actions.

Instead of assigning every permission directly to each user, we can model two relations:

\[
Assigned\subseteq U\times R
\]

where \((u,r)\in Assigned\) means user \(u\) is assigned role \(r\), and:

\[
Grants\subseteq R\times P
\]

where \((r,p)\in Grants\) means role \(r\) has permission \(p\).

User \(u\) has effective permission \(p\) if there exists at least one role \(r\) that the user is assigned and that role grants the permission:

\[
(u,p)\in Effective
\iff
\exists r\in R:
(u,r)\in Assigned\land(r,p)\in Grants.
\]

Therefore, the effective permission relation is the composition:

\[
Effective=Grants\circ Assigned.
\]

Composition combines two relations through the intermediate set \(R\). The existential condition on an intermediate role corresponds to OR over possibilities and AND over the two required links.

### Role-based access control example

Given:

\[
U=\{An,Binh,Chi\},
\quad
R=\{Reader,Editor,Admin\},
\]

\[
P=\{View,Edit,Manage\}.
\]

Role assignment relation:

| User | Roles |
|---|---|
| An | Reader |
| Binh | Reader, Editor |
| Chi | Admin |

Permission grant relation:

| Role | Permissions |
|---|---|
| Reader | View |
| Editor | View, Edit |
| Admin | View, Edit, Manage |

From the two relations above, we deduce:

| User | Effective permissions |
|---|---|
| An | View |
| Binh | View, Edit |
| Chi | View, Edit, Manage |

Binh has the View permission because both the Reader and Editor roles grant this permission. In the effective relation, a pair \((Binh,View)\) only needs to appear once even if multiple roles grant the same permission.

## 6. Effective permissions using Boolean matrices

When the sets \(U,R,P\) are finite and ordered, we can represent the two relations using matrices:

- \(M_A\): role assignment matrix, of size \(|U|\times|R|\).
- \(M_G\): permission grant matrix, of size \(|R|\times|P|\).

The effective permission matrix is computed using the Boolean product:

\[
(M_E)_{ik}
=\bigvee_{j=1}^{|R|}
\big((M_A)_{ij}\land(M_G)_{jk}\big).
\]

Entry \((i,k)\) equals \(1\) if there exists at least one role \(j\) assigned to user \(i\) that grants permission \(k\). The AND operation combines the two links through the role; the OR operation checks whether any suitable role exists.

With user order \((An,Binh,Chi)\) and role order \((Reader,Editor,Admin)\), the role assignment matrix is:

\[
M_A=
\begin{bmatrix}
1&0&0\\
1&1&0\\
0&0&1
\end{bmatrix}.
\]

With permission order \((View,Edit,Manage)\), the permission grant matrix is:

\[
M_G=
\begin{bmatrix}
1&0&0\\
1&1&0\\
1&1&1
\end{bmatrix}.
\]

Result:

\[
M_E=M_A\odot M_G=
\begin{bmatrix}
1&0&0\\
1&1&0\\
1&1&1
\end{bmatrix},
\]

where \(\odot\) is Boolean multiplication. Each row of \(M_E\) indicates the set of effective permissions of a user.

## 7. Representing permissions with bipartite and multi-layer graphs

The role assignment relation \(Assigned\subseteq U\times R\) can be drawn as a bipartite graph with a user vertex group and a role vertex group. The relation \(Grants\subseteq R\times P\) is another bipartite graph between roles and permissions.

Combining the two relation layers into a multi-layer graph:

~~~text
Người dùng        Vai trò             Quyền

An  --------->  Reader  ---------->  View

Binh -------->  Reader  ---------->  View
  \---------->  Editor  ---------->  View
                         \-------->  Edit

Chi --------->  Admin   ---------->  View
                         \-------->  Edit
                         \-------->  Manage
~~~

A path from a user to a permission through a role indicates that the permission is effective under the defined model. The multi-layer view clarifies which role a permission is inherited through and helps trace why a permission appears.

If the system also has a role inheritance relation, such as Admin inheriting permissions from Editor, we can add a relation layer between roles. In that case, we must clearly define the inheritance direction and closure rules before computing effective permissions; we should not infer inherited permissions solely from role names.

## 8. Querying relations in a database

The two role-assignment and permission-grant relations can be stored using two junction tables:

~~~sql
CREATE TABLE user_role (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    PRIMARY KEY (user_id, role_id)
);

CREATE TABLE role_permission (
    role_id BIGINT NOT NULL,
    permission_code VARCHAR(100) NOT NULL,
    PRIMARY KEY (role_id, permission_code)
);
~~~

The effective permissions of a user can be queried using a join:

~~~sql
SELECT DISTINCT rp.permission_code
FROM user_role AS ur
JOIN role_permission AS rp
  ON rp.role_id = ur.role_id
WHERE ur.user_id = :user_id;
~~~

The JOIN finds common roles between the two relations; DISTINCT removes duplicate permissions when multiple roles grant the same permission. This query is the implementation of relation composition in the relational database model.

The example above only describes granted permissions. A real-world system may have explicit deny rules, permission expiration, resource scopes, or contextual conditions. When adding such rules, the model must be extended and precedence between allow and deny must be defined; one cannot assume that simple composition already covers every policy.

## 9. Combining all three models in one system

A software platform can simultaneously contain all three types of relations:

| Need | Objects | Suitable relation | Questions that can be answered |
|---|---|---|---|
| Dependencies | Modules or tasks | Directed graph | Which component must finish first? Are there cycles? |
| Connectivity | Servers, network nodes, or locations | Undirected or directed graph | Is there a path between two nodes? Does the network have disconnected components? |
| Access control | Users, roles, permissions | Bipartite relations and composition | Which user has which permission? Which role does a permission come from? |

The models can coexist, but should not be merged into a single relation if the meanings of the pairs differ. For example, the edge "API depends on Database" does not have the same semantics as the edge "An is assigned Reader". Separating vertex sets and relations by meaning helps avoid invalid inferences across domains.

## 10. Procedure for building and analyzing models

When turning a real-world scenario into a relational model, the following steps can be applied:

1. Identify the types of objects and create a set for each type.
2. Write a clear definition for a pair belonging to the relation.
3. Choose the pair direction or edge convention; clearly state the meaning of the arrow.
4. List the direct pairs, then choose a representation via an adjacency list, matrix, or table.
5. Identify the question to answer: ordering, paths, connected components, or effective permissions.
6. Use the appropriate algorithm: topological sort for a DAG, BFS/DFS for reachability, or relation composition to combine permission layers.
7. Check edge cases: isolated vertices, empty sets, cycles, users with no roles, or roles with no granted permissions.
8. Cross-check results against the initial definition to ensure direction and semantics have not been reversed.

## 11. Common mistakes

- **Reversing dependency direction:** if an edge is defined by convention from prerequisite to dependent task, \(u\to v\) means doing \(u\) before \(v\). Reversing the direction makes the topological order wrong in meaning.
- **Confusing direct with indirect dependencies:** having a path does not mean having a direct edge.
- **Treating every directed graph as a DAG:** only graphs without directed cycles have a topological order.
- **Confusing weak connectivity with strong connectivity:** ignoring edge directions can produce a connected graph, but does not guarantee directed paths in both directions.
- **Assuming links are bidirectional:** in follower networks or data flows, \(u\to v\) does not automatically imply \(v\to u\).
- **Combining permissions incorrectly:** effective permissions in a multi-role model require checking the existence of an intermediate role. If the same permission is granted through multiple roles, the resulting permission set contains that permission only once.
- **Not specifying a deny policy:** the permission-grant composition model does not by itself describe how to handle deny rules or contextual conditions.

## 12. Self-check exercises

**Exercise 1.** A project has tasks \(A,B,C,D\), with dependencies \(A\to B\), \(A\to C\), \(B\to D\), \(C\to D\). State a valid topological order.

**Exercise 2.** Add the edge \(D\to A\) to the graph in Exercise 1. Does the graph still have a topological order? Explain.

**Exercise 3.** An undirected network has edges \(\{1,2\}\), \(\{2,3\}\), \(\{4,5\}\). Determine the connected components.

**Exercise 4.** A directed graph has edges \(A\to B\) and \(B\to C\). Is the graph weakly connected? Is it strongly connected?

**Exercise 5.** There are two users \(An,Binh\), two roles \(Reader,Editor\), and two permissions \(View,Edit\). An is assigned Reader; Binh is assigned both Reader and Editor. Reader grants View, and Editor grants View and Edit. Determine the effective permissions of each user.

### Suggested answers

1. \(A,B,C,D\) is a valid topological order. \(A,C,B,D\) is also valid because both \(B\) and \(C\) only require \(A\) to be completed first.
2. No. The edges form the cycle \(A\to B\to D\to A\), as well as the cycle \(A\to C\to D\to A\). There cannot be a linear order satisfying all edges.
3. There are two connected components: \(\{1,2,3\}\) and \(\{4,5\}\).
4. The graph is weakly connected because ignoring directions gives a path connecting all three vertices. It is not strongly connected because there is no directed path from \(C\) back to \(A\).
5. An has the View permission. Binh has the View and Edit permissions; View appears only once in the effective permission set even though it is granted by two roles.

## Conclusion

Relations provide a unified model for describing dependencies, connectivity, and access control. Directed graphs help represent dependency direction and detect cycles; undirected graphs and traversal algorithms help analyze connected components; relations between users, roles, and permissions can be combined using composition to compute effective permissions. Once object sets, pair meanings, and link directions are clearly defined, real-world scenarios can be translated into mathematical structures that can be verified and processed by algorithms.
