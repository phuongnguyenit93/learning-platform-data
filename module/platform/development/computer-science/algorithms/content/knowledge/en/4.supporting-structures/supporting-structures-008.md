# Disjoint Set Union (DSU) and Union Operations

**Disjoint Set Union (DSU)**, also known as **Union-Find**, is a data structure that manages elements partitioned into **disjoint groups**: every element belongs to exactly one group. Its two core operations are **`find(x)`**, which returns the representative of the group containing `x`, and **`union(a, b)`**, which merges the group containing `a` with the group containing `b`.

For example, consider a network of machines `0..5`. Initially each machine forms its own component. Adding links `0–1` and `1–2` puts `0, 1, 2` into the same component even though `0` and `2` lack a direct edge. When repeatedly answering "are two machines indirectly connected?", DSU tracks the **same-component relation** formed by prior merges.

DSU is not a path-finding structure: it does not store full paths, distances, traversal order, or graph edges. Choose DSU when the problem primarily **adds connections and queries whether elements belong to the same group**.

## 1. Group model and operation contract

For `n` elements numbered `0, 1, ..., n-1`, DSU represents a **partition** of the input set: non-empty, pairwise disjoint groups whose union is the full set of elements.

```text
Initial:    {0} {1} {2} {3} {4} {5}
union(0,1): {0,1} {2} {3} {4} {5}
union(1,2): {0,1,2} {3} {4} {5}
union(3,4): {0,1,2} {3,4} {5}
union(2,4): {0,1,2,3,4} {5}
```

After this sequence, two groups remain; calling `union(0, 3)` again leaves the partition unchanged because both elements are already in the same group.

| Operation | Meaning | Contract |
|---|---|---|
| `DSU(n)` | Initialize `n` elements | Starts with `n` singleton groups |
| `find(x)` | Find representative of `x`'s group | Two elements in the same group share the same representative |
| `union(a, b)` | Merge two groups | Returns `true` if two distinct groups merged; `false` if already in the same group |
| `connected(a, b)` | Check same-group membership | Equivalent to `find(a) == find(b)` |
| `componentSize(x)` | Count elements in `x`'s group | Returns the current size of that group |
| `count()` | Count number of groups | Decrements by `1` on each successful merge |

A **representative** is merely a group identifier used for equality comparison, not the "most important" element or a permanently fixed ID. After a merge, the representative root may change. Never depend on the specific numeric value returned by `find` beyond **equality when in the same group**.

DSU typically manages elements via array indices. If original IDs are strings or large sparse numbers, map them to contiguous indices before indexing arrays.

## 2. Forest storage and three invariants

An efficient DSU typically uses two arrays:

- `parent[x]`: parent of element `x` in its group's tree. `x` is a **root** if `parent[x] == x`.
- `size[r]`: number of elements in the group currently rooted at `r`. **Only `size` values at roots are authoritative**; `size` entries at non-root elements may hold stale values.

Each group is a tree, and all groups form a **forest**. Parent–child links in the forest exist purely for representation and need not correspond to actual edges in the input graph.

```text
parent[0] = 0       0 (root of {0,1,2})
parent[1] = 0      / \
parent[2] = 0     1   2

parent[3] = 3       3 (root of {3,4})
parent[4] = 3       |
                    4
parent[5] = 5       5 (root of {5})
```

Three invariants hold after every operation:

1. **Following parent links from any element reaches a unique root in finitely many steps.** No parent cycles exist among distinct nodes.
2. **Two elements belong to the same group if and only if they share the same root.** This invariant guarantees correctness of `connected`.
3. **Every root stores the exact size of its group, and `components` stores the exact group count.** A successful merge decreases `components` by one; a redundant merge leaves it unchanged.

All three can be proven by induction on the operation sequence: initially each node points to itself; every merge connects **two distinct roots**; path compression only redirects a node's parent to the **existing root of the same group**.

## 3. `find` and path compression optimization

A basic root lookup follows `parent[x]` until reaching a self-pointing node. If a tree degenerates into a long chain, queries become slow.

**Path compression** points visited nodes directly to the root, shortening future lookups. For example, a path `6 → 4 → 2 → 0` compresses to `6 → 0`, `4 → 0`, and `2 → 0` after finding the root from `6`.

Standard implementation:

```java
int find(int x) {
    if (parent[x] != x) {
        parent[x] = find(parent[x]);
    }
    return parent[x];
}
```

`parent[x] = find(parent[x])` performs **two jobs**: it locates the group representative and updates the parent pointer to shorten subsequent searches. It **never** moves an element to another group.

In the recursive version, call depth equals tree height prior to compression. When combined with **union by size** (below), tree height is bounded by `O(log n)`, making the Java recursion far safer than arbitrary parent attachment. In environments with strict stack limits, `find` can be written iteratively.

