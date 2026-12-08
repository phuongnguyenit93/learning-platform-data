# A* with Admissible and Consistent Heuristics

Within the **State-Space Search** topic of Computer Science Algorithms, A* (pronounced "A-star") is a minimum-cost pathfinding algorithm that combines the cost already paid from the start with an **estimate** of the remaining cost to the goal. A*'s strength does not come from magically "guessing the right path": it rests on precise mathematical properties of the **heuristic**. Two properties that must be understood clearly are **admissible** and **consistent (monotone)**.

This lesson **"A* with Admissible and Consistent Heuristics"** progresses from the state-space model, the formula **f(n)=g(n)+h(n)**, open/closed set organization, and the termination condition when popping the goal from the priority queue, to the proof of optimality. A special focus is the distinction: *admissible* does not imply *consistent*, so permanently closing states with an inconsistent heuristic can produce the wrong answer; a safe A* in that case must support **reopening states** when a better g is found.

There are two reference examples: a four-vertex graph where an algorithm **without reopening** returns cost 5 instead of the optimal 4, and a 4-directional grid map with obstacles where Manhattan h(start)=4 while the shortest path costs 8. The standalone Java 17+ program at the end verifies both and checks A* against Bellman–Ford across **4,113 exhaustive small graphs and 700 seeded random graphs**.

## 1. The state-space search and minimum-cost path problem

We model the problem as a directed graph G=(V,E). Each **vertex** represents a state; each **directed edge** u→v is a valid state transition with cost c(u,v). Given a start state s and a goal state t, we want a valid transition sequence with the **lowest total cost**.

Within the scope of this lesson and sample program:

- The number of states is **finite** and indexable from 0 to n−1.
- Edge costs are **non-negative**, including possibly 0.
- One start state and one fixed goal state.
- If no path s→t exists, return **INF** (unreachable).
- If s=t, the 0-edge path has cost 0.

A* is not suitable by default for graphs with negative edges. If negative edges or negative cycles exist, revisit the problem definition and choose an appropriate algorithm, such as Bellman–Ford when permitted. States in applications can be map locations, puzzle configurations, robot states, or game steps; **edges must accurately reflect allowed actions**.

## 2. The three quantities g, h, and f

For each state v:

~~~text
g(v) = cost of the best path s -> v
       currently known by the algorithm.

h(v) = estimated cost from v -> t
       provided by the heuristic designer.

f(v) = g(v) + h(v).
~~~

A* keeps expandable states in a **priority queue (open set)**, prioritizing states with the **smallest f**. g is the actual cost of a known path; h is the future forecast; f is the estimated total cost of a path passing through v.

**Do not confuse g(v) with g*(v):** g*(v) is the true optimal cost from s to v, usually unknown. During execution, g(v) can be larger than g*(v) and later decrease when a better path is discovered. Similarly, h*(v)=d(v,t) is the true minimum remaining cost; the heuristic only needs to satisfy certain properties rather than equaling h*(v).

In graph-search A* with parents, each time a better path to v is found:

~~~text
tentative = g(u) + c(u,v).

If tentative < g(v):
    g(v) = tentative.
    parent(v) = u.
    insert v into open with key f(v)=g(v)+h(v).
~~~

Decreasing **g** must update **f** and parent accordingly. Never use **h** as an edge weight or update h with path totals; h is an estimation function determined by the state.

## 3. Admissible heuristics

A heuristic is **admissible** when it **never overestimates the true optimal remaining cost**:

~~~text
h(v) <= h*(v) = d(v,t)
              for all v that have a path to t.

h(t) = 0 by standard convention.
~~~

For states that cannot reach t, h*(v)=INF, so any finite, non-negative h(v) is a lower bound under this convention.

**Meaning:** "optimistic" in ordinary language? Indeed, an admissible heuristic must be **optimistic about cost**: predictions can be *lower*, never *higher*, than the optimal cost. A heuristic of 0 at all vertices is always admissible when costs are non-negative, though h=0 exploits no goal information.

Example for a state A whose true cost to reach t is 2:

~~~text
h(A)=0: admissible, weak prediction.
h(A)=1: admissible.
h(A)=2: admissible, exact.
h(A)=3: inadmissible, overestimated.
~~~

You must pay attention to **cost direction**: in directed graphs, d(v,t) need not equal d(t,v). Using reverse-direction distance without proving a lower-bound relation can break admissibility.

## 4. Consistent (monotone) heuristics

A heuristic is **consistent** if for **every transition edge** u→v with cost c(u,v):

~~~text
h(u) <= c(u,v) + h(v).

Along with h(t)=0.
~~~

This is an inequality resembling the **triangle inequality**: the prediction from u cannot exceed the first step cost u→v plus the prediction from v.

Consistency can be checked **locally edge by edge** in O(|E|) time if all states/edges are explicit. There is no need to know true shortest paths. The `isConsistent` method in the Java program checks h(t)=0, the range of h, and iterates over every edge to verify this condition.

Example when c(u,v)=1:

~~~text
h(u)=4, h(v)=3  => 4 <= 1+3: holds.
h(u)=4, h(v)=4  => 4 <= 1+4: holds.
h(u)=4, h(v)=2  => 4 <= 1+2: fails.
~~~

A heuristic can be admissible at both u and v yet still **inconsistent** on edge u→v. That difference determines whether a state can be permanently closed after its first expansion.

## 5. Proof that consistency implies admissibility

Suppose h(t)=0 and for every edge u→v, h(u)≤c(u,v)+h(v). Consider any path:

~~~text
v0 → v1 → v2 → ... → vk=t.
~~~

Chaining the consistency inequality:

~~~text
h(v0) <= c(v0,v1) + h(v1)
      <= c(v0,v1) + c(v1,v2) + h(v2)
      ...
      <= Σ c(vi,vi+1) + h(t)
       = total cost of the path under consideration.
~~~

Since h(v0) is less than or equal to the **cost of every path from v0 to t**, it is less than or equal to the **minimum cost**:

~~~text
h(v0) <= h*(v0).
~~~

