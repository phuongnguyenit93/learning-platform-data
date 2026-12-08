# Kosaraju's Algorithm

**Kosaraju's algorithm (Kosaraju–Sharir)** finds **strongly connected components (SCCs)** of a **directed graph**. Two vertices belong to the same SCC when each has a directed path to the other. Kosaraju performs **two DFS passes**: the first records vertex **finish order**, and the second traverses the **transpose graph** (all edges reversed) in decreasing finish order. Each new DFS initiated in the second pass collects **exactly one SCC**.

This algorithm runs in linear time relative to graph size: **O(V+E)** with an adjacency list for V vertices and E edges. It differs from finding connected components in undirected graphs because directed reachability is asymmetric. Nor should SCCs be confused with vertices merely **jointly reachable from one root**.

This lesson belongs to **Graph Structures**. We will cover SCC definitions, the transpose graph, why vertices must be recorded at DFS **finish time**, a two-pass walkthrough, a proof via the **condensation DAG**, a **non-recursive** Java 17+ implementation to reduce stack overflow risk, building the component DAG, complexity, edge cases, applications, and independent verification.

**Goals:** partition SCCs manually, understand finish-time order and the transpose; prove why each second-pass DFS never leaks into another SCC; implement properly including edgeless vertices, adjacency lists, and separate `visited` state per pass; verify outputs via mutual reachability on small graphs.

## 1. What Does Strongly Connected Mean?

In a directed graph `G=(V,E)`, we write `u ⇝ v` when a path **following arrow directions** exists from u to v. Two vertices u,v are **strongly connected** if:

**`u ⇝ v` and `v ⇝ u`.**

A **strongly connected component** is a maximal vertex set under this relation: every pair in the set reaches one another in both directions, and no outside vertex can be added while preserving this property.

"Strong connectivity" is an equivalence relation:

- **Reflexive:** every vertex reaches itself via a length-0 path.
- **Symmetric:** the definition requires both directions.
- **Transitive:** if u reaches v and vice versa, and v reaches w and vice versa, concatenating paths gives u to w and w to u.

Hence SCCs **partition** V: every vertex belongs to **exactly one** SCC, SCCs are disjoint, and their union equals all of V.

### Basic Example

Consider directed edges:

~~~text
0 -> 1 -> 2
^         |
|_________|

2 -> 3 -> 4 -> 5
     ^         |
     |_________|

5 -> 6 <-> 7
~~~

Trace the cycles from the full edge list:

- `0→1, 1→2, 2→0` form SCC **{0,1,2}**.
- `3→4, 4→5, 5→3` form SCC **{3,4,5}**.
- `6→7, 7→6` form SCC **{6,7}**.
- Edges `2→3` and `5→6` go **between** SCCs, with no complete return path merging them.

Result: **[[0,1,2],[3,4,5],[6,7]]** (sorted by vertex ID for readability). A vertex with a self-loop can still be a single-vertex SCC; an isolated vertex is also a single-vertex SCC via a length-0 path.

### Cases Not to Confuse

If only edge `0→1` exists:

- 0 reaches 1, yet 1 cannot reach 0.
- The result must be two SCCs **{0}** and **{1}**, **not {0,1}**.
- *Weak connectivity* ignores edge direction and puts both in one weak component; that is a different definition.

In undirected graphs, every edge can be traversed both ways, so undirected connected components match SCCs if each edge is represented by two opposite arcs; however, Kosaraju is primarily designed for **directed** graphs.

## 2. Why Not Run One DFS and Group All Visited Vertices?

A single DFS from u finds **the set of vertices reachable from u**, without guaranteeing that every vertex in that set can return to u. In `0→1`, DFS from 0 visits both 0 and 1, yet they are not in the same SCC.

A correct but expensive approach is to compute each vertex's reachable set; u,v share an SCC when **both u reaches v and v reaches u**. Running DFS/BFS from every vertex typically costs **O(V(V+E))**.

Kosaraju exploits the inter-SCC structure to avoid repeating traversals from every vertex, needing only **two overall DFS passes**.

## 3. What Is the Transpose Graph?

The **transpose graph** `Gᵀ` has the **same vertex set** as G, with every edge `u→v` in G replaced by **`v→u`** in Gᵀ.

Example:

~~~text
G:                 G^T:
0 -> 1 -> 2        0 <- 1 <- 2
     |                  ^
     v                  |
     3                  3
~~~

Reversing edges neither splits an SCC nor merges SCCs:

**`u⇝v` in G ⇔ `v⇝u` in Gᵀ**.

Thus **two-way** reachability between u,v is preserved, meaning **G and Gᵀ have the exact same set of SCCs**. What changes is the **direction of edges between SCCs**.

