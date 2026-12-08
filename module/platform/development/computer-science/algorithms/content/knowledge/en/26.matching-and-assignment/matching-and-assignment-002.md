# Augmenting Paths and Conditions for Improving a Matching

## 1. From the Matching Problem to "Can We Match More?"

Given an undirected graph G=(V,E). A **matching** M is a set of edges such that **no two chosen edges share a vertex**. Any vertex belonging to an edge in M is called a **matched vertex**; a vertex not belonging to any edge in M is called a **free (unmatched, or exposed) vertex**.

The **maximum-cardinality matching** problem asks for a matching M with the **largest number of edges**. This is one of the foundational models in **matching and assignment**: pairing students with internships, workers with shifts, requests with resources, or compatible pairs between two groups.

For a **bipartite graph**, V is partitioned into two disjoint sets L and R; every edge connects a vertex in L with a vertex in R. For example:

~~~text
L = {L0, L1, L2}
R = {R0, R1}

Allowed edges:
L0 -- R0
L1 -- R0
L2 -- R1
~~~

A valid matching is:

~~~text
M = {(L0,R0), (L2,R1)}
|M| = 2
~~~

Vertex L1 remains free; however, we cannot match L1 because it only connects to R0, and R0 is already matched with L0. The maximum edge count is 2 because the R side only has 2 vertices.

**Central question of this lesson:** given a valid matching M, how do we know whether we can increase the number of chosen edges from |M| to |M|+1 while keeping the constraint that each vertex appears at most once?

The answer is an **augmenting path**. This is the core idea behind maximum matching algorithms, Berge's lemma, and DFS/BFS algorithms on bipartite graphs.

### Three Concepts to Keep Separate

- **Valid matching:** no two edges of M share a vertex; does not claim optimality.
- **Maximal matching (maximal by addition):** no **single edge** can be added to M while remaining valid.
- **Maximum matching (maximum-cardinality matching):** no matching exists with more edges than M.

Every maximum matching is maximal, but a maximal matching **need not be maximum**. Augmenting paths are the tool that detects the difference.

## 2. Alternating Paths and Augmenting Paths

Given a current matching M. An **alternating path** is a simple path whose edges **alternate between belonging to M and not belonging to M**.

Example:

~~~text
L1 -- R0 -- L0 -- R1

Edge states in order:
L1--R0 : not in M
R0--L0 : in M
L0--R1 : not in M
~~~

The structure above is an alternating path because the edges alternate:

~~~text
unmatched, matched, unmatched
~~~

An **M-augmenting path** is an alternating path whose **both endpoints are free vertices**. In a bipartite graph, starting from a free vertex in L leads to ending at a free vertex in R.

An augmenting path has the form:

~~~text
Free-L -- unmatched -- R -- matched -- L
       -- unmatched -- R -- ... -- Free-R
~~~

It begins with an **unmatched** edge and ends with an **unmatched** edge, so it has an **odd number of edges**.

### Why Must Both Endpoints Be Free?

If an endpoint of the path were matched and we arbitrarily flipped the status of all edges on the path, the start or end vertex could lose its matched edge instead of increasing the edge count. The "both endpoints free" property ensures that after flipping edges:

- Every **internal vertex on the path** still has exactly one edge in the new matching.
- Both **endpoint vertices** transition from free to matched.
- No vertex ends up with two edges in the new matching.
- The total number of matching edges **increases by exactly 1**.

An alternating path without both endpoints free **is not necessarily** an augmenting path. Do not conclude a matching can be improved just because you see an alternating sequence of edges.

### Paths Can Be Longer Than One Edge

A direct edge connecting two free vertices is itself an augmenting path of length 1, but that is only the simplest case. A **maximal** matching may have no free–free edge at all, while still having augmenting paths of length 3, 5, 7,... edges.

This is why the strategy of "just keep adding an edge between two available vertices" does not guarantee finding a maximum matching.

## 3. Flipping Edges Increases the Matching by Exactly One

Let M be a matching and P be an M-augmenting path. We construct a new matching by **removing the edges on P currently in M and adding the edges on P not currently in M**.

This operation is written using the **symmetric difference**:

~~~text
M' = M △ E(P)
   = (M \ E(P)) union (E(P) \ M)
~~~

Meaning for each edge of P:

- Edge currently in M → remove from M.
- Edge not currently in M → add to M.
- Edge not on P → keep unchanged.

Suppose P has 2k+1 edges, with k matched edges and k+1 unmatched edges:

~~~text
Before flip:
    k matched edges on P
    k+1 unmatched edges on P

After flip:
    k+1 matched edges on P
    k unmatched edges on P

|M'| = |M| - k + (k+1) = |M| + 1
~~~

**Common mistake:** we do not "add the whole augmenting path" to the old matching. Doing so would put internal vertices on two M-edges, violating the matching definition. You must **flip** the matched/unmatched status along the path.

### Proof That M' Is Still a Matching

At an internal vertex of P, the path P enters and leaves via two edges, one matched and one unmatched. After flipping, it loses its old matched edge and gains the other unmatched edge: it still has only one matched edge.

The two endpoints of P were initially free, so they did not participate in any matching edge; after flipping, each endpoint receives exactly one edge. Vertices outside P do not change.

Because P is a simple path, no internal vertex is processed twice. Therefore M' is valid and increases in size by exactly 1.

### Why Does "Improvement" Here Mean Increasing Edge Count?

This lesson studies **maximum-cardinality matching**, meaning the goal is to increase the **number of pairs**. If each pair has its own cost/weight and the goal is to optimize total cost, "improvement" carries an additional **cost** condition; merely increasing edge count does not guarantee weight optimality. Section 17 distinguishes these problems.

## 4. Example: Maximal Matching That Is Not Maximum

Consider the bipartition:

~~~text
L = {L0, L1}
R = {R0, R1}

Edges:
L0--R0
L0--R1
L1--R0
~~~

Suppose initially we greedily choose:

~~~text
M = {(L0,R0)}
~~~

Then both L1 and R1 are free. However, **there is no direct edge L1–R1**, so we cannot simply add an edge connecting the two free vertices. The matching of size 1 is **maximal**: every unchosen edge touches an already matched vertex.

Yet an augmenting path exists:

~~~text
L1 -- R0 -- L0 -- R1
  U      M      U

U = unmatched
M = matched
~~~

Both endpoints L1 and R1 are free. Flipping yields:

~~~text
Remove: (L0,R0)
Add:    (L1,R0), (L0,R1)
~~~

New matching:

~~~text
M' = {(L0,R1), (L1,R0)}
|M'| = 2
~~~

Since both sides have two vertices, no matching can have more than 2 edges. Hence M' is **maximum**, and is also a **perfect matching** on this graph.

**Key takeaway:** an augmenting path allows **reassigning** an already matched person/resource, rather than only pairing two still-free people/resources. The goal is to increase the total number of pairs, even if existing choices must be changed.

