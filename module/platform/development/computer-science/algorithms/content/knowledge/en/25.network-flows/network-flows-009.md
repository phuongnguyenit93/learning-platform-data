# Multiple Sources, Multiple Sinks, and Auxiliary Terminal Modeling

## 1. From Single-Source Single-Sink Flow to Multi-Source Multi-Sink Networks

In the **maximum flow** problem, we have a **directed** graph with edge capacities \(c(u,v)\ge0\). Flow \(f(u,v)\) must satisfy capacity limits and flow conservation at intermediate vertices. With **one source s and one sink t**, the goal is to send the maximum amount of flow from s to t.

Many real-world networks do not have just one origin and one destination:

- Multiple factories feed goods into a transport network; multiple warehouses receive them.
- Multiple servers supply traffic across shared links; multiple service clusters consume it.
- Multiple pumping stations supply water through pipes; multiple districts require water.
- Multiple departure points on a throughput-limited traffic network; multiple staging hubs.
- Multiple job queues enter a shared processing infrastructure and are routed to completion endpoints.

Suppose the original source set is \(S=\{s_1,\ldots,s_p\}\) and sink set is \(T=\{t_1,\ldots,t_q\}\), with \(S\cap T=\varnothing\). A unit of flow may originate from **any source** and terminate at **any sink**. We want to maximize **total flow from all sources to all sinks**, respecting every arc capacity.

If you simply run max-flow separately for each pair \(s_i,t_j\) and sum the results, separate runs may reuse the **same intermediate edge** beyond its physical capacity. This is a fundamental modeling bug. You must solve **a single joint problem** where all sources and sinks compete fairly on shared arcs.

**Core idea:** add a **super-source** \(s^\ast\) connected to all real sources, and a **super-sink** \(t^\ast\) receiving from all real sinks. Then a standard max-flow algorithm runs **just once** from \(s^\ast\) to \(t^\ast\) to solve the multi-source, multi-sink problem.

This lesson covers the transformation, choosing capacities for auxiliary arcs, equivalence proof, residual networks, minimum cuts, supply/demand limits, Java 17 Dinic implementation, tricky edge cases, and an independent test suite.

## 2. Review of Standard Flow Networks

Given a directed network \(G=(V,E)\), each arc \(e=(u,v)\) has **capacity** \(c(e)\), the maximum amount transportable in direction u→v.

Feasible flow on an arc satisfies:

\[
0\le f(e)\le c(e).
\]

At any vertex **other than sources/sinks**, total incoming flow equals total outgoing flow:

\[
\sum_{e\in\delta^-(v)}f(e)
=
\sum_{e\in\delta^+(v)}f(e).
\]

At source s of a single-source problem, **outgoing minus incoming** is the flow value. At sink t, **incoming minus outgoing** equals that same value.

In a graph with parallel arcs, each arc has its **own ID and capacity**. We sum flow per arc rather than merely per vertex pair, unless same-direction arcs were deliberately merged by summing capacities and no per-ID constraint remains.

**Nonnegative capacity** is mandatory in the standard max-flow model. This is capacity, **not cost**; never use “negative capacity” to represent a reward or savings. Min-cost flow problems can have **negative costs**, yet arc capacities must still be nonnegative.

### Flow Is Not a Single Simple Path

Total flow can be **decomposed into many source→sink paths** (and may contain flow cycles if the representation permits). Flow at an intermediate vertex may arrive from multiple sources and head toward multiple sinks. Therefore, do not store a single global parent across searches as in single shortest-path problems.

A vertex may be visited many times across different augmentations; what must be preserved are **residual capacities** and flow balance, not “once visited, never used again.”

## 3. Transformation via Super-Source and Super-Sink

Create two new vertices:

- **Super-source \(s^\ast\)**: a vertex that **only emits** into the original network.
- **Super-sink \(t^\ast\)**: a vertex that **only receives** from the original network.

Keep **all original arcs and their directions** unchanged. Then:
1. For each real source \(s_i\in S\), add arc **\(s^\ast\to s_i\)**.
2. For each real sink \(t_j\in T\), add arc **\(t_j\to t^\ast\)**.
3. Run max-flow from \(s^\ast\) to \(t^\ast\).

Conceptual diagram:

~~~text
                 original network (directed)
                 +-----------------+
super-source     |                 |      super-sink
    s* -------> s1 ------> ... --> t1 --------> t*
     \           |                  ^          ^
      \--------> s2 -----> ... ---- t2 --------/
       \-------> ...                   ...
          arcs s*->si              arcs tj->t*
~~~

In an example with n real vertices numbered 0..n−1, you can assign:

~~~text
s* = n
t* = n+1
V' = n+2 vertices
E' = E + |S| + |T| arcs (skipping useless self-loops if desired)
~~~

**Orientation is vital:**
- **Correct:** super-source → real source.
- **Correct:** real sink → super-sink.
- **Wrong:** real source → super-source or super-sink → real sink, as they do not form emission→reception routes as intended.

Do not add direct arcs between arbitrary source–sink pairs. Intermediate arcs, capacities, and connectivity must still be governed by the **original network**.

## 4. Auxiliary Arc Capacities: How Big Is “Infinity”?

This is often glossed over yet easily causes wrong answers or overflow.

### 4.1. No Individual Quotas at Sources and Sinks

If each real source is permitted to emit any amount **as allowed by the original network**, and each real sink is permitted to receive any amount **as allowed by the original network**, auxiliary arcs need capacities large enough **never to become artificial bottlenecks**.

Textbooks often write:

\[
c(s^\ast,s_i)=+\infty,\qquad
c(t_j,t^\ast)=+\infty.
\]

Computers, however, use finite integers. A safe choice is:

\[
\boxed{B=\sum_{e\in E,\ e\text{ not a self-loop}}c(e).}
\]

Then set each auxiliary arc's capacity to **B**.

**Why is B large enough?** All flow must traverse the **real** arcs of the network. Each real arc carries no more than its capacity. Because the source and sink sets are disjoint, total flow from super-source to super-sink **cannot exceed the sum of capacities of all real arcs**, i.e., cannot exceed B. Thus setting every auxiliary arc to B never clips any feasible max-flow value.

If E is empty or has only 0-capacity/self-loop arcs, B=0 and max flow is 0, which is completely consistent.