### Building the Transpose with Adjacency Lists

If `graph[u]` holds every v with edge `u→v`:

~~~text
for every vertex u:
    for every v in graph[u]:
        transpose[v].add(u)
~~~

With adjacency lists, building the transpose takes **O(V+E)** time and space. Edgeless vertices must still appear in both `graph` and `transpose`; never allocate lists only for vertices seen in edges.

**Caution:** do not "reverse the order of vertices inside each adjacency list" and mistake that for the transpose. You must **reverse the direction of each edge**, adding u to v's list rather than reversing array `graph[u]`.

## 4. The Condensation DAG: Foundation of the Proof

Contracting each SCC into a super-vertex and keeping edge `A→B` whenever G has an edge from a vertex in SCC A to a vertex in SCC B (`A≠B`) produces the **condensation graph**.

The condensation graph is **always a DAG** (*directed acyclic graph*).

**Why?** If SCCs A,B,C,... formed a directed cycle `A⇝B⇝...⇝A` in the condensation graph, all SCCs on that cycle could reach each other in both directions. They would have to be **one larger SCC**, contradicting that we already contracted into maximal distinct SCCs.

For the example in Section 1, the condensation graph is:

~~~text
SCC 0: {0,1,2} -> SCC 1: {3,4,5} -> SCC 2: {6,7}
~~~

In this DAG, a **source SCC** has no incoming edges from other SCCs, and a **sink SCC** has no outgoing edges to other SCCs.

Kosaraju uses **DFS finish order** to select a suitable source SCC of the original graph, so that in the **edge-reversed graph** that SCC cannot escape into another unprocessed SCC. Thus a single DFS on the transpose collects exactly one group.

## 5. First DFS Pass: Record Finish Order, Not Discovery Order

Traverse all vertices of the **original graph G**. When visiting v, DFS follows edges `v→w` to unvisited vertices. Only **after finishing all branches leaving v** do we append v to `finishOrder`.

This produces **DFS postorder**:

~~~text
DFS1(v):
    mark v visited
    for each edge v -> u:
        if u not visited:
            DFS1(u)
    finishOrder.append(v)   // AFTER processing neighbors
~~~

Never record v right upon discovery: that is **preorder**, lacking the finish-time property required by Kosaraju.

### Why Must DFS Start from Every Vertex?

The graph may be disconnected, or have multiple SCCs unreachable from a fixed root. Running one DFS from 0 and stopping can miss vertices unreachable from 0. Therefore:

~~~text
for v from 0 to V-1:
    if v not visited:
        DFS1(v)
~~~

The `finishOrder` list must contain **exactly V vertices**, each appearing once, including isolated vertices and vertices with only incoming edges.

### Hand-Traced Six-Vertex Example

Consider `V={0,1,2,3,4,5}` and edges added in exact order:

`0→1, 1→2, 2→0, 2→3, 3→4, 4→3`.

Vertex 5 is isolated.

Scanning start vertices 0..5 and neighbors in the order above:

- DFS from 0 traverses `0→1→2→3→4`.
- Vertex 4 has no edges to unvisited vertices ⇒ finishes 4.
- Backtracks to 3, 2, 1, 0 ⇒ finishes 3, 2, 1, 0 in turn.
- Vertex 5 is unvisited ⇒ separate DFS finishes 5.

**`finishOrder=[4,3,2,1,0,5]`.**

The order used in pass 2 is **reversed**:

**`[5,0,1,2,3,4]`.**

Explicit numeric entry/exit timestamps are unnecessary; **appending upon finishing** suffices. If using a stack, popping gives decreasing finish order directly.

## 6. Second DFS Pass: Transpose + Decreasing Finish Order

Once `finishOrder` is ready:

1. Build the transpose graph **Gᵀ** (which can be built while reading edges).
2. Use a **fresh** `visited` array, or reset all `visited=false`.
3. Iterate through **`finishOrder` from back to front** (largest finish time first).
4. If the current vertex has not been visited in pass 2, run DFS on **Gᵀ** from it, collecting all reached vertices into **one SCC**.
5. Repeat until the list is exhausted.

Pseudocode:

~~~text
finishOrder = DFS_postorder_on_all_vertices(G)
GT = transpose(G)

clear visited
components = []

for index from finishOrder.size - 1 down to 0:
    start = finishOrder[index]
    if not visited[start]:
        group = DFS_collect_reachable(GT, start, visited)
        components.add(group)

return components
~~~

A common bug is **flipping one piece without flipping the other**:

- Pass 1: **original G**, record finish order.
- Pass 2: **Gᵀ**, iterate **reversed finish order**.