### Interpretation as an Assignment Problem

Initially person L0 gets job R0, while person L1 has no job; R1 is vacant. L1 can only do R0; L0 can do R0 or R1. The optimal assignment **moves L0 to R1** and gives R0 to L1. The augmenting path is precisely the valid chain of reassignments.

## 5. Berge's Lemma: No Augmenting Path ⇔ Matching Is Maximum

**Berge's lemma:** a matching M of an undirected graph is a **maximum-cardinality matching** if and only if **there exists no augmenting path** with respect to M.

This theorem holds for **general undirected graphs**, not just bipartite graphs. However, **finding** augmenting paths in general graphs is harder due to odd cycles; the bipartite BFS algorithm in this lesson applies only to bipartite graphs.

### First Direction: Augmenting Path Exists ⇒ Not Maximum

If an augmenting path P exists, flipping along P creates a valid M' with |M'|=|M|+1. Thus M cannot yet be maximum.

This direction follows directly from the definition and the flip operation in section 3.

### Second Direction: Not Maximum ⇒ Augmenting Path Exists

Suppose M is **not maximum**. Then there exists a matching M* with |M*|>|M|.

Consider the graph containing only edges in the **symmetric difference M △ M***. In that graph, every vertex has degree at most 2 because:

- M is a matching: each vertex belongs to at most one M-edge.
- M* is also a matching: each vertex belongs to at most one M*-edge.

The connected components of the symmetric difference can therefore only be **paths** or **cycles** whose edges alternate between M and M*; alternating cycles must have even length.

In an alternating cycle, the numbers of M-edges and M*-edges are equal. In an alternating path, the counts of M*-edges and M-edges can be equal or differ by 1.

Because the total number of M*-edges exceeds the total number of M-edges, at least one component must be a **path with 1 more M*-edge than M-edge**. This path begins and ends with an M*-edge, while neither endpoint is matched by M (otherwise an M-edge would appear in that component). Hence it is an **M-augmenting path**.

This contradicts the assumption "no augmenting path exists". Therefore if no augmenting path exists, M is maximum.

### Algorithmic Implication

We have an **iterative improvement** mechanism and a **sufficiently strong stopping criterion**:

~~~text
while exists M-augmenting path:
    M = M △ pathEdges

At termination:
    no augmenting path
    => M is maximum by Berge's lemma
~~~

Distinguish **proving that a matching is maximum** from **how to find augmenting paths efficiently**. On bipartite graphs, finding an augmenting path can be done with simple BFS/DFS; on general graphs, blossoms must be handled.

## 6. Alternating Traversal Directions in Bipartite Graphs

Given a bipartite graph G=(L∪R,E) and matching M. To find an augmenting path from a free vertex in L:

- From **L to R**, traverse only edges **not in M**.
- From **R to L**, traverse only the **edge currently in M** incident to R (if any).
- Reaching a **free R** means we have found the end of an augmenting path.

You can picture constructing an **M-dependent directed graph**:

~~~text
Unmatched edge L--R :  L -> R
Matched edge   L--R :  R -> L
~~~

A path from a free L to a free R in this directed graph is an **augmenting path** under the current matching.

### Why Not Go L→R Along a Matched Edge?

Going from L along L's own matched edge and then returning from R to L along the matched edge would bounce back to the same place and violate the required alternation rule.

In a BFS implemented with a **queue of L vertices only**, each expansion step corresponds to:

~~~text
L (being processed)
    -- unmatched --> R

If R is matched with L':
    R -- matched --> L'
    enqueue L' if unvisited
If R is free:
    augmenting path found
~~~

Thus one iteration from L can traverse **two alternating edges** to reach a new L. This is still BFS by **augmenting-path edge count**, because every transition from one L to another L traverses exactly two edges.

### Multi-Source BFS from All Free L Vertices

We can initialize the queue with **all free vertices in L**, instead of running BFS separately from each free L. Then BFS finds an augmenting path from **any** free source in L to a free destination in R.

During each BFS pass:

- Each L is enqueued at most once.
- Each R is marked at most once.
- We store enough predecessor info to reconstruct the exact alternating edge sequence.
- Once a free R is found, stop searching and flip **one** augmenting path.
- After flipping, run a fresh BFS because the matching and edge orientations have changed.

This BFS is **not the full Hopcroft–Karp algorithm**. Hopcroft–Karp finds multiple vertex-disjoint shortest augmenting paths per phase to reduce the number of phases; this lesson focuses on finding and flipping **one path** per pass.

## 7. Storing Predecessors to Reconstruct the Augmenting Path

To actually augment the matching, merely spotting a free R is not enough. We must know **which exact edges** the path took and flip them accurately.

With the representation:

~~~text
matchLeft[l] = r if L_l is matched with R_r, else -1
matchRight[r] = l if R_r is matched with L_l, else -1
~~~

We additionally store during a BFS pass:

~~~text
parentRight[r] = l
    // from L_l traversed unmatched edge to R_r

viaRight[l] = r
    // if L_l was visited via matched edge R_r -> L_l
    // if L_l is a free root, viaRight[l] = -1
~~~

When a free R at the end of the path is found, trace backward:

~~~text
right = freeRight

while right != -1:
    left = parentRight[right]
    previousRight = viaRight[left]

    matchLeft[left] = right
    matchRight[right] = left

    right = previousRight
~~~

These assignments correspond to flipping along the augmenting path. We update each new pair from the **destination back to the start**, and `previousRight` is read from the BFS predecessors recorded earlier, not from the `matchLeft` array currently being overwritten.

### Backtracking Trace Example

For the path L1→R0→L0→R1:

~~~text
parentRight[R1] = L0
viaRight[L0]    = R0

parentRight[R0] = L1
viaRight[L1]    = -1  (free root)
~~~

Starting at `right=R1`:

1. Assign L0↔R1, move `right=R0`.
2. Assign L1↔R0, move `right=-1`.
3. Stop. The matching now has two edges and no vertex collisions.

**Do not store only a generic parent vertex** and arbitrarily pick an edge if parallel edges exist in an edge-labeled graph. In **unweighted bipartite matching**, an endpoint pair determines the **pairing relation** and edge IDs are unnecessary if duplicate-endpoint edges are treated as equivalent. However, if each edge has a distinct identity, label, or weight, you must store the exact edge ID in predecessors/flow.

## 8. Finding a Maximum Matching via Iterative BFS

Concrete model:

~~~text
Input:
    nLeft, nRight >= 0
    edges = list (left,right)
    0 <= left < nLeft
    0 <= right < nRight

Output:
    maximum cardinality matching
    matchLeft, matchRight
~~~

Start with an empty matching, `matchLeft` and `matchRight` all `-1`.

~~~text
maximumMatching():
    M = empty matching

    while true:
        P = findAugmentingPathByBFS(M)

        if P does not exist:
            break

        flip all edges of P
        |M|++

    return M
~~~

Inside one `findAugmentingPathByBFS`:

~~~text
queue = all free left vertices
seenLeft, seenRight = false
mark and enqueue all free L

while queue not empty:
    l = queue.removeFirst()

    for r adjacent to l:
        if edge (l,r) is matched:
            continue
        if seenRight[r]:
            continue

        seenRight[r] = true
        parentRight[r] = l

        if matchRight[r] == -1:
            return augmenting path ending at r

        nextLeft = matchRight[r]
        if not seenLeft[nextLeft]:
            seenLeft[nextLeft] = true
            viaRight[nextLeft] = r
            queue.addLast(nextLeft)

return NOT_FOUND
~~~

Restart BFS from scratch after every flip because **matched/unmatched edge states have changed**.

### Stopping Criterion

If BFS starting from **all free L vertices** finds no free R via valid alternating steps, no augmenting path exists from L to R. Since every augmenting path in a bipartite graph must have free endpoints on opposite sides, **no augmenting path remains**. By Berge's lemma, the current matching is **maximum**.

This is a stronger stopping condition than "no direct edge connecting two free vertices". Checking only direct edges can miss augmenting paths of length 3, 5,... edges.

### Maximum Number of Improvements

Each flip increases |M| by exactly 1, and |M|≤min(nLeft,nRight). Starting from an empty matching, there are at most **min(nLeft,nRight)** successful augmentations. Afterward at most one failed BFS is needed to confirm optimality, unless another certificate such as saturating one side already holds.

## 9. When No Further Improvement Exists: Hall Example

Consider:

~~~text
L = {L0,L1,L2}
R = {R0,R1}

Edges:
L0--R0
L1--R0
L2--R1
~~~

BFS and flips can produce:

~~~text
M = {(L0,R0), (L2,R1)}
|M|=2
~~~

L1 remains free. Alternating paths starting from L1:

~~~text
L1 --unmatched--> R0 --matched--> L0
~~~

From L0 there is no other free R: it only has an edge to R0, which is currently matched with L0 and cannot be traversed forward again. Thus **no augmenting path exists** from L1.

The graph has 3 L vertices and only 2 R vertices, so no matching can match all three L vertices. The maximum value is 2; the algorithm has achieved it.

### Alternating Reachable Sets

After the algorithm halts, run one final BFS from all free L vertices following alternating rules:

~~~text
Z_L = {L0,L1}
Z_R = {R0}
~~~

L1 is a free root. From L1 via an unmatched edge to R0; from R0 via its matched edge to L0. R1 cannot be reached.

These sets not only confirm "cannot increase further"; they also give us a **Hall's theorem certificate** and a **minimum vertex cover** in bipartite graphs.

## 10. Hall's Theorem: Condition for Matching the Entire Left Side

**Hall's theorem (marriage theorem):** a bipartite graph G=(L∪R,E) has a matching covering **every vertex in L** if and only if for every subset S⊆L:

~~~text
|N(S)| >= |S|
~~~

where N(S) is the set of R vertices having at least one neighbor in S.

### Hall Violation Example

In section 9, choose:

~~~text
S = {L0,L1}
N(S) = {R0}
~~~

We have |S|=2 and |N(S)|=1. Both L0 and L1 accept only R0, whereas one R can match with only one L. Hence all of L cannot be matched.

This is a **structural cause**, not the fault of poor greedy selection order.

### Extracting a Hall-Violating Set from the Final BFS

If the matching is already maximum yet free L vertices remain, let Z_L, Z_R be the vertices reachable via alternating paths from **all free L vertices**.

In a bipartite graph, for every L in Z_L, every adjacent R belongs to Z_R:

- If the edge L–R is unmatched, BFS moves directly L→R.
- If the edge L–R is matched and L was reached via an alternating path, R was already visited to reach L. Free root L vertices have no matched edge.

Because no augmenting path remains, every R in Z_R is **currently matched**. Moreover, every R in Z_R is matched to an L belonging to Z_L. Since at least one free L belongs to Z_L, the number of reachable L vertices is **strictly greater** than the number of reachable R vertices.

Therefore:

~~~text
N(Z_L) = Z_R
|Z_R| < |Z_L|
~~~

Z_L is a **Hall violation certificate**: it is impossible to match all of L.

In the example we get Z_L={L0,L1}, Z_R={R0}, satisfying 1<2.

### Hall Does Not Say a Maximum Matching Is Perfect

If |L|>|R|, all of L cannot be matched. If |L|≤|R| and Hall holds, a matching covering L exists, though not every R is necessarily matched if |R|>|L|.

A **perfect matching** under the standard definition matches **every vertex of the entire graph**; for a bipartite graph this requires |L|=|R| and the corresponding Hall condition. A "left-covering" matching (left-perfect or left-saturating) is a different notion when the two sides have unequal sizes.

## 11. Kőnig's Theorem: Certificate via Minimum Vertex Cover

A **vertex cover** is a vertex set C such that **every edge of the graph** has at least one endpoint in C. A **minimum vertex cover** is a vertex cover with the smallest number of vertices.

**Kőnig's theorem:** in every bipartite graph:

~~~text
maximum matching cardinality
    = minimum vertex cover cardinality
~~~

This is an especially important theorem in matching and assignment.

### Building a Vertex Cover from the Final BFS

Once the matching is maximum, let Z_L, Z_R be the reachable sets via alternating paths from all free L vertices, and set:

~~~text
C = (L \ Z_L) union Z_R
~~~

The set C is a **minimum vertex cover**.

For the Hall example in section 9:

~~~text
L = {L0,L1,L2}
Z_L = {L0,L1}
Z_R = {R0}

C = {L2} union {R0}
  = {L2,R0}
~~~

Every edge is covered:

- L0–R0 and L1–R0 are covered by R0.
- L2–R1 is covered by L2.

|C|=2=|M|, so C is optimal.

### Why Does C Cover Every Edge?

Suppose some edge L–R is **not covered** by C. Then L∈Z_L (so not in L\Z_L) and R∉Z_R. Yet from reachable L, alternating BFS would reach R via an unmatched edge; if the edge were matched, R would already be reachable before L was reached via that matched edge. Contradiction.

Thus C covers every edge.

### Why Does C Have the Same Size as the Matching?

Each matching edge pairs one L with one R. If L is reachable, its matched edge leads to a reachable R; then C chooses R. If L is not reachable, C chooses L. No matching edge has both endpoints in C under this construction. Because C picks **exactly one endpoint of each matching edge**, we obtain |C|=|M|.

Any vertex cover must have size at least |M| since matching edges are pairwise vertex-disjoint. Because C meets this lower bound, C is a **minimum vertex cover**.

**Note:** the formula C=(L\Z_L)∪Z_R is only valid when Z is built along **alternating edges from free L vertices in a maximum matching**. Running BFS on the original undirected graph and applying the formula will be wrong.

## 12. Matching Types and Stopping Conditions

