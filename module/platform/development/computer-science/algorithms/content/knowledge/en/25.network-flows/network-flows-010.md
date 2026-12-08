# Vertex Capacity Constraints and the Vertex-Splitting Technique

In a standard **network flow** problem, each **arc** u→v has a capacity c(u,v): flow passing along the arc cannot exceed c(u,v). However, many real-world scenarios also limit the total flow that can **pass through a vertex**: a transfer hub can handle only 3 units per hour, a server can accept at most 10 concurrent requests, or each intermediate location may be used by only one path.

**Vertex splitting (node splitting)** converts a vertex capacity constraint into **a capacitated edge**, allowing standard max-flow algorithms such as Edmonds–Karp, Dinic, or Push–Relabel to run directly without modifying the max-flow/min-cut theorem.

Core idea:

- Replace each vertex v with two nodes **v_in** and **v_out**.
- Add an arc **v_in → v_out** with capacity equal to the vertex limit at v.
- Replace each original arc **u → v** with an arc **u_out → v_in**, **keeping the original edge capacity**.
- Choose source/sink in the split network according to whether the two terminals have vertex limits.
- Run max flow on the new network. The resulting value is the maximum flow satisfying **both** the edge and vertex constraints of the original network simultaneously.

This lesson focuses on **directed graphs with nonnegative capacities**, proves the equivalence of the transformation, covers terminal selection, constructs vertex-disjoint paths, explains min-cuts, walks through examples, and gives a **Java 17+ Dinic program**. The final sections provide independent verification via **enumerating all cuts** on the split network and **brute-forcing integral flow assignments** on small original graphs.

## 1. Flow Network Model and Vertex Constraints

Given a directed graph G=(V,E), source s, and sink t with s≠t.

Each arc e=(u,v) has capacity **c_e ≥ 0**. Flow f(e) must satisfy:

**0 ≤ f(e) ≤ c_e.**

For every **intermediate vertex** v other than s,t, the flow conservation condition is:

**total inflow to v = total outflow from v.**

The flow value equals:

**|f| = total outflow from s − total inflow to s**,

and also equals total inflow to t minus total outflow from t.

In a network with **vertex capacities**, each v also has a limit **b_v ≥ 0**. For an intermediate vertex v, we require:

**total inflow to v ≤ b_v**.

By conservation, this condition is equivalent to:

**total outflow from v ≤ b_v**.

This is a cap on **total throughput** through v, not a limit on **each individual incident edge**.

### Bottleneck Example

~~~text
           cap(1->2)=10
      1 ----------------> 2 ----------------> 4
      s                 capVertex[2]=3         t
                        cap(2->4)=10
~~~

Both arcs have capacity 10, yet vertex 2 can process only 3 units. Therefore the right answer is **3**, not 10.

If you simply run standard max flow and ignore vertex capacity, the algorithm returns 10, violating the requirement.

### Can There Be Negative Edges or Negative Capacities?

In **standard max flow**, capacities are **nonnegative**. Negative weights usually appear in **min-cost flow** as **costs**, not capacities. If a problem gives edge costs, keep cost separate from capacity.

Vertex splitting handles capacities. It does not by itself solve minimum-cost problems, and the demo program rejects negative capacities.

## 2. Why Can't We Just Cap Each Incident Arc's Capacity?

Suppose v receives flow from two vertices a,b and sends flow to c:

~~~text
a --(5)--> v --(10)--> c
b --(5)--> v
vertexCapacity[v] = 6
~~~

If we cap **each incoming arc to v** at min(arc,6), we can still send 5 from a and 5 from b, totaling 10 through v, exceeding limit 6.

If we cap **each outgoing arc from v** at min(arc,6), the sum across multiple outgoing arcs could still exceed 6.

A vertex constraint is a **single shared constraint** over all incident arcs, not an independent cap per arc. We need to create a **single chokepoint** that every unit passing through v must traverse.

**The arc v_in → v_out is that single chokepoint.**

## 3. Splitting v into v_in and v_out

For each original vertex v, create two new nodes:

**v_in** — where arcs entering v terminate.

**v_out** — where arcs leaving v originate.

Add the internal arc:

**v_in → v_out, capacity = b_v.**

Replace each original arc (u,v,c) with:

**u_out → v_in, capacity = c.**

Illustration:

~~~text
Original graph:

s --(8)--> v --(9)--> t
            b_v = 3

After splitting:

s_out --(8)--> v_in --(3)--> v_out --(9)--> t_in
                       ^
             vertex-capacity arc
~~~

All flow trying to travel from arcs entering v to arcs leaving v must cross **v_in→v_out**, so the total cannot exceed 3.

If a vertex has no vertex capacity limit, set the internal arc **v_in→v_out** to a **safe INF** capacity, larger than every feasible flow value under consideration.

### Node and Arc Counts After Transformation

If the original network has n vertices and m arcs:

- The split network has **2n nodes**.
- There are **n internal arcs** v_in→v_out.
- There are **m arcs modeling original arcs** u_out→v_in.
- Total **n+m arcs before adding residual reverse edges**.

Hence the transformed input size remains **O(n+m)**. This technique increases network size only linearly, not to O(n²).

### 0-Based Array Indexing

With original vertex labels v from 1 to n, we can encode:

**in(v) = 2·(v−1)**

**out(v) = 2·(v−1)+1**.

Example:

| Original vertex | in(v) | out(v) |
| ---: | ---: | ---: |
| 1 | 0 | 1 |
| 2 | 2 | 3 |
| 3 | 4 | 5 |
| 4 | 6 | 7 |

Using two distinct indices prevents confusing **original edge capacities** with **vertex capacities** in code.

## 4. Split Network Handling Edge and Vertex Capacities Simultaneously

Consider the network:

~~~text
s=1            2 (vertex cap=2)
  \           / \ 
   \(edge 5) /   \ (edge 5)
    -------> 2     -------> t=4

   \(edge 5)       (edge 5)
    -------> 3     -------> t=4
               (vertex cap=1)
~~~

Original arcs:

~~~text
1 -> 2 capacity 5
1 -> 3 capacity 5
2 -> 4 capacity 5
3 -> 4 capacity 5
~~~

Limits at intermediate vertices:

**b_2=2**, **b_3=1**.

No limits at source/sink under the current convention.

The split network consists of:

~~~text
1_out -> 2_in    cap 5
2_in  -> 2_out   cap 2
2_out -> 4_in    cap 5

1_out -> 3_in    cap 5
3_in  -> 3_out   cap 1
3_out -> 4_in    cap 5
~~~

We can send:

- 2 units along 1→2→4.
- 1 unit along 1→3→4.

Total **3**. No more can be sent because every path from 1 to 4 passes through 2 or 3, whose combined vertex capacity is **2+1=3**.

If vertex capacities were ignored, edge capacities would allow **10**. This shows **vertex bottlenecks differ from edge bottlenecks**.

## 5. Are Source and Sink Constrained?

This is a critical modeling choice.

In many max-flow problems, constraints on **intermediate vertices** apply only to v≠s,t. Source s and sink t are typically **exempt from vertex capacity limits**, unless explicitly stated otherwise.

### Case A: s and t Have No Vertex Limits

Choose source/sink in the split network as:

**source' = s_out**.

**sink' = t_in**.

Every path from s_out to t_in must cross the internal arcs of **intermediate vertices**; it is not forced through s_in→s_out or t_in→t_out at the endpoints.

We may still create internal arcs for s,t with capacity INF, yet choosing source `s_out` and sink `t_in` ensures they never limit end-to-end flow on an s–t path.

### Case B: s and t Also Have Their Own Capacities

If the problem requires source s to supply at most b_s and sink t to accept at most b_t, choose:

**source' = s_in**.

**sink' = t_out**.

Then every s→t flow passes through s_in→s_out and t_in→t_out, constraining both ends.

### Example Where Both Choices Yield Different Answers

~~~text
1 -> 2 cap 10
2 -> 3 cap 10

b_1 = 2, b_2 = 5, b_3 = 1
s=1, t=3
~~~

- If **s,t are exempt**, the bottleneck is vertex 2: max flow = **5**.
- If **s,t are enforced**, the bottleneck is vertex 3: max flow = **1**.

You cannot blindly return 1 or 5 without checking whether the specification limits the two terminal vertices.

### Note on Arcs Entering s or Leaving t

A network may contain arcs entering the source or leaving the sink. They do not change the definition of max flow: the flow value is **net outflow at s**, or **net inflow at t**.

In an s–t max-flow solution, flow cycles can be stripped and the value represented by s→t paths. Therefore selecting endpoints in the split network as above still models the objective accurately, even if the input has arcs cycling around the source or sink.

## 6. INF Capacity: Large Enough Without Overflowing

When a vertex is unconstrained, we want arc **v_in→v_out** to have a capacity so large it **can never be a bottleneck** in the problem.

Never blindly set `INF=10^9`, since valid total flow might exceed 10^9. Nor should you add to **`Long.MAX_VALUE`** without checking for overflow.

For a max-flow problem with nonnegative integer original arc capacities, choose:

**B = 1 + sum of capacities of all original arcs**.

Max flow cannot exceed the sum of capacities of all original arcs; hence **B exceeds every feasible max-flow value**. Giving unconstrained vertex arcs capacity B is sufficient.

### Arithmetic Condition for Using `long`

When using `long`, computing B must be safe:

- Every c_e ≥ 0.
- The sum of all original arc capacities plus 1 does not exceed **`Long.MAX_VALUE`**.
- If the sum exceeds `long` range, use big integers, tighter data bounds, or a different representation.

The Java code below uses **`Math.addExact`** during summation to **throw an explicit error** rather than silently producing a broken INF. Thus correctness is protected by a **transparent input contract**.

### Do We Really Need B+1 Instead of B?

Choosing B equal to `sum(c_e)+1` guarantees every “unconstrained” arc strictly exceeds any real max flow. Another proven upper bound can also be used. Never pick an arbitrary constant without knowing the data bounds.

### Case m=0

Total original arc capacity is 0; B=1. No path exists from s to t, so max flow is 0. Internal arcs of capacity 1 can still be added without creating any path from source to sink.

## 7. Proof That the Transformation Preserves the Problem

We must prove both directions: every feasible flow on the original network maps to a feasible flow on the split network; and every feasible flow on the split network maps back to the original network without violating edge or vertex capacities.

### Direction 1: Original Flow → Split Flow

Suppose f is a feasible s–t flow on the original graph.

- For each original arc e=(u,v), set the flow on simulated arc **u_out→v_in** to **f(e)**. Since f(e)≤c_e, simulated arc bounds hold.
- For each intermediate vertex v, set the flow on **v_in→v_out** to the total original inflow to v. By conservation at v, this equals total original outflow from v.
- If vertex capacity is b_v, that total is ≤b_v, so the internal arc is valid.

