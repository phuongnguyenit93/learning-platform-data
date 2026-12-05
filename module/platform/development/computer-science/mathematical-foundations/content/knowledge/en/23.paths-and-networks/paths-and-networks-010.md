# Max-flow min-cut theorem

In **Computer Science Mathematical Foundations**, networks with limited transmission capacity appear in data routing, water supply, goods distribution, matching, and scheduling. We need to know the maximum amount of goods or data that can be transferred from a source point to a destination point when each connection has a finite capacity. The appropriate model is a **flow network**.

A flow network is a directed graph with capacities assigned to each arc. A **feasible flow** describes the amount passing through arcs without exceeding capacities while conserving flow at intermediate nodes. The **max-flow min-cut theorem** states that the maximum flow value from source to sink equals the capacity of the minimum cut separating the source and sink.

The theorem establishes a link between two seemingly different problems: finding a way to push as much flow as possible through a network, and finding a set of connections with minimum total capacity whose removal blocks all flow from source to sink. This lesson develops these concepts, explains residual networks and augmenting paths, proves the theorem, and applies it to the Ford–Fulkerson algorithm, Edmonds–Karp, and matching problems.

## 1. Flow networks and capacities

A **flow network** is a directed graph:

\[
G=(V,E)
\]

together with:

- A source vertex \(s\in V\), where flow originates.
- A sink vertex \(t\in V\), where flow terminates, with \(s\ne t\).
- A capacity function \(c:E\rightarrow\mathbb{R}_{\geq0}\), assigning a finite, non-negative capacity to each arc.

The capacity \(c(u,v)\) is the maximum amount that can be transmitted across arc \(u\rightarrow v\). The unit can be liters per second, data packets per second, tons per day, or another resource unit.

A flow network is usually assumed to have finitely many vertices and arcs. If multiple separate arcs connect the same pair of vertices, they must be kept as separate arcs or have their capacities combined in a way appropriate to the model.

### Example: shipping network

A warehouse \(s\) ships goods to a destination \(t\) through two transfer stations \(a,b\):

```mermaid
flowchart LR
    S["Nguồn s"] -->|"3"| A["Trạm a"]
    S -->|"2"| B["Trạm b"]
    A -->|"1"| B
    A -->|"2"| T["Đích t"]
    B -->|"3"| T
```

The numbers on the arcs are capacities. For example, arc \(s\rightarrow a\) transmits at most 3 units; arc \(b\rightarrow t\) transmits at most 3 units.

## 2. Feasible flows

A **flow** is a function \(f:E\rightarrow\mathbb{R}_{\geq0}\), where \(f(u,v)\) is the actual amount passing through arc \(u\rightarrow v\).

A flow must satisfy two groups of constraints.

### Capacity constraints

For every arc:

\[
\boxed{0\leq f(u,v)\leq c(u,v)}.
\]

Flow is non-negative and does not exceed the capacity of the arc.

### Flow conservation

For every intermediate vertex \(v\ne s,t\):

\[
\boxed{
\sum_{u:(u,v)\in E}f(u,v)
=
\sum_{w:(v,w)\in E}f(v,w)
}.
\]

Total incoming flow equals total outgoing flow. Intermediate nodes neither create nor destroy flow.

The source \(s\) can emit more flow than enters it; the sink \(t\) can receive more flow than leaves it. We typically do not allow flow to enter the source or leave the sink in standard models; if the network has such arcs, they do not increase the flow value and can be handled separately.

## 3. Value of a flow

The **flow value**, denoted \(|f|\), is the net flow leaving the source:

\[
\boxed{
|f|=
\sum_{v:(s,v)\in E}f(s,v)
-
\sum_{u:(u,s)\in E}f(u,s)
}.
\]

By flow conservation, this value also equals the net flow entering the sink:

\[
|f|=
\sum_{u:(u,t)\in E}f(u,t)
-
\sum_{v:(t,v)\in E}f(t,v).
\]

In a standard network with no arcs entering the source or leaving the sink, the second terms equal 0. Then the flow value is simply the sum of flows on arcs leaving the source, and also equals the sum of flows entering the sink.

The **maximum flow** problem asks for a feasible flow of maximum value.

## 4. Source–sink cuts

An **s–t cut** is a partition of the vertex set into two disjoint sets \(S,T\) such that:

\[
S\cup T=V,\qquad S\cap T=\varnothing,
\]

and:

\[
s\in S,\qquad t\in T.
\]

Arcs going from \(S\) to \(T\) are those cut in the forward direction out of the source side. The **cut capacity** is the sum of capacities of these arcs:

\[
\boxed{
c(S,T)=
\sum_{\substack{u\in S,\ v\in T\\(u,v)\in E}}
c(u,v)
}.
\]

Only arcs directed from \(S\) to \(T\) are counted. Arcs going from \(T\) to \(S\) are not added to the cut capacity under this definition.

### Example

In the network from section 1, choose:

\[
S=\{s,a,b\},\qquad T=\{t\}.
\]

The arcs from \(S\) to \(T\) are \(a\rightarrow t\) with capacity 2 and \(b\rightarrow t\) with capacity 3. Therefore:

\[
c(S,T)=2+3=5.
\]

A cut with small capacity limits the amount of flow that can travel from source to sink.

## 5. Every flow is bounded by every cut

For a feasible flow \(f\) and a cut \((S,T)\), we have:

\[
\boxed{|f|\leq c(S,T)}.
\]

This is the **flow–cut inequality**, sometimes called weak duality between flow and cut.

### Explanation

Sum the flow conservation equations of all vertices in \(S\), except the source. Internal flows between two vertices both in \(S\) cancel out in the incoming and outgoing directions. What remains is:

\[
|f|=
\sum_{\substack{u\in S,v\in T}}f(u,v)
-
\sum_{\substack{u\in T,v\in S}}f(u,v).
\]

Because flows are non-negative:

\[
|f|
\leq
\sum_{\substack{u\in S,v\in T}}f(u,v).
\]

And because each arc does not exceed its capacity:

\[
\sum_{\substack{u\in S,v\in T}}f(u,v)
\leq
\sum_{\substack{u\in S,v\in T}}c(u,v)
=c(S,T).
\]

Therefore:

\[
|f|\leq c(S,T).
\]

Corollary: the value of any feasible flow cannot exceed the capacity of any source–sink cut. In particular:

\[
\text{maximum flow value}
\leq
\text{minimum cut capacity}.
\]

The max-flow min-cut theorem tells us the two sides are in fact equal.

## 6. Residual networks and flow adjustment capability

To increase the flow value, we need to know how much more can be sent across each arc and whether part of the sent flow can be undone. We use a **residual network**.

For an original arc \(u\rightarrow v\), the forward residual capacity is:

\[
\boxed{c_f(u,v)=c(u,v)-f(u,v)}.
\]

If unused capacity remains, we can send additional flow in the direction \(u\rightarrow v\).

The residual network also has a reverse arc \(v\rightarrow u\) with residual capacity:

\[
\boxed{c_f(v,u)=f(u,v)}.
\]

The reverse arc represents the ability to reduce flow already sent on the original arc \(u\rightarrow v\). It allows the algorithm to adjust previous decisions to find a better flow distribution.

One must distinguish a residual reverse arc from an actual original arc in the opposite direction. If the initial network has both \(u\rightarrow v\) and \(v\rightarrow u\), residual information must be stored separately for each original arc or a residual edge structure with a reverse-edge index must be used so the two meanings are not mixed up.

A residual arc exists only when its residual capacity is positive.

## 7. Augmenting paths and bottlenecks

An **augmenting path** is a path from \(s\) to \(t\) in the residual network that uses only arcs with positive residual capacity.

For an augmenting path \(P\), the additional amount that can be pushed is limited by the smallest residual capacity along the path. This value is called the **bottleneck capacity**:

\[
\boxed{
\Delta=\min_{e\in P}c_f(e)
}.
\]

We increase flow by \(\Delta\) on forward residual arcs and decrease flow accordingly on reverse residual arcs. After updating, capacity constraints and flow conservation remain preserved.

### Example

Suppose an augmenting path:

\[
s\rightarrow a\rightarrow b\rightarrow t
\]

has residual capacities 3, 1, and 4 respectively. The bottleneck is:

\[
\Delta=\min(3,1,4)=1.
\]

We can increase by at most 1 unit along this entire path, because arc \(a\rightarrow b\) is the limit.

## 8. The Ford–Fulkerson algorithm

The **Ford–Fulkerson** algorithm repeatedly finds augmenting paths in the residual network:

1. Initialize flow to 0 on all arcs.
2. Construct the residual network corresponding to the current flow.
3. Find an augmenting path from \(s\) to \(t\).
4. Compute the bottleneck \(\Delta\).
5. Update the flow along that path.
6. Repeat until no augmenting path remains.

When no augmenting path remains, the current flow is maximum. This conclusion is explained by the theorem in the next section.

Ford–Fulkerson is an algorithmic framework; the method for finding augmenting paths can vary. If paths are chosen arbitrarily, the running time can depend heavily on the order of selection.

### Integer capacities

