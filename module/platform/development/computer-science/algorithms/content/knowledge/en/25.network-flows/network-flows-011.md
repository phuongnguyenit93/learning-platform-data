# Flows with Lower Bounds and the Circulation Problem

**Flows with lower bounds** extend standard network flows: instead of requiring only that flow on each arc be nonnegative and at most capacity, we also mandate sending **at least a minimum amount** through each arc. The **feasible circulation** problem asks whether we can assign flow to **all directed arcs**, satisfying lower bounds, upper bounds, and **flow balance at every vertex**.

This is an essential tool in distribution, scheduling, transportation, min–max constraints, supply–demand balancing, and s–t flow problems where certain arcs must carry at least L units.

The standard solution transforms a lower-bounded problem into **an ordinary max-flow problem** as follows:

1. For each arc \(u\to v\) with lower bound L and upper bound U, define **excess/residual flow** \(x(u,v)=f(u,v)-L\), so \(0\le x\le U-L\).
2. Compute the **imbalance caused by the mandatory lower-bound flow** at each vertex:
   \[
   b(v)=\sum_{u\to v}L(u,v)-\sum_{v\to w}L(v,w).
   \]
3. Add **super-source** SS, **super-sink** TT, and imbalance-correcting arcs.
4. Run max flow SS→TT on the auxiliary network; a **circulation is feasible if and only if every arc leaving SS is saturated**.
5. Recover the original flow via \(f=L+x\), then verify bounds and conservation equations.

This lesson explains **the orientation of SS/TT arcs** carefully, proves equivalence, gives both feasible and infeasible examples, extends to **vertex supply/demand balances**, shows how to reduce **lower-bounded s–t flow** to circulation, discusses infeasibility certificates via min-cut, complexity, and a **standalone Java 17+ program** using Dinic.

## 1. Exact Problem: Lower Bounds, Upper Bounds, Conservation

Given a directed network \(G=(V,E)\). Each arc e=(u,v) has two integers:

\[
0\le L_e\le U_e.
\]

The **original flow** \(f_e\) must satisfy:

\[
\boxed{L_e\le f_e\le U_e.}
\]

For a **pure circulation** (*circulation without external demands*), every vertex v satisfies **conservation**:

\[
\boxed{\sum_{u\to v} f(u,v)=\sum_{v\to w} f(v,w).}
\]

The left side is **total inflow**, and the right side is **total outflow**. Unlike traditional s–t max flow, **no two source/sink vertices are exempt from conservation**: every vertex acts as a balanced transit node in the equations.

### The Goal Is Feasibility, Not Optimization Yet

A problem may ask only **whether a valid assignment exists**; if so, output **one valid flow vector f**. Maximizing total flow, minimizing cost, or optimizing total throughput are **separate problems** requiring an added objective.

In pure feasible circulation **without costs**, we need not pick a smallest or largest solution under any ordering. Many distinct flow assignments can all be valid. The auxiliary max-flow solver returns one assignment depending on arc ordering and path search, yet **feasibility** does not depend on that order.

### Lower Bounds Can Make All-Zero Flow Invalid

Consider a network with just one arc:

~~~text
0 --[L=2,U=2]--> 1
~~~

This forces `f(0,1)=2`. Then vertex 0 has outflow 2 and inflow 0; vertex 1 has inflow 2 and outflow 0. Because **circulation requires balance at both vertices**, **no solution exists**, even though the arc's bounds are valid.

Conversely, if we add arc `1→0` with bounds `[0,3]`, we can choose `f(0,1)=2`, `f(1,0)=2`; every vertex balances and the problem becomes feasible.

**Flows with lower bounds** do not mean “shortest path with negative weights”: the bounds here are **minimum and maximum quantities**, not arc lengths or costs.

## 2. Eliminating Lower Bounds with Offset Flow Variables

Consider an arc \(u\to v\) with bounds \([L,U]\). Set:

\[
\boxed{x(u,v)=f(u,v)-L(u,v).}
\]

Then:

\[
L\le f\le U
\quad\Longleftrightarrow\quad
\boxed{0\le x\le U-L.}
\]

Thus we can replace each original arc with an arc of **initial residual capacity** \(U-L\). From here, ordinary max-flow algorithms can operate on nonnegative x.

However, a new issue arises: **each vertex is no longer balanced with respect to x alone**. The mandatory L portion created inflow/outflow discrepancies; x must compensate for exactly those discrepancies.

Set:

\[
b(v)=\sum_{\text{arcs entering }v} L_e-\sum_{\text{arcs leaving }v} L_e.
\]

Take the circulation equation for f:

\[
\sum_{\text{entering }v}(L+x)
=
\sum_{\text{leaving }v}(L+x).
\]

Rearranging terms gives:

\[
\sum_{\text{leaving }v}x-\sum_{\text{entering }v}x
=
\sum_{\text{entering }v}L-\sum_{\text{leaving }v}L
=
\boxed{b(v)}.
\]

**Formula to remember:**

\[
\boxed{out_x(v)-in_x(v)=b(v).}
\]

### Sign Interpretation

- **b(v) > 0**: mandatory L causes v to **receive more than it sends out**. Offset flow x must **send out b(v) more** to balance.
- **b(v) < 0**: mandatory L causes v to **send out more than it receives**. Offset flow x must **receive −b(v) more**.
- **b(v) = 0**: L alone already balances at v; x must conserve flow at v.

This is the origin of the edge orientations from super-source and to super-sink. Never memorize edge directions without deriving the equation, because other references may use the **opposite sign** convention for balance variables.

### Sum of b Always Equals 0

Each lower bound L is added once to b at the **receiving vertex** and subtracted once from b at the **sending vertex**. Hence:

\[
\boxed{\sum_{v\in V}b(v)=0.}
\]

This holds even for **self-loops u→u**, because L both enters and leaves the same vertex and the two terms cancel.

The sum of positive b always equals the absolute sum of negative b. However, **sum equality alone does not guarantee feasibility**: paths with enough residual capacity must still exist to carry the compensating flow.

## 3. Building the Auxiliary Network with SS and TT

After replacing every original arc capacity with \(U-L\), add two new vertices:

- **SS**: super-source.
- **TT**: super-sink.

For each vertex v in the original network:

- If \(b(v)>0\), add arc **\(\boxed{SS\to v}\)** with capacity b(v).
- If \(b(v)<0\), add arc **\(\boxed{v\to TT}\)** with capacity −b(v).
- If b(v)=0, add no adjusting arc for v.

Set:

\[
\boxed{B=\sum_{b(v)>0} b(v).}
\]

Run **max flow from SS to TT** on the auxiliary network. Conclusion:

\[
\boxed{\text{Circulation is feasible}\iff\text{MaxFlow}(SS,TT)=B.}
\]

