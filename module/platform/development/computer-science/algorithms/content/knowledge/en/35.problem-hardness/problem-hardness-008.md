# Parameterized Algorithms and Bounded Search Trees

**Parameterized algorithms** are a way of designing and analyzing solutions for hard problems by separating input size `n` from a **parameter k** that captures the hard part of the problem. Instead of only asking whether an algorithm runs in polynomial time in n across all cases, we ask: **When k is small, can we solve the problem exactly in some function of k times a fixed-degree polynomial in n?**

This is the core of **parameterized complexity**. Unlike heuristics or plain timeouts, an **FPT** (*fixed-parameter tractable*) algorithm provides **absolute correctness guarantees** and a mathematically provable runtime bound.

This lesson belongs to the **Problem Hardness** topic. The running example is **Vertex Cover parameterized by k**: given an undirected graph and a budget k, find a set of at most k vertices such that **every edge** has at least one endpoint in the set. We progress from `n^k` brute force, to a depth-k search tree, forced-vertex reduction rules, matching lower bounds, and **kernelization**. Standalone Java 17+ code returns **a concrete solution**, verifies it, and cross-checks against brute force over thousands of cases.

## 1. Definition of a parameterized problem

A parameterized problem takes an input consisting of an object x and a nonnegative integer parameter k:

```text
INSTANCE: (x,k)
QUESTION: Does there exist a valid solution satisfying condition k?
```

For Vertex Cover:

```text
Input:
  G=(V,E), simple undirected graph
  k>=0, vertex budget

Question:
  Exists S subset V such that |S|<=k
  and for every edge {u,v} in E:
      u in S OR v in S ?
```

Denote `n=|V|`, `m=|E|`. **Parameter k is not always small**; this approach is especially useful when k is small relative to n or when the problem structure has another small parameter.

**Examples:**

- A star graph with one center connected to 1,000 leaves: `n=1001`, yet optimal Vertex Cover needs only **k=1** (pick the center).
- A triangle with three edges: needs at least **k=2**.
- An odd cycle C5: needs at least **k=3**.
- Three disjoint edges sharing no vertices: needs at least **k=3**.

The graph can be huge while k is small. However, parameterization **does not automatically make every hard problem easy**: an algorithm with a suitable complexity must be found, and not every problem is FPT under every parameter.

### 1.1. What is an FPT algorithm?

A problem belongs to **FPT with respect to parameter k** if there is an algorithm solving it exactly in time:

```text
T(n,k) <= f(k) * n^c
```

where `f` is a computable function **depending only on k**, and `c` is a **constant independent of k**. One may replace n with input encoding size `N`, or write `f(k)*poly(N)` in general.

Examples:

```text
2^k * (n+m)
3^k * n^2
k! * n^3
```

all have **FPT form**, because the exponent of n does not grow with k. An FPT algorithm can still be very slow when k is large: `2^50` is huge, and `k!` grows especially fast.

**Note:** `2^k * (n+m)` is FPT in total graph size. Writing `f(k)*poly(n+m)` is also accurate; m can be O(n²) in a simple graph.

### 1.2. How does XP differ from FPT?

An algorithm belongs to **XP** (*slice-wise polynomial*) if its runtime has the form:

```text
T(n,k) <= n^{f(k)} * poly(k)
```

for every **fixed** k, it is polynomial in n, yet **the polynomial degree is allowed to depend on k**.

Examples:

```text
n^k
n^(k+2)
```

are XP forms, **not a proof of FPT**. Brute-forcing all k-vertex subsets can require `C(n,k)` choices, upper-bounded by `O(n^k)`; this is the natural XP solution for Vertex Cover, yet one cannot conclude “FPT because k is a small constant in tests.”

| Property | FPT | XP |
| --- | --- | --- |
| Runtime form | `f(k)*n^c` | `n^{f(k)}` |
| Exponent of n | Constant independent of k | Can grow with k |
| When k is fixed | Polynomial | Polynomial |
| Guarantee when n is large and k is small | Often more suitable | Can be very slow due to `n^k` |
| Example form | `2^k*n²` | `n^k` |

Every FPT algorithm can be viewed as giving XP membership under suitable bounding, yet **not every XP solution is FPT**. For a specific problem, claiming **it has no FPT solution** usually requires parameterized complexity assumptions or results, not merely seeing an XP algorithm.

### 1.3. Parameterization differs from approximation

- **Exact FPT:** May cost `2^k`, yet yes/no results and returned solutions are **exact**.
- **Approximation:** May run polynomial in n and find a near-optimal solution within a ratio, yet **not necessarily optimal**.
- **Heuristic:** Often effective in practice, yet may lack guarantees on solution quality or complexity.
- **Timeout/cutoff:** Stopping after a budget may return “unknown” if unfinished; **never turn a timeout into a NO conclusion**.

A parameterized algorithm can combine kernels, branch-ordering heuristics, or approximations to obtain good bounds, yet exact conclusions must still rest on **sound** rules and bounded exhaustive search.

## 2. Model problem: Vertex Cover with budget k

Given a simple undirected graph G, a **vertex cover** is a vertex set S such that **every edge has at least one endpoint in S**.

Triangle example:

```text
Vertices: {0,1,2}
Edges: {(0,1),(1,2),(0,2)}

k=1: NO
k=2: YES, e.g., S={0,1}
```

One vertex cannot cover all three edges of a triangle, whereas two vertices can.

### 2.1. Decision problem and optimization problem

**Decision:** “Is there a cover of size at most k?” Returns **YES/NO**.

**Solution construction:** If YES, return the vertex set S as a **witness**; then independently verify S by scanning every edge.

**Optimization:** “What is the smallest cover size?” One can call the decision solver for increasing k from 0 to K:

```text
for k=0..K:
    if findCover(G,k) returns YES:
        return this cover as minimum
return "no cover of size <= K"
```

Monotonicity: if a cover of size ≤k exists, a cover of size ≤k+1 also exists. Thus **iterative deepening on the parameter** is correct; the first k returning YES yields an optimal solution. If lower/upper bounds are known, the search for k can be improved while ensuring the solver returns accurate YES/NO. **Do not call this binary search on sorted data:** we are searching for a feasibility threshold in k.