If all capacities are integers, starting from zero flow and augmenting each time by an integer bottleneck keeps all flows integral after every iteration. Each augmentation increases the flow value by at least 1.

If the maximum flow value is \(F\), the algorithm performs at most \(F\) augmentations. With a method finding a path in \(O(|E|)\), we get a time bound of \(O(|E|F)\). This is a pseudo-polynomial bound: \(F\) can be very large compared to the number of bits needed to encode capacities.

With arbitrary real capacities, certain choices of augmenting paths can cause Ford–Fulkerson not to terminate in some cases. Using BFS as in Edmonds–Karp guarantees polynomial time.

## 9. Edmonds–Karp: choosing shortest augmenting paths

**Edmonds–Karp** is a variant of Ford–Fulkerson that always finds an augmenting path with the fewest arcs in the residual network using BFS.

Because BFS chooses shortest paths by edge count, the number of times an arc can become a bottleneck is bounded. Standard analysis gives running time:

\[
\boxed{O(|V||E|^2)}.
\]

This complexity does not depend on the numerical values of capacities, so it is polynomial time in the size of the graph.

For sparse networks, an adjacency list and a residual edge structure allow efficient storage. A residual edge typically stores:

- Destination vertex.
- Current residual capacity.
- Index of the reverse edge in the destination vertex's list.

This structure supports updating forward and reverse capacities in constant time per edge on the augmenting path.

## 10. Proof of the max-flow min-cut theorem

**Theorem:** In a finite flow network with finite, non-negative capacities on arcs, the value of the maximum flow equals the capacity of the minimum source–sink cut:

\[
\boxed{
\max_f |f|=\min_{(S,T)}c(S,T)
}.
\]

### First direction

By the flow–cut inequality, for every feasible flow \(f\) and every cut \((S,T)\):

\[
|f|\leq c(S,T).
\]

Therefore, the maximum flow value cannot exceed the minimum cut capacity.

### Other direction

Consider a maximum flow \(f\). Once the flow is maximum, there is no augmenting path from \(s\) to \(t\) in the residual network; if one existed, we could increase the flow along that path, contradicting maximality.

Let \(S\) be the set of all vertices reachable from \(s\) via residual arcs of positive capacity. Set:

\[
T=V\setminus S.
\]

We have \(s\in S\). Since no augmenting path reaches \(t\), \(t\notin S\). Thus \((S,T)\) is an s–t cut.

Consider original arcs going from \(S\) to \(T\). If such an arc were unsaturated, it would have positive residual capacity and allow moving from a vertex in \(S\) to a vertex in \(T\), contradicting the definition of \(S\). Hence every arc from \(S\) to \(T\) is saturated:

\[
f(u,v)=c(u,v).
\]

Consider original arcs going from \(T\) to \(S\). If such an arc carried positive flow, its reverse residual arc would go from \(S\) to \(T\) with positive capacity. This also contradicts the definition of \(S\). Hence:

\[
f(u,v)=0
\quad\text{for all arcs }u\in T,v\in S.
\]

Using the net flow formula across a cut:

\[
\begin{aligned}
|f|
&=\sum_{\substack{u\in S,v\in T}}f(u,v)
-\sum_{\substack{u\in T,v\in S}}f(u,v)\\
&=\sum_{\substack{u\in S,v\in T}}c(u,v)\\
&=c(S,T).
\end{aligned}
\]

We have found a cut whose capacity equals the maximum flow value. Combining with the inequality from the first direction yields:

\[
\max_f |f|=\min_{(S,T)}c(S,T).
\]

The theorem is proved.

## 11. Complete example: maximum flow equals 5

Consider the network from section 1:

- \(s\rightarrow a\): capacity 3.
- \(s\rightarrow b\): capacity 2.
- \(a\rightarrow b\): capacity 1.
- \(a\rightarrow t\): capacity 2.
- \(b\rightarrow t\): capacity 3.

We can send flow along three paths:

| Augmenting path | Amount sent |
|---|---:|
| \(s\rightarrow a\rightarrow t\) | 2 |
| \(s\rightarrow b\rightarrow t\) | 2 |
| \(s\rightarrow a\rightarrow b\rightarrow t\) | 1 |
| **Total** | **5** |

Final flow on each arc:

| Arc | Capacity | Flow |
|---|---:|---:|
| \(s\rightarrow a\) | 3 | 3 |
| \(s\rightarrow b\) | 2 | 2 |
| \(a\rightarrow b\) | 1 | 1 |
| \(a\rightarrow t\) | 2 | 2 |
| \(b\rightarrow t\) | 3 | 3 |

