# When to Mark Visited and Avoiding Duplicate Enqueues

**When a vertex is marked as visited** determines how a graph traversal algorithm manages its queue, stack, and edges leading to the same vertex. In standard **BFS (breadth-first search)** on unweighted graphs, the safe and efficient rule is: **mark right when the vertex is discovered and added to the queue (enqueue)**, without waiting until it is removed (dequeue). That way, each vertex is added to the queue **at most once**, even when multiple paths lead to it, or there are parallel edges, self-loops, or cycles.

In **DFS (depth-first search)**, the corresponding rule is to mark a vertex **right when deciding to start exploring it**, before expanding outgoing edges. For recursive DFS, that is upon entering the call; for stack-based DFS, marking can happen when pushing the vertex onto the stack. However, **a simple mark-on-push stack DFS does not automatically reproduce the exact order and parent tree of recursive DFS**. If an exact match with recursion in adjacency-list order is required, use a **stack of traversal frames** storing the next edge position, as shown in the Java 17+ program below.

This lesson falls under **Graph Traversal**. The focus is distinguishing **undiscovered**, **discovered but not yet finished**, and **finished processing**; understanding why early discovery marking prevents duplicate queue/stack insertions; mastering BFS/DFS invariants, correctness proofs, duplicate-edge and cycle cases, differences from Dijkstra, and common implementation bugs.

**Learning objectives:** choose the right time to update `visited`; know why BFS produces minimum-edge shortest paths when marking on enqueue; accurately analyze enqueue counts and memory; implement single-source BFS, multi-source BFS, and recursion-equivalent DFS; distinguish discovered vs. finished states; test multi-parent, parallel-edge, self-loop, disconnected, and path-reconstruction cases.

## 1. A Vertex Can Be Reached via Multiple Edges

Given a directed graph `G=(V,E)`, where `V` is the vertex set and `E` is the edge set. We store it as an **adjacency list**: `adj[v]` contains vertices u having an edge `v→u`. For an undirected graph, each edge `{v,u}` typically appears in both `adj[v]` and `adj[u]`; the algorithm loop remains unchanged in principle.

Consider the diamond structure:

~~~text
      0
     / \
    v   v
    1   2
     \ /
      v
      3
~~~

Both edges `1→3` and `2→3` lead to vertex 3. If BFS from 0 puts 1 and 2 into the queue and only marks each vertex when **dequeued**, then while expanding 1 and 2, both can see vertex 3 as "unmarked" and both will enqueue 3.

This does not mean there are two distinct vertices 3. The queue holds **two entries for the same vertex**, increasing memory and pop operations. On graphs with many converging or parallel edges, the waste can be substantial.

**Key distinction:** "the vertex has been discovered" is not the same as "its adjacency list has been fully processed." We can mark it discovered even while it is still **waiting in the queue**. For avoiding duplicates, that is precisely the needed information.

## 2. Three Conceptual States of a Vertex

Although basic BFS needs only one boolean array, it is helpful to understand these three states:

| State | Meaning | BFS | DFS |
|---|---|---|---|
| **WHITE / undiscovered** | Not yet placed into the search structure | `visited[v]=false` | `color[v]=WHITE` |
| **GRAY / discovered** | Scheduled for traversal, not all edges finished | Waiting in queue or currently expanding | Currently on recursion/frame stack |
| **BLACK / finished** | All outgoing edges inspected | Neighbor list completely expanded | Backtracked out of frame |

If a problem only asks "has this vertex ever been scheduled?", **both GRAY and BLACK count as `visited=true`**. You do not wait until BLACK to forbid re-adding a vertex to the queue/stack.

In BFS, storing GRAY and BLACK separately is unnecessary: using `seen[v]` from enqueue time suffices for reachability and unweighted shortest paths. In certain DFS problems such as directed cycle detection, distinguishing GRAY from BLACK is **essential**: a directed edge to a GRAY vertex on the recursion stack is a back edge, whereas an edge to BLACK does not carry the same meaning.

**Terminology note:** different texts use the name `visited` to mean discovered or processed. Before copying code, verify **when** it is set. Naming it `discovered` or `seen` helps avoid confusion.

## 3. The BFS Rule: Mark Before Enqueue

BFS explores by **distance layers** measured in number of edges from the source. Core single-source code:

~~~text
seen[s] = true
distance[s] = 0
queue.add(s)

while queue is not empty:
    v = queue.remove()
    for each u in adj[v]:
        if seen[u]:
            continue
        seen[u] = true        // MARK IMMEDIATELY!
        distance[u] = distance[v] + 1
        parent[u] = v
        queue.add(u)
~~~

The sequence upon discovering vertex u is:

**check undiscovered → mark `seen[u]` → assign `distance/parent` → `enqueue(u)`.**

In normal sequential execution, assigning metadata and marking can precede `queue.add`, as long as **the vertex is placed in the queue once** and no other expansion sees it as undiscovered. The Java code explicitly marks before enqueueing for clarity.