**Representation limits:** When computing B in `long`, use **`Math.addExact`** to reject sums exceeding integer range. Never pick an arbitrary constant like 1,000,000,000 and treat it as infinity: if real flow exceeds that constant, the result will be artificially truncated.

### 4.2. Individual Emission Quota per Source

Suppose source \(s_i\) may **inject at most \(a_i\)** units from outside into the network. Then set:

\[
\boxed{c(s^\ast,s_i)=a_i.}
\]

Total flow injected by source i across the auxiliary arc cannot exceed \(a_i\). If `a_i=0`, source i injects no new flow, yet under the model keeping the original network intact, it **can still act as a transit node** for flow coming from another source.

Quota \(a_i\) must be understood as **net injection from the super-source**, not necessarily **total flow leaving source vertex i** if that vertex also receives flow from elsewhere.

### 4.3. Individual Reception Quota per Sink

If sink \(t_j\) may **withdraw at most \(b_j\)** units from the network:

\[
\boxed{c(t_j,t^\ast)=b_j.}
\]

Flow through this auxiliary arc is the amount sink j **actually receives** from the network. If `b_j=0`, it cannot withdraw flow, yet can still act as a transit node if outgoing original arcs exist.

Hence:
- **Emission limit**: capacity of \(s^\ast\to s_i\).
- **Reception limit**: capacity of \(t_j\to t^\ast\).
- **No individual limit**: use provably safe B.

### 4.4. Upper Limits Are Not Minimum Demands

Auxiliary arc \(t_j\to t^\ast\) of capacity `b_j` only guarantees **receiving at most `b_j`**. It **does not force** sink j to receive at least `b_j` or exactly `b_j`.

If a problem has **minimum demands**, e.g., warehouse A must receive ≥5 and warehouse B must receive ≥7, merely adding auxiliary edges with capacities 5 and 7 **is not enough** to ensure each warehouse meets its requirement. That problem involves **flow lower bounds** or **feasible flow with mandatory supply/demand**, requiring a separate reduction to circulation with lower bounds.

Conversely, if the question merely asks “can we deliver a **total** of at least K units?”, compute max-flow F and check F≥K. Even then, this does not prove **each sink** received an individual quota.

## 5. Proof of Equivalence

Suppose the original network has **disjoint** source set S and sink set T, and feasible flow is defined by **net balance (net injection/withdrawal)** at terminals without banning transit.

### Direction 1: From a Multi-Source Multi-Sink Solution to the Auxiliary Network

We have a feasible flow on original arcs with net injection \(x_i\ge0\) at source \(s_i\) and net withdrawal \(y_j\ge0\) at sink \(t_j\), satisfying limits if any.

Set:
- Flow \(f(s^\ast,s_i)=x_i\).
- Flow \(f(t_j,t^\ast)=y_j\).

At every real vertex, flow balance holds because net flow is offset exactly by its auxiliary arc. Value from super-source is:

\[
F=\sum_i x_i=\sum_j y_j.
\]

If auxiliary arcs are uncapped, B is large enough to hold each `x_i,y_j`; if capped, `x_i≤a_i` and `y_j≤b_j` by contract. We obtain a feasible flow from s* to t* with the **same total F**.

### Direction 2: From the Auxiliary Network Back to Multi-Source Multi-Sink

We have a feasible flow from s* to t*. Conceptually remove both auxiliary vertices and auxiliary arcs, retaining flows on original arcs.

Then:
- At any vertex **outside S and T**, flow conservation holds as before.
- At source \(s_i\), **outgoing across original arcs minus incoming across original arcs** equals the flow injected via \(s^\ast\to s_i\), which is nonnegative.
- At sink \(t_j\), **incoming across original arcs minus outgoing across original arcs** equals the flow withdrawn via \(t_j\to t^\ast\), which is nonnegative.

Total injected flow equals total withdrawn flow and equals the auxiliary network's max-flow value. Individual quotas are enforced by auxiliary arc capacities.

Thus **the two models are equivalent in optimal value and feasibility**, provided the source/sink contract matches above.

**Note:** If a real-world model **forbids a source from receiving flow from elsewhere** or **forbids a sink from forwarding flow onward**, you must delete/block those arcs or model separate node constraints. The default transformation **does not automatically enforce** “sources have only outgoing edges, sinks have only incoming edges.”

## 6. Max-Flow Min-Cut Theorem and Cuts in the Auxiliary Network

In a single-source single-sink network, the **max-flow min-cut theorem** states:

\[
\max |f|=\min_{(A,B)}\sum_{u\in A,v\in B}c(u,v),
\]

with \(s^\ast\in A\), \(t^\ast\in B\), summing arcs **in direction A→B**.

After transformation, a cut may sever:
- Original arcs lying between the two sides.
- **An arc from super-source to a real source** if that real source falls on side B.
- **An arc from a real sink to super-sink** if that real sink falls on side A.

This is especially important when auxiliary arcs carry **quotas**. With quotas, a minimum cut may have capacity equal to the **sum of reception quotas**, even if the original network can carry more.

In the Dinic implementation, after finding max flow, traverse arcs **with positive residual capacity** from super-source. Let A be the reachable set and B the rest. Since no augmenting path reaches super-sink, t* is not in A. The sum of initial capacities of all arcs from A to B is the **min-cut certificate** equal to max flow.

We will print both **`maxFlow`** and **`minCutCapacity`**. If the two numbers ever disagree after solving a max-flow problem, there is a bug in residual updates, path search, or cut calculation.

## 7. Main Example: Two Sources, Two Sinks, Shared Edges

Consider a network with **8 real vertices 0..7**:
- **Sources:** S={0,1}.
- **Sinks:** T={6,7}.
- **Intermediate:** 2,3,4,5.

Directed arcs:

| Arc | Capacity | Role |
|---|---:|---|
| 0→2 | 7 | Fed by source 0 |
| 0→3 | 4 | Fed by source 0 |
| 1→2 | 3 | Fed by source 1 |
| 1→4 | 8 | Fed by source 1 |
| 2→3 | 2 | Cross-branch |
| 2→5 | 6 | Into aggregation node 5 |
| 3→5 | 7 | Into aggregation node 5 |
| 4→3 | 3 | Link through branch 3 |
| 4→5 | 5 | Into aggregation node 5 |
| 5→6 | 8 | Feeds sink 6 |
| 5→7 | 6 | Feeds sink 7 |
| 3→6 | 2 | Extra route to 6 |
| 4→7 | 3 | Extra route to 7 |
| 0→2 | 1 | **Parallel arc** with independent capacity |