Every arc satisfies the capacity constraint. At a, inflow is 3 and outflow is \(2+1=3\). At b, inflow is \(2+1=3\), equaling outflow of 3. Thus, this is a feasible flow of value 5.

Choose the cut:

\[
S=\{s,a,b\},\qquad T=\{t\}.
\]

Cut capacity:

\[
c(S,T)=c(a,t)+c(b,t)=2+3=5.
\]

We have a feasible flow of value 5 and a cut of capacity 5. By the flow–cut inequality, no flow can exceed 5. Therefore, the flow under consideration is maximum and the cut under consideration is minimum.

## 12. Finding a minimum cut from the residual network

After a maximum flow algorithm terminates, a minimum cut can be found using BFS or DFS on the residual network:

1. Start from the source \(s\).
2. Traverse only residual arcs with positive capacity.
3. Let \(S\) be the set of visited vertices.
4. Set \(T=V\setminus S\).
5. Take the original arcs from \(S\) to \(T\); they form a minimum cut.

All arcs from \(S\) to \(T\) are saturated. There is no positive flow going from \(T\) to \(S\). Therefore, the cut capacity equals the maximum flow value.

This method not only returns a maximum flow number but also provides a certificate of optimality in the form of a cut.

## 13. Edmonds–Karp implementation in Python

The implementation below uses an adjacency list with residual edges having a reverse-edge index. Each original edge has its own reverse residual edge, so updating flow does not mix up parallel arcs or original opposite arcs.

```python
from collections import deque


def add_edge(graph, u, v, capacity):
    if capacity < 0:
        raise ValueError("Capacity must be non-negative")

    forward = [v, capacity, len(graph[v])]
    reverse = [u, 0, len(graph[u])]

    graph[u].append(forward)
    graph[v].append(reverse)


def edmonds_karp(graph, source, sink):
    max_flow = 0
    n = len(graph)

    while True:
        parent = [None] * n
        parent[source] = (-1, -1)
        queue = deque([source])

        while queue and parent[sink] is None:
            u = queue.popleft()

            for edge_index, edge in enumerate(graph[u]):
                v, residual_capacity, reverse_index = edge

                if residual_capacity > 0 and parent[v] is None:
                    parent[v] = (u, edge_index)
                    queue.append(v)

                    if v == sink:
                        break

        if parent[sink] is None:
            break

        bottleneck = float("inf")
        v = sink

        while v != source:
            u, edge_index = parent[v]
            bottleneck = min(
                bottleneck,
                graph[u][edge_index][1]
            )
            v = u

        v = sink

        while v != source:
            u, edge_index = parent[v]
            edge = graph[u][edge_index]
            reverse_index = edge[2]

            edge[1] -= bottleneck
            graph[v][reverse_index][1] += bottleneck
            v = u

        max_flow += bottleneck

    return max_flow


# Dinh danh bang chi so: s=0, a=1, b=2, t=3
graph = [[] for _ in range(4)]

add_edge(graph, 0, 1, 3)
add_edge(graph, 0, 2, 2)
add_edge(graph, 1, 2, 1)
add_edge(graph, 1, 3, 2)
add_edge(graph, 2, 3, 3)

print(edmonds_karp(graph, 0, 3))  # 5
```

The function mutates residual capacities directly in the `graph` structure. If you need to run again on the same original network, rebuild the network or create a deep copy of the residual edge structure before calling the function.

The implementation illustrates computing the maximum flow value. To recover the flow on each original arc, one can store a reference or index of the forward edge and deduce the current flow from the residual capacity of the corresponding reverse edge.

## 14. Application: bipartite matching

A **bipartite graph** has its vertex set partitioned into two groups \(L\) and \(R\), in which every edge connects a vertex in \(L\) with a vertex in \(R\).

The maximum bipartite matching problem finds the largest number of pairs such that each vertex appears in at most one pair.

We convert the problem into a flow network:

- Add source \(s\), connected to each vertex \(u\in L\) by an arc of capacity 1.
- For each compatible edge \(u\in L,v\in R\), add arc \(u\rightarrow v\) of capacity 1.
- Connect each vertex \(v\in R\) to sink \(t\) by an arc of capacity 1.

Each unit of flow along a path \(s\rightarrow u\rightarrow v\rightarrow t\) represents a matched pair. Capacity 1 guarantees each person or resource is matched at most once.

Since capacities are integers, an integer maximum flow exists; each arc between the two sides has flow 0 or 1. Therefore, the maximum flow value equals the size of a maximum matching.

Applications:

- Matching students to thesis topics or internship positions.
- Matching employees to suitable shifts.
- Matching jobs to machines capable of executing them.
- Matching users to limited resources.

