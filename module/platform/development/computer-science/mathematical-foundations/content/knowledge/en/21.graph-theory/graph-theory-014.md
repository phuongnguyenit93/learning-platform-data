# Modeling real-world problems with the right graph abstraction

Graphs are a tool for modeling systems consisting of interrelated objects. Cities and routes, users and connections, courses and prerequisites, servers and network links, tasks and resources can all be represented by vertices and edges. When the right type of graph is chosen, a real-world question can be transformed into a problem of paths, connectivity, ordering, matching, or flow.

The key to modeling is accurately determining **which objects become vertices**, **which relationships become edges**, and whether those relationships have direction, weights, or special constraints. An overly simple model can lose essential information; an overly detailed model makes the problem harder to solve without added benefit. This lesson builds a procedure for selecting a graph type, analyzing common models, and verifying whether a model accurately reflects the problem.

## 1. From real-world problems to graphs

### 1.1. A graph is an abstract model

A graph is usually denoted:

\[
G=(V,E),
\]

where:

- \(V\) is the set of vertices, representing the objects.
- \(E\) is the set of edges, representing relationships or connections between objects.

In an undirected graph, an edge connecting two vertices \(u,v\) is usually written \(\{u,v\}\). In a directed graph, an arc from \(u\) to \(v\) is written \((u,v)\) or \(u\rightarrow v\).

A graph does not necessarily describe geographic locations. Two vertices can be two people, two program states, two tasks, or two data components. An edge is also not necessarily a physical road; it can represent a dependency relationship, state transition capability, access permission, or information exchange.

### 1.2. Identifying vertices

Ask: "Which entities need to be distinguished to answer the question?"

Examples:

| Problem | Vertices can represent |
|---|---|
| Pathfinding in a city | Intersections, stations, or locations |
| Social network | Users |
| Course scheduling | Courses or tasks |
| Computer network | Routers, servers, or devices |
| Program state analysis | States or configurations |
| Matching employees to tasks | Employees and tasks |

Do not merge two objects into one vertex if they can have different relationships or behaviors in the problem.

### 1.3. Identifying edges

Ask: "When are two objects considered directly related?"

Examples:

- Two intersections have an edge if there is a direct connecting road.
- Two people have an edge if they are friends.
- Two courses have an arc if the first course is a prerequisite of the second course.
- Servers have an edge if they have a data transmission connection.
- An employee and a task have an edge if that employee is qualified to perform the task.

It must be stated clearly which relationship an edge represents. If there are multiple different types of relationships in the same system, labeled edge types or multiple separate graphs may be needed.

### 1.4. Identifying the question to solve

The objective determines the graph type and algorithm:

- Can one go from \(s\) to \(t\)? → Reachability or path problem.
- What is the path with the smallest total cost? → Shortest path on an appropriately weighted graph.
- Is the network split into disjoint parts? → Connected components.
- In what order can tasks be executed? → Topological order on a DAG.
- Can everyone be matched with different tasks? → Bipartite matching problem.
- What is the maximum number of units that can be transported? → Maximum flow.

A good model must retain enough information to correctly answer the posed question.

## 2. Undirected graphs and directed graphs

### 2.1. Undirected graphs

An undirected graph represents bidirectional relationships. If \(u\) is connected to \(v\), we consider \(v\) also connected to \(u\):

\[
\{u,v\}=\{v,u\}.
\]

Examples:

- Two people are friends under a relationship defined as reciprocal.
- A two-way road between two intersections.
- A cable capable of transmitting signals in both directions.
- Two vertices have an edge when they share a symmetric compatibility relationship.

Undirected graphs are suitable when the direction of travel does not change the meaning of the relationship.

### 2.2. Directed graphs

Directed graphs represent asymmetric or one-way relationships. An arc:

\[
u\rightarrow v
\]

does not automatically imply the arc \(v\rightarrow u\).

Examples:

- Course \(u\) is a prerequisite of course \(v\).
- Web page \(u\) links to page \(v\).
- User \(u\) follows user \(v\).
- A route only allows travel from \(u\) to \(v\).
- A program state can transition to another state.

