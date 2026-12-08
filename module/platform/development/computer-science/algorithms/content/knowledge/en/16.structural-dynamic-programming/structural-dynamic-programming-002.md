# Dynamic Programming on Trees with Subtree-Root States

**Tree dynamic programming (tree DP)** solves problems on tree structures by defining **states at each root vertex of a subtree**, then combining results from the subtrees of adjacent vertices. Instead of enumerating all vertex subsets or independent choices, the algorithm exploits the property that **removing an edge between a vertex and its parent splits the tree into disjoint branches**.

The central problem of this lesson is the **maximum-weight independent set on a tree**: choosing a subset of vertices such that **no two chosen vertices are directly connected by an edge**, maximizing the total weight. At each vertex `u`, we store two states: **taking u** and **skipping u**. From these two values, we derive the answer for the entire tree in **O(n)** time.

This lesson also presents **minimum vertex cover** to illustrate how selection constraints change, explains how to root a tree, perform postorder traversal, prove correctness, reconstruct the chosen vertex set, handle negative weights and forests, avoid common pitfalls, and provides a self-contained Java 17+ program. Extensions show when two states are sufficient and when extra state dimensions are needed.

## 1. From Undirected Trees to Rooted Trees

An **undirected tree** with `n` vertices is a **connected, acyclic** graph. For `n>0`, a tree has exactly `n-1` edges. Between any two vertices, there is a **unique simple path**. These properties make tree DP effective: after choosing a root vertex, every non-root vertex has exactly one parent.

Choose a vertex `root`, typically `0`, to **orient parent–child relationships**:

- `parent[u]`: the parent of `u`; the root itself has no parent.
- `children(u)`: neighbors of `u` excluding its parent.
- `subtree(u)`: the set of vertices consisting of `u` and all of its descendants.
- **Leaf:** a vertex with no children in the chosen rooted tree.
- **Postorder:** processing children before their parent, ensuring child states are already computed when computing the parent.

Example tree with 7 vertices:

```text
                0(4)
              /      \
           1(2)      2(3)
          /    \     /   \
       3(5)  4(1)  5(6) 6(2)
```

Numbers in parentheses are **weights**. The edges are `(0,1),(0,2),(1,3),(1,4),(2,5),(2,6)`.

When rooted at 0, `subtree(1)={1,3,4}` and `subtree(2)={2,5,6}`. These two subtrees are **disjoint**, and there is **no edge** connecting any vertex in subtree 1 to any vertex in subtree 2. If such an edge existed, combining it with the paths through 0 would create a cycle, violating the definition of a tree.

**Choosing a root does not change the undirected problem.** We only use a root to conveniently define and compute the DP. The optimal value for the whole tree is the same regardless of which vertex is chosen as the root; however, the subtree state arrays and the reconstructed solution when multiple optimal answers exist can depend on the root choice and tie-breaking policy.

### Why Not Traverse Every Neighbor as a Child?

The adjacency list of an undirected graph stores edges in **both directions**. When at vertex `u`, the neighbor `parent[u]` is **not in** `children(u)`. If you ignore this and recurse on every neighbor, the algorithm can bounce back to the parent and loop infinitely (`0→1→0→...`).

In an implementation, you must distinguish `v == parent[u]` from true children `v` of `u`. Also, the input must be a **valid tree**; applying the same recurrence to a cyclic graph can yield wrong results because branches are no longer independent.

## 2. Modeling the Maximum-Weight Independent Set Problem

Each vertex `u` is given a weight `w[u]`, which may be negative, zero, or positive. We want a set `S` such that:

1. If `(u,v)` is an edge, **not both** `u∈S` and `v∈S` are allowed.
2. Maximize `sum(w[u])` over `u∈S`.

In this problem, **the empty set is allowed** with total weight **0**. This matters greatly if all weights are negative: picking no vertices beats picking a vertex with a negative weight. If a problem requires **selecting at least one vertex**, you must add a dedicated state or constraint; do not reuse this formula unmodified and silently return 0.

**Independent set** does not mean chosen vertices cannot belong to the same subtree. The forbidden condition is **two directly adjacent vertices**, not any pair connected by a path. In the example tree above, we can simultaneously select root 0 and grandchildren 3, 4, 5, 6, because there are no direct edges between 0 and its grandchildren.

### Why Testing Every Subset Is Poor

There are `2^n` subsets of `n` vertices. Checking all subsets for edge conflicts works for tiny trees but becomes infeasible as `n` grows. Tree DP summarizes a subtree into **two values** representing the two states that affect the parent: whether the subtree root is **taken** or **skipped**.

We do not need to store full vertex selections inside every DP state; when **reconstruction** is needed, we can walk top-down from the root using the computed state arrays and the parent's selection decision.

## 3. Two States at Each Subtree Root

For vertex `u`, define:

- **`take[u]`**: maximum total weight of an independent set **contained entirely in subtree(u)**, given that **u must be taken**.
- **`skip[u]`**: maximum total weight of an independent set **contained in subtree(u)**, given that **u must not be taken**.

Both are **conditional** results. They are not two separate answers for the whole tree. After processing all vertices, the answer is:

`answer = max(take[root], skip[root])`.

### Case: Taking u

If u is taken, **none of its direct children v may be taken**, because `(u,v)` is an edge. However, inside v's subtree we can still select **grandchildren** or other descendants not directly adjacent to u. The optimal result in v's branch when v is excluded is `skip[v]`. Since subtrees of different children have no cross-edges, we sum them independently:

```text
take[u] = w[u] + SUM(skip[v])
                 for all v in children(u)
```

Do not mechanically replace `skip[v]` with 0. Skipping v **does not mean** discarding v's entire subtree: descendants of v can still yield positive weight.

### Case: Skipping u

If u is skipped, each child v **may either be taken or skipped**, as long as the choice within v's own subtree is independent. Since there are no edges between different child subtrees, each branch can be optimized independently:

```text
skip[u] = SUM(MAX(take[v], skip[v]))
                 for all v in children(u)
```

**Key insight:** `take[u]` requires **`skip[v]`**, whereas `skip[u]` requires **`max(take[v],skip[v])`**.

### Leaves and Base Conditions

If u is a leaf, `children(u)` is empty, and an empty sum is 0. Hence:

```text
take[u] = w[u]
skip[u] = 0
```

For a single-vertex tree with weight 7, the answer is `max(7,0)=7`. If the weight is -5, the answer is `max(-5,0)=0` and the empty set is chosen.

**This is not a single-branch DP.** The formula uses **SUM over all children**, because an independent set can choose vertices across **multiple branches**. Maximum path or tree diameter problems use different combination rules and must not be confused with this.

## 4. Hand Trace on the 7-Vertex Tree

Using the tree from Section 1 with weights:

```text
w[0]=4
w[1]=2, w[2]=3
w[3]=5, w[4]=1, w[5]=6, w[6]=2
```

Compute states from **leaves up to the root**:

| Vertex | Children | take[u] | skip[u] | Explanation |
| ---: | --- | ---: | ---: | --- |
| 3 | None | 5 | 0 | Leaf. |
| 4 | None | 1 | 0 | Leaf. |
| 5 | None | 6 | 0 | Leaf. |
| 6 | None | 2 | 0 | Leaf. |
| 1 | 3,4 | `2+0+0=2` | `max(5,0)+max(1,0)=6` | Skip 1 to take both 3 and 4. |
| 2 | 5,6 | `3+0+0=3` | `max(6,0)+max(2,0)=8` | Skip 2 to take 5 and 6. |
| 0 | 1,2 | `4+6+8=18` | `max(2,6)+max(3,8)=14` | Take 0 to get 18. |

Answer:

```text
answer = max(take[0], skip[0])
       = max(18, 14)
       = 18
```

An optimal vertex set is **`{0,3,4,5,6}`**, with total weight `4+5+1+6+2=18`. No two chosen vertices are adjacent: vertex 0 is only adjacent to 1 and 2, and grandchildren 3, 4, 5, 6 are only adjacent to their parents.

**A case where the root is not taken:** keep the same tree structure and change weights to `[1,10,9,1,1,1,1]`. Then:

- `take[1]=10`, `skip[1]=1+1=2`.
- `take[2]=9`, `skip[2]=1+1=2`.
- `take[0]=1+2+2=5`, `skip[0]=10+9=19`.

The answer is 19, choosing **`{1,2}`** and skipping root 0. Tree DP does not assume the root must be taken; both root states must be evaluated.

## 5. Postorder Pseudocode and Proof of Correctness

The first step is to **root the tree** to establish parent–child relationships. Then traverse in **postorder** (every child before its parent) and compute the two states.

```text
ALGORITHM MAX_WEIGHT_INDEPENDENT_SET_TREE(tree, weights, root)
    REQUIRE tree is connected and acyclic
    REQUIRE each vertex has a weight

    parent, postorder <- ROOT_AND_POSTORDER(tree, root)

    FOR EACH u IN postorder DO
        take[u] <- weights[u]
        skip[u] <- 0

        FOR EACH v IN children(u) DO
            take[u] <- take[u] + skip[v]
            skip[u] <- skip[u] + MAX(take[v], skip[v])
        END FOR
    END FOR

    RETURN MAX(take[root], skip[root])
END ALGORITHM
```

**Processing invariant:** before computing a vertex u, for **every child v of u**, both `take[v]` and `skip[v]` are already exact for the entire `subtree(v)`. Postorder ensures children are evaluated before their parent.

### Proof by Induction on Subtree Size

**Base case:** for a leaf u, there are only two choices: take u to get `w[u]`, or skip u to get 0. Thus `take[u]=w[u]` and `skip[u]=0` are exact.