At v_in, total flow from incoming original arcs equals flow forwarded to v_out. At v_out, flow received from v_in equals total flow leaving on outgoing original arcs. Hence conservation holds at all new nodes.

At endpoints s,t, handle per the source'/sink' selection in Section 5. When s,t are exempt, decompose the flow into s→t paths and cycles; discard unnecessary cycles without altering flow value, then map the s→t paths.

Thus every feasible flow value in the original network is also feasible in the split network.

### Direction 2: Split Flow → Original Flow

Suppose f' is a feasible flow on the split network.

- For each original arc (u,v), take the flow on **u_out→v_in** as f(u,v) in the original graph.
- It never exceeds c_e since the simulated arc has capacity c_e.
- For each intermediate vertex v, all flow arriving at v_in from original arcs must cross the single arc **v_in→v_out** before exiting to outgoing original arcs.
- Since this internal arc has capacity b_v, total flow through v cannot exceed b_v.
- Conservation at v_in and v_out implies conservation at original vertex v.

Thus every feasible flow on the split network corresponds to a feasible flow on the original graph with the **same s–t value**.

### Conclusion

Both solution spaces share the exact same set of **feasible flow values** (focusing on optimal values without keeping useless cycles). Therefore:

**maxFlow(original network with vertex capacities) = maxFlow(split network).**

Because the split network is an ordinary flow network, we can apply the **max-flow/min-cut theorem** and standard max-flow algorithms directly.

## 8. Reverse Residual Arcs and Vertex Capacities

When using Dinic or Edmonds–Karp, every arc added to the split network gets:

- A **forward residual arc** with initial capacity.
- A **reverse residual arc** with initial capacity 0.

If x units are pushed along the forward arc, forward residual capacity decreases by x and reverse residual capacity increases by x. Reverse arcs allow **canceling or revising** earlier flow decisions when finding new augmenting paths.

This applies to **both internal arcs v_in→v_out** and simulated original arcs.

### Never Create an Initial Reverse Arc with the Same Capacity

An original arc u→v of capacity c allows flow only in direction u→v. Adding an independent opposing arc v→u with capacity c when the input lacks it **alters the directed problem**.

A reverse residual arc starts with capacity **0**, not as an opposing physical edge pre-granted capacity c.

### Vertex Splitting Does Not Replace the Residual Graph

Vertex splitting only builds a new network. The max-flow algorithm must still maintain residual capacities properly, including reverse-edge indices. Skipping residuals lets a greedy single-pass path picker get stuck in a suboptimal solution.

## 9. Example Combining Edge and Vertex Bottlenecks

Consider the graph:

~~~text
1 -> 2 cap 5
1 -> 3 cap 2
2 -> 4 cap 2
2 -> 3 cap 3
3 -> 4 cap 4

s=1, t=4
b_2=4, b_3=3
s,t exempt from vertex limits
~~~

We can send:

- **2** units along 1→2→4.
- **2** units along 1→2→3→4.
- **1** unit along 1→3→4.

Total is **5**.

Vertex 2 limit is 4 (2+2), and vertex 3 limit is 3 (2+1), both satisfied. Arc 3→4 allows 4, yet only 3 is available at vertex 3.

Because all flow reaching 4 must pass through either arc 2→4 (capacity 2) or vertex 3 (capacity 3), the value cannot exceed **2+3=5**. Having constructed a flow of 5, the exact optimum is **5**.

This example shows **max flow can be jointly capped by an original arc and a vertex**, not necessarily by only one type.

## 10. What Does a Minimum Cut Mean After Vertex Splitting?

In the split network, a min cut is a set of arcs crossing from source side S to sink side T with minimum total capacity. Crossing arcs may include:

1. **Internal arcs v_in→v_out**: corresponding to cutting throughput through **vertex v**.
2. **Simulated arcs u_out→v_in**: corresponding to cutting **original arc u→v**.

Hence, with **both edge and vertex capacities**, a min cut can mix **node capacities** and **arc capacities**.

### Example Cutting Only Intermediate Vertices

In a graph with two paths s→2→t and s→3→t, original arcs capacity 5, and b_2=2, b_3=1, cutting the two internal arcs:

~~~text
2_in -> 2_out cap 2
3_in -> 3_out cap 1
~~~

blocks all paths from source to sink with total capacity 3. Min cut has value 3, equal to max flow.

### Do Not Assume Every Cut Is Purely a Vertex Set

If an original arc u→v has capacity 1 while all vertices have large capacities, the min cut may sever **that arc** rather than a vertex. When a problem asks for a pure **minimum vertex cut**, original arc capacities must be set high enough that finite cuts prefer severing vertices, and both terminals must be handled accurately.

To extract a cut certificate, run BFS in the **residual network** from `source'` after max flow. A forward arc crosses the cut if its tail is residual-reachable and its head is unreachable. For a crossing internal arc `v_in→v_out`, v can be viewed as a vertex in the vertex cut, **provided the model ensures cuts only sever vertex arcs**.

**Note:** a capacity-0 arc can also lie on a 0-value cut. Listing only positive-capacity crossing arcs can omit information about completely blocked vertices/arcs.

## 11. Application: Internally Vertex-Disjoint Paths

A famous application of vertex splitting is finding the **maximum number of paths from s to t sharing no intermediate vertices** (internally vertex-disjoint paths).

Construction for a directed graph:

- For each intermediate vertex v, set capacity **v_in→v_out = 1**.
- Source s and sink t are **unconstrained**.
- For each original arc, set capacity **1** if each arc may be used by at most one path; each parallel edge gets its own arc.
- Run max flow from s_out to t_in.

With integer capacities, the integrality theorem guarantees an integral flow solution. The optimal flow decomposes into s→t paths where each intermediate vertex is used by **at most one path**.

### Example

~~~text
s=1

1 -> 2 -> 5
1 -> 3 -> 5
1 -> 4 -> 5

t=5
~~~

With b_2=b_3=b_4=1 and every arc capacity 1, we can send 3 units, corresponding to 3 internally vertex-disjoint paths.

If we add two more routes both forced through vertex 2, the maximum number of independent paths through 2 remains **1**, regardless of how many edges enter/leave 2.

### Distinguishing from Edge-Disjoint Paths

If paths only need to be **edge-disjoint**, you do not need `vertex capacity = 1` on intermediate vertices. One vertex may lie on multiple paths as long as edges do not overlap.

When **internally vertex-disjoint** paths are required, setting capacity 1 on intermediate nodes is the deciding constraint.

### Note on Menger's Theorem

In the non-adjacent form for s,t, Menger's theorem relates the maximum number of internally vertex-disjoint paths to the minimum number of intermediate vertices whose removal separates s from t.

If there is a **direct arc s→t**, no set of intermediate vertices can sever that direct arc. Thus one must not blindly state “minimum internal vertex cut = number of disjoint paths” when s and t are adjacent without additional conditions or conventions.

Giving **each direct arc capacity 1** also lets the model count distinct paths over **individual edges** in directed multigraphs.

## 12. When Can Unnecessary Arcs Be Omitted?

Vertex splitting sometimes creates two nodes even for s and t. If both terminals are exempt and we use `source'=s_out`, `sink'=t_in`, arcs `s_in→s_out` and `t_in→t_out` can simply be given capacity INF.

When only s–t max flow is needed, one might try pruning arcs that cannot lie on an augmenting path s_out→t_in after cycle cleanup, yet this easily introduces bugs when input has arcs returning to source or leaving sink.

A simpler, easier-to-prove approach is to **keep all 2n nodes and n+m arcs**, changing only source/sink per Section 5. Cost stays O(n+m); sacrificing clarity to save a couple of nodes is rarely worthwhile.

### Vertex with b_v = 0

If v is an intermediate vertex with capacity 0, arc `v_in→v_out` can carry zero flow. For s–t paths with positive flow, v acts as a blocked vertex.

If v is s or t and the specification **exempts terminals**, `b_v=0` is not applied at the endpoint and does not block flow. If the specification **enforces terminal limits**, `b_v=0` forces max flow to 0.

This is a great test case for catching **wrong `source'` / `sink'` selection**.

## 13. Complete Java 17+ Code: Vertex Splitting Followed by Dinic

The program below implements:

1. Validating n, s, t, vertex capacities, and arc capacities.
2. Splitting each vertex v into **in(v), out(v)**.
3. Internal arcs with capacity b_v, or INF when unconstrained.
4. Converting each original arc into **out(u)→in(v)** keeping its capacity.
5. Selecting `source'`/`sink'` according to the **`limitTerminals`** flag.
6. Running **Dinic** to find max flow on the 2n-node network.
7. Printing verified sample outputs.

**API contract:** vertices numbered 1..n, n≥2, s≠t; `vertexCap` array has exact length n; value **−1** means “unconstrained at vertex,” all other values must be nonnegative; every arc has capacity≥0. For safe `long` arithmetic, **1 + sum of original arc capacities must fit in `long`**. Otherwise, the program throws `ArithmeticException` from `Math.addExact` and a big-integer implementation is required.