Thus **consistent + h(goal)=0 ⇒ admissible**. The converse **does not hold**: h may stay below h* at every vertex while dropping too sharply across an edge, violating h(u)≤c+h(v).

For vertices with no path to the goal, there is no path to chain the inequality along; any finite non-negative h satisfies the INF upper bound by convention. The code uses finite h on all vertices to keep priority f within `long` bounds.

## 6. Why consistency makes f non-decreasing along a path

If moving from u to v via edge c(u,v) while extending a path, the path cost along that edge is g(v)=g(u)+c(u,v). Then:

~~~text
f(v) = g(u)+c(u,v)+h(v).

Consistency: h(u) <= c(u,v)+h(v).

Therefore:
f(v) >= g(u)+h(u) = f(u).
~~~

Along a path extended **by its own edges and g cost**, the value of f is **non-decreasing**. This is **monotonicity**, which is also why an algorithm using a consistent heuristic can process states by "settling" them once.

**Note on wording:** in code, global g(v) may be improved by another path to v, making an older priority entry stale. Hence the statement that f is non-decreasing refers to **extending a single path under a consistent heuristic**, not that every entry pushed onto the heap must have a larger f than every earlier push.

## 7. A* graph search with open, closed, and parent

A common implementation stores:

- **g[v]**: best known cost from s to v; initially g[s]=0, others INF.
- **h[v]**: lower bound for v→t cost, matching the heuristic contract.
- **parent[v]**: vertex immediately before v on the best known path, for reconstruction.
- **open**: priority queue ordered by f=g+h, which may hold multiple entries for the same v.
- **closed[v]**: v has been expanded at its current g.
- **reopened**: count of how many times a closed vertex is reopened when a smaller g is found.

Pseudocode for the **consistent** version:

~~~text
g[s] = 0, parent[s] = -1, push (s, f=h[s]).
while open is not empty:
    pop entry with smallest f
    if stale entry (no longer equals g[v]): continue
    if v is closed: continue

    mark closed[v]
    if v == goal: return g[v] and parent path

    for each edge v -> w:
        if w is closed: continue (safe only if h is consistent)
        tentative = g[v] + cost(v,w)
        if tentative < g[w]:
            g[w] = tentative
            parent[w] = v
            push (w, f=g[w]+h[w])

If open empties: no path, return INF.
~~~

When the heuristic is consistent, skipping closed vertices is guaranteed to be right. With a merely admissible heuristic, use the variant in Section 10: allow improving g[w] **even when w is closed** and reset closed[w]=false so w can be re-expanded.

## 8. Why stop only when popping the goal from open?

A common mistake is **stopping as soon as the goal is seen as a neighbor** of the currently expanding vertex. When a path to the goal is first discovered, it is merely a candidate; a cheaper path may still be waiting in open.

The standard stopping condition for graph search meeting its assumptions is:

~~~text
Pop a valid entry for goal
from the priority queue with smallest f,
after skipping stale g entries.
~~~

Because h(goal)=0, for the goal we have f(goal)=g(goal). When the heuristic is admissible and the algorithm supports reopening if needed, if a better optimal path still existed, there would be an unprocessed frontier state on that path with **f not exceeding the optimal value C***. A goal entry with cost greater than C* cannot be the smallest valid f entry at that moment.

With a consistent heuristic, an even stronger property holds: **the first time a vertex is popped from open for expansion, its g is already optimal**. When the goal is popped, we are guaranteed to have found a shortest path. Never use a "stop as soon as goal is pushed" rule unless a separate problem-specific proof justifies it.

## 9. Invariant and proof of A* with a consistent heuristic

Assume all edges have non-negative cost, h(t)=0, and h is consistent.

**Invariant on expansion:** any vertex popped from open with a valid g and marked closed has g equal to the **true optimal cost** from s to that vertex.

Proof sketch by contradiction. Suppose u is the first vertex settled with g(u)>g*(u). Consider an optimal path s→...→u; since u has not been reached at optimal cost, there exists a first vertex x on that path not yet settled, while its predecessor has already been settled at optimal cost. Relaxation placed x into open with exact cost g*(x) (or better).

By consistency of h, comparing f of x with any continuation along the optimal path to u, h(x) is bounded by the cost of subpath x→u plus h(u). Therefore:

~~~text
f(x)=g*(x)+h(x)
    <= g*(u)+h(u)
    <  g(u)+h(u)=f(u).
~~~

Thus x has smaller priority than u, contradicting that u was popped to be settled before x. The invariant holds across all expansions.

**Corollary:** when consistent, a vertex never needs to be reopened for a cheaper path; the algorithm can treat closed as permanent settling. When the goal is popped, g(goal)=g*(goal), hence optimal.

## 10. Admissible but inconsistent: reopening must be allowed

Admissibility only requires h(v)≤h*(v); it does not bound the difference in h across an edge. Hence a vertex u can be expanded along a **suboptimal** path, and later another path through v reduces g(u).

If the code **permanently closes u**, ignoring better paths to u once u is closed, it may fail to propagate that improvement to subsequent vertices and return the goal with the wrong cost.

A* supporting **reopen** uses:

~~~text
If tentative < g[w]:
    g[w] = tentative
    parent[w] = v

    if closed[w]:
        closed[w] = false
        reopened++

    push (w, g[w]+h[w]).
~~~

Only strictly decreasing g may reopen a node, not merely encountering an edge into a closed node. On finite graphs with non-negative costs and an admissible heuristic, this variant preserves propagation of better paths and stops accurately when the goal is validly popped.

**Scope of guarantee:** if h is **inadmissible**, reopening **cannot rescue** optimality either; the heuristic can push branches of optimal paths behind a wrong goal. Thus admissibility and reopening are **two distinct issues**.

## 11. Four-vertex counterexample traceable by hand

Consider directed graph s=0, a=1, b=2, t=3:

~~~text
Edges:
s -> a: 3
s -> b: 1
b -> a: 1
a -> t: 2
b -> t: 10

