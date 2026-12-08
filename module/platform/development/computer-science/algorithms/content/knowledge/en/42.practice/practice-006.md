# Modeling Network Paths and Costs

In algorithmic problems, a "network" can represent a road system, flight network, telecommunications, package delivery, or a state grid. **Proper modeling** means identifying vertices, edges, direction, costs, states, termination conditions, and constraints before choosing an algorithm. A correctly implemented Dijkstra running on the **wrong graph** still answers the real problem incorrectly.

This lesson, **"Modeling Network Paths and Costs"** in the **Integrated Practice** group of Computer Science Algorithms, presents a workflow for translating real-world descriptions into graphs and proving the correctness of the model transformation. Central example: a directed road network where each edge has a **travel cost** and a **toll**, and the traveler has a voucher waiving the toll on at most one edge. The lesson distinguishes three policies: **voucher forbidden, optional, and required exactly once**; designs a two-layer state graph; and solves it with Dijkstra.

The accompanying standalone Java 17+ code uses `BigInteger` to prevent overflow, reconstructs the path, validates every edge, and cross-checks against an independent Bellman–Ford oracle. Tests pass on **4,096 exhaustive network configurations**, **600 seeded networks**, a **2,500-vertex chain network**, and `Long.MAX_VALUE` edge costs.

## 1. Translating a Problem Statement into a Model

Suppose there are n cities and **one-way** roads. Each edge u→v has two non-negative attributes: `travel` and `toll`. Normal cost is `travel+toll`. The traveler has **one** voucher that can waive `toll` for **a single edge traversal**, without waiving `travel`. Find the minimum cost from s to t.

Before coding, identify:

- **Vertices V:** one city, numbered 0 to n−1.
- **Edges E:** valid directed roads from `from` to `to`.
- **Weights:** normal traversal cost is `travel+toll`.
- **Discount action:** once changing an edge's weight to `travel` only.
- **Relevant history:** whether the voucher is still available or already used.
- **Valid destination:** depends on whether using the voucher is mandatory.

If the problem asked for the **shortest path by hop count**, BFS would suffice. Here, however, edge costs differ and voucher usage status changes future choices, so **plain BFS on cities is the wrong model**.

## 2. What Should a Vertex Represent?

A vertex does not have to represent only a physical location. In road networks it might be an intersection. In transit networks it might be `(station,line)` to model line transfers. With fuel limits it might be `(location,remaining_fuel)`. For a single-use voucher, use `(city,voucher_used)`.

State design rule: **two histories arriving at the same vertex may be merged only if they share identical valid actions and equivalent future costs**. If two travelers reach city v, one having spent the voucher and the other still holding it, they do not necessarily have the same best remaining cost from v to t. You cannot store a single `dist[v]` and discard that information.

## 3. Direction, Parallel Edges, and Self-Loops

A road from u to v **does not imply** a reverse road from v to u. For two-way roads, the spec may require adding two directed edges, sometimes with different directional costs.

Networks can also contain **parallel edges** between the same u→v with different costs. Do not delete an edge just because "a road between those two vertices already exists": a fast road with a high toll may be ideal when using the voucher, whereas a slower toll-free road is better without it.

A **self-loop** u→u could represent waiting or taking a loop. With non-negative costs and an optional voucher, taking a loop is unnecessary to lower cost; however, if **voucher use is required** and s=t, a cycle can form a valid path that spends the voucher. Therefore, do not reject self-loops unless forbidden by the specification.

## 4. Additivity of Costs and Units of Measurement

A path consisting of edges e1,e2,...,ek has normal cost:

~~~text
C(path) = sum_(i=1)^k cost(e_i).
cost(e) = travel(e)+toll(e).
~~~

Add them directly only when `travel` and `toll` are given in the **same cost unit**, or have a consistent conversion rate. If travel is in **minutes** and toll is in **dollars**, adding them raw is dimensionally invalid.

For example, optimizing a **combined cost** might define `cost = alpha*minutes + money`, where alpha prices time. If the problem asks to **minimize time subject to toll ≤B**, that is a resource-constrained problem, not simply adding with an arbitrary alpha.

Also distinguish **per-traversal edge cost** from **fixed edge-opening cost** or flow-dependent pricing. Standard shortest path sums only the weights of traversed edges.

## 5. Five-City Example Network

Given a directed network with source s=0 and target t=4:

| Edge | Travel | Toll | Normal cost |
| --- | ---: | ---: | ---: |
| 0→1 | 3 | 8 | 11 |
| 1→4 | 4 | 1 | 5 |
| 0→2 | 2 | 0 | 2 |
| 2→3 | 2 | 12 | 14 |
| 3→4 | 3 | 1 | 4 |
| 0→4 | 20 | 0 | 20 |
| 1→3 | 2 | 0 | 2 |

Routes without voucher:

~~~text
0->1->4:       11+5 = 16.
0->1->3->4:    11+2+4 = 17.
0->2->3->4:    2+14+4 = 20.
0->4:          20.
~~~

Thus the optimal normal cost is **16** via 0→1→4.