Equivalently: **every arc leaving SS must be saturated**. Since \(\sum b=0\), the total capacity entering TT also equals B. If all B units are pushed, adjusting arcs on both sides are completely saturated.

### Why Does Positive b Connect from SS?

At a vertex v with b(v)>0, we need:

\[
out_x(v)-in_x(v)=b(v).
\]

In the auxiliary network, injecting **b(v) units into v from SS** forces total conservation at v to satisfy:

\[
in_x(v)+b(v)=out_x(v).
\]

Rearranging yields exactly \(out_x-in_x=b(v)\).

Similarly, when b(v)<0, adding edge v→TT carrying −b(v) enforces:

\[
in_x(v)=out_x(v)+(-b(v)),
\]

i.e., \(out_x-in_x=b(v)\).

Therefore the rule `SS→v` for positive b and `v→TT` for negative b is a **direct consequence of the equation**, not an arbitrary convention.

### Quick Sign Table

| b(v) | Meaning of Lower Bounds | Needed Compensating Flow | Auxiliary Arc |
|---:|---|---|---|
| +3 | Excess inflow of 3 | Must send 3 more out | SS→v, capacity 3 |
| −2 | Excess outflow of 2 | Must receive 2 more in | v→TT, capacity 2 |
| 0 | Mandatory part balanced | out_x=in_x | No arc added |

**Sign errors are very common.** Some texts define \(\Delta(v)=out_L-in_L=-b(v)\), in which case SS/TT directions are stated in terms of \(\Delta\) with reversed conditions. There is no contradiction if the formula is consistent. This lesson always uses **`b=in_L−out_L`**.

## 4. Two-Way Equivalence Proof

We must prove this method misses no valid solution and produces no invalid solution.

### Direction 1: If a Valid Circulation f Exists, We Can Push B

Suppose f satisfies all \([L,U]\) and balances at every vertex. Set \(x=f-L\). Then:

\[
0\le x_e\le U_e-L_e.
\]

For every v, the derived equation gives:

\[
out_x(v)-in_x(v)=b(v).
\]

Set flow on auxiliary arcs SS→v to b(v) when b>0, and v→TT to −b(v) when b<0. Then **every original vertex is balanced in the auxiliary network**.

Total flow leaving SS equals B. Thus a feasible SS→TT flow of value B exists. Since total capacity leaving SS is only B, max flow cannot exceed B, so **MaxFlow=B**.

### Direction 2: If B Can Be Pushed, a Valid Circulation f Exists

Suppose auxiliary max flow reaches B. Every arc leaving SS must be saturated, and since total capacity entering TT is also B, every adjusting arc on the TT side is also saturated.

Let `x_e` be the flow sent on the original arc after reducing capacity to \(U-L\). Every x satisfies \(0\le x\le U-L\). Conservation at v in the auxiliary network with saturated SS/TT arcs yields exactly:

\[
out_x(v)-in_x(v)=b(v).
\]

Set \(f_e=L_e+x_e\); we have:

\[
L_e\le f_e\le U_e
\]

and:

\[
in_f(v)-out_f(v)
=
b(v)+in_x(v)-out_x(v)
=
b(v)-b(v)=0.
\]

Hence f is a **valid circulation** of the original network.

Both directions prove **`MaxFlow=B` is both necessary and sufficient**.

### What If B=0?

If all b(v)=0, the lower bounds are **already balanced** at every vertex. Choosing \(x_e=0\) on every arc, i.e. \(f_e=L_e\), is immediately a valid circulation.

The auxiliary network needs to send zero flow; **MaxFlow=0=B**, so the result must be feasible. Never blindly treat “max flow equals 0” as failure.

## 5. Feasible Example: Four Vertices and Seven Arcs

Consider a directed network with vertices 0,1,2,3. Arcs are listed **in exact order** to cross-check recovered flows in Java:

| # | Arc | Lower bound L | Upper bound U | Residual capacity U−L |
|---:|---|---:|---:|---:|
| 1 | 0→1 | 3 | 5 | 2 |
| 2 | 1→2 | 1 | 4 | 3 |
| 3 | 2→0 | 1 | 3 | 2 |
| 4 | 1→3 | 1 | 3 | 2 |
| 5 | 3→0 | 1 | 4 | 3 |
| 6 | 0→2 | 0 | 2 | 2 |
| 7 | 2→3 | 0 | 2 | 2 |

The network has multiple return routes to 0, enabling compensation for mandatory flows.

### Step 1 — Pre-assign f=L

Temporarily setting f to the lower bound on all arcs:

~~~text
f_lower = [3, 1, 1, 1, 1, 0, 0]
~~~

At each vertex:

- Vertex 0: in \(L(2,0)+L(3,0)=1+1=2\), out \(L(0,1)+L(0,2)=3+0=3\). Thus **b(0)=−1**.
- Vertex 1: in \(L(0,1)=3\), out \(L(1,2)+L(1,3)=1+1=2\). Thus **b(1)=+1**.
- Vertex 2: in \(L(1,2)+L(0,2)=1\), out \(L(2,0)+L(2,3)=1\). Thus **b(2)=0**.
- Vertex 3: in \(L(1,3)+L(2,3)=1\), out \(L(3,0)=1\). Thus **b(3)=0**.

Summary:

~~~text
b = [-1, +1, 0, 0]
B = 1
~~~

### Step 2 — Build the Auxiliary Network

Original arcs get capacities from the U−L column. Add:

~~~text
SS -> 1   capacity 1    // b(1)=+1
0  -> TT  capacity 1    // b(0)=-1
~~~

To send one unit from SS to TT, the network must find a path from 1 to 0 on **residual arcs**. One valid path is:

~~~text
SS --1--> 1 --1--> 2 --1--> 0 --1--> TT
~~~

Residual capacities are 3 on 1→2 and 2 on 2→0, so one unit can be pushed. Thus **auxiliary max flow reaches B=1**, proving a circulation exists.

### Step 3 — Recover f=L+x

Take compensating flow \(x(1,2)=1\), \(x(2,0)=1\), all other x equal to 0. Then:

~~~text
f = [3, 2, 2, 1, 1, 0, 0]
~~~

Check at each vertex:

| Vertex | Total f in | Total f out | Conclusion |
|---:|---:|---:|---|
| 0 | 2+1=3 | 3+0=3 | Balanced |
| 1 | 3 | 2+1=3 | Balanced |
| 2 | 2+0=2 | 2+0=2 | Balanced |
| 3 | 1+0=1 | 1 | Balanced |

Every f also lies in \([L,U]\) of its arc. This is a **concrete solution certificate**: not merely claiming existence, but exhibiting flow on every arc.

### Can Other Solutions Exist?

Yes. We could also push x along **1→3→0** since residual capacity allows it. Then f on other arcs changes while all constraints remain satisfied.

Because there is no cost objective, **there is no need to force one solution over another**. The Java output reflects Dinic's arc traversal order, and both forms are valid answers as long as bounds and conservation hold.