**Inductive hypothesis:** the states of all smaller subtrees than `subtree(u)`, in particular the subtrees of children v, have been computed optimally by definition.

**Inductive step:**

- **If u must be taken:** every child v must be excluded due to edge `(u,v)`. Child branches are disjoint with no cross-edges, so choosing the optimal `skip[v]` in each branch and adding `w[u]` is valid and cannot be beaten by any other valid choice. This matches `take[u]`.
- **If u must be skipped:** each child v may independently be taken or skipped. For each branch, the optimal value is `max(take[v],skip[v])`; summing these values causes no conflicts across branches. This matches `skip[u]`.

The two cases cover all independent sets of `subtree(u)`, so both states are optimal. At the root, every independent set either takes the root or skips it; taking the maximum gives the optimal answer for the whole tree.

**Termination:** the tree is finite and acyclic, each vertex enters the traversal once, and each edge is inspected a finite number of times. When processing in postorder, a parent's state never triggers recomputation of a child's state.

### Complexity

With n vertices and n-1 edges:

- Building adjacency list: **O(n)** time/space.
- Building parent and parent-before-child order: **O(n)**.
- Iterating in **reverse parent-before-child order** to compute DP: each vertex and edge is processed O(1) times, so **O(n)**.
- The `take` and `skip` arrays plus parent/order: **O(n)** space.
- Reconstructing the selection from root down to children: **O(n)** time and O(n) space for the selection flags/result list.

Total time **O(n)** and space **O(n)** for the version storing full arrays and adjacency lists. Tree depth can be up to n; a **recursive DFS** version risks stack overflow on a very long path. Therefore, the Java program below builds the order iteratively and computes DP in **reverse order**, avoiding reliance on the JVM call stack.

## 6. Building Postorder Safely with Iterative Traversal

In a tree, we can obtain an order where **every parent appears before its children**, such as from BFS starting at the root:

```text
parent[root] <- NONE
order <- empty
queue <- [root]

WHILE queue not empty DO
    u <- POP_FRONT(queue)
    APPEND u TO order

    FOR EACH neighbor v OF u DO
        IF v = parent[u] THEN CONTINUE END IF
        REQUIRE v has not been discovered before
        parent[v] <- u
        PUSH_BACK(queue, v)
    END FOR
END WHILE
```

Because `parent[v]` is set when v is discovered from u, every vertex is appended **after its parent**. Thus, iterating `order` **from back to front** places every child v **before its parent u** during DP evaluation—which is sufficient for the recurrence without needing a traditional recursive DFS postorder.

**Note:** if you run BFS on a graph with cycles, extracting a spanning tree and dropping remaining edges does **not** solve the independent set problem on the original graph. In tree DP problems, you must **verify the tree assumption** or ensure the problem guarantees it. The Java program performs basic validation: `n-1` edges, valid indices, no self-loops, no vertex discovered twice through different edges, and all vertices visited.

### Empty Tree, Single Vertex, and Forests

- **n=0:** no vertices; by convention the empty set is valid so the maximum total weight is **0**.
- **n=1:** take the vertex if its weight is **positive**, skip if zero or negative, since the Java code's tie-break prefers **skipping on ties**.
- **Forest:** multiple disconnected tree components with no edges between them. Tree DP can be run **independently on each component**, then the optimal values summed. Never run a function requiring a single connected tree and silently ignore other components.
- **Cyclic graph:** no longer simple tree DP; maximum-weight independent set on general graphs is much harder. Never apply the two-state recurrence if two branches are linked by an edge.

## 7. Reconstructing the Selected Vertex Set Instead of Only the Total

If only the **maximum total weight** is needed, `max(take[root],skip[root])` suffices. If the problem asks for the **list of chosen vertices**, we can traverse **top-down from the root** after computing both arrays:

1. If **the parent of u was chosen**, u **must be skipped**.
2. If **the parent was not chosen**, take u when `take[u] > skip[u]`; otherwise skip u.
3. When `take[u] == skip[u]`, both choices are optimal; for deterministic output, this example **prefers skipping u**.
4. Continue applying the rule to all children v, passing down whether "u was selected".

Pseudocode:

```text
ALGORITHM RECONSTRUCT(root, parent, take, skip)
    chosen <- empty set
    stack <- [(root, parentSelected=false)]

    WHILE stack not empty DO
        (u, parentSelected) <- POP(stack)

        IF parentSelected THEN
            selectU <- false
        ELSE
            selectU <- (take[u] > skip[u])
        END IF

        IF selectU THEN ADD u TO chosen END IF

        FOR EACH child v OF u DO
            PUSH(stack, (v, parentSelected=selectU))
        END FOR
    END WHILE

    RETURN chosen
END ALGORITHM
```

**Why is reconstruction valid?** If u was selected, every child is forced into `skip[v]`; the algorithm passes `selectU=true` to enforce this. If u was not selected, each child is free to pick its better branch. On ties, choosing to skip still achieves the same optimal value. Hence every downward decision matches the computed optimal states.