Using the voucher on edge 0→1 gives cost 3+5=**8**. Using the voucher on edge 2→3 gives route 0→2→3→4 with cost 2+2+4=**8**. Multiple routes tie for optimal; the optimal cost is 8, while which route gets reconstructed depends on edge order and tie-breaking.

## 6. Why Greedily Applying the Discount to the Normal Shortest Path Can Fail

The strategy "find the cheapest normal path, then waive its largest toll" does not always find the post-voucher optimum. Counterexample:

~~~text
Route A: normal 10, max toll 1.
After discount: 9.

Route B: normal 12, max toll 9.
After discount: 3.
~~~

A wins without a voucher, but B wins with a voucher. Therefore you must **choose the route and the discounted edge jointly**, or encode voucher usage into the state and run shortest path on the expanded graph.

## 7. Two-Layer State Graph

For each vertex v create two logical vertices:

~~~text
(v,0): voucher not yet used.
(v,1): voucher already used.
~~~

For each Road u→v with travel=a, toll=b, add transitions:

~~~text
Without using voucher:
  (u,0) -> (v,0), cost=a+b.
  (u,1) -> (v,1), cost=a+b.

Using voucher:
  (u,0) -> (v,1), cost=a.
~~~

There is no 1→0 transition because a spent voucher cannot be reclaimed. There is no 1→1 transition of cost `a` because the voucher cannot be used twice. Each original edge generates at most 3 state edges, so edge count remains O(E) and vertex count is **2V**.

You can encode `state = 2*v+used`; recovering `v=state/2`, `used=state%2`. The code validates vertex count so `2*n` does not overflow `int` indexing.

## 8. Termination Policies: FORBIDDEN, OPTIONAL, REQUIRED

The program declares:

~~~java
public enum CouponPolicy {
    FORBIDDEN, OPTIONAL, REQUIRED
}
~~~

Starting from `(s,0)`:

- `FORBIDDEN`: no voucher transitions; accept only target `(t,0)`.
- `OPTIONAL`: may use 0 or 1 voucher; pick the better of `(t,0)` and `(t,1)`.
- `REQUIRED`: must use exactly one voucher; accept only `(t,1)`.

These are three **distinct problems** on the same network. If s=t and there are no edges, `OPTIONAL` returns an empty route of cost 0, whereas `REQUIRED` reports no valid route. If cycles exist, `REQUIRED` can sometimes traverse a loop to spend the voucher and return.

## 9. Shortest Path on the Expanded Graph

All state edges are **non-negative** because `travel>=0` and `toll>=0`. We can run **Dijkstra** on the 2V states:

~~~text
dist[(s,0)] = 0.
dist[other states] = unreachable.
PriorityQueue ordered by smallest distance.

When popping (u,used) with cost d:
  For each Road u->v:
    relax((v,used), d+travel+toll).
    If used==0 and voucher allowed:
      relax((v,1), d+travel).
~~~

In Java, the heap stores `(state,cost)` entries. Whenever a better distance is found, push a new entry; when an older entry is popped whose cost no longer equals `dist`, ignore it. This is **lazy deletion**, avoiding explicit decrease-key.

## 10. Invariant Proving Dijkstra Correct

Dijkstra relies on non-negative edge weights: when state u is popped with the smallest valid distance, no cheaper path to u can pass through unprocessed states. Otherwise, the first prefix of that path entering the unprocessed region would already have distance no greater than u's cost, contradicting the min-heap choice.

Because the expanded graph represents **all and only** valid transitions of the voucher model, Dijkstra's distance to `(t,used)` is the minimum cost among journeys ending in that exact voucher state.

If negative edges exist, this conclusion breaks: a later negative edge can make an already-popped state cheaper. Hence the main implementation **rejects negative travel/toll**; never bypass validation to run Dijkstra on negative-cost networks.

## 11. Proof of Equivalence Between the Two Models

**From real journey to state path:** start at `(s,0)`. Each unwaived Road gives step `(u,used)->(v,used)` of cost `travel+toll`. The single waived Road gives step `(u,0)->(v,1)` of cost `travel`. No second waiver is possible. Every valid journey maps to a state-graph path **preserving total cost**.

**From state path to real journey:** every state edge originates from a real Road. Dropping the `used` bit yields a path in the original network. Because state never transitions from 1 to 0, at most one edge has its toll waived. Total state-path weight equals total cost paid by the traveler.

This two-way correspondence guarantees that finding the shortest path to target states per policy solves the **exact original problem**, not an approximation.

## 12. Path Reconstruction and Route Verification

Often cost alone is not enough; problems require printing the **route and where the voucher was used**. Whenever relaxation improves distance, the code records `Parent` storing previous state, original Road, and `waived` flag. After picking the target state, walk backward via `Parent` to `(s,0)` and reverse the list to produce `Leg` objects.

A `Route` holds:

~~~text
cost: BigInteger.
couponUsed: true/false.
legs: list of legs from source to target.
~~~

The code's test suite verifies all legs are contiguous, each Road actually exists, each leg computes travel/toll accurately, the voucher appears at most once, FORBIDDEN/REQUIRED constraints hold, and the recomputed `BigInteger` sum matches the reported cost.