True optimal remaining costs to goal:
h*(s)=4, h*(a)=2, h*(b)=3, h*(t)=0.

Optimal path:
s -> b -> a -> t
total = 1+1+2 = 4.
~~~

First heuristic:

~~~text
h(s)=4, h(a)=0, h(b)=3, h(t)=0.
~~~

It is **admissible**, since h≤h* at every vertex. Yet it is **inconsistent**:

~~~text
Edge s -> a has cost=3:
h(s)=4 > 3+h(a)=3.

Edge b -> a has cost=1:
h(b)=3 > 1+h(a)=1.
~~~

With this h, A* from s inserts a into open with g(a)=3, f(a)=3; b with g(b)=1, f(b)=4. A* selects **a before b**, even though the best path to a goes through b.

## 12. Expansion trace: buggy closed vs. correct reopen

After a is expanded with g=3, the algorithm finds t via s→a→t of cost **5**. Now t has f=5 while b has f=4, so b is still expanded before t.

From b we discover a better path to a:

~~~text
new g of a = g(b)+cost(b,a) = 1+1 = 2
< old g of a = 3.
~~~

**If a cannot be reopened**: because a is already closed, the improvement is ignored. Eventually t is popped with g=5, wrong because s→b→a→t costs 4.

**If a is reopened**: update g(a)=2, parent[a]=b, closed[a]=false, and push a with f=2. a is re-expanded and lowers g(t) from 5 to 4. t is popped with g=4, correct.

| Event | g(a) | g(t) | Result |
| --- | ---: | ---: | --- |
| Pop s, discover a, b | 3 | INF | a has f=3, b has f=4 |
| First pop of a | 3 | 5 | a was settled prematurely |
| Pop b | 2 if reopen; stays 3 if not | 5 | Edge b→a creates cheaper path |
| Second pop of a (reopen) | 2 | 4 | Propagates improvement to t |
| Pop t | 2 | 4 | Path [0,2,1,3] optimal |

Thus **admissibility is not enough** for permanent closing. In the code, the no-reopen example is **intentionally named `unsafeNoReopenForDemonstration`**, a faulty case included purely for educational demonstration; never use it as a solver API for inconsistent heuristics.

## 13. Same graph, consistent heuristic

On the same graph, set h equal to the true remaining cost:

~~~text
h(s)=4, h(a)=2, h(b)=3, h(t)=0.
~~~

Check every edge:

~~~text
s->a: 4 <= 3+2 holds.
s->b: 4 <= 1+3 holds.
b->a: 3 <= 1+2 holds.
a->t: 2 <= 2+0 holds.
b->t: 3 <=10+0 holds.
~~~

The heuristic is consistent and admissible. After expanding s:

~~~text
b: g=1, h=3, f=4.
a: g=3, h=2, f=5.
~~~

b is picked before a, discovers the better path s→b→a, and reduces g(a)=2 and f(a)=4 **before a is closed**. When a expands, it generates t with g=4. The result is optimal, and **reopened=0**.

In practice, if exact h*(v) were already known for all v, computing h would cost roughly as much as solving all-pairs/to-goal shortest paths; this is a theoretical example illustrating the property, not a recommendation to "always compute exact h via an expensive algorithm."

## 14. Manhattan for 4-directional grids

Consider states as grid cells (r,c), allowed to move only **up, down, left, right** at cost 1 per step; obstacle cells cannot be entered. Goal is at (rg,cg).

**Manhattan distance** heuristic:

~~~text
h(r,c) = |r-rg| + |c-cg|.
~~~

**Admissible:** to reach the goal, regardless of obstacles, one must change rows by at least |r−rg| and columns by at least |c−cg| using unit steps. Obstacles can only make paths **longer**, never shorter than that lower bound.

**Consistent:** a 4-directional unit-cost step changes Manhattan by at most 1. Hence h(u)≤1+h(v) on every walkable edge; h(goal)=0. Removing edges blocked by walls cannot break an inequality that held across all valid moves.

Manhattan is **not automatically admissible** if multi-cell jumps, cost-1 diagonals, teleports, or edges cheaper than the unit step assumed by the heuristic are allowed. Always tie the heuristic to the **valid transitions and cost units** of the problem.

## 15. Grid example with obstacles forcing a detour

3-row × 5-column grid:

~~~text
S . # . G
. . # . .
. . . . .

S at (0,0), G at (0,4).
# is a forbidden cell.
Each 4-directional step costs 1.
~~~

Manhattan distance from S to G is 4. Yet two wall cells at (0,2) and (1,2) block the nearly straight path. To cross right, one must go down to row 2 and back up to row 0.

A valid shortest path takes **8 steps**:

~~~text
(0,0) → (0,1) → (1,1) → (2,1)
→ (2,2) → (2,3) → (1,3) → (0,3) → (0,4).

Cell ID = r*5+c:
[0,1,6,11,12,13,8,3,4].
~~~

Here h(S)=4 and d(S,G)=8, so h **underestimates** the true cost while remaining admissible and consistent. This is the typical situation: the heuristic ignores constraints like walls to form a fast and safe **lower bound**.

The Java code turns the grid into a bidirectional directed graph between valid adjacent cells, runs A* with Manhattan, and verifies with Bellman–Ford. It prints only one optimal path; when multiple equal-cost paths exist, heap tie-breaking may select another path, though total cost must still equal 8.

## 16. Which heuristic should you choose for your problem?

**4-directional grid with cost 1:** Manhattan is the default choice, being both admissible and consistent.

**8-directional grid with diagonal cost 1:** Manhattan often **overestimates the true cost**; e.g., from (0,0) to (1,1), Manhattan=2 whereas one diagonal step costs 1. A suitable lower bound is **Chebyshev** max(|Δr|,|Δc|) when all 8 directions cost 1.

**8-directional grid with diagonal √2, orthogonal 1:** use **octile** distance: max(dx,dy)+(√2−1)min(dx,dy), under standard movement assumptions.