## 15. Application: edge-disjoint paths and Menger's theorem

If we set capacity 1 on every arc, an integer flow can be decomposed into unit paths from source to sink along with some cycles. Discarding the cycles, the flow value tells how many paths can be chosen without sharing any arc.

The max-flow min-cut theorem then leads to an important result: the maximum number of edge-disjoint directed paths from \(s\) to \(t\) equals the minimum number of arcs that must be removed to block all paths from \(s\) to \(t\), with appropriate notions of edge-disjointness and cuts.

This is a form of **Menger's theorem**. The result helps evaluate network redundancy: if many connections must be removed to make the network lose the ability to go from source to sink, the network has higher fault tolerance by that criterion.

## 16. Modeling real-world problems as flow networks

When converting a problem into a flow network, clearly identify:

1. **Source:** where the resource or data originates.
2. **Sink:** where the resource needs to arrive.
3. **Intermediate nodes:** transfer stations, processing stages, people, or intermediate states.
4. **Arcs:** a transmission step or directed relation.
5. **Capacities:** maximum limit on each step.
6. **Conservation:** intermediate nodes do not create or destroy resources.
7. **Objective:** maximize the amount transferred from source to sink.

Not every distribution problem fits directly into a simple flow network. If a node has a limit on total throughput across all incoming or outgoing arcs, the node limit must be represented by splitting the node into two vertices and connecting them with a capacity-limited arc. If there is a cost per unit of flow, the problem may require a minimum-cost flow model.

## 17. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Letting flow exceed arc capacity | Every arc must satisfy \(0\leq f(e)\leq c(e)\). |
| Not conserving flow at intermediate nodes | Total inflow must equal total outflow at every node other than source and sink. |
| Adding arcs from \(T\) to \(S\) into cut capacity | Cut capacity sums only original arcs directed from \(S\) to \(T\). |
| Thinking reverse residual arcs are existing connections in the original network | Reverse residual arcs represent the ability to cancel already-sent flow. |
| Not updating reverse residual capacity | Update both directions so the algorithm can adjust earlier flow. |
| Using a path without positive residual capacity | An augmenting path consists only of residual arcs with positive capacity. |
| Choosing an augmentation larger than the bottleneck | The maximum increase is the smallest residual capacity along the path. |
| Concluding optimality just because a large flow was found | No remaining augmenting path or a cut of equal capacity is needed to prove optimality. |
| Assuming Ford–Fulkerson always runs in polynomial time | With arbitrary path selection, running time can depend on capacity values; Edmonds–Karp has bound \(O(VE^2)\). |
| Confusing maximum flow with shortest path | Maximum flow maximizes total throughput; shortest path minimizes cost or length of a single route. |
| Confusing maximum matching with maximum/minimum weight matching | Basic flow networks solve maximum cardinality matching; weight optimization requires min-cost flow or other algorithms. |

## 18. Self-check

**Question 1.** What components make up a flow network?

**Hint:** A directed graph, source, sink, and a non-negative capacity function on arcs.

**Question 2.** What conditions must a feasible flow satisfy?

**Hint:** Not exceeding capacities and conserving flow at every intermediate vertex.

**Question 3.** From which arcs is the capacity of a cut \((S,T)\) computed?

**Hint:** Only original arcs directed from \(S\) to \(T\).

**Question 4.** What is the meaning of a reverse residual arc?

**Hint:** It allows reducing the amount of flow already sent on the original arc in the opposite direction.

**Question 5.** What is the bottleneck of an augmenting path?

**Hint:** The smallest residual capacity among the arcs on that path.

**Question 6.** State the max-flow min-cut theorem.

**Hint:** The maximum flow value equals the capacity of a minimum s–t cut.

**Question 7.** Why does having no remaining augmenting paths prove the current flow is maximum?

**Hint:** The set of vertices still reachable from the source in the residual network forms a cut whose capacity equals the current flow value.

**Question 8.** Why can the bipartite matching problem be converted into a flow problem?

**Hint:** Each unit path from source through a left vertex, a right vertex, and then to sink represents one matched pair; capacity 1 restricts each vertex to being matched at most once.

## 19. Connections to subsequent topics

The max-flow min-cut theorem links a flow optimization problem with a structural certificate of the network's limits. Feasible flows describe how resources are distributed; cuts describe bottlenecks bounding every plan; residual networks enable algorithms to find and adjust flow until optimality is reached.

In computer science, the theorem forms the foundation for bipartite matching, network reliability analysis, routing, and resource allocation problems. When solving a problem, identify source, sink, arcs, capacities, and conservation conditions first; then use augmenting paths to find a solution and cuts to prove optimality.