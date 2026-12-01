# Paths, Cycles, and Loop-Prevention Requirements in the Graph Model

A *graph database* organizes data into **vertices/nodes** and **edges/relationships**. The strength of this model lies in moving from one node to related nodes: finding mutual friends, tracing dependencies, checking shipping routes, recommending products, or detecting suspicious transactions. Stepping across edges like this is called **graph traversal**.

A fundamental problem arises as soon as data contains cyclic links: from A you can reach B, then C, and then **return to A**. If an algorithm does not remember what it has already processed or fails to impose proper bounds, it can loop forever, repeat the same nodes, emit duplicate results, or consume massive memory.

This lesson clarifies **paths**, **cycles**, and **loop-prevention** rules tailored to each query purpose, then applies them to BFS, DFS, and graph database queries. The focus is distinguishing **preventing an algorithm from looping infinitely** from **deliberately allowing revisits when the domain needs to find cycles or multiple paths**.

## 1. Sample graph used throughout the lesson

Suppose each node is a member and the `FOLLOWS` relationship is directed: `A → B` means A follows B. This is a **directed graph**; edge A → B does not automatically create edge B → A.

~~~mermaid
flowchart LR
  A((A)) --> B((B))
  A --> C((C))
  B --> C
  B --> D((D))
  C --> A
  C --> D
  D --> E((E))
  E --> C
  F((F))
~~~

This can be rewritten as an *adjacency list*:

~~~text
A: B, C
B: C, D
C: A, D
D: E
E: C
F: (no outgoing edges)
~~~

From this example, we can observe:

- A can reach E via `A → B → D → E` or `A → C → D → E`.
- `A → B → C → A` forms a **cycle**.
- `C → D → E → C` is another cycle.
- F cannot reach E by following arrow directions alone.
- A can traverse around a cycle back to A and then continue to E, if the path definition permits repeating nodes.

**Edge direction is part of the problem.** Changing `FOLLOWS` to a bidirectional relationship changes both the set of paths and cycle-detection rules. A directed relationship can still be queried in reverse, yet that is a query choice, not an already-existing reverse edge.

## 2. Terminology: walk, trail, path, and cycle

In textbooks, product documentation, and query languages, the word *path* is sometimes used broadly or narrowly. To avoid ambiguity, this lesson uses the following definitions for **directed graphs**:

| Term | Definition | Can repeat nodes? | Can repeat edges? |
| --- | --- | --- | --- |
| **Walk** | A contiguous sequence of nodes and edges, where each edge connects adjacent nodes in an allowed direction | Yes | Yes |
| **Trail** | A walk that does not reuse the same **edge** | Yes | No |
| **Simple path** | A walk that does not repeat any **node** | No | No |
| **Closed walk** | A walk whose start node equals its end node | Yes | Yes |
| **Simple cycle** | A closed walk with at least one edge, where no nodes repeat except the start node which is also the end node | Only start/end | No repeated edges in a standard simple cycle |

Some textbooks call every valid traversal sequence a *walk* and reserve *path* for the no-repeated-vertices case. Some graph query engines use *path* more broadly, meaning results contain traversed nodes/edges where **some nodes may repeat**. When moving from math to real queries, check the product's *path uniqueness* semantics.

### 2.1. Examples on graph A–F

| Traversal sequence | Notes |
| --- | --- |
| `A → B → D → E` | Simple path; 3 edges from A to E |
| `A → C → D → E` | Another simple path from A to E |
| `A → B → C → A` | Closed walk and simple cycle |
| `C → D → E → C` | Simple cycle |
| `A → B → C → A → B` | Valid walk, but edge A → B is reused, so neither a trail nor a simple path |
| `A → C → A → B → D → E` | Walk from A to E repeating node A; not a simple path |

**Path length** is normally measured by the **number of edges**, not the number of nodes. `A → B → D → E` has 4 nodes but length 3. A path from A to A crossing zero edges has length 0, usually regarded as a *trivial path*, **not a cycle**.

In directed graphs, a **self-loop** `A → A` creates a cycle of length 1. Two edges `A → B` and `B → A` create a directed cycle of length 2. In a simple undirected graph without parallel edges, a cycle typically has at least 3 edges.

### 2.2. Weighted paths

If each edge carries a weight, such as distance or cost:

~~~text
A --(1)--> B --(10)--> E
 \                         ^
  --(2)--> C --(2)--------/
~~~

The two concepts **fewest edges** and **minimum total weight** are no longer identical. Path A → B → E has 2 edges and cost 11; A → C → E also has 2 edges yet cost 4.

Thus you must ask explicitly: **"shortest path" by which criterion?**

- For **unweighted graphs**, or when every edge has equal cost, BFS finds a path with the **fewest edges**.
- For **non-negative weights**, Dijkstra can be considered.
- For **negative weights**, Dijkstra is no longer a general safe choice; other appropriate algorithms must be considered, and a negative-total-weight cycle can make the minimum-cost walk problem unbounded below if looping is permitted.

Loop-prevention rules must match the algorithm. You cannot take a simple `visited` set from unweighted BFS and apply it verbatim to every weighted path algorithm.

## 3. Why can cycles prevent traversal from terminating?

Consider the idea "from A, take all neighbors; for each neighbor, take all neighbors again":

~~~text
A
└── B
    └── C
        └── A
            └── B
                └── C
                    └── A
                        ...
~~~

Because the graph has edge `C → A`, expansion can keep cycling through the same three nodes forever. In a finite graph, the number of **nodes** is finite, yet the number of **walks** can be infinite if traversing cycles repeatedly is allowed.

An error-prone pseudocode snippet:

~~~text
function traverse(node):
    process(node)
    for neighbor in outgoing(node):
        traverse(neighbor)
~~~

Without a stopping condition and memory mechanism, the function can recurse until stack overflow. An iterative queue-based version can likewise keep pushing A, B, and C endlessly. Beyond infinite loops, high-branching graphs also cause **path-count explosion** even when a depth limit is set.

In applications, consequences can include:

- Traversal APIs running too long or timing out.
- The same user/device appearing repeatedly in results.
- Sharp spikes in CPU, memory, and database reads.
- Traversing unauthorized relationships if scope constraints are missing.
- One request starving many other requests when shared resources are exhausted.

**Loop prevention** therefore involves two decisions: **which element must be treated as visited?** and **within what scope does visited state remain valid?**

## 4. Four query types requiring different loop-prevention rules

| Requirement | What loop prevention is needed? | Example |
| --- | --- | --- |
| **Find all reachable nodes** (*reachability*) | Do not re-expand the same node within one traversal | "Who can be reached from A?" |
| **Find fewest-edge path** in an unweighted graph | BFS marks nodes when enqueuing; stores parent pointers to reconstruct a path | "What is the minimum number of steps from A to E?" |
| **Enumerate simple paths** | Prevent repeating nodes **on the current path**, while allowing rediscovery via other branches | "What are the simple paths from A to E?" |
| **Detect cycles** | Allow recognizing return to a node currently on the active traversal path, or matching start/end per cycle semantics | "Is there a dependency cycle?" |

One global `visited` rule does not fit every row in the table:

- For **reachability**, skipping already-visited nodes is right: the goal only needs each node once.
- For **enumeration**, skipping a node visited on *any branch* can hide other valid paths.
- For **cycle detection**, merely knowing a node was "visited" is insufficient to conclude a directed cycle exists. You must know whether that node is currently on the **active recursion stack**.

This distinction is at the heart of traversal design.

## 5. BFS: finding fewest-edge paths and preventing node revisits

**Breadth-First Search (BFS)** explores layer by layer of distance: from the start node, it visits immediate neighbors, then nodes two edges away, three edges away, and so on.

On graph A–F:

~~~text
Start at A:
Layer 0: A
Layer 1: B, C
Layer 2: D        (A seen again from C, so skipped)
Layer 3: E
~~~

One fewest-edge path from A to E is `A → B → D → E`. Path `A → C → D → E` also has length 3; BFS with a single `parent` map usually returns **one** of the shortest paths, depending on neighbor order.

### 5.1. Why mark visited when enqueuing?

Suppose both B and C point to D. If you mark D **only when dequeuing D**, B can enqueue D, and then C can enqueue D again before D is processed. As a result, the queue contains the same node multiple times.

Standard practice for reachability / unweighted shortest path BFS is:

~~~text
visited.add(start)
queue.push(start)