**Euclidean coordinate graphs:** straight-line distance is a lower bound when **every edge cost is at least its geometric length** in the same units. Then the triangle inequality of geometric distance provides consistency.

**Puzzles and combinatorial states:** solutions to a **relaxed problem** (dropping constraints) can serve as heuristics. Since the relaxed problem allows more choices, its optimal cost is typically a lower bound on the real problem. However, you must prove it against the exact state/transition cost definitions, not merely pick numbers that "look reasonable."

**Beware of rounding:** rounding **up** a real-valued distance can turn a lower bound into an overestimate. Depending on data types, use exact bounds, proven floor rounding, or an appropriate representation.

## 17. Comparing h=0, good h, overestimate h, and inconsistent h

| Heuristic | Admissible? | Consistent? | Notable behavior |
| --- | --- | --- | --- |
| h(v)=0 for all vertices (non-negative edges) | Yes | Yes | A* matches Dijkstra in g order; tie-break differences may affect expanded count |
| h(v)=h*(v) when known | Yes | Yes (with goal=0 and valid edges) | Perfect heuristic, usually too expensive to know upfront |
| Manhattan on 4-directional grid with cost≥1/cell, no shortcuts | Yes | Yes | Ignores walls, still a lower bound |
| Some h≤h* violating triangle condition | Yes | No | Requires **reopen** for optimality |
| Some h>h* on a relevant state | No | Possibly yes/no, though if consistent and h(goal)=0 it cannot be >h* | Standard A* optimality guarantee lost |
| w·h with w>1 | Not guaranteed | Not guaranteed | Weighted A* trades quality for speed; not standard optimal A* |

A heuristic closer to h* guides the search better, yet **one cannot claim expanded count will strictly decrease** in every case and under all f tie-breaking rules, especially when heuristics have different structures or many equal-cost paths exist.

**Domination:** h2 dominates h1 if for all v, h2(v)≥h1(v) while h2 remains admissible. That indicates h2 is a more informative lower bound, though problem structure and tie-breaking must be checked before making absolute claims about actual expansion counts.

## 18. Priority queue, stale entries, and tie-breaking

Java's PriorityQueue lacks an efficient per-element decrease-key operation. A common technique is to **push a new entry** whenever g decreases and skip older entries on pop.

In code:

~~~text
On improving relaxation:
    best[v] = newG
    push(State(v, newG, newG+h[v])).

On popping State(u, recordedG, recordedF):
    if recordedG != best[u]:
        this is an old entry, skip.
    if closed[u]:
        skip corresponding settled entry.
~~~

The comparator orders by smallest f, then smallest g, and smallest ID so demo outputs are reproducible. However, **tie-breaking does not replace admissibility/consistency**. Two tie-breaking rules can change the number of expanded vertices or which optimal path is chosen, never turning a buggy A* into a guaranteed correct one.

In the reopen variant, when a better g is found for a closed vertex, you must **set closed[v]=false** before pushing the new entry; otherwise the better entry would be skipped immediately upon popping. Avoid updating when new g **<=** old g in the presence of cost-0 edges, as equal-cost processing can create redundant pushes or parent cycles. The code updates only when **newG < oldG**.

## 19. Path reconstruction and result verification

Whenever g(v) decreases, record parent[v]=u for the relaxed edge u→v. Once the goal is properly popped:

~~~text
pathReversed = []
current = goal
while current != -1:
    append current to pathReversed
    current = parent[current]

reverse pathReversed.
~~~

The path starts at s and ends at t. If s=t, parent[s]=−1 and the path returns [s] with cost 0. If the goal is unreachable, return **INF and an empty path list**.

For graphs with **parallel edges sharing endpoints**, to verify path cost accurately in an edge-history system, one can store **parent edge ID** instead of just parent vertex. The demo uses the cheapest edge for a pair u→v when validating, because all improvements over non-negative edges are relaxed, and matching a shortest path need not pick a more expensive parallel edge when a cheaper one exists.

Production code should also check **overflow**, verify edges exist in the graph, check total weight equals g(goal), and have a clear contract when no path exists.

## 20. Complexity analysis

For an **explicit finite graph** with n=|V| vertices and m=|E| edges:

- Checking consistency by scanning all edges: **O(m)**.
- Consistent heuristic and single-close A*: each vertex is expanded at most once, scanning at most m edges. The heap may accumulate old entries when g decreases, giving a simple time bound of **O((n+m)log(n+m))** and space **O(n+m)** counting edges and retained heap entries.
- With an admissible-but-inconsistent heuristic allowing reopening, a vertex can be expanded **multiple times**. Do not automatically claim the "once per vertex" or O((n+m)log n) consistent bound; reopen count is data-dependent and can be huge.
- When h=0, A* is essentially Dijkstra on non-negative graphs (modulo tie-break/h checks).
- For **dynamically generated state-space search trees**, explored states can grow exponentially with solution depth; A* can consume large memory holding open and best g, even with a good heuristic.

**Heuristic evaluation cost matters too:** if h(v) is expensive and recomputed repeatedly, add that to runtime. Coordinate heuristics are typically O(1); complex relaxations need caching or cost-benefit evaluation.

## 21. Java 17+: two safe versions and one intentionally buggy baseline

Save the program below as **AStarHeuristicLesson.java**. The code directly demonstrates the mathematical distinctions:

- **aStarConsistent(g,s,t,h):** verifies consistency on every edge and h(goal)=0, then uses closed **without reopening**.
- **aStarReopen(g,s,t,h):** for heuristics **proven admissible**, allowing closed states to reopen if g decreases. The code does not verify admissibility of input h on its own, as doing so can require solving the shortest-path problem itself.
- **unsafeNoReopenForDemonstration:** **private and intentionally unsafe**, used solely for the counterexample showing result 5 instead of 4.
- **bellmanFordOracle:** independent reference distance solver on non-negative graphs, used for testing.
- **exactFiniteHeuristic:** computes true distances to the goal via BF on the reversed graph; for vertices unable to reach the goal, uses a finite maximum instead of INF to preserve consistency in the demo.
- **validateWitness:** checks endpoints, real edges, and that total cost of the reconstructed path matches the answer.
- **grid():** builds a 3×5 grid of valid cells and 4 directions, testing Manhattan.