### 2.2. n^k brute force is not enough for FPT

Trying all sets S with at most k vertices:

```text
sum_{i=0..k} C(n,i) <= O(n^k) for k>=1
```

Each set checks all m edges. Complexity has the form `n^{O(k)}*poly(n+m)`; the exponent of n still depends on k. This is an XP algorithm, not a proven FPT solution.

**Alternative idea:** Only decide between **the two endpoints of an uncovered edge**; every solution must make this choice, and budget k drops by at least 1 at each level. Thus branching depends on k rather than directly on the number of subsets of n.

## 3. Bounded search tree by parameter

Let `E'` be the set of **uncovered edges** under already chosen vertices, and `r` be the remaining budget (initially `r=k`).

If no uncovered edges remain, we have found a vertex cover and return YES with the vertex list.

If `r=0` and uncovered edges remain, return NO.

If an uncovered edge `{u,v}` exists, **every vertex cover must pick at least one of u, v**. Thus we have two **exhaustive** branches:

```text
SEARCH(E',r):
    if E' empty: YES
    if r == 0: NO

    choose an uncovered edge {u,v}

    Branch 1:
      include u, remove edges incident to u
      SEARCH(remainder, r-1)

    Branch 2:
      include v, remove edges incident to v
      SEARCH(remainder, r-1)

    if either branch succeeds: YES
    otherwise: NO
```

**Basis of correctness** lies in the constraint of that exact edge `{u,v}`. If a solution S omits u, it **must contain v**. If S omits v, it **must contain u**. Even if S contains both, at least one branch can still reach a solution (in one branch, S remains a candidate).

### 3.1. Why is it called a “bounded search tree”?

The tree has at most two children per node; on every branch budget r decreases by 1. Maximum search depth is k (excluding base-case return checks). Maximum number of nodes:

```text
1 + 2 + 4 + ... + 2^k
    = 2^(k+1)-1
    = O(2^k).
```

Each node scanning edges and vertices to find an uncovered edge uses `O(n+m)`, so:

```text
T(n,m,k) = O(2^k * (n+m)).
```

This has **FPT** form. It can still be large for high k, yet **the exponent of input size does not grow with k** like `n^k`.

### 3.2. Using invariants instead of relying on luck

At every node:

- The `selected` set holds chosen vertices; the same vertex is never picked twice on a branch.
- An edge is covered if at least one endpoint is in `selected`.
- r is the number of new vertices still allowed to be picked.
- Feasibility at a node means **≤r vertices can be added to cover all uncovered edges**.

Every branch reduces r and never discards a valid solution without a proven pruning condition. Ordering heuristics to find solutions earlier are fine, yet **no branch still able to hold a solution may be deleted**.

## 4. Forced reduction rule: vertex degree > r

Consider the **residual graph** consisting only of uncovered edges. The residual degree of v is the number of uncovered edges incident to v.

If:

```text
degreeResidual(v) > r,
```

then v **must belong to every remaining vertex cover of size ≤r**.

**Proof:** Suppose v is not picked. Each of the more than r edges incident to v must be covered by its **other endpoint**. Because the graph is simple, those other endpoints are **distinct** vertices. More than r vertices would be needed, contradicting budget r. Hence v must be picked.

Applying the rule:

```text
choose v;
mark v selected;
r = r-1;
recompute residual graph.
```

This is a **safe reduction rule**, not a speculative heuristic. If the subsequent branch fails, we must **backtrack** and unselect v before returning to the parent level.

### 4.1. Star example

```text
V={0,1,2,3,4,5,6}
E={(0,1),(0,2),(0,3),(0,4),(0,5),(0,6)}
k=1.
```

The residual degree of vertex 0 is 6, greater than r=1, so every cover of size 1 must include 0. Selecting 0 covers all six edges, leaving r=0 and no edges. Exact solution `{0}`.

If k=0 and edges remain, immediately conclude NO; no vertex needs to be picked.

### 4.2. Why is the simple-graph assumption needed?

If **parallel edges** existed, having >r incident edges would not imply >r distinct neighbors. If **self-loops** existed, that endpoint would be directly forced by the edge-covering definition. The Java code in this lesson **rejects self-loops and duplicate edges**, ensuring the degree rule uses valid assumptions. When extending to multigraphs, handle duplicate edges/self-loops or convert to an equivalent simple graph properly.

## 5. Edge bound after degree reduction: m' ≤ r²

After processing all vertices with residual degree >r, we have:

```text
maxResidualDegree <= r.
```

If a remaining cover uses at most r vertices, each chosen vertex can cover at most r uncovered edges. Thus r vertices cover at most:

```text
r * r = r^2 edges.
```

Hence if the uncovered edge count `m'` satisfies:

```text
m' > r^2
```

then **certainly no solution exists** within remaining budget r.

### 5.1. Odd cycle C5 example

```text
E={(0,1),(1,2),(2,3),(3,4),(4,0)}
k=2.

max degree = 2 <= k
m'=5
k^2=4
m'>k², so NO.
```

Matches reality: C5 needs at least 3 vertices to cover all edges.

**Order is critical:** One must apply the **forced selection of degree >r vertices** before concluding from `m'>r²`. If a vertex of degree >r still exists, a chosen vertex could cover more than r edges, making the `r²` deduction **invalid** at that point.

### 5.2. Connection to kernelization

**Kernelization** is a polynomial-time transformation from `(G,k)` to an equivalent `(G',k')` preserving the YES/NO answer, where output size is bounded by a function of k alone.

After the high-degree rule:

- If `m'>r²`, return NO immediately.
- If `m'≤r²`, at most `2m'≤2r²` **vertices still have at least one incident edge**.
- Isolated vertices do not affect Vertex Cover and can be dropped from the kernel.
- Since `r≤k` initially, the residual part (after dropping isolated vertices) has O(k²) edges/vertices.

This is the **quadratic kernel** idea for Vertex Cover. In the Java code, instead of building a separate kernel graph object, the solver **checks the edge bound directly** and works over uncovered edges. The kernel argument still proves why the “hard” core compresses in terms of k.

