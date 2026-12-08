# Bipartite Graph Check via Coloring — Graph Traversal

A **bipartite graph** is a graph whose vertices can be partitioned into two groups **A** and **B** such that **every edge connects a vertex in A to a vertex in B**. No edge connects two vertices in the same group. An efficient way to test this is **two-coloring via BFS or DFS**: assign each vertex one of two colors, 0 and 1, and require every edge to connect opposite colors.

This problem falls under **graph traversal**. Instead of trying all 2-group assignments (up to 2ⁿ ways), we propagate colors across edges using the rule:

**`color[v] = 1 − color[u]`** when stepping from u to an uncolored v.

If we encounter an edge **(u,v)** whose endpoints have the **same color**, all constraints cannot be satisfied simultaneously and the graph is **not bipartite**.

This lesson focuses on:

- Exact definition for undirected graphs, including **multiple connected components**, isolated vertices, parallel edges, and self-loops.
- Implementing **two-color BFS** and the **DFS** variant.
- Proving equivalence between **2-colorability** and **absence of odd cycles**.
- Returning **two vertex groups** when valid, or **an odd cycle as a certificate** when invalid.
- Standalone **Java 17+ code**, complexity, common mistakes, and brute-force cross-check tests.

## 1. Definition and Input Model

Consider an undirected graph **G=(V,E)** with n vertices and m edges. The graph is **bipartite** if there exist two sets A,B satisfying:

1. **A∩B=∅**.
2. **A∪B=V**.
3. For every undirected edge `{u,v}∈E`, **one endpoint is in A and the other is in B**.

Sets may be empty under the general definition. For example, an **edge-less** graph is bipartite: you can put all vertices in A and none in B. An **empty graph `n=0`** is also bipartite by standard convention.

A corresponding coloring is a function:

**`color: V → {0,1}`**,

such that:

**`color[u] ≠ color[v]`** for every edge `{u,v}`.

Color-0 vertices form A; color-1 vertices form B. Conversely, any A/B partition immediately induces a 0/1 coloring. Thus **"bipartite" and "validly 2-colorable" are equivalent**.

### Basic Examples

Path 1—2—3—4—5:

~~~text
1 -- 2 -- 3 -- 4 -- 5
0    1    0    1    0

A = {1,3,5}
B = {2,4}
~~~

This is bipartite.

Triangle:

~~~text
       1
      / \
     2---3

1 gets color 0.
2 and 3 must both get color 1 because they connect to 1.
Yet edge 2--3 connects two vertices both colored 1.
=> NOT bipartite.
~~~

The deciding factor is not whether total vertex count is even or odd; it is **per-edge constraints** and **odd cycles**.

## 2. Key Theorem: A Graph Is Bipartite If and Only If It Has No Odd Cycles

For an undirected graph, we have the theorem:

**G is bipartite ⇔ G contains no cycle with an odd number of edges.**

Convention: in a graph with self-loops, a self-loop `{u,u}` is a **cycle of length 1** and makes the graph non-bipartite. In a simple graph, the smallest odd cycle has 3 edges (a triangle).

### Forward Direction: Bipartite ⇒ No Odd Cycles

Suppose a valid 0/1 coloring exists. Along any walk, crossing an edge must **flip** the color:

**0 → 1 → 0 → 1 → ...**

Starting at a color-0 vertex and crossing an **odd number of edges** ends at color 1. Yet a cycle returns to the **starting vertex**, which must have color 0. Contradiction. Thus every cycle must have an **even number of edges**.

The same argument applies if starting at color 1.

### Reverse Direction: No Odd Cycles ⇒ 2-Colorable

Consider one connected component. Pick a root r and run BFS, coloring vertices by the **parity of shortest distance from r**:

**`color[u] = dist(r,u) mod 2`**.

If an edge `{u,v}` connects two vertices of the same color, distances from r to u and v have the same parity. Taking the BFS-tree paths to u and v, dropping their common prefix before their **lowest common ancestor (LCA)**, and closing with edge `{u,v}` yields a cycle with an **odd number of edges**. This contradicts the assumption. Therefore no monochromatic edge exists, and the coloring is valid.

This argument applies independently to each connected component.

**Corollary:** whenever BFS/DFS finds an edge connecting two same-colored vertices, besides returning `false`, we can **construct an odd cycle** from parent paths in the traversal tree.

## 3. Coloring BFS: Idea and Invariants

Use array **`color[]`**:

- **−1:** uncolored.
- **0:** side A.
- **1:** side B.

In a new component, arbitrarily pick a root r and assign **`color[r]=0`**. Push r into the FIFO queue.

When popping u from the queue, inspect each neighbor v:

- If **`color[v]=−1`**, assign **`color[v]=1−color[u]`** and push v into the queue.
- If **`color[v]=color[u]`**, a conflict is found: conclude **not bipartite**.
- If **`color[v]≠color[u]`**, this edge is consistent; no color change is needed.

