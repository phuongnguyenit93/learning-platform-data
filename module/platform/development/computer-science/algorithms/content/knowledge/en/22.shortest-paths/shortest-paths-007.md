# Distinguishing No Path from No Finite Distance

When solving **shortest paths on weighted graphs**, not every answer is a finite number. There are two fundamentally different situations that are often lumped together: **no path exists** from the source to the target, and **a path exists yet total weight can decrease infinitely** by repeating a negative cycle. A third case can have a **finite shortest distance**, even if that value is negative or huge.

With source `s` and target `t`, the standard shortest-walk problem must distinguish:

1. **UNREACHABLE:** no walk exists from `s` to `t`; by mathematical convention, `d(s,t)=+∞`.
2. **FINITE(x):** a walk exists and there is a **finite minimum cost `x`**, which may be negative, zero, or positive.
3. **NEGATIVE_INFINITY (NEG_INF):** a walk exists from `s` to `t`, yet one can loop around a negative cycle arbitrarily many times before reaching `t`, so cost decreases with no lower bound. Then `d(s,t)=−∞`, though no finite walk attains the exact sum `−∞`.

**Most important theorem:** A target `t` is `NEG_INF` if and only if there exists a negative cycle **reachable from `s`**, and from that negative cycle **`t` is reachable**. Merely detecting that the graph has a negative cycle somewhere is insufficient.

This lesson belongs to **Shortest Paths**, presenting the mathematical meaning, Bellman–Ford, arc-wise impact propagation, handling large numbers, standalone Java 17+ code, examples, and independent testing.

## 1. Walk, Path, and Shortest Distance

Given a directed graph `G=(V,E)`. Each arc `e` has weight `w(e)`, which may be negative. A **walk** from `s` to `t` is a sequence of vertices starting at `s` and ending at `t`, with a properly oriented arc between each consecutive pair. A walk **may repeat vertices and arcs**.

The cost of walk `P` equals the **sum of weights of the traversed arcs**, counting repetitions. Define shortest distance under this model:

**d(s,t) = inf {cost(P) : P is a walk from s to t}.**

The infimum is the greatest lower bound. If the set contains no walks, we adopt `+∞`. If cost can be reduced arbitrarily, the infimum is `−∞`, not an attained finite minimum.

A **simple path** is a path that does not repeat vertices. In a finite graph, the number of simple paths between two vertices is finite, so if a simple path exists, the minimum cost over simple paths remains **finite**, even if the graph contains negative cycles. The `NEG_INF` case in this lesson assumes walks are allowed to repeat cycles.

Example with arc `1→2` weight 2, self-loop `2→2` weight `−5`, and arc `2→3` weight 4:

- Simple path `1→2→3` costs 6.
- A walk taking the self-loop at 2 `k` times before going to 3 costs `6−5k`.
- As `k` grows, cost drops unboundedly, so under shortest-walk `d(1,3)=−∞`.

If a problem forbids repeating vertices or edges, solve that exact constrained problem; never automatically conclude `NEG_INF` solely from the presence of a negative cycle.

## 2. The Three States Through Examples

**Example A — unreachable:**

~~~text
1 --(4)--> 2       3 --(7)--> 4

Source s=1.
d(1,2)=4.
d(1,3)=+INF, d(1,4)=+INF: UNREACHABLE.
~~~

There is no connection from 1 to `{3,4}`. Regardless of what weight arc `3→4` has, no walk can be formed from 1 to 4.

**Example B — negative yet finite value:**

~~~text
1 --(8)--> 2 --(2)--> 4
 \         ^
  \(5)     |(-9)
    v      |
     3 ----+
      \--(20)--> 4

Path 1->3->2->4: 5-9+2=-2.
No negative cycle.
d(1,4)=-2 is FINITE(-2).
~~~

A value less than 0 is not `−∞`.

**Example C — path exists yet no finite minimum:**

~~~text
1 --(2)--> 2 --(1)--> 3 --(3)--> 4
            ^          |
            +---(-4)---+

Cycle 2->3->2 has sum -3.
Cost to 4 after k loops: 6-3*k.
d(1,4)=-INF.
~~~

Vertex 4 is completely **reachable**; do not report `UNREACHABLE`.