Do not mistake `k²` for an allowed bound on original edges: a star graph has many edges yet k=1 still has a solution, thanks to picking the center vertex before applying the bound.

## 6. Lower bound from a vertex-disjoint matching

A **matching** is a set of edges sharing no endpoints. If a matching has t disjoint edges, **any vertex cover must pick at least t vertices**, because each edge in the matching needs its own endpoint.

```text
matchingSize > r  => NO
```

We can find a **maximal matching** greedily:

```text
matching = empty
for each uncovered edge {u,v}:
    if neither endpoint has been matched:
        add edge {u,v}
```

**Maximal** means no edge can be added while keeping edges disjoint; it **need not be a maximum matching** (a matching with the largest possible number of edges). Still, **any matching** gives a valid lower bound on vertex cover size, so greedy suffices to prune safely whenever more than r edges are found.

### 6.1. Three disjoint edges example

```text
V={0,1,2,3,4,5}
E={(0,1),(2,3),(4,5)}
k=2.
```

All three edges are vertex-disjoint; matching size is 3. Any cover must pick at least one endpoint from **each** edge, needing ≥3 vertices. The matching lower bound concludes NO.

In this example:

```text
max degree = 1 <= k
m=3 <= k²=4
```

so the edge-bound rule **does not prune the branch**, whereas matching prunes it immediately. This is why combining multiple rules that are **all safe yet independent in strength** is valuable.

### 6.2. Matching does not decide every case

If greedy matching finds t≤r, do **not** conclude YES. It only proves the optimal solution needs **at least t** vertices, without guaranteeing t vertices form a vertex cover. On a triangle, a matching can have only 1 edge, yet an optimal vertex cover needs 2 vertices.

## 7. Processing order in the exact solver

At each DFS node in the program:

```text
DFS(selected,r):
    compute all uncovered edges E'
    if E' empty: YES
    if r == 0: NO

    if some residual degree(v)>r:
        select v (forced)
        recurse with r-1
        undo selection on failure
        return result

    // Now every residual degree <= r:
    if |E'| > r*r: NO

    matching = greedy maximal matching of E'
    if |matching|>r: NO

    pick one uncovered edge {u,v}
    select u; recurse with r-1; undo on failure
    select v; recurse with r-1; undo on failure

    if both branches fail: NO
```

This ordering ensures every pruning step has a **proven precondition**. High-degree reduction and matching do not replace branching in remaining cases.

### 7.1. Returning YES must provide a witness

In Java, `boolean[] selected` holds the current choice. When recursion finds a solution, the program **keeps** the selected vertices along the successful path. When a branch fails, it **unselects** that branch's vertex before trying the other branch. Finally, `solve` collects indices v with `selected[v]` and verifies:

```text
|selected| <= k
AND
for every edge {u,v}:
    selected[u] OR selected[v].
```

This checks the **concrete solution**. Simply returning `true` without proper backtracking could assemble a cover containing vertices from **failed branches**.

### 7.2. NO pruning must have a proven reason

Three safe NO cases:

1. **Out of budget:** `r=0` while at least one edge remains.
2. **Too many edges:** residual degrees ≤r already verified yet `m'>r²`.
3. **Matching too large:** `r+1` pairwise disjoint residual edges exist.

Never use “searched too long,” “estimated bound looks bad,” or “greedy didn't find a solution” to return NO in an exact algorithm. Such heuristics may **order branches**, not eliminate unproven branches.

## 8. Proof of correctness of FPT Vertex Cover

### 8.1. Invariant of DFS state

Each state consists of selected vertices S and budget r. Remaining edges E' are exactly those with neither endpoint in S. Claim:

```text
DFS(S,r) = YES
  iff
exists S' subset V\S with |S'|<=r
such that S union S' covers every original edge.
```

**Base case:** If E' is empty, S already covers all edges → YES. If r=0 and E' is nonempty, no vertices can be added → NO.

**High-degree reduction:** If v has more than r distinct neighbors in E', every valid S' must contain v. Hence picking v and recursing with r−1 preserves feasibility.

**Edge bound:** If all residual degrees ≤r yet `m'>r²`, E' cannot be covered by ≤r vertices; returning NO discards no solution.

**Matching bound:** If E' contains >r disjoint edges, every S' needs >r vertices; returning NO discards no solution.

**Branching:** For edge `{u,v}∈E'`, every S' covering E' contains u or v. Hence the original subproblem is feasible **if and only if** at least one branch picking u or v is feasible with budget r−1. Induction on r yields correctness.

### 8.2. Termination and depth

On every recursive DFS call, at least one new vertex is selected and r decreases by 1. Because r is nonnegative and starts at k, recursion depth is bounded by k+1 (including the root). No recursive loop leaves r unchanged, so the search terminates.

**Implementation note:** For very large k, Java recursion can hit stack limits. FPT analysis does not erase physical JVM resource limits; the program is designed to illustrate the problem for small or moderate k.

### 8.3. Complexity

The DFS tree has at most `O(2^k)` nodes when unpruned. At each node:

- Allocate `degree` array of size n: `O(n)`.
- Scan m edges to compute degrees and uncovered edges: `O(m)`.
- Check degrees, `r²` bound, and greedy matching via edge scan: `O(n+m)`.
- Final witness check: `O(n+m)`.

Therefore:

```text
Time = O(2^k * (n+m))
Space (excluding read-only graph storage)
     = O(n+k) for selected/degrees/matching/recursion.
```

The `degree` and `matched` arrays of **each call** can live simultaneously on the stack across recursion levels. In the **specific Java implementation** below, workspace is not reused across recursion levels, so a safe auxiliary space bound is:

```text
O(k*n + k)
```

plus `O(n+m)` input graph storage. Reusing/releasing temporary buffers across levels can reduce implementation space, yet do not report `O(n)` if multiple n-element arrays coexist simultaneously.

Total including graph storage:

```text
O(n+m + k*n + k).
```

