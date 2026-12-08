# Bipartite Matching via Augmenting Paths

## Learning Objectives

In the **Matching and Assignment** group, the **bipartite matching** problem models pairing two groups of objects, such as **workers – jobs**, **students – thesis topics**, **machines – tasks**, or **applicants – service slots**. Each pair is valid only if an edge indicates that the two objects are compatible.

If each object may receive **at most one** object from the opposite side, we need a **matching**: a set of edges in which no two edges share an endpoint. The **maximum cardinality bipartite matching** problem asks for a matching with the **largest number of edges**.

The decisive mechanism is the **augmenting path**: a path alternating between **unmatched** and **matched** edges, starting and ending at **unmatched vertices**. By **flipping the state of the edges along that path**, we can increase the number of pairs by **1**, reassigning some existing pairs instead of discarding them.

After this lesson, you will be able to:

1. Correctly identify the **L/R sides**, valid edges, matchings, matched/unmatched vertices, and matching size.
2. Distinguish a **maximal matching** (maximal by inclusion) from a **maximum matching** (largest number of pairs).
3. Understand **alternating paths**, **augmenting paths**, and the **edge-flip** operation along an augmenting path.
4. Find augmenting paths using **Kuhn-style DFS**, with `ownerRight[]` and `visitedRight[]` arrays.
5. Explain why **visited must be reset for each search from a new left vertex**, while preserving the improved matching.
6. Prove correctness via **Berge's lemma**: a matching is maximum **if and only if** no augmenting path remains.
7. Analyze Kuhn's complexity **`O(L\cdot E)`** under standard bounds, along with `O(L+R+E)` memory.
8. Apply **Hall's theorem** to recognize when one side can be completely matched, and **König's theorem** to build a **minimum vertex cover** from a maximum matching.
9. Run a standalone **Java 17+** program, checking outputs for an example requiring reassignment and an example lacking neighbors.
10. Recognize when to switch to **Hopcroft–Karp**, **max flow**, **min-cost matching**, or **general graph matching**.

---

## 1. The Problem and the Bipartite Graph Model

### 1.1. What Is a Bipartite Graph?

An undirected graph `G=(V,E)` is called **bipartite** if its vertex set can be partitioned into two disjoint sets:

\[
V=L\cup R,\qquad L\cap R=\varnothing,
\]

and **every edge** connects **a vertex in L with a vertex in R**:

\[
E\subseteq\{\{u,v\}:u\in L,\ v\in R\}.
\]

In matching models, we typically keep the two sets L and R **already designated by the problem**. For example:

- `L=\{L_0,L_1,L_2\}`: three employees.
- `R=\{R_0,R_1,R_2\}`: three jobs.
- Edge `L_i-R_j`: employee i can perform job j.

An edge does not mean "left controls right"; it merely expresses a compatibility condition. A problem may provide adjacency lists from left to right for ease of implementation.

### 1.2. When Is a Graph **Not** Bipartite?

If the input graph contains an **odd cycle**, vertices cannot be partitioned into two sides such that every edge crosses between the two sides. For example, a triangle of three vertices and three edges is **not** a bipartite graph.

Kuhn's algorithm in this lesson requires a **valid bipartition**. It is not a general matching algorithm for arbitrary undirected graphs. For arbitrary graphs, **Edmonds' blossom algorithm** may be needed.

If the problem explicitly states "people – jobs", bipartiteness is built in. If given only an unclassified undirected graph, two-coloring via BFS/DFS can check bipartiteness before running.

### 1.3. What Is a Matching?

A matching `M\subseteq E` is a set of edges such that **no two edges meet at the same vertex**:

\[
\forall v\in V,\quad
\deg_M(v)\le1.
\]

Example:

```text
L0 -- R1    matched
L1 -- R0    matched
L2          unmatched
```

The edge set `\{L_0-R_1,L_1-R_0\}` is a matching of **size 2**.

A vertex is **matched** if it belongs to an edge in M; otherwise it is called **free**, or **unmatched**. A matching with k edges uses exactly **k left vertices and k right vertices**.

### 1.4. Maximum and Maximal Are Not the Same

- **Maximal matching:** you cannot **directly add a new edge** to the current matching while keeping both endpoints unused. It is only maximal by **inclusion**.
- **Maximum matching:** among all matchings, it has the **largest number of edges**. If `M^*` is maximum, every matching M satisfies `|M|\le|M^*|`.

Every maximum matching is maximal, but a maximal matching **can be smaller than** a maximum matching.

Example:

```text
L0 -- R0
 |     
 +---- R1

L1 -- R0
```

If we only pick `L0-R0` and stop when no edge **between two free vertices** can be added, we get a maximal matching of size 1. Yet the matching `\{L0-R1,L1-R0\}` has size **2**, so the initial matching is **not maximum**.

Augmenting paths allow **reassigning L0** to make room for L1, which is why the algorithm outperforms greedily picking free edges alone.

### 1.5. Obvious Upper Bound

If `|L|=L_n` and `|R|=R_n`, each matching edge uses one vertex from each side, so:

\[
|M|\le\min(L_n,R_n).
\]

However, this is only an **upper bound**, not a guarantee: many left vertices may connect only to one shared right vertex, or some vertices may have no edges.

---

## 2. Why Can "Pick the First Unused Object" Fail?

Consider a small graph:

| Left vertex | Possible right partners |
| --- | --- |
| `L_0` | `R_0,R_1` |
| `L_1` | `R_0` |

If we process L0 first and greedily pick R0:

```text
L0 --- R0  [matched]
L0 --- R1  [unmatched]
L1 --- R0  [cannot add directly]
```

L1 has no remaining free right vertex in its adjacency list. Stopping here with 1 pair is **wrong**.

Instead we can revise two pairings:

```text
Before: L0-R0

After:  L0-R1
        L1-R0
```

Result: 2 pairs, optimal because both L and R have two vertices.

This operation is precisely **finding an augmenting path** and **flipping the state of its edges**.

---

## 3. Alternating Paths and Augmenting Paths

### 3.1. Matched and Unmatched Edges

With respect to the current matching M:

- **Matched edge:** an edge belonging to M.
- **Unmatched edge:** an edge existing in the graph but not in M.

An **alternating path** is a path whose matched/unmatched edge statuses **alternate** as you traverse the path.

Example:

```text
L1 -- R0 -- L0 -- R1

L1-R0 : unmatched
R0-L0 : matched
L0-R1 : unmatched
```

The edge sequence here follows the pattern:

```text
unmatched, matched, unmatched
```

### 3.2. Augmenting Path

An **M-augmenting path** is an alternating path with:

1. Start vertex **unmatched**.
2. End vertex **unmatched**.
3. First and last edges both **not in M**.
4. Internal vertices alternating through matched/unmatched edges.

In a bipartite graph, we can look for augmenting paths starting at a **free left vertex** and ending at a **free right vertex**.

In the example above, after matching `L0-R0`, the path:

```text
L1 -> R0 -> L0 -> R1
```

is an augmenting path.

### 3.3. Flipping Edges Along an Augmenting Path

If P is an augmenting path, we form a new matching via **symmetric difference**:

\[
M'=M\triangle E(P),
\]

meaning:

- Edges **not in M** on P become **matched**.
- Edges **currently in M** on P become **unmatched**.
- Edges outside P remain unchanged.

For a path with `2k+1` edges, the number of unmatched edges on P is `k+1`, and matched edges is k. After flipping:

\[
|M'|=|M|+(k+1)-k=|M|+1.
\]

Because every internal vertex of P loses one matched edge and gains one other matched edge, it still has **one** partner. Both free endpoints become matched. Hence `M'` remains a valid matching, larger by **1** pair.

### 3.4. The "Path" Need Not Be Shortest