### 2.3. How to decide edge direction

Try phrasing the edge as a sentence with a subject and an object:

- "\(u\) can go directly to \(v\)" is usually a directed relationship.
- "\(u\) and \(v\) have a mutual relationship" is usually an undirected relationship.
- "\(u\) must be completed before \(v\)" is an arc \(u\rightarrow v\).

If a road allows two-way travel, it can be modeled with one undirected edge or two opposite arcs. Both representations can be equivalent for some questions yet not equivalent in all algorithms and data formats.

### 2.4. When direction depends on conditions

A road may allow two-way travel yet have different travel times by direction due to slope, congestion, or traffic rules. In that case, use two arcs:

\[
u\rightarrow v\quad\text{with weight }w_1,
\]

\[
v\rightarrow u\quad\text{with weight }w_2.
\]

If \(w_1\ne w_2\), a single undirected edge with a single weight will lose information.

## 3. Weighted and unweighted graphs

### 3.1. Unweighted graphs

In an unweighted graph, edges only indicate whether a connection exists. If path length needs to be measured, each edge is usually considered to have cost 1. Then path length is the number of edges traversed.

Examples:

- Number of hops between servers.
- Number of intermediate connections between two people.
- Number of bus transfers if each leg is viewed as one step.

### 3.2. Weighted graphs

A weighted graph assigns a value to each edge or arc:

\[
w:E\rightarrow\mathbb{R}.
\]

Weights can represent:

- Distance or travel time.
- Monetary cost.
- Data transmission latency.
- Connection capacity.
- Similarity level or reliability.

The meaning of weights must be defined beforehand. "Larger weight" can be better if it is capacity, yet worse if it is time or cost.

### 3.3. Path weight

If the objective is to sum costs along each edge, the weight of a path:

\[
P=(v_0,v_1,\ldots,v_m)
\]

is computed as:

\[
w(P)=\sum_{i=0}^{m-1}w(v_i,v_{i+1}).
\]

The shortest path is the path with the minimum total weight according to this measure.

Not every weighted problem requires summing. If the goal is to find the path whose weakest edge is as large as possible, we use a bottleneck criterion; if the goal is to maximize transport capacity, we use a flow model.

### 3.4. Negative weights and algorithms

Negative weights can be valid in a cost or profit model, yet they change the choice of pathfinding algorithm:

- BFS suits unweighted graphs or when all edges have equal cost.
- Dijkstra requires non-negative edge weights.
- Bellman–Ford handles negative edges and can detect reachable negative cycles.

If a negative cycle lies on a path reachable from source to destination, the path cost can decrease without bound by repeating the cycle; then no finite shortest path exists by total weight.

## 4. Simple graphs, multigraphs, and self-loops

### 4.1. Simple graphs

A simple graph has no self-loops and no multiple duplicate edges connecting the same pair of vertices. This is the right model when a relationship between two objects only needs to record presence or absence.

Example: in a simple friendship network, only one edge is needed between two people to represent friendship.

### 4.2. Multigraphs

A multigraph allows multiple distinct edges connecting the same pair of vertices. This is necessary when there are multiple parallel real-world connections:

- Multiple flights between the same two airports.
- Multiple bus routes between two points.
- Multiple cables or transmission channels between two devices.
- Multiple separate transactions between the same two accounts.

If each connection has a different time or cost, merging them into one edge can lose important choices.

### 4.3. Self-loops

A self-loop is an edge connecting a vertex to itself. Self-loops are meaningful when the system allows:

- A state remaining unchanged after a transition step.
- A person performing an action on themselves.
- A transaction or event recorded at the same entity.

In some problems, self-loops are meaningless or forbidden. This must be decided clearly in the specification rather than assumed by default.

### 4.4. Pseudographs and degree conventions

A graph with self-loops or parallel edges is sometimes collectively called a pseudograph, depending on source conventions. In undirected graphs, a self-loop usually contributes 2 to the vertex degree by common convention. When using the degree-sum formula:

\[
\sum_{v\in V}\deg(v)=2|E|,
\]

