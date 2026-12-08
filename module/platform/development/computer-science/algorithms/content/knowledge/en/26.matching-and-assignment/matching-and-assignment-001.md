# Maximal Matching by Inclusion and Maximum-Cardinality Matching

A **matching** is a set of edges in a graph such that **no two edges share a vertex**. In **matching and assignment** problems, each chosen edge can represent assigning a person to a task, pairing two devices together, or matching a candidate to a position. Two terms are very easily conflated when translated loosely as "maximal matching", yet they have **completely different meanings**:

- **Maximal matching (maximal by inclusion)**: you cannot **add a single additional edge** to the current set while preserving the matching property. This is a condition of **not being extendable by simple addition**, and does not guarantee the largest number of pairs.
- **Maximum-cardinality matching / maximum matching**: has the **largest number of edges among all matchings** in the graph. This is a condition of **global optimality**.

**Every maximum matching is maximal, but a maximal matching is not necessarily maximum.** The difference lies in whether you are **allowed to reassign existing pairs to create more pairs**: maximal only considers adding an edge, whereas maximum requires also considering **re-pairing along an augmenting path**.

This lesson belongs to the **Matching and Assignment** group of Computer Science Algorithms. We will establish exact definitions for general and bipartite graphs, present greedy counterexamples, prove the relationship between maximal and maximum, Berge's augmenting path lemma, the 1/2 approximation bound, **Kuhn's DFS** algorithm for maximum matching in bipartite graphs, how to find a **minimum vertex cover** via König's theorem, the limitations of this approach on non-bipartite graphs, runnable **Java 17+** code, verification via exhaustive dynamic programming on small graphs, and exercises with solutions.

## 1. Foundational Concepts

Given an undirected graph `G=(V,E)`. A **matching M⊆E** is a set of edges satisfying:

`∀e_1,e_2∈M, e_1≠e_2 ⇒ endpoints(e_1)∩endpoints(e_2)=∅`.

In other words, each vertex participates in **at most one edge** of M.

- A vertex is **matched** if it is an endpoint of an edge in M.
- A vertex is **unmatched/free** if it does not belong to any edge in M.
- **Matching size** is `|M|`: the number of chosen **edges/pairs**, not the number of matched vertices.
- Because each matched edge uses two distinct vertices, every matching satisfies `|M|≤floor(|V|/2)`.

If k pairs are matched, there are exactly **2k matched vertices**. Confusing the "number of paired people" 2k with the "number of pairs" k is a very common mistake.

### Bipartite Graphs and the Assignment Problem

A **bipartite graph** can partition V into two **disjoint sets L and R** such that every edge connects **a vertex in L with a vertex in R**. For example:

- L: candidates, R: jobs.
- Edge `L_i–R_j`: candidate i **can** take job j.
- Each candidate receives at most one job; each job is assigned to at most one candidate.

A matching of size 3 represents **3 valid assignments**. The objective of maximum matching is to **assign as many as possible**, not necessarily optimizing salary, priority, or utility.

For a bipartite graph with `n_L=|L|`, `n_R=|R|`:

`|M|≤min(n_L,n_R)`.

A **perfect matching** is a matching that **covers all vertices** of the graph. For a bipartite graph, this requires `n_L=n_R` and `|M|=n_L=n_R`. If we only require every vertex on the L side to be matched, that is an **L-saturating / left-perfect matching**, which can occur when `n_L≤n_R` without being globally perfect.

### Distinguishing "maximal", "maximum", and "perfect"

| Name | Criterion | Guarantees optimal pair count? |
| --- | --- | --- |
| Arbitrary matching | No chosen edges share a vertex | No |
| **Maximal matching** | No remaining edge has **both endpoints free** to add | **No** |
| **Maximum matching** | Number of pairs equals the **global maximum** | **Yes** |
| **Perfect matching** | **Every vertex** has a partner | Yes; reaches the `|V|/2` bound |
| L-saturating matching | All vertices in L have a partner | Yes; reaches the `n_L` bound |

Perfect ⇒ maximum ⇒ maximal. The converse is **false** in general. A maximum matching may not be perfect if vertices are incompatible or the vertex count is odd. A maximal matching can be substantially smaller than a maximum matching by ratio, even though no single edge can be added immediately.

## 2. Smallest Example Distinguishing Maximal and Maximum

Consider the **four-vertex path (P4)**:

~~~text
0 -- 1 -- 2 -- 3
~~~

The edges are `(0,1),(1,2),(2,3)`.

Suppose a greedy algorithm chooses the **middle edge (1,2)** first:

`M = {(1,2)}`.

Vertices 1 and 2 are now matched; 0 and 3 remain free. However, **there is no edge (0,3)**. Both edges (0,1) and (2,3) touch an already matched vertex, so neither can be **added alone** to M.

Therefore M is **maximal**, of size **1**.

However, another matching:

`M* = {(0,1),(2,3)}`

has size **2** and has no two edges sharing a vertex. Because |V|=4, there cannot be more than 2 matched edges; M* is **maximum**, and also **perfect**.

**Conclusion:** "cannot add an edge to M" **does not mean** "cannot achieve more pairs by modifying M".

### How Does an Augmenting Path Fix the Solution?

With M={(1,2)}, the vertex sequence:

~~~text
0 -- 1 == 2 -- 3
     M: (1,2)

(0,1) unmatched
(1,2) matched
(2,3) unmatched
~~~

is an **augmenting path** between two free vertices 0 and 3, alternating between **unmatched – matched – unmatched** edges. We **flip the state** of the three edges:

- Remove the matched edge (1,2).
- Add the two unmatched edges (0,1) and (2,3).

The number of pairs increases from 1 to 2. This is an improvement that pure greedy maximal matching never attempts.

## 3. Definition of Maximal by Inclusion

A matching M is **maximal by inclusion** if there exists no other matching M' such that:

`M ⊊ M'`.

Since the edges of M occupy both of their endpoints, we have a criterion that is very easy to check:

> M is **maximal** if and only if **every edge of G has at least one endpoint matched in M**.

**Forward proof:** if there exists an edge e=(u,v) where both u and v are free, we can add e to M. Then `M∪{e}` is still a matching and strictly contains M; contradicting maximality.

**Converse proof:** if every edge touches at least one matched vertex, no edge e∉M has both endpoints free to be added without breaking the matching. Thus no proper matching superset of M exists; M is maximal.

**This only checks single-edge addition.** An augmenting path can use new edges, **drop matched edges**, and then pick up other edges; hence maximality does not rule out augmenting paths longer than one edge.

### Quick Identification