Kuhn DFS only needs to find **any augmenting path**. It is not required to find the fewest-edge path, minimum-length path, or lowest-"cost" path.

The choice of path affects traversal count, intermediate matching states, and final pairings. **Berge's lemma** guarantees every augmenting path increases cardinality by 1.

### 3.5. Not Every Walk Through Matched Edges Is an Augmenting Path

An alternating path starting or ending at a matched vertex does not necessarily increase the pair count when flipped. The condition that **both endpoints are free** is essential.

Similarly, an alternating cycle has equal numbers of matched and unmatched edges; flipping a cycle can change pairings but **does not increase** matching size.

---

## 4. Understanding DFS from a Free Left Vertex

We maintain an array:

\[
ownerRight[r]=
\begin{cases}
u,&\text{if }R_r\text{ is currently matched with }L_u,\\
-1,&\text{if }R_r\text{ is unmatched.}
\end{cases}
\]

For each unmatched left vertex u, DFS tries right vertices v having an edge `L_u-R_v`.

### 4.1. If Rv Is Free

If `ownerRight[v]=-1`, we can match immediately:

```text
ownerRight[v] = u
return true
```

A 1-edge augmenting path L_u→R_v has been found.

### 4.2. If Rv Already Has a Partner

Suppose `ownerRight[v]=x`. We must not immediately set `ownerRight[v]=u` and abandon x. We must try to **move x to another right vertex** via recursion:

```text
if dfs(x) succeeds:
    ownerRight[v] = u
    return true
```

If x can be matched elsewhere, L_u can "take" v **without losing the old pair**. This is traversing an alternating path and flipping edges on recursive return.

### 4.3. If No Reassignment Is Found

If Rv is matched to x and `DFS(x)` cannot find an alternative slot, try the next right vertex in u's adjacency list.

If all choices fail, `DFS(u)` returns false. Then no augmenting path exists **along the DFS-explored structure** from left vertex u under the current matching.

### 4.4. The Visited Array Belongs to **One Augmenting Search**

A right vertex may be encountered multiple times during recursion within **the same** search pass. To avoid cycling or useless re-exploration, we mark `visitedRight[v]` once v is tried in that pass.

However, when moving to a new root left vertex, you must **clear visited or use a new round token**. A right vertex that yielded no augmenting path in an earlier pass may still be part of an augmenting path **in a later pass** after the matching changes.

**Do not keep `visitedRight=true` permanently** across all searches. This is a very common bug that causes the algorithm to return too small a matching.

### 4.5. Simple Kuhn Pseudocode

```text
maximumBipartiteMatching(L, R, adjacency):
    ownerRight[0..R-1] = -1
    matched = 0

    for u = 0..L-1:
        visitedRight[0..R-1] = false

        if tryAugment(u, visitedRight, ownerRight):
            matched++

    return matched, ownerRight

tryAugment(u, visitedRight, ownerRight):
    for each right v in adjacency[u]:
        if visitedRight[v]:
            continue

        visitedRight[v] = true

        if ownerRight[v] == -1
           or tryAugment(ownerRight[v],
                         visitedRight, ownerRight):
            ownerRight[v] = u
            return true

    return false
```

The `tryAugment` function performs both augmenting-path search and reassignment. Before each pass u, previously processed left vertices **have already been tried**, while the current matching is preserved.

---

## 5. Step-by-Step Trace on an Example Requiring Reassignment

Consider a bipartite graph with 6 left vertices `L0..L5` and 5 right vertices `R0..R4`:

| Left vertex | Adjacent right vertices |
| --- | --- |
| `L0` | `R0,R1` |
| `L1` | `R0` |
| `L2` | `R1,R2` |
| `L3` | `R2,R3` |
| `L4` | `R3,R4` |
| `L5` | `R4` |

This is the main dataset in the Java program of section 11.

### 5.1. Processing L0

Initially all right vertices are free. `DFS(L0)` tries R0 first:

```text
Matching: { L0-R0 }
ownerRight = [0, -1, -1, -1, -1]
size = 1
```

### 5.2. Processing L1: A 3-Edge Augmenting Path

L1 is adjacent only to R0, which is held by L0. `DFS(L1)` tries to reassign L0:

```text
L1 -> R0  (unmatched)
R0 -> L0  (currently matched)
L0 -> R1  (unmatched, R1 is free)
```

This is an augmenting path. Flipping states yields:

```text
Before: L0-R0
After:  L1-R0, L0-R1
```

Array:

```text
ownerRight = [1, 0, -1, -1, -1]
size = 2
```

**Core point:** even though R0 already had an owner, searching for an augmenting path allows **switching R0's owner** while preserving the previously matched count, then adding L1.

### 5.3. Processing L2

L2 is adjacent to R1 and R2:

- R1 is held by L0, so DFS can try reassigning L0.
- However, L0's options (R0, R1) do not lead to a free right vertex in this pass.
- Back at L2, try free R2.

Result:

```text
ownerRight = [1, 0, 2, -1, -1]
size = 3
```

### 5.4. Processing L3

L3 is adjacent to R2, R3. R2 is held by L2; trying to reassign L2 does not open a suitable free slot in this pass. L3 then takes free R3:

```text
ownerRight = [1, 0, 2, 3, -1]
size = 4
```

### 5.5. Processing L4

L4 is adjacent to R3, R4. R3 is held by L3, reassignment fails, so L4 takes free R4:

```text
ownerRight = [1, 0, 2, 3, 4]
size = 5
```

### 5.6. Processing L5

L5 is adjacent only to R4, held by L4. DFS tries shifting L4, then L3, L2, L0, and L1 if needed through chains of matched/unmatched edges. All 5 right vertices are occupied and **there is no free right vertex** to end an augmenting path.

L5's pass fails; matching size remains 5.

### 5.7. Final Matching

Following the adjacency order in the table:

```text
L0 - R1
L1 - R0
L2 - R2
L3 - R3
L4 - R4
L5   unmatched
```

`ownerRight[]`:

```text
[1, 0, 2, 3, 4]
```

Corresponding left-side view:

```text
leftToRight = [1, 0, 2, 3, 4, -1]
```

The matching has exactly 5 edges. Because there are only **5 right vertices**, no matching can have more than 5 pairs. Thus this is a maximum matching:

\[
\boxed{|M^*|=5}.
\]

### 5.8. Is the Final Result Unique?

Not necessarily. If multiple edges can swap along alternating cycles, different maximum matchings may exist. A DFS implementation can yield different final pairings depending on:

- The order in which left vertices are examined.
- The order of neighbors in adjacency lists.
- Tie-breaking rules when multiple augmenting paths are viable.

What must be correct is the **maximum pair count** and validity of all pairs, not necessarily matching one sample pair list identically if input order is unspecified.

---

## 6. Proof of Why an Augmenting Path Increases Pairs by One

Given matching M and an augmenting path P:

```text
free L -- unmatched -- R
       -- matched ---- L
       -- unmatched -- R
       -- matched ---- L
       -- unmatched -- free R
```

An augmenting path always has an **odd number of edges** `2k+1`:

- Edges at positions 1,3,5,... are **unmatched**, `k+1` edges in total.
- Edges at positions 2,4,6,... are **matched**, k edges in total.

Flipping edges on P:

- Removes k old matched edges.
- Adds k+1 formerly unmatched edges.
- Keeps all other matching edges unchanged.

New edge count:

\[
|M'|=|M|-k+(k+1)=|M|+1.
\]

Validity is preserved:

- The two free vertices at the ends had no matched edge beforehand; after flipping, each receives 1 matched edge.
- Every internal vertex on the path previously had 1 matched edge on P; after flipping, that edge is removed and another edge of P becomes matched.
- Vertices outside P are unchanged.

Therefore **every augmenting path creates a matching larger by exactly 1**, rather than merely "finding a path connecting the two sides".