| Concept | Condition | Meaning Example |
| --- | --- | --- |
| Valid matching | No two edges share a vertex | Conflict-free person/task assignment |
| Maximal matching | No single edge can be added | A greedy step got stuck |
| Maximum matching | No larger matching exists | Global maximum pair count |
| Augmenting path | Alternating path, both endpoints free | Witness that |M| can increase by 1 |
| Left-perfect matching | Every L is matched | Every person gets a job |
| Right-perfect matching | Every R is matched | Every slot is filled |
| Perfect matching | Every vertex in L∪R is matched | No vertex remains free |
| Minimum vertex cover | Fewest vertices covering all edges | Optimality certificate via Kőnig |

### How Can an Algorithm Terminate?

- **Exact certificate:** no augmenting path remains under the current matching → maximum (Berge).
- **Upper bound reached:** if min(|L|,|R|) pairs are already matched, the matching is certainly maximum, and can stop early without a final BFS.
- **No direct free–free edge:** only indicates the matching is maximal; **insufficient** to conclude maximum.
- **No free vertex left in L:** matching is left-perfect and reached bound |L|; maximum.
- **No free vertex left in R:** right-perfect and reached bound |R|; maximum.

If the graph is empty with nLeft=0, "every L is matched" holds vacuously over the empty set; an API may return `leftPerfect=true`. This does **not automatically** mean the matching is perfect on the whole graph if R vertices still exist.

## 13. Complexity of Per-Path BFS Augmentation

Let:

~~~text
L = number of left vertices
R = number of right vertices
V = L+R
E = number of edges between the two sides
K = size of maximum matching
~~~

Building the adjacency list takes O(V+E). Each multi-source BFS visits each reachable L at most once, each relevant L→R edge at most once, and each R at most once:

~~~text
Time per BFS: O(V+E)
Path reconstruction/flip: O(V)
~~~

After each augmenting path, matching size increases by exactly 1. There are exactly K successful passes starting from an empty matching, plus at most one failed pass to confirm optimality.

Therefore:

~~~text
Total time = O((K+1)*(V+E))
           <= O((min(L,R)+1)*(V+E))

Extra memory (without step log):
    adjacency    O(V+E)
    match arrays O(V)
    BFS parent   O(V)
    queue/seen   O(V)
    => O(V+E)
~~~

In many texts, complexity is simplified to O(VE) or O(L·E) for per-iteration augmenting path search on bipartite graphs under non-isolated vertex/edge assumptions. The formula **O((K+1)(V+E))** covers sparse edges and many isolated vertices as well.

### Log Memory

The Java code below stores each augmenting path to explain the results. With K augmenting paths, each of length up to O(V) vertices, the log takes an extra O(KV). Hence **total memory of the demo with logging** is O(V+E+KV), not just O(V+E).

### When to Use Hopcroft–Karp?

Hopcroft–Karp optimizes by using **layered BFS and DFS to find multiple vertex-disjoint shortest augmenting paths** per phase, achieving O(E√V) for bipartite graphs (bound usually stated for E>0). On large graphs, Hopcroft–Karp can be faster than repeating BFS to find **one** path at a time.

Do not call the per-path BFS program in this lesson Hopcroft–Karp: the algorithm here still has a worst-case bound based on **K augmentations**, rather than O(√V) phases.

## 14. Java 17 – Finding Augmenting Paths, Flipping, and Maximum Certificate

The program below solves **maximum-cardinality matching on unweighted bipartite graphs**. Each input edge is a `(left,right)` pair; no weight matrix or cost-optimization formula is used.

The solver:

1. Validates partition sizes and edge endpoints.
2. Builds the adjacency list from L to R; parallel endpoint pairs are allowed.
3. Initializes `matchLeft/matchRight = -1`.
4. Runs multi-source BFS from all free L vertices, along unmatched edges L→R and matched edges R→L.
5. Records `parentRight` and `viaRight`; if a free R is found, reconstructs the path, flips it, and increments |M| by 1.
6. Repeats until no augmenting path remains.
7. Runs a final alternating BFS to compute Z_L, Z_R and build a **minimum vertex cover** via Kőnig's theorem.
8. Returns the matching arrays, each augmenting path, the vertex cover, and the all-left-matched status.