An equivalent variant runs pass 1 on Gᵀ and pass 2 on G using the finish order from Gᵀ. Never blindly reverse the graph on both passes or swap orientation while keeping an unrelated `finishOrder`.

### Tracing the Six-Vertex Example

With `finishOrder=[4,3,2,1,0,5]`, scan `[5,0,1,2,3,4]` on Gᵀ:

- **Start 5:** no arcs, collects SCC **{5}**.
- **Start 0:** in Gᵀ, follows reversed cycle edges among 0,1,2; collects SCC **{0,1,2}**. Cannot reach 3 or 4 because `2→3` in G became `3→2` in Gᵀ.
- **Skip 1,2** as already assigned.
- **Start 3:** traverses 3 and 4 via reversed edges of `3↔4`, collects SCC **{3,4}**.
- **Skip 4** as already processed.

Pass 2 discovers SCCs in order **{5}, {0,1,2}, {3,4}**. If you prefer displaying groups by **smallest vertex**, you can reorder them into:

**`[[0,1,2],[3,4],[5]]`.**

**Note:** DFS discovery order of SCCs and display order do not have to match. Sorting by smallest vertex stabilizes output, yet **sorted IDs are not automatically a topological order** of the SCC DAG.

## 7. Why Does Finish Order Isolate One SCC?

Let `finish(C)` be the **maximum finish time** among vertices in SCC C during pass 1 DFS on G.

Whenever an edge `C→D` exists between two **distinct** SCCs in the condensation graph, we have:

**`finish(C)>finish(D)`.**

Intuition:

- If DFS first touches **C before D**, because vertices in C reach one another and an edge reaches D, DFS can travel from C to D; D finishes before vertices in C finish.
- If DFS touches **D first**, because the condensation DAG has **no return path from D to C**, the DFS starting in D cannot reach C. D finishes first, and a later DFS enters C and finishes later.

Therefore, an SCC with the largest finish time among unprocessed SCCs is a **source SCC of the remaining condensation DAG**: no unprocessed SCC has an edge into it.

In **Gᵀ**, a source SCC of G becomes an SCC with **no outgoing edges** to any other unprocessed SCC. Starting DFS from a vertex in that SCC on Gᵀ:

- Reaches **every vertex of that same SCC**, since reversing edges preserves strong connectivity.
- **Cannot leak into another unprocessed SCC** via an outgoing edge in Gᵀ, since that would correspond to an edge into this SCC in G from an unprocessed SCC.
- May have edges in Gᵀ to an SCC **already processed earlier**, yet `visited` prevents re-collecting them; those edges never merge groups.

Hence one fresh DFS on Gᵀ collects **exactly one SCC**. Removing that SCC and repeating the argument in decreasing finish order extracts all SCCs.

This is the difference between Kosaraju and "grab everything reachable": **the special ordering ensures DFS on the transpose never crosses an unprocessed SCC boundary**.

## 8. Systematic Correctness Proof

**Proposition 1: SCCs remain unchanged when all edges are reversed.** Two vertices u,v share an SCC in G iff both `u⇝v` and `v⇝u` exist. Reversing every edge reverses each path, so both conditions hold identically in Gᵀ.

**Proposition 2: The condensation graph is a DAG.** Any cycle through distinct SCCs would allow components on the cycle to reach each other in both directions and force them into one SCC; contradiction.

**Proposition 3: For every edge `C→D` between distinct SCCs, `finish(C)>finish(D)`.** Proven by considering whether DFS enters C or D first, as in Section 7, relying on the absence of a path from D back to C in the condensation DAG.

**Inductive step for pass 2:** assume prior SCCs were extracted accurately. Pick the unvisited vertex with largest finish time; call its SCC C. By Proposition 3, C has no incoming edges from any **unprocessed** SCC of G. Thus in Gᵀ, C has no outgoing edges to unprocessed SCCs. DFS on Gᵀ starting at C cannot touch any new SCC other than C, while strong connectivity ensures it traverses all of C. It collects C and nothing else.

**Termination:** each collection removes at least one unvisited vertex, and every vertex is visited once in pass 2. Every vertex belongs to one and only one SCC. Induction ensures the output is the true SCC partition of G.

**Algorithmic preconditions:** the graph accurately preserves edge directions; both passes cover all vertices; `finishOrder` is recorded **after leaving a vertex**; edges are reversed between passes.

## 9. Time and Space Complexity

With an adjacency-list representation, V vertices, and E edges:

| Phase | Time | Key auxiliary memory |
|---|---|---|
| Read edges and build G | O(V+E) | O(V+E) |
| Build transpose Gᵀ | O(V+E) | O(V+E) |
| Pass 1 DFS, record finish | O(V+E) | O(V) visited, order, stack |
| Pass 2 DFS on Gᵀ | O(V+E) | O(V) visited/stack/ID |
| Group SCCs and normalize IDs | O(V) | O(V) |
| Build SCC DAG edges | O(E) expected if deduplicating via hash set | O(E) distinct DAG edges |