---

## 7. Berge's Lemma: No Augmenting Path ⇔ Maximum Matching

### 7.1. Statement

**Berge's lemma** applies to matchings in general undirected graphs:

\[
\boxed{
M\text{ is a maximum matching}
\iff
\text{no augmenting path exists with respect to }M.
}
\]

This theorem is the foundation of augmenting-path algorithms.

### 7.2. Easy Direction: Augmenting Path Exists ⇒ Not Maximum

If an augmenting path P exists, flipping edges on P yields `M'` with:

\[
|M'|=|M|+1.
\]

So M **cannot** have maximum size.

### 7.3. Hard Direction: If M Is Not Maximum, an Augmenting Path Must Exist

Suppose there exists a matching `M^*` with more edges than M:

\[
|M^*|>|M|.
\]

Consider the **symmetric difference** `M\triangle M^*`: keep only edges belonging to exactly one of the two matchings.

Because each vertex has degree ≤1 in each matching, in the symmetric-difference graph every vertex has degree ≤2. Its connected components consist only of:

- Paths alternating between edges of M and `M^*`.
- Alternating even cycles.
- Isolated vertices/single edges as special cases.

On an alternating cycle, the numbers of edges from the two matchings are **equal**. On an arbitrary alternating path, the counts can be equal or differ by exactly 1.

Since `|M^*|>|M|`, there must be **at least one path component** containing more edges of `M^*` than of M. That path begins and ends with an edge of `M^*`, with both endpoints **free with respect to M**. It is itself an **M-augmenting path**.

Contradiction to the assumption "no augmenting path exists". Thus if no augmenting path exists, M is maximum.

### 7.4. Practical Implication

An algorithm can start from an empty matching, then:

```text
while an augmenting path exists:
    flip edges along that path
```

When no augmenting path can be found **from any eligible free vertex**, the final matching is maximum.

Kuhn's algorithm uses the bipartite structure to find augmenting paths efficiently via DFS.

---

## 8. Why Does Kuhn Try Each Left Vertex Only Once?

Kuhn processes left vertices in order. When starting on `L_u`, the preceding left vertices already have a **maximum-cardinality matching in the subgraph restricted to the left vertices processed so far**. This statement can be proved by induction.

### 8.1. Base Case

Before examining any left vertex, the empty matching is optimal on a graph with no left vertices.

### 8.2. Inductive Step

When adding a new left vertex u to the processed set:

- The maximum matching of the expanded graph can increase by **at most 1**, because adding one new left vertex can participate in at most one new pair.
- If `DFS(u)` finds an augmenting path, the matching increases by 1 and achieves the new maximum.
- If `DFS(u)` fails to find an augmenting path, no augmenting path can start from u. Previously processed left vertices cannot have an augmenting path either, because the prior matching was already maximum on the old set.

Since the new vertex u is free, it cannot be an **internal vertex** of an alternating path starting from an old free left vertex: to be an internal left vertex, it would have to be reached via a matched edge, yet u is unmatched. Thus adding u creates no new augmenting paths from old free left vertices. When no augmenting path exists, the matching stays unchanged and remains maximum by Berge.

### 8.3. After Processing All Left Vertices

Every left vertex has been included, so the matching has maximum size over the entire bipartite graph.

**Note:** this argument relies on `DFS(u)` actually finding an augmenting path whenever one exists. If visited is mishandled, only the first neighbor is tried, or reassignment is disallowed, that assumption no longer holds.

### 8.4. No Need to Clear the Old Matching Before Each Pass

Each DFS pass starts from the matching built in prior passes and **may replace some pairs**, yet does not decrease the existing total count when successful. Only the visited array (or round stamp) is reset; **`ownerRight[]` must be preserved**.

---

## 9. Data Structure Design in Java

### 9.1. Left-to-Right Adjacency List

We use:

```java
List<List<Integer>> adjacency;
```

`adjacency.get(u)` is the list of right vertices v having an edge `L_u-R_v`. No separate reverse list is needed because during augmenting-path search, the matched edge from Rv back to Lu is obtained via `ownerRight[v]`.

### 9.2. The `ownerRight` Array

```java
int[] ownerRight = new int[rightCount];
Arrays.fill(ownerRight, -1);
```

If `ownerRight[v]=u`, then v is currently matched with u.

When DFS finds a reassignment path, we reassign `ownerRight[v]=u` during recursive **unwinding**, so the entire chain of new pairs is updated consistently.

### 9.3. Timestamped Visited Array

The straightforward way is:

```java
boolean[] visitedRight = new boolean[rightCount];
```

and creating a new array for each root left vertex. However, if R is very large, refilling the entire array can be costly even on sparse graphs.

The sample Java code uses a **timestamp/stamp**:

```java
int[] seenStamp = new int[rightCount];

for (int left = 0; left < leftCount; left++) {
    int token = left + 1;

    if (augment(left, token, seenStamp, ownerRight)) {
        matched++;
    }
}
```

A right vertex v has been visited in the current pass when:

```java
seenStamp[v] == token
```

Because each pass uses a distinct token, `seenStamp[]` never needs to be cleared between passes. Since `leftCount` is a valid Java `int` array length, `left+1` fits within `int` range for every iterated index.

### 9.4. Stopping at a Free Right Vertex

The core check:

```java
if (ownerRight[right] == -1
        || augment(ownerRight[right], token,
                   seenStamp, ownerRight)) {
    ownerRight[right] = left;
    return true;
}
```

If `right` is free, assign immediately. If `right` is occupied, DFS checks whether the current holder of `right` can be moved. Java's short-circuit `||` guarantees **recursion occurs only when `right` is occupied**.

### 9.5. Reconstructing the Left Side at the End

Once the final `ownerRight[]` is computed, build `leftToRight[]`:

```java
int[] partnerLeft = new int[leftCount];
Arrays.fill(partnerLeft, -1);

for (int right = 0; right < rightCount; right++) {
    int left = ownerRight[right];

    if (left != -1) {
        partnerLeft[left] = right;
    }
}
```

Building this at the **end** avoids half-updated two-sided array inconsistencies while DFS swaps chains of pairs. Each left has at most one partner by the DFS matching invariant.

---

## 10. Hall's Theorem: When Can All of the Left Side Be Matched?

### 10.1. Statement

A bipartite graph `G=(L\cup R,E)` has a matching that **covers all of L** (every left vertex gets a distinct partner) **if and only if**:

\[
\boxed{
\forall S\subseteq L,\quad
|N(S)|\ge|S|.
}
\]

Here `N(S)` is the **set of all right vertices adjacent to at least one vertex in S**.

This is **Hall's marriage theorem**.

### 10.2. Why Is the Condition Necessary?

If `|S|=4` yet the four left vertices in S have only **three** distinct right neighbors, you cannot match all four left vertices with four distinct right vertices. At least one left vertex must remain unmatched.

Hall's condition requires every subset S to have enough neighbors to pair each vertex with its own right vertex.

### 10.3. Hall Violation Example

Three left vertices:

```text
L0 -> R0
L1 -> R0
L2 -> R1, R2
```

Consider `S=\{L0,L1\}`. Both are adjacent only to R0:

\[
|S|=2,\quad |N(S)|=1.
\]

Hall's condition fails. All three left vertices cannot be matched. The maximum matching has **2** pairs, for example:

```text
L0 - R0
L2 - R1
L1   unmatched
```

### 10.4. Hall Does Not Require |L|=|R|

Hall's condition suffices to **match all of the left side**. If `|L|<|R|`, all of L can be matched while leaving right vertices unmatched. For a **perfect matching covering both sides**, we need `|L|=|R|` and the corresponding Hall condition.

In the main example `|L|=6,|R|=5`, from the bound `|M|\le5` alone we know L cannot be fully matched; Hall is also violated by `S=L` since `|N(S)|=5<6`.