## 3. Which Targets Does a Negative Cycle Affect?

Consider:

~~~text
1 -> 2 (2)
2 -> 3 (1)
3 -> 2 (-4)
3 -> 4 (3)

1 -> 5 (10)
5 -> 6 (-2)
6 -> 7 (1)
~~~

Cycle `2→3→2` sums to `−3`, reachable from source 1. However, from that cycle there is no path to 5, 6, 7.

| Vertex | Result from Source 1 | Explanation |
| ---: | --- | --- |
| 1 | `FINITE(0)` | Cannot return to 1 from the cycle |
| 2 | `NEG_INF` | Lies on the negative cycle |
| 3 | `NEG_INF` | Lies on the negative cycle |
| 4 | `NEG_INF` | Reachable from the cycle via `3→4` |
| 5 | `FINITE(10)` | Branch unaffected by the cycle |
| 6 | `FINITE(8)` | Takes `1→5→6` |
| 7 | `FINITE(9)` | Takes `1→5→6→7` |

If arc `4→7` were added, 7 would also become `NEG_INF`, because a walk from the negative cycle to 7 would then exist.

**Important:** a negative cycle reachable from the source **does not make every vertex reachable from the source have distance `−∞`**. Only targets lying **downstream** of a reachable negative cycle are affected.

If a negative cycle sits in a component unreachable from the source, vertices there are **`UNREACHABLE`**, not `NEG_INF`.

## 4. The `−∞` Characterization Theorem and Proof

In a finite graph, `d(s,t)=−∞` if and only if there exists a cycle `C` of negative total weight satisfying:

**`s` has a walk to `C` and `C` has a walk to `t`.**

**Sufficiency:** let `A` be the cost of segment `s→C`, `B` the cost of segment `C→t`, and `W<0` the cost of one loop around `C`. Repeating `C` `k` times and then going to `t` costs `A+kW+B`. As `k→∞`, cost `→−∞`.

**Necessity:** if `s→t` walks exist with unboundedly decreasing cost, long walks can be decomposed into a simple path plus closed loops repeated/inserted. If no negative cycle were both reachable from `s` and able to reach `t`, stripping nonnegative closed parts would never increase cost. Only finitely many simple paths remain, so cost would be bounded below—a contradiction. Hence a negative cycle affecting `t` must exist.

Corollaries:

- **Positive** cycles never aid minimization.
- A cycle of total weight **0** can yield infinitely many equal-cost walks, yet the minimum remains finite if no relevant negative cycle exists.
- A **descendant vertex** of a negative cycle also has value `−∞`, even if that vertex itself does not belong to the cycle.
- A vertex that only has a path **to the cycle** with no path **from the cycle back to it** does not automatically become `NEG_INF`.

## 5. Bellman–Ford: Computing Candidate Values

Bellman–Ford allows negative weights and runs on an arc list.

Initialization:

**`dist[s]=0`**; for every `v` other than `s`, no walk has been found yet so `dist[v]` holds status **`UNSET`**.

Relaxing arc `u→v` of weight `w`:

- If `u` has no walk from the source yet, skip.
- If `v` has no value yet, set `dist[v]=dist[u]+w`.
- If `v` already has a value, update when `dist[u]+w < dist[v]`.

Pseudocode:

~~~text
dist[s] = 0
dist[v != s] = UNSET

for pass = 1 .. n-1:
    changed = false
    for each arc u->v in E:
        if dist[u] is unset:
            continue
        cand = dist[u] + weight(u,v)
        if dist[v] is unset or cand < dist[v]:
            dist[v] = cand
            changed = true
    if not changed:
        break
~~~

**Why `n−1` passes?** Any reachable vertex has a simple path from the source consisting of at most `n−1` arcs. Across `n−1` full passes over all arcs, reachability and simple-path costs propagate to every reachable vertex, regardless of arc ordering in the input.

If **no negative cycle is reachable from `s`**, values at reachable vertices after `n−1` passes are the exact finite shortest distances. If a negative cycle exists, `dist` values at some vertices may continue decreasing; **do not print immediately** without checking negative-cycle impact.

### Never Add to `INF`