## 4. `union` and union-by-size optimization

Merging `a` and `b` must **find their roots first**, then connect the two trees:

1. `rootA = find(a)` and `rootB = find(b)`.
2. If `rootA == rootB`, return `false`: they are already in the same group.
3. Otherwise, point the root of the **smaller group** to the root of the **larger group**.
4. Add both sizes at the **new root** and decrement the component counter by one.

This is **union by size**. It avoids attaching a large tree beneath a small tree and lengthening parent chains. Whenever a node's depth increases by one due to union by size, its group's size at least doubles; since a group cannot exceed `n`, depth increases are bounded by `log₂ n`.

A closely related heuristic is **union by rank**, which uses an upper-bound approximation of tree height to choose the root. **Rank is not group size.** After path compression, rank no longer necessarily reflects actual tree height either. Pick either union by size or union by rank and update it consistently; never mix the two arrays up.

Specifically, **never assign `parent[a] = b` directly** without finding roots first. `a` and `b` could be internal nodes; direct assignment corrupts group membership or introduces parent cycles.

## 5. Complete Java 17+ program

This example combines **path compression + union by size**. Elements occupy index range `[0, n)`; out-of-bounds indices are explicitly rejected.

Save the complete program as **`DSUDemo.java`**.

```java
public final class DSUDemo {
    private static final class DSU {
        private final int[] parent;
        private final int[] size;
        private int components;

        DSU(int n) {
            if (n < 0) {
                throw new IllegalArgumentException("n must be >= 0");
            }

            parent = new int[n];
            size = new int[n];
            components = n;

            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            if (x < 0 || x >= parent.length) {
                throw new IndexOutOfBoundsException("invalid element: " + x);
            }

            if (parent[x] != x) {
                parent[x] = find(parent[x]); // Path compression.
            }
            return parent[x];
        }

        boolean union(int a, int b) {
            int rootA = find(a);
            int rootB = find(b);

            if (rootA == rootB) {
                return false;
            }

            // Attach the smaller tree's root under the larger tree's root.
            if (size[rootA] < size[rootB]) {
                int temp = rootA;
                rootA = rootB;
                rootB = temp;
            }

            parent[rootB] = rootA;
            size[rootA] += size[rootB];
            components--;
            return true;
        }

        boolean connected(int a, int b) {
            return find(a) == find(b);
        }

        int componentSize(int x) {
            return size[find(x)];
        }

        int count() {
            return components;
        }
    }

    public static void main(String[] args) {
        DSU dsu = new DSU(7); // 0,1,2,3,4,5,6.

        System.out.println("So nhom ban dau: " + dsu.count());
        System.out.println("Gop 0-1: " + dsu.union(0, 1));
        System.out.println("Gop 1-2: " + dsu.union(1, 2));
        System.out.println("Gop 3-4: " + dsu.union(3, 4));
        System.out.println("0 va 2: " + dsu.connected(0, 2));
        System.out.println("2 va 4: " + dsu.connected(2, 4));
        System.out.println("Gop 2-4: " + dsu.union(2, 4));
        System.out.println("Gop lai 0-3: " + dsu.union(0, 3));
        System.out.println("Kich thuoc nhom chua 4: " + dsu.componentSize(4));
        System.out.println("So nhom cuoi: " + dsu.count());
        System.out.println("0 va 4: " + dsu.connected(0, 4));
    }
}
```

Use JDK 17 or newer:

```bash
javac DSUDemo.java
java DSUDemo
```

Expected output:

```text
So nhom ban dau: 7
Gop 0-1: true
Gop 1-2: true
Gop 3-4: true
0 va 2: true
2 va 4: false
Gop 2-4: true
Gop lai 0-3: false
Kich thuoc nhom chua 4: 5
So nhom cuoi: 3
0 va 4: true
```

Trace: the first three unions form `{0, 1, 2}`, `{3, 4}`, `{5}`, `{6}`. `union(2, 4)` merges groups of sizes `3` and `2` into a 5-element group. `union(0, 3)` now returns `false` because they already share a group, leaving three groups: `{0, 1, 2, 3, 4}`, `{5}`, and `{6}`.

Implementation notes:

- `union` returns `boolean` to make it easy to check whether a merge actually occurred; other APIs may return `void`, with identical internal logic.
- `componentSize` must read `size[find(x)]`, not `size[x]`. Sizes stored at non-root nodes can be stale.
- `count()` stays accurate because it decrements only when `rootA != rootB`.
- `DSU(0)` is valid and yields `count() == 0`; `find(0)` on an empty DSU throws an exception.
- Operations mutate internal arrays and are not thread-safe; concurrent usage requires explicit synchronization or locking.