### 10.5. Hall and Kuhn Complement Each Other

Hall provides the **existence condition** for matching all of L. Kuhn **constructs the matching** and determines its actual cardinality.

We do not need to enumerate all `2^{|L|}` subsets `S\subseteq L` to run Kuhn; augmenting-path algorithms exploit graph structure to find solutions efficiently.

---

## 11. Complete Java 17+ Program

The program uses Kuhn DFS with round stamps, then extends it with a **minimum vertex cover** certificate via König's theorem (explained in section 12). This checks not only the matching count, but also a dual object of the same size.

Save as **`BipartiteAugmentingPathDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class BipartiteAugmentingPathDemo {

    public record Matching(
            int size,
            List<Integer> leftToRight,
            List<Integer> rightToLeft,
            List<Integer> leftCover,
            List<Integer> rightCover) {
    }

    public static final class BipartiteGraph {
        private final int leftCount;
        private final int rightCount;
        private final List<List<Integer>> adj;

        public BipartiteGraph(int leftCount, int rightCount) {
            if (leftCount < 0 || rightCount < 0) {
                throw new IllegalArgumentException(
                        "negative side size");
            }

            this.leftCount = leftCount;
            this.rightCount = rightCount;
            this.adj = new ArrayList<>(leftCount);

            for (int u = 0; u < leftCount; u++) {
                adj.add(new ArrayList<>());
            }
        }

        public void addEdge(int left, int right) {
            if (left < 0 || left >= leftCount
                    || right < 0 || right >= rightCount) {
                throw new IllegalArgumentException(
                        "invalid bipartite edge");
            }

            adj.get(left).add(right);
        }

        private boolean augment(
                int left,
                int token,
                int[] seenStamp,
                int[] ownerRight) {

            for (int right : adj.get(left)) {
                if (seenStamp[right] == token) {
                    continue;
                }

                seenStamp[right] = token;

                int previousLeft = ownerRight[right];

                if (previousLeft == -1
                        || augment(previousLeft, token,
                                   seenStamp, ownerRight)) {
                    ownerRight[right] = left;
                    return true;
                }
            }

            return false;
        }

        public Matching maximumMatching() {
            int[] ownerRight = new int[rightCount];
            Arrays.fill(ownerRight, -1);

            // Timestamp avoids clearing R visited flags
            // at the start of every new left-root search.
            int[] seenStamp = new int[rightCount];

            int matched = 0;

            for (int left = 0; left < leftCount; left++) {
                int token = left + 1;

                if (augment(
                        left, token, seenStamp, ownerRight)) {
                    matched++;
                }
            }

            int[] partnerLeft = new int[leftCount];
            Arrays.fill(partnerLeft, -1);

            for (int right = 0; right < rightCount; right++) {
                if (ownerRight[right] != -1) {
                    partnerLeft[ownerRight[right]] = right;
                }
            }

            // Alternating reachability from all unmatched
            // left vertices; used for Konig's min cover.
            boolean[] reachableLeft = new boolean[leftCount];
            boolean[] reachableRight =
                    new boolean[rightCount];

            ArrayDeque<Integer> queue = new ArrayDeque<>();

            for (int left = 0; left < leftCount; left++) {
                if (partnerLeft[left] == -1) {
                    reachableLeft[left] = true;
                    queue.addLast(left);
                }
            }

            while (!queue.isEmpty()) {
                int left = queue.removeFirst();

                for (int right : adj.get(left)) {
                    // Traverse unmatched edges left -> right.
                    if (partnerLeft[left] == right
                            || reachableRight[right]) {
                        continue;
                    }

                    reachableRight[right] = true;

                    // Traverse matched edges right -> left.
                    int owner = ownerRight[right];

                    if (owner != -1 && !reachableLeft[owner]) {
                        reachableLeft[owner] = true;
                        queue.addLast(owner);
                    }
                }
            }

            List<Integer> leftCover = new ArrayList<>();
            List<Integer> rightCover = new ArrayList<>();

            for (int left = 0; left < leftCount; left++) {
                if (!reachableLeft[left]) {
                    leftCover.add(left);
                }
            }

            for (int right = 0; right < rightCount; right++) {
                if (reachableRight[right]) {
                    rightCover.add(right);
                }
            }

            List<Integer> leftPartners =
                    new ArrayList<>(leftCount);
            List<Integer> rightPartners =
                    new ArrayList<>(rightCount);

            for (int left = 0; left < leftCount; left++) {
                leftPartners.add(partnerLeft[left]);
            }

            for (int right = 0; right < rightCount; right++) {
                rightPartners.add(ownerRight[right]);
            }

            return new Matching(
                    matched,
                    List.copyOf(leftPartners),
                    List.copyOf(rightPartners),
                    List.copyOf(leftCover),
                    List.copyOf(rightCover));
        }
    }

    private static String showPairs(Matching matching) {
        List<String> pairs = new ArrayList<>();

        for (int left = 0;
                left < matching.leftToRight().size();
                left++) {

            int right = matching.leftToRight().get(left);

            if (right != -1) {
                pairs.add("L" + left + "-R" + right);
            }
        }

        return pairs.toString();
    }

    public static void main(String[] args) {
        BipartiteGraph graph = new BipartiteGraph(6, 5);

        graph.addEdge(0, 0);
        graph.addEdge(0, 1);
        graph.addEdge(1, 0);
        graph.addEdge(2, 1);
        graph.addEdge(2, 2);
        graph.addEdge(3, 2);
        graph.addEdge(3, 3);
        graph.addEdge(4, 3);
        graph.addEdge(4, 4);
        graph.addEdge(5, 4);

        Matching result = graph.maximumMatching();

        System.out.println(
                "Maximum matching size: " + result.size());
        System.out.println(
                "Left partners: " + result.leftToRight());
        System.out.println(
                "Right partners: " + result.rightToLeft());
        System.out.println(
                "Matched pairs: " + showPairs(result));
        System.out.println(
                "Minimum cover L: " + result.leftCover());
        System.out.println(
                "Minimum cover R: " + result.rightCover());
        System.out.println(
                "Matching equals cover size: "
                        + (result.size()
                        == result.leftCover().size()
                        + result.rightCover().size()));

        BipartiteGraph hall = new BipartiteGraph(3, 3);
        hall.addEdge(0, 0);
        hall.addEdge(1, 0);
        hall.addEdge(2, 1);
        hall.addEdge(2, 2);

        Matching hallResult = hall.maximumMatching();
        System.out.println(
                "Hall example matching: " + hallResult.size());
        System.out.println(
                "Hall example cover L: "
                        + hallResult.leftCover());
        System.out.println(
                "Hall example cover R: "
                        + hallResult.rightCover());

        BipartiteGraph duplicate = new BipartiteGraph(1, 1);
        duplicate.addEdge(0, 0);
        duplicate.addEdge(0, 0);
        System.out.println(
                "Duplicate-edge matching: "
                        + duplicate.maximumMatching().size());

        BipartiteGraph empty = new BipartiteGraph(0, 0);
        System.out.println(
                "Empty graph matching: "
                        + empty.maximumMatching().size());

        boolean invalidRejected = false;
        try {
            new BipartiteGraph(2, 1).addEdge(1, 2);
        } catch (IllegalArgumentException ex) {
            invalidRejected = true;
        }

        System.out.println(
                "Invalid neighbor rejected: "
                        + invalidRejected);
    }
}
```

Compile and run on **JDK 17 or later**:

```bash
javac BipartiteAugmentingPathDemo.java
java BipartiteAugmentingPathDemo
```

**Exact standard output:**

