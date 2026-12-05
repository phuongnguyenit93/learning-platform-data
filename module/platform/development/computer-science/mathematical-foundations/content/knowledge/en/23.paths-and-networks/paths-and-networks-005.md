# Directed acyclic graphs and topological ordering

In many systems, a task can only be executed after the tasks it depends on have completed. For example, a software build task must wait for required libraries, a course may require completing prerequisites, or a data processing step must wait for input data. Such before–after constraints can be modeled using a **directed acyclic graph**.

A topological ordering of a graph is an arrangement of the vertices such that every arc goes from an earlier vertex to a later vertex. It turns dependency relations into a valid execution schedule. If the graph has a directed cycle, no ordering exists that satisfies all constraints.

## 1. Directed graphs and cycles

A directed graph is denoted \(G=(V,E)\), where:

- \(V\) is the set of vertices, each representing an object or a task.
- \(E\subseteq V\times V\) is the set of directed arcs. An arc \((u,v)\), written \(u\to v\), denotes a relation from \(u\) to \(v\).

A **directed path** is a sequence of vertices in which each consecutive pair of vertices is connected by an arc in the forward direction. A **directed cycle** is a directed path that starts and ends at the same vertex, with at least one arc.

For example, the arcs:

\[
A\to B,\quad B\to C,\quad C\to A
\]

form a directed cycle. If the arc relation means "must be done before", these three conditions require A before B, B before C, and C before A. No linear ordering can satisfy all three.

A directed graph containing no directed cycles is called a **DAG** (*Directed Acyclic Graph*). A DAG can have many vertices and many branches, yet there is no way to follow the direction of arcs and return to the starting vertex.

Note that a DAG can still contain multiple different paths between two vertices. What is forbidden is a directed cycle, not every form of repeated paths or multiple connections.

## 2. What is a topological ordering?

Given a DAG \(G=(V,E)\) with \(n\) vertices. A **topological ordering** is a sequence:

\[
v_1,v_2,\ldots,v_n
\]

containing each vertex exactly once and satisfying:

\[
\boxed{
(u,v)\in E
\Longrightarrow
\operatorname{pos}(u)<\operatorname{pos}(v)
}
\]

Where \(\operatorname{pos}(v)\) is the position of vertex \(v\) in the sequence. In other words, if there is an arc \(u\to v\), then \(u\) must appear before \(v\).

### Example

Consider a graph with vertices \(A,B,C,D,E\) and arcs:

\[
A\to C,\quad B\to C,\quad B\to D,\quad
C\to E,\quad D\to E.
\]

The dependency structure can be represented as follows:

~~~text
  A       B
   \     / \
    v   v   v
      C     D
       \   /
         v
         E
~~~

One valid topological ordering is:

\[
A,B,C,D,E.
\]

Another ordering is also valid:

\[
B,A,D,C,E.
\]

Both place A and B before C, B before D, and both C and D before E. Swapping the positions of two independent tasks does not violate any constraint.

A topological ordering is not necessarily unique. A DAG may have a unique ordering or many different orderings, depending on the structure of the dependency relations.

## 3. Connection to partial order relations

In a DAG, we can define the relation \(u\prec v\) if there exists a directed path from \(u\) to \(v\). This relation is:

- **Irreflexive:** there is no directed path of positive length from a vertex to itself, because that would form a cycle.
- **Transitive:** if there is a path from \(u\) to \(v\), and from \(v\) to \(w\), concatenating the two paths yields a path from \(u\) to \(w\).

Therefore, the reachability relation of a DAG is a **strict partial order**. Two vertices can be incomparable if there is no path in either direction between them. For example, two independent tasks can be executed in either order.

A topological ordering arranges all vertices into a linear sequence while preserving all before–after relations. In the language of order theory, it is a **linear extension** of the partial order.

A topological ordering only needs to preserve relations induced by paths. If there is a path \(A\to B\to C\), then A must precede C even when there is no direct arc \(A\to C\).

## 4. Why does every DAG have a topological ordering?

An important property is:

\[
\boxed{
G\text{ has a topological ordering}
\iff
G\text{ has no directed cycle}
}
\]

We prove both directions.

### If it has a topological ordering, it has no cycle

Suppose a topological ordering exists. For every arc \(u\to v\), the position of \(u\) is smaller than the position of \(v\).

If there were a cycle:

\[
v_1\to v_2\to\cdots\to v_k\to v_1,
\]