Total original arc capacity of the network:

\[
B=65.
\]

Add:
- Super-source **8** with arcs 8→0 and 8→1 of capacity 65 each when uncapped.
- Super-sink **9** with arcs 6→9 and 7→9 of capacity 65 each.

Only one max-flow call **8→9** is made, not four separate runs for 0→6, 0→7, 1→6, 1→7.

### 7.1. Unbounded Injection/Reception Quotas

Maximum flow:

\[
\boxed{F=19}.
\]

An immediate **upper bound** is the sum of capacities of arcs **entering both sinks** in the original network:

\[
c(5,6)+c(3,6)+c(5,7)+c(4,7)
=8+2+6+3=\boxed{19}.
\]

The algorithm actually achieves total flow 19, which is also a feasible lower bound and thus optimal.

With the program's arc order:
- Amount **injected from super-source** to sources 0 and 1 is **[11,8]**.
- Amount **withdrawn to super-sink** from sinks 6 and 7 is **[10,9]**.
- Both sums equal 19.

The cut after max-flow has real vertices still reachable from super-source:

~~~text
[0, 1, 2, 3, 4, 5]
~~~

Both sinks 6,7 lie on the other side. Cutting the four arcs 5→6, 3→6, 5→7, and 4→7 sums to 19. Matches max-flow min-cut.

### 7.2. Individual Source and Sink Quotas

Now keep all original arcs unchanged, yet add:
- Source 0 may inject at most **7**.
- Source 1 may inject at most **6**.
- Sink 6 receives at most **5**.
- Sink 7 receives at most **7**.

Correspondingly:

~~~text
c(8,0)=7, c(8,1)=6,
c(6,9)=5, c(7,9)=7.
~~~

Upper bound from total injection capability is 7+6=13. Upper bound from total reception capability is 5+7=**12**. Thus F≤12. The algorithm finds a flow reaching **12**:

\[
\boxed{F_{\mathrm{capped}}=12}.
\]

One concrete result from Dinic with the program's arc order:
- Sources 0,1 inject **[7,5]**.
- Sinks 6,7 receive **[5,7]**.
- Total remains 12.

The minimum cut now severs the **two arcs from the sinks to super-sink**, totaling 5+7=12. The bottleneck is no longer the four arcs entering the sinks in the original network, but the **reception quotas** of the two sinks.

**Message:** the super-source/super-sink model does more than “bundle sources and sinks.” **Auxiliary arc capacities are business constraints.** Wrong capacities change the problem and its answer.

## 8. Residual Network and Why Reverse Arcs Are Mandatory

For each original arc u→v of capacity c, an augmenting-path algorithm stores:
- **Forward residual arc** with capacity c−f.
- **Reverse residual arc** with capacity f (initially 0).

A reverse arc in the **residual network** allows **canceling/adjusting part of previously pushed flow** when seeking a better distribution. It does **not** mean the initial physical graph allows backward transport u←v.

If 3 units were initially pushed across u→v, forward residual drops by 3 and reverse residual rises by 3. A later augmenting path can traverse the reverse arc to retract 1 unit of the old flow and redistribute it.

**Must distinguish:**
- An opposing original arc v→u if it genuinely exists in the input, with its own physical capacity.
- A reverse residual arc created by the algorithm when adding each original arc, initially with capacity 0.

They are not the same object, even though they may share endpoints. With parallel arcs, each arc also gets **its own residual edge pair**.

Adding super-source and super-sink does not change residual-network rules: auxiliary arcs also get reverse residual arcs so supply across sources or reception across sinks can be rebalanced across augmentations.

## 9. Dinic's Algorithm on the Transformed Network

**Dinic** is a max-flow algorithm using:
1. BFS on the residual network to build a **level graph** from the super-source.
2. DFS on residual arcs going from level k to k+1 to push a **blocking flow**.
3. Repeat while a path from super-source to super-sink exists in the residual network.

One BFS:
- Set `level[s*]=0`.
- Inspect arcs with `residual>0`.
- For unvisited v, set `level[v]=level[u]+1`.
- If `level[t*]==−1`, no augmenting path remains and the algorithm ends.

One DFS:
- Traverse only arcs with remaining residual and `level[v]==level[u]+1`.
- Push the minimum of requested amount and arc residual.
- Decrease forward residual, increase reverse residual.
- Use pointer array **`next[u]`** to avoid retrying arcs already exhausted within a single BFS phase.

Pseudocode:

~~~text
while bfsBuildLevels(superSource, superSink):
    next[u] = 0 for every u

    while (pushed = dfsPush(superSource, superSink, INF)) > 0:
        totalFlow += pushed

return totalFlow
~~~

**This is not shortest-path BFS for shortest-path problems.** The level graph is used only to find augmenting paths in the **residual network**; the optimal value is **flow throughput**, not path length.

### Why Use Dinic Instead of Pairwise Flow?

Running Dinic once on the auxiliary network lets the algorithm coordinate all sources and sinks across shared arcs simultaneously. Auxiliary arcs encode quotas or unconstrained limits, while Dinic solves globally.

If you need the exact shipment matrix from each individual source to each individual sink, knowing total max-flow and per-auxiliary-arc amounts **is not enough** to determine a unique source–sink matrix. You must **decompose the final flow into paths** from s* to t* (or solve a commodity-labeled model if distinct commodities must stay separate). Standard max-flow **does not distinguish flow units as different goods**.

## 10. Java 17: Dinic with the Super-Source / Super-Sink Model

The program below is a **single standalone file**. It provides:
- Directed arcs as **{from,to,capacity}** in a `long[][]` array.
- Real vertices 0..n−1; super-source n, super-sink n+1.
- Source and sink sets **nonempty, duplicate-free within each set, and disjoint**.
- Optional **`sourceLimits`** and **`sinkLimits`** arrays; passing `null` means **no individual quotas**, using the provably large bound B.
- Parallel arcs preserved as distinct arcs; **self-loops skipped** since they do not affect max-flow value.
- Negative capacities rejected; capacity 0 valid.
- Level BFS and blocking-flow DFS Dinic with **reverse residual arcs**.
- Returns max-flow, min-cut value, injected/received amounts ordered by source/sink lists, and real vertices still reachable from super-source in the residual network.
- Uses **`Math.addExact`** to fail explicitly if total capacity, total flow, or cut capacity overflows `long`.

Save file **MultiSourceMultiSinkFlowDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class MultiSourceMultiSinkFlowDemo {
    private MultiSourceMultiSinkFlowDemo() {
    }

    private record Arc(int from, int to, long capacity) {
    }

    private static final class ResidualEdge {
        final int to;
        final int reverseIndex;
        long residual;

        ResidualEdge(int to, int reverseIndex, long residual) {
            this.to = to;
            this.reverseIndex = reverseIndex;
            this.residual = residual;
        }
    }

    private record TerminalLink(long capacity, ResidualEdge edge) {
    }

    public record Result(
            long maxFlow,
            long minCutCapacity,
            List<Long> sourceSent,
            List<Long> sinkReceived,
            List<Integer> residualReachableOriginal) {
    }

    private static final class Dinic {
        final List<List<ResidualEdge>> graph;
        final int[] level;
        final int[] next;

        Dinic(int vertexCount) {
            graph = new ArrayList<>();
            for (int u = 0; u < vertexCount; u++) {
                graph.add(new ArrayList<>());
            }
            level = new int[vertexCount];
            next = new int[vertexCount];
        }

        ResidualEdge addEdge(int from, int to, long capacity) {
            // Original self-loops were filtered out in solve.
            if (from == to || capacity < 0) {
                throw new IllegalArgumentException("Invalid arc");
            }

            ResidualEdge forward = new ResidualEdge(
                    to, graph.get(to).size(), capacity);
            ResidualEdge reverse = new ResidualEdge(
                    from, graph.get(from).size(), 0L);

            graph.get(from).add(forward);
            graph.get(to).add(reverse);
            return forward;
        }

        boolean bfs(int source, int sink) {
            Arrays.fill(level, -1);
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.add(source);
            level[source] = 0;

            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (ResidualEdge e : graph.get(u)) {
                    if (e.residual > 0 && level[e.to] == -1) {
                        level[e.to] = level[u] + 1;
                        queue.add(e.to);
                    }
                }
            }
            return level[sink] != -1;
        }

        long dfs(int u, int sink, long pushed) {
            if (pushed == 0) {
                return 0;
            }
            if (u == sink) {
                return pushed;
            }

            List<ResidualEdge> adjacent = graph.get(u);
            while (next[u] < adjacent.size()) {
                ResidualEdge e = adjacent.get(next[u]);

                if (e.residual > 0
                        && level[e.to] == level[u] + 1) {
                    long sent = dfs(
                            e.to, sink, Math.min(pushed, e.residual));
                    if (sent > 0) {
                        e.residual -= sent;

                        ResidualEdge reverse = graph
                                .get(e.to).get(e.reverseIndex);
                        reverse.residual = Math.addExact(
                                reverse.residual, sent);
                        return sent;
                    }
                }
                next[u]++;
            }
            return 0;
        }

        long maxFlow(int source, int sink) {
            long total = 0;
            while (bfs(source, sink)) {
                Arrays.fill(next, 0);
                long sent;
                while ((sent = dfs(source, sink,
                                   Long.MAX_VALUE)) > 0) {
                    total = Math.addExact(total, sent);
                }
            }
            return total;
        }

        boolean[] reachableFrom(int source) {
            boolean[] seen = new boolean[graph.size()];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.add(source);
            seen[source] = true;

            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (ResidualEdge e : graph.get(u)) {
                    if (e.residual > 0 && !seen[e.to]) {
                        seen[e.to] = true;
                        queue.add(e.to);
                    }
                }
            }
            return seen;
        }
    }

    public static Result solve(
            int n,
            long[][] inputArcs,
            int[] sources,
            int[] sinks,
            long[] sourceLimits,
            long[] sinkLimits) {
        if (n < 1 || n > Integer.MAX_VALUE - 2
                || inputArcs == null
                || sources == null || sinks == null
                || sources.length == 0 || sinks.length == 0) {
            throw new IllegalArgumentException(
                    "Need valid nodes and nonempty terminals");
        }

        if ((sourceLimits != null
                && sourceLimits.length != sources.length)
                || (sinkLimits != null
                    && sinkLimits.length != sinks.length)) {
            throw new IllegalArgumentException(
                    "Limit array length mismatch");
        }

        int[] role = new int[n];
        for (int s : sources) {
            if (s < 0 || s >= n || role[s] != 0) {
                throw new IllegalArgumentException(
                        "Duplicate or invalid source");
            }
            role[s] = 1;
        }
        for (int t : sinks) {
            if (t < 0 || t >= n || role[t] != 0) {
                throw new IllegalArgumentException(
                        "Overlapping or invalid sink");
            }
            role[t] = 2;
        }

        // B is a finite upper bound, safe for auxiliary arcs.
        // Self-loops do not contribute to s* -> t* flow.
        long bound = 0;
        List<Arc> original = new ArrayList<>();

        for (long[] row : inputArcs) {
            if (row == null || row.length != 3) {
                throw new IllegalArgumentException(
                        "Expected {from,to,capacity}");
            }

            long from = row[0];
            long to = row[1];
            long capacity = row[2];

            if (from < 0 || from >= n
                    || to < 0 || to >= n || capacity < 0) {
                throw new IllegalArgumentException(
                        "Invalid endpoint or negative capacity");
            }

            if (from != to) {
                bound = Math.addExact(bound, capacity);
                original.add(new Arc(
                        (int) from, (int) to, capacity));
            }
        }

        final int superSource = n;
        final int superSink = n + 1;
        Dinic dinic = new Dinic(n + 2);
        List<Arc> extendedArcs = new ArrayList<>(original);

        for (Arc arc : original) {
            dinic.addEdge(
                    arc.from(), arc.to(), arc.capacity());
        }

        List<TerminalLink> sourceLinks = new ArrayList<>();
        for (int i = 0; i < sources.length; i++) {
            long capacity = sourceLimits == null
                    ? bound : sourceLimits[i];
            if (capacity < 0) {
                throw new IllegalArgumentException(
                        "Negative source limit");
            }

            ResidualEdge edge = dinic.addEdge(
                    superSource, sources[i], capacity);
            sourceLinks.add(new TerminalLink(capacity, edge));
            extendedArcs.add(new Arc(
                    superSource, sources[i], capacity));
        }

        List<TerminalLink> sinkLinks = new ArrayList<>();
        for (int i = 0; i < sinks.length; i++) {
            long capacity = sinkLimits == null
                    ? bound : sinkLimits[i];
            if (capacity < 0) {
                throw new IllegalArgumentException(
                        "Negative sink limit");
            }

            ResidualEdge edge = dinic.addEdge(
                    sinks[i], superSink, capacity);
            sinkLinks.add(new TerminalLink(capacity, edge));
            extendedArcs.add(new Arc(
                    sinks[i], superSink, capacity));
        }

        long flow = dinic.maxFlow(superSource, superSink);
        boolean[] reachable = dinic.reachableFrom(superSource);

        long cutCapacity = 0;
        for (Arc arc : extendedArcs) {
            if (reachable[arc.from()] && !reachable[arc.to()]) {
                cutCapacity = Math.addExact(
                        cutCapacity, arc.capacity());
            }
        }

        List<Long> sent = new ArrayList<>();
        long sumSent = 0;
        for (TerminalLink link : sourceLinks) {
            long used = link.capacity() - link.edge().residual;
            sent.add(used);
            sumSent = Math.addExact(sumSent, used);
        }

        List<Long> received = new ArrayList<>();
        long sumReceived = 0;
        for (TerminalLink link : sinkLinks) {
            long used = link.capacity() - link.edge().residual;
            received.add(used);
            sumReceived = Math.addExact(sumReceived, used);
        }

        if (flow != cutCapacity
                || flow != sumSent || flow != sumReceived) {
            throw new IllegalStateException(
                    "Flow/cut/conservation certificate mismatch");
        }

        List<Integer> reachableOriginal = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            if (reachable[u]) {
                reachableOriginal.add(u);
            }
        }

        return new Result(
                flow, cutCapacity, List.copyOf(sent),
                List.copyOf(received),
                List.copyOf(reachableOriginal));
    }

    private static String score(Result r) {
        return "flow=" + r.maxFlow()
                + ", cut=" + r.minCutCapacity();
    }

    public static void main(String[] args) {
        long[][] main = {
                {0, 2, 7}, {0, 3, 4},
                {1, 2, 3}, {1, 4, 8},
                {2, 3, 2}, {2, 5, 6},
                {3, 5, 7}, {4, 3, 3},
                {4, 5, 5}, {5, 6, 8},
                {5, 7, 6}, {3, 6, 2},
                {4, 7, 3}, {0, 2, 1}
        };

        Result unbounded = solve(
                8, main,
                new int[] {0, 1}, new int[] {6, 7},
                null, null);

        System.out.println("Main unbounded: "
                + score(unbounded)
                + ", sent=" + unbounded.sourceSent()
                + ", received=" + unbounded.sinkReceived()
                + ", residualReachable="
                + unbounded.residualReachableOriginal());

        Result capped = solve(
                8, main,
                new int[] {0, 1}, new int[] {6, 7},
                new long[] {7, 6}, new long[] {5, 7});

        System.out.println("Main capped: "
                + score(capped)
                + ", sent=" + capped.sourceSent()
                + ", received=" + capped.sinkReceived()
                + ", residualReachable="
                + capped.residualReachableOriginal());

        Result parallel = solve(
                2, new long[][] {{0, 1, 4}, {0, 1, 3}},
                new int[] {0}, new int[] {1}, null, null);
        System.out.println("Parallel: " + score(parallel));

        Result disconnected = solve(
                4, new long[][] {{0, 1, 8}, {2, 3, 7}},
                new int[] {0, 2}, new int[] {1, 3},
                null, null);
        System.out.println("Disconnected routes: "
                + score(disconnected));

        Result zero = solve(
                3, new long[][] {{0, 1, 0}, {1, 2, 9}},
                new int[] {0}, new int[] {2}, null, null);
        System.out.println("Zero bottleneck: " + score(zero));

        Result noRoute = solve(
                4, new long[][] {{0, 2, 4}, {1, 3, 4}},
                new int[] {0}, new int[] {3}, null, null);
        System.out.println("No route: " + score(noRoute));

        Result selfLoop = solve(
                2, new long[][] {{0, 0, 100}, {0, 1, 4}},
                new int[] {0}, new int[] {1}, null, null);
        System.out.println("Self-loop ignored: " + score(selfLoop));

        Result quota = solve(
                2, new long[][] {{0, 1, 9}},
                new int[] {0}, new int[] {1},
                new long[] {4}, new long[] {6});
        System.out.println("Direct quota: " + score(quota));

        Result transit = solve(
                4, new long[][] {
                        {0, 1, 6}, {1, 2, 6}, {2, 3, 5}
                },
                new int[] {0, 1}, new int[] {3},
                new long[] {6, 2}, new long[] {8});
        System.out.println("Source as transit: "
                + score(transit)
                + ", sent=" + transit.sourceSent());

        try {
            solve(2, new long[][] {{0, 1, 5}},
                    new int[] {0}, new int[] {0},
                    null, null);
            System.out.println("Overlap rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Overlap rejected: true");
        }

        try {
            solve(2, new long[][] {{0, 1, -1}},
                    new int[] {0}, new int[] {1},
                    null, null);
            System.out.println("Negative rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Negative rejected: true");
        }

        try {
            solve(2, new long[][] {{0, 1, 5}},
                    new int[] {}, new int[] {1},
                    null, null);
            System.out.println("Empty sources rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Empty sources rejected: true");
        }

        try {
            solve(2, new long[][] {{0, 1, 5}},
                    new int[] {0}, new int[] {},
                    null, null);
            System.out.println("Empty sinks rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Empty sinks rejected: true");
        }
    }
}
~~~