Pseudocode:

~~~text
color[1..n] = -1

for r = 1 .. n:
    if color[r] != -1:
        continue

    color[r] = 0
    queue.push(r)

    while queue not empty:
        u = queue.pop_front()

        for v adjacent to u:
            if color[v] == -1:
                color[v] = 1 - color[u]
                queue.push(v)
            else if color[v] == color[u]:
                return NOT_BIPARTITE

return BIPARTITE
~~~

**The outer `for` loop is mandatory** if the graph may be disconnected. BFS from one vertex does not check other components.

### Crucial Invariant

Once colored, a vertex's color equals the **parity** of its path length in the **BFS tree** from the component root. When crossing an edge from u to unvisited v, coloring v opposite to u keeps the BFS tree edge valid.

Any non-tree edge connecting opposite colors remains consistent. Connecting equal colors makes the constraint unsatisfiable and yields an odd cycle.

### When to Mark Visited

Set `color[v]` right **when pushing v into the queue**, not when popping v. Multiple neighbors of v may try to enqueue it; coloring immediately prevents duplicate enqueues and guarantees each vertex enters the queue at most once.

## 4. Why Must All Connected Components Be Traversed?

Consider a 7-vertex graph with edges:

~~~text
1 -- 2 -- 3       4 -- 5       6       7

Component 1: {1,2,3}
Component 2: {4,5}
Component 3: {6}
Component 4: {7}
~~~

BFS from vertex 1 only colors 1,2,3. Concluding success immediately leaves other components unchecked; another component could easily contain a triangle.

The solution is scanning r from 1 to n. If r is uncolored:

1. Start a new BFS.
2. Assign r color 0.
3. Color every vertex in that component.
4. Once the queue empties, continue searching for remaining uncolored components.

With ascending order in the example, one valid coloring is:

~~~text
color[1..7] = [0,1,0,0,1,0,0]

A = [1,3,4,6,7]
B = [2,5]
~~~

Each component can **simultaneously flip 0↔1** while staying valid, because no edges join distinct components. Hence the returned two groups are **not necessarily unique**.

### Isolated Vertices

A vertex with no neighbors can take color 0 or 1. The demo code assigns 0 when starting its component. An isolated vertex **never breaks bipartiteness**.

### Note on "Both Groups Must Be Non-Empty" Variants

The standard bipartite definition allows an empty group. If a problem requires both A and B to contain at least one vertex, add an **extra output check**; do not silently alter the core definition. For instance, a single-vertex edge-less graph is bipartite, yet cannot be split into **two non-empty groups**.

## 5. Tracing BFS on Even and Odd Cycles

### Even Cycle

~~~text
1 -- 2
|    |
4 -- 3
~~~

Edges: `(1,2),(2,3),(3,4),(4,1)`.

Starting at 1 with color 0:

- Color 2 and 4 with 1.
- From 2 color 3 with 0.
- From 4 see 3 has color 0, opposite to 4's color 1, so valid.

Result:

**`A={1,3}, B={2,4}`**.

### 5-Edge Odd Cycle

~~~text
1 -- 2 -- 3
|         |
5 -------4
~~~

Edges: `(1,2),(2,3),(3,4),(4,5),(5,1)`.

Starting from 1:

- `color[1]=0`.
- `color[2]=color[5]=1`.
- From 2 color 3 with 0.
- From 5 color 4 with 0.
- Inspecting edge `(3,4)`, both have color 0 ⇒ conflict.

The BFS-tree path from 3 back to 1 is `3—2—1`. The path from 1 to 4 is `1—5—4`. Appending edge `4—3` creates:

**`3 → 2 → 1 → 5 → 4 → 3`**,

an odd cycle of **5 edges**.

### Graph with an Odd Cycle in a Later Component

~~~text
1 -- 2      3      4
                    / \
                   5---6      7
~~~

Component `{1,2}` and isolated vertices cause no trouble. Yet triangle `{4,5,6}` makes the **entire graph non-bipartite**. This directly tests scanning unvisited components.

## 6. Certificate When Non-Bipartite: Reconstructing an Odd Cycle

For a YES/NO problem, stopping immediately upon seeing a monochromatic edge suffices. However, when asked to **explain why or print a witness**, returning `false` alone is insufficient. We can construct **an odd cycle** from BFS metadata.

When edge `{u,v}` connects two vertices already sharing the same color, maintain:

- **`parent[x]`:** parent of x in the BFS tree, root has `parent=−1`.
- **`depth[x]`:** number of edges from the BFS root to x.

Vertices u and v belong to the **same component**, since an edge joins them. Their upward parent paths must meet at a **common ancestor**.

### Cycle Construction Algorithm