one must ensure the counting of self-loops and parallel edges is consistent with the definition being used.

## 5. Bipartite graphs and matching problems

### 5.1. Bipartite graphs

An undirected graph is **bipartite** if the vertex set can be partitioned into two disjoint sets \(L\) and \(R\), such that every edge connects a vertex in \(L\) with a vertex in \(R\). No edge connects two vertices on the same side.

\[
V=L\cup R,\qquad L\cap R=\varnothing.
\]

### 5.2. Modeling employee-to-task matching

Suppose:

- \(L\) is the set of employees.
- \(R\) is the set of tasks.
- There is an edge \((u,v)\) if employee \(u\) has sufficient skills to perform task \(v\).

A **matching** is a set of edges in which no two edges share a vertex. It represents an assignment of tasks such that each employee receives at most one task and each task is assigned to at most one employee.

If we want to assign as many tasks as possible, we find a maximum-cardinality matching (maximum matching).

### 5.3. Example

There are three employees \(A,B,C\) and three tasks \(X,Y,Z\). Capabilities:

- \(A\) can do \(X,Y\).
- \(B\) can do \(Y\).
- \(C\) can do \(Y,Z\).

The bipartite graph has:

\[
L=\{A,B,C\},\qquad R=\{X,Y,Z\}.
\]

A complete matching is:

\[
\{(A,X),(B,Y),(C,Z)\}.
\]

Every task is assigned and each employee receives only one task.

### 5.4. Hall's condition

Hall's theorem states that a bipartite graph has a matching pairing every vertex in \(L\) with distinct vertices in \(R\) if and only if:

\[
|N(S)|\geq|S|
\quad\text{for all }S\subseteq L,
\]

where \(N(S)\) is the set of vertices in \(R\) adjacent to at least one vertex in \(S\).

This condition expresses that every group of employees must have enough distinct feasible tasks to match.

### 5.5. Weighted matching

If each employee–task pair has a cost or suitability score, we assign weights to edges and solve the weighted matching problem (or assignment problem). The objective can be minimum total cost or maximum total suitability score.

In that case, merely finding a matching of largest size is not enough; one must also optimize the criterion over the chosen edges.

## 6. Trees and forests

### 6.1. When to use a tree?

An undirected tree is a connected, acyclic graph. With \(n\) vertices, a tree has exactly:

\[
|E|=n-1
\]

edges.

Trees are suitable when relationships have a hierarchical structure or when between any two vertices there is exactly one simple path:

- Directory structures.
- Organizational charts.
- Syntax trees in compilers.
- Decision trees.
- Category hierarchies.

### 6.2. Rooted trees

A rooted tree selects one vertex as the root. Other vertices are organized in a parent–child relationship. Every non-root vertex has exactly one parent.

For example, a directory structure has a root directory; a subdirectory has one parent directory in a pure tree model.

If a file can appear in multiple directories through links, the structure may no longer be a tree, but rather a directed graph or a graph with multiple edges.

### 6.3. Forests

A forest is an acyclic undirected graph, which may consist of multiple connected components. Each component of a forest is a tree.

Forests are suitable when a system has multiple independent hierarchies, such as multiple organizational trees belonging to disconnected units.

### 6.4. When should a system not be forced into a tree?

If two nodes have multiple connecting paths or an object has multiple parents, a tree model can lose relationships. For example, a software package can be depended on by many other packages; a general dependency graph is more suitable than a tree.

## 7. Directed acyclic graphs (DAG)

### 7.1. Definition

A directed graph with no directed cycles is called a DAG (Directed Acyclic Graph).

Example:

\[
A\rightarrow C,\qquad B\rightarrow C,\qquad C\rightarrow D.
\]

The graph describes that \(A\) and \(B\) must occur before \(C\), and then \(C\) before \(D\).

### 7.2. Dependency problems

DAGs are suitable for modeling:

- Prerequisites among courses.
- Dependencies among tasks in a software build process.
- Step ordering in a data pipeline.
- Dependency relationships among software packages.
- Computations in a computational graph.

### 7.3. Topological order