A correct cost does not guarantee the printed path is valid. **Independent route verification** is essential whenever path reconstruction is required.

## 13. Parallel Edges, Tied Costs, and Zero-Cost Cycles

Multiple Roads may share the same u,v. Keep them separate because their `toll` and `travel` differ; after applying a voucher, their relative ranking can flip.

Zero-cost edges and zero-cost cycles are also valid. The code updates `parent` only when a candidate is **strictly less than** the current `dist`, not on equality. This prevents endless parent flipping around zero cycles and keeps reconstruction deterministic.

When multiple journeys tie for cheapest, problems typically accept any one of them. If a problem asks for the **fewest edges among tied minimum-cost paths**, extend the comparison key (e.g., `(cost,edgeCount)`) and prove the algorithm under lexicographic order. Never assume plain Dijkstra picks the fewest edges.

## 14. BigInteger and Cost Overflow

Two non-negative `long` values can sum past `Long.MAX_VALUE`. With `travel=Long.MAX_VALUE` and `toll=Long.MAX_VALUE`, raw `long` addition overflows; in Dijkstra, a wrapped negative cost breaks all invariants.

The Java implementation converts each component to **`BigInteger` before adding**. Distances are stored in `BigInteger[]`, where `null` means unreachable. It avoids sentinel `INF=Long.MAX_VALUE` because a valid path can have **exact cost** equal to that value.

~~~text
Single Road:
travel=9223372036854775807.
toll=9223372036854775807.

Cost without voucher:
18446744073709551614.

Cost with toll waived:
9223372036854775807.
~~~

The program runs and computes both accurately. On massive graphs, `BigInteger` adds bit-arithmetic and heap allocation overhead; if the problem guarantees all sums fit in `long`, you can use `long` with `Math.addExact` or explicit overflow checks, provided you document the overflow policy.

## 15. Unreachable Targets and Source Equals Target

An **unreachable** query returns `Optional.empty()`; do not return 0 because 0 is a valid cost (empty path or zero-cost edges). When source=target, FORBIDDEN and OPTIONAL have a zero-cost empty route, whereas REQUIRED is valid only if a route uses the voucher and loops back to the target.

The test suite covers empty networks, single-vertex graphs, one-way edges, self-loops, parallel edges, and s=t. These cases reliably expose state-model or termination bugs.

## 16. Bellman–Ford When Negative Weights Exist

If a network has negative edges, **standard Dijkstra** has no correctness guarantee. When no reachable negative cycle affects the target, Bellman–Ford can find shortest paths by relaxing all edges over multiple passes.

With V' vertices, perform up to V'−1 passes; an extra pass detecting further relaxation indicates a reachable negative cycle. If a negative cycle is reachable from the source **and can reach the target**, repeating it drives cost to negative infinity when repeated edges are allowed, so no finite optimum exists.

The Java oracle uses an **independent Bellman–Ford** on the two-layer graph, though tests restrict weights to be **non-negative**. This oracle verifies Dijkstra's correctness, not negative-cost support in the primary API.

## 17. Distinguishing BFS, 0–1 BFS, Dijkstra, and DAG

| Weight / structure condition | Typically suitable algorithm |
| --- | --- |
| Every edge counts as exactly 1 hop | BFS |
| Edge weights are only 0 or 1 | 0–1 BFS |
| Non-negative weights | Dijkstra |
| DAG, even with negative edges | Shortest path via topological order |
| Negative edges, no reachable negative cycle affecting target | Bellman–Ford or suitable variant |
| Capacitated network moving multiple units | Flow / min-cost flow, not plain shortest path |

Choose the algorithm **after building the model**. A "transportation network" problem might be shortest path, max flow, min-cost flow, multi-objective routing, or scheduling depending on the exact question.

## 18. Paths vs. Network Flows

Shortest path finds **a single route**, summing cost per edge. Flow models **quantities of goods/traffic** moving across capacitated edges while conserving flow at intermediate vertices.

For example, edge u→v costs 2 per parcel with capacity 5 parcels. Finding the best path for one parcel can use weight 2. Sending 100 parcels cannot simply multiply the cheapest path cost by 100 when an edge has capacity 5; that requires **min-cost flow**.

Never confuse `edge cost` with `capacity`, `flow`, or `fixed charge`. The Java code models only single-route costs, not commodity flow or capacity limits.

## 19. Multi-Criteria Networks and Budgets

If the problem says "minimize time with toll at most B", a single combined weight `time+toll` generally fails. You can expand state to `(v,budgetUsed)`, maintain Pareto labels `(time,cost)`, or use a dedicated constrained shortest-path algorithm.

If the problem says "minimize time first, break ties by lowest toll", optimize lexicographically over `(time,toll)` with matching addition and comparison rules. If the problem requires **at most k edges**, add hop count to the state.

Distinguish "at most", "at least", and "exactly" precisely. One wrong inequality sign breaks correctness even when distances look plausible.

## 20. Time-Dependent Networks

Many real networks have travel times depending on departure time or waiting for schedules:

~~~text
arrival = departure + travelTime(edge,departure).
~~~