1. Set `a=u` and `b=v`.
2. While `depth[a]>depth[b]`, append a to the left branch and move `a=parent[a]`.
3. While `depth[b]>depth[a]`, append b to the right branch and move `b=parent[b]`.
4. While `a≠b`, append both a and b to their respective branches and move both up.
5. When `a=b`, that is the lowest common ancestor in the BFS tree; append it once.
6. Reverse the right branch and append it after the left branch, forming simple path **`u ... LCA ... v`**.
7. Append **`u`** at the end to represent the conflict edge **`v→u`** closing the cycle.

Because u and v share the same color, `depth[u]` and `depth[v]` have the same parity. The tree path length between them is:

**`depth[u] + depth[v] − 2×depth[LCA]`**,

an **even number**. Adding conflict edge `u—v` makes the total edge count **odd**.

The tree path through the LCA repeats no vertices; after adding edge `u—v`, we obtain a simple odd cycle (apart from repeating the start vertex at the end to denote a closed cycle).

### Self-Loop

If the edge is `{u,u}`, it directly contradicts `color[u]≠color[u]`. We can output cycle **`[u,u]`**, going from u across **one self-loop** back to u. This is an odd cycle of length 1 in models allowing self-loops.

### Is the Obtained Cycle Guaranteed Shortest?

**Not guaranteed.** BFS uses shortest paths from a **component root**, yet when a conflict is spotted, the cycle built from two parent paths plus one edge is not necessarily the **globally shortest odd cycle**. For problems requiring only a certificate, this O(n+m) algorithm suffices; finding **odd girth** (minimum odd cycle length) is a different problem.

## 7. Java 17+: Complete Coloring BFS and Odd-Cycle Printing Program

The program uses undirected graphs with vertices numbered **1..n** in input and output. Internally it uses **0..n−1** array indices.

`check` returns a record containing:

- **`bipartite`:** true/false.
- **`color`:** internal color array, −1 means unvisited.
- **`groupA/groupB`:** the two vertex groups when valid, sorted by ascending label.
- **`oddCycle`:** one closed odd cycle in 1..n labels when invalid, with the starting vertex repeated at the end.

When not bipartite, the program returns two empty group lists because the partial coloring is **not a valid bipartition**. The `color` array at failure reflects only traversal progress and must not be claimed as a valid bipartition.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BipartiteColoringDemo {

    record Result(boolean bipartite, int[] color,
                  List<Integer> groupA, List<Integer> groupB,
                  List<Integer> oddCycle) {}

    // Input vertices are labeled 1..n. Graph is undirected.
    static Result check(int n, int[][] edges) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> adj = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            adj.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("Invalid edge format");
            }
            int u = edge[0] - 1;
            int v = edge[1] - 1;
            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException("Vertex out of range");
            }

            // Store both directions of each undirected edge.
            // A self-loop only needs one adjacency entry.
            adj.get(u).add(v);
            if (u != v) {
                adj.get(v).add(u);
            }
        }

        int[] color = new int[n];
        int[] parent = new int[n];
        int[] depth = new int[n];
        int[] queue = new int[n];

        Arrays.fill(color, -1);
        Arrays.fill(parent, -1);

        // A new BFS is needed for every uncolored component.
        for (int root = 0; root < n; root++) {
            if (color[root] != -1) {
                continue;
            }

            int head = 0;
            int tail = 0;
            color[root] = 0;
            depth[root] = 0;
            queue[tail++] = root;

            while (head < tail) {
                int u = queue[head++];

                for (int v : adj.get(u)) {
                    if (color[v] == -1) {
                        color[v] = 1 - color[u];
                        parent[v] = u;
                        depth[v] = depth[u] + 1;
                        queue[tail++] = v;
                    } else if (color[v] == color[u]) {
                        return new Result(
                                false, color,
                                List.of(), List.of(),
                                buildOddCycle(u, v, parent, depth));
                    }
                }
            }
        }

        List<Integer> groupA = new ArrayList<>();
        List<Integer> groupB = new ArrayList<>();

        for (int u = 0; u < n; u++) {
            if (color[u] == 0) {
                groupA.add(u + 1);
            } else {
                groupB.add(u + 1);
            }
        }

        return new Result(
                true, color, List.copyOf(groupA),
                List.copyOf(groupB), List.of());
    }

    // Called when color[u] == color[v].
    // Returns a closed odd cycle, with the first vertex repeated.
    private static List<Integer> buildOddCycle(
            int u, int v, int[] parent, int[] depth) {

        if (u == v) {
            return List.of(u + 1, u + 1); // self-loop
        }

        List<Integer> left = new ArrayList<>();
        List<Integer> right = new ArrayList<>();
        int a = u;
        int b = v;

        while (depth[a] > depth[b]) {
            left.add(a + 1);
            a = parent[a];
        }
        while (depth[b] > depth[a]) {
            right.add(b + 1);
            b = parent[b];
        }
        while (a != b) {
            left.add(a + 1);
            right.add(b + 1);
            a = parent[a];
            b = parent[b];
        }

        // a == b is the common ancestor.
        left.add(a + 1);
        Collections.reverse(right);
        left.addAll(right);

        // Close the cycle using the conflict edge (v,u).
        left.add(u + 1);
        return List.copyOf(left);
    }

    static void show(String label, Result answer) {
        if (answer.bipartite()) {
            System.out.println(label + ": YES; A="
                    + answer.groupA() + "; B=" + answer.groupB());
        } else {
            System.out.println(label + ": NO; odd cycle="
                    + answer.oddCycle());
        }
    }

    public static void main(String[] args) {
        show("Path", check(5, new int[][] {
                {1, 2}, {2, 3}, {3, 4}, {4, 5}
        }));

        show("Triangle", check(3, new int[][] {
                {1, 2}, {2, 3}, {3, 1}
        }));

        show("Disconnected", check(7, new int[][] {
                {1, 2}, {2, 3}, {4, 5}
        }));

        show("Even cycle", check(4, new int[][] {
                {1, 2}, {2, 3}, {3, 4}, {4, 1}
        }));

        show("Odd cycle 5", check(5, new int[][] {
                {1, 2}, {2, 3}, {3, 4}, {4, 5}, {5, 1}
        }));

        show("Self loop", check(3, new int[][] {
                {1, 1}, {1, 2}
        }));

        show("Parallel edges", check(2, new int[][] {
                {1, 2}, {1, 2}
        }));

        show("Empty", check(0, new int[][] {}));
    }
}
~~~