Total for the **core Kosaraju algorithm**:

**Time `O(V+E)`; memory `O(V+E)`** counting both adjacency lists.

Each vertex is discovered once per pass; each edge is inspected a constant number of times. Recursive DFS can reach call stack depth O(V). The Java code in Section 12 uses an **explicit stack** and edge cursor to record postorder, avoiding `StackOverflowError` on long path graphs while still using O(V) heap memory for the stack.

**Bounds of the presented program:** the code also renumbers IDs so each SCC is displayed by **smallest vertex** using two linear scans without sorting. It uses `LinkedHashSet` to deduplicate inter-SCC edges; hash operations take **expected O(1)** time, keeping total runtime **expected O(V+E)** including DAG display (without claiming worst-case O(1) for all hash sets).

Replacing that with `Collections.sort` inside each group or `TreeSet` for DAG edges adds sorting overhead. That is presentation/deduplication overhead, not intrinsic to Kosaraju.

### Do Not Confuse SCC Count with Vertex Count

The SCC count K satisfies `0≤K≤V`. An acyclic DAG with V vertices has **V singleton SCCs**; a strongly connected directed graph may have just **1 SCC** regardless of how many vertices/edges it has. All isolated vertices form **V singleton SCCs**, not one shared SCC.

## 10. Why Does Iterative DFS Need "Which Edge Is Current"?

A common stack mistake is appending a vertex to `finishOrder` immediately upon popping it from a simple stack. That may reflect **stack pop order simulating BFS/DFS**, not necessarily **when recursive DFS truly finishes all child branches**.

To reproduce postorder accurately, each stack frame must track:

- The vertex v currently being processed.
- The index of the **next unexamined edge** in `graph[v]`.
- Only pop and record `finish(v)` once **all outgoing edges** have been processed.

You can use a `Frame(v,nextIndex)` class, or keep:

- `ArrayDeque<Integer> stack` holding vertices on the active DFS path.
- `int[] nextEdge` holding the next edge index to inspect for each vertex.

In the while loop, peek the top of the stack:

1. If unexamined edges remain, take the next edge, increment `nextEdge[v]`, and push the target if unvisited.
2. If all edges are exhausted, pop `v` and append `v` to `finishOrder`.

Thus `finishOrder` is true DFS postorder in O(V+E) time, not a reversed-discovery heuristic.

### Pass 2 DFS Is Simpler

Pass 2 only needs to **collect reachable vertices** in the transpose; no finish timestamps are needed. A simple stack works, adding a vertex to the group upon popping and marking `visited` **upon pushing** so no vertex is pushed twice.

Every vertex is visited at most once per pass; multiedges only trigger extra loop checks without duplicating vertices in an SCC because `visited` guards them.

## 11. Output Representation and Building the SCC DAG

SCCs are fundamentally **vertex sets**, with no inherent order. Results are commonly represented in two forms:

1. **List of groups:** `[[0,1,2],[3,4,5],[6,7]]`.
2. **Per-vertex ID array:** `componentOf[v]`, e.g. `[0,0,0,1,1,1,2,2]`.

The ID array makes building the condensation graph straightforward: for each edge `u→v` of G:

- If `componentOf[u]==componentOf[v]`, the edge is **internal to an SCC**; add no DAG edge.
- Otherwise, add edge `componentOf[u]→componentOf[v]` to the condensation graph.
- If the original graph has multiple edges between the same two SCCs, deduplicate them when the DAG needs **one representative edge**.

The first DFS tree does not directly yield the DAG; the DAG is derived from the SCC mapping array.

### About SCC Numbering in the Sample Code

SCCs are **renumbered in order of their smallest vertex**. This runs in O(V): scan `v` from `0` to `V−1`, assigning a new ID the first time each SCC is encountered; scan vertices again in ascending order to populate the new groups. This yields:

- Vertices inside each group in **ascending order**.
- Groups listed by **ascending smallest vertex**.
- Consistent IDs across all DAG arcs.

**However, these IDs are not a topological order.** If you need DP on the SCC DAG, run a topological sort such as **Kahn's algorithm** on the condensed DAG. Never assume "smaller ID ⇒ comes first" when IDs were merely normalized for clean display.

### Applications of the Condensation DAG

Once SCCs are contracted, internal cycles collapse into super-vertices and inter-group arcs form a DAG. Many directed graph problems become straightforward:

- Count or locate **source SCCs / sink SCCs** via DAG indegree/outdegree.
- Optimize component weights or paths using DP on the DAG.
- Analyze inter-component reachability without handling internal cycles.
- Decompose dependency graphs into circularly dependent blocks.
- Solve **2-SAT** via an implication graph checking that no variable and its negation **belong to the same SCC**.

## 12. Complete Java 17+ Implementation: Two Non-Recursive DFS Passes

The code below:

- Accepts vertex count `n≥0`, numbered **0..n−1**, and edge array `int[][] edges`. Each edge is `{from,to}` meaning `from→to`.
- Validates `n`, `edges`, each edge, and endpoints. No out-of-bounds access.
- Builds both `graph` and `reverse` while reading edges.
- Pass 1 uses **`stack + nextEdge`** for true finish order.
- Pass 2 traverses the reversed graph in **decreasing finish time**, assigning raw IDs to each SCC.
- Normalizes IDs by smallest vertex using O(V) linear scans without O(V log V) sorting.
- Produces deduplicated DAG edges via `LinkedHashSet` preserving appearance order in `edges`.
- Accepts self-loops, parallel edges, isolated vertices, and empty graphs.

Contract: throws `IllegalArgumentException` on invalid input. Does not mutate the caller's `edges` array. Prints component groups and DAG edges formatted as `fromID->toID`. Groups are numbered for display, **without guaranteeing topological IDs**.