Dijkstra with **static weights** is insufficient here. You need a time-expanded graph `(station,time)` or time-dependent shortest paths; the **FIFO** property is often crucial so departing later on an edge never arrives earlier unless waiting rules are modeled differently.

For instance, a train runs at 09:00 and 10:00; someone arriving at 09:01 must wait nearly an hour, rather than using a fixed 10-minute edge weight. This lesson's Java code handles **static networks with no waiting times** only.

## 21. Extending State for Other Constraints

The `(vertex,couponUsed)` pattern generalizes to:

- Up to k vouchers: `(v,usedCount)` with k+1 layers.
- Up to k distinct keys: `(v,keyMask)` up to 2^k states.
- Required waypoints: `(v,visitedMask)`.
- Multi-line transit: `(station,line)`.
- Finite fuel: `(v,fuelRemaining)`.
- Task phases completed: `(v,phase)`.

Every state dimension adds time and memory cost. Before adding a bitmask, estimate `V * 2^k`; if k is large, the state space can explode. Also prove transitions capture **all and only** valid actions.

## 22. Complexity of the Two-Layer Model

If the original network has V vertices and E edges:

~~~text
V' = 2V.
E' <= 3E.

Dijkstra with lazy heap:
  O((V'+E') log(V'+E'+1))
  heap comparison/update operations.

Simplified:
  O((V+E) log(V+E+1)).
~~~

Memory for adjacency + dist/parent + heap is O(V+E) in object count in the theoretical model, excluding `BigInteger` bit lengths.

The Bellman–Ford oracle on V'≈2V and E'≈3E is typically O(V·E); use it only on small tests. With `BigInteger`, actual cost per addition/comparison depends on bit length, while heap/relax operation counts remain as above.

## 23. Java Program Details and API Contract

This is a **self-contained Java 17+** program:

- `Road`: directed edge with non-negative `long` travel/toll.
- `Network`: adjacency list; rejects out-of-range vertices, negative travel/toll, invalid vertex count.
- `CouponPolicy`: three voucher modes.
- `StateCost`: heap entry holding `BigInteger` cost and state.
- `Parent`, `Leg`: reconstructs route and `waived` action.
- `Route`: result with `cost`, `couponUsed`, `legs`.
- `cheapest`: Dijkstra on 2V states; returns `Optional.empty` if no policy-compliant route exists.
- `oracle`: independent Bellman–Ford for testing.
- `verifyRoute`: checks each leg against the original network and recomputes total cost.
- `verify`: exhaustive/random/stress/invalid tests.

This code handles **paths with a single toll-waiver voucher**, not a universal framework for all network types. Static costs, single-edge toll waiver, and non-negative weights are **mandatory assumptions**.

## 24. Complete Java 17+ Code

Save the following code as **NetworkPathCostModel.java**. Compiles/runs with no external libraries.

~~~java
import java.math.BigInteger;
import java.util.*;

public final class NetworkPathCostModel {
    private NetworkPathCostModel() { }

    public enum CouponPolicy { FORBIDDEN, OPTIONAL, REQUIRED }

    public record Road(int from, int to, long travel, long toll) { }
    public record Leg(int from, int to, long travel,
                      long toll, boolean waived) { }
    public record Route(BigInteger cost,
                        boolean couponUsed, List<Leg> legs) { }

    public static final class Network {
        private final List<Road>[] outgoing;

        @SuppressWarnings("unchecked")
        public Network(int vertices) {
            if (vertices <= 0 || vertices > Integer.MAX_VALUE / 2) {
                throw new IllegalArgumentException("invalid vertex count");
            }
            outgoing = (List<Road>[]) new List<?>[vertices];
            for (int i = 0; i < vertices; i++) {
                outgoing[i] = new ArrayList<>();
            }
        }

        public int vertices() { return outgoing.length; }

        public void addRoad(int from, int to, long travel, long toll) {
            if (from < 0 || from >= vertices()
                    || to < 0 || to >= vertices()
                    || travel < 0 || toll < 0) {
                throw new IllegalArgumentException("invalid directed road");
            }
            outgoing[from].add(new Road(from,to,travel,toll));
        }

        public List<Road> outgoing(int vertex) {
            return Collections.unmodifiableList(outgoing[vertex]);
        }
    }

    private record StateCost(int state, BigInteger cost) { }
    private record Parent(int previousState, Road road, boolean waived) { }

    private static BigInteger normalCost(Road r) {
        return BigInteger.valueOf(r.travel())
                .add(BigInteger.valueOf(r.toll()));
    }

    private static void relax(int next, BigInteger candidate,
                              int parentState, Road road, boolean waived,
                              BigInteger[] distance, Parent[] parents,
                              PriorityQueue<StateCost> queue) {
        if (distance[next] == null
                || candidate.compareTo(distance[next]) < 0) {
            distance[next] = candidate;
            parents[next] = new Parent(parentState,road,waived);
            queue.add(new StateCost(next,candidate));
        }
    }