### 10.1. Compile and Run

Use JDK 17 or newer:

~~~bash
javac -encoding UTF-8 MultiSourceMultiSinkFlowDemo.java
java MultiSourceMultiSinkFlowDemo
~~~

**Exact stdout for the program's arc order and traversal:**

~~~text
Main unbounded: flow=19, cut=19, sent=[11, 8], received=[10, 9], residualReachable=[0, 1, 2, 3, 4, 5]
Main capped: flow=12, cut=12, sent=[7, 5], received=[5, 7], residualReachable=[0, 1, 2, 3, 4, 5, 6, 7]
Parallel: flow=7, cut=7
Disconnected routes: flow=15, cut=15
Zero bottleneck: flow=0, cut=0
No route: flow=0, cut=0
Self-loop ignored: flow=4, cut=4
Direct quota: flow=4, cut=4
Source as transit: flow=5, cut=5, sent=[3, 2]
Overlap rejected: true
Negative rejected: true
Empty sources rejected: true
Empty sinks rejected: true
~~~

### 10.2. Reading the Output

**Main unbounded:** total 19, equal to min-cut 19; the two sources inject 11 and 8, the two sinks receive 10 and 9. Vertices 0..5 lie on the reachable side of the minimum cut.

**Main capped:** total drops to 12, matching the reception-quota sum 5+7. Source 0 exhausts its quota of 7; source 1 injects 5 out of up to 6. Both sinks receive exact [5,7].