**Storing a 2D choice table is unnecessary** for this two-state problem: `take/skip` plus the parent's selection boolean suffice for reconstruction. However, in more complex tree DP problems that distribute a budget across multiple children, you may need to store **optimal merge choices** or recompute them during reconstruction.

Note: the **number of vertices** in a solution does not correspond to total **weight**. A smaller set of heavy vertices can beat a larger set of light vertices.

## 8. Comparison Problem: Minimum Vertex Cover on a Tree

A **vertex cover** is a set of vertices `S` such that **every edge** has **at least one endpoint** in S. The goal is the **fewest vertices**, not the largest weight sum. This is a different problem, yet it also requires only two states at each subtree root.

Define:

- `cover1[u]`: minimum number of vertices needed to cover all edges **inside subtree(u)**, when **u must be taken**.
- `cover0[u]`: minimum number of vertices needed to cover all edges inside subtree(u), when **u must be skipped**.

For each child v, edge `(u,v)` must have at least one endpoint chosen:

**If u is taken**, edge `(u,v)` is already covered, so v may be either taken or skipped:

```text
cover1[u] = 1 + SUM(MIN(cover0[v], cover1[v]))
                         for v in children(u)
```

**If u is skipped**, **every direct child v must be taken** to cover edge `(u,v)`:

```text
cover0[u] = SUM(cover1[v])
                 for v in children(u)
```

For a leaf u, `cover0[u]=0` and `cover1[u]=1`. The answer is `min(cover0[root],cover1[root])`.

**Notice the swapped min/max and constraint roles:** independent set **forbids** taking both endpoints of an edge and maximizes weight; vertex cover **requires** taking at least one endpoint and minimizes count. The two-state skeleton is similar, but **the transitions differ**.

For the 7-vertex tree in Section 1, choosing `{1,2}` is a 2-vertex cover: edges from 0 to 1,2 are covered; edges from 1 to 3,4 are covered; and edges from 2 to 5,6 are covered. All edges cannot be covered by a single vertex because no vertex touches every edge. Thus the minimum vertex cover has size **2**.

**Theoretical relationship:** on any undirected graph, the complement of an **independent set** is a **vertex cover** and vice versa. Hence `maximum independent set cardinality + minimum vertex cover cardinality = n` when both measure **vertex count**. Never directly compute maximum weighted independent set as `n - minCover`: that relation holds only for **unweighted** independent set (every vertex has weight 1) and unweighted vertex cover.

## 9. Java 17+: Iterative Tree DP with Reconstruction and Vertex Cover

The program below:

- Uses an **adjacency list** for an undirected tree numbered `0..n-1`.
- Roots nonempty trees at 0, building `parent[]` and `order[]` via a single BFS-style scan.
- Processes `order[]` in reverse to compute `take[u]` and `skip[u]` across all subtrees.
- Reconstructs the solution using an **explicit stack** instead of recursion, returning chosen vertices in increasing index order.
- Computes **unweighted minimum vertex cover** with its own two states for comparison.
- Rejects non-trees, out-of-range endpoints, self-loops, and duplicate edges that reveal cycles.
- Uses `Math.addExact` to detect `long` overflow when summing weights; if weights or sums can exceed `long`, a wider type or `BigInteger` is required.