while queue not empty:
    u = queue.popFront()
    for each v in outgoing(u):
        if v not in visited:
            visited.add(v)       <-- mark IMMEDIATELY on enqueue
            parent[v] = u
            queue.pushBack(v)
~~~

This ensures each node is added to the queue at most once per traversal. `parent` records the first discovery route to each node; in unweighted BFS, that is a minimum-edge path.

### 5.2. Tracing the queue by hand

Using the neighbor order from Section 1's adjacency list:

| Step | Popped from queue | Nodes added | Queue after step | `visited` after step |
| --- | --- | --- | --- | --- |
| Init | — | A | [A] | {A} |
| 1 | A | B, C | [B, C] | {A, B, C} |
| 2 | B | D; C already seen | [C, D] | {A, B, C, D} |
| 3 | C | None; A, D already seen | [D] | {A, B, C, D} |
| 4 | D | E | [E] | {A, B, C, D, E} |
| 5 | E | None; C already seen | [] | {A, B, C, D, E} |

When E is discovered from D, `parent[E] = D` is stored. Earlier `parent[D] = B` and `parent[B] = A`. Following parent pointers backward and reversing yields `A → B → D → E`.

### 5.3. Complexity

With an adjacency list and hash-set `visited`, BFS traversing the reachable subgraph typically has complexity:

- **Time:** `O(V + E)`, where V is the number of visited nodes and E is the number of inspected edges.
- **Space:** `O(V)` for queue, visited, depth, and parent in the worst case.

This bound applies to the traversed subgraph size; if a graph database must fetch neighbors over the network, real latency also depends on query round trips, indexes, caches, partitioning, and data distribution.

## 6. Java example: BFS with visited, parent, and depth limit

The following Java snippet operates on a **directed graph represented by an adjacency list**. It returns one minimum-edge path from `start` to `target` within `maxDepth`; if none is found, it returns an empty list.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class GraphTraversalDemo {

    public static List<String> shortestUnweightedPath(
            Map<String, List<String>> graph,
            String start,
            String target,
            int maxDepth
    ) {
        if (maxDepth < 0) {
            throw new IllegalArgumentException("maxDepth must be >= 0");
        }

        Deque<String> queue = new ArrayDeque<>();
        Set<String> visited = new HashSet<>();
        Map<String, Integer> depth = new HashMap<>();
        Map<String, String> parent = new HashMap<>();

        queue.addLast(start);
        visited.add(start);
        depth.put(start, 0);

        while (!queue.isEmpty()) {
            String current = queue.removeFirst();

            if (current.equals(target)) {
                List<String> path = new ArrayList<>();
                for (String node = current; node != null;
                     node = parent.get(node)) {
                    path.add(node);
                }
                Collections.reverse(path);
                return path;
            }

            // Do not expand nodes that have already reached the edge limit.
            if (depth.get(current) >= maxDepth) {
                continue;
            }

            for (String next : graph.getOrDefault(current, List.of())) {
                // add returns false if the node has already appeared.
                if (visited.add(next)) {
                    parent.put(next, current);
                    depth.put(next, depth.get(current) + 1);
                    queue.addLast(next);
                }
            }
        }

        return List.of();
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = Map.of(
                "A", List.of("B", "C"),
                "B", List.of("C", "D"),
                "C", List.of("A", "D"),
                "D", List.of("E"),
                "E", List.of("C"),
                "F", List.of()
        );

        System.out.println(
                shortestUnweightedPath(graph, "A", "E", 3)
        ); // [A, B, D, E]

        System.out.println(
                shortestUnweightedPath(graph, "A", "E", 2)
        ); // []

        System.out.println(
                shortestUnweightedPath(graph, "F", "E", 5)
        ); // []
    }
}
~~~

This example uses built-in Java structures without requiring a database connection. When switching to a real graph database, an `outgoing(current)` operation may require querying adjacent relationships. Making a separate round trip per node introduces the **N+1 queries** problem and network latency; a graph query engine typically executes server-side traversal to avoid shipping the entire loop to the client.

**`maxDepth` only bounds the number of edges on a path**; it does not automatically guarantee a lightweight query. A node with millions of neighbors can still be very expensive at depth 1. Real APIs also need maximum visited nodes/edges caps, timeouts, cancellation, and resource limits.

## 7. DFS: deep traversal and cycle detection