### The Source Must Also Be Marked First

Right when BFS starts:

`seen[s]=true` and `queue.add(s)`.

Forgetting this step lets a cycle or edge back to the source enqueue s a second time. For instance, with a self-loop `s→s`, if the source is unmarked, processing it sees itself as "unvisited" and re-enqueues it.

In multi-source BFS, mark **each source when placing it in the queue for the first time**. If the source list contains duplicate vertices, do not re-add duplicates; all distinct initial sources start at distance 0.

### Why Is the Check Inside the Edge Loop?

A vertex v may have many neighbors. Each neighbor u needs its own `if (!seen[u])` check. You cannot mark v once and unconditionally enqueue every u: when another edge enters the same u, the queue will receive u again.

**Marking u happens when discovering u via edge `v→u`, without waiting for u's turn to expand its own adjacency list.**

## 4. Concrete Example with Duplicate Edges, Convergence, and Cycles

Consider a 7-vertex **directed** graph numbered 0..6, with adjacency lists traversed in the exact order shown:

~~~text
0: [1, 2, 1]   // Two edges 0→1, one edge 0→2.
1: [3, 4]
2: [3, 4]
3: [5]
4: [5]
5: [2]         // Creates cycle 2→3→5→2.
6: []          // Disconnected from the other vertices.
~~~

Vertex 3 is reachable from both 1 and 2; likewise vertex 4; vertex 5 from both 3 and 4; vertex 1 even has **two parallel edges** from 0. Vertex 6 is unreachable from 0.

### BFS from 0: Mark Immediately on Enqueue

- Initially: `queue=[0]`, `seen={0}`, `distance[0]=0`.
- Pop 0: discover 1, mark and enqueue 1; discover 2, mark and enqueue 2; second `0→1` edge sees 1 already seen and skips. Queue is `[1,2]`.
- Pop 1: discover 3 then 4. Queue is `[2,3,4]`.
- Pop 2: both 3 and 4 are already discovered, do not re-enqueue.
- Pop 3: discover 5, enqueue 5.
- Pop 4: edge to 5 is already seen, skip.
- Pop 5: edge to 2 is already seen, skip, so no infinite cycle looping.
- Queue is empty; vertex 6 was never discovered.

Dequeue order:

**`[0,1,2,3,4,5]`.**

Distance array:

**`[0,1,1,2,2,3,-1]`**,

where -1 means unreachable from source 0. Parent array:

**`[-1,0,0,1,1,3,-1]`**.

Vertex 3 gets parent 1 because 1 is dequeued and discovers 3 before 2. Changing adjacency list order can pick a different shortest path, yet the **shortest path length stays the same**.

### Counting Queue Insertions

Six vertices are reachable from 0, and each vertex is enqueued once:

**`enqueueCount=6`**.

This is the **total** number of enqueues, including seeding source 0. Vertex 6 is never enqueued in BFS from 0.

## 5. What Happens If Marking on Dequeue?

An alternative version might do:

~~~text
queue.add(source)
while queue is not empty:
    v = queue.remove()
    if seen[v]:
        continue          // MANDATORY when duplicates enter the queue.
    seen[v] = true
    process(v)
    for each u in adj[v]:
        queue.add(u)       // May add the same u multiple times.
~~~

With `if seen[v] continue` before expanding, each vertex **expands its adjacency list at most once**, so this still computes reachability correctly. However, **the queue can hold multiple entries for the same vertex**, increasing enqueue/dequeue operations and memory.

### Exact Count on the 7-Vertex Example

Traversing the same adjacency list order as above:

| Vertex Popped First Time | Entries Added Next | Cumulative Enqueues Afterward |
|---|---|---:|
| Initialization | 0 | 1 |
| 0 | 1, 2, 1 | 4 |
| 1 | 3, 4 | 6 |
| 2 | 3, 4 | 8 |
| 3 | 5 | 9 |
| 4 | 5 | 10 |
| 5 | 2 | 11 |

Entries 1,3,4,5,2 appear repeatedly in the queue while already queued or processed. After the `seen[v]` check at dequeue, duplicates are skipped. Totals:

- Mark-on-enqueue: **6 enqueues, 6 dequeues**.
- Mark-on-dequeue skipping duplicates: **11 enqueues, 11 dequeues**, while still expanding only 6 vertices' neighbor lists.

**Do not claim mark-on-dequeue always produces wrong results.** With proper duplicate skipping and consistent distance/parent handling, it can still compute reachability; the downside is redundant entries and higher bug risk if path metadata is handled carelessly.

### When Does Mark-on-Dequeue Cause Severe Failure?

If a dequeued vertex already visited is **not skipped before expanding edges**, a vertex can spawn further duplicate entries, looping forever on cycles. If `parent[u]` or `distance[u]` is overwritten on every enqueue without checking first discovery, shortest-path data can be lost.

