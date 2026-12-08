# Separating Structural States from Resource States

In **structural dynamic programming**, a subproblem is frequently determined by two distinct kinds of information:

- **Structural state**: which **position, vertex, subtree, interval, or structural component** are we currently solving?
- **Resource state**: how much **budget, steps, choices, capacity, or operations** have we used or do we have remaining?

Instead of cramming both meanings into one confusing variable, we model an explicit **product state**:

\[
dp[\text{structuralState}][\text{resourceState}].
\]

For example, `dp[u][k]` can represent the best result **inside the subtree rooted at `u`** when selecting **exactly `k` vertices**. In another problem, `dp[v][t]` can represent the best score upon reaching **vertex `v`** after **exactly `t` edges**. These two dimensions interact during transitions, yet must be defined independently with clear units and bounds.

**Separating dimensions does not mean the dimensions do not interact.** `dp[u][k]` still depends on how `k` is split across `u`'s subtrees; the benefit is cleanly specifying and verifying **which structure is processed** and **how much resource is consumed**, and then writing the right combination rule.

This lesson covers state separation, correctness proofs, a **tree knapsack** example with ancestor dependencies, a **step-limited graph** model, dependency ordering, memory optimizations, counterexamples, and a standalone **Java 17+** program.

## 1. Why Is a Single Structural Index Often Insufficient?

Consider a tree where each vertex has a value. We want to pick a subset of vertices that is **connected and contains root 0**, while picking **at most `B` vertices**, maximizing total value.

If we only define:

\[
best[u]=\text{best total value in the subtree rooted at }u,
\]

we **have not recorded how many vertices were used**. When merging child subtrees, we cannot tell whether combining the best solutions from each child exceeds budget `B`. A 3-vertex solution and a 1-vertex solution cannot be arbitrarily compared or merged when total budget caps at 3 vertices.

We must record the count:

\[
dp[u][k]=\text{best value in subtree }u\text{ using exactly }k\text{ vertices}.
\]

Now:

- `u` answers **"which subtree?"**.
- `k` answers **"how many vertices used?"**.
- `dp[u][k]` answers **"what is the maximum total value?"**.

Separation prevents **mixing a resource unit with a structural index**. It also clarifies transitions: if the partial solution at `u` uses `a` vertices and the chosen solution in child subtree `v` uses `b` vertices, the new resource count is **`a+b`**, never `a+v` or an arbitrary index.

### Common Dimension Pairs

| Problem | Structural dimension | Resource dimension | State value meaning |
|---|---|---|---|
| Selecting tree vertices within a count budget | Subtree root `u` | Vertices chosen `k` | Maximum total value |
| Path with bounded edge count | Vertex `v` | Edges traversed `t` | Best score |
| Sequence selection with selection limit | Index `i` | Picks made `k` | Total profit / cost |
| Graph traversal with energy | Position `v` | Remaining energy `e` | Optimal result under constraints |
| Interval DP with operation cap | Endpoints `[l,r]` | Operations `k` | Optimal benefit on interval |
| Merging tree branches with max groups | Vertex/subtree `u` | Groups or budget units | Achievable optimum |

**Simply adding another dimension is not automatically enough.** The state definition must guarantee that every solution sharing the same pair carries **all information needed for future decisions**. If continuation depends on another factor (such as which special vertices were visited), `(v,t)` alone may still be insufficient—this is the **state-sufficiency** requirement.

## 2. Choose "Exact" vs. "At-Most" Before Writing Any Formula

There are two distinct conventions:

\[
exact[u][k]=\text{best value using \textbf{exactly} }k\text{ resource units},
\]

\[
atMost[u][k]=\text{best value using \textbf{at most} }k\text{ units}.
\]

They relate via:

\[
\boxed{atMost[u][k]=\max_{0\le j\le k}exact[u][j]}
\]

when all valid `exact[u][j]` states are candidates and using 0 resources is permitted.

**"Exactly `k`" is usually cleaner when merging resources**, because combined consumption adds directly as `a+b=k`. Once the `exact` table is computed, an "at-most `k`" query simply takes the maximum over resource counts `≤ k`.

Distinguish two situations carefully:

- **Unreachable** to use exactly `k` units: an **invalid** state, not score 0.
- **Reachable with score 0**: a valid solution, fundamentally different from unreachable.

When negative values are possible, confusing "unreachable" with 0 is dangerous. For instance, on a single-vertex tree with value **-5**:

- Selecting **exactly 1** vertex: answer **-5**.
- Selecting **at most 1** vertex with empty selection allowed: answer **0**.

Pre-filling DP cells with 0 can skip valid negative solutions or treat nonexistent states as having value 0.

In Java, the demo uses **`Long` equal to `null`** for **unreachable** states. `0L` strictly means **a valid solution whose value sum is 0**; the two cases are never conflated.

## 3. Main Example: Connected Rooted Subtree with a `k`-Vertex Budget

Given a **tree rooted at 0**. Each vertex `u` has value `value[u]`, possibly negative. Select a subset `S` satisfying:

1. `S` is empty; or if nonempty, **`S` contains root 0**.
2. `S` is **connected** along tree edges.
3. Subset size `|S|` is at most budget `B`.
4. Total value of selected vertices is maximized.

Connectedness plus containing the root is equivalent to: **selecting any vertex requires selecting all of its ancestors along the path to the root**. You cannot take a grandchild while skipping its parent.

Consider the tree:

~~~text
                 0 (5)
                /     \
             1 (4)    2 (-2)
             /   \        \
          3 (7)  4 (3)    5 (6)
~~~

Data table:

| Vertex | Parent | Value |
|---:|---:|---:|
| 0 | -1 (root) | 5 |
| 1 | 0 | 4 |
| 2 | 0 | -2 |
| 3 | 1 | 7 |
| 4 | 1 | 3 |
| 5 | 2 | 6 |

With budget **`B=3`**, we can pick `{0,1,3}` for \(5+4+7=16\). We cannot pick the three largest values `7,6,5` (sum 18), because taking vertex 3 requires vertex 1 and taking vertex 5 requires vertex 2. `{0,3,5}` violates the connectivity/ancestor constraint.

Hence **tree structure** governs valid combinations while **budget `B`** bounds vertex count. Both dimensions must be tracked together.

### 3.1. Sufficient State Definition

Define:

\[
F_u[k]=\text{maximum total value when picking exactly }k\text{ vertices in subtree }u,
\]

with the additional contract:

- If **`k=0`**, pick **no vertices** in the subtree, so \(F_u[0]=0\).
- If **`k>0`**, the chosen set must be **connected and contain `u`**.
- If no valid selection satisfies this, \(F_u[k]=\text{UNREACHABLE}\).

The clause **"`k>0` forces `u` to be included"** makes subtree merging exact. Defining `F_u[k]` merely as "pick `k` connected vertices somewhere inside `u`'s subtree" would allow picking grandchildren without `u`, breaking connectedness when attaching to `u`'s parent.

Subtree `u`'s valid state range is at most:

\[
0\le k\le\min(B,\ size[u]),
\]

where `size[u]` is the number of vertices in `u`'s subtree. There is no need to allocate thousands of slots for a two-vertex subtree.

### 3.2. Base Cases

For `u` alone, before merging any children:

\[
F_u[0]=0,\qquad F_u[1]=value[u].
\]

All \(F_u[k]\) for \(k>1\) are initially invalid. If `B=0`, only `k=0` is needed.

For a leaf, those are already its final states: empty or the leaf itself. Even if `value[u]` is negative, state `k=1` **is valid** and must keep its negative value.

### 3.3. Merging Child Subtrees One by One

Suppose some children of `u` have been merged into `current[a]`. Next, merge child `v` whose array `F_v[b]` is already computed.

To obtain **`a+b`** total vertices:

- Take **`a`** vertices from `u`'s already-processed part.
- Take **`b`** vertices from child subtree `v`.
- If `b=0`, skip `v`'s entire subtree.
- If `b>0`, `F_v[b]` **contains `v`** and connects to `u` via edge `u-v`, requiring **`a>0`** so `u` itself is selected.

Transition:

\[
next[a+b]=\max\bigl(next[a+b],current[a]+F_v[b]\bigr)
\]

for all valid pairs **`a>0`**, **`b≥0`** with \(a+b\le B\).

Keep separately:

\[
next[0]=0.
\]

**Never allow `a=0, b>0`.** Doing so picks vertices inside `v` without picking `u`, producing `F_u[k]` that omits `u`—violating the state definition and breaking parent connectivity.

Pseudocode:

~~~text
solve(u):
    current[0] = 0
    current[1] = value[u]     // if B >= 1
    other k: UNREACHABLE

    for each child v of u:
        child = solve(v)
        next[*] = UNREACHABLE
        next[0] = 0

        for a = 1 .. max valid vertices processed so far:
            if current[a] invalid: continue
            for b = 0 .. max valid vertices in v:
                if child[b] invalid: continue
                if a+b > B: continue
                next[a+b] = max(next[a+b],
                                current[a] + child[b])

        current = next

    return current
~~~

**Dependency order:** DP arrays for **all children `v` must finish before `u` finishes**. This is **postorder** traversal on the tree. Within `u`, merge children sequentially; never read `F_v[b]` from an unprocessed child.

## 4. Tracing Tree Knapsack

On the example tree:

- Subtree rooted at **1** contains `1,3,4` with values `4,7,3`.
- Subtree rooted at **2** contains `2,5` with values `-2,6`.

States:

| `k` | \(F_1[k]\) | Reason |
|---:|---:|---|
| 0 | 0 | Skip entire subtree 1 |
| 1 | 4 | Pick only vertex 1 |
| 2 | 11 | Pick 1 and 3 |
| 3 | 14 | Pick 1, 3, 4 |

Similarly:

| `k` | \(F_2[k]\) | Reason |
|---:|---:|---|
| 0 | 0 | Skip entire subtree 2 |
| 1 | -2 | Pick only vertex 2 |
| 2 | 4 | Pick 2 and 5, sum `-2+6` |