Save as **BipartiteColoringDemo.java** with UTF-8 encoding. Compile and run with JDK 17 or newer:

~~~bash
javac -encoding UTF-8 BipartiteColoringDemo.java
java BipartiteColoringDemo
~~~

**Exact Output** of the examples:

~~~text
Path: YES; A=[1, 3, 5]; B=[2, 4]
Triangle: NO; odd cycle=[2, 1, 3, 2]
Disconnected: YES; A=[1, 3, 4, 6, 7]; B=[2, 5]
Even cycle: YES; A=[1, 3]; B=[2, 4]
Odd cycle 5: NO; odd cycle=[3, 2, 1, 5, 4, 3]
Self loop: NO; odd cycle=[1, 1]
Parallel edges: YES; A=[1]; B=[2]
Empty: YES; A=[]; B=[]
~~~

**Why is the output deterministic in these examples?**

- Each component starts at the **smallest-labeled uncolored vertex** due to the ascending root `for` loop.
- Adjacency lists preserve **input edge order**.
- BFS pops nodes in FIFO order; hence parent creation and the conflict edge detected are deterministic for a given input.
- Groups A/B are printed in **ascending vertex label order**, independent of queue pop order.
- Permuting input edge order can output **another valid odd cycle**, which is completely acceptable as long as the new cycle is valid.

## 8. Component-by-Component Program Analysis

### Building the Adjacency List

Each undirected edge `{u,v}` is added to:

- u's adjacency list with v.
- v's adjacency list with u if `u≠v`.

The `u≠v` guard avoids storing a self-loop twice unnecessarily. Storing it twice would still catch the self-loop, yet storing once keeps things simpler.

**Parallel edges** are still added as many times as they appear. Coloring stays valid because checking a consistent edge a second time just observes opposite colors. For graphs with huge numbers of duplicate edges, deduplication can help efficiency depending on cost and data contracts.

### Color Array and Queue

`color` starts at −1; once `r` gets color 0, BFS propagates the opposite color across edges. A vertex is enqueued only when `color` is still −1, so it enters the queue once.

`queue` is an **`int[n]`** array reused across components, resetting `head=tail=0` each time. In any single BFS, enqueued vertices never exceed the component's size and thus never exceed n; the queue cannot overflow on valid input.

### Parent and Depth Arrays

Updated **when first coloring v**, because at that moment u is v's BFS-tree parent. Upward parent paths form a tree without cycles since parents are assigned only for unvisited vertices.

At each component root, `parent[root]=−1` and `depth[root]=0`. When a monochromatic edge `u—v` is found, both belong to the same component, so their parent paths always share an ancestor; `buildOddCycle` walks up to the meeting point without ever stepping past the root.

### Returning Results

When a conflict edge is found:

- `bipartite=false`.
- `groupA/groupB` are empty per API contract.
- `oddCycle` holds **one odd-cycle witness**.

If BFS across all components finishes with no conflict:

- `bipartite=true`.
- Every vertex has color 0 or 1.
- `groupA` and `groupB` form an exact bipartition by the two colors.
- `oddCycle` is empty.

**Record note:** Java records generate accessors such as `answer.bipartite()` and `answer.groupA()`. For `int[] color`, the accessor returns the **array reference**; if a public API requires strict immutability, make defensive copies in constructor/accessor. The demo never mutates returned arrays after `check` and does not rely on array immutability.