With explicit kernelization, residual size shrinks to `O(k²)`, yet an algorithm does **not automatically achieve `O(2^k*k²)` runtime merely by citing the kernel bound**: initial graph construction/scanning, kernelization cost, and data structures also count. The `O(2^k*(n+m))` bound above is safe for the current code.

## 9. How kernel, branching, and matching work together

| Component | Conclusion when triggered | Why is it sound? | Effect |
| --- | --- | --- | --- |
| `degree(v)>r` | **Force pick v** | Skipping v requires picking >r neighbors | Reduces r without two-way branching |
| `maxDegree≤r && m'>r²` | **NO** | r vertices cover at most r² edges | Quickly eliminates infeasible inputs |
| Matching has `t>r` | **NO** | Each disjoint edge needs a separate endpoint | Solution lower bound |
| Pick edge `{u,v}` | **Branch pick u or v** | At least one endpoint must be in the cover | Complete search of depth ≤k |
| E' empty | **YES + witness** | All edges covered | Successful termination |
| E' nonempty, r=0 | **NO** | No vertex budget left | Infeasible termination |

Safe rules may be reordered reasonably to optimize runtime, provided **preconditions** are preserved: notably `m'>r²` is valid only after all residual degrees ≤r are confirmed. Greedy matching gives a lower bound, not a direct cover.

## 10. Hand-traced examples

### 10.1. Star, k=1

```text
Edges: {(0,1),(0,2),(0,3),(0,4),(0,5),(0,6)}
k=1, degree(0)=6>1

Forced: choose vertex 0.
Residual edges: none.
Answer: YES, cover={0}.
```

### 10.2. Triangle, k=1 and k=2

```text
E={(0,1),(1,2),(0,2)}.

k=1:
  all degrees=2>1, force one vertex;
  residual still contains one edge with r=0.
  => NO.

k=2:
  choose endpoint 0 of edge (0,1);
  residual edge (1,2), choose 1.
  => YES, cover={0,1}.
```

### 10.3. Cycle C5, k=2

```text
E={(0,1),(1,2),(2,3),(3,4),(4,0)}
k=2
maxDegree=2<=k
m=5>k²=4
=> NO.
```

For k=3, a 3-vertex cover exists, e.g., `{0,1,3}`. No contradiction: increasing budget can turn NO into YES.

### 10.4. Three independent edges, k=2

```text
E={(0,1),(2,3),(4,5)}
k=2

maxDegree=1<=2
m=3<=2²
matching size=3>2
=> NO.
```

This is an example where matching prunes when the `r²` edge bound is not yet strong enough.

### 10.5. Graph with no edges

```text
n=4, m=0, k=0
S={} covers every edge (vacuously).
=> YES, cover=[].
```

Isolated vertices need not be selected merely to reach count k; the condition is **at most k**, not **exactly k**.

## 11. Complete Java 17+ program

**Filename: `ParameterizedVertexCoverDemo.java`.** Solves Vertex Cover on **simple undirected graphs with no self-loops or duplicate edges**, vertices numbered 0 to n−1. Valid inputs have `k>=0`; empty graphs and isolated vertices are allowed.

Parts:

- `Graph`: validates indices, rejects self-loops/duplicate edges; copies edge list for immutability.
- `solve(g,k)`: finds one vertex cover of size ≤k if one exists; returns `feasible`, vertex list, and node/pruning statistics.
- `dfs`: applies high-degree rule, m'>r² rule, matching, then two-endpoint branching.
- `covers`: verifies the witness has distinct vertices and covers all edges.
- `minimumUpTo(g,maxK)`: increments k from 0, returning optimal solution if size ≤maxK.
- `bruteFeasible`: **independent** oracle enumerating all vertex subsets for n≤20; for testing only, **not** used by the main solver.
- `exhaustiveTests`: checks **all 2^10=1024 labeled simple graphs on 5 vertices** and every k from 0 to 5, totaling **6144 cases**.
- `randomTests`: checks an extra **700 random graphs** with n from 0 to 9; verifies decisions and witness validity.

Every YES result is checked for ≤k vertices and full edge coverage; every NO result in the test suite is compared against the subset-enumeration oracle. Stats `forced`, `edgePrunes`, `matchingPrunes` count rule activations across **visited nodes** — not the vertices in the final solution, nor CPU time measurements.