## 6. Correctness of DSU: proof by invariant

**Initialization:** `parent[i] = i` creates `n` single-node trees. `size[i] = 1` and `components = n` are exact.

**Find:** the path from any node to its root is unique because every group is a tree. `find` returns that root. Compressing paths redirects nodes to that same existing root, preserving group membership. It also introduces no cycles because the root remains self-pointing and other nodes only point to ancestors/the root.

**Union when roots match:** both elements are in the same group; returning `false` without altering the partition, sizes, or component count is correct.

**Union when roots differ:** the two roots belong to disjoint trees. Pointing one root to the other joins two trees into one without creating a cycle because the trees were previously disjoint. The new group's members equal the union of the two old groups, the new root's size is their sum, and the component count drops by one.

By induction on the operation sequence, `find(a) == find(b)` holds at all times if and only if `a` and `b` belong to the same group induced by prior merges. Merge order may change **which element serves as root**, but never changes final same-group equivalence for the same set of merges.

## 7. Complexity analysis

Let `n` be the number of initialized elements and `m` be the number of operations afterward; `α(n)` is the **inverse Ackermann function**, which grows extraordinarily slowly.

| Operation | Time | Space |
|---|---|---|
| Initialize both arrays | `Θ(n)` | `Θ(n)` |
| `find(x)` with both optimizations | `O(α(n))` **amortized** | At most `O(log n)` stack in this recursive version |
| `union(a, b)` with both optimizations | `O(α(n))` **amortized** | Calls `find` twice plus a few local variables |
| `connected(a, b)` | `O(α(n))` **amortized** | Calls `find` twice |
| `componentSize(x)` | `O(α(n))` **amortized** | Calls `find` once |
| `count()` | `Θ(1)` | `Θ(1)` |

With **path compression** and **union by size/rank**, the standard total time for initialization plus `m` operations is `O(n + m · α(n))`. For practical input sizes, `α(n)` is tiny, so performance is often described as **nearly constant amortized**. Understand precisely: amortized bounds apply to the **average over a sequence of operations**, not as a strict `O(1)` worst-case bound on every individual operation.

With union by size alone, tree depth is bounded by `O(log n)` because each depth increase at least doubles group size. Thus a single `find` has worst-case `O(log n)` even before path compression. Without a good union heuristic, trees can form chains of length `Θ(n)`, making a single lookup `Θ(n)`.

**Space** for `parent[]` and `size[]` is `Θ(n)`. Recursive `find` also uses up to `O(log n)` call-stack space thanks to union by size; an iterative version reduces per-operation auxiliary space to `O(1)`. If the problem separately stores `E` graph edges, include that storage; DSU does not store the edge list itself.

For instance, with `n = 1,000,000`: two `int[]` arrays use `2 × 1,000,000 × 4 = 8,000,000` bytes of element payload, **excluding** object headers, alignment, program metadata, other arrays/edges, and JVM memory overhead. `O(n)` does not replace estimating actual bytes under tight RAM budgets.

## 8. Typical applications

### 8.1. Connected components in an incremental undirected graph

Each vertex is an element in DSU. When adding an undirected edge `(u, v)`, call `union(u, v)`. When querying whether a path (not necessarily direct) exists between `a` and `b`, call `connected(a, b)`.

```text
ADD 0 1     -> merge 0 with 1
ADD 1 2     -> merge 1 with 2
ASK 0 2     -> true
ASK 0 3     -> false
ADD 2 3     -> merge the two components
ASK 0 3     -> true
```

For a static graph with only a handful of queries, BFS/DFS is simple enough. DSU shines when **many connectivity queries** are interleaved with **edge additions**. To find an **explicit path** or **shortest path**, use another algorithm/structure; DSU only answers same-component membership.

### 8.2. Detecting cycle-forming edges in an undirected graph

When examining a new edge `(u, v)`:

- If `find(u) != find(v)`, the edge connects two distinct components and creates no cycle; `union(u, v)` returns `true`.
- If `find(u) == find(v)`, a path already connects `u` and `v` via previously processed edges; adding this edge forms a cycle in an undirected graph (under appropriate multigraph parallel-edge semantics).

Do not directly apply this condition to conclude **directed cycles** in a directed graph. Directed reachability is asymmetric and differs from the equivalence relation DSU tracks.

### 8.3. Kruskal's algorithm for Minimum Spanning Tree

In a weighted undirected graph, **Kruskal's algorithm** sorts edges in non-decreasing weight order and inspects them one by one. An edge is accepted only when `union(u, v)` returns `true`. Accepted edges form no cycles and merge remaining disjoint components.

Pseudocode:

```text
Sort edges in ascending order of weight
Initialize DSU(n)
For each edge (u, v, weight):
    If union(u, v) returns true:
        Add edge to spanning forest
        Add weight to total
Stop when n - 1 edges are chosen or edges are exhausted
```