## 9. Proof of Correctness for Two-Color BFS

### Lemma 1: If the Algorithm Returns YES, the Graph Is Bipartite

The algorithm only returns YES after traversing **every vertex** of every component. Every vertex has been assigned color 0 or 1.

Consider any edge `{u,v}`. When processing u:

- If v was uncolored, the algorithm assigned `color[v]=1−color[u]`.
- If v was already colored with the same color as u, the algorithm returned NO immediately.
- Since the algorithm returned YES, the same-color case **never occurred** for any edge.

Thus every edge connects opposite colors. The sets of color-0 and color-1 vertices satisfy the bipartite partition definition.

### Lemma 2: If the Algorithm Returns NO, the Graph Is Not Bipartite

The algorithm returns NO only when finding an edge `u—v` with `color[u]=color[v]`. Since colors match **path parity in the BFS tree**, the tree path between u and v has an even number of edges. Adding edge `u—v` forms a cycle with an odd number of edges, or the edge itself is a length-1 self-loop `u=u`.

By the theorem in Section 2, the graph contains an odd cycle and cannot be validly 2-colored.

### Theorem

From the two lemmas:

- YES ⇒ bipartite.
- NO ⇒ not bipartite.

The algorithm always terminates because each vertex is colored/enqueued at most once and every loop scans finite lists. Hence it **correctly decides bipartiteness for every finite undirected graph** under the stated input contract.

The proof does not depend on whether each component root gets color 0 or 1: flipping all colors in one component preserves opposite colors on every edge in that component.

## 10. Time and Space Complexity

Let:

- **`n=|V|`** be the number of vertices.
- **`m=|E|`** be the number of undirected edges (counting parallel edges if given).

With adjacency lists:

- Initializing n lists: **O(n)**.
- Adding each edge to one or two lists: **O(m)**.
- Each vertex enqueued/dequeued at most once: **O(n)**.
- Each adjacency entry scanned at most once when processing its endpoint; roughly **2m** entries for non-loops: **O(m)**.
- On conflict, building an odd cycle via `parent/depth` takes at most **O(n)**.

Total time:

**`O(n+m)`**.

Space:

- Adjacency lists: **O(n+m)**.
- `color`, `parent`, `depth`, `queue`: **O(n)**.
- Vertex groups or witness cycle: **O(n)**.

Total space:

**`O(n+m)`**.

### What If an Adjacency Matrix Is Used?

An adjacency matrix has n×n entries, taking **O(n²)** space; finding neighbors of each u generally requires scanning an entire row, bringing traversal time to **O(n²)** even for sparse graphs.

For edge-list input with large n,m, adjacency lists are usually the better choice for bipartite testing.

### What If Only `true/false` Is Needed?

Storing `parent/depth` or reconstructing a cycle is not required. Only `color` and `queue/stack` are needed; time remains O(n+m) and total space O(n+m) including adjacency lists. If the graph is already provided, auxiliary space for `color` and `queue` is **O(n)**.

## 11. Can DFS Replace BFS?

**Yes.** You can replace the FIFO queue with a LIFO stack or recursion.

The coloring logic remains identical:

~~~text
color[*] = -1

for root:
    if color[root] != -1:
        continue

    color[root] = 0
    DFS(root)

DFS(u):
    for v adjacent to u:
        if color[v] == -1:
            color[v] = 1 - color[u]
            DFS(v)
        else if color[v] == color[u]:
            report conflict
~~~

If using a boolean-returning DFS function:

~~~text
dfs(u):
    for v adjacent to u:
        if color[v] == -1:
            color[v] = 1 - color[u]
            if !dfs(v):
                return false
        else if color[v] == color[u]:
            return false
    return true
~~~

Make sure `false` propagates back up all calls. Also run DFS from **every uncolored component root**.

**YES/NO results of BFS and DFS must agree**, since both check 2-colorability across edges. They may produce **different colors across components** if different roots are picked, or different traversal trees and witness cycles.

### Pros/Cons of Recursive DFS

- Short, readable code when graphs are small or depth is bounded.
- Still O(n+m) complexity.
- However, an n-vertex path graph creates an O(n)-deep call stack, risking **`StackOverflowError` in Java** for large n.

Queue-based BFS avoids recursive call stack overflow. Iterative stack-based DFS avoids it as well.

### Distinguish Two Different Problems

- **Bipartite check:** find a valid 2-coloring; both BFS and DFS work.
- **Shortest distances from a source in unweighted graphs:** BFS has its specific layer-distance property; plain DFS does not guarantee shortest distances.

Even though BFS here also produces `depth` matching shortest distances from each component root, the objective here is **parity and color conflicts**, not computing all-pairs distances.

## 12. Special Edges and Graph Semantics

### Self-Loops

Edge `{u,u}` requires **`color[u]≠color[u]`**, which is impossible. Even a single self-loop suffices to conclude NO, even if all other edges form a bipartite graph.

