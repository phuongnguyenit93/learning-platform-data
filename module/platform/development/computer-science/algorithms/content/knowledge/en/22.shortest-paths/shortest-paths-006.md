# Detecting Negative Cycles Reachable from the Source

In the **shortest-path problem on weighted directed graphs**, a **negative-weight cycle** is a cycle whose edge weights sum to less than 0. When a negative cycle can be reached from source `s`, one can traverse the cycle repeatedly to reduce a walk's total weight. Yet a negative cycle's impact does not automatically spread across the entire graph: it only affects vertices reachable **from that negative cycle**.

Therefore, in the **single-source** shortest-path problem from `s`, three states of a vertex `v` must be distinguished:

- **UNREACHABLE**: no directed path from `s` to `v`, conventionally denoted distance `+∞`.
- **Finite distance**: a path from `s` to `v` exists, and no negative cycle is both reachable from `s` and able to reach `v`.
- **-INF**: there exists a negative cycle `C` such that `s⇝C⇝v`; the total weight of `s→v` walks can decrease without bound, so distance is described as `−∞`.

The classic method for detecting negative cycles **reachable from the source** is **Bellman–Ford**. After up to `V−1` passes relaxing all edges, the algorithm executes a **`V`-th pass**. If an update still occurs starting from an already reached vertex, we have proven there is a negative cycle reachable from the source. A witnessing cycle can be reconstructed via the `predecessor` array, while the set of **all** vertices with distance `−∞` must be found by propagating along directed edges from every vertex still updated in the final pass.

This lesson belongs to **Shortest Paths**, focusing on **detecting negative cycles reachable from the source** — as opposed to detecting a negative cycle anywhere in the graph. It explains definitions, invariants, correctness proofs, manual examples, unreachable states, cycle reconstruction, affected regions, arithmetic limits, a complete Java 17+ program, independent random testing, and common pitfalls.

## 1. Graph Model, Paths, and Negative Cycles

Given a directed graph `G=(V,E)` with `n` vertices numbered from `0` to `n−1`. An edge `(u,v,w)` goes **from `u` to `v`**, with integer weight `w` that can be negative, zero, or positive. The graph may have parallel edges and self-loops.

A **walk** from `s` to `t` is a sequence of consecutive directed edges, **allowing repeated vertices and edges**. The walk weight is the sum of its edge weights. If every `s→t` walk has cost greater than or equal to some finite number and a walk achieves that number, we call it the shortest distance `d(s,t)`.

If a walk can traverse a cycle `C` with total weight `W(C)<0`, by repeating `C` `k` times:

**`cost_k=A+k·W(C)+B`**,

where `A` is the cost from `s` to `C`, and `B` is the cost from `C` to `t`. As `k` grows without bound, `cost_k→−∞`. Hence **no finite shortest path exists**, even though every individual walk still has finite total weight.

**Exact condition:** there exists a negative cycle `C` with paths from **s to C** and from **C to t**. Merely having a negative cycle somewhere in the graph is **not enough**.

### Negative Edges Are Not Negative Cycles

Suppose edge `0→1` has weight `−5` and `1→2` has weight `+2`, with no edge returning. With source 0, `d(0,1)=−5` and `d(0,2)=−3` are both finite. There is no negative cycle.

Conversely, if `1→2` has weight `+2` and `2→1` has weight `−4`, cycle `1→2→1` sums to **−2**. If `s` can reach 1, we can repeat the cycle to lower costs to 1, 2, and every vertex reachable from them.

### Disconnected Components and Edge Direction

If a negative cycle lies only in a region **unreachable from the source**, Bellman–Ford from the source must not report a reachable negative cycle. An edge going only **from the cycle to `s`** is also insufficient: what matters is **s reaching the cycle**, not the reverse.

If a problem asks “does the graph have a negative cycle anywhere?”, one can add a **super-source** connected to all vertices with weight-0 edges, or use a variant initializing all `dist` to 0. However, that approach **is unsuitable** when the problem specifies negative cycles **reachable from a given source `s`**.

## 2. Example of Three Distance Categories

Consider a 6-vertex graph with source 0 and edges:

| From | To | Weight |
|---:|---:|---:|
| 0 | 1 | +1 |
| 1 | 2 | +2 |
| 2 | 1 | −4 |
| 2 | 3 | +2 |
| 3 | 4 | +2 |
| 0 | 5 | +10 |

Cycle `1→2→1` has weight `2−4=−2`. Source 0 reaches the cycle via `0→1`, and from the cycle 3 and 4 are reachable. Yet the cycle has no path to 0 or 5.

Conclusions:

- Vertex 0: `d(0,0)=0`, because there is no path from the cycle back to 0.
- Vertices 1, 2: lie on the negative cycle, distance is **−∞**.
- Vertices 3, 4: **downstream of the cycle**, also have distance **−∞**.
- Vertex 5: only receives path `0→5` of weight 10, so its distance stays **10**, not `−∞`.