## 6. Infeasible Example and Quick Detection

Consider a two-vertex network:

~~~text
0 --[2,2]--> 1
~~~

We have \(b=[-2,+2]\), total B=2. The original arc after subtracting lower bound has capacity \(U-L=0\), and auxiliary arcs are:

~~~text
SS -> 1  capacity 2
0  -> TT capacity 2
~~~

**There is no path from vertex 1 back to vertex 0** in the residual network, so SS cannot send flow to TT. Result:

\[
\boxed{\text{MaxFlow}=0 < B=2}.
\]

Therefore **no feasible circulation exists**.

Common confusion: this network can send **two units of flow from 0 to 1** in an **s–t flow** problem, yet it is **not** a circulation. Circulation requires **balance at both 0 and 1**, whereas s–t flow allows net outflow at the source and net inflow at the sink.

### Failure Certificate via Cut

If auxiliary max flow fails to reach B, the **max-flow min-cut** theorem gives an auxiliary cut of capacity strictly less than B. This certifies insufficient capacity to move compensating flow from vertices with excess outflow to vertices needing extra outflow.

A set-inequality check: for \(X\subseteq V\), define:

- \(L(\delta^-(X))\): sum of lower bounds of arcs **entering X from outside X**.
- \(U(\delta^+(X))\): sum of upper bounds of arcs **leaving X to outside X**.

In a circulation without external supply/demand, balancing X requires:

\[
\boxed{L(\delta^-(X))\le U(\delta^+(X)).}
\]

If the mandatory amount entering X already exceeds the maximum capacity leaving X, **no solution can exist**, no matter how internal arcs of X are adjusted.

In the infeasible example with X={1}: lower bound entering X is 2, while upper bound leaving X is 0, so \(2\le0\) fails. This is an intuitive infeasibility certificate without enumerating all flow vectors.

One must also check the opposite direction (or take the complement of X). This system of cut inequalities over all X underlies the **feasible circulation existence theorem**.

## 7. External Vertex Supply/Demand: Conventions and General Formula

A common variant requires at each vertex v:

\[
\boxed{in_f(v)-out_f(v)=d(v).}
\]

In this lesson:

- **d(v)>0**: vertex **net receives** d(v) units (*demand/sink of supply*).
- **d(v)<0**: vertex **net sends** −d(v) units (*supply/source of supply*).
- **d(v)=0**: transit vertex, normal flow conservation.

Because every arc contributes one inflow and one outflow across the network, a **mandatory precondition** is:

\[
\boxed{\sum_v d(v)=0.}
\]

If total d is nonzero with no external source/sink outside the model, **no solution exists**. Contradictory input can be rejected before running max flow.

### Adjusting the Equation for Offset Flow

With f=L+x:

\[
in_f(v)-out_f(v)=b(v)+in_x(v)-out_x(v)=d(v).
\]

Hence:

\[
\boxed{out_x(v)-in_x(v)=b(v)-d(v).}
\]

Set:

\[
\boxed{a(v)=b(v)-d(v).}
\]

The **general auxiliary rule** mirrors the pure circulation case:

- If **a(v)>0**: add **SS→v** with capacity a(v).
- If **a(v)<0**: add **v→TT** with capacity −a(v).
- If a(v)=0: add no arc.
- Total required saturation is \(\sum_{a(v)>0}a(v)\).

When all d=0, we get a=b and recover the pure circulation algorithm.

### Extended Example on the 4-Vertex Network

Keep b=[−1,+1,0,0], but require:

~~~text
d = [+1, -1, 0, 0]
~~~

Vertex 0 must **net receive 1**, vertex 1 must **net send 1**. Then:

~~~text
a = b - d = [-2, +2, 0, 0]
B = 2
~~~

We need to push **two units of compensating flow** from 1 to 0. Residual path 1→2→0 has minimum capacity 2, so B=2 is achieved and yields a solution:

~~~text
f = [3, 3, 3, 1, 1, 0, 0]
~~~

Check:

- Vertex 0: in \(3+1=4\), out \(3\), so **in−out=+1**.
- Vertex 1: in \(3\), out \(3+1=4\), so **in−out=−1**.
- Vertices 2 and 3 balance.

**Do not flip the meaning of d when reading other references.** Some texts define positive d as **supply** (out−in), opposite to this lesson. Always confirm whether **d is in−out or out−in** before applying formulas.

## 8. Recovering Flow from the Residual Graph

In a max-flow implementation like Dinic, each auxiliary arc is represented by a **forward arc** with remaining capacity and a **reverse arc** storing the right to cancel pushed flow.

For an original arc e with initial offset capacity:

\[
C_e=U_e-L_e,
\]

let \(\operatorname{remaining}_e\) be the capacity left on the **original forward arc** after max flow. The compensating flow is:

\[
\boxed{x_e=C_e-\operatorname{remaining}_e.}
\]

Recovered flow:

\[
\boxed{f_e=L_e+C_e-\operatorname{remaining}_e.}
\]

**Important:** store a **handle referencing the exact forward arc of each original arc**. If the network has **two parallel arcs u→v**, never look up a matrix entry `capacity[u][v]` and assign the same flow to both arcs. Each arc has **its own slot** in the residual graph's adjacency list.

### Auxiliary Arcs Are Not Output Data

Arcs SS→v and v→TT serve only for **balance adjustment**, not as original network arcs. When printing the solution, print **f on only the E original arcs** in input order. Do not include vertices SS/TT in the network vertices returned to the caller.

### What If Max Flow Fails to Reach B?

If the auxiliary network fails to push B, the current x **cannot** satisfy the original constraints. **Never output \(f=L+x\) as a valid solution** in the failure case.

The program here returns `feasible=false`, `flows=null`, alongside `required` and `pushed` to explain the check. That means **no solution exists**, not a Dinic bug.

## 9. Java 17 Program: Lower-Bounded Circulation with Dinic

The code below implements a solver for both cases:

- `circulation(n, arcs)`: pure circulation, **d=0**.
- `circulation(n, arcs, demand)`: requires **in−out=d[v]**, with \(\sum d=0\).
- Supports **parallel edges** and **self-loops**.
- Capacities and flows use **`long`**, with critical arithmetic using `Math.addExact`, `Math.subtractExact`, and `Math.negateExact` to detect overflow rather than returning wrong answers.
- Each original arc is tracked via **`EdgeHandle`** to recover flow accurately even with multiple arcs sharing endpoints.
- The residual network automatically adds reverse arcs starting at 0; self-loops specifically adjust the **reverse arc index** carefully since forward and reverse arcs sit in **the same adjacency list**.
- Dinic uses BFS for the level graph and DFS for blocking flow. **Flow-sending DFS is recursive**; for graphs with huge path lengths, use iterative Dinic or size the call stack appropriately.
- Implementation validates 0≤L≤U, valid endpoints, zero demand sum, and no out-of-range vertices.
- **N=0 with E=0** is treated as a feasible empty circulation; empty result arrays.