```text
Maximum matching size: 5
Left partners: [1, 0, 2, 3, 4, -1]
Right partners: [1, 0, 2, 3, 4]
Matched pairs: [L0-R1, L1-R0, L2-R2, L3-R3, L4-R4]
Minimum cover L: []
Minimum cover R: [0, 1, 2, 3, 4]
Matching equals cover size: true
Hall example matching: 2
Hall example cover L: [2]
Hall example cover R: [0]
Duplicate-edge matching: 1
Empty graph matching: 0
Invalid neighbor rejected: true
```

### 11.1. Why Is the Output Correct?

In the main graph, there are at most 5 pairs because there are only 5 right vertices. The program finds 5 valid pairs, so the result is certainly optimal.

The array:

```text
Left partners: [1, 0, 2, 3, 4, -1]
```

means:

- L0 matches R1.
- L1 matches R0.
- L2 matches R2.
- L3 matches R3.
- L4 matches R4.
- L5 is unmatched.

The right-side array:

```text
Right partners: [1, 0, 2, 3, 4]
```

matches the left-side array consistently, with no vertex receiving two partners.

The Hall example matches only 2 because L0 and L1 both depend on R0. A graph with parallel edges still matches only 1 pair when each side has one vertex. An empty graph gives matching size 0. An out-of-range right vertex input is rejected.

### 11.2. Why Use a Stamp Instead of Resetting `boolean[]`?

Each time a new root left vertex is tried, a separate visited state is required. Marking:

```java
seenStamp[right] = token;
```

and checking:

```java
seenStamp[right] == token
```

tells whether a right vertex appeared in the current pass without calling `Arrays.fill` each time. When the right array is very large and the graph is sparse, this avoids resetting an array of size R on every pass.

### 11.3. Why Not Maintain Both Partner Arrays Inside DFS?

During recursion, a right vertex may change owners before the outermost call returns. To reduce the risk of inconsistent updates, the algorithm updates only `ownerRight[]` inside DFS, and builds `leftToRight[]` after all augmentation passes finish.

This is a simple, easy-to-test design. An alternative version can update both arrays immediately when flipping paths if replaced pairs are managed carefully.

### 11.4. Why `List.copyOf`?

`Matching` uses `List<Integer>` instead of returning internal arrays; lists are returned via `List.copyOf` so callers cannot mutate results after the algorithm finishes. Integer `-1` serves as the sentinel for unmatched vertices.

A larger API can attach entity names, job IDs, and explanatory metadata, while the core algorithm only needs 0-based indices of both sides.

### 11.5. Stack Overflow Risk

`augment` uses recursion; on very large networks producing long reassignment chains, call depth can grow large and cause `StackOverflowError` in Java.

The sample chooses recursion for direct correspondence with the augmenting-path proof. If n is in the hundreds of thousands and the graph forms long chains, consider an **iterative augmenting-path search with an explicit stack** or another appropriate algorithm, rather than blindly increasing JVM stack size without assessing risk.

---

## 12. König's Theorem: From Maximum Matching to Minimum Vertex Cover

A **vertex cover** is a set of vertices C such that **every edge** of the graph has at least one endpoint in C.

This is not a matching: a matching selects vertex-disjoint edges, whereas a vertex cover selects vertices to **cover every edge**.

### 12.1. Lower Bound on Vertex Cover

If a matching has k edges, those edges share no endpoints. To cover all k edges, any vertex cover must pick **at least one vertex from each edge**, so it needs at least k vertices:

\[
\min|C|\ge |M|.
\]

### 12.2. König's Statement

For **bipartite graphs**:

\[
\boxed{
\text{maximum matching cardinality}
=
\text{minimum vertex cover cardinality}.
}
\]

This **does not hold in general for arbitrary undirected graphs**. Bipartiteness is an essential condition.

### 12.3. Building a Min Cover via Alternating Paths

After finding a **maximum matching M**:

1. Start from **all currently unmatched left vertices**.
2. Follow **unmatched edges from left to right**.
3. From a matched right vertex, follow its **matched edge back to its owning left vertex**.
4. Traverse until no new vertices can be reached.

Let:

- `Z_L`: left vertices reachable along these alternating paths.
- `Z_R`: right vertices reachable.

Then the set:

\[
\boxed{
C=(L\setminus Z_L)\cup Z_R
}
\]

is a **minimum vertex cover**.

### 12.4. Why Does C Cover Every Edge?

Consider an edge u–v with u∈L and v∈R.

If u is **not** in `Z_L`, then u belongs to `L\setminus Z_L`, so the edge is covered.

If u is in `Z_L` and edge u–v is **unmatched**, the left-to-right traversal rule forces v into `Z_R`, so the edge is covered.

If u is in `Z_L` and edge u–v is **matched**, then except for free starting vertices (which have no matched edges), u can only be reached from v along that matched edge; hence v is also in `Z_R`. The edge is covered.

Thus every edge has an endpoint in C.

### 12.5. Why Does C Have Size Equal to the Matching?

In a maximum matching, no augmenting path exists from a free left to a free right. Therefore **every right vertex in `Z_R` is matched**.

Each matched edge contributes exactly one vertex to C:

- If both matched endpoints are reachable, then right is in `Z_R` and left is in `Z_L`: right is chosen.
- If neither matched endpoint is reachable, then left is in `L\setminus Z_L` and right is not in `Z_R`: left is chosen.

By the traversal rules, a matched edge cannot have only one reachable endpoint: matched edges are traversed backward from R to L, and the matched right of a reachable left is also in the reachable set. Thus there is a bijection between matched edges and chosen cover vertices, implying:

\[
|C|=|M|.
\]

Combined with the lower bound `\min|C|\ge|M|`, C is minimum and M is maximum.

### 12.6. Min Cover in the Main Example

The main graph has **6 left** and **5 right** vertices, maximum matching of 5 pairs, leaving L5 unmatched.

From L5 we reach R4 (matched L4), then from L4 to R3 (matched L3), continuing via R2→L2, R1→L0, R0→L1. Result:

\[
Z_L=\{L0,L1,L2,L3,L4,L5\},
\]

\[
Z_R=\{R0,R1,R2,R3,R4\}.
\]

Cover set:

\[
C=(L\setminus Z_L)\cup Z_R
=\varnothing\cup R=R.
\]

The min cover has 5 right vertices — matching the maximum matching size 5.

### 12.7. Min Cover in the Hall Example

With:

```text
L0 -> R0
L1 -> R0
L2 -> R1, R2
```

The sample matching is L0–R0, L2–R1; L1 is free.

Alternating traversal from L1 goes to R0 and via the matched edge to L0:

```text
Z_L = {L0,L1}
Z_R = {R0}
```

Therefore:

\[
C=(L\setminus Z_L)\cup Z_R
=\{L2,R0\}.
\]

This cover has **2 vertices**, covers every edge, and matches the maximum matching size 2. That explains these two lines:

```text
Hall example cover L: [2]
Hall example cover R: [0]
```

in the Java stdout.

### 12.8. Note the "After Maximum" Condition

The formula using Z to extract a min vertex cover must be applied to a **maximum matching**. If the matching is not yet maximum, an augmenting path from a free left to a free right may exist; the set Z and size equality with the matching may fail to yield an optimality certificate.

---

## 13. Complexity of Kuhn's DFS

Notation:

- `L=|L|` number of left vertices.
- `R=|R|` number of right vertices.
- `E=|E|` number of edges between the two sides.

### 13.1. Cost of One Augmenting DFS

Within **a single root pass**, each right vertex is marked visited at most once. When trying an occupied right vertex, DFS moves to that right's left owner. Since each right has at most one owner and each right is examined once, the total vertices/edges visited is bounded by scanning the adjacency lists of reachable left vertices.

A standard bound:

\[
O(E)
\]

for one augmenting-path search when E>0 and the code inspects only left vertices reachable via matched edges. If the graph is empty, checking a left vertex with no neighbors still takes O(1).