### Standalone Program

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class VertexCapacitySplittingDemo {

    record Arc(int from, int to, long capacity) {}

    static final class Dinic {
        static final class ResidualEdge {
            final int to;
            final int rev;
            long cap;

            ResidualEdge(int to, int rev, long cap) {
                this.to = to;
                this.rev = rev;
                this.cap = cap;
            }
        }

        final List<List<ResidualEdge>> g;
        final int[] level;
        final int[] ptr;

        Dinic(int count) {
            g = new ArrayList<>(count);
            for (int i = 0; i < count; i++) {
                g.add(new ArrayList<>());
            }
            level = new int[count];
            ptr = new int[count];
        }

        void addEdge(int u, int v, long capacity) {
            if (u == v || capacity < 0) {
                throw new IllegalArgumentException(
                        "Invalid transformed edge");
            }

            ResidualEdge forward =
                    new ResidualEdge(v, g.get(v).size(),
                                     capacity);
            ResidualEdge reverse =
                    new ResidualEdge(u, g.get(u).size(), 0L);

            g.get(u).add(forward);
            g.get(v).add(reverse);
        }

        boolean bfs(int source, int sink) {
            Arrays.fill(level, -1);
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.addLast(source);
            level[source] = 0;

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (ResidualEdge e : g.get(u)) {
                    if (e.cap > 0 && level[e.to] < 0) {
                        level[e.to] = level[u] + 1;
                        queue.addLast(e.to);
                    }
                }
            }
            return level[sink] >= 0;
        }

        long dfs(int u, int sink, long pushed) {
            if (pushed == 0) return 0;
            if (u == sink) return pushed;

            List<ResidualEdge> edges = g.get(u);
            while (ptr[u] < edges.size()) {
                ResidualEdge e = edges.get(ptr[u]);

                if (e.cap > 0 &&
                        level[e.to] == level[u] + 1) {
                    long sent = dfs(e.to, sink,
                            Math.min(pushed, e.cap));
                    if (sent > 0) {
                        e.cap -= sent;
                        g.get(e.to).get(e.rev).cap += sent;
                        return sent;
                    }
                }

                ptr[u]++;
            }
            return 0;
        }

        long maxFlow(int source, int sink, long inf) {
            long answer = 0;
            while (bfs(source, sink)) {
                Arrays.fill(ptr, 0);
                while (true) {
                    long sent = dfs(source, sink, inf);
                    if (sent == 0) break;
                    answer = Math.addExact(answer, sent);
                }
            }
            return answer;
        }
    }

    static int in(int vertex) {
        return 2 * (vertex - 1);
    }

    static int out(int vertex) {
        return in(vertex) + 1;
    }

    static long maxFlowWithVertexCap(
            int n, int source, int sink,
            long[] vertexCap, Arc[] arcs,
            boolean limitTerminals) {

        if (n < 2 || source < 1 || source > n
                || sink < 1 || sink > n
                || source == sink) {
            throw new IllegalArgumentException(
                    "Require n>=2 and distinct source/sink");
        }
        Objects.requireNonNull(vertexCap, "vertexCap");
        Objects.requireNonNull(arcs, "arcs");

        if (vertexCap.length != n) {
            throw new IllegalArgumentException(
                    "One vertex capacity per vertex");
        }
        for (long c : vertexCap) {
            if (c < -1) {
                throw new IllegalArgumentException(
                        "Vertex cap must be >=0 or -1");
            }
        }

        // Bound exceeds every feasible s-t flow value.
        long inf = 1L;
        for (Arc arc : arcs) {
            Objects.requireNonNull(arc, "arc");
            if (arc.from() < 1 || arc.from() > n
                    || arc.to() < 1 || arc.to() > n
                    || arc.capacity() < 0) {
                throw new IllegalArgumentException(
                        "Invalid original arc");
            }
            inf = Math.addExact(inf, arc.capacity());
        }

        Dinic dinic = new Dinic(2 * n);

        for (int v = 1; v <= n; v++) {
            boolean terminal = v == source || v == sink;
            long limit = vertexCap[v - 1];
            long effective = (limit == -1
                    || (terminal && !limitTerminals))
                    ? inf : limit;

            dinic.addEdge(in(v), out(v), effective);
        }

        // For original arc u -> v, keep its edge capacity.
        for (Arc arc : arcs) {
            dinic.addEdge(out(arc.from()), in(arc.to()),
                          arc.capacity());
        }

        int s2 = limitTerminals ? in(source) : out(source);
        int t2 = limitTerminals ? out(sink) : in(sink);

        return dinic.maxFlow(s2, t2, inf);
    }

    static void show(String label,
                     int n, int s, int t,
                     long[] vertexCap, boolean limitTerminals,
                     Arc... arcs) {

        long answer = maxFlowWithVertexCap(
                n, s, t, vertexCap, arcs, limitTerminals);
        System.out.println(label + ": " + answer);
    }

    public static void main(String[] args) {
        show("Two vertex bottlenecks", 4, 1, 4,
                new long[] {-1, 2, 1, -1}, false,
                new Arc(1, 2, 5),
                new Arc(1, 3, 5),
                new Arc(2, 4, 5),
                new Arc(3, 4, 5));

        show("Mixed edge and vertex", 4, 1, 4,
                new long[] {-1, 4, 3, -1}, false,
                new Arc(1, 2, 5),
                new Arc(1, 3, 2),
                new Arc(2, 4, 2),
                new Arc(2, 3, 3),
                new Arc(3, 4, 4));

        Arc[] chain = {
                new Arc(1, 2, 10),
                new Arc(2, 3, 10)
        };
        System.out.println("Terminals exempt: "
                + maxFlowWithVertexCap(3, 1, 3,
                    new long[] {2, 5, 1},
                    chain, false));
        System.out.println("Terminals enforced: "
                + maxFlowWithVertexCap(3, 1, 3,
                    new long[] {2, 5, 1},
                    chain, true));

        show("Zero internal capacity", 3, 1, 3,
                new long[] {-1, 0, -1}, false,
                new Arc(1, 2, 8),
                new Arc(2, 3, 8));

        show("Parallel and self loop", 3, 1, 3,
                new long[] {-1, 3, -1}, false,
                new Arc(1, 2, 2),
                new Arc(1, 2, 5),
                new Arc(2, 2, 100),
                new Arc(2, 3, 10));

        show("Direct bypass", 3, 1, 3,
                new long[] {-1, 0, -1}, false,
                new Arc(1, 3, 4),
                new Arc(1, 2, 7),
                new Arc(2, 3, 7));

        show("Disconnected", 4, 1, 4,
                new long[] {-1, 5, 5, -1}, false,
                new Arc(1, 2, 5),
                new Arc(3, 4, 5));

        show("Edge bottleneck", 4, 1, 4,
                new long[] {-1, 10, 10, -1}, false,
                new Arc(1, 2, 2),
                new Arc(1, 3, 6),
                new Arc(2, 4, 5),
                new Arc(3, 4, 1));

        show("No arcs", 2, 1, 2,
                new long[] {-1, -1}, false);
    }
}
~~~