**Demo input domain:** n from 1 to 500; directed edges with integer cost in [0,1,000,000]; heuristic is non-negative long up to 10^12, h(goal)=0; valid start/goal IDs. INF uses Long.MAX_VALUE/4; within these bounds, a simple shortest path costs at most 499×1,000,000, so INF is safe for exact results. The code uses Math.addExact when adding expansion costs and h so long never overflows silently.

**Important:** h(goal)=0 and all h≥0 are checked, yet **aStarReopen cannot verify whether h is truly admissible**. When calling this API, the caller must hold a lower-bound proof. Without a trustworthy heuristic, use h=0 (Dijkstra) or build a valid model-based heuristic.

~~~java
import java.util.*;

public final class AStarHeuristicLesson {
    static final long INF = Long.MAX_VALUE / 4;

    record Edge(int from, int to, int cost) {}
    record State(int vertex, long g, long f) {}
    record Result(long distance, List<Integer> path, int expanded, int reopened) {
        Result { path = List.copyOf(path); }
    }

    static final class Graph {
        final int n;
        final List<List<Edge>> adj;
        final List<Edge> edges = new ArrayList<>();

        Graph(int n) {
            if (n < 1 || n > 500) throw new IllegalArgumentException("n out of range");
            this.n = n;
            adj = new ArrayList<>();
            for (int v = 0; v < n; v++) adj.add(new ArrayList<>());
        }

        void add(int from, int to, int cost) {
            if (from < 0 || from >= n || to < 0 || to >= n ||
                    cost < 0 || cost > 1_000_000) {
                throw new IllegalArgumentException("invalid nonnegative edge");
            }
            Edge e = new Edge(from, to, cost);
            adj.get(from).add(e);
            edges.add(e);
        }

        Graph reverse() {
            Graph reversed = new Graph(n);
            for (Edge e : edges) reversed.add(e.to(), e.from(), e.cost());
            return reversed;
        }
    }

    private static void validateHeuristic(Graph g, int goal, long[] h) {
        if (h == null || h.length != g.n || goal < 0 || goal >= g.n ||
                h[goal] != 0) {
            throw new IllegalArgumentException("invalid heuristic or goal");
        }
        for (long estimate : h) {
            if (estimate < 0 || estimate > 1_000_000_000_000L) {
                throw new IllegalArgumentException("heuristic out of range");
            }
        }
    }

    static boolean isConsistent(Graph g, int goal, long[] h) {
        validateHeuristic(g, goal, h);
        for (Edge e : g.edges) {
            if (h[e.from()] > (long) e.cost() + h[e.to()]) {
                return false;
            }
        }
        return true;
    }

    private static Result run(Graph g, int start, int goal, long[] h,
                              boolean reopenClosed) {
        if (start < 0 || start >= g.n) {
            throw new IllegalArgumentException("invalid start");
        }
        validateHeuristic(g, goal, h);

        long[] best = new long[g.n];
        Arrays.fill(best, INF);
        int[] parent = new int[g.n];
        Arrays.fill(parent, -1);
        boolean[] closed = new boolean[g.n];
        PriorityQueue<State> open = new PriorityQueue<>(
                Comparator.comparingLong(State::f)
                        .thenComparingLong(State::g)
                        .thenComparingInt(State::vertex));
        best[start] = 0;
        open.add(new State(start, 0, h[start]));
        int expanded = 0, reopened = 0;

        while (!open.isEmpty()) {
            State current = open.poll();
            int u = current.vertex();
            if (current.g() != best[u] || closed[u]) continue;
            closed[u] = true;
            expanded++;

            if (u == goal) {
                ArrayList<Integer> reversed = new ArrayList<>();
                for (int v = goal, hops = 0; v != -1; v = parent[v]) {
                    if (++hops > g.n) throw new AssertionError("parent cycle");
                    reversed.add(v);
                }
                Collections.reverse(reversed);
                if (reversed.get(0) != start) {
                    throw new AssertionError("broken path");
                }
                return new Result(best[goal], reversed, expanded, reopened);
            }

            for (Edge e : g.adj.get(u)) {
                int v = e.to();
                if (!reopenClosed && closed[v]) continue;
                long alternative = Math.addExact(best[u], e.cost());
                if (alternative < best[v]) {
                    if (closed[v]) {
                        closed[v] = false;
                        reopened++;
                    }
                    best[v] = alternative;
                    parent[v] = u;
                    open.add(new State(v, alternative,
                            Math.addExact(alternative, h[v])));
                }
            }
        }
        return new Result(INF, List.of(), expanded, reopened);
    }

    static Result aStarConsistent(Graph g, int start, int goal, long[] h) {
        if (!isConsistent(g, goal, h)) {
            throw new IllegalArgumentException("heuristic is inconsistent");
        }
        return run(g, start, goal, h, false);
    }

    static Result aStarReopen(Graph g, int start, int goal, long[] h) {
        return run(g, start, goal, h, true);
    }

    private static Result unsafeNoReopenForDemonstration(
            Graph g, int start, int goal, long[] h) {
        return run(g, start, goal, h, false);
    }

    private static long[] bellmanFordOracle(Graph g, int start) {
        long[] dist = new long[g.n];
        Arrays.fill(dist, INF);
        dist[start] = 0;
        for (int iteration = 0; iteration < g.n - 1; iteration++) {
            boolean changed = false;
            for (Edge e : g.edges) {
                if (dist[e.from()] == INF) continue;
                long alt = dist[e.from()] + e.cost();
                if (alt < dist[e.to()]) {
                    dist[e.to()] = alt;
                    changed = true;
                }
            }
            if (!changed) break;
        }
        return dist;
    }