then the topological ordering would have to satisfy:

\[
\operatorname{pos}(v_1)
<
\operatorname{pos}(v_2)
<\cdots<
\operatorname{pos}(v_k)
<
\operatorname{pos}(v_1).
\]

This requires an integer to be strictly smaller than itself, a contradiction. Therefore the graph cannot contain a cycle.

### If it has no cycle, it has a topological ordering

First, we prove that a non-empty finite DAG always has at least one vertex with in-degree 0, called a **source vertex**.

Suppose for contradiction that every vertex has at least one incoming arc. Starting from an arbitrary vertex, repeatedly pick a vertex immediately preceding it along an arc. Because the graph is finite, this process must eventually revisit a vertex that has already appeared. The repeated segment forms a directed cycle, contradicting the DAG assumption.

Thus a source vertex always exists. Place that vertex first in the ordering, remove it along with its outgoing arcs, and consider the remaining graph. The remaining graph still has no cycle, so if non-empty, it also has a source vertex. Repeating until no vertices remain produces a topological ordering.

This argument both proves existence and forms the basis of Kahn's algorithm.

## 5. Kahn's algorithm: successively removing source vertices

Kahn's algorithm builds a topological ordering by repeatedly choosing a vertex with in-degree 0.

The **in-degree** of vertex \(v\), denoted \(\deg^-(v)\), is the number of arcs entering \(v\). When removing a source vertex, we also remove its outgoing arcs. Hence the in-degrees of downstream neighbors may decrease.

### Execution steps

1. Compute the initial in-degree of every vertex.
2. Put all vertices with in-degree 0 into a queue.
3. Pop a vertex \(u\) from the queue and append \(u\) to the result.
4. For each arc \(u\to v\), decrease the remaining in-degree of \(v\) by 1. If \(v\)'s in-degree becomes 0, push \(v\) into the queue.
5. Continue until the queue is empty.
6. If the result contains all \(n\) vertices, it is a topological ordering. If vertices remain unpopped, the graph contains a directed cycle.

### Python code

~~~python
from collections import deque


def topological_sort(vertices, edges):
    adjacency = {vertex: [] for vertex in vertices}
    indegree = {vertex: 0 for vertex in vertices}

    for source, target in edges:
        adjacency[source].append(target)
        indegree[target] += 1

    queue = deque(
        vertex for vertex in vertices if indegree[vertex] == 0
    )
    order = []

    while queue:
        vertex = queue.popleft()
        order.append(vertex)

        for neighbor in adjacency[vertex]:
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                queue.append(neighbor)

    if len(order) != len(vertices):
        return None  # The graph contains a directed cycle.

    return order


vertices = ["A", "B", "C", "D", "E"]
edges = [
    ("A", "C"),
    ("B", "C"),
    ("B", "D"),
    ("C", "E"),
    ("D", "E"),
]

print(topological_sort(vertices, edges))
~~~

The output may be ['A', 'B', 'C', 'D', 'E'] or another valid topological ordering, depending on the order vertices are inserted into the queue.

### Why is the algorithm correct?

When a vertex \(u\) is popped from the queue, its remaining in-degree is 0. This means every vertex with an arc into \(u\) has already been processed. Therefore, placing \(u\) next in the result does not violate any arc entering \(u\).

Each arc leaving \(u\) points to an unprocessed vertex, because that arc is still contributing to the remaining in-degree of the target vertex. When removing this arc, we decrement the target's in-degree. A vertex is pushed into the queue only when all its predecessors have been processed. Hence every arc always goes from an earlier position to a later position.

If the queue becomes empty while unprocessed vertices remain, each remaining vertex has remaining in-degree at least 1. By the finiteness argument in the existence proof, the remaining subgraph contains a cycle. Thus the condition *len(order) != len(vertices)* detects cycles.

### Complexity

With an adjacency list:

- Computing in-degrees takes \(O(V+E)\) time.
- Each vertex is pushed into and popped from the queue at most once.
- Each arc is traversed and updated exactly once.

The total time is:

\[
\boxed{O(V+E)}
\]

Space for storing the adjacency list, in-degrees, queue, and result is \(O(V+E)\).

## 6. DFS algorithm: sorting by finish time

Another way to produce a topological ordering is using depth-first search (DFS). When DFS finishes processing a vertex, we append that vertex to a list. After traversing the entire graph, reversing the finish-time list yields a topological ordering.