Some problems define "simple graph" and forbid self-loops in input. If real data may contain self-loops, handle them explicitly instead of silently dropping them, which would yield wrong answers.

### Parallel Edges

Two edges connecting u—v with `u≠v` **do not conflict**: if one edge is satisfied, the other demands the exact same opposite-color condition.

For example, `n=2, E={{1,2},{1,2}}` returns YES with `A={1}, B={2}`. Do not confuse a "2-edge cycle" in some multigraph conventions with an **odd cycle**; length 2 is even.

### Vertices with No Edges

An isolated vertex is its own component. Either color can be assigned; the demo picks 0. When **`n=0` and no edges**, all constraints hold vacuously, yielding YES with two empty groups.

### Undirected or Directed Graph?

This lesson models **every edge as undirected**. If the input consists of **directed arcs** yet the question asks "can vertices be split into two sets so every arc connects different sets?", **ignore arc directions** when checking the two-color condition.

If a problem asks a directed-specific property (e.g., odd directed cycles, DAGs, bipartiteness of two-type arcs...), do not blindly apply the undirected odd-cycle theorem.

For example, arcs **`1→2`, `1→3`, `2→3`** contain no directed cycle, yet ignoring directions yields triangle `1—2—3—1`, so **the arc endpoints cannot be split into two opposite sides**. Having no directed cycles does not imply the underlying undirected graph is bipartite.

### Indexing Conventions

Problems may use `0..n−1` or `1..n`. The demo accepts **1..n** labels and subtracts 1 when building the graph. For `0..n−1` problems, remove the subtraction and adjust printing; mixing them causes off-by-one bugs.

## 13. Applications of Bipartite Checking

### 13.1. Splitting People/Items into Two Groups Under Conflict Constraints

Each vertex is an item; edge `{u,v}` means **u and v must go in different groups**.

If the graph is bipartite, the two color classes give a valid assignment. If not, an odd cycle provides a **contradiction chain**: flipping groups across an odd number of constraints returns to the starting item, demanding it sit in the opposite group from itself.

Examples include splitting teams into two shifts, or separating items into two opposing clusters. Verify the input constraint truly means "different group" rather than "same group" or a complex directed relation.

### 13.2. Checking Cycle Parity

An undirected graph with **no odd cycles** is bipartite. Thus checking bipartiteness **detects the existence of odd cycles** in O(n+m) time without enumerating all cycles.

### 13.3. Foundation for Bipartite Matching

Many **bipartite matching** algorithms assume left and right vertex sets are already known. Coloring supplies this partition when the graph is given purely in undirected form.

However, **bipartite checking** only outputs the two color sets; it **does not find a maximum matching**. Once A/B are found, run a dedicated matching algorithm like augmenting paths or Hopcroft–Karp depending on size.

### 13.4. Counting Colorings When No Vertex Is Fixed

Suppose a bipartite undirected graph has **c connected components**, including isolated vertices. If colors 0/1 are **two distinct labels** and no vertices have fixed colors, each component has **two choices** for its root's color, and all remaining colors in that component are forced by edges.

Hence the number of valid 2-colorings is:

**`2ᶜ`**.

For example, path `1—2—3` is one component: two colorings, `[0,1,0]` and `[1,0,1]`. Adding isolated vertex 4 lets it pick 0/1 independently, totaling `2²=4` colorings.

For empty graph `n=0`, `c=0` and there is **one empty color mapping**, matching `2⁰=1`.

If the problem treats two colorings differing only by **swapping the two color labels globally** as the same unlabeled partition, adjust the counting formula per specification; never assume `2ᶜ` fits every partition-counting phrasing.

## 14. Advanced Problem: Same-Color / Different-Color Constraints

Some problems do not give a plain graph, instead giving relations between u and v:

- **`same(u,v)`:** u and v must have the same color.
- **`different(u,v)`:** u and v must have different colors.

These can be written as XOR equations:

**`color[u] XOR color[v] = p`**,

where `p=0` for **same color**, `p=1` for **different color**.

If all constraints have `p=1`, this reduces directly to bipartite checking.

With both `p=0` and `p=1`, BFS/DFS still works via the general rule:

**`color[v] = color[u] XOR p`** when v is uncolored,

reporting a conflict whenever an already-assigned color violates the equation. For each constraint component, set root color 0 and propagate.

Another technique is **parity DSU** (disjoint set union with parity) to handle constraints arriving incrementally, tracking XOR parity between each vertex and its set representative. DSU is useful when online updates or immediate conflict detection per added constraint are needed.

**Note:** plain DSU without parity cannot test "different color" constraints; you must track even/odd parity relations.

### When Some Vertices Have Fixed Colors

If certain vertices are forced to color 0 or 1, you lose freedom to flip colors arbitrarily per component. Propagate fixed constraints as well; if constraints force conflicting colors in the same component, no solution exists even if the underlying graph is bipartite.