Create **`SubtreeRootDpDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class SubtreeRootDpDemo {
    record RootedTree(List<List<Integer>> adj,
                      int[] parent, int[] order) {}

    record IndependentSet(long weight, List<Integer> vertices) {}

    private static RootedTree rootTree(int n, int[][] edges) {
        if (n <= 0) {
            throw new IllegalArgumentException("Tree must be nonempty");
        }
        Objects.requireNonNull(edges, "edges");
        if (edges.length != n - 1) {
            throw new IllegalArgumentException("Expected n-1 edges");
        }

        List<List<Integer>> adj = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            adj.add(new ArrayList<>());
        }
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("Invalid edge");
            }
            int u = edge[0];
            int v = edge[1];
            if (u < 0 || u >= n || v < 0 || v >= n || u == v) {
                throw new IllegalArgumentException("Invalid endpoint");
            }
            adj.get(u).add(v);
            adj.get(v).add(u);
        }

        int[] parent = new int[n];
        Arrays.fill(parent, -2); // -2 = undiscovered.
        parent[0] = -1;          // Root has no parent.
        int[] order = new int[n];
        int head = 0;
        int count = 1;
        order[0] = 0;

        // order acts as both traversal list and BFS queue.
        while (head < count) {
            int u = order[head++];
            for (int v : adj.get(u)) {
                if (v == parent[u]) {
                    continue;
                }
                if (parent[v] != -2) {
                    throw new IllegalArgumentException(
                            "Cycle or duplicate edge");
                }
                parent[v] = u;
                order[count++] = v;
            }
        }

        if (count != n) {
            throw new IllegalArgumentException("Disconnected graph");
        }
        return new RootedTree(adj, parent, order);
    }

    public static IndependentSet maxWeightIndependentSet(
            long[] weights, int[][] edges) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(edges, "edges");
        int n = weights.length;
        if (n == 0) {
            if (edges.length != 0) {
                throw new IllegalArgumentException("Edges without nodes");
            }
            return new IndependentSet(0L, List.of());
        }

        RootedTree tree = rootTree(n, edges);
        int[] parent = tree.parent();
        int[] order = tree.order();
        List<List<Integer>> adj = tree.adj();

        long[] take = new long[n];
        long[] skip = new long[n];

        // Every child appears AFTER its parent in order.
        for (int i = n - 1; i >= 0; i--) {
            int u = order[i];
            long includeU = weights[u];
            long excludeU = 0L;

            for (int v : adj.get(u)) {
                if (parent[v] == u) {
                    includeU = Math.addExact(includeU, skip[v]);
                    excludeU = Math.addExact(excludeU,
                            Math.max(take[v], skip[v]));
                }
            }
            take[u] = includeU;
            skip[u] = excludeU;
        }

        // Reconstruct solution; on ties, prefer skipping u.
        boolean[] chosen = new boolean[n];
        int[] stack = new int[n];
        boolean[] parentChosen = new boolean[n];
        int size = 0;
        stack[size] = 0;
        parentChosen[size++] = false;

        while (size > 0) {
            size--;
            int u = stack[size];
            boolean forceSkip = parentChosen[size];
            boolean selectU = !forceSkip && take[u] > skip[u];
            chosen[u] = selectU;

            for (int v : adj.get(u)) {
                if (parent[v] == u) {
                    stack[size] = v;
                    parentChosen[size++] = selectU;
                }
            }
        }

        List<Integer> vertices = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            if (chosen[u]) {
                vertices.add(u);
            }
        }

        return new IndependentSet(
                Math.max(take[0], skip[0]),
                List.copyOf(vertices));
    }

    public static int minimumVertexCover(int n, int[][] edges) {
        Objects.requireNonNull(edges, "edges");
        if (n == 0) {
            if (edges.length != 0) {
                throw new IllegalArgumentException("Edges without nodes");
            }
            return 0;
        }

        RootedTree tree = rootTree(n, edges);
        int[] parent = tree.parent();
        int[] order = tree.order();
        List<List<Integer>> adj = tree.adj();

        int[] cover0 = new int[n];
        int[] cover1 = new int[n];

        for (int i = n - 1; i >= 0; i--) {
            int u = order[i];
            int withoutU = 0;
            int withU = 1;

            for (int v : adj.get(u)) {
                if (parent[v] == u) {
                    withoutU = Math.addExact(withoutU, cover1[v]);
                    withU = Math.addExact(withU,
                            Math.min(cover0[v], cover1[v]));
                }
            }
            cover0[u] = withoutU;
            cover1[u] = withU;
        }
        return Math.min(cover0[0], cover1[0]);
    }

    private static void display(
            String name, long[] weights, int[][] edges) {
        IndependentSet result =
                maxWeightIndependentSet(weights, edges);
        System.out.println(name + "=" + result.weight() +
                " nodes=" + result.vertices());
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0, 1}, {0, 2}, {1, 3}, {1, 4},
            {2, 5}, {2, 6}
        };

        display("main", new long[]{4, 2, 3, 5, 1, 6, 2},
                edges);
        System.out.println("cover=" + minimumVertexCover(7, edges));

        display("rootSkipped", new long[]{1, 10, 9, 1, 1, 1, 1},
                edges);

        int[][] pathEdges = {{0, 1}, {1, 2}, {2, 3}};
        display("path", new long[]{5, 1, 4, 3}, pathEdges);

        int[][] negativeEdges = {{0, 1}, {1, 2}};
        display("negative", new long[]{-5, -2, -7},
                negativeEdges);

        display("single", new long[]{7}, new int[0][]);
        System.out.println("singleCover=" +
                minimumVertexCover(1, new int[0][]));

        display("empty", new long[0], new int[0][]);
        System.out.println("emptyCover=" +
                minimumVertexCover(0, new int[0][]));

        display("tie", new long[]{0, 0}, new int[][]{{0, 1}});
        System.out.println("tieCover=" +
                minimumVertexCover(2, new int[][]{{0, 1}}));
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac SubtreeRootDpDemo.java
java SubtreeRootDpDemo
```

**Exact output:**

```text
main=18 nodes=[0, 3, 4, 5, 6]
cover=2
rootSkipped=19 nodes=[1, 2]
path=9 nodes=[0, 2]
negative=0 nodes=[]
single=7 nodes=[0]
singleCover=0
empty=0 nodes=[]
emptyCover=0
tie=0 nodes=[]
tieCover=1
```