**Parallel:** two 0→1 arcs of capacities 4 and 3 are used for a total of 7. Do not drop the second arc because endpoints match.

**Disconnected routes:** two disjoint components 0→1 and 2→3, yet both have a source and sink wired to the super-terminals. Total 8+7=15. The original graph itself **need not be connected** to apply multi-terminal max-flow.

**Zero bottleneck:** arc 0→1 of capacity 0 blocks the path to sink; max-flow equals 0 even with a capacity-9 arc downstream.

**No route:** positive-capacity arcs exist, yet real source 0 cannot reach real sink 3; answer 0.

**Self-loop ignored:** arc 0→0 capacity 100 moves nothing to another vertex and thus cannot raise max-flow; only arc 0→1 capacity 4 produces flow.

**Direct quota:** original path has capacity 9, source can supply at most 4, and sink accepts at most 6, giving max flow 4.

**Source as transit:** real source 1 both injects 2 units from super-source and receives 3 units from real source 0, forwarding 5 total across the network. Thus output `sent=[3,2]`, not `[5,0]`. This reflects **net injection quotas**, not forbidding incoming flow into a source.

**Rejected:** the code rejects a vertex appearing in both source and sink sets, negative capacity, and empty source/sink arrays. This is an **API contract**, not a claim that every mathematical formulation forbids empty sets.

### 10.3. Why Check for Overlapping Sources/Sinks?

If a vertex x belonged to both S and T, the naive reduction creates:

~~~text
s* -> x -> t*
~~~

This path could push flow **without traversing any original arc**, producing a result unrelated to real network transport. Therefore the code **requires S and T to be disjoint**.

If a problem gives a single location that both supplies and consumes, you must specify **what counts as internal production, internal consumption, and whether self-cancellation is allowed**; it may require splitting roles into two separate nodes/ports with explicitly modeled edges between them. Never ignore this issue and accept a bogus s*→x→t* path.

### 10.4. Why Can Self-Loops Be Skipped?

An arc u→u produces 0 net change at vertex u and never moves flow from a source to a different sink. Skipping self-loops does not change the standard max-flow value. The code **still validates that self-loop capacity is nonnegative**, yet skips adding it to the residual network or bound B.

Skipping self-loops also avoids reverse-index bugs when forward and reverse arcs share the same adjacency list. If self-loops must be stored for reporting, handle the two reverse indices carefully.

### 10.5. Why Compute Min-Cut from Original Capacities?

Residual capacities after max-flow do not equal initial capacities. To certify min-cut, the program keeps `extendedArcs` containing original and auxiliary arcs with **initial** capacities, then sums capacities of arcs crossing from the reachable side to the unreachable side.

Never add capacities of **reverse residual arcs** into the cut; they are algorithmic structures, not physical original arcs with their own capacities.

### 10.6. Auxiliary Arcs and Injection/Reception Totals

`addEdge` returns a reference to the forward residual arc. If an auxiliary arc initially had capacity C and ends with residual R, the net flow across that arc is **C−R**.

The code uses this formula to report `sourceSent` and `sinkReceived`, then verifies:

\[
\sum sourceSent_i
=
\sum sinkReceived_j
=
maxFlow
=
minCutCapacity.
\]

These are four important, semantically independent checks.

## 11. Capacities, Quotas, and Node Constraints

Auxiliary arcs enforce **net emission/reception**, yet do not automatically cap total throughput passing through a vertex.

For instance, real source 1 has:
- 2 units **injected from super-source**.
- 3 units **received from another real source**.
- 5 units **pushed onward to intermediate nodes**.

Emission quota a_1=2 is still obeyed because it constrains only **new flow injected from outside the network**, not forwarded transit flow.

If a real problem states “each factory can **process** at most 2 units across all passing arcs,” that is a **node capacity**, not merely a super-source→source arc capacity. A standard technique:

~~~text
v_in --[nodeCapacity]--> v_out
~~~

- Redirect all incoming arcs of v to **v_in**.
- Redirect all outgoing arcs of v from **v_out**.
- Add arc v_in→v_out with the node's processing capacity.
- Connect source/sink auxiliary arcs to the port matching the intended semantics.

Clarify whether sources may relay transit flow and which sum is capped before choosing how to wire the ports.

**If transit at sources is forbidden:** disallow original arcs entering sources, or split emission vs. relay roles into separate nodes as specified.

**If transit at sinks is forbidden:** disallow original arcs leaving sinks, or split reception vs. relay roles.

**If goods from source i must reach a specific designated sink j:** that may be a **multi-commodity flow** problem or require flow labeling, harder than single-commodity max-flow. The super-source/super-sink reduction solves **total uncolored flow without source–sink pairing**.

## 12. Why Not Sum Pairwise Source–Sink Results?

Consider two sources A and B both shipping through **one narrow arc** x→y of capacity 5 to one or more sinks. Run separately:
- Max-flow from A to one sink might achieve 5.
- Max-flow from B to another sink might also achieve 5.

Adding 5+5=10 is wrong when both plans use the same arc x→y of capacity 5. **The shared network allows at most 5 through that arc**, so joint optimization must be solved simultaneously.

Even prioritizing source A by running max-flow, “freezing” A's flow, and then running source B can miss better distributions: max-flow may need to **cancel and reroute** part of earlier flow via reverse residual arcs.