Classification in vertex order `0..5`:

~~~text
[0, -INF, -INF, -INF, -INF, 10]
~~~

A common bug is seeing a reachable negative cycle and immediately writing `-INF` for **all vertices reachable from the source**; that is wrong for vertex 5.

### Unreachable Negative-Cycle Example

Keep source 0, with edges:

`0→1` (+4), `0→2` (+5), `1→2` (−2), `2→3` (+3), `4→5` (−10), `5→4` (+1).

Cycle `4→5→4` has weight `−9`, yet there is no path from 0 to 4 or 5. Thus the result from source 0 is:

~~~text
[0, 4, 2, 5, UNREACHABLE, UNREACHABLE]
~~~

and the check for a **negative cycle reachable from source 0** returns **false**.

## 3. Relaxation: The Core Transition of Bellman–Ford

For each directed edge `u→v` of weight `w`, if a walk from source `s` to `u` totaling `dist[u]` is known, we can append that edge to form a walk from `s` to `v` costing:

**`candidate=dist[u]+w`.**

If `v` has no discovered walk yet, or `candidate` is smaller than the current value, update:

**`dist[v]=candidate`**.

When witness reconstruction is desired, also store:

- `predecessor[v]=u`;
- `predecessorWeight[v]=w` or the ID of the **actual edge `u→v` used**.

Pseudocode:

~~~text
relax(u, v, w):
    if dist[u] is UNREACHABLE:
        return false
    candidate = dist[u] + w
    if dist[v] is UNREACHABLE or candidate < dist[v]:
        dist[v] = candidate
        predecessor[v] = u
        predecessorWeight[v] = w
        return true
    return false
~~~

**Relax only from already reached vertices.** Using a large integer `INF` to represent unreachable and still evaluating `INF+w` with negative `w` can produce a spurious finite distance even with no path from `s` to `u`. This bug causes false negative-cycle detection in disconnected components.

This lesson's Java code uses `BigInteger[] dist`, where `null` means unreachable, so a “fake infinity” is never added to a weight.

### Distinguishing Relaxation from Reversing Edges

An edge `u→v` only allows transitioning from `dist[u]` to `dist[v]`. Without a reverse edge `v→u`, never relax backward. Confusing edge direction can fabricate bogus negative cycles.

## 4. Why Use `n−1` Passes?

A simple path on `n` vertices has at most **`n−1` edges**. If a walk from `s` to `t` repeats vertices yet all cycles on the walk have nonnegative total weight, those cycles can be removed without increasing cost. Thus whenever the distance to `t` is **finite**, a simple path achieves the optimal distance.

Bellman–Ford initializes `dist[s]=0`, others unreachable, then scans **all `E` edges** up to `n−1` passes. After pass `k`, optimal paths using at most `k` edges have had the opportunity to propagate to their final vertices. Therefore `n−1` passes suffice to find all finite shortest distances if no negative cycle interferes.

In an **in-place** implementation, a value updated early in a pass can be reused later in the same pass, so one pass can sometimes propagate across multiple edges. This does not make the algorithm wrong: every new value remains the weight of a valid walk from `s`. The `n−1`-pass bound still holds.

If a full edge-scan pass **decreases no distance at all**, we can stop early; values have reached a fixed point. Conversely, when a reachable negative cycle exists, every pass scanning all edges of the cycle after reaching it will find further reductions.

### Why Not Detect Simply Because Updates Occur During `n−1` Passes?

A graph with no negative cycles still sees updates during early passes as the algorithm discovers better and better paths. Updates **before `n−1` passes complete** are not evidence of a negative cycle. The special signal only appears when enough passes for all simple paths have completed and improvements **still** occur.

## 5. The `n`-th Pass: The Detection Criterion

After at most `n−1` passes, scan all edges **one more time** (the `n`-th pass). For each edge `u→v`, examine only if `dist[u]` is reached, and check:

**`dist[u]+w < dist[v]`**,

or `v` is undiscovered. If any update occurs, the graph contains a **negative cycle reachable from `s`**.

~~~text
changedOnNth = empty set

for each edge (u, v, w):
    if dist[u] is UNREACHABLE:
        continue
    candidate = dist[u] + w
    if dist[v] is UNREACHABLE or candidate < dist[v]:
        dist[v] = candidate
        predecessor[v] = u
        predecessorWeight[v] = w
        changedOnNth.add(v)

hasReachableNegativeCycle = not changedOnNth.empty
~~~

`dist` can be updated **directly during this pass**. The set `changedOnNth` should collect **all vertices decreased in pass `n`**, not just the last vertex, if every vertex with distance `−∞` must be identified.

### Why Must Less-Than Be Strict?

A cycle of total weight **0** can generate infinitely many equal-cost walks without decreasing cost unboundedly. Updating when `candidate==dist[v]` would confuse ties with improvements and can corrupt the negative-cycle signal. Count an update only when **strictly smaller** (or previously unreachable).