Save the code to **VertexCapacitySplittingDemo.java** as UTF-8. Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 VertexCapacitySplittingDemo.java
java VertexCapacitySplittingDemo
~~~

Program output:

~~~text
Two vertex bottlenecks: 3
Mixed edge and vertex: 5
Terminals exempt: 5
Terminals enforced: 1
Zero internal capacity: 0
Parallel and self loop: 3
Direct bypass: 4
Disconnected: 0
Edge bottleneck: 3
No arcs: 0
~~~

**The code is designed to illustrate the transformation and max flow**, excluding stdin parsing or printing decomposed paths. Those features can be added as needed for a given format.

## 14. Explanation of Key Code Components

### `in` and `out` Functions

For vertex v from 1 to n:

- in(v)=2(v−1).
- out(v)=2(v−1)+1.

Both functions map consistently between the original graph and split graph, avoiding off-by-one errors with Java's 0-based arrays.

### Creating the Right Internal Arcs

~~~java
long effective = (limit == -1
        || (terminal && !limitTerminals))
        ? inf : limit;

dinic.addEdge(in(v), out(v), effective);
~~~

If v is unconstrained, use `inf`. If v is source/sink and the problem **exempts terminals**, also use `inf`.

If the problem enforces terminal capacities, use exact `vertexCap[v−1]`. For instance, source cap 2 and sink cap 1 reduce flow along the chain to 1.

### Original Arcs Keep Their Capacities

~~~java
dinic.addEdge(out(arc.from()),
              in(arc.to()),
              arc.capacity());
~~~

This is the key model-conversion statement. Never overwrite original capacity with vertex capacity, because a problem may enforce **both** simultaneously.

### Residual Network and Reverse-Edge Index

`ResidualEdge` stores:

- **to**: target node in the split network.
- **rev**: index of the reverse residual arc in `to`'s adjacency list.
- **cap**: current residual capacity.

When pushing `sent` units, decrement forward `cap` and increment reverse `cap`. Because the split network only adds arcs between **in and out of two different nodes**, `addEdge` can reject self-loops at the split-network level.

**Note:** an original self-loop v→v turns into arc **v_out→v_in**, whose two nodes differ, so it remains valid input. That self-loop creates a cycle in the split network without increasing s–t max flow; the residual flow algorithm handles it normally.

### Overflow Checking

`Math.addExact` when summing `inf` and incrementing total flow throws **`ArithmeticException`** if `long` overflows. This is intentional to prevent silent wrong answers from overflow.

**Important limitation:** Dinic's DFS in the example uses **recursion**. On very deep networks, recursion depth can reach O(2n) and cause `StackOverflowError` in Java. For huge n, implement blocking-flow DFS with an explicit stack or use a strategy suited to the JVM stack. Do not assume this demo is immune to stack limits when n reaches millions.

## 15. Complexity of the Transformation and of Dinic

Let n be the number of original vertices and m the number of original arcs.

**Split-network construction phase:**

- Create 2n nodes: O(n).
- Add n internal arcs: O(n).
- Add m simulated arcs: O(m).
- Total O(n+m) time and O(n+m) memory, before Java object overhead.

**Max-flow phase via Dinic:**

- Each BFS building level graph: O(V'+E').
- Each blocking-flow phase performs O(E') residual arc inspections (in standard analysis).
- On arbitrary-capacity networks, Dinic's general bound is **O(V'²·E')**.

Substituting V'=2n and E'=n+m:

**O(n²(n+m))** is the standard worst-case unit-cost bound for the illustrated algorithm, ignoring constant factors.

**Memory:** O(n+m) for the split graph and residual edges, `level[]`, `ptr[]`; plus up to O(n) DFS call stack.

On networks with special structure or unit capacities, Dinic has better bounds. Never claim **vertex splitting itself makes max flow run in O(n+m)**: it only scales network size linearly, while max-flow complexity still depends on the max-flow algorithm.

### Quick Comparison of Edmonds–Karp and Dinic

- **Edmonds–Karp:** uses BFS to find shortest augmenting path by arc count, general O(V'E'²); easy to grasp and may suffice for small networks.
- **Dinic:** level-graph BFS and blocking-flow DFS, general bound O(V'²E'); typically much faster when many augmentations are needed.
- **Push–Relabel:** another max-flow option with different bounds and implementation traits, equally compatible with the split network.

Vertex splitting is **independent** of the specific max-flow algorithm chosen.

## 16. Independent Verification via Min-Cut and Flow Enumeration

To QA the code, use **two checks independent of Dinic**.

### 16.1. Enumerating All Cuts of the Split Network (Very Small Graphs)

With V'=2n nodes, an s'–t' cut is specified by a set S containing s' and excluding t'. There are roughly **2^(V'−2)** ways to assign the remaining nodes to S.

For each cut, compute:

**cutCapacity(S) = sum of capacities of all arcs from S to the complement of S.**

Take the minimum over all cuts.

By the max-flow/min-cut theorem, that value must equal Dinic's output. This oracle verifies the **split network** and max-flow execution without using Dinic itself.

For instance, the two-bottleneck graph has a cut severing the two internal arcs at 2,3 summing to 3. No flow can exceed 3, and Dinic finds 3.

### 16.2. Brute-Forcing Flow Assignments on Original Arcs

For tiny n,m and tiny integer capacities, iterate over every choice:

**f(e) ∈ {0,1,...,c_e}** for each arc e.

For each assignment, check:

1. No arc exceeds its capacity.
2. At every intermediate vertex, total inflow equals total outflow.
3. At every intermediate vertex, total inflow does not exceed b_v (skip if unconstrained).
4. Net flow at s equals net flow at t and is nonnegative.
5. If terminals are constrained, s–t value does not exceed b_s,b_t.

Take the maximum value. Because capacities are integral, an optimal max flow has an integral solution, so the oracle matches exactly on small tests.

Primal brute force on the original graph also catches **model-transformation bugs** that a min-cut oracle running on the split network itself might miss.

### What Kinds of Inputs Should Be Tested?

| Case | What to Verify |
| --- | --- |
| An intermediate vertex with small capacity | Flow is capped cleanly at the vertex |
| Arcs with capacities smaller than vertex cap | Flow is capped by the arcs |
| Parallel arcs between same vertex pair | Each arc stays separate and sums properly |
| Original self-loops | Never accidentally create extra s-to-t flow |
| Vertex cap=0 | Zero flow passes through that vertex |
| s/t unconstrained | Uses s_out and t_in |
| s/t constrained | Uses s_in and t_out |
| Direct arc s→t | Can bypass intermediate vertex limits |
| No s→t path | Max flow 0 |
| All arcs capacity=0 | Max flow 0 |
| Unconstrained vertex (−1) | Uses provably large INF |
| Total capacity exceeds `long` | Must fail explicitly or use big-integer type |

Testing only a single chain is insufficient. Many cases require splitting flow across **multiple parallel routes**, residual rerouting, or distributing across vertices with different limits.

## 17. Problems with Edge Capacities **and** Vertex Transit Costs

Sometimes a vertex both limits how many units can pass through and charges a fee **per unit of flow**.

You can attach:

- capacity b_v to arc **v_in→v_out**;
- cost p_v to that internal arc;
- capacity c_e and cost k_e to simulated original arcs.

This yields a standard **min-cost flow / min-cost max-flow** network over the split arcs when the goal is optimizing cost under these constraints.

However, **Dinic maximizes flow value, not minimizes total cost**. Never add a `cost` field to `Arc` and claim Dinic automatically solves min-cost flow.

### Minimum Capacities (Lower Bounds)

If a vertex has constraint **L_v ≤ flowThrough(v) ≤ U_v**, you can give the internal arc **lower bound L_v and upper bound U_v**. Standard max flow only handles upper bounds; checking feasibility with lower bounds requires the **flow with lower bounds** reduction, computing node demands and adding super-source/sink by standard rules.

This goes beyond plain vertex splitting; never treat a lower bound as an ordinary capacity.

## 18. Multiple Sources, Multiple Sinks, and Other Graph Types

### Multiple Sources and Multiple Sinks

If multiple vertices are sources or sinks, add:

- **super source SS**, connecting to original sources via arcs of appropriate capacities.
- **super sink TT**, receiving arcs from original sinks.

Whether to connect to **in(v)** or **out(v)** depends on the objective:

- To enforce vertex capacity at an original source, connect SS→**in(v)** so flow must traverse `v_in→v_out`.
- To exempt an original source from vertex limits, connect SS→**out(v)**.
- To enforce vertex capacity at an original sink, connect **out(v)**→TT.
- To exempt an original sink from vertex limits, connect **in(v)**→TT.

SS/TT arc capacities must also represent per-source/per-sink supply/demand limits; infinite capacity here may be wrong if each terminal has an individual quota.

### Undirected Graphs

For undirected graphs, clarify what **capacity on an undirected edge** means:

- If each direction gets an independent capacity, create two opposing directed arcs.
- If a physical edge has **one shared budget** for both directions, do not immediately interpret two independent c-capacity arcs as enforcing a shared budget in **every raw flow assignment**. For single-pair s–t max flow, opposing flows can be canceled without changing value, yet if an assignment obeying the shared physical budget must be output, normalize afterward or use an **edge gadget**.

Vertex splitting still applies once **arcs and capacities** are modeled accurately.

### When s=t

Standard max flow requires source and sink to be **distinct**. If s=t, “flow value sent from s to t” needs a separate convention, and a naively written augmenting-path solver can give unintended results or infinite loops. Hence the sample API **rejects s=t** instead of guessing a definition.

## 19. Common Mistakes