**Super-source** inherently prioritizes no particular source; it bundles all supply rights into one optimization. If you need source priority, proportional fairness, or maximizing the number of fully satisfied sinks, add appropriate objectives/constraints rather than assuming an arbitrary max-flow delivers it.

## 13. Numeric Limits and Safe INF Selection

In many code samples, people write:

~~~java
long INF = Long.MAX_VALUE;
~~~

for auxiliary arcs. This can work if all additions and total flow are controlled, yet it is **not mathematical infinity**. When multiple large arcs cause the real total to exceed `long`, accumulated sums can overflow.

The code above proactively:
1. Sums capacities of **useful original arcs** into bound B via `Math.addExact`.
2. Without individual quotas, sets each auxiliary arc to **B**.
3. With individual quotas, sets auxiliary arcs to exact nonnegative quota values.
4. Sums total flow and min-cut via `Math.addExact`.
5. Keeps every residual subtraction/addition within numeric bounds since flow per arc never exceeds initial capacity and total flow is bounded by B.

**Arithmetic capability condition:** the sum of useful original arc capacities must fit in `long` in this implementation. If it exceeds that limit, use `BigInteger` or a big-number implementation; never silently set B lower than actual capacity.

Choosing B also aids clarity: since total flow across the network cannot exceed the sum of all arc capacities, a capacity-B auxiliary arc **cannot create a bogus bottleneck** on the optimum.

## 14. Complexity

Let:
- n = number of real vertices.
- m = number of real directed arcs (excluding skipped self-loops).
- p = number of sources.
- q = number of sinks.

After transformation:

\[
V'=n+2,\qquad E'=m+p+q.
\]

**Building the network** takes O(V'+E') time and memory. For each real or auxiliary arc, the residual structure holds **two objects**: forward and reverse, so total arc objects is 2E' (the factor of 2 leaves asymptotic order unchanged).

**Dinic on general-capacity networks** has time upper bound:

\[
\boxed{O(V'^2 E')}.
\]

This is the standard worst-case bound for Dinic on general directed flow networks. On special network classes, Dinic has tighter bounds, yet specialized bounds must not be assumed without their hypotheses.

**Algorithm memory**:

\[
\boxed{O(V'+E')}.
\]