```java
import java.util.*;

public class ParameterizedVertexCoverDemo {
    record Edge(int u, int v) {}

    record Graph(int n, List<Edge> edges) {
        Graph {
            if (n < 0) throw new IllegalArgumentException("negative n");
            Objects.requireNonNull(edges, "edges");
            Set<Long> keys = new HashSet<>();
            for (Edge e : edges) {
                Objects.requireNonNull(e, "edge");
                if (e.u() < 0 || e.v() < 0 || e.u() >= n
                        || e.v() >= n || e.u() == e.v()) {
                    throw new IllegalArgumentException(
                            "expect simple undirected graph");
                }
                int a = Math.min(e.u(), e.v());
                int b = Math.max(e.u(), e.v());
                long key = ((long) a << 32) | (b & 0xffffffffL);
                if (!keys.add(key)) {
                    throw new IllegalArgumentException("duplicate edge");
                }
            }
            edges = List.copyOf(edges);
        }
    }

    static Graph graph(int n, int... endpoints) {
        if (endpoints.length % 2 != 0) {
            throw new IllegalArgumentException("odd edge endpoint count");
        }
        List<Edge> edges = new ArrayList<>();
        for (int i = 0; i < endpoints.length; i += 2) {
            edges.add(new Edge(endpoints[i], endpoints[i + 1]));
        }
        return new Graph(n, edges);
    }

    static class Stats {
        long nodes;
        long forced;
        long edgePrunes;
        long matchingPrunes;
    }

    record Result(
            boolean feasible,
            List<Integer> cover,
            long nodes,
            long forced,
            long edgePrunes,
            long matchingPrunes) {}

    // Search for a vertex cover containing at most budget vertices.
    static Result solve(Graph g, int budget) {
        Objects.requireNonNull(g, "graph");
        if (budget < 0) {
            throw new IllegalArgumentException("negative budget");
        }
        boolean[] selected = new boolean[g.n()];
        Stats stats = new Stats();
        boolean ok = dfs(g, budget, selected, stats);
        List<Integer> answer = new ArrayList<>();
        if (ok) {
            for (int v = 0; v < selected.length; v++) {
                if (selected[v]) answer.add(v);
            }
            if (answer.size() > budget || !covers(g, answer)) {
                throw new AssertionError("incorrect witness");
            }
        }
        return new Result(ok, List.copyOf(answer), stats.nodes,
                stats.forced, stats.edgePrunes, stats.matchingPrunes);
    }

    static boolean dfs(Graph g, int remaining,
                       boolean[] selected, Stats stats) {
        stats.nodes++;

        int[] degree = new int[g.n()];
        int uncovered = 0;
        Edge first = null;
        for (Edge e : g.edges()) {
            if (!selected[e.u()] && !selected[e.v()]) {
                uncovered++;
                degree[e.u()]++;
                degree[e.v()]++;
                if (first == null) first = e;
            }
        }
        if (uncovered == 0) return true;
        if (remaining == 0) return false;

        // Safe reduction: if deg(v) > remaining,
        // EVERY cover of size <= remaining must include v.
        for (int v = 0; v < degree.length; v++) {
            if (degree[v] > remaining) {
                stats.forced++;
                selected[v] = true;
                if (dfs(g, remaining - 1, selected, stats)) {
                    return true;
                }
                selected[v] = false;
                return false;
            }
        }

        // At this point, residual max degree <= remaining.
        // A cover of size <= remaining can cover <= remaining^2
        // uncovered edges. More edges means impossible.
        if ((long) uncovered > (long) remaining * remaining) {
            stats.edgePrunes++;
            return false;
        }

        // Greedy maximal matching is a valid LOWER BOUND
        // on the number of distinct cover vertices required.
        boolean[] matched = new boolean[g.n()];
        int matching = 0;
        for (Edge e : g.edges()) {
            if (selected[e.u()] || selected[e.v()]) continue;
            if (!matched[e.u()] && !matched[e.v()]) {
                matched[e.u()] = true;
                matched[e.v()] = true;
                matching++;
                if (matching > remaining) {
                    stats.matchingPrunes++;
                    return false;
                }
            }
        }

        // Branch on an uncovered edge {u,v}: any cover must
        // contain u or v. Each branch consumes one unit of k.
        int u = first.u(), v = first.v();
        selected[u] = true;
        if (dfs(g, remaining - 1, selected, stats)) return true;
        selected[u] = false;

        selected[v] = true;
        if (dfs(g, remaining - 1, selected, stats)) return true;
        selected[v] = false;
        return false;
    }

    static boolean covers(Graph g, List<Integer> cover) {
        boolean[] in = new boolean[g.n()];
        for (int v : cover) {
            if (v < 0 || v >= g.n() || in[v]) return false;
            in[v] = true;
        }
        for (Edge e : g.edges()) {
            if (!in[e.u()] && !in[e.v()]) return false;
        }
        return true;
    }

    static Optional<Result> minimumUpTo(Graph g, int maxK) {
        for (int k = 0; k <= maxK; k++) {
            Result r = solve(g, k);
            if (r.feasible()) return Optional.of(r);
        }
        return Optional.empty();
    }

    // An independent exhaustive oracle for SMALL graphs only.
    // It enumerates all 2^n subsets, not used by dfs.
    static boolean bruteFeasible(Graph g, int budget) {
        if (g.n() > 20) {
            throw new IllegalArgumentException("oracle: n > 20");
        }
        int maxMask = 1 << g.n();
        for (int mask = 0; mask < maxMask; mask++) {
            if (Integer.bitCount(mask) > budget) continue;
            boolean valid = true;
            for (Edge e : g.edges()) {
                boolean u = (mask & (1 << e.u())) != 0;
                boolean v = (mask & (1 << e.v())) != 0;
                if (!u && !v) {
                    valid = false;
                    break;
                }
            }
            if (valid) return true;
        }
        return false;
    }

    static void check(Graph g, int budget) {
        Result got = solve(g, budget);
        boolean expected = bruteFeasible(g, budget);
        if (got.feasible() != expected
                || got.feasible() && (!covers(g, got.cover())
                || got.cover().size() > budget)) {
            throw new AssertionError(
                    "mismatch: n=" + g.n() + ", k=" + budget
                    + ", edges=" + g.edges() + ", result=" + got);
        }
    }

    static int exhaustiveTests() {
        List<Edge> pairs = new ArrayList<>();
        for (int u = 0; u < 5; u++) {
            for (int v = u + 1; v < 5; v++) {
                pairs.add(new Edge(u, v));
            }
        }
        int cases = 0;
        for (int mask = 0; mask < (1 << pairs.size()); mask++) {
            List<Edge> chosenEdges = new ArrayList<>();
            for (int b = 0; b < pairs.size(); b++) {
                if ((mask & (1 << b)) != 0) {
                    chosenEdges.add(pairs.get(b));
                }
            }
            Graph g = new Graph(5, chosenEdges);
            for (int k = 0; k <= 5; k++) {
                check(g, k);
                cases++;
            }
        }
        return cases;
    }

    static int randomTests() {
        SplittableRandom random = new SplittableRandom(20261110L);
        int cases = 0;
        for (int t = 0; t < 700; t++) {
            int n = random.nextInt(10); // includes n=0
            List<Edge> edges = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    if (random.nextInt(3) == 0) {
                        edges.add(new Edge(u, v));
                    }
                }
            }
            Graph g = new Graph(n, edges);
            int k = random.nextInt(n + 1);
            check(g, k);
            cases++;
        }
        return cases;
    }

    static void show(String name, Graph g, int k) {
        Result r = solve(g, k);
        System.out.println(name + " (k=" + k + "): "
                + (r.feasible() ? "YES cover=" + r.cover() : "NO")
                + " [nodes=" + r.nodes()
                + ", forced=" + r.forced()
                + ", edgePrunes=" + r.edgePrunes()
                + ", matchingPrunes=" + r.matchingPrunes()
                + "]");
    }

    public static void main(String[] args) {
        Graph star = graph(7, 0,1, 0,2, 0,3, 0,4, 0,5, 0,6);
        Graph triangle = graph(3, 0,1, 1,2, 0,2);
        Graph cycle5 = graph(5, 0,1, 1,2, 2,3, 3,4, 4,0);
        Graph matching3 = graph(6, 0,1, 2,3, 4,5);

        show("Star", star, 1);
        show("Triangle", triangle, 1);
        show("Triangle", triangle, 2);
        show("Odd cycle C5", cycle5, 2);
        show("Odd cycle C5", cycle5, 3);
        show("Three disjoint edges", matching3, 2);
        show("Empty graph", graph(4), 0);

        Optional<Result> optimum = minimumUpTo(cycle5, 4);
        System.out.println("C5 minimum within cap 4: "
                + optimum.map(r -> r.cover().size())
                        .orElse(-1));

        int exhaustive = exhaustiveTests();
        int random = randomTests();
        System.out.println("Oracle QA: PASS ("
                + exhaustive + " exhaustive graph-budget cases, "
                + random + " random cases)");
    }
}
```