### `n=1` Still Requires Checking

If there is only one vertex `s=0` with self-loop `0→0` of weight `−1`, the standard pass count `n−1` is 0, yet the `n`-th pass (`n=1`) must still relax the edge and detect the negative cycle. If the self-loop has weight 0 or positive, no strict update occurs on that pass.

## 6. Two-Way Proof of the Bellman–Ford Criterion

**Direction A: no negative cycle reachable from `s` ⇒ pass `n` decreases nothing.**

If there is no negative cycle reachable from `s`, paths with finite optimal totals can be chosen without repeating vertices: removing any nonnegative-weight cycle from a walk never increases the total. A simple path has at most `n−1` edges. Thus after `n−1` passes, all finite `dist` values are already shortest. No edge can relax to find a better walk on pass `n`. Vertices unreachable from `s` remain skipped since they lack a finite `dist[u]` to extend.

**Direction B: a negative cycle is reachable from `s` ⇒ pass `n` must decrease something.**

Consider cycle `v₀→v₁→…→v_{k−1}→v₀` with total `W<0`. All vertices on the cycle are reachable from `s`, so after enough passes they have finite `dist`. If a pass scanned all edges of the cycle without making any update on them, we would have all inequalities:

`dist[v_{i+1}] ≤ dist[v_i]+w_i`.

Summing the `k` inequalities around the cycle cancels the `dist` terms and yields `0≤Σw_i=W`, contradicting `W<0`. Hence the cycle must still force an update on pass `n`.

Combining both directions:

**An improvement occurs on pass `n` from a reached vertex ⇔ there exists a negative cycle reachable from source `s`.**

The “`u` is reached” condition is essential: dropping it turns a source-scoped check into a wrong check covering components unreachable from `s`.

## 7. Which Vertices Are Affected by a Negative Cycle?

Suppose the algorithm finds a negative cycle `C` reachable from `s`. A vertex `t` has distance `−∞` **if and only if** `t` is reachable from `C` (for at least one negative cycle `C` reachable from `s`).

The reason is that one can walk `s⇝C`, repeat the negative cycle `k` times, and then walk `C⇝t`. As `k` grows, total weight decreases without bound. Conversely, a vertex unreachable from every negative cycle reachable from `s` can only have a finite shortest distance if it is reachable from `s` itself.

### Propagating the `-INF` Region

The set of vertices reduced on pass `n` are the **seeds**. Run BFS or DFS along the **original edges `u→v`** from all seeds to mark `affected[v]`.

~~~text
queue = all vertices changed on the n-th pass
affected[each seed] = true

while queue not empty:
    u = queue.remove()
    for each original edge u -> v:
        if not affected[v]:
            affected[v] = true
            queue.add(v)

for each vertex v:
    if dist[v] is UNREACHABLE:
        status[v] = "UNREACHABLE"
    else if affected[v]:
        status[v] = "-INF"
    else:
        status[v] = dist[v]  // exact finite shortest distance
~~~

**Do not** run BFS only from the first witness cycle when classifying all vertices. There can be multiple negative cycles in different regions, all reachable from `s`. One witness proves **existence**, whereas `changedOnNth` holds signals from all distinct affected regions.

### Why Is Starting BFS from All Reduced Vertices Sufficient?

Every reachable negative cycle forces some of its edges to keep improving in pass `n`; those updates create seeds on or affected by the cycle. Every vertex reachable from a negative cycle is reachable from at least one related seed, so BFS covers the entire `−∞` region.

Conversely, a vertex marked only because a path exists from a seed can receive walks of unboundedly low total cost from an upstream negative cycle. BFS along original edge directions—not the transpose—is the right direction of impact propagation.

## 8. Reconstructing a Negative Cycle as a Witness

To output an actual cycle, store `predecessor[v]` whenever `dist[v]` decreases. The predecessor of `v` is `u` with edge **`u→v`**. In a **multigraph**, also store `predecessorWeight[v]` or the ID of the edge used: knowing only the vertex pair `u,v` does not suffice to compute the exact total weight of a specific cycle.

Suppose pass `n` has vertex `x` decreased last. `x` may lie **downstream** of the negative cycle, so `x` cannot be assumed to lie directly on the cycle.

Standard steps:

1. Set `start=x`; perform `start=predecessor[start]` `n` times. After `n` steps in an `n`-vertex graph, `start` lies on a cycle in the predecessor chain.
2. From `start`, follow `predecessor` until returning to `start`, recording vertices. This sequence runs **opposite** to original graph edges.
3. Append `start` again to close the cycle, then **reverse** to get the sequence ordered along original edges.
4. Optionally rotate the sequence so the smallest vertex comes first for deterministic display.
5. Sum the cycle weight using **the exact chosen predecessor edges**, and verify the total is **negative**.

Example `1→2` (+2) and `2→1` (−4) displays cycle:

~~~text
cycle = [1, 2, 1]
cycleWeight = -2
~~~

