# Recovering a Minimum Cut from the Residual Network After Maximum Flow

> **Topic:** Computer Science Algorithms → **Network Flow**.  
> **Core Problem:** After finding a **maximum flow** from source s to sink t, use the **residual network** to recover an **s–t cut of minimum capacity** (*minimum s–t cut*): identify both vertex sides, the original edges crossing the cut, total capacity, and prove why the result is correct.  
> **Demo Language:** Java 17+, with `javac/java` commands, stdout, edge cases, and independent verification.

## 1. What Is the Final Output to Extract?

The input is a directed flow network `G=(V,E)`. Each original edge e=(u,v) has **capacity** `c(e)≥0`. Given distinct source s and sink t. Suppose a max-flow algorithm (Ford–Fulkerson, Edmonds–Karp, or Dinic) has finished running and provides the **final residual network**.

The output of the min-cut recovery problem consists of:

1. **Set S:** all vertices **still reachable from s in the final residual network** using arcs with **residual capacity >0**.
2. **Set T:** `V \ S`. Because the flow is maximum, t is **unreachable** from s in the residual network, so `s∈S`, `t∈T`.
3. **Original cut edges:** all **original directed edges** `(u→v)` satisfying `u∈S` and `v∈T`.
4. **Cut capacity:**

   `c(S,T)=Σ_(original e: u∈S, v∈T) c(e)`.

5. **Optimality certificate:** if the flow is maximum, `c(S,T)=|f|`, where `|f|` is the maximum flow value.

Key point: **do not** arbitrarily pick residual-0 edges and call them the cut. First **partition vertices by reachability in the residual network**, and only then collect **original edges going from S to T**.

### 1.1. Quick Example

Suppose after max-flow, s can reach vertices 0 and 2 in the residual network, yet cannot reach 1,3,4,5:

`S={0,2}`, `T={1,3,4,5}`.

If the original edges going from S to T are `0→1 (8)`, `0→1 (2)`, and `2→4 (9)`, then:

`c(S,T)=8+2+9=19`.

Edge `0→1` appears **twice** with two distinct IDs; both must be counted. If max flow is also 19, that certifies a minimum cut.

## 2. Distinguishing Flow, Capacity, and Residual Capacity

For an **original directed edge** `(u,v)`, denote:

- `c(u,v)`: maximum allowed throughput, **nonnegative**.
- `f(u,v)`: flow on the original edge, satisfying `0≤f(u,v)≤c(u,v)`.
- `r_forward(u,v)=c(u,v)−f(u,v)`: **forward residual capacity** on that edge.
- `r_backward(v,u)=f(u,v)`: **reverse residual capacity** allowing cancellation of earlier flow.

A normal original edge creates **two arcs in the residual network**:

```text
Original edge u --c--> v

Forward residual arc:  u --(c-f)--> v
Reverse residual arc:  v --(f)----> u
```

Only residual arcs with **residual capacity >0** may be traversed when searching for augmenting paths and when recovering S.

**Important:** a reverse residual arc is **not** an extra original edge with fresh capacity. It is the operation of reversing part of the flow already sent along the corresponding edge.

### 2.1. Why Are Reverse Arcs Needed?

An earlier augmenting path might have used edge `u→v`. Later, we discover that taking a different route requires decreasing f on that edge. Residual arc `v→u` of capacity f allows sending flow “backward” to **cancel** the old flow and switch to the new path.

Omitting reverse arcs causes augmenting-path algorithms to potentially **stop erroneously** while room for improvement still exists.

### 2.2. Two Opposing Original Edges Are Distinct Objects

If the input contains **two original edges** `u→v` and `v→u`, each original edge gets **its own residual arc pair**. Do not conflate the reverse residual arc of the first edge with the original forward residual arc of the second edge.

In an adjacency-list representation, create **two Edge objects** for each original edge and store `reverseIndex` pointing directly to its paired opposite arc.

### 2.3. Parallel Edges

If there are two original edges `u→v` with capacities 8 and 2, you can either:

- Keep **two IDs and two residual pairs**, to print every cut edge accurately.
- Or merge capacity into 10 **only when the problem does not require per-ID output** and the model allows aggregation.

In this demo program, we **preserve original edge IDs**, because this lesson requires **accurately recovering the list of cut edges**.

## 3. Feasible Flow and Flow Value

A feasible flow satisfies three kinds of constraints:

1. **Capacity bounds:** `0≤f(e)≤c(e)` for every original edge e.
2. **Flow conservation:** for every vertex `v∉{s,t}`, total inflow to v equals total outflow from v.
3. **Value:** `|f|` equals total flow leaving s minus total flow entering s, and equivalently total flow entering t minus total flow leaving t.

In examples with no edges returning to s or leaving t, we often compute `|f|` simply as total f on original edges leaving s.

### 3.1. Cut Value

An **s–t cut** is a partition `(S,T)` such that:

`S∪T=V`, `S∩T=∅`, `s∈S`, `t∈T`.

The capacity of a **directed** cut is:

`c(S,T)=Σ_(u∈S,v∈T) c(u,v)`.

**Sum only original edges going from S to T.** Original edges going from T back to S are **not** added into cut capacity. Edges with both endpoints on the same side are not added either. Self-loops cross no partition.

With parallel edges, sum all their capacities; with capacity-0 edges, add 0 (they may structurally appear in the crossing edge list).

### 3.2. Upper Bound from Every Cut

By flow conservation, for every cut `(S,T)`:

`|f| = f(S,T) − f(T,S)`,

where `f(S,T)` is the sum of flows on original edges from S to T, and `f(T,S)` is the sum of original flows in the opposite direction.

Since `f(S,T)≤c(S,T)` and `f(T,S)≥0`, it follows that:

`|f| ≤ c(S,T)`.

Thus **every cut** provides an **upper bound** on the value of any feasible flow. Finding a cut whose capacity **equals** the flow value simultaneously proves both maximum flow and minimum cut.

## 4. Algorithm to Recover a Cut from the Residual Network

Assume max-flow has already run correctly for s,t and the final residual graph is intact.

### 4.1. Pseudocode

```text
recoverMinCut(residualGraph, originalEdges, s, t):
    visited[v] = false for every vertex v
    queue = FIFO queue
    visited[s] = true
    enqueue(s)

    while queue not empty:
        u = dequeue()
        for each RESIDUAL ARC u->v with residual > 0:
            if !visited[v]:
                visited[v] = true
                enqueue(v)

    S = {v | visited[v] == true}
    T = {v | visited[v] == false}

    if visited[t]:
        report: max-flow completion cannot be certified yet

    cutEdges = []
    capacity = 0
    for each ORIGINAL EDGE e=(u,v,c):
        if visited[u] && !visited[v]:
            cutEdges.add(e)
            capacity += c   // safe addition, avoiding overflow

    return S, T, cutEdges, capacity
```

### 4.2. Why Mark `visited` Upon Enqueueing?

If multiple residual arcs lead to the same v, marking upon enqueueing ensures v enters the queue **at most once**, avoiding duplicate enqueues that slow execution or waste memory.

The algorithm only checks **reachability**, not optimizing edge count or weight on the residual network. Either BFS or DFS is valid as long as it traverses only `residual>0` arcs.

### 4.3. Distinguishing the Two Passes