Save file **LowerBoundCirculationDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class LowerBoundCirculationDemo {
    record BoundEdge(int from, int to, long lower, long upper) {}
    record EdgeHandle(int from, int index, long initialCapacity) {}
    record Result(
        boolean feasible,
        long[] flows,
        long[] lowerNet,
        long required,
        long pushed
    ) {}

    static final class ResidualEdge {
        final int to;
        final int reverseIndex;
        long remaining;

        ResidualEdge(int to, int reverseIndex, long remaining) {
            this.to = to;
            this.reverseIndex = reverseIndex;
            this.remaining = remaining;
        }
    }

    static final class Dinic {
        final List<List<ResidualEdge>> graph;
        final int[] level;
        final int[] next;

        Dinic(int vertices) {
            graph = new ArrayList<>();
            for (int v = 0; v < vertices; v++) {
                graph.add(new ArrayList<>());
            }
            level = new int[vertices];
            next = new int[vertices];
        }

        EdgeHandle addEdge(int from, int to, long capacity) {
            if (capacity < 0) {
                throw new IllegalArgumentException("negative capacity");
            }

            int forwardIndex = graph.get(from).size();
            int reverseIndex = graph.get(to).size();

            // For a self-loop, adding forward also grows the
            // SAME adjacency list before adding reverse.
            if (from == to) {
                reverseIndex++;
            }

            ResidualEdge forward =
                new ResidualEdge(to, reverseIndex, capacity);
            ResidualEdge reverse =
                new ResidualEdge(from, forwardIndex, 0L);

            graph.get(from).add(forward);
            graph.get(to).add(reverse);
            return new EdgeHandle(from, forwardIndex, capacity);
        }

        private boolean bfs(int source, int sink) {
            Arrays.fill(level, -1);
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.add(source);
            level[source] = 0;

            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (ResidualEdge e : graph.get(u)) {
                    if (e.remaining > 0 && level[e.to] == -1) {
                        level[e.to] = level[u] + 1;
                        queue.add(e.to);
                    }
                }
            }
            return level[sink] != -1;
        }

        private long dfs(int u, int sink, long limit) {
            if (u == sink) {
                return limit;
            }
            List<ResidualEdge> adjacent = graph.get(u);

            for (; next[u] < adjacent.size(); next[u]++) {
                ResidualEdge e = adjacent.get(next[u]);
                if (e.remaining == 0
                        || level[e.to] != level[u] + 1) {
                    continue;
                }

                long sent = dfs(
                    e.to, sink, Math.min(limit, e.remaining)
                );
                if (sent > 0) {
                    e.remaining -= sent;
                    ResidualEdge rev =
                        graph.get(e.to).get(e.reverseIndex);
                    rev.remaining = Math.addExact(rev.remaining, sent);
                    return sent;
                }
            }
            return 0L;
        }

        long maxFlow(int source, int sink) {
            long value = 0L;
            while (bfs(source, sink)) {
                Arrays.fill(next, 0);
                while (true) {
                    long sent = dfs(source, sink, Long.MAX_VALUE);
                    if (sent == 0) {
                        break;
                    }
                    value = Math.addExact(value, sent);
                }
            }
            return value;
        }

        long remaining(EdgeHandle h) {
            return graph.get(h.from()).get(h.index()).remaining;
        }
    }

    static Result circulation(
        int n, List<BoundEdge> arcs
    ) {
        if (n < 0 || n > Integer.MAX_VALUE - 2) {
            throw new IllegalArgumentException("invalid vertex count");
        }
        return circulation(n, arcs, new long[n]);
    }

    // Positive demand[v] means required net INflow at vertex v.
    static Result circulation(
        int n, List<BoundEdge> arcs, long[] demand
    ) {
        Objects.requireNonNull(arcs, "arcs");
        Objects.requireNonNull(demand, "demand");
        if (n < 0 || n > Integer.MAX_VALUE - 2
                || demand.length != n) {
            throw new IllegalArgumentException("invalid vertex count/demand");
        }

        long demandSum = 0L;
        for (long d : demand) {
            demandSum = Math.addExact(demandSum, d);
        }
        if (demandSum != 0L) {
            throw new IllegalArgumentException(
                "sum of demands must be zero"
            );
        }

        int superSource = n;
        int superSink = n + 1;
        Dinic network = new Dinic(n + 2);
        long[] lowerNet = new long[n];
        EdgeHandle[] handles = new EdgeHandle[arcs.size()];

        for (int i = 0; i < arcs.size(); i++) {
            BoundEdge e = arcs.get(i);
            if (e == null || e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException("invalid edge endpoint");
            }
            if (e.lower() < 0L || e.upper() < e.lower()) {
                throw new IllegalArgumentException(
                    "invalid lower/upper bound"
                );
            }

            long extraCapacity =
                Math.subtractExact(e.upper(), e.lower());
            handles[i] = network.addEdge(
                e.from(), e.to(), extraCapacity
            );

            // b(v) = sum of IN lower - sum of OUT lower.
            lowerNet[e.from()] = Math.subtractExact(
                lowerNet[e.from()], e.lower()
            );
            lowerNet[e.to()] = Math.addExact(
                lowerNet[e.to()], e.lower()
            );
        }

        long required = 0L;
        for (int v = 0; v < n; v++) {
            // a(v) = b(v) - demand(v).
            long a = Math.subtractExact(lowerNet[v], demand[v]);
            if (a > 0L) {
                network.addEdge(superSource, v, a);
                required = Math.addExact(required, a);
            } else if (a < 0L) {
                network.addEdge(v, superSink, Math.negateExact(a));
            }
        }

        long pushed = network.maxFlow(superSource, superSink);
        if (pushed != required) {
            // Never publish a partially corrected lower-bound flow.
            return new Result(
                false, null, lowerNet.clone(), required, pushed
            );
        }

        long[] flows = new long[arcs.size()];
        for (int i = 0; i < arcs.size(); i++) {
            BoundEdge original = arcs.get(i);
            EdgeHandle h = handles[i];
            long used = Math.subtractExact(
                h.initialCapacity(), network.remaining(h)
            );
            flows[i] = Math.addExact(original.lower(), used);
        }
        return new Result(
            true, flows, lowerNet.clone(), required, pushed
        );
    }

    // Independent check of the original per-vertex equation.
    static long[] netInMinusOut(
        int n, List<BoundEdge> arcs, long[] flows
    ) {
        if (flows == null || flows.length != arcs.size()) {
            throw new IllegalArgumentException("invalid flow vector");
        }
        long[] net = new long[n];
        for (int i = 0; i < arcs.size(); i++) {
            BoundEdge e = arcs.get(i);
            long f = flows[i];
            if (f < e.lower() || f > e.upper()) {
                throw new IllegalArgumentException("flow violates bounds");
            }
            net[e.from()] = Math.subtractExact(net[e.from()], f);
            net[e.to()] = Math.addExact(net[e.to()], f);
        }
        return net;
    }

    public static void main(String[] args) {
        List<BoundEdge> arcs = List.of(
            new BoundEdge(0, 1, 3, 5),
            new BoundEdge(1, 2, 1, 4),
            new BoundEdge(2, 0, 1, 3),
            new BoundEdge(1, 3, 1, 3),
            new BoundEdge(3, 0, 1, 4),
            new BoundEdge(0, 2, 0, 2),
            new BoundEdge(2, 3, 0, 2)
        );

        Result ordinary = circulation(4, arcs);
        System.out.println("Feasible circulation: "
            + ordinary.feasible());
        System.out.println("Lower net in-out: "
            + Arrays.toString(ordinary.lowerNet()));
        System.out.println("Required auxiliary flow: "
            + ordinary.required());
        System.out.println("Actual auxiliary flow: "
            + ordinary.pushed());
        System.out.println("Recovered edge flows: "
            + Arrays.toString(ordinary.flows()));
        System.out.println("Node net in-out: "
            + Arrays.toString(
                netInMinusOut(4, arcs, ordinary.flows())
            ));

        long[] demand = {1, -1, 0, 0};
        Result withDemand = circulation(4, arcs, demand);
        System.out.println("Demand variant feasible: "
            + withDemand.feasible());
        System.out.println("Demand variant edge flows: "
            + Arrays.toString(withDemand.flows()));
        System.out.println("Demand variant net in-out: "
            + Arrays.toString(
                netInMinusOut(4, arcs, withDemand.flows())
            ));

        Result impossible = circulation(2, List.of(
            new BoundEdge(0, 1, 2, 2)
        ));
        System.out.println("Impossible circulation feasible: "
            + impossible.feasible());
        System.out.println("Impossible auxiliary flow: "
            + impossible.pushed() + " / " + impossible.required());

        Result loop = circulation(1, List.of(
            new BoundEdge(0, 0, 2, 2)
        ));
        System.out.println("Self-loop feasible: " + loop.feasible());
        System.out.println("Self-loop flow: "
            + Arrays.toString(loop.flows()));

        Result zeroLower = circulation(3, List.of(
            new BoundEdge(0, 1, 0, 7),
            new BoundEdge(1, 2, 0, 4)
        ));
        System.out.println("Zero-lower feasible: "
            + zeroLower.feasible());
        System.out.println("Zero-lower flow: "
            + Arrays.toString(zeroLower.flows()));

        System.out.println("Empty network feasible: "
            + circulation(0, List.of()).feasible());

        try {
            circulation(2, List.of(new BoundEdge(0, 1, 3, 2)));
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid bound rejected: "
                + ex.getMessage());
        }
    }
}
~~~