Now merge both children into root 0 (value 5). With max budget **4**:

| Exact count `k` | \(F_0[k]\) | Achieving vertex set |
|---:|---:|---|
| 0 | 0 | Empty set |
| 1 | 5 | `{0}` |
| 2 | 9 | `{0,1}` |
| 3 | **16** | `{0,1,3}` |
| 4 | **19** | `{0,1,3,4}` |

For example, at `k=3`:

\[
\begin{aligned}
F_0[3]&=\max(\text{valid merges totaling 3 vertices})\\
&=\max(5+11,\ 5+4,\ 5+4+(-2),\ldots)\\
&=16.
\end{aligned}
\]

Picking **vertex 5** must pay the structural cost of **vertex 2**. Hence `{0,2,5}` uses 3 vertices and scores \(5-2+6=9\); you cannot take 6 without paying the resource cost of selecting vertex 2.

**"Exactly 4 vertices"** returns \(F_0[4]=19\). **"At most 3 vertices"** returns \(\max(F_0[0],F_0[1],F_0[2],F_0[3])=16\). Never treat those two queries as interchangeable when negative values or exact-count rules apply.

## 5. Tree-Merging Invariant and Proof of Correctness

### 5.1. Invariant at Vertex `u`

Suppose the first group of child subtrees of `u` has been merged. For every `k>0`, `current[k]` equals the maximum value of a set **containing `u`, connected, using exactly `k` vertices**, drawn solely from `u` and already-merged subtrees. `current[0]=0` represents the empty set. Unreachable counts remain **UNREACHABLE**.

**Base case:** before merging any children, `current[0]=0`, `current[1]=value[u]`. Those are precisely all valid sets drawable from `u` alone.

**Merging child `v`:** any valid selection after incorporating `v` falls into one of two cases:

1. **Take nothing from `v`'s subtree:** `b=0`; keep the current solution of `a` vertices.
2. **Take at least one vertex from `v`'s subtree:** must include `v` and be connected in `v`'s subtree, while `u` must also be taken in `current`. The `v` side uses `b>0` vertices with best value \(F_v[b]\), and the `u` side uses `a>0` vertices with best value `current[a]`.

The two parts lie in **disjoint subtrees**, so vertex counts and values add cleanly: `a+b` and `current[a]+F_v[b]`. Taking the max over all splits `(a,b)` summing to `k` covers every valid solution.

**Conclusion:** after merging all children, `F_u[k]` is exact for subtree `u`. Processing bottom-up gives the inductive hypothesis that all child `F_v[b]` are exact, proving `F_0[k]` exact for the entire tree.

### 5.2. Why Is No Resource Unit Double-Counted?

Every tree vertex other than `u` belongs to **at most one** direct child subtree of `u`. Subtrees of distinct children are **disjoint**. When merging child `v` into `current`, resources **`a`** and **`b`** allocate across disjoint vertex sets; no vertex appears on both sides.

This relies critically on the **tree assumption**. In a general DAG, two branches can share a descendant. Copying the tree-merging formula verbatim to sum vertex counts across two DAG branches can **double-count** a shared vertex. Handling shared descendants requires changing state definitions, decomposing differently, or using another algorithm. Not every DAG has independent subtrees.

## 6. Evaluation Order: Structure First, Resource Allocation Second

At each vertex `u`, dependencies flow as:

~~~text
Child v results
      |
      v
F_v[b] completed
      |
      v
Merge each child into current[a] of u
      |
      v
F_u[k] completed
~~~

This yields two ordering layers:

- **Structural layer:** children must finish before parents ⇒ **postorder**.
- **Resource layer:** within one merge, inspect **pairs `(a,b)`** and write into a **fresh `next` array**.

Using a fresh `next` array prevents reading a value just written from **the same child `v`** and accidentally reusing that subtree multiple times. Updating `current` in-place in the wrong direction turns a 0/1 subtree merge into an unbounded knapsack allowing repeated copies of the same branch.

For tree knapsack, using **two arrays `current` and `next`** per child merge is the cleanest to verify. Further allocation optimizations are possible, provided you prove each child subtree is merged **at most once**.

### Why Are Both `u` and `k` Needed?

- Storing only **`u`**: cannot distinguish a 1-vertex solution from a 4-vertex solution; cannot split budget among children.
- Storing only **`k`**: loses which subtree is allowed, making ancestor constraints unenforceable.
- Storing **`(u,k)`**: uniquely identifies both the structural subproblem and resource budget, leaving transitions to combine disjoint structural pieces.

The point is not adding dimensions arbitrarily: **the two dimensions store two independent pieces of information that cannot be inferred from each other**.

## 7. Second Example: Graph Vertex and Edge Count Traversed

A related pattern uses **edge transitions** instead of subtree merging: given a directed graph with edge scores, find the **maximum total score** of a walk starting at `s`, ending at `v`, and using **exactly `t` edges**.

Define:

\[
D[t][v]=\text{maximum total score of a walk from }s\text{ to }v\text{ using exactly }t\text{ edges}.
\]

Here:

- **Structural dimension:** current vertex **`v`**.
- **Resource dimension:** **`t`** edges used.
- **State value:** maximum score, possibly negative; `UNREACHABLE` if no walk of exactly `t` edges exists.

Base case:

\[
D[0][s]=0,\qquad D[0][v\ne s]=\text{UNREACHABLE}.
\]

For edge \(u\to v\) with score \(w(u,v)\), when `t≥1`:

\[
\boxed{D[t][v]=\max_{u\to v}
\bigl(D[t-1][u]+w(u,v)\bigr)}
\]

considering only valid `D[t-1][u]`.

### Why Must `t` Increase?

Every state in layer `t` **depends strictly on layer `t-1`**, so evaluation must proceed **`t=0,1,2,...,K`**. Within each layer, we can scan all edges in any order; never read a newly updated value from layer `t` to extend another edge in **the same** layer, as that miscounts edges traversed.

Pseudocode:

~~~text
D[*][*] = UNREACHABLE
D[0][source] = 0

for t = 1 .. K:
    for each edge (u -> v, score):
        if D[t-1][u] is valid:
            D[t][v] = max(D[t][v],
                          D[t-1][u] + score)
~~~

Notable property: when optimizing **walks of exactly `t` edges**, expanding the state by `t` turns the **expanded state graph `(v,t)`** into a DAG along increasing `t`, **even if the underlying vertex graph has cycles**. Each transition increments `t` by 1, so it can never revisit a state at the same `t`.

Be precise with terminology: on cyclic graphs, this optimizes **walks** (which may repeat vertices or edges), **not simple paths**. If simple paths are required, `(v,t)` is generally **insufficient**, because visited vertices must be tracked or another method used. On a DAG, every forward walk automatically avoids repeating vertices.

### Edge-Limited Example

Consider the DAG:

~~~text
0 --4--> 1 --5--> 3
 \        |
  2       1
   \      v
    >---- 2 --3--> 3
~~~

Exact edge table:

| Edge | Score |
|---|---:|
| 0 → 1 | 4 |
| 0 → 2 | 2 |
| 1 → 3 | 5 |
| 2 → 3 | 3 |
| 1 → 2 | 1 |

Source `s=0`, target `v=3`:

- Using **exactly 1 edge:** no direct `0→3` edge ⇒ **unreachable**.
- Using **exactly 2 edges:** `0→1→3`, score **9**.
- Using **exactly 3 edges:** `0→1→2→3`, score **8**.
- Using **at most 3 edges:** take the best across layers `0..3` ⇒ **9**.

An "at-most `K`" query checks **all layers `t≤K`** at the target, not solely `D[K][target]`. Here layer 3 gives 8, while "at most 3" returns 9.

Unlike tree knapsack, the resource here increases by **one** per edge, needing no budget split across branches. **Transitions differ because structures differ**, even though both separate **location** from **resource consumption**.

## 8. Java 17+: One Program for Tree Knapsack and Edge-Limited DP

The Java code below demonstrates **two different structures** sharing the same state-separation pattern.

**Tree part:**

- Tree given by `parent` array, root 0 with `parent[0] = -1`.
- `bestTreeExact[k]` stores **maximum value using exactly `k` vertices**, connected to root if `k>0`.
- `null` marks unreachable states. `0L` at `k=0` is the valid empty set.
- **Iterative** tree traversal builds parent-before-child order and reverses it to process children before parents, avoiding call-stack overflow.
- Merges each child using a **fresh `next` array** so no subtree is used twice.

**Graph part:**

- `byEdges[t][v]` is the maximum score reaching `v` in exactly `t` edges.
- Layer `t` reads only **layer `t-1`**; negative scores and unreachable states are kept distinct.
- Optimizes **walks** with bounded edge count; the sample graph is a DAG.