A topological order is an arrangement of vertices such that for every arc \(u\rightarrow v\), vertex \(u\) appears before \(v\).

A DAG always has at least one topological order. If the graph has a directed cycle, no linear order exists that satisfies all dependency relationships.

This has practical significance: if tasks depend on one another in a cycle, a sequential execution schedule may not exist until the dependency cycle is broken or handled.

### 7.4. Detecting circular dependencies

One can use DFS with unvisited, visiting, and finished states, or Kahn's algorithm based on in-degrees. If Kahn's algorithm cannot extract all vertices, the remaining vertices contain a directed cycle.

When modeling a work schedule, cycle detection is a feasibility check rather than merely an algorithmic step.

## 8. Flow networks and capacities

### 8.1. Flow graphs

A flow network is a directed graph with:

- A source \(s\).
- A sink \(t\).
- A capacity \(c(u,v)\geq0\) on each arc.

Capacity represents the maximum amount that can be transmitted across a connection per unit time or per shipment.

### 8.2. Flow conditions

Flow \(f(u,v)\) must satisfy:

**Capacity constraint**

\[
0\leq f(u,v)\leq c(u,v).
\]

**Flow conservation** at every intermediate vertex \(v\):

\[
\sum_{u}f(u,v)=\sum_{w}f(v,w).
\]

Total incoming amount equals total outgoing amount, except at the source and sink.

### 8.3. Application example

A water supply network can be modeled as:

- Vertices are reservoirs, pumping stations, and distribution points.
- Arcs are pipes directed according to flow convention.
- Capacities are maximum flow rates.
- Source is a treatment plant or reservoir; sink is a consumption area.

The maximum flow problem finds the largest amount of water that can be sent from source to sink without exceeding pipe capacities while preserving flow conservation at intermediate nodes.

### 8.4. Capacity differs from cost

Capacity is an upper bound on the amount passing through an edge; cost is a quantity to minimize or maximize in an objective. A network can attach both capacity and cost to each arc, forming the minimum-cost flow problem.

Distance weights should not be used in place of capacities if the real question is "what is the maximum amount that can be transported".

## 9. Time-dependent graphs

### 9.1. Relationships that change over time

In many systems, edges do not exist continuously:

- Flights only operate at certain times.
- Network connections can appear or disappear.
- Users can become friends or unfriend each other.
- Roads can close by hour.

A **dynamic graph** or temporal graph describes vertices, edges, or weights changing over time.

One can write:

\[
G_t=(V_t,E_t)
\]

or assign existence timestamps/intervals to each edge.

### 9.2. Paths that must consider time

In a static graph, if edge \(u-v\) exists, we can traverse the edge at any time. In a temporal graph, a trip may only depart at time \(t\). A valid path must ensure the arrival time at a vertex is no later than the time when the next edge can be used.

For example, a bus route leaving the station at 8:10 cannot be taken if the passenger only arrives at the station at 8:20.

### 9.3. Time expansion

One modeling approach is creating state copies over time points:

\[
(v,t)
\]

representing being at vertex \(v\) at time \(t\). Edges connect states if waiting or valid movement is possible. This is called a time-expanded network model.

The model can grow the number of vertices very quickly, so a time resolution matching the question must be chosen.

## 10. Hypergraphs and multi-way relationships

### 10.1. Limitations of two-endpoint edges

An ordinary edge connects two vertices. Yet there are relationships that naturally link multiple objects simultaneously:

- A meeting with multiple attendees.
- A transaction involving multiple accounts together.
- A chemical reaction with multiple reactants.
- A group project with multiple members.

If a separate edge is created for every pair of objects, spurious relationships may be created. For example, A, B, and C attending the same meeting does not necessarily mean every pair has an independent relationship.

### 10.2. Hypergraphs

A hypergraph extends the graph concept by allowing a hyperedge to connect a set of multiple vertices:

\[
H=(V,\mathcal{E}),\qquad
\mathcal{E}\subseteq\mathcal{P}(V).
\]

Each hyperedge can contain two or more vertices.

### 10.3. When to use a hypergraph?