Compile/run using **JDK 17 or newer**:

~~~bash
javac LowerBoundCirculationDemo.java
java LowerBoundCirculationDemo
~~~

**Exact expected stdout for the arc order and Dinic traversal above:**

~~~text
Feasible circulation: true
Lower net in-out: [-1, 1, 0, 0]
Required auxiliary flow: 1
Actual auxiliary flow: 1
Recovered edge flows: [3, 2, 2, 1, 1, 0, 0]
Node net in-out: [0, 0, 0, 0]
Demand variant feasible: true
Demand variant edge flows: [3, 3, 3, 1, 1, 0, 0]
Demand variant net in-out: [1, -1, 0, 0]
Impossible circulation feasible: false
Impossible auxiliary flow: 0 / 2
Self-loop feasible: true
Self-loop flow: [2]
Zero-lower feasible: true
Zero-lower flow: [0, 0]
Empty network feasible: true
Invalid bound rejected: invalid lower/upper bound
~~~

### Reading the Code Against the Mathematical Transformation

**Storing each arc separately.** `BoundEdge` represents a directed arc with two bounds. `EdgeHandle` records the position of the **forward arc** in the residual network. This is especially important for parallel arcs sharing endpoints and self-loops.

**Residual network uses capacity U−L.** Forward arc has `remaining=U-L`, reverse arc starts at 0. After max flow finishes, `used=(U-L)-remaining`; from there recover `f=L+used`.

**Balance table b.** When scanning arc u→v with lower bound L, the code **subtracts L from b[u]** and **adds L to b[v]**. Thus b is exact `sumLowerIn-sumLowerOut`, with no sign inversion.

**External demand d.** The code sets `a=b-demand`. Vertices with positive a receive `SS→v`; negative a send `v→TT`. When d=0, a=b.

**Feasibility condition.** `pushed==required` is both necessary and sufficient; failure returns **no vector f**, never leaking partial flows.

**Exact integer arithmetic.** Capacity totals, lower bounds, and recovered flows use overflow-checked operators. If data requires integers wider than `long`, the program **never silently returns an overflowed answer**; switch to a wider numeric type or enforce suitable input bounds.

**Self-loops.** Original network may contain arc u→u. It both enters and leaves u, so it does not affect b. In the residual network, the forward and reverse arcs of a self-loop sit in **the same adjacency list**; `addEdge` adjusts `reverseIndex` so both arcs point accurately to each other. Missing this detail easily corrupts the residual graph in edge cases.

**Solution verification.** `netInMinusOut` uses neither SS/TT nor b; it recomputes inflow minus outflow on original arcs while verifying `L<=f<=U`. When d=0, the array must be all zeros; with demand, it must equal d.

## 10. Dinic on the Auxiliary Network: Correctness and Limitations

The auxiliary network has \(N+2\) vertices and at most \(E+N\) new forward arcs, in addition to reverse arcs in the residual representation. Each original arc is converted to nonnegative capacity U−L, so **any correct max-flow algorithm** (Dinic, Edmonds–Karp, Push–Relabel, etc.) can be used.

The sample code uses Dinic:

1. **BFS** builds `level[v]` over residual arcs with `remaining>0`.
2. **DFS** advances only to vertices with level larger by 1 to push flow in the level graph.
3. When no augmenting path remains in the level graph, rerun BFS.
4. Stop when TT is no longer reachable from SS in the residual network.

`maxFlow` is the amount sent from SS to TT. If equal to B, recover the circulation solution; if less than B, infeasible by the proof in Section 4.

### Why Are Reverse Edges Important?

An augmenting path in an early stage might use an arc whose pushed amount later needs to be **reduced** to open up another augmenting path. Reverse edges allow canceling part of pushed flow, ensuring the algorithm never gets “stuck” due to an early path choice.

For an original arc with a lower bound, the **right to reduce** on the offset part x corresponds to capacity **x**, not all of f. We must never use a reverse edge to reduce f **below L**. Solving over x in \([0,U-L]\) enforces this bound automatically.