If `dist[u]` has no walk yet, computing `INF+w` is meaningless. In code, verify `dist[u]` exists before adding. Adding `Long.MAX_VALUE` to another number can overflow and create a bogus path.

## 6. Extra Scan Detecting Negative-Cycle Seeds

After `n−1` relaxation passes, scan all arcs **one more time**. If `u` is reachable and:

**`dist[u]+w(u,v) < dist[v]`**,

then `v` can still be improved. This signals the influence of a reachable negative cycle. Mark `v` as a **seed**.

~~~text
negative[*] = false
queue = empty

for each arc (u,v,w):
    if dist[u] exists and dist[v] exists:
        if dist[u]+w < dist[v]:
            if not negative[v]:
                negative[v] = true
                queue.push_back(v)
~~~

Updating `dist` on this pass is unnecessary: numbers at affected vertices are no longer finite minima. We only need the seeds to identify the **`NEG_INF` region**.

Why not label only vertices on a single cycle? Because from the cycle one can continue across many arcs to other vertices. Descendant vertices likewise lack a finite minimum.

## 7. BFS Propagating Negative-Cycle Influence

From all seeds, run BFS along the **forward outgoing arc direction**:

~~~text
while queue not empty:
    u = queue.pop_front()
    for v in outgoing[u]:
        if not negative[v]:
            negative[v] = true
            queue.push_back(v)
~~~

If the cost to `u` can drop arbitrarily, appending an arc `u→v` of finite weight produces walks to `v` dropping arbitrarily. Thus `v` is also `NEG_INF`. The argument propagates along chains of arcs.

**Do not propagate backward along incoming arcs.** If `t→u` and `u` belongs to a negative cycle, there might be no way from the cycle to `t`, so `t` cannot be labeled `NEG_INF` merely because `t` leads into `u`.

After propagation:

~~~text
if dist[v] does not exist:
    kind[v] = UNREACHABLE
else if negative[v]:
    kind[v] = NEG_INF
else:
    kind[v] = FINITE
    value[v] = dist[v]
~~~

Classification relies on two facts: **whether a walk to `v` exists** and **whether cost to `v` can be lowered infinitely**.

## 8. Do Not Use One Sentinel Number for Three Meanings

Some hasty implementations:

- Use `−1` for `UNREACHABLE`: fails when the true finite minimum is `−1`.
- Use `INF=10¹⁵`: fails when the finite minimum exceeds `10¹⁵`.
- Use `Long.MIN_VALUE` for `NEG_INF`: can collide with a large-magnitude finite distance or overflow.
- Add to `Long.MAX_VALUE` for an unreached `u`: can produce bogus negative numbers and trigger false negative-cycle reports.

Reliable solution:

1. Keep **reachability flag/status** separate from numeric values.
2. Add weights only when an arc's tail **has already been reached**.
3. Pick a sufficiently wide numeric type or explicitly prove total-weight bounds.
4. Keep a separate **`Kind`** for `UNREACHABLE`, `FINITE`, and `NEG_INF`.
5. Return numeric values only for `Kind.FINITE`.

In the Java example, **`BigInteger`** is used for costs, and **`null`** represents no walk yet. Thus two arcs weighted `Long.MAX_VALUE` and `1` produce a finite distance exceeding `long` without being misclassified as `INF`.

## 9. Standalone Java 17+: Three-State Classification

The program accepts a **directed** graph with vertices numbered `1..n` and `long`-weighted arcs. It uses `BigInteger` for total costs. Because an empty graph `n=0` has no valid source for the single-source problem, the program requires `n≥1`.