    private static long[] exactFiniteHeuristic(Graph g, int goal) {
        long[] toGoal = bellmanFordOracle(g.reverse(), goal);
        long maxFinite = 0;
        for (long d : toGoal) {
            if (d != INF) maxFinite = Math.max(maxFinite, d);
        }
        for (int v = 0; v < g.n; v++) {
            if (toGoal[v] == INF) toGoal[v] = maxFinite;
        }
        if (!isConsistent(g, goal, toGoal)) {
            throw new AssertionError("reverse shortest distances inconsistent");
        }
        return toGoal;
    }

    private static void validateWitness(Graph g, int start, int goal,
                                        Result answer, long expected) {
        if (answer.distance() != expected) {
            throw new AssertionError("wrong distance");
        }
        if (expected == INF) {
            if (!answer.path().isEmpty()) {
                throw new AssertionError("unreachable but returned path");
            }
            return;
        }
        List<Integer> path = answer.path();
        if (path.isEmpty() || path.get(0) != start ||
                path.get(path.size() - 1) != goal ||
                path.size() > g.n) {
            throw new AssertionError("invalid path endpoints/size");
        }
        long cost = 0;
        for (int i = 1; i < path.size(); i++) {
            int u = path.get(i - 1), v = path.get(i);
            int cheapest = Integer.MAX_VALUE;
            for (Edge e : g.adj.get(u)) {
                if (e.to() == v) cheapest = Math.min(cheapest, e.cost());
            }
            if (cheapest == Integer.MAX_VALUE) {
                throw new AssertionError("path uses non-edge");
            }
            cost += cheapest;
        }
        if (cost != answer.distance()) {
            throw new AssertionError("path cost mismatch");
        }
    }

    private static void checkGraph(Graph g, Random rng) {
        for (int goal = 0; goal < g.n; goal++) {
            long[] exact = exactFiniteHeuristic(g, goal);
            long[] zero = new long[g.n];
            long[] admissible = new long[g.n];
            long[] real = bellmanFordOracle(g.reverse(), goal);
            for (int v = 0; v < g.n; v++) {
                if (real[v] != INF) {
                    admissible[v] = Math.min(real[v], rng.nextInt(6));
                }
            }
            for (int start = 0; start < g.n; start++) {
                long trueDistance = bellmanFordOracle(g, start)[goal];
                validateWitness(g, start, goal,
                        aStarConsistent(g, start, goal, zero), trueDistance);
                validateWitness(g, start, goal,
                        aStarConsistent(g, start, goal, exact), trueDistance);
                validateWitness(g, start, goal,
                        aStarReopen(g, start, goal, admissible), trueDistance);
            }
        }
    }

    private static Graph grid() {
        String[] rows = {"S.#.G", "..#..", "....."};
        int height = rows.length, width = rows[0].length();
        Graph g = new Graph(height * width);
        int[][] directions = {{1,0},{-1,0},{0,1},{0,-1}};
        for (int r = 0; r < height; r++) {
            for (int c = 0; c < width; c++) {
                if (rows[r].charAt(c) == '#') continue;
                for (int[] d : directions) {
                    int rr = r + d[0], cc = c + d[1];
                    if (rr >= 0 && rr < height && cc >= 0 && cc < width
                            && rows[rr].charAt(cc) != '#') {
                        g.add(r * width + c, rr * width + cc, 1);
                    }
                }
            }
        }
        return g;
    }

    private static void expectInvalid(Runnable call) {
        try {
            call.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    private static void verify() {
        Random rng = new Random(3592026L);
        int exhaustive = 0;
        int[] values = {-1, 0, 1, 2};
        for (int n = 1; n <= 3; n++) {
            ArrayList<int[]> arcs = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = 0; v < n; v++) {
                    if (u != v) arcs.add(new int[] {u, v});
                }
            }
            int cases = 1;
            for (int k = 0; k < arcs.size(); k++) cases *= 4;
            for (int code = 0; code < cases; code++) {
                Graph g = new Graph(n);
                int rest = code;
                for (int[] e : arcs) {
                    int cost = values[rest % 4];
                    rest /= 4;
                    if (cost >= 0) g.add(e[0], e[1], cost);
                }
                checkGraph(g, rng);
                exhaustive++;
            }
        }

        int seeded = 0;
        for (int n = 2; n <= 8; n++) {
            for (int trial = 0; trial < 100; trial++) {
                Graph g = new Graph(n);
                int m = rng.nextInt(3 * n + 5);
                for (int e = 0; e < m; e++) {
                    g.add(rng.nextInt(n), rng.nextInt(n), rng.nextInt(11));
                }
                checkGraph(g, rng);
                seeded++;
            }
        }

        Graph crafted = new Graph(4);
        crafted.add(0, 1, 3);
        crafted.add(0, 2, 1);
        crafted.add(2, 1, 1);
        crafted.add(1, 3, 2);
        crafted.add(2, 3, 10);
        long[] inconsistent = {4, 0, 3, 0};
        if (isConsistent(crafted, 3, inconsistent)) {
            throw new AssertionError("counterexample should be inconsistent");
        }
        if (aStarReopen(crafted, 0, 3, inconsistent).distance() != 4 ||
                unsafeNoReopenForDemonstration(crafted, 0, 3,
                        inconsistent).distance() != 5 ||
                aStarReopen(crafted, 0, 3, inconsistent).reopened() != 1) {
            throw new AssertionError("reopen counterexample failed");
        }
        expectInvalid(() -> aStarConsistent(crafted, 0, 3, inconsistent));
        expectInvalid(() -> aStarReopen(crafted, 0, 3,
                                      new long[] {0, 0, 0}));
        expectInvalid(() -> aStarReopen(crafted, 0, 3,
                                      new long[] {0, -1, 0, 0}));
        expectInvalid(() -> aStarReopen(crafted, -1, 3,
                                      new long[] {0, 0, 0, 0}));
        expectInvalid(() -> new Graph(0));
        expectInvalid(() -> crafted.add(0, 3, -1));

        Graph grid = grid();
        long[] manhattan = new long[15];
        for (int v = 0; v < manhattan.length; v++) {
            manhattan[v] = Math.abs(v / 5) + Math.abs(v % 5 - 4);
        }
        Result gridAStar = aStarConsistent(grid, 0, 4, manhattan);
        if (gridAStar.distance() != 8 || manhattan[0] != 4 ||
                bellmanFordOracle(grid, 0)[4] != 8) {
            throw new AssertionError("grid Manhattan test failed");
        }

        System.out.println("Exhaustive directed graphs: " +
                exhaustive + " PASS");
        System.out.println("Seeded directed graphs: " + seeded + " PASS");
        System.out.println("Admissible/consistent/reopening and paths: PASS");
        System.out.println("Grid Manhattan heuristic: PASS");
        System.out.println("Invalid-input cases: PASS");
    }