### Complexity

Let \(V'=N+2\) and \(E'=E+O(N)\) be the number of **forward** arcs in the auxiliary network (excluding reverse residual arcs).

- Computing b and building the auxiliary network: **O(N+E)**.
- Dinic has general bound **O(V'^2 E')** on general-capacity networks.
- Recovering E values of f: **O(E)**.

Hence the standard worst-case bound for the pipeline is:

\[
\boxed{O((N+2)^2(E+N))}
\]

by general Dinic, with residual graph, level, current-edge, and result arrays using **O(N+E)** memory. Some network/capacity classes have tighter bounds, though O(E√V) should not be claimed universally without special assumptions.

**Dinic's recursive DFS** can reach depth O(N), so JVM stack size must be considered. Java can throw `StackOverflowError` on very long networks even though theoretical complexity holds; iterative Dinic or another suitable max-flow technique is safer at extreme scales.

**Arithmetic:** B and flow values can exceed 64-bit range if the network is huge or has many arcs near `Long.MAX_VALUE`; the code throws on overflow. Never use an unproven “INF” sentinel for capacity totals.

## 11. s–t Flow with Lower Bounds: Adding a Return Arc t→s

The s–t flow problem with lower bounds differs from pure circulation:

- Two special vertices s,t exist.
- All other vertices must conserve flow.
- Flow value is typically defined as:
  \[
  F=out_f(s)-in_f(s)=in_f(t)-out_f(t).
  \]
- Every original arc still satisfies \(L_e\le f_e\le U_e\).

To reduce to **feasible circulation**, add a **synthetic arc**:

\[
\boxed{t\to s,\quad [0,M]},
\]

where M is a **sufficiently large finite upper bound** on the nonnegative value F considered. When finding a circulation on the extended network, the flow along t→s **returns** exact F to balance s and t.

### Why Does This Work?

At s, before adding the synthetic edge, original flow has **out−in=F**. Edge t→s brings F into s, so after adding it:

\[
in_{\text{extended}}(s)=out_{\text{extended}}(s).
\]

At t, original flow has **in−out=F**. The synthetic edge takes F units out of t, so t also balances. All other vertices already conserve flow.

The converse also holds: from a circulation on the network with t→s, removing the synthetic edge yields an original s–t flow with value **F equal to the flow on t→s**, nonnegative since the synthetic arc's lower bound is 0.

**Limitation of this reduction:** it only finds s–t solutions with **F≥0**. If a model allows or cares about negative F (net reverse flow from t to s), handle it separately or reformulate.

### How to Choose M?

Never blindly set `Long.MAX_VALUE` and sum capacities without checking overflow. With nonnegative original bounds, every nonnegative s–t value satisfies:

\[
F\le \sum_{e:\,from(e)=s} U_e,
\]

since \(F=out(s)-in(s)\le out(s)\). Hence the sum of upper bounds leaving s is a valid M **provided it fits within numeric range**. Tighter upper bounds can be used when known.

### Maximizing F After Finding a Feasible Solution

Adding edge t→s and solving feasible circulation **only finds one valid s–t flow**, **not necessarily the maximum flow**.

A proper two-phase procedure:

1. Add synthetic arc t→s [0,M] and solve feasible circulation on the extended network.
2. If infeasible, no s–t flow satisfies the constraints with F≥0 under that model.
3. If feasible, save `F0=f(t,s)` from the synthetic arc. Remove the synthetic arc and **all SS/TT auxiliary arcs** before the optimization phase.
4. Keep current flow f on **original arcs**. Build the **residual network around f respecting lower bounds**:
   - Forward arc u→v has capacity **\(U_e-f_e\)**.
   - Reverse arc v→u has capacity **\(f_e-L_e\)**.
5. Run augmenting max flow from **s to t** on this residual network. If `\Delta` more is pushed, the maximum value is **\(F_0+\Delta\)**, and original arcs never leave \([L,U]\).

**Never leave the synthetic t→s arc or SS/TT arcs inside the residual network of the maximization phase**. If left in, augmenting paths could route through fake arcs, producing values that do not represent a valid s–t flow in the original network.

### Requiring F At Least A or Exactly A

- **At least A≥0:** set the synthetic t→s bounds to **[A,M]**, then solve feasible circulation.
- **Exactly A≥0:** set the synthetic t→s edge to **[A,A]**.
- Then verify as an ordinary lower-bounded circulation.

With external vertex supply/demand, combine signs and per-vertex balance carefully; never use t→s blindly if the definition of F/demand has changed.

## 12. General Cut Condition and Infeasibility Certificate

With supply/demand constraints under the convention:

\[
in_f(v)-out_f(v)=d(v),\quad \sum_vd(v)=0,
\]

take any vertex set X. All arcs **internal to X** cancel when summing equations over vertices in X. Thus:

\[
d(X):=\sum_{v\in X}d(v)
=
f(\delta^-(X))-f(\delta^+(X)).
\]

Because arcs entering X have lower/upper bounds and arcs leaving X do too, we get:

\[
\boxed{
L(\delta^-(X))-U(\delta^+(X))
\le d(X)
\le
U(\delta^-(X))-L(\delta^+(X)).
}
\]

This is a direct necessary condition from arc bounds. Across all X together with \(\sum d=0\) and valid bounds, this system of cut inequalities connects to the **feasible circulation existence theorem**; the reduction to max flow gives a finite test and an algorithm to construct a solution.

In the case d=0, the left inequality gives:

\[
L(\delta^-(X))\le U(\delta^+(X)),
\]

and the right inequality gives:

\[
L(\delta^+(X))\le U(\delta^-(X)).
\]

The conditions for X and for the complement of X mirror each other. Checking one arbitrary set X is insufficient to prove feasibility; however, **a single violated set** is already an infeasibility certificate.

### Relationship to the Auxiliary Min-Cut

If SS→TT max flow falls short of B, max-flow min-cut identifies the SS-side vertex set of a minimum cut. This cut proves the residual network lacks enough capacity to move compensating flow from imbalanced sources to imbalanced sinks. From it, one can derive a violated inequality on an original vertex set.

This is the **dual** perspective to constructing a solution: max flow produces a valid f; min-cut explains the capacity shortage when no f exists.

## 13. Minimum-Cost Circulation: Do Not Confuse with Feasible Circulation

Some problems add per-unit cost \(cost_e\) and ask for:

\[
\min\sum_e cost_e f_e
\]

under the same bounds and conservation equations. This is **minimum-cost circulation with lower bounds**, not merely a feasibility check.

We can still write \(f=L+x\), and:

\[
\sum_e cost_e f_e
=
\underbrace{\sum_e cost_e L_e}_{\text{mandatory baseline cost}}
+
\sum_e cost_e x_e.
\]

Subtracting lower bounds still holds for the constraints. Yet solving requires **min-cost flow/circulation** or an appropriate optimization algorithm instead of plain Dinic max flow.