~~~java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public class ShortestDistanceStatesDemo {

    enum Kind {
        UNREACHABLE, FINITE, NEGATIVE_INFINITY
    }

    record Edge(int from, int to, long weight) {}

    record Answer(Kind[] kinds, BigInteger[] finiteValues) {
        String describe(int vertex) {
            if (vertex < 1 || vertex > kinds.length) {
                throw new IllegalArgumentException("Invalid target");
            }
            int i = vertex - 1;
            return switch (kinds[i]) {
                case UNREACHABLE -> "UNREACHABLE";
                case NEGATIVE_INFINITY -> "NEG_INF";
                case FINITE -> finiteValues[i].toString();
            };
        }
    }

    static Answer classify(int n, int source, Edge[] edges) {
        if (n <= 0 || source < 1 || source > n) {
            throw new IllegalArgumentException(
                    "Require n>=1 and source in 1..n");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> outgoing = new ArrayList<>(n);
        for (int u = 0; u < n; u++) {
            outgoing.add(new ArrayList<>());
        }
        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");
            if (e.from() < 1 || e.from() > n
                    || e.to() < 1 || e.to() > n) {
                throw new IllegalArgumentException(
                        "Endpoint outside 1..n");
            }
            outgoing.get(e.from() - 1).add(e.to() - 1);
        }

        BigInteger[] dist = new BigInteger[n];
        dist[source - 1] = BigInteger.ZERO;

        // Up to n-1 rounds of relaxations.
        for (int pass = 1; pass < n; pass++) {
            boolean changed = false;
            for (Edge e : edges) {
                int u = e.from() - 1;
                int v = e.to() - 1;
                if (dist[u] == null) {
                    continue;
                }
                BigInteger cand = dist[u].add(
                        BigInteger.valueOf(e.weight()));
                if (dist[v] == null
                        || cand.compareTo(dist[v]) < 0) {
                    dist[v] = cand;
                    changed = true;
                }
            }
            if (!changed) {
                break;
            }
        }

        // Seeds: vertices whose distance can still improve.
        boolean[] negative = new boolean[n];
        Deque<Integer> queue = new ArrayDeque<>();
        for (Edge e : edges) {
            int u = e.from() - 1;
            int v = e.to() - 1;
            if (dist[u] == null || dist[v] == null) {
                continue;
            }
            BigInteger cand = dist[u].add(
                    BigInteger.valueOf(e.weight()));
            if (cand.compareTo(dist[v]) < 0 && !negative[v]) {
                negative[v] = true;
                queue.addLast(v);
            }
        }

        // Descendants of negative-cycle influence are NEG_INF.
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : outgoing.get(u)) {
                if (!negative[v]) {
                    negative[v] = true;
                    queue.addLast(v);
                }
            }
        }

        Kind[] kind = new Kind[n];
        BigInteger[] value = new BigInteger[n];
        for (int v = 0; v < n; v++) {
            if (dist[v] == null) {
                kind[v] = Kind.UNREACHABLE;
            } else if (negative[v]) {
                kind[v] = Kind.NEGATIVE_INFINITY;
            } else {
                kind[v] = Kind.FINITE;
                value[v] = dist[v];
            }
        }
        return new Answer(kind, value);
    }

    static void show(String title, int n, int source,
                     Edge... edges) {
        Answer ans = classify(n, source, edges);
        StringBuilder text = new StringBuilder(title + ": ");
        for (int vertex = 1; vertex <= n; vertex++) {
            if (vertex > 1) {
                text.append("; ");
            }
            text.append("v").append(vertex).append("=")
                    .append(ans.describe(vertex));
        }
        System.out.println(text);
    }

    public static void main(String[] args) {
        show("Finite and unreachable", 5, 1,
                new Edge(1, 2, 3),
                new Edge(2, 3, -1),
                new Edge(1, 4, 7));

        show("Reachable negative cycle", 7, 1,
                new Edge(1, 2, 2),
                new Edge(2, 3, 1),
                new Edge(3, 2, -4),
                new Edge(3, 4, 3),
                new Edge(1, 5, 10),
                new Edge(5, 6, -2),
                new Edge(6, 7, 1));

        show("Unreachable negative cycle", 5, 1,
                new Edge(1, 2, 4),
                new Edge(2, 3, 6),
                new Edge(4, 5, -3),
                new Edge(5, 4, 1));

        show("Negative edges but finite", 4, 1,
                new Edge(1, 2, 8),
                new Edge(1, 3, 5),
                new Edge(3, 2, -9),
                new Edge(2, 4, 2),
                new Edge(3, 4, 20));

        show("Zero cycle", 3, 1,
                new Edge(1, 2, 0),
                new Edge(2, 1, 0),
                new Edge(2, 3, -2));

        show("Source affected", 2, 1,
                new Edge(1, 2, 0),
                new Edge(2, 1, -1));

        show("Single vertex", 1, 1);

        show("Negative self loop", 1, 1,
                new Edge(1, 1, -2));

        show("No edges", 3, 1);

        show("Beyond long range", 3, 1,
                new Edge(1, 2, Long.MAX_VALUE),
                new Edge(2, 3, 1));
    }
}
~~~