Includes residual adjacency lists, `level`, `next`, BFS queue, and DFS recursion stack along augmenting paths. DFS depth can reach O(V'). On networks with very long augmenting paths, **Java recursion risks `StackOverflowError`**; for extremely deep graphs, implement blocking-flow DFS using an **explicit stack** instead of recursion.

**Extracting min-cut after max-flow** takes one more O(V'+E') BFS, then scanning original + auxiliary arcs in O(E'). Tallying injected/received totals takes O(p+q).

If only max-flow is needed without certificates or statistics, `extendedArcs`, `TerminalLink`, and min-cut extraction can be omitted to reduce extra memory, though keeping them is great for learning and debugging.

## 15. Independent Verification via Min-Cut on Small Networks

A test method **independent of Dinic** is enumerating all cuts on the auxiliary network when n is small.

There are V'=n+2 vertices, with s* required on the source side of the cut and t* on the sink side. Every real vertex can go on either side, leaving only:

\[
2^n
\]

partitions to check (one bit per real vertex).

For each partition, sum capacities of **initial arcs going from the s* side to the t* side**, including auxiliary arcs. The smallest value is the **min-cut oracle**.

Pseudocode:

~~~text
arcsExtended = all original directed arcs
for each source si:
    arcsExtended.add(superSource -> si, sourceLimit[si] or B)
for each sink tj:
    arcsExtended.add(tj -> superSink, sinkLimit[tj] or B)

bestCut = +INF
for each bitMask over n original vertices:
    A = {superSource} plus vertices selected in bitMask
    Bside = all remaining vertices plus {superSink}

    cutCapacity = 0
    for each arc (u, v, capacity) in arcsExtended:
        if u in A and v in Bside:
            cutCapacity += capacity

    bestCut = min(bestCut, cutCapacity)

assert DinicMaxFlow == bestCut
~~~

Compute cuts **directionally**, never adding arcs going from Bside back to A. With two parallel same-direction arcs, **both contribute capacity** when severed between their endpoints.

For instance n=8 has only \(2^8=256\) partitions of real vertices — small enough to verify F=19 and F=12 independently. This method **requires no second max-flow algorithm**; it rests directly on the min-cut definition and the max-flow min-cut theorem.

### Additional Invariant Checks

For Java's `Result`:
- `maxFlow` ≥0.
- `maxFlow == minCutCapacity`.
- Sum of all `sourceSent` equals `maxFlow`.
- Sum of all `sinkReceived` equals `maxFlow`.
- `0≤sourceSent[i]≤sourceLimits[i]` when quotas exist, similarly for `sinkReceived`.
- No real arc is used beyond capacity.
- Super-sink is **no longer** reachable from super-source via positive residual arcs.
- If no path exists from any real source to any real sink, `maxFlow=0`.
- Adding a **capacity-0** arc cannot increase max-flow.
- Reordering input arcs **does not change `maxFlow`** (though source/sink distributions may differ).
- Increasing an arc capacity without changing other constraints **cannot decrease the optimal value**.
- With disjoint sources/sinks, value never exceeds total source quota, total sink quota, or bound B.

Note: **`minCutCapacity` is computed across the full auxiliary network**, not just original arcs; when quotas exist, auxiliary arcs themselves can form the cut.

## 16. Common Mistakes

1. **Running max-flow per source–sink pair and summing results**, reusing intermediate arc capacities beyond limits.
2. **Reversing auxiliary arc directions** into real source→super-source or super-sink→real sink.
3. **Choosing too small an INF constant**, artificially capping true max-flow.
4. **Using `Long.MAX_VALUE` blindly without overflow checks**, risking overflow on total flow or min-cut.
5. **Setting super-source arc capacities to 1 per source** when the problem does not limit each source to 1 unit.
6. **Setting sink auxiliary capacities to reception quotas and mistaking them for minimum demands**; they are upper bounds only.
7. **Allowing the same vertex in both source and sink sets** without handling synthetic s*→x→t* paths.
8. **Failing to deduplicate source/sink IDs within each set**, creating multiple auxiliary arcs for one terminal and breaking quotas.
9. **Assuming sources cannot receive flow or sinks cannot forward flow** while keeping original arcs violating that policy.
10. **Giving a source quota a yet treating it as total outgoing flow**, even when it receives flow from another source.
11. **Confusing reverse residual arcs with physical opposing arcs**, corrupting the directed network model.
12. **Forgetting to update reverse arcs during augmentation**, preventing the algorithm from undoing/rebalancing earlier flow.
13. **Allowing negative capacities**, outside the standard max-flow model.
14. **Dropping parallel arcs because endpoints match**, reducing available capacity.
15. **Thinking a huge-capacity self-loop raises max-flow**, even though it sends nothing to another vertex.
16. **Marking vertices permanently visited across all augmentations**, blocking future paths that reuse remaining residual capacity.
17. **Forgetting to reset `next` when BFS builds a new level graph**, causing Dinic to skip valid arcs.
18. **Not checking `residual>0` before traversing an arc**, producing invalid augmenting paths.
19. **Building BFS levels on physical arcs without reverse residual arcs**, missing rerouting augmenting paths.
20. **Computing min-cut from remaining residual capacities instead of initial capacities**, breaking the optimality certificate.
21. **Counting reverse residual arcs as original arcs in the cut**, misreporting cut capacity.
22. **Failing to separate total node throughput limits from net injection/withdrawal limits**, applying quotas wrongly.
23. **Claiming all minimum demands are met solely because `maxFlow` is large**, ignoring per-sink constraints.
24. **Not distinguishing single-commodity flow from multi-commodity flow**, assuming each source pairs with a fixed sink without extra constraints.
25. **Using `int` for large capacity totals**, causing negative overflow and breaking the algorithm.
26. **Ignoring disconnected original graphs**, where separate source–sink components can still contribute flow.
27. **Forgetting to verify sums of `sourceSent` and `sinkReceived`**, missing flow-conservation bugs.
28. **Using unchecked recursive DFS depth** on huge networks and hitting `StackOverflowError`.
29. **Not stating each input arc is directed**, and automatically adding physical reverse arcs absent from the problem.
30. **Confusing maximizing total flow with maximizing the number of fully satisfied sinks**, two different objective functions.

## 17. Self-Check Exercises

**Question 1.** How are multiple sources and multiple sinks converted into a single-source single-sink problem?

**Answer:** Add super-source s*, connect s*→each real source; add super-sink t*, connect each real sink→t*. Keep original arcs intact and run max-flow once from s* to t*.

**Question 2.** Why can't we sum max-flow results for each source–sink pair?

**Answer:** Individual flows can reuse a shared intermediate arc beyond its true capacity. A joint optimization sharing all arcs is required.

**Question 3.** Without individual quotas, what capacity should auxiliary arcs receive?

**Answer:** Choose B equal to the **sum of capacities of useful original arcs** (excluding self-loops), using a wide enough integer type with overflow checks. No max-flow can exceed B, so auxiliary arcs never form artificial bottlenecks.

**Question 4.** If real source i has quota 7 on arc s*→i, what quantity does 7 limit?

**Answer:** It limits **net injection from outside the network via the super-source**. If i also receives flow from other real vertices, total flow leaving i can exceed 7 without violating its injection quota.

**Question 5.** Does arc `t_j→t*` of capacity 5 force sink j to receive at least 5?

**Answer:** No. It only caps reception at **at most 5**. Minimum demands require a separate model with lower bounds / feasible flow.

**Question 6.** If a vertex is both a source and a sink, why does it need special handling?

**Answer:** A path `s*→x→t*` could bypass the original network, creating bogus flow. Require terminals to be disjoint or split roles explicitly.

**Question 7.** In the 8-vertex network from Section 7, what is the uncapped max-flow?

**Answer:** **19**. The four arcs entering both sinks have combined capacity 8+2+6+3=19, and the algorithm finds a flow reaching 19.

**Question 8.** With source quotas [7,6] and sink quotas [5,7], what is the result?

**Answer:** **12**, because total reception quota is 12 and a flow of 12 exists. One solution injects [7,5] and receives [5,7].

**Question 9.** Why do reverse residual arcs initially have capacity 0?

**Answer:** Initially there is no flow to cancel. Pushing f along a forward arc adds f to the reverse residual arc to represent the ability to undo/adjust prior flow.

**Question 10.** Why must `maxFlow == minCutCapacity` hold after Dinic?

**Answer:** By the max-flow min-cut theorem, when no augmenting path remains, vertices reachable from s* in the residual network define a cut whose capacity equals the maximum flow.

**Question 11.** Given parallel arcs 0→1 with capacities 4 and 3, what is uncapped max-flow from 0 to 1?

**Answer:** **7**, because the two arcs are independent channels; never drop duplicate-endpoint arcs.

**Question 12.** Must the original network be connected?

**Answer:** No. Separate components having their own source–sink pairs can still contribute flow; e.g., two disjoint routes of capacities 8 and 7 yield 15 total.

**Question 13.** If a vertex has total processing limit 10, is setting arc s*→that vertex to capacity 10 sufficient?

**Answer:** Not necessarily. That caps **net injection**, not total transit received from elsewhere and forwarded. A node-capacity model is needed, typically splitting into `v_in` and `v_out`.

**Question 14.** What is the worst-case complexity of Dinic on the auxiliary network?

**Answer:** With `V'=n+2` and `E'=m+|S|+|T|`, time bound is **`O(V'^2 E')`** and memory is **`O(V'+E')`**.

**Question 15.** What happens if no path exists from any real source to any real sink?

**Answer:** Max-flow is **0**, even if positive-capacity original arcs exist in unrelated components. The super-source does not create missing paths through the original network.

**Question 16.** To know how much each source i delivers to each sink j, is `Result`'s `sourceSent`/`sinkReceived` enough?

**Answer:** No. Those two lists hold **per-source totals** and **per-sink totals**; recovering pairwise allocations requires **decomposing the flow along paths from super-source to super-sink**, or a different model if distinct commodities must be tracked separately.

**Key Takeaway:** For **multiple sources and multiple sinks**, add **super-source s*→all sources** and **all sinks→super-sink t***, keep the original network intact, and run **max-flow once**. Auxiliary arcs carry sufficiently large bound B if uncapped, or exact supply/reception quotas if capped. Results must satisfy flow conservation and **max-flow = min-cut**. Never confuse upper bounds with minimum demands, never let a single vertex serve as both source and sink unhandled, and never sum pairwise max-flows on the same network.