- If there are **two free vertices connected by an edge**, the matching is **not yet maximal**.
- If no edge connects two free vertices, the matching **is maximal**, though augmenting paths of length 3, 5, 7... edges may still exist.
- If **no free vertices remain**, the matching is perfect; certainly maximal and maximum.
- If free vertices remain without an edge connecting them, we must **check for augmenting paths** to know whether it is maximum.

## 4. Greedy Algorithm for Finding a Maximal Matching

Scan **each edge once** in input order. Upon encountering edge (u,v), accept it only if **both u and v are currently free**.

~~~text
GREEDY_MAXIMAL_MATCHING(V, E):
    mate[v] <- NONE for all vertices
    M <- empty

    FOR EACH edge (u,v) IN input order:
        IF mate[u] == NONE AND mate[v] == NONE:
            mate[u] <- v
            mate[v] <- u
            ADD (u,v) TO M

    RETURN M
~~~

**Why is the result a matching?** Each edge is accepted when both endpoints are unmatched, and both endpoints are then marked matched; thus no two accepted edges can share a vertex.

**Why is it maximal?** Consider an edge e that was not accepted when scanned. At that moment at least one endpoint of e was already matched; afterward greedy **never removes** an accepted edge, so that endpoint stays matched. Because every edge was examined once, no edge has both endpoints free at the end of the algorithm.

**Complexity:** given an edge list E, initializing `mate` of length V takes O(V), and scanning edges takes O(E). Total **O(V+E)** time and O(V) auxiliary memory, excluding the input and output list.

**Weakness:** the answer depends on **edge order**. On P4, if (1,2) is examined first, greedy takes 1 pair; if (0,1) then (2,3) are examined, greedy takes 2 pairs. Both are maximal, only the latter is maximum.

### Do Not Call Greedy Maximal a Maximum Matching

A program that merely uses a `used[v]` array, picks non-conflicting edges, and stops can be very fast, but it **does not prove optimal size**. If a problem asks to "maximize the number of pairs", pure greedy is an **approximation**, not an exact algorithm.

## 5. The 1/2 Approximation Bound of Maximal Matching

Let M be **any maximal matching** and M* be a **maximum matching** of the same graph (unweighted, maximizing pair count).

Because M is maximal, **every edge** e∈M* has **at least one endpoint** belonging to an edge of M. If both endpoints of e were free in M, e could be added to M, contradicting maximality.

We "charge" each edge of M* to an edge of M that it touches. Each edge of M has exactly **two endpoints**. Since edges of M* are pairwise vertex-disjoint, each endpoint of an edge in M can belong to **at most one edge** of M*. Thus one edge in M can be "responsible" for **at most two edges** of M*.

It follows that:

`|M*| ≤ 2|M|`,

or:

`|M| ≥ |M*|/2`.

**Every maximal matching is an approximation solution of at least 1/2 the optimal size.**

### The 1/2 Bound Is Tight

The path P4 in section 2 has a maximal matching M of size 1 and a maximum matching M* of size 2. Therefore:

`|M|/|M*| = 1/2`.

No ratio higher than 1/2 can be guaranteed for **all** maximal matchings from maximality alone.

**This is a bound on pair count, not total weight.** If each edge has its own profit/weight, a matching maximal by inclusion can have a **very poor** total profit compared to a maximum-weight matching. Do not mechanically apply the 1/2 **edge-count** proof to weighted values.

## 6. Alternating Paths and Augmenting Paths

Given the current matching M:

- An edge in M is called a **matched edge**.
- An edge not in M is called an **unmatched edge**.
- An **alternating path** uses **unmatched**, **matched**, **unmatched**, ... edges in turn, or in the corresponding alternating sequence.
- An **augmenting path** is an alternating path that **starts and ends at two free vertices**, so both the first and last edges are **unmatched**.

A simple augmenting path has an **odd** number of edges: 1,3,5,... and has **one more unmatched edge** than matched edges.

### Flipping Edges on an Augmenting Path

For an augmenting path P, set:

`M' = M △ E(P)`,

where △ is the **symmetric difference**: drop the edges of M lying on P, and add the edges of P not yet in M.

Because the edges along P alternate and both endpoints are free, after flipping, every vertex on P still belongs to at most one edge of the matching. Outside P, M does not change.

Since P has **k+1** unmatched edges and **k** matched edges:

`|M'| = |M| − k + (k+1) = |M|+1`.

Thus every augmenting path proves that the current matching is **not yet maximum**.

### Distinguishing an Augmenting Path from a Free–Free Edge

A single edge between two free vertices is itself an augmenting path of **length 1**. A maximal matching **has no augmenting path of length 1**.

However, a maximal matching can still have augmenting paths of length 3 or 5 as seen in the examples. A **maximum matching has no augmenting path of any length**.

## 7. Berge's Lemma: Exact Criterion for Maximum Matching

**Berge's Lemma:**

> A matching M in an undirected graph is **maximum-cardinality** if and only if **there exists no augmenting path with respect to M**.

### Easy Direction: Having an Augmenting Path Means Not Maximum

Section 6 allows flipping edges along an augmenting path to produce a new matching with `|M|+1` edges. Thus M cannot be the largest.

### Converse Direction: If Not Maximum, an Augmenting Path Exists

Suppose M is not maximum, meaning there exists a matching M* with `|M*|>|M|`.

Consider the subgraph consisting only of edges in **exactly one** of the two matchings: `M△M*`.

At each vertex, each matching uses at most one edge, so the degree in this subgraph is at most **2**. The connected components of this subgraph are:

- Paths alternating between edges of M and edges of M*;
- Alternating cycles of **even length**;
- Or isolated vertices/single edges as degenerate cases.

On an even alternating cycle, the numbers of edges from M and M* are equal. On an alternating path, the two counts can be equal or differ by **exactly 1**.

Since `|M*|>|M|`, there must exist **at least one path component** having **one more M* edge** than M edges. That path begins and ends with an edge of M*, so neither of its endpoints is **matched by M**. It is precisely an **augmenting path with respect to M**.

Therefore if M is not maximum, an augmenting path certainly exists. Contrapositive: no augmenting path ⇒ M is maximum.

### Practical Algorithmic Consequence

A complete algorithm can:

1. Start from an empty matching or a greedy maximal matching.
2. Find an augmenting path with respect to the current matching.
3. Flip the edges along the path; the pair count increases by 1.
4. Repeat until no augmenting path remains.

**The hard part lies in finding an augmenting path.** On **bipartite** graphs, one can use Kuhn's augmenting DFS or Hopcroft–Karp. For **general graphs with odd cycles**, a specialized algorithm such as **Edmonds' blossom** is needed to find augmenting paths correctly and efficiently; do not treat bipartite Kuhn DFS as a general solution for all graphs.

## 8. Bipartite Assignment Counterexample with a Length-5 Augmenting Path