**Filename:** `MatchingAugmentingPathDemo.java`. Uses JDK 17 or later.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class MatchingAugmentingPathDemo {

    record Pair(int left, int right) {
        @Override
        public String toString() {
            return "(L" + left + "-R" + right + ")";
        }
    }

    record Step(List<String> path, int sizeAfter) {}

    record Result(
            int size,
            int[] matchLeft,
            int[] matchRight,
            List<Step> steps,
            List<Integer> reachableLeft,
            List<Integer> reachableRight,
            List<String> minVertexCover,
            boolean allLeftMatched) {}

    private static List<String> augmentOnce(
            List<List<Integer>> adj,
            int[] matchLeft,
            int[] matchRight) {

        int leftCount = matchLeft.length;
        int rightCount = matchRight.length;
        int[] parentRight = new int[rightCount];
        int[] viaRight = new int[leftCount];
        boolean[] seenLeft = new boolean[leftCount];
        boolean[] seenRight = new boolean[rightCount];

        Arrays.fill(parentRight, -1);
        Arrays.fill(viaRight, -1);

        // Start at every currently unmatched left vertex.
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int l = 0; l < leftCount; l++) {
            if (matchLeft[l] == -1) {
                seenLeft[l] = true;
                queue.addLast(l);
            }
        }

        int freeRight = -1;

        while (!queue.isEmpty() && freeRight == -1) {
            int l = queue.removeFirst();

            for (int r : adj.get(l)) {
                // From L, traverse only unmatched edges.
                if (matchLeft[l] == r || seenRight[r]) {
                    continue;
                }
                seenRight[r] = true;
                parentRight[r] = l;

                if (matchRight[r] == -1) {
                    freeRight = r;
                    break;
                }

                // Continue from R along its matched edge.
                int nextLeft = matchRight[r];
                if (!seenLeft[nextLeft]) {
                    seenLeft[nextLeft] = true;
                    viaRight[nextLeft] = r;
                    queue.addLast(nextLeft);
                }
            }
        }

        if (freeRight == -1) {
            return null; // no augmenting path
        }

        // Reconstruct from the free R endpoint, flipping
        // matched/unmatched edges along the entire path.
        List<String> reversedPath = new ArrayList<>();
        int right = freeRight;

        while (right != -1) {
            int left = parentRight[right];
            reversedPath.add("R" + right);
            reversedPath.add("L" + left);

            // This predecessor was recorded by BFS before
            // any matching arrays were modified.
            int previousRight = viaRight[left];

            matchLeft[left] = right;
            matchRight[right] = left;
            right = previousRight;
        }

        Collections.reverse(reversedPath);
        return List.copyOf(reversedPath);
    }

    static Result solve(
            int leftCount,
            int rightCount,
            List<Pair> edges) {

        if (leftCount < 0 || rightCount < 0) {
            throw new IllegalArgumentException(
                    "partition sizes must be nonnegative");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> adj = new ArrayList<>();
        for (int l = 0; l < leftCount; l++) {
            adj.add(new ArrayList<>());
        }

        for (Pair edge : edges) {
            if (edge == null) {
                throw new IllegalArgumentException("invalid edge");
            }
            int l = edge.left();
            int r = edge.right();
            if (l < 0 || l >= leftCount
                    || r < 0 || r >= rightCount) {
                throw new IllegalArgumentException(
                        "endpoint out of range");
            }
            adj.get(l).add(r);
        }

        int[] matchLeft = new int[leftCount];
        int[] matchRight = new int[rightCount];
        Arrays.fill(matchLeft, -1);
        Arrays.fill(matchRight, -1);

        List<Step> steps = new ArrayList<>();
        while (true) {
            List<String> path = augmentOnce(
                    adj, matchLeft, matchRight);
            if (path == null) {
                break;
            }
            steps.add(new Step(path, steps.size() + 1));
        }

        // Final alternating BFS from free L vertices.
        boolean[] reachedLeft = new boolean[leftCount];
        boolean[] reachedRight = new boolean[rightCount];
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int l = 0; l < leftCount; l++) {
            if (matchLeft[l] == -1) {
                reachedLeft[l] = true;
                queue.addLast(l);
            }
        }

        while (!queue.isEmpty()) {
            int l = queue.removeFirst();
            for (int r : adj.get(l)) {
                if (matchLeft[l] == r || reachedRight[r]) {
                    continue;
                }
                reachedRight[r] = true;

                int matchedLeft = matchRight[r];
                if (matchedLeft != -1
                        && !reachedLeft[matchedLeft]) {
                    reachedLeft[matchedLeft] = true;
                    queue.addLast(matchedLeft);
                }
            }
        }

        List<Integer> zLeft = new ArrayList<>();
        List<Integer> zRight = new ArrayList<>();
        List<String> cover = new ArrayList<>();

        for (int l = 0; l < leftCount; l++) {
            if (reachedLeft[l]) {
                zLeft.add(l);
            } else {
                cover.add("L" + l);
            }
        }
        for (int r = 0; r < rightCount; r++) {
            if (reachedRight[r]) {
                zRight.add(r);
                cover.add("R" + r);
            }
        }

        int size = steps.size();
        return new Result(
                size,
                matchLeft.clone(),
                matchRight.clone(),
                List.copyOf(steps),
                List.copyOf(zLeft),
                List.copyOf(zRight),
                List.copyOf(cover),
                size == leftCount);
    }

    public static void main(String[] args) {
        Result reroute = solve(2, 2, List.of(
                new Pair(0, 0),
                new Pair(0, 1),
                new Pair(1, 0)));

        System.out.println("reroute size = " + reroute.size());
        for (int i = 0; i < reroute.steps().size(); i++) {
            Step step = reroute.steps().get(i);
            System.out.println("reroute augment " + (i + 1)
                    + " = " + step.path()
                    + "; size = " + step.sizeAfter());
        }
        System.out.println("reroute matchLeft = " +
                Arrays.toString(reroute.matchLeft()));
        System.out.println("reroute matchRight = " +
                Arrays.toString(reroute.matchRight()));
        System.out.println("reroute min cover = " +
                reroute.minVertexCover());
        System.out.println("reroute all-left matched = " +
                reroute.allLeftMatched());

        Result hall = solve(3, 2, List.of(
                new Pair(0, 0),
                new Pair(1, 0),
                new Pair(2, 1)));
        System.out.println("Hall matching size = " + hall.size());
        System.out.println("Hall matchLeft = " +
                Arrays.toString(hall.matchLeft()));
        System.out.println("Hall reachable L = " +
                hall.reachableLeft());
        System.out.println("Hall reachable R = " +
                hall.reachableRight());
        System.out.println("Hall min cover = " +
                hall.minVertexCover());
        System.out.println("Hall all-left matched = " +
                hall.allLeftMatched());

        Result duplicates = solve(3, 3, List.of(
                new Pair(0, 0),
                new Pair(0, 0),
                new Pair(1, 0),
                new Pair(1, 1),
                new Pair(2, 2)));
        System.out.println("duplicate edges size = " +
                duplicates.size());
        System.out.println("duplicate matchLeft = " +
                Arrays.toString(duplicates.matchLeft()));

        Result disconnected = solve(3, 3, List.of(
                new Pair(0, 0),
                new Pair(2, 2)));
        System.out.println("disconnected size = " +
                disconnected.size());
        System.out.println("disconnected min cover = " +
                disconnected.minVertexCover());

        Result rectangular = solve(2, 3, List.of(
                new Pair(0, 1),
                new Pair(0, 2),
                new Pair(1, 1)));
        System.out.println("rectangular size = " +
                rectangular.size());
        System.out.println("rectangular matchLeft = " +
                Arrays.toString(rectangular.matchLeft()));
        System.out.println("rectangular all-left matched = " +
                rectangular.allLeftMatched());

        Result empty = solve(0, 0, List.of());
        System.out.println("empty size = " + empty.size());
        System.out.println("empty all-left matched = " +
                empty.allLeftMatched());

        Result noRight = solve(2, 0, List.of());
        System.out.println("no-right size = " + noRight.size());
        System.out.println("no-right reachable L = " +
                noRight.reachableLeft());

        try {
            solve(2, 2, List.of(new Pair(2, 0)));
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid edge: " + ex.getMessage());
        }

        try {
            solve(-1, 1, List.of());
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid size: " + ex.getMessage());
        }
    }
}
~~~

Compile and run:

~~~bash
javac MatchingAugmentingPathDemo.java
java MatchingAugmentingPathDemo
~~~

**Exact stdout** given the input order and BFS of the program:

~~~text
reroute size = 2
reroute augment 1 = [L0, R0]; size = 1
reroute augment 2 = [L1, R0, L0, R1]; size = 2
reroute matchLeft = [1, 0]
reroute matchRight = [1, 0]
reroute min cover = [L0, L1]
reroute all-left matched = true
Hall matching size = 2
Hall matchLeft = [0, -1, 1]
Hall reachable L = [0, 1]
Hall reachable R = [0]
Hall min cover = [L2, R0]
Hall all-left matched = false
duplicate edges size = 3
duplicate matchLeft = [0, 1, 2]
disconnected size = 2
disconnected min cover = [L0, L2]
rectangular size = 2
rectangular matchLeft = [2, 1]
rectangular all-left matched = true
empty size = 0
empty all-left matched = true
no-right size = 0
no-right reachable L = [0, 1]
invalid edge: endpoint out of range
invalid size: partition sizes must be nonnegative
~~~

### Explanation of Updates in Java

In the first pass, `augmentOnce` initializes the queue `[L0,L1]` and discovers `L0→R0`, a 1-edge augmenting path. L0 matches with R0, matching has `size=1`.