Dinic can find a feasible solution very quickly on many networks, yet **does not guarantee minimum cost** when arcs have varying costs. If cost-reducing cycles exist in the residual graph, cost optimization must resolve them; this differs from **negative-cost cycles in shortest paths** without flow-bound constraints.

### Separating Three Questions

1. **Does a solution exist?** → feasible circulation with lower bounds, SS/TT, and max flow.
2. **What is the maximum s–t flow value?** → feasible s–t under lower bounds + augmenting residual network as in Section 11.
3. **What is the minimum total cost?** → min-cost flow/circulation algorithm, remembering the fixed \(\sum cost\cdot L\) cost term.

Never substitute the auxiliary network's `required` result for objective 2 or 3. `required=B` is only the total imbalance caused by lower bounds/demands, **not** the optimal value of the original network.

## 14. Edge Cases and Design Decisions

| Case | Handling |
|---|---|
| E=0, all d=0 | Empty/0 f is a feasible circulation |
| N=0, E=0 | Per demo: empty circulation is feasible |
| An arc with L=U | Residual capacity 0, f forced equal to L |
| All lower bounds 0, d=0 | f=0 is feasible, B=0 |
| Upper bound less than lower bound | Invalid input; throw error |
| Negative lower bound | Outside the lesson's \(0\le L\le U\) contract; extend model if needed |
| Parallel arcs | Each arc keeps its own bounds/flow, never merged silently |
| Self-loop u→u | Does not affect balance b; f must still stay in \([L,U]\) |
| Disconnected network | Still processed whole; each component must satisfy its own balances |
| Isolated vertex, d=0 | Needs no flow, causes no infeasibility |
| Isolated vertex, d≠0 | Usually infeasible with no incident arcs to meet demand |
| \(\sum d\ne0\) | Contradictory network constraints; reject |
| b=0 everywhere | Choosing x=0, f=L is already feasible |
| MaxFlow SS→TT less than B | No feasible circulation; do not recover f as a solution |
| Multiple solutions | Return any solution satisfying bounds and balance |
| Cost-weighted arcs | Does not affect feasibility, though a different algorithm is needed to optimize cost |
| Total capacity exceeds `long` | Report overflow or use wider arithmetic; never silently overflow |

### Parallel Edges and Self-Loops

**Parallel arcs** may share `from`/`to` yet have different bounds, so they must be treated as distinct flow variables. Arbitrarily merging them into one arc with summed bounds makes it impossible to recover per-original-arc `f` if required without solving an extra step.

**Self-loop u→u** contributes equally to inflow and outflow at u. It **does not transfer imbalance between vertices**, yet can have positive lower bounds like \([2,2]\) without making the network infeasible. This differs from MST, where self-loops are never tree edges.

### Be Careful with “INF”

When reducing s–t flow to circulation, many guides add edge t→s with upper bound **INF**. In an integer program, INF is a chosen **finite** value. If chosen too small, it excludes valid solutions; if chosen too large and sums exceed numeric range, it causes overflow. Better to derive a **mathematical upper bound** for F in the given problem and represent it safely.

## 15. Common Mistakes

1. **Confusing circulation with s–t flow**, letting two vertices have inflow≠outflow even though circulation requires balance everywhere.
2. **Not subtracting lower bounds** before running max flow, then recovering f wrong or getting negative capacities.
3. **Computing `b` as `outLower−inLower`** yet still using `SS→v` for `b>0` meant for the opposite sign convention.
4. **Adding L twice** when recovering f, or forgetting to add L and printing only x.
5. **Not storing handles per original arc**, merging parallel arcs or reading the wrong reverse arc.
6. **Comparing max flow against arc count, total upper bound, or 0**, instead of \(\sum_{b>0}b\) or \(\sum_{a>0}a\).
7. **Dropping isolated vertices from balance arrays**, forgetting d values at those vertices.
8. **Equating b=0 with an edgeless network**, whereas b=0 only means the L part already balances.
9. **Swapping SS and TT directions** without flipping the b/d sign convention, solving a different problem.
10. **Forgetting to check `sum(d)=0`**, when no arc can create or destroy total net flow across the whole network.
11. **Thinking positive maxflow suffices**, when **full** saturation of B is required.
12. **Outputting `f=L+x` when `maxflow<B`**, even though x failed to compensate all imbalances.
13. **Omitting reverse edges in max flow**, preventing early path decisions from being undone and causing wrong answers.
14. **Getting reverse arc indices wrong on self-loops**, when forward and reverse sit in the same adjacency list.
15. **Disallowing L=U**, when that simply represents a fixed mandatory flow.
16. **Thinking an arc with capacity U−L=0 must be dropped from the original solution**, when it can still carry f=L>0.
17. **Silently merging parallel arcs** without preserving recovery of the initial f variables.
18. **Not checking arithmetic overflow** in b, d, B, or `f=L+used`.
19. **Forgetting to remove synthetic t→s** before the s–t flow maximization phase, leading to invalid augmentations.
20. **Thinking pushing B already gives max s–t flow**, confusing a feasible solution with an optimal one.
21. **Not checking `F≥0`** when using t→s with bounds [0,M]; negative s–t flow values lie outside that model.
22. **Confusing positive demand d with supply** when the code defines positive d as **in−out**.
23. **Hardcoding INF in a capacity matrix** without proving an upper bound.
24. **Applying Dijkstra's non-negative-edge rule** to flow-bound problems, when bounds are capacities, not costs.
25. **Forgetting balance conditions in disconnected components**, wrongly assuming “a path in one component” suffices for the entire network.
26. **Not verifying the solution by inflow–outflow sums on original arcs**, trusting only the auxiliary max-flow return value.

## 16. Standard Solving Procedure for New Problems

1. **Read the problem definition carefully.** Is it circulation with all vertices balanced, or s–t flow allowing imbalance at terminals? Are there external demands d?
2. **Fix the sign of d.** If using \(in-out=d\), d>0 means net receiver, d<0 means net sender. Note explicitly if a problem uses the opposite convention.
3. **Validate every directed arc.** Check vertex IDs, \(0\le L\le U\), self-loops, and parallel arcs.
4. **Compute b.** For each arc u→v with lower bound L: `b[u]-=L`, `b[v]+=L`.
5. **Reduce capacities.** Create an auxiliary arc in the same direction u→v with capacity U−L, keeping a handle to the forward arc to recover f.
6. **Compute `a=b−d`** (if d=0 then a=b). Check \(\sum d=0\).
7. **Add SS and TT.** For a>0 add SS→v capacity a; for a<0 add v→TT capacity −a. Total required saturation is \(B=\sum_{a>0}a\).
8. **Run max flow.** Use an algorithm fitting the scale: Dinic, Edmonds–Karp, Push–Relabel, etc.
9. **Check `MaxFlow=B`.** If less than B, conclude **infeasible**; a min-cut can serve as an infeasibility certificate.
10. **If feasible, recover every original arc** via `f=L+initialResidual-remainingForward`.
11. **Verify bounds and balances** on the original graph: `L<=f<=U`, `in−out=d` at every vertex.
12. **If an optimization objective is also present**, move to the appropriate phase (max s–t, min-cost) without confusing feasibility with optimality.
13. **Assess complexity and arithmetic.** Watch auxiliary node/arc counts, residual memory, Dinic recursion depth, and overflow.
14. **Test on small networks** with B=0, disconnected graphs, mandatory arcs with no return path, self-loops, parallel edges, and signed demands.