    public static Optional<Route> cheapest(Network network,
                                           int source, int target,
                                           CouponPolicy policy) {
        if (network == null || policy == null) {
            throw new IllegalArgumentException("null network or policy");
        }
        int n = network.vertices();
        if (source < 0 || source >= n || target < 0 || target >= n) {
            throw new IllegalArgumentException("invalid vertex");
        }

        BigInteger[] distance = new BigInteger[2*n];
        Parent[] parents = new Parent[2*n];
        PriorityQueue<StateCost> queue = new PriorityQueue<>(
                Comparator.comparing(StateCost::cost)
                          .thenComparingInt(StateCost::state));
        int initial = 2*source;
        distance[initial] = BigInteger.ZERO;
        queue.add(new StateCost(initial,BigInteger.ZERO));

        while (!queue.isEmpty()) {
            StateCost current = queue.remove();
            if (!current.cost().equals(distance[current.state()])) {
                continue;
            }
            int vertex = current.state()/2;
            int used = current.state()%2;
            for (Road road : network.outgoing(vertex)) {
                int next = 2*road.to()+used;
                BigInteger paid = current.cost().add(normalCost(road));
                relax(next,paid,current.state(),road,false,
                        distance,parents,queue);
                if (used == 0 && policy != CouponPolicy.FORBIDDEN) {
                    int spentState = 2*road.to()+1;
                    BigInteger discounted = current.cost().add(
                            BigInteger.valueOf(road.travel()));
                    relax(spentState,discounted,current.state(),road,true,
                            distance,parents,queue);
                }
            }
        }

        int plain = 2*target, spent = plain+1;
        int chosen;
        if (policy == CouponPolicy.FORBIDDEN) {
            chosen = plain;
        } else if (policy == CouponPolicy.REQUIRED) {
            chosen = spent;
        } else if (distance[plain] == null) {
            chosen = spent;
        } else if (distance[spent] != null
                && distance[spent].compareTo(distance[plain]) < 0) {
            chosen = spent;
        } else {
            chosen = plain;
        }

        if (distance[chosen] == null) return Optional.empty();
        ArrayList<Leg> reversed = new ArrayList<>();
        int cursor = chosen;
        while (cursor != initial) {
            Parent p = parents[cursor];
            if (p == null) throw new AssertionError("broken predecessor");
            Road r = p.road();
            reversed.add(new Leg(r.from(),r.to(),
                    r.travel(),r.toll(),p.waived()));
            cursor = p.previousState();
        }
        Collections.reverse(reversed);
        return Optional.of(new Route(distance[chosen],
                chosen % 2 == 1,List.copyOf(reversed)));
    }

    // Independent Bellman-Ford oracle on the explicitly expanded graph.
    private static Optional<BigInteger> oracle(Network network,
                                               int source, int target,
                                               CouponPolicy policy) {
        int n = network.vertices();
        BigInteger[] dist = new BigInteger[2*n];
        dist[2*source] = BigInteger.ZERO;
        for (int iteration = 0; iteration < 2*n-1; iteration++) {
            boolean updated = false;
            for (int vertex = 0; vertex < n; vertex++) {
                for (int used = 0; used < 2; used++) {
                    int state = 2*vertex+used;
                    if (dist[state] == null) continue;
                    for (Road road : network.outgoing(vertex)) {
                        int next = 2*road.to()+used;
                        BigInteger candidate = dist[state].add(
                                BigInteger.valueOf(road.travel()))
                                .add(BigInteger.valueOf(road.toll()));
                        if (dist[next] == null
                                || candidate.compareTo(dist[next]) < 0) {
                            dist[next] = candidate;
                            updated = true;
                        }
                        if (used == 0 && policy != CouponPolicy.FORBIDDEN) {
                            next = 2*road.to()+1;
                            candidate = dist[state].add(
                                    BigInteger.valueOf(road.travel()));
                            if (dist[next] == null
                                    || candidate.compareTo(dist[next]) < 0) {
                                dist[next] = candidate;
                                updated = true;
                            }
                        }
                    }
                }
            }
            if (!updated) break;
        }
        BigInteger normal = dist[2*target];
        BigInteger spent = dist[2*target+1];
        if (policy == CouponPolicy.FORBIDDEN) {
            return Optional.ofNullable(normal);
        }
        if (policy == CouponPolicy.REQUIRED) {
            return Optional.ofNullable(spent);
        }
        if (normal == null) return Optional.ofNullable(spent);
        if (spent == null) return Optional.of(normal);
        return Optional.of(normal.min(spent));
    }

    private static void verifyRoute(Network g, int source, int target,
                                    CouponPolicy policy, Route route) {
        int vertex = source, couponCount = 0;
        BigInteger cost = BigInteger.ZERO;
        for (Leg leg : route.legs()) {
            if (leg.from() != vertex) {
                throw new AssertionError("noncontiguous route");
            }
            boolean exists = false;
            for (Road road : g.outgoing(vertex)) {
                if (road.to() == leg.to()
                        && road.travel() == leg.travel()
                        && road.toll() == leg.toll()) {
                    exists = true;
                    break;
                }
            }
            if (!exists) throw new AssertionError("invented road");
            if (leg.waived()) couponCount++;
            if (couponCount > 1) {
                throw new AssertionError("coupon used twice");
            }
            cost = cost.add(BigInteger.valueOf(leg.travel()));
            if (!leg.waived()) {
                cost = cost.add(BigInteger.valueOf(leg.toll()));
            }
            vertex = leg.to();
        }
        if (vertex != target || !cost.equals(route.cost())
                || route.couponUsed() != (couponCount == 1)) {
            throw new AssertionError("invalid reconstructed route");
        }
        if (policy == CouponPolicy.FORBIDDEN && couponCount != 0
                || policy == CouponPolicy.REQUIRED && couponCount != 1) {
            throw new AssertionError("coupon policy violation");
        }
    }