Exact analysis with adjacency lists:

- Mark-on-enqueue: total enqueues at most reachable vertices, O(V); queue at most O(V).
- Mark-on-dequeue **with skip before expansion**: each vertex still expands once, each adjacency entry is scanned once; total enqueues at most `1+E_reachable`, so **still O(V+E) time** under standard bounds, though the queue can grow to O(E) entries.
- Mark-on-dequeue **without skip before expansion**: no once-per-vertex expansion invariant, and cycles may prevent termination.

The academic takeaway is **correctness, operational constants, and space**; never claim the dequeue-skipping version automatically takes exponential time when each edge is expanded once.

## 6. Why Does Mark-on-Enqueue BFS Still Find Shortest Paths?

In an **unweighted** graph (or one where all edges cost one unit), define `dist[v]` as the minimum number of edges from s to v.

**Invariant 1: the FIFO queue processes distance layers in non-decreasing order.** Initially, the source has distance 0. When popping v at layer d, any newly discovered vertex u via v gets d+1 and goes to the **back** of the queue. No vertex in a larger layer is processed ahead of a waiting vertex in a smaller layer.

**Invariant 2: the first time a vertex is discovered is via a minimum-edge path.** Suppose u is discovered with distance d+1 from v. If a shorter path existed, u's predecessor on that shorter path would lie in a layer smaller than d and would have been processed before v; u would have been discovered earlier—a contradiction.

Therefore, after first discovery:

- `seen[u]=true` is safe: no need to re-enqueue u just to inspect an equal or longer path.
- `dist[u]=dist[v]+1` is the shortest distance.
- `parent[u]=v` defines a shortest path from s to u.

**Important:** the proof relies on **FIFO order and equal edge lengths**. Do not blindly apply "mark immediately on sight" to arbitrary weighted shortest-path algorithms.

### Reconstructing the Path from `parent`

If `dist[target]==-1`, no path exists from source to target. Otherwise:

~~~text
path = []
v = target
while v != -1:
    prepend v to path
    v = parent[v]
~~~

With `parent[source]=-1`, backtracking stops cleanly at `source`. On the sample graph, from 0 to 5 a shortest path is:

**`[0,1,3,5]`**, of length **3 edges**.

If `source=target`, the path has one vertex. If building the path from source to target, you can record `target→source` and reverse the list.

## 7. DFS: Marking at Start of Vertex Exploration

DFS prioritizes going deep down one branch before returning. In standard recursive DFS, a call does:

~~~text
dfs(v):
    seen[v] = true            // Immediately upon entering v.
    processOnEntry(v)
    for each u in adj[v]:
        if not seen[u]:
            parent[u] = v
            dfs(u)
    processOnExit(v)
~~~

Marking **right at the start of `dfs(v)`** prevents an edge leading back to v from spawning another `dfs(v)` call while v is still on the stack, preventing infinite loops on cycles.

A simple non-recursive DFS can use `stack.push` to place discovered vertices on the stack; it typically marks **before or right at push**. That prevents duplicate copies of the same vertex on the stack, analogous to BFS's mark-on-enqueue rule.

**Yet there is a crucial difference in DFS order.** If a simple stack loop **pushes all neighbors** (marking on push), vertices pushed early may be treated as discovered **before finishing the branch of another neighbor**. The parent tree and entry order can differ from recursive DFS.

## 8. "Reversing Push Order" Does Not Guarantee Matching Recursive DFS

Consider the graph:

~~~text
0: [1,2]
1: [2]
2: []
~~~

Recursive DFS in adjacency list order:

1. Enter 0.
2. From 0 call `DFS(1)`.
3. From 1 discover 2 and call `DFS(2)`.
4. Backtrack; edge `0→2` later sees 2 is already visited.

**Parent of 2 is 1**, entry order is `[0,1,2]`.

If a simple stack DFS from 0 **pushes neighbors in reverse order** so popping gets 1 before 2:

- Push 2 and **mark 2 immediately**.
- Push 1 and **mark 1 immediately**.
- Pop 1; edge `1→2` sees 2 already seen and skips.
- Pop 2 afterward.

Pop order happens to remain `[0,1,2]`, yet **parent of 2 is 0, not 1**. Thus "reversing neighbor push order" only mimics some visit sequences; it **does not guarantee matching the recursive DFS tree on general graphs**.

This matters greatly if results require **DFS tree edges, entry/exit times, cycle detection, articulation points, bridges, or postorder**. A "stack DFS" that pre-discovers all neighbors cannot directly replace recursion frames without re-checking invariants.

## 9. Frame Stack: Faithfully Simulating Recursive DFS

To preserve exact recursive DFS order according to `adj[v]`, each stack frame stores:

- `v`: vertex currently being explored.
- `nextNeighbor`: index of the **next unchecked neighbor** in `adj[v]`.

Algorithm:

~~~text
seen[source] = true
recordEntry(source)
stack.push(Frame(source, nextNeighbor=0))

while stack is not empty:
    frame = stack.peek()
    v = frame.vertex

    if frame.nextNeighbor == adj[v].length:
        recordExit(v)
        stack.pop()
        continue

    u = adj[v][frame.nextNeighbor]
    frame.nextNeighbor++     // Remember position before entering u.

    if seen[u]:
        continue

    parent[u] = v
    seen[u] = true
    recordEntry(u)
    stack.push(Frame(u, nextNeighbor=0))
~~~

The loop inspects **one adjacent edge at a time**. Upon meeting an unseen vertex u, it marks u and pushes **a new frame**; v's remaining edges will be examined **after u's frame finishes**—matching recursive DFS behavior.

**Frame stack invariant:** frames on the stack form the open recursive path. Each frame tracks how many edges it has checked, so when a child finishes, the parent frame resumes from its old position. Each vertex is pushed at most once due to mark-before-push; each adjacency entry is checked once.

Time is O(V+E) and auxiliary space is O(V) for `seen/parent/frames` on an adjacency list graph; stack depth never exceeds reachable vertices.

### Trace on the 7-Vertex Graph

With `adj` from Section 4 and DFS starting at 0, the DFS frames proceed:

`0→1→3→5→2→4`.

The **entry order** is:

**`[0,1,3,5,2,4]`**.

The parent array:

**`[-1,0,5,1,2,3,-1]`**.

Vertex 2 has `parent=5` because 2 was discovered **from edge `5→2`** before DFS backtracked to 0 and checked `0→2`. Conversely, BFS has `parent[2]=0` because BFS discovered 2 directly from the source. Hence **DFS parent paths are not necessarily shortest paths**.

## 10. Three-Color DFS: Distinguishing Active vs. Finished

A boolean array suffices for reachability. Some tasks, however, depend on **whether a vertex is still on the stack**:

- **WHITE:** undiscovered.
- **GRAY:** entered DFS and still on the recursion/frame stack.
- **BLACK:** finished all outgoing edges.

In a **directed** graph, an edge from a GRAY vertex v to a GRAY vertex u indicates a **back edge** and reveals a directed cycle. An edge to BLACK can be a cross or forward edge and **does not by itself prove a cycle**.

In an **undirected** graph, a back edge to `parent` is normal, so cycle detection must distinguish the parent edge. With **parallel edges**, simply checking `u != parent[v]` may not distinguish individual **edges**; subtle algorithms may need **edge IDs** rather than just vertex IDs.

**Do not equate** "visited" with "finished." Preventing duplicate enqueues is one goal; identifying back edges on the stack is another. Choose the minimal state representation sufficient for your algorithm's proof.

## 11. Multi-Source BFS: Marking Each Source on Initialization

When finding the shortest distance from **any of several sources** to every vertex in an unweighted graph, use multi-source BFS:

~~~text
for each vertex v:
    seen[v] = false
    dist[v] = -1

for each source s:
    if not seen[s]:
        seen[s] = true
        dist[s] = 0
        queue.add(s)

while queue not empty:
    v = queue.remove()
    for each u in adj[v]:
        if not seen[u]:
            seen[u] = true
            dist[u] = dist[v] + 1
            parent[u] = v
            queue.add(u)
~~~

All valid sources start at distance 0. Duplicate sources in the input list are enqueued only once. When a vertex is first discovered, its path has the minimum number of edges from the **source set**.

With the sample graph and `sources=[0,6,0]`:

- Initial queue contains 0,6; duplicate 0 is skipped.
- Dequeue order is **`[0,6,1,2,3,4,5]`**.
- Distance to the source set is **`[0,1,1,2,2,3,0]`**.
- Total enqueues is **7**: all 7 vertices are discovered once.

If `sources=[]`, no vertex is discovered and all distances remain -1. If a source is outside `0..V−1`, the API should reject it; never silently ignore invalid indices unless the contract states otherwise.

### Traversing All Components

Single-source BFS/DFS only reaches vertices **having a path from the source**. To visit all vertices, wrap in an outer loop:

~~~text
for s from 0 to V-1:
    if not seen[s]:
        seen[s] = true
        queue.add(s)
        run the standard BFS expansion from s
~~~

The `seen` array must **persist across components**. In directed graphs, this loop yields a reachability search forest; it **does not automatically find strongly connected components**. To find SCCs, use specialized algorithms like Kosaraju or Tarjan.

## 12. Early Marking Does Not Transfer Verbatim to Dijkstra

This is an important boundary: the rule **"mark right when adding to the queue"** holds for **unweighted** shortest-path BFS. In Dijkstra on graphs with **non-negative weights**, first discovering a vertex **does not guarantee** the cheapest path to it is already known.

Counterexample:

~~~text
s --10--> A
 \         ^
  \--1--> B --1--> A
~~~

From s, we can discover A with cost 10 and B with cost 1. Yet path `s→B→A` costs **2**, better than 10.