**Depth-First Search (DFS)** explores deeply along one branch before backtracking. DFS can also use `visited` to find reachable nodes. However, to detect **directed cycles**, you must distinguish three states:

| State | Meaning |
| --- | --- |
| **WHITE / 0** | Not yet entered by DFS |
| **GRAY / 1** | Entered DFS and **currently on the active recursion branch** |
| **BLACK / 2** | Finished processing all outgoing edges and exited the current branch |

When DFS inspects edge `u → v`:

1. If v is **WHITE**, continue DFS from v.
2. If v is **GRAY**, the edge reaches an active ancestor ⇒ **directed cycle** detected.
3. If v is **BLACK**, v already finished in an earlier branch; **do not conclude a cycle exists merely because v was visited before**.

### 7.1. Why is a boolean visited flag insufficient?

Consider an **acyclic** graph:

~~~text
A -> B -> C
 \------> C
~~~

DFS from A might go A → B → C, mark C visited, and then return to A to inspect edge A → C. Seeing C "already visited" **does not prove a cycle**: C has already finished and is not on the active call chain.

If an algorithm reports a cycle whenever an edge hits a `visited` node, it produces **false positives**. The GRAY color separates **returning to an open ancestor** from **reaching an already finished node**.

### 7.2. Pseudocode for directed cycle detection

~~~text
state[v] ∈ {WHITE, GRAY, BLACK}; initially all WHITE

function dfsCycle(u):
    state[u] = GRAY

    for v in outgoing(u):
        if state[v] == GRAY:
            return true

        if state[v] == WHITE and dfsCycle(v):
            return true

    state[u] = BLACK
    return false

function hasDirectedCycle(graph):
    for u in allVertices:
        if state[u] == WHITE and dfsCycle(u):
            return true

    return false
~~~

You must launch DFS from **every unvisited component**, because a graph may be disconnected. In example A–F, the algorithm detects at least cycle A → B → C → A or C → D → E → C, depending on edge iteration order.

With adjacency lists, three-color DFS cycle detection runs in `O(V + E)` time and `O(V)` space, excluding input graph storage. Recursion on very deep graphs risks **stack overflow**; for large graphs, consider an explicit-stack DFS version or an appropriate platform algorithm.

### 7.3. Undirected graphs use a different check

With an undirected edge between A and B, stepping from A to B and immediately seeing A in B's neighbor list is normal. That is the edge just traversed, not proof of a cycle.

In a **simple undirected graph**, DFS typically ignores the edge returning to `parent`; encountering any other already-visited vertex indicates a cycle. Yet if the graph allows **parallel edges**, comparing only the parent node is insufficient: you must identify and skip the exact **edge ID** used to reach the current node. Self-loops must also be handled according to the model's cycle definition.

**Do not apply directed three-color DFS directly to an undirected graph** without accounting for reverse-edge semantics and edge IDs.

## 8. Loop prevention by node, by edge, and by current path

Depending on the business problem, the deduplication unit varies:

### 8.1. Global node uniqueness within one traversal

Use a shared `visitedNodes` set across the entire BFS/DFS when the goal is **finding reachable nodes** or retrieving **one shortest path** by edge count.

~~~text
A → B → D
 \→ C → D

Global visited:
  D only needs to be explored once to know A can reach D.
~~~

This saves work by avoiding re-exploring D's entire subgraph.

### 8.2. Node uniqueness on the current path

When required to **enumerate all simple paths** from A to D, maintain `onCurrentPath` per branch:

~~~text
Valid path 1: A → B → D
Valid path 2: A → C → D
~~~

Using a global `visited` set would cause discovering D via B to prune the branch via C. The right approach for enumeration is **marking on entry and unmarking on backtrack**:

~~~text
function enumerateSimplePaths(u, target, currentPath, onPath):
    if u == target:
        emit(copy(currentPath))
        return

    for v in outgoing(u):
        if v not in onPath:
            onPath.add(v)
            currentPath.push(v)

            enumerateSimplePaths(v, target, currentPath, onPath)

            currentPath.pop()
            onPath.remove(v)
~~~

At the initial call, `currentPath` already contains the start node and `onPath` contains it too. Each output path has no repeated nodes, though a node can appear across **multiple different output paths**.

**Cost:** the number of simple paths between two nodes can grow exponentially in dense graphs. Node-level loop prevention keeps paths finite on finite graphs, yet **does not guarantee a small result set**. In APIs, set `maxDepth`, `maxPaths`, timeouts, and explicit rules on truncation beyond thresholds.