Save as **ShortestDistanceStatesDemo.java**, compile and run with JDK 17 or newer:

~~~bash
javac -encoding UTF-8 ShortestDistanceStatesDemo.java
java ShortestDistanceStatesDemo
~~~

Output:

~~~text
Finite and unreachable: v1=0; v2=3; v3=2; v4=7; v5=UNREACHABLE
Reachable negative cycle: v1=0; v2=NEG_INF; v3=NEG_INF; v4=NEG_INF; v5=10; v6=8; v7=9
Unreachable negative cycle: v1=0; v2=4; v3=10; v4=UNREACHABLE; v5=UNREACHABLE
Negative edges but finite: v1=0; v2=-4; v3=5; v4=-2
Zero cycle: v1=0; v2=0; v3=-2
Source affected: v1=NEG_INF; v2=NEG_INF
Single vertex: v1=0
Negative self loop: v1=NEG_INF
No edges: v1=0; v2=UNREACHABLE; v3=UNREACHABLE
Beyond long range: v1=0; v2=9223372036854775807; v3=9223372036854775808
~~~

### Code Explanation

- **`dist[v]==null`** represents no discovered walk. After `n−1` passes, it also means `UNREACHABLE`.
- **`BigInteger`** prevents overflow when total weight exceeds `long` range.
- **The extra scan** collects still-decreasing vertices as seeds; tentative numbers at these vertices are not used as answers.
- **BFS along `outgoing`** propagates impact to all vertices reachable from negative-cycle regions.
- Only **`Kind.FINITE`** carries a numeric value. `UNREACHABLE` and `NEGATIVE_INFINITY` have no finite distance to print.

### Complexity

Up to `n−1` passes scanning `m` arcs: `O(nm)` relaxations. Seed scan `O(m)`, propagation `O(n+m)`, totaling **`O(nm+n+m)`** arithmetic operations, using **`O(n+m)`** memory. With `BigInteger`, each addition/comparison adds bit-length cost.

## 10. Proof That the Classification Is Exact

**UNREACHABLE:** If a vertex gets a non-null `dist`, it must have propagated from `dist[source]=0` along a real chain of arcs, so it is definitely reachable. If a vertex is reachable, a simple path of at most `n−1` arcs exists; after enough relaxation passes it receives a `dist`. Hence `dist` is `null` if and only if no walk exists from `s`.

**NEG_INF:** An arc still relaxable after `n−1` passes indicates the influence of a reachable negative cycle. Every seed can achieve arbitrarily low cost; every descendant of a seed along outgoing arcs can as well. Conversely, if target `t` has infimum `−∞`, there must exist a negative cycle reachable from `s` and leading to `t`. Remaining improvements on pass `n` lie in or downstream of that affected region, and BFS propagates to `t`.

**FINITE:** If `t` is reachable yet unaffected by any negative cycle, stripping nonnegative loops from a walk never increases cost. An optimal simple path of at most `n−1` arcs exists; Bellman–Ford has processed enough arcs and returns the exact minimum value.

Thus all three states are classified precisely according to the shortest-walk definition.

## 11. Comparison with BFS, Dijkstra, DAG, and Floyd–Warshall

| Input Type | Suitable Algorithm | Can `NEG_INF` Occur? |
| --- | --- | --- |
| Unweighted graph, each edge costs 1 | BFS | No |
| Nonnegative weights | Dijkstra | No |
| DAG with negative weights allowed | Relax in topological order | No |
| Negative edges and possible negative cycles | Bellman–Ford + propagation | Yes |
| All pairs needed, relatively small `n` | Floyd–Warshall + negative-cycle check | Yes |

**BFS:** if unreachable then unreachable; if reachable then finite edge-count distance. No negative cycles since every edge adds `+1`.