The main code in this lesson solves the standard **no fixed-color** problem.

## 15. Variant: Balancing the Sizes of the Two Groups

A graph may be bipartite yet unable to split into two groups of **equal size** or differing by at most 1.

Each bipartite connected component has two color-class sizes, say `(aᵢ,bᵢ)`. You can:

- Keep the component's coloring: contribute `aᵢ` to A and `bᵢ` to B.
- Flip the component's colors: contribute `bᵢ` to A and `aᵢ` to B.

Balancing group sizes becomes **dynamic programming over the total vertices placed in A** across components, not merely a bipartite check.

For example, a star component with one center and three leaves has class sizes `(1,3)`. The graph is bipartite, yet as a single component it cannot produce `(2,2)` under any valid 2-coloring. By contrast, two components can be flipped relative to each other to balance sizes.

**Key distinction:** "does a valid 2-coloring exist?" differs from "does a valid 2-coloring match specific group sizes?" The second question requires an extra DP/optimization step over components.

## 16. Common Pitfalls

1. **Running BFS/DFS only from vertex 1**, missing other components. Scan all uncolored vertices.
2. **Initializing `color` to 0 instead of −1**, failing to distinguish unvisited from real color 0.
3. **Coloring v the same as u** across an edge; it must be **`1−color[u]`**.
4. **Skipping checks on edges to already-colored vertices**; misses triangles/odd cycles.
5. **Marking v on dequeue instead of enqueue**, letting v enter the queue repeatedly with inconsistent colors.
6. **Forgetting self-loops**, even though `{u,u}` always makes the graph non-bipartite.
7. **Treating parallel edges as an odd cycle**, whereas two parallel edges form a length-2 cycle, which is even.
8. **Confusing odd total vertex count with non-bipartite**; a 5-vertex path is bipartite.
9. **Confusing cyclic graphs with non-bipartite**; a 4-edge cycle is valid.
10. **Thinking bipartite graphs cannot have isolated vertices**; isolated vertices can take either color.
11. **Building one-way adjacency for an undirected graph**, then drawing conclusions without seeing reverse edges.
12. **Inconsistent 0-based vs. 1-based vertex indexing**, causing `ArrayIndexOutOfBoundsException`.
13. **Using recursive DFS on very long paths**, risking `StackOverflowError`.
14. **Confusing an odd-cycle witness with the shortest odd cycle**; the odd cycle found by BFS is not guaranteed shortest.
15. **Counting colorings as `2ⁿ`** instead of using component count, ignoring that edges force colors within each component.
16. **Counting swapping A/B labels as two distinct solutions** when groups are unlabeled.
17. **Concluding a coloring is unique**, even though each component can flip colors.
18. **Applying the undirected cycle theorem to directed cycles** without checking whether the problem examines the underlying graph or directed arcs.
19. **Treating a bipartite check as a matching algorithm**, when no pairs have been matched yet.
20. **Treating partial colors on a NO result as valid groups**, despite at least one edge violating the partition.
21. **Failing to deduplicate or clarify multigraphs** when simple graphs are assumed; code must follow input contract.
22. **Stopping once some vertices are colored before checking all edges**; unchecked edges may conflict.
23. **Ignoring group-size or fixed-color constraints** if the problem adds requirements beyond bipartiteness.
24. **Testing only clean examples, skipping empty graphs and multiple components**, missing edge cases.

## 17. Testing Against Brute Force for Verification

For small graphs `n≤10`, build an **independent oracle**:

1. Iterate through every bitmask from `0` to **`2ⁿ−1`**.
2. Bit `i` indicates color 0/1 of vertex `i`.
3. For each edge `{u,v}`, check `bit[u] != bit[v]`.
4. If some mask satisfies all edges, the graph is bipartite; otherwise not bipartite.

Brute force takes **`O(2ⁿ×m)`**, suitable only for testing small n; never use in production for large n.

Compare two-color BFS against the oracle on diverse graphs:

- Edge-less graphs.
- Long and short paths.
- Binary trees and star graphs (every tree is bipartite).
- Even cycles / odd cycles.
- Two components where the later component has an odd cycle.
- Complete graphs `K₃` (non-bipartite), `K₄` (non-bipartite).
- Complete bipartite graph `K₂,₃` (bipartite).
- Graphs with parallel edges.
- Graphs with self-loops.
- Graphs with edges entered in varied orders.
- Isolated vertices and empty graphs.

If the algorithm returns YES, also verify:

1. Each vertex appears **exactly once** in `groupA` or `groupB`.
2. Every vertex color is 0 or 1.
3. **Every edge** connects opposite colors.
4. `oddCycle` is empty.

If the algorithm returns NO with an odd-cycle certificate:

1. First element equals last element.
2. Edge count in the list is **odd**.
3. Each consecutive vertex pair in the witness is an actual input edge.
4. Apart from the repeated closing vertex, internal vertices do not repeat (for a self-loop, witness is `[u,u]`).
5. No vertices outside `1..n` appear.