### 8.3. Edge uniqueness on a path

Some problems permit revisiting nodes while forbidding **reusing the same relationship**. For example, in a road network represented with separate directed edges, path A → B → A can traverse two distinct edges if both genuinely exist.

For *trails*, the tracked state is the **set of edge IDs already on the current path**. Tracking only endpoint pairs is insufficient if two nodes are connected by multiple parallel edges with different IDs.

This matters especially when a graph database gives **each relationship its own identity**; two relationships of the same type between the same two nodes can still be two distinct relationships.

### 8.4. Do not "forbid revisits" when the goal itself is finding cycles

To detect cycles, you must allow **matching a return to the start node or an active ancestor**. Dropping every edge leading to a node already on the path before checking the cycle condition removes the very evidence you are looking for.

The right rule is **detecting the return and terminating/recording in a controlled way**, not silently skipping every revisit.

## 9. Finding cycles in business graphs

Cycles are not inherently bugs. Their meaning depends on the **relationship type**:

| Business domain | Relationship | What does a cycle mean? |
| --- | --- | --- |
| Social network | A follows B | A closed follow loop is completely normal |
| Build dependency graph | Module A depends on B | A cycle can make build ordering or dependency resolution invalid |
| Task scheduling | Task A must finish before B | A cycle makes execution ordering impossible |
| Org hierarchy tree | Employee A manages B | A management loop usually violates hierarchical rules |
| Web hyperlinks | Page A links to B | Cycles are usually valid and extremely common |
| Money transfers | Account A transfers to B | A cycle may be an investigation signal, not automatic proof of fraud |

If business rules require `DEPENDS_ON` to be a **Directed Acyclic Graph (DAG)**, adding a new edge `u → v` creates a cycle when **a path already exists from v back to u**.

~~~text
Current: A → B → C
Proposed addition: C → A

Check before adding C → A:
  is there a path A → ... → C?
  Yes: A → B → C
  => adding C → A will create a cycle.
~~~

This check preserves the DAG invariant assuming **the current graph is already acyclic**. If pre-existing data already contains cycles, checking only the new edge does not prove the whole graph is clean.

Under concurrent writers, **two edge-addition requests** can both check "no return path exists yet" against stale snapshots and create a cycle once both commit. If cycles are forbidden, the check and write require appropriate concurrency coordination (such as locks, transactions, or serialized execution within a protected scope). Client-side pre-checks alone are insufficient.

## 10. Querying paths in a graph database

BFS/DFS above explain the algorithms; a graph database typically provides a query language for expressing **relationship patterns** and multi-step traversals. Examples below use **Cypher** syntax common in Neo4j. Exact behavior and syntax vary by version, so consult documentation for your target release.

### 10.1. Creating a small test graph

Illustrative Cypher creating six `LabNode` nodes and `LINK` relationships matching graph A–F:

~~~cypher
CREATE
  (a:LabNode {code: 'A'}),
  (b:LabNode {code: 'B'}),
  (c:LabNode {code: 'C'}),
  (d:LabNode {code: 'D'}),
  (e:LabNode {code: 'E'}),
  (f:LabNode {code: 'F'}),
  (a)-[:LINK]->(b),
  (a)-[:LINK]->(c),
  (b)-[:LINK]->(c),
  (b)-[:LINK]->(d),
  (c)-[:LINK]->(a),
  (c)-[:LINK]->(d),
  (d)-[:LINK]->(e),
  (e)-[:LINK]->(c);
~~~

This is a learning example; re-running `CREATE` can create duplicate nodes/edges from a business perspective. Use a dedicated practice database or proper reset procedure before re-running.

### 10.2. Finding paths from A to E with bounded depth

~~~cypher
MATCH p = (a:LabNode {code: 'A'})-[:LINK*1..4]->(e:LabNode {code: 'E'})
RETURN [n IN nodes(p) | n.code] AS nodeCodes,
       length(p) AS hops
ORDER BY hops
LIMIT 20;
~~~

The pattern `[:LINK*1..4]` allows traversing 1 to 4 directed `LINK` relationships. `nodes(p)` returns nodes along the path, and `length(p)` is the relationship count. Results can include multiple paths, not only the shortest one.