Save as **`KosarajuDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class KosarajuDemo {
    private record Result(
            List<List<Integer>> components,
            List<String> condensationEdges) {}

    static Result findScc(int n, int[][] edges) {
        if (n < 0 || edges == null) {
            throw new IllegalArgumentException("Invalid graph size/edges");
        }

        List<List<Integer>> graph = new ArrayList<>(n);
        List<List<Integer>> reverse = new ArrayList<>(n);
        for (int v = 0; v < n; v++) {
            graph.add(new ArrayList<>());
            reverse.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2
                    || edge[0] < 0 || edge[0] >= n
                    || edge[1] < 0 || edge[1] >= n) {
                throw new IllegalArgumentException("Invalid directed edge");
            }
            int from = edge[0];
            int to = edge[1];
            graph.get(from).add(to);
            reverse.get(to).add(from);
        }

        // Pass 1: finishing order on the ORIGINAL graph.
        boolean[] seen = new boolean[n];
        int[] nextEdge = new int[n];
        List<Integer> finished = new ArrayList<>(n);
        ArrayDeque<Integer> stack = new ArrayDeque<>();

        for (int start = 0; start < n; start++) {
            if (seen[start]) {
                continue;
            }

            seen[start] = true;
            stack.push(start);

            while (!stack.isEmpty()) {
                int v = stack.peek();
                if (nextEdge[v] < graph.get(v).size()) {
                    int to = graph.get(v).get(nextEdge[v]++);
                    if (!seen[to]) {
                        seen[to] = true;
                        stack.push(to);
                    }
                } else {
                    stack.pop();
                    finished.add(v); // POSTORDER, not discovery.
                }
            }
        }

        // Pass 2: reverse finishing order on the TRANSPOSE.
        int[] rawId = new int[n];
        Arrays.fill(rawId, -1);
        int rawCount = 0;

        for (int i = finished.size() - 1; i >= 0; i--) {
            int start = finished.get(i);
            if (rawId[start] != -1) {
                continue;
            }

            rawId[start] = rawCount;
            stack.push(start);

            while (!stack.isEmpty()) {
                int v = stack.pop();
                for (int to : reverse.get(v)) {
                    if (rawId[to] == -1) {
                        rawId[to] = rawCount;
                        stack.push(to);
                    }
                }
            }
            rawCount++;
        }

        // Normalize component IDs by the SMALLEST vertex.
        // This is not necessarily topological SCC order.
        int[] rename = new int[rawCount];
        Arrays.fill(rename, -1);
        int nextName = 0;
        for (int v = 0; v < n; v++) {
            int old = rawId[v];
            if (rename[old] == -1) {
                rename[old] = nextName++;
            }
        }

        List<List<Integer>> groups = new ArrayList<>(rawCount);
        for (int id = 0; id < rawCount; id++) {
            groups.add(new ArrayList<>());
        }

        int[] componentOf = new int[n];
        for (int v = 0; v < n; v++) {
            int id = rename[rawId[v]];
            componentOf[v] = id;
            groups.get(id).add(v);
        }

        List<List<Integer>> immutableGroups = new ArrayList<>();
        for (List<Integer> group : groups) {
            immutableGroups.add(List.copyOf(group));
        }

        // Deduplicated arcs of the condensation DAG.
        Set<String> arcs = new LinkedHashSet<>();
        for (int[] edge : edges) {
            int fromId = componentOf[edge[0]];
            int toId = componentOf[edge[1]];
            if (fromId != toId) {
                arcs.add(fromId + "->" + toId);
            }
        }

        return new Result(
                List.copyOf(immutableGroups),
                List.copyOf(arcs));
    }

    private static void show(String name, int n, int[][] edges) {
        Result result = findScc(n, edges);
        System.out.println(name + ": " + result.components());
        System.out.println(
                name + " condensation: " + result.condensationEdges());
    }

    public static void main(String[] args) {
        show("Chain SCCs", 8, new int[][] {
            {0, 1}, {1, 2}, {2, 0},
            {2, 3}, {3, 4}, {4, 5}, {5, 3},
            {5, 6}, {6, 7}, {7, 6},
            {2, 3}, {7, 7}  // parallel edge and self-loop
        });

        show("DAG", 4, new int[][] {
            {0, 1}, {0, 2}, {1, 3}, {2, 3}
        });

        show("Single SCC", 3, new int[][] {
            {0, 1}, {1, 2}, {2, 0}, {1, 1}
        });

        show("Isolated", 3, new int[][] {
            {0, 0}, {2, 2}
        });

        show("Empty", 0, new int[][] {});
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac KosarajuDemo.java
java KosarajuDemo
~~~

**Expected standard output:**

~~~text
Chain SCCs: [[0, 1, 2], [3, 4, 5], [6, 7]]
Chain SCCs condensation: [0->1, 1->2]
DAG: [[0], [1], [2], [3]]
DAG condensation: [0->1, 0->2, 1->3, 2->3]
Single SCC: [[0, 1, 2]]
Single SCC condensation: []
Isolated: [[0], [1], [2]]
Isolated condensation: []
Empty: []
Empty condensation: []
~~~

### Output Explanation

**Chain SCCs:** three cycles form three SCCs. Edge `2→3` appears twice, yet condensation holds only **one** arc `0->1`. Edge `7→7` is an intra-SCC self-loop, producing no inter-SCC arc. Edge from `{3,4,5}` to `{6,7}` becomes `1->2`.

**DAG:** every vertex is a singleton SCC since no directed cycle exists between two distinct vertices. Condensation arcs mirror the original DAG structure under group IDs.

**Single SCC:** cycle `0→1→2→0` makes all three vertices mutually reachable. Self-loop `1→1` does not change the grouping.

**Isolated:** vertex 1 has no edges; vertices 0 and 2 have only self-loops. No paths connect distinct vertices, yielding three singleton SCCs and an edgeless DAG.

**Empty:** `n=0` with empty `edges` produces 0 SCCs and no condensation arcs; vertex 0 is never accessed.

### Four Code Details to Note

1. **Finish order is true postorder.** The `nextEdge[v]` array guarantees `v` is never popped before exhausting all edges in `graph[v]`.
2. **Transpose is oriented properly:** given `u→v`, the code executes `reverse.get(v).add(u)`.
3. **Raw IDs are assigned on push:** in pass 2, each vertex is pushed once, avoiding duplicates from parallel edges.
4. **ID normalization leaves SCCs unchanged:** it only renames groups for test readability and DAG construction without guaranteeing topological ordering of raw SCC IDs.

## 13. Edge Cases and Important Behaviors

| Scenario | Expected SCCs | Note |
|---|---|---|
| V=0, E=0 | No SCCs | Neither DFS pass runs |
| One vertex, no edges | One SCC `{0}` | Length-0 path is valid |
| One vertex, self-loop | One SCC `{0}` | Self-loop creates no new SCC |
| Two vertices, one edge 0→1 | `{0}`, `{1}` | No path back to 0 |
| Two vertices, both 0→1 and 1→0 | `{0,1}` | Two-way path exists |
| Three-vertex cycle | One 3-vertex SCC | All vertices reach one another |
| Acyclic DAG | Each vertex is an SCC | Condensation is the DAG itself |
| Multiple cycles linked one-way | Multiple SCCs | One-way edges do not merge SCCs |
| Isolated vertices present | Single-vertex SCCs | Do not drop edgeless vertices |
| Parallel edges present | Partition unchanged | Condensation output deduplicates arcs |
| Self-loops present | Do not merge with other vertices | Single-vertex SCC can still have a cycle |
| Only edges pointing opposite to DFS from 0 | Must inspect all vertices | Never stop after one root |
| Very deep graph | Use iterative DFS | Avoid Java recursion stack overflow |
| Endpoint outside `[0,V−1]` | Rejected | Code throws `IllegalArgumentException` |
| Null data, negative n, malformed edge | Rejected | Do not construct graph from bad input |

### Testing Properties

- Sum of all SCC sizes equals **V**.
- Each vertex appears in **exactly one** group.
- Inside a group, every pair is **mutually reachable**.
- Two vertices in different groups cannot simultaneously reach each other in both directions.
- The condensation graph among groups must be **acyclic**.
- Reversing all edges leaves the SCC partition unchanged, even though intermediate DFS order/IDs may differ.
- Adding a self-loop or a duplicate edge leaves SCCs unchanged.
- Empty graphs and isolated vertices must not raise unexpected exceptions.

## 14. Independent Verification via Two-Way Reachability

For small graphs, a straightforward **oracle** computes reachability:

1. From every vertex `s`, run BFS/DFS on G to determine all vertices reachable from `s` (or use **Floyd–Warshall** on a boolean matrix for tiny V).
2. For every `u,v`, check `reach[u][v] && reach[v][u]`.
3. Place `u,v` in the same SCC whenever that holds.
4. Compare normalized group sets with Kosaraju's output, independent of DFS order.

Running BFS from every vertex takes O(V(V+E)) time, yet it is **independent of Kosaraju's finish-time proof**. For `V≤10`, this overhead is tiny and catches bugs effectively.

### Randomized Testing Suggestions

Generate V from 0..10, and for each ordered pair `(u,v)`, randomly decide whether edge `u→v` exists. Allow:

- One-way and two-way edges.
- Self-loops `u→u`.
- Parallel edges.
- Isolated vertices.
- Dense and sparse graphs.

On each trial, compare SCCs against the reachability oracle. Then build the condensation from component IDs, verify **every inter-group edge is represented**, no self-edges appear in the DAG, and all groups can be topologically sorted.

To test **output ordering**, first specify a **normalization rule**. The Java version here sorts groups by smallest vertex via linear scans and keeps group elements ascending. Condensation arc order preserves appearance order in the original edge array rather than enforcing lexicographical sorting.

### Dedicated Oracle for Condensation

Once normalized group IDs are computed, iterate over all edges `u→v`:

- If `componentOf[u]≠componentOf[v]`, the expected DAG arc set must contain that exact ID pair.
- If equal, no inter-SCC edge should appear.
- The DAG arc set contains no duplicates even when parallel edges exist.
- A cycle in the DAG indicates non-maximal SCCs or a condensation bug.

To verify DAG status, run Kahn: compute each component's indegree, extract `indegree=0` groups, and decrement neighbors' indegrees. If fewer than K groups are extracted, the DAG still contains a cycle ⇒ incorrect result.

## 15. Concrete Applications of Kosaraju

### 15.1. Checking If the Entire Graph Is Strongly Connected

If `V>0` and the algorithm returns **a single SCC of size V**, the entire graph is strongly connected. If `V=0`, check the problem's specific convention for "is the empty graph strongly connected."

### 15.2. Graph Condensation to Handle Cycles

A general directed graph may have complex overlapping cycles. Contracting each SCC into one node turns inter-component dependencies into a DAG. You can run topological DP on that DAG, such as finding the maximum-value path when each SCC's weight can be aggregated appropriately.

**Caution:** a path passing through an SCC may visit multiple vertices; whether summing the entire SCC's weight is valid depends on problem constraints (whether vertices/edges may repeat and how points are scored). Never assume SCC contraction allows summing all weights for arbitrary path problems.

### 15.3. The 2-SAT Problem

For each boolean variable x, represent literals x and ¬x as two vertices. Clause `(a∨b)` is equivalent to two implications:

`¬a→b` and `¬b→a`.

A 2-SAT instance is unsatisfiable if any variable x has x and ¬x in the **same SCC** of the implication graph; then each literal implies its opposite, creating a contradiction. If no such variable exists, a satisfying assignment exists, and condensation SCC order determines one.

**Do not** assign true/false using SCC IDs **normalized by smallest vertex**: you need an actual topological/dependency order, not a display index.

### 15.4. Dependency Analysis and State Networks

In task, module, or state dependency graphs, an SCC captures mutually dependent nodes. Contracting SCCs yields a DAG identifying which groups must be treated as single units. In control flow or automata, SCCs reveal regions of states capable of returning to each other.

Do not equate "contains a cycle" with "SCC size > 1": a single-vertex SCC with a **self-loop** also contains a cycle. To check whether an SCC contains a cycle, test `size>1` **or** whether any vertex has a self-loop.

## 16. Comparing Kosaraju and Tarjan

| Criterion | Kosaraju | Tarjan |
|---|---|---|
| Core idea | Two DFS passes with finish order and transpose | Single DFS with discovery index and low-link |
| Time | O(V+E) | O(V+E) |
| Space | O(V+E), needs transpose graph in standard form | O(V+E) including graph, plus stack/low-link |
| Passes | DFS on G then on Gᵀ | One DFS pass on G |
| Auxiliary data | `visited`, finish order, transpose | `index`, `low-link`, `onStack` |
| Proof clarity | Based on SCC DAG and finish times | Based on low-link and component stack |
| Iterative DFS | Relatively straightforward via `nextEdge` | Must simulate low-link updates on return |
| Output SCC order | Depends on pass direction and DFS | Depends on SCC pop order |

Both solve SCCs accurately. Kosaraju has the advantage of being intuitive once the transpose graph is understood; Tarjan avoids building a transpose, though low-link updates are easier to misimplement if unfamiliar.

**Engineering choice:** if both `graph` and `reverse` are already available, Kosaraju is very convenient. If memory for reversed edge lists is tight, consider Tarjan or another single-pass method. Use iterative DFS whenever edge chains can reach hundreds of thousands of vertices and language recursion limits pose a risk.

## 17. Common Pitfalls to Avoid

1. **Using one DFS and grouping all reachable vertices:** one-way reachability is not an SCC.
2. **Confusing SCCs with weak components:** ignoring edge direction produces wrong groupings.
3. **Recording finish on discovery:** that is preorder, unusable in place of postorder.
4. **Using iterative DFS but popping v too early:** fails to reproduce true DFS finish times.
5. **Running DFS only from vertex 0:** misses isolated vertices or unreachable components.
6. **Forgetting to reset `visited` between passes:** pass 2 finds no components because everything is already visited.
7. **Forgetting the transpose:** running pass 2 on G with the wrong order leaks across SCCs.
8. **Reversing adjacency list order instead of edge orientation:** that is not the transpose.
9. **Scanning `finishOrder` front-to-back:** picks the wrong SCC and merges multiple SCCs on Gᵀ.
10. **Reversing the graph before both passes while keeping the original proof:** finish order must align with pass 1's orientation.
11. **Omitting vertices absent from `edges`:** they are still SCCs if V includes them.
12. **Failing to prevent duplicates:** parallel edges can push vertices repeatedly if `visited` is marked too late.
13. **Assuming singleton SCCs are cycle-free:** a vertex with a self-loop is still a singleton SCC.
14. **Assuming printed IDs are topological:** smallest-vertex normalization does not preserve topological order.
15. **Leaving self-edges in the condensation DAG:** intra-SCC edges must not become inter-SCC arcs.
16. **Not deduplicating DAG arcs when single arcs are expected:** multiple original edges can connect the same pair of SCCs.
17. **Counting SCCs as the number of vertices visited in pass 2:** one fresh DFS can collect many vertices.
18. **Using an undirected graph instead of directed G:** turning each edge into two arcs can falsely merge SCCs.
19. **Ignoring stack depth on recursive DFS for huge graphs:** Java may throw `StackOverflowError`.
20. **Believing SCC ordering is unique:** only the partition of sets is unique; numbering and DFS order can vary.

## 18. Checklist for Solving Kosaraju Problems

- Does the problem require **SCCs of a directed graph**, not undirected connected components?
- How are vertices numbered? Are vertices absent from edges included?
- Is every edge `u→v` stored in `graph[u]` and reversed to `v→u` in `transpose[v]`?
- Does pass 1 run DFS across **all vertices**, appending to `finish` only **after processing all outgoing edges**?
- If using iterative DFS, does the stack track the current edge cursor for genuine postorder?
- Does pass 2 use the **transpose** and **decreasing `finishOrder`** with fresh/reset `visited` state?
- Does each pass 2 DFS collect one group, with every vertex appearing in exactly one group?
- Did you distinguish DFS SCC discovery order from **normalized printing IDs**?
- When building the DAG, did you drop intra-SCC edges and deduplicate parallel inter-SCC pairs if required?
- Is the condensation truly a DAG, and will you run topological sort before DP on it?
- Does the complexity account for building transpose, both passes, and auxiliary state as **O(V+E)**?
- Did you avoid excessive recursion depth or pick an iterative implementation for large V?
- Have you tested empty, singleton, self-loop, multi-edge, cyclic, DAG, isolated components, and one-way edges?
- Have you verified small graphs against the **`reach[u][v] && reach[v][u]`** oracle?

**Conclusion:** Kosaraju decomposes a directed graph into SCCs in **O(V+E)** using two DFS passes. Pass 1 on G provides **finish order**, and pass 2 on Gᵀ in decreasing finish order collects **one SCC per new DFS**. Correctness stems from the SCC condensation being a DAG and finish order placing source SCCs of the remaining graph first, preventing pass 2 DFS on the transpose from leaking into another unprocessed SCC. When implementing, pay special attention to **postorder, edge reversal, `visited` reset, and full vertex coverage**.