### Cases to Watch

| Input | Bipartite? | Reason |
| --- | --- | --- |
| `n=0,m=0` | Yes | No constraints violated |
| `n=1,m=0` | Yes | One isolated vertex |
| `n=1`, edge `(1,1)` | No | Self-loop, odd cycle of length 1 |
| Edge `(1,2)` appears twice | Yes | Repeated different-color constraint, no conflict |
| Path of n vertices | Yes | Alternating colors along path |
| Triangle | No | Odd cycle of length 3 |
| 4-edge cycle | Yes | Even cycle |
| 5-edge cycle | No | Odd cycle of length 5 |
| One component is a triangle, others are trees | No | One bad component fails the whole graph |
| Edge-less graph with 100 vertices | Yes | Every vertex chooses its color freely |

**Testing does not replace proof.** Random tests can miss tricky structures. The core proof of BFS correctness rests on edge-parity propagation and equivalence with having no odd cycles.

## 18. Self-Check Questions

**Question 1.** What does it mean for a graph to be bipartite?  
**Answer:** All vertices can be split into A/B so every edge connects different groups; equivalently, 2-colorable so every edge connects different colors.

**Question 2.** Why must `color[v]=1−color[u]` be assigned when BFS crosses edge `(u,v)` to uncolored v?  
**Answer:** Because the edge forces opposite colors. With colors 0/1, `1−color[u]` computes the opposite color.

**Question 3.** Can you test a disconnected graph with BFS only from vertex 1?  
**Answer:** No. You must launch BFS from every vertex still colored −1 to catch conflicts in other components.

**Question 4.** Is a 5-vertex graph with no edges bipartite?  
**Answer:** Yes. No edge constraints are violated; every vertex can be placed in either side.

**Question 5.** Does a 6-edge cycle make a graph non-bipartite?  
**Answer:** No; an even cycle can be colored with alternating 2 colors.

**Question 6.** Why is a triangle not bipartite?  
**Answer:** Three edges form an odd cycle. Coloring two neighbors of the root the opposite color forces those two vertices to share a color despite having an edge between them.

**Question 7.** Can a self-loop appear in a bipartite graph?  
**Answer:** No, because the vertex would have to differ in color from itself.

**Question 8.** If a graph has two parallel edges connecting 1 and 2, must we conclude NO?  
**Answer:** No. Both demand 1 and 2 have different colors, which is easily satisfied.

**Question 9.** When hitting a same-color edge `u—v` in BFS, what is the parity of the BFS-tree path length between u and v?  
**Answer:** Even, because `depth[u]` and `depth[v]` have the same parity. Adding edge `u—v` forms an odd cycle.

**Question 10.** Are `parent` and `depth` arrays required if only returning `true/false`?  
**Answer:** No. They are for reconstructing the odd-cycle certificate.

**Question 11.** How fast does two-color BFS run on adjacency lists?  
**Answer:** **`O(n+m)`** since each vertex is enqueued once and each adjacency entry is scanned once.

**Question 12.** Can DFS replace BFS for bipartite checking?  
**Answer:** Yes, using the same opposite-color rule and traversing all components. Recursive DFS carries call-stack depth risk.

**Question 13.** Given 4 connected components and a bipartite graph with two distinguishable color labels, how many valid colorings exist if no colors are fixed?  
**Answer:** **`2⁴=16`**.

**Question 14.** If a problem requires both groups to have equal size, is a bipartite check enough?  
**Answer:** Not yet. You must consider flipping component colors and check/DP over group sizes.

**Question 15.** A directed graph has no directed cycles; is its underlying undirected graph guaranteed to be bipartite?  
**Answer:** No. Arcs `1→2,1→3,2→3` form a DAG, yet the underlying undirected graph is a triangle.

## 19. Key Takeaways

**Bipartite checking via coloring** is a direct application of BFS/DFS on undirected graphs:

- Bipartite ⇔ vertices can be colored 0/1 so **every edge connects two different colors**.
- Initialize **`color=−1`**, pick a new root colored 0 for **every connected component**.
- Across an edge to uncolored v, set **`color[v]=1−color[u]`**.
- Finding an edge connecting **two same-colored vertices** ⇒ not bipartite.
- A conflict is equivalent to an **odd cycle**; `parent/depth` can print a cycle certificate.
- One self-loop breaks bipartiteness; parallel edges between two distinct vertices do not conflict.
- Both BFS and DFS are valid; on adjacency lists they run in **`O(n+m)` time**.
- **Matching, group balancing, fixed colors, or same/different constraints** are extensions requiring additional processing.

The guiding mindset is: **every edge carries a "flip color" constraint**. Traversing the graph propagates those constraints across components; an edge demanding two equal colors is a direct witness that no valid bipartition exists.