Save as **`StructuralResourceDpDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class StructuralResourceDpDemo {
    record Arc(int from, int to, long gain) {}

    // root = 0; parent[0] = -1.
    // result[k]: best value using exactly k vertices,
    // empty or connected to root, null = unreachable.
    static Long[] bestTreeExact(
        int[] value, int[] parent, int budget
    ) {
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(parent, "parent");

        int n = value.length;
        if (n == 0 || parent.length != n || budget < 0
                || parent[0] != -1) {
            throw new IllegalArgumentException("invalid tree/budget");
        }

        List<List<Integer>> children = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            children.add(new ArrayList<>());
        }

        for (int v = 1; v < n; v++) {
            int p = parent[v];
            if (p < 0 || p >= n || p == v) {
                throw new IllegalArgumentException("invalid parent");
            }
            children.get(p).add(v);
        }

        // Discovery order: parent appears before each child.
        ArrayDeque<Integer> stack = new ArrayDeque<>();
        List<Integer> order = new ArrayList<>();
        stack.push(0);
        while (!stack.isEmpty()) {
            int u = stack.pop();
            order.add(u);
            for (int v : children.get(u)) {
                stack.push(v);
            }
        }
        if (order.size() != n) {
            throw new IllegalArgumentException("not a rooted tree");
        }

        Long[][] dp = new Long[n][];
        // Reverse discovery order: descendants before parents.
        for (int index = order.size() - 1; index >= 0; index--) {
            int u = order.get(index);

            Long[] current = new Long[Math.min(budget, 1) + 1];
            current[0] = 0L;
            if (budget >= 1) {
                current[1] = (long) value[u];
            }

            for (int v : children.get(u)) {
                Long[] child = dp[v];
                int maxCount = Math.min(
                    budget, (current.length - 1) + (child.length - 1)
                );
                Long[] next = new Long[maxCount + 1];
                next[0] = 0L;

                // a > 0 means the parent u was selected.
                for (int a = 1; a < current.length; a++) {
                    if (current[a] == null) {
                        continue;
                    }
                    for (int b = 0; b < child.length; b++) {
                        if (a + b >= next.length || child[b] == null) {
                            continue;
                        }
                        long candidate = Math.addExact(
                            current[a], child[b]
                        );
                        Long old = next[a + b];
                        if (old == null || candidate > old) {
                            next[a + b] = candidate;
                        }
                    }
                }
                current = next;
            }
            dp[u] = current;
        }
        return dp[0];
    }

    static long bestAtMost(Long[] exact, int limit) {
        Objects.requireNonNull(exact, "exact");
        if (limit < 0 || exact.length == 0) {
            throw new IllegalArgumentException("invalid limit");
        }

        Long best = null;
        for (int k = 0; k < exact.length && k <= limit; k++) {
            Long candidate = exact[k];
            if (candidate != null
                    && (best == null || candidate > best)) {
                best = candidate;
            }
        }
        if (best == null) {
            throw new IllegalStateException("no feasible solution");
        }
        return best;
    }

    // Exact number of edges; walks may repeat vertices if cycles exist.
    static Long[][] bestWalkByEdges(
        int vertices, List<Arc> edges, int source, int maxEdges
    ) {
        Objects.requireNonNull(edges, "edges");
        if (vertices <= 0 || maxEdges < 0
                || source < 0 || source >= vertices) {
            throw new IllegalArgumentException("invalid graph/limit");
        }

        for (Arc arc : edges) {
            Objects.requireNonNull(arc, "arc");
            if (arc.from() < 0 || arc.from() >= vertices
                    || arc.to() < 0 || arc.to() >= vertices) {
                throw new IllegalArgumentException("invalid endpoint");
            }
        }

        Long[][] dp = new Long[maxEdges + 1][vertices];
        dp[0][source] = 0L;

        for (int t = 1; t <= maxEdges; t++) {
            for (Arc arc : edges) {
                Long previous = dp[t - 1][arc.from()];
                if (previous == null) {
                    continue;
                }
                long candidate = Math.addExact(previous, arc.gain());
                Long best = dp[t][arc.to()];
                if (best == null || candidate > best) {
                    dp[t][arc.to()] = candidate;
                }
            }
        }
        return dp;
    }

    static Long bestDestinationAtMost(Long[][] dp, int target) {
        Objects.requireNonNull(dp, "dp");
        if (dp.length == 0 || target < 0 || target >= dp[0].length) {
            throw new IllegalArgumentException("invalid target");
        }

        Long best = null;
        for (Long[] layer : dp) {
            Long candidate = layer[target];
            if (candidate != null
                    && (best == null || candidate > best)) {
                best = candidate;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        int[] value = {5, 4, -2, 7, 3, 6};
        int[] parent = {-1, 0, 0, 1, 1, 2};

        Long[] tree = bestTreeExact(value, parent, 4);
        for (int k = 0; k < tree.length; k++) {
            System.out.println("Tree exact " + k + ": " + tree[k]);
        }
        System.out.println("Tree at most 3: "
            + bestAtMost(tree, 3));

        Long[] negative = bestTreeExact(
            new int[] {-5}, new int[] {-1}, 1
        );
        System.out.println("Negative exact 1: " + negative[1]);
        System.out.println("Negative at most 1: "
            + bestAtMost(negative, 1));

        List<Arc> arcs = List.of(
            new Arc(0, 1, 4),
            new Arc(0, 2, 2),
            new Arc(1, 3, 5),
            new Arc(2, 3, 3),
            new Arc(1, 2, 1)
        );

        Long[][] paths = bestWalkByEdges(4, arcs, 0, 3);
        System.out.println("DAG exact 2 edges: " + paths[2][3]);
        System.out.println("DAG exact 3 edges: " + paths[3][3]);
        System.out.println("DAG at most 3 edges: "
            + bestDestinationAtMost(paths, 3));
        System.out.println("DAG exact 1 edge: "
            + (paths[1][3] == null ? "unreachable" : paths[1][3]));

        try {
            bestTreeExact(new int[] {1, 2},
                new int[] {-1, 1}, 2);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid tree: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac StructuralResourceDpDemo.java
java StructuralResourceDpDemo
~~~

**Exact stdout:**

~~~text
Tree exact 0: 0
Tree exact 1: 5
Tree exact 2: 9
Tree exact 3: 16
Tree exact 4: 19
Tree at most 3: 16
Negative exact 1: -5
Negative at most 1: 0
DAG exact 2 edges: 9
DAG exact 3 edges: 8
DAG at most 3 edges: 9
DAG exact 1 edge: unreachable
Invalid tree: invalid parent
~~~

### Reading and Verifying the Code

**Tree:** traverses from root 0 in parent-before-child order, then reverses to merge **children before parents**. Since every non-root vertex has one parent, reaching all `n` vertices from root 0 proves a valid rooted tree; otherwise it throws. Caller arrays are never mutated.

**Invalid states:** `Long[]` uses `null` for unreachable `k`; Java never uses `0` to fake a vertex selection. Thus state `k=1` with value **-5** remains valid and is returned for exact count 1.

**Single-use subtrees:** when merging child `v`, the code reads only old `current` and `dp[v]`, writing into a fresh `next`. This mirrors the "previous layer vs. next layer" discipline of 0/1 knapsack.

**Large budgets:** if `budget` exceeds subtree size, the allocated array caps at subtree size. Queries for `k` past the returned array length are unreachable; never index out of bounds.

**Graph:** `paths[t][v]` at layer `t` reads strictly from `paths[t-1]`, so an edge cannot be traversed twice **within one resource step**. It does not require the graph to be a DAG because walk length is bounded by `t`; on cyclic graphs, walks may revisit vertices. Edge gains are `long`, with `Math.addExact` catching sum overflow.

**Exact layer vs. prefix max:** `paths[3][3]=8` answers "reach vertex 3 in exactly 3 edges", while `bestDestinationAtMost(paths,3)=9` answers "reach vertex 3 in at most 3 edges". Both numbers differ and both match their contracts.

**Memory allocation note:** `Long[][]` carries boxed `Long` object overhead; this demo prioritizes clarity of `null` vs. `0L`. Very large inputs can switch to primitive `long[]` plus `boolean[]` validity flags, or sparse storage. Never allocate `maxEdges+1` rows when `maxEdges` exceeds practical RAM; enforce input limits.

## 9. Complexity: Multiplying State Dimensions Alone Underestimates Time

For an `n`-vertex tree and max budget `B`:

- There are at most **`n(B+1)`** states `(u,k)`.
- Each **subtree merge** can inspect all pairs `(a,b)` up to `B`, costing \(O(B^2)\) in a simple upper bound.
- The tree has `n-1` parent–child edges, each corresponding to one child merge.

Hence:

\[
\boxed{T_{\text{tree}}=O(nB^2),\qquad
S_{\text{tree}}=O(nB)}
\]

are **upper bounds** for this approach (excluding minor allocation constants). In practice it runs faster when `a, b` are bounded by **subtree sizes** and `null` states are skipped.

**Never claim time is `O(nB)` merely because there are `nB` cells:** each `F_u[k]` evaluates **many budget splits** across branches. You must count **allocation pairs `(a,b)`**, not just DP table cells.

For a graph with `V` vertices, `E` edges, and edge limit `K`:

- Table `D[t][v]` has \((K+1)V\) cells.
- Each layer `t` scans all `E` edges once.
- Time is \(O((K+1)V+KE)\), commonly written \(O(K(V+E))\) for `K≥1`.
- Space is \(O((K+1)V)\) when keeping all layers to answer exact-step queries.

If only **layer `K`** is needed and transitions read only **layer `K-1`**, two rolling arrays `previous` and `current` reduce state space to **O(V)**. For "at most `K`", you can maintain a running best array across processed layers without storing every layer.

**General rule:**

\[
\text{DP time}
\approx \text{states computed}
+\text{total transition work}.
\]

State dimensionality bounds space, whereas time complexity also depends on **how many transitions each state evaluates**.

## 10. Choosing the Right Resource Representation

Problems express resources in several ways:

| Resource type | Example | Key question to fix |
|---|---|---|
| **Used** | Vertices picked `k`, steps `t` | "Exactly `k`" or "at most `k`"? |
| **Remaining** | Energy `e`, edits left `r` | How much is subtracted per transition? |
| **Max budget** | Capacity `B` | Is leftover capacity allowed? |
| **Layered step** | Time `t`, edges traversed | Is there a base state at `t=0`? |
| **Multiple resources** | `dp[v][fuel][coupons]` | Does the product of dimensions fit in time/RAM? |

A consistent definition might read:

\[
dp[v][used]=\text{best score reaching }v\text{ having used exactly }used.
\]

When consuming `c` more units:

\[
dp[v][used+c]\leftarrow
\operatorname{best}(dp[v][used+c],dp[u][used]+gain).
\]

If framed as **remaining**, update to `remaining-c`. Either framing works, provided you **never switch conventions mid-algorithm**.

If `c=0` or operations replenish resources, dependencies **do not automatically enforce strict resource progress**. You must then inspect structural ordering or another progress metric. For example, zero-cost edges on a cyclic graph can still create cycles in `(v,resource)` space; you cannot run a single topological pass without checking.

### Must the Exact Resource Value Always Be Stored?

Sometimes states can be **pruned** via **dominance**: at the same structural state `v`, if option A uses no more resource than B and scores at least as well as B, then B can be discarded whenever future choices behave monotonically in the resource.

Never prune arbitrarily when:

- The problem requires **exact `k`** resource usage.
- Different resource levels unlock distinct action types.
- Future legality depends on *how* resources were spent, not just the remaining amount.
- Constraints are non-monotonic or multi-objective.

Before applying dominance pruning, prove that **dropping dominated states never eliminates feasible or optimal solutions**.

## 11. Avoid Mixing Structure, Resource, and Objective Value

The three pieces of a DP entry have distinct roles:

~~~text
dp[struct][resource] = optimum
    |        |            |
    |        |            +-- output value (score/cost/count)
    |        +--------------- resource used/remaining
    +------------------------ structural component
~~~

Examples:

- `dp[u][k]=17`: `u` and `k` are **state indices**; `17` is the **value**.
- `dp[v][t]=-4`: `v` and `t` are indices; `-4` is a negative optimal score, **not an invalid state**.
- `dp[v][t]=null`: no walk of `t` edges reaches `v`; **must not be used in addition**.

A common bug is **conflating the optimal value with the resource count**: e.g., defining `dp[u]=best vertex count` and then adding it as if it were total value, or defining `dp[v][k]` initially as "exactly `k`" and later reading it as "at most `k`".

A quick sanity check is stating the invariant as a full sentence:

> "At structure **`X`**, with resource **`R`** under the **exact/at-most/remaining** convention, `dp[X][R]` equals **the optimal value over all valid solutions**."

If you cannot write that sentence consistently for every cell, fix the definition before coding.

## 12. Edge Cases and Testing

| Test case | Expected behavior |
|---|---|
| Single-vertex tree, positive value | Exact 0 = 0, exact 1 = vertex value |
| Single-vertex tree, negative value | Exact 1 negative; at-most 1 = 0 if empty allowed |
| Budget `B=0` | Only empty selection valid if permitted |
| `B` larger than vertex count | No valid exact states beyond vertex count |
| Multi-branch tree | Merge via `a+b` splits preserving parent inclusion |
| Picking grandchild without parent | **Invalid** in ancestor-constrained tree knapsack |
| Input tree with parent cycle or disconnected vertex | Reject as invalid rooted tree |
| All negative values | Never assume valid states must be `≥0` |
| DAG source `s` with no outgoing edges | Only `D[0][s]=0`; `t>0` unreachable |
| Graph with no walk of exact length `K` to target | `D[K][target]` unreachable, even if at-most `K` is reachable |
| Graph with negative edge gains | Negative gains are valid candidates, not replaced by 0 |
| Cyclic graph, finite `K` | `t`-layer DP computes **walks** accurately; does not enforce simple paths |
| Zero resource cost and state cycles | Verify dependency order, not merely budget increments |
| `long` addition overflow | Code uses `Math.addExact`; switch to `BigInteger`/modulo if spec requires |

To verify correctness, build a **brute-force oracle on tiny trees**: enumerate all vertex subsets, keep only empty or root-connected subsets, compute total value and size, and compare the best per `k` against `F_0[k]`. On small graphs and low `K`, enumerate all walks of `t` edges and compare with `D[t][v]`. Never run brute force on large inputs since subset/walk counts grow exponentially.

Tests should stress **the separation between structure and resource**: a high-value node gated behind negative-value ancestors; a layer `t` outperforming `t+1`; and unreachable `k`/`t` values.

## 13. Common Mistakes

1. **Storing only structural state** without resource usage, exceeding the budget when merging branches.
2. **Storing only resource state** without location/subtree, making illegal structural picks.
3. **Incomplete state definition:** `dp[u][k]` leaves unclear whether `k` is "exact" or "at most", or whether `u` is mandatory.
4. **Confusing unreachable with 0**, especially when real values can be negative.
5. **Picking grandchildren without their parent** in root-connected tree knapsack.
6. **Allowing `a=0, b>0` when merging subtrees**, omitting `u` from `F_u[k>0]`.
7. **Reusing the same subtree multiple times during merge** via in-place updates without a `next` array or proper loop order.
8. **Processing parents before children** in tree DP when parents need finalized child tables.
9. **Applying tree budget addition directly to a DAG with shared descendants**, double-counting shared nodes.
10. **Returning `exact[K]` for an "at most `K`" query** without taking the max over smaller layers.
11. **Mixing score into resource or vice versa**, breaking units across transitions.
12. **Updating within the same layer `t`** in step-limited DP, miscounting edges traversed.
13. **Scanning insufficient edges per layer `t`**, missing paths from other predecessors.
14. **Skipping source initialization at `t=0`**, leaving all walks uninitialized.
15. **Confusing walks with simple paths** on cyclic graphs.
16. **Claiming `O(nB)` time just because tree DP has `nB` states**, ignoring the `O(B²)` merge cost.
17. **Failing to cap resource loops** by budget and subtree size, causing out-of-bounds access or wasted allocations.
18. **Ignoring negative inputs and overflow**, letting `max` pick bogus states or wrapped values.
19. **Compressing memory too early**, overwriting prior-layer states still needed by transitions.
20. **Stacking multiple resource dimensions without checking their product**, exceeding memory budgets despite mathematical correctness.

## 14. Designing States for a New Problem

When facing a DP problem combining structure and resource constraints:

1. **Name the structural part**: vertex `v`, subtree `u`, interval `[l,r]`, index `i`—which pieces decompose cleanly?
2. **Name the resource**: chosen count, capacity, energy, steps, operations—what are its units?
3. **Fix the convention**: exact, at most, or remaining? Is zero allowed?
4. **Define validity**: e.g., on trees `k>0` forces `u`; on graphs a walk from `s` to `v` of exactly `t` edges.
5. **Write base cases**: empty set, source at `t=0`, leaf or unreachable states.
6. **Identify dependency edges**: child→parent in trees; layer `t-1`→`t` for edges; ensure acyclic order for other dimensions.
7. **Write transitions with resource updates**: split `a+b` for branch merges; `t→t+1` across edges.
8. **Prove structural validity**: no orphan grandchildren, no repeated subtree merges, no invalid walks.
9. **Prove optimality**: every valid solution decomposes along transitions, and `max`/`min` picks the optimum.
10. **Handle unreachable states** via explicit sentinel, flag, or `null`, especially with negative scores.
11. **Return output matching the convention**: `exact[K]` or `max` over `0..K`; report unreachable when no solution exists.
12. **Compute true cost**: states times transition work, plus memory of the full dimension product.
13. **Test counterexamples**: zero budget, negative scores, ancestor-gated high nodes, better solutions at `t<K`, and unreachable targets.

## 15. Self-Check Exercises

**Exercise 1 — Meaning of both dimensions.** In `dp[u][k]` for tree knapsack, what do `u` and `k` represent? Why isn't `dp[u]` alone sufficient?

*Answer:* `u` identifies the **subtree rooted at `u`**; `k` is the **exact number of vertices chosen**. Keeping only `dp[u]` makes it impossible to split budget across child subtrees and respect the total vertex cap.

**Exercise 2 — Ancestor gating.** Given root 0 (value 2), child 1 (value -10), grandchild 2 (value 100), budget 2, and root-connected requirement, can we pick `{0,2}` for 102?

*Answer:* **No.** Picking 2 requires picking ancestor 1. With at most 2 vertices, only empty (0), `{0}` (2), and `{0,1}` (-8) are valid; answer is **2**. Only budget `≥3` unlocks \(2-10+100=92\).

**Exercise 3 — Empty set and negative values.** A single-vertex tree has root value -5 and budget 1. How do "exact 1" and "at most 1" differ?

*Answer:* **Exact 1 = -5**; **at most 1 = 0** when empty selection is allowed. Never return `exact[1]` blindly for an at-most query.

**Exercise 4 — Branch merging.** Why does merging `F_v[b]` into `current[a]` allow `b>0` only when `a>0`?

*Answer:* When `b>0`, `v`'s selection includes `v`. Connecting it to `u` via edge `u-v` requires `u` to be chosen, which holds iff `a>0`. Allowing `a=0` would produce a set omitting `u`, violating `F_u[k>0]`.

**Exercise 5 — Edge layers.** In the Section 7 DAG, best score to vertex 3 in exactly 2 edges is 9, and in exactly 3 edges is 8. What must **"at most 3 edges"** return?

*Answer:* **9**, the max across layers `t≤3`. Do not return 8 simply because `K=3`.

**Exercise 6 — Cycles.** Why does `D[t][v]` transitioning from `t-1` to `t` still have a valid evaluation order even if the original graph has cycles?

*Answer:* Every transition **increments `t` by 1**, so the **expanded state graph `(v,t)`** can never revisit a state at the same `t`. However, it optimizes **walks that may repeat vertices**, not simple paths.

**Exercise 7 — Complexity.** Tree DP has `n` vertices and `B+1` resource levels. Why is the time bound `O(nB²)` rather than `O(nB)`?

*Answer:* Each child merge checks multiple budget splits `a+b`, bounded by `O(B²)`. There are `O(n)` parent–child merges across the tree, giving `O(nB²)`.

**Exercise 8 — Shared descendants.** Two branches of a DAG share a descendant `x`. Can you sum vertex counts from both branches like merging subtrees of a tree?

*Answer:* **Not automatically.** DAG branches can **overlap** at `x`, so summing counts or values may double-count `x`. You need a different state model or decomposition handling shared intersections.

**Summary:** **Separating structural states from resource states** lets DP track simultaneously **which structure is being solved** and **how many resource units are consumed**. Tree knapsack uses `F_u[k]`, processes **children before parents**, and **splits budgets `a+b`** across disjoint branches; step-limited path DP uses `D[t][v]`, iterates **increasing `t`**, and transitions from **layer `t-1`**. Correctness depends on distinguishing **exact vs. at-most**, **unreachable vs. 0**, and ensuring dependencies remain intact when compressing or updating tables.