### 13.2. Total Over All Left Vertices

The algorithm attempts at most L passes, each scanning O(E+1), so:

\[
\boxed{
T_{\mathrm{Kuhn}}=O(L(E+1)+R)
}
\]

including array initialization, and commonly written concisely as:

\[
\boxed{O(LE)}
\]

for graphs with edges when search cost dominates.

A tighter symmetric bound when choosing which side runs DFS is `O(\min(L,R)\cdot E)` **if** the algorithm is implemented to iterate over the smaller side and organize adjacency lists accordingly.

### 13.3. If Resetting Visited via `Arrays.fill`

If each root search allocates a `boolean[R]` or refills R entries, an extra O(LR) reset cost arises even on sparse graphs.

The Java code uses **`seenStamp`** so the R array is initialized once, and each pass uses a different token, avoiding O(LR) overhead when R is large and edges are sparse.

### 13.4. Memory

- Adjacency list: `O(L+E)` (creating L lists and storing E right indices).
- `ownerRight`, `seenStamp`, `reachableRight` arrays: `O(R)`.
- `partnerLeft`, `reachableLeft`, `queue`: `O(L)`.
- Matching and vertex cover results: `O(L+R)`.
- Recursive DFS depth up to `O(\min(L,R))` in the worst case.

Thus total memory:

\[
\boxed{O(L+R+E)}.
\]

### 13.5. When Is Kuhn Fast Enough?

Kuhn is relatively easy to write and fits:

- Moderate L and R (a few hundred to a few thousand depending on E).
- Sparse graphs.
- Problems needing **maximum-cardinality matching** without weights/costs.
- Quickly needing an implementation that is easy to prove and debug.

If L and R are large and E is dense, `O(LE)` can be too slow.

### 13.6. Hopcroft–Karp

**Hopcroft–Karp** also relies on augmenting paths, but uses **layered BFS** and DFS to find **multiple shortest augmenting paths per phase**, reducing the number of phases. Famous bound:

\[
\boxed{O(E\sqrt{L+R})}
\]

for maximum-cardinality matching on bipartite graphs.

It is more complex than Kuhn, but typically preferable for large graphs. Do not confuse Hopcroft–Karp with a version of Kuhn that merely swaps DFS for plain BFS; the distinguishing feature is **multiple shortest augmenting paths in the same phase**.

---

## 14. Bipartite Matching and the Max Flow Problem

Bipartite matching can be reduced to a flow network:

1. Create source s and sink t.
2. For each left u, add edge `s→u` with capacity 1.
3. For each compatible edge u–v, add directed edge `u→v` with capacity 1.
4. For each right v, add edge `v→t` with capacity 1.

Every path s→u→v→t sends at most 1 unit. Because s→u and v→t edges all have capacity 1, no left or right vertex is matched more than once.

### 14.1. Equivalence

A matching M with k edges produces an integer flow of value k by sending 1 along each corresponding s→u→v→t path.

Conversely, with integer capacities and an integer max flow, the u→v edges carrying flow 1 define a valid matching, since no left/right has more than one unit passing through it. Therefore:

\[
\boxed{
\text{maximum bipartite matching size}
=
\text{maximum flow value in the reduced network}.
}
\]

### 14.2. Kuhn Augmenting Paths Are Residual Paths

In the residual network of the reduction:

- An **unmatched** edge u→v has residual capacity 1.
- A matched edge u→v has a **backward** residual edge **v→u** of capacity 1, allowing that choice to be undone.
- An augmenting path s→free left→...→free right→t is a residual path from s to t.

Thus flipping matched/unmatched states in Kuhn corresponds to **augmenting 1 unit along a residual path**.

### 14.3. When to Use Max Flow Instead of Kuhn?

If each person can perform **multiple tasks**, or each task needs multiple people, capacities can exceed 1. Then the problem can be **b-matching** or **max flow** with source/sink capacities greater than 1.

If pairs carry **costs/profits** and total cost must be optimized alongside pair count, **min-cost max-flow**, the Hungarian algorithm, or weighted bipartite matching may be needed depending on the model.

Kuhn only finds the **largest number of pairs**; it does not automatically ensure minimum cost per pair or maximum total score.

---

## 15. Edge Cases to Handle

### 15.1. Empty Partition

If L=0 or R=0, no valid pairs exist. Maximum matching = 0. In the Java sample, `new BipartiteGraph(0,0)` returns `Matching.size()=0` and both cover sets empty.

If L>0, R=0, all left vertices are unmatched and max matching is still 0; the program validly creates L empty adjacency lists.

### 15.2. Isolated Vertices

A left vertex with no right neighbors will never be matched. A right vertex with no left neighbors may be absent from every `adj[u]`; it does not affect augmenting-path search.

Do not "invent edges" to match isolated vertices in order to reach `min(L,R)`.

### 15.3. Two Left Vertices Sharing Only One Right Vertex

For instance L0→R0 and L1→R0 cannot both be matched simultaneously. Searching for an augmenting path from the second left vertex fails if the first left vertex has nowhere else to move. This is the neighbor-shortage case in Hall's theorem.

### 15.4. Duplicate Parallel Edges

If the input accidentally lists `L0-R0` twice, the maximum number of pairs **does not increase**, because a matching is a set of object pairs and each vertex can still be matched at most once. DFS marks tried right vertices, so the Java code handles duplicate adjacency entries properly.

A preprocessing step to deduplicate adjacency lists can save time, though it is not required for correctness.

### 15.5. Changing Input Order

The same graph with neighbors listed in a different order can yield a different final matching. If the problem only asks for **maximum cardinality** or any matching achieving that cardinality, any valid result is accepted.

If the problem asks for the **lexicographically smallest matching** or prioritizes specific jobs, extra tie-breaking rules and possibly a different algorithm are required.

### 15.6. 0-Based vs. 1-Based Indexing

If a problem numbers vertices `1..L` and `1..R`, convert to 0-based when indexing arrays. Do not confuse left vertex ID 3 with right vertex ID 3 as if they were **the same vertex**; the two sides have separate namespaces.

### 15.7. Unpartitioned Input

If an undirected graph is input with shared IDs `0..n-1` without a given bipartition, run **two-coloring** to determine the two sides or detect odd cycles. Do not arbitrarily orient edges "from smaller ID to larger ID" and assume the graph is bipartite; ID ordering does not create a valid bipartition.

### 15.8. Partially Given Initial Matching

If a problem starts from an existing matching M, validate M first, then search for further augmenting paths to extend it. The sample program starts from an **empty** matching and computes fresh on each call.

Do not arbitrarily populate `ownerRight` with two rights pointing to one left: that is not a matching, and DFS/proof guarantees no longer hold.

### 15.9. One Side Having Capacity >1

"Each employee takes at most two jobs" is no longer basic 1–1 matching. You can clone vertices in certain cases or use b-matching/max-flow, but you must prove cloning preserves the business constraints.

### 15.10. Weighted Assignment

If edges carry scores, salaries, or costs, Kuhn **does not** optimize total score/cost. Maximum-cardinality matching optimizes only **pair count**, not weights.

A problem may ask to prioritize **maximizing pair count, and among those maximizing score**. This is a two-level lexicographic objective; an appropriate weighted optimization structure is needed.

### 15.11. Deep Recursion

A reassignment chain hundreds of thousands of steps long can exceed the Java thread stack. For very large inputs, consider iterative DFS or Hopcroft–Karp with stack-safe design.

### 15.12. Recomputing After Graph Edits

If edges are added or removed, an old matching may no longer be optimal or even valid. The sample recomputes from scratch when `maximumMatching()` is called; do not assume a previous result remains valid.

---

## 16. Testing via Invariants

### 16.1. Valid Matching Invariants