    public static void main(String[] args) {
        Graph g = new Graph(4);
        g.add(0, 1, 3);
        g.add(0, 2, 1);
        g.add(2, 1, 1);
        g.add(1, 3, 2);
        g.add(2, 3, 10);
        long[] consistent = {4, 2, 3, 0};
        long[] admissibleInconsistent = {4, 0, 3, 0};

        Result good = aStarConsistent(g, 0, 3, consistent);
        Result repaired = aStarReopen(g, 0, 3, admissibleInconsistent);
        Result wrong = unsafeNoReopenForDemonstration(
                g, 0, 3, admissibleInconsistent);

        System.out.println("Consistent A*: distance=" + good.distance()
                + " path=" + good.path() + " reopened=" + good.reopened());
        System.out.println("Inconsistent with reopen: distance="
                + repaired.distance() + " path=" + repaired.path()
                + " reopened=" + repaired.reopened());
        System.out.println("Unsafe no-reopen: distance=" + wrong.distance()
                + " path=" + wrong.path());
        System.out.println("Inconsistent heuristic accepted as consistent: "
                + isConsistent(g, 3, admissibleInconsistent));

        Graph grid = grid();
        long[] manhattan = new long[15];
        for (int v = 0; v < manhattan.length; v++) {
            manhattan[v] = Math.abs(v / 5) + Math.abs(v % 5 - 4);
        }
        Result gAStar = aStarConsistent(grid, 0, 4, manhattan);
        System.out.println("Grid Manhattan(start)=" + manhattan[0]
                + " shortest=" + gAStar.distance());
        System.out.println("Grid A* path=" + gAStar.path());
        verify();
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac AStarHeuristicLesson.java
java AStarHeuristicLesson
~~~

**Exact observed stdout:**

~~~text
Consistent A*: distance=4 path=[0, 2, 1, 3] reopened=0
Inconsistent with reopen: distance=4 path=[0, 2, 1, 3] reopened=1
Unsafe no-reopen: distance=5 path=[0, 1, 3]
Inconsistent heuristic accepted as consistent: false
Grid Manhattan(start)=4 shortest=8
Grid A* path=[0, 1, 6, 11, 12, 13, 8, 3, 4]
Exhaustive directed graphs: 4113 PASS
Seeded directed graphs: 700 PASS
Admissible/consistent/reopening and paths: PASS
Grid Manhattan heuristic: PASS
Invalid-input cases: PASS
~~~

The line **Unsafe no-reopen: distance=5** is the **intentionally wrong** output of the baseline illustrating the necessary condition; it is not an optimal output. Both safe versions return 4. The PASS lines at the end come from testing the algorithm against an independent oracle.

## 22. Exhaustive testing of 4,113 small graphs

The test suite generates simple directed graphs with n=1, 2, 3; for each non-self-loop arc u→v, there are four options:

~~~text
1. No edge.
2. Edge with cost 0.
3. Edge with cost 1.
4. Edge with cost 2.
~~~

With n vertices there are n(n−1) directed pairs u≠v, so the number of configurations is:

~~~text
n=1: 4^0 =    1.
n=2: 4^2 =   16.
n=3: 4^6 = 4096.

Total = 4113 graphs.
~~~

For **every start, goal pair** in each graph, the program compares A* against independently computed **Bellman–Ford** results. Three A* branches are tested:

1. h=0, consistent, no reopen.
2. h from **true distance to goal**, finitely adjusted on states that cannot reach the goal, consistent, no reopen.
3. Randomly generated bounded h≤h*(v), admissible yet not necessarily consistent, **with reopen**.

The test suite also verifies that the path returned by A* actually connects start to goal, uses only real edges, sums to the reported cost, and is not abnormally long. When start=goal, a single-vertex path with cost 0 is expected; when unreachable, the path must be empty.

The strength of this test is using **Bellman–Ford** rather than another A* variant as the oracle; thus it exposes bugs specific to priority/closed/reopen mechanics.

## 23. Testing 700 seeded graphs and boundary cases

The code uses `Random(3592026L)` to generate **100 graphs for each n=2..8**, totaling 700 directed graphs. Edge counts are random and endpoints are chosen independently, producing **self-loops and parallel edges**; integer weights lie in [0,10], including cost-0 edges.

For each graph, goal, and start, A* is compared against Bellman–Ford for the same three heuristic families as in exhaustive testing. Paths are verified by an edge-walking validator separate from A*'s relaxation steps.

Additional special cases:

- **Admissible-but-inconsistent counterexample:** reopen returns 4, no-reopen returns 5; verifies exactly one reopen in the demo.
- **Consistency check:** `aStarConsistent` rejects inconsistent h with IllegalArgumentException.
- **Manhattan grid:** h(start)=4, true cost=8, A* path matches.
- **Invalid inputs:** graph n=0, negative edge, negative start, negative h, wrong h length.
- **Disconnected graphs:** many INF cases verified across exhaustive and seeded sets.
- **Cost-0 paths:** cost-0 edges and self-loops must not create parent cycles because relaxation requires strict g reduction.

Passing tests do not replace the optimality proof, yet they raise confidence in the implementation across diverse state structures. For production applications, add tests for cost units, state transition constraints, n limits, and custom heuristics.

## 24. Limitations, extensions, and design questions

**Multiple goals:** if a goal set T exists, h(v) can be a lower bound to **any goal** while ensuring h(goal)=0 for all goals; stopping normally happens when popping a state in T. Never keep h(goal)=0 for just one goal if the algorithm is expected to accept a set.

**History-dependent heuristics:** if h(v) depends on path history rather than state v alone, it is no longer a true state function. You may need to **augment the state** (e.g., position and remaining fuel) to keep transitions and state evaluations valid.

**Weighted A\*:** using f=g+w·h with w>1 can steer more aggressively toward the goal, yet **no longer falls under the standard optimality guarantee** of unweighted admissible A*. Some variants carry bounded-suboptimality guarantees under specific conditions; never assume all scaled heuristics share identical guarantees.

**Bidirectional A\*:** searching from both ends requires a more careful stopping criterion and heuristic design than simply running two independent A* heaps and stopping at the first common vertex.

**Memory-bounded search:** A* can consume large RAM storing open, closed, best, and parent. IDA* or memory-bounded variants can help, though they change traversal, revisiting, and analysis.

**Dynamic environments:** if edge costs or obstacles change mid-search, old g, closed, and heuristics may become stale; replanning or incremental search algorithms with their own contracts are needed.

## 25. Common mistakes

1. Choosing a "close to goal" heuristic intuitively without proving **h≤h***.
2. Confusing **admissible** with **consistent**; the two properties are not equivalent.
3. Assuming admissibility alone suffices to **never reopen** closed states.
4. Forgetting the **h(goal)=0** requirement in the proof and API being used.
5. Using Manhattan on grids with cost-1 diagonal steps, causing overestimation.
6. Using Euclidean distance when edges cost less than geometric length without a proper scaling factor.
7. Using a heuristic in meters while g measures seconds, adding incompatible units.
8. Stopping as soon as the **goal is seen**, rather than when a valid goal entry is popped.
9. Mixing in unrelated concepts like residuals: A* does not use flow residuals; it only needs a **state-transition graph with edge costs** and proper relaxation. Do not conflate different algorithm models.
10. When best g decreases, updating g without updating parent or f.
11. Checking closed before filtering **stale heap entries**, causing valid entries to be skipped or stale ones expanded.
12. With an inconsistent heuristic, finding a better path to a closed node without setting closed=false.
13. Failing to handle s=t and states unable to reach the goal.
14. Mishandling parallel edges or cost-0 self-loops, creating parent cycles via equality updates.
15. Adding an edge or h to INF as if it were a finite number, causing overflow.
16. Assuming A* takes O(E log V) for all admissible heuristics, even with repeated reopening.
17. Assuming a dominating heuristic always reduces expanded counts in all cases and tie-breaks.
18. Producing a path not in the graph because parent stores vertices without edge verification.
19. Failing to distinguish **state** from **history** when costs/transitions depend on history.
20. Treating h=0 passing as proof that another heuristic is definitely admissible.
21. Using an inconsistent heuristic with a no-reopen API and trusting it because small examples happened to PASS.
22. Testing only one easy map without obstacles, unreachability, or cost 0.
23. Comparing two A* implementations against each other without an independent shortest-path oracle.
24. Failing to specify single vs. multiple goals, directed vs. undirected edges, and cost bounds.

## 26. Self-practice exercises

**Exercise 1 — Computing f:** on the four-vertex graph s,a,b,t from Section 11 with heuristic [4,0,3,0], write the g, h, f table after each pop. Explain why a is expanded before b the first time.

**Exercise 2 — Reopen:** trace the example by hand with and without reopening. At which step does g(a) drop from 3 to 2? Why can the goal be popped with cost 5 if a is not reopened?

**Exercise 3 — Checking the inequality:** with h=[4,2,3,0], check h(u)≤cost(u,v)+h(v) on every edge. Use consistency to prove h≤h*.

**Exercise 4 — Crafting a bad heuristic:** on a simple graph with edge A→G of cost 2, try h(A)=3. Distinguish the admissibility failure from the consistency failure when h(G)=0.

**Exercise 5 — Grid map:** on grid S.#.G / ..#.. / ....., compute Manhattan and find the shortest 4-directional path. Why is the actual length 8 even though start's heuristic is 4?

**Exercise 6 — Diagonal moves:** construct an 8-directional grid with cost 1, prove Manhattan can overestimate via (0,0)→(1,1). Try the Chebyshev heuristic and verify consistency on every step.

**Exercise 7 — Dijkstra:** set h=0 in A*, run on the example graph, and compare path and expanded count with exact h; explain the role of tie-breaking when multiple entries share the same f.

**Exercise 8 — Disconnected graph:** add an unreachable goal and confirm the algorithm returns INF and an empty path. Check the necessity of comparing g with INF before adding.

**Exercise 9 — Oracle:** write an independent Bellman–Ford and generate all 3-vertex graphs with absent or cost-0/1/2 edges. Compare the three A* variants and verify returned path costs.

**Exercise 10 — Parent:** for a graph with parallel edges, modify the code to store edge ID as predecessor. Compare the reconstructed path's cost with bestG[goal].

**Exercise 11 — Relaxed heuristic:** pick a state-space game and drop a constraint to form an easier problem. Prove the relaxed optimal distance is a lower bound, and check consistency under exact transitions.

**Exercise 12 — Measuring cost:** measure expanded count and runtime for h=0, Manhattan, and a stronger heuristic across multiple grids with walls. Do not conclude from a single sample; hold tie-breaking fixed and account for h computation time.

**Conclusion:** A* uses **f=g+h** to prioritize states with low spent cost and low estimated cost to the goal. An **admissible** heuristic never exceeds true remaining cost; a **consistent** heuristic also satisfies the per-edge inequality, implying admissibility and allowing permanent closing. If a heuristic is **admissible yet inconsistent**, preserving optimality in graph search requires **reopening** when g improves. A safe way to design heuristics is from a **proven lower bound** matching the state-transition model, such as Manhattan on 4-directional grids. Combining proofs, counterexample traces, path validation, and independent oracles builds a much firmer grasp of A* than merely memorizing f=g+h.