**Dijkstra:** applies to nonnegative weights under the standard proof. With negative weights, standard Dijkstra is no longer guaranteed correct, even if the graph has no negative cycles.

**DAG:** has no cycles to repeat, so even with negative arcs, every reachable vertex has a finite shortest distance. Topological relaxation runs in `O(n+m)`.

**Floyd–Warshall:** after computing table `d[i][j]`, a pair `(s,t)` is `NEG_INF` if there exists `k` satisfying `s` reaches `k`, **`d[k][k]<0`**, and `k` reaches `t`. A negative cycle existing somewhere in the graph is **not** enough to mark every pair.

## 12. Case Where Source Equals Target

For `s=t`, the empty walk of cost 0 always exists. Yet `d(s,s)=0` is not guaranteed.

Example:

~~~text
1 -> 2 (0)
2 -> 1 (-1)
~~~

One can repeat loop `1→2→1` multiple times, making cost `s→s` equal `−1, −2, −3, ...` so `d(1,1)=NEG_INF`.

Conversely, if source 1 only reaches negative cycle `2↔3` yet from there **no arc returns to 1**, `d(1,1)=FINITE(0)`, even though `d(1,2)` and `d(1,3)` may be `NEG_INF`.

**Condition for source itself to be `NEG_INF`:** there is a negative cycle reachable from `s` **and that cycle has a path back to `s`**.

## 13. Undirected Graphs and Negative Edges

If an undirected edge `{u,v}` has weight `w<0` and shortest walks allow reusing edges, one can walk **`u→v→u`** totaling `2w<0`, and repeat. When modeling an undirected edge as two opposite arcs, it forms a two-step negative closed directed walk.

In a simple undirected graph, walking back and forth across the same edge is not necessarily called a **simple cycle**; the precise phrasing is a **negative-weight closed walk**. It still suffices to yield `−∞` when edge repetition is allowed.

If a problem permits only simple paths or forbids repeating edges, this move is invalid. Check the problem's path rules carefully.

Vertices in components unreachable from the source remain `UNREACHABLE`, even if those components contain negative edges.

## 14. Testing with an Independent Oracle

For small graphs `n≤8` with small weights, write a **Floyd–Warshall** reference:

1. Initialize `d[i][i]=0` and `d[i][j]=` smallest weight of arcs `i→j`; pairs without an arc get `+INF`.
2. For each intermediate vertex `k`, update `d[i][j]=min(d[i][j],d[i][k]+d[k][j])` when intermediate values are finite.
3. For source `s`, target `t`:
   - If `d[s][t]` is `+INF` → `UNREACHABLE`.
   - If there exists `k` where `s` reaches `k`, `d[k][k]<0`, and `k` reaches `t` → `NEG_INF`.
   - Otherwise → `FINITE(d[s][t])`.

Compare all status labels and finite values of Bellman–Ford against the oracle across many random graphs containing:

- Negative edges without cycles.
- Negative self-loops, 2-vertex or larger negative cycles.
- Zero-weight and positive cycles.
- Negative cycles in unreachable regions.
- Reachable negative cycles that cannot reach all vertices.
- Multiple parallel arcs between the same endpoints.
- Edgeless graphs, single-vertex graphs, and source equals target.

**Testing does not replace proofs** of continued relaxation and directional propagation. A wrong `NEG_INF`-labeling bug occurring only in specific graph structures can slip past many random tests unless boundary cases are designed.

## 15. Common Mistakes