A negative self-loop `1→1` (−1) gives witness `[1,1]`, total `−1`.

### Why Walk Back `n` Steps?

A vertex `x` reduced in pass `n` may just be a descendant of the negative cycle, e.g., `cycle→a→b→x`. The predecessor chain from `x` traces back to the source of updates and falls into a loop. Since there are `n` vertices, taking at least `n` predecessor steps strips the “tail” before the loop, placing us on a vertex in the cycle.

**Do not trace back toward `s` indefinitely from a `−INF` vertex**: `predecessor` contains a cycle, so a loop searching for the source may never stop. Actively detect and close the cycle instead.

### Witness and `-INF` Vertex Set Are Different

Taking `lastUpdated` once builds **one** negative cycle. Yet to mark all `−INF` vertices, use **all seeds** from pass `n`. Do not treat a single cycle witness as an exhaustive list of negative cycles, or treat every vertex reachable from the source as `−INF`.

## 9. Example of an Unaffected Branch

Source 0; edges:

`0→1` (+1), `1→2` (+1), `2→1` (−3), `0→3` (+5), `3→4` (+1).

Cycle `1→2→1` has weight `−2`, reachable from source via `0→1`. From the cycle, **no path exists** to 3 and 4. Hence:

~~~text
hasReachableNegativeCycle = true
cycle = [1, 2, 1]
distanceStatus = [0, -INF, -INF, 5, 6]
~~~

The best path from 0 to 3 still costs 5; from 0 to 4 costs 6. If a query only concerns target `t=4`, the answer is still finite **even though the graph has a negative cycle reachable from `s`**.

For a specific target `t`, both conditions must be checked:

- A negative cycle is reachable from the source.
- That negative cycle can reach `t`.

Never conclude the distance to **every** `t` is `−∞` solely from a boolean negative-cycle flag.

## 10. Safe Arithmetic: Do Not Treat `INF` as a Real Number

A common yet dangerous implementation:

~~~java
// Wrong if dist[u] is a fake INF and addition is still performed.
if (dist[u] + weight < dist[v]) {
    dist[v] = dist[u] + weight;
}
~~~

With `INF=1_000_000_000`, an edge of weight `−5` from an unreachable `u` to `v` can make `INF−5<INF`, producing a bogus distance. With huge numbers, `dist[u]+weight` can also **overflow `long`**, flipping sign and causing false negative-cycle detection.

**There are three proper approaches:**

1. Keep reachability status separate from numbers (e.g., `boolean[] reachable` and `long[] dist`), add only when `reachable[u]`, and **prove every addition does not overflow**.
2. Use `Math.addExact` to detect overflow and handle/reject inputs. This choice alone does not satisfy requirements to represent mathematical sums larger than 64 bits.
3. Use **`BigInteger`** or a sufficiently wide exact numeric type. This lesson uses `BigInteger[] dist` and `null` to mark unreachable, so total costs never overflow `long`.

The Java code accepts `long` edge weights yet uses `BigInteger.valueOf(weight)` for exact addition. A walk's weight over many passes may exceed `long`; `BigInteger` still represents it accurately. In exchange, the cost of `BigInteger` addition/comparison depends on bit length, so stating `O(VE)` time should be understood as **number of arithmetic operations**.

**Never set `-INF` as a very negative integer and keep relaxing edges with it.** Here `-INF` is solely a status concluded **after marking the affected region**, not a finite distance used in relaxation.

## 11. Complete Java 17+: Detecting and Classifying Distances

The program below uses:

- Record `Edge(from,to,weight)` for directed edges with `long` weight.
- `BigInteger[] dist` with `null` representing **UNREACHABLE**.
- Bellman–Ford up to `n−1` passes, with early stopping if a whole pass makes no changes.
- Pass `n` recording **all further-decreased vertices** as seeds for BFS.
- `predecessor` and `predecessorWeight` arrays to build **one negative cycle** in proper direction with negative total weight.
- BFS along original edges to classify **`-INF`** vertices.
- Output list in vertex order, printing `UNREACHABLE`, `-INF`, or finite integer.
- Accepts self-loops and parallel edges, yet requires `n≥1` and a valid `source`. A graph with `n=0` has no source, so this API rejects it.