Points to note:

- **Depth bounds** clarify traversal scope.
- **`LIMIT 20` caps returned rows**, yet should not be treated as a hard guarantee on total expansion work across every execution plan.
- **Node and relationship uniqueness semantics on paths** depend on query pattern, match mode, and engine version. In classic Cypher, a relationship cannot normally be reused within the same path match, whereas **nodes can appear multiple times**. Hence a returned path is not guaranteed to be a mathematical *simple path*.
- If the goal is all simple paths, enforce no-repeated-nodes constraints and evaluate enumeration cost.

### 10.3. Filtering simple paths via no-repeated-node conditions

One way to express "each node in the path appears only once":

~~~cypher
MATCH p = (a:LabNode {code: 'A'})-[:LINK*1..4]->(e:LabNode {code: 'E'})
WHERE all(n IN nodes(p)
          WHERE single(m IN nodes(p) WHERE m = n))
RETURN [n IN nodes(p) | n.code] AS simplePath
LIMIT 20;
~~~

`single(m IN nodes(p) WHERE m = n)` checks that each node `n` appears exactly once in the path's node list. This expresses **uniqueness**, though filtering after pattern matching does not automatically prevent the query plan from exploring pruned branches early. On large graphs, inspect the execution plan and engine path-uniqueness capabilities.

### 10.4. Finding walks returning to the starting node

~~~cypher
MATCH p = (a:LabNode {code: 'A'})-[:LINK*2..5]->(end:LabNode)
WHERE end = a
RETURN [n IN nodes(p) | n.code] AS closedWalk,
       length(p) AS hops
LIMIT 20;
~~~

This query matches paths ending at A itself. Results like `A → B → C → A` are simple cycles, yet **not every closed walk is a simple cycle** if internal nodes repeat. To find *simple cycles*, add a condition prohibiting repeated **internal** nodes while allowing start and end nodes to match.

To check **whether** a cycle exists at all, you usually do not need to materialize lots of paths; use a system-supported cycle detection algorithm or a traversal that stops immediately on first evidence.

### 10.5. Optimizing access to the starting node

In large datasets, queries should locate the starting node quickly via an **indexed key/property**, and only then expand relationships. Without an index or known starting node, the engine may have to scan many nodes before traversing.

The `LabNode` label and `code` in this example serve only for practice. In production systems, create unique constraints/indexes on business IDs, isolate tenants, and control which relationship types may be traversed.

## 11. Traversal bounds: depth, breadth, and result count

Preventing node revisits solves infinite loops in reachability, yet **does not eliminate search explosion**. If each node has `b` outgoing relationships on average, the number of `d`-step sequences can grow roughly as `b^d` before duplicate or non-matching branches are pruned.

For example, if one person has 100 connections, and each connection has 100 more connections:

~~~text
Depth 1: roughly 100 edges potentially inspected
Depth 2: roughly 10,000 two-edge sequences potentially inspected
Depth 3: roughly 1,000,000 three-edge sequences potentially inspected
~~~

These numbers illustrate **potential branching** without deduplication, not unique node counts or exact performance forecasts. Real graphs have converging edges, skewed degree distributions, and varying indexes.

When building a traversal API, specify:

| Constraint | Meaning | Example |
| --- | --- | --- |
| **`maxDepth`** | Maximum relationship hops per path | Inspect friends within 3 degrees |
| **`maxVisitedNodes`** | Maximum distinct nodes permitted to expand | Stop after seeing 50,000 nodes |
| **`maxExpandedEdges`** | Cap on edges examined | Guard against nodes with massive neighbor counts |
| **`maxResults`** | Number of paths/nodes returned | Return at most 100 suggestions |
| **Deadline/timeout** | Prevent holding resources past time limits | Cancel request on expiration |
| **Relation filter** | Traverse only required edge types | `FOLLOWS` while skipping `BLOCKED` |
| **Scope/tenant filter** | Prevent crossing data boundaries | Search only within the current organization |
| **Cycle policy** | Whether nodes/edges may repeat within a path | Simple path or trail |

When bounds apply, the API must state clearly whether results are **complete or truncated**, and whether "not found" means truly unreachable or hitting a search limit. Avoid reporting "no relationship exists" when traversal actually stopped at depth 3.

## 12. Common algorithmic pitfalls