Given three candidates `L0,L1,L2` and three jobs `R0,R1,R2`. Compatible edges, in input order:

~~~text
L0 -- R0
L0 -- R1
L1 -- R0
L2 -- R1
L2 -- R2
~~~

### Greedy Maximal in Edge Order

- Choose `L0–R0`.
- Skip `L0–R1` because L0 is matched.
- Skip `L1–R0` because R0 is matched.
- Choose `L2–R1`.
- Skip `L2–R2` because L2 is matched.

Result:

`M_greedy={(L0,R0),(L2,R1)}`, `|M_greedy|=2`.

L1 and R2 remain free, yet **there is no edge L1–R2**, so the matching is **maximal**.

### Re-pairing to Reach 3

Augmenting path:

~~~text
L1 -- R0 == L0 -- R1 == L2 -- R2

-- : unmatched edge
== : matched edge
~~~

In order:

`L1–R0` unmatched, `R0–L0` matched, `L0–R1` unmatched, `R1–L2` matched, `L2–R2` unmatched.

Flipping along the augmenting path yields:

`M*={(L1,R0),(L0,R1),(L2,R2)}`,

with **3 pairs**, covering every vertex. Because `min(|L|,|R|)=3`, the result is **maximum and perfect**.

**Lesson:** to increase the number of pairs, you may have to **reassign the jobs** of two already matched candidates, rather than merely assigning an unmatched candidate to an adjacent vacant job.

## 9. Kuhn's DFS Algorithm for Maximum Bipartite Matching

For a bipartite graph `G=(L∪R,E)`, we store:

- `adj[u]`: list of vertices on the R side connected by an edge from u∈L.
- `pairR[v]`: the L-side vertex currently matched with v∈R; `-1` if R_v is free.

Process each vertex `u∈L` in turn:

1. If there is a free job v that u can take, match u–v.
2. If v is already matched to a candidate `owner=pairR[v]`, try **moving owner to another job** recursively.
3. If owner can be moved, give v to u; the number of pairs increases by one.
4. Use a separate `seenR` array for **each augmenting path search**, so the same R vertex is not visited infinitely.

### Pseudocode

~~~text
FUNCTION AUGMENT(u, seenR):
    FOR v IN adj[u]:
        IF seenR[v]:
            CONTINUE
        seenR[v] = true

        IF pairR[v] = NONE OR AUGMENT(pairR[v], seenR):
            pairR[v] = u
            RETURN true
    RETURN false

FUNCTION KUHN_MAXIMUM_BIPARTITE_MATCHING():
    pairR[v] = NONE for each right vertex v
    count = 0

    FOR each u in L:
        seenR[v] = false for all v in R
        IF AUGMENT(u, seenR):
            count = count + 1

    RETURN count, pairR
~~~

Each successful call to `AUGMENT(u)` finds and **flips one augmenting path**, even though the code does not explicitly construct the path sequence. When `pairR[v]` already has an owner, the recursive call searches for another slot for the owner; if found, the old pair is replaced in a controlled manner.

### Why Does This Method Find a Maximum Matching?

When processing L-side candidates one by one, we maintain a **maximum matching on the set of L candidates examined so far**. Suppose it is already optimal for the previous L set and we add candidate u:

- Any matching on the new set has at most **1 more edge** than the previous optimum, because only one L-side vertex is added.
- If a larger matching exists, by Berge's lemma there is an **augmenting path**. Because the prior matching was already optimal on the old L set, the augmenting path must start from the new candidate u (no augmenting path can start at an older unmatched candidate, otherwise it could have been improved earlier).
- `AUGMENT(u)` explores job-swapping possibilities along alternating paths via DFS; if an augmenting path from u exists, DFS finds it.

Therefore after scanning all L vertices, the matching is maximum for the entire bipartite graph.

**Note:** you must **reset seenR before each new candidate u**. A job that could not be used during turn u1 may become usable after re-pairings in turn u2. Sharing a single visited array across all turns can miss augmenting paths and return a suboptimal result.

### Kuhn Complexity

Let `n_L=|L|`, `n_R=|R|`, m=|E| (counting compatibility arcs in the adjacency list).

One augmentation search can inspect up to O(m) edges; at most `n_L` iterations are performed. Thus the time bound is:

`O(n_L·m + n_L·n_R)`

for an implementation that resets the entire `seenR` array each turn, commonly written **O(n_L·m)** when m is sufficiently large, or **O(n_L·(m+n_R))** to account for sparse/empty graphs.

Memory: **O(n_L+n_R+m)** comprising adjacency lists, two mate arrays, visited, and recursion stack. For large datasets, **Hopcroft–Karp** finds multiple shortest augmenting paths in phases and achieves the standard **O(m·sqrt(n_L+n_R))** time.

**Java stack limit:** recursive Kuhn DFS can reach O(n_L) depth if reassignment chains are long. When inputs are very large, use an iterative solution or Hopcroft–Karp suited to the environment to avoid `StackOverflowError`.

## 10. Minimum Vertex Cover and König's Theorem — Certificate of Optimality

A **vertex cover** is a vertex set C such that **every edge of the graph has at least one endpoint in C**.

- **Minimum vertex cover**: a vertex cover with the **fewest vertices**.
- **Maximal matching**: an edge set that cannot be extended by inclusion.
- The two concepts "cover" and "matching" are different objects.

Because edges in a matching do not share vertices, **every vertex cover** must take at least one endpoint from **each edge in the matching**. Therefore:

`|M| ≤ |C|`

for every matching M and vertex cover C.

### König's Theorem for Bipartite Graphs

On **bipartite graphs**:

`maximum matching size = minimum vertex cover size`.

This is a deeper relationship than the simple lower bound. After Kuhn finds a maximum matching, we can directly construct **a minimum vertex cover**:

1. Start from **all unmatched L vertices**, and search for vertices reachable via **alternating paths**.
2. From an L vertex, move to R only via **unmatched edges**.
3. From a matched R vertex, move via its **matched edge** back to the L vertex owning R.
4. Let `Z_L`, `Z_R` be the reached L/R vertices respectively.
5. Form:

`C = (L ∖ Z_L) ∪ Z_R`.

With a maximum matching, no augmenting path to a free R vertex exists, so C is a vertex cover and:

`|C|=|M|`.

By the lower bound `|M|≤minimumCoverSize`, equality proves both the matching and the cover are optimal.

### Hall Example with a Mixed Cover

Given `L0,L1,L2` and `R0,R1`, with edges:

~~~text
L0 -- R0
L1 -- R0
L2 -- R1
~~~

A maximum matching has **2 pairs**: L0–R0 and L2–R1; L1 is unmatched. Start alternating paths from L1:

- L1 goes via an unmatched edge to R0.
- R0 is matched with L0, so follow the matched edge back to L0.
- L0 cannot proceed to any other job.

Then `Z_L={L1,L0}`, `Z_R={R0}`. Vertex cover:

`C=(L∖Z_L)∪Z_R={L2,R0}`

has size 2 and covers **all three edges**. Since the matching also has size 2, they certify each other by König's theorem.

### Warning: König Does Not Apply to All General Graphs

Consider a three-vertex **triangle** with three edges:

~~~text
0 -- 1
 \  /
  2
~~~

Maximum matching has **1 edge**, because any two edges share a vertex. Yet a minimum vertex cover needs **2 vertices** to cover all three edges, so:

`maximumMatching=1 ≠ minimumVertexCover=2`.

Do not use König's formula or the `(L∖Z_L)∪Z_R` construction for **non-bipartite** graphs. For general graphs, maximum matching is still polynomial-time solvable via the **blossom** family of algorithms, whereas minimum vertex cover is much harder (NP-hard in general).

## 11. Hall's Theorem: When Can Every Vertex on One Side Be Matched?

Hall's Theorem (*Marriage Theorem*) characterizes **the ability to saturate all of L** in a bipartite graph.

For every subset `U⊆L`, denote by `N(U)` the set of R vertices having at least one edge to a vertex in U.

A matching exists that matches **all vertices of L** if and only if:

`∀U⊆L: |N(U)|≥|U|`.

**Meaning:** no group of candidates has to compete for **fewer compatible jobs than the number of candidates** in that group.

### Hall Violation Example

In the `L0,L1,L2` and `R0,R1` example above, choose `U={L0,L1}`:

`N(U)={R0}`,

so `|N(U)|=1<2=|U|`. Both candidates L0 and L1 only accept job R0, so both cannot be matched simultaneously. Even though greedy can reach maximum size 2, that matching does not saturate L, nor is it perfect.

**Checking only that each vertex in L has at least one neighbor is not enough.** Each candidate having an individual option does not guarantee enough **distinct options** for every group.

If `|L|=|R|` and Hall's condition holds for every U⊆L, a perfect matching exists. If `|L|<|R|`, Hall guarantees covering L, but **not perfection** of the whole graph because free R vertices remain.

## 12. General, Bipartite, and Weighted Matching: Choosing the Right Problem

### 12.1. Non-Bipartite Graphs

Berge's lemma and the concepts of maximal and maximum remain valid on all undirected graphs. The greedy maximal algorithm also applies to any graph.

However, **Kuhn DFS above relies on the L–R structure**. On graphs with **odd cycles**, alternating paths can form **blossom** configurations requiring contraction/expansion to find augmenting paths properly. Do not try to split every graph into L and R when no such bipartition exists.

To find a **maximum matching in a general graph**, use Edmonds' blossom algorithm or a trusted general matching library instead of bipartite Kuhn code.

### 12.2. Weighted Matching

If each edge has a distinct "suitability score", salary, or cost, clarify the objective:

- **Maximum-cardinality matching:** maximize pair count; ignore weights.
- **Maximum-weight matching:** maximize total weight of chosen edges; may prefer fewer pairs if maximum cardinality is not required first.
- **Minimum-cost perfect assignment:** assign all jobs/candidates under constraints while minimizing total cost; the **Hungarian algorithm** can be used in the appropriate model.
- **Lexicographic objective:** maximize pair count first, then among matchings of that size maximize total score; **both criteria** must be modeled explicitly.

You cannot run greedy maximal or unweighted Kuhn and claim to have optimized **total score**. The 1/2 bound in section 5 concerns **edge count**, not the value of a weighted matching.

### 12.3. B-Matching and Multi-Task Assignment

If one person can take **at most b tasks** or one task needs **multiple people**, this is no longer standard matching with "at most one edge per vertex". You may need **b-matching** or **max flow** with appropriate capacities on vertices/arcs.

For unit bipartite matching, one can build a flow network:

~~~text
source -> each L_i    capacity 1
L_i -> R_j            capacity 1 if compatible
each R_j -> sink      capacity 1
~~~

One unit of integer flow corresponds to one matched pair. By integrality of max flow with integer capacities, **max flow = maximum bipartite matching cardinality**.

**When modeling capacity >1**, state the exact L/R limits and edge constraints; do not blindly duplicate vertices without handling duplicate-pair possibilities or per-resource limits.

## 13. Java 17+ — Greedy Maximal, Kuhn Maximum, and Minimum Vertex Cover

The following program takes a **bipartite graph** input with `leftCount=L`, `rightCount=R`, and input edges `{leftIndex,rightIndex}`:

- `greedyMaximal` scans input edges in order, accepting only when both endpoints are free.
- `kuhnMaximum` finds augmenting paths via DFS over R vertices, using a **fresh R visited array for each L vertex**.
- `minimumVertexCover` builds `(L∖Z_L)∪Z_R` via alternating-path BFS from all unmatched L vertices, based on the maximum matching.
- `verifyMatching` checks that every pair is a real edge, no vertex is used twice, and both mate arrays match.
- `verifyMaximal` checks that greedy leaves no edge connecting two free vertices.
- `verifyCover` checks that every edge has at least one endpoint in the cover and `|cover|=|maximumMatching|`.
- `bruteMaximum` uses **DP over an R bitmask** to compute maximum matching size **independently**, intended only for small graphs.
- `crossCheck` generates **300 random bipartite graphs**, including empty inputs, isolated vertices, and duplicate edges, and checks against DP and the 1/2 approximation bound.

**Input contract:** a bipartite graph may have L or R equal to 0; an edge must have both IDs within range. Duplicate edges are allowed in input but **do not help create extra pairs** since each vertex matches at most once. The matching of an **empty graph on both sides** is considered **vacuously perfect** (all vertices — of which there are none — are matched).

Create file **`MatchingMaximalVsMaximumDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class MatchingMaximalVsMaximumDemo {
    record Pair(int left, int right) {}

    static final class BipartiteGraph {
        final int leftCount;
        final int rightCount;
        final List<List<Integer>> adjacency = new ArrayList<>();
        final List<Pair> edges = new ArrayList<>();

        BipartiteGraph(int leftCount, int rightCount, int[][] tuples) {
            Objects.requireNonNull(tuples, "tuples");
            if (leftCount < 0 || rightCount < 0) {
                throw new IllegalArgumentException("Negative size");
            }
            this.leftCount = leftCount;
            this.rightCount = rightCount;

            for (int u = 0; u < leftCount; u++) {
                adjacency.add(new ArrayList<>());
            }
            for (int[] tuple : tuples) {
                if (tuple == null || tuple.length != 2) {
                    throw new IllegalArgumentException("Expected {L,R}");
                }
                int u = tuple[0], v = tuple[1];
                if (u < 0 || u >= leftCount ||
                        v < 0 || v >= rightCount) {
                    throw new IllegalArgumentException("Invalid endpoint");
                }
                edges.add(new Pair(u, v));
                adjacency.get(u).add(v);
            }
        }
    }

    record Matching(int[] leftMate, int[] rightMate, int size) {
        List<String> edges() {
            List<String> result = new ArrayList<>();
            for (int u = 0; u < leftMate.length; u++) {
                if (leftMate[u] != -1) {
                    result.add("L" + u + "-R" + leftMate[u]);
                }
            }
            return List.copyOf(result);
        }

        boolean perfect(int leftCount, int rightCount) {
            return leftCount == rightCount && size == leftCount;
        }
    }

    record Cover(boolean[] left, boolean[] right) {
        List<String> vertices() {
            List<String> result = new ArrayList<>();
            for (int u = 0; u < left.length; u++) {
                if (left[u]) {
                    result.add("L" + u);
                }
            }
            for (int v = 0; v < right.length; v++) {
                if (right[v]) {
                    result.add("R" + v);
                }
            }
            return List.copyOf(result);
        }
    }

    static Matching greedyMaximal(BipartiteGraph g) {
        int[] lm = new int[g.leftCount];
        int[] rm = new int[g.rightCount];
        Arrays.fill(lm, -1);
        Arrays.fill(rm, -1);
        int size = 0;

        for (Pair edge : g.edges) {
            int u = edge.left(), v = edge.right();
            if (lm[u] == -1 && rm[v] == -1) {
                lm[u] = v;
                rm[v] = u;
                size++;
            }
        }
        return new Matching(lm, rm, size);
    }

    private static boolean augment(
            int u, BipartiteGraph g, int[] rightMate,
            boolean[] seenRight) {
        for (int v : g.adjacency.get(u)) {
            if (seenRight[v]) {
                continue;
            }
            seenRight[v] = true;

            if (rightMate[v] == -1 ||
                    augment(rightMate[v], g, rightMate, seenRight)) {
                rightMate[v] = u;
                return true;
            }
        }
        return false;
    }

    static Matching kuhnMaximum(BipartiteGraph g) {
        int[] rightMate = new int[g.rightCount];
        Arrays.fill(rightMate, -1);
        int size = 0;

        for (int u = 0; u < g.leftCount; u++) {
            boolean[] seenRight = new boolean[g.rightCount];
            if (augment(u, g, rightMate, seenRight)) {
                size++;
            }
        }

        int[] leftMate = new int[g.leftCount];
        Arrays.fill(leftMate, -1);
        for (int v = 0; v < g.rightCount; v++) {
            int u = rightMate[v];
            if (u != -1) {
                leftMate[u] = v;
            }
        }
        return new Matching(leftMate, rightMate, size);
    }

    // König: (L outside alternating reachability) union
    // (R inside alternating reachability).
    static Cover minimumVertexCover(
            BipartiteGraph g, Matching maximum) {
        boolean[] reachedL = new boolean[g.leftCount];
        boolean[] reachedR = new boolean[g.rightCount];
        ArrayDeque<Integer> queue = new ArrayDeque<>();

        for (int u = 0; u < g.leftCount; u++) {
            if (maximum.leftMate()[u] == -1) {
                reachedL[u] = true;
                queue.addLast(u);
            }
        }

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();

            for (int v : g.adjacency.get(u)) {
                // Move L->R only through UNMATCHED edges.
                if (maximum.leftMate()[u] == v || reachedR[v]) {
                    continue;
                }
                reachedR[v] = true;

                // Move R->L only through MATCHED edge.
                int owner = maximum.rightMate()[v];
                if (owner != -1 && !reachedL[owner]) {
                    reachedL[owner] = true;
                    queue.addLast(owner);
                }
            }
        }

        boolean[] coverL = new boolean[g.leftCount];
        boolean[] coverR = new boolean[g.rightCount];
        for (int u = 0; u < g.leftCount; u++) {
            coverL[u] = !reachedL[u];
        }
        System.arraycopy(reachedR, 0, coverR, 0, g.rightCount);
        return new Cover(coverL, coverR);
    }

    static void verifyMatching(
            BipartiteGraph g, Matching m) {
        if (m.leftMate().length != g.leftCount ||
                m.rightMate().length != g.rightCount) {
            throw new AssertionError("Wrong mate array sizes");
        }

        int countL = 0, countR = 0;
        for (int u = 0; u < g.leftCount; u++) {
            int v = m.leftMate()[u];
            if (v == -1) continue;
            if (v < 0 || v >= g.rightCount ||
                    m.rightMate()[v] != u ||
                    !g.adjacency.get(u).contains(v)) {
                throw new AssertionError("Invalid matched edge");
            }
            countL++;
        }
        for (int v = 0; v < g.rightCount; v++) {
            int u = m.rightMate()[v];
            if (u == -1) continue;
            if (u < 0 || u >= g.leftCount ||
                    m.leftMate()[u] != v) {
                throw new AssertionError("Inconsistent matching");
            }
            countR++;
        }
        if (countL != countR || countL != m.size()) {
            throw new AssertionError("Matching size mismatch");
        }
    }

    static void verifyMaximal(BipartiteGraph g, Matching m) {
        for (Pair edge : g.edges) {
            if (m.leftMate()[edge.left()] == -1 &&
                    m.rightMate()[edge.right()] == -1) {
                throw new AssertionError(
                        "Free-free edge: matching is not maximal");
            }
        }
    }

    static void verifyCover(
            BipartiteGraph g, Matching maximum, Cover cover) {
        if (cover.left().length != g.leftCount ||
                cover.right().length != g.rightCount) {
            throw new AssertionError("Invalid cover arrays");
        }
        for (Pair edge : g.edges) {
            if (!cover.left()[edge.left()] &&
                    !cover.right()[edge.right()]) {
                throw new AssertionError("Uncovered edge");
            }
        }
        if (cover.vertices().size() != maximum.size()) {
            throw new AssertionError("König equality failed");
        }
    }

    // Independent oracle: DP on right-side used-vertex bitmask.
    // Runs only on SMALL graphs, rightCount <= 10.
    private static int bruteDfs(
            BipartiteGraph g, int left, int mask, int[][] memo) {
        if (left == g.leftCount) {
            return 0;
        }
        if (memo[left][mask] != -1) {
            return memo[left][mask];
        }

        // Leave this left vertex unmatched.
        int best = bruteDfs(g, left + 1, mask, memo);
        // Or choose any still unused right vertex it can connect to.
        for (int v : g.adjacency.get(left)) {
            if ((mask & (1 << v)) == 0) {
                best = Math.max(best, 1 + bruteDfs(
                        g, left + 1, mask | (1 << v), memo));
            }
        }
        return memo[left][mask] = best;
    }

    static int bruteMaximum(BipartiteGraph g) {
        if (g.rightCount > 10) {
            throw new IllegalArgumentException(
                    "Bitmask oracle only for rightCount<=10");
        }
        int[][] memo = new int[g.leftCount + 1][1 << g.rightCount];
        for (int[] row : memo) {
            Arrays.fill(row, -1);
        }
        return bruteDfs(g, 0, 0, memo);
    }

    static void verify(
            BipartiteGraph g, Matching greedy,
            Matching maximum, Cover cover) {
        verifyMatching(g, greedy);
        verifyMatching(g, maximum);
        verifyMaximal(g, greedy);
        verifyMaximal(g, maximum);
        verifyCover(g, maximum, cover);

        if (maximum.size() != bruteMaximum(g) ||
                greedy.size() > maximum.size() ||
                2 * greedy.size() < maximum.size()) {
            throw new AssertionError(
                    "Maximum/half-approximation mismatch");
        }
    }

    static void show(String name, BipartiteGraph g) {
        Matching greedy = greedyMaximal(g);
        Matching maximum = kuhnMaximum(g);
        Cover cover = minimumVertexCover(g, maximum);
        verify(g, greedy, maximum, cover);

        System.out.println(name
                + " greedySize=" + greedy.size()
                + " greedyEdges=" + greedy.edges()
                + " maximumSize=" + maximum.size()
                + " maximumEdges=" + maximum.edges()
                + " minVertexCover=" + cover.vertices()
                + " perfect=" + maximum.perfect(
                        g.leftCount, g.rightCount));
    }

    static void crossCheck() {
        Random random = new Random(2026L);
        for (int test = 0; test < 300; test++) {
            int left = random.nextInt(7);
            int right = random.nextInt(7);
            int m = left == 0 || right == 0 ? 0 :
                    random.nextInt(2 * left * right + 1);
            int[][] edges = new int[m][2];

            for (int i = 0; i < m; i++) {
                edges[i][0] = random.nextInt(left);
                edges[i][1] = random.nextInt(right);
            }

            BipartiteGraph g = new BipartiteGraph(
                    left, right, edges);
            Matching greedy = greedyMaximal(g);
            Matching maximum = kuhnMaximum(g);
            Cover cover = minimumVertexCover(g, maximum);
            verify(g, greedy, maximum, cover);
        }
        System.out.println("crossCheck=PASS (300 bipartite graphs)");
    }

    public static void main(String[] args) {
        show("trap", new BipartiteGraph(3, 3, new int[][]{
            {0,0}, {0,1}, {1,0}, {2,1}, {2,2}
        }));

        show("path4", new BipartiteGraph(2, 2, new int[][]{
            {1,0}, {0,0}, {1,1}
        }));

        show("hall", new BipartiteGraph(3, 2, new int[][]{
            {0,0}, {1,0}, {2,1}
        }));

        show("star", new BipartiteGraph(3, 3, new int[][]{
            {0,0}, {1,0}, {2,0}
        }));

        show("ties", new BipartiteGraph(2, 2, new int[][]{
            {0,0}, {0,1}, {1,0}, {1,1}
        }));

        show("parallel", new BipartiteGraph(2, 2, new int[][]{
            {0,0}, {0,0}, {1,1}
        }));

        show("isolated", new BipartiteGraph(3, 3, new int[][]{
            {0,0}, {2,1}
        }));

        show("empty", new BipartiteGraph(
                0, 0, new int[0][2]));

        show("leftEmpty", new BipartiteGraph(
                0, 3, new int[0][2]));

        try {
            new BipartiteGraph(2, 2, new int[][]{{0,2}});
            throw new AssertionError("Expected validation failure");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidEndpoint=rejected");
        }

        crossCheck();
    }
}
~~~

### Compile and Run

Requires **JDK 17 or later**:

~~~bash
javac MatchingMaximalVsMaximumDemo.java
java MatchingMaximalVsMaximumDemo
~~~

**Deterministic output:** edges are printed in ascending L-side candidate ID order; Kuhn's algorithm processes adjacency lists in input order.

~~~text
trap greedySize=2 greedyEdges=[L0-R0, L2-R1] maximumSize=3 maximumEdges=[L0-R1, L1-R0, L2-R2] minVertexCover=[L0, L1, L2] perfect=true
path4 greedySize=1 greedyEdges=[L1-R0] maximumSize=2 maximumEdges=[L0-R0, L1-R1] minVertexCover=[L0, L1] perfect=true
hall greedySize=2 greedyEdges=[L0-R0, L2-R1] maximumSize=2 maximumEdges=[L0-R0, L2-R1] minVertexCover=[L2, R0] perfect=false
star greedySize=1 greedyEdges=[L0-R0] maximumSize=1 maximumEdges=[L0-R0] minVertexCover=[R0] perfect=false
ties greedySize=2 greedyEdges=[L0-R0, L1-R1] maximumSize=2 maximumEdges=[L0-R1, L1-R0] minVertexCover=[L0, L1] perfect=true
parallel greedySize=2 greedyEdges=[L0-R0, L1-R1] maximumSize=2 maximumEdges=[L0-R0, L1-R1] minVertexCover=[L0, L1] perfect=true
isolated greedySize=2 greedyEdges=[L0-R0, L2-R1] maximumSize=2 maximumEdges=[L0-R0, L2-R1] minVertexCover=[L0, L2] perfect=false
empty greedySize=0 greedyEdges=[] maximumSize=0 maximumEdges=[] minVertexCover=[] perfect=true
leftEmpty greedySize=0 greedyEdges=[] maximumSize=0 maximumEdges=[] minVertexCover=[] perfect=false
invalidEndpoint=rejected
crossCheck=PASS (300 bipartite graphs)
~~~

### Explanation of Each Test Group

**trap:** greedy produces 2 pairs even though the maximum is 3 pairs. Re-pairing occurs along a 5-edge augmenting path as in section 8; this is the most important distinguishing test case.

**path4:** if greedy takes the middle edge first, it stops at size 1. Kuhn finds two pairs covering all four vertices.

**hall:** two candidates L0 and L1 compete for one slot R0. The best matching has only 2 pairs; König's formula constructs the min vertex cover `{L2,R0}`, also of size 2.

**star:** three candidates share only a single job R0. Maximum matching is 1, and minimum vertex cover only needs `{R0}`. Not every maximum matching is perfect.

**ties:** multiple distinct maximum matchings exist; greedy picks `{L0–R0,L1–R1}`, while Kuhn may switch to `{L0–R1,L1–R0}`. Both have size 2 and are optimal.

**parallel:** duplicate edge `L0–R0` is listed twice, yet creates no additional matching capacity for L0 or R0; maximum matching still has 2 pairs.

**isolated:** L1 and R2 have no neighbors. 2 pairs are matched; it cannot be perfect.

**empty:** with no vertices, the empty matching reaches every vertex logically, so `perfect=true` by convention. **leftEmpty:** L is empty and R has three vertices, so the empty matching is not perfect because three R vertices remain free.

**invalidEndpoint:** ID R2 is outside 0..1, so the constructor reports a clear error instead of silently corrupting data.

**crossCheck:** 300 small bipartite graphs, possibly with duplicate edges and isolated vertices. Each graph is checked against an independent bitmask DP for optimal size, by checking every edge has no two free endpoints to confirm maximality, by a König vertex cover, and by the inequality `2·|greedy|≥|maximum|`. On any failure, the program throws `AssertionError`; only when all pass does it print PASS.

### When Not to Use the Demo Code Directly

This is **Kuhn for bipartite graphs**. A non-bipartite graph cannot be faithfully loaded into two L/R partitions while keeping all edges; a general matching algorithm such as blossom is needed.

For large dense graphs, Kuhn `O(n_L·m)` can be slow; consider **Hopcroft–Karp** `O(m√(n_L+n_R))` or max flow if capacity constraints are also present. If the problem requires **maximum-weight matching**, this code only returns **maximum cardinality** and does not optimize total score.

The `bruteMaximum` method has bitmask complexity and is only for `n_R≤10`; do not run it as the main solver on large inputs.

## 14. Complexity and Algorithm Selection Comparison

| Problem | Approach | Typical Time |
| --- | --- | --- |
| Find **a maximal matching** | Greedy edge scan | **O(V+E)** |
| Check whether a matching is maximal | Check each edge has a matched endpoint | **O(V+E)** |
| **Bipartite** maximum matching (basic) | Kuhn augmenting DFS | **O(n_L·(E+n_R))** |
| **Bipartite** maximum matching (large) | Hopcroft–Karp | **O(E√V)** |
| **Bipartite** maximum matching via flow | Unit-capacity network, max flow | Depends on flow algorithm |
| **General graph** maximum matching | Edmonds' blossom / variants | Polynomial; implementation-dependent |
| Certify optimality with a bipartite cover | König + alternating BFS | **O(V+E)** after maximum |
| Independent brute force for small cases | Bitmask DP on R side | **O(n_L·2^n_R·(n_R+1))** loose bound |

**Do not treat "maximum matching" as synonymous with "maximal matching" just because both can be loosely translated as "cực đại" in Vietnamese.** Label them clearly:

- **Maximal by inclusion** = maximal.
- **Largest by pair count** = maximum-cardinality.

For weighted matchings, also separate "largest by pair count" from "largest by total weight".

## 15. Common Pitfalls

1. **Translating both maximal and maximum as "cực đại" and concluding they are the same.**
2. **Using greedy non-conflicting edge selection to solve maximum cardinality** without checking for augmenting paths.
3. **Counting matched vertices instead of matching edges**, producing double the result.
4. **Matching one vertex into two edges**, violating the definition of a matching.
5. **Judging maximality by closeness to `|V|/2`**, when the true criterion is that no single edge can be added.
6. **Assuming multiple free vertices can always form another pair**, when there may be no edge connecting any two free vertices.
7. **Assuming no addable edge means no augmenting path**, refuted by the P4 counterexample.
8. **Failing to unmatch existing edges when traversing an augmenting path**, causing vertex collisions or no size increase.
9. **Using a path with two consecutive unmatched edges as an augmenting path**, whereas edges must alternate.
10. **Forgetting that both endpoints of an augmenting path must be free**, failing to guarantee +1 pair.
11. **Confusing the number of added pairs with the number of edges on the augmenting path**, whereas flipping one augmenting path always increases size by exactly 1.
12. **Sharing one visited R array across all Kuhn iterations**, which can miss later improving paths.
13. **Blocking every matched R vertex without attempting to reassign its owner**, turning Kuhn into plain greedy.
14. **Failing to verify edge existence (valid matching edge)** when reconstructing `pairL` from `pairR`.
15. **Checking only `pairL` without verifying the corresponding `pairR`**, risking duplicate job assignments.
16. **Running bipartite Kuhn DFS on a graph containing odd cycles**, missing blossoms.
17. **Applying König's theorem to a triangle**, which fails because the graph is non-bipartite.
18. **Building a min vertex cover from a non-maximum matching**, where the alternating formula may not produce a minimum cover.
19. **Traversing both matched and unmatched edges from L when building Z**, breaking the alternating path rule.
20. **Forgetting to start from all remaining free L vertices** when building the cover.
21. **Confusing a min vertex cover with a matching**, even though a cover is a **vertex** set and a matching is an **edge** set.
22. **Inferring perfection solely because matching size equals |L| when |R|>|L|**, while free R vertices remain.
23. **Inferring Hall's condition holds just because every L has at least one neighbor**, forgetting to check all subsets U.
24. **Mishandling duplicate input edges** and assuming they create multiple independent job slots.
25. **Failing to bounds-check IDs** when arrays may be empty.
26. **Using large-n_R bitmask DP** as a production solution, causing time/memory blowup.
27. **Claiming a 1/2 approximation for total weight** when the proof applies only to pair count.
28. **Assuming greedy maximal is always half of optimal**, when in practice it can equal the maximum.
29. **Comparing edge sets of two maximum matchings and concluding one algorithm is wrong for picking different edges**, when optimal matchings need not be unique.
30. **Ignoring capacity >1 or cost requirements**, which require b-matching/min-cost flow or a different model.
31. **Calling an arbitrary maximum matching perfect**, when a maximum matching may leave free vertices.
32. **Applying `matched vertices = 2|M|` in models where a vertex may take multiple pairs**, outside standard matching.

## 16. Exercises with Solutions

**Exercise 1.** What kind of edge set is a matching? **Answer:** one in which no two edges share an endpoint.

**Exercise 2.** Matching 4 pairs means how many vertices are matched? **Answer:** 8 vertices, since each pair uses 2 vertices.

**Exercise 3.** What does "maximal" by inclusion mean? **Answer:** no **single edge** can be added to the matching without creating a conflict.

**Exercise 4.** What does "maximum-cardinality" mean? **Answer:** the number of edges in the matching attains the largest possible value over all matchings of the graph.

**Exercise 5.** Is every maximum matching maximal? **Answer:** yes; if an edge could be added, the matching would not yet have the maximum number of edges.

**Exercise 6.** Is every maximal matching maximum? **Answer:** no. P4 has a maximal matching of size 1 (the middle edge) while the maximum size is 2.

**Exercise 7.** On P4, why is `{(1,2)}` maximal? **Answer:** the two free vertices 0 and 3 have no edge between them; every other edge touches a matched vertex.

**Exercise 8.** On P4, what is the maximum matching? **Answer:** `{(0,1),(2,3)}`, size 2, perfect.

**Exercise 9.** With respect to matching `{(1,2)}` on P4, what is the augmenting path? **Answer:** `0–1–2–3`, with edges unmatched–matched–unmatched.

**Exercise 10.** By how much does flipping edges along an augmenting path change the matching size? **Answer:** it increases by exactly 1 edge/pair.

**Exercise 11.** Does a maximum matching have any augmenting path? **Answer:** no, by Berge's lemma.

**Exercise 12.** Can a maximal matching have an augmenting path of length 5? **Answer:** yes, for example `L1–R0–L0–R1–L2–R2` under the greedy matching in section 8.

**Exercise 13.** In the three-candidate three-job example, how many pairs does greedy find? **Answer:** 2, namely L0–R0 and L2–R1.

**Exercise 14.** How many pairs does the maximum matching of the same example have? **Answer:** 3, namely L0–R1, L1–R0, L2–R2.

**Exercise 15.** Why does greedy maximal guarantee at least half the optimal number of pairs? **Answer:** every edge of the maximum matching touches an edge of the maximal matching; each maximal edge has two endpoints, so it charges at most two maximum edges.

**Exercise 16.** Is the 1/2 bound tight? **Answer:** yes, the path P4 achieves the exact ratio 1/2.

**Exercise 17.** Does the 1/2 bound automatically hold for total profit in weighted matching? **Answer:** no, separate algorithms/theorems are required.

**Exercise 18.** For what kind of graph was Kuhn DFS presented? **Answer:** **bipartite** graphs, with one side L and the other side R.

**Exercise 19.** When a job v is already matched to another candidate, does Kuhn immediately skip v? **Answer:** no; it tries to reassign the previous owner along an alternating path before failing.

**Exercise 20.** Why must `seenRight` be reset for each augmentation search? **Answer:** the matching state changes after each improvement, so reassignment possibilities in a new turn differ from the previous turn.

**Exercise 21.** What does König's theorem state for bipartite graphs? **Answer:** maximum matching size equals minimum vertex cover size.

**Exercise 22.** Given `Z_L,Z_R` found by alternating BFS from unmatched L vertices, what is the vertex cover formula? **Answer:** `(L∖Z_L)∪Z_R`.

**Exercise 23.** In the Hall example `L0,L1→R0; L2→R1`, what is a minimum vertex cover? **Answer:** one answer is `{R0,L2}`, size 2.

**Exercise 24.** Why is there no matching covering L0 and L1 simultaneously in the Hall example? **Answer:** `N({L0,L1})={R0}` provides only 1 job for 2 people, violating Hall's condition.

**Exercise 25.** What are the maximum matching and min vertex cover sizes of a triangle? **Answer:** 1 and 2 respectively; this is a counterexample to applying König to non-bipartite graphs.

**Exercise 26.** If |L|=3 and |R|=5 and a matching matches all 3 vertices of L, is it perfect? **Answer:** no; at least two R vertices remain free. It is an L-saturating matching.

**Exercise 27.** If two input edges both connect L0–R0, can L0 be matched with R0 twice? **Answer:** no, a matching lets each vertex participate in at most one edge.

**Exercise 28.** What is the time complexity of greedy maximal? **Answer:** O(V+E) with one scan of the edge list and marker arrays.

**Exercise 29.** What is the time complexity of basic Kuhn DFS? **Answer:** commonly written O(n_L·E), or O(n_L·(E+n_R)) including visited resets in sparse cases.

**Exercise 30.** If the input has millions of edges, which algorithm should be considered for maximum bipartite matching? **Answer:** Hopcroft–Karp in O(E√V) or an appropriate variant, rather than basic Kuhn.

**Exercise 31.** Can a perfect matching exist in a graph with an odd number of vertices? **Answer:** no, because each pair covers exactly two vertices.

**Exercise 32.** If each candidate can take two jobs, does standard matching apply directly? **Answer:** no; a b-matching or flow model with capacity 2 is needed.

## 17. Distinction and Implementation Checklist

1. **Does the problem ask for maximal or maximum?** Distinguish "maximal by inclusion" vs. "largest number of pairs".
2. **Is the goal pair count or total profit/weight?** Choose the right optimization problem.
3. **Is the graph bipartite?** If not, bipartite Kuhn/Hopcroft–Karp does not apply directly.
4. **Can each vertex be used at most once?** If not, b-matching/flow is needed.
5. **Do you verify matching validity: every edge real, no duplicate vertices?**
6. **If only maximal is needed, is scanning edges and accepting when both endpoints are free sufficient?** Yes.
7. **If maximum is needed, do you have an augmenting-path finder/algorithm suited to the graph class?**
8. **Have you tested the P4 counterexample with the middle edge chosen first?**
9. **In Kuhn, do you try re-pairing the previous owner when R is already matched?**
10. **Is `seenR` refreshed for each L iteration?**
11. **When building `pairL` from `pairR`, do you verify consistency and size?**
12. **If a certificate is needed for bipartite matching, do you construct a min vertex cover and check König?**
13. **Does the cover touch every edge and satisfy `|cover|=|maximumMatching|`?**
14. **Have you distinguished left-perfect, perfect, maximum, and maximal?**
15. **Did you test Hall failure cases where every person still has at least one job?**
16. **Are duplicate edges, isolated vertices, empty L/R, and multiple optimal solutions handled?**
17. **Did you check `2|greedy|≥|maximum|` for cardinality without applying it to weights?**
18. **Did you use bitmask DP/brute-force only on small inputs for verification?**
19. **Did you evaluate O(V+E) for greedy and O(n_L·(E+n_R)) for Kuhn?**
20. **If full general matching is needed, did you switch to the blossom algorithm instead of forcing Kuhn?**

**Key takeaway:** **maximal** only means **no single edge can be added without removing an existing one**; **maximum** means **no matching with more pairs exists**. A maximal matching has no length-1 augmenting path, yet may still have augmenting paths of length 3,5,...; a maximum matching has **no augmenting path at all**. Greedy is fast and guarantees ≥1/2 of optimal cardinality; Kuhn solves maximum matching **on bipartite graphs** by **re-pairing along augmenting paths**; König's theorem provides a **minimum vertex cover** as an optimality certificate.