Save as **`ReachableNegativeCycleDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class ReachableNegativeCycleDemo {
    private record Edge(int from, int to, long weight) {}

    private record Analysis(
            boolean hasReachableNegativeCycle,
            List<Integer> cycle,
            BigInteger cycleWeight,
            List<String> distanceStatus) {}

    static Analysis analyze(int n, int source, List<Edge> edges) {
        if (n <= 0 || source < 0 || source >= n || edges == null) {
            throw new IllegalArgumentException("Invalid graph/source");
        }

        List<List<Integer>> outgoing = new ArrayList<>(n);
        for (int v = 0; v < n; v++) {
            outgoing.add(new ArrayList<>());
        }
        for (Edge e : edges) {
            if (e == null || e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException("Invalid directed edge");
            }
            outgoing.get(e.from()).add(e.to());
        }

        BigInteger[] dist = new BigInteger[n];
        int[] predecessor = new int[n];
        long[] predecessorWeight = new long[n];
        Arrays.fill(predecessor, -1);
        dist[source] = BigInteger.ZERO;

        // At most n-1 complete relaxation passes.
        for (int pass = 0; pass < n - 1; pass++) {
            boolean changed = false;
            for (Edge e : edges) {
                if (dist[e.from()] == null) {
                    continue;
                }
                BigInteger candidate = dist[e.from()].add(
                        BigInteger.valueOf(e.weight()));
                BigInteger old = dist[e.to()];
                if (old == null || candidate.compareTo(old) < 0) {
                    dist[e.to()] = candidate;
                    predecessor[e.to()] = e.from();
                    predecessorWeight[e.to()] = e.weight();
                    changed = true;
                }
            }
            if (!changed) {
                break;
            }
        }

        // Pass n: collect ALL changed vertices as BFS seeds.
        boolean[] changedOnNth = new boolean[n];
        int lastUpdated = -1;
        for (Edge e : edges) {
            if (dist[e.from()] == null) {
                continue;
            }
            BigInteger candidate = dist[e.from()].add(
                    BigInteger.valueOf(e.weight()));
            BigInteger old = dist[e.to()];
            if (old == null || candidate.compareTo(old) < 0) {
                dist[e.to()] = candidate;
                predecessor[e.to()] = e.from();
                predecessorWeight[e.to()] = e.weight();
                changedOnNth[e.to()] = true;
                lastUpdated = e.to();
            }
        }

        // Propagate -INF along ORIGINAL edge directions.
        boolean[] affected = new boolean[n];
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int v = 0; v < n; v++) {
            if (changedOnNth[v]) {
                affected[v] = true;
                queue.addLast(v);
            }
        }
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : outgoing.get(u)) {
                if (!affected[v]) {
                    affected[v] = true;
                    queue.addLast(v);
                }
            }
        }

        List<Integer> witness = List.of();
        BigInteger cycleWeight = null;
        if (lastUpdated != -1) {
            int start = lastUpdated;
            // Enter the predecessor cycle.
            for (int i = 0; i < n; i++) {
                start = predecessor[start];
                if (start < 0) {
                    throw new IllegalStateException(
                            "Broken negative-cycle predecessor chain");
                }
            }

            List<Integer> reversed = new ArrayList<>();
            int current = start;
            do {
                reversed.add(current);
                current = predecessor[current];
                if (current < 0 || reversed.size() > n) {
                    throw new IllegalStateException(
                            "Cannot close predecessor cycle");
                }
            } while (current != start);
            reversed.add(start);
            Collections.reverse(reversed);

            // Rotate to smallest vertex for reproducible display.
            int length = reversed.size() - 1;
            int first = 0;
            for (int i = 1; i < length; i++) {
                if (reversed.get(i) < reversed.get(first)) {
                    first = i;
                }
            }
            List<Integer> forward = new ArrayList<>(length + 1);
            for (int i = 0; i < length; i++) {
                forward.add(reversed.get((first + i) % length));
            }
            forward.add(forward.get(0));

            BigInteger sum = BigInteger.ZERO;
            for (int i = 1; i < forward.size(); i++) {
                int from = forward.get(i - 1);
                int to = forward.get(i);
                if (predecessor[to] != from) {
                    throw new IllegalStateException(
                            "Broken cycle orientation");
                }
                sum = sum.add(BigInteger.valueOf(
                        predecessorWeight[to]));
            }
            if (sum.signum() >= 0) {
                throw new IllegalStateException("Witness is not negative");
            }
            witness = List.copyOf(forward);
            cycleWeight = sum;
        }

        List<String> status = new ArrayList<>(n);
        for (int v = 0; v < n; v++) {
            if (dist[v] == null) {
                status.add("UNREACHABLE");
            } else if (affected[v]) {
                status.add("-INF");
            } else {
                status.add(dist[v].toString());
            }
        }

        return new Analysis(
                lastUpdated != -1, witness,
                cycleWeight, List.copyOf(status));
    }

    private static void show(
            String name, int n, int source, Edge... edges) {
        Analysis result = analyze(n, source, Arrays.asList(edges));
        System.out.println(
                name + ": cycle=" + result.hasReachableNegativeCycle()
                + ", witness=" + result.cycle()
                + ", weight=" + (result.cycleWeight() == null
                        ? "none" : result.cycleWeight()));
        System.out.println(name + ": dist=" + result.distanceStatus());
    }

    public static void main(String[] args) {
        show("Reachable", 6, 0,
                new Edge(0, 1, 1), new Edge(1, 2, 2),
                new Edge(2, 1, -4), new Edge(2, 3, 2),
                new Edge(3, 4, 2), new Edge(0, 5, 10));

        show("Disconnected", 6, 0,
                new Edge(0, 1, 4), new Edge(0, 2, 5),
                new Edge(1, 2, -2), new Edge(2, 3, 3),
                new Edge(4, 5, -10), new Edge(5, 4, 1));

        show("Self-loop", 3, 0,
                new Edge(0, 1, 2), new Edge(1, 1, -1),
                new Edge(1, 2, 4));

        show("Branch", 5, 0,
                new Edge(0, 1, 1), new Edge(1, 2, 1),
                new Edge(2, 1, -3), new Edge(0, 3, 5),
                new Edge(3, 4, 1));

        show("Negative edge", 3, 0,
                new Edge(0, 1, -5), new Edge(1, 2, 2),
                new Edge(0, 2, 10));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac ReachableNegativeCycleDemo.java
java ReachableNegativeCycleDemo
~~~

**Standard stdout output:**

~~~text
Reachable: cycle=true, witness=[1, 2, 1], weight=-2
Reachable: dist=[0, -INF, -INF, -INF, -INF, 10]
Disconnected: cycle=false, witness=[], weight=none
Disconnected: dist=[0, 4, 2, 5, UNREACHABLE, UNREACHABLE]
Self-loop: cycle=true, witness=[1, 1], weight=-1
Self-loop: dist=[0, -INF, -INF]
Branch: cycle=true, witness=[1, 2, 1], weight=-2
Branch: dist=[0, -INF, -INF, 5, 6]
Negative edge: cycle=false, witness=[], weight=none
Negative edge: dist=[0, -5, -3]
~~~

### Explaining the Sample Cases

**Reachable:** cycle `1→2→1` is negative totaling `−2`, affecting 1, 2 and descendants 3, 4; unaffected are 0, 5. The witness cycle is rotated to start at the smallest vertex.

**Disconnected:** negative cycle `4→5→4` is unreachable from 0, so it returns `false`. Distance to 2 is `min(5,4−2)=2`; to 3 is `2+3=5`; 4, 5 are unreachable.

**Self-loop:** from 0 there is edge `0→1` (+2), and vertex 1 has self-loop `1→1` (−1). Vertex 1 and descendant 2 both have `−∞`. Witness cycle `[1,1]` totals `−1`.

**Branch:** a negative cycle reachable from `s` turns only 1, 2 into `−∞`; 3, 4 are on another branch so they retain finite distances 5, 6.

**Negative edge:** has negative weight yet no cycle; finite distances are `[0,-5,-3]`.

### Why Store `predecessorWeight`?

In a multigraph, there may be multiple edges `u→v` with differing weights. `predecessor[v]=u` does not record which edge improved `dist[v]`; picking an arbitrary edge with the same endpoints can miscalculate the witness weight. The code saves `predecessorWeight[v]` of the **exact update**, then sums cycle weight from those chosen edges.

### Why Do Two Things from Pass `n` Data?

`lastUpdated` suffices to point back to **one** negative cycle after `n` predecessor steps. `changedOnNth` holds **all** vertices still decreasing; BFS from this set identifies **every** `−∞` vertex, even when multiple mutually disconnected negative cycles are reachable from the source.

## 12. Proof of Classification Correctness

We must prove the algorithm marks the two special classes accurately, and then the remaining numeric values are exact finite distances.

**UNREACHABLE:** initially only `s` has a `dist`. Each new `dist[v]` assignment stems from a `u` that already has a `dist` and a real edge `u→v`, so `v` can be marked only if a walk exists from `s` to `v`. Conversely, a simple path from `s` to `v` has at most `n−1` edges; Bellman–Ford over `n−1` passes propagates reachability to `v`. Thus `dist[v]==null` precisely when `v` is unreachable.

**-INF, sufficiency:** if `v` lies on or downstream of a negative cycle `C` reachable from `s`, one can repeat `C` arbitrarily and then go to `v`. The minimum value is unbounded below. Pass `n` must see improvements related to `C`, and BFS from the updated seeds along original edges will reach `v`.

**-INF, necessity:** a seed updated in pass `n` can appear only due to the effect of a negative cycle reachable from the source, because if there were no negative cycle in the walk region to the vertex, simple paths would already reach optimum after `n−1` passes. Following edges from seeds, negative influence propagates to all descendants. Thus no vertex is marked `−INF` without justification.

**Finite distance:** if `dist[v]` exists and `affected[v]` is false, no negative cycle reachable from `s` has a path to `v`; hence an optimal simple path exists. Bellman–Ford after `n−1` passes has found that value. Pass `n` cannot change `v`'s value in the unaffected region, so the final `dist[v]` is the exact finite distance.

The three states are **mutually exclusive** and partition all vertices.

## 13. Complexity

Let `V=n` and `E=m`.

| Phase | Time in Arithmetic Operations | Memory |
|---|---|---|
| Validate edges, build adjacency list | `O(V+E)` | `O(V+E)` |
| Up to `V−1` relaxation passes | `O(VE)` | `O(V)` excluding edge list |
| Pass `V` finding seeds | `O(E)` | `O(V)` |
| BFS propagating `-INF` | `O(V+E)` | `O(V)` |
| Reconstruct one cycle | `O(V)` | `O(V)` |
| Format `V` statuses | `O(V)` result slots | `O(V)` |

Total time **`O(VE+V+E)`**, usually written **`O(VE)`** when `V,E` are positive and dominant. Memory **`O(V+E)`** includes edge list, adjacency list, arrays, BFS, and witness cycle.

When `E=0`, arrays of size `O(V)` must still be initialized; thus the full expression `O(VE+V+E)` accounts for edgeless graphs as well. When `n=1` with a negative self-loop, the algorithm still detects it on pass `n=1`.

**`BigInteger`:** the number of additions and comparisons is `O(VE)`, yet each `BigInteger` operation takes time proportional to the bit length of the operands. If weights and sums are proven to fit within `long`, using `long` can be faster; never trade correctness for speed.

## 14. Independent Testing via Floyd–Warshall

To test a Bellman–Ford implementation, do not merely write a second Bellman–Ford with the same logic and check if outputs match. On small graphs, use a **structurally different** check: Floyd–Warshall and reachability.

### 14.1. Reachability Matrix

Construct `reach[u][v]` using DFS/BFS from each `u` or boolean Floyd–Warshall. Initialize diagonal true (length-0 paths), mark direct edges, then take transitive closure:

~~~text
for k in vertices:
    for i in vertices:
        for j in vertices:
            reach[i][j] |= reach[i][k] && reach[k][j]
~~~

### 14.2. Minimum Weight Matrix

Initialize `fw[i][i]=0`, `fw[u][v]` to the smallest edge from `u` to `v`, and pairs with no direct path as unreached. Update:

`fw[i][j]=min(fw[i][j],fw[i][k]+fw[k][j])`

when both segments are reachable. With exact arithmetic, `fw[k][k]<0` indicates a negative cycle reachable from `k` back to `k`.

A vertex `v` has `d(s,v)=−∞` if and only if there exists `k`:

**`reach[s][k] && fw[k][k]<0 && reach[k][v]`.**

If `reach[s][v]` is false, the result is `UNREACHABLE`. If reachable is true yet no `k` satisfies the negative condition, `fw[s][v]` is the finite distance to compare against Bellman–Ford.

Floyd–Warshall takes **O(V³)** time and **O(V²)** RAM, suitable as an oracle for small `V` rather than replacing single-source solutions on large sparse graphs.

### 14.3. Witness Verification

If a negative cycle is output:

1. The `cycle` list must have its first vertex equal to its last vertex.
2. Each consecutive pair must be a valid **directed** edge of the graph.
3. With multiedges, the sum must use the exact predecessor edge or stored witness ID/weight.
4. Total cycle weight must be **`<0`**.
5. Source `s` must have a path to at least one vertex of the cycle.
6. Every vertex reachable from the cycle must be labeled `-INF`.

If no reachable negative cycle exists, the witness cycle must be empty and no `-INF` label may appear.

### 14.4. Boundary Cases and Random Data Generation

| Scenario | Expectation |
|---|---|
| Single vertex, no edges | `[0]`, no cycle |
| Single vertex, negative self-loop | Cycle `[0,0]`, distance `[-INF]` |
| Positive or 0 self-loop | Not a negative cycle |
| Cycle summing to exact 0 | No negative cycle detected |
| Negative edge without cycle | Valid negative finite distances possible |
| Negative cycle in unreachable region | Must not be detected from source |
| Negative cycle reachable from source yet not reaching target | Target can still have finite number |
| Two negative cycles reachable from source on two branches | Mark `-INF` in both affected regions |
| Parallel edges with differing weights | Relax each edge, store exact weight during reconstruction |
| Isolated vertex | `UNREACHABLE` if not source |
| Varying edge listing orders | Status labels remain invariant |
| Huge weights within `long` | `BigInteger` preserves exact sum |
| Out-of-range `source` or `n≤0` | API rejects input |
| Edge with out-of-range endpoint | API rejects input |

For random testing, pick `n` from 1 to 8, generate directed edges `(u,v)` with weights `−9..9`, including self-loops, multiedges, and isolated vertices. Pick `source s` randomly. Compare **every vertex's status** from Bellman–Ford against the Floyd–Warshall oracle, not merely the cycle-detection boolean. Also try varying edge orderings since in-place updates may take different intermediate paths while final three-state results must remain identical.

## 15. Comparison with Related Algorithms

**Bellman–Ford:** works when negative edges exist, returns finite distances if unaffected by negative cycles, and detects reachable negative cycles on pass `V`. `O(VE)` bound, suited for single-source problems requiring clear proofs.

**Dijkstra:** works with **nonnegative** weights under standard assumptions. With negative edges, classical Dijkstra's vertex settling can fail; do not use it as a substitute for negative-cycle checking.

**SPFA:** queue-optimized relaxation variant. Proven methods exist for negative-cycle detection via predecessor path length or update counts, yet require careful implementation and proof; SPFA **has a very large worst-case time** and is not guaranteed faster than Bellman–Ford.

**Floyd–Warshall:** suited for all pairs on small graphs; can detect vertices `k` with `dist[k][k]<0`. Yet `O(V³)` time, `O(V²)` memory, and classifying `−∞` by `s,t` requires checking reachability `s→k` and `k→t`.

**Johnson:** computes all-pairs shortest paths on suitable graphs by running Bellman–Ford from a super-source to check negative cycles and reweighting edges to nonnegative before running Dijkstra. It solves all pairs, whereas this lesson focuses on negative cycles **reachable from a specific source `s`**.

### Do Not Confuse Whole-Graph Detection with Source-Scoped Detection

Adding a super-source connected to all vertices or initializing all `dist=0` detects negative cycles **anywhere**. That is a valid different problem, yet must not be used to answer “can source `s` reach a negative cycle?”. To prove correctness relative to `s`, keep **only `dist[s]=0`** at initialization.

## 16. Common Mistakes

1. **Treating a negative edge as a negative cycle.** A negative edge can sit on a finite path completely normally.
2. **Not checking `reachable[u]` before relaxing.** Leads to fake distances from `INF+w`.
3. **Initializing all `dist=0` when a source is given.** Falsely detects cycles in unreachable components.
4. **Checking for changes before `V−1` passes complete.** Early updates do not prove a negative cycle.
5. **Skipping pass `V` when `V=1`.** Misses negative self-loops.
6. **Using `candidate<=dist[v]` instead of `candidate<dist[v]`.** Zero-sum cycles can trigger false positives.
7. **Ignoring edge direction, treating as undirected.** Creates bogus paths or cycles.
8. **Using `long` without overflow checks.** Wrong comparisons can truncate or misdetect.
9. **Treating `dist` after pass `V` in affected regions as finite shortest paths.** No finite minimum exists there.
10. **Walking backward along `predecessor` toward the source indefinitely.** Can get trapped inside a negative cycle.
11. **Not stepping `V` times along `predecessor` before collecting the cycle.** The last-updated vertex may sit downstream of the cycle.
12. **Forgetting to reverse the predecessor cycle to print in proper direction.** The printed sequence may fail to follow original edges.
13. **Not storing predecessor edge ID/weight with multiedges.** Cycle weight total can be computed wrong.
14. **Running BFS from only one witness when the whole `-INF` region is needed.** Misses other independent negative cycles.
15. **Running BFS along reversed edges to propagate impact.** `-INF` only spreads along original edges from cycles to descendants.
16. **Marking every vertex reachable from the source as `-INF`.** Branches unreachable from cycles remain finite.
17. **Confusing source-reaches-cycle with cycle-reaches-source.** The two directions are not equivalent.
18. **Not handling isolated vertices or unreachable components.** Returns fake 0 instead of `UNREACHABLE`.
19. **Using one boolean `cycle` to answer all target queries.** Must know whether a negative cycle has a path to the target.
20. **Claiming to find all negative cycles when outputting only one witness.** One witness suffices for existence checking, not an exhaustive list.

## 17. Pre-Submission Checklist

- [ ] Directed graph, edges stored in proper direction `u→v`, `n` and `source` valid.
- [ ] Only source has `dist=0`; other vertices hold **unreached** state, never using `INF` as an addable number.
- [ ] Every relaxation occurs only when `u` is reached, using **strictly decreasing** comparison.
- [ ] Executed up to `V−1` full passes, stopping early only when a pass makes no updates.
- [ ] Dedicated `V`-th pass present to detect remaining updates from source.
- [ ] Total weights cannot overflow the numeric type used.
- [ ] If outputting a cycle, walked back `V` predecessors, closed the loop, reversed to original edge direction, and verified negative sum.
- [ ] Multiedges store exact predecessor edge ID or weight.
- [ ] If all `-INF` vertices are required, BFS runs from **all vertices updated on pass `V`** along original edges.
- [ ] Never conflated `UNREACHABLE`, finite numbers, and `-INF`.
- [ ] Tested disconnected negative cycles, 0-sum cycles, negative self-loops, acyclic negative edges, and multiple negative cycles.
- [ ] Verified against an independent oracle on small graphs and varied edge orders.

**Conclusion:** detecting negative cycles **reachable from source `s`** must begin with **exact reachability**. Bellman–Ford runs up to `V−1` relaxation passes, then uses **pass `V`** to prove a reachable negative cycle if improvements remain. Following predecessors produces **one witness cycle**; propagating along edge direction from **all vertices updated on pass `V`** finds the entire **`−∞`** region. A negative cycle unreachable from `s` is irrelevant to `s`'s distances; a branch reachable from `s` yet receiving no path from any negative cycle still has finite distances.