In the second pass, only L1 is free:

~~~text
L1 --unmatched--> R0
R0 --matched----> L0
L0 --unmatched--> R1 (free)
~~~

Predecessors recorded:

~~~text
parentRight[R0] = L1
viaRight[L0] = R0
parentRight[R1] = L0
viaRight[L1] = -1
~~~

Backtracking from R1 and flipping yields `matchLeft=[1,0]`. The program obtains maximum matching `size=2` and minimum vertex cover `size=2` by Kőnig's theorem.

For the Hall example, no augmenting path exists after matching `size=2`. Final BFS from free L1 gives `Z_L={L0,L1}`, `Z_R={R0}`; the set `{L0,L1}` is a Hall witness because it has only one neighbor R0. The constructed vertex cover is `{L2,R0}`, of `size=2`, equal to the matching.

**Duplicate edges:** the duplicate example repeats pair `L0–R0` in input. `visitedRight` prevents pointless repeated BFS visits; duplicate pairs do not allow matching the same L/R multiple times. **Disconnected:** isolated vertex L1 prevents matching all of L; cover `{L0,L2}` remains valid. **Rectangular:** R has 3 vertices while L has only 2, so matching all of L is optimal even though R0 remains free.

**Empty input:** if L=R=0, the empty matching is maximum; "all L matched" is vacuously true, so `allLeftMatched=true`. If L has 2 vertices and R is empty, matching `size=0` and `allLeftMatched=false`. If an application wants to treat L=0 as invalid, the API contract must change and validate `nLeft>0` instead of silently changing output semantics.

### API Safety

The program clones `matchLeft`/`matchRight` before returning to decouple them from internal solver arrays. Because Java records holding `int[]` can still be mutated by callers after return, `Result` is **not deeply immutable**; a production API should hide the arrays or return copies per getter if immutability must be enforced.

Augmenting path order and the specific matching can vary when edge order or free root order changes. **The maximum number of pairs does not change**; multiple maximum matchings and multiple min vertex covers may exist.

## 15. Proof of Correctness for Maximum Matching

**Invariant 1 – the matching is always valid.** Initially the matching is empty, hence valid. Each `augmentOnce` that finds an augmenting path only flips edges along an alternating path with two free endpoints; by the proof in section 3, the new matching still has no two edges sharing a vertex.

**Invariant 2 – each successful pass increases size by exactly 1.** An augmenting path has k+1 unmatched edges and k matched edges. After flipping, size increases by exactly 1. Thus `size` equals the number of successful passes since the empty matching.

**Invariant 3 – BFS finds an augmenting path if one exists.** Every augmenting path from a free L alternates unmatched L→R and matched R→L. BFS starts at all free L vertices and explores precisely those transitions. Using `visited` ensures each vertex is explored at most once without losing reachability, because alternating steps depend only on whether a vertex has been reached. If a path to a free R exists, BFS will find a free R.

**Invariant 4 – the reconstructed path is a simple alternating path.** `parentRight` records L to R via an unmatched edge; `viaRight` records R to L via a matched edge. Vertices are marked upon enqueue/discovery, preventing cycles in predecessors. Tracing from a free R back to a free root L produces a properly alternating edge sequence with free endpoints.

**Termination.** Each augmentation increases `size` by 1; `size≤min(L,R)`. Hence the loop executes at most `min(L,R)` successful iterations and terminates when BFS finds no augmenting path.

**Optimality.** When BFS can no longer find a free R, no augmenting path exists. By Berge's lemma, the current matching is maximum. Kőnig's theorem also provides an independent certificate: matching size equals the vertex count of the minimum vertex cover built from the final alternating BFS.

### Additional Verification Invariants

After every pass, the following must hold:

~~~text
count(matchLeft[l] != -1) = size
count(matchRight[r] != -1) = size
~~~

For every L matched with R:

~~~text
matchLeft[l] = r  <=>  matchRight[r] = l
~~~

Every matched pair must correspond to a real L–R edge in the input. If any of these invariants fails, reconstruction/flipping or BFS predecessors have a bug, even if `size` happens to match by coincidence.

## 16. Comparison with Kuhn's DFS and Hopcroft–Karp

### Kuhn-Style Augmenting DFS

A simple way to find augmenting paths in bipartite graphs is to iterate over each L and use DFS to attempt matching it with an R:

~~~text
tryKuhn(l):
    for r adjacent to l:
        if visitedRight[r]:
            continue
        visitedRight[r] = true

        if matchRight[r] == -1 OR
           tryKuhn(matchRight[r]):
            matchRight[r] = l
            return true

    return false
~~~

This intuitive version explores chains of pairing changes analogous to augmenting paths. You must reset `visited` properly per search, and sync `matchLeft` if storing both sides.

Kuhn typically runs in O(L·E) time under standard assumptions when trying at most L left vertices; in practice it is easy to implement for moderate inputs. Deep recursive DFS on large graphs can overflow the Java call stack.

### Per-Path BFS in This Lesson

Multi-source BFS yields **an augmenting path with the fewest edges** in the residual alternating digraph, logs the concrete path, and provides the min vertex cover upon termination. Bound: O((K+1)(V+E)).

### Hopcroft–Karp

Hopcroft–Karp **batches multiple improvements in a single phase**:

1. BFS from all free L vertices builds distance layers to the nearest free R vertices.
2. Layered DFS finds multiple **pairwise vertex-disjoint** shortest augmenting paths.
3. Flip all paths found in the phase at once.
4. Repeat until no augmenting path remains.

By reducing the number of phases, complexity is O(E√V) for unweighted bipartite matching. This is the standard choice for very large matchings.

**Do not call a separate BFS per augmenting path Hopcroft–Karp.** The defining trait of Hopcroft–Karp is exploiting **multiple shortest augmenting paths in each phase**, not merely "also using BFS".

## 17. Beyond Bipartite Graphs and Weighted Assignment

### General Undirected Graphs

Berge's lemma still holds: a matching is maximum iff no augmenting path exists. However, on graphs with **odd cycles**, finding augmenting paths via alternating BFS requires handling **blossoms**; the L/R split used here does not exist for every graph.

For example, a triangle on vertices 0,1,2 with edges 0–1, 1–2, 2–0 is **non-bipartite**. A general matching algorithm such as **Edmonds' blossom algorithm** (contracting odd cycles appropriately) is needed to handle arbitrary graphs properly.

Do not force a "two-coloring" and run bipartite code when the graph has edges within the same color; the input no longer satisfies the preconditions.

### Assignment with Costs or Profits

A **weighted assignment** problem may require:

- Matching as many pairs as possible, and among those minimizing total cost.
- Matching all workers to jobs while minimizing cost.
- Maximizing total profit of chosen pairs.
- Matching only some pairs, with bonuses/penalties for leaving vertices unmatched.