For the final result:

1. Every pair `(u,v)` **must exist** in adjacency.
2. No left vertex is matched with **two** right vertices.
3. No right vertex belongs to **two** pairs.
4. If `leftToRight[u]=v`, then `rightToLeft[v]=u` must hold.
5. If `rightToLeft[v]=u`, then `leftToRight[u]=v` must hold.
6. The count of non-`-1` values in `leftToRight` must equal `size`.
7. The count of non-`-1` values in `rightToLeft` must also equal `size`.
8. `size≤min(L,R)`.
9. No augmenting path remains in the graph for the final matching.

Conditions 1–8 prove the matching is **valid**; condition 9 (or a min-cover certificate matching cardinality) proves **optimality**.

### 16.2. Checking the Minimum Vertex Cover

If returning the König cover result:

- Every edge u–v must be covered by at least one of `leftCover`, `rightCover`.
- No cover index is out of range.
- `leftCover.size()+rightCover.size()==matching.size()`.

A valid matching of size k plus a valid vertex cover of size k form **two dual certificates** sufficient to confirm both maximum matching and minimum cover in a bipartite graph.

### 16.3. Brute-Force Oracle on Small Graphs

For `L,R≤7`, backtracking can try all assignments:

```text
BRUTE(u, usedRight, current):
    if u == L:
        best = max(best, current)
        return

    // Option 1: leave u unmatched.
    BRUTE(u+1, usedRight, current)

    // Option 2: match u to an unused neighbor.
    for each v in adjacency[u]:
        if not usedRight[v]:
            usedRight[v] = true
            BRUTE(u+1, usedRight, current+1)
            usedRight[v] = false
```

Because the brute-force oracle **does not use augmenting paths**, it is methodologically independent and catches reassignment bugs in Kuhn.

However, backtracking is **exponential** in the worst case, so use it only for testing small graphs.

### 16.4. Suggested Test Cases

| Input | Expected Result |
| --- | --- |
| L=0, R=0 | 0 pairs |
| L=4, R=0 | 0 pairs |
| L=1, R=1, with edge | 1 pair |
| L=1, R=1, no edge | 0 pairs |
| L0→R0,R1; L1→R0 | 2 pairs, requires augmenting path |
| L0→R0; L1→R0 | 1 pair, cannot match both |
| L0→R0, R0 (duplicate) | 1 pair |
| Complete graph `K_{3,3}` | 3 pairs |
| Main example L=6, R=5 | 5 pairs |
| Hall example L=3, R=3 | 2 pairs |
| Right ID out of range | Input error raised |
| Negative left ID | Input error raised |
| Graph with many isolated vertices | Does not force matching non-adjacent vertices |
| Reversed adjacency order | Cardinality unchanged |
| Deep graph needing long reassignment | Correct result, watch stack |

### 16.5. Small Random Test Generation

For each L, R from 0 to 6:

1. Randomly generate edges between the two sides, optionally adding duplicates.
2. Run Kuhn and the backtracking oracle.
3. Compare matching **size**.
4. Verify validity of every pair.
5. Build the cover and verify every edge is covered.
6. Confirm `|cover|=|matching|`.

If a valid matching and a valid cover have equal size, that is a very strong optimality proof for each test.

### 16.6. Checking Behavior Across Individual Augmentations

On small graphs, after each DFS returning true:

- Matching size increases by exactly 1.
- No left/right is matched twice.
- All changed pairs lie along a valid alternating path.
- Do not compare intermediate `ownerRight` against a different algorithm; augmenting-path order may differ.

After DFS returns false, the matching **is unchanged**. If the code returns false yet `ownerRight` was mutated, that is usually a bug of updating before checking whether the old assignment could be moved.

---

## 17. Common Pitfalls

1. **Confusing maximal with maximum**, thinking that inability to add a direct free–free edge means optimality.
2. **Disallowing reassignment** of an already matched right vertex, missing augmenting paths longer than 1 edge.
3. **Overwriting `ownerRight`** when right is occupied without first finding a way to move the old owner, dropping pairs or corrupting state.
4. **Failing to reset visited for each new root left vertex**, skipping right vertices that could help augment in later passes.
5. **Resetting `ownerRight` matching on each pass**, keeping only the last pass's pair instead of accumulating.
6. **Omitting visited in DFS**, allowing cycles through reassignment chains and infinite recursion/looping.
7. **Marking visited upon return instead of when starting to try right**, causing the same right to be explored multiple times within one pass.
8. **Finding only one augmenting path for the entire problem**, without iterating over other left vertices.
9. **Assuming any alternating path increases size**, whereas both endpoints must be free and edge counts must match.
10. **Misinterpreting `ownerRight[v]` direction**, using it as a right ID for a left vertex.
11. **Failing to separate left/right namespaces**, confusing L1 and R1 as the same object.
12. **Confusing maximum cardinality with minimum cost**, using Kuhn for weighted assignment.
13. **Not checking bipartiteness** when input is a general undirected graph.
14. **Accepting same-side edges** in an input model requiring L–R.
15. **Forgetting to handle an empty side**, indexing 0 on a length-0 array.
16. **Mishandling isolated vertices**, adding fake edges to reach `min(L,R)`.
17. **Assuming parallel edges increase pair count**, when a matching still uses each vertex on each side at most once.
18. **Flipping edge states on an augmenting path without updating the entire chain**, leaving both sides' arrays inconsistent.
19. **Keeping global visited permanently** like static graph BFS, even though the matching changes every pass.
20. **Using `visitedLeft` and `visitedRight` inconsistently**, missing augmenting paths.
21. **Storing invalid right IDs in adjacency**, causing `ArrayIndexOutOfBoundsException` in DFS.
22. **Trusting a valid matching is optimal** without proving no augmenting path remains.
23. **Applying König to a non-bipartite graph**, producing a cover without size guarantees.
24. **Extracting a min cover before the matching is maximum**, yielding an invalid or non-optimal cover.
25. **Traversing matched edges L→R during cover BFS** and wrongly traversing unmatched edges R→L, breaking alternating structure.
26. **Reusing `visitedRight` from augmentation passes when building the cover**, instead of computing fresh reachability from all free left vertices.
27. **Treating a matching with `size=|L|` as perfect regardless of |R|**, whereas perfect covers **all vertices on both sides** and requires |L|=|R|.
28. **Thinking Hall only needs checking individual left vertices**, whereas the condition applies to every subset S.
29. **Concluding that failing Hall on one subset S means the graph has no matching at all**, even though a partial matching still exists.
30. **Analyzing Kuhn DFS complexity as O(E) overall**, forgetting the up to L passes.
31. **Ignoring O(LR) visited initialization** when filling/resetting an R array per search on very sparse graphs.
32. **Ignoring stack limits** when recursive augmentation encounters long matched chains.
33. **Forcing final matching pairs to match one unique order** even though a graph has multiple optimal solutions.
34. **Reusing stale un-updated `partnerLeft` during recursion** and making decisions on outdated data.
35. **Converting the graph into directed left-to-right edges while forgetting the matched R→L step** needed for augmenting paths.
36. **Confusing `capacity>1` b-matching with 1–1 matching**, failing business requirements.

---

## 18. Self-Check Exercises

### Exercise 1 — Definition of Matching

Given `L=\{L0,L1,L2\}`, `R=\{R0,R1\}`. Is `\{L0-R0,L1-R0\}` a matching? Why?

### Exercise 2 — Maximal or Maximum?

A graph has L0→R0,R1 and L1→R0. Is matching `\{L0-R0\}` maximal or maximum? Give a better matching.

### Exercise 3 — Augmenting Path

With matching `\{L0-R0\}`, list the vertices and edge states on the augmenting path starting from L1 in the graph of Exercise 2.

### Exercise 4 — Edge Flipping