### 11.1. Compiling and running

Save the entire code to `ParameterizedVertexCoverDemo.java`, using JDK 17 or later:

```bash
javac ParameterizedVertexCoverDemo.java
java ParameterizedVertexCoverDemo
```

**Exact stdout:**

```text
Star (k=1): YES cover=[0] [nodes=2, forced=1, edgePrunes=0, matchingPrunes=0]
Triangle (k=1): NO [nodes=2, forced=1, edgePrunes=0, matchingPrunes=0]
Triangle (k=2): YES cover=[0, 1] [nodes=3, forced=0, edgePrunes=0, matchingPrunes=0]
Odd cycle C5 (k=2): NO [nodes=1, forced=0, edgePrunes=1, matchingPrunes=0]
Odd cycle C5 (k=3): YES cover=[0, 1, 3] [nodes=4, forced=1, edgePrunes=0, matchingPrunes=0]
Three disjoint edges (k=2): NO [nodes=1, forced=0, edgePrunes=0, matchingPrunes=1]
Empty graph (k=0): YES cover=[] [nodes=1, forced=0, edgePrunes=0, matchingPrunes=0]
C5 minimum within cap 4: 3
Oracle QA: PASS (6144 exhaustive graph-budget cases, 700 random cases)
```

### 11.2. Explanation of test results

- **Star k=1:** Picks center 0 via high-degree rule, only 2 DFS nodes, solution `[0]`.
- **Triangle k=1:** Forced to pick one vertex, leaving one edge and zero budget, concludes NO.
- **Triangle k=2:** Picks `[0,1]` covering all three edges; YES.
- **C5 k=2:** Pruned via `m'=5 > k²=4`, no branching needed.
- **C5 k=3:** Solution `[0,1,3]`, exactly three vertices.
- **Three disjoint edges k=2:** Greedy matching finds 3 independent edges >2, concludes NO even though the edge bound did not prune.
- **Empty graph:** With no edges, the empty set always covers everything, even at k=0.
- **Minimum C5:** Tries increasing k and finds optimal size 3 within max budget 4.
- **Oracle QA:** 5 vertices have `C(5,2)=10` potential edges, hence `2^10=1024` distinct labeled simple graphs. Each graph is tested for k from 0 to 5, totaling 6144 cases. The FPT solver is compared against an oracle that truly enumerates all vertex subsets (unlike edge-branching search). In addition, 700 random graphs with n≤9 are cross-checked. Every YES case verifies that the witness has at most k vertices and covers all edges.

**Note:** Node counts/statistics in the example depend on the **edge and branch traversal order** in the code. They are neither the minimum possible node count across all solvers nor proof that CPU time equals that exact operation count.

## 12. Kernelization: compressing the problem before searching

A common idea in FPT is **safe preprocessing** before branching:

```text
Original instance (G,k)
       |
       | polynomial-time reduction rules
       v
Equivalent smaller instance (G',k')
       |
       | FPT search using k'
       v
YES/NO + reconstruct witness for original G
```

**Equivalent** means `(G,k)` is YES if and only if `(G',k')` is YES. When returning a solution, forced vertex choices must be saved to **reconstruct the witness** on the original G.

### 12.1. Simple Vertex Cover kernel

Apply repeatedly:

1. Drop isolated vertices (affecting no edges).
2. If any vertex has degree >k, **force-select** that vertex, remove incident edges, decrement k by 1.
3. When all degrees ≤k yet more than k² edges remain, return NO.
4. Otherwise, ≤k² edges and ≤2k² non-isolated vertices remain. That is an O(k²)-sized kernel.