If a relationship is a group of multiple objects participating together and cannot be decomposed into pairwise relationships while preserving meaning, a hypergraph is more suitable than an ordinary graph.

If one only needs to represent that each pair is related, an ordinary graph may suffice. The choice depends on the meaning of the data and the analytical question.

## 11. Table for choosing graph type by problem characteristics

| Relationship characteristic | Usually suitable model | Example |
|---|---|---|
| Bidirectional relationship, no cost needed | Undirected graph | Friends, two-way connections |
| One-way relationship | Directed graph | Following, web links, dependencies |
| Only need to know if an edge exists | Unweighted graph | Number of connection steps |
| Each edge has an additive cost | Weighted graph | Distance, time |
| Multiple distinct connections between the same vertex pair | Multigraph | Flights, bus lines |
| Objects split into two types and edges only connect different types | Bipartite graph | Employees–tasks |
| Hierarchical relationship, no cycles | Tree or forest | Directories, org charts |
| Ordered dependency relationship with no loops | DAG | Scheduling, prerequisites |
| Transporting a bounded amount | Flow network | Water network, transportation |
| Edges or weights change over time | Dynamic/temporal graph | Transit schedules, changing networks |
| One relationship links more than two objects | Hypergraph | Meetings, collaboration groups |

There is no single best graph type for every problem. The model must be chosen according to relationship meaning and the quantity to compute.

## 12. Synthesis example: transportation network

### 12.1. Choosing vertices and edges

Suppose we need to find a route from home to school:

- Vertices are intersections or stops.
- Edges are road segments or direct connecting lines.
- Edge direction depends on one-way regulations.
- Weights can be time, distance, or fare.

If one only cares about the number of transfers, the model can use weight 1 for each transfer leg. If one cares about arrival time, weights must be travel times and waiting times may need to be added.

### 12.2. Illustrating a small network

~~~mermaid
flowchart LR
    A["Nhà"] -->|5 phút| B["Giao lộ B"]
    A -->|3 phút| C["Giao lộ C"]
    C -->|4 phút| B
    B -->|6 phút| D["Trường"]
    C -->|10 phút| D
~~~

Routes from Home to School:

- Home → B → School: \(5+6=11\) minutes.
- Home → C → School: \(3+10=13\) minutes.
- Home → C → B → School: \(3+4+6=13\) minutes.

The path with the smallest total time is Home → B → School, at 11 minutes.

### 12.3. Factors that change the model

- If road B → School is forbidden in reverse, use directed arcs.
- If there are two different routes from C to B, use a multigraph or store two arcs with separate identifiers.
- If travel time changes by hour, use time-dependent weights or a temporal graph.
- If needing to find the route with fewest legs, drop time weights and use edge count.
- If needing to maximize vehicle flow through the network, use capacities and a flow problem.

A transportation system may need different models depending on the question being solved.

## 13. Synthesis example: scheduling and task dependencies

### 13.1. Model

Suppose a project has the tasks:

- A: requirements analysis.
- B: design.
- C: implementation.
- D: testing.
- E: deployment.

Dependency relationships:

\[
A\rightarrow B,\quad
B\rightarrow C,\quad
C\rightarrow D,\quad
D\rightarrow E.
\]

The graph is a DAG. A topological order is:

\[
A,B,C,D,E.
\]

### 13.2. Multiple tasks can run in parallel

If A and B are two independent tasks, both can be completed before C:

\[
A\rightarrow C,\qquad B\rightarrow C.
\]

A topological order can be A, B, C or B, A, C. The graph expresses ordering constraints without forcing independent tasks into a single unique order.

### 13.3. Dependency cycles

If the model has:

\[
A\rightarrow B,\quad B\rightarrow C,\quad C\rightarrow A,
\]

then no task can start in an order satisfying all dependencies. This cycle signals that the specification has a circular dependency or needs an iterative process modeled more explicitly.

## 14. Synthesis example: social networks

### 14.1. Friendship relationships

If "is a friend of" is defined as a two-way relationship, the model is an undirected graph:

\[
u\sim v\Longleftrightarrow v\sim u.
\]

We can analyze connected components, user degrees, or shortest paths by number of intermediate relationships.

### 14.2. Following relationships

If user A follows B yet B does not necessarily follow A, use a directed graph:

\[
A\rightarrow B.
\]

In-degree represents the number of accounts following a user; out-degree represents the number of accounts that user follows.

### 14.3. Relationships with intensity

If edges represent interaction count, interaction duration, or similarity level, it must be clearly defined what a large weight means. If the weight is interaction count, a larger weight represents a stronger relationship; if the weight is distance or cost, a larger weight may represent a less favorable relationship.

### 14.4. Do not infer relationships from an edge

An edge in a model is an assertion that the defined relationship exists. If two people join the same group, it does not automatically follow that they are friends. If two servers are in the same data center, it does not automatically follow that they have a direct connection.

Edges must be constructed from defined data or business rules.

## 15. Representing graphs in code

### 15.1. Adjacency list

An adjacency list stores the vertices with outgoing edges from each vertex. For a directed graph:

~~~python
graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": []
}
~~~

Meaning: there are arcs A → B, A → C, B → D, and C → D.

Adjacency lists are usually suitable for sparse graphs, because memory is proportional to the number of vertices and edges:

\[
O(|V|+|E|).
\]

### 15.2. Adjacency matrix

An adjacency matrix \(A\) has:

\[
A_{ij}=
\begin{cases}
1,&\text{if there is an edge }v_i\rightarrow v_j,\\
0,&\text{if there is no edge.}
\end{cases}
\]

For weighted graphs, cells can store the weight instead of 1; a special value is needed to represent no edge.

An adjacency matrix uses:

\[
O(|V|^2)
\]

memory, yet checks a specific edge in \(O(1)\) time.

### 15.3. Edge list

An edge list stores each connection:

~~~python
edges = [
    ("A", "B", 5),
    ("A", "C", 3),
    ("C", "B", 4),
    ("B", "D", 6)
]
~~~

Each triple can represent starting vertex, ending vertex, and weight. An edge list is suitable when needing to iterate over all edges, sort edges, or use algorithms such as Kruskal's.

### 15.4. Choosing a data structure

| Structure | Memory | Advantage | Limitation |
|---|---|---|---|
| Adjacency list | \(O(V+E)\) | Efficient neighbor traversal on sparse graphs | Checking one edge may require searching a list |
| Adjacency matrix | \(O(V^2)\) | Fast edge check | Wastes memory when graph is sparse |
| Edge list | \(O(E)\) excluding vertex mapping table | Convenient to iterate or sort edges | Finding neighbors of a vertex can be slow |

If there are parallel edges, the data structure must retain each edge separately when they carry different information.

## 16. Procedure for validating a graph model

After building a graph, check:

1. **Do vertices match the right objects?** Was any necessary entity missed or were two different entities mistakenly merged?
2. **Do edges have the right meaning?** Does each edge reflect a real relationship according to the definition?
3. **Are edge directions right?** Is the relationship symmetric; if not, is the arc direction right?
4. **Do weights have the right units?** Minutes, kilometers, costs, capacities, and probabilities cannot substitute for one another.
5. **Are parallel edges or self-loops needed?** Were multiple separate connections accidentally merged?
6. **Are there structural constraints?** Should the system be a DAG, tree, bipartite graph, or flow network?
7. **Does time matter?** Can edges appear or disappear according to a schedule?
8. **Does the question to solve match the model?** Pathfinding, matching, scheduling, and maximum flow are different objectives.
9. **Test with a small example:** build a case whose answer can be listed manually to compare with algorithm output.
10. **Check edge cases:** empty graph, isolated vertices, parallel edges, cycles, zero weights, or missing data.

A model should be checked with manually solvable cases before being applied to large data.

## 17. Choosing an algorithm by graph type and objective