    private static void testCase(Network g, int source, int target) {
        for (CouponPolicy p : CouponPolicy.values()) {
            Optional<Route> fast = cheapest(g,source,target,p);
            Optional<BigInteger> slow = oracle(g,source,target,p);
            if (fast.isPresent() != slow.isPresent()) {
                throw new AssertionError("reachability differs");
            }
            if (fast.isPresent()) {
                if (!fast.get().cost().equals(slow.get())) {
                    throw new AssertionError("minimum cost differs");
                }
                verifyRoute(g,source,target,p,fast.get());
            }
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    public static void verify() {
        int exhaustive = 0;
        for (int code = 0; code < 4096; code++) {
            Network g = new Network(3);
            int mask = code;
            for (int from = 0; from < 3; from++) {
                for (int to = 0; to < 3; to++) {
                    if (from == to) continue;
                    int type = mask % 4;
                    mask /= 4;
                    if (type == 1) g.addRoad(from,to,0,0);
                    else if (type == 2) g.addRoad(from,to,1,0);
                    else if (type == 3) g.addRoad(from,to,1,2);
                }
            }
            for (int source = 0; source < 3; source++) {
                for (int target = 0; target < 3; target++) {
                    testCase(g,source,target);
                }
            }
            exhaustive++;
        }

        Random rng = new Random(5552026L);
        long[] costs = {0,1,2,17,9007199254740993L,
                        Long.MAX_VALUE};
        int randomCases = 0;
        for (int test = 0; test < 600; test++) {
            int n = 1+rng.nextInt(7);
            Network g = new Network(n);
            int edges = rng.nextInt(21);
            for (int i = 0; i < edges; i++) {
                g.addRoad(rng.nextInt(n),rng.nextInt(n),
                        costs[rng.nextInt(costs.length)],
                        costs[rng.nextInt(costs.length)]);
            }
            for (int k = 0; k < 3; k++) {
                testCase(g,rng.nextInt(n),rng.nextInt(n));
            }
            randomCases++;
        }

        Network chain = new Network(2500);
        for (int i = 0; i < 2499; i++) {
            chain.addRoad(i,i+1,2,7);
        }
        BigInteger full = BigInteger.valueOf(2499L*9);
        BigInteger discount = full.subtract(BigInteger.valueOf(7));
        Optional<Route> normal = cheapest(
                chain,0,2499,CouponPolicy.FORBIDDEN);
        Optional<Route> optional = cheapest(
                chain,0,2499,CouponPolicy.OPTIONAL);
        Optional<Route> required = cheapest(
                chain,0,2499,CouponPolicy.REQUIRED);
        if (normal.isEmpty() || optional.isEmpty() || required.isEmpty()
                || !normal.get().cost().equals(full)
                || !optional.get().cost().equals(discount)
                || !required.get().cost().equals(discount)
                || optional.get().legs().size() != 2499) {
            throw new AssertionError("large chain test failed");
        }

        Network huge = new Network(2);
        huge.addRoad(0,1,Long.MAX_VALUE,Long.MAX_VALUE);
        BigInteger expectedFull = BigInteger.valueOf(Long.MAX_VALUE)
                .multiply(BigInteger.TWO);
        if (!cheapest(huge,0,1,CouponPolicy.FORBIDDEN)
                .orElseThrow().cost().equals(expectedFull)
                || !cheapest(huge,0,1,CouponPolicy.OPTIONAL)
                .orElseThrow().cost()
                .equals(BigInteger.valueOf(Long.MAX_VALUE))) {
            throw new AssertionError("BigInteger overflow guard failed");
        }

        Network blank = new Network(2);
        if (cheapest(blank,0,1,CouponPolicy.OPTIONAL).isPresent()
                || cheapest(blank,0,0,CouponPolicy.REQUIRED).isPresent()
                || cheapest(blank,0,0,CouponPolicy.OPTIONAL)
                   .orElseThrow().cost().signum() != 0) {
            throw new AssertionError("empty/start-is-target failed");
        }
        expectInvalid(() -> new Network(0));
        expectInvalid(() -> new Network(-2));
        expectInvalid(() -> huge.addRoad(-1,1,1,1));
        expectInvalid(() -> huge.addRoad(0,2,1,1));
        expectInvalid(() -> huge.addRoad(0,1,-1,0));
        expectInvalid(() -> huge.addRoad(0,1,0,-1));
        expectInvalid(() -> cheapest(huge,0,2,CouponPolicy.OPTIONAL));
        expectInvalid(() -> cheapest(null,0,1,CouponPolicy.OPTIONAL));
        expectInvalid(() -> cheapest(huge,0,1,null));

        System.out.println("Exhaustive directed networks: "
                +exhaustive+" PASS");
        System.out.println("Seeded weighted networks: "
                +randomCases+" PASS");
        System.out.println("Long chain n=2500: PASS");
        System.out.println("Policies, paths, huge costs and invalid inputs: PASS");
    }

    public static void main(String[] args) {
        Network example = new Network(5);
        example.addRoad(0,1,3,8);
        example.addRoad(1,4,4,1);
        example.addRoad(0,2,2,0);
        example.addRoad(2,3,2,12);
        example.addRoad(3,4,3,1);
        example.addRoad(0,4,20,0);
        example.addRoad(1,3,2,0);
        System.out.println("Normal route cost: "
                +cheapest(example,0,4,CouponPolicy.FORBIDDEN)
                .orElseThrow().cost());
        Route best = cheapest(example,0,4,CouponPolicy.OPTIONAL)
                .orElseThrow();
        System.out.println("Optional coupon cost: "+best.cost());
        System.out.println("Required coupon cost: "
                +cheapest(example,0,4,CouponPolicy.REQUIRED)
                .orElseThrow().cost());
        System.out.println("Coupon used: "+best.couponUsed());
        System.out.println("Route vertices: "+routeVertices(0,best.legs()));
        System.out.println("Source equals target (optional): "
                +cheapest(example,2,2,CouponPolicy.OPTIONAL)
                .orElseThrow().cost());

        Network huge = new Network(2);
        huge.addRoad(0,1,Long.MAX_VALUE,Long.MAX_VALUE);
        System.out.println("Huge normal cost: "
                +cheapest(huge,0,1,CouponPolicy.FORBIDDEN)
                .orElseThrow().cost());
        System.out.println("Huge optional coupon cost: "
                +cheapest(huge,0,1,CouponPolicy.OPTIONAL)
                .orElseThrow().cost());
        verify();
    }

    private static List<Integer> routeVertices(int source,
                                               List<Leg> legs) {
        ArrayList<Integer> vertices = new ArrayList<>();
        vertices.add(source);
        for (Leg leg : legs) vertices.add(leg.to());
        return vertices;
    }
}
~~~

Compile and run:

~~~bash
javac NetworkPathCostModel.java
java NetworkPathCostModel
~~~

**Exact stdout observed from running Java:**

~~~text
Normal route cost: 16
Optional coupon cost: 8
Required coupon cost: 8
Coupon used: true
Route vertices: [0, 1, 4]
Source equals target (optional): 0
Huge normal cost: 18446744073709551614
Huge optional coupon cost: 9223372036854775807
Exhaustive directed networks: 4096 PASS
Seeded weighted networks: 600 PASS
Long chain n=2500: PASS
Policies, paths, huge costs and invalid inputs: PASS
~~~

In examples with tied optimal routes, the same cost=8 could correspond to a different route if edge order or tie-breaking changes. This code prints `[0,1,4]`. In the JShell testing tool a BOM diagnostic appeared when starting the shell, but the executed program printed complete stdout and passed all assertions.

## 25. Exhaustive Testing on 4,096 Networks

A three-vertex network has 3×2=6 ordered pairs of distinct vertices. For each pair, choose one of four types:

~~~text
0: absent edge.
1: travel=0, toll=0.
2: travel=1, toll=0.
3: travel=1, toll=2.
~~~

Total `4^6 = 4096` configurations. For each configuration, test all 3 sources × 3 targets × 3 policies:

~~~text
4096 * 3 * 3 * 3 = 110592
comparisons of Dijkstra against the Bellman–Ford oracle.
~~~

The oracle does not use a heap, and every result is further checked for a valid reconstructed route. Result: **4,096 networks PASS**. Cases with zero-weight edges, cycles, disconnection, and source equal to target all appear.

## 26. Testing 600 Random Networks and a Long Chain

The second suite uses `Random(5552026L)`, generating 600 networks with 1..7 vertices and 0..20 edges, allowing self-loops and parallel edges. Travel/toll values are drawn from:

~~~text
0, 1, 2, 17,
9007199254740993, Long.MAX_VALUE.
~~~

Each network is tested on three random source/target pairs across all three policies, compared against `BigInteger` Bellman–Ford and verified for route validity. Result: **600 networks PASS**.

A **2,500-vertex chain network**, where each edge from i to i+1 has travel=2, toll=7. The path from 0 to 2499 takes 2499 legs:

~~~text
No voucher:  2499*9 = 22491.
One voucher: 22491-7 = 22484.
~~~

The code checks FORBIDDEN 22491, OPTIONAL/REQUIRED 22484, and 2499 legs; result **PASS**. Maximum-cost edges are checked to ensure no overflow and no confusion with unreachable states.

## 27. Why an Independent Oracle Matters

Running the same Dijkstra function twice is not independent verification. The Java code uses **Bellman–Ford** as an oracle, relaxing two-layer transitions in passes without Dijkstra's `PriorityQueue` or `Parent`.

For each query:

~~~text
Reachable/unreachable must match.
If reachable, BigInteger total cost must match.
Route must be contiguous with real Roads.
Waiver count must match policy.
Recomputed sum over Legs must equal total cost.
~~~

The test suite uses small inputs so the slower oracle stays fast. It does not invoke the oracle on the 2,500-vertex chain to avoid unnecessary O(V·E) work; instead, the chain has a **closed-form hand-computed answer** independent of Dijkstra.

## 28. Common Modeling Mistakes

1. Assuming one-way roads are two-way.
2. Using BFS when edge weights are unequal.
3. Adding quantities with different units without conversion.
4. Waiving both travel and toll when the voucher waives only toll.
5. Using the discount more than once.
6. Keeping only `dist[v]`, losing the state bit.
7. Finding the best no-voucher route first and applying the discount afterward, missing better routes.
8. Confusing OPTIONAL and REQUIRED when selecting the destination state.
9. Allowing transition from used=1 back to used=0, restoring a spent voucher.
10. Deleting parallel edges between the same two vertices.
11. Forbidding self-loops when the spec allows them.
12. Running Dijkstra with negative weights.
13. Ignoring reachable negative cycles in refunding networks.
14. Overflowing `long` addition and treating negative results as valid costs.
15. Using `INF` sentinel values that collide with valid path costs.
16. Mixing up `Optional.empty` and cost 0.
17. Forgetting s=t and empty routes.
18. Comparing costs only without checking reconstructed routes.
19. Updating `Parent` on equal costs around zero-cost cycles.
20. Claiming a unique route when multiple routes tie for optimal.
21. Writing comparators using subtraction that can overflow.
22. Confusing shortest path with capacitated min-cost flow.
23. Treating time-dependent costs as constants.
24. Adding state bitmasks without estimating memory.
25. Using an oracle sharing the primary algorithm's code, risking shared bugs.
26. Skipping 1-vertex graphs, empty networks, and `long` extremes.
27. Assuming O(E log V) covers `BigInteger` bit-level costs.
28. Baking arbitrary tie-breaking into optimality claims not stated in the problem.
29. Overlooking zero toll or zero travel costs.
30. Failing to reject negative inputs or null policy.
31. Forgetting that "fewest hops" differs from "lowest cost".
32. Not separating **finding a path** from **routing flow over a network**.

## 29. Practice Exercises

**Exercise 1:** On the example network, compute by hand the normal costs of 0→1→4, 0→1→3→4, 0→2→3→4, and 0→4.

**Exercise 2:** With one toll waiver allowed, which routes cost 8? Why are there two tied optimal solutions?

**Exercise 3:** Draw the two-layer graph for two vertices with one Road travel=3, toll=5. List all three state-transition edges.

**Exercise 4:** Prove the two-way equivalence between journeys with a voucher and paths in the state graph.

**Exercise 5:** Consider s=t, an empty edge set, and policy REQUIRED. Why must it not return an empty route of cost 0?

**Exercise 6:** Add a zero-cost self-loop and observe how the REQUIRED result for s=t changes.

**Exercise 7:** Construct a counterexample against applying the voucher to the optimal normal route.

**Exercise 8:** Model two distinct single-use vouchers using a bitmask and count the states.

**Exercise 9:** With `Long.MAX_VALUE` for both travel and toll, compute `BigInteger` totals with and without the voucher.

**Exercise 10:** Test a network lacking reverse edges and check reachability.

**Exercise 11:** Use independent Bellman–Ford to verify all 3-vertex configurations and policies.

**Exercise 12:** A problem asks for minimum time with toll≤B: explain why a single summed weight can fail.

**Exercise 13:** A road has capacity 5 and fee 2/parcel. Why does sending 100 parcels require a flow model?

**Exercise 14:** Design a time-expanded graph for scheduled trains and waiting times.

**Exercise 15:** Add a fewest-hops tie-breaker on equal cost; adjust state/distance or comparison rules appropriately.

**Exercise 16:** Generate 600 seeded random networks and verify costs/paths against a non-Dijkstra oracle.

## 30. Checklist for Choosing Model and Algorithm

Before coding, ask:

- What exactly do vertices and edges represent?
- Are edges directed? Are parallel edges or self-loops possible?
- Do costs share units and add linearly along paths?
- Are there resources, vouchers, or prior actions that must enter the state?
- Are all weights on the **actual graph run by the algorithm** non-negative?
- Which layer defines valid targets? Does "at most one" differ from "exactly one"?
- Is the route required or only the cost? Have predecessors and Roads been checked?
- Can total cost overflow `long`? Is the unreachable sentinel safe?
- Is the problem asking for shortest path, constrained path, min-cost flow, or multi-objective optimization?
- Are there independent tests for disconnected graphs, zero cycles, large bounds, and tied paths?

**Conclusion:** Modeling network paths and costs is the art of encoding **choices, costs, and constraints** accurately into graph structure. With a single toll waiver, a two-layer graph yields a non-negative shortest-path problem; Dijkstra solves it efficiently, `BigInteger` preserves huge costs, and an independent Bellman–Ford oracle validates both optimal cost and reconstructed route. The same approach applies to tickets, fuel, mandatory stops, transit lines, and other constraints—provided you re-prove the state transition for the exact problem at hand.