In DFS, three states can be distinguished:

- **Unvisited:** the vertex has not been discovered yet.
- **Visiting:** the vertex is currently on the recursion stack.
- **Finished:** all outgoing neighbors along arcs have finished being explored.

If during traversal an arc is encountered from the current vertex to a vertex currently being visited, that arc is a back edge to an ancestor on the DFS stack. It proves there is a directed cycle.

### Python code

~~~python
def topological_sort_dfs(vertices, edges):
    adjacency = {vertex: [] for vertex in vertices}
    for source, target in edges:
        adjacency[source].append(target)

    # 0 = unvisited, 1 = visiting, 2 = finished
    state = {vertex: 0 for vertex in vertices}
    finished = []

    def dfs(vertex):
        state[vertex] = 1

        for neighbor in adjacency[vertex]:
            if state[neighbor] == 1:
                return False
            if state[neighbor] == 0 and not dfs(neighbor):
                return False

        state[vertex] = 2
        finished.append(vertex)
        return True

    for vertex in vertices:
        if state[vertex] == 0 and not dfs(vertex):
            return None

    finished.reverse()
    return finished
~~~

If the graph has no cycle, the reversed finish order is a topological ordering. If an arc to a visiting vertex is detected, the function returns None to report that the graph contains a cycle.

### Why does reversing finish times give the correct result?

Consider an arc \(u\to v\) in a DAG:

- If DFS has not visited \(v\) when examining this arc, DFS will move from \(u\) to \(v\). Vertex \(v\) finishes before \(u\), so \(v\) appears before \(u\) in the finished list.
- If \(v\) has already finished, it already precedes \(u\) in the finished list.
- The case where \(v\) is currently visiting creates a cycle, which cannot happen in a DAG.

Therefore for every arc \(u\to v\), \(v\) finishes before \(u\). Reversing the finished list places \(u\) before \(v\), matching the requirement of a topological ordering.

The DFS algorithm also has \(O(V+E)\) time and \(O(V+E)\) space when storing the adjacency list along with states and the stack. For very deep graphs, iterative DFS should be used or attention paid to the environment's recursion limit.

## 7. How many topological orderings can a DAG have?

A topological ordering is not necessarily unique. If at some step of Kahn's algorithm there is more than one source vertex, any of them can be chosen. Different choices can lead to different valid orderings.

For example, with two vertices A and B having no arc between them, both:

\[
A,B
\qquad\text{and}\qquad
B,A
\]

are topological orderings.

Conversely, a DAG has a unique topological ordering if and only if during Kahn's process, at every step before termination there is exactly one vertex with remaining in-degree 0. If at some step there are two source vertices, either can be chosen first, producing at least two valid orderings.

An equivalent check once a topological ordering \(v_1,\ldots,v_n\) is obtained is to see whether there is an arc \(v_i\to v_{i+1}\) for every \(i=1,\ldots,n-1\). If all these consecutive arcs exist, the ordering is unique. If a consecutive arc is missing, the two corresponding vertices can be swapped while preserving all constraints, so the ordering is not unique.

If a deterministic ordering is desired, such as prioritizing task names in lexicographical order, a priority queue can be used instead of an ordinary queue. Then each vertex extraction costs \(O(\log V)\), and total time is \(O((V+E)\log V)\). The priority rule produces one deterministic ordering among the possible topological orderings.

## 8. Finding the longest path in a DAG

On general graphs, finding the longest simple path is very hard. For a DAG, it can be solved by dynamic programming along topological order because every predecessor of a vertex is processed before that vertex.

Suppose each arc \(u\to v\) has weight \(w(u,v)\). Let \(d(v)\) be the maximum weight of a path from a source vertex to \(v\). Initialize \(d(v)=-\infty\) for all vertices, then set:

\[
d(v)=0\quad\text{for every source vertex}.
\]

In topological order, for each arc \(u\to v\), update:

\[
\boxed{
d(v)=\max\left(d(v),d(u)+w(u,v)\right)
}.
\]

If the path needs to be reconstructed, store the predecessor vertex whenever \(d(v)\) is improved. After finishing the traversal, the maximum value among the \(d(v)\) is the weight of the longest path starting from a source. With task processing durations, this model is used to find the *critical path* in a project with dependent tasks.