- **Pass 1:** traverse **residual arcs** with residual>0 to find `S`.
- **Pass 2:** scan **original edges** and check `inS[u] && !inS[v]` to identify cut edges and sum **original capacities**.

Do not replace Pass 2 with “print all residual arcs currently having residual 0.” Many saturated edges lie **inside S or inside T** and do not belong to the recovered cut.

### 4.4. Complexity of the Recovery Step Alone

Given V vertices and E original edges; the residual network has up to about `2E` arcs when representing each original edge by a forward/reverse pair:

- BFS/DFS: `O(V+E)`.
- Scanning original edges to extract cut edges: `O(E)`.
- Total time after max-flow finishes: **`O(V+E)`**.
- Auxiliary memory: `O(V)` for `visited` and queue; storing the cut-edge list can take up to `O(E)`.

This is the **min-cut recovery cost**, not the cost of running max-flow. For example, general Dinic has an earlier worst-case bound of `O(V²E)`.

## 5. Proof That the Recovered Cut Is Minimum

Let `S` be the set of vertices **reachable from s** in the final residual network; `T=V\S`.

### 5.1. Source and Sink Lie on Opposite Sides

Clearly `s∈S` via a path of length 0 from s to s.

When flow is maximum, **no augmenting path** remains from s to t in the residual network (Ford–Fulkerson augmenting-path theorem). Hence `t∉S` and `t∈T`. `(S,T)` is indeed an s–t cut.

If residual BFS **still reaches t**, we cannot certify max-flow; either an augmenting path remains or residual data was updated improperly.

### 5.2. Every Original Edge Going S→T Is Saturated

Consider an original edge e=(u→v) with `u∈S`, `v∈T`.

If `c(e)-f(e)>0`, there is a **forward residual arc** from u to v with residual>0. Since u is reachable from s, v is also reachable from s, contradicting v∈T.

Therefore:

`c(e)−f(e)=0` ⇒ **`f(e)=c(e)`**.

That is, every original edge crossing the cut **from S to T is saturated**. This holds even when c(e)=0, because f(e)=0.

### 5.3. No Positive Flow on Original Edges Going T→S

Consider an original edge e=(u→v) with `u∈T`, `v∈S`.

If `f(e)>0`, the residual network contains **reverse** arc `v→u` with residual capacity f(e)>0. Since v∈S, u would also be reachable from s; contradicting u∈T.

Therefore:

`f(e)=0`

for every original edge going from T back to S.

### 5.4. Deducing the Max-Flow Min-Cut Equality

From flow conservation:

`|f| = f(S,T)−f(T,S)`.

Since every S→T edge is saturated, `f(S,T)=c(S,T)`; since every T→S edge has f=0:

`|f| = c(S,T)−0 = c(S,T)`.

On the other hand, every feasible flow ≤ capacity of **every** cut. Thus flow f attains a cut's upper bound and this cut attains the lower bound across all cuts:

**`maxFlow(s,t) = minCutCapacity(s,t)`**.

Conclusion: the cut `(S,T)` obtained from **reachability in the residual network** is specifically a **min-cut**, not just an arbitrary cut.

### 5.5. Easy-to-Verify Certificate

To verify a result independently, simply check:

- f is valid: within capacities and conserved at intermediate vertices.
- S contains s, excludes t.
- Every original S→T edge is saturated.
- Every original T→S edge has flow 0.
- Sum of S→T capacities equals the value of f.

These conditions form an **optimality certificate** without trusting the internal behavior of the algorithm that produced f.

## 6. Example with Parallel Edges, Self-Loops, and Opposing Edges

Consider a **directed** 6-vertex network, `s=0`, `t=5`. Each edge is an input row with an ID.

| ID | Original edge | Capacity | Role |
|---:|---|---:|---|
| 0 | 0→1 | 8 | Parallel edge #1 |
| 1 | 0→1 | 2 | Parallel edge #2 |
| 2 | 0→2 | 10 | Route to branch 2 |
| 3 | 1→2 | 2 | Edge oriented **T→S** in final min-cut |
| 4 | 1→3 | 4 | Middle branch |
| 5 | 1→4 | 8 | Middle branch |
| 6 | 2→4 | 9 | Edge crossing cut |
| 7 | 4→3 | 6 | Cross-branch |
| 8 | 3→5 | 10 | Entering sink |
| 9 | 4→5 | 10 | Entering sink |
| 10 | 2→2 | 7 | Self-loop, does not help s–t flow |
| 11 | 3→4 | 0 | Zero-capacity original edge |

A valid max-flow of value **19**, for instance flows on original edges ID 0..9 respectively:

`[8,2,9,0,4,6,9,5,9,10]`.

Conservation check:

- At vertex 1: in 8+2=10; out 0+4+6=10.
- At vertex 2: in 9+0=9; out 9.
- At vertex 3: in 4+5=9; out 9.
- At vertex 4: in 6+9=15; out 5+10=15.
- Sink 5 receives 9+10=19.

Edge 0→2 still has forward residual `10−9=1`, so s still reaches vertex 2. Yet edges `0→1` (both IDs 0 and 1) and `2→4` are all saturated, so nothing can escape `{0,2}` to the remaining vertices via positive residual arcs.

### 6.1. Partition After Residual BFS

`S={0,2}`.

`T={1,3,4,5}`.

Original **S→T** edges:

```text
ID 0: 0→1, capacity 8,  flow 8, forward residual 0
ID 1: 0→1, capacity 2,  flow 2, forward residual 0
ID 6: 2→4, capacity 9,  flow 9, forward residual 0
```

Cut capacity:

`8+2+9 = 19`.

Original edge **1→2** has capacity 2 and runs in direction **T→S**; it is **not** counted in c(S,T). In the illustrated max-flow, f(1→2)=0, matching the certificate condition. Self-loop 2→2 lies completely inside S; capacity-0 edge 3→4 lies inside T; neither contributes cut capacity.

### 6.2. Comparing with the Max-Flow Value

The max-flow solver gives `|f|=19`. The recovered cut has capacity 19:

`|f| = c(S,T) = 19`.

Since no flow exceeds the capacity of any cut, this is a min-cut and 19 is max-flow. Exhaustive enumeration of s–t partitions confirms this example has **a unique min-cut**, with source side `{0,2}`.

## 7. Java 17 — Dinic + Recovering S/T and Original Cut-Edge List

This is a **standalone** program. It:

- Uses Dinic to find max-flow in a directed network.
- Preserves every **original edge and ID**, including parallel edges.
- Defines two residual arcs with dedicated `reverseIndex` for each original edge.
- For self-loops, **keeps them in the original input list yet omits adding arcs to the residual network**, because self-loops never contribute to s–t flow/cut.
- After max-flow, runs BFS over `residual>0` arcs to obtain S.
- Scans S→T original edges to sum **original capacities**, verifies all are saturated, and checks that total flow on T→S original edges is 0.
- Never conflates reverse residual arcs with opposing original edges.