If you mark A as "settled" right when pushing it into the **priority queue** and forbid further updates to A, the algorithm retains the wrong cost 10. Standard Dijkstra allows **relaxing** a vertex multiple times; it **settles/finalizes** distance when popping the valid minimum tentative distance from the priority queue, given non-negative weights. With heaps lacking decrease-key, multiple entries for the same vertex can exist, and **stale entries are skipped** on pop.

Summary:

| Algorithm | Primary Marking Moment | Why |
|---|---|---|
| Unweighted BFS | **First enqueue** | FIFO by edge-count layers, first discovery is optimal |
| DFS reachability | **Start of exploration / frame push** | Prevents loops, models active branch |
| DFS directed cycle check | GRAY on entry, BLACK on exit | Distinguishes on-stack from finished |
| Non-negative Dijkstra | Settle when popping valid min distance from PQ | A vertex can be improved after first discovery |
| Bellman–Ford | Do not use "forbid relax" visited | Edges need multiple relaxation passes |

Never port a `visited` pattern from BFS to Dijkstra, 0-1 BFS, A*, or other algorithms without checking its **optimality invariant** and goal. In several pathfinding algorithms, pushing a state into the pending structure multiple times **is intentional** whenever a better value is found.

## 13. Complete Java 17+: BFS, DFS Frames, Multi-Source, and Benchmark

The program below intentionally demonstrates four techniques:

1. **`bfs`:** mark-on-enqueue, recording visit order, distances, parents, and enqueue count.
2. **`dfsRecursiveOrderWithFrames`:** uses a frame stack, marks right on frame push, and reproduces the entry order and parent tree of recursive DFS following `adj[v]`.
3. **`multiSourceBfs`:** seeds deduplicated sources all at distance 0.
4. **`countEnqueuesMarkOnDequeue`:** purely an **operation-count comparison**; marks on dequeue and skips duplicates before expanding, showing redundant queue work without infinite looping.

**Input contract:** graphs are stored as `int[][]` directed adjacency lists; rows must be non-null and neighbors within `0..V−1`; duplicate edges, self-loops, and cycles are accepted. Single-source BFS/DFS requires a valid source. Multi-source requires a non-null source array; an empty source list is accepted. All distances are **edge counts**, not total weights.