If the graph is unweighted, weight 1 can be assigned to each arc to find the path with the most edges. For tasks with durations attached to vertices rather than arcs, the task duration can be placed in the corresponding update formula.

Since each vertex and each arc only need to be processed a constant number of times in topological order, this dynamic programming algorithm runs in \(O(V+E)\) time once a topological ordering is available.

## 9. Applications of DAGs and topological ordering

### Task scheduling

Each vertex is a task; an arc \(u\to v\) means \(u\) must be completed before starting \(v\). A topological ordering produces a valid execution sequence. Tasks without direct or indirect dependency relations can be considered for parallel execution if resources allow.

### Software builds

A software package depends on other libraries. If library A must be built before package B, we add an arc \(A\to B\). Build tools can use topological ordering to decide compilation or packaging order. If a dependency cycle appears, the system must resolve the circular dependency before it can build using this process.

### Course prerequisites

Each course is a vertex. An arc \(X\to Y\) indicates course X must be completed before course Y. Topological ordering provides a valid study plan. If there is a cycle, the prerequisite conditions are self-contradictory.

### Data processing

Steps in a pipeline may depend on outputs of earlier steps. A DAG represents the data flow; topological ordering determines the order to trigger steps once required inputs are ready.

## 10. Common mistakes and verification

- **Reversing arc direction:** if \(u\to v\) means u must come before v, the ordering must place u before v. Interpreting it backward produces an invalid schedule.
- **Assuming every DAG has only one ordering:** many DAGs have multiple topological orderings because independent vertices can be swapped.
- **Treating having an ordering as sufficient to prove no cycles without checking every arc:** one must verify every arc goes from a smaller position to a larger position.
- **Forgetting to update in-degree:** in Kahn's algorithm, each removed arc must decrease the target vertex's in-degree by one.
- **Processing only one connected component:** a graph can have multiple components. Kahn's must push all initial source vertices into the queue; DFS must start from every unvisited vertex.
- **Not detecting remaining subgraph:** if Kahn's finishes with fewer vertices popped than total vertices, the graph contains a cycle.
- **Confusing a walk with a topological ordering:** a topological ordering is a permutation of all vertices preserving every arc direction, not a path through the vertices.

When verifying a result, one can build a position table for each vertex and iterate over every arc \(u\to v\). The result is valid when:

\[
\operatorname{pos}(u)<\operatorname{pos}(v)
\quad\text{for all }(u,v)\in E.
\]

This check takes \(O(V+E)\) time once a mapping from vertex to position is available.

## 11. Self-check exercises

**Exercise 1.** A graph has arcs \(A\to C\), \(B\to C\), \(C\to D\). State a topological ordering.

**Answer:** \(A,B,C,D\) can be chosen. The ordering \(B,A,C,D\) is also valid.

**Exercise 2.** A graph has arcs \(A\to B\), \(B\to C\), \(C\to A\). Does the graph have a topological ordering? Explain.

**Answer:** No. The three arcs form a cycle A → B → C → A; an ordering would have to place A before B, B before C, and C before A, which is impossible.

**Exercise 3.** In Kahn's algorithm, if the queue is empty yet 2 vertices remain unprocessed, what can be concluded?

**Answer:** The graph has a directed cycle. The remaining vertices cannot be removed by the rule of picking a vertex with remaining in-degree 0.

**Exercise 4.** A graph has 6 vertices and 7 arcs, stored as an adjacency list. What is the time complexity of Kahn's algorithm?

**Answer:** \(O(V+E)=O(6+7)\), in general linear in the number of vertices plus the number of arcs.

**Exercise 5.** If at one step of Kahn's algorithm there are three source vertices, what does that indicate about the uniqueness of the topological ordering?

**Answer:** The topological ordering is not unique. Source vertices can be chosen in different orders while still satisfying all arcs.

**Exercise 6.** A project has tasks A, B, C, D with dependencies \(A\to C\), \(B\to C\), \(C\to D\). If the durations of the tasks are 2, 3, 4, and 1 day respectively, what is the total duration of the longest dependency path?

**Answer:** There are two main chains: A → C → D with total \(2+4+1=7\) days and B → C → D with total \(3+4+1=8\) days. The critical path is B → C → D, of length 8 days.

When modeling before–after relations, clearly specify the direction of each arc, check for cycles, and construct a topological ordering. This approach enables valid scheduling, detects conflicting dependencies, and serves as the foundation for dynamic programming algorithms on DAGs.