### Reading the Results

- `main`: chooses root 0 and grandchildren 3, 4, 5, 6, total 18. Children 1 and 2 are skipped because they touch the root.
- `cover=2`: choosing vertices 1 and 2 covers all edges; this is a **different** problem from maximum-weight independent set.
- `rootSkipped`: vertices 1 and 2 have weights 10 and 9; skip root 0 to reach 19.
- `path`: on path `0—1—2—3`, choosing vertices 0 and 2 yields `5+4=9` with no adjacent pair.
- `negative`: all weights are negative; the empty set has weight 0, beating any nonempty set.
- `single`: single-vertex tree with weight 7 picks that vertex. No edges exist to cover, so `singleCover=0`.
- `empty`: an empty tree by convention has no edges and optimal independent set total 0.
- `tie`: two vertices of weight 0 have multiple optimal choices summing to 0; because the code **skips on ties**, it returns the empty set. A one-edge tree still needs at least one vertex to cover the edge, so `tieCover=1`.

**Limitations:** the code assumes **a single connected tree**, not an arbitrary graph. For `n=0`, it returns an empty result by convention. `long` weights may be negative; therefore `-1` must not be used as an uncomputed sentinel. `Math.addExact` detects overflow instead of silently producing a wrong sum; do not catch it and pretend an answer was found.

**Memory:** adjacency list, `parent`, `order`, state arrays, and the reconstruction stack all take O(n). There is no recursion over tree height, avoiding call-stack overflow on very long path trees, though linear heap memory is still required for large n.

## 10. Tree DP Problems Sharing the Same Combination Pattern

The two take/skip states form a **pattern**. Depending on the constraints, the state needed at each subtree root can differ:

| Problem | State at u | How children combine |
| --- | --- | --- |
| Max-weight independent set | `take[u]`, `skip[u]` | Take u ⇒ all children skipped; skip u ⇒ children optimize freely. |
| Minimum vertex cover | `cover1[u]`, `cover0[u]` | Take u ⇒ children free; skip u ⇒ must take all children. |
| Count valid 2-colorings | Count when u has color 0/1 | Multiply child counts for allowed colors. |
| Count independent sets | `ways1[u]`, `ways0[u]` | `ways1[u]=∏ways0[v]`; `ways0[u]=∏(ways0[v]+ways1[v])`. |
| Longest downward path / diameter | Best downward branch length from u | Pick one or two best branches, do not blindly sum all branches. |
| Tree knapsack | `dp[u][k]` with budget/node count k | Merge children via knapsack convolution, often exceeding O(n). |

**Example: counting independent sets:** if weights do not matter and we want to **count** all independent sets in a tree, including the empty set, we can define:

```text
waysTake[u] = PRODUCT(waysSkip[v])
                     over all children v

waysSkip[u] = PRODUCT(waysTake[v] + waysSkip[v])
                     over all children v

answer = waysTake[root] + waysSkip[root]
```

A leaf has `waysTake=1` and `waysSkip=1`, since each state has one choice in a single-vertex tree (take or skip). For a single-edge tree, the count is 3: `{}`, `{u}`, `{v}`. If an answer modulo `M` is required, perform **every addition and multiplication** modulo `M` properly. For exact counts on large trees, standard integer types can overflow and require special handling.

This shows that the **subtree-root structure** stays the same, while the combining algebra can be **max/sum**, **min/sum**, or **sum/product**. Never copy formulas from an optimization problem to a counting problem without updating the state semantics.

## 11. Rerooting and When Subtree States Are Not Enough

The formulas above compute an answer for **the whole tree with one fixed root**. If a problem asks for the **answer when each vertex is treated as the root** or **the sum of distances from every vertex to all other vertices**, states holding only contributions from the **subtree below** are insufficient. We must pass information from the **parent and sibling branches** into each vertex.

**Rerooting DP** typically involves:

1. A **postorder** pass computing contributions from subtrees.
2. A **preorder** pass pushing contributions "from outside the subtree" down to each child.
3. Combining contributions from all directions to get the result for each root.

For example, to compute `sumDistance[u]`, the sum of distances from u to all vertices in an n-vertex tree, we can track `size[u]` (subtree size) and use the rerooting relation:

```text
sumDistance[child] =
    sumDistance[parent] + n - 2 * size[child]
```

Moving the root across one edge decreases distances to the `size[child]` vertices inside the child's subtree by 1, while increasing distances to the `n-size[child]` vertices outside it by 1. Thus the net change is `(n-size[child])-size[child]=n-2*size[child]`.

This is an **extended example** of tree-structure DP, not the formula for maximum-weight independent set. For maximum-weight independent set when only **one tree-wide answer** is needed, one root and two states per vertex suffice; rerooting is unnecessary.

### When More States Are Required

Two take/skip states suffice only because **the subtree's interaction with the outside** is completely determined by whether vertex u is taken or skipped. If a constraint also depends on:

- Total number of selected vertices in the subtree.
- A budget or maximum total weight.
- Colors of both the parent and u from a larger palette.
- Number of edges used in a matching.
- Whether a special vertex has been chosen.

then the state must include **additional parameters**. Identify "what subtree summary suffices to combine with the rest of the tree" rather than forcing every problem into exactly two variables.

## 12. Analysis When Input Is Not a Standard Tree

### Path Trees and Star Trees

A path tree can have height up to n-1 if rooted at one end. Recursive DFS risks `StackOverflowError` on the JVM for very large n. The iterative algorithm in Section 9 uses no recursion, so **tree depth does not affect the call stack**, while still needing O(n) memory for data structures.

A star tree has one root adjacent to many leaves. `take[root]` sums `skip` across all leaves, while `skip[root]` sums `max(take,skip)` across each leaf. The implementation must handle arbitrary child counts, never assuming a binary tree.

### Forests

If a graph has `k` components, each a tree, the optimal total for the forest is the **sum** of the optimal answers of each component, because no edges link different components. You can start a traversal for each undiscovered vertex, record each component's root, and sum `max(take[root],skip[root])` across those roots.

**Never take the result of only root=0 for an entire forest.** The Java function here intentionally rejects disconnected inputs instead of returning a partial answer. If a problem specifies a forest, update input validation, traversal, and aggregation explicitly to support multiple roots.

### Negative Weights and Mandatory Nonempty Selection

Because the empty set is allowed, `skip[u]≥0` holds on every subtree: we can always skip all vertices. When all weights are negative, the answer is 0. If the problem requires selecting **at least one vertex**, that answer is invalid. You must define states tracking whether at least one vertex has been chosen, or separately handle a guaranteed-nonempty case. Never patch it by wrapping with `max(0,...)` and assuming nonemptiness is satisfied.

### Large Weights

The optimal sum can exceed `int`, so `long` is usually required. Even with `long`, overflow is possible if weights are huge or n is large; the code uses `Math.addExact` to fail fast. If the specification allows arbitrary-precision integers, use `BigInteger` and its corresponding arithmetic/comparison operations. Complexity is O(n) under unit-cost arithmetic; with huge integers, bit complexity depends on value sizes.

## 13. Common Mistakes in Subtree-Root Tree DP

1. **Failing to distinguish parent from children.** In an undirected adjacency list, revisiting the parent causes infinite loops or double counting.
2. **Computing a parent before its children's states are ready.** The transition reads uninitialized values; use postorder or reverse parent-before-child order.
3. **Taking u while still using `max(take[v],skip[v])` for children.** This can select u and v together, violating independence.
4. **Skipping u and taking only `skip[v]` for all children.** Accidentally forbids taking children even though u was skipped, losing optimal solutions.
5. **Taking u and discarding the entire child subtree.** Grandchildren of u are not adjacent to u; they may still be chosen, so use `skip[v]`, not 0.
6. **Using max over branches instead of sum.** An independent set selects vertices across **multiple branches**, so independent branch contributions add.
7. **Misdefining the condition at the subtree root.** `take[u]` forces taking u and `skip[u]` forces skipping u; that condition makes transitions composable.
8. **Returning `take[root]` as the default answer.** The root might not belong to an optimal solution.
9. **Thinking a tree has multiple true roots.** Choosing a root is merely an algorithmic aid; the undirected problem is unchanged.
10. **Applying the formula to a cyclic graph.** Subtrees are no longer independent; dropping edges to form a spanning tree fails to preserve original constraints.
11. **Confusing independent set with vertex cover.** They have opposite edge constraints and opposite max/min objectives.
12. **Ignoring ties during reconstruction.** A deterministic tie-break rule is needed for reproducible vertex lists.
13. **Allowing the empty set when weights are all negative and at least one vertex is required.** State definitions must match the specification.
14. **Ignoring recursion stack limits.** On long path trees, recursion can overflow the stack despite O(n) theory.
15. **Using `-1` to mark uncomputed DP states when weights can be negative.** A real optimal value may collide with the sentinel.
16. **Not handling n=0 or n=1.** Answers depend on empty-set conventions and leaf base cases.
17. **Returning only the value when the problem asks for the chosen vertices.** Reconstruct from saved states.
18. **Claiming O(n) for every tree DP.** When states track a budget k and merge children via convolution, runtime can exceed O(n).
19. **Summing weights in `int` without overflow checks.** Results can silently corrupt even when transitions are right.
20. **Assuming rerooting is always needed.** For a single tree-wide independent set answer, one rooting and postorder pass suffice.

## 14. Practice Exercises with Solutions

**Question 1.** A tree has a single vertex u of weight 9. Compute `take[u]`, `skip[u]`, and the answer. **Solution:** `take=9`, `skip=0`, optimal 9, choose u.

**Question 2.** A single-vertex tree has weight -7, and the empty set is permitted. What is the answer? **Solution:** `max(-7,0)=0`; choose no vertices.