In these problems, increasing **cardinality** may improve the main objective or may not suffice to optimize cost. Algorithms such as the **Hungarian algorithm** (for square/rectangular assignment under appropriate assumptions), **min-cost max-flow**, and augmenting paths with **reduced costs/potentials** must model costs explicitly.

This Java lesson solves **maximum-cardinality unweighted bipartite matching**; it does not read edge weights and **does not** guarantee minimum total cost when multiple matchings share the same cardinality.

### Matching and Max Flow

Bipartite matching can be encoded as a flow network:

~~~text
source -> every L (capacity 1)
each allowed L -> R (capacity 1)
every R -> sink (capacity 1)
~~~

An integer flow of size k corresponds to a matching of k edges. Backward arcs in the residual network allow canceling/changing a chosen pair, akin to **flipping along an augmenting path** in matching.

This is a deep connection between augmenting paths in matching and augmenting paths in max flow. However, a matching augmenting path changes the pair count by **exactly 1**, whereas an augmenting path in general max flow can increase flow by a **bottleneck** greater than 1.

## 18. Edge Cases, Assumptions, and Common Mistakes

| Issue | Why It Goes Wrong | Correct Approach |
| --- | --- | --- |
| Calling a maximal matching maximum | No free–free edge remains, yet a long augmenting path exists | Apply Berge's lemma |
| Alternating path without free endpoints | Flipping may not increase pair count | Verify both endpoints are free |
| Adding new edges while keeping old ones | A vertex gets two pairs | Flip matched/unmatched |
| Leaving L via a matched edge | Breaks alternating orientation rule | Use only unmatched L→R |
| Leaving R via any edge | May leave matching chains | Use only matched R→L |
| Marking visited too late | Overwritten parents / duplicate queue entries | Mark upon discovery |
| Not resetting visited each pass | Misses new augmenting paths after flip | Start a fresh BFS |
| Storing parents without separating sides | Wrong predecessor trace | Use explicit `parentRight`, `viaRight` |
| Updating `matchLeft` and forgetting `matchRight` | Inconsistent bipartite matching | Update both sides together |
| Using modified `matchLeft` as predecessor | Breaks traceback path | Store immutable `viaRight` from BFS |
| Starting from only one L and concluding maximum | Misses other free L with augmenting paths | BFS from all free L or iterate over each L |
| Not checking that target R is free | Stops at an already matched R | Stop only when `matchRight[r]==-1` |
| Thinking every finally reachable R is free | Contradicts stopping at maximum | At optimum, every reachable R must be matched |
| Confusing left-perfect with perfect | Rectangular graph has free R | Check both sides when required |
| Empty L=0 causing confusion | `all-left` is vacuously true | State the contract explicitly |
| Treating duplicate edges as extra match slots | One R matches at most once | Matching is by vertex, not edge multiplicity |
| Same-side edges | Graph is no longer bipartite | Reject or change model |
| Non-bipartite graph with odd cycle | Bipartite layered BFS is insufficient | Use blossom for general graphs |
| Applying Hall's theorem to a non-maximum matching | Z_L need not be a Hall witness | Apply only after maximum |
| Taking vertex cover from BFS on original graph | Covers edges wrongly, not minimum | BFS along alternating orientation |
| Concluding maximum just because `|M|=|L|` when `|L|>|R|` | Violates physical upper bound | Always check size and partitions |
| Claiming storing all augmentations uses O(V+E) memory | Forgets O(KV) log cost | Omit log or account for it |
| Using a cardinality algorithm to optimize cost | Loses weight optimality | Use Hungarian/min-cost flow if needed |

### Duplicate Edges and Empty Inputs

If a graph has multiple copies of the same pair `(L_i,R_j)`, they all express compatibility between the same two vertices; two copies cannot be selected simultaneously because they share endpoints. For unweighted matching, duplicates can be deduplicated for speed, though edge semantics must be preserved if edges have distinct IDs or weights.

When one side is empty or has no edges, maximum matching `size=0`. An empty cover set is valid if the graph has no edges. The Hall certificate can simply be the unmatched set L with `N(L)=∅`.

### Non-Unique Optimal Solutions

Multiple distinct maximum matchings may exist. Changing edge traversal order or free-root order can change which augmenting paths are picked, the `matchLeft` mapping, or the printed minimum vertex cover. Tests should check **cardinality and invariants**, rather than assuming a single unique matching unless tie-breaking is specified.

## 19. Independent Testing and Verifying Optimality

### Matching Invariants

For a result of `size=k`:

1. Every L has `matchLeft[l]=-1` or a valid R.
2. Every R has `matchRight[r]=-1` or a valid L.
3. Both sides are consistent: `matchLeft[l]=r` iff `matchRight[r]=l`.
4. No two L vertices match with the same R.
5. Every matched pair must be a valid edge in the input.
6. The count of matched L equals k and the count of matched R also equals k.
7. `k≤min(nLeft,nRight)`.
8. Each augmenting path has two free endpoints **at the time it is executed**, odd edge count, and alternating U/M edge states.
9. After flipping, `new size = old size + 1`.
10. Upon termination, no augmenting path remains under alternating orientation.

### Checking Kőnig's Theorem

On a bipartite graph, `minVertexCover` must satisfy:

- Every input edge `(l,r)` has `L_l∈C` or `R_r∈C`.
- `|C| = matchingSize`.

If C is valid and has exactly k vertices, while the matching has k pairwise vertex-disjoint edges, this **proves** both the matching and cover are optimal. This is an independent value oracle without needing to trust the number of BFS passes run.

### Brute Force on Small Graphs

For `nLeft≤7, nRight≤7`, we can enumerate ways to assign each L to an unused R or leave it free, and take the highest cardinality:

~~~text
brute(i, usedR, count):
    if i == nLeft:
        best = max(best,count)
        return

    brute(i+1,usedR,count)

    for every neighbor r of left i:
        if r not in usedR:
            mark r used
            brute(i+1,usedR,count+1)
            unmark r
~~~

This brute force grows very quickly with partition sizes, so it is only suitable as a small test oracle, not for production. Because it differs completely from augmenting-path BFS, it catches bugs in predecessor/flip logic.

If parallel duplicate-endpoint edges exist, a deduplicated neighbor set can trim test branches; cardinality results remain unchanged.

### Fixed Test Cases

| Case | Expected Result |
| --- | --- |
| L0–R0, L0–R1, L1–R0 | Maximum=2, length-3 augmenting path after picking L0–R0 |
| L0–R0, L1–R0, L2–R1 | Maximum=2, Z_L={L0,L1}, Z_R={R0} |
| Duplicate edge L0–R0 | Cannot match R0 to two L vertices |
| 3 L, 3 R; L0–R0, L1–R1, L2–R2 | Perfect matching size=3 |
| 3 L, 3 R; L1 isolated | Maximum≤2, not left-perfect |
| 2 L, 3 R; all L can match | Left-perfect, not globally perfect |
| L=0, R=0 | Size=0; `allLeftMatched=true` per API |
| L=2, R=0 | Size=0; Z_L={L0,L1}; `allLeftMatched=false` |
| No edges | Size=0 |
| Same numeric label in L and R | L0 and R0 are two distinct vertices |
| Edge endpoint out of range | `IllegalArgumentException` |
| Negative partition size | `IllegalArgumentException` |
| Non-bipartite graph | Algorithm does not apply directly |
| Permuted input edge order | Cardinality unchanged; matching/path may change |