An augmenting path has 7 edges; how many matched and unmatched edges does it contain? By how much does matching size increase after flipping?

### Exercise 5 — `ownerRight` Assignment

If `ownerRight[3]=2`, what does it mean? What if `ownerRight[4]=-1`?

### Exercise 6 — DFS on an Occupied Right Vertex

If right v is currently held by left x, can v be immediately assigned to left u? What must Kuhn try first?

### Exercise 7 — Visited

Why must `visitedRight[]` be reset for each new root left vertex? When using a stamp, what is the condition that a right vertex is already visited?

### Exercise 8 — Two-Pass Simulation

With `L0→R0,R1`, `L1→R0`, process L0 before L1. Write `ownerRight` after processing both.

### Exercise 9 — Six Left, Five Right Example

With the adjacency list in section 5, how many pairs does the maximum matching have? Which left vertex is unmatched under Java DFS order?

### Exercise 10 — Size Bound

If `|L|=8` and `|R|=5`, can a maximum matching exceed 5? Under what condition is the bound 5 achieved?

### Exercise 11 — Berge's Lemma

State the full necessary and sufficient condition for a matching to be maximum. Why is being maximal not enough?

### Exercise 12 — Symmetric Difference

Why does `M^*` larger than M force `M\triangle M^*` to contain an M-augmenting path?

### Exercise 13 — Hall

A graph has `L0→R0`, `L1→R0`, and `L2→R1,R2`. Which S violates Hall and how many pairs can the maximum matching achieve?

### Exercise 14 — Hall with Different Side Sizes

If `|L|=3,|R|=5` and Hall holds for all S⊆L, which side is guaranteed to be fully matched? Must all 5 right vertices be matched?

### Exercise 15 — König

State the relationship between maximum matching size and minimum vertex cover size in bipartite graphs.

### Exercise 16 — Building Min Cover

After obtaining a maximum matching, define `Z_L,Z_R` via alternating paths from free left vertices. What is the formula for the min vertex cover?

### Exercise 17 — Main Example Min Cover

With 6 left and 5 right in section 5, what can the min cover be? What is its size?

### Exercise 18 — Hall Example Min Cover

With matching L0–R0, L2–R1 on the Hall example, compute the reachable sets and min cover.

### Exercise 19 — Complexity

Explain why Kuhn DFS has standard bound `O(LE)` and memory `O(L+R+E)`. If R visited entries are refilled every pass, what extra cost arises?

### Exercise 20 — Hopcroft–Karp

What is the main difference between Hopcroft–Karp and Kuhn? State the general bound of Hopcroft–Karp.

### Exercise 21 — Reduction to Max Flow

Describe how to create source s, sink t, and unit-capacity edges to turn maximum bipartite matching into max flow.

### Exercise 22 — Parallel Edges

If `L0-R0` appears twice in the edge list, can a matching use both to increase cardinality by 2?

### Exercise 23 — Vertex Cover and Optimality

If you have a valid matching of 6 pairs and a valid vertex cover of 6 vertices on the same bipartite graph, what can you conclude about both results?

### Exercise 24 — Graph with Odd Cycle

If the input graph is a triangle and the problem does not specify a bipartition, can Kuhn as described here be applied? What solution is needed?

### Exercise 25 — Assignment with Cost

Each employee takes at most one job, but pair (i,j) has a cost and the problem asks for **maximum pairs, then lowest total cost**. Is plain Kuhn sufficient?

### Exercise 26 — Oracle Testing

For L,R≤6, how do you build an independent brute-force maximum matching oracle and compare it against Kuhn?

### Suggested Answers

1. No. Both edges use R0, violating the constraint that each vertex appears in at most one matched edge.
2. Matching `\{L0-R0\}` is **maximal** but not maximum; `\{L0-R1,L1-R0\}` has 2 pairs.
3. `L1→R0→L0→R1`; edges are unmatched, matched, unmatched. Both L1 and R1 are free.
4. 4 unmatched edges and 3 matched edges; flipping increases pair count by exactly 1.
5. R3 is currently matched with L2. R4 is unmatched.
6. Do not overwrite blindly. Must first run DFS to reassign left x to another right vertex; only if that succeeds assign v to u.
7. The matching can change between passes; right vertices must be reconsidered for a new root. With stamps, `seenStamp[v]==token` means v was visited in pass `token`.
8. Final `ownerRight=[1,0]`: R0 matches L1, R1 matches L0.
9. 5 pairs; L5 is unmatched under that order.
10. No, at most 5. Achieved if a matching covers all 5 right vertices; having 8 left vertices does not guarantee it.
11. Berge: M is maximum iff no augmenting path exists. Maximal only forbids adding a direct free–free edge, while longer augmenting paths may still exist.
12. The symmetric difference decomposes into alternating paths/cycles; since `|M^*|>|M|`, at least one path has more `M^*` edges than M edges, forming an M-augmenting path.
13. `S=\{L0,L1\}`, `N(S)=\{R0\}`, so 1<2. Maximum matching has size 2.
14. All 3 left vertices are matched; 5 right vertices cannot all be matched with only 3 pairs.
15. König's theorem: maximum matching size equals minimum vertex cover size in bipartite graphs.
16. `C=(L\setminus Z_L)\cup Z_R`, traversing unmatched edges L→R and matched edges R→L from free left vertices.
17. One can take all 5 right vertices; every edge connects to R and min cover size=5 since matching has 5 pairs.
18. `Z_L=\{L0,L1\}`, `Z_R=\{R0\}`. Cover `\{L2,R0\}`, size=2.
19. At most L passes; each DFS inspects O(E) edges in the worst case, totaling O(LE) when E>0; adjacency+arrays memory is O(L+R+E). Resetting R booleans each pass adds O(LR).
20. Hopcroft–Karp uses layered BFS and multiple shortest augmenting paths per phase; time `O(E\sqrt{L+R})`.
21. Add s→u for all left, u→v for all compatible edges, v→t for all right; all capacity 1. Integer max flow corresponds to maximum cardinality.
22. No. The same left and same right can each appear at most once in a matching, so duplicates do not increase pair count.
23. Both the matching and vertex cover are optimal. Every cover has at least matching size, and no matching can exceed cover size; the bounds meet at 6.
24. No, because a triangle is non-bipartite. A general matching algorithm like Edmonds' blossom is needed, or a bipartiteness check rejecting non-bipartite inputs if bipartiteness is required.
25. No. Kuhn optimizes pair count, not cost among maximum matchings. Weighted assignment/min-cost max-flow or an equivalent model is needed.
26. Recurse over each left: either leave unmatched or match with an unused adjacent right; try all choices and take the max count. Compare cardinality, array validity, and min vertex cover against Kuhn on small random graphs.

---

## Key Takeaways

**Maximum bipartite matching** selects the largest number of edges such that **each vertex on either side belongs to at most one pair**. Greedily taking free edges can get stuck at a matching that is **maximal yet not maximum**. An **augmenting path** starts at a free left vertex, alternates **unmatched → matched → unmatched ...** edges, and ends at a free right vertex. **Flipping edges** along an augmenting path always increases pair count by **1**.

**Kuhn's DFS** algorithm stores `ownerRight[v]` as the left matched with right v; if v is occupied, it tries **reassigning the previous owner** before assigning v to the new left. Each root pass must have its **own visited state**; `seenStamp[]` avoids repeated array clearing. After processing every left vertex, the matching is maximum by **Berge's lemma**. Standard bounds are `O(LE)` time and `O(L+R+E)` memory. **Hall's theorem** characterizes when all of L can be matched, while **König's theorem** provides the dual certificate **maximum matching size = minimum vertex cover size**. For large networks, consider **Hopcroft–Karp**; with varying capacities or costs, use an appropriate flow or weighted assignment model.