### 12.1. Reusing one visited set across multiple requests

`visited` serves a single traversal. Sharing a global visited set across queries A→E and F→E lets the first query pollute the second's results. Normally each request/traversal must have its **own visited state** or a shared structure with explicitly defined semantics.

### 12.2. Marking visited too late

If BFS marks nodes only when dequeuing, the same node can be pushed into the queue multiple times whenever multiple edges point to it. For reachability and unweighted shortest paths, mark **when enqueuing**.

### 12.3. Treating "already visited" as "on the active DFS path"

In a directed graph, an edge to an already completed (BLACK) node is not evidence of a cycle. DFS cycle detection requires GRAY or the equivalent **recursion stack** state.

### 12.4. Using global visited to find all paths

Node D is reached via both A→B→D and A→C→D. A global visited set drops one branch and misses results. For simple paths, track nodes **on the current path** and unmark on backtrack.

### 12.5. Limiting output count without limiting step count

`LIMIT 10` does not necessarily stop the engine from exploring a massive set of paths before finding enough valid rows, especially with filters or sorting. Bound `maxDepth` and prune branches as early as possible.

### 12.6. Ignoring directed relationships

Edge A→B does not prove B→A. If business semantics are genuinely bidirectional, define how bidirectional links are stored or queried. If strictly one-way, never add reverse traversal implicitly in the algorithm.

### 12.7. Confusing node IDs and edge IDs

Multiple parallel edges can connect A and B with distinct IDs or types. A `visitedEdges` set keyed only by `(A, B)` wrongly conflates them. When edge identity matters, track **edge identifiers**.

### 12.8. Graph mutations during traversal

In a graph database with concurrent writes, edges can be created or deleted while a query runs. Depending on isolation and consistency models, traversal may see a consistent snapshot or mixed state per policy. If point-in-time consistency is required, verify the product's transaction/snapshot guarantees rather than assuming every expansion sees an immutable graph.

### 12.9. Traversing unauthorized relationships

In a multi-tenant graph, path A→B→C might pass through a B belonging to another tenant. Checking permissions only on the start and end nodes is insufficient if policy forbids traversing intermediate data. Incorporate **authorization and scope filters** directly into traversal per business rules.

## 13. Practical scenario: service dependencies and cycle detection

Suppose a system has services and `DEPENDS_ON` edges:

~~~text
API → Auth
API → Catalog
Catalog → Search
Search → Cache
~~~

This is a DAG as long as no edge points back to an ancestor node. Now a configuration change proposes adding `Cache → API`. Adding that edge creates a cycle:

~~~text
API → Catalog → Search → Cache → API
~~~

To prevent broken configurations:

1. Identify the proposed edge `Cache → API`.
2. Before writing, traverse `DEPENDS_ON` edges starting from **API** to see if **Cache** is reachable.
3. Because path `API → Catalog → Search → Cache` exists, reject the new edge as cycle-inducing.
4. If no path is found, accept only when the check covered the full scope and the check-then-write is protected against concurrent mutations that could violate the DAG invariant.

This problem prioritizes **reachability** over enumerating all paths. Detecting **one path** from API to Cache suffices to prove adding the edge introduces a cycle. Enumerating every simple path wastes work unnecessarily.

Conversely, when investigating why a service is indirectly impacted, an engineer may need **multiple distinct dependency paths**. In that case, use `onCurrentPath` to list bounded simple paths rather than a global visited set that keeps only one route per node.

## 14. Practical scenario: social networks with cyclic links

A social network has relationships:

~~~text
An → Binh
Binh → Chi
Chi → An
An → Dung
Chi → Dung
~~~

To list everyone reachable from An within at most 3 steps, BFS with visited keyed by **userId** ensures each account appears once.

To explain why Dung is suggested as a connection, the application might want to show both paths:

~~~text
An → Dung
An → Binh → Chi → Dung
~~~

A global visited set only guarantees reachability and may not supply all explanation routes. To return multiple explanation reasons, store multiple predecessors among shortest paths or enumerate simple paths within strict depth/result limits.

To discover follow loops, you must allow cycle An→Binh→Chi→An as a valid match while avoiding endless rotated duplicates of the same cycle.