Save as **ResidualMinCutDinicDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ResidualMinCutDinicDemo {
    static final class Arc {
        final int to;
        final int reverseIndex;
        long residual;

        Arc(int to, int reverseIndex, long residual) {
            this.to = to;
            this.reverseIndex = reverseIndex;
            this.residual = residual;
        }
    }

    record Original(int id, int from, int to,
                    long capacity, Arc forward) {}

    record Cut(List<Integer> sourceSide, List<Integer> sinkSide,
               List<Original> crossing, long capacity,
               long reverseCrossingFlow, boolean[] inS) {}

    static final class Network {
        final int n;
        final List<List<Arc>> graph;
        final List<Original> originals;

        Network(int n) {
            if (n < 1) {
                throw new IllegalArgumentException("Need at least one vertex");
            }
            this.n = n;
            graph = new ArrayList<>();
            originals = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                graph.add(new ArrayList<>());
            }
        }

        void add(int from, int to, long capacity) {
            if (from < 0 || from >= n || to < 0 || to >= n
                    || capacity < 0) {
                throw new IllegalArgumentException("Invalid edge");
            }

            int id = originals.size();
            if (from == to) {
                // Self-loops cannot help s-t flow or cross any cut.
                originals.add(new Original(id, from, to, capacity, null));
                return;
            }

            // Two independent rev indices, even when parallel edges exist.
            Arc forward = new Arc(to, graph.get(to).size(), capacity);
            Arc backward = new Arc(from, graph.get(from).size(), 0L);
            graph.get(from).add(forward);
            graph.get(to).add(backward);
            originals.add(new Original(id, from, to, capacity, forward));
        }

        int[] buildLevels(int source) {
            int[] level = new int[n];
            Arrays.fill(level, -1);
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            level[source] = 0;
            queue.addLast(source);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Arc edge : graph.get(u)) {
                    if (edge.residual > 0 && level[edge.to] == -1) {
                        level[edge.to] = level[u] + 1;
                        queue.addLast(edge.to);
                    }
                }
            }
            return level;
        }

        long send(int u, int sink, long allowed,
                  int[] level, int[] next) {
            if (u == sink) {
                return allowed;
            }
            List<Arc> outgoing = graph.get(u);

            while (next[u] < outgoing.size()) {
                Arc edge = outgoing.get(next[u]);
                if (edge.residual > 0
                        && level[edge.to] == level[u] + 1) {
                    long pushed = send(edge.to, sink,
                            Math.min(allowed, edge.residual), level, next);
                    if (pushed > 0) {
                        edge.residual -= pushed;
                        Arc reverse = graph.get(edge.to)
                                .get(edge.reverseIndex);
                        reverse.residual = Math.addExact(
                                reverse.residual, pushed);
                        return pushed;
                    }
                }
                next[u]++;
            }
            return 0L;
        }

        long maxFlow(int source, int sink) {
            if (source < 0 || source >= n || sink < 0 || sink >= n
                    || source == sink) {
                throw new IllegalArgumentException(
                        "Need two distinct valid terminals");
            }

            long result = 0L;
            while (true) {
                int[] level = buildLevels(source);
                if (level[sink] == -1) {
                    break;
                }

                int[] next = new int[n];
                while (true) {
                    long pushed = send(source, sink, Long.MAX_VALUE,
                            level, next);
                    if (pushed == 0L) {
                        break;
                    }
                    result = Math.addExact(result, pushed);
                }
            }
            return result;
        }

        boolean[] residualReachable(int source) {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[source] = true;
            queue.addLast(source);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Arc edge : graph.get(u)) {
                    if (edge.residual > 0 && !seen[edge.to]) {
                        seen[edge.to] = true;
                        queue.addLast(edge.to);
                    }
                }
            }
            return seen;
        }

        Cut recoverCut(int source, int sink) {
            boolean[] inS = residualReachable(source);
            if (inS[sink]) {
                throw new IllegalStateException(
                        "Sink still reachable: max-flow not certified");
            }

            List<Integer> sourceSide = new ArrayList<>();
            List<Integer> sinkSide = new ArrayList<>();
            for (int v = 0; v < n; v++) {
                if (inS[v]) {
                    sourceSide.add(v);
                } else {
                    sinkSide.add(v);
                }
            }

            List<Original> crossing = new ArrayList<>();
            long cutCapacity = 0L;
            long reverseFlow = 0L;

            for (Original edge : originals) {
                if (edge.from() == edge.to()) {
                    continue; // Does not cross any partition.
                }

                long flow = Math.subtractExact(
                        edge.capacity(), edge.forward().residual);

                if (inS[edge.from()] && !inS[edge.to()]) {
                    crossing.add(edge);
                    cutCapacity = Math.addExact(
                            cutCapacity, edge.capacity());

                    if (edge.forward().residual != 0L) {
                        throw new IllegalStateException(
                                "A cut edge has positive forward residual");
                    }
                } else if (!inS[edge.from()] && inS[edge.to()]) {
                    reverseFlow = Math.addExact(reverseFlow, flow);
                }
            }

            if (reverseFlow != 0L) {
                throw new IllegalStateException(
                        "Positive original flow from T to S");
            }

            return new Cut(List.copyOf(sourceSide), List.copyOf(sinkSide),
                    List.copyOf(crossing), cutCapacity, reverseFlow, inS);
        }
    }

    static void sample(Network net) {
        net.add(0, 1, 8);   // ID 0
        net.add(0, 1, 2);   // ID 1, parallel edge
        net.add(0, 2, 10);  // ID 2
        net.add(1, 2, 2);   // ID 3, T->S direction in final cut
        net.add(1, 3, 4);   // ID 4
        net.add(1, 4, 8);   // ID 5
        net.add(2, 4, 9);   // ID 6
        net.add(4, 3, 6);   // ID 7
        net.add(3, 5, 10);  // ID 8
        net.add(4, 5, 10);  // ID 9
        net.add(2, 2, 7);   // ID 10, self-loop
        net.add(3, 4, 0);   // ID 11, capacity zero
    }

    public static void main(String[] args) {
        Network net = new Network(6);
        sample(net);

        long value = net.maxFlow(0, 5);
        Cut cut = net.recoverCut(0, 5);

        System.out.println("Max flow: " + value);
        System.out.println("S (reachable): " + cut.sourceSide());
        System.out.println("T (unreachable): " + cut.sinkSide());

        for (Original edge : cut.crossing()) {
            long edgeFlow = edge.capacity()
                    - edge.forward().residual;
            System.out.println("Cut edge #" + edge.id()
                    + " " + edge.from() + "->" + edge.to()
                    + " cap=" + edge.capacity()
                    + " flow=" + edgeFlow
                    + " residual=" + edge.forward().residual);
        }

        System.out.println("Cut capacity: " + cut.capacity());
        System.out.println("Reverse-crossing flow: "
                + cut.reverseCrossingFlow());
        System.out.println("Sink reachable after max flow: "
                + cut.inS()[5]);

        Network unreachable = new Network(4);
        unreachable.add(0, 1, 5);
        unreachable.add(1, 2, 0);
        unreachable.add(2, 3, 7);
        long noFlow = unreachable.maxFlow(0, 3);
        Cut noPathCut = unreachable.recoverCut(0, 3);
        System.out.println("No-path flow: " + noFlow);
        System.out.println("No-path S: " + noPathCut.sourceSide());
        System.out.println("No-path cut capacity: "
                + noPathCut.capacity());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ResidualMinCutDinicDemo.java
java ResidualMinCutDinicDemo
```

Stdout:

```text
Max flow: 19
S (reachable): [0, 2]
T (unreachable): [1, 3, 4, 5]
Cut edge #0 0->1 cap=8 flow=8 residual=0
Cut edge #1 0->1 cap=2 flow=2 residual=0
Cut edge #6 2->4 cap=9 flow=9 residual=0
Cut capacity: 19
Reverse-crossing flow: 0
Sink reachable after max flow: false
No-path flow: 0
No-path S: [0, 1]
No-path cut capacity: 0
```

### 7.1. The `reverseIndex` Structure Must Be Exact

Suppose forward arc f is added to `adjacency[u]` and reverse arc b to `adjacency[v]`. Arc f must store b's index **inside `adjacency[v]`**; arc b must store f's index **inside `adjacency[u]`**.

When augmenting by `pushed`, update:

```text
f.residual -= pushed
b.residual += pushed
```

If there are parallel edges or two opposing original edges, **never** locate the opposite arc solely by `(to,from)` since multiple arcs can share endpoints. Use the paired indices/references recorded when adding the edge.

### 7.2. Why Are Self-Loops Handled Separately?

A loop `(u,u)` cannot transmit s→t flow and also **cannot cross a cut** since u cannot belong to both S and T. Omitting it from the residual network does not change the max-flow/min-cut value. The program still keeps an original record to preserve input IDs.

If you actually want to store self-loops in the residual graph, compute reverse indices **within the same `adjacency[u]`** carefully; standard insertion code easily miscomputes `reverseIndex` when `from==to`.

### 7.3. Why Is Cut Capacity Summed from the Original Edge List?

After max-flow, S→T residual arcs have residual 0. Summing them would yield 0 rather than the **min-cut capacity**.

We must sum the **original capacity** of each S→T edge. The residual network determines the **partition**, not the cut weights.

### 7.4. Must `maxFlow` Be Called First?

**Yes.** `recoverCut` provides a valid min-cut certificate only after flow is maximum. The code verifies t is unreachable; however, to trust the mathematical result, the residual network must still have been maintained properly from a **valid flow** with every update obeying residual rules.

### 7.5. Dinic Complexity

For general flow networks, Dinic has a worst-case bound of **`O(V²E)`**; residual/adjacency memory is **`O(V+E)`**. Recursive `send` can overflow the Java stack on very long paths; when V is huge, consider iterative DFS with an explicit stack.

The **`recoverCut` step alone** takes only `O(V+E)` time after max-flow finishes.

## 8. Reverse Residual Arcs Can Decide Whether Max-Flow Is Found Correctly

A basic bug is augmenting only along forward arcs, disallowing backward traversal on edges already carrying flow. Consider a small 6-vertex network:

```text
s=0, t=5

0→1:1
0→2:1
1→3:1
1→4:1
2→3:1
3→5:1
4→5:1
```

If the first augmenting path is:

`0→1→3→5`, pushing 1 unit.

Then the natural forward path `0→2→3→5` is blocked because `3→5` is full. Without reverse residual arcs, a buggy algorithm might conclude max flow is only 1.

Yet the residual network contains **reverse arc `3→1` of capacity 1** from flow on `1→3`. Hence a second augmenting path exists:

`0→2→3→1→4→5`.

Step `3→1` **cancels** the old flow on edge `1→3`; ultimately the flow is arranged as:

```text
0→1→4→5 : 1
0→2→3→5 : 1
```

Max-flow becomes **2**. Afterward, s has no outgoing residual arc with `residual>0`, so `S={0}` and cut capacity equals `1+1=2`.

**Lesson:** reverse arcs are not a flaw to delete; they are the mechanism ensuring an earlier augmenting path **cannot lock out** the optimal solution.

## 9. Java 17 — Edmonds–Karp Printing an Augmenting Path with a Reverse Residual Arc

A second program independent of Dinic, using BFS to find **shortest augmenting paths by arc count** on the residual graph.

Save as **ResidualReverseAugmentDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ResidualReverseAugmentDemo {
    static final class Arc {
        final int from, to, reverseIndex;
        final boolean originalDirection;
        long residual;

        Arc(int from, int to, int reverseIndex,
            long residual, boolean originalDirection) {
            this.from = from;
            this.to = to;
            this.reverseIndex = reverseIndex;
            this.residual = residual;
            this.originalDirection = originalDirection;
        }
    }

    record Original(int from, int to, long capacity) {}

    static final class Network {
        final int n;
        final List<List<Arc>> graph;
        final List<Original> originalEdges;

        Network(int n) {
            this.n = n;
            graph = new ArrayList<>();
            originalEdges = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                graph.add(new ArrayList<>());
            }
        }

        Arc add(int u, int v, long capacity) {
            if (capacity < 0 || u < 0 || u >= n
                    || v < 0 || v >= n || u == v) {
                throw new IllegalArgumentException(
                        "This demo uses non-loop directed edges");
            }

            Arc forward = new Arc(u, v, graph.get(v).size(),
                    capacity, true);
            Arc backward = new Arc(v, u, graph.get(u).size(),
                    0L, false);
            graph.get(u).add(forward);
            graph.get(v).add(backward);
            originalEdges.add(new Original(u, v, capacity));
            return forward;
        }

        long maxFlowWithTrace(int source, int sink) {
            if (source == sink) {
                throw new IllegalArgumentException("s must differ from t");
            }

            long total = 0L;
            int count = 0;

            while (true) {
                int[] parent = new int[n];
                java.util.Arrays.fill(parent, -1);
                Arc[] via = new Arc[n];

                ArrayDeque<Integer> queue = new ArrayDeque<>();
                parent[source] = source;
                queue.addLast(source);

                while (!queue.isEmpty() && parent[sink] == -1) {
                    int u = queue.removeFirst();
                    for (Arc arc : graph.get(u)) {
                        int v = arc.to;
                        if (arc.residual > 0 && parent[v] == -1) {
                            parent[v] = u;
                            via[v] = arc;
                            queue.addLast(v);
                            if (v == sink) {
                                break;
                            }
                        }
                    }
                }

                if (parent[sink] == -1) {
                    break;
                }

                long delta = Long.MAX_VALUE;
                List<String> steps = new ArrayList<>();

                for (int v = sink; v != source; v = parent[v]) {
                    Arc arc = via[v];
                    delta = Math.min(delta, arc.residual);
                    steps.add(arc.from + "->" + arc.to
                            + (arc.originalDirection
                                ? "" : "(reverse)"));
                }
                Collections.reverse(steps);

                for (int v = sink; v != source; v = parent[v]) {
                    Arc arc = via[v];
                    arc.residual -= delta;
                    Arc reverse = graph.get(arc.to)
                            .get(arc.reverseIndex);
                    reverse.residual = Math.addExact(
                            reverse.residual, delta);
                }

                count++;
                total = Math.addExact(total, delta);
                System.out.println("Augment #" + count + ": "
                        + String.join(", ", steps)
                        + " | delta=" + delta);
            }
            return total;
        }

        boolean[] reachable(int source) {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> q = new ArrayDeque<>();
            seen[source] = true;
            q.addLast(source);
            while (!q.isEmpty()) {
                int u = q.removeFirst();
                for (Arc e : graph.get(u)) {
                    if (e.residual > 0 && !seen[e.to]) {
                        seen[e.to] = true;
                        q.addLast(e.to);
                    }
                }
            }
            return seen;
        }

        List<Integer> sourceSide(boolean[] seen) {
            List<Integer> answer = new ArrayList<>();
            for (int v = 0; v < n; v++) {
                if (seen[v]) {
                    answer.add(v);
                }
            }
            return answer;
        }

        long cutCapacity(boolean[] seen) {
            long capacity = 0L;
            for (Original e : originalEdges) {
                if (seen[e.from()] && !seen[e.to()]) {
                    capacity = Math.addExact(capacity, e.capacity());
                }
            }
            return capacity;
        }
    }

    public static void main(String[] args) {
        Network net = new Network(6);
        net.add(0, 1, 1);
        net.add(0, 2, 1);
        Arc oldRoute = net.add(1, 3, 1);
        net.add(1, 4, 1);
        net.add(2, 3, 1);
        net.add(3, 5, 1);
        net.add(4, 5, 1);

        long flow = net.maxFlowWithTrace(0, 5);
        boolean[] seen = net.reachable(0);

        System.out.println("Max flow: " + flow);
        System.out.println("Final flow on 1->3: "
                + (1L - oldRoute.residual));
        System.out.println("Residual S: " + net.sourceSide(seen));
        System.out.println("Cut capacity: " + net.cutCapacity(seen));
    }
}
```

Run:

```bash
javac -encoding UTF-8 ResidualReverseAugmentDemo.java
java ResidualReverseAugmentDemo
```

Stdout:

```text
Augment #1: 0->1, 1->3, 3->5 | delta=1
Augment #2: 0->2, 2->3, 3->1(reverse), 1->4, 4->5 | delta=1
Max flow: 2
Final flow on 1->3: 0
Residual S: [0]
Cut capacity: 2
```

### 9.1. Why Is `Final flow on 1->3: 0`?

Initially the first augmenting path pushes 1 on 1→3. The second augmenting path uses **reverse residual arc** 3→1, reducing flow on original edge 1→3 from 1 down to **0**. The new flow shifts through edge 1→4 to reach t. If the code still printed flow 1 on edge 1→3, the reverse-residual update would be broken.

### 9.2. Does Edmonds–Karp Guarantee Termination?

Yes. Edmonds–Karp picks augmenting paths via **BFS on the residual graph** and has worst-case complexity `O(VE²)` where E is the number of original edges (ignoring constant factors from residual pairs). It terminates with max-flow for nonnegative capacities; the sequence of augmenting paths can vary if adjacency order changes, yet **max-flow value and min-cut capacity stay unchanged**.

### 9.3. Do Not Delete Reverse Residual Arcs “To Keep the Graph Clean”

If you delete them before computing S, you traverse a graph **that is no longer the true residual graph**. S could change and the min-cut proof would fail. Omit only arcs with **residual=0**, whether forward or reverse; reverse arcs with `residual>0` must be kept.

## 10. Can Multiple Minimum Cuts Exist?

**Yes.** BFS from s in the residual network after max-flow returns **one** min-cut, not necessarily enumerating all min-cuts.

Diamond example:

```text
s=0
0→1:1
0→2:1
1→3:1
2→3:1
t=3
```

Max-flow equals 2. There are **four** min-cut partitions all with capacity 2:

- `S={0}`.
- `S={0,1}`.
- `S={0,2}`.
- `S={0,1,2}`.

With a max-flow saturating all four edges, residual BFS from s reaches only `S={0}`. That is **a valid and optimal cut**, yet not the unique cut.

### 10.1. Inclusion-Wise Minimum S

A deeper property: after obtaining a max-flow, define:

`S_min = {v : s can still reach v in the residual graph}`.

In **every min-cut** `(A,V\A)`, we have `S_min ⊆ A`. In other words, `S_min` is the **inclusion-wise smallest source side** among all min-cuts.

Reason: if cut A is optimal, **no positive residual arc crosses from A to V\A**. Starting at s∈A, every residual path must stay inside A. Hence every vertex reachable from s belongs to A.

### 10.2. Inclusion-Wise Maximum S

Define:

`R_t = {v : there is a path from v to t in the residual graph}`.

Compute `R_t` via BFS/DFS **from t on the reversed residual graph** (over positive residual arcs only).

In every min-cut, `R_t` must belong to the **T side**, because if a vertex in S had a residual path to t∈T, a residual arc would cross the cut. Thus:

`S_max = V \ R_t`

is the **inclusion-wise largest source side** among min-cuts. It is also a min-cut since no positive residual arc goes from `S_max` to `R_t`.

### 10.3. Checking Uniqueness of the Min-Cut Partition

If:

`S_min == S_max`

then every min-cut has the exact same source side ⇒ the min-cut partition is **unique**. If the two sets differ, at least two min-cuts exist.

**Note:** a unique min-cut partition does not imply the maximum flow is unique. Multiple flow assignments can achieve the same value; never infer uniqueness of flow from uniqueness of cut.

## 11. Independent Oracle: Enumerating All s–t Partitions for Small V

To test max-flow/min-cut on very small networks, **brute-force all sets S** satisfying `s∈S`, `t∉S`.

With V vertices, there are `2^(V−2)` such partitions (when s,t are distinct). Each partition computes:

`sum capacity(e)` over all **original** edges from S out of S.

Track the minimum capacity and count how many sets S achieve it. This method **neither runs max-flow nor uses the residual network**, making it very useful as an **independent oracle**.

On the six-vertex example in Section 6, brute-force gives:

- Minimum cut capacity: **19**.
- Number of min-cut partitions: **1**.
- Unique source side: **`[0,2]`**.

On the diamond, brute-force gives capacity 2, **4 min-cuts**.

### 11.1. Java 17 — Enumerating Min-Cuts with a Bitmask

Save as **MinCutBruteForceOracleDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;

public class MinCutBruteForceOracleDemo {
    record Edge(int from, int to, long capacity) {}
    record Answer(long capacity, List<List<Integer>> sourceSides) {}

    static Answer enumerate(int n, Edge[] edges, int source, int sink) {
        if (n < 2 || n > 18 || source < 0 || source >= n
                || sink < 0 || sink >= n || source == sink) {
            throw new IllegalArgumentException(
                    "Only 2<=n<=18 and distinct valid s,t");
        }

        for (Edge e : edges) {
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n
                    || e.capacity() < 0) {
                throw new IllegalArgumentException("Invalid edge");
            }
        }

        boolean found = false;
        long best = 0L;
        List<List<Integer>> winners = new ArrayList<>();
        int limit = 1 << n;

        for (int mask = 0; mask < limit; mask++) {
            if ((mask & (1 << source)) == 0
                    || (mask & (1 << sink)) != 0) {
                continue;
            }

            long capacity = 0L;
            for (Edge e : edges) {
                boolean fromInS = (mask & (1 << e.from())) != 0;
                boolean toInS = (mask & (1 << e.to())) != 0;

                if (fromInS && !toInS) {
                    capacity = Math.addExact(
                            capacity, e.capacity());
                }
            }

            if (!found || capacity < best) {
                best = capacity;
                winners.clear();
                found = true;
            }

            if (capacity == best) {
                List<Integer> side = new ArrayList<>();
                for (int v = 0; v < n; v++) {
                    if ((mask & (1 << v)) != 0) {
                        side.add(v);
                    }
                }
                winners.add(List.copyOf(side));
            }
        }

        return new Answer(best, List.copyOf(winners));
    }

    static Edge[] sample() {
        return new Edge[]{
            new Edge(0, 1, 8),  new Edge(0, 1, 2),
            new Edge(0, 2, 10), new Edge(1, 2, 2),
            new Edge(1, 3, 4),  new Edge(1, 4, 8),
            new Edge(2, 4, 9),  new Edge(4, 3, 6),
            new Edge(3, 5, 10), new Edge(4, 5, 10),
            new Edge(2, 2, 7),  new Edge(3, 4, 0)
        };
    }

    public static void main(String[] args) {
        Answer a = enumerate(6, sample(), 0, 5);
        System.out.println("Sample min-cut capacity: " + a.capacity());
        System.out.println("Sample min-cut count: "
                + a.sourceSides().size());
        System.out.println("Sample min-cut source sets: "
                + a.sourceSides());

        Edge[] diamond = {
            new Edge(0, 1, 1), new Edge(0, 2, 1),
            new Edge(1, 3, 1), new Edge(2, 3, 1)
        };
        Answer b = enumerate(4, diamond, 0, 3);
        System.out.println("Diamond capacity: " + b.capacity());
        System.out.println("Diamond min-cut count: "
                + b.sourceSides().size());
        System.out.println("Diamond min-cut source sets: "
                + b.sourceSides());
    }
}
```

Run:

```bash
javac -encoding UTF-8 MinCutBruteForceOracleDemo.java
java MinCutBruteForceOracleDemo
```

Stdout:

```text
Sample min-cut capacity: 19
Sample min-cut count: 1
Sample min-cut source sets: [[0, 2]]
Diamond capacity: 2
Diamond min-cut count: 4
Diamond min-cut source sets: [[0], [0, 1], [0, 2], [0, 1, 2]]
```

### 11.2. Complexity of Brute Force

There are `2^(V−2)` valid partitions; each partition scans E original edges, giving `O(2^V E)` time. The code also stores **all optimal sets S**, using extra memory proportional to the solution count `O(numberOfMinCuts*V)`.

The limit `n<=18` keeps the demo from accidentally running too long. For large V, use max-flow + `O(V+E)` reachability afterward, **never** bitmask enumeration of every cut.

## 12. Difference Between a Cut and a Residual Cut

A common terminology confusion:

- **A cut** is a **vertex partition** `(S,T)`.
- **Cut edges** are **original S→T** edges.
- **Cut capacity** is the sum of **original** capacities on those edges.
- **Set S discovered on the residual graph** is how we **find a min-cut** after max-flow; it does not mean the cut is measured by summing residuals.
- **Reverse residual arcs** are algorithmic objects; they never automatically become original edges crossing the cut.

If an original edge `(u,v)` is saturated yet u,v **both lie in S**, it is not in the cut. If `u→v` is saturated and u∈S, v∈T, it is in the cut. The **partition** condition determines cut membership, while saturation is a **consequence** of optimality.

### 12.1. Can You Find a Min-Cut Just by Looking at Saturated Edges?

**No.** Many edges may be saturated in an optimal flow without lying on the recovered cut.

The right algorithm starts with BFS/DFS from s on the residual graph; then filters original edges by endpoint sides. Picking “every edge with residual 0” and summing all their capacities can yield a total larger than min-cut.

### 12.2. Can You Use the Original Graph to Find S?

**No.** The original graph contains saturated edges that still exist structurally yet have **no remaining residual capacity**. BFS on original edges would cross edges that no longer allow augmenting flow, expanding S erroneously.

### 12.3. Can You Use Only Forward Residual Arcs?

**No.** Reverse residual arcs can have residual>0; omitting them breaks reachability. The rule is to consider **all residual arcs with positive capacity**: forward, reverse, including arcs spawned by opposing original edges.

## 13. Edge Cases Requiring Explicit Handling

| Case | Correct Result / Condition |
|---|---|
| No path with residual>0 from s to t initially | Max-flow 0; cut capacity 0, S is reachable part from s via positive residual arcs |
| Original edge with capacity 0 | Carries no flow; may appear crossing the cut contributing 0 |
| Two parallel edges S→T | **Add both** capacities; preserve IDs if printing is needed |
| Original edge T→S | **Do not add** capacity into c(S,T) |
| Original edge internal to S or T | Not part of the cut |
| Self-loop u→u | Crosses no cut, has no effect on s–t flow |
| Graph with no edges | S usually contains only s; cut capacity 0 |
| All edges leaving s saturated | Usually S is just `{s}`, yet **run BFS to verify**, do not guess |
| Network with opposing original edges | Each original edge must have its **own residual pair** |
| Cycles in the residual graph | BFS `visited` prevents infinite loops |
| Flow not yet maximum | t may still be reachable; do not call current cut a min-cut |
| Negative weight passed as capacity | **Invalid** under standard max-flow definition |
| Total capacity/flow exceeds `long` | Use checked addition or `BigInteger`/wider type |
| s==t | Standard s–t max-flow/min-cut requires **two distinct terminals** |
| Multiple tied min-cuts | Residual BFS returns **one** min-cut; do not assume uniqueness |
| Need to count all min-cuts | Advanced problem, cannot just use size of S; brute force only for small V |
| Undirected graph | Model capacity carefully, usually two directed edges counting **only original S→T** |
| Multiple sources/sinks | Use super-source/super-sink and check semantics of synthetic arcs |

### 13.1. Source Cannot Reach Sink

If a network has edges 0→1 capacity 5, 1→2 capacity 0, 2→3 capacity 7, with s=0, t=3:

- No s–t augmenting path exists initially.
- Max-flow = 0.
- In the residual graph, s still reaches 1 via the capacity-5 edge, yet **cannot cross 1→2** because its residual is 0.
- `S={0,1}`, `T={2,3}`, original cut edge is 1→2 of capacity 0.
- `c(S,T)=0`.

This proves **no s–t path** does not mean S contains only s.

### 13.2. Undirected Edges with Capacity

If a problem describes an undirected edge `{u,v}` of capacity c, a common model uses **two original directed edges** `u→v` capacity c and `v→u` capacity c. For any partition, only **one direction** of each pair goes S→T, so cut capacity still adds c once per undirected edge crossing the cut.

**Never** add both directions of one undirected edge into cut capacity. **Never** confuse these two bidirectional original edges with the forward/reverse residual pair of **a single directed original edge**.

### 13.3. Super-Source and Super-Sink

With multiple sources/sinks, add `superSource` connecting to sources and sinks connecting to `superSink` with sufficient capacities. A min-cut on the **extended network** must be interpreted carefully when answering about the **original network**; synthetic arcs can affect the partition if chosen capacities are not large enough.

If “infinity” is chosen as an integer sentinel, avoid overflow and ensure it strictly exceeds every valid flow under problem bounds.

## 14. Invariants to Audit Implementation Quality

### 14.1. Invariant of Each Residual Pair

For original edge e with capacity c, let forward residual be `r_f` and backward residual be `r_b` (the pair belonging solely to e):

`r_f + r_b = c`

and:

`f(e) = r_b = c−r_f`.

Initially `(r_f,r_b)=(c,0)`. When pushing `delta` forward, `(r_f,r_b)` becomes `(r_f−delta,r_b+delta)`. When using the reverse arc, the operation reverses. The sum always equals c.

With self-loops omitted from the residual graph, their flow can be regarded as fixed at 0; they are irrelevant to cuts.

### 14.2. Flow Conservation Invariant at Intermediate Vertices

After each complete augmentation, total f into v equals total f out of v for every v other than s,t. Pushing along an **augmenting path** preserves flow at intermediate vertices, even when the path uses a reverse residual arc to reduce f on an original edge.

### 14.3. Cut Verification Conditions After Termination

When max-flow finishes, all of the following must hold simultaneously:

1. `inS[s]==true`.
2. `inS[t]==false`.
3. Every vertex in S has a positive residual path from s.
4. No positive residual arc has its tail in S and head in T.
5. Every **original S→T** edge is saturated.
6. Every **original T→S** edge has flow 0.
7. `cutCapacity == maxFlowValue`.
8. The cut-edge list is drawn from **original edges** with IDs, never mixing in reverse arcs.

Comparing only `maxFlow==cutCapacity` without checking conditions 1–6 might accidentally pass a single example while failing structurally on other inputs.

## 15. Testing with Oracles and Random Data

For small n (2..8) and small e, generate random directed graphs with:

- Capacities in a small range 0..6 to create **saturated edges** and ties.
- Parallel edges from u to v.
- Bidirectional original edge pairs u→v and v→u.
- Self-loops.
- Isolated vertices and multiple components.
- Multiple cuts with equal capacity.

For each graph:

1. Run Dinic, obtaining `maxFlow`.
2. Run BFS on positive residual arcs from s to obtain S.
3. Compute `cutCapacity` from **original edges**.
4. Use independent Edmonds–Karp to get a second `maxFlow`.
5. Brute-force all s–t partitions to get the minimum cut capacity.
6. Check `dinicFlow == edmondsKarpFlow == bruteMinCut`.
7. Check `cutCapacity == dinicFlow` and that S is genuinely one of the min-cut partitions.
8. Check every original S→T edge is saturated; every original T→S edge has flow 0.
9. Check original flow per edge is in `[0,capacity]` and conservation holds at intermediate vertices.

### 15.1. Do Not Require Both Algorithms to Pick the Same S Intermediate-State-Wise

For **non-maximum flows**, residual networks differ and S is not yet a min-cut. Once both algorithms reach maximum flow, the set reachable from s is actually the **inclusion-wise smallest source side among min-cuts**, which is uniquely determined by the original network and capacities; thus S should match when both are implemented properly.

The algorithms may still have **different maximum flows per edge**, so do not assert identical `f(e)` between Dinic and Edmonds–Karp. Compare `maxFlow`, cut validity, and flow feasibility.

## 16. Common Bugs and Fixes

### Bug 1 — BFS on Original Edges Instead of Residual Edges

Saturated edges still exist in the original graph. **Fix:** run BFS only on residual edges with residual capacity `>0`.

### Bug 2 — Collecting All Edges with Residual 0

Not every saturated edge crosses a min-cut. **Fix:** determine S/T first, then filter `inS[u] && !inS[v]` on the **original edge** list.

### Bug 3 — Summing Residuals Instead of Original Capacities

S→T residual arcs all have residual 0 after max-flow, so summing them gives 0. **Fix:** sum **initial capacities**.

### Bug 4 — Adding T→S Edges Too

Min-cut on a **directed** graph sums only original edges going **S→T**. The opposite direction is not added.

### Bug 5 — Dropping Reverse Residual Arcs from the Graph

Reverse residual arcs can enable undoing prior flow and affect reachability; removing them breaks max-flow/min-cut.

### Bug 6 — Confusing Reverse Residual Arcs with Opposing Original Edges

Every original edge has its own residual pair. You cannot treat an arbitrary opposing arc as the reverse partner when parallel/bidirectional edges exist.

### Bug 7 — Forgetting Parallel Edges When Computing Cut Capacity

If input has two IDs for the same `(u,v)`, cut capacity must add **both** if they go S→T.

### Bug 8 — Using `>=0` When Traversing Residuals

It must be **`residual>0`**. Traversing 0-residual arcs crosses saturated edges and corrupts S.

### Bug 9 — Traversing Only Forward Residual Arcs

BFS from s must traverse **all positive residual arcs**, including reverse arcs from original edges carrying positive flow.

### Bug 10 — Failing to Mark Visited Upon Enqueueing

A vertex with multiple incoming arcs gets enqueued repeatedly, causing redundant work. Mark visited when pushing into the queue.

### Bug 11 — Claiming Min-Cut While t Remains Reachable

If t is still reachable in the residual network, an augmenting path remains; max-flow cannot be certified yet.

### Bug 12 — Setting Negative Capacities

Standard max-flow/min-cut requires **nonnegative capacities**. Negative weights from shortest paths/MST must not be fed here directly.

### Bug 13 — Overflow When Summing Capacities or Flows

Summing across many edges can exceed `int`/`long`. Use `long` with `Math.addExact` or `BigInteger` if needed.

### Bug 14 — Wrong `reverseIndex` on Self-Loops

When `u==v`, both arcs sit in the same adjacency list; naive reverse-index logic easily mispoints. Self-loops can be skipped as they do not affect s–t flow/cut.

### Bug 15 — Confusing Total Cut Capacity with Cut Edge Count

Minimum cut minimizes **total capacity**, not necessarily fewest edges. Minimizing **edge count** with unit cost 1 per edge is a different problem/modeling setup.

### Bug 16 — Discarding the Residual Network After Max-Flow

If only the flow value is kept and residual adjacency is discarded, BFS information to recover S is lost. Retain the residual network or rebuild it accurately from per-edge flows.

### Bug 17 — Not Preserving Original Edge IDs

If a problem asks for the list of cut edges, merging parallel edges without saving the mapping loses which IDs to print. Store `Original` separately.

### Bug 18 — Assuming Min-Cut Is Always Unique

A diamond has four min-cuts of capacity 2. Residual BFS yields one min-cut; listing all requires a different procedure.

### Bug 19 — Counting Min-Cuts by Number of Saturated Edges

The number of min-cuts is the number of **optimal partitions**, not directly related to saturated edge count.

### Bug 20 — Not Handling Disconnected s/t Graphs

When no augmenting path exists, max-flow is 0 and min-cut is 0. S may still contain vertices besides s if positive residual arcs reach them.

### Bug 21 — Allowing s=t Without a Contract

Standard s–t flow and min-cut assume two **distinct** terminals. The solver should reject or define a clear special convention.

### Bug 22 — Using an Intermediate Residual Graph Instead of the Final One

Midway through max-flow, S is not guaranteed to be the source side of a min-cut. Recover **after the algorithm proves no augmenting path remains**.

### Bug 23 — Treating Cut Edges as All S→T Residual Arcs

In fact, after max-flow, no positive-capacity S→T residual arc exists. Cut edges must be **original** S→T edges, which are already saturated.

### Bug 24 — Computing `f(S,T)` Without Subtracting `f(T,S)`

In graphs with original edges returning to S, flow across a cut is `f(S,T)-f(T,S)`, not always just `f(S,T)` at an arbitrary time. On the cut recovered from the final residual graph, `f(T,S)=0`, which yields the equality.

## 17. Self-Practice Exercises with Explanations

### Exercise 1 — Determining S

After max-flow, the residual network allows going from s=0 to 1 and 3, and from 3 to 4, yet not to 2 or t=5. What is S?

**Answer:** `S={0,1,3,4}`, `T={2,5}`. Consider only residual arcs with capacity>0.

### Exercise 2 — Original Edges Crossing the Cut

With `S={0,2}`, `T={1,3}`, original edges are `0→1 cap5`, `1→2 cap8`, `2→3 cap4`, `0→2 cap9`. Which edges belong to the cut?

**Answer:** `0→1 cap5` and `2→3 cap4`; cut capacity=9. Edge 1→2 is T→S; edge 0→2 is internal to S.

### Exercise 3 — Saturation

An original edge e from S to T has capacity 7. After max-flow, what is the forward residual of e?

**Answer:** 0, because if residual>0, one could cross from S to T, contradicting T being unreachable.

### Exercise 4 — Reverse Flow Across Cut

Original edge T→S has capacity 10. Can the flow on this edge in a min-cut recovered from the final residual graph be positive?

**Answer:** no. If flow>0, the reverse residual arc S→T has residual>0, contradicting S being the full reachable set.

### Exercise 5 — Flow Equals Capacity

Max-flow=23; after residual BFS we compute a cut of capacity 23. Conclusion?

**Answer:** it is a min-cut; `maxFlow=minCut=23` by the theorem and certified by equality.

### Exercise 6 — Parallel Edges

Two parallel original S→T edges have capacities 3 and 5. What is their contribution to cut capacity?

**Answer:** 8, if each edge is a separate input row. Do not take only the max or a single edge.

### Exercise 7 — Reverse Residual Arc

Original edge u→v capacity 7 currently has flow 4. Forward and reverse residuals?

**Answer:** forward `7−4=3`; reverse `4`.

### Exercise 8 — Canceling Flow

Original edge 1→3 currently has flow 1. If an augmenting path uses reverse residual arc 3→1 by one unit, what flow remains?

**Answer:** 0. That is how the algorithm revises an earlier path choice.

### Exercise 9 — No Path

If s and t are not connected by any positive residual path initially, what are the max-flow and min-cut values?

**Answer:** both equal 0. S may contain multiple vertices reachable from s while excluding t.

### Exercise 10 — Residual 0

A residual arc has capacity 0; can BFS recovering S traverse it?

**Answer:** no. Traverse only `residual>0` arcs.

### Exercise 11 — Original Edge T→S

S contains 0,2 and T contains 1,3. Does original edge 1→2 of capacity 99 add to cut capacity?

**Answer:** no, because it goes T→S. On the optimal cut recovered from the final residual graph, flow on this edge must be 0.

### Exercise 12 — Internal Edge

Original edge 0→2 capacity 100 has both endpoints in S. Does it belong to the cut?

**Answer:** no; whether saturated or not, it is internal to S.

### Exercise 13 — Diamond

Network 0→1,0→2,1→3,2→3 each capacity 1. Max-flow and number of min-cuts?

**Answer:** max-flow=2, with 4 min-cuts of capacity 2.

### Exercise 14 — Minimum S

Among all min-cuts of the diamond, S can be {0}, {0,1}, {0,2}, {0,1,2}. Which set does residual BFS from s after max-flow return?

**Answer:** `S_min={0}`, inclusion-wise smallest.

### Exercise 15 — Maximum S

For the diamond above, what is the inclusion-wise largest source side among min-cuts?

**Answer:** `{0,1,2}`, since only t=3 can reach t in the final residual graph.

### Exercise 16 — Complexity

After max-flow, how much do residual BFS and filtering original edges cost?

**Answer:** `O(V+E)` time, `O(V)` auxiliary memory excluding storing the cut-edge list.

### Exercise 17 — Residual Sum Mistake

If you sum residuals of S→T arcs after max-flow and get 0, is the min-cut capacity necessarily 0?

**Answer:** no. Residual 0 means **saturated**; original capacities can be large. You must sum original capacities.

### Exercise 18 — Self-Loop

Does original edge 2→2 of capacity 1000 increase cut capacity when 2∈S?

**Answer:** no, because both endpoints are the same vertex and never cross S→T.

### Exercise 19 — Multiple Sources

When there are three sources, how can this be reduced to standard s–t?

**Answer:** create a super-source connected to all sources with appropriate capacities, and a super-sink if multiple sinks exist; explain how to map the cut back to the original network.

### Exercise 20 — Certificate

State the two edge conditions to verify on a recovered cut.

**Answer:** every original S→T edge is saturated `f=c`; every original T→S edge has `f=0`.

### Exercise 21 — Difference Between Flow and Cut

Do all max-flows have the same `f(e)` on every edge?

**Answer:** no. Max-flow need not be unique in flow distribution, yet `max-flow value equals min-cut capacity` is invariant.

### Exercise 22 — Huge Inputs

Total capacity may exceed `Long.MAX_VALUE`. Is unchecked `long` addition safe?

**Answer:** no. Use checked addition, arbitrary-precision integers, or an input-bound contract; never accept silent overflow.

## 18. Submission Checklist

1. Is the graph treated as **directed** per the input?
2. Is every edge capacity **nonnegative**?
3. Are the two terminals **s distinct from t**?
4. Has max-flow finished, with **no positive residual path remaining from s to t**?
5. Is the **residual network preserved after augmentations**, including reverse arcs?
6. Are `reverseIndex` pairs exact for **every original edge**?
7. Are reverse residual arcs kept distinct from opposing original edges?
8. Does BFS/DFS recovering S traverse only `residual>0` arcs?
9. Is `visited` marked immediately upon enqueueing?
10. Are `s∈S` and `t∉S` satisfied?
11. Is side T formed as the **complement** V\S?
12. Are cut edges filtered from **original edges** in direction S→T?
13. Are all parallel original edges crossing the cut summed?
14. Are original T→S edges excluded from cut capacity?
15. Are self-loops and same-side internal edges excluded from cut total?
16. Are **original** capacities used, not residuals, to sum the cut?
17. Does every original S→T edge have `flow==capacity`?
18. Does every original T→S edge have `flow==0`?
19. Does `maxFlowValue==cutCapacity` hold?
20. Is flow conservation verified at intermediate vertices?
21. Are capacity 0, unreachable sink, edgeless graphs, and multiple cuts handled?
22. Are both max-flow complexity and recovery-step complexity accounted for?
23. Is overflow avoided when summing flow/cut capacity?
24. Was it cross-checked against brute-force min-cut on small networks?
25. If the problem asks for **all** min-cuts or unique min-cut, was the extra requirement handled rather than returning only the first S?
26. If the network has multiple sources/sinks or undirected edges, was it modeled and mapped back properly?

**Key Takeaway:** After finding maximum flow, **run BFS/DFS from source s on the residual network over arcs with residual capacity `>0`**. The reachable vertices form **S**, and the rest form **T**. Then scan **original directed edges from S to T** and sum their **initial capacities**. All those edges are saturated; original T→S edges carry 0 flow. By flow conservation, `maxFlow=capacity(S,T)`, proving the recovered cut is **minimum**. Never pick all saturated edges, sum residuals, delete reverse residual arcs, or conflate parallel edges.