If the graph is **connected**, the result is a minimum spanning tree of `n - 1` edges. If **disconnected**, the result is a **minimum spanning forest**; never call it a spanning tree of the entire graph. Total runtime is typically dominated by sorting `E` edges in roughly `O(E log E)`; the DSU operations add nearly linear work.

### 8.4. Limitation: basic DSU does not support splitting groups

Once two groups merge, standard DSU **has no inverse to `union`**. If an edge is deleted from a graph, the two endpoints might stay connected through an alternate path, or the component might split. Standard DSU lacks the information to decide and update accordingly.

Some problems handle edge deletions **offline** by reversing the timeline of events, or use **rollback DSU** or advanced dynamic graph structures. Those methods have dedicated preconditions and implementations; you cannot simply tack a `remove` method onto the DSU shown above.

DSU also does not natively provide sorted member lists, paths, shortest distances, edge counts per component, or directed reachability. Only add group aggregates such as size, sum, or attributes if the problem requires them and they have well-defined merge rules.

## 9. Common pitfalls and testing

| Mistake | Consequence | Fix |
|---|---|---|
| `parent[a] = b` when `a, b` may not be roots | Corrupted groups or parent cycles | Always find `rootA` and `rootB` first |
| Decrementing `components` even when roots match | Wrong component count on redundant unions | Decrement only after actually linking two distinct trees |
| Reading `size[x]` at a non-root node | Size may be stale | Use `size[find(x)]` |
| Confusing union by rank with union by size | Corrupts the optimization metric | Choose and maintain one heuristic consistently |
| Assuming `find(x)` always equals `x` or the minimum element | Representative depends on union history | Rely only on whether two `find` calls return equal values |
| Mixing 1-based and 0-based indexing | Out-of-bounds access, wrong groups | Normalize IDs before operating |
| Using standard DSU as if it supported edge deletion | Post-deletion connectivity is wrong | Switch to a method supporting dynamic graphs |
| Forgetting RAM for both arrays and edge storage | Out-of-memory despite fast operations | Estimate bytes and account for total data |

A basic test suite should include: `n = 0` and `n = 1`; `union(x, x)`; repeated unions; a chain of indirect connections; groups of varying sizes; non-root queries; negative/out-of-bounds indices; and differing union orders producing the same partition.

**Useful differential check:** for small `n`, maintain an undirected adjacency-list graph alongside DSU, adding the same edges to both. After every operation, run BFS/DFS to check pairwise reachability and compare with `connected`. This catches bugs effectively, though general correctness still rests on the forest and union invariants.

## 10. Practice exercises

**Exercise 1 — Trace partitions.** Given six elements `0..5`, perform `union(0, 1)`, `union(2, 3)`, `union(1, 3)`, `union(4, 5)`, `union(0, 2)`. How many groups remain, what is `componentSize(3)`, and what does `union(2, 0)` return?

*Answer:* two groups `{0, 1, 2, 3}` and `{4, 5}`; `componentSize(3) == 4`; `union(2, 0) == false`.

**Exercise 2 — Proof.** Why does linking two **distinct roots** never create a parent cycle? Why does path compression preserve same-group equivalence?

*Hint:* the two trees prior to merging are disjoint; after compression, each node still points within its own tree to the exact same root.

**Exercise 3 — Algorithm choice.** A system handles millions of "are two machines on the same network?" queries with link additions only and no path reconstruction needed. Why is DSU better than running BFS from scratch on every query? What changes if the system frequently **removes** links?

*Hint:* DSU reuses partition state across queries; on edge deletion, groups may need to split, which basic DSU cannot handle.

**Exercise 4 — Complexity.** Explain the difference between the `O(log n)` tree-height proof for union by size and the `O(α(n))` **amortized** bound when combined with path compression. Why should you never write "every `find` is `O(1)`"?

*Hint:* amortized analysis bounds total cost across an operation sequence, unlike a worst-case bound on a single operation.

**Exercise 5 — Memory budget.** With `n = 1,000,000` and two `int[]` arrays, estimate the element data size of both arrays before JVM memory management overhead and other structures.

*Answer:* `8,000,000` bytes, roughly `8 MB` or `7.63 MiB`.

## Takeaway

**DSU = managing gradually merged disjoint groups.** Each group is a tree, `find` returns the group root, `union` connects two **distinct roots**, and `connected` compares two representatives. **Path compression** shortens lookup paths; **union by size/rank** keeps trees shallow. Combining both yields nearly constant **amortized** performance with `Θ(n)` storage space. Distinguish **same connected component** from **direct edge**, and remember that basic DSU **does not support edge deletion, group splitting, or path extraction**.