**Question 3.** Given a one-edge tree `(0,1)` with weights `[8,5]`, can both vertices be chosen together? What is the answer? **Solution:** no, because they are adjacent. Taking 0 gives 8, taking 1 gives 5, skipping both gives 0. Answer: 8.

**Question 4.** A tree rooted at u has two leaf children v and t with weights `w[u]=3`, `w[v]=4`, `w[t]=5`. Compute both states at u. **Solution:** `take[u]=3+0+0=3`; `skip[u]=max(4,0)+max(5,0)=9`; answer 9, choose v and t.

**Question 5.** For the 7-vertex tree with weights `[4,2,3,5,1,6,2]`, what is an optimal set? **Solution:** `{0,3,4,5,6}` with total 18; at the root `take[0]=18`, `skip[0]=14`, so optimal is 18.

**Question 6.** Why does `take[u]` use `skip[v]` instead of `max(take[v],skip[v])`? **Solution:** taking u forbids taking any direct child v because of edge `(u,v)`. Using `max` could select v and produce an invalid set.

**Question 7.** If u is skipped, why can different children be optimized separately and **summed**? **Solution:** in a tree, subtrees of different children are disjoint with no cross-edges; choices in one branch cannot conflict with another branch.

**Question 8.** In minimum vertex cover, if u is skipped, what state must each child v be in? **Solution:** forced to `cover1[v]`, because edge `(u,v)` must be covered and u is not taken.

**Question 9.** A path tree has 100,000 vertices. Why is a simple recursive Java version risky? **Solution:** if rooted at one end, recursion depth can reach 100,000, causing `StackOverflowError`. Build `order` iteratively and process in reverse instead.

**Question 10.** If both the maximum weight sum and the list of chosen vertices are needed, is returning `answer` alone enough? **Solution:** no. Keep `take/skip` and walk top-down from the root using the parent's selection state to reconstruct an optimal set.

**Question 11.** A graph has two components, each a tree. Can you run DP starting only from vertex 0 and return that as the whole-graph answer? **Solution:** no. You must compute and sum results for **every component**, or adapt the input appropriately without changing problem constraints.

**Question 12.** On a single-edge tree, how many independent sets exist, including the empty set? **Solution:** 3: empty, only the first vertex, only the second vertex. Both cannot be selected together.

**Question 13.** Must tree DP always use exactly two states? **Solution:** no. Two states suffice for take/skip u because the constraint with the parent depends only on whether u is taken. Problems with budgets, colors, or vertex counts may need more parameters.

**Question 14.** Why is `sumDistance[child]=sumDistance[parent]+n-2*size[child]` in distance rerooting? **Solution:** moving the root from parent to child reduces distances to `size[child]` vertices by 1 and increases distances to `n-size[child]` vertices by 1; the net change is `n-2*size[child]`.

**Question 15.** For the 7-vertex tree in Section 1, how many vertices are in a minimum vertex cover? **Solution:** 2; picking `{1,2}` covers all six edges, and no single vertex can cover all edges.

## 15. Implementation Checklist for Subtree-Root Tree DP

1. **Is the input truly a tree?** If it is a forest or general graph, must you handle each component or use another algorithm?
2. **Are the root and parent/children relationships built properly?** Never traverse a parent as a child.
3. **What exact condition does `dp[u][state]` represent?** How does the state constrain u being taken, skipped, or labeled?
4. **How much information must cross a parent–child edge?** Just one take/skip bit, or also budgets, colors, counts?
5. **Are leaves initialized properly?** Empty sum is 0, empty product is 1 when counting; special constraints must be consistent.
6. **Do child combination formulas match the semantics?** Taking u ⇒ children skipped in independent set, but children free in vertex cover.
7. **Does evaluation order guarantee children before parent?** Use postorder or reverse parent-before-child order.
8. **Which states at the root determine the final answer (max/min/sum)?** Do not assume the root is always taken.
9. **Is solution reconstruction required?** Keep `take/skip` and parent state or extra merge metadata.
10. **Are negative weights, zero answers, or n=0 possible?** Clarify whether the empty set is valid.
11. **Are there tree-height or weight-magnitude limits?** Consider iterative traversal, `long`/`BigInteger`, and overflow checks.
12. **Have you analyzed complexity in terms of edges, states, and merge cost?** With two states and O(1) additions per edge, it is O(n).
13. **Have you tested path trees, star trees, single-vertex trees, tied weights, all-negative weights, and invalid graphs?** These cases quickly expose missing states or traversal bugs.

**Takeaway:** tree DP does not start from "memorizing the whole-tree answer," but from **summarizing each subtree with states sufficient to combine with its parent**. For maximum-weight independent set, those are `take[u]` and `skip[u]`; processing children before parents and enforcing the edge constraint turns a `2^n` subset search into an **O(n)** tree solution.