In the demo code, the original graph and edges are kept intact to simplify backtracking, while finding **uncovered edges** at each node simulates the residual graph; forced rules and the m' bound are checked at each node. The code **does not materialize a separate physical kernel graph**; do not describe it as a graph-transformation routine returning `G'`.

### 12.2. Kernel size differs from search-tree size

- `O(k²)` is the **number of vertices/edges in the reduced instance** (in the argument above).
- `O(2^k)` is the **number of decision-tree nodes** in simple branching.
- `O(2^k*(n+m))` is the **time** bound for code scanning all edges at each node.

Both techniques can be combined, yet they are **two different kinds of complexity reduction**: kernelization shrinks **instance size** while branching bounds **decision count**. Both must preserve correctness.

### 12.3. Can we do better?

Yes. In parameterized algorithms research, Vertex Cover has branching and kernel algorithms beating the simple bounds presented here. However, the learning objective here is distinguishing **when pruning is provably safe**, proving FPT via `2^k`, and designing a solver with verified witnesses.

**Never infer a better bound** merely because tests run fast on a few samples: a complexity improvement requires a mathematical argument covering the worst case.

## 13. Which parameter is reasonable to choose?

Not every problem works favorably with “solution size” as parameter:

- **Vertex Cover parameter k:** FPT via two-endpoint branching and kernel.
- **Some graph problems with treewidth w:** Dynamic programming on a tree decomposition can be used, with runtime of form `f(w)*poly(n)` when an appropriate decomposition is supplied or computed. Feasibility depends on the specific problem and cost of finding a decomposition.
- **Some other problems:** Parameterizing solely by solution size can run into hardness such as `W[1]`-hardness; do not assert FPT merely because k is called a parameter.

Key questions:

1. Does k have practical meaning (allowed operations, selected vertices, outliers, structural width...)?
2. In real data, how small is k typically?
3. Can **elimination/forced rules** and **lower bounds** depending only on k be found?
4. Does the search tree reduce k at each step with branching factor depending only on k?
5. Is there a small kernel or parameterized dynamic programming?
6. Is an exact solution required or only near-optimal?
7. Can the system tolerate `2^k` growth when k gets large?

Parameterization works best when choosing a **parameter capturing the true source of hardness** and proving a feasible `f(k)`.

## 14. Time to find the optimum and bounded search in k

### 14.1. Finding the smallest cover up to limit K

`minimumUpTo(G,K)` tries:

```text
k=0,1,2,...,K.
```

Each iteration invokes the exact solver. The first k returning YES is the minimum solution size, because smaller k have already been proven NO. If all k≤K return NO, the exact conclusion is **no cover of size ≤K exists**, not “the graph has no vertex cover”: picking all vertices always forms a cover, just possibly exceeding K.

Total node count, with simple `O(2^k)` bound per pass:

```text
SUM_{k=0..K} O(2^k)
   = O(2^K).
```

If scanning the entire graph at each node, overall bound:

```text
O(2^K*(n+m)).
```

Ignoring small factors, this remains FPT in K. If searching for the optimum up to K=n, the bound becomes exponential in n; **FPT in k does not promise polynomial time when k is as large as n**.

### 14.2. Can binary search over k be used?

Feasibility of “cover ≤k exists” is monotone non-decreasing in k, so **logically** the threshold can be found via binary search given a range. However, a single solver call at a large k can be vastly more expensive than at small k. **Fewer calls do not guarantee better total runtime.**

Iterative deepening has the advantage of directly returning the optimal solution at the first feasible k with total bound `O(2^K)` on binary search trees. Choosing a strategy must consider **the cost of individual calls**, not merely the count of feasibility checks.

### 14.3. Do not equate “bounded search” with an arbitrary cutoff

Bounding search by **parameter k** is a **provable bound**: every branch spends at least one unit of budget k, so depth ≤k. Stopping after an arbitrary number of steps due to timeout is an **empirical cutoff**; if all branches have not been explored, one cannot accurately conclude NO.

## 15. Common mistakes

1. Calling any algorithm with a parameter k FPT.
2. Thinking `O(n^k)` is FPT because k can be fixed.
3. Failing to distinguish FPT from XP and failing to check the exponent of n.
4. Treating FPT as polynomial in both n and k simultaneously.
5. Forgetting that `2^k` or `k!` is still huge when k is large.
6. Picking a parameter unrelated to the hard core of the problem.
7. Proving k=3 is fast and concluding every k is fast.
8. Confusing exact parameterized algorithms with approximation.
9. Stopping on timeout and returning NO instead of UNKNOWN.
10. Returning YES without checking a witness when a concrete solution is required.
11. Forgetting to backtrack a selected vertex on a failed branch.
12. Leaving vertices from failed branches in the final cover.
13. Picking both endpoints of an edge without decrementing budget properly.
14. Branching on an **already covered** edge, creating useless decisions and potential duplicate states.
15. Leaving k unchanged in recursion while claiming depth is bounded by k.
16. Failing to check the empty E' base case before concluding r=0 is NO.
17. Treating an edgeless graph with k=0 as NO.
18. Applying the degree >k rule to **original degree** instead of degree over uncovered edges in the current state.
19. Applying the degree >k rule to multigraphs with parallel edges without normalizing.
20. Failing to handle self-loops separately when inputs allow them.
21. Applying bound `m'>k²` before ensuring max degree≤k.
22. Using original edge count m instead of residual edge count m' for the bound.
23. Multiplying `k*k` in `int` when k is large, causing overflow; cast to `long` first.
24. Treating greedy maximal matching as maximum matching.
25. Concluding YES merely because matching size≤k; matching gives only a lower bound.
26. Pruning branches based on an unproven lower bound.
27. Thinking a small kernel automatically gives the answer with no further search.
28. Omitting forced vertices when reconstructing a witness from a kernel.
29. Confusing O(k²) kernel size with O(k²) solving time.
30. Writing `O(2^k*k²)` while forgetting initial graph reading/processing costs.
31. Reporting O(n) space even though each recursion level holds an n-element array.
32. Trying all k-vertex subsets and claiming branch count ≤2^k.
33. Using fast runs on samples as proof of worst-case/FPT bounds.
34. Failing to test k=0, empty graphs, isolated vertices, star, triangle, C5, and matching.
35. Failing to compare against a brute-force oracle on small graphs.
36. Thinking NO at cap K means no vertex cover of any size exists.
37. Thinking fewer binary-search calls on k is always faster than iterative deepening.
38. Ignoring physical stack/JVM limits when k is very large.
39. Claiming every NP-hard problem is FPT parameterized by solution size.
40. Failing to document input domain: simple graph, no self-loops, no duplicate edges, k≥0.

## 16. Practice exercises with answers

**Ex 1.** Does an `O(2^k*n²)` algorithm have FPT form in k?

**A:** Yes, because the exponent of n is 2, independent of k.

**Ex 2.** Is an `O(n^k)` algorithm considered a proof of FPT?

**A:** No; that is XP form, because the exponent of n depends on k.

**Ex 3.** Does an `O(k!*n³)` algorithm have FPT form?

**A:** Yes, f(k)=k! and c=3. Yet it can be very slow if k is large.

**Ex 4.** Given a 1001-vertex star graph, center connected to 1000 leaves. What is the optimal Vertex Cover?

**A:** 1, picking the center.

**Ex 5.** Does a triangle have a cover of size 1?

**A:** No; at least 2 vertices are required.

**Ex 6.** Triangle with k=2, give a solution.