### Property-Based / Metamorphic Tests

- Permute vertex names within **each side**; cardinality stays unchanged.
- Reverse input edge order; cardinality stays unchanged.
- Duplicate every input edge; cardinality stays unchanged.
- Add an edge; maximum cardinality **cannot decrease**.
- Delete an edge; maximum cardinality **cannot increase**.
- Add an isolated vertex to L or R; maximum cardinality stays unchanged.
- If a graph has a perfect matching and an edge is added, a perfect matching still exists.
- If `leftCount==rightCount` and `size==leftCount`, the matching is perfect.
- If `size<leftCount` at optimum, `Z_L` must be a Hall witness: `|N(Z_L)|<|Z_L|`.
- On the same graph, independent Kuhn/Hopcroft–Karp algorithms must return the same cardinality even if the specific matching differs.

### Randomized Testing with Clear Oracles

Generate `nLeft,nRight` in `[0,7]`, include each L–R pair with random probability, optionally add some duplicate edges. Run the BFS solver, brute force, and verify minimum vertex cover by enumerating all subsets of V on small graphs. All three values must match:

~~~text
maximum matching size
= brute force matching optimum
= brute force min vertex cover size
= size of cover constructed from final alternating BFS
~~~

Additionally verify that every pair in `matchLeft`/`matchRight` is valid, and every augmentation has free endpoints before flipping.

## 20. Practice Exercises

1. State the definitions of matching, maximal matching, and maximum matching. Construct an example with two L and two R vertices that is maximal but not maximum.
2. Given M={(L0,R0)} in the graph L0–R0, L0–R1, L1–R0, draw all matched/unmatched edges and the augmenting path.
3. Perform the flip on the path L1→R0→L0→R1. Explain why |M| increases from 1 to 2, not 3.
4. Prove that an alternating path of 2k+1 edges has k+1 unmatched edges and k matched edges if both endpoints are free.
5. Using Berge's lemma: why is the absence of augmenting paths sufficient to prove maximality, even when free vertices remain?
6. Sketch the symmetric difference graph M△M* of any two matchings. Explain why every component has maximum degree 2.
7. On the Hall graph in section 9, compute the maximum matching, Z_L, Z_R, and the violating set `|N(S)|<|S|`.
8. Prove that C=(L\Z_L)∪Z_R is a vertex cover when Z is constructed properly from a maximum matching.
9. Prove |C|=|M| on the same graph; relate to Kőnig's theorem.
10. Implement Kuhn DFS for bipartite matching and compare its cardinality with per-path BFS on a 1000-vertex graph.
11. Implement BFS queuing only L, with L/R visited flags and `parentRight`/`viaRight`. Verify it never traverses L→R along a matched edge.
12. Modify the code to reject duplicate edges; explain why removing edge duplicates does not change cardinality in unweighted matching.
13. Modify the code not to retain all `Step` entries to reduce memory. Compare O(V+E) vs. O(V+E+KV).
14. Change the edge order of the reroute graph. How can the chosen augmenting paths differ? Does cardinality change?
15. Construct a graph with multiple isolated vertices in L. Check `allLeftMatched=false` and that a Hall witness is found when any L is free.
16. With nLeft=2, nRight=3, find a matching that saturates L while leaving R free. Explain the difference between left-perfect and perfect.
17. Generate 100 small random graphs and cross-check matching sizes against brute force.
18. Enumerate all vertex covers of the 3L–2R graph, find the minimum cover, and compare with the maximum matching.
19. From a bipartite graph, build a unit-capacity flow network to solve matching via Edmonds–Karp; compare the augmenting paths.
20. Explain why a general flow network can have bottleneck>1 while a cardinality matching augmenting path increases by exactly 1.
21. State the difference between Kuhn O(L·E) and Hopcroft–Karp O(E√V) in suitable models/processing orders.
22. Construct a non-bipartite graph containing a triangle. Explain why the L/R code in this lesson cannot solve it directly; look into blossoms.
23. Assign weights/costs to each pair in a graph with two distinct maximum matchings. Show that a maximum matching need not minimize total cost.
24. Design an API returning matched pairs by **person/job names** instead of integer indices, still ensuring each name belongs to exactly one side.
25. Verify the `matchLeft` and `matchRight` invariants after **every flip**, not just at termination.
26. Create a graph with multiple maximum matchings and multiple minimum vertex covers, then explain why tests should not assert one specific edge set.

## 21. Checklist and Conclusion

When solving a matching problem using augmenting paths, check:

- **Is the problem maximum-cardinality matching or minimum-cost assignment?** Do not use an unweighted algorithm when cost optimization is required.
- **Is the graph bipartite?** If not, consider blossom or an appropriate general graph formulation.
- **Is the current matching valid?** No two edges share a vertex; `matchLeft`/`matchRight` are consistent.
- **Is the found path alternating?** Following unmatched L→R and matched R→L rules.
- **Are both endpoints free?** If not, cardinality improvement is not guaranteed.
- **When augmenting, do you flip the entire path?** Do not simply add new edges to the old matching.
- **Did you search from all free L vertices?** Failing from only one L does not imply maximum.
- **Were visited and predecessors reset after each flip?** Alternating edge orientations depend on the new matching.
- **Is the stopping criterion truly "no augmenting path remains"?** Maximal does not mean maximum.
- **Can you build a Hall witness if free L vertices remain?** Z_L from the final BFS satisfies `|N(Z_L)|<|Z_L|`.
- **Did you verify with a minimum vertex cover?** By Kőnig's theorem, |C|=|M| at optimum.
- **Have you tested duplicate edges, isolated vertices, unbalanced sides, empty inputs, and invalid indices?**
- **Have you verified against brute force or an independent algorithm on small graphs?**

**Conclusion:** an **augmenting path** is a path **alternating between matched and unmatched edges** with **two free endpoints**. Flipping edge states along the path increases the matching by **exactly one pair** while preserving validity. **Berge's lemma** guarantees a matching achieves maximum size if and only if **no augmenting path remains**. On bipartite graphs, BFS/DFS over unmatched L→R and matched R→L edges enables iteratively finding and applying improvements. Upon termination, alternating BFS also yields **optimality certificates**: a Hall violation witness if L is not saturated, and a minimum vertex cover whose size equals the maximum matching size by **Kőnig's theorem**. This technique forms the foundation for understanding Kuhn, Hopcroft–Karp, matching via network flow, and more complex assignment problems.