| Objective | Typical model | Representative algorithm |
|---|---|---|
| Check whether a path exists | Directed or undirected | DFS, BFS |
| Path with fewest edges | Unweighted graph | BFS |
| Minimum total-weight path, non-negative weights | Weighted graph | Dijkstra |
| Path with negative edges | Directed weighted graph | Bellman–Ford |
| Connected components | Undirected graph | DFS, BFS, Union-Find |
| Strongly connected components | Directed graph | Kosaraju, Tarjan |
| Task ordering | DAG | Kahn, topological DFS |
| Minimum spanning tree | Weighted undirected graph | Kruskal, Prim |
| Maximum matching | Bipartite graph | Hopcroft–Karp or matching algorithms |
| Maximum flow | Capacitated flow network | Ford–Fulkerson, Edmonds–Karp, Dinic |

An algorithm is only correct when its assumptions match the model. For instance, using Dijkstra on a graph with negative edges can give wrong results; using BFS to optimize total time when edges have different durations is also inappropriate.

## 18. Common modeling mistakes

- **Choosing vertices too coarsely:** merging multiple entities with different behaviors into one node.
- **Choosing vertices too finely:** turning every attribute into a separate node even when they do not participate in the relationships to analyze.
- **Assuming every edge is bidirectional by default:** loses the direction of dependencies, follows, or one-way roads.
- **Using weights that do not match the objective:** using distance when the problem needs capacity or hop count.
- **Merging parallel edges:** loses distinct routes or transactions.
- **Forcing every system into a tree:** multi-parent relationships or multiple connecting paths may require a DAG or general graph.
- **Assuming a DAG without checking for cycles:** can leave a scheduling problem with no solution.
- **Ignoring time:** edges with operating schedules cannot always be assumed to exist.
- **Confusing group relationships with pairwise relationships:** a group of many people may require a hyperedge instead of creating every pairwise edge.
- **Not defining weights:** numbers on edges are meaningless without stating units and how to add or compare them.
- **Choosing an algorithm with mismatched assumptions:** graph structure and weight signs determine the appropriate algorithm.
- **Not checking edge cases:** a model may work on typical examples yet fail with isolated vertices or empty data.

## 19. Self-check

1. In a graph model, what do vertices and edges usually represent?
2. When should an undirected graph be used?
3. When should a relationship be represented by directed arcs?
4. Distinguish weighted and unweighted graphs.
5. When is a multigraph more suitable than a simple graph?
6. What is the condition for a graph to be bipartite?
7. Why are prerequisite problems usually modeled as a DAG?
8. In what structural properties does a tree differ from a general graph?
9. What does capacity in a flow network represent?
10. When are temporal graphs or hypergraphs needed?
11. Why is BFS not a universal choice for every path problem?
12. State at least four steps for validating a graph model.

**Suggested answers:**

1. Vertices represent entities; edges represent relationships or direct connections.
2. When the relationship is bidirectional and direction does not affect meaning.
3. When the relationship is asymmetric, has a direction of travel, or has a dependency order.
4. Unweighted graphs only record connectivity; weighted graphs attach quantities to edges.
5. When multiple distinct connections link the same pair of vertices.
6. The vertex set splits into two disjoint parts and every edge connects different parts.
7. Arcs represent must-complete-before relationships; a DAG ensures there are no dependency cycles.
8. A tree is connected and acyclic; between any two vertices there is exactly one simple path.
9. The maximum amount that can be transmitted through an arc.
10. Temporal graphs are used when edges or weights change over time; hypergraphs are used when a relationship links more than two objects simultaneously.
11. BFS optimizes edge count in unweighted graphs; it does not optimize differing total weights.
12. Check vertices, edges, direction, weights/units, parallel edges, structural constraints, time, and edge cases.

## 20. Connections to subsequent topics

Graph modeling is the step of translating a real-world description into a mathematical structure. Vertices represent entities; edges represent relationships. Direction, weights, parallel edges, bipartite partitioning, tree structure, acyclicity, capacity, and time factors determine the appropriate graph type.

Only after choosing the model do we choose the corresponding algorithm: search, shortest paths, connected components, topological ordering, spanning trees, matching, or maximum flow. Always verify the meaning of each edge, model assumptions, and algorithm preconditions with small examples before processing large systems.