1. **Changing only individual incident arc capacities** without creating a shared vertex bottleneck.
2. **Reversing the internal arc to v_out→v_in**; the right direction is **v_in→v_out**.
3. **Mapping original arc u→v to u_in→v_out**; the right split mapping is **u_out→v_in**.
4. **Forgetting to preserve original edge capacity** on simulated arcs.
5. **Constraining s/t when the problem only caps intermediate vertices**, yielding too small a max flow.
6. **Ignoring s/t caps when the problem requires them**, yielding too large a max flow.
7. **Choosing s_in,t_out when terminals should be exempt**, or vice versa.
8. **Choosing INF too small**, turning unconstrained vertices into fake bottlenecks.
9. **Using `Long.MAX_VALUE` and adding/multiplying without overflow checks**.
10. **Inconsistent in/out indexing across arcs**, wiring the network wrong.
11. **Forgetting reverse residual arcs**, preventing the algorithm from undoing old flow.
12. **Adding an opposing physical arc of capacity c when input only has u→v**, altering graph directionality.
13. **Allowing negative capacities** in standard max flow.
14. **Confusing vertex capacity with vertex weight/cost**, running Dinic as if it were min-cost flow.
15. **Mistaking total flow through v for max of individual incident arcs**, letting combined flows exceed vertex cap.
16. **Assuming a min cut on the split network contains only vertex arcs**, when it can also sever original arcs.
17. **Solving vertex-disjoint paths without setting intermediate vertex caps to 1**.
18. **Conflating edge-disjoint and vertex-disjoint**, picking the wrong constraint type.
19. **Stating Menger's theorem without the condition for adjacent s,t**, yielding invalid internal vertex-cut claims.
20. **Mishandling vertex cap=0**, letting an allegedly blocked vertex pass flow.
21. **Merging parallel edges while summing/modifying capacities against spec**, producing wrong flow.
22. **Treating original self-loops as s-to-t augmenting paths**, even though they add no connectivity.
23. **Ignoring memory of reverse residual arcs**, underestimating RAM requirements.
24. **Claiming vertex splitting makes Dinic O(n+m)**, ignoring max-flow algorithm complexity.
25. **Ignoring DFS recursion stack limits** on extremely deep networks.
26. **Testing only single-path graphs**, missing two branches sharing one bottleneck vertex.
27. **With multiple sources/sinks, connecting super-source/sink to the wrong in/out side**.
28. **Forgetting each original vertex spawns two nodes and each added arc spawns a reverse residual arc**, underallocating memory.
29. **Treating a lower bound as an upper capacity**, when it requires a feasibility transformation.
30. **Testing split-network max flow only against another solver with the same modeling bug**, without verifying against original-graph flows where possible.

## 20. Self-Check Questions

**Question 1.** Vertex v receives flow from three arcs totaling 12, yet vertex capacity b_v=7. Is this valid?  
**Answer:** No. Total flow through v exceeds 7, even if no individual arc exceeds its capacity.

**Question 2.** Splitting vertex v creates what nodes and what arc?  
**Answer:** v_in, v_out; arc **v_in→v_out** of capacity b_v.

**Question 3.** Original arc u→v of capacity c becomes what arc?  
**Answer:** **u_out→v_in** of capacity c.

**Question 4.** How many nodes and forward arcs does a split network of n vertices and m arcs have?  
**Answer:** 2n nodes and n+m arcs before reverse residual arcs.

**Question 5.** If only intermediate vertices are constrained, which `source'`/`sink'` are used?  
**Answer:** **s_out** and **t_in**.

**Question 6.** If s,t are also constrained, which `source'`/`sink'` are used?  
**Answer:** **s_in** and **t_out**.

**Question 7.** Can an intermediate vertex of capacity 0 pass positive flow?  
**Answer:** No, its internal arc has capacity 0.

**Question 8.** Why must INF exceed any feasible max-flow value?  
**Answer:** So vertices declared “unconstrained” do not accidentally become bottlenecks.

**Question 9.** In a graph with two paths s→2→t and s→3→t, every edge cap 5, b_2=2, b_3=1, what is max flow?  
**Answer:** **3**.

**Question 10.** If every intermediate vertex has capacity 1 and every arc has capacity 1, what does integral flow represent?  
**Answer:** The number of paths selectable without sharing any intermediate vertex (and with each arc used by at most one path).

**Question 11.** What kinds of arcs can a min cut of the split network sever?  
**Answer:** Both **internal vertex-limiting arcs** and **simulated original-edge arcs**, depending on capacities.

**Question 12.** Why not always hardcode a constant INF=10^9?  
**Answer:** Because true max flow could exceed 10^9, creating an artificial bottleneck.

**Question 13.** Does splitting vertices and running max flow automatically solve min-cost flow?  
**Answer:** No. Vertex splitting only models capacity; an algorithm suited to the cost objective must be used.

**Question 14.** What is the general worst-case complexity of Dinic on the split network?  
**Answer:** With V'=2n and E'=n+m, general bound O(V'²E') = O(n²(n+m)), plus O(n+m) to build the network.

**Question 15.** With multiple sources, to enforce vertex capacity on a source x, which side does super-source connect to?  
**Answer:** Connect to **x_in** so flow traverses internal arc x_in→x_out.

**Question 16.** Why isn't “a path goes through v so max flow equals b_v” always true?  
**Answer:** If another s–t path exists **bypassing v**, flow along that path is unaffected by b_v. b_v only caps total flow actually passing through v.

## 21. Summary

**Vertex splitting is a model transformation, not a new max-flow algorithm.**

Procedure for **vertex capacity** problems:

1. Clarify each vertex's limit, and whether s,t **are constrained or exempt**.
2. Create **v_in**, **v_out** for every vertex v.
3. Add **v_in→v_out** with capacity b_v, or a provably large INF when unconstrained.
4. Replace every original arc **u→v** with **u_out→v_in**, preserving c(u,v).
5. Use **s_out→t_in** when terminals are exempt; use **s_in→t_out** to constrain both terminals.
6. Run a standard max-flow algorithm on the split network, e.g., **Dinic**.
7. Use cuts or independent tests to verify the result; remember cuts may include both **vertex arcs and original arcs**.
8. When asking for **internally vertex-disjoint** paths, set vertex cap=1 on intermediate vertices and set edge capacities per the path definition.
9. Check nonnegative capacities, overflow, node/arc counts after splitting, and DFS depth if recursive.

**Key sentence:** **Edge** capacity limits individual links; **vertex** capacity limits **total** flow through a transit point. The single arc **v_in→v_out** brings that aggregate constraint right back into the standard max-flow framework.