**A:** Any two vertices, e.g., `{0,1}`.

**Ex 7.** Is an edgeless graph with k=0 YES?

**A:** Yes, the empty set covers all edges because there are no edges to cover.

**Ex 8.** Why can we branch on the two endpoints of an uncovered edge?

**A:** Every vertex cover must contain at least one endpoint of that edge.

**Ex 9.** Thanks to what condition is branching tree depth ≤k?

**A:** Each recursive step selects at least one new vertex and reduces remaining budget by 1.

**Ex 10.** What is the maximum number of nodes in a binary branching tree of depth k?

**A:** `2^(k+1)-1`, i.e., O(2^k).

**Ex 11.** If each node scans O(n+m) and there are O(2^k) nodes, what is the runtime?

**A:** `O(2^k*(n+m))`.

**Ex 12.** Why must a vertex with residual degree >r be selected?

**A:** If it is skipped, more than r distinct neighbors are needed to cover each incident edge, exceeding budget r.

**Ex 13.** A star graph has 6 edges and k=1; can `m>k²` immediately return NO?

**A:** No; the center vertex of degree 6>k must be forced first. Afterward E' is empty, yielding YES.

**Ex 14.** When all remaining vertices have degree ≤r, why does `m'>r²` give NO?

**A:** r vertices cover at most r*r residual edges; if more exist, budget is insufficient.

**Ex 15.** C5 has 5 edges, max degree 2, k=2. Conclusion?

**A:** NO because 5>2²=4.

**Ex 16.** A graph has m'=8, r=3, and max degree ≤3. Does the edge bound prune immediately?

**A:** No; 8≤9, so matching or further search is needed. Cannot conclude YES.

**Ex 17.** A matching has 4 disjoint edges and r=3. Conclusion?

**A:** NO; every vertex cover needs at least 4 vertices.

**Ex 18.** Greedy matching size=2 and r=3. Is YES guaranteed?

**A:** No, matching size is only a lower bound.

**Ex 19.** Are “maximal matching” and “maximum matching” the same?

**A:** No; maximal means no more edges can be added, whereas maximum means as many edges as possible.

**Ex 20.** At most how many edges does the simple kernel have after reductions?

**A:** `r²`, if NO was not already returned.

**Ex 21.** At most how many **non-isolated** vertices does the kernel have by the upper bound?

**A:** `2r²`, since each edge has two endpoints.

**Ex 22.** Does the code apply the kernel edge-bound check without outputting a separate kernel graph?

**A:** Yes; it counts uncovered edges and checks m'>r² right inside DFS without constructing a physical G'.

**Ex 23.** When finding the optimum via k=0,1,...,K, if k=3 is the first YES, what is the optimum?

**A:** 3, since k=0,1,2 were proven NO.

**Ex 24.** If all k≤K are NO, can we say the graph has no vertex cover?

**A:** No; only no cover of size ≤K exists. Picking all vertices is always a cover.

**Ex 25.** Why must `k*k` be cast to `long` in Java?

**A:** Because `int` multiplication can overflow; use `(long)k*k` to compare bounds accurately within k's `int` range.

**Ex 26.** If inputs have parallel edges, is the degree>r rule still automatically valid?

**A:** No if degree counts repeated edges as multiple neighbors; simplify the graph or count distinct neighbors.

**Ex 27.** When the branch picking u fails, what must happen before trying v?

**A:** Backtrack, unmarking u so the v branch starts from the exact parent state.

**Ex 28.** There are 2^10 labeled simple graphs on 5 vertices; why?

**A:** There are C(5,2)=10 potential edges, each present or absent, giving 2^10=1024.

**Ex 29.** Testing 1024 graphs with k=0..5 is how many pairs?

**A:** 1024*6=6144.

**Ex 30.** If parameter k grows to n, does FPT guarantee speed polynomial in n?

**A:** No; `2^k` can become `2^n`, growing exponentially in n.

## 17. Checklist before designing a parameterized algorithm

- [ ] Defined the decision problem `(x,k)` properly and what counts as a valid solution?
- [ ] Does k have practical meaning and stay small enough for `f(k)` to be feasible?
- [ ] Distinguished FPT `f(k)*n^c` from XP `n^{f(k)}`?
- [ ] When branching, does every solution lie in at least one branch?
- [ ] Does every branch decrease the parameter or a quantity guaranteeing termination?
- [ ] Are forced-selection rules proven sound and suited to the graph type?
- [ ] Is bound `m'>r²` used only when max residual degree ≤r?
- [ ] Is greedy matching used only as a **lower bound**, not a YES confirmation?
- [ ] Do failed branches roll back `selected` state?
- [ ] On YES, is there a concrete witness of size ≤k covering all edges?
- [ ] On NO, does evidence come from exhaustive search / safe bounds rather than mere timeout?
- [ ] If applying kernelization, is there a mechanism to reconstruct the original problem's solution?
- [ ] Analyzed both time **and implementation space**, including arrays retained on the recursion stack?
- [ ] Tested empty graph, isolated vertices, star, triangle, C5, and disjoint matching?
- [ ] Cross-checked the solver against a brute-force oracle on small graphs?
- [ ] Clearly stated input constraints (simple graph, no self-loops, k≥0)?

## Conclusion

**Parameterized algorithms** allow separating a problem's hardness into **parameter k** and input size. The FPT goal is:

```text
T(n,k) = f(k)*poly(n).
```

In **Vertex Cover parameterized by k**, an uncovered edge forces picking one of its two endpoints. That rule produces a binary tree of depth ≤k, leading to the simple bound:

```text
O(2^k*(n+m)).
```

The vertex degree >r rule, `m'≤r²` bound, matching lower bound, and kernelization shrink the search space **without sacrificing correctness**. Simply remember: **shrinking instance size** differs from **provable branch pruning**, `n^k` differs from `2^k*n^c`, and exact algorithms differ from heuristics stopping on timeout.

When every rule has a soundness proof, every branch consumes budget, and every solution is verified, we obtain a **mathematically sound** parameterized solution capable of solving many large-n, small-k cases exactly.