### Independent Oracle for Very Small Networks

For tiny V and E, **enumerate every integral flow vector** \(f_e\in[L_e,U_e]\), then check:

\[
in_f(v)-out_f(v)=d(v)
\]

for all v. If at least one valid configuration exists, the oracle returns feasible. Compare this boolean against the SS→TT max-flow reduction across many small random graphs.

Brute force costs the product of interval widths \((U-L+1)\), making it suitable only for testing, not large inputs. However, it is **independent of the SS/TT construction**, making it very useful for catching sign flips or flow-recovery bugs.

When feasible, also check every returned `f_e` to ensure it lies in bounds and satisfies all equations. When infeasible, a cut inequality on small networks can explain why.

## 17. Self-Check Exercises

**Exercise 1 — One mandatory arc.** Network 0→1 bounds [2,2], no other arcs. Does a circulation exist?

*Answer:* **No**. f is forced to 2, leaving vertices 0 and 1 unbalanced. Auxiliary network requires B=2 yet has no return path from 1 to 0.

**Exercise 2 — Adding a return arc.** Keep 0→1 [2,2], add 1→0 [0,3]. Give a feasible circulation.

*Answer:* **f(0,1)=2, f(1,0)=2**, all bounds valid and both vertices balanced.

**Exercise 3 — Definition of b.** For an arc u→v with lower bound L=5, how does it contribute to b[u] and b[v]?

*Answer:* **b[u] decreases by 5**, **b[v] increases by 5**, since \(b=inLower-outLower\).

**Exercise 4 — Positive b.** If b[v]=+3, what arc should be added?

*Answer:* **SS→v capacity 3**. Compensating flow x must have `out−in=+3` at v.

**Exercise 5 — Negative b.** If b[v]=−2, what is the auxiliary arc?

*Answer:* **v→TT capacity 2**. Offset flow x needs net inflow 2 into v.

**Exercise 6 — Feasibility.** If total capacity leaving SS is B=7 yet SS→TT max flow reaches only 6, can a circulation be recovered?

*Answer:* **No**. At least one adjusting arc is unsaturated; the circulation problem is infeasible.

**Exercise 7 — Recovering f from x.** Original arc [L=3,U=9] gets offset flow x=4. What is original flow f?

*Answer:* **7**, because f=L+x=3+4; stays within [3,9].

**Exercise 8 — Residual capacity.** Original arc [L=3,U=9] enters the auxiliary network with what capacity?

*Answer:* **6**, equal to U−L, not 9.

**Exercise 9 — Four-vertex example.** With b=[−1,+1,0,0], what is B, and what compensating path can be used?

*Answer:* **B=1**, one compensating path is **SS→1→2→0→TT**.

**Exercise 10 — External demand.** Under the convention positive d means `in−out`, with b[v]=+3 and d[v]=+1, what is `a[v]=b−d` and what arc is added?

*Answer:* **a=+2**, add **SS→v capacity 2**.

**Exercise 11 — Sum of d.** If \(\sum_v d(v)\ne0\), can the network have a solution satisfying `in−out=d` at every v?

*Answer:* **No**, because total inflow and total outflow across all arcs cancel out globally.

**Exercise 12 — B=0.** If b[v]=0 at every vertex in a d=0 circulation, must any flow be sent from SS to TT?

*Answer:* **No**. Choosing `f=L` is already a solution, auxiliary max flow equals 0=B.

**Exercise 13 — Self-loop.** Is a one-vertex network with arc 0→0 [2,2] feasible?

*Answer:* **Yes**. The self-loop both enters and leaves the same vertex, so f=2 balances.

**Exercise 14 — s–t flow.** To test existence of a nonnegative lower-bounded s–t flow, why add synthetic arc t→s?

*Answer:* Arc t→s returns net flow F, turning s and t into balanced vertices inside an extended circulation. Flow on the synthetic arc equals F.

**Exercise 15 — Maximization.** After finding a circulation on the network with t→s, can we take flow on t→s and call it maximum?

*Answer:* **No**. That is only **one feasible value**. To maximize, remove synthetic arcs, build the residual network on original arcs with forward U−f and reverse f−L, and augment from s to t.

**Exercise 16 — Cut inequality.** With X={1} in a network having only 0→1 [2,2], why is it infeasible?

*Answer:* At least 2 must enter X yet no arc leaves X, i.e., \(L(\delta^-(X))=2>U(\delta^+(X))=0\).

**Exercise 17 — Parallel arcs.** Why shouldn't flow be recovered via a `flow[u][v]` table if input has multiple u→v arcs?

*Answer:* Each arc has its own bounds and is a distinct flow variable; you must keep a handle to **each forward arc** in the residual graph.

**Exercise 18 — Cost.** Does the SS→TT Dinic algorithm find a minimum-cost circulation?

*Answer:* **Not guaranteed**. It checks only feasibility. To optimize cost, a min-cost flow/circulation method with a cost objective is needed.

**Exercise 19 — Solution with demand.** With d=[+1,−1,0,0] and the example's arcs, is `[3,3,3,1,1,0,0]` valid?

*Answer:* **Yes**. Vertex 0 has `in−out=+1`, vertex 1 has `in−out=−1`, the other two balance; all flows are within bounds.

**Exercise 20 — Conservation and bounds.** Can a solution be certified valid solely by seeing every f lies in [L,U]?

*Answer:* **No**. You must also check `in−out=d` at every vertex. Valid bounds do not automatically guarantee circulation.

**Summary:** To solve **circulation with lower bounds**, set **\(f=L+x\)**, reduce each arc's capacity to **U−L**, compute **\(b=inLower−outLower\)** and, with external demands, **\(a=b−d\)** under \(in−out=d\). For a>0 add **SS→v**, for a<0 add **v→TT**; run SS→TT max flow. The problem is feasible **if and only if** max flow reaches **\(B=\sum_{a>0}a\)**. On success, recover **\(f=L+x\)** and verify all bounds/conservation; on failure, never output partial flows as a solution. To solve **lower-bounded s–t flow**, add return arc **t→s** to test feasibility and then run residual augmentation respecting bounds to maximize; to optimize cost, a separate min-cost algorithm is needed.