With cycles, **result deduplication** also arises: loops A→B→C→A and B→C→A→B may represent **the same cycle** differing only by starting node. Depending on the goal, canonicalize cycle representation order; when edges are directed, never assume the reverse loop is equivalent unless reverse edges actually exist.

## 15. Thought exercises

### Exercise 1: classifying paths

Given Section 1's graph, classify:

1. `A → B → D → E`
2. `A → B → C → A`
3. `A → C → A → B`
4. `C → D → E → C`

**Hint:** (1) simple path, length 3; (2) and (4) are simple cycles/closed walks; (3) is a walk repeating node A, so not a simple path. Classifications depend on edges actually present in the directed graph.

### Exercise 2: BFS and visited

Why are both B and C enqueued after processing A, yet D is enqueued only once?

**Hint:** When expanding B, D is added to `visited` immediately upon enqueuing. When expanding C and inspecting C→D, `visited.add(D)` returns false, so D is not enqueued again.

### Exercise 3: simple path query results

Are both `A → B → D → E` and `A → C → D → E` valid? Should a global visited set be used if the goal is returning **both**?

**Hint:** Both are valid, both length 3. A global visited set fits checking reachability to E and retrieving one shortest path, yet drops the other path. Enumerating requires current-path state or storing multiple paths/predecessors.

### Exercise 4: directed cycle detection

A new graph has A→B, B→C, A→C. If DFS from A encounters an edge to already-visited C and reports a cycle, is that conclusion correct?

**Hint:** Wrong. The graph is acyclic. C already completed (BLACK) after branch A→B→C. Edge A→C does not point back to a GRAY node. Both states must be distinguished.

### Exercise 5: protecting a DAG

A graph has X→Y and Y→Z. The application wants to add Z→X. In which direction must reachability be checked?

**Hint:** Check whether a path exists from X to Z before adding Z→X. Because X→Y→Z exists, adding the edge creates cycle X→Y→Z→X.

### Exercise 6: depth limits

An API searching for path A→E with `maxDepth = 2` returns "not found". What conclusion can safely be drawn?

**Hint:** "No path of **at most 2 edges** was found within the query scope." You cannot conclude A cannot reach E, because a 3-edge path exists in the sample graph.

### Exercise 7: parallel edges

Between A and B there are two distinct relationships: one `MENTORS` relationship and one `FOLLOWS` relationship. If enumerating trails without reusing the same relationship, what should `visitedEdges` store?

**Hint:** Store **each relationship's ID**, not merely the node pair `(A, B)`; two relationships can share endpoints while remaining distinct edges.

### Exercise 8: matching requirements to approaches

Match each requirement with its approach:

| Requirement | Approach |
| --- | --- |
| List each reachable node exactly once | BFS/DFS with global visited within a single traversal |
| Find a fewest-edge path | BFS marking visited on enqueue with parent pointers |
| Check whether a directed graph contains a cycle | Three-color DFS or equivalent cycle-detection algorithm |
| Enumerate multiple simple paths | Backtracking with onCurrentPath and result limits |
| Detect before adding an edge that creates a cycle in a DAG | Check for a path from the new edge's target back to its source |
| Find minimum total-weight path with non-negative weights | Weighted path algorithm such as Dijkstra |

Explain **why** the visited rule is valid for each case rather than merely naming the algorithm.

## 16. Takeaways when designing traversal on graph NoSQL

**Paths** describe sequences of connected nodes and relationships. **Cycles** arise when edges allow returning to an earlier node; in real graphs, cycles can be completely valid links or business errors. **Loop prevention** is part of both query semantics and resource management.

Rules to remember:

1. **Reachability and fewest-edge BFS:** use per-node `visited` within a traversal, marking on enqueue.
2. **Cycle detection in directed graphs:** track which nodes are currently on the active DFS branch (GRAY), not merely whether they were ever visited.
3. **Enumerating simple paths:** prevent node repetition **on the current path**, then unmark on backtrack so other routes are not lost.
4. **Trails:** deduplicate by edge ID; node revisits may be allowed.
5. **Real graph queries:** always specify edge direction, relationship types, depth, access scope, repetition policy, and resource limits.

When facing a "find a path through the graph" requirement, first clarify **whether you need one path or all paths, fewest edges or lowest cost, whether vertex/edge repetition is permitted, and whether cycles should be detected or excluded**. Only then choose BFS, DFS, path queries, or the appropriate algorithm.