1. **Conflating no path with existing paths whose cost decreases without bound.**
2. **Using `−1` for unreachable** in graphs with valid negative distances.
3. **Printing `dist` after `n−1` passes** without detecting and propagating negative cycles.
4. **Marking every vertex `NEG_INF` whenever a negative cycle exists anywhere**, regardless of source.
5. **Source reaches a negative cycle and then marking every reachable vertex `NEG_INF`**, ignoring branches unreachable from the cycle.
6. **Propagating negative influence backward along incoming arcs**, wrongly marking upstream vertices before the cycle.
7. **Labeling only vertices on the cycle**, forgetting descendant vertices.
8. **Labeling only relaxable seeds**, without running BFS/DFS forward.
9. **Not checking whether `dist[u]` exists** before adding.
10. **Choosing `INF` smaller than valid distances**, causing false `UNREACHABLE` conclusions.
11. **`long` overflow**, creating fake improvements resembling a negative cycle.
12. **Assuming negative weights imply `NEG_INF`**, even without cycles.
13. **Assuming a 0-cycle is a negative cycle.**
14. **Confusing infinitely many walks with having no finite minimum.**
15. **Not distinguishing shortest walks from simple paths**, repeating cycles illegally.
16. **Assuming `d(s,s)` is always 0**, overlooking negative cycles returning to the source.
17. **Using Dijkstra arbitrarily with negative weights**.
18. **Reusing results from one source to answer another source**.
19. **Reading tentative values at `NEG_INF` vertices as finite answers**.
20. **Marking all pairs `NEG_INF` in Floyd–Warshall merely because `d[k][k]<0` somewhere**.
21. **Not testing parallel arcs and negative self-loops**.
22. **Treating `−∞` as the sum of a finite walk**, rather than an unattained infimum.

## 16. Self-Check Questions

**Question 1.** With no walk from `s` to `t`, how is `d(s,t)` denoted?  
**Answer:** `UNREACHABLE`, denoted `+∞` by convention.

**Question 2.** A walk from `s` to `t` exists, and a negative cycle reachable from `s` leads to `t`. Status?  
**Answer:** `NEG_INF`, because the cycle can be repeated to lower cost without bound.

**Question 3.** Negative edges exist, yet the graph is a DAG. Can `NEG_INF` occur?  
**Answer:** No. A DAG has no cycles, so reachable vertices have finite minima.

**Question 4.** How does a negative cycle in a component unreachable from `s` affect results?  
**Answer:** It does not; vertices in that component are `UNREACHABLE` from `s`.

**Question 5.** A negative cycle is reachable from `s` yet has no path to `t`; does `t` automatically become `NEG_INF`?  
**Answer:** No. If `t` is reachable via another branch, `t` can still be `FINITE`.

**Question 6.** Why does Bellman–Ford perform an extra scan after `n−1` passes?  
**Answer:** To find still-relaxable arcs serving as seeds for vertices affected by negative cycles.

**Question 7.** From the seeds, in which direction does propagation travel?  
**Answer:** Along outgoing arcs, because only vertices reachable from negative regions are affected.

**Question 8.** Does a weight-0 cycle make `d(s,t)=−∞`?  
**Answer:** No; repeating a 0-cycle does not decrease cost.

**Question 9.** For `s=t`, is `d(s,s)` always 0?  
**Answer:** No; if a negative cycle can be traversed and return to `s`, `d(s,s)=−∞`.

**Question 10.** What condition is required to label pair `(s,t)` as `NEG_INF` after Floyd–Warshall?  
**Answer:** There exists `k` such that `s` reaches `k`, `d[k][k]<0`, and `k` reaches `t`.

**Question 11.** Why use `BigInteger` in the demo?  
**Answer:** To avoid confusing very large finite distances with `INF` or causing overflow.

**Question 12.** If shortest paths must not repeat vertices, can a negative cycle be repeated?  
**Answer:** No. The simple-path model must be followed.

## 17. Summary

Three shortest-path states must be kept independent:

- **`UNREACHABLE`:** no walk; `d=+∞`.
- **`FINITE(d)`:** walk exists and a finite minimum exists.
- **`NEG_INF`:** walk exists yet no finite minimum exists; `d=−∞` due to negative-cycle influence.

For graphs with negative weights, **Bellman–Ford + propagation** is the standard method:

1. Initialize source to 0, others unreachable; never add to an `INF` sentinel.
2. Relax up to `n−1` passes.
3. Find arcs still decreasing in the next pass to collect seeds.
4. Run BFS/DFS along **outgoing arc directions**.
5. `UNREACHABLE` if no walk exists; `NEG_INF` if marked; `FINITE` otherwise.
6. Never confuse a large negative value with negative infinity, or a large positive value with unreachable.

**Question to ask yourself:** “Is there no finite distance because **no walk exists at all**, or because **a walk exists yet its cost can decrease forever**?” Answering this correctly guides the right algorithm and output format.