Save as **`VisitTimingGraphDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;

public final class VisitTimingGraphDemo {
    record BfsResult(
            List<Integer> order,
            int[] distances,
            int[] parents,
            long enqueues) {}

    record DfsResult(List<Integer> order, int[] parents) {}

    private static final class Frame {
        final int vertex;
        int nextNeighbor;

        Frame(int vertex) {
            this.vertex = vertex;
            this.nextNeighbor = 0;
        }
    }

    private static void validateGraph(int[][] graph) {
        if (graph == null) {
            throw new IllegalArgumentException("Null graph");
        }
        int n = graph.length;
        for (int[] neighbors : graph) {
            if (neighbors == null) {
                throw new IllegalArgumentException("Null adjacency row");
            }
            for (int u : neighbors) {
                if (u < 0 || u >= n) {
                    throw new IllegalArgumentException(
                            "Neighbor outside graph: " + u);
                }
            }
        }
    }

    private static void checkVertex(int n, int v) {
        if (v < 0 || v >= n) {
            throw new IllegalArgumentException("Invalid vertex: " + v);
        }
    }

    // Standard BFS: mark immediately on discovery, before enqueue.
    static BfsResult bfs(int[][] graph, int source) {
        validateGraph(graph);
        int n = graph.length;
        checkVertex(n, source);

        boolean[] seen = new boolean[n];
        int[] dist = new int[n];
        int[] parent = new int[n];
        Arrays.fill(dist, -1);
        Arrays.fill(parent, -1);

        Deque<Integer> queue = new ArrayDeque<>();
        List<Integer> order = new ArrayList<>();

        seen[source] = true;
        dist[source] = 0;
        queue.addLast(source);
        long enqueues = 1L;

        while (!queue.isEmpty()) {
            int v = queue.removeFirst();
            order.add(v);

            for (int u : graph[v]) {
                if (seen[u]) {
                    continue;
                }
                seen[u] = true;      // Before adding to queue.
                dist[u] = dist[v] + 1;
                parent[u] = v;
                queue.addLast(u);
                enqueues++;
            }
        }
        return new BfsResult(
                List.copyOf(order), dist, parent, enqueues);
    }

    // Comparison: skip duplicates on dequeue, but over-enqueue.
    static long countEnqueuesMarkOnDequeue(
            int[][] graph, int source) {
        validateGraph(graph);
        checkVertex(graph.length, source);

        boolean[] seen = new boolean[graph.length];
        Deque<Integer> queue = new ArrayDeque<>();
        queue.addLast(source);
        long enqueues = 1L;

        while (!queue.isEmpty()) {
            int v = queue.removeFirst();
            if (seen[v]) {
                continue; // Must skip before expanding neighbors.
            }
            seen[v] = true;
            for (int u : graph[v]) {
                queue.addLast(u);
                enqueues++;
            }
        }
        return enqueues;
    }

    // Frame stack preserves exact next-edge position of recursive DFS.
    static DfsResult dfsRecursiveOrderWithFrames(
            int[][] graph, int source) {
        validateGraph(graph);
        int n = graph.length;
        checkVertex(n, source);

        boolean[] seen = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        List<Integer> order = new ArrayList<>();
        Deque<Frame> stack = new ArrayDeque<>();

        seen[source] = true;
        order.add(source);
        stack.push(new Frame(source));

        while (!stack.isEmpty()) {
            Frame frame = stack.peek();
            int v = frame.vertex;

            if (frame.nextNeighbor == graph[v].length) {
                stack.pop(); // Equivalent to returning from dfs(v).
                continue;
            }

            int u = graph[v][frame.nextNeighbor];
            frame.nextNeighbor++;

            if (seen[u]) {
                continue;
            }
            seen[u] = true;
            parent[u] = v;
            order.add(u);
            stack.push(new Frame(u));
        }
        return new DfsResult(List.copyOf(order), parent);
    }

    // Multi-source, each distinct source enqueued once.
    static BfsResult multiSourceBfs(
            int[][] graph, int[] sources) {
        validateGraph(graph);
        if (sources == null) {
            throw new IllegalArgumentException("Null sources");
        }
        int n = graph.length;
        for (int s : sources) {
            checkVertex(n, s);
        }

        boolean[] seen = new boolean[n];
        int[] dist = new int[n];
        int[] parent = new int[n];
        Arrays.fill(dist, -1);
        Arrays.fill(parent, -1);

        Deque<Integer> queue = new ArrayDeque<>();
        List<Integer> order = new ArrayList<>();
        long enqueues = 0L;

        for (int s : sources) {
            if (seen[s]) {
                continue;
            }
            seen[s] = true;
            dist[s] = 0;
            queue.addLast(s);
            enqueues++;
        }

        while (!queue.isEmpty()) {
            int v = queue.removeFirst();
            order.add(v);

            for (int u : graph[v]) {
                if (seen[u]) {
                    continue;
                }
                seen[u] = true;
                dist[u] = dist[v] + 1;
                parent[u] = v;
                queue.addLast(u);
                enqueues++;
            }
        }
        return new BfsResult(
                List.copyOf(order), dist, parent, enqueues);
    }

    public static void main(String[] args) {
        // Directed graph; 0→1 appears twice,
        // 2→3→5→2 is a cycle; 6 is isolated.
        int[][] graph = {
            {1, 2, 1}, // 0
            {3, 4},    // 1
            {3, 4},    // 2
            {5},       // 3
            {5},       // 4
            {2},       // 5
            {}         // 6
        };

        BfsResult breadth = bfs(graph, 0);
        System.out.println("BFS order: " + breadth.order());
        System.out.println("BFS distances: "
                + Arrays.toString(breadth.distances()));
        System.out.println("BFS parents: "
                + Arrays.toString(breadth.parents()));
        System.out.println("Mark-on-enqueue enqueues: "
                + breadth.enqueues());
        System.out.println("Mark-on-dequeue enqueues: "
                + countEnqueuesMarkOnDequeue(graph, 0));

        DfsResult depth = dfsRecursiveOrderWithFrames(graph, 0);
        System.out.println("DFS recursive-order frames: "
                + depth.order());
        System.out.println("DFS parents: "
                + Arrays.toString(depth.parents()));

        BfsResult multi = multiSourceBfs(
                graph, new int[] {0, 6, 0});
        System.out.println("Multi-source order: " + multi.order());
        System.out.println("Multi-source distances: "
                + Arrays.toString(multi.distances()));
        System.out.println("Multi-source enqueues: "
                + multi.enqueues());
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac VisitTimingGraphDemo.java
java VisitTimingGraphDemo
~~~

**Exact output (adjacency lists and traversal order as coded):**

~~~text
BFS order: [0, 1, 2, 3, 4, 5]
BFS distances: [0, 1, 1, 2, 2, 3, -1]
BFS parents: [-1, 0, 0, 1, 1, 3, -1]
Mark-on-enqueue enqueues: 6
Mark-on-dequeue enqueues: 11
DFS recursive-order frames: [0, 1, 3, 5, 2, 4]
DFS parents: [-1, 0, 5, 1, 2, 3, -1]
Multi-source order: [0, 6, 1, 2, 3, 4, 5]
Multi-source distances: [0, 1, 1, 2, 2, 3, 0]
Multi-source enqueues: 7
~~~

### Reading the Results

**BFS:** vertices 3 and 4 belong to distance layer 2; vertex 5 belongs to layer 3; vertex 6 is unreachable from source 0, so its distance and parent are -1.

**Enqueue count:** 6 times with mark-on-enqueue; 11 times in the comparison version that only marks on dequeue and checks for duplicates. The comparison does not measure CPU time; it measures the **number of entries placed into the queue** on this exact graph.

**DFS:** order `[0,1,3,5,2,4]` differs from BFS because DFS goes deep via 1→3→5→2 before returning to edge 0→2. DFS parents also differ, and are not meant to optimize edge count.

**Multi-source:** the two actually distinct sources are 0 and 6 (duplicate 0 is skipped). Initial queue is `[0,6]`, so `order` puts 6 right after 0, and every vertex is discovered once.

## 14. Complexity: What Shrinks When Marking Early?

Assume the graph is represented by an adjacency list with V vertices and E edge entries. For an undirected graph stored bidirectionally, E in the formula can be read as the number of **adjacency entries**, roughly twice the undirected edge count.

### Mark-on-Enqueue BFS

- Each vertex is enqueued/dequeued at most once.
- Each adjacency row of a discovered vertex is scanned once.
- Total work is **O(V+E)** including initialization of `seen/dist/parent` arrays for V vertices.
- Auxiliary space: state, distance, parent arrays, and queue, all **O(V)**; if storing traversal order, also O(V).
- Parallel edges increase E and the number of `seen[u]` checks, but **do not increase how many times a vertex is enqueued**.

If only one component is visited, it is more precise to say we scan outgoing edges of reachable vertices while still spending O(V) to allocate/initialize length-V arrays.

### Mark-on-Dequeue with Duplicate Skipping

If each vertex is expanded **only on its first dequeue**, edge scans remain O(E) and overall time usually stays **O(V+E)**. However, every outgoing edge entry from expanded vertices can be enqueued—O(E) entries—raising worst-case queue space to **O(V+E)** in general rather than guaranteeing O(V) queue entries.

For example, with many parallel edges pointing to the same vertex, the queue can accumulate many duplicate entries before any is dequeued. Mark-on-enqueue eliminates this completely.

### DFS Frames

Each vertex is marked and pushed as a frame at most once; each adjacency edge is inspected once; **O(V+E)** time, O(V) auxiliary space for `seen/parent/stack/order`. The stack holds only the **currently open DFS path**, with max depth at most the number of reachable vertices. This is why recursive DFS also uses O(V) stack space in the worst case and risks `StackOverflowError` on very deep paths.

### Adjacency Matrix Representation

If using a V×V matrix and scanning **all V columns** per vertex to find neighbors, traversal can take **O(V²)** instead of O(V+E). Mark-on-enqueue still prevents duplicate insertions, yet **cannot by itself reduce matrix scanning cost** to O(V+E) if the algorithm still inspects every cell of each row.

## 15. Testing and Easily Verified Invariants

A good test suite checks **not only the printed order**, but also fundamental properties:

1. In mark-on-enqueue BFS, **no duplicate vertices** appear in `order`, and `enqueues==order.size()`.
2. The source has `distance[source]=0`, `parent[source]=-1`.
3. Unreachable vertices have `distance[v]=-1` and `parent[v]=-1`.
4. For every reachable vertex v other than source, `parent[v]` has edge `parent[v]→v` in the graph and `distance[parent[v]]+1==distance[v]`.
5. Shortest path lengths are independent of neighbor iteration order, even though parents and discovery order may vary.
6. With DFS frames, `order` has no duplicates; `parent` denotes real edges and the DFS tree matches recursive DFS under the same neighbor order.
7. In multi-source BFS, every distinct source has `distance=0`, each vertex is enqueued at most once, and distances equal the minimum distance across all sources.
8. With self-loops and cycles, algorithms still terminate because `seen` is marked before scheduling.
9. On an edge-less graph, single-source BFS returns one vertex; multi-source returns the distinct sources.
10. For graphs with vertices outside the source's component, BFS does not visit them automatically.

### Independent Oracle for Distances

On small graphs, compute shortest distances via **iterative edge-count relaxation** (using V−1 passes over edges, or Floyd–Warshall for all pairs). Compare BFS's `distance` array against it. For multi-source, initialize all sources to distance 0 and run the relaxation passes. This is a more independent check than running two similar BFS implementations.

### Independent Oracle for DFS Frames

Write a **direct recursive** DFS for small graphs, marking on function entry and iterating edges in `adj[v]` sequentially. Compare **`order` and `parent`** with the frame stack version. Test:
- Tree graphs (no cross edges).
- Graphs with many converging edges.
- Graphs with cycles.
- Two or more parallel edges.
- Self-loops `v→v`.
- Disconnected graphs and arbitrary sources.

### Randomized Test Generation

For V from 1 to 10, generate random adjacency lists (allowing duplicates and self-loops), then:

- Pick a random source s.
- Run mark-on-enqueue BFS, check `order` has no duplicates and enqueue count equals discovered vertex count.
- Compare `distance` with the V−1-pass relaxation oracle.
- Run frame DFS and direct recursive DFS, comparing full `order/parent`.
- Pick a random source set possibly with duplicates, compare `multiSourceBfs` distances against the multi-source oracle.
- Check that the mark-on-dequeue comparison's enqueue count is **at least** mark-on-enqueue's, and confirm the comparison terminates.

**Watch out for zero vertices:** an empty graph is a valid representation of a zero-vertex graph, yet has no valid source for single-source BFS/DFS. The API in the code throws an error on `bfs(empty,0)`; multi-source with empty sources can still return an empty array. This is an **API contract**, not a contradiction with graph theory.

## 16. Common Bugs and Fixes

1. **Marking on dequeue without skipping duplicates:** expands a vertex multiple times; can fail to terminate on cycles.
2. **Not marking `source` before enqueueing:** a self-loop or edge back to `source` can re-enqueue `source`.
3. **Using `visited[v]` instead of `visited[u]` inside the neighbor loop:** marks the wrong vertex instead of the newly discovered one.
4. **Enqueuing first, marking after a long block of work:** other paths could see u as undiscovered; in sequential code, keep them adjacent and mark before enqueue.
5. **Overwriting `parent/distance` when u is already discovered:** corrupts BFS's shortest-path tree.
6. **Dropping all parallel edges because they are "redundant":** reachability may not change, yet the algorithm must handle them properly if present in input.
7. **Not validating edge indices:** `adj[v]` containing negative u or ≥V causes out-of-bounds array access.
8. **Recreating `visited` inside every component loop:** loses prior traversal state and re-expands vertices.
9. **Assuming stack DFS pushing neighbors in reverse always matches recursive DFS:** order and parents can differ due to marking siblings before descending into the first branch.
10. **Marking DFS too late:** a vertex currently on the stack can be re-added around a cycle.
11. **Using a single boolean to detect all cycle types:** directed DFS needs GRAY/BLACK distinction; undirected needs parent handling and possibly edge IDs for parallel edges.
12. **Using BFS on non-uniform weighted graphs and trusting total-weight optimality:** BFS only minimizes edge count when edges have equal weight.
13. **Marking Dijkstra nodes finalized when pushing into the priority queue:** a cheaper path may be discovered afterward.
14. **Saying mark-on-dequeue with skipping always takes exponential time:** false when each vertex expands once; it still typically runs in O(V+E) at higher queue-entry and memory cost.
15. **Ignoring graph representation:** O(V+E) holds for adjacency lists, whereas matrix scans can take O(V²).
16. **Confusing `distance=-1` with a real distance:** `-1` is the "unreachable" sentinel per code contract.
17. **Not distinguishing directed vs. undirected paths:** edge `v→u` does not imply `u→v` in a directed graph.
18. **Using traversal `order` as an optimal path:** `order` is discovery/finish sequence, not the path from source to target; use `parent`.
19. **Needing concurrency control while using unsynchronized booleans:** when multiple threads explore in parallel, check-and-mark must be atomic/synchronized to keep "enqueue once." This lesson covers the sequential version.
20. **Reusing un-reset `seen` across independent traversals:** a new BFS from a different source needs fresh state or a timestamp/generation scheme with clear reset rules.

## 17. Pre-Submission BFS/DFS Checklist

- Is the task **reachability, shortest unweighted path, DFS order, cycle detection**, or another goal?
- Does `visited` mean **discovered** or **finished**?
- Is `source` marked before enqueue/push?
- In BFS, is neighbor u marked **at first discovery**, before enqueue?
- Can a vertex enter the queue/stack **more than once**? If so, is that intentional or a bug?
- If marking on dequeue, do you `continue` immediately upon popping a duplicate?
- Are duplicate edges, self-loops, cycles, and disconnected graphs handled?
- Are `parent[u]` and `distance[u]` written **once upon discovery** in standard BFS?
- Does iterative DFS need to **match recursive DFS order/parent tree**? If so, are you using stack frames or an equivalent mechanism?
- If detecting directed cycles, are GRAY and BLACK distinguished?
- If using a priority queue with weights, are Dijkstra's invariants checked instead of copying BFS rules?
- Have you accurately accounted for **O(V+E)** time and **O(V)** auxiliary space for mark-on-enqueue on adjacency lists?
- Have you independently tested BFS distances and DFS order/parents?
- Are out-of-range indices, empty sources, empty graphs, and bad edges handled according to contract?

**Key takeaway:** for **BFS on unweighted graphs**, marking a vertex **right when placing it in the queue** ensures each vertex is enqueued at most once and first discovery already gives the shortest distance. For **DFS**, marking right when starting exploration prevents loops; to accurately simulate recursion, store **traversal frames and the next neighbor index**. Choosing when to mark must come from the **algorithm's invariants**, never from a rote rule applied blindly to every pending data structure.
